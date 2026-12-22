"""How often would the promotion requirement pass an honest challenger, and a wrong one?

    python3 -m experiment.research.promotion_power            # about 15 s, needs numpy, which nothing else here does
    python3 -m experiment.research.promotion_power --worlds 500

EACH SPORT ON ITS OWN CHANCES. history_chances.csv holds what the frozen ensemble's
recipe said for 12,353 past games, each season by a fit on the seasons before it,
and who won: NFL 2018-2026, NBA 2021-2027, college 2023-2026. This season's 1,268
are the frozen file's own numbers (research/expected_*.csv), to the last digit. The first
version of these figures used the NFL model's chances for all three. That was
wrong: college favorites are surer (70% on average against 65%), so college results
say more about a chance per game, and the old figures made the test look weaker
there and in the NBA than it is.

A WORLD draws the planned number of games from that sport's history, and either
draws the results from the true chance (then bends the chance that was SAID), or
takes the results that really happened (`as it has really been`)."""

import argparse
import csv
import math
import os

import numpy as np

from experiment import promotion, report

HERE = os.path.dirname(os.path.abspath(__file__))


def sig(z):
    return 1 / (1 + np.exp(-z))


def history():
    with open(os.path.join(HERE, "history_chances.csv"), encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    return {s: np.array([[math.log(float(r["chance"]) / (1 - float(r["chance"]))), int(r["home_won"])] for r in rows if r["sport"] == s]) for s in report.PLAN}


def judged(L, y):
    """(condition 3 met, promotion.figures' two numbers), worlds by games."""
    p = sig(L)
    v, r, sure = p * (1 - p), y - p, np.maximum(p, 1 - p)
    won, bands = np.where(L >= 0, y, 1 - y), np.ones(len(L), bool)
    for low, high in zip(report.BANDS, report.BANDS[1:]):
        m = (sure >= low) & (sure < high)
        error = np.sqrt(np.maximum((v * m).sum(1), 1e-12))
        bands &= (m.sum(1) < report.BAND_GAMES) | (abs(((won - sure) * m).sum(1)) <= report.BAND_ERRORS * error)
    return bands, (r * L).sum(1) / np.sqrt((v * L * L).sum(1)), r.sum(1) / np.sqrt(v.sum(1))


CASES = [("right", lambda t, w, g: (t, None)),
         ("too sure, x1.10 (70% said as 72%)", lambda t, w, g: (1.1 * t, None)),
         ("too sure, x1.25 (70% said as 74%)", lambda t, w, g: (1.25 * t, None)),
         ("too sure, x1.50 (70% said as 78%)", lambda t, w, g: (1.5 * t, None)),
         ("too shy, x0.80 (70% said as 66%)", lambda t, w, g: (.8 * t, None)),
         ("noise added to every chance", lambda t, w, g: (t + g.normal(0, .5, t.shape), None)),
         ("home edge 2 points too high", lambda t, w, g: (t + .10, None)),
         ("home edge 6 points too high", lambda t, w, g: (t + .25, None)),
         ("as it has really been", lambda t, w, g: (t, w))]


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--worlds", type=int, default=4000)
    n = p.parse_args(argv).worlds
    past = history()
    for s, a in past.items():
        q = np.maximum(sig(a[:, 0]), 1 - sig(a[:, 0]))
        f = promotion.figures([(float(sig(x)), int(w)) for x, w in a])
        print("{}: {} past games, favorites said {:.1f}%, half between {:.0f}% and {:.0f}%. All of them: strength {:+.1f}, home {:+.1f} (said {:.1f}%, won {:.1f}%)".format(
            s, len(a), 100 * q.mean(), 100 * np.quantile(q, .25), 100 * np.quantile(q, .75), f["strength"], f["home"], 100 * f["home_said"], 100 * f["home_won"]))
    print("\nPasses condition 3 alone -> passes with this requirement too, % of {} worlds".format(n))
    print("{:<38}".format("") + "".join("{:>16}".format("{} {}".format(s, report.PLAN[s]["games"])) for s in past))
    for i, (name, bend) in enumerate(CASES):
        cells = []
        for s, a in past.items():
            g = np.random.default_rng(100 + i)
            pick = g.integers(0, len(a), (n, report.PLAN[s]["games"]))
            true = a[pick, 0]
            said, y = bend(true, a[pick, 1], g)
            y = (g.random(true.shape) < sig(true)).astype(float) if y is None else y
            bands, strength, home = judged(said, y)
            cells.append("{:>16}".format("{:.0f} -> {:.0f}".format(100 * bands.mean(), 100 * (
                bands & (abs(strength) <= promotion.STRENGTH) & (abs(home) <= promotion.HOME)).mean())))
        print("{:<38}".format(name) + "".join(cells))
    return 0


if __name__ == "__main__":
    main()
