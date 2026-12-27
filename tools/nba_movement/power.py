"""How often each finding of docs/nba-movement-plan.md would come out, for slopes we choose.

    python3 -m tools.nba_movement.study --rehearsal --decisions d.json
    python3 -m tools.nba_movement.model --decisions d.json --out f.json --work FOLDER
    python3 -m tools.nba_movement.power --decisions d.json --forecasts f.json

Planning only, from the rehearsal games to 2026-12-21, whose movement had been looked at before the plan.
It cannot be pointed at anything later. Whole days are drawn from those games until a study is big enough;
each study is judged by the plan's own rules. The slope is linear in the closing price, so one set of drawn
errors serves every true slope and every multiple of the scatter.
"""

import argparse
import json
import sys
from collections import Counter

import numpy as np

from tools.nba_movement import study


def draw_errors(days, sizes, games, studies, resamples, rng):
    """For each made-up study: the error in b, and the 2.5% and 97.5% resampled errors."""
    xx, xy = days
    out = np.empty((studies, 3))
    for i in range(studies):
        picked, total = [], 0
        while total < games:
            picked.append(rng.integers(len(sizes)))
            total += sizes[picked[-1]]
        whole = np.bincount(picked, minlength=len(sizes))
        again = rng.multinomial(len(picked), whole / len(picked), size=resamples)
        fit = lambda w: np.linalg.solve(np.tensordot(w, xx, 1), np.tensordot(w, xy, 1)[..., None])[..., 2, 0]
        out[i] = [fit(whole[None].astype(float))[0], *np.quantile(fit(again.astype(float)), [.025, .975])]
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--decisions", required=True)
    parser.add_argument("--forecasts", required=True)
    args = parser.parse_args(argv)
    asked, built = (json.load(open(p, encoding="utf-8")) for p in (args.decisions, args.forecasts))
    if not asked["rehearsal"] or asked["last"] != study.OPEN_DATA_ENDS or built["last"] != study.OPEN_DATA_ENDS:
        print("refused: planning uses the rehearsal games only")
        return 3
    forecasts = {(r["event_id"], r["day"]): r for r in built["rows"]}
    closes = study.closing_prices(sorted({r["event_id"] for r in asked["rows"] if not r["why_not"]}))
    rows, _ = study.assemble(asked["rows"], forecasts, closes,
                             [{"event_id": g, "day": d} for g, d in built["box_days"].items()])
    rows = [r for r in rows if r["previous"] is not None]
    names = sorted({r["day"] for r in rows})
    y = np.array([study.logit(r["close"]) - study.logit(r["price"]) for r in rows])
    errors = {}
    for control in (False, True):
        x = np.array([study.columns(r, control) for r in rows])
        left = (y - x @ np.linalg.lstsq(x, y, rcond=None)[0]) * np.sqrt(len(y) / (len(y) - x.shape[1]))
        at = [np.array([r["day"] == d for r in rows]) for d in names]
        days = (np.array([x[m].T @ x[m] for m in at]), np.array([x[m].T @ left[m] for m in at]))
        for games in (300, 600):
            errors[games, control] = draw_errors(days, [int(m.sum()) for m in at], games, 2000, 500,
                                                 np.random.default_rng([study.SEED, games]))
    print("planning sample: {} games on {} days".format(len(rows), len(names)))
    short = {study.MEANINGFUL_MOVEMENT: "meaningful", study.TOO_SMALL: "positive, too small",
             study.AGAINST: "against", study.INCONCLUSIVE: "inconclusive"}
    for games in (300, 600):
        for scatter in (1, 1.5, 2):
            e, c = errors[games, False] * scatter, errors[games, True] * scatter
            print("\n{} games, scatter x{}: typical error of b {:.3f}; the 95% range holds the truth {:.1%}".format(
                games, scatter, e[:, 0].std(), np.mean((e[:, 1] <= 0) & (e[:, 2] >= 0))))
            for true in (0, .05, .10, .15, .20, .30):
                found = Counter(short[study.verdict(
                    {"b": true + a[0], "low": true + a[1], "high": true + a[2]},
                    {"b": true + b[0], "low": true + b[1], "high": true + b[2]}, games, 1.0)[0]] for a, b in zip(e, c))
                print("  true slope {:.2f}: ".format(true) + ", ".join(
                    "{} {:.0%}".format(k, found[k] / len(e)) for k in short.values()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
