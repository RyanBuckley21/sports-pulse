"""Where prediction_cards.py's measured numbers come from (2026-12-22).

Research, not pipeline: it needs numpy and pandas, and the prepared tables of
experiment/research/README.md in a work folder (default work/). Nothing imports
it. Run: python3 experiment/research/card_history.py [folder]

It prints, for favorites at each market chance, how often they won
(MARKET_HISTORY); the gap for sides priced -250 to +100 (ALLOWANCE); and the NFL
win model on games it had not seen (MODEL_HISTORY, ABOVE_MARKET, OTHER_SIDE).
The market's chance is the closing price with the margin removed in proportion.
Intervals resample whole slates: a week in football, a day in the NBA."""
import os
import sys

import numpy as np
import pandas as pd

W = sys.argv[1] if len(sys.argv) > 1 else "work"
rng = np.random.default_rng(17)


def load(name):
    return pd.read_pickle(os.path.join(W, name))


def boot(groups, num, rounds=3000):
    k = pd.factorize(groups)[0]
    n = k.max() + 1
    a, c = np.bincount(k, weights=num, minlength=n), np.bincount(k, minlength=n)
    i = rng.integers(0, n, (rounds, n))
    return a.sum() / c.sum(), *np.percentile(a[i].sum(1) / c[i].sum(1), [2.5, 97.5])


def decimal(a):
    return np.where(a > 0, 1 + a / 100, 1 + 100 / np.abs(a))


cfb = load("cfb_M.pkl")
cfb = cfb[cfb.fair.notna() & (cfb.season >= 2013)].copy()
cfb["g"] = cfb.season.astype(str) + cfb.season_type + cfb.week.astype(str)
nba = load("nba_M.pkl")
nba = nba[nba.fair.notna()].copy()
nba["g"] = nba.date
nfl, sched = load("nfl_D.pkl"), pd.read_csv(os.path.join(W, "games.csv"), low_memory=False).set_index("game_id")
nfl["dh"], nfl["da"] = (decimal(nfl.id.map(sched[c]).astype(float)) for c in ("home_moneyline", "away_moneyline"))
nfl["fair"] = nfl.da / (nfl.dh + nfl.da)
nfl = nfl[nfl.fair.notna()].copy()
nfl["g"] = nfl.season * 100 + nfl.week

for name, z in (("nfl", nfl), ("nba", nba), ("cfb", cfb)):
    q = pd.DataFrame(dict(f=np.r_[z.fair, 1 - z.fair], w=np.r_[z.y, 1 - z.y], d=np.r_[z.dh, z.da], g=np.r_[z.g, z.g]))
    band = q[(q.d >= 1.4) & (q.d <= 2.0)]
    print(name, int(z.season.min()), int(z.season.max()), len(z), "games; sides -250..+100:", len(band),
          "won less stated %+.4f [%+.4f, %+.4f]" % boot(band.g, (band.w - band.f).values))
    fav = q[q.f > .5]
    for lo in (.5, .6, .7, .8, .9):
        b = fav[(fav.f >= lo) & (fav.f < lo + .1)]
        if len(b):
            print("   %.1f n %d stated %.3f won %.3f" % (lo, len(b), b.f.mean(), b.w.mean()))

d = load("nfl_final.pkl")
d = d[(d.s >= 2015) & d.y.notna() & d.p_fix.notna()].copy()
home = d.p_fix > .5
d["said"], d["won"] = np.maximum(d.p_fix, 1 - d.p_fix), (home == (d.y == 1)).astype(float)
d["market"] = np.where(home, d.mk, 1 - d.mk)
print("win model", len(d), "games", int(d.s.min()), int(d.s.max()), "right %.4f" % d.won.mean())
for lo, hi in ((.5, .6), (.6, .7), (.7, .8), (.8, 1.01)):
    b = d[(d.said >= lo) & (d.said < hi)]
    print("   %.1f n %d said %.3f won %.3f" % (lo, len(b), b.said.mean(), b.won.mean()))
for name, b in (("5+ above the market", d[d.said - d.market >= .05]), ("on the market's underdog", d[d.market < .5])):
    print("  ", name, len(b), "said %.3f won %.3f market %.3f" % (b.said.mean(), b.won.mean(), b.market.mean()))
