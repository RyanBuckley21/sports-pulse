"""Everything in PROTOCOL.md except the 14 scenarios. Prints the tables, writes ../evidence/per_offer.csv."""
import collections, csv, math, os, random
import numpy as np
import core
from core import Board, expit, interval, logit

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "evidence")
pct = lambda x: "   -  " if x is None else "{:+.2f}".format(100 * x)


def line(name, r):
    print("  {:<34} {} pts [{}, {}]  p {}  clusters {}".format(name, pct(r["mean"]), pct(r["lo"]), pct(r["hi"]),
          "-" if r["p"] is None else "{:.3f}".format(r["p"]), r["n"]))


def halves():
    s = list(core.SURVEY); random.Random(core.SEED).shuffle(s)
    return s[:4], s[4:]


def prepare(games, later=None):
    A, B = halves()
    for g in games:
        for k, h in (("HA", A), ("HB", B)):
            v = [g["survey"][b] for b in h if b in g["survey"]]
            g[k] = sum(v) / len(v) if v else None
        if later is not None:
            c = later.get((g["sport"], g["id"]))
            # it has to be LATER than the morning price, by an hour or more
            g["LATE"] = c[0] if c and (c[1] - core.when(g["captured"])).total_seconds() >= 3600 else None


def picks(b, offer, sources):
    """{picker: ticket or None}. None is a pass: the picker's own claim is nothing or less."""
    out, raw = {}, {}
    for s in sources:
        r = b.rank(offer, s)
        if not r or r[0][0] < -5:
            return None, None
        raw[s] = r[0]
        out[s] = r[0] if r[0][0] > 0 else None
    out["VETO"] = out["DK"] if out["DK"] and b.value(out["DK"], "PIN") > 0 else None
    near = sorted({b.of[k] for t in b.rank(offer, "DK", 5) for k in t[1]})
    sub = [g["PIN"] if i in near else None for i, g in enumerate(b.games)]
    t = b.rank(offer, sub)[0]
    out["SHORT"] = t if t[0] > 0 else None
    raw["games typed"] = len(near), len(raw["DK"][1]), len(b.games)
    return out, raw


def gains(days, offers, judge, sources=("DK", "PIN", "DK-power", "MIX", "FD", "HA", "HB"), judge_of=None):
    """rows: one per board and offer, with every picker's value under the judge (a pass is 0)."""
    rows = []
    for day, games in days.items():
        if any(g.get(judge) is None for g in games):
            games = [g for g in games if g.get(judge) is not None]
        if not games:
            continue
        b = Board(games)
        for o in offers:
            t, raw = picks(b, o, [s for s in sources if all(g.get(s) is not None for g in games)])
            if t is None:
                continue
            row = dict(day=day, offer=o, board=b, tickets=t, raw=raw)
            row["v"] = {k: 0.0 if x is None else b.value(x, judge) for k, x in t.items()}
            rows.append(row)
    return rows


def by_day(rows, f, cluster=lambda d: d):
    c = collections.defaultdict(list)
    for r in rows:
        x = f(r)
        if x is not None:
            c[cluster(r["day"])].append(x)
    return [sum(v) / len(v) for v in c.values()]


def compare(rows, title, cluster=lambda d: d, names=("PIN", "SHORT", "VETO", "MIX", "FD", "DK-power")):
    print(title, "| boards", len({r["day"] for r in rows}), "offers", len(rows))
    out = {}
    for n in names:
        if all(n in r["v"] for r in rows):
            out[n] = interval(by_day(rows, lambda r: r["v"][n] - r["v"]["DK"], cluster))
            line(n + " minus DK", out[n])
    print("  DK's own average {} pts".format(pct(interval(by_day(rows, lambda r: r["v"]["DK"], cluster))["mean"])))
    return out


def changed(rows, a, b):
    k = [r for r in rows if a in r["raw"] and b in r["raw"]]
    return sum(r["board"].names(r["raw"][a]) != r["board"].names(r["raw"][b]) for r in k), len(k)


def ll(p, y):
    return -math.log(p if y else 1 - p)


def main():
    os.makedirs(OUT, exist_ok=True)
    later, res = core.later_prices(), core.results()
    days = core.same_day()
    for g in days.values():
        prepare(g, later)
    full = {d: g for d, g in days.items() if all("C" in x for x in g)}
    n = sum(map(len, days.values()))
    print("SAME-DAY boards", len(days), "games", n, collections.Counter(g["sport"] for v in days.values() for g in v))
    print("  with the eight books:", len(full), "boards", sum(map(len, full.values())), "games")
    lag = sorted(later[(g["sport"], g["id"])][2] for v in days.values() for g in v if g.get("LATE") is not None)
    print("  with a later DraftKings price: {} games, median {:.1f} h before the start, 90% within {:.1f} h".format(len(lag), lag[len(lag) // 2], lag[int(.9 * len(lag))]))
    gap = [abs(g["PIN"] - g["DK"]) for v in days.values() for g in v]
    print("  |Pinnacle - DraftKings| no-vig: mean {:.2f} pts, 90th percentile {:.2f}".format(100 * np.mean(gap), 100 * np.quantile(gap, .9)))

    print("\n1. HOW OFTEN THE TICKET CHANGES (reference offers)")
    ref = gains(full, core.REFERENCE, "C")
    allref = gains(days, core.REFERENCE, "PIN", ("DK", "PIN"))
    for t, rows, a, b in (("PIN vs DK, all boards", allref, "DK", "PIN"), ("PIN vs DK", ref, "DK", "PIN"), ("FD vs DK", ref, "DK", "FD"),
                          ("half of the books vs the other half", ref, "HA", "HB"), ("DK-power vs DK", ref, "DK", "DK-power")):
        print("  {:<38} {} of {}".format(t, *changed(rows, a, b)))
    uniq = lambda rows, s: len({(r["day"], r["board"].names(r["raw"][s])) for r in rows})
    print("  distinct tickets behind {} offers on {} boards: DK {}, PIN {}".format(len(ref), len(full), uniq(ref, "DK"), uniq(ref, "PIN")))

    print("\n2. VALUE UNDER A JUDGE THAT IS NEITHER (points per $1; a pass is 0)")
    main_ = compare(ref, "MAIN reference offers, judge = eight books")
    fd = gains(full, core.REFERENCE, "C7")
    line("FD minus DK, FanDuel out of judge", interval(by_day(fd, lambda r: r["v"]["FD"] - r["v"]["DK"])))
    late = gains(days, core.REFERENCE, "LATE", ("DK", "PIN", "DK-power", "MIX"))
    compare(late, "reference offers, judge = DraftKings' later price, all boards")
    compare(gains(full, core.REFERENCE, "LATE"), "  the same on the boards of the main comparison")
    compare(gains(full, core.REFERENCE, "PIN"), "CIRCULAR, for contrast: judge = Pinnacle itself")
    k = [r["raw"]["games typed"] for r in ref]
    print("  games to look up: DK's ticket {:.1f}, SHORT {:.1f}, the whole board {:.1f}".format(*[np.mean([x[i] for x in k]) for i in (1, 0, 2)]))
    if main_["PIN"]["mean"] <= 0:
        print("  the full board shows no gain, so there is no share of it for SHORT or VETO to keep")
    print("  where PIN's gain comes from (same boards):")
    for o in core.REFERENCE:
        line(o["id"], interval(by_day([r for r in ref if r["offer"] is o], lambda r: r["v"]["PIN"] - r["v"]["DK"])))
    loo = by_day(ref, lambda r: r["v"]["PIN"] - r["v"]["DK"])
    print("  leaving out one day at a time: {} to {}".format(*map(pct, (min((sum(loo) - x) / (len(loo) - 1) for x in loo), max((sum(loo) - x) / (len(loo) - 1) for x in loo)))))

    print("\n2b. ADDED AFTER SEEING PIN COME OUT WORSE (not in the protocol): is it a fault, or the judge?")
    G = [g for v in full.values() for g in v]
    far = lambda a, b: 100 * np.mean([abs(g[a] - g[b]) for g in G])
    print("  average distance, points: DK to eight books {:.2f}, PIN to eight books {:.2f}, DK to PIN {:.2f}, one half of the books to the other {:.2f}".format(far("DK", "C"), far("PIN", "C"), far("DK", "PIN"), far("HA", "HB")))
    x, y = (np.array([g[k] - g["DK"] for g in G]) for k in ("PIN", "C"))
    print("  of each point Pinnacle stands away from DraftKings, the eight books back {:.2f} (correlation {:.2f}, {} games)".format(np.polyfit(x, y, 1)[0], np.corrcoef(x, y)[0, 1], len(G)))
    L = [g for v in days.values() for g in v if g.get("LATE") is not None]
    x, z = np.array([g["PIN"] - g["DK"] for g in L]), np.array([g["LATE"] - g["DK"] for g in L])
    print("  DraftKings' own move to the start: spread {:.2f} pts a game, correlation with Pinnacle's gap {:+.2f} ({} games)".format(100 * z.std(), np.corrcoef(x, z)[0, 1], len(L)))
    D = np.array([d for d, v in days.items() for g in v if g.get("LATE") is not None])
    keys, rng = sorted(set(D)), np.random.default_rng(core.SEED)
    at = {k: np.flatnonzero(D == k) for k in keys}
    sl = lambda i: np.polyfit(x[i], z[i], 1)[0]
    boot = [sl(np.concatenate([at[keys[j]] for j in rng.integers(0, len(keys), len(keys))])) for _ in range(4000)]
    print("  share of Pinnacle's gap that DraftKings' price later moves: {:+.2f} [{:+.2f}, {:+.2f}] over {} days".format(sl(np.arange(len(x))), *np.quantile(boot, [.025, .975]), len(keys)))
    dl = collections.defaultdict(list)
    for r in late:
        dl[r["day"]].append(r["v"]["PIN"] - r["v"]["DK"])
    m = sorted(sum(v) / len(v) for v in dl.values())
    print("  PIN minus DK at the later price, by day: median {}, two worst days {}, average without them {}, days above zero {} below {} level {}".format(
          pct(m[len(m) // 2]), " and ".join(map(pct, m[:2])), pct(sum(m[2:]) / len(m[2:])), sum(a > 1e-9 for a in m), sum(a < -1e-9 for a in m), sum(abs(a) <= 1e-9 for a in m)))
    for g in G:
        for w in range(0, 101, 5):
            g["W%d" % w] = (w * g["PIN"] + (100 - w) * g["C"]) / 100
    for title, offers in (("reference", core.REFERENCE), ("grid", core.GRID)):
        base = gains(full, offers, "C", ("DK", "PIN"))
        def under(k, s="PIN"):
            z = lambda r, n: 0.0 if r["tickets"][n] is None else r["board"].value(r["tickets"][n], k)
            return interval(by_day(base, lambda r: z(r, s) - z(r, "DK")))
        curve = {w: under("W%d" % w) for w in range(0, 101, 5)}
        print("  {}: PIN minus DK if the true chance lies this far from the eight books toward Pinnacle: {}".format(title, ", ".join("{}% {}".format(w, pct(curve[w]["mean"])) for w in (0, 25, 50, 75, 100))))
        print("    breaks even near {}%; at 100% (Pinnacle exactly right) [{}, {}], and SHORT is worth {}, VETO {}".format(next((w for w in curve if curve[w]["mean"] > 0), None),
              pct(curve[100]["lo"]), pct(curve[100]["hi"]), pct(under("PIN", "SHORT")["mean"]), pct(under("PIN", "VETO")["mean"])))

    print("\n3. WHAT A PICKER CLAIMS FOR ITS OWN TICKET, LESS WHAT THE JUDGE SAYS")
    for s in ("DK", "PIN", "FD", "MIX"):
        line(s + " claim minus eight books", interval(by_day(ref, lambda r: r["raw"][s][0] - r["board"].value(r["raw"][s], "C"))))
    for s in ("DK", "PIN"):
        line(s + " claim minus DK later price", interval(by_day(late, lambda r: r["raw"][s][0] - r["board"].value(r["raw"][s], "LATE"))))

    print("\n4. REALISTIC OFFERS, $25 stake (value in points per $1, judge = eight books)")
    grid = gains(full, core.GRID, "C")
    compare(grid, "whole grid ({} offers a day)".format(len(core.GRID)))
    compare(gains(days, core.GRID, "LATE", ("DK", "PIN", "DK-power", "MIX")), "whole grid, judge = DraftKings' later price")
    print("  {:<28}{:>6}{:>9}{:>9}{:>9}{:>9}{:>9}{:>8}{:>10}{:>10}".format("group", "n", "DK", "PIN-DK", "SHORT-DK", "VETO-DK", "FD-DK", "changed", "DK bad", "DK bad-2"))
    def group(name, rows):
        d = lambda k: np.mean(by_day(rows, lambda r: r["v"][k] - (r["v"]["DK"] if k != "DK" else 0)))
        c = changed(rows, "DK", "PIN")
        # tickets DK would name (its claim is positive) that the judge puts at nothing or less
        took = [r for r in rows if r["tickets"]["DK"]]
        bad = sum(r["v"]["DK"] <= 0 for r in took)
        bad2 = sum(r["board"].value(r["tickets"]["DK"], "C", .02) <= 0 for r in took)
        print("  {:<28}{:>6}{:>9}{:>9}{:>9}{:>9}{:>9}{:>8.0%}{:>10}{:>10}".format(name, len(rows), pct(d("DK")), pct(d("PIN")), pct(d("SHORT")), pct(d("VETO")), pct(d("FD")),
              c[0] / c[1], "{}/{}".format(bad, len(took)), "{}/{}".format(bad2, len(took))))
    for key, f in (("boost", lambda o: "{:.0f}% boost".format(100 * o["boost"])), ("legs", lambda o: o["structure"]), ("limit", lambda o: "no limit" if o["limit"] is None else "adds at most ${:.0f}".format(o["limit"]))):
        for name in dict.fromkeys(f(o) for o in core.GRID):
            group(name, [r for r in grid if f(r["offer"]) == name])
    group("reference offers", ref)

    print("  take-or-pass, every offer in the grid:")
    for s in ("DK", "PIN"):
        t = [(r["raw"][s][0] > 0, r["board"].value(r["raw"][s], "C") > 0) for r in grid]
        print("   {}'s ticket: takes and judge agrees {}, takes and judge says no {}, passes and judge would take {}, both pass {}".format(s, *[sum(x == y for x in t) for y in ((True, True), (True, False), (False, True), (False, False))]))
    for title, rows in (("reference offers", ref), ("grid", grid)):
        read = lambda r, k: "neg" if r["board"].value(r["raw"]["DK"], k) <= 0 else "fragile" if r["board"].value(r["raw"]["DK"], k, .02) <= 0 else "positive"
        print("   {}: the calculator's reading of DK's own ticket (positive / gone with the allowance / negative) is the same from DK as from Pinnacle on {} of {}, from Pinnacle as from the eight books on {}, from DK as from the eight books on {}".format(
              title, *[f for f in (sum(read(r, "DK") == read(r, "PIN") for r in rows), len(rows), sum(read(r, "PIN") == read(r, "C") for r in rows), sum(read(r, "DK") == read(r, "C") for r in rows))]))
    v = [r for r in grid if r["tickets"]["DK"] and not r["tickets"]["VETO"]]
    print("   VETO stops {} of DK's {} tickets; the judge agrees on {}".format(len(v), sum(r["tickets"]["DK"] is not None for r in grid), sum(r["v"]["DK"] <= 0 for r in v)))

    print("\n5. NFL WEEK BOARDS (prices only; the same games return each morning)")
    weeks = core.nfl_week()
    for g in weeks.values():
        prepare(g)
    last, carry, pairs = {}, {}, []
    for (day, w), games in weeks.items():
        ok = []
        for g in games:
            old = last.get(g["id"])
            if old is not None and (core.when(g["captured"]) - old[1]).total_seconds() < 30 * 3600:
                g["CARRY"] = expit(logit(g["DK"]) + old[0]); ok.append(g)
                pairs.append((w, old[0], logit(g["PIN"]) - logit(g["DK"]), g))
        for g in games:
            last[g["id"]] = (logit(g["PIN"]) - logit(g["DK"]), core.when(g["captured"]))
        ok = [g for g in ok if "C" in g]
        if len(ok) >= 6:
            carry[(day, w)] = ok
    wk = lambda d: d[1]
    nf = gains({k: v for k, v in weeks.items() if all("C" in g for g in v)}, core.REFERENCE, "C")
    compare(nf, "NFL week boards, clusters are weeks", wk)
    x, y = np.array([p[1] for p in pairs]), np.array([p[2] for p in pairs])
    print("  yesterday's gap against today's, {} game-days, {} games: correlation {:.2f}".format(len(pairs), len({p[3]["id"] for p in pairs}), np.corrcoef(x, y)[0, 1]))
    e = lambda f: 100 * np.mean([abs(f(p[3]) - p[3]["PIN"]) for p in pairs])
    print("  average distance from today's Pinnacle: DK {:.2f} pts, carried {:.2f} pts".format(e(lambda g: g["DK"]), e(lambda g: g["CARRY"])))
    ca = gains(carry, core.REFERENCE, "C", ("DK", "PIN", "CARRY", "DK-power", "MIX", "FD"))
    compare(ca, "boards with a price the morning before", wk, ("PIN", "CARRY", "SHORT", "VETO", "FD"))
    print("  mornings where the average is above zero: PIN {}, CARRY {} of {}".format(*[sum(v > 0 for v in by_day(ca, lambda r: r["v"][s] - r["v"]["DK"])) for s in ("PIN", "CARRY")], len(carry)))

    print("\n6. CALIBRATION, one row a game (home side), same games")
    def cal(title, dd, names):
        gs = [(d, g, res.get((g["sport"], g["day"], g["id"]))) for d, v in dd.items() for g in v]
        gs = [(d, g, r == "won") for d, g, r in gs if r in ("won", "lost") and all(g.get(s) is not None for s in names)]
        print(title, len(gs), "games")
        for s in names:
            P, Y = [g[s] for _, g, _ in gs], [y for *_, y in gs]
            print("  {:<9} log loss {:.4f}  Brier {:.4f}  favorites won {}/{}  home expected {:.1%} won {:.1%}".format(s, np.mean([ll(p, y) for p, y in zip(P, Y)]),
                  np.mean([(p - y) ** 2 for p, y in zip(P, Y)]), sum((p > .5) == y for p, y in zip(P, Y)), len(P), np.mean(P), np.mean(Y)))
        for s in names[1:]:
            c = collections.defaultdict(list)
            for d, g, y in gs:
                c[d].append(ll(g[s], y) - ll(g["DK"], y))
            days_, sums = list(c), np.array([[len(v), sum(v)] for v in c.values()])
            rng = np.random.default_rng(core.SEED); m = sums[rng.integers(0, len(days_), (core.DRAWS, len(days_)))].sum(axis=1)
            print("  {} minus DK log loss {:+.4f} [{:+.4f}, {:+.4f}] over {} days".format(s, sums[:, 1].sum() / sums[:, 0].sum(), *np.quantile(m[:, 1] / m[:, 0], [.025, .975]), len(days_)))
    cal("all same-day boards", days, ["DK", "PIN", "DK-power"])
    cal("boards with the eight books", full, ["DK", "PIN", "C", "FD"])

    print("\n7. HYPOTHETICAL RETURNS, reference offers, all same-day boards (results could not have been known; nobody was offered these)")
    real = gains(days, core.REFERENCE, "PIN", ("DK", "PIN"))
    settled = []
    for r in real:
        w = {}
        for s in ("DK", "PIN"):
            t = r["tickets"][s]
            out = [res.get((g["sport"], g["day"], g["id"])) for g in (r["board"].games[r["board"].legs[k][0]] for k in t[1])] if t else []
            if any(x not in ("won", "lost") for x in out):
                w = None; break
            hit = t and all((x == "won") == (r["board"].legs[k][1] == 0) for x, k in zip(out, t[1]))
            w[s] = 0.0 if not t else t[2] - 1 if hit else -1.0
        if w:
            settled.append(dict(r, w=w))
    for s in ("DK", "PIN"):
        print("  {:<4} {} offers, {} cashed, {} distinct tickets of which {} cashed; average return {} pts".format(s, len(settled), sum(r["w"][s] > 0 for r in settled), uniq(settled, s),
              len({(r["day"], r["board"].names(r["raw"][s])) for r in settled if r["w"][s] > 0}), pct(np.mean([r["w"][s] for r in settled]))))
    d = by_day(settled, lambda r: r["w"]["PIN"] - r["w"]["DK"])
    line("PIN minus DK", interval(d))
    # What it would take: one offer a day, the difference in result between two different tickets.
    # Exact variance of the paired difference if the judge's chances are right, shared legs included.
    var = []
    for r in ref:
        b, x, y = r["board"], r["raw"]["DK"], r["raw"]["PIN"]
        c = dict(zip(range(len(b.legs)), b.chance("C")))
        px, py = (math.prod(c[k] for k in t[1]) for t in (x, y))
        g = {}
        for k in x[1] + y[1]:
            g.setdefault(b.legs[k][0], set()).add(k)
        both = 0.0 if any(len(v) > 1 for v in g.values()) else math.prod(c[k] for k in set(x[1] + y[1]))
        ex, ey = px * x[2] - 1, py * y[2] - 1
        var.append(px * x[2] ** 2 + py * y[2] ** 2 - 2 * both * x[2] * y[2] - (ey - ex) ** 2)
    sd = math.sqrt(np.mean(var))
    print("  spread of one paired difference {:.2f} per $1; separate offers needed for 80% power: at 2 pts {:,.0f}, at the main estimate {:,.0f}".format(
        sd, (2.8 * sd / .02) ** 2, (2.8 * sd / max(1e-9, abs(main_["PIN"]["mean"]))) ** 2))

    with open(os.path.join(OUT, "per_offer.csv"), "w", newline="") as fh:
        w = csv.writer(fh); w.writerow("set day offer ticket_changed dk_legs pin_legs dk_claim pin_claim dk_judged pin_judged short_judged veto_judged fd_judged".split())
        for name, rows in (("reference", ref), ("grid", grid)):
            for r in rows:
                w.writerow([name, r["day"], r["offer"]["id"], int(r["board"].names(r["raw"]["DK"]) != r["board"].names(r["raw"]["PIN"])), len(r["raw"]["DK"][1]), len(r["raw"]["PIN"][1])]
                           + ["{:.4f}".format(x) for x in (r["raw"]["DK"][0], r["raw"]["PIN"][0], r["v"]["DK"], r["v"]["PIN"], r["v"]["SHORT"], r["v"]["VETO"], r["v"]["FD"])])


if __name__ == "__main__":
    main()
