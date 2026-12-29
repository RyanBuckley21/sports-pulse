"""Joins the frozen cards to that night's games, once, and prints every figure in the protocol.
    python3 -I grade.py OUT_DIR LOGS_2024 PICKS_2024 LOGS_2025 PICKS_2025"""
import collections, json, pathlib, sys
import numpy as np
K, DRAWS, SEED = 10, 10000, 20261229
STAT = ["pts", "reb", "ast", "fg3", "pra", "stl", "blk"]
ARMS = ["LL", "LS", "SL", "SS", "LR", "SR", "RR"]       # first letter: whose card is shown; second: how players are ordered
NAME = {"L": "lowest of three", "S": "season share", "R": "random"}
def results(data):
    """{(day, player): (club, row)}, {(day, club): usable}, ids listed as DNP"""
    row, ok, dnp, F = {}, {}, set(), data["fields"]
    for m in data["missing"]: ok[m["d"], m["h"]] = ok[m["d"], m["a"]] = False
    for g in data["games"]:
        for k in "ha":
            ok[g["d"], g[k]] = True
            for r in g["rows"][k]:
                if len(r) > 1 and r[0]: row[g["d"], r[0]] = (g[k], dict(zip(F, r)))
                elif len(r) == 1: dnp.add((g["d"], r[0], g[k]))
    return row, ok, dnp
def outcome(c, day, R):
    row, ok, dnp = R
    if not ok[day, c["club"]]: return "unresolved"
    x = row.get((day, c["id"]))
    if x is None: return "listed, did not play" if (day, c["id"], c["club"]) in dnp else "not in the box score"
    if x[0] != c["club"]: return "played for another club"
    q = [x[1][k] for k in (("pts", "reb", "ast") if c["stat"] == "pra" else (c["stat"],))]
    return "no number" if None in q else "hit" if sum(q) >= c["n"] else "miss"
share = lambda w: w[0] / w[1]
lowest = lambda c: min(share(c["l10"]), share(c["l20"]), share(c["season"]))
def arms(d, k=K):
    """{arm: [(card, weight)]} for one night, clean players only. Random orders are exact expectations, not one draw."""
    by = {(c["id"], c["stat"]): c for c in d["cards"]}; L = [by[tuple(x)] for x in d["lowest"]]; S = [by[tuple(x)] for x in d["season"]]
    L = [c for c in L if not c["why"]]; S = [c for c in S if not c["why"]]; fl = {c["id"]: c for c in L}; fs = {c["id"]: c for c in S}; n = len(L)
    frac = lambda c, w: w[0] * 10**9 // w[1]
    end = lambda c: (-c["season"][1], int(c["id"]), STAT.index(c["stat"]))
    ks = lambda c: (-frac(c, c["season"]),) + end(c)
    kl = lambda c: (-min(frac(c, c[w]) for w in ("l10", "l20", "season")),) + ks(c)
    assert [c["id"] for c in sorted(L, key=kl)] == [c["id"] for c in L] and [c["id"] for c in sorted(S, key=ks)] == [c["id"] for c in S], "the order is not the frozen one"
    each = collections.defaultdict(list)
    for c in d["cards"]:
        if not c["why"]: each[c["id"]].append(c)
    q = min(1, k / n) if n else 0
    return n, dict(LL=[(c, 1) for c in L[:k]], LS=[(c, 1) for c in sorted(L, key=ks)[:k]], SL=[(c, 1) for c in sorted(S, key=kl)[:k]], SS=[(c, 1) for c in S[:k]],
                   LR=[(c, q) for c in L], SR=[(c, q) for c in S], RR=[(c, q / len(v)) for v in each.values() for c in v]), (L, S, fl, fs)
class Tab:
    """hits and appearances by night and by player, for each arm"""
    def __init__(s): s.r = []
    def add(s, yr, day, arm, c, w, o): s.r.append((yr, day, arm, c["id"], w, o, share(c["season"]), lowest(c)))
    def rate(s, arm, yr=None):
        x = [r for r in s.r if r[2] == arm and yr in (None, r[0]) and r[5] in ("hit", "miss")]; w = sum(r[4] for r in x)
        return dict(rate=sum(r[4] for r in x if r[5] == "hit") / w, n=w, season=sum(r[4] * r[6] for r in x) / w, low=sum(r[4] * r[7] for r in x) / w) if w else None
    def out(s, arm, yr=None):
        c = collections.Counter()
        for r in s.r:
            if r[2] == arm and yr in (None, r[0]): c[r[5]] += r[4]
        return c
    def range(s, f, need, yr=None):
        """the widest of two 95% ranges: whole nights drawn again, and whole players drawn again. `f` takes {arm: (hits, n, shown)}"""
        lo, hi = [], []
        for unit in ((0, 1), (3,)):
            keys, M = {}, []
            for r in s.r:
                if r[2] in need and yr in (None, r[0]) and r[5] in ("hit", "miss"): M.append((keys.setdefault(tuple(r[i] for i in unit), len(keys)), need.index(r[2]), r[4] * (r[5] == "hit"), r[4], r[4] * r[6]))
            A = np.zeros((len(keys), len(need), 3))
            for i, a, h, n, sh in M: A[i, a] += (h, n, sh)
            g = np.random.default_rng(SEED); v = []
            for _ in range(DRAWS // 500):
                w = g.multinomial(len(A), np.full(len(A), 1 / len(A)), 500); T = np.einsum("bi,iak->bak", w, A); v.append(f({a: T[:, j].T for j, a in enumerate(need)}))
            a, b = np.percentile(np.concatenate(v), [2.5, 97.5]); lo.append(a); hi.append(b)
        return min(lo), max(hi)
gap = lambda a, b: lambda T: 100 * (T[a][0] / T[a][1] - T[b][0] / T[b][1])
over = lambda a: lambda T: 100 * (T[a][2] / T[a][1] - T[a][0] / T[a][1])
one = lambda a: lambda T: 100 * T[a][0] / T[a][1]
def diff(t, a, b, yr=None): return 100 * (t.rate(a, yr)["rate"] - t.rate(b, yr)["rate"])
def fmt(x, r): return f"{x:+.1f} [{r[0]:+.1f}, {r[1]:+.1f}]"
def study(P, R, level, view, k=K, use=ARMS):
    t, nights = Tab(), []
    for yr in P:
        for d in P[yr]:
            if (d["level"], d["view"]) != (level, view): continue
            n, A, x = arms(d, k); nights.append((yr, d["day"], n, x, d))
            if n > k:
                for a in use:
                    for c, w in A[a]: t.add(yr, d["day"], a, c, w, outcome(c, d["day"], R[yr]))
    return t, nights
def main(out, files):
    P, R = {}, {}
    for logs, picks in zip(files[::2], files[1::2]):
        data = json.load(open(logs)); yr = data["season"]; R[yr] = results(data); P[yr] = [json.loads(l) for l in open(picks)]
    say, res = [], {}; p = lambda *a: say.append(" ".join(str(x) for x in a)); yrs = list(P); lab = lambda y: "both" if y is None else f"{y-1}-{y%100}"
    t, N = study(P, R, "over", "all")
    p("PRIMARY: 'Over half', all statistics, top 10 clean players, one card each\n")
    for y in yrs + [None]:
        q = [n for n in N if y in (None, n[0])]; m = [n[2] for n in q]
        p(f"{lab(y):8s} nights {len(q)}; no candidate {sum(x == 0 for x in m)}; 1 to 10 {sum(0 < x <= K for x in m)}; over 10 (used) {sum(x > K for x in m)}; median clean players on those {np.median([x for x in m if x > K]):.0f}")
    p("\nCleared next game, among appearances (%)"); p(f"{'card / order':34s}" + "".join(f"{lab(y):>9s}" for y in yrs + [None]) + f"{'95% range':>16s}{'shown season':>14s}{'shown lowest':>14s}{'rows':>8s}")
    for a in ARMS:
        r = t.rate(a); g = t.range(one(a), [a]); p(f"{NAME[a[0]] + ' / ' + NAME[a[1]]:34s}" + "".join(f"{100 * t.rate(a, y)['rate']:9.1f}" for y in yrs + [None]) + f"{f'[{g[0]:.1f}, {g[1]:.1f}]':>16s}{100 * r['season']:14.1f}{100 * r['low']:14.1f}{r['n']:8.0f}")
    p("\nDifferences in points [widest 95% range]"); D = {}
    for key, a, b in (("total: lowest rule minus season rule", "LL", "SS"), ("order only, lowest cards", "LL", "LS"), ("order only, season cards", "SL", "SS"), ("card only, lowest order", "LL", "SL"), ("card only, season order", "LS", "SS"),
                      ("lowest order minus random, lowest cards", "LL", "LR"), ("season order minus random, season cards", "SS", "SR"), ("lowest card minus random card, random order", "LR", "RR"), ("season card minus random card, random order", "SR", "RR"), ("whole lowest rule minus all random", "LL", "RR"), ("whole season rule minus all random", "SS", "RR")):
        e = [diff(t, a, b, y) for y in yrs]; D[a + b] = (diff(t, a, b), t.range(gap(a, b), [a, b]), e)
        p(f"{key:46s}" + "  ".join(f"{lab(y)} {fmt(x, t.range(gap(a, b), [a, b], y))}" for y, x in zip(yrs, e)) + f"  both {fmt(*D[a + b][:2])}")
    p("\nSeason share shown minus what happened")
    O = {a: (100 * (t.rate(a)["season"] - t.rate(a)["rate"]), t.range(over(a), [a])) for a in ("LL", "SS", "LR", "SR")}
    for a in O: p(f"{NAME[a[0]] + ' / ' + NAME[a[1]]:34s} {fmt(*O[a])}   by season " + ", ".join(f"{100 * (t.rate(a, y)['season'] - t.rate(a, y)['rate']):+.1f}" for y in yrs))
    p("\nDid not count as an appearance (rows, and % of rows)")
    for a in ("LL", "SS", "RR"):
        c = t.out(a); n = sum(c.values()); p(f"{NAME[a[0]] + ' / ' + NAME[a[1]]:34s}" + "; ".join(f"{k} {c[k]:.0f} ({100 * c[k] / n:.1f}%)" for k in ("listed, did not play", "not in the box score", "played for another club", "no number", "unresolved")))
    p("\nHow often the two rules differ, nights over 10")
    for y in yrs + [None]:
        q = [n for n in N if n[2] > K and y in (None, n[0])]; same, who, top, feat = [], [], [], []
        for _, _, n, (L, S, fl, fs), _ in q:
            f = lambda l: {(c["id"], c["stat"]) for c in l[:K]}; same.append(len(f(L) & f(S))); who.append(len({c["id"] for c in L[:K]} & {c["id"] for c in S[:K]})); top.append(f(L[:1]) == f(S[:1])); feat.append(np.mean([fl[i]["stat"] != fs[i]["stat"] for i in fl]))
        p(f"{lab(y):8s} same rows in the top 10: mean {np.mean(same):.1f}; same players {np.mean(who):.1f}; nights with 3 or more rows different {100 * np.mean([10 - x >= 3 for x in same]):.0f}%; identical top 10 set {100 * np.mean([x == K for x in same]):.0f}%; same first row {100 * np.mean(top):.0f}%; players shown with another statistic {100 * np.mean(feat):.0f}%")
    p("\nCheck first (all such players' cards, lowest rule)"); cf = Tab(); why = collections.Counter()
    for yr, day, n, x, d in N:
        by = {(c["id"], c["stat"]): c for c in d["cards"]}
        for i in d["lowest"]:
            c = by[tuple(i)]
            if c["why"]: cf.add(yr, day, "C", c, 1, outcome(c, day, R[yr])); why.update(c["why"])
    if cf.r: c = cf.out("C"); n = sum(c.values()); r = cf.rate("C"); p(f"rows {n}; appeared {100 * (c['hit'] + c['miss']) / n:.0f}%; cleared among appearances {100 * r['rate']:.1f}%, season share shown {100 * r['season']:.1f}%; reasons {dict(why)}")
    left = collections.Counter()
    for *_, d in N: left.update(d["left"])
    p("Player-nights left out:", dict(left))
    p("\nTop 10 by statistic (rows, cleared %, season share shown %), both seasons")
    for a in ("LL", "SS"):
        z = collections.defaultdict(list)
        for yr, day, n, x, d in N:
            if n > K:
                for c, _ in arms(d)[1][a]:
                    o = outcome(c, day, R[yr])
                    if o in ("hit", "miss"): z[c["stat"]].append((o == "hit", share(c["season"])))
        p(f"{NAME[a[0]]:16s}" + "; ".join(f"{s} {len(z[s])}, {100 * np.mean([v[0] for v in z[s]]):.0f}, {100 * np.mean([v[1] for v in z[s]]):.0f}" for s in STAT if z[s]))
    p("\nSECONDARY, described only")
    lv = {"over": t}
    for level, view, k in [("over", "all", 5), ("most", "all", K), ("under", "all", K)] + [("over", s, K) for s in STAT]:
        u, M = study(P, R, level, view, k, ["LL", "SS", "LR"]); used = sum(n[2] > k for n in M)
        if view == "all" and k == K: lv[level] = u
        if not used: p(f"{level:6s}{view:5s} top {k}: no night with enough players"); continue
        a, b, c = (u.rate(x) for x in ("LL", "SS", "LR"))
        p(f"{level:6s}{view:5s} top {k:2d}: nights {used:3d}; lowest {100 * a['rate']:.1f} (season share shown {100 * a['season']:.1f}); season {100 * b['rate']:.1f} (shown {100 * b['season']:.1f}); random order {100 * c['rate']:.1f}; lowest - season {fmt(diff(u, 'LL', 'SS'), u.range(gap('LL', 'SS'), ['LL', 'SS']))}")
    # ---- the frozen decisions
    d, r, e = D["LLSS"]; keep = d >= 1 and r[0] > 0 and min(e) > 0; W = "LL" if keep else "SS"; dr = D["LLLR" if keep else "SSSR"]; ranked = dr[1][0] > 0 and min(dr[2]) > 0
    o = O[W]; lab4 = {l: [lv[l].rate(W)["rate"]] + [lv[l].rate(W, y)["rate"] for y in yrs] for l in lv}; band = dict(most=(.7, .85), over=(.5, .7), under=(.3, .5))
    p("\nTHE FROZEN DECISIONS")
    p(f"1. Weakest window: {'KEEP' if keep else 'DROP, use season share'} ({fmt(d, r)}; seasons {e[0]:+.1f}, {e[1]:+.1f}; needs +1.0, a range above zero, and both seasons above zero)")
    p(f"2. Rank numbers: {'KEEP' if ranked else 'DROP, list by game'} (chosen order minus random order {fmt(*dr[:2])}; seasons {dr[2][0]:+.1f}, {dr[2][1]:+.1f})")
    p(f"3. Say how much the shown share overstates: {'YES' if o[0] > 3 else 'NO'} ({fmt(*o)}; limit 3.0)")
    for l in lab4: p(f"4. Level '{l}': {'HOLDS' if min(lab4[l]) >= band[l][0] else 'FAILS'} (cleared {', '.join(f'{100 * x:.1f}%' for x in lab4[l])}; floor {100 * band[l][0]:.0f}%)")
    text = "\n".join(say) + "\n"; o = pathlib.Path(out); (o / "results.txt").write_text(text)
    with open(o / "nights.csv", "w") as f:                 # totals only: no player and no statistic
        f.write("season,night,clean_players,arm,rows,appeared,cleared\n"); z = collections.defaultdict(lambda: [0, 0, 0]); pool = {(y, x): n for y, x, n, *_ in N}
        for yr, day, arm, _, w, oc, *_ in t.r: v = z[yr, day, arm]; v[0] += w; v[1] += w * (oc in ("hit", "miss")); v[2] += w * (oc == "hit")
        for (yr, day, arm), v in sorted(z.items()): f.write(f"{yr},{day},{pool[yr, day]},{arm},{v[0]:.4f},{v[1]:.4f},{v[2]:.4f}\n")
    print(text); return t, N, D
if __name__ == "__main__": main(sys.argv[1], sys.argv[2:])
