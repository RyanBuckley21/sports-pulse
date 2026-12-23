"""Teams and situations: does the same mistake keep coming back?

For learning_report.py, and for nothing else. WHY (owner, 2026-12-22): "Did we
consistently overestimate or underestimate certain teams or situations? Did injuries,
scheduling, opponent strength or other factors explain recurring errors?" The report
grouped picks by score, price and side and never by club, opponent or schedule.

A CLUB CANNOT BE JUDGED LIKE A GROUP OF PICKS. The report's bar is 100 picks, and the
NBA record holds about 35 a season on one club. But somebody is always the worst of 30.
So the question asked here is whether THE FURTHEST CLUB is further off than the furthest
of 30 fair ones: every game is drawn again a thousand times at the chance it was given,
and the largest miss of each draw is the yardstick. That one number allows for having
looked at every club. On 2026-12-22 Chicago had won 5 more of its 10 games in our picks
than priced, which luck alone does for some NBA club in 2 of 100 records, and for some
club in one of three leagues in 7.

EVERYTHING HERE WAS KNOWN BEFORE THE GAME: a club's usual price is from its earlier
games, and yesterday's schedule is yesterday's."""

import collections
import datetime
import functools
import math
import random

import roi_lab

CLUB_GAMES = 8      # fewer and a club has no pattern to speak of. A convention
DRAWS = 1000
PRIOR = 3           # earlier games before a club has a usual price. A convention
STRONG = (.4, .6)   # and so are these


def history(ledger, tab):
    """{"fair": {(league, club): {day: the market's chance for it}}, "days": {league:
    days the Picks tab recorded}}, from everything on record."""
    fair, days = collections.defaultdict(dict), collections.defaultdict(set)

    def add(sport, day, home, away, chance):
        fair[sport, home][day], fair[sport, away][day] = chance, None if chance is None else 1 - chance
    for r in roi_lab.ledger(ledger):
        away, home = r["matchup"].split(" @ ")
        add(r["sport"], r["date"], home, away, r["fair"] if r["side"] == home else 1 - r["fair"])
    for g in tab:
        row = g["primary"] or g["basis"]
        days[g["sport"]].add(g["slate"])
        if row:
            add(g["sport"], g["slate"], g["home"], g["away"], row["sides"]["home"]["market"])
    return {"fair": fair, "days": days}


def around(seen, sport, day, mine, other):
    """What was known about the opponent and the schedule of a pick on `mine`.
    "Neither played" needs the day before to have been recorded: a club that is only
    missing from the record has not been shown to have rested."""
    usual = [p for d, p in seen["fair"].get((sport, other), {}).items() if d < day and p is not None]
    usual = sum(usual) / len(usual) if len(usual) >= PRIOR else None
    before = str(datetime.date.fromisoformat(day) - datetime.timedelta(days=1))
    played = [before in seen["fair"].get((sport, club), {}) for club in (mine, other)]
    known = sport == "nba" and before in seen["days"].get(sport, ())
    return {"opponent": None if usual is None else "usually rated under 40%" if usual < STRONG[0] else "usually rated 60% or more" if usual >= STRONG[1] else "usually rated 40 to 60%",
            "the day before": None if not known else ("neither played", "its opponent played", "our pick played", "both played")[2 * played[0] + played[1]]}


def placed(tab, seen):
    """The same games, each knowing its surroundings for a pick on either side."""
    for g in tab:
        g["around"] = {"home": around(seen, g["sport"], g["slate"], g["home"], g["away"]), "away": around(seen, g["sport"], g["slate"], g["away"], g["home"])}
    return tab


@functools.lru_cache(maxsize=64)
def _furthest(games):
    """(club, games, won, expected, z, share of fair records with a miss as large), or
    None. `games` is a tuple of (one club, the other, its chance, whether it won)."""
    of = collections.defaultdict(list)
    for n, (one, other, p, _) in enumerate(games):
        of[one].append((n, 1))
        of[other].append((n, -1))
    clubs = {c: (at, math.sqrt(sum(games[n][2] * (1 - games[n][2]) for n, _ in at))) for c, at in sorted(of.items()) if len(at) >= CLUB_GAMES}
    if not clubs:
        return None

    names = sorted(of)
    at_ = {c: k for k, c in enumerate(names)}
    pairs = [(at_[one], at_[other], p) for one, other, p, _ in games]
    wide_ = [(k, clubs[c][1]) for k, c in enumerate(names) if c in clubs]

    def largest(won):
        off = [0.0] * len(names)
        for (one, other, p), w in zip(pairs, won):
            off[one] += w - p
            off[other] -= w - p
        return max(((off[k] / wide, names[k]) for k, wide in wide_), key=lambda x: abs(x[0]))
    z, club = largest([g[3] for g in games])
    luck, at = random.Random(17), clubs[club][0]
    as_far = sum(abs(largest([luck.random() < g[2] for g in games])[0]) >= abs(z) for _ in range(DRAWS))
    return (club, len(at), sum(games[n][3] if s > 0 else 1 - games[n][3] for n, s in at),
            sum(games[n][2] if s > 0 else 1 - games[n][2] for n, s in at), z, (as_far + 1) / (DRAWS + 1), len(clubs))


def clubs(items, names, chance="fair"):
    """A row for each league: its furthest club, and how often luck alone does as much
    somewhere. `looks` is how many leagues were asked, which the bar rises with."""
    out = []
    for sport, league in names.items():
        mine = tuple((i["teams"][0], i["teams"][1], i[chance], i["won"]) for i in items if i["sport"] == sport and i["won"] is not None and i[chance] is not None and i.get("teams"))
        got = _furthest(mine) if mine else None
        if got:
            out.append({"league": league, "games": len(mine), "club": got[0], "n": got[1], "won": got[2], "expected": got[3], "z": got[4], "luck": got[5], "clubs": got[6]})
    for r in out:
        r["looks"] = len(out)
        r["beyond"] = r["luck"] * len(out) < .05
    return out


def _logit(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def corrected(p, shift, stretch):
    """A home side's chance after the correction a test proposes."""
    return 1 / (1 + math.exp(-(shift + stretch * _logit(p))))


def correction(items):
    """(shift, stretch) that would have fitted these games best: over 1 the chances were
    too timid, under 1 too sure, and a shift is the home side's. Two numbers, rounded,
    so that what is tested later is what was written down."""
    a, b = 0.0, 1.0
    xs = [(_logit(i["ours"]), i["home"]) for i in items]
    for _ in range(30):
        g0 = g1 = h00 = h01 = h11 = 0.0
        for x, y in xs:
            p = 1 / (1 + math.exp(-(a + b * x)))
            w = p * (1 - p)
            g0, g1, h00, h01, h11 = g0 + y - p, g1 + (y - p) * x, h00 + w, h01 + w * x, h11 + w * x * x
        det = h00 * h11 - h01 * h01
        if det < 1e-9:
            break
        step = (h11 * g0 - h01 * g1) / det, (h00 * g1 - h01 * g0) / det
        a, b = a + max(-1, min(1, step[0])), b + max(-1, min(1, step[1]))
        if max(map(abs, step)) < 1e-9:
            break
    return round(a, 2), round(b, 2)
