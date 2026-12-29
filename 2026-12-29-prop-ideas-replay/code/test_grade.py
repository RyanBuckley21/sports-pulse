"""The grader against answers worked out another way, on the made-up seasons."""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np, grade as G
W = pathlib.Path(sys.argv[1]); P, R = {}, {}
for y in (2024, 2025): R[y] = G.results(json.load(open(W / f"{y}.json"))); P[y] = [json.loads(l) for l in open(W / f"{y}.jsonl")]
t, N = G.study(P, R, "over", "all"); n = 0
def ok(w, c):
    global n; assert c, w; n += 1; print("ok ", w)
# Random orders: the exact expectation against 400 real shuffles a night.
g = np.random.default_rng(1); h = a = 0
for yr, day, k, x, d in N:
    if k <= 10: continue
    L = x[0]
    for _ in range(400):
        for i in g.permutation(k)[:10]:
            o = G.outcome(L[i], day, R[yr]); h += o == "hit"; a += o in ("hit", "miss")
ok(f"random order: expected {100 * t.rate('LR')['rate']:.2f}%, shuffled {100 * h / a:.2f}%", abs(t.rate("LR")["rate"] - h / a) < .002)
w = {a: [sum(z for _, z in G.arms(d)[1][a]) for *_, k, x, d in N if k > 10] for a in G.ARMS}
ok("every arm shows exactly ten rows a night", all(abs(v - 10) < 1e-9 for q in w.values() for v in q))
for a in ("LL", "SS", "LS", "SL"): assert all(len({c["id"] for c, _ in G.arms(d)[1][a]}) == 10 for *_, k, x, d in N if k > 10)
ok("ten different players in each", True)
e = G.diff(t, "LL", "LS") + G.diff(t, "LS", "SS"); ok("order effect plus card effect is the total", abs(e - G.diff(t, "LL", "SS")) < 1e-9)
kinds = {r[5] for r in t.r}; ok(f"every kind of nonappearance is met: {sorted(kinds)}", {"hit", "miss", "listed, did not play", "not in the box score", "unresolved"} <= kinds)
c = dict(id="1", club="A", stat="pra", n=30); row = lambda *v: dict(zip(["id", "started", "min", "pts", "reb", "ast", "fg3", "stl", "blk"], v))
say = lambda r, ok_=True, dnp=(): G.outcome(c, "d", (({("d", "1"): r} if r else {}), {("d", "A"): ok_}, set(dnp)))
ok("exactly 30 clears 30+, 29 does not, a missing assist is no number", [say(("A", row("1", 1, 30, 20, 5, a, 1, 1, 1))) for a in (5, 4, None)] == ["hit", "miss", "no number"])
ok("another club, listed DNP, absent and unreadable are kept apart", [say(("B", row("1", 1, 30, 40, 9, 9, 1, 1, 1))), say(None, dnp=[("d", "1", "A")]), say(None), say(None, False)] == ["played for another club", "listed, did not play", "not in the box score", "unresolved"])
# A planted gain: half the misses of the lowest rule's own rows become hits.
u = G.Tab(); g = np.random.default_rng(2)
for r in t.r: u.r.append(r[:5] + ("hit" if r[2] == "LL" and r[5] == "miss" and g.random() < .5 else r[5],) + r[6:])
q = u.range(G.gap("LL", "SS"), ["LL", "SS"]); ok(f"a planted gain is found: {G.diff(u, 'LL', 'SS'):+.1f} [{q[0]:+.1f}, {q[1]:+.1f}]", q[0] > 1)
print(n, "checks passed")
