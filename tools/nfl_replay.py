"""Replay production and shadow picks on identical closing lines. See docs/roi.md."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import requests

import roi_lab
from fetchers import nfl
from tools.nba_shadow_report import paired_ci


def replay(folder, config):
    def load(url):
        path = folder / url.split("/")[-1]
        if not path.exists():
            response = requests.get(url, timeout=60)
            response.raise_for_status()
            path.write_bytes(response.content)
        with path.open(encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))

    games = load(nfl.NFLDATA_SCHEDULES_URL)
    cap = config["betting_signals"]["nfl"]["max_break_even"]
    for season in range(2021, 2026):
        stats = load(nfl._team_stats_url(season))
        injuries = load(nfl._injuries_url(season))
        reserve = [r for r in load(nfl._rosters_url(season)) if r["position"] == "QB"]
        sched = [g for g in games if int(g["season"]) == season]
        players = load(nfl._player_stats_url(season))
        nfl.get_player_stats = lambda *a: players      # from this folder, not the network
        sched = nfl.correct_starters(sched, nfl.get_qb_games(None, season, stats), injuries, reserve)
        prior = nfl.build_prior_season_margin([g for g in games if int(g["season"]) == season - 1])
        for g in sched:
            if g["game_type"] != "REG" or not g["home_score"] or not g["away_score"]:
                continue
            if not g["home_moneyline"] or not g["away_moneyline"]:
                continue
            e = nfl._build_one_game(config, g, sched, stats, injuries, prior, reserve)
            assert e["challengers"], g["game_id"]
            options = dict(e["challengers"], current=e["standout"])
            result = {}
            for key, pick in options.items():
                result[key] = None
                if not pick:
                    continue
                home = pick["side"] == g["home_team"]
                assert home or pick["side"] == g["away_team"]
                diff = int(g["home_score"]) - int(g["away_score"])
                prices = [int(g[s + "_moneyline"]) for s in ("home", "away")]
                row = roi_lab.sample(
                    "nfl",
                    g["game_id"],
                    g["gameday"],
                    pick["side"],
                    pick["score"],
                    prices[int(not home)],
                    prices[int(home)],
                    week=g["week"],
                    year=season,
                    won=None if not diff else int((diff > 0) == home),
                )
                if row and 1 / row["decimal"] <= cap:
                    result[key] = row
            yield result


def report(games):
    groups = defaultdict(list)
    for game in games:
        for key in game:
            groups[key].append(game[key])
    out = {}
    for key, picks in groups.items():
        rows = [r for r in picks if r]
        weeks = defaultdict(lambda: [0, 0, 0, 0])
        for off, selections in ((0, picks), (2, groups["current"])):
            for row in selections:
                if row:
                    bucket = weeks[row["year"], row["week"]]
                    bucket[off] += 1
                    bucket[off + 1] += roi_lab.net(row)
        ci = paired_ci(list(weeks.values())) if key != "current" and weeks else None
        out[key] = dict(
            roi_lab.metrics(rows),
            paired_delta_ci=ci,
            changed=sum(
                (a or {}).get("side") != (b or {}).get("side") for a, b in zip(groups["current"], picks)
            ),
            by_season={
                str(y): roi_lab.metrics([r for r in rows if r["year"] == y]) for y in range(2021, 2026)
            },
        )
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    folder = parser.parse_args().cache
    folder.mkdir(exist_ok=True, parents=True)
    print(json.dumps(report(replay(folder, roi_lab.signal_report.load_config())), indent=2))
