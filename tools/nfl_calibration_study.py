"""Every number in nfl_calibration.py's docstring, re-derived. Research, not pipeline:
it needs numpy, which the site does not, and nothing imports it.

    python3 -m tools.nfl_calibration_study --rows /tmp/rows.json                   # collects the games once (~70 s), then reuses the file
    python3 -m tools.nfl_calibration_study --rows /tmp/rows.json --worlds 200      # a quick look
    python3 -m tools.nfl_calibration_study --rows /tmp/rows.json --part faults     # history | valid | catch | faults

About two minutes on four cores for all of it, seeds fixed.

WHAT A WORLD IS. The real inputs of every game since 2010, with every result drawn
from a known truth, and then the REAL procedure on them: a fit on the seasons
before for each season from 2015 (what the scorecard grades), and a fit every week
on everything so far (what the site publishes). So the weights are learned from
that world's luck, as they are in this one, and samples overlap as they do here.
Three truths: `tidy`, the model fitted on everything; `market`, the closing price;
`home`, a home edge that fades from +0.15 to -0.15 log odds over the years.

The looks are the weekly refits of 2022 to 2026: five seasons, 1,900 to 3,107
games in the record. The record grows by a larger share in those five than it will
in the next five, so the repeated-look figures are, if anything, a little high."""

import argparse
import concurrent.futures
import json
import math
import os
import sys

import numpy as np

import nfl_calibration as nc
import nfl_winprob as nw

GAPS = nw.GAPS
FIRST = nw.FIRST_TEST_SEASON
SINCE = 2022
D = {}


def sig(z):
    return 1 / (1 + np.exp(-np.clip(z, -35, 35)))


def load(path):
    if not os.path.exists(path):
        rows = nw.collect(range(nw.FIRST_SEASON, 2027))
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(rows, fh)
    with open(path, encoding="utf-8") as fh:
        rows = sorted(json.load(fh), key=lambda r: (r["season"], r["week"]))
    D.update(sea=np.array([r["season"] for r in rows]), wk=np.array([r["week"] for r in rows]), y=np.array([r["home_won"] for r in rows], float),
             mk=np.array([np.nan if r["p_market"] is None else r["p_market"] for r in rows]),
             F=np.array([[np.nan if r["features"][g] is None else r["features"][g] for g in GAPS] for r in rows], float),
             q=np.array([float(r["features"].get("qb") or 0) for r in rows]), n=np.array([float(bool(r["features"].get("neutral"))) for r in rows]))
    D["looks"] = sorted({(int(s), int(w)) for s, w in zip(D["sea"], D["wk"]) if s >= FIRST})
    model = fit(D["F"], D["q"], D["n"], D["y"])
    theirs = nw.fit(rows)["weights"]
    assert max(abs(a - b) for a, b in zip(model[2], theirs.values())) < 1e-9, "this file's fit is not nfl_winprob's"
    return rows


def design(mu, sd, F, q, n):
    Z = np.where(np.isnan(F), 0, (F - mu) / sd)
    return np.c_[1 - n, Z, q, np.isnan(F[:, 0]).astype(float), np.isnan(F[:, 3]).astype(float)]


def fit(F, q, n, y, l2=nw.L2):
    """nfl_winprob.fit in numpy (checked against it when the rows are read)."""
    mu, sd = np.nanmean(F, 0), np.nanstd(F, 0)
    X, w = design(mu, sd, F, q, n), np.zeros(len(GAPS) + 4)
    for _ in range(nw.NEWTON_STEPS):
        p = sig(X @ w)
        step = np.linalg.solve((X * (p * (1 - p))[:, None]).T @ X + l2 * np.eye(len(w)), X.T @ (p - y) + l2 * w)
        w = w - step
        if abs(step).max() < 1e-10:
            break
    return mu, sd, w


def odds_of(m, F, q, n):
    return design(m[0], m[1], F, q, n) @ m[2]


def moved(a, b):
    return np.polyfit(a, b, 1)[0], np.abs(sig(a) - sig(b)).mean()


def jumps(m):
    return (m[..., 0] < nc.STRETCH[0]) | (m[..., 0] > nc.STRETCH[1]) | (m[..., 1] > nc.MOVE)


def procedure(y):
    """(season-ahead log odds, week-ahead log odds, movement at each weekly refit)."""
    sea, wk, F, q, n = (D[k] for k in ("sea", "wk", "F", "q", "n"))
    ahead, served, moves, last = np.full(len(y), np.nan), np.full(len(y), np.nan), [], None
    for s in range(FIRST, sea.max() + 1):
        was, now = sea < s, sea == s
        ahead[now] = odds_of(fit(F[was], q[was], n[was], y[was]), F[now], q[now], n[now])
        for w in sorted(set(wk[now])):
            seen, these = was | (now & (wk < w)), now & (wk == w)
            m = fit(F[seen], q[seen], n[seen], y[seen])
            served[these] = odds_of(m, F[these], q[these], n[these])
            if last is not None:
                same = (sea == s - 1) | (now & (wk < w))
                moves.append(moved(*(odds_of(k, F[same], q[same], n[same]) for k in (last, m))))
            last = m
    return ahead, served, np.array(moves)


def ends():
    code = D["sea"] * 100 + D["wk"]
    code = code[D["sea"] >= FIRST]
    return np.array([np.searchsorted(code, s * 100 + w, side="right") for s, w in D["looks"]])


def surprise(L, y):
    """The larger of nfl_calibration.record's two numbers at every weekly look.
    L and y are worlds by games."""
    p, at = sig(L), ends() - 1
    v, r = p * (1 - p), y - p
    c = lambda a: np.cumsum(a, 1)[:, at]
    h0, h1, h2, g0, g1 = c(v), c(v * L), c(v * L * L), c(r), c(r * L)
    slope = (g1 - h1 / h0 * g0) / np.sqrt(h2 - h1 * h1 / h0)
    return np.maximum(abs(slope), abs(c(np.where(L >= 0, r, -r)) / np.sqrt(h0)))


def bet(L, y, since=SINCE):
    """nfl_calibration.running at every weekly look from `since`."""
    sea = D["sea"][D["sea"] >= FIRST]
    x = np.where(y == 1, L, -L)[:, sea >= since]
    say = lambda k: -np.logaddexp(0, -k * x)
    total = np.log(np.mean([np.exp(np.cumsum(say(k) - say(1), 1)) for k in nc.PULLS], 0))
    at = np.array([e for e, (s, _) in zip(ends(), D["looks"]) if s >= since]) - (sea < since).sum() - 1
    return total[:, at]


def world(job):
    kind, seed = job
    rng, F, q, n = np.random.default_rng(seed), D["F"], D["q"], D["n"]
    p = sig(odds_of(fit(F, q, n, D["y"]), F, q, n))
    if kind == "market":
        p = np.where(np.isnan(D["mk"]), p, D["mk"])
    if kind == "home":
        p = sig(np.log(p / (1 - p)) + np.where(n > 0, 0, .15 - .30 * (D["sea"] - 2010) / 16))
    y = (rng.random(len(p)) < p).astype(float)
    ahead, served, moves = procedure(y)
    keep = D["sea"] >= FIRST
    return ahead[keep], served[keep], y[keep], moves


def worlds(kind, count):
    with concurrent.futures.ProcessPoolExecutor(os.cpu_count()) as pool:
        got = list(pool.map(world, [(kind, i) for i in range(count)], chunksize=10))
    return [np.array(x) for x in zip(*got)]


def recent():
    return np.array([s >= SINCE for s, _ in D["looks"]])


def history(_):
    ahead, _, moves = procedure(D["y"])
    keep = D["sea"] >= FIRST
    z, at = surprise(ahead[keep][None], D["y"][keep][None])[0], ends()
    say = [(D["looks"][i][0], z[i]) for i in range(len(z)) if at[i] >= 256]
    print("THE REAL PAST. {} weekly refits with 256 or more games in the record:".format(len(say)))
    for bar in (1.96, nc.RECORD_LINE):
        print("  refused at {}: {} (seasons {})".format(bar, sum(v > bar for _, v in say), sorted({s for s, v in say if v > bar})))
    print("  jump: {} of {} refits, stretch {:.3f} to {:.3f}, largest average move {:.2f} points".format(
        int(jumps(moves).sum()), len(moves), moves[:, 0].min(), moves[:, 0].max(), 100 * moves[:, 1].max()))


def valid(got):
    for kind, (ahead, served, y, moves) in got.items():
        z, now = surprise(ahead, y)[:, recent()], np.array([s >= SINCE for s, _ in D["looks"]][1:])
        first, line = z > 1.96, z > nc.RECORD_LINE
        stuck = first.sum(1)[first.any(1)]
        print("VALID REFITS, truth `{}`, {} worlds, five seasons of weekly looks".format(kind, len(y)))
        print("  proposed first (1.96): any one look {:.1f}%, once in five seasons {:.1f}%, weeks refused when it happens {:.0f} (median)".format(
            100 * first.mean(), 100 * first.any(1).mean(), np.median(stuck)))
        print("  record at {}: once in five seasons {:.1f}%".format(nc.RECORD_LINE, 100 * line.any(1).mean()))
        print("  running at {} to 1: {:.1f}%".format(nc.ODDS, 100 * (bet(served, y) >= math.log(nc.ODDS)).any(1).mean()))
        print("  jump: {} of {} refits, since {} {} of {}, stretch {:.3f} to {:.3f}, move at most {:.2f} points".format(
            jumps(moves).sum(), moves[..., 0].size, SINCE, jumps(moves[:, now]).sum(), moves[:, now, 0].size,
            moves[:, now, 0].min(), moves[:, now, 0].max(), 100 * moves[:, now, 1].max()))


def catch(got):
    ahead, served, y, moves = got["tidy"]
    late, seasons = D["sea"][D["sea"] >= FIRST] >= SINCE, [s for s, _ in D["looks"] if s >= SINCE]
    by = lambda hit: "first look {:.0f}% | seasons 1, 2, 3, 5: {}".format(100 * hit[:, 0].mean(), " / ".join(
        "{:.0f}%".format(100 * hit[:, :sum(s < SINCE + k for s in seasons)].any(1).mean()) for k in (1, 2, 3, 5)))
    now = np.array([s >= SINCE for s, _ in D["looks"]][1:])
    print("CAUGHT, {} worlds. Every version's chances stretched, from one refit to the next:".format(len(y)))
    for k in (.8, 1.1, 1.25, 1.5):
        after = moves[:, now, 0] * k        # last week's version as it was, this week's stretched
        print("  x{:.2f}  jump {:.0f}% at once | record, {}".format(k, 100 * ((after < nc.STRETCH[0]) | (after > nc.STRETCH[1])).mean(),
                                                                     by(surprise(k * ahead, y)[:, recent()] > nc.RECORD_LINE)))
    print("Only games from {} on are said wrongly:".format(SINCE))
    for k in (.67, .8, 1.1, 1.25, 1.5, 2):
        print("  x{:.2f}  running, {}\n         record,  {}".format(k, by(bet(np.where(late, k * served, served), y) >= math.log(nc.ODDS)),
                                                                     by(surprise(np.where(late, k * ahead, ahead), y)[:, recent()] > nc.RECORD_LINE)))


def faults(_):
    sea, wk, y0 = D["sea"], D["wk"], D["y"]
    F0, q0, n0, top = D["F"], D["q"], D["n"], sea.max()
    cur = sea == top
    newest = cur & (wk == wk[cur].max())
    old = fit(F0[~newest], q0[~newest], n0[~newest], y0[~newest])

    def show(name, F=None, q=None, n=None, y=None, take=None, times=1, l2=nw.L2):
        F, q, n, y = (b if a is None else a for a, b in ((F, F0), (q, q0), (n, n0), (y, y0)))
        s = sea
        if take is not None:
            F, q, n, y, s = F[take], q[take], n[take], y[take], sea[take]
        f = lambda m: (lambda k: (k[0], k[1], k[2] * times))(fit(F[m], q[m], n[m], y[m], l2))
        L, rate = np.full(len(y), np.nan), np.full(len(y), np.nan)
        for t in range(FIRST, top + 1):
            L[s == t], rate[s == t] = odds_of(f(s < t), F[s == t], q[s == t], n[s == t]), y[s < t].mean()
        ok, new = s >= FIRST, f(np.ones(len(y), bool))
        loss = lambda p: -np.log(np.clip(np.where(y[ok] == 1, p, 1 - p), 1e-12, 1))
        better = loss(sig(L[ok])) - loss(rate[ok])
        gate = better.mean() + 1.96 * better.std() / math.sqrt(ok.sum()) >= 0 or len(y) < len(y0)
        p = np.clip(sig(L[ok]), 1e-9, 1 - 1e-9)
        rec = nc.record([{"p_model": float(a), "home_won": int(b)} for a, b in zip(p, y[ok])]) if not gate else None
        last2 = s >= top - 1
        m = np.array(moved(*(odds_of(k, F[last2], q[last2], n[last2]) for k in (old, new))))
        print("  {:<46} gate {:<7} jump {:<5} ({:.3f}, {:.2f} pts)  record {}".format(
            name, "REFUSES" if gate else "accepts", "FLAG" if jumps(m) else "-", m[0], 100 * m[1],
            "n/a" if rec is None else ("FLAG" if rec["flag"] else "-") + " ({:+.1f}, {:+.1f})".format(rec["slope_errors"], rec["gap_errors"])))

    def change(a, where, by):
        out = a.copy()
        out[where] = by(out[where])
        return out
    rng, one = np.random.default_rng(3), np.where(cur)[0]
    print("REAL KINDS OF FAULT in the real games and the real fit, the refit of season {} week {}:".format(top, wk[cur].max()))
    show("nothing wrong")
    for k in (1.1, 1.25, 1.5):
        show("every version's weights x{}".format(k), times=k)
    for l2 in (100, 1000):
        show("penalty {} instead of 1".format(l2), l2=l2)
    show("last week's results reversed", y=change(y0, newest, lambda v: 1 - v))
    show("this season's results reversed", y=change(y0, cur, lambda v: 1 - v))
    show("this season's results shuffled", y=change(y0, cur, rng.permutation))
    show("this season's inputs on the wrong games", F=change(F0, one, lambda v: v[rng.permutation(len(v))]))
    for k in (100, 10):
        show("this season's EPA times {}".format(k), F=change(F0, (cur[:, None] & (np.arange(6) < 2)), lambda v: v * k))
    show("this season's margin with its sign flipped", F=change(F0, (cur, 3), lambda v: -v))
    leak = np.where(y0 == 1, 4., -4.)
    show("each result leaks into its own margin", F=change(F0, (slice(None), 3), lambda v: v + leak))
    show("the same leak, this season only", F=change(F0, (cur, 3), lambda v: v + leak[cur]))
    show("last season's margin known only in week 1", F=change(F0, (wk > 1, 4), lambda v: np.nan))
    show("this season's points margin missing", F=change(F0, (cur, 3), lambda v: np.nan))
    show("this season's prior margin missing", F=change(F0, (cur, 4), lambda v: np.nan))
    show("this season's quarterback rule off", q=change(q0, cur, lambda v: 0))
    show("this season all at neutral sites", n=change(n0, cur, lambda v: 1))
    show("this season counted twice", take=np.r_[np.arange(len(y0)), one])


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--rows", required=True, help="a file to keep the collected games in")
    p.add_argument("--worlds", type=int, default=1000)
    p.add_argument("--part", action="append", choices=["history", "valid", "catch", "faults"])
    args = p.parse_args(argv)
    load(args.rows)
    parts, got = args.part or ["history", "valid", "catch", "faults"], {}
    if {"valid", "catch"} & set(parts):
        got["tidy"] = worlds("tidy", args.worlds)
    if "valid" in parts:
        got.update((k, worlds(k, args.worlds * 2 // 5)) for k in ("market", "home"))
    for name in parts:
        globals()[name](got)
    return 0


if __name__ == "__main__":
    sys.exit(main())
