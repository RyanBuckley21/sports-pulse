"""Write down how each predicted game ended.

    python3 -m experiment.settle --out DIR

One row per game in results.jsonl, in its own file, so a prediction row is
never touched. A game that was called off, or played on another day than the
one it was predicted for, is `void`: the prediction was about a game that did
not happen. A game with no final yet gets no row and is asked about again.

A FINAL IS ASKED ABOUT AGAIN TOO, for a week. Until 2026-12-22 a game was never
looked at after its first result, so a score the league corrected the next day
stayed wrong here for good (reproduced: 101-100 on file, 101-102 official). A
different answer is a new row, `correction`, with what it was. Nothing is
rewritten, and everything that reads this file takes a game's last row. One that
changes the winner is MATERIAL: it is named in the job's log and the report, and
a verdict already on file is flagged, never re-read (verdicts.py). A score that
cannot be read, or an unfinished one, is not a correction.

    python3 -m experiment.settle --out DIR --recheck 400    # by hand, any age"""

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
RECHECK_DAYS = 7             # how long a finished game is asked about again; the site's own log uses the same week
FACTS = ("status", "home_score", "away_score", "winner", "why")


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


def correction(old, end):
    """What a finished game's new row has to say, or None when nothing changed."""
    was = {k: old[k] for k in FACTS if k in old}
    # A game that has been played is not un-played by a date the feed moved.
    if end == was or (was["status"] == "final" and end.get("why") == "moved to another day"):
        return None
    if end["status"] == "void" and was["status"] == "void":
        return None
    return dict(end, was=was, material=(was["status"], was.get("winner")) != (end["status"], end.get("winner")))


def settle(out, now=None, session=None, recheck=RECHECK_DAYS):
    now = now or datetime.datetime.now(store.UTC)
    path = os.path.join(out, FILE)
    done = {r["key"]: r for r in store.read(path)}
    open_games = {}
    for r in store.read(os.path.join(out, capture.FILE)):
        key = "{}|{}".format(r["sport"], r["id"])
        if datetime.timedelta(0) < now - store.instant(r["start"]) < datetime.timedelta(
                days=recheck if key in done else GIVE_UP_DAYS):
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
                try:
                    end = outcome(events[r["id"]], day)
                except (KeyError, TypeError, ValueError) as exc:      # one unreadable game must not cost the rest
                    failed.append("{}: {}: {}".format(key, type(exc).__name__, exc)[:160])
                    continue
                if end and key not in done:
                    rows.append(dict(end, type="result", key=key, settled_at=store.stamp(now)))
                elif end:
                    new = correction(done[key], end)
                    if new:
                        rows.append(dict(new, type="correction", key=key, settled_at=store.stamp(now)))
    store.append(path, rows)
    fixed = [r for r in rows if r["type"] == "correction"]
    print("experiment: settled {} of {} open games, asked again about {} finished, {} corrected{}".format(
        len(rows) - len(fixed), sum(k not in done for k in open_games), sum(k in done for k in open_games), len(fixed),
        "; FAILED " + json.dumps(failed) if failed else ""))
    for r in fixed:
        print("{} title=Forward test result corrected::{}".format("::warning" if r["material"] else "::notice", said(r)))
    return rows, failed


def ending(end):
    """A result in words."""
    if end["status"] == "void":
        return "called off ({})".format(end.get("why"))
    return "home {}, away {}".format(end["home_score"], end["away_score"])


def said(r):
    return "{}: {}, corrected to {}{}".format(r["key"], ending(r["was"]), ending(r),
                                              ". The outcome changed" if r["material"] else "")


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--recheck", type=int, default=RECHECK_DAYS, metavar="DAYS", help="how old a finished game may be and still be asked about")
    args = p.parse_args(argv)
    return 1 if settle(args.out, recheck=args.recheck)[1] else 0


if __name__ == "__main__":
    sys.exit(main())
