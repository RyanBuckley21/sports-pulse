"""The frozen models' arithmetic: ratings, regressions, trees. Pure Python.

WHY PURE PYTHON. The research (experiment/research/) used pandas, scikit-learn
and LightGBM. The forward test re-implements only what a prediction needs, on
the standard library, for three reasons: the site's own dependencies stay
`requests` and `PyYAML`; CI can run these tests with nothing extra installed;
and a frozen model must not change because a library did. `experiment.parity`
is the proof it computes the same numbers: every 2026-27 game the research
scored is scored again here and compared (experiment/README.md has the result).

NOTHING HERE FITS ANYTHING. Every coefficient, tree, penalty and prior comes
from experiment/frozen/*.json, fitted on seasons BEFORE this one.
"""

import math


def sigmoid(z):
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


def logit(p):
    return math.log(p / (1.0 - p))


def missing(value):
    return value is None or value != value


# ----------------------------------------------------------------- ratings

def solve(matrix, columns):
    """x for matrix @ x = each column of `columns` (a list of vectors), by
    Gaussian elimination with partial pivoting. The matrix is a ridge normal
    matrix, so it is always invertible."""
    n = len(matrix)
    a = [list(row) + [col[i] for col in columns] for i, row in enumerate(matrix)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(a[r][i]))
        if p != i:
            a[i], a[p] = a[p], a[i]
        pivot = a[i]
        inv = 1.0 / pivot[i]
        for r in range(i + 1, n):
            row = a[r]
            f = row[i] * inv
            if f:
                a[r] = row[:i] + [0.0] + [x - f * y for x, y in zip(row[i + 1:], pivot[i + 1:])]
    out = [[0.0] * n for _ in columns]
    for k in range(len(columns)):
        x = out[k]
        for i in range(n - 1, -1, -1):
            row = a[i]
            x[i] = (row[n + k] - sum(row[j] * x[j] for j in range(i + 1, n))) / row[i]
    return out


def ratings(rows, state, now, half_life=None):
    """{metric: {"O": {team: r}, "D": {team: r}}}, opponent-adjusted, as known
    before `now`.

    rows   [{t, off, dfn, h, <metric>: value}]: one per club per game. `h` is
           +1 for the home offence, -1 for the road one, 0 at a neutral site.
    state  {metric: {lam, rho, mu, hf, prior}} from the frozen file: the ridge
           penalty, how much of last season's rating carries over, last
           season's league mean, the home shift, and last season's ratings.

    Ridge regression of (value - mean - home shift) on the offence's rating
    minus the defence's, shrunk toward rho x last season's rating. A row on or
    after `now` is never read, which is the whole no-look-ahead rule."""
    past = [r for r in rows if r["t"] < now]
    teams = sorted({r["off"] for r in past} | {r["dfn"] for r in past})
    ix = {t: i for i, t in enumerate(teams)}
    k = len(teams)
    size = 2 * k + 1
    weight = [1.0 if half_life is None else 0.5 ** ((now - r["t"]) / half_life) for r in past]
    normal = [[0.0] * size for _ in range(size)]
    for r, w in zip(past, weight):
        cells = ((ix[r["off"]], 1.0), (k + ix[r["dfn"]], -1.0), (2 * k, 1.0))
        for i, x in cells:
            for j, y in cells:
                normal[i][j] += w * x * y
    out = {}
    for lam in sorted({m["lam"] for m in state.values()}):
        names = [m for m in state if state[m]["lam"] == lam]
        rhs, priors = [], []
        for name in names:
            s = state[name]
            prior = [s["rho"] * s["prior"].get("O|" + t, 0.0) for t in teams] + \
                    [s["rho"] * s["prior"].get("D|" + t, 0.0) for t in teams] + [0.0]
            col = [0.0] * size
            for r, w in zip(past, weight):
                value = r.get(name)
                if missing(value):
                    continue
                o, d = ix[r["off"]], k + ix[r["dfn"]]
                e = w * (value - s["mu"] - r["h"] * s["hf"] - (prior[o] - prior[d]))
                col[o] += e
                col[d] -= e
                col[2 * k] += e
            rhs.append(col)
            priors.append(prior)
        a = [list(row) for row in normal]
        for i in range(size):
            a[i][i] += 8.0 if i == 2 * k else float(lam)
        for name, x, prior in zip(names, solve(a, rhs), priors):
            s = state[name]
            full = [v + p for v, p in zip(x, prior)]
            off = {key[2:]: s["rho"] * v for key, v in s["prior"].items() if key[0] == "O"}
            dfn = {key[2:]: s["rho"] * v for key, v in s["prior"].items() if key[0] == "D"}
            off.update({t: full[ix[t]] for t in teams})
            dfn.update({t: full[k + ix[t]] for t in teams})
            out[name] = {"O": off, "D": dfn}
    return out


def gaps(rated, home, away):
    """{metric_off, metric_def, metric_net}: home minus away."""
    out = {}
    for name, r in rated.items():
        off = r["O"].get(home, 0.0) - r["O"].get(away, 0.0)
        dfn = r["D"].get(home, 0.0) - r["D"].get(away, 0.0)
        out[name + "_off"], out[name + "_def"], out[name + "_net"] = off, dfn, off + dfn
    return out


# ------------------------------------------------------------------ scoring

def linear(coef, feats):
    return sum(c * (0.0 if missing(feats.get(k)) else feats[k]) for k, c in coef.items())


def tree(node, x):
    """One LightGBM tree: [feature index, threshold, missing goes left, left, right]
    or a leaf value."""
    while isinstance(node, list):
        f, threshold, nan_left, left, right = node
        v = x[f]
        node = (left if nan_left else right) if missing(v) else (left if v <= threshold else right)
    return node


def boosted(model, feats):
    """Scored both ways round and averaged, as the research did, so the chance
    does not depend on which club is listed as home beyond the home term."""
    x = [feats.get(c) for c in model["columns"]]
    x = [None if missing(v) else v for v in x]
    flipped = [None if v is None else -v for v in x]
    a = sigmoid(sum(tree(t, x) for t in model["trees"]))
    b = sigmoid(sum(tree(t, flipped) for t in model["trees"]))
    return (a + 1.0 - b) / 2.0


def probability(spec, feats):
    """P(home wins) under one frozen member."""
    kind = spec["kind"]
    if kind == "logistic":
        return sigmoid(linear(spec["coef"], feats))
    if kind == "margin":         # expected points, then a fitted normal-ish link
        return sigmoid(spec["link"] * linear(spec["coef"], feats) / 10.0)
    if kind == "boosted":
        return boosted(spec, feats)
    raise ValueError("unknown model kind {!r}".format(kind))


def ensemble(members):
    """(probability, spread): the mean of the members' log odds, and their
    standard deviation -- how far the three disagree with each other."""
    z = [logit(min(max(p, 1e-9), 1 - 1e-9)) for p in members]
    mean = sum(z) / len(z)
    return sigmoid(mean), math.sqrt(sum((v - mean) ** 2 for v in z) / len(z))
