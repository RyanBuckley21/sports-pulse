"""Written after the run, to check it and not to add to it: the two whole rules worked out again from the converted logs
alone, sharing no code with player-logs.js, rule.js, pick.js or grade.py. Must land on the published totals.
    python3 -I verify.py LOGS_2024 LOGS_2025"""
import collections, json, sys
from fractions import Fraction as Fr
LAD = dict(pts=range(15, 41, 5), reb=range(6, 15, 2), ast=range(4, 13, 2), fg3=range(2, 7), pra=range(20, 51, 5), stl=(2, 3), blk=(2, 3)); ST = list(LAD)
F = dict(min=2, pts=3, reb=4, ast=5, fg3=6, stl=7, blk=8)
val = lambda r, s: r[3] + r[4] + r[5] if s == "pra" else r[F[s]]                  # no number is missing in these two files
tot = collections.defaultdict(lambda: [0, 0])
for f in sys.argv[1:]:
    d = json.load(open(f)); assert not d["missing"]; days = collections.defaultdict(list)
    for g in d["games"]: days[g["d"]].append(g)
    played, club, idle = collections.defaultdict(list), {}, {}                     # idle: his club's games since he last played
    for day in sorted(days):
        now = {g[k]: {r[0]: r for r in g["rows"][k]} for g in days[day] for k in "ha"}; pool = {}
        for p, c in club.items():
            q = played[p]
            if c not in now or sum(x[0] == c for x in q) < 15 or sum(x[1][2] >= 20 for x in q[-10:]) < 7 or idle[p]: continue
            s5, s10, m5 = sum(x[1][1] for x in q[-5:]), sum(x[1][1] for x in q[-15:-5]), sum(x[1][2] >= 20 for x in q[-5:])
            if s5 <= 1 and s10 >= 8 or s5 >= 4 and s10 <= 2 or m5 <= 3: continue
            for s in ST:
                for n in reversed(LAD[s]):
                    w = [Fr(sum(val(x[1], s) >= n for x in q[-k:]), len(q[-k:])) for k in (10, 20, len(q))]
                    if Fr(1, 2) <= w[2] < Fr(7, 10):
                        if min(w) >= Fr(1, 2): pool.setdefault(p, []).append((min(w), w[2], len(q), -int(p), -ST.index(s), s, n))
                        break
        if len(pool) > 10:
            for arm, key in (("lowest", lambda c: c[:5]), ("season", lambda c: c[1:5])):
                for c in sorted((max(v, key=key) for v in pool.values()), key=key, reverse=True)[:10]:
                    r = now[club[str(-c[3])]].get(str(-c[3]))
                    if r and len(r) > 1: tot[arm][0] += val(r, c[5]) >= c[6]; tot[arm][1] += 1
        for c, rows in now.items():
            for p, r in rows.items():
                if club.get(p) != c: club[p] = c; idle.setdefault(p, 0)
                if len(r) > 1: played[p].append((c, r)); idle[p] = 0
                else: idle[p] += 1
            for p in club:
                if club[p] == c and p not in rows: idle[p] += 1
for a, (h, n) in tot.items(): print(f"{a}: {h} of {n} cleared, {100 * h / n:.1f}%")
