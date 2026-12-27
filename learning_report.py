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
  was the chance right what we said against how often it happened (`calibrated`)
  did we beat the market our number and the market's, on the same games
  was the price good  the price taken against the CLOSING no-vig chance
  did it pay          recommended bets only
  was passing right   the passes, hypothetical, by reason
The closing price is the better judge of one decision. Over 96 sides priced in
the morning (2026-12-08 to 12-21) its verdict varied by 7 points from side to
side, and a result by about 80, so it says the same with far fewer bets.

EVERY REPORT ANSWERS THE OWNER'S QUESTIONS FIRST (`answers`), then shows its
working in five parts that are never added together: forecasts, bets, passes,
what could not be judged, boosted tickets.

AN AVERAGE AT THE CLOSE NEVER STANDS ALONE (owner's reviewer, 2026-12-22: one known
closing price in three was printed as the worth of all three). Each one says how many
of how many it rests on (`of_known`), and nothing is concluded from it while more than
one in ten is missing (MAX_DARK). closing_prices.py asks for the missing ones first. The
tests already filed read the forward test's log alone, as they were filed to.

MONEY NEEDS A PRICE SOMEBODY COULD HAVE HAD. On 2026-12-22 the page called 83
answers NO BET whose prices nobody had confirmed. They are listed, counted as
UNAVAILABLE, and in no conclusion about whether passing was right
(decision_log.reading). The first cut stopped there: a list of picks could still be
priced off the same unconfirmed numbers, and with 100 UNAVAILABLE games and not one
verified price it wrote itself a betting test, passed it and put it to the owner
(found by the owner's reviewer, same day). Now no return, no evidence for a betting
rule and no bet in a test uses a page that could not answer (`offer`, `trial`). A
FORECAST still counts on every game: who won does not depend on a price.

A NEW RULE IS CREDITED WITH WHAT IT WOULD CHANGE AND NOTHING ELSE (`against`). The
page's own bets are what it is measured from: the same side at the same price is a
difference of exactly zero, however well that bet did.

A PATTERN BECOMES A TEST BY ITSELF, AND NEVER A CHANGE. One that clears the bar
below is written up as a rule with its numbers fixed (`drafts`), filed in
registrations.jsonl with a fingerprint, and run on games not yet played. A test
whose words or judging code change after that is suspended. Its own bar is set by
its place in line when it begins and never moves (`bar`).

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
import ast
import collections
import datetime
import functools
import hashlib
import inspect
import json
import math
import os
import re
import sys
import textwrap

import boost_log
import closing_prices
import decision_log
import learning_patterns
import line_shop
import parlay_boost
import prediction_cards
import price_study
import roi_lab
import signal_report
import slate_clock

ROOT = os.path.dirname(os.path.abspath(__file__))
REGISTER = os.path.join(ROOT, "learning", "register.json")
REPORTS = os.path.join(ROOT, "reports", "learning")
VERDICTS = "verdicts.jsonl"     # beside the reports: each finished test, once
REGISTRATIONS = "registrations.jsonl"   # and each test as it was when it began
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
    "no_second_book": "No current price from a second book",
    "no_comparison": "No other book checked in the last day",
    "comparison_expired": "The comparison was over 15 minutes old",
    "no_draftkings": "DraftKings had no price beside the other books",
    "prices_disagree": "The book's price moved after the comparison",
    "one_other_book": "Only one other book had a price",
    "no_pinnacle": "Pinnacle had no price",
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


def spread(items, value, level=.05, least=0.0):
    """(mean, low, high, p) with a day's picks moving together: the cluster-robust
    error of a mean, by Student's t on the number of days. The first cut used
    1.96 whatever the days, which over 5 of them misses about one time in eight
    instead of one in twenty. None under RANGE_DAYS, or when nothing varied: ten
    losses in ten is not a range of zero width. `least` is an error it may not go
    under, where the caller knows one."""
    days = collections.defaultdict(list)
    for item in items:
        days[item["day"]].append(value(item))
    n, df = sum(map(len, days.values())), len(days) - 1
    if len(days) < RANGE_DAYS:
        return None
    mean = sum(map(sum, days.values())) / n
    square = sum(sum(v - mean for v in vals) ** 2 for vals in days.values()) * len(days) / df
    error = max(math.sqrt(square) / n, least)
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


def ledger_picks(rows, config=None, shut=None, seen=None):
    """The model's graded picks with a two-sided price, one a game. `offered` is
    False for a lean the site graded and never offered as a pick: priced past the
    limit, or on a game it held back. signal_report prints those apart too."""
    rules, out, seen = (config or {}).get("betting_signals") or {}, [], seen or learning_patterns.history(rows, [])
    for r in roi_lab.ledger(rows):
        away, home = r["matchup"].split(" @ ")
        clubs = (home, away) if r["side"] == home else (away, home)
        cap = (rules.get(r["sport"]) or {}).get("max_break_even")
        out.append(_item(r["date"], r["sport"], {1: "won", 0: "lost", None: "push"}[r["won"]], r["fair"], r["decimal"], r["price"],
                         offered=not (cap and 1 / r["decimal"] > cap + 1e-9) and not HELD & set(r["flags"]), key="{}|{}".format(r["sport"], r["id"]),
                         close=_worth_at_close(shut or {}, r["sport"], r["id"], r["date"], home, r["side"] != home, r["decimal"]), teams=clubs,
                         tags={**learning_patterns.around(seen, r["sport"], r["date"], *clubs), "score": _score(r["score"]), "season": r["phase"], "side": "home" if r["side"] == home else "away",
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


def _worth_at_close(shut, sport, gid, day, home, away_side, decimal):
    fair = shut.get(("nfl", day, home) if sport == "nfl" else (sport, str(gid)))
    return None if not fair or not decimal else fair[away_side] * decimal - 1


def _at_close(g, side, shut):
    """What one unit at this price was worth by the closing chance, or None."""
    return _worth_at_close(shut, g["sport"], g["key"].split("|", 1)[1], g["slate"], g["home"], side["key"] == "away", side["decimal"])


def sides(tab, status, shut):
    """The graded side of every game with this status, as items."""
    return [_item(g["slate"], g["sport"], g["side"]["outcome"], g["side"]["market"], g["side"]["decimal"], g["side"]["american"],
                  g["side"]["profit"], code=g["side"]["code"], stated=g["side"].get("after_allowance"),
                  minutes=g["side"].get("minutes"), then=g["side"].get("then"), key=g["key"], close=None if g["side"]["outcome"] == "void" else _at_close(g, g["side"], shut))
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
            out.append({"day": g["slate"], "key": g["key"], "sport": g["sport"], "teams": (g["home"], g["away"]), "winner": result["winner"],
                        "ours": home["model"], "market": home["market"], "home": int(result["winner"] == "home"), "won": int(result["winner"] == "home")})
    return out


def _on_page(g, row, key, shut=None):
    """One side as one page showed it, with every group it falls in."""
    p, side = decision_log._graded(row, key, g["result"]), row["sides"][key]
    read, rest = decision_log.instant((row["price"] or {}).get("seen_at")), (row["inputs"] or {}).get("rest")
    return _item(g["slate"], g["sport"], p["outcome"], p["market"], p["decimal"], p["american"], key=g["key"], close=_at_close(g, p, shut or {}), game=g, pick=key,
                 teams=(g["home"], g["away"]) if key == "home" else (g["away"], g["home"]), tags={**(g.get("around") or {}).get(key, {}), "score": _score(p["score"]) if p["score"] is not None else None, "season": row["phase"], "side": key,
        "quarterback": "unverified" if row["unverified"] else "listed" if row["warnings"] else "nothing listed" if g["sport"] == "nfl" else None,
        "model against market": None if side["model"] is None else _band(100 * (side["model"] - side["market"]), (-5, 0, 5), " points"),
        "stated value": None if p["value"] is None else _band(100 * p["value"], (-5, -2, 0, 3), "%"),
        "hours to the start": _band(row["minutes_to_start"] / 60, (4, 8, 12), "h"),
        "price age": None if not read else _band((decision_log.instant(row["seen_at"]) - read).total_seconds() / 3600, (1, 6), "h"),
        "rest": None if rest is None else "more" if (rest > 0) == (key == "home") and rest else "less" if rest else "even",
        "rule": p["code"], "win model fit": row["versions"]["win_model"] if g["sport"] == "nfl" else None})


def page_picks(table, view, shut=None):
    """The Picks tab's own picks in one view, from the primary decision. FORECASTS:
    the price here may be one nobody confirmed, so it sets what the pick was
    expected to do and never what it returned."""
    return [_on_page(g, g["primary"], g[view]["key"], shut) for g in table
            if g[view] and g[view]["outcome"] in ("won", "lost") and g[view]["market"] is not None and g[view]["decimal"]]


PUBLISHED = "published picks"
VIEWS = {"likely winners": "likely", "our models' picks": "model"}


def _picked(row, where, config=None):
    """The side a list named ON THIS PAGE, or None. A published pick is graded as it
    stood at the last page before the game. That side at the morning's price can be a
    bet nobody was offered: the pick may have turned at noon, on news the morning's
    price did not have."""
    if where in VIEWS:
        return None if VIEWS[where] in row["unclear"] else row["views"][VIEWS[where]]
    rules = ((config or {}).get("betting_signals") or {}).get(row["sport"]) or {}
    for key in decision_log.KEYS:
        side = row["sides"][key]
        if side["score"] is not None and side["break_even"] is not None and side["score"] >= rules.get("standout_threshold", 101) \
                and side["break_even"] <= rules.get("max_break_even", 1) + 1e-9:
            return key
    return None


def offer(g, where, config=None, shut=None, band=True):
    """A list's pick on the day's page with current prices, as an item, IF ANYBODY
    COULD HAVE BET IT, or None. The page had to be able to answer for that side: a
    DraftKings price confirmed beside the other books in the last 15 minutes,
    Pinnacle among them, still good when the page went up, and no starter in doubt
    (decision_log.reading). `band` adds the price range the betting rule keeps to.
    The one thing it does not ask for is the value a BET needs, because that is what
    betting a list would do without."""
    row = g["basis"]
    key = row and _picked(row, where, config)
    if not key or decision_log.shown(row, key) == "UNAVAILABLE":
        return None
    low, high = prediction_cards.PRODUCTION["band"]
    return _on_page(g, row, key, shut) if not band or low <= row["sides"][key]["american"] <= high else None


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


CLUB = ("picked", "picked against")


def group_names(i):
    """Every group one pick falls in, the whole league first."""
    cuts = dict(i["tags"], price=_band(i["price"], PRICE_CUTS, ""), market="favorite" if i["fair"] > .5 else "underdog")
    mine, other = i.get("teams") or (None, None)
    return ["all"] + ["{}: {}".format(what, which) for what, which in cuts.items() if which is not None] + (["{}: {}".format(CLUB[0], mine), "{}: {}".format(CLUB[1], other)] if mine else [])


def groups(items):
    """Every group looked at: {(league, what): items}. Within each league, since a
    college score of 60 and an NBA one are different numbers. A group holding
    nearly the whole league repeats its line, so it is not a second look. A club comes
    in once it has MIN_N picks, and is looked at from then on: 200 clubs with nine
    picks each cannot be judged, and must not raise the bar for what can
    (learning_patterns.clubs asks about those together)."""
    out = collections.OrderedDict()
    for i in items:
        for name in group_names(i):
            out.setdefault((NAMES[i["sport"]], name), []).append(i)
    return {k: v for k, v in out.items() if k[1] == "all" or len(v) <= .95 * len(out[k[0], "all"]) and (k[1].split(": ")[0] not in CLUB or len(v) >= MIN_N)}


# --------------------------------------------------------------------- writing

def pct(x, sign=False):
    return "—" if x is None else "{:{}.1f}%".format(100 * x, "+" if sign else "").replace("-", "−")


def span(got):
    return "—" if not got else "{} to {}".format(pct(got[1], True), pct(got[2], True))


def table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + " --- |" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows] + [""]


def points(x):
    return "—" if x is None else "{:+.1f}".format(100 * x).replace("-", "−")


def signed(x):
    return "{:+.1f}".format(x).replace("-", "−")


def of_known(items, count=None):
    """(the average value at the close or how many `count` picks out, how many it rests
    on), in words. A game called off has no closing price to have."""
    could = [i for i in items if i["outcome"] in ("won", "lost", "push")]
    have = [i["close"] for i in could if i["close"] is not None]
    if not could:
        return "—"
    return "{}{} of {} known ({:.0%})".format("" if not have else "{} of {}; ".format(sum(map(count, have)), len(have)) if count else pct(mean(have), True) + "; ", len(have), len(could), len(have) / len(could))


def dark(items):
    """Whether too many closing prices are missing for the rest to speak for them all."""
    could = [i for i in items if i["outcome"] in ("won", "lost", "push")]
    return sum(i["close"] is None for i in could) > MAX_DARK * len(could)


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


def share(got):
    """A range that is itself a share: 61.3% to 64.9%."""
    return "—" if not got else "{} to {}".format(*(pct(min(max(x, 0.0), 1.0)) for x in got[1:3]))


def right(name, when, items, silent=None):
    """How often a list of picks named the winner. Nothing about prices."""
    done = decided(items)
    return [name, when, len(items), "—" if silent is None else silent, len(done), pct(mean(i["won"] for i in done)) if done else "—",
            share(spread(done, lambda i: i["won"])), judged(done)]


RIGHT = ["", "When", "Picks named", "Named no winner", "Finished", "Right", "95% range", "Evidence"]


def edge(name, when, items):
    """The same picks against what their prices expected: 70% right is poor where the
    prices said 76%. A price nobody confirmed will do here, because nothing is bet."""
    priced = [i for i in decided(items) if i["fair"] is not None]
    return [name, when, len(priced), pct(mean(i["won"] for i in priced)), pct(mean(i["fair"] for i in priced)),
            points(mean(map(gap, priced))), span(spread(priced, gap)), judged(priced)]


EDGE = ["", "When", "Finished, with a price", "Right", "Prices expected", "Difference, points", "95% range", "Evidence"]


def closing(rows, since=None, until=None):
    """The move toward our picks from our first sighting to the last pre-game
    price, by league. The one baseline this repository trusts (odds_first_seen).
    SETTLED PICKS ONLY, as signal_report.clv_record_lines has it: a pick still PENDING
    carries a movement too. Four bowl games filed under two wrong days and then graded
    on their own were counted three times each, so the report of 2026-12-22 said 100
    college picks where 92 were settled."""
    out = []
    graded = [r for g in signal_report.latest_run_rows(rows).values() for r in g if r.get("clv_first_delta") is not None
              and r.get("verdict") in ("HIT", "MISS", "PUSH") and r.get("sport") in NAMES and (not since or r["date"] >= since) and (not until or r["date"] <= until)]
    for sport in NAMES:
        got = [{"day": r["date"], "x": r["clv_first_delta"]} for r in graded if r["sport"] == sport]
        if got:
            s = spread(got, lambda i: i["x"])
            out.append([NAMES[sport], len(got), "{:+.2f} points".format(100 * sum(i["x"] for i in got) / len(got)).replace("-", "−"), span(s)])
    return out


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else None


SAVES, COSTS = "Prevents losses", "Shuts out winners: worth testing a looser rule"


def by_reason(passed):
    """[(code, settled passes)], most used first."""
    by = collections.defaultdict(list)
    for i in passed:
        if i["outcome"] in ("won", "lost", "push"):
            by[i["code"]].append(i)
    return sorted(by.items(), key=lambda kv: -len(kv[1]))


def weigh(items, looked=1):
    """What a reason for passing has done so far: (word, the spread of its returns).
    `looked` is how many reasons were weighed together: the bar rises with it."""
    got, days = spread(items, back), len({i["day"] for i in items})
    return (STATES[0] if len(items) < MIN_N or days < MIN_DAYS or not got else "No measurable effect yet" if got[3] * looked >= .05
            else SAVES if got[0] < 0 else COSTS), got


def margin(items):
    """What these prices were expected to return on their own: the book's margin.
    A pass picked with a pin "prevents losses" too, by about this much."""
    return mean(i["fair"] * i["decimal"] - 1 for i in items if i["fair"] is not None and i["decimal"])


def passes(passed, period=lambda items: items):
    """How each reason for passing has done, on the side the page would have named.
    HYPOTHETICAL: nobody was told to bet these."""
    out, reasons = [], by_reason(passed)
    for code, items in reasons:
        word, got = weigh(items, len(reasons))
        out.append([RULES.get(code, code), len(period(items)), len(items), pct(mean(map(back, items)), True), span(got),
                    of_known(items, lambda c: c <= 0), pct(margin(items), True), word])
    return out


def quality(name, items):
    """Was it a good price, whatever happened? By the closing chance, and where there is
    none that is its own row: neither good nor poor."""
    out = []
    for word, test in (("Good price", lambda c: c is not None and c > 0), ("Poor price", lambda c: c is not None and c <= 0), ("Not known: no closing price", lambda c: c is None)):
        got = [i for i in items if i["won"] is not None and test(i["close"])]
        shut = [i["close"] for i in got if i["close"] is not None]
        out.append(["{}: {}".format(name, word[0].lower() + word[1:]), sum(i["won"] for i in got), sum(1 - i["won"] for i in got), pct(mean(shut), True)])
    return out + [["{}: all".format(name), sum(i["won"] == 1 for i in items), sum(i["won"] == 0 for i in items), of_known(items)]]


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


FAVORED, HOME = "the side it favored", "home teams"
FEW, OFF, CLEAR, CLOSE_TO = "Too few to judge", "Off", "No miss shown", "As said, to within {:.0f} points".format(100 * prediction_cards.ALLOWANCE)


def _miss(items, level):
    """Won less said, with its range. Never narrower than a perfect forecaster's own
    luck: 100 wins in 100 at 95% is not a range of zero width."""
    return spread(items, gap, level, math.sqrt(sum(i["fair"] * (1 - i["fair"]) for i in items)) / len(items))


def calibrated(items):
    """IS A STATED CHANCE RIGHT AS OFTEN AS IT SAYS? `items`: {day, fair, won}, each
    the chance given to one side and whether it won.

    What was said against what happened, and NOTHING ABOUT ANY OTHER FORECASTER. The
    first cut answered with the gap to the market's log loss, so a number that said
    72% and won 60% came out as calibrated because the market had said 95% (found by
    the owner's reviewer, 2026-12-22). A forecast can beat the market and be wrong
    about itself, or be right about itself and useless.

    A miss in one place can hide in another, so it looks at the side the number
    favored, at home teams, and at each ten-point band with MIN_N games, and the 5%
    is shared among them. Finding nothing is not a pass: it says "no miss shown",
    and how far off it could still be."""
    sure = [i if i["fair"] >= .5 else dict(i, fair=1 - i["fair"], won=1 - i["won"]) for i in items]
    looks = [(FAVORED, sure)] + ([(HOME, items)] if items and all(i.get("side") == "home" for i in items) else [])
    looks += [("{}–{}%".format(low, low + 10), [i for i in sure if low <= 100 * i["fair"] < low + 10 + (low == 90)]) for low in (50, 60, 70, 80, 90)]
    enough = [what for what, got in looks if len(got) >= MIN_N and len({i["day"] for i in got}) >= MIN_DAYS]
    out = {"n": len(items), "looks": []}
    for what, got in looks:
        if not got:
            continue
        wide = _miss(got, .05)
        found = _miss(got, .05 / len(enough)) if what in enough else None
        out["looks"].append({"what": what, "n": len(got), "said": mean(i["fair"] for i in got), "won": mean(i["won"] for i in got), "range": wide,
                             "state": FEW if what not in enough else OFF if found and (found[1] > 0 or found[2] < 0) else CLEAR})
    first = next(iter(out["looks"]), None)
    off = [x for x in out["looks"] if x["state"] == OFF]
    near = [x["range"] for x in out["looks"] if x["what"] in (FAVORED, HOME)]
    out["state"] = (FEW if not first or first["state"] == FEW else OFF if off
                    else CLOSE_TO if all(r and max(-r[1], r[2]) <= prediction_cards.ALLOWANCE for r in near) else CLEAR)
    out["off"] = off
    return out


def _side_of(look):
    if look["state"] != OFF:
        return look["state"]
    high = look["won"] < look["said"]
    return ("Rated too high" if high else "Rated too low") if look["what"] == HOME else "Too sure" if high else "Not sure enough"


CHANCE = ["Said", "Games", "Said on average", "Happened", "95% range of what happened", "Miss, points", "Reading"]


def calibration(items):
    """The rows of a calibration table, the bands last."""
    return [[x["what"][0].upper() + x["what"][1:], x["n"], pct(x["said"]), pct(x["won"]), share(x["range"] and (0, x["said"] + x["range"][1], x["said"] + x["range"][2])),
             points(x["won"] - x["said"]), _side_of(x)] for x in calibrated(items)["looks"]]


def as_said(who, items):
    """The answer to "were the chances right?" in words, from `calibrated` alone."""
    got = calibrated(items)
    if not got["looks"]:
        return ""
    whole, few = got["looks"][0], got["state"] == FEW
    words = ["{} finished game{}: {} gave the side it favored {} on average, and that side won {}{}.".format(
        got["n"], "" if got["n"] == 1 else "s", who, pct(whole["said"]), pct(whole["won"]), " ({})".format(share(
            (0, whole["said"] + whole["range"][1], whole["said"] + whole["range"][2]))) if whole["range"] and not few else "")]
    words += ["Where it is off: {}.".format("; ".join("{}, {} said and {} won over {} games ({})".format(
        x["what"] if x["what"] in (FAVORED, HOME) else "at " + x["what"], pct(x["said"]), pct(x["won"]), x["n"], _side_of(x).lower()) for x in got["off"]))] if got["off"] else []
    words += ["The true miss could still be {} to {} points.".format(points(whole["range"][1]), points(whole["range"][2]))] if got["state"] == CLEAR and whole["range"] else []
    return " ".join([EARLY if few else {OFF: "No.", CLEAR: "No miss shown so far, which is not yet a yes.", CLOSE_TO: "Yes, to within {:.0f} points.".format(
        100 * prediction_cards.ALLOWANCE)}[got["state"]]] + words)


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
    # THE LAST WORD ON EACH GAME, whatever it says: a correction that takes the
    # winner away (voided, or a tie) takes the game out of the count. Keeping only
    # rows that name a winner left the old one standing.
    said = _read(folder, "results.jsonl")
    ends = {k: r["winner"] for k, r in {r["key"]: r for r in said}.items() if r.get("winner") in decision_log.KEYS}
    counted = {r["key"]: r for r in _read(folder, "predictions.jsonl") if not r["pilot"] and r["eligible"] and r["slot"] == "morning"
               and (r.get("slate_date") or "") <= until}
    done = [dict(r, winner=ends["{sport}|{id}".format(**r)]) for r in counted.values() if "{sport}|{id}".format(**r) in ends]
    out = {"count": [], "models": [], "chances": [], "reviewer": [], "corrected": len({r["key"] for r in said if r.get("type") == "correction"})}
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
        for who in ("Production", "Challenger", "Market") if items else ():
            out["chances"] += [["{}: {}, {}".format(NAMES[sport], who, x[0][0].lower() + x[0][1:])] + x[1:] for x in calibration(
                [{"day": i["day"], "fair": i[who], "won": i["home"], "side": "home"} for i in items])]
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


# ---------------------------------------------------------- what was not known

def unanswered(tab, shut):
    """Every game the page could not answer, with what was missing. `then` is the
    answer it gave while its prices were good, and `close` what the price was worth
    by the closing chance: the two ways to ask, afterwards, whether the missing
    information would have changed anything."""
    return [{"day": g["slate"], "code": g["side"]["code"], "then": (g["side"].get("then") or {}).get("status"), "close": _at_close(g, g["side"], shut),
             "outcome": g["side"]["outcome"]}
            for g in tab if g["status"] == "UNAVAILABLE"]


def missing(unsure, period=lambda items: items):
    """A row for each thing that was missing, most often first."""
    out = []
    for code, n in collections.Counter(i["code"] for i in unsure).most_common():
        items = [i for i in unsure if i["code"] == code]
        then = [i["then"] for i in items if i["then"]]
        out.append([RULES.get(code, code), len(period(items)), n, "{} of {}".format(then.count("BET"), len(then)) if then else "—", of_known(items, lambda c: c > 0)])
    return out


def misnamed(decisions, until):
    """{day: {code: answers}} printed NO BET on prices nobody had confirmed."""
    out = collections.OrderedDict()
    for row, _, _, _, code in decision_log.misread(decisions):
        day = str(slate_clock.eastern_date(decision_log.instant(row["seen_at"])))
        if day <= until:
            out.setdefault(day, collections.Counter())[code] += 1
    return out


# ------------------------------------------------------------- rules under test

# What a proposal has to say before it is tested (owner, 2026-12-22).
FIELDS = ("problem", "evidence", "uncertainty", "change", "expected", "risks", "test", "adopt_if", "reject_if", "undo")


def incomplete(proposal):
    """What a proposal has not said. It is not tested until this is empty. It
    changes one of three things: `rule`, settings of the betting rule, `picks`, one
    group of picks to leave out or to bet, or `forecast`, a correction to our own
    chances."""
    missing = [f for f in FIELDS + ("id", "title", "registered", "against", "plan") if not proposal.get(f)]
    missing += [] if proposal.get("rule") or proposal.get("picks") or proposal.get("forecast") else ["rule"]
    missing += ["forecast: " + k for k in ("from", "shift", "stretch") if proposal.get("forecast") and proposal["forecast"].get(k) is None]
    missing += ["expected " + k for k in ("accuracy", "calibration", "profitability") if not (proposal.get("expected") or {}).get(k)]
    missing += ["picks: " + k for k in ("from", "league", "group", "do") if proposal.get("picks") and not proposal["picks"].get(k)]
    return missing + ["rule: " + k for k in proposal.get("rule") or {} if k not in prediction_cards.PRODUCTION]


def _digest(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def fingerprint(proposal):
    return _digest(json.dumps(proposal, sort_keys=True, ensure_ascii=False))


def _source(f):
    """A function's code with its comments, blank lines and docstring taken out, so
    that words may be corrected and arithmetic may not."""
    text = textwrap.dedent(inspect.getsource(f))
    node = ast.parse(text).body[0]
    first = node.body[0]
    drop = set(range(first.lineno, first.end_lineno + 1)) if isinstance(first, ast.Expr) and isinstance(getattr(first, "value", None), ast.Constant) else set()
    lines = [line.split("  # ")[0].rstrip() for n, line in enumerate(text.splitlines(), 1) if n not in drop]
    return "\n".join(line for line in lines if line.strip() and not line.strip().startswith("#"))


def method(proposal):
    """A digest of everything that decides how THIS KIND of test comes out: which
    games it reads, which price, whether that price could be had, what today's rule
    had recommended, how a bet is graded, and the conditions. Kinds apart, so that
    mending one does not suspend the tests of another. The first cut left out the
    code that grades a bet and decides whether a price was good, so either could
    have changed under a running test without a word."""
    picks = proposal.get("picks") or {}
    code = [tail, reach.__wrapped__, spread, in_test, bar, gains, _kind, verdict]
    if proposal.get("forecast"):
        code += [trial_chances, bettered, stated, _loss, learning_patterns.corrected, learning_patterns._logit, decision_log.results, decision_log.games]
    elif picks.get("do") == "leave out":
        code += [learning_patterns.history, learning_patterns.around, trial_picks, gap, group_names, _band, _score, _item, ledger_picks, page_picks, _on_page, roi_lab.ledger, signal_report.latest_run_rows]
    else:
        code += [_window, against, _first, recommended, _at_close, _worth_at_close, closes, prediction_cards.bet, prediction_cards.judged, prediction_cards._worth,
                 decision_log.reading, decision_log.offered, decision_log.profit, decision_log._graded, decision_log.results, decision_log.games, parlay_boost.no_vig]
        code += [learning_patterns.history, learning_patterns.around, learning_patterns.placed, trial_picks, trial_bets, _both_ways, offer, _picked, _on_page, _item, group_names, _band, _score, decision_log.day_page, decision_log._pick, decision_log._is_primary_page
                 ] if picks else [trial, _choice, decision_log.replay]
    numbers = [MAX_DARK, RANGE_DAYS, PRICE_CUTS, VIEWS, sorted(HELD), sorted(_CLUB.items()), sorted(prediction_cards.PRODUCTION.items()), decision_log.PRIMARY_FROM, str(decision_log.PUBLISH_LAG), decision_log.RECHECK_DAYS]
    return _digest("\n".join([_source(f) for f in code] + [repr(numbers)]))


def registrations(filed):
    """The tests on file, in the order they began."""
    return [f for f in filed if f["type"] == "registration"]


def withdrawals(filed):
    """{id: row} for each test taken back before it began."""
    return {f["proposal"]: f for f in filed if f["type"] == "withdrawal"}


def cutoffs(proposal, config):
    """What the site needed to call something a published pick in this league, or
    None for a test that does not ask. A test of a list used to read these from
    config.yaml when it was READ, so approving "raise the NBA cut-off from 70 to 80"
    would have changed which past picks another test was about."""
    want, rules = proposal.get("picks") or {}, (config or {}).get("betting_signals") or {}
    if want.get("from") != PUBLISHED:
        return None
    return {s: {k: rules[s].get(k) for k in ("standout_threshold", "max_break_even")} for s in NAMES if NAMES[s] == want["league"] and s in rules}


def sealed(row):
    """A digest of a registration's whole row, but for the digest itself. The words
    and the code have their own; this one is for what only the row says: the day it
    counts from, its place in line and its cut-offs."""
    return _digest(json.dumps({k: v for k, v in row.items() if k != "seal"}, sort_keys=True, ensure_ascii=False))


def file_test(filed, proposal, now, drafted, config):
    """The row a test began as, written once. IT COUNTS GAMES FROM THE DAY AFTER
    THIS ROW, whatever date the proposal gives itself: a rule cannot be entered
    today and scored on last month.

    `place` is its place in line, and sets its bar for good. The bar used to be set
    when a test was READ, by however many others had been registered by then, so
    every later idea quietly moved the conditions of the ones already running. A test
    withdrawn before a game counted has looked at nothing and holds no place.
    `cutoffs` are written down for the same reason."""
    row = next((r for r in registrations(filed) if r["proposal"]["id"] == proposal["id"]), None)
    if row is None:
        back = withdrawals(filed)
        row = {"schema": 2, "type": "registration", "from": max(str(slate_clock.eastern_date(now)), proposal["registered"]), "drafted_by_report": drafted,
               "written_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "place": 1 + sum(r["proposal"]["id"] not in back for r in registrations(filed)),
               "fingerprint": fingerprint(proposal), "method": method(proposal), "cutoffs": cutoffs(proposal, config), "proposal": proposal}
        filed.append(dict(row, seal=sealed(row)))
        return filed[-1]
    return row


def withdraw(filed, id_, now, why, replaced_by):
    """Take back a test that has not begun. ONLY BEFORE A GAME COULD COUNT: later, it
    would be a way to drop a test that is going badly. Its registration stays as it
    was written."""
    row = next(r for r in registrations(filed) if r["proposal"]["id"] == id_)
    day = str(slate_clock.eastern_date(now))
    if day > row["from"]:
        raise ValueError("{} has begun: it counts games from the day after {}. Let it be read".format(id_, row["from"]))
    filed.append({"schema": 1, "type": "withdrawal", "proposal": id_, "on": day, "written_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "games_counted": 0, "why": why,
                  "replaced_by": replaced_by})
    return filed[-1]


def tampered(row, proposal):
    """What is not as it was when the test began, in words, or ""."""
    changed = [k for k in sorted(set(row["proposal"]) | set(proposal)) if row["proposal"].get(k) != proposal.get(k)]
    if changed or row["fingerprint"] != fingerprint(proposal):
        return "its {} changed after it was registered".format(", ".join(k.replace("_", " ") for k in changed) or "words")
    if row["schema"] > 1 and row.get("seal") != sealed(row):
        return "the row it was registered in was edited"
    return "the code that judges it changed after it was registered" if row["method"] != method(proposal) else ""


def load_filed(folder):
    path = os.path.join(folder, REGISTRATIONS)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def in_test(day, proposal):
    """Whether a decision made for `day` belongs to the test. THE DAY OF THE
    DECISION, never the day its result was posted: a late score for a game played
    by the last day still counts, and a game after it never does. The first cut
    checked the start only, so with 99 bets at the deadline one more on January 1
    turned a rejected rule into the owner's decision (found by the owner's
    reviewer, 2026-12-22)."""
    return proposal["registered"] < day <= proposal["plan"]["by"]


# WHAT A PROPOSAL CHANGED IN ONE GAME. Told apart because they are different
# claims: "it found better bets" and "it dropped bad ones" can both be worth a unit.
KINDS = collections.OrderedDict((
    ("new", "New bet"), ("removed", "Bet no longer made"), ("side", "Bet on the other side"), ("price", "Same side, another price"),
    ("chance", "Chance corrected"), ("unchanged", "Same decision"), ("unavailable", "Nothing verified, in neither")))


def _kind(i):
    """For an item that does not say: the first four are the ones a verdict rests on."""
    return i.get("kind") or ("unchanged" if i["old"] == i["new"] else "new" if i["old"] is None else "removed" if i["new"] is None else "side")


def recommended(row):
    """The side THE PAGE ITSELF said BET on, by its own record, or None."""
    return next((k for k in decision_log.KEYS if decision_log.shown(row, k) == "BET"), None)


def _choice(row, rule):
    """The side another rule would have bet on this page, or None. The same function
    as the page, the same prices, the same proof that a reader could have acted."""
    got = [(answer["after_allowance"], k) for k in decision_log.KEYS for answer in [decision_log.replay(row, k, rule)]
           if answer["status"] == "BET" and decision_log.offered(row["published_at"], answer.get("expires_at"))]
    return max(got)[1] if got else None


def _first(pages, choose):
    """(page, side) for the first page a rule bets on. One bet a game, as `games` counts them."""
    return next(((row, key) for row in pages for key in [choose(row)] if key), None)


def _window(g, proposal):
    """(pages from before the test, pages in it), or None if the game is not in it.
    A game's pages go back days, and a page seen before the test began is history
    even when its game is not."""
    if not in_test(g["slate"], proposal):
        return None
    early, pages = [], []
    for r in g["pages"]:
        (early if str(slate_clock.eastern_date(decision_log.instant(r["seen_at"]))) <= proposal["registered"] else pages).append(r)
    return None if not pages or any(r["versions"]["rule"] != proposal["against"] for r in pages) else (early, pages)


def against(g, old, new, shut, until=None):
    """One game under the page's own bet and the proposed one, each (page, side) or
    None. `x` and `c` are new less old, in units and in value at the close, and no
    bet is worth zero.

    THE SAME SIDE AT THE SAME PRICE IS A DIFFERENCE OF EXACTLY ZERO. The first cut set
    a proposed list of bets against nothing at all, so the page's own winners were
    counted as the proposal's gain (found by the owner's reviewer, 2026-12-22).

    `wait` marks a different bet whose worth can still change after `until`, the last
    day the report has seen: decision_log reads a result again for RECHECK_DAYS, and
    a run that could not read the closing prices knows none."""
    def price(bet):
        return bet and bet[0]["sides"][bet[1]]["american"]

    def worth(bet):
        if bet is None:
            return 0.0, 0.0
        side = decision_log._graded(bet[0], bet[1], g["result"])
        return (side["profit"], _at_close(g, side, shut)) if side["outcome"] != "void" else (None, None)
    item = {"day": g["slate"], "key": g["key"], "old": old and old[1], "new": new and new[1], "x": 0.0, "c": 0.0, "wait": False, "winner": (g["result"] or {}).get("winner")}
    if (item["old"], price(old)) == (item["new"], price(new)):
        known = old or any(decision_log.shown(r, k) != "UNAVAILABLE" for r in g["pages"] for k in decision_log.KEYS)
        return dict(item, kind="unchanged" if known else "unavailable")
    for k, a, b in zip(("x", "c"), worth(new), worth(old)):
        item[k] = None if a is None or b is None else a - b
    final = datetime.date.fromisoformat(g["slate"]) + datetime.timedelta(days=decision_log.RECHECK_DAYS)
    return dict(item, wait=until is not None and (until < str(final) or not shut),
                kind="new" if old is None else "removed" if new is None else "price" if old[1] == new[1] else "side")


def trial(tab, proposal, shut, until=None):
    """Another betting rule on the same pages as the page's own bets, for the days
    in_test allows. A game already bet on before the test began, by either, is in
    neither: that decision was not made under test."""
    def choose(row):
        return _choice(row, proposal["rule"])
    out = []
    for g in tab:
        early, pages = _window(g, proposal) or ([], [])
        if pages and not _first(early, recommended) and not _first(early, choose):
            out.append(against(g, _first(pages, recommended), _first(pages, choose), shut, until))
    return out


def _both_ways(tab, proposal, where, shut, until, config):
    """[(the pick a list could have been bet on or None, the game left as it was, the
    game with that pick bet)]. The list's pick is bet on the day's one page with
    current prices, unless the page had recommended a bet on that game earlier."""
    out = []
    for g in tab:
        early, pages = _window(g, proposal) or ([], [])
        if not pages or _first(early, recommended):
            continue
        old, pick = _first(pages, recommended), offer(g, where, config, shut)
        first = old and old[0] is not g["basis"] and old[0]["seen_at"] < g["basis"]["seen_at"] if g["basis"] else True
        same = against(g, old, old, shut, until)
        out.append((pick, same, same if not pick or first else against(g, old, (g["basis"], pick["pick"]), shut, until)))
    return out


def trial_bets(tab, proposal, shut, until=None, config=None):
    """Betting one unit on a group of picks, beside what the page recommended on the
    same games: every game in that league, since doing nothing is a decision too."""
    want = proposal["picks"]
    return [bet if pick and want["group"] in group_names(pick) else same for pick, same, bet in _both_ways(
        [g for g in tab if NAMES[g["sport"]] == want["league"]], proposal, want["from"], shut, until, config)]


def trial_picks(items, proposal, shut, until=None, config=None):
    """A test of one group of picks. "bet" is money, and goes by `trial_bets`: a pick
    with no page behind it has no price anyone could have had, and is no bet.

    "leave out" is about the LIST and never about money, `items` being every pick of
    its kind: judged in wins against the market's own chance. Not in units, because
    every pick loses the book's margin on average, so leaving out any group at all
    would look like a gain."""
    want, out = proposal["picks"], []
    if want["do"] == "bet":
        return trial_bets([i["game"] for i in items if i.get("game")], proposal, shut, until, config)
    for i in items:
        if NAMES[i["sport"]] != want["league"] or not in_test(i["day"], proposal):
            continue
        mine = want["group"] in group_names(i)
        change = 0.0 if not mine else None if i["won"] is None else -gap(i)
        final = datetime.date.fromisoformat(i["day"]) + datetime.timedelta(days=decision_log.RECHECK_DAYS)
        out.append({"day": i["day"], "key": i["key"], "old": "pick", "new": None if mine else "pick", "x": change, "c": change, "winner": i["outcome"],
                    "kind": "removed" if mine else "unchanged", "wait": mine and until is not None and until < str(final)})
    return out


WIN_MODEL = "NFL Win Model"


def bettered(i, forecast):
    """How much better the corrected chance was than ours on one game, in log loss."""
    return _loss(i["ours"], i["home"]) - _loss(learning_patterns.corrected(i["ours"], forecast["shift"], forecast["stretch"]), i["home"])


def trial_chances(ours, proposal, until=None):
    """A test of a correction to our own chances: the chance the page gave beside the
    same chance corrected, on every game with one. No price comes into it and no bet
    could: it asks which of two forecasts was nearer."""
    out = []
    for i in ours:
        if in_test(i["day"], proposal):
            final = datetime.date.fromisoformat(i["day"]) + datetime.timedelta(days=decision_log.RECHECK_DAYS)
            gain = bettered(i, proposal["forecast"])
            out.append({"day": i["day"], "key": i["key"], "old": "as given", "new": "corrected", "x": gain, "c": gain, "winner": i["winner"], "kind": "chance",
                        "wait": until is not None and until < str(final)})
    return out


MAX_DARK = .1       # a convention: more than one bet in ten without a closing price, and the rest are not a fair sample


def bar(place):
    """The most chance of a lucky pass a test is allowed, by its place in line: 1 in 40
    for the first, 1 in 120, 1 in 240, and under 1 in 20 for all of them together
    however many are ever begun. FIXED WHEN IT BEGINS, so no later idea can move it."""
    return .05 / (place * (place + 1))


def gains(items, level):
    """(the spread of the value gained at the close, whether it passes): above zero
    for the whole range, the same way in both halves, and more units. The one set of
    conditions, for a pattern in old games and for the test that follows it."""
    days = sorted({i["day"] for i in items})
    whole = spread(items, lambda i: i["c"], level)
    half = days[len(days) // 2] if days else ""
    return whole, bool(whole and whole[1] > 0 and sum(i["x"] for i in items) > 0
                       and all(sum(i["c"] for i in items if (i["day"] < half) is part) > 0 for part in (True, False)))


def by_kind(items):
    """[{kind, n, units, close}] for each thing a proposal did, the empty ones left out."""
    out = []
    for kind in KINDS:
        mine = [i for i in items if _kind(i) == kind]
        if mine:
            out.append({"kind": kind, "n": len(mine), "units": sum(i["x"] or 0 for i in mine), "close": mean(i["c"] for i in mine if i["c"] is not None),
                        "known": sum(i["c"] is not None for i in mine)})
    return out


def verdict(items, proposal, place, until):
    """(state, words, figures). READ ONCE, on the first bets by day that reach both
    planned numbers, and on those only: looking every week and stopping on a good
    one finds a winner in any noise. `place` is the test's own place in line, which
    sets its bar. `until` is the last day seen in full, NOT the day of writing: a
    report for the week to December 27, made up on January 2, has not seen the test's
    last four days.

    Nothing is read while a bet it would rest on can still change (`wait`). A
    result that is late but in time counts on the day the bet was made. While the
    test runs the figures are of every different bet so far; once it is read, of
    the bets it was read on and no others. A game nobody could verify is counted
    apart, and is neither a bet nor a decision to pass."""
    plan = proposal["plan"]
    items = sorted((i for i in items if in_test(i["day"], proposal)), key=lambda i: (i["day"], i["key"]))
    first, found, looked, days, waits, full = [], [], [], set(), 0, False
    for i in items:
        if full:
            break
        looked.append(i)
        if _kind(i) in ("unchanged", "unavailable"):
            continue
        found.append(i)
        waits += bool(i.get("wait"))
        if i["x"] is not None and i["c"] is not None:
            first.append(i)
            days.add(i["day"])
            full = len(first) >= plan["bets"] and len(days) >= plan["days"]

    def figures(bets):
        dark = sum(_kind(i) == "unavailable" for i in looked)
        same = [i for i in looked if _kind(i) in ("unchanged", "unavailable")]
        return {"compared": len(looked) - dark, "unavailable": dark, "different": len(bets), "kinds": by_kind(same + bets), "units": sum(i["x"] or 0 for i in bets),
                "close": mean(i["c"] for i in bets if i["c"] is not None), "bar": bar(place),
                "games": [{k: i.get(k) for k in ("day", "key", "kind", "old", "new", "x", "c", "winner")} for i in bets]}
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
    if lost > MAX_DARK * len(found):
        return "Rejected", "{} of its {} different bets had no result or closing price, so the rest are not a fair sample. The rule stays.".format(lost, len(found)), figures(first)
    if gains(first, bar(place))[1]:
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


# WHAT WOULD HAVE LET A PASS THROUGH, the smallest change that does. A price that
# pays less than the market's own chance has none: that is what a bad bet is.
LOOSER = {
    "inside_allowance": ({"allowance": 0.0}, "The 2-point allowance becomes 0"),
    "outside_range": ({"band": [-400, 150]}, "The price range becomes −400 to +150"),
    "pinnacle_disagrees": ({"pinnacle": False}, "Pinnacle no longer has to agree"),
}
TIGHTER = ({"allowance": 2 * prediction_cards.ALLOWANCE}, "The 2-point allowance becomes 4")


def needed(items, place, value=gap):
    """How many picks would show HALF the effect seen, four times in five, at the bar
    of the test's `place` in line. Half, because a pattern picked for being the largest
    of many is usually smaller than it looks."""
    values = [value(i) for i in items]
    middle = mean(values)
    wide = math.sqrt(mean((v - middle) ** 2 for v in values))
    return max(MIN_N, math.ceil(((reach(bar(place), MIN_N) + .84) * wide / (abs(middle) / 2)) ** 2))


def one_look(rows, prices=None):
    """The record without the pages a noon, 6 PM or asked-for price check stands behind
    (2026-12-22). THE TESTS OF BETTING RULES GET THESE AND NO OTHERS. They were registered
    when prices were checked once a day, and say so. A second and third look finds more
    bets whatever the rule, and the owner's button is pressed when something looks good:
    either would have changed what is being tested without changing a word of it.
    price_study.py is where the later checks are judged. Every other table here counts
    every page, because a reader could have taken any of them.

    A PAGE IS THE MORNING'S WHEN ITS OWN ROW SAYS WHICH PURCHASE IT RESTS ON, AND THAT IS
    THE MORNING'S (decision_log.purchase). The first version took every page that was not
    known to be a later check's, so a noon bet on a page that had lost its list of checks
    went in as a morning one (the owner's reviewer, 2026-12-23). A page nobody can place
    stays as a page and ANSWERS NOTHING: a test counts that game as one with no verified
    answer, and neither as a bet, nor as a pass, nor as a game that never was. So does one
    whose only pages came later: the morning has no record of it.

    `prices` is the morning's paid file, and with it the row's own word is checked against
    the receipt: that purchase, that game, that price, and a page that went up after it. The
    rows the recorder wrote before it asked for one carry no word of it at all."""
    import price_checks
    receipts = None if prices is None else {(c["sport"], c["captured_at"]): c for c in price_checks.checks(prices, [])}
    later = {(r["sport"], r["captured_at"]) for r in rows if r["type"] == "look" and r["window"] != "morning"}

    def whose(row):
        got = set()
        for key, side in row["sides"].items():
            shop = side.get("shop") or {}
            if shop.get("captured_at"):
                # Without the word the row is from before any check but the morning's.
                window = "later" if (row["sport"], shop["captured_at"]) in later else (shop.get("check", {"window": "morning"}) or {"window": None})["window"]
                proved = window != "morning" or receipts is None or decision_log.purchase(row["sport"], row["id"], key, shop, row["published_at"], receipts)
                got.add(window if proved else None)
        return got
    pages = [(row, whose(row)) for row in rows if row["type"] == "decision"]
    kept = {(row["key"], row["slate"]) for row, got in pages if got <= {"morning", None}}
    out, stood_in = [], set()
    for row in rows:
        if row["type"] == "decision":
            got, game = whose(row), (row["key"], row["slate"])
            if not got <= {"morning", None}:
                if game in kept or game in stood_in:
                    continue
                stood_in.add(game)
            if not got <= {"morning"}:
                row = dict(row, sides={k: dict(side, shop=None) for k, side in row["sides"].items()})
        out.append(row)
    return out


def changes(tab, config, shut):
    """[{id, title, change, problem, rule or picks, items}]: every betting change these
    reports may propose, each run over the pages on record EXACTLY AS ITS TEST WILL
    RUN: beside what the page recommended, on prices that could have been had. So the
    evidence for a rule is never the return of bets the page already made, nor of
    picks nobody could have bet. Those were the first cut's two mistakes."""
    past, out = {"registered": "", "against": prediction_cards.RULE, "plan": {"by": "9999"}}, []
    for code, (rule, words) in LOOSER.items():
        out.append({"id": "looser-" + code.replace("_", "-"), "title": words, "change": words, "rule": rule, "items": trial(tab, dict(past, rule=rule), shut),
                    "problem": "The page may be turning down good prices: “{}”.".format(RULES[code])})
    rule, words = TIGHTER
    out.append({"id": "tighter-allowance", "title": words, "change": words, "rule": rule, "items": trial(tab, dict(past, rule=rule), shut),
                "problem": "Some recommended bets may have been too close to call."})
    for where in (PUBLISHED,) + tuple(VIEWS):
        for sport in NAMES:
            ways = _both_ways([g for g in tab if g["sport"] == sport], past, where, shut, None, config)
            for league, group in groups([pick for pick, _, _ in ways if pick]):
                out.append({"id": _slug("bet", league, group, where), "title": "Bet {}, {}: {}".format(league, where, group), "change": "Bet one unit on these picks",
                            "picks": {"from": where, "league": league, "group": group, "do": "bet"}, "problem": "These picks may be worth more than their price.",
                            "items": [bet if pick and group in group_names(pick) else same for pick, same, bet in ways]})
    return out


def _slug(*words):
    return re.sub(r"[^a-z0-9]+", "-", " ".join(words).lower()).strip("-")


def _differ(items):
    """(the bets a change would have made differently, those with a result and a closing price)."""
    found = [i for i in items if _kind(i) not in ("unchanged", "unavailable")]
    return found, [i for i in found if i["x"] is not None and i["c"] is not None]


def kinds_in_words(items):
    return ", ".join("{} {}".format(k["n"], {"new": "new", "removed": "no longer made", "side": "on the other side", "price": "at another price"}[k["kind"]])
                     for k in by_kind(_differ(items)[0]))


def drafts(found, tried_out, passed, looked, place, now, ours=()):
    """[proposal], strongest first: each pattern that cleared its bar, written up as
    one rule with its numbers, last day and conditions fixed before any game it
    will be judged on. It is a test on paper. Nothing here is adopted.
    ([proposal], [why another could not be tested]).

    `found` are patterns in FORECASTS: they can only ask to leave picks off a list.
    `tried_out` is `changes`: only those can ask to bet."""
    out, cannot, today = [], [], datetime.date.fromisoformat(str(slate_clock.eastern_date(now)))
    odds = "1 in {:.0f}".format(1 / bar(place))

    def write(strength, id_, title, change, problem, evidence, plan, **more):
        n, by = plan["bets"], plan["by"]
        out.append((strength, dict({
            "id": id_, "title": title, "registered": str(today), "against": prediction_cards.RULE, "problem": problem, "evidence": evidence + " Old games: a reason to test, not to change.",
            "uncertainty": "It was found by looking, so the real effect is probably smaller than the one seen.",
            "change": change + ". Everything else stays.",
            "expected": {"accuracy": "None. It does not change who is picked to win.", "calibration": "None. It does not change a chance.",
                         "profitability": "Unknown until the test is read."},
            "risks": "If the pattern was luck, this gives up something for nothing.",
            "test": "Beside what the page recommends on the same games, from the day after it was registered. Only prices the page had verified and a reader "
                    "could have had. A list of picks is the one its cut-offs of that day name. The same side at the same price counts as no difference. Judged by value at the closing price, days as clusters, once, at the planned number.",
            "plan": plan,
            "adopt_if": "Over the first {} that differ: the gain is above zero for the whole range at this test’s own bar, fixed now (under a {} chance of passing by luck), both halves agree, "
                        "the total is above today’s way, and nine in ten have a {}. Then it is put to the owner.".format(n, odds, "result" if more.get("forecast") or (more.get("picks") or {}).get("do") == "leave out" else "closing price"),
            "reject_if": "Any of those fails at {}, or fewer than {} have come by {}.".format(n, n, by),
            "undo": "Nothing is adopted by this test, so there is nothing to undo. If the owner adopts it, the old way comes back under a new date."}, **more)))
    year = {"bets": MIN_N, "days": MIN_DAYS, "by": str(today + datetime.timedelta(days=365))}

    # ---- the betting rule: what each change would have done differently, and what that was worth
    seen = {}
    for c in tried_out:
        every, whole = _differ(c["items"])
        if c.get("picks"):
            seen[c["picks"]["from"], (c["picks"]["league"], c["picks"]["group"])] = len(every)
        got, met = gains(whole, .05 / looked)
        if len(whole) < MIN_N or len({i["day"] for i in whole}) < MIN_DAYS or len(every) - len(whole) > MAX_DARK * len(every) or not met:
            continue
        write(got[3], c["id"], c["title"], c["change"], c["problem"], "{} bets would have differed from the page’s over {} days ({}), at verified prices. Set against the page’s own: "
              "{} units, and {} a bet at the closing price ({}), past a bar raised for the {} changes looked at.".format(
                  len(whole), len({i["day"] for i in whole}), kinds_in_words(whole), signed(sum(i["x"] for i in whole)), pct(got[0], True), span(got), looked),
              year, **{k: c[k] for k in ("rule", "picks") if k in c})
    for code, items in by_reason(passed):
        if code not in LOOSER and weigh(items, len(by_reason(passed)))[0] == COSTS:
            cannot.append("Passes for “{}” have paid, and no setting of the rule covers that. It is a question about the market’s number itself.".format(RULES.get(code, code)))

    # ---- the lists: how often a group was right, against its prices. No money in it
    for where, (league, group), items, state, got in found:
        if state != "Worth testing":
            continue
        name = "{}, {}: {}".format(league, where, group)
        if got[0] > 0:
            n = seen.get((where, (league, group)), 0)
            cannot.append("{} beat the market’s chance on {} picks. That is a forecast. {} of them had a verified price and were not already a bet, {}".format(
                name, len(items), n or "None", "and {} are needed before betting them can even be tested.".format(MIN_N) if n < MIN_N
                else "and those did not gain enough at the closing price to test."))
            continue
        days = [datetime.date.fromisoformat(i["day"]) for i in items]
        n = needed(items, place)
        wait = n * ((max(days) - min(days)).days + 1) / len(items)
        if wait > 730:
            cannot.append("{} would need {:,} more picks to settle, about {:.0f} years of them.".format(name, n, wait / 365))
            continue
        plan = {"bets": n, "days": MIN_DAYS, "by": str(today + datetime.timedelta(days=min(730, max(90, math.ceil(1.5 * wait)))))}
        write(got[3], _slug("leave out", league, group, where), "Leave out " + name, "Leave out these picks", "These picks trail the market’s own chance.",
              "{} picks over {} days, {} points against the market ({}), the same way in both halves, past a bar raised for the {} groups looked at.".format(
                  len(items), len(set(days)), points(got[0]), span(got), looked), plan,
              picks={"from": where, "league": league, "group": group, "do": "leave out"},
              expected={"accuracy": "A shorter list, closer to what its prices expect.", "calibration": "None. It does not change a chance.",
                        "profitability": "None claimed. It is not judged in money."},
              test="The list with and without them, on the same games. Judged in wins against the market’s own chance, because leaving out any pick at all "
                   "saves the book’s margin. Days as clusters, once, at the planned number.")

    # ---- our own chances. The correction is fitted to the games that showed the miss,
    # so nothing but games not yet played can say whether it helps
    if calibrated([{"day": i["day"], "fair": i["ours"], "won": i["home"], "side": "home"} for i in ours])["state"] == OFF:
        shift, stretch = learning_patterns.correction(ours)
        forecast = {"from": WIN_MODEL, "shift": shift, "stretch": stretch}
        got = spread(ours, lambda i: bettered(i, forecast))
        n = needed(ours, place, lambda i: bettered(i, forecast)) if got and got[0] > 0 else None
        days = [datetime.date.fromisoformat(i["day"]) for i in ours]
        wait = n and n * ((max(days) - min(days)).days + 1) / len(ours)
        if n and wait <= 730:
            write(got[3], "correct-win-model-{}".format(today.year), "Correct the {}’s chances: stretch {}, home side {:+.2f}".format(WIN_MODEL, stretch, shift), "Our chance is stretched by {} and moved {:+.2f} toward the home side, on the log-odds scale".format(stretch, shift),
                  "Our own chances have not come true as often as they said.", "On {} games over {} days the corrected chance was nearer by {:.4f} of log loss a game ({:+.4f} to {:+.4f}), on the games it was fitted to.".format(
                      len(ours), len(set(days)), *got[:3]), {"bets": n, "days": MIN_DAYS, "by": str(today + datetime.timedelta(days=min(730, max(90, math.ceil(1.5 * wait)))))}, forecast=forecast,
                  expected={"accuracy": "Little or none: most winners named stay the same.", "calibration": "Chances that come true as often as they say.", "profitability": "None claimed. It is not judged in money."},
                  test="The chance the page gave beside the same chance corrected, on every game with one. Judged by log loss, days as clusters, once, at the planned number.",
                  undo="Nothing is adopted by this test. A corrected model would be a new version in the forward test first, which needs the owner.")
        elif n:
            cannot.append("The {}’s chances are off, and it would take {:,} more games, about {:.0f} years of them, to show a correction helps.".format(WIN_MODEL, n, wait / 365))
        else:
            cannot.append("The {}’s chances are off, and no single stretch or home-side shift mends it.".format(WIN_MODEL))
    return [d for _, d in sorted(out, key=lambda d: d[0])], cannot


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


# The owner's ten (2026-12-22, second list), and two kept from his first: what could not
# be judged, and what should stay. The rest of the first list is inside these.
QUESTIONS = (
    "What did we predict?",
    "What actually happened?",
    "Were our probabilities accurate?",
    "Did we consistently overestimate or underestimate certain teams or situations?",
    "Were our recommended bets worth their original prices?",
    "Did our NO BET decisions avoid losses or miss genuine opportunities?",
    "Did injuries, scheduling, opponent strength or other factors explain recurring errors?",
    "Did later price checks improve decision quality?",
    "What have we learned that could change future decisions?",
    "Is there sufficient evidence to justify testing a change?",
    "Which decisions were impossible to evaluate because of missing data?",
    "What should remain unchanged?",
)
EARLY = "Too early to say."
# What each factor is recorded as, on a pick. What is not recorded cannot be ruled out.
FACTORS = (("Injuries", ("quarterback",), "Only the NFL’s quarterbacks are on record: no NBA or college injury reaches a pick here, so an injury there cannot be ruled out."),
           ("Scheduling", ("the day before", "rest", "season", "side"), "Travel is not recorded."),
           ("Opponent strength", ("opponent", "market", "price"), ""),
           ("Anything else", None, ""))


def _record(items):
    done = decided(items)
    return "" if not done else "{} of {} right ({})".format(sum(i["won"] for i in done), len(done), pct(mean(i["won"] for i in done)))


def beaten(ours):
    """Whose chances were better, the Win Model's or the market's, on the same games, by log
    loss. PERFORMANCE AGAINST THE MARKET, and nothing about whether either is calibrated."""
    def loss(i):
        return _loss(i["ours"], i["home"]) - _loss(i["market"], i["home"])
    enough = len(ours) >= MIN_N and len({i["day"] for i in ours}) >= MIN_DAYS
    got = spread(ours, loss) if enough else None
    if not got:
        return "The NFL Win Model’s chances were {} than the market’s on {} game{}, too few to say more.".format(
            "worse" if mean(map(loss, ours)) > 0 else "better", len(ours), "" if len(ours) == 1 else "s")
    return "The NFL Win Model’s chances were {} the market’s on the same {} games (log loss {:+.4f}, {:+.4f} to {:+.4f}).".format(
        "worse than" if got[1] > 0 else "better than" if got[2] < 0 else "not measurably different from", len(ours), *got[:3]).replace("loss -", "loss −").replace(" -", " −")


def _lean(got):
    return "overestimated" if got[0] < 0 else "underestimated"


def _pattern(f):
    where, (league, group), items, _, got = f
    return "{}, {}, {}: {} points against its prices on {} picks ({})".format(league, where, group, points(got[0]), len(items), span(got))


def _clubs(rows):
    """What the furthest club of each league shows, and it is one question however many
    clubs there are (learning_patterns.clubs)."""
    if not rows:
        return "Clubs: no league has a club with {} finished picks yet.".format(learning_patterns.CLUB_GAMES)
    told = ["{} is the furthest in the {}: it won {} of the {} games we took a side in, where prices expected {:.1f}, and luck alone puts some club that far out in {} of records".format(
        r["club"], r["league"] if r["league"] != "College" else "college game", r["won"], r["n"], r["expected"], "under 1%" if r["luck"] < .01 else "{:.0%}".format(r["luck"])) for r in rows]
    past = [r for r in rows if r["beyond"]]
    return "{} {}.".format("Clubs: **{}** beyond luck, over all {} leagues asked.".format(" and ".join("{} ({})".format(r["club"], "underestimated" if r["z"] > 0 else "overestimated") for r in past), len(rows))
                           if past else "Clubs: none is off by more than luck explains{}.".format(", allowing for {} leagues asked".format(len(rows)) if len(rows) > 1 else ""), "; ".join(told))


def answers(when, within, offered, bets, passed, likely, model, ours, unsure, unclear, wrong, change, tests, begun=0, found=(), clubs=(), later=None, trials=(), market=(), ideas=()):
    """One answer to each of QUESTIONS, in order, and nothing that a table below
    does not show. Under MIN_N or MIN_DAYS it says the number and that it is too
    early, never yes or no. `change` is what a FINISHED test supports, and `begun`
    how many tests began in this report, which is not the same thing."""
    out = []
    enough = lambda items: judged(items) == "Enough to judge"       # noqa: E731
    lists = [(label, items) for label, items in (("likely winners", likely), ("picks by our models", model), ("published picks", offered)) if items]

    # 1. what was said, before anything about how it went
    def foretold(label, items):
        fair = [i["fair"] for i in items if i["fair"] is not None]
        return "{} {}{}".format(len(items) or "no", label, " (prices expected {:.1f}{} to win)".format(sum(fair), "" if len(fair) == len(items) else " of the {} with one".format(len(fair))) if fair else "")
    out.append(("{}: {}. Bets recommended: {}. All time: {}, and {} bet{}.{}".format(
        when, ", ".join(foretold(label, within(items)) for label, items in lists) or "no picks", len(within(bets)), ", ".join(foretold(label, items) for label, items in lists) or "no picks",
        len(bets), "" if len(bets) == 1 else "s", " A game can be in more than one list." if len(lists) > 1 else "")) if lists or bets else "Nothing is on record yet.")

    # 2. how it went, against what the prices expected of the same picks
    def went(items):
        done = [i for i in decided(items) if i["fair"] is not None]
        return (_record(items) or "none finished") + (", where prices expected {:.1f}".format(sum(i["fair"] for i in done)) + ("" if len(done) == len(decided(items)) else " of the {} with a price".format(len(done))) if done else "")
    done = [i for i in decided(offered) if i["fair"] is not None]
    whole, t = spread(done, gap) if enough(done) else None, decision_log.tally(within(bets))
    words = ["{}: {}.".format(when, "; ".join("{} {}".format(label, went(within(items))) for label, items in lists) or "no pick finished")]
    words += ["Bets this period: {won} won, {lost} lost, {push} pushed, {waiting} waiting.".format(**t)] if within(bets) else []
    words += ["All time: {}.".format("; ".join("{} {}".format(label, went(items)) for label, items in lists))] if lists else []
    words.append("**Against the market.** " + (EARLY + " Too few priced picks." if not whole else "Published picks were right {} their prices expected: {} points ({}) on {}.".format(
        "less often than" if whole[2] < 0 else "more often than" if whole[1] > 0 else "about as often as", points(whole[0]), span(whole), len(done))) + (" " + beaten(ours) if ours else ""))
    out.append(" ".join(words))

    # 3. chances: what was said against what happened, and no other forecaster
    theirs = as_said("the market", [dict(i, side=None) for i in market]) if market else ""
    out.append((as_said("the NFL Win Model", [{"day": i["day"], "fair": i["ours"], "won": i["home"], "side": "home"} for i in ours])
                or EARLY + " No game with a Win Model chance has finished since the Picks tab went live.")
               + " The NBA and college have no chance of our own to check: the page shows the market’s." + (" **The market’s chance, all three leagues.** " + theirs if theirs else ""))

    # 4. clubs together, then every situation with enough picks behind it
    past = [f for f in found if f[3] == "Worth testing"]
    near = [f for f in found if f not in past][:2]
    words = [_clubs(clubs)]
    if past:
        words.append("Situations: **{} beyond luck**. {}.".format(len(past), "; ".join("{} {}".format(_lean(f[4]).capitalize() + ":", _pattern(f)) for f in past[:4])))
    elif found:
        words.append("Situations: none of the {} with enough picks is off by more than luck explains. The furthest: {}.".format(len(found), "; ".join(map(_pattern, near))))
    else:
        words.append("Situations: {} None has {} picks over {} days.".format(EARLY.lower(), MIN_N, MIN_DAYS))
    out.append(" ".join(words))

    # 5. the bets: the price first, since that is what was decided, then the money
    staked = [b for b in bets if b["outcome"] in ("won", "lost", "push")]
    shut = [b for b in staked if b["close"] is not None]
    if not bets:
        out.append("No bet has been recommended, so there is nothing to value.")
    else:
        got, t = spread(shut, lambda i: i["close"]) if enough(shut) and not dark(staked) else None, decision_log.tally(bets)
        words = [EARLY if not got else "Yes." if got[1] > 0 else "No." if got[2] < 0 else "Not consistently.",
                 "{} recommended, {} finished.".format(t["n"], t["staked"])]
        if shut:
            words.append("Closing prices are known for {} of {} ({:.0%}): {} of those {} worth more than was paid, by {} on average.{}".format(
                len(shut), len(staked), len(shut) / len(staked), sum(b["close"] > 0 for b in shut), "was" if sum(b["close"] > 0 for b in shut) == 1 else "were", pct(mean(b["close"] for b in shut), True),
                "" if len(shut) == len(staked) else " Nothing is known of the other {}.".format(len(staked) - len(shut))))
        elif staked:
            words.append("No closing price is known for any of the {}, so their worth is unknown.".format(len(staked)))
        if staked:
            back_ = spread(staked, back) if enough(staked) else None
            words.append("Return: {:+.1f} units, {} a unit{}.".format(t["units"], pct(t["roi"], True), ", too few to call a profit or a loss" if not back_ else
                                                                      ", a profit beyond luck" if back_[1] > 0 else ", a loss beyond luck" if back_[2] < 0 else ", no measurable profit or loss").replace("-", "−"))
        out.append(" ".join(words))

    # 6. the passes, verified ones only
    reasons = by_reason(passed)
    weighed = [(RULES.get(code, code), items) + weigh(items, len(reasons)) for code, items in reasons]
    words = []
    for state, name in ((SAVES, "**Avoided losses:**"), (COSTS, "**Missed opportunities:**")):
        hit = [(r, i, g) for r, i, w, g in weighed if w == state]
        words.append(name + " " + (" ".join("“{}”: {} passes returned {} ({}), where their prices alone expected {}.".format(r, len(i), pct(g[0], True), span(g), pct(margin(i), True)) for r, i, g in hit) if hit else "none shown yet."))
    words.append("Verified passes finished so far: {}. Right to pass, by the closing price: {}.".format(
        ", ".join("{} for “{}”, {}".format(len(i), r, pct(mean(map(back, i)), True)) for r, i, _, _ in weighed), of_known([i for _, items in reasons for i in items], lambda c: c <= 0))
        if weighed else "No verified pass has finished.")
    out.append(" ".join(words) + " Hypothetical: nobody was told to bet these.")

    # 7. each factor by the groups that carry it. A factor with none is not cleared
    words, named_ = [], {k for _, kinds, _ in FACTORS if kinds for k in kinds} | set(CLUB) | {"all"}
    for label, kinds, limit in FACTORS:
        mine = [f for f in found if ((f[1][1].split(": ")[0] in kinds) if kinds else f[1][1].split(": ")[0] not in named_)]
        hit = [f for f in mine if f in past]
        words.append("**{}.** {}{}".format(label, "Beyond luck: {}.".format("; ".join(map(_pattern, hit[:3]))) if hit else "{} group{} with enough picks, and none is off by more than luck explains.".format(
            len(mine), "" if len(mine) == 1 else "s") if mine else EARLY + " No group has enough picks.", " " + limit if limit else ""))
    if not found:
        words = ["{} No group of picks has {} over {} days.".format(EARLY, MIN_N, MIN_DAYS)] + [limit for _, _, limit in FACTORS if limit]
    out.append(" ".join(words) + (" In {} game{} our winner depended on a quarterback nobody could confirm.".format(unclear, "" if unclear == 1 else "s") if unclear else ""))

    # 8. price_study.py judges it, by its own registered rules
    out.append("**{}.** {}".format(later[0].capitalize(), later[1]) if later else
               "**Not known.** Checks at noon and 6 PM are off, and their 30-day study starts only when you switch them on. Checks someone asks for are kept apart from both.")

    # 9 and 10. what to do about it. A test is not a change, so they are two answers
    over = [t for t in trials if t[1] in ("Your decision", "Rejected")]
    words = ["{} finished test{} met every condition set before it began, and wait{} for you under “What to do”. Nothing is in use.".format(len(change), "" if len(change) == 1 else "s", "s" if len(change) == 1 else "")
             if change else "**NO CHANGE JUSTIFIED.** No finished test has met its conditions."]
    words += ["Tried and not adopted: {}.".format("; ".join("“{}”".format(t[0]["title"]) for t in over if t[1] == "Rejected"))] if any(t[1] == "Rejected" for t in over) else []
    dead = sum(h["state"] == "Rejected hypothesis" for h in ideas)
    words += ["{} idea{} already tried and rejected, listed at the end so that nobody tries {} again by accident.".format(dead, " was" if dead == 1 else "s were", "it" if dead == 1 else "them")] if dead else []
    words += ["What is not luck so far: {}.".format("; ".join(map(_pattern, past[:3])))] if past else []
    out.append(" ".join(words))
    running = [t for t in trials if t[1] == "Under test"]
    out.append(("**Yes, to test, and not yet to change.** {} began on paper in this report, from a pattern in old games. That is a question, not evidence for a change.".format("A new test" if begun == 1 else "{} new tests".format(begun)) if begun else
                "**No.** Nothing new has cleared the bar for a test: {} picks over {} days, past what luck turns up among everything looked at, and the same way in both halves.".format(MIN_N, MIN_DAYS))
               + (" Running on games not yet played: {}.".format("; ".join("“{}” ({})".format(t[0]["title"], t[2].rstrip(".")) for t in running)) if running else " No test is running."))

    # 11. what could not be judged. An empty record is not a clean one.
    empty = "" if unsure or passed or bets else "No decision from the Picks tab was on record yet, so nothing can be said."
    n, words = len(unsure), []
    if unsure:
        words.append("{} game{} ({} {}): {}.".format(n, "" if n == 1 else "s", len(within(unsure)), when.lower(), ", ".join(
            "{} ({})".format(RULES.get(c, c).lower(), k) for c, k in collections.Counter(i["code"] for i in unsure).most_common())))
        words.append("That is {:.0%} of the {} games the page has answered for.".format(n / (n + len(bets) + len(passed)), n + len(bets) + len(passed)))
        then = [i["then"] for i in unsure if i["then"]]
        words += ["A price check that was still current would have settled it: {} of the {} unanswered games had been a BET at the last one.".format(then.count("BET"), len(then))] if then else []
        words += ["Worth taking by the closing price, at the last price seen, which nobody had confirmed: {}. That is what the missing check might have been worth, not a return.".format(
            of_known(unsure, lambda c: c > 0))] if any(i["close"] is not None for i in unsure) else []
    if wrong:
        words.append("{} answers printed NO BET on {} rested on prices nobody had confirmed. They are UNAVAILABLE here, and in no figure about passing.".format(
            sum(sum(c.values()) for c in wrong.values()), ", ".join(wrong)))
    if passed or bets:
        blind = sum(i["close"] is None for i in bets + passed if i["outcome"] in ("won", "lost", "push"))
        words += ["{} finished bet{} or pass{} no closing price on file.".format(blind, "" if blind == 1 else "s", " has" if blind == 1 else "es have")] if blind else []
    out.append(" ".join(words) or empty or "None: every answer on file was verified.")

    # 12. and on what evidence it stays
    kept = ["{} ({} verified pass{}: {})".format(words_, len(items), "" if len(items) == 1 else "es", weigh(items, max(1, len(reasons)))[0].lower()) for code, words_ in (
        ("inside_allowance", "the 2-point allowance"), ("outside_range", "the −250 to +100 range"), ("pinnacle_disagrees", "Pinnacle’s agreement"))
        for items in [dict(reasons).get(code, [])]]
    counts = ", ".join("{} {} of {}".format(c[0], c[3], c[4]) for c in tests["count"]) if tests else ""
    out.append("Everything in use. The betting rule: {}. The check against two other books in the last 15 minutes: without it an answer is not verified. "
               "Every model weight and pick cut-off{}.".format("; ".join(kept), ": the forward test has finished " + counts if counts else ""))
    return out


def valued(close, known, n, wins=False, chance=False):
    """A test's average at the close with how many bets are behind it. A corrected chance
    has log loss there, and a shorter list has nothing."""
    return "—" if wins or not n else "{:+.4f} of log loss a game, on {}".format(close, n).replace("-", "−") if chance and close is not None else "{}{} of {} known".format("" if close is None else pct(close, True) + "; ", known, n)


def actions(trials, cannot, problems):
    """(changes a finished test supports, what else happened or needs a person).
    ONLY THE FIRST IS EVIDENCE FOR A CHANGE. A test that has just begun rests on old
    games, and the first cut listed the two together, so a report with nothing but a
    new idea in it stopped saying that no change was justified."""
    change, notes = [], []
    for proposal, state, words, _, new in trials:
        if new:
            notes.append("- **New test on paper:** {}. {} Judged once at {:,}, by {}. It changes nothing on the site.".format(
                proposal["title"], proposal["evidence"], proposal["plan"]["bets"], proposal["plan"]["by"]))
        elif state == "Your decision":
            change.append("- **Needs your decision:** {}. {}".format(proposal["title"], words))
        elif state == "Rejected":
            notes.append("- **Close it:** {}. {}".format(proposal["title"], words))
        elif state == "Suspended":
            notes.append("- **Look into it:** {}. {}".format(proposal["title"], words))
    notes += ["- **Cannot be tested:** " + c for c in cannot]
    broken = sum(code != "corrected" for code, _ in problems)
    if broken:
        notes.append("- **Fix the record first:** {} problem{} listed under data problems. No rule should move on a record with holes.".format(broken, "" if broken == 1 else "s"))
    return change, notes


def build(ledger, decisions, tickets, prices, register, config, now, monthly=False, folder=None, book=None, filed=None, known_=None, later=None):
    """(text, file name). `book` is the finished tests on file and `filed` every
    test as it was when it began. What finishes or begins here is added to them:
    main() writes those down. `known_` is every closing price that could be had, for the
    tables; the tests read the forward test's log alone. `later` is price_study.summary."""
    book, filed = [] if book is None else book, [] if filed is None else filed
    since, until, name, slug = period(now, monthly)
    when = "This month" if monthly else "This week"

    def within(items, key="day"):
        return [i for i in items if since <= i[key] <= until]

    def pair(row, label, items, *extra):
        """One line for the period and one for everything up to its end."""
        return [row(label, when, within(items), *[e[0] for e in extra]), row(label, "All time", items, *[e[1] for e in extra])]
    # Everything stops at the period's last day, so a report written late is the same.
    shut = closes(folder)
    seen, known_ = learning_patterns.history(ledger, decision_log.games(decisions)), shut if known_ is None else known_
    picks = [i for i in ledger_picks(ledger, config, known_, seen) if i["day"] <= until]
    offered = [i for i in picks if i["offered"]]
    tab = learning_patterns.placed([g for g in decision_log.games(decisions) if g["slate"] <= until], seen)
    once = learning_patterns.placed([g for g in decision_log.games(one_look(decisions, prices)) if g["slate"] <= until], seen)
    bets, passed = sides(tab, "BET", known_), sides(tab, "NO BET", known_)
    problems = decision_log.audit(decisions, ledger, now)
    started = min((r["slate"] for r in decisions if r["type"] == "decision"), default=None)

    # ---- the findings are gathered before the sections
    sources = collections.OrderedDict([(PUBLISHED, decided(offered))] + [(where, page_picks(tab, view, shut)) for where, view in VIEWS.items()])
    every = [(where, key, items) for where, base in sources.items() for key, items in groups(base).items()]
    # Money is looked at apart, on what each change would have done at verified
    # prices. Both kinds of looking raise the one bar.
    tried_out = changes(once, config, shut)
    looked = len(every) + len(tried_out)
    found = [(where, key, items, judge(items, looked), spread(items, gap)) for where, key, items in every]
    judged_ = sorted((f for f in found if f[3] != STATES[0] and f[4]), key=lambda f: f[4][3])
    ours = stated(tab)
    chance_given = [{"day": i["day"], "fair": i["ours"], "won": i["home"], "side": "home"} for i in ours]
    # A published pick, on the page that had a verified price for it. The ledger's own
    # price is the last one seen before the game, and nobody was shown to have had it.
    priced = [p for p in (offer(g, PUBLISHED, config, known_, band=False) for g in tab) if p]
    unsure, wrong = unanswered(tab, known_), misnamed(decisions, until)

    # ---- the rules under test: the register's, and the ones these reports wrote
    taken_back = withdrawals(filed)
    for proposal in register["proposals"]:
        if not incomplete(proposal) and proposal["id"] not in taken_back:
            file_test(filed, proposal, now, False, config)
    own = {p["id"]: p for p in register["proposals"]}
    tests_ = [p for p in register["proposals"] if p["id"] not in taken_back] + [
        f["proposal"] for f in registrations(filed) if f["drafted_by_report"] and f["proposal"]["id"] not in own and f["proposal"]["id"] not in taken_back]
    tried = {p["id"] for p in tests_} | {f["proposal"]["id"] for f in registrations(filed)}
    place = 1 + sum(f["proposal"]["id"] not in taken_back for f in registrations(filed))
    fresh, cannot = drafts(judged_, tried_out, passed, looked, place, now, ours)
    known = [(p.get("rule"), p.get("picks"), p.get("forecast")) for p in [f["proposal"] for f in registrations(filed)] + tests_]
    fresh = [p for p in fresh if p["id"] not in tried and (p.get("rule"), p.get("picks"), p.get("forecast")) not in known]
    # ONE NEW TEST A WEEK, the strongest. Groups overlap, so one odd month can flag
    # five that are the same games, and every test begun leaves less for the next.
    new_id = None
    if fresh and not monthly:
        file_test(filed, fresh[0], now, True, config)
        tests_.append(fresh[0])
        tried.add(fresh[0]["id"])
        new_id = fresh[0]["id"]
    trials = []

    def listed(row, want):
        """(the picks a test is about, the settings it reads them by): as its cut-offs
        stood when it began, not as they stand today."""
        then = {"betting_signals": row["cutoffs"]} if row.get("cutoffs") else config
        return [i for i in decided(ledger_picks(ledger, then, shut, seen)) if i["offered"] and i["day"] <= until] if want.get("from") == PUBLISHED else sources.get(want.get("from"), []), then
    ended_ = {(g["slate"], g["key"]): (g["result"] or {}).get("winner") for g in tab}
    for f in registrations(filed):
        back = taken_back.get(f["proposal"]["id"])
        if back and back["on"] > f["from"]:
            problems.append(("proposal", "The test “{}” was withdrawn on {}, after it began. Count it as rejected".format(f["proposal"]["title"], back["on"])))
        elif not back and f["proposal"]["id"] not in {p["id"] for p in tests_}:
            problems.append(("proposal", "The test “{}” was taken out of the register after it began. It keeps its place in line".format(f["proposal"]["title"])))
    for proposal in tests_:
        old = finished(proposal, book, until)
        if old:
            # A VERDICT BELONGS TO THE WORDS IT WAS GIVEN FOR. Print it beside those,
            # whatever is in the register under that id by now.
            row = next((f for f in registrations(filed) if f["proposal"]["id"] == proposal["id"]), {"proposal": proposal})
            began = row["proposal"]
            if fingerprint(proposal) != old.get("fingerprint", fingerprint(proposal)):
                problems.append(("proposal", "“{}” uses the id of the finished test “{}”, or changed its words after it was read. It is not tested. Give it an id of its own".format(
                    proposal["title"], began["title"])))
            proposal = began
            trials.append((proposal, old["state"], old["words"], old["figures"], False))
            now_ = {(i["day"], i["key"]): i["outcome"] for i in listed(row, proposal["picks"])[0]} if (proposal.get("picks") or {}).get("do") == "leave out" else ended_
            moved = sum(now_.get((i["day"], i["key"])) != i["winner"] for i in old["figures"]["games"])
            if moved:
                problems.append(("closed_test", "The finished test “{}” was read on {} result{} that changed afterwards. Its verdict stands as written. "
                                 "Check it by hand before acting on it".format(proposal["title"], moved, "" if moved == 1 else "s")))
            continue
        holes = incomplete(proposal)
        if holes:
            problems.append(("proposal", "The proposal “{}” is not tested: it does not say {}".format(proposal.get("title"), ", ".join(holes))))
            continue
        row = next(f for f in registrations(filed) if f["proposal"]["id"] == proposal["id"])
        run, place = dict(proposal, registered=max(proposal["registered"], row["from"])), row.get("place", 1)
        wants = run.get("picks") or {}
        base, then = listed(row, wants)
        items = (trial_chances(ours, run, until) if run.get("forecast") else trial(once, run, shut, until) if not wants else trial_bets(once, run, shut, until, then) if wants["do"] == "bet" else trial_picks(base, run, shut, until))
        state, words, figures = verdict(items, run, place, until)
        # AN UNEXPECTED CHANGE STOPS THE TEST, before anything it says is kept.
        touched = tampered(row, proposal)
        if wants.get("do") != "leave out" and not run.get("forecast") and proposal["against"] != prediction_cards.RULE:
            # Not a failure of the test: another change was adopted and ended its games.
            state, words = "Suspended", ("No verdict: the betting rule it was set beside ({}) is no longer the one in use ({}). Its conditions are as they were when it began. To go on "
                                         "asking, register it against the new rule under a new id.".format(proposal["against"], prediction_cards.RULE))
        elif touched:
            state, words = "Suspended", "No verdict: {}. Put it back as it was, or register it again under a new id.".format(touched)
        elif state != "Under test":
            words += " Read once, on games to {}.".format(min(until, proposal["plan"]["by"]))
            if not any(v["proposal"] == proposal["id"] for v in book):
                book.append({"schema": 1, "type": "verdict", "proposal": proposal["id"], "state": state, "words": words, "read_to": until, "report": slug,
                             "written_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "place": place, "rule": proposal.get("rule"), "picks": proposal.get("picks"), "forecast": proposal.get("forecast"),
                             "registered": run["registered"], "plan": proposal["plan"], "fingerprint": row["fingerprint"], "method": row["method"], "figures": figures})
        trials.append((proposal, state, words, figures, proposal["id"] == new_id))
    tests = forward(folder, register["plan"], since, until)
    # Every game we took a side in, offered or not: what a club did is no less true for it.
    furthest = learning_patterns.clubs(picks, NAMES)
    change, notes = actions(trials, cannot, problems)
    moved_ = closing(ledger, until=until)

    out = ["# {} learning report: {}".format("Monthly" if monthly else "Weekly", name), "",
           "Written {}. One unit a bet, at the price on the page before the game. “{}” is {}. “All time” is everything up to {}. "
           "Nothing here changes a model, a weight or a rule.".format(now.strftime("%Y-%m-%d %H:%M UTC"), when, name, until), "",
           "BET and NO BET mean every price behind the answer was verified. UNAVAILABLE means something it needed was missing, expired, contradictory "
           "or unverified. Under {} games or {} days nothing is judged.".format(MIN_N, MIN_DAYS), "", "## Your questions", ""]
    unclear = sum(why == "unclear" for g in tab for why in [g["abstained"].get("model")])
    for n, (question, answer) in enumerate(zip(QUESTIONS, answers(when, within, offered, bets, passed, named(tab, "likely"), named(tab, "model"), ours, unsure, unclear,
                                                                  wrong, change, tests, sum(t[4] for t in trials), judged_, furthest, later, trials, decided(picks), register["hypotheses"])), 1):
        out += ["{}. **{}** {}".format(n, question, answer), ""]
    for f in registrations(filed):
        back = taken_back.get(f["proposal"]["id"])
        if back and since <= back["on"] <= str(_today(now)):
            notes.append("- **Withdrawn before it began:** {}. {} {}".format(f["proposal"]["title"], back["why"], "Replaced by {}.".format(back["replaced_by"]) if back["replaced_by"] else ""))
    if change or notes:
        out += ["**What to do**", ""] + change + notes + [""]

    # ---- 1. forecasts
    out += ["# Part 1: Forecasts", "", "Three separate findings: did we name the winner, were our chances right as often as they said, and did we do better than the market. "
            "One can be good while another is bad. No money: a right pick can still have been a bad bet, so every game counts here, whether or not its price could have been had.", "",
            "## Did we name the winner?", ""]
    rows, against_ = [], []
    if decisions:
        for view, title in (("likely", "Picks tab: likely winners"), ("model", "Picks tab: our models")):
            quiet = [i for i in ({"day": g["slate"]} for g in tab if view in g["abstained"])]
            rows += pair(right, title, named(tab, view), (len(within(quiet)), len(quiet)))
            against_ += pair(edge, title, named(tab, view))
    for title, mine in [("Published picks: " + NAMES[s], [i for i in offered if i["sport"] == s]) for s in NAMES] + [
            ("Published picks: all", offered), ("Graded, never offered", [i for i in picks if not i["offered"]])]:
        rows += pair(right, title, mine)
        against_ += pair(edge, title, mine)
    out += table(RIGHT, rows)
    if not decisions:
        out += ["The Picks tab has nothing recorded yet: the tab is not live.", ""]

    out += ["## Were the chances right?", "", "Calibration: of the times a number said 70%, did it happen 70% of the time? Each forecaster is held to its own words here, not to anyone else’s. "
            "“{}” means {} games and {} days, and no miss larger than luck explains. It is not a pass: the range says how far off it could still be.".format(CLEAR, MIN_N, MIN_DAYS), "",
            "**Our Win Model** (NFL only: the other leagues print no chance of our own)", ""]
    out += table(CHANCE, calibration(chance_given)) if ours else ["None finished.", ""]
    market_ = decided(picks)
    out += (["**The market**, on every graded pick, all time", ""] + table(CHANCE, calibration(market_))) if market_ else []

    out += ["## Did we beat the market?", "", "**The picks against their prices.** Short prices are right often, so a share right means nothing until it is set beside what the price expected.", ""]
    out += table(EDGE, against_)
    out += ["**Our Win Model against the market**, on the same games. Lower log loss is better.", ""]
    named_ours = [{"day": i["day"], "home": i["home"], "Win Model": i["ours"], "Market": i["market"]} for i in ours]
    out += table(["All time", "Games", "Right", "Log loss", "Brier", "Log loss against the market"], forecasters(named_ours, ("Win Model", "Market"))) if ours else ["None finished.", ""]
    if moved_:
        out += ["**Did prices move toward our picks after we first saw them?** (all time) The market changing its mind, not a price anyone was shown to have had.", ""] + table(["", "Picks", "Move", "95% range"], moved_)

    out += ["## Production against the challengers", ""]
    if tests is None:
        out += ["The forward test’s record was not read in this run.", ""]
    else:
        out += table(["", "Counted predictions", "Finished " + when.lower(), "Finished, all time", "Needed for a verdict"], tests["count"])
        out += ["{} final score{} corrected after being settled. Each game counts on its latest result; a verdict already given is not worked out again.".format(
            tests["corrected"], " was" if tests["corrected"] == 1 else "s were"), ""] if tests["corrected"] else []
        out += table(["Same games, all time", "Games", "Right", "Log loss", "Brier", "Log loss against the market"], tests["models"]) if tests["models"] else []
        out += (["**Were their chances right?** The same check as above, on each of them. The forward test’s own condition asks only that no ten-point band of 100 games is far off, which "
                 "lets a model about 3 points too sure of itself through more than half the time. Look here as well before approving one.", ""] + table(["Forecaster"] + CHANCE[1:], tests["chances"])) if tests["chances"] else []
        out += ["**The reviewer.** Did picks with a serious objection do worse than they said?", ""] + table(
            ["", "Finished", "Won", "Said", "95% range of the gap"], tests["reviewer"])

    out += ["## Patterns", "", "{} groups looked at, {} with enough picks to judge ({} picks over {} days). At that many, about {:.1f} would pass "
            "the usual 95% test by luck, so the bar is raised to match.".format(len(every), len(judged_), MIN_N, MIN_DAYS, .05 * len(judged_)), ""]
    rows = [["{} · {}".format(*key), where, len(items), points(got[0]), span(got), state] for where, key, items, state, got in (judged_ if monthly else judged_[:6])]
    out += table(["Group, all time", "From", "Picks", "Points against the market", "95% range", "State"], rows) if rows else ["Nothing to judge yet.", ""]

    out += ["**Clubs.** The furthest from its prices in each league, over every graded pick on it and against it. Somebody is always the furthest, so the last column is how often "
            "a record with nothing wrong in it has a club as far off as this one. “Beyond luck” needs that under 5% over all the leagues together.", ""]
    out += table(["League, all time", "Finished picks", "Furthest club", "Its games", "Won", "Prices expected", "Luck alone", "State"], [
        [c["league"], c["games"], c["club"], c["n"], c["won"], "{:.1f}".format(c["expected"]), "under 1%" if c["luck"] < .01 else "{:.0%}".format(c["luck"]), "Beyond luck" if c["beyond"] else "Continue monitoring"]
        for c in furthest]) if furthest else ["No club has {} finished picks yet.".format(learning_patterns.CLUB_GAMES), ""]

    # ---- 2. money
    out += ["# Part 2: Bets", "", "## Recommended bets", "", "Only what the page said BET on, at the price it showed, with proof it was up in time.", ""]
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
        out += ["**A good decision or a good result?** A price was good if one unit on it was worth more than a unit at the closing no-vig chance. Where no closing price is known it was neither.", ""]
        out += table(["All time", "Won", "Lost", "Average value at the close"], quality("Bet", bets))
        against = comparable(bets, passed)
        if against:
            both = [i for i in against if i["c"] is not None]
            out += ["**Against verified passes at similar prices in the same league:** {} bets, {} a unit better or worse on results ({}){}. {}.".format(
                len(against), pct(mean(i["x"] for i in against), True), span(spread(against, lambda i: i["x"])),
                ", {} by the closing price, on the {} of {} where both have one ({})".format(pct(mean(i["c"] for i in both), True), len(both), len(against), span(spread(both, lambda i: i["c"]))) if both else "",
                judged(against)), ""]
        else:
            out += ["**Against verified passes at similar prices:** nothing to compare yet.", ""]

    out += ["## Published picks at a verified price", "", "The Signal Score’s picks on the Games and Bets tabs. They are leans, not recommendations. A return needs a price somebody could have had: the pick as "
            "it stood on the day’s page, at a price confirmed beside the other books and still good when the page went up. {} published picks have been graded and {} had one. For the rest there is no return, good or bad.".format(
                len(offered), sum(p["outcome"] is not None for p in priced)), ""]
    rows = []
    for s in NAMES:
        rows += pair(money, NAMES[s], [i for i in priced if i["sport"] == s])
    out += table(MONEY, rows + pair(money, "All", priced))
    if monthly:
        by = collections.OrderedDict()
        for i in sorted(offered, key=lambda i: i["day"]):
            by.setdefault((i["day"][:7], i["sport"]), []).append(i)
        out += ["## Month by month", "", "Published picks against what their prices expected.", ""] + table(EDGE, [edge(NAMES[s], m, items) for (m, s), items in by.items()])

    # ---- 3. the passes
    reasons = passes(passed, within)
    out += ["# Part 3: Passes", "", "## What we passed on", "", "Hypothetical: nobody was told to bet these, and none of it is in a return above. Only passes on verified prices are "
            "here. “Right to pass” is by the closing price, whatever the result. Most bets lose about the book’s margin whatever the reason, so a reason has to do worse than “prices alone expected” to have picked out bad ones.", ""]
    out += table(["Reason", when, "All time", "Would have returned", "95% range", "Right to pass", "Prices alone expected", "So far"], reasons) if reasons else ["None settled.", ""]
    if reasons:
        out += table(["All time", "Won", "Lost", "Average value at the close"], quality("Passed on", passed))

    # ---- 4. what could not be judged
    out += ["# Part 4: What could not be judged", "", "## Data and grading problems", ""]
    if decisions:
        out += table(["Missing", when, "All time", "Had been a BET at the last check", "Worth taking at the close, at a price nobody confirmed"], missing(unsure, within)) if unsure else ["Every game had an answer.", ""]
        if wrong:
            out += ["**Misnamed when they were written.** The page said NO BET on prices nobody had confirmed. The rows are kept as written; every table here "
                    "reads them as UNAVAILABLE.", ""] + table(["Day", "Answers", "What was missing"], [
                        [day, sum(codes.values()), ", ".join("{} ({})".format({"legs_unverified": "boosts with legs nobody had checked"}.get(c, RULES.get(c, c).lower()), k)
                                                             for c, k in codes.most_common())] for day, codes in wrong.items()])
        ended = [i for i in bets + passed if i["outcome"] in ("won", "lost", "push")]
        out += ["**Closing price on file:** {} of {} finished bets and passes.".format(sum(i["close"] is not None for i in ended), len(ended)), ""]
    out += (["- {}".format(text) for _, text in problems[:40]] or ["None found."]) + [""]
    if len(problems) > 40:
        out += ["…and {} more.".format(len(problems) - 40), ""]

    # ---- 5. the boosts
    out += ["# Part 5: Boosted tickets", "", "## Boosted tickets", "", "On five reference promos. Nobody was offered these, so they are no recommendation and no wager of anyone’s: "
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
    out += ["Two older logs, of reference tickets ({:,} rows) and of price edges ({:,} rows), are not added up here: they do not record that a reader could have had the price. "
            "`python3 boost_log.py --report` and `python3 line_shop.py --report` print them as they are.".format(len(tickets), len(prices or ())), ""]

    # ---- the tests
    out += ["# Rules, changes and ideas", "", "## Would another rule have done better?", "", "Each one runs beside what the page really recommended, on the same games and at verified prices, from the day after it was "
            "written down to its last day. The same side at the same price is no difference, so a bet the page already made is never counted as a gain. Each test’s bar is fixed when it begins, and "
            "later tests start with a higher one ({} begun so far). A finished test is read once: its row does not move again, whatever is played later. None is adopted without your approval.".format(
                sum(f["proposal"]["id"] not in taken_back for f in registrations(filed))), ""]
    rows, parts = [], []
    for proposal, state, words, n, _ in trials:
        wins, chance = (proposal.get("picks") or {}).get("do") == "leave out", proposal.get("forecast")
        row = next((f for f in registrations(filed) if f["proposal"]["id"] == proposal["id"]), None)
        rows.append([proposal["title"], "{} to {}".format(max(proposal["registered"], row["from"]) if row else proposal["registered"], proposal["plan"]["by"]), n["compared"], n["different"],
                     "—" if chance else signed(n["units"]) + (" wins" if wins else ""), valued(n["close"], sum(g["c"] is not None for g in n["games"]), n["different"], wins, chance), state, words])
        parts += [[proposal["title"], KINDS[k["kind"]] if not wins else {"removed": "Pick left out", "unchanged": "Pick kept"}.get(k["kind"], k["kind"]), k["n"],
                   "—" if chance else signed(k["units"]) + (" wins" if wins else ""), "—" if k["kind"] in ("unchanged", "unavailable") else valued(k["close"], k.get("known", k["n"]), k["n"], wins, chance)] for k in n.get("kinds", [])]
    rows += [[f["proposal"]["title"], "{}, withdrawn {}".format(f["from"], taken_back[f["proposal"]["id"]]["on"]), 0, 0, "—", "—", "Withdrawn", taken_back[f["proposal"]["id"]]["why"]]
             for f in registrations(filed) if f["proposal"]["id"] in taken_back]
    out += table(["Proposed rule", "Registered, and last day", "Games compared", "Different bets", "Units against today’s bets", "Value at the close", "State", ""], rows) if rows else ["None under test.", ""]
    out += (["**What each one did differently**", ""] + table(["Proposed rule", "What it did", "Games", "Units against today’s bets", "Value at the close"], parts)) if parts else []
    for proposal, state, _, _, new in trials:
        if monthly or new:
            out += ["### " + proposal["title"], ""]
            for f in FIELDS:
                text = "; ".join("{}: {}".format(k, v) for k, v in proposal[f].items()) if isinstance(proposal[f], dict) else proposal[f]
                out.append("- **{}:** {}".format(f.replace("_", " ").capitalize(), text))
            out.append("")

    out += ["**Checking prices at noon and 6 PM.** {}".format("{}. {}".format(later[0].capitalize(), later[1]) if later else "Registered and not begun: it is off until you switch it on.")
            + " Its own reports are in reports/price-checks.", ""]
    out += ["## Changes in use", "", "Each one is dated, so it can be undone. Before and after are different games, so a gap between them is not proof that a change worked or failed.", ""]
    rows = []
    for c in register["changes"]:
        mine = [i for i in decided(offered) if i["sport"] == c["sport"]]
        old, new = [i for i in mine if i["day"] < c["adopted"]], [i for i in mine if i["day"] >= c["adopted"]]
        rows.append([c["title"], c["adopted"]] + ["{} on {}".format(points(mean(map(gap, x))), len(x)) if x else "none yet" for x in (old, new)] + [c["undo"]])
    out += table(["Change", "Since", "Points against the market before", "After", "To undo"], rows)

    out += ["## Ideas on file", ""] + table(["Idea", "State", "What is known", "Next"], [
        [h["title"], h["state"], h["evidence"], h["next"]] for h in sorted(register["hypotheses"], key=lambda h: -STATES.index(h["state"]))])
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
    book, filed = load_verdicts(args.due or REPORTS), load_filed(args.due or REPORTS)
    decisions = decision_log.load()
    # What is still missing is asked for once more before anything is averaged: the bets
    # first. Only for a report that is kept, so reading one on a screen fetches nothing.
    since, order = str(_today(now) - datetime.timedelta(days=40)), {"BET": 0, "NO BET": 1}
    asked = sorted((g for g in decision_log.games(decisions) if g["slate"] >= since), key=lambda g: order.get(g["status"], 2))
    known_ = closing_prices.fill(asked, args.forward, now) if args.due else closing_prices.known(args.forward)
    later = price_study.summary(args.forward, now)
    for monthly in wanted:
        known, begun = len(book), len(filed)
        text, name = build(signal_report.load_ledger(), decisions, boost_log.load(), line_shop.load(), load_register(),
                           config, now, monthly, args.forward, book, filed, known_, later)
        if not args.due:
            print(text)
            continue
        os.makedirs(args.due, exist_ok=True)
        # Before the report that announces it. If the run dies between the two, the
        # next one finds the verdict and prints the same words.
        for file, rows in ((REGISTRATIONS, filed[begun:]), (VERDICTS, book[known:])):
            if rows:
                with open(os.path.join(args.due, file), "a", encoding="utf-8") as fh:
                    fh.writelines(json.dumps(v, ensure_ascii=False) + "\n" for v in rows)
        path = os.path.join(args.due, name + ".md")
        with open(path, "x", encoding="utf-8") as fh:       # never over one already written
            fh.write(text)
        print("learning report: wrote " + path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
