"""Replay stored 2023-25 predictions, then the priced 2026 ledger subset."""

import argparse
import csv
import json
from pathlib import Path

import requests

import cfb_challenger as shadow
import roi_lab
from fetchers import cfb


def compare(folder, config):
    def schedule(year):
        path = folder / f"{year}.csv"
        if not path.exists():
            response = requests.get(cfb._schedule_url(year), timeout=60)
            response.raise_for_status()
            path.write_bytes(response.content)
        return {g["game_id"]: g for g in csv.DictReader(path.open())}

    schedules = {year: schedule(year) for year in range(2023, 2027)}
    cache = {}

    def predict(year, key, cut, away, home):
        game = schedules[year].get(key)
        if not game:
            raise ValueError("Missing game " + key)
        idx = year, cut, game["start_date"][:10]
        if idx not in cache:
            cache[idx] = shadow.ratings(schedules[year].values(), cut, idx[-1])
        return shadow.pick(config, game, cache[idx], away, home)

    acc = {"archived": [0, 0], "schedule": [0, 0]}
    for r in map(json.loads, Path("data/cfb_backtest_2023_2025.jsonl").read_text().splitlines()):
        if r["postseason"] or r["home_score"] == r["away_score"]:
            continue
        new = predict(r["season"], str(r["game_id"]), r["cutoff_week"], r["away"], r["home"])
        for name, side in (("archived", r["pick"]), ("schedule", new and new["side"])):
            if side:
                acc[name][0] += 1
                acc[name][1] += (side == r["home"]) == (r["home_score"] > r["away_score"])
    arms = {"current": [], "schedule": [], "agree": []}
    cap = config["betting_signals"]["cfb"]["max_break_even"]
    neutral = 0
    for r in roi_lab.ledger(roi_lab.signal_report.load_ledger()):
        if r["sport"] != "cfb" or not r["date"].startswith("2026") or r["id"] not in schedules[2026]:
            continue
        g = schedules[2026][r["id"]]
        if (
            g["season_type"] != "regular"
            or r["phase"] != "regular"
            or cfb.et_date(g["start_date"]) != r["date"]
        ):
            continue
        away, home = r["matchup"].split(" @ ")
        new = predict(2026, r["id"], int(g["week"]), away, home)
        neutral += g["neutral_site"] == "TRUE"
        if 1 / r["decimal"] <= cap:
            arms["current"].append(r)
            if new and new["side"] == r["side"]:
                arms["agree"].append(r)
        if new:
            same = new["side"] == r["side"]
            dec = r["decimal"] if same else roi_lab.espn_odds.american_to_decimal(r["other"])
            if 1 / dec <= cap:
                arms["schedule"].append(dict(r, decimal=dec, won=r["won"] if same else 1 - r["won"]))
    return {
        "regular_2023_25_picks_wins": acc,
        "neutral_games": neutral,
        "priced_regular_2026_on_logged_games": {k: roi_lab.metrics(v) for k, v in arms.items()},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    folder = parser.parse_args().cache
    folder.mkdir(exist_ok=True, parents=True)
    print(json.dumps(compare(folder, roi_lab.signal_report.load_config()), indent=2))
