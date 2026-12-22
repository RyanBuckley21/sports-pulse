"""The weekly and monthly learning reports.

WHY (owner, 2026-12-22): learn from every pick and every pass, "distinguish
persistent patterns from random variation", and change nothing because of a
streak. The grading already exists in five places, so this reads and adds up:
  signal_report's ledger   the model's graded picks, at their prices
  decision_log             what the Picks tab said, and what it passed on
  boost_log, line_shop     reference tickets and price edges
  claude/forward-test-data the frozen challengers and the reviewer (--forward)

IT CHANGES NOTHING. No other file reads what it writes, and a test keeps it that
way. It can say a pattern is worth testing. It can never say a weight, a price
limit or a rule should move in production: that needs a forward test and the
owner's approval, recorded in learning/register.json.

A RESULT IS NOT A DECISION (owner, same day: "a winning bet can still have been a
poor decision"). So each question has its own table and none borrows another's:
  who won             right picks, over every pick named, priced or not
  was the chance right our number and the market's, on the same games
  was the price good  the price taken against the CLOSING no-vig chance
  did it pay          recommended bets only
  was passing right   the passes, hypothetical, by reason
The closing price is the better judge of one decision. Over 96 sides priced in
the morning (2026-12-08 to 12-21) its verdict varied by 7 points from side to
side, and a result by about 80, so it says the same with far fewer bets.

HOW A PATTERN IS JUDGED. Each group of picks is compared with the market's own
no-vig chance on the same picks, because a hit rate alone only says how short the
prices were (0.98 correlation, 2026-12-22). Ranges treat a day's games as one
draw, use Student's t for the number of days, and are left out under RANGE_DAYS.
Looking at many groups turns something up by luck, so the bar rises with the
number looked at (Bonferroni), and the pattern has to point the same way in both
halves of its history. Below MIN_N picks or MIN_DAYS days nothing is judged: at
100 picks a win rate is still only known to about ten points.

  python3 learning_report.py                   the last full week, to the screen
  python3 learning_report.py --monthly         the last full month
  python3 learning_report.py --due DIR         writes what is due and missing: the job
"""

import argparse
import collections
import datetime
import functools
import json
import math
import os
import sys

import boost_log
import decision_log
import line_shop
import parlay_boost
import prediction_cards
import roi_lab
import signal_report
import slate_clock

ROOT = os.path.dirname(os.path.abspath(__file__))
REGISTER = os.path.join(ROOT, "learning", "register.json")
REPORTS = os.path.join(ROOT, "reports", "learning")
VERDICTS = "verdicts.jsonl"     # beside the reports: each finished test, once
STATES = ("Insufficient evidence", "Continue monitoring", "Worth testing", "Forward test in progress",
          "Validated improvement", "Rejected hypothesis", "Recommended for production")
MIN_N, MIN_DAYS = 100, 20
RANGE_DAYS = 5          # fewer days than this and a range would be a guess about a guess
CATCH_UP = 14           # days a missed monthly report is still written late
NAMES = {"nfl": "NFL", "nba": "NBA", "cfb": "College"}
RULES = {
    "price_too_short": "The price needs more than the market's chance",
    "inside_allowance": "Worth less than the 2-point error in the chance",
    "outside_range": "Outside −250 to +100",
    "no_second_book": "No second book to check the price against",
    "pinnacle_disagrees": "Pinnacle does not agree",
    "price_not_confirmed": "Price not confirmed in the last 15 minutes",
    "expired_before_published": "Price ran out before the page went up",
    "not_proven_shown": "No proof the page showed it in time",
    "unverified_starter": "Starting quarterback unverified",
    "missing_statistics": "Team statistics missing",
    "line_off": "The book took the line down",
    "no_price": "No two-sided price",
}


# ------------------------------------------------------------------ arithmetic

def tail(t, df):
    """Two-sided chance of a Student t at least this far out, for whole degrees
    of freedom (Abramowitz and Stegun 26.7.3 and 26.7.4)."""
    angle, odd = math.atan(abs(t) / math.sqrt(df)), df % 2
    c = math.cos(angle)
    term = c if odd else 1.0
    total = term if df > 1 else 0.0
    for k in range(3 if odd else 2, df - 1, 2):
        term *= (k - 1) / k * c * c
        total += term
    inside = 2 / math.pi * (angle + math.sin(angle) * total) if odd else math.sin(angle) * total
    return max(0.0, 1 - inside)


@functools.lru_cache(maxsize=None)
def reach(level, df):
    """How many standard errors out leaves `level` outside."""
    low, high = 0.0, 1e4
    for _ in range(60):
        mid = (low + high) / 2
        low, high = (mid, high) if tail(mid, df) > level else (low, mid)
    return high


def spread(items, value, level=.05):
    """(mean, low, high, p) with a day's picks moving together: the cluster-robust
    error of a mean, by Student's t on the number of days. The first cut used
    1.96 whatever the days, which over 5 of them misses about one time in eight
    instead of one in twenty. None under RANGE_DAYS, or when nothing varied: ten
    losses in ten is not a range of zero width."""
    days = collections.defaultdict(list)
    for item in items:
        days[item["day"]].append(value(item))
    n, df = sum(map(len, days.values())), len(days) - 1
    if len(days) < RANGE_DAYS:
        return None
    mean = sum(map(sum, days.values())) / n
    square = sum(sum(v - mean for v in vals) ** 2 for vals in days.values()) * len(days) / df
    error = math.sqrt(square) / n
    if error < 1e-12:
        return None
    wide = reach(level, df) * error
    return mean, mean - wide, mean + wide, tail(mean / error, df)


def gap(item):
    return item["won"] - item["fair"]


def back(item):
    return item["profit"]


def decided(items):
    """Won or lost. A push is a stake returned: in the money, not in a win rate."""
    return [i for i in items if i["won"] is not None]


def judge(items, looked):
    """The state of one pattern. `looked` is how many were examined with it."""
    days = sorted({i["day"] for i in items})
    if len(items) < MIN_N or len(days) < MIN_DAYS:
        return STATES[0]
    whole = spread(items, gap)
    if not whole or whole[3] * looked >= .05:
        return STATES[1]
    half = days[len(days) // 2]
    parts = [[gap(i) for i in items if (i["day"] < half) is first] for first in (True, False)]
    same = all(p and (sum(p) > 0) == (whole[0] > 0) for p in parts)
    return STATES[2] if same else STATES[1]


# ----------------------------------------------------------------- the records

HELD = {"unverified_starter", "missing_statistics"}


def _item(day, sport, outcome, fair, decimal, price, profit=None, **more):
    won = {"won": 1, "lost": 0}.get(outcome)
    if profit is None and outcome:
        profit = {"won": (decimal or 1.0) - 1, "lost": -1.0}.get(outcome, 0.0)
    return dict(more, day=day, sport=sport, outcome=outcome, won=won, fair=fair, decimal=decimal, price=price, profit=profit)


def ledger_picks(rows, config=None):
    """The model's graded picks with a two-sided price, one a game. `offered` is
    False for a lean the site graded and never offered as a pick: priced past the
    limit, or on a game it held back. signal_report prints those apart too."""
    rules, out = (config or {}).get("betting_signals") or {}, []
    for r in roi_lab.ledger(rows):
        home = r["matchup"].split(" @ ")[1]
        cap = (rules.get(r["sport"]) or {}).get("max_break_even")
        out.append(_item(r["date"], r["sport"], {1: "won", 0: "lost", None: "push"}[r["won"]], r["fair"], r["decimal"], r["price"],
                         offered=not (cap and 1 / r["decimal"] > cap + 1e-9) and not HELD & set(r["flags"]),
                         tags={"score": _score(r["score"]), "season": r["phase"], "side": "home" if r["side"] == home else "away",
                               "quarterback": "one is out" if "home_qb_out" in r["flags"] or "away_qb_out" in r["flags"] else None}))
    return out


# ESPN's code for a club where nflverse, which names our NFL games, has another.
_CLUB = {"WSH": "WAS", "LAR": "LA"}


def closes(folder):
    """{(sport, id) or, for the NFL, (sport, Eastern day, home): (home, away)}: the
    no-vig chances at DraftKings' last price before the start, from the forward
    test's own log of them."""
    out = {}
    for fact in (r["fact"] for r in _read(folder, "closing.jsonl")):
        for book in fact["books"]:
            fair = parlay_boost.no_vig(book.get("home_close"), book.get("away_close"))
            if book["basis"] == "close" and "draft" in book["provider"].lower() and fair:
                day = str(slate_clock.eastern_date(decision_log.instant(fact["start"])))
                key = (fact["sport"], day, _CLUB.get(fact["home"], fact["home"])) if fact["sport"] == "nfl" else (fact["sport"], str(fact["id"]))
                out[key] = fair
    return out


def _at_close(g, side, shut):
    """What one unit at this price was worth by the closing chance, or None."""
    fair = shut.get(("nfl", g["slate"], g["home"]) if g["sport"] == "nfl" else tuple(g["key"].split("|", 1)))
    return None if not fair or not side["decimal"] else fair[side["key"] == "away"] * side["decimal"] - 1


def sides(tab, status, shut):
    """The graded side of every game with this status, as items."""
    return [_item(g["slate"], g["sport"], g["side"]["outcome"], g["side"]["market"], g["side"]["decimal"], g["side"]["american"],
                  g["side"]["profit"], code=g["side"]["code"], stated=g["side"].get("after_allowance"),
                  minutes=g["side"].get("minutes"), close=None if g["side"]["outcome"] == "void" else _at_close(g, g["side"], shut))
            for g in tab if g["status"] == status]


def named(tab, view):
    """Every winner a view named, priced or not: the first cut dropped a pick on a
    game with no price, so a wrong one could leave the record."""
    return [_item(g["slate"], g["sport"], g[view]["outcome"], g[view]["market"], None, None) for g in tab if g[view]]


def stated(tab):
    """Games where OUR model printed one chance, with the market's beside it. A
    range is not a chance, so a game with an unverified quarterback is left out."""
    out = []
    for g in tab:
        row, result = g["primary"], g["result"]
        if not row or not result or result["winner"] not in decision_log.KEYS or (row["unverified"] or {}).get("if_out"):
            continue
        home = row["sides"]["home"]
        if home["model"] is not None and home["market"] is not None:
            out.append({"day": g["slate"], "ours": home["model"], "market": home["market"], "home": int(result["winner"] == "home")})
    return out


def page_picks(table, view):
    """The Picks tab's own picks in one view, from the primary decision."""
    out = []
    for g in table:
        p = g[view]
        if not p or p["outcome"] not in ("won", "lost") or p["market"] is None or not p["decimal"]:
            continue
        row, side = g["primary"], g["primary"]["sides"][p["key"]]
        read = decision_log.instant((row["price"] or {}).get("seen_at"))
        rest = (row["inputs"] or {}).get("rest")
        out.append(_item(g["slate"], g["sport"], p["outcome"], p["market"], p["decimal"], p["american"], tags={
                        "score": _score(p["score"]) if p["score"] is not None else None, "season": row["phase"], "side": p["key"],
                        "quarterback": "unverified" if row["unverified"] else "listed" if row["warnings"] else "nothing listed" if g["sport"] == "nfl" else None,
                        "model against market": None if side["model"] is None else _band(100 * (side["model"] - side["market"]), (-5, 0, 5), " points"),
                        "stated value": None if p["value"] is None else _band(100 * p["value"], (-5, -2, 0, 3), "%"),
                        "hours to the start": _band(row["minutes_to_start"] / 60, (4, 8, 12), "h"),
                        "price age": None if not read else _band((decision_log.instant(row["seen_at"]) - read).total_seconds() / 3600, (1, 6), "h"),
                        "rest": None if rest is None else "more" if (rest > 0) == (p["key"] == "home") and rest else "less" if rest else "even",
                        "rule": p["code"], "win model fit": row["versions"]["win_model"] if g["sport"] == "nfl" else None}))
    return out


PRICE_CUTS = (-400, -200, -110, 100)


def _band(x, cuts, unit):
    if x < cuts[0]:
        return "under {}{}".format(cuts[0], unit)
    for low, high in zip(cuts, cuts[1:]):
        if x < high:
            return "{} to {}{}".format(low, high, unit)
    return "{}{} or more".format(cuts[-1], unit)


def _score(s):
    return "90–100" if s >= 90 else "{}–{}".format(int(s) // 10 * 10, int(s) // 10 * 10 + 9)


def groups(items):
    """Every group looked at: {(league, what): items}. Within each league, since a
    college score of 60 and an NBA one are different numbers. A group holding
    nearly the whole league repeats its line, so it is not a second look."""
    out = collections.OrderedDict()
    for i in items:
        league = NAMES[i["sport"]]
        cuts = dict(i["tags"], price=_band(i["price"], PRICE_CUTS, ""), market="favorite" if i["fair"] > .5 else "underdog")
        out.setdefault((league, "all"), []).append(i)
        for what, which in cuts.items():
            if which is not None:
                out.setdefault((league, "{}: {}".format(what, which)), []).append(i)
    return {k: v for k, v in out.items() if k[1] == "all" or len(v) <= .95 * len(out[k[0], "all"])}


# --------------------------------------------------------------------- writing

def pct(x, sign=False):
    return "—" if x is None else "{:{}.1f}%".format(100 * x, "+" if sign else "").replace("-", "−")


def span(got):
    return "—" if not got else "{} to {}".format(pct(got[1], True), pct(got[2], True))


def table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + " --- |" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows] + [""]


def points(x):
    return "—" if x is None else "{:+.1f}".format(100 * x).replace("-", "−")


def judged(items):
    """In a table of results: is there enough here to say anything?"""
    enough = len(items) >= MIN_N and len({i["day"] for i in items}) >= MIN_DAYS
    return "Enough to judge" if enough else "Too few to judge"


def money(name, when, items):
    """What a list of bets returned. Pushes, bets given back and bets still waiting
    are always shown: decision_log.tally is the one way they are counted."""
    t = decision_log.tally(items)
    staked = [i for i in items if i["outcome"] in ("won", "lost", "push")]
    return [name, when, t["n"], "{won}–{lost}–{push}".format(**t), "{void} / {waiting}".format(**t),
            "{:+.1f}".format(t["units"]).replace("-", "−") if staked else "—", pct(t["roi"], True), span(spread(staked, back)), judged(staked)]


MONEY = ["", "When", "Bets", "Won–lost–pushed", "Given back / waiting", "Units", "Return", "95% range", "Evidence"]


def right(name, when, items, silent=None):
    """How often a list of picks named the winner, against what prices expected."""
    done = decided(items)
    priced = [i for i in done if i["fair"] is not None]
    return [name, when, len(items), "—" if silent is None else silent, len(done), pct(sum(i["won"] for i in done) / len(done)) if done else "—",
            pct(sum(i["fair"] for i in priced) / len(priced)) if priced else "—",
            points(sum(map(gap, priced)) / len(priced)) if priced else "—", span(spread(priced, gap)), judged(priced)]


RIGHT = ["", "When", "Picks named", "Named no winner", "Finished", "Right", "Prices expected", "Difference, points", "95% range", "Evidence"]


def closing(rows, since=None, until=None):
    """The move toward our picks from our first sighting to the last pre-game
    price, by league. The one baseline this repository trusts (odds_first_seen)."""
    out = []
    graded = [r for g in signal_report.latest_run_rows(rows).values() for r in g if r.get("clv_first_delta") is not None
              and r.get("sport") in NAMES and (not since or r["date"] >= since) and (not until or r["date"] <= until)]
    for sport in NAMES:
        got = [{"day": r["date"], "x": r["clv_first_delta"]} for r in graded if r["sport"] == sport]
        if got:
            s = spread(got, lambda i: i["x"])
            out.append([NAMES[sport], len(got), "{:+.2f} points".format(100 * sum(i["x"] for i in got) / len(got)).replace("-", "−"), span(s)])
    return out


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else None


def passes(passed, period=lambda items: items):
    """How each reason for passing has done, on the side the page would have named.
    HYPOTHETICAL: nobody was told to bet these. [(row, items)], most used first."""
    by, out = collections.defaultdict(list), []
    for i in passed:
        if i["outcome"] in ("won", "lost", "push"):
            by[i["code"]].append(i)
    for code, items in sorted(by.items(), key=lambda kv: -len(kv[1])):
        got, days = spread(items, back), len({i["day"] for i in items})
        word = (STATES[0] if len(items) < MIN_N or days < MIN_DAYS or not got else "Prevents losses" if got[2] < 0
                else "Shuts out winners: worth testing a looser rule" if got[1] > 0 else "No measurable effect yet")
        shut = [i["close"] for i in items if i["close"] is not None]
        out.append([RULES.get(code, code), len(period(items)), len(items), pct(mean(map(back, items)), True), span(got),
                    "{} of {}".format(sum(c <= 0 for c in shut), len(shut)) if shut else "—", word])
    return out


def quality(name, items):
    """Was it a good price, whatever happened? By the closing chance."""
    out = []
    for word, test in (("Good price", lambda c: c > 0), ("Poor price", lambda c: c <= 0)):
        got = [i for i in items if i["close"] is not None and i["won"] is not None and test(i["close"])]
        out.append(["{}: {}".format(name, word.lower()), sum(i["won"] for i in got), sum(1 - i["won"] for i in got), pct(mean(i["close"] for i in got), True)])
    return out


def comparable(bets, passed):
    """[{day, x, c}], a bet each: its return, and its value at the close, less the
    average of the passes in the same league at a similar price."""
    pool, out = collections.defaultdict(list), []

    def cell(i):
        return i["sport"], _band(i["price"], PRICE_CUTS, "")
    for i in decided(passed):
        pool[cell(i)].append(i)
    for b in decided(bets):
        like = pool.get(cell(b))
        if like:
            shut = mean(i["close"] for i in like if i["close"] is not None)
            out.append({"day": b["day"], "x": b["profit"] - mean(map(back, like)),
                        "c": None if shut is None or b["close"] is None else b["close"] - shut})
    return out


def calibration(items):
    """`items`: {day, fair, won}. Turned to the side the number favored."""
    out = []
    for low in (50, 60, 70, 80, 90):
        got = [i for i in items if low <= 100 * max(i["fair"], 1 - i["fair"]) < low + 10 + (low == 90)]
        got = [dict(i, fair=max(i["fair"], 1 - i["fair"]), won=i["won"] if i["fair"] >= .5 else 1 - i["won"]) for i in got]
        if got:
            out.append(["{}–{}%".format(low, low + 10), len(got), pct(mean(i["fair"] for i in got)), pct(mean(i["won"] for i in got)), span(spread(got, gap))])
    return out


def _loss(p, won):
    return -math.log(min(max(p if won else 1 - p, 1e-6), 1.0))


def forecasters(items, names):
    """Log loss, Brier and right, for each name on the SAME games, with its gap to
    the last name. Below zero is better."""
    out = []
    for n in names:
        difference = spread(items, lambda i: _loss(i[n], i["home"]) - _loss(i[names[-1]], i["home"])) if n != names[-1] else None
        out.append([n, len(items), pct(mean((i[n] > .5) == bool(i["home"]) for i in items)), "{:.4f}".format(mean(_loss(i[n], i["home"]) for i in items)),
                    "{:.4f}".format(mean((i[n] - i["home"]) ** 2 for i in items)),
                    "—" if not difference else "{:+.4f}, {:+.4f} to {:+.4f}".format(*difference[:3]).replace("-", "−")])
    return out


def boosted(tickets, when):
    done = [t for t in tickets if t["outcome"] in ("won", "lost")]
    legs = {(l["sport"], l["id"], l["side"]) for t in tickets for l in t["legs"]}
    units = ["{:+.1f}".format(sum(t[k] for t in done)).replace("-", "−") if done else "—" for k in ("unboosted", "profit")]
    return [when, len(tickets), len(legs), "{} of {}".format(sum(t["outcome"] == "won" for t in done), len(done)),
            pct(mean(t["win_prob"] for t in done))] + units + ["{} / {}".format(
                sum(t["outcome"] == "reduced" for t in tickets), sum(t["outcome"] is None for t in tickets))]


# -------------------------------------------------------------- the forward test

def _read(folder, name):
    path = os.path.join(folder or "", "live", name)
    if not folder or not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def forward(folder, plan, since, until):
    """{"count", "models", "reviewer"} from the forward test's own record, or None
    when it was not read. The verdicts are its own report's to give."""
    if not folder or not os.path.isdir(os.path.join(folder, "live")):
        return None
    ends = {r["key"]: r["winner"] for r in _read(folder, "results.jsonl") if r.get("winner") in decision_log.KEYS}
    counted = {r["key"]: r for r in _read(folder, "predictions.jsonl") if not r["pilot"] and r["eligible"] and r["slot"] == "morning"
               and (r.get("slate_date") or "") <= until}
    done = [dict(r, winner=ends["{sport}|{id}".format(**r)]) for r in counted.values() if "{sport}|{id}".format(**r) in ends]
    out = {"count": [], "models": [], "reviewer": []}
    for sport in plan:
        mine = [r for r in done if r["sport"] == sport]
        out["count"].append([NAMES[sport], sum(r["sport"] == sport for r in counted.values()),
                             sum((r.get("slate_date") or "") >= since for r in mine), len(mine), "{:,}".format(plan[sport])])
        items = []
        for r in mine:
            models, now = r.get("models") or {}, ((r.get("market") or {}).get("decision") or {}).get("fair_home")
            ours, theirs = models.get("production", models.get("production_score")), models.get(sport + "_ensemble")
            if ours and theirs and now is not None:
                items.append({"day": r["slate_date"], "home": int(r["winner"] == "home"), "Production": ours["prob"], "Challenger": theirs["prob"], "Market": now})
        out["models"] += [[NAMES[sport] + ": " + x[0]] + x[1:] for x in forecasters(items, ("Production", "Challenger", "Market"))] if items else []
    # ONE ROW A FORECASTER. Production and the challenger are each reviewed on the
    # same game, usually the same side: added together they counted it twice.
    reviews = [r for r in _read(folder, "reviews.jsonl") if not r["pilot"] and r["prediction"] in counted]
    for who, test in (("Production", lambda f: f.startswith("production")), ("Challenger", lambda f: not f.startswith("production"))):
        for word, serious in (("serious objection", True), ("none", False)):
            got = [{"day": counted[r["prediction"]].get("slate_date"), "won": int(ends[k] == r["side"]), "fair": r["chance"]}
                   for r in reviews if test(r["forecaster"]) for k in ["|".join(r["prediction"].split("|")[:2])]
                   if k in ends and any(o["material"] for o in r["objections"]) is serious]
            out["reviewer"].append(["{}, {}".format(who, word), len(got), pct(mean(i["won"] for i in got)), pct(mean(i["fair"] for i in got)), span(spread(got, gap))])
    return out


# ------------------------------------------------------------- rules under test

# What a proposal has to say before it is tested (owner, 2026-12-22).
FIELDS = ("problem", "evidence", "uncertainty", "change", "expected", "risks", "test", "adopt_if", "reject_if", "undo")


def incomplete(proposal):
    """What a proposal has not said. It is not tested until this is empty."""
    missing = [f for f in FIELDS + ("id", "title", "registered", "against", "rule", "plan") if not proposal.get(f)]
    missing += ["expected " + k for k in ("accuracy", "calibration", "profitability") if not (proposal.get("expected") or {}).get(k)]
    return missing + ["rule: " + k for k in proposal.get("rule") or {} if k not in prediction_cards.PRODUCTION]


def _choice(row, rule):
    """The side a rule would have bet on this page, or None. The same function as
    the page, the same prices, the same proof that a reader could have acted."""
    got = [(answer["after_allowance"], k) for k in decision_log.KEYS for answer in [decision_log.replay(row, k, rule)]
           if answer["status"] == "BET" and decision_log.offered(row["published_at"], answer.get("expires_at"))]
    return max(got)[1] if got else None


def in_test(day, proposal):
    """Whether a decision made for `day` belongs to the test. THE DAY OF THE
    DECISION, never the day its result was posted: a late score for a game played
    by the last day still counts, and a game after it never does. The first cut
    checked the start only, so with 99 bets at the deadline one more on January 1
    turned a rejected rule into the owner's decision (found by the owner's
    reviewer, 2026-12-22)."""
    return proposal["registered"] < day <= proposal["plan"]["by"]


def trial(tab, proposal, shut, until=None):
    """The proposed rule beside the one in use, at each game's one daily decision,
    for the days in_test allows. An item for every game both looked at: `x` and
    `c` are new less old, in units and in value at the close. A rule that does not
    bet is worth zero.

    `wait` marks a different bet whose worth can still change after `until`, the
    last day the report has seen: decision_log reads a result again for
    RECHECK_DAYS, and a run that could not read the closing prices knows none."""
    out = []
    for g in tab:
        row = g["primary"]
        if not row or not in_test(row["slate"], proposal) or row["versions"]["rule"] != proposal["against"]:
            continue
        old, new = _choice(row, None), _choice(row, proposal["rule"])
        item = {"day": row["slate"], "key": g["key"], "old": old, "new": new, "x": None, "c": None, "wait": False,
                "winner": (g["result"] or {}).get("winner")}
        if old == new:
            item.update(x=0.0, c=0.0)
        else:
            def worth(key):
                if key is None:
                    return 0.0, 0.0
                side = decision_log._graded(row, key, g["result"])
                return (side["profit"], _at_close(g, side, shut)) if side["outcome"] != "void" else (None, None)
            for k, a, b in zip(("x", "c"), worth(new), worth(old)):
                item[k] = None if a is None or b is None else a - b
            final = datetime.date.fromisoformat(row["slate"]) + datetime.timedelta(days=decision_log.RECHECK_DAYS)
            item["wait"] = until is not None and (until < str(final) or not shut)
        out.append(item)
    return out


def verdict(items, proposal, registered, until):
    """(state, words, figures). READ ONCE, on the first bets by day that reach both
    planned numbers, and on those only: looking every week and stopping on a good
    one finds a winner in any noise. `registered` is every rule ever put forward,
    dropped ones too, and the bar rises with it. `until` is the last day seen in
    full, NOT the day of writing: a report for the week to December 27, made up on
    January 2, has not seen the test's last four days.

    Nothing is read while a bet it would rest on can still change (`wait`). A
    result that is late but in time counts on the day the bet was made. While the
    test runs the figures are of every different bet so far; once it is read, of
    the bets it was read on and no others."""
    plan = proposal["plan"]
    items = sorted((i for i in items if in_test(i["day"], proposal)), key=lambda i: (i["day"], i["key"]))
    first, found, days, waits, seen, full = [], [], set(), 0, 0, False
    for i in items:
        if full:
            break
        seen += 1
        if i["old"] == i["new"]:
            continue
        found.append(i)
        waits += bool(i.get("wait"))
        if i["x"] is not None and i["c"] is not None:
            first.append(i)
            days.add(i["day"])
            full = len(first) >= plan["bets"] and len(days) >= plan["days"]

    def figures(bets):
        return {"compared": seen, "different": len(bets), "units": sum(i["x"] or 0 for i in bets), "close": mean(i["c"] for i in bets if i["c"] is not None),
                "games": [{k: i.get(k) for k in ("day", "key", "old", "new", "x", "c", "winner")} for i in bets]}
    lost = len(found) - len(first)
    so_far = "{} of {} different bets, over {} day{} ({} needed){}".format(
        len(first), plan["bets"], len(days), "" if len(days) == 1 else "s", plan["days"], ", and {} without a result or a closing price".format(lost) if lost else "")
    if waits and (full or until >= plan["by"]):
        return "Under test", "{}. No later game counts. Waiting until {} can no longer change.".format(
            so_far, "1 result" if waits == 1 else "{} results".format(waits)), figures(found)
    if not full:
        if until >= plan["by"]:
            return "Rejected", "Only {} by {}. Too few to judge: drop it.".format(so_far, plan["by"]), figures(first)
        return "Under test", so_far + ". No verdict before then.", figures(found)
    whole = spread(first, lambda i: i["c"], .05 / registered)
    half = sorted(days)[len(days) // 2]
    met = bool(whole and whole[1] > 0 and sum(i["x"] for i in first) > 0
               and all(sum(i["c"] for i in first if (i["day"] < half) is part) > 0 for part in (True, False)))
    if met:
        return "Your decision", "Met every condition set before it began. It changes nothing unless you approve it.", figures(first)
    return "Rejected", "Reached its planned number and did not meet its conditions. The rule stays.", figures(first)


def finished(proposal, book, until):
    """The verdict already on file, or None. ONCE READ IT IS KEPT, not worked out
    again: a later game, a late score, a price file that did not load or one more
    rule in the register would each have changed the answer. A report for an
    earlier period (a monthly one, made up late) does not know it yet."""
    return next((v for v in book if v["proposal"] == proposal["id"] and v["read_to"] <= until), None)


def load_verdicts(folder):
    path = os.path.join(folder, VERDICTS)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def load_register(path=REGISTER):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


# ------------------------------------------------------------------- the report

def _today(now):
    """The Eastern day, which starts at 5 AM here: before that, last night's games
    are not graded yet."""
    return datetime.date.fromisoformat(str(slate_clock.eastern_date(now - datetime.timedelta(hours=decision_log.PRIMARY_FROM))))


def period(now, monthly):
    """(since, until, title, file name). THE LAST FULL ONE, whatever day this runs:
    a week ends on the Monday before the latest Tuesday, so a report written late
    is the same report."""
    today = _today(now)
    if monthly:
        last = (today - datetime.timedelta(days=1)).replace(day=1) - datetime.timedelta(days=1)
        return str(last.replace(day=1)), str(last), last.strftime("%B %Y"), "monthly-" + str(last)[:7]
    end = today - datetime.timedelta(days=(today.weekday() - 1) % 7)
    since, until = end - datetime.timedelta(days=7), end - datetime.timedelta(days=1)
    return str(since), str(until), "{} to {}".format(since, until), "weekly-" + str(end)


def due(now, folder):
    """[monthly?] for each report that should exist and does not. Weekly from
    Tuesday, once Monday night is graded; monthly from the 2nd. THE FILE IS THE
    RECORD THAT IT WAS WRITTEN, so a second run writes nothing, and a day of
    failed runs is made up by the next one."""
    today = _today(now)
    out = []
    for monthly in (False, True):
        if monthly and not 2 <= today.day <= 2 + CATCH_UP:
            continue
        if not os.path.exists(os.path.join(folder, period(now, monthly)[3] + ".md")):
            out.append(monthly)
    return out


def lessons(offered, bets, passed, ours, found, reasons, trials, problems, tests):
    """The last word: [what was learned], [what should change]. Only what clears a
    bar fixed in this file is ever put forward, and never as more than a test or a
    question for the owner."""
    learned, change = [], []

    def say(label, text):
        learned.append("- **{}:** {}".format(label, text))
    done = decided(offered)
    whole = spread(done, gap)
    if whole and judged(done) == "Enough to judge":
        word = "more than luck explains" if whole[3] < .05 else "within what luck explains"
        paid = spread(offered, back)
        say("Published picks", "won {} where prices expected {}, over {} picks. The difference is {} points ({}), {}. Betting every one returned {} "
            "({}); the book’s margin alone costs {}.".format(
                pct(mean(i["won"] for i in done)), pct(mean(i["fair"] for i in done)), len(done), points(whole[0]), span(whole), word,
                pct(mean(map(back, offered)), True), span(paid), pct(mean(1 - i["fair"] * i["decimal"] for i in done))))
    else:
        say("Published picks", "{} finished with a price. Too few to judge.".format(len(done)))
    if ours:
        gap_ = spread(ours, lambda i: _loss(i["ours"], i["home"]) - _loss(i["market"], i["home"]))
        say("Our chances", "over {} games our number was {} than the market’s. {}".format(
            len(ours), "worse" if mean(_loss(i["ours"], i["home"]) - _loss(i["market"], i["home"]) for i in ours) > 0 else "better",
            "Too few to judge." if len(ours) < MIN_N else "Range {:+.4f} to {:+.4f}.".format(*gap_[1:3]).replace("-", "−") if gap_ else ""))
    n = len(decided(bets))
    say("Recommended bets", "none has finished, so nothing is known about what the rule returns." if not n else
        "{} finished. {}".format(n, "Too few to judge the rule by its return." if n < MIN_N else "Return {}, range {}.".format(
            pct(decision_log.tally(bets)["roi"], True), span(spread([b for b in bets if b["outcome"] in ("won", "lost", "push")], back)))))
    shut = [i["close"] for i in passed if i["close"] is not None]
    if shut:
        say("Passing", "{} of the {} passes with a closing price were not worth taking at it.{}".format(
            sum(c <= 0 for c in shut), len(shut), "" if len(shut) >= MIN_N else " Too few to judge."))
    said = tests and sum(r[1] for r in tests["reviewer"] if "serious" in r[0])
    say("The reviewer", "no finished pick with a serious objection yet." if not said else
        "{} finished picks with a serious objection. It is judged at 500.".format(said))

    for f in found:
        if f[3] == "Worth testing":
            change.append("- **Worth a written proposal:** {} · {}, {} points against the market over {} picks. Write it up in "
                          "learning/register.json and test it on games not yet played.".format(f[1][0], f[1][1], points(f[4][0]), len(f[2])))
    for r in reasons:
        if "looser" in r[-1]:
            change.append("- **Worth a written proposal:** a looser rule for “{}”. Its passes returned {} over {}.".format(r[0], r[3], r[2]))
    for proposal, state, words, _ in trials:
        if state == "Your decision":
            change.append("- **Needs your decision:** {}. {}".format(proposal["title"], words))
        elif state == "Rejected":
            change.append("- **Close it:** {}. {}".format(proposal["title"], words))
    broken = collections.Counter(code for code, _ in problems if code != "corrected")
    if broken:
        change.append("- **Fix the record first:** {} problem{} listed below. No rule should move on a record with holes.".format(
            sum(broken.values()), "" if sum(broken.values()) == 1 else "s"))
    return learned, change


def build(ledger, decisions, tickets, prices, register, config, now, monthly=False, folder=None, book=None):
    """(text, file name). `book` is the finished tests on file, and any that
    finishes here is added to it: main() writes those down."""
    book = [] if book is None else book
    since, until, name, slug = period(now, monthly)
    when = "This month" if monthly else "This week"

    def within(items, key="day"):
        return [i for i in items if since <= i[key] <= until]

    def pair(row, label, items, *extra):
        """One line for the period and one for everything up to its end."""
        return [row(label, when, within(items), *[e[0] for e in extra]), row(label, "All time", items, *[e[1] for e in extra])]
    # Everything stops at the period's last day, so a report written late is the same.
    picks = [i for i in ledger_picks(ledger, config) if i["day"] <= until]
    offered = [i for i in picks if i["offered"]]
    tab = [g for g in decision_log.games(decisions) if g["slate"] <= until]
    shut = closes(folder)
    bets, passed = sides(tab, "BET", shut), sides(tab, "NO BET", shut)
    problems = decision_log.audit(decisions, ledger, now)
    started = min((r["slate"] for r in decisions if r["type"] == "decision"), default=None)
    out = ["# {} learning report: {}".format("Monthly" if monthly else "Weekly", name), "",
           "Written {}. One unit a bet, at the price on the page before the game. “{}” is {}. “All time” is everything up to {}. "
           "Nothing here changes a model, a weight or a rule.".format(now.strftime("%Y-%m-%d %H:%M UTC"), when, name, until), ""]

    # ---- the findings are gathered before the sections, and printed first
    sources = (("published picks", decided(offered)), ("likely winners", page_picks(tab, "likely")), ("our model's picks", page_picks(tab, "model")))
    every = [(where, key, items) for where, base in sources for key, items in groups(base).items()]
    found = [(where, key, items, judge(items, len(every)), spread(items, gap)) for where, key, items in every]
    judged_ = sorted((f for f in found if f[3] != STATES[0] and f[4]), key=lambda f: f[4][3])
    ours, reasons = stated(tab), passes(passed, within)
    trials = []
    ended_ = {(g["slate"], g["key"]): (g["result"] or {}).get("winner") for g in tab}
    for proposal in register["proposals"]:
        old = finished(proposal, book, until)
        if old:
            trials.append((proposal, old["state"], old["words"], old["figures"]))
            moved = sum(ended_.get((i["day"], i["key"])) != i["winner"] for i in old["figures"]["games"])
            if moved:
                problems.append(("closed_test", "The finished test “{}” was read on {} result{} that changed afterwards. Its verdict stands as written. "
                                 "Check it by hand before acting on it".format(proposal["title"], moved, "" if moved == 1 else "s")))
            continue
        holes = incomplete(proposal)
        if holes:
            problems.append(("proposal", "The proposal “{}” is not tested: it does not say {}".format(proposal.get("title"), ", ".join(holes))))
            continue
        count = len(register["proposals"])
        state, words, figures = verdict(trial(tab, proposal, shut, until), proposal, count, until)
        if state != "Under test":
            words += " Read once, on games to {}.".format(min(until, proposal["plan"]["by"]))
            if not any(v["proposal"] == proposal["id"] for v in book):
                book.append({"schema": 1, "type": "verdict", "proposal": proposal["id"], "state": state, "words": words, "read_to": until, "report": slug,
                             "written_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "rules_registered": count, "rule": proposal["rule"],
                             "registered": proposal["registered"], "plan": proposal["plan"], "figures": figures})
        trials.append((proposal, state, words, figures))
    tests = forward(folder, register["plan"], since, until)
    learned, change = lessons(offered, bets, passed, ours, judged_, reasons, trials, problems, tests)
    out += ["## What we learned and what should change", ""] + learned + [""]
    out += (["**What should change**", ""] + change if change else
            ["**No change justified.** Nothing here clears the bar for a test, and no test has finished."]) + [""]

    # ---- forecasts
    out += ["## Did we name the winner?", "", "Forecasts only. A right pick can still have been a bad bet.", ""]
    rows = []
    if decisions:
        for view, title in (("likely", "Picks tab: likely winners"), ("model", "Picks tab: our model")):
            quiet = [i for i in ({"day": g["slate"]} for g in tab if view in g["abstained"])]
            rows += pair(right, title, named(tab, view), (len(within(quiet)), len(quiet)))
    for s in NAMES:
        rows += pair(right, "Published picks: " + NAMES[s], [i for i in offered if i["sport"] == s])
    rows += pair(right, "Published picks: all", offered)
    out += table(RIGHT, rows)
    if not decisions:
        out += ["The Picks tab has nothing recorded yet: the tab is not live.", ""]

    out += ["## Were the chances right?", "", "**Our win model against the market**, on the same games (NFL only: the other leagues print no chance "
            "of our own). Lower log loss is better.", ""]
    named_ours = [{"day": i["day"], "home": i["home"], "Our model": i["ours"], "Market": i["market"]} for i in ours]
    out += table(["All time", "Games", "Right", "Log loss", "Brier", "Log loss against the market"], forecasters(named_ours, ("Our model", "Market"))) if ours else ["None finished.", ""]
    bands = calibration([{"day": i["day"], "fair": i["ours"], "won": i["home"]} for i in ours])
    out += (["**When our model said**", ""] + table(["Said", "Games", "Average said", "Won", "95% range of the gap"], bands)) if bands else []
    bands = calibration(decided(picks))
    out += (["**When the market said**, on every graded pick, all time", ""] + table(["Said", "Games", "Average said", "Won", "95% range of the gap"], bands)) if bands else []

    # ---- money
    out += ["## Recommended bets", "", "Only what the page said BET on, at the price it showed, with proof it was up in time.", ""]
    if not decisions:
        out += ["Nothing recorded yet: the tab is not live.", ""]
    else:
        status = collections.Counter(g["status"] for g in tab)
        out += ["{} games since {}: BET {}, NO BET {}, UNAVAILABLE {}, no page read on the day {}.".format(
            len(tab), started, status["BET"], status["NO BET"], status["UNAVAILABLE"], status[None]), ""]
        out += table(MONEY, pair(money, "Recommended bets", bets))
        up = sorted(b["minutes"] for b in bets)
        if up:
            out += ["On the page for {} minutes at the middle bet, {} at the shortest, before the price ran out.".format(up[len(up) // 2], up[0]), ""]
        out += ["**A good decision or a good result?** A price was good if one unit on it was worth more than a unit at the closing no-vig chance.", ""]
        out += table(["All time", "Won", "Lost", "Average value at the close"], quality("Bet", bets) + quality("Passed on", passed))
        against = comparable(bets, passed)
        if against:
            priced = [i for i in against if i["c"] is not None]
            out += ["**Against passes at similar prices in the same league:** {} bets, {} a unit better or worse on results ({}){}. {}.".format(
                len(against), pct(mean(i["x"] for i in against), True), span(spread(against, lambda i: i["x"])),
                ", {} by the closing price ({})".format(pct(mean(i["c"] for i in priced), True), span(spread(priced, lambda i: i["c"]))) if priced else "",
                judged(against)), ""]
        else:
            out += ["**Against passes at similar prices:** nothing to compare yet.", ""]

    out += ["## What we passed on", "", "Hypothetical: nobody was told to bet these, and none of it is in the return above. “Right to pass” is by the "
            "closing price, whatever the result.", ""]
    out += table(["Reason", when, "All time", "Would have returned", "95% range", "Right to pass", "So far"], reasons) if reasons else ["None settled.", ""]

    out += ["## Published picks at their price", "", "The model’s picks on the Games and Bets tabs. They are leans, not recommendations.", ""]
    rows = []
    for s in NAMES:
        rows += pair(money, NAMES[s], [i for i in offered if i["sport"] == s])
    out += table(MONEY, rows + pair(money, "All", offered) + pair(money, "Graded, never offered", [i for i in picks if not i["offered"]]))
    moved = closing(ledger, until=until)
    if moved:
        out += ["**Did prices move toward our picks after we first saw them?** (all time)", ""] + table(["", "Picks", "Move", "95% range"], moved)

    out += ["## Boosted tickets", "", "On five reference promos. Nobody was offered these, so they are no recommendation and no wager of anyone’s: "
            "your own promos stay in your browser, and your own wagers in a private file this never reads. Each different ticket counts once.", ""]
    mine = [t for t in decision_log.tickets(decisions) if t["slate"] <= until]
    if mine:
        out += table(["", "Different tickets", "Different legs", "Cashed", "Prices expected", "Units, no boost", "Units, boosted", "Reduced / waiting"],
                     [boosted(within(mine, "slate"), when), boosted(mine, "All time")])
        null = boost_log.ticket_null([r for r in decision_log.boost_rows(decisions) if r["type"] == "result" or r["slate_date"] <= until])
        if null:
            out += ["Tickets that share a leg win and lose together. If every leg won as often as priced, these would have returned {} to {}.".format(
                *(pct(x, True) for x in null["roi"])), ""]
    else:
        out += ["None recorded from the Picks tab yet.", ""]
    out += ["The older daily logs, all time:", "", "```", boost_log.report(tickets), "", line_shop.report(prices, config), "```", ""]

    # ---- the tests
    out += ["## Production against the challengers", ""]
    if tests is None:
        out += ["The forward test’s record was not read in this run.", ""]
    else:
        out += table(["", "Counted predictions", "Finished " + when.lower(), "Finished, all time", "Needed for a verdict"], tests["count"])
        out += table(["Same games, all time", "Games", "Right", "Log loss", "Brier", "Log loss against the market"], tests["models"]) if tests["models"] else []
        out += ["**The reviewer.** Did picks with a serious objection do worse than they said?", ""] + table(
            ["", "Finished", "Won", "Said", "95% range of the gap"], tests["reviewer"])

    out += ["## Would another rule have done better?", "", "Each one runs on the same games and the same prices as the rule in use, from the day after it was "
            "written down to its last day. The bar rises with every rule ever put forward ({}). A finished test is read once: its row does "
            "not move again, whatever is played later.".format(len(register["proposals"])), ""]
    rows = [[proposal["title"], "{} to {}".format(proposal["registered"], proposal["plan"]["by"]), n["compared"], n["different"],
             "{:+.1f}".format(n["units"]).replace("-", "−"), pct(n["close"], True), state, words] for proposal, state, words, n in trials]
    out += table(["Proposed rule", "Registered, and last day", "Games compared", "Different bets", "Units against today’s rule", "Value at the close", "State", ""], rows) if rows else ["None under test.", ""]
    if monthly:
        for proposal, state, _, _ in trials:
            out += ["### " + proposal["title"], ""]
            for f in FIELDS:
                text = "; ".join("{}: {}".format(k, v) for k, v in proposal[f].items()) if isinstance(proposal[f], dict) else proposal[f]
                out.append("- **{}:** {}".format(f.replace("_", " ").capitalize(), text))
            out.append("")

    # ---- everything else on file
    out += ["## Patterns", "", "{} groups looked at, {} with enough picks to judge ({} picks over {} days). At that many, about {:.1f} would pass "
            "the usual 95% test by luck, so the bar is raised to match.".format(len(every), len(judged_), MIN_N, MIN_DAYS, .05 * len(judged_)), ""]
    rows = [["{} · {}".format(*key), where, len(items), points(got[0]), span(got), state] for where, key, items, state, got in (judged_ if monthly else judged_[:6])]
    out += table(["Group, all time", "From", "Picks", "Points against the market", "95% range", "State"], rows) if rows else ["Nothing to judge yet.", ""]

    if monthly:
        by = collections.OrderedDict()
        for i in sorted(offered, key=lambda i: i["day"]):
            by.setdefault((i["day"][:7], i["sport"]), []).append(i)
        out += ["## Month by month", "", "Published picks.", ""] + table(MONEY, [money(NAMES[s], m, items) for (m, s), items in by.items()])

    out += ["## Changes in use", "", "Each one is dated, so it can be measured and undone.", ""]
    rows = []
    for c in register["changes"]:
        mine = [i for i in decided(offered) if i["sport"] == c["sport"]]
        old, new = [i for i in mine if i["day"] < c["adopted"]], [i for i in mine if i["day"] >= c["adopted"]]
        rows.append([c["title"], c["adopted"]] + ["{} on {}".format(points(mean(map(gap, x))), len(x)) if x else "none yet" for x in (old, new)] + [c["undo"]])
    out += table(["Change", "Since", "Points against the market before", "After", "To undo"], rows)

    out += ["## Ideas on file", ""] + table(["Idea", "State", "What is known", "Next"], [
        [h["title"], h["state"], h["evidence"], h["next"]] for h in sorted(register["hypotheses"], key=lambda h: -STATES.index(h["state"]))])

    out += ["## Data and grading problems", ""]
    if decisions:
        unsure = [{"day": g["slate"], "code": g["side"]["code"]} for g in tab if g["status"] == "UNAVAILABLE"]
        now_, ever = (collections.Counter(i["code"] for i in x) for x in (within(unsure), unsure))
        out += ["**Could not answer** (in no return above): " + (", ".join("{} {} ({} {})".format(
            RULES.get(c, c).lower(), n, now_[c], when.lower()) for c, n in ever.most_common()) or "never") + ".", ""]
        ended = [i for i in bets + passed if i["outcome"] in ("won", "lost", "push")]
        out += ["**Closing price on file:** {} of {} finished bets and passes.".format(sum(i["close"] is not None for i in ended), len(ended)), ""]
    out += (["- {}".format(text) for _, text in problems[:40]] or ["None found."]) + [""]
    if len(problems) > 40:
        out += ["…and {} more.".format(len(problems) - 40), ""]
    return "\n".join(out).rstrip() + "\n", slug


def main(argv=None):
    import yaml
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--monthly", action="store_true")
    parser.add_argument("--forward", help="a checkout of claude/forward-test-data")
    parser.add_argument("--due", metavar="DIR", help="write DIR/<name>.md for each report that is due and not there")
    args = parser.parse_args(argv)
    now = datetime.datetime.now(datetime.timezone.utc)
    wanted = due(now, args.due) if args.due else [args.monthly]
    if not wanted:
        print("learning report: nothing due")
        return 0
    with open(os.path.join(ROOT, "config.yaml"), encoding="utf-8") as fh:
        config = yaml.safe_load(fh)
    book = load_verdicts(args.due or REPORTS)
    for monthly in wanted:
        known = len(book)
        text, name = build(signal_report.load_ledger(), decision_log.load(), boost_log.load(), line_shop.load(), load_register(),
                           config, now, monthly, args.forward, book)
        if not args.due:
            print(text)
            continue
        os.makedirs(args.due, exist_ok=True)
        # Before the report that announces it. If the run dies between the two, the
        # next one finds the verdict and prints the same words.
        if book[known:]:
            with open(os.path.join(args.due, VERDICTS), "a", encoding="utf-8") as fh:
                fh.writelines(json.dumps(v, ensure_ascii=False) + "\n" for v in book[known:])
        path = os.path.join(args.due, name + ".md")
        with open(path, "x", encoding="utf-8") as fh:       # never over one already written
            fh.write(text)
        print("learning report: wrote " + path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
