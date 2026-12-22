"""Build or extend a compact, offline fixture from ESPN public final box scores.

python3 -m tools.capture_nba_replay --through 2026-12-19 --output /tmp/games.json
Each new game costs one summary. Skip already captured games. No historical
injury lists (they may have been revised since tip) and no current-game odds.
"""

import argparse
import datetime
import json
import time
from pathlib import Path

import requests

from fetchers import nba


def side_stats(block):
    stats = {s["name"]: s["displayValue"] for s in block["statistics"]}
    fga = int(stats["fieldGoalsMade-fieldGoalsAttempted"].split("-")[1])
    fta = int(stats["freeThrowsMade-freeThrowsAttempted"].split("-")[1])
    return (
        fga + 0.44 * fta + int(stats["totalTurnovers"]) - int(stats["offensiveRebounds"]),
        int(stats["pointsInPaint"]),
    )


def before_garbage(plays, final_margin):
    """Freeze at first 20+ point lead inside the last 6 min unless lead later falls below 10."""
    frozen = None
    for p in plays:
        if p["period"]["number"] < 4:
            continue
        clock = p["clock"]["displayValue"]
        if ":" in clock:
            mm, ss = clock.split(":")
            if int(mm) * 60 + float(ss) > 360:
                continue
        margin = p["homeScore"] - p["awayScore"]
        if abs(margin) < 10:
            frozen = None
        elif abs(margin) >= 20 and frozen is None:
            frozen = margin
    return frozen if frozen is not None else final_margin


def enrich(game, summary):
    if game["id"] != str(summary["header"]["id"]):
        raise ValueError("summary identity mismatch")
    stats = {t["homeAway"]: side_stats(t) for t in summary["boxscore"]["teams"]}
    home, away = stats["home"], stats["away"]
    return dict(
        game,
        possessions=round((home[0] + away[0]) / 2, 2),
        paint_home=home[1],
        paint_away=away[1],
        adjusted=before_garbage(summary["plays"], game["home_score"] - game["away_score"]),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--through", type=datetime.date.fromisoformat)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    automatic = args.through is None
    if automatic:
        import slate_clock

        # NOT BEFORE 04:00 EASTERN (2026-12-22). `through` is written once per
        # day, so a run at 00:20 with a West Coast game still in the 4th quarter
        # marked the night done without it, and the next runs returned early.
        # One missing box score switches off three shadow models for the slate.
        if slate_clock.grading_hold():
            print("NBA summaries: held until 4 AM Eastern (late games may be unfinished)")
            return
        today = datetime.date.fromisoformat(slate_clock.eastern_date())
        args.through = today - datetime.timedelta(days=1)
        if args.through.month not in (10, 11, 12, 1, 2, 3, 4, 5, 6):
            return
    year = nba.season_year_for_date(args.through)
    if not args.output:
        args.output = Path(f"data/nba_replay_{year}.json")
    archive = json.loads(args.output.read_text()) if args.output.exists() else {}
    if automatic and archive.get("through", "") >= args.through.isoformat() and archive.get("prior"):
        return
    session = requests.Session()
    games = nba.counted_games(
        nba.fetch_events_through(session, year, args.through + datetime.timedelta(days=1))
    )
    saved = {g["id"]: g for g in archive.get("games", []) if g["season_year"] == year}
    if not any(nba._decided(g) and g["slate_date"] <= args.through.isoformat() for g in games):
        if saved:
            raise SystemExit("No games returned for existing season")
        return
    prior = archive.get("prior") if saved else None
    if not prior:
        prior = nba.build_prior_season_margin(nba.fetch_season_games(session, year - 1))
    if len(prior) != 30:
        raise SystemExit("Incomplete preseason prior")
    out = {
        "source": [nba.SCOREBOARD_URL, nba.SUMMARY_URL],
        "through": args.through.isoformat(),
        "games": [],
        "prior": prior,
    }
    failures = []
    for g in sorted(games, key=lambda r: (r["slate_date"], r["id"])):
        if g["season_year"] != year or g["slate_date"] > out["through"] or not nba._decided(g):
            continue
        old = saved.get(g["id"], {})
        if all(old.get(k) == v for k, v in g.items()) and "possessions" in old:
            item = old
        else:
            time.sleep(0.2)
            try:
                response = session.get(nba.SUMMARY_URL, params={"event": g["id"]}, timeout=20)
                if response.status_code == 429:
                    raise SystemExit("Rate limited. Resume later.")
                response.raise_for_status()
                item = enrich(g, response.json())
            except (KeyError, ValueError, requests.RequestException) as exc:
                print("Missing summary", g["id"], str(exc), flush=True)
                failures.append(g["id"])
                item = g
        out["games"].append(item)
        if len(out["games"]) % 50 == 0:
            print(len(out["games"]), "games processed", flush=True)

    print(len(out["games"]), "total games,", len(failures), "missing summaries")
    if failures or set(saved).difference(g["id"] for g in out["games"]):
        raise SystemExit("Missing games or summaries. Prior snapshot retained.")
    tmp = args.output.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, separators=(",", ":")) + "\n")
    tmp.replace(args.output)


if __name__ == "__main__":
    main()
