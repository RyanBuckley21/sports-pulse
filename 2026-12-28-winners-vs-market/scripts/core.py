"""Boards, pickers and judges for the boosted-ticket study. Read-only on the sports-pulse checkout.

    REPO=/path/to/sports-pulse (full git history, any commit from 2026-12-28 on)

Nothing dated after 2026-12-21 leaves `boards()`: the cutoff is applied to the capture AND the game.
"""
import datetime as dt
import itertools
import json
import math
import os
import subprocess
from collections import defaultdict

import numpy as np

REPO = os.environ.get("REPO", "/home/user/sports-pulse")
CUTOFF = "2026-12-21"
SURVEY = ["fanduel", "betmgm", "betrivers", "espnbet", "hardrockbet", "ballybet", "betparx", "fliff"]
# Two fixed halves of the survey, drawn once with seed 17 in run.py's `halves`.
SEED, DRAWS = 17, 10000

REFERENCE = [  # boost_log.REFERENCE_PROMOS, as offers here
    dict(id="b50-3leg-300", boost=.5, min=3, total=300),
    dict(id="b50-3leg-400", boost=.5, min=3, total=400),
    dict(id="b50-3leg-300-floor200", boost=.5, min=3, total=300, floor=-200),
    dict(id="b50-3leg-300-floor250", boost=.5, min=3, total=300, floor=-250),
    dict(id="b50-2leg-100", boost=.5, min=2, total=100),
]
STRUCTURES = [("1 leg", dict(min=1, max=1)), ("2+ legs, +100", dict(min=2, total=100)),
              ("3+ legs, +300", dict(min=3, total=300)),
              ("3+ legs, +300, floor -200", dict(min=3, total=300, floor=-200)),
              ("4+ legs, +300", dict(min=4, total=300))]
STAKE = 25.0
GRID = [dict(s, id="{:.0f}% | {} | {}".format(100 * b, n, "no limit" if c is None else "adds at most ${:.0f}".format(c)),
             boost=b, cap=None if c is None else c / STAKE, structure=n, limit=c)
        for b in (.2, .3, .5) for n, s in STRUCTURES for c in (None, 25.0, 10.0)]


def when(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def dec(a):
    return 1 + (a / 100 if a > 0 else 100 / -a)


def novig(h, a):
    x, y = 1 / dec(h), 1 / dec(a)
    return x / (x + y)


def power(h, a):
    x, y, lo, hi = 1 / dec(h), 1 / dec(a), .5, 3.0
    for _ in range(60):
        k = (lo + hi) / 2
        lo, hi = (k, hi) if x ** k + y ** k > 1 else (lo, k)
    return x ** k


def logit(p):
    return math.log(p / (1 - p))


def expit(z):
    return 1 / (1 + math.exp(-z))


def rows(name):
    with open(os.path.join(REPO, "data", name)) as fh:
        return [json.loads(x) for x in fh if x.strip()]


def game(snap):
    """One game's home chances by source, or None without a usable DraftKings and Pinnacle pair."""
    p = {b: (q["home"], q["away"]) for b, q in snap["prices"].items() if q.get("home") and q.get("away")}
    if "draftkings" not in p or "pinnacle" not in p:
        return None
    g = snap["game"]
    survey = {b: novig(*p[b]) for b in SURVEY if b in p}
    out = dict(sport=snap["sport"], id=str(g["id"]), home=g["home"], away=g["away"], start=g["start_utc"],
               day=g["game_date"], captured=snap["captured_at"], capture=snap["capture_date"],
               d=(dec(p["draftkings"][0]), dec(p["draftkings"][1])), american=p["draftkings"],
               DK=novig(*p["draftkings"]), PIN=novig(*p["pinnacle"]), survey=survey)
    out["DK-power"] = power(*p["draftkings"])
    out["MIX"] = (out["DK"] + out["PIN"]) / 2
    out["FD"] = survey.get("fanduel")
    if len(survey) >= 5:
        out["C"] = sum(survey.values()) / len(survey)
        rest = [v for b, v in survey.items() if b != "fanduel"]
        out["C7"] = sum(rest) / len(rest)
    return out


def snapshots():
    snaps = [r for r in rows("line_prices.jsonl") if r["type"] == "snapshot"
             and r["capture_date"] <= CUTOFF and r["game"]["start_utc"]
             and r["captured_at"] < r["game"]["start_utc"]]
    first = {}
    for r in snaps:                       # first capture of the day only
        first.setdefault(r["capture_date"], r["captured_at"][:13])
    return [r for r in snaps if r["captured_at"][:13] == first[r["capture_date"]]]


def same_day():
    days = defaultdict(list)
    for r in snapshots():
        if r["game"]["game_date"] == r["capture_date"]:
            g = game(r)
            if g:
                days[r["capture_date"]].append(g)
    return dict(sorted(days.items()))


def nfl_week():
    """Every NFL game on a morning's capture; the cluster is the week of its earliest Thursday-to-Monday slate."""
    days = defaultdict(list)
    for r in snapshots():
        if r["sport"] == "nfl" and r["game"]["game_date"] <= CUTOFF:
            g = game(r)
            if g:
                g["week"] = str(g["id"]).split("_")[1]
                days[(r["capture_date"], g["week"])].append(g)
    return {k: v for k, v in sorted(days.items()) if len(v) >= 6}


def results():
    return {tuple(r["key"]): r["home_result"] for r in rows("line_prices.jsonl")
            if r["type"] == "result" and r["key"][1] <= CUTOFF}


def later_prices():
    """{(sport, id): (home chance, captured, hours before the start)}: DraftKings' last pre-game pair on file."""
    out = {}

    def take(sport, gid, h, a, at, start):
        if h and a and at < start:
            k = (sport, str(gid))
            if k not in out or at > out[k][1]:
                out[k] = (novig(h, a), at, (start - at).total_seconds() / 3600)

    for r in rows("nba_prices.jsonl"):
        if r["type"] == "price" and "2026-12-03" <= r["slate_date"] <= CUTOFF and not r["moneyline_off"]:
            take("nba", r["event_id"], r["home_ml"], r["away_ml"], when(r["captured_at"]), when(r["start"]))

    def git(*a):
        return subprocess.check_output(["git", "-C", REPO, *a], text=True)
    path = "data/insights.games.json"
    # the store carried no start instant on these dates, so the price log's own is used
    starts = {(r["sport"], str(r["game"]["id"])): r["game"]["start_utc"] for r in snapshots()}
    for sha in git("log", "origin/main", "--first-parent", "--format=%H", "--since=2026-12-03T00:00Z",
                   "--until=2026-12-22T09:00Z", "--", path).split():
        store = json.loads(git("show", sha + ":" + path))
        for sport in ("nfl", "cfb"):
            for gid, g in store.get(sport, {}).items():
                o = g.get("odds") or {}
                start = starts.get((sport, str(gid)))
                if o.get("captured_at") and start and not o.get("moneyline_off") and g.get("status") == "Preview":
                    take(sport, gid, o.get("home_ml"), o.get("away_ml"), when(o["captured_at"]), when(start))
    return out


class Board:
    """Every ticket the calculator would try on a set of games, priced at DraftKings."""

    def __init__(self, games, longest=100):
        self.games = games
        self.legs = [(i, s) for i, g in enumerate(games) for s in (0, 1) if g["d"][s] <= dec(longest) + 1e-9]
        self.legs.sort(key=lambda l: (-games[l[0]]["d"][l[1]], l[0]))
        self.dec = np.array([games[i]["d"][s] for i, s in self.legs])
        self.of = np.array([i for i, _ in self.legs])
        self._size, self._p = {}, {}

    def chance(self, source):
        """`source` is a key on each game (home chance) or a list of home chances."""
        home = [g.get(source) for g in self.games] if isinstance(source, str) else source
        return np.array([np.nan if home[i] is None else home[i] if s == 0 else 1 - home[i] for i, s in self.legs])

    def size(self, n):
        if n not in self._size:
            idx = np.array(list(itertools.combinations(range(len(self.legs)), n)), dtype=np.int16).reshape(-1, n)
            if n > 1 and len(idx):
                f = np.sort(self.of[idx], axis=1)
                idx = idx[(f[:, 1:] != f[:, :-1]).all(axis=1)]
            self._size[n] = (idx, self.dec[idx].prod(axis=1), self.dec[idx].min(axis=1) if len(idx) else np.zeros(0))
        return self._size[n]

    def tickets(self, offer):
        """[(idx, decimal, boosted payout per $1)] by size: the fewest legs, one more, two more; larger only
        while nothing qualifies (offer-math.js `search`)."""
        lo = offer["min"]
        hi = min(offer.get("max") or 12, len(set(self.of.tolist())))
        out = []
        for n in range(lo, hi + 1):
            if n > lo + 2 and out:
                break
            idx, d, short = self.size(n)
            ok = np.ones(len(d), bool)
            if offer.get("total") is not None:
                ok &= d >= dec(offer["total"]) - 1e-9
            if offer.get("floor") is not None:
                ok &= short >= dec(offer["floor"]) - 1e-9
            if ok.any():
                extra = (d[ok] - 1) * offer["boost"]
                if offer.get("cap") is not None:
                    extra = np.minimum(extra, offer["cap"])
                out.append((idx[ok], d[ok], d[ok] + extra))
        return out

    def rank(self, offer, source, top=1):
        """The best tickets by `source`: [(claimed value per $1, legs, payout per $1)]."""
        p, best = self.chance(source), []
        for idx, _, pay in self.tickets(offer):
            ev = p[idx].prod(axis=1) * pay - 1
            ev = np.where(np.isnan(ev), -9, ev)
            for k in np.argsort(-ev, kind="stable")[:top]:
                best.append((float(ev[k]), tuple(int(x) for x in idx[k]), float(pay[k])))
        return sorted(best, key=lambda b: -b[0])[:top]

    def value(self, ticket, source, off=0.0):
        p = self.chance(source)[list(ticket[1])]
        return float(np.prod(np.maximum(0, p - off)) * ticket[2] - 1)

    def names(self, ticket):
        return tuple(sorted((self.games[self.legs[k][0]]["id"], self.legs[k][1]) for k in ticket[1]))


def interval(by_cluster, seed=SEED, draws=DRAWS):
    """Mean of cluster means, its 95% range over whole clusters and a two-sided sign-flip p."""
    x = np.array(list(by_cluster), float)
    n = len(x)
    if n < 2:
        return dict(mean=float(x.mean()) if n else None, lo=None, hi=None, p=None, n=n)
    rng = np.random.default_rng(seed)
    m = x[rng.integers(0, n, (draws, n))].mean(axis=1)
    if n <= 14:
        flips = np.array(list(itertools.product((1, -1), repeat=n)))
    else:
        flips = rng.choice((1, -1), (draws, n))
    p = float((np.abs((flips * x).mean(axis=1)) >= abs(x.mean()) - 1e-15).mean())
    return dict(mean=float(x.mean()), lo=float(np.quantile(m, .025)), hi=float(np.quantile(m, .975)), p=p, n=n)
