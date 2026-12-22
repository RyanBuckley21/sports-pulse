"""Write down how each predicted game ended.

    python3 -m experiment.settle --out DIR

One row per game in results.jsonl, in its own file, so a prediction row is
never touched. A game that was called off, or played on another day than the
one it was predicted for, is `void`: the prediction was about a game that did
not happen. A game with no final yet gets no row and is asked about again."""

import argparse
import datetime
import json
import os
import sys

import slate_clock
from collect import run as collector
from collect import store
from experiment import capture

FILE = "results.jsonl"
CALLED_OFF = ("STATUS_POSTPONED", "STATUS_CANCELED", "STATUS_SUSPENDED", "STATUS_FORFEIT")
GIVE_UP_DAYS = 10            # after this an unfinished game stays open, and the report counts it


def outcome(event, slate_date):
    """{"status", "home_score", "away_score", "winner"}, or None while unknown."""
    kind = event["status"]["type"]
    if kind.get("name") in CALLED_OFF:
        return {"status": "void", "why": kind["name"]}
    if slate_clock.eastern_date(store.instant(event["date"])) != slate_date:
        return {"status": "void", "why": "moved to another day"}
    if not kind.get("completed"):
        return None
    clubs = {c["homeAway"]: c for c in event["competitions"][0]["competitors"]}
    home, away = int(clubs["home"]["score"]), int(clubs["away"]["score"])
    return {"status": "final", "home_score": home, "away_score": away,
            "winner": "home" if home > away else "away" if away > home else "tie"}


def settle(out, now=None, session=None):
    now = now or datetime.datetime.now(store.UTC)
    path = os.path.join(out, FILE)
    done = {r["key"] for r in store.read(path)}
    open_games = {}
    for r in store.read(os.path.join(out, capture.FILE)):
        key = "{}|{}".format(r["sport"], r["id"])
        if key not in done and datetime.timedelta(0) < now - store.instant(r["start"]) < datetime.timedelta(
                days=GIVE_UP_DAYS):
            open_games[key] = r
    c, rows, failed = collector.Collector(out, now, session), [], []
    for sport, day in sorted({(r["sport"], r["slate_date"]) for r in open_games.values()}):
        try:
            events = {str(e["id"]): e for e in c.events(sport, [day])}
        except Exception as exc:  # noqa: BLE001 -- one day's outage waits for the next run
            failed.append("{} {}: {}".format(sport, day, exc)[:160])
            continue
        for key, r in sorted(open_games.items()):
            if (r["sport"], r["slate_date"]) == (sport, day) and r["id"] in events:
                end = outcome(events[r["id"]], day)
                if end:
                    rows.append(dict(end, type="result", key=key, settled_at=store.stamp(now)))
    store.append(path, rows)
    print("experiment: settled {} of {} open games{}".format(
        len(rows), len(open_games), "; FAILED " + json.dumps(failed) if failed else ""))
    return rows, failed


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    return 1 if settle(p.parse_args(argv).out)[1] else 0


if __name__ == "__main__":
    sys.exit(main())
