"""Boosted-parlay arithmetic: what a sportsbook profit boost is worth on a
given set of legs, priced from the market's own numbers.

WHY THIS EXISTS. The owner bets parlays only when a DraftKings profit boost
makes them worth taking, and the question "does this boost cover the vig on
these legs" is arithmetic with a definite answer. Until 2026-11-10 the Bets
tray answered a different one: it multiplied the legs' prices and, when every
leg's price band had a proven record, the model's hit rates. Nothing said
whether the boosted ticket was worth more than its stake.

THE WIN CHANCE COMES FROM THE MARKET, NOT THE MODEL -- on purpose, and on
evidence. Measured 2026-11-10 over 1,245 NFL picks (2015-2025, closing
prices), the shipped model's win rate minus the no-vig closing probability is
+0.01pp [-2.5, +2.4]: it carries no information the price does not. So a leg's
"fair" chance here is the book's two-sided moneyline with the vig removed, and
the Signal Score is not consulted. This keeps invariant 1 intact from the
other side too: no price reaches a score, and no score reaches a price.

THE NO-VIG METHOD is proportional: p = (1/d_side) / (1/d_home + 1/d_away). It
has no fitted constant, but it is a claim about how the book spreads its
margin, so it was measured (tools/devig_calibration.py, 5,788 NFL sides
2015-2025, realised win rate minus this probability, 4,000-resample CI):

    -500 or shorter   n=251    +2.30pp  [-1.94, +6.14]
    -499..-301        n=526    +0.08pp  [-3.54, +3.55]
    -300..-200        n=666    +0.89pp  [-2.64, +4.27]
    -199..-150        n=712    -1.68pp  [-5.32, +1.96]
    -149..-101        n=828    +0.65pp  [-2.76, +3.91]
    +100..+199        n=1569   +0.56pp  [-1.88, +2.97]
    +200 or longer    n=1234   -1.08pp  [-3.35, +1.24]

  No band is measurably off, and no band is tight: each interval is about
  +/-3.5pp. READ THE EV WITH THAT IN MIND. At a -200 leg (fair ~0.64) 3.5pp is
  about 5% of the leg's chance, and a parlay multiplies it per leg, so a
  four-leg EV printed as +20% is not distinguishable from roughly 0% to +40%
  on this evidence. The measurement is NFL closing lines only; CFB and NBA
  are assumed to behave alike and have not been measured (no price history).

A PROFIT BOOST multiplies the WINNINGS, not the payout: a 50% boost on a +400
ticket pays +600. With P the chance every leg wins and D the parlay's decimal
price, the value of one unit staked is

    EV = P * (1 + (D - 1) * (1 + b)) - 1

  and the boost at which that is exactly zero is b* = (1 - P*D) / (P*D - P).
  P*D is the ticket's return before the boost: a product of legs each paying
  slightly under fair, which is why VIG COMPOUNDS -- four legs each returning
  0.96 return 0.85 together -- and why more legs need a bigger boost.

LEGS ARE TREATED AS INDEPENDENT, which is why two legs from one game are
refused outright rather than priced. Same-game legs are strongly correlated
(P is not the product), and the board offers one lean per game anyway. Legs
from different games are close to independent but not exactly; nothing here
corrects for that, and the only honest check is predicted against realised
hit rate once boosted tickets have been logged -- which nothing does yet
(open item in CLAUDE.md).

THE PROMO IS AN INPUT, NEVER A CONSTANT. DraftKings' terms change by day and
by state -- the owner's description, 2026-11-10: "3+ legs, +300 minimum",
sometimes +400, sometimes a per-leg floor of -200 or -250, sometimes only
+100 on the whole ticket. So every term is optional and supplied by the
caller (the Bets tray's inputs); no default promo exists anywhere.

DISPLAY ONLY. Nothing here reaches a Signal Score, the ledger or grading.
web/insights/bets.js repeats the EV formula for the legs the reader taps;
tools/verify/run.js pins the page's numbers to this module's.
"""

import math


def american_to_decimal(american):
    """American odds -> decimal, or None for zero/garbage."""
    try:
        n = float(american)
    except (TypeError, ValueError):
        return None
    if n == 0:
        return None
    return 1.0 + (n / 100.0 if n > 0 else 100.0 / abs(n))


def decimal_to_american(decimal):
    """Decimal -> American, rounded to a whole number as a book prints it."""
    if decimal is None or decimal <= 1.0:
        return None
    return int(round((decimal - 1.0) * 100.0)) if decimal >= 2.0 \
        else int(round(-100.0 / (decimal - 1.0)))


def no_vig(home_american, away_american):
    """(home, away) win probabilities with the vig removed proportionally, or
    None unless BOTH sides carry a usable price -- one side alone cannot say
    how much of its price is margin."""
    home, away = american_to_decimal(home_american), american_to_decimal(away_american)
    if home is None or away is None:
        return None
    inv_home, inv_away = 1.0 / home, 1.0 / away
    total = inv_home + inv_away
    return inv_home / total, inv_away / total


def fair_prob(odds, side_is_home):
    """The no-vig chance of one side from a stored odds block ({"home_ml",
    "away_ml", ...}, espn_odds.parse_event's shape), or None."""
    pair = no_vig((odds or {}).get("home_ml"), (odds or {}).get("away_ml"))
    if pair is None:
        return None
    return pair[0] if side_is_home else pair[1]


def shorter_than(leg, floor_american):
    """Whether a leg is shorter than the shortest price a promo allows
    (`leg_floor_american`). A leg AT that price is not.

    THE LEG'S OWN AMERICAN PRICE DECIDES IT (2026-12-26). `decimal` was compared
    instead, and bet_board stores that to six places: -155 is on the board as
    1.645161 and the line is 1.6451612903, so a -155 leg was "shorter than
    -155". So was the leg at 145 of the 300 lines from -101 to -400 (-115, -120,
    -145, -155, -170 and -300 among them; not -150, -200 or -250), and on the
    board of 2026-12-24 a -155 line turned a BET into No bet. Both prices go
    through american_to_decimal, so -100 and +100 are one price, and two equal
    prices are the same number and need no allowance for rounding.

    A leg that carries no American price is judged by its decimal exactly as
    before (tools/wager_log.py and tools/boost_replay.py build such legs).
    bets.js repeats this as `shorterThan`."""
    floor = american_to_decimal(floor_american)
    if floor is None:
        return False
    own = american_to_decimal(leg.get("american"))
    return leg["decimal"] < floor - 1e-9 if own is None else own < floor


def own_price(leg):
    """A leg's decimal price from its own American one, or the decimal it was given
    when it carries none. WHAT A MINIMUM TOTAL IS HELD TO (2026-12-26), and nothing
    else: what a ticket pays and is worth still comes from `decimal`.

    The board's decimals are rounded to six places, and multiplied together they
    miss a line they are exactly on. -300 and -200 pay +100 (4/3 x 3/2 = 2) and
    came to 1.9999995, "pays under +100". It went wrong the other way too:
    -258/-282/-303 is a hundred-thousandth of a point short of +150 and was let
    in. All 4,545,100 three-leg tickets from -101 to -400, at each of +100,
    +150, +200, +250, +300, +400 and +500, against exact fractions:

      rounded prices, 1e-9 allowed (until then)    67 refused wrongly   2 let in
      rounded prices, 1e-6 allowed                 30                   5
      rounded prices, 1e-5 allowed                  0                  78
      own prices, 1e-9 allowed                      0                   0
      own prices, nothing allowed                  24                   0

    SO THE TOLERANCE IS NOT WIDER. It is there for the last bit of a float (4/3
    has none exactly), and no two-, three- or four-leg ticket of those prices
    is under a line by less than it.

    AND DRAFTKINGS GIVES NO SLACK EITHER (measured 2026-12-26). Its terms ask for
    "+300 or longer" and its rules pay on American odds; neither says how a total
    is rounded. Its own articles show it: of 77 parlays printed within 1.5 points
    of what their legs make, 74 are that total rounded DOWN, and so are 33 of the
    34 where the nearest whole number is the one above (-129/+101/-104 is
    +599.904 and printed +599, -172/-125/+102 is +474.995 and printed +474).
    Rounded down, a slip shows a whole-number minimum exactly when the total
    reaches it, so this answer is the same whether DraftKings checks the number
    it shows or the one behind it. A wider tolerance would pass tickets whose
    slip says less than the offer asks. Not measured: totals under even money,
    and same-game parlays, which are priced another way and never built here.
    bets.js repeats this as `ownPrice`."""
    own = american_to_decimal(leg.get("american"))
    return leg["decimal"] if own is None else own


def check(legs, promo):
    """Why these legs do NOT qualify for `promo`, as a list of short reasons;
    [] when they do. Every promo term is optional (None = not part of today's
    offer):

      min_legs            fewest legs allowed
      max_legs            most legs allowed (2026-12-07; 1 for a boost on
                          a single straight bet)
      min_total_american  the whole ticket must pay at least this (+300)
      leg_floor_american  no leg may be SHORTER than this (-200 admits -150
                          and +120, refuses -250)
    """
    promo = promo or {}
    reasons = []
    min_legs = promo.get("min_legs")
    if min_legs is not None and len(legs) < min_legs:
        reasons.append("needs {}+ legs".format(int(min_legs)))
    max_legs = promo.get("max_legs")
    if max_legs is not None and len(legs) > max_legs:
        reasons.append("takes at most {} leg{}".format(int(max_legs), "" if int(max_legs) == 1 else "s"))
    floor = promo.get("leg_floor_american")
    for leg in legs:
        if shorter_than(leg, floor):
            reasons.append("{} is shorter than {:+d}".format(
                leg.get("label") or "a leg", int(floor)))
    min_total = promo.get("min_total_american")
    min_total_dec = american_to_decimal(min_total)
    if min_total_dec is not None and legs:
        total = 1.0
        for leg in legs:
            total *= own_price(leg)
        if total < min_total_dec - 1e-9:
            reasons.append("pays under {:+d}".format(int(min_total)))
    return reasons


def evaluate(legs, promo=None):
    """Price a parlay of `legs` under `promo`.

    Each leg is {"game": <id>, "decimal": <price>, "fair": <no-vig chance or
    None>, "label": <optional name>}. Returns

      legs, decimal, american   the unboosted ticket
      qualifies, reasons        against the promo's terms (see check)
      priceable                 False when a chance cannot honestly be stated:
                                a leg with no two-sided price, or two legs
                                from one game. Everything below is then None.
      win_prob                  P, the product of the legs' fair chances
      ev_unboosted              P*D - 1: what the vig alone costs
      break_even_boost          b*, the boost at which the ticket is worth
                                its stake (None if no boost could do it)
      boost, boosted_american   only when promo carries boost_pct
      ev_boosted                the value of one unit staked, boost applied
    """
    promo = promo or {}
    out = {"legs": len(legs), "decimal": None, "american": None,
           "qualifies": None, "reasons": [], "priceable": False, "why": None,
           "win_prob": None, "ev_unboosted": None, "break_even_boost": None,
           "boost": None, "boosted_american": None, "ev_boosted": None}
    if not legs:
        out["why"] = "no legs"
        return out
    decimal = 1.0
    for leg in legs:
        decimal *= leg["decimal"]
    out["decimal"] = decimal
    out["american"] = decimal_to_american(decimal)
    out["reasons"] = check(legs, promo)
    out["qualifies"] = not out["reasons"]

    games = [leg.get("game") for leg in legs]
    if len(set(games)) != len(games):
        out["why"] = "two legs from one game are correlated"
        return out
    if any(leg.get("fair") is None for leg in legs):
        out["why"] = "a leg has no two-sided price"
        return out

    win = 1.0
    for leg in legs:
        win *= leg["fair"]
    gross = win * decimal                   # P*D: the unboosted return per unit
    out["priceable"] = True
    out["win_prob"] = win
    out["ev_unboosted"] = gross - 1.0
    # b* = (1 - P*D) / (P*D - P). The denominator is P*(D-1) > 0 for any real
    # ticket, so b* is negative when the legs are already worth more than the
    # stake and positive when the boost has vig to cover.
    out["break_even_boost"] = (1.0 - gross) / (gross - win) if gross > win else None

    boost_pct = promo.get("boost_pct")
    if boost_pct is not None:
        boost = float(boost_pct) / 100.0
        boosted = 1.0 + (decimal - 1.0) * (1.0 + boost)
        out["boost"] = boost
        out["boosted_american"] = decimal_to_american(boosted)
        out["ev_boosted"] = win * boosted - 1.0
    return out


# ---------------------------------------------------------------------------
# WHICH TICKET (2026-11-12). evaluate() prices legs the reader picked. The
# owner's ask was the other way round: "identify bets each day ... highlight
# parlay pieces", and of a builder he had to drive himself, "doesn't seem too
# useful if I have to do it myself". suggest() takes today's promo and the
# board's legs and names the tickets.
#
# WHAT THE ARITHMETIC SAYS, because it is not what the board's old headings
# implied. With k = P*D (what the vig leaves of a dollar, about 0.96 a leg),
#
#     boosted value = P*(1 + (D-1)*(1+b)) - 1 = k*(1+b) - b*P - 1
#
# so for a given number of legs the value RISES as the win chance P falls: the
# boost multiplies winnings, and a longer ticket has more winnings to
# multiply. Every extra leg costs another slice of vig. The best ticket is
# therefore the FEWEST legs the promo allows at the LONGEST prices it allows --
# not a stack of heavy favourites. Measured on the real board of 2026-11-12
# (29 priced leans, a 50% boost, 3+ legs, +300 minimum):
#
#     best three legs at -105 / -125 / -135     +24.6%, hits 14.4%
#     best ticket made only of -250 or shorter  +12.6%, hits 18.6% (five legs)
#
# and a +300 minimum on three legs needs them to average -170, so three
# "parlay pieces" at -300 do not even qualify.
#
# TWO TICKETS, because "best" depends on what limits the stake:
#   value   the highest boosted value per dollar. The right ticket when the
#           promo caps the stake below what you would otherwise bet, which
#           boosts nearly always do: at a fixed stake, most value per dollar
#           is most dollars.
#   growth  the highest expected growth of a bankroll staked at Kelly,
#               f* = EV / b            (b = the boosted net odds)
#               g  = P*ln(1 + f*b) + (1-P)*ln(1 - f*)
#           This is the standard answer to "which bet is best" once variance
#           counts (Kelly 1956), and the published work on parlays lands in
#           the same place: Whelan, "The Parlay Puzzle" -- even with an edge,
#           an expected-utility bettor should not play long parlays -- and
#           Establish The Run's parlay maths, that bankroll growth matters
#           more than value quoted as a percentage. Growth favours the ticket
#           that cashes more often: on the 2026-11-12 board the value ticket
#           (+24.6%, cashes 14.4%) grows a Kelly bankroll 0.39% a bet and the
#           growth ticket (+21.2%, cashes 22.0%) grows it 0.49%.
#
# The second ticket was first "the likeliest that keeps half the best value"
# (2026-11-12, a judgment constant of mine). Growth replaces it the same day:
# it needs no constant and it is what the literature uses.
#
# Each ticket also carries `kelly`, f* as a share of bankroll. It is an UPPER
# bound, not advice: each leg's chance is only known to a few points, and the
# usual practice is to stake a fraction of Kelly for exactly that reason.
#
# LEGS ARE FAVOURITES ONLY by default (`leg_max_american`, +100): the owner's
# rule for boosted parlays is no leg past +100 -- "a long-odds underdog leg
# makes it a bad bet" (he would rather bet that dog alone). The arithmetic
# above would otherwise always reach for the longest dog on the board.
#
# The chance is the MARKET's, and so is the choice of legs (2026-12-07). Which
# side the model leans on never entered the value; until 2026-12-07 it decided
# which sides could be legs at all (the owner's call of 2026-11-10, "keep it
# to the lean"). The owner's "Negative ROI is trash" of 2026-12-07 reopened it,
# and the evidence is in bet_board's docstring: in the -250..+100 range the
# leans won 7.5 points less often than priced (107 [-15.7, +1.0]), and the lean
# pool left 71 of 120 replayed promo-days with no ticket worth its stake where
# every priced side left 13. So the board now offers BOTH sides of every
# priced game, and this search may use either side of a game but never both
# on one ticket (exactly one of them wins).
# ---------------------------------------------------------------------------
SUGGEST_LEG_MAX_AMERICAN = 100
# Sizes tried: the promo's minimum (2 when it names none) and up to two more,
# never past its maximum. Two more is where a floor of -250 can still reach
# +300; beyond that each leg only adds vig.
#
# A SINGLE IS A TICKET (2026-12-07). DraftKings also gives profit boosts on
# one straight bet, and the owner asked for moneyline picks with a positive
# return. A boosted single is the cleanest one on the board: the same formula
# with one leg, k(1+b) - b*p - 1, so a 50% boost on a near-even side of a
# game with a 4.5% overround (k = 0.957) is worth about +18% per $1, from the
# market's own price and no model. On the fixture, NYM -109 against WSH -110
# pays +138, cashes 49.9% and is worth +18.5%; at a 25% boost, +7.1%. Every
# plain moneyline rule tested on 21 NFL seasons and the store's 1,029 price
# paths lost to the vig (CLAUDE.md, "Searched for a positive-ROI moneyline
# rule"), so this and the price edges are the moneyline bets with a positive
# expected value the page can name. A promo with min_legs 1 searches singles
# too; max_legs 1 searches singles only. A blank minimum still means 2: the
# parlay boost it was built for.
SUGGEST_EXTRA_LEGS = 2
# Combinations tried per size before a size is skipped. 40 legs choose 5 is
# 658,008; the page repeats this search on a phone.
SUGGEST_MAX_COMBOS = 1500000


def _combos(n, r):
    if r < 0 or r > n:
        return 0
    out = 1
    for i in range(r):
        out = out * (n - i) // (i + 1)
    return out


def eligible_legs(legs, promo=None, leg_max_american=SUGGEST_LEG_MAX_AMERICAN):
    """The legs a suggested ticket may use: a two-sided price (so a chance can
    be stated), no longer than `leg_max_american` and no shorter than the
    promo's leg floor. Both sides of one game can be eligible (since
    2026-12-07); suggest() never puts two legs of one game on a ticket."""
    promo = promo or {}
    cap = american_to_decimal(leg_max_american)
    out = []
    for leg in legs or []:
        if leg.get("fair") is None or leg.get("decimal") is None:
            continue
        if cap is not None and leg["decimal"] > cap + 1e-9:
            continue
        if shorter_than(leg, promo.get("leg_floor_american")):
            continue
        out.append(leg)
    return out


def suggest(legs, promo, leg_max_american=SUGGEST_LEG_MAX_AMERICAN):
    """The tickets worth showing for `promo` from `legs` (evaluate()'s leg
    shape, plus a "label").

    Returns {"eligible", "qualifying", "skipped_sizes", "value", "growth",
    "shared", "opposed", "why"}. `value` and `growth` are {"legs": [...], "win_prob", "decimal",
    "boosted_american", "ev_boosted", "kelly", "log_growth"} or None. `growth`
    is None when no qualifying ticket is worth more than its stake (a losing
    bet has no Kelly stake), and may be the same ticket as `value`. `why` says
    so in words when there is nothing to suggest.

    `opposed` is [(value leg, growth leg)] for each game the two tickets take
    OPPOSITE sides of ([] otherwise): with one, they can never both cash.

    `shared` is the legs the two tickets have in common when they are
    different tickets ([] otherwise): one losing leg there sinks both. It is
    REPORTED, not avoided. Avoiding it was measured on 2026-12-03 and costs too
    much: in the boost log's 95 promo-days with both tickets, 88 shared at
    least one leg, 7 were the same ticket and none was disjoint, with each leg
    on about 2.5 tickets (371 uses of 146 legs). On boards rebuilt from the
    store's history, forcing the second ticket off the first's legs left no
    ticket worth its stake on 18 of 21, and on the other 3 cut its value from
    +19.1% to +11.5% per $1. Overlap only changes how much the result swings,
    not what it is worth on average, so the page names the shared legs and the
    reader decides whether to take one ticket or both.

    No boost, no suggestion: unboosted, every parlay on the board is worth
    less than its stake by the vig, and ranking losers would read as advice."""
    promo = promo or {}
    out = {"eligible": 0, "qualifying": 0, "skipped_sizes": [],
           "value": None, "growth": None, "shared": [], "opposed": [], "why": None}
    boost_pct = promo.get("boost_pct")
    if boost_pct is None or float(boost_pct) <= 0:
        out["why"] = "no boost entered"
        return out
    boost = float(boost_pct) / 100.0
    pool = eligible_legs(legs, promo, leg_max_american)
    # A stable order, so the search and the page's copy of it visit
    # combinations identically: longest price first, then label.
    pool.sort(key=lambda l: (-l["decimal"], str(l.get("label"))))
    out["eligible"] = len(pool)
    min_legs = max(1, int(promo.get("min_legs") or 2))
    max_legs = promo.get("max_legs")
    max_legs = None if max_legs is None else int(max_legs)
    min_total = american_to_decimal(promo.get("min_total_american"))
    if max_legs is not None and max_legs < min_legs:
        out["why"] = "the most legs allowed is fewer than the fewest"
        return out
    if len(pool) < min_legs:
        out["why"] = "fewer than {} legs fit these terms".format(min_legs)
        return out

    best_value = best_growth = None

    def kelly(p, dec):
        """(f*, g) for a ticket winning with chance p at boosted decimal odds
        1 + (dec-1)*(1+boost); (0, 0) when it is not worth its stake."""
        net = (dec - 1.0) * (1.0 + boost)
        ev = p * (1.0 + net) - 1.0
        if net <= 0 or ev <= 1e-12:
            return 0.0, 0.0
        f = min(ev / net, 1.0 - 1e-9)
        return f, p * math.log(1.0 + f * net) + (1.0 - p) * math.log(1.0 - f)

    def better_value(a, b):
        return b is None or (a["ev"], a["p"]) > (b["ev"] + 1e-12, b["p"]) or (
            abs(a["ev"] - b["ev"]) <= 1e-12 and a["p"] > b["p"] + 1e-12)

    def better_growth(a, b):
        return b is None or a["g"] > b["g"] + 1e-15 or (
            abs(a["g"] - b["g"]) <= 1e-15 and a["p"] > b["p"] + 1e-12)

    games = set()
    # What a ticket pays, and what it is held to the minimum total by: `at`, from
    # the legs' own prices (own_price). They differ in the seventh place.
    own = [own_price(leg) for leg in pool]

    def walk(start, need, dec, at, p, chosen):
        nonlocal best_value, best_growth
        if need == 0:
            if min_total is not None and at < min_total - 1e-9:
                return
            out["qualifying"] += 1
            f, g = kelly(p, dec)
            cand = {"ev": p * (1.0 + (dec - 1.0) * (1.0 + boost)) - 1.0, "p": p,
                    "dec": dec, "legs": list(chosen), "f": f, "g": g}
            if better_value(cand, best_value):
                best_value = cand
            if g > 0 and better_growth(cand, best_growth):
                best_growth = cand
            return
        for i in range(start, len(pool) - need + 1):
            leg = pool[i]
            # Two sides of one game are not two legs: exactly one wins, so the
            # ticket could never cash. Combinations are still counted against
            # SUGGEST_MAX_COMBOS by plain n-choose-r, an upper bound.
            if leg.get("game") in games:
                continue
            chosen.append(leg)
            games.add(leg.get("game"))
            walk(i + 1, need - 1, dec * leg["decimal"], at * own[i], p * leg["fair"], chosen)
            games.discard(leg.get("game"))
            chosen.pop()

    sizes = []
    for size in range(min_legs, min_legs + SUGGEST_EXTRA_LEGS + 1):
        if size > len(pool) or (max_legs is not None and size > max_legs):
            break
        if _combos(len(pool), size) > SUGGEST_MAX_COMBOS:
            out["skipped_sizes"].append(size)
            continue
        sizes.append(size)
    for size in sizes:
        walk(0, size, 1.0, 1.0, 1.0, [])

    def ticket(c):
        boosted = 1.0 + (c["dec"] - 1.0) * (1.0 + boost)
        return {"legs": c["legs"], "win_prob": c["p"], "decimal": c["dec"],
                "boosted_american": decimal_to_american(boosted), "ev_boosted": c["ev"],
                "kelly": c["f"], "log_growth": c["g"]}

    if best_value is None:
        out["why"] = "no combination of these legs meets the terms"
        return out
    out["value"] = ticket(best_value)
    out["growth"] = ticket(best_growth) if best_growth is not None else None
    if best_growth is not None and best_growth["legs"] != best_value["legs"]:
        out["shared"] = [leg for leg in best_value["legs"] if leg in best_growth["legs"]]
        # OPPOSED (2026-12-07): the growth ticket's legs on the OTHER side of a
        # game the value ticket has a leg in. Possible only since both sides
        # of a game can be legs, and found on the first board searched that
        # way: WSH -110 / NYM -109 on 2026-09-25, the value ticket on NYM and
        # the growth ticket on WSH. Exactly one of a game's sides wins, so the
        # two tickets can never both cash. Named, like `shared`, not avoided:
        # each ticket is still the best of its kind, and the reader picks one.
        value_side = {leg.get("game"): leg for leg in best_value["legs"]}
        out["opposed"] = [(value_side[leg.get("game")], leg) for leg in best_growth["legs"]
                          if leg.get("game") in value_side and leg is not value_side[leg.get("game")]
                          and leg not in best_value["legs"]]
    if best_growth is None:
        out["why"] = "no qualifying ticket is worth its stake at this boost"
    return out


# ---------------------------------------------------------------------------
# IS THERE ANY TICKET WORTH ITS STAKE? (2026-12-30). suggest() names a ticket and
# looks at three sizes, and at none with over SUGGEST_MAX_COMBOS. An empty answer
# from it was read as "no ticket is worth it": five games at -150 with +800 to reach
# said NO BET for "2 to 5 legs" and BET for "3 to 5", on the same five-leg ticket, and
# a 47th game took a BET away. So NO BET rests on this instead, which looks at every
# size the offer allows. It names no ticket and makes no BET.
#
# WHY A "NO" IS PROOF. A ticket of chance P and decimal odds D is worth
#
#     (1+b)*P*D - b*P        per $1, and is worth its stake when that is over 1.
#
# Every ticket is walked, a game at a time, and a branch is dropped only when nothing
# below it can matter. P*D is a product of the legs' own p*d, so a branch with m legs
# to come reaches at most (its P*D) times the m largest p*d left, and its P is at least
# (its P) times the m smallest chances left. Both at once overstate every ticket below
# it. If that is 1 or less, or the m longest prices left cannot make the minimum total,
# the branch holds nothing. The cap on winnings an offer may have is not asked: it only
# ever takes value away, so a "no" without it is a no with it.
#
# The work is bounded by POSSIBLE_STEPS, not by the size of the board. Past it the
# answer is None: nobody knows. Of 10,800 made-up boards of up to 80 games one got there; boards built
# to be hard can.
# bets.js repeats this as `possible`, step for step.
# ---------------------------------------------------------------------------
POSSIBLE_STEPS = 200000


def possible(legs, promo, steps=None):
    """(answer, size): whether ANY ticket the terms allow is worth its stake, at the legs'
    `fair` chances. False is proof that none is, True comes with the size of one that
    is, and None is "not known": the search ran out of steps, or a leg has no chance."""
    promo, steps = promo or {}, steps or POSSIBLE_STEPS
    boost = float(promo.get("boost_pct") or 0) / 100.0
    if any(leg.get("fair") is None for leg in legs):
        return None, None
    total = american_to_decimal(promo.get("min_total_american")) or 0.0
    games = {}
    for leg in eligible_legs(legs, promo):
        p = max(0.0, leg["fair"])       # an allowance can take a long shot below nothing
        games.setdefault(leg["game"], []).append((p * leg["decimal"], own_price(leg), p))
    # The most a leg can add first, so the largest left are always the next ones.
    order = sorted(games.items(), key=lambda g: (-max(s[0] for s in g[1]), g[0]))
    sides = [g[1] for g in order]
    n, best = len(sides), [max(s[0] for s in g) for g in sides]

    def running(values):
        out = [1.0]
        for v in values:
            out.append(out[-1] * v)
        return out
    longest = [running(sorted((max(s[1] for s in g) for g in sides[i:]), reverse=True)) for i in range(n + 1)]
    least = [running(sorted(min(s[2] for s in g) for g in sides[i:])) for i in range(n + 1)]
    used = 0

    def walk(i, m, k, d, p):
        nonlocal used
        used += 1
        if used > steps:
            return None
        if not m:
            return d >= total - 1e-9 and (1 + boost) * k - boost * p > 1 + 1e-12
        if n - i < m or d * longest[i][m] < total - 2e-9:
            return False
        most = k
        for j in range(i, i + m):
            most *= best[j]
        if (1 + boost) * most - boost * p * least[i][m] <= 1 + 1e-12:
            return False
        for side in sides[i]:
            found = walk(i + 1, m - 1, k * side[0], d * side[1], p * side[2])
            if found is not False:
                return found
        return walk(i + 1, m, k, d, p)

    low, high = max(1, int(promo.get("min_legs") or 2)), promo.get("max_legs")
    for size in range(low, min(n, n if high is None else int(high)) + 1):
        found = walk(0, size, 1.0, 1.0, 1.0)
        if found is not False:
            return found, size if found else None
    return False, None
