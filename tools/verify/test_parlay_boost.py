"""Regression tests for the boosted-parlay arithmetic (parlay_boost.py) and
the market chance bet_board puts on every leg.

Run: python3 -m tools.verify.test_parlay_boost   (from the repo root)

WHY THIS IS PINNED. The Bets tray prints "worth +20.9% per $1" beside a real
ticket. Every way that number can be wrong reads as a reason to bet:

  * THE BOOST MULTIPLIES WINNINGS, NOT THE PAYOUT. +312 at a 50% boost pays
    +468. Multiplying the whole payout gives +518 and overstates every value.
  * THE CHANCE IS THE MARKET'S, WITH THE VIG OUT. Using the raw break-even
    (vig in) as the chance makes every ticket look fair before the boost;
    using one side's price alone cannot remove a margin at all.
  * VIG COMPOUNDS. The break-even boost must rise with every leg added.
  * A PROMO TERM IS A HARD LINE. "-200 per leg" admits -200 and refuses -201;
    "+300 minimum" admits +300. Off by one in either direction tells the
    reader a ticket qualifies when the book will refuse the boost.
  * NO CHANCE IS BETTER THAN A WRONG ONE. Two legs from one game, or a leg
    with a one-sided price, get no probability and no value.
  * NO DEFAULT PROMO, and no score in the price: the module takes every term
    from its caller and never reads a Signal Score.

The board is REAL: tools/verify/bets_fixture.json (14 games from the
committed store at f99baf7), built by the real bet_board.build. The legs used
are CWS -240, CAR -148 and TOR -136, plus BUF -340 and KC -575. Boundary
cases use prices stated in the assertion (a promo line is arithmetic on a
number, not a property of a feed). One edge edits one field: a game whose
OTHER side has no price (822760's away_ml set to None).

Sabotage-checked when written (2026-11-10, PYTHONDONTWRITEBYTECODE=1, sources
byte-identical afterwards), failures measured, of 51:
  P1  boost multiplies the whole payout             5 fail
  P2  chance = raw break-even (vig left in)         8 fail
  P3  a one-sided price accepted                    2 fail
  P4  leg floor refuses the line itself             2 fail
  P5  leg floor compared the wrong way              6 fail
  P6  total minimum excludes the line itself        1 fail
  P7  only the first unmet term reported            1 fail
  P8  same-game legs priced as independent          1 fail
  P9  a leg without a chance treated as certain     1 fail
  P10 break-even boost ignores the stake            2 fail
  P11 min legs off by one                           1 fail
  B1  board gives every leg the HOME side's chance  8 fail
  B2  board uses the break-even as the chance       9 fail
The page repeats the formula in bets.js; tools/verify/run.js pins its numbers
to this module's and was sabotaged six ways of its own (see its README).

WHICH TICKET (section 7, 2026-11-12, 27 checks, of 78). suggest() names the
tickets for a promo, so a wrong one reads as advice: the best value per
dollar, and the best Kelly growth. Sabotage-checked the same way:
  S1  boost multiplies the whole payout             fails the value checks
  S2  the +100 leg cap ignored (underdogs as legs)  11 fail
  S3  the promo's leg floor ignored                 1 fail
  S4  the total minimum ignored                     3 fail
  S6  two legs from one game on a ticket            1 fail
  S7  a leg with no chance treated as certain       1 fail
  S8  a zero boost given a suggestion               1 fail
  S9  the size budget set to 10                     12 fail (nothing is searched)
  S10 "best value" picks the likeliest instead      5 fail
  S12 +100 itself refused                           1 fail
  S13 only the minimum size searched                3 fail
  G1  the growth ticket picked on value             5 fail
  G2  Kelly stake not divided by the net odds       7 fail
  G3  Kelly computed on the unboosted odds          8 fail
  G4  a losing ticket offered as the growth ticket  1 fail
  G5  growth = the likeliest ticket                 5 fail
S1-S13 were measured against the first version of the second ticket ("the
likeliest that keeps half the best value", a judgment constant); G1-G5 against
the Kelly growth ticket that replaced it the same day.

SHARED LEGS (2026-12-03, 2 checks). `shared` names the legs two DIFFERENT
tickets have in common. Sabotaged: H1 `shared` filled when the tickets are the
same (every leg, "shares everything with itself") fails 1; H2 the legs NOT in
common reported instead fails 1.

EVERY PRICED SIDE (section 8, 2026-12-07, 15 checks, of 94). The legs are
now both sides of every priced game (bet_board.build's `legs`), so a ticket
may not carry two sides of one game, and when the two tickets take opposite
sides of one game they can never both cash, which `opposed` names. Section 8
pins the fixture board's real answer (value NYM TOR CAR +686, 15.7%, +23.7%;
growth WSH CAR BAY +456; opposed NYM/WSH; shared CAR). Sabotaged, source
byte-identical after:
  M1 only the home side as a leg (bet_board)   8 fail
  M2 two sides of one game allowed on a ticket 8 fail (the P2/P3/3+/4+
                                                 sweeps, the tickets, opposed,
                                                 shared, the -120 floor)
  M3 `opposed` never filled                    1 fail

A BOOSTED SINGLE (section 9, 2026-12-07, 11 checks, of 105). DraftKings also
boosts one straight bet; Min legs 1 searches singles too, Max legs 1 singles
only, a blank minimum is still 2. On the fixture: NYM -109 at 50% pays +138,
cashes 49.9%, worth +18.5%, Kelly 13.5%; at 25%, +7.1%. Sabotaged four ways:
  M1  the minimum floored at 2 again                5 fail
  M2  the maximum ignored by the search             5 fail
  M3  check() ignoring the maximum                  1 fail
  M4  a maximum under the minimum searched anyway   1 fail

A LEG AT EXACTLY THE SHORTEST PRICE (section 10, 2026-12-26, 11 checks, of 116).
The board's six-place decimal made -155 "shorter than -155", and 144 other
minimums like it, and turned a BET of 2026-12-24 into No bet. Every minimum
from -101 to -400 is asked, and even money both ways. On the code before the fix
5 fail. Sabotaged nine ways:
  L1  the rounded decimal compared again, both places    5 fail
  L2  only in check() / only in eligible_legs()          2 / 5 fail
  L3  the minimum itself refused                         7 fail
  L4  a point shorter allowed                            6 fail
  L5  American prices compared as plain numbers          2 fail
  L6  a leg with no American price not checked           7 fail
  L7  its tolerance widened to 1e-6 / removed            1 / 1 fail

A TICKET AT EXACTLY THE MINIMUM TOTAL (section 11, 2026-12-26, 13 checks, of 129).
The same six places, multiplied: -300 and -200 make +100 and "paid under +100".
make_fixture._total_minimum lists all 1,267 tickets of one to three legs near enough
a line for rounding to decide them, and judges each in whole numbers. The code before
the fix is wrong on 218: 145 singles, 4 pairs and 65 threes refused on the line, 2
threes refused just over it, and 2 LET IN just under it. So the tolerance is pinned
from both sides, and 7 totals DraftKings printed itself agree. 6 fail on that code. Sabotaged ten ways:
  T1  the rounded decimals multiplied again, both places  6 fail
  T2  only in check() / only in suggest()                 5 / 6 fail
  T3  the line itself refused: suggest() / check()        7 / 8 fail
  T4  suggest()'s tolerance removed / widened to 1e-6     1 / 2 fail
  T5  check()'s tolerance widened to half a point         7 fail
  T6  the ticket paid at its own prices, not the board's  1 fail
  T7  no fallback for a leg with no American price        the suite stops with an error
"""

import ast
import copy
import json
import math
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _ROOT)

import bet_board  # noqa: E402
import parlay_boost as pb  # noqa: E402
import yaml  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
checks = {"pass": 0, "fail": 0}
failures = []


def ok(name, cond, detail=""):
    if cond:
        checks["pass"] += 1
    else:
        checks["fail"] += 1
        failures.append(name + (": " + str(detail) if detail else ""))


def near(a, b, tol=1e-4):
    return a is not None and b is not None and abs(a - b) <= tol


FX = json.load(open(os.path.join(HERE, "bets_fixture.json")))
CONFIG = yaml.safe_load(open(os.path.join(_ROOT, "config.yaml")))
BOARD = bet_board.build(FX["entities"], CONFIG, [])
ROWS = {l["side"]: l for l in BOARD["parlay"] + BOARD["straight"]}


def legs(*sides):
    return [{"game": ROWS[s]["id"], "decimal": ROWS[s]["decimal"],
             "fair": ROWS[s]["fair"], "label": s} for s in sides if s in ROWS]


def priced(american, fair=None, game=None):
    dec = pb.american_to_decimal(american)
    return {"game": game or "g{}".format(american), "decimal": dec,
            "fair": fair if fair is not None else 1.0 / dec, "label": "{:+d}".format(american)}


# ----------------------------------------------------------- 1. conversions
ok("+300 is decimal 4.0, -200 is 1.5, +100 and -100 are both 2.0",
   (pb.american_to_decimal(300), pb.american_to_decimal(-200),
    pb.american_to_decimal(100), pb.american_to_decimal(-100)) == (4.0, 1.5, 2.0, 2.0))
ok("zero and garbage have no decimal",
   pb.american_to_decimal(0) is None and pb.american_to_decimal("OFF") is None
   and pb.american_to_decimal(None) is None)
ok("decimal back to American, as a book prints it",
   (pb.decimal_to_american(4.0), pb.decimal_to_american(1.5), pb.decimal_to_american(2.0))
   == (300, -200, 100))

# ------------------------------------------------------ 2. the market chance
# BUF -340 against LAC +270 (the fixture's own two prices for that game).
buf_game = FX["entities"][ROWS["BUF"]["id"]]["odds"]
pair = pb.no_vig(buf_game["home_ml"], buf_game["away_ml"])
ok("no-vig: the two sides sum to exactly 1", pair is not None and near(sum(pair), 1.0, 1e-12), pair)
raw = 1 / pb.american_to_decimal(buf_game["home_ml"]) + 1 / pb.american_to_decimal(buf_game["away_ml"])
ok("  the raw break-evens sum to MORE than 1 (that excess is the vig)", raw > 1.02, raw)
ok("  BUF's market chance is its break-even scaled down by that excess",
   near(ROWS["BUF"]["fair"], (1 / ROWS["BUF"]["decimal"]) / raw, 1e-6), (ROWS["BUF"]["fair"], raw))
ok("  one side alone gives no chance", pb.no_vig(-340, None) is None and pb.no_vig(None, 270) is None)
ok("  nor does an OFF line", pb.no_vig("OFF", "OFF") is None)
ok("every board leg carries a market chance between 0 and 1",
   bool(ROWS) and all(l["fair"] is not None and 0 < l["fair"] < 1 for l in ROWS.values()),
   {s: l["fair"] for s, l in ROWS.items()})
ok("  and it is always BELOW the price's break-even (the vig is out)",
   all(l["fair"] < l["break_even"] for l in ROWS.values()),
   {s: (l["fair"], l["break_even"]) for s, l in ROWS.items()})
ok("  the picked side gets ITS chance, home or away",
   all(near(l["fair"], pb.fair_prob(FX["entities"][l["id"]]["odds"], l["at_home"]), 1e-6)
       for l in ROWS.values()))
ok("  a favourite's chance is above a half and an underdog's below",
   ROWS["KC"]["fair"] > 0.5 > ROWS["APP"]["fair"], (ROWS["KC"]["fair"], ROWS["APP"]["fair"]))
# EDGE, one field edited: the OTHER side of TOR's game has no price.
half = copy.deepcopy(FX["entities"])
half["822760"]["odds"]["away_ml"] = None
half_rows = {l["side"]: l for b in [bet_board.build(half, CONFIG, [])]
             for l in b["parlay"] + b["straight"]}
ok("a leg whose other side is unpriced keeps its row but has NO market chance",
   "TOR" in half_rows and half_rows["TOR"]["fair"] is None, half_rows.get("TOR"))

# ------------------------------------------------------- 3. the promo terms
ok("no terms at all: any ticket qualifies", pb.check(legs("CWS", "CAR"), {}) == []
   and pb.check(legs("CWS"), None) == [])
ok("min legs: 2 of 3 is refused, 3 of 3 passes",
   pb.check(legs("CWS", "CAR"), {"min_legs": 3}) == ["needs 3+ legs"]
   and pb.check(legs("CWS", "CAR", "TOR"), {"min_legs": 3}) == [])
ok("leg floor -200 refuses the -240 leg, by name",
   pb.check(legs("CWS", "CAR", "TOR"), {"leg_floor_american": -200}) == ["CWS is shorter than -200"])
ok("  and -250 admits it", pb.check(legs("CWS", "CAR", "TOR"), {"leg_floor_american": -250}) == [])
ok("  the line itself qualifies: -200 against a -200 floor",
   pb.check([priced(-200)], {"leg_floor_american": -200}) == [])
ok("  one tick shorter does not: -201", pb.check([priced(-201)], {"leg_floor_american": -200}) != [])
ok("  an underdog always clears a favourite's floor",
   pb.check([priced(120)], {"leg_floor_american": -200}) == [])
ok("  a +100 floor refuses every favourite and admits even money",
   pb.check([priced(-110)], {"leg_floor_american": 100}) != []
   and pb.check([priced(100)], {"leg_floor_american": 100}) == []
   and pb.check([priced(-100)], {"leg_floor_american": 100}) == [])
three = legs("CWS", "CAR", "TOR")                      # +312
ok("total: +312 clears a +300 minimum and fails a +400 one",
   pb.check(three, {"min_total_american": 300}) == []
   and pb.check(three, {"min_total_american": 400}) == ["pays under +400"])
ok("  exactly +300 clears +300 (two +100 legs)",
   pb.check([priced(100, game="a"), priced(100, game="b")], {"min_total_american": 300}) == [])
ok("  +100 minimum on the whole ticket: a single -150 fails, two of them pass",
   pb.check([priced(-150)], {"min_total_american": 100}) != []
   and pb.check([priced(-150, game="a"), priced(-150, game="b")], {"min_total_american": 100}) == [])
allbad = pb.check(legs("BUF", "KC"), {"min_legs": 3, "min_total_american": 300, "leg_floor_american": -200})
ok("every unmet term is listed, not just the first", len(allbad) == 4, allbad)

# ----------------------------------------------------------- 4. the value
r = pb.evaluate(three, {"boost_pct": 50})
ok("CWS+CAR+TOR: +312, market chance 21.3%",
   r["american"] == 312 and near(r["win_prob"], 0.2130, 5e-4), r)
ok("  the chance is the PRODUCT of the legs' market chances",
   near(r["win_prob"], ROWS["CWS"]["fair"] * ROWS["CAR"]["fair"] * ROWS["TOR"]["fair"], 1e-9), r)
ok("  unboosted it is worth -12.3% (the vig, compounded)", near(r["ev_unboosted"], -0.1227, 5e-4), r)
ok("  a 50% boost multiplies the WINNINGS: +312 pays +468, not +518",
   r["boosted_american"] == 468, r["boosted_american"])
ok("  and is worth +20.9% per unit", near(r["ev_boosted"], 0.2094, 5e-4), r)
P, D = r["win_prob"], r["decimal"]
ok("  which is P*(1 + (D-1)*1.5) - 1, recomputed here",
   near(r["ev_boosted"], P * (1 + (D - 1) * 1.5) - 1, 1e-12))
ok("  break-even boost 18.47%", near(r["break_even_boost"], 0.1847, 5e-4), r)
at = pb.evaluate(three, {"boost_pct": 100 * r["break_even_boost"]})
ok("  at exactly that boost the ticket is worth exactly its stake", near(at["ev_boosted"], 0.0, 1e-9), at)
zero = pb.evaluate(three, {"boost_pct": 0})
ok("  a 0% boost changes nothing", near(zero["ev_boosted"], zero["ev_unboosted"], 1e-12)
   and zero["boosted_american"] == zero["american"], zero)
none = pb.evaluate(three, {})
ok("no boost entered: no boosted price and no boosted value, but the rest stands",
   none["boost"] is None and none["ev_boosted"] is None and none["boosted_american"] is None
   and none["priceable"] and near(none["ev_unboosted"], r["ev_unboosted"], 1e-12), none)

# Vig compounds: each extra leg needs a bigger boost.
needs = [pb.evaluate(legs(*sides))["break_even_boost"]
         for sides in (("CWS",), ("CWS", "CAR"), ("CWS", "CAR", "TOR"), ("CWS", "CAR", "TOR", "BUF"))]
ok("the break-even boost RISES with every leg added", needs == sorted(needs) and len(set(needs)) == 4, needs)
four = [priced(-200, fair=0.96 / 1.5, game=g) for g in "abcd"]
ok("four legs each returning 0.96 return 0.849 together",
   near(pb.evaluate(four)["ev_unboosted"], 0.96 ** 4 - 1, 1e-9))
fair2 = [priced(-200, game="a"), priced(150, game="b")]
f = pb.evaluate(fair2, {"boost_pct": 30})
ok("fair-priced legs are worth exactly their stake and need no boost",
   near(f["ev_unboosted"], 0.0, 1e-12) and near(f["break_even_boost"], 0.0, 1e-12), f)
ok("  and on them the boost's whole value is b * P * (D - 1)",
   near(f["ev_boosted"], 0.30 * f["win_prob"] * (f["decimal"] - 1), 1e-12), f)

# ------------------------------------------------- 5. when there is no chance
same = [priced(-150, game="g1"), priced(-120, game="g1")]
s = pb.evaluate(same, {"boost_pct": 50})
ok("two legs from ONE game: priced as a ticket, but given no chance and no value",
   s["american"] is not None and not s["priceable"] and s["win_prob"] is None
   and s["ev_boosted"] is None and "correlated" in (s["why"] or ""), s)
nofair = legs("CWS", "CAR")
nofair[1]["fair"] = None
n = pb.evaluate(nofair, {"boost_pct": 50})
ok("a leg with no market chance: no probability and no value for the ticket",
   not n["priceable"] and n["win_prob"] is None and n["ev_boosted"] is None, n)
ok("  but the promo terms are still checked", n["qualifies"] is True and n["reasons"] == [], n)
e = pb.evaluate([], {"boost_pct": 50})
ok("no legs: nothing is priced and nothing throws", not e["priceable"] and e["decimal"] is None, e)

# ----------------------------------------- 6. no default promo, no score in it
SRC = open(os.path.join(_ROOT, "parlay_boost.py")).read()
IMPORTED = sorted({a.name for n in ast.walk(ast.parse(SRC)) if isinstance(n, ast.Import) for a in n.names}
                  | {n.module for n in ast.walk(ast.parse(SRC)) if isinstance(n, ast.ImportFrom)})
ok("the module imports only `math` (for Kelly's logarithm): no score, signal, ledger or config reaches a price",
   IMPORTED == ["math"], IMPORTED)
ok("  and never reads a Signal Score", '"score"' not in SRC and "['score']" not in SRC)
for name in ("signal_core.py", "nfl_signals.py", "cfb_signals.py", "epl_signals.py", "betting_signals.py"):
    ok("  {} does not import the pricing module (invariant 1)".format(name),
       "parlay_boost" not in open(os.path.join(_ROOT, name)).read())
JS = open(os.path.join(_ROOT, "web", "insights", "bets.js")).read()
# The one form is the calculator's since 2026-12-24 (offers.js, inside Parlay).
FORM = open(os.path.join(_ROOT, "web", "insights", "offers.js")).read()
ok("the page starts with every promo field blank",
   'var BLANK = { boost: "", stake: "", min: "", max: "", floor: "", total: "", maxStake: "", maxExtra: "", maxWin: "", expires: "", sports: [], day: "soonest" };' in FORM)

# ------------------------------------------------- 7. which ticket (suggest)
# The fixture board's seven favourites, and APP +440, which the owner's rule
# keeps out (no leg past +100):
#   TOR -136  CAR -148  CWS -240  BUF -340  BAY -380  KC -575  TULN -1050
ALL = legs(*ROWS)


def names(ticket):
    return sorted(l["label"] for l in ticket["legs"]) if ticket else None


class _Missing(dict):
    """A ticket that was not suggested: every figure reads as NaN, so a check
    on it FAILS instead of crashing the suite on None["ev_boosted"]."""
    def __missing__(self, key):
        return [] if key == "legs" else float("nan")


def got(result, which):
    return result.get(which) or _Missing()


P3 = {"boost_pct": 50, "min_legs": 3, "min_total_american": 300}
s = pb.suggest(ALL, P3)
ok("suggest: 50% boost, 3+ legs, +300 -- the three LONGEST favourites, TOR CAR CWS",
   names(s["value"]) == ["CAR", "CWS", "TOR"], names(s["value"]))
ok("  priced exactly as evaluate() prices those legs: +468, 21.3%, +20.9%",
   got(s, "value")["boosted_american"] == 468 and near(got(s, "value")["win_prob"], 0.2130, 5e-4)
   and near(got(s, "value")["ev_boosted"], pb.evaluate(legs("TOR", "CAR", "CWS"), P3)["ev_boosted"], 1e-12),
   s["value"])
ok("  the underdog is not a leg: 7 eligible of 8, APP +440 left out",
   s["eligible"] == 7 and "APP" in ROWS and all("APP" not in (names(t) or []) for t in (s["value"], s["growth"])), s["eligible"])
ok("  every ticket counted meets the terms: 26 qualify, and no three shorter favourites do",
   s["qualifying"] == 26 and pb.check(legs("BUF", "BAY", "KC"), P3) != [], s["qualifying"])
ok("  with a +300 minimum the growth ticket is the same ticket (nothing shorter qualifies)",
   names(s["growth"]) == names(s["value"]))
ok("  and the same ticket shares nothing with itself: `shared` is empty, not every leg",
   s["shared"] == [], s["shared"])
brute = []
import itertools  # noqa: E402
pool = [l for l in ALL if l["decimal"] <= 2.0]
for n in (3, 4, 5):
    for combo in itertools.combinations(pool, n):
        r = pb.evaluate(list(combo), P3)
        if r["qualifies"]:
            brute.append((r["ev_boosted"], r["win_prob"], sorted(l["label"] for l in combo)))
ok("  an independent brute force over evaluate() agrees on the count and the best",
   len(brute) == 26 and max(brute)[2] == names(s["value"]), (len(brute), max(brute)))

P2 = {"boost_pct": 50, "min_legs": 2}
s2 = pb.suggest(ALL, P2)
ok("two legs allowed: best value is the two longest, TOR CAR (+21.7%, 31.5%)",
   names(s2["value"]) == ["CAR", "TOR"] and near(got(s2, "value")["ev_boosted"], 0.2174, 5e-4)
   and near(got(s2, "value")["win_prob"], 0.3152, 5e-4), s2["value"])
ok("  FEWER legs beat more: no three-leg ticket is worth as much",
   got(s2, "value")["ev_boosted"] > got(s, "value")["ev_boosted"])

# THE GROWTH TICKET. 50%, 3+ legs, no total minimum: the value ticket is still
# the three longest, and the Kelly-growth ticket is three SHORTER favourites
# that cash half again as often.
P4 = {"boost_pct": 50, "min_legs": 3}
s4 = pb.suggest(ALL, P4)
ok("no total minimum: value is still TOR CAR CWS, growth is CAR BUF BAY",
   names(s4["value"]) == ["CAR", "CWS", "TOR"] and names(s4["growth"]) == ["BAY", "BUF", "CAR"],
   (names(s4["value"]), names(s4["growth"])))
ok("  the two tickets share CAR: `shared` names it, and only it",
   sorted(l["label"] for l in s4["shared"]) == ["CAR"], s4["shared"])
ok("  growth cashes more often (32.2% v 21.3%) for less value per $1 (+16.2% v +20.9%)",
   near(got(s4, "growth")["win_prob"], 0.3221, 5e-4) and near(got(s4, "growth")["ev_boosted"], 0.1624, 5e-4)
   and got(s4, "growth")["boosted_american"] == 261, s4["growth"])


def kelly_by_hand(ticket, boost=0.5):
    net = (ticket["decimal"] - 1.0) * (1.0 + boost)
    f = (ticket["win_prob"] * (1.0 + net) - 1.0) / net
    return f, ticket["win_prob"] * math.log(1.0 + f * net) + (1.0 - ticket["win_prob"]) * math.log(1.0 - f)


for which, f_want in (("value", 0.0448), ("growth", 0.0623)):
    f, g = kelly_by_hand(got(s4, which)) if s4[which] else (float("nan"), float("nan"))
    ok("  {}: Kelly stake {:.1f}% of bankroll, recomputed here as EV / net odds".format(which, 100 * f_want),
       near(got(s4, which)["kelly"], f_want, 5e-4) and near(got(s4, which)["kelly"], f, 1e-12)
       and near(got(s4, which)["log_growth"], g, 1e-12), (got(s4, which)["kelly"], f))
ok("  and it does grow a Kelly bankroll faster: 0.490% a bet against 0.446%",
   near(got(s4, "growth")["log_growth"], 0.004902, 5e-6) and near(got(s4, "value")["log_growth"], 0.004456, 5e-6)
   and got(s4, "growth")["log_growth"] > got(s4, "value")["log_growth"], (s4["growth"], s4["value"]))
best_g = max((kelly_by_hand(dict(decimal=r["decimal"], win_prob=r["win_prob"]))[1], sorted(l["label"] for l in c))
             for n in (3, 4, 5) for c in itertools.combinations(pool, n)
             for r in [pb.evaluate(list(c), P4)] if r["ev_boosted"] > 0)
ok("  an independent brute force over evaluate() names the same growth ticket",
   best_g[1] == names(s4["growth"]), best_g)
ok("  the growth ticket is never one that loses: every candidate it beat had EV > 0 too",
   got(s4, "growth")["ev_boosted"] > 0 and got(s4, "growth")["kelly"] > 0)

sf = pb.suggest(ALL, dict(P3, leg_floor_american=-200))
ok("a -200 leg floor leaves TOR and CAR only: fewer than 3 legs, said in words",
   sf["eligible"] == 2 and sf["value"] is None and "fewer than 3" in (sf["why"] or ""), sf)
sx = pb.suggest(ALL, dict(P3, min_total_american=1000))
ok("terms no ticket can meet: nothing suggested, and it says so",
   sx["qualifying"] == 0 and sx["value"] is None and sx["growth"] is None
   and "no combination" in (sx["why"] or ""), sx)
sl = pb.suggest(ALL, {"boost_pct": 5, "min_legs": 3})
ok("a 5% boost cannot beat the vig: the closest ticket is named, NO ticket is recommended",
   sl["value"] is not None and got(sl, "value")["ev_boosted"] < 0 and sl["growth"] is None
   and got(sl, "value")["kelly"] == 0
   and "not worth" not in (sl["why"] or "") and "worth its stake" in (sl["why"] or ""), sl)
for label, promo in (("no boost", {"min_legs": 3}), ("a zero boost", {"boost_pct": 0, "min_legs": 3})):
    sn = pb.suggest(ALL, promo)
    ok("{}: no suggestion at all (unboosted, every ticket loses the vig)".format(label),
       sn["value"] is None and sn["growth"] is None and sn["why"] == "no boost entered", sn)
two = legs("TOR", "CAR", "CWS") + [dict(legs("CWS")[0], decimal=1.9, fair=0.5, label="CWS-other")]
sg = pb.suggest(two, P2)
ok("both sides of one game are eligible (since 2026-12-07), and never on one ticket",
   sg["eligible"] == 4 and all(not {"CWS", "CWS-other"} <= set(names(t) or [])
                               for t in (sg["value"], sg["growth"])), sg)
nofair = legs("TOR", "CAR") + [dict(legs("CWS")[0], fair=None)]
ok("a leg with no market chance is not eligible",
   pb.suggest(nofair, P2)["eligible"] == 2)
ok("an even-money leg is eligible and a +101 one is not (the owner's +100 line)",
   len(pb.eligible_legs([priced(100), priced(101), priced(-110)])) == 2)
ok("a wider leg cap admits the underdog, and the arithmetic then reaches for it",
   "APP" in (names(pb.suggest(ALL, P3, leg_max_american=500)["value"]) or []))
many = [priced(-110 - i, game="g%d" % i) for i in range(60)]
sm = pb.suggest(many, {"boost_pct": 50, "min_legs": 4})
ok("a search too large for a phone is skipped by size and reported, not run",
   sm["skipped_sizes"] == [5, 6] and sm["value"] is not None and len(got(sm, "value")["legs"]) == 4, sm["skipped_sizes"])
ok("the page's copy carries the same three constants",
   "var LEG_MAX_DEC = 2.0;" in JS and "var EXTRA_LEGS = 2;" in JS and "var MAX_COMBOS = 1500000;" in JS
   and pb.SUGGEST_LEG_MAX_AMERICAN == 100 and pb.SUGGEST_EXTRA_LEGS == 2
   and pb.SUGGEST_MAX_COMBOS == 1500000)
ok("  and neither copy keeps the judgment constant the growth ticket replaced",
   "LIKELY_KEEP" not in JS and not hasattr(pb, "SUGGEST_LIKELY_KEEP"))

# ------------------------------------- 8. every priced side (2026-12-07)
# The board's `legs`: both sides of every game with a two-sided price, chosen
# by the book alone. The 2026-09-25 fixture has a coin-flip game, WSH -110 /
# NYM -109, which is the case that matters: both sides fit +100.
MARKET = [dict(l, game="{}:{}".format(l["sport"], l["id"]), label=l["side"]) for l in BOARD["legs"]]
ok("the board lists both sides of every priced game: 24 legs from 12 games",
   len(MARKET) == 24 and len({l["game"] for l in MARKET}) == 12
   and all(sum(1 for m in MARKET if m["game"] == g) == 2 for g in {l["game"] for l in MARKET}))
ok("  each priced by the book alone: the two sides' market chances sum to 1",
   all(near(sum(m["fair"] for m in MARKET if m["game"] == g), 1.0) for g in {l["game"] for l in MARKET}))
both = [l for l in pb.eligible_legs(MARKET) if l["game"] == "mlb:822681"]
ok("eligible_legs keeps both sides of a game when both fit (WSH -110 and NYM -109)",
   sorted(l["label"] for l in both) == ["NYM", "WSH"], both)
mk = pb.suggest(MARKET, P3)
ok("50%, 3+ legs, +300 from every side: NYM TOR CAR, pays +686, cashes 15.7%, worth +23.7%",
   names(mk["value"]) == ["CAR", "NYM", "TOR"] and mk["value"]["boosted_american"] == 686
   and round(mk["value"]["win_prob"], 3) == 0.157 and round(mk["value"]["ev_boosted"], 3) == 0.237, mk["value"])
ok("  worth more than the lean pool's best on the same board (+20.9%)",
   mk["value"]["ev_boosted"] > pb.suggest(ALL, P3)["value"]["ev_boosted"] + 0.02)
ok("  the growth ticket is WSH CAR BAY: pays +456, cashes 21.8%",
   names(mk["growth"]) == ["BAY", "CAR", "WSH"] and mk["growth"]["boosted_american"] == 456
   and round(mk["growth"]["win_prob"], 3) == 0.218, mk["growth"])
ok("  OPPOSED: the growth ticket's WSH is the other side of the value ticket's NYM, and it is named",
   [(a["label"], b["label"]) for a, b in mk["opposed"]] == [("NYM", "WSH")], mk["opposed"])
ok("  and CAR, on both, is still named as shared",
   [l["label"] for l in mk["shared"]] == ["CAR"], mk["shared"])
for pid, promo in [("P2", P2), ("P3", P3), ("3+ legs", {"boost_pct": 50, "min_legs": 3}),
                   ("4+ legs", {"boost_pct": 50, "min_legs": 4})]:
    sn = pb.suggest(MARKET, promo)
    tix = [t for t in (sn["value"], sn["growth"]) if t]
    ok("{}: no ticket carries two sides of one game".format(pid),
       tix and all(len({l["game"] for l in t["legs"]}) == len(t["legs"]) for t in tix), tix)
ok("a ticket with no opposite sides reports none", pb.suggest(ALL, P3)["opposed"] == [])
ok("a -120 leg floor leaves WSH and NYM, ONE game: no two-leg ticket, the sides are not two legs",
   pb.suggest(MARKET, {"boost_pct": 50, "min_legs": 2, "leg_floor_american": -120})["value"] is None)

# ------------------------------------- 9. a boosted single (2026-12-07)
# DraftKings also boosts one straight bet. Min legs 1 searches singles too;
# Max legs 1 singles only; a blank minimum still means a parlay (2).
S1 = {"boost_pct": 50, "min_legs": 1, "max_legs": 1}
s1 = pb.suggest(MARKET, S1)
ok("50% on one straight bet: NYM -109 alone, pays +138, cashes 49.9%, worth +18.5%, Kelly 13.5%",
   s1["value"] is not None and names(s1["value"]) == ["NYM"] and s1["value"]["boosted_american"] == 138
   and round(s1["value"]["win_prob"], 3) == 0.499 and round(s1["value"]["ev_boosted"], 3) == 0.185
   and round(s1["value"]["kelly"], 3) == 0.135, s1["value"])
ok("  which is k(1+b) - b*p - 1 on the market's own price: 0.4989 x 1.9174 x 1.5 - 0.5 x 0.4989 - 1",
   s1["value"] is not None and near(s1["value"]["ev_boosted"],
                                    0.49890 * 1.917431 * 1.5 - 0.5 * 0.49890 - 1, 1e-3), s1["value"])
ok("  a single is one ticket of both kinds, so nothing is shared or opposed",
   s1["growth"] is not None and names(s1["growth"]) == ["NYM"] and s1["shared"] == [] and s1["opposed"] == [])
ok("  every ticket named under Max legs 1 has one leg",
   all(len(t["legs"]) == 1 for t in (s1["value"], s1["growth"]) if t))
s25 = pb.suggest(MARKET, {"boost_pct": 25, "min_legs": 1, "max_legs": 1})["value"]
ok("  at 25% the same single is worth +7.1%",
   s25 is not None and len(s25["legs"]) == 1 and round(s25["ev_boosted"], 3) == 0.071, s25)
s1p = pb.suggest(MARKET, {"boost_pct": 50, "min_legs": 1})
ok("Min legs 1 with no maximum: the value ticket is still the parlay (NYM TOR CAR, +23.7%), growth the single",
   names(s1p["value"]) == ["CAR", "NYM", "TOR"] and names(s1p["growth"]) == ["NYM"], (s1p["value"], s1p["growth"]))
ok("a blank minimum is still 2: no single is named",
   all(len(t["legs"]) >= 2 for t in (pb.suggest(MARKET, {"boost_pct": 50})["value"],
                                     pb.suggest(MARKET, {"boost_pct": 50})["growth"]) if t))
ok("Max legs 3 caps the search at three legs",
   all(len(t["legs"]) <= 3 for t in (pb.suggest(MARKET, {"boost_pct": 50, "min_legs": 2, "max_legs": 3})[k]
                                     for k in ("value", "growth")) if t))
bad = pb.suggest(MARKET, {"boost_pct": 50, "min_legs": 3, "max_legs": 2})
ok("a maximum under the minimum names nothing, and says why",
   bad["value"] is None and bad["why"] == "the most legs allowed is fewer than the fewest", bad["why"])
ok("check(): two legs against Max legs 1 'takes at most 1 leg'; one leg passes",
   pb.check(legs("CWS", "CAR"), {"max_legs": 1}) == ["takes at most 1 leg"]
   and pb.check(legs("CWS"), {"max_legs": 1, "min_legs": 1}) == [])
ok("the page's copy reads both terms: a Max legs field, and a minimum floored at 1, not 2",
   'field("max", "Most legs"' in FORM and "num(promo.maxlegs)" in JS and "Math.max(1, Math.floor(num(promo.legs) || 2))" in JS
   and "Math.max(2," not in JS)

# ------------------------- 10. a leg at exactly the shortest price (2026-12-26)
# The board stores a leg's decimal to six places, so the line itself was refused at 145 of
# these 300 minimums. `board_leg` is a leg as bet_board writes it.
def board_leg(american, **more):
    dec = pb.american_to_decimal(american)
    return dict({"game": "g{}".format(american), "label": "{:+d}".format(american), "american": american,
                 "decimal": round(dec, 6), "fair": 0.95 / dec}, **more)


def fits(leg, floor):
    """check() and eligible_legs(), which have to agree."""
    said = pb.check([leg], {"leg_floor_american": floor}) == [], len(pb.eligible_legs([leg], {"leg_floor_american": floor})) == 1
    return said[0] if said[0] == said[1] else said


ok("the case found: -155 is stored as 1.645161, under the 1.6451612903 it is",
   board_leg(-155)["decimal"] == 1.645161 < pb.american_to_decimal(-155) - 1e-9)
ok("A LEG AT EXACTLY THE SHORTEST PRICE ALLOWED IS ALLOWED: -155 against -155",
   fits(board_leg(-155), -155) is True, fits(board_leg(-155), -155))
ok("  -156 is refused and named, -154 is allowed",
   fits(board_leg(-156), -155) is False and fits(board_leg(-154), -155) is True
   and pb.check([board_leg(-156)], {"leg_floor_american": -155}) == ["-156 is shorter than -155"])
ok("  -100 and +100 are one price, whichever the leg or the offer says; -101 is shorter than both",
   all(fits(board_leg(a), f) is (a != -101) for a in (-101, -100, 100) for f in (-100, 100)))
down, up = (-115, -120, -145, -155, -170, -300), (-105, -110, -130, -140, -156, -175)
ok("  at prices stored too low and at prices stored too high: the line itself in, a point shorter out",
   all(board_leg(a)["decimal"] < pb.american_to_decimal(a) - 1e-9 for a in down)
   and all(board_leg(a)["decimal"] > pb.american_to_decimal(a) + 1e-9 for a in up)
   and all(fits(board_leg(f), f) is True and fits(board_leg(f - 1), f) is False for f in down + up),
   [(f, fits(board_leg(f), f), fits(board_leg(f - 1), f)) for f in down + up])
ok("  the two minimums among the reference promos are as they were: -200 and -250 in, -201 and -251 out",
   all(fits(board_leg(f), f) is True and fits(board_leg(f - 1), f) is False for f in (-200, -250)))
from tools.verify import make_fixture  # noqa: E402 -- the block run.js holds bets.js to
LIMIT = make_fixture._leg_minimum(make_fixture._picks()["eve"])
ok("  EVERY MINIMUM from -101 to -400, and even money both ways: the line in, a point longer in, a point shorter out",
   len(LIMIT["table"]) == 302 and all(r["board"] == "011" for r in LIMIT["table"]), [r for r in LIMIT["table"] if r["board"] != "011"][:3])
ok("a leg with no American price is judged by its decimal as before: exact, it is right at all 302",
   all(r["exact"] == "011" for r in LIMIT["table"]), [r for r in LIMIT["table"] if r["exact"] != "011"][:3])
ok("  and already rounded it is still refused at the same 145, because nobody widened the tolerance",
   sum(r["rounded"] == "001" for r in LIMIT["table"]) == 145 and all(r["rounded"] in ("001", "011") for r in LIMIT["table"])
   and fits({"game": "g", "decimal": 1.5 - 2e-9, "fair": 0.6}, -200) is False and fits({"game": "g", "decimal": 1.5 - 1e-10, "fair": 0.6}, -200) is True)
EVE = json.load(open(os.path.join(HERE, "christmas_eve_fixture.json")))
eve_legs = [dict(l, game="{}:{}".format(l["sport"], l["id"]), label="{} {:+d}".format(l["side"], l["american"]))
            for l in EVE["legs"] if l["side"] in ("TULN", "WYO", "UNLV", "SDSU")]
eve_named = [names(pb.suggest(eve_legs, dict(P2, max_legs=2, min_total_american=100, leg_floor_american=f))["value"])
             for f in (-156, -155, -154)]
ok("THE OFFER IT TURNED ROUND (2026-12-24): 50% on two legs at +100 with a -155 minimum names TULN -102 and UNLV -155",
   eve_named == [["TULN -102", "UNLV -155"], ["TULN -102", "UNLV -155"], None], eve_named)
ok("  and the record says BET at -156 and at -155, +14.1%, and NO BET at -154",
   [(o["floor"], o["status"], o["code"], o["legs"], o["value"] and round(o["value"], 3)) for o in LIMIT["offers"]]
   == [(-156, "BET", "bet", ["TULN -102", "UNLV -155"], 0.141), (-155, "BET", "bet", ["TULN -102", "UNLV -155"], 0.141), (-154, "NO BET", "no_ticket_worth_it", [], None)],
   LIMIT["offers"])

# ---------------------- 11. a ticket at exactly the minimum total (2026-12-26)
# The six-place decimals again, multiplied. The truth here is whole-number arithmetic.
from fractions import Fraction  # noqa: E402


def pays(*american):
    """What the legs make, exactly, in points of American odds: 100 for +100."""
    out = Fraction(1)
    for a in american:
        out *= 1 + (Fraction(a, 100) if a > 0 else Fraction(100, -a))
    return (out - 1) * 100


def reaches(total, *american, **leg):
    """check() and suggest(), which have to agree, on legs as bet_board writes them."""
    board = [dict(board_leg(a, **leg), game=str(i), label=str(i)) for i, a in enumerate(american)]
    promo = dict(P2, min_legs=len(board), max_legs=len(board), min_total_american=total)
    # A leg past +100 is never suggested, so only check() can answer for one.
    said = pb.check(board, promo) == [], pb.suggest(board, promo, leg_max_american=1000)["qualifying"] == 1
    return said[0] if said[0] == said[1] else said


ok("the case found: -300 and -200 make exactly +100, and their six-place prices 1.9999995",
   pays(-300, -200) == 100 and board_leg(-300)["decimal"] * board_leg(-200)["decimal"] < 2 - 1e-9)
ok("A TICKET AT EXACTLY THE MINIMUM TOTAL IS ALLOWED: -300 and -200 at +100",
   reaches(100, -300, -200) is True, reaches(100, -300, -200))
ok("  a point shorter on either leg is refused and says why, a point longer is allowed",
   reaches(100, -301, -200) is False and reaches(100, -300, -201) is False
   and reaches(100, -299, -200) is True and reaches(100, -300, -199) is True and reaches(101, -300, -200) is False
   and pb.check([board_leg(-300), board_leg(-201)], {"min_total_american": 100}) == ["pays under +100"])
ok("  and so are the other pairs it refused: -260/-225 at +100, -275/-120 at +150, -120/-110 at +250",
   all(pays(a, b) == t and reaches(t, a, b) is True and reaches(t, a - 1, b) is False
       for t, a, b in ((100, -260, -225), (150, -275, -120), (250, -120, -110))))
NEAR = make_fixture._total_minimum()
wrong = [r for r in NEAR if r[2] != r[3]]
ok("EVERY TICKET ROUNDING COULD DECIDE, one to three legs from -101 to -400 at seven totals: each as whole numbers say",
   not wrong, wrong[:4])
ok("  the list is the one meant: 444 exactly on a line, 408 just over, 415 just under, and nobody trimmed it",
   [sum(r[4] == side for r in NEAR) for side in (0, 1, -1)] == [444, 408, 415], [sum(r[4] == side for r in NEAR) for side in (0, 1, -1)])
ok("  IT IS NO LOOSER: -258/-282/-303 is a hundred-thousandth of a point short of +150, was let in, and is refused",
   Fraction(-1, 10 ** 5) < pays(-258, -282, -303) - 150 < 0 and reaches(150, -258, -282, -303) is False)
ok("  AND A PART OF A POINT SHORT IS SHORT: -167/-399 is +99.95",
   99.9 < pays(-167, -399) < 100 and reaches(100, -167, -399) is False)
# DraftKings' own published totals (dknetwork.draftkings.com, "most bet player props", the day
# given): the legs, and the total it printed. The five nearest a whole number from below, one
# a tenth of a point short of +600, and the one that lands on a whole number.
PRINTED = [("2026-02-24", (-172, -125, 102), 474), ("2026-07-04", (220, 428, 227), 5424), ("2026-12-19", (-112, -108, 546), 2254),
           ("2026-03-15", (448, 950, -194), 8619), ("2026-03-18", (174, 202, -167), 1222), ("2026-06-17", (-129, 101, -104), 599),
           ("2026-01-25", (400, 425), 2525)]
ok("THE SLIP SAYS THE SAME: DraftKings prints a total rounded down, so each of 7 it published reaches the number printed and not the next",
   all(math.floor(pays(*l)) == shown and reaches(shown, *l) is True and reaches(shown + 1, *l) is False for _, l, shown in PRINTED)
   and sum(round(pays(*l)) != shown for _, l, shown in PRINTED) == 6, [(l, float(pays(*l)), shown) for _, l, shown in PRINTED])
ok("tickets of real boards, refused until now: +100/-750/-900/-170 is +300 exactly, -625/-142/-575/-750/-192 a hair over",
   pays(100, -750, -900, -170) == 300 and reaches(300, 100, -750, -900, -170) is True
   and 0 < pays(-625, -142, -575, -750, -192) - 300 < 0.001 and reaches(300, -625, -142, -575, -750, -192) is True)
ok("  underdogs too: +150 and -500 are +200, and +149 is not enough",
   pays(150, -500) == 200 and reaches(200, 150, -500) is True and reaches(200, 149, -500) is False)
bare = [{k: v for k, v in board_leg(a).items() if k != "american"} for a in (-300, -200)]
ok("legs with no American price are judged by the decimal they carry, as before: exact it is allowed, rounded it is not",
   pb.check([dict(l, decimal=pb.american_to_decimal(a)) for l, a in zip(bare, (-300, -200))], {"min_total_american": 100}) == []
   and pb.check(bare, {"min_total_american": 100}) == ["pays under +100"])
line = pb.suggest([board_leg(-300), board_leg(-200)], dict(P2, max_legs=2, min_total_american=100))["value"]
free = pb.suggest([board_leg(-300), board_leg(-200)], dict(P2, max_legs=2))["value"]
ok("ONLY WHO QUALIFIES CHANGED: what the ticket pays and is worth is still worked out from the board's own prices",
   line == free and line["decimal"] == board_leg(-300)["decimal"] * board_leg(-200)["decimal"]
   and pb.evaluate([board_leg(-300), board_leg(-200)], dict(P2, min_total_american=100))["decimal"] == line["decimal"], (line, free))

# ------------------------------------------------- is there any ticket at all? (possible)
BOARDS = make_fixture._possible()


def every_ticket(legs, promo):
    """Whether any is worth its stake, by trying each one: no pruning, none of pb's search."""
    dec = lambda a: 1 + (a / 100 if a > 0 else 100 / -a)
    games = {}
    for game, price, chance in legs:
        if price <= 100 and (promo["leg_floor_american"] is None or dec(price) >= dec(promo["leg_floor_american"])):
            games.setdefault(game, []).append((dec(price), chance))
    for picked in itertools.product(*[[None] + g for g in games.values()]):
        t = [x for x in picked if x]
        if promo["min_legs"] <= len(t) <= (promo["max_legs"] or 99):
            pays, chance = math.prod(x[0] for x in t), math.prod(x[1] for x in t)
            if pays >= (dec(promo["min_total_american"]) if promo["min_total_american"] else 0) - 1e-9 \
                    and chance * (1 + (pays - 1) * (1 + promo["boost_pct"] / 100)) > 1 + 1e-9:
                return True
    return False


wrong = [r for r in BOARDS if r[2][0] is not every_ticket(r[0], r[1])]
ok("POSSIBLE SAYS WHAT TRYING EVERY TICKET SAYS, on 300 made-up boards, both answers among them",
   not wrong and {r[2][0] for r in BOARDS} == {True, False}, wrong[:1])
as_legs = lambda b: [{"game": g, "american": a, "decimal": pb.american_to_decimal(a), "fair": f} for g, a, f in b]
passed_over = sum(1 for r in BOARDS if r[2][0] and not (pb.suggest(as_legs(r[0]), r[1])["value"] or {"ev_boosted": 0})["ev_boosted"] > 0)
ok("  the list has boards suggest finds nothing on and there is something: the false NO BET", passed_over > 0, passed_over)
five = [{"game": str(i), "american": -150, "decimal": pb.american_to_decimal(-150), "fair": .565} for i in range(5)]
P5 = {"boost_pct": 50, "min_legs": 2, "min_total_american": 800}
ok("  five at -150 to +800: true, at five legs; and false once four is the most", pb.possible(five, P5) == (True, 5) and pb.possible(five, dict(P5, max_legs=4)) == (False, None))
ok("OUT OF STEPS IS NOT KNOWN, never false", pb.possible(five, P5, steps=3) == (None, None))
ok("  nor is a leg with no chance", pb.possible(five + [dict(five[0], game="9", fair=None)], P5) == (None, None))
ok("  and a board with no legs has no ticket", pb.possible([], P5) == (False, None))

print("parlay boost: {} checks pass".format(checks["pass"]) if not checks["fail"]
      else "parlay boost: {} PASS, {} FAIL".format(checks["pass"], checks["fail"]))
for fl in failures:
    print("  FAIL " + fl)
sys.exit(1 if checks["fail"] else 0)
