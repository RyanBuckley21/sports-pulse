"""Replays the proposed daily check over every league day on file. METADATA ONLY (ids, dates, presence).
A league day is judged when at least one ordinary game (not the Cup final or an All-Star game) finished on it.
  python3 replay.py REPO SCHEDULE.json"""
import collections, json, subprocess, sys
repo, S = sys.argv[1], json.load(open(sys.argv[2]))
def rows(ref, path):
    return map(json.loads, subprocess.run(["git", "-C", repo, "show", ref + ":" + path], capture_output=True, text=True, check=True).stdout.splitlines())
need = collections.defaultdict(set)
for g in S.values():
    if g["done"] and g["comp"] not in ("CC", "ALLSTAR"): need[g["sport"], g["day"]].add(g["id"])
fwd, dec, buy = collections.Counter(), collections.Counter(), collections.Counter()
for r in rows("origin/claude/forward-test-data", "live/predictions.jsonl"):
    if r["slot"] == "morning" and not r["pilot"]: fwd[r["sport"], r["slate_date"]] += 1
for r in rows("HEAD", "data/decisions/2026-12.jsonl"):
    if r["type"] == "decision" and r.get("primary"): dec[r["sport"], r["slate"]] += 1
for r in rows("HEAD", "data/line_prices.jsonl"):
    if r["type"] == "run" and not r.get("failed"): buy[r["sport"], r["capture_date"]] += 1
def check(have, exact):
    return lambda k: have[k] < len(need[k]) if exact else not have[k]
for name, have, since, exact in (("forward test, morning rows", fwd, "2026-12-22", True), ("decision record, primary rows", dec, "2026-12-22", True), ("price capture, a run row", buy, "2026-12-03", False)):
    days = sorted(k for k in need if since <= k[1] <= "2026-12-27")
    f = check(have, exact); fired = [k for k in days if f(k)]
    missed = 0
    for k in days:                       # take each day's rows away: does it speak?
        kept, have[k] = have[k], 0; missed += not f(k); have[k] = kept
    one = 0
    if exact:
        for k in days: have[k] -= 1; one += f(k); have[k] += 1
    print("%s: %d league days, %d games, fired on %s; with a day removed, silent on %d; %s" % (name, len(days), sum(len(need[k]) for k in days), fired or "none", missed, "with one game removed, fired on %d of %d" % (one, len(days)) if exact else "a day is the unit"))
