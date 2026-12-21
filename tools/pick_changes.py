"""Write a row per pick that changed. No entries for passes in both arms."""

import argparse
import csv
import json
from pathlib import Path

import roi_lab
from tools import entry_replay, nfl_replay


def changes(name, game, base, variants):
    for variant, row in variants.items():
        left, right = base or {}, row or {}
        if left.get("side") == right.get("side"):
            continue
        info = left or right

        def profit(r):
            return round(roi_lab.net(r), 5) if r else 0

        yield [
            name,
            info["date"],
            game,
            info.get("matchup", game),
            info.get("at", "close"),
            variant,
            left.get("side", "Pass"),
            left.get("price"),
            profit(left),
            right.get("side", "Pass"),
            right.get("price"),
            profit(right),
            round(profit(right) - profit(left), 5),
        ]


def all_changes(args):
    config = roi_lab.signal_report.load_config()
    rows = sorted(map(json.loads, args.prices.read_text().splitlines()), key=lambda r: r["at"])
    for name in ("CFB", "MLB"):
        audit = {}
        if name == "CFB":
            entry_replay.cfb(config, rows, args.cfb, True, audit)
            names = ["archived", "schedule", "agree"]
        else:
            entry_replay.mlb(config, rows, audit)
            names = ["current", "complete", "no_bullpen", "no_starter", "workload", "park", "f5_agree"]
        for game, picks in audit.items():
            yield from changes(name, game, picks.get(names[0]), {k: picks.get(k) for k in names[1:]})
    for picks in nfl_replay.replay(args.nfl, config):
        game = next((p["id"] for p in picks.values() if p), None)
        if game:
            yield from changes("NFL", game, picks["current"], picks)
    matches = {
        g["id"]: g["away"] + " @ " + g["home"] for g in json.loads(args.archive.read_text())["games"]
    }
    for g in map(json.loads, args.nba.read_text().splitlines()):
        picks = {
            k: dict(
                p,
                decimal=roi_lab.espn_odds.american_to_decimal(p["odds"]),
                price=p["odds"],
                date=g["day"],
                at=g["quote_time"],
                matchup=matches[g["game"]],
            )
            if p
            else None
            for k, p in g["models"].items()
        }
        yield from changes("NBA", g["game"], picks["current"], picks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ["prices", "cfb", "nfl", "nba", "archive", "output"]:
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    with args.output.open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "Sport",
                "Date",
                "Game ID",
                "Matchup",
                "Quote time",
                "Variant",
                "Baseline",
                "Odds",
                "Net units",
                "Challenger",
                "New odds",
                "New units",
                "Change in units",
            ]
        )
        writer.writerows(all_changes(args))
