"""Searched for a positive-ROI moneyline rule (2026-12-07). Re-runs it.

    python3 -m tools.moneyline_rules --nfl              # fetches nflverse games.csv
    python3 -m tools.moneyline_rules --nfl --csv PATH   # or reads a saved copy
    python3 -m tools.moneyline_rules --paths            # walks the store's git history

WHY. The owner, 2026-12-07: "Improve the ROI. Positive. Figure it out. You
have so much data." The model's picks lose at the price in every sport, so the
question was whether ANY rule on the moneyline itself -- no model -- returns
more than its stake. Two data sets can answer it:

  --nfl    nflverse's closing moneylines and results, 5,487 games 2006-2026.
           Three rules from the betting literature, set before looking:
             R1  favourites the market rates 75%+ (the favourite-longshot bias:
                 longshots are over-bet, so favourites should lose less)
             R2  home underdogs (an old NFL anomaly)
             R3  sides the SPREAD prices better than the moneyline (two
                 markets on one game; the spread's chance from a logistic fit
                 on the training seasons only)
           Train 2006-2017, test 2018-2026 once. ROI at the side's own closing
           moneyline, vig in, a tie a push; 95% intervals by season-week
           (4,000 resamples, seed 17). Prices with an overround outside
           1.02-1.08 are a data error, not a market, and are dropped for the
           result that counts (R3's raw result rested on them).
  --paths  every moneyline the games store ever held, from its git history
           (one row per commit that changed a price): ESPN's open, our first
           capture, and the last price before the start. Bet at the FIRST
           CAPTURE, the earliest price the pipeline could act on, and judge
           against the last price's no-vig chance (expected ROI; the store
           holds no results for most of these games, and the last price is
           the best estimate of the truth that it has). Steam follow: the
           side's no-vig chance rose 2+ (or 4+) points from the open to the
           first capture. Fade: it fell.

RESULT, 2026-12-07 (store at origin/main 01aad25; games.csv as fetched that
day). Nothing clears zero:

  NFL, overround 1.02-1.08          train 2006-2017            TEST 2018-2026
  every side (the vig)     5,076  -3.46% [-5.20, -1.70]  4,836  -4.09% [-5.81, -2.25]
  R1 favourite >= 75%        537  -1.91% [-6.00, +1.89]    529  -1.82% [-6.05, +2.19]
  R2 home underdog           833  -4.61% [-13.7, +4.52]    881  -6.81% [-16.3, +2.64]
  R3 spread prices better  1,445  -2.16% [-8.47, +4.21]  1,065  +2.68% [-3.94, +9.49]
  R3 by season: 11 up, 10 down. Its one positive figure is the test half of a
  rule that lost in training, and its interval runs from -3.9% to +9.5%.

  store paths, 389 commits, 1,029 games (CFB 613, NBA 170, NFL 161, MLB 85),
  expected ROI against the last price's no-vig chance
  every side at first capture         2,058   -3.55%   [-3.91, -3.08]
  every side at the last price        2,058   -4.07%   (the vig)
  follow, rose 2+ pts                   480   -4.39%   [-5.27, -3.59]
  fade, fell 2+ pts                     480   -2.97%   [-4.42, -0.62]
  follow, rose 4+ pts                   271   -4.37%   [-5.47, -3.41]
  fade, fell 4+ pts                     271   -2.49%   [-4.64, +1.29]

So the moneyline returns the vig and nothing else, from the close (R1-R3)
and from the first capture (follow or fade). What is left with a positive
expected value needs no rule: a BOOST (parlay_boost; the formula, from the
market's own prices) and a PRICE EDGE (line_shop; a book paying more than
Pinnacle's no-vig chance, rare at DraftKings: 1 of 40 in-band sides
2026-12-03..07). Re-run this before believing a new "rule".

Read-only. --nfl makes one request to raw.githubusercontent.com (nflverse)
unless --csv is given; --paths reads git only. Neither writes a file.
"""

import argparse
import collections
import csv
import json
import math
import os
import random
import statistics
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

TRAIN = range(2006, 2018)
TEST = range(2018, 2027)
SANE = (1.02, 1.08)


def dec(american):
    a = float(american)
    return 1 + (a / 100.0 if a > 0 else 100.0 / -a)


def boot(bets, iters=4000, seed=17):
    """(mean, lo, hi) of the per-bet returns, resampling CLUSTERS (the first
    element of each pair): games on one week or slate share news."""
    by = collections.defaultdict(list)
    for c, x in bets:
        by[c].append(x)
    keys = list(by)
    rng = random.Random(seed)
    out = []
    for _ in range(iters):
        s = t = 0
        for _ in keys:
            v = by[keys[rng.randrange(len(keys))]]
            s += sum(v)
            t += len(v)
        out.append(s / t)
    out.sort()
    return sum(x for _, x in bets) / len(bets), out[int(0.025 * iters)], out[int(0.975 * iters)]


def line(name, bets):
    if not bets:
        return "{:<50} none".format(name)
    m, lo, hi = boot(bets)
    return "{:<50} n={:5d}  {:+6.2f}%  [{:+6.2f}, {:+6.2f}]".format(name, len(bets), 100 * m, 100 * lo, 100 * hi)


# ------------------------------------------------------------------- NFL

def nfl_games(rows):
    out = []
    for r in rows:
        if any(r.get(k) in ("", "NA", None) for k in ("home_moneyline", "away_moneyline", "result", "spread_line")):
            continue
        hd, ad = dec(r["home_moneyline"]), dec(r["away_moneyline"])
        out.append({"season": int(r["season"]), "week": r["week"], "res": int(float(r["result"])),
                    "spread": float(r["spread_line"]), "hd": hd, "ad": ad,
                    "fh": (1 / hd) / (1 / hd + 1 / ad), "hml": float(r["home_moneyline"])})
    return out


def fit_logit(rows):
    """P(home wins) = logistic(a + b * spread), Newton's method."""
    a = b = 0.0
    for _ in range(50):
        ga = gb = haa = hab = hbb = 0.0
        for x, y in rows:
            p = 1 / (1 + math.exp(-(a + b * x)))
            ga += y - p
            gb += (y - p) * x
            w = p * (1 - p)
            haa += w
            hab += w * x
            hbb += w * x * x
        det = haa * hbb - hab * hab
        a += (hbb * ga - hab * gb) / det
        b += (haa * gb - hab * ga) / det
    return a, b


def run_nfl(rows):
    games = nfl_games(rows)
    a, b = fit_logit([(g["spread"], 1.0 if g["res"] > 0 else 0.0) for g in games
                      if g["season"] in TRAIN and g["res"] != 0])

    def ret(g, home):
        if g["res"] == 0:
            return 0.0
        won = (g["res"] > 0) == home
        return ((g["hd"] if home else g["ad"]) - 1) if won else -1.0

    fair = lambda g, h: g["fh"] if h else 1 - g["fh"]
    price = lambda g, h: g["hd"] if h else g["ad"]
    p_spread = lambda g, h: (lambda p: p if h else 1 - p)(1 / (1 + math.exp(-(a + b * g["spread"]))))
    sane = lambda g: SANE[0] <= 1 / g["hd"] + 1 / g["ad"] <= SANE[1]
    rules = [
        ("every side (the vig)", lambda g, h: True),
        ("R1 favourite, market chance >= 0.75", lambda g, h: fair(g, h) >= 0.75),
        ("R2 home underdog", lambda g, h: h and g["hml"] > 100),
        ("R3 the spread prices it better", lambda g, h: p_spread(g, h) * price(g, h) - 1 > 0),
    ]
    print("NFL closing moneylines: {} games with a price and a result; spread map (train) "
          "P(home) = logistic({:.4f} + {:.4f} x spread)".format(len(games), a, b))
    for label, seasons in (("train 2006-2017", TRAIN), ("TEST 2018-2026", TEST)):
        print("== {}, overround {}-{}".format(label, *SANE))
        for name, rule in rules:
            print(line("  " + name, [((g["season"], g["week"]), ret(g, h)) for g in games
                                     if g["season"] in seasons and sane(g) for h in (True, False) if rule(g, h)]))
    up = down = 0
    for s in range(TRAIN.start, TEST.stop):
        bets = [ret(g, h) for g in games if g["season"] == s and sane(g) for h in (True, False)
                if p_spread(g, h) * price(g, h) - 1 > 0]
        if bets:
            up += sum(bets) > 0
            down += sum(bets) <= 0
    print("R3 season by season (sane prices): {} seasons up, {} down".format(up, down))


# ----------------------------------------------------------------- paths

def store_paths(ref="origin/main"):
    """{sport:id: {"sport", "slate", "open": [h, a], "obs": [[when, h, a], ...]}}
    from every commit of data/insights.games.json reachable from `ref`."""
    sh = lambda *a: subprocess.run(a, capture_output=True, text=True, cwd=ROOT).stdout
    commits = [c.split(" ", 1) for c in sh("git", "log", ref, "--reverse", "--format=%H %cI",
                                           "--", "data/insights.games.json").split("\n") if c]
    paths = {}
    for sha, when in commits:
        try:
            store = json.loads(sh("git", "show", sha + ":data/insights.games.json"))
        except ValueError:
            continue
        for sport, part in store.items():
            if not isinstance(part, dict):
                continue
            for pk, e in part.items():
                if not isinstance(e, dict):
                    continue
                o = e.get("odds") or {}
                p = paths.setdefault(sport + ":" + str(pk), {"sport": sport, "open": None, "obs": [],
                                                             "slate": e.get("slate_date") or e.get("date")})
                if o.get("home_ml_open") is not None and p["open"] is None:
                    p["open"] = [o.get("home_ml_open"), o.get("away_ml_open")]
                h, a = o.get("home_ml"), o.get("away_ml")
                if h is None or a is None or o.get("moneyline_off"):
                    continue
                if not p["obs"] or p["obs"][-1][1:] != [h, a]:
                    p["obs"].append([when, h, a])
    return len(commits), paths


def run_paths(ref):
    n_commits, paths = store_paths(ref)
    rows = []
    for p in paths.values():
        if not p["obs"] or not p["open"] or None in p["open"]:
            continue
        try:
            d0 = (dec(p["open"][0]), dec(p["open"][1]))
            d1 = (dec(p["obs"][0][1]), dec(p["obs"][0][2]))
            dc = (dec(p["obs"][-1][1]), dec(p["obs"][-1][2]))
        except (ZeroDivisionError, TypeError, ValueError):
            continue
        if not 1.01 <= 1 / d1[0] + 1 / d1[1] <= 1.10:
            continue
        fair = lambda d: (1 / d[0]) / (1 / d[0] + 1 / d[1])
        rows.append({"cl": (p["sport"], p["slate"] or p["obs"][0][0][:10]), "sport": p["sport"],
                     "fo": fair(d0), "f1": fair(d1), "fc": fair(dc), "d1": d1, "dc": dc})
    print("store paths: {} commits, {} games with an open, a first capture and a last price ({})".format(
        n_commits, len(rows), dict(collections.Counter(r["sport"] for r in rows))))

    def bets(sel, at="first"):
        out = []
        for r in rows:
            for i, side in ((0, lambda f: f), (1, lambda f: 1 - f)):
                if sel(r, side):
                    d = r["d1"][i] if at == "first" else r["dc"][i]
                    out.append((r["cl"], side(r["fc"]) * d - 1))
        return out

    print("expected ROI per $1 against the last price's no-vig chance:")
    print(line("  every side at first capture", bets(lambda r, s: True)))
    print(line("  every side at the last price (the vig)", bets(lambda r, s: True, at="last")))
    for t in (0.02, 0.04):
        print(line("  follow: rose {:.0f}+ pts open -> first capture".format(100 * t),
                   bets(lambda r, s, t=t: s(r["f1"]) - s(r["fo"]) >= t)))
        print(line("  fade:   fell {:.0f}+ pts open -> first capture".format(100 * t),
                   bets(lambda r, s, t=t: s(r["fo"]) - s(r["f1"]) >= t)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--nfl", action="store_true")
    ap.add_argument("--csv", help="a saved nflverse games.csv instead of fetching it")
    ap.add_argument("--paths", action="store_true")
    ap.add_argument("--ref", default="origin/main", help="the git ref whose store history --paths walks")
    args = ap.parse_args(argv)
    if not (args.nfl or args.paths):
        ap.error("give --nfl, --paths or both")
    if args.nfl:
        if args.csv:
            with open(args.csv) as fh:
                rows = list(csv.DictReader(fh))
        else:
            import requests
            from fetchers import nfl
            rows = nfl.get_schedule(requests.Session())
        run_nfl(rows)
    if args.paths:
        run_paths(args.ref)
    return 0


if __name__ == "__main__":
    sys.exit(main())
