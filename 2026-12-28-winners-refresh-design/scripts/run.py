"""Price movement and freshness counts for a Winners refresh. Prices and times only: no result is read.
Games to 2026-12-21, except the last block, which counts whether the page's own number changed on Dec 22 to 26."""
import collections
import datetime as dt
import zoneinfo

import core
import numpy as np
from core import novig, when

ET = zoneinfo.ZoneInfo("America/New_York")
later = core.later_prices()
moves = [(g["sport"], day, g["DK"], later[g["sport"], g["id"]][0])
         for day, games in core.same_day().items() for g in games
         if (g["sport"], g["id"]) in later and (later[g["sport"], g["id"]][1] - when(g["captured"])).total_seconds() >= 3600]


def fav(a, b):
    """The morning favorite's chance then and later."""
    return (a, b) if a >= .5 else (1 - a, 1 - b)


print("A. DraftKings, morning check to last price before the start")
for name in ("all", "nba", "nfl", "cfb"):
    f = [fav(a, b) for s, _, a, b in moves if name in ("all", s)]
    out = [x for x in f if x[1] < .5]
    big = [x for x in f if abs(x[0] - x[1]) >= .05]
    print("  {}: {} games, favorite changed {} (morning chances {}), 5+ points {}, either {}, median move {:.1f} points".format(
        name, len(f), len(out), sorted(round(100 * x[0]) for x in out), len(big), len(set(out) | set(big)),
        100 * np.median([abs(a - b) for a, b in f])))
    print("     if the later price is exactly right, following every changed favorite adds {:.2f} right picks per 100 games".format(
        100 * sum(1 - 2 * b for _, b in out) / len(f)))
marks, flips = collections.Counter(), collections.Counter()
for _, day, a, b in moves:
    a, b = fav(a, b)
    marks[day] += b < .5 or abs(a - b) >= .05
    flips[day] += b < .5
print("  {} days: {} marks, on {} days. A changed favorite on {} days".format(len(marks), sum(marks.values()), sum(v > 0 for v in marks.values()), sum(v > 0 for v in flips.values())))

log = core.rows("nba_prices.jsonl")
quotes, start = collections.defaultdict(list), {}
for r in log:
    if r["type"] != "price" or r["slate_date"] > core.CUTOFF:
        continue
    start[str(r["event_id"])] = when(r["start"]).astimezone(ET)
    if r["home_ml"] and r["away_ml"] and not r["moneyline_off"] and when(r["captured_at"]) < when(r["start"]):
        quotes[str(r["event_id"])].append((when(r["captured_at"]).astimezone(ET), novig(r["home_ml"], r["away_ml"])))
# The file writes a price row only when a price CHANGES, so the price standing at a time is the last row before it.
# Counting only games with a row in the hour would count movers. (The first draft did.)
print("B. NBA, morning check against the DraftKings price standing at each time, games not yet started")
morning = {g["id"]: g for day, games in core.same_day().items() for g in games if g["sport"] == "nba"}
for hour in (11, 13, 15, 17, 19):
    n = changed = big = 0
    gain = 0
    for e, g in morning.items():
        s = start.get(e)
        at = s and s.replace(hour=hour, minute=0)
        now = [p for t, p in sorted(quotes[e]) if s and t <= at]
        if s and s > at and now:
            a, b = fav(g["DK"], now[-1])
            n, changed, big = n + 1, changed + (b < .5), big + (abs(a - b) >= .05)
            gain += max(0, 1 - 2 * b)
    print("  {}:00 ET: {} games, favorite changed {}, 5+ points {}, right picks gained per 100 if that price is exactly right {:.2f}".format(hour, n, changed, big, 100 * gain / n))

runs = sorted(((when(r["captured_at"]).astimezone(ET), sorted(map(str, r["priced_ids"])), r["failed_days"]) for r in log
               if r["type"] == "run" and "2026-12-07" <= r["captured_at"][:10] <= core.CUTOFF), key=lambda r: r[0])
print("C. The repository's hourly NBA file, Dec 7 to 21: {} runs, {} with a failed request".format(len(runs), sum(bool(r[2]) for r in runs)))
for h, m in ((12, 0), (15, 0), (17, 0), (18, 30)):
    ages, n, ok = [], 0, 0
    for d in range(7, 22):
        at = dt.datetime(2026, 12, d, h, m, tzinfo=ET)
        last = [r for r in runs if r[0] <= at][-1]
        ages.append((at - last[0]).total_seconds() / 60)
        due = [e for e, s in start.items() if s.date() == at.date() and s > at]
        n, ok = n + len(due), ok + sum(e in last[1] for e in due)
    print("  {}:{:02d} ET: oldest reading {:.0f} min, typical {:.0f}. Games still to start that it listed: {} of {}".format(h, m, max(ages), np.median(ages), ok, n))

games = collections.defaultdict(list)
for r in core.rows("decisions/2026-12.jsonl"):
    if r["type"] == "decision" and "2026-12-22" <= (r.get("slate") or "") <= "2026-12-26" and r.get("published_at"):
        games[r["key"], r["slate"]].append(r)
n = seen = changed = 0
for rows in games.values():
    first = next((r for r in rows if r.get("primary")), None)
    if not first:
        continue
    n += 1
    after = [r for r in sorted(rows, key=lambda r: r["published_at"]) if first["published_at"] < r["published_at"] and when(r["published_at"]) < when(first["start"])]
    a, b = first["sides"]["home"]["market"], after[-1]["sides"]["home"]["market"] if after else None
    if a is not None and b is not None:
        seen, changed = seen + 1, changed + (round(100 * a) != round(100 * b))
print("D. The page today, Dec 22 to 26: {} graded games, {} with a later page on file before the start, and on {} of them its whole percentage was not the graded one".format(n, seen, changed))
