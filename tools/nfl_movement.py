"""As-of movement from the first archived quote, with no use of kickoff prices."""

import argparse
import csv
import json
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

import roi_lab as lab
from tools.entry_replay import ET


def run(rows, games, cfg):
    arms = defaultdict(list)
    opening = {}
    offers = {}
    for q in sorted(rows, key=lambda item: item["at"]):
        if q["sport"] != "nfl" or q["id"] not in games:
            continue
        game = games[q["id"]]
        if (
            game["game_type"] != "REG"
            or not game["home_score"]
            or not game["away_score"]
            or game["home_team"] != q["home"]
            or game["away_team"] != q["away"]
        ):
            continue
        start = lab.instant(game["gameday"] + "T" + game["gametime"] + ":00+00:00").replace(tzinfo=ET)
        at = lab.instant(q["at"])
        if at >= start:
            continue
        opening.setdefault(q["id"], q)
        if at.astimezone(ET).date() == start.date() and at <= start - timedelta(minutes=30):
            offers[q["id"]] = q
    for key, q in offers.items():
        signal = q["signal"] or {}
        if signal.get("score", 0) < cfg["standout_threshold"] or signal.get("side") not in (
            q["home"],
            q["away"],
        ):
            continue
        g = games[key]
        home = signal["side"] == q["home"]
        diff = int(g["home_score"]) - int(g["away_score"])

        def price(obs):
            pair = [obs["price"][s + "_ml"] for s in ("home", "away")]
            return lab.sample(
                "nfl",
                key,
                g["gameday"],
                signal["side"],
                signal["score"],
                pair[int(not home)],
                pair[int(home)],
                won=int((diff > 0) == home) if diff else None,
            )

        pick = price(q)
        if 1 / pick["decimal"] > cfg["max_break_even"]:
            continue
        arms["archived"].append(pick)
        move = pick["fair"] - price(opening[key])["fair"]
        if move >= 0.02:
            arms["toward"].append(pick)
        if move <= -0.02:
            arms["away"].append(pick)
        if move > -0.02:
            arms["avoid_drift"].append(pick)
    return {k: lab.metrics(v) for k, v in arms.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prices", type=Path)
    parser.add_argument("schedule", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            run(
                map(json.loads, args.prices.read_text().splitlines()),
                {r["game_id"]: r for r in csv.DictReader(args.schedule.open())},
                lab.signal_report.load_config()["betting_signals"]["nfl"],
            ),
            indent=2,
        )
    )
