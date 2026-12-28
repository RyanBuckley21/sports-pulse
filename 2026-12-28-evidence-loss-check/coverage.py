"""Coverage of each evidence store against the leagues' own schedules. METADATA ONLY.
Reads ids, dates, times, statuses and whether a field is present. It never prints or keeps a
probability, a price, a score, a winner or a grade. From a graded row it asks one thing: is it PENDING?

  python3 coverage.py REPO SCHEDULE.json     (REPO with full history and origin/claude/forward-test-data)
"""
import collections, datetime, json, subprocess, sys, os
from zoneinfo import ZoneInfo
repo, sched = sys.argv[1], json.load(open(sys.argv[2]))
ET = ZoneInfo("America/New_York")
def rows(path, keep, ref=None):
    text = subprocess.run(["git", "-C", repo, "show", (ref or "HEAD") + ":" + path], capture_output=True, text=True, check=True).stdout
    return [{k: r[k] for k in keep if k in r} for r in map(json.loads, text.splitlines())]
def ts(s): return datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
def day(s): return ts(s).astimezone(ET).date().isoformat()
TODAY = "2026-12-28"
games = collections.defaultdict(set)
for g in sched.values(): games[g["sport"], g["day"]].add(g["id"])
def head(t): print("\n## " + t)

head("Forward test (morning = the primary record), from 2026-12-22")
P = rows("live/predictions.jsonl", ("sport", "id", "slot", "slate_date", "eligible", "pilot"), "origin/claude/forward-test-data")
R = rows("live/results.jsonl", ("key",), "origin/claude/forward-test-data"); settled = {r["key"] for r in R}
have = collections.defaultdict(set)
for p in P:
    if not p.get("pilot"): have[p["slot"], p["sport"]].add(p["id"])
for s in ("nfl", "nba", "cfb"):
    want = {g["id"]: g for g in sched.values() if g["sport"] == s and "2026-12-22" <= g["day"] <= TODAY}
    m = have["morning", s]
    fin = {i for i, g in want.items() if g["done"]}
    print(s, "scheduled", len(want), "| morning row", len(set(want) & m), "| scheduled, no morning row", sorted(set(want) - m),
          "| row, not on schedule", sorted(m - set(want)), "| late row", len(set(want) & have["late", s]),
          "| finished", len(fin), "finished without a settled row", sorted(i for i in fin & m if s + "|" + i not in settled))

head("Decision record, from its first day")
D = rows("data/decisions/2026-12.jsonl", ("type", "sport", "id", "slate", "primary", "start", "seen_at", "key", "complete", "check", "absent", "short"))
dec = [d for d in D if d["type"] == "decision"]; first = min(d["slate"] for d in dec)
start = min(day(d["seen_at"]) for d in dec); print("first capture day", start, "first slate", first)
prim = {(d["sport"], d["id"]) for d in dec if d.get("primary")}; anyrow = {(d["sport"], d["id"]) for d in dec}
res = {d["key"] for d in D if d["type"] == "result"}
n = lambda rows: dict(sorted(collections.Counter(rows).items()))
print("nfl, another id system, so by day: scheduled", n(g["day"] for g in sched.values() if g["sport"] == "nfl" and start <= g["day"] <= TODAY),
      "| primary", n(v for v, _ in {(d["slate"], d["id"]) for d in dec if d.get("primary") and d["sport"] == "nfl"}))
for s in ("nba", "cfb"):
    want = {g["id"]: g for g in sched.values() if g["sport"] == s and start <= g["day"] <= TODAY}
    print(s, "scheduled", len(want), "| any row", sum((s, i) in anyrow for i in want), "| primary", sum((s, i) in prim for i in want),
          "| no primary:", sorted((want[i]["day"], i, (s, i) in anyrow) for i in want if (s, i) not in prim))
keys = {d["key"]: d for d in dec}
print("decided for a day before today, no result:", sorted(k for k, d in keys.items() if d["slate"] < TODAY and k not in res))

head("Morning line-shop, one run row per league per game day")
L = rows("data/line_prices.jsonl", ("type", "sport", "capture_date", "captured_at", "joined", "games_unjoined", "event", "failed", "wanted", "events"))
runs = collections.defaultdict(list)
for r in L:
    if r["type"] == "run": runs[r["sport"], r["capture_date"]].append(r)
f = min(d for _, d in runs); print("first", f)
snap = {(r["sport"], str(r["event"])) for r in L if r["type"] == "snapshot" and isinstance(r.get("event"), (str, int))}
for s in ("nfl", "nba", "cfb"):
    gd = sorted(d for (x, d) in games if x == s and f <= d <= TODAY)
    print(s, "game days", len(gd), "| no run row", [d for d in gd if not runs[s, d]], "| failed run", [d for d in gd if any(r.get("failed") for r in runs[s, d])],
          "| ran, joined none", [d for d in gd if runs[s, d] and not any(r.get("joined") for r in runs[s, d])],
          "| unjoined games", sum(len(r.get("games_unjoined") or []) for d in gd for r in runs[s, d]))

head("Boost tickets, any ticket per day with an NFL, NBA or college game")
B = rows("data/boost_tickets.jsonl", ("type", "slate_date", "key", "promo_id", "kind"))
bd = {r["slate_date"] for r in B if r["type"] == "ticket"}; f = min(bd)
print("first", f, "| game days with no ticket", sorted({d for (s, d) in games if f <= d <= TODAY} - bd))

head("NBA price capture")
N = rows("data/nba_prices.jsonl", ("type", "event_id", "slate_date", "start", "captured_at", "failed_days", "priced_ids", "counted"))
f = min(day(r["captured_at"]) for r in N); print("first", f)
last = {}
runs_by = collections.defaultdict(list)
for r in N:
    if r["type"] == "price": last[r["event_id"]] = max(last.get(r["event_id"], ""), r["captured_at"])
    else:
        runs_by[day(r["captured_at"])].append(r)
        for i in r.get("priced_ids") or []: last[str(i)] = max(last.get(str(i), ""), r["captured_at"])
want = {g["id"]: g for g in sched.values() if g["sport"] == "nba" and f < g["day"] < TODAY}
print("games", len(want), "| never priced", sorted((g["day"], i) for i, g in want.items() if i not in last))
lead = {i: (ts(want[i]["start"]) - ts(last[i])).total_seconds() / 60 for i in want if i in last}
for a, b in ((f, "2026-12-06"), ("2026-12-07", TODAY)):
    v = sorted(x for i, x in lead.items() if a <= want[i]["day"] <= b)
    print(a, b, "last price before start, minutes: median %.0f, 90th %.0f, worst %.0f, n %d, over 120 min: %d" % (v[len(v)//2], v[int(.9*len(v))], v[-1], len(v), sum(x > 120 for x in v)))
print("days with fewest runs", sorted((len(v), d) for d, v in runs_by.items())[:4], "| days since 12-07 with <16:", sorted((len(v), d) for d, v in runs_by.items() if d >= "2026-12-07" and len(v) < 16))
print("runs with a failed day", sum(bool(r.get("failed_days")) for v in runs_by.values() for r in v))

head("Ledger: a row of any status per league per game day; picks still PENDING in the run that speaks")
sys.path.insert(0, repo); os.chdir(repo)
import signal_report as SR
A = [json.loads(l) for l in open("data/signal_report_history.jsonl")]
speak = SR.latest_run_rows(A)
have = {(r.get("sport") or "mlb", r["date"]) for r in A}
for s, since in (("nfl", "2026-11-10"), ("nba", "2026-11-12"), ("cfb", "2026-11-10")):
    gd = sorted(d for (x, d) in games if x == s and since <= d < TODAY)
    pend = {d: sum(r.get("verdict") == "PENDING" for r in speak.get((d, s), [])) for d in gd}
    print(s, "game days", len(gd), "| no row", [d for d in gd if (s, d) not in have], "| no_store", [d for d in gd if any(r.get("status") == "no_store" for r in speak.get((d, s), []))],
          "| pending", {d: n for d, n in pend.items() if n})

print("pending anywhere since 2026-09-01, by day:", dict(collections.Counter((d, s) for (d, s), v in speak.items() if d >= "2026-09-01" for r in v if r.get("verdict") == "PENDING")))
print("rows whose verdict is present:", sum("verdict" in r for r in A), "of", len(A))
print("ungraded college/NFL/NBA picks, any PENDING pick whose game id is graded on no date:", sorted({(r["sport"], str(r["gamePk"])) for v in speak.values() for r in v if r.get("verdict") == "PENDING" and (r.get("sport") or "mlb") != "mlb"} - {(r["sport"], str(r["gamePk"])) for v in speak.values() for r in v if r.get("sport") and r.get("verdict") in ("HIT", "MISS", "PUSH", "POSTPONED")}))

head("Picks on the committed board that never reached the ledger (backlog 82's shape)")
config = SR.load_config()
log = subprocess.run(["git", "log", "--first-parent", "--format=%H %cI", "--since=2026-11-09", "HEAD", "--", "data/insights.games.json"], capture_output=True, text=True).stdout.split("\n")
log = [l.split() for l in log if l][::-1]
espn = {}
for g in sched.values(): espn[g["sport"], g["id"]] = g
board = {}   # (sport, id, day) -> last time a pick for it was on the board before it started
drop = {}
cat = subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
import re
for sha, when in log:
    cat.stdin.write((sha + ":data/insights.games.json\n").encode()); cat.stdin.flush()
    n = int(cat.stdout.readline().split()[2]); store = json.loads(cat.stdout.read(n)); cat.stdout.read(1)
    for s in ("nfl", "nba", "cfb"):
        part = SR._sport_partition(store, s)
        th = (config["betting_signals"].get(s) or {}).get("standout_threshold", 50)
        on = {p["gamePk"]: p for p in SR.collect_picks(part, config, th, False, sport_key=s)}
        for k, e in part.items():
            board[s, k] = (when, k in on, e.get("start"), e.get("slate_date"), (e.get("away") or {}).get("abbr"), (e.get("home") or {}).get("abbr"))
graded = collections.defaultdict(set)
for r in A:
    if r.get("gamePk"): graded[r.get("sport") or "mlb", str(r["gamePk"])].add(r["date"])
for s in ("nfl", "nba", "cfb"):
    missing = []; n = 0
    for (x, k), (when, pick, st, sd, a, h) in board.items():
        if x != s or not pick: continue
        g = espn.get((s, k))
        if s != "nfl" and (g is None or not g["done"] or g["day"] >= TODAY): continue
        if s == "nfl" and k == "2026_16_NYG_DET": continue
        n += 1
        if (s, k) not in graded: missing.append((g["day"] if g else st, k, when))
    print(s, "games whose last committed board had a pick", n, "| in no ledger row", missing)
