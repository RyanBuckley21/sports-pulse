"""Closing moneylines of games already played, from ESPN's core feed (free).

    python3 -m collect.backfill --out DIR --sport nfl --from 2026-09-01 --to 2026-12-21

HISTORY ONLY. These rows are stamped with the day they were fetched, so
store.known_at can never serve one as something a prediction knew."""

import argparse
import concurrent.futures
import datetime
import os

from collect import run, store


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--sport", required=True, choices=sorted(run.LEAGUES))
    p.add_argument("--from", dest="first", required=True)
    p.add_argument("--to", dest="last", required=True)
    args = p.parse_args(argv)
    c = run.Collector(args.out)
    first, last = (datetime.date.fromisoformat(d) for d in (args.first, args.last))
    days = [(first + datetime.timedelta(days=i)).isoformat() for i in range((last - first).days + 1)]
    done = {r["key"] for r in store.read(c.path("closing.jsonl"))}
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        found = {e["id"]: e for batch in pool.map(lambda d: c.events(args.sport, [d]), days) for e in batch}
    events = [e for e in found.values() if e["status"]["type"]["completed"]
              and "{}|{}".format(args.sport, e["id"]) not in done]
    events.sort(key=lambda e: (e["date"], e["id"]))
    rows, missing = run.closing_rows(c.session, args.sport, events, c.seen_at)
    store.append(os.path.join(args.out, "closing.jsonl"), rows)
    print("{}: {} finished games, {} with prices, {} without".format(
        args.sport, len(events), len(rows), missing))


if __name__ == "__main__":
    main()
