"""The owner's real promotional terms, as they report them.

    python3 -m collect.promos --out DIR --book draftkings --boost 50 --min-legs 3 \\
        --min-odds 300 --leg-floor -200 --max-stake 25 --expires 2026-12-24T04:59:00Z

NOTHING IS ASSUMED. A term they do not give is stored as null and the reader of
this file must treat it as unknown, which is not "no limit". There is no
default promo and none is inferred from the reference grid in boost_log.py.
A correction is a new row with --replaces, never an edit."""

import argparse
import os

from collect import store

FILE = "promos.jsonl"


def row(args, now=None):
    if not 0 < args.boost <= 200:
        raise ValueError("--boost is a percentage of winnings, 1 to 200")
    if args.min_odds is not None and abs(args.min_odds) < 100:
        raise ValueError("--min-odds is American odds, for example 300")
    if args.expires:
        store.instant(args.expires)
    return {"seen_at": store.stamp(now), "source": "owner", "book": args.book.lower(),
            "boost_pct": args.boost, "min_legs": args.min_legs, "max_legs": args.max_legs,
            "min_odds": args.min_odds, "leg_floor": args.leg_floor, "max_stake": args.max_stake,
            "sports": args.sports, "expires": args.expires, "note": args.note,
            "replaces": args.replaces}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--book", required=True)
    p.add_argument("--boost", type=float, required=True)
    for name, kind in (("--min-legs", int), ("--max-legs", int), ("--min-odds", int),
                       ("--leg-floor", int), ("--max-stake", float), ("--expires", str),
                       ("--note", str), ("--replaces", str)):
        p.add_argument(name, type=kind)
    p.add_argument("--sports", nargs="*")
    args = p.parse_args(argv)
    record = row(args)
    store.append(os.path.join(args.out, FILE), [record])
    print("promo recorded:", record)


if __name__ == "__main__":
    main()
