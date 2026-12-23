"""Regression tests for the Picks tab's cards (prediction_cards.py).

Run: python3 -m tools.verify.test_prediction_cards   (from the repo root)

WHY THIS IS PINNED. A card says who should win, how sure anyone can be, and
whether the price is worth paying. Each can be wrong in a way that reads as a
recommendation, and nothing would throw:

  * WHOSE CHANCE IT IS. The NBA and college have no chance of their own. The
    market's must never sit where Sports Pulse's would.
  * A BET IS HARD TO EARN. Not a model's disagreement, not one stale price, not
    a value smaller than the error in the market's own number.
  * UNAVAILABLE IS NOT NO BET. A pulled line or a starter nobody can vouch for
    means the question has no answer yet.
  * NO CARD STATES A GUESS AS A FACT. On 2026-12-22 the first cut listed "JAX's
    starting quarterback is out" as a reason on the card that called him
    unverified.
  * A REASON READS THE WAY IT POINTS, and the card survives its own failure.

The fixture (prediction_cards_fixture.json) is REAL; its `_about` says from
where. Every price changed below is changed on a copy, in the line that says so.

SABOTAGE: see tools/verify/README.md, "The Picks tab".
"""

import contextlib
import copy
import datetime
import io
import json
import os
import sys
import tempfile

import yaml

import bet_board
import decision_log
import generate_insights as gi
import line_shop
import nfl_winprob
import parlay_boost
import prediction_cards as pc

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
_passed, _failed = 0, []


def ok(name, cond, detail=""):
    global _passed
    if cond:
        _passed += 1
    else:
        _failed.append(name)
        print("FAIL {}{}".format(name, " -- {}".format(detail) if detail != "" else ""))


with open(os.path.join(HERE, "prediction_cards_fixture.json"), encoding="utf-8") as fh:
    FX = json.load(fh)
with open(os.path.join(REPO, "config.yaml"), encoding="utf-8") as fh:
    CONFIG = yaml.safe_load(fh)
# The day's fitted model, never the live file: the weekly refit rewrites that.
nfl_winprob.current_model = lambda path=None: FX["model"]


def payload(part):
    """(data, now) as generate_insights would hold them, on fresh copies."""
    src = copy.deepcopy(FX[part])
    games = src["games"]
    for g in games:
        ent = src["entities"][str(g["id"])]
        # The capture kept the notes on the game row only; the real entity has them.
        g["factors"] = pc.factors(dict(ent, caution_notes=g.get("caution_notes")), CONFIG)
    return ({"generated_at": src["now"], "insights": {"games": games, "bets": {"legs": src["legs"]}}},
            datetime.datetime.fromisoformat(src["now"]), src["snapshots"], src["entities"])


def built(part, change=None, at=None):
    data, now, snaps, _ = payload(part)
    if change:
        change(data, snaps)
    block = pc.build(data, snaps, FX["ledger"], CONFIG, at or now)
    return {c["away"]["abbr"] + "@" + c["home"]["abbr"]: c for c in block["cards"]}, block


def side(card, abbr):
    return next(s for s in card["sides"].values() if s["abbr"] == abbr)


M, block = built("morning")
L, _ = built("late")

# ------------------------------------------------------- 1. whose chance it is
nba_cfb = [c for c in M.values() if c["sport"] != "nfl"]
ok("fixture: twelve games, six without a chance of our own", len(M) == 12 and len(nba_cfb) == 6)
ok("NBA and college carry no chance of our own, on either side or as the pick",
   all(s["model"] is None for c in nba_cfb for s in c["sides"].values())
   and all(c["model"] is None or c["model"]["chance"] is None for c in nba_cfb))
ok("...and still show the market's, marked as the market's",
   all(s["market"] is not None for c in nba_cfb for s in c["sides"].values()) and all(c["market"]["source"] in ("books", "book") for c in nba_cfb))
ok("NFL cards carry the win model's chance beside the market's, unchanged",
   all(side(c, c["home"]["abbr"])["model"] == next(g for g in FX["morning"]["games"] if g["id"] == c["id"])["win_prob"]["home"]
       for c in M.values() if c["sport"] == "nfl"))
ok("the Signal Score is printed as x/100 and never with a percent sign",
   [v["text"] for c in M.values() for v in c["votes"] if v["who"] == "Signal Score"] != []
   and all(v["text"].endswith("/100") for c in M.values() for v in c["votes"] if v["who"] == "Signal Score"))
ok("an NBA lean under the bar is not a pick", M["OKC@ATL"]["model"] is None and M["HOU@TOR"]["model"] is None)
ok("the likely winner is the market's favorite, whoever our model picks and when it picks nobody",
   all(c["views"]["likely"] == ("home" if c["sides"]["home"]["market"] >= .5 else "away") for c in M.values())
   and M["OKC@ATL"]["views"] == {"likely": "away", "model": None, "value": M["OKC@ATL"]["views"]["value"]}, M["OKC@ATL"]["views"])
ok("...the value view takes the better-priced side", all(
    c["sides"][c["views"]["value"]]["value"] == max(s["value"] for s in c["sides"].values()) for c in M.values()))
ok("an NBA lean over it is, with its score and no chance",
   M["SAC@MIA"]["model"] == {"side": "home", "chance": None, "score": side(M["SAC@MIA"], "MIA")["score"]} and side(M["SAC@MIA"], "MIA")["score"] >= 70)


def lean(score):                 # HOU at TOR given a lean of this score
    def change(data, snaps):
        next(g for g in data["insights"]["games"] if g["home"]["abbr"] == "TOR")["betting_signals"] = {"moneyline": {"side": "HOU", "score": score}}
    return built("morning", change)[0]["HOU@TOR"]["model"]


ok("the bar is config's own: 69 is no pick, 70 is", lean(69) is None and lean(70) == {"side": "away", "chance": None, "score": 70})
ok("the two sides' market chances add to one", all(abs(sum(s["market"] for s in c["sides"].values()) - 1) < 2e-4 for c in M.values()))

# --------------------------------------------------------- 2. the market's number
snap = next(s for s in FX["morning"]["snapshots"] if s["prices"]["draftkings"]["home"] == -249)
hand = [parlay_boost.no_vig(p["home"], p["away"])[0] for b, p in snap["prices"].items() if b != "draftkings"]
WAS = side(M["ATL@WAS"], "WAS")
ok("the market is the average of the OTHER books, DraftKings left out",
   abs(WAS["market"] - sum(hand) / len(hand)) < 1e-4 and M["ATL@WAS"]["market"]["books"] == len(hand) == 9, WAS["market"])
ok("...and it says how many books and when", M["ATL@WAS"]["market"]["seen_at"] == snap["captured_at"])


def moved(data, snaps):          # DraftKings' price has changed since the snapshot
    g = next(g for g in data["insights"]["games"] if g["home"]["abbr"] == "WAS")
    g["odds"]["home_ml"], g["odds"]["away_ml"] = -200, 168


c = built("morning", moved)[0]["ATL@WAS"]
ok("once DraftKings moves, the earlier average is dropped for its own no-vig chance",
   c["market"]["source"] == "book" and abs(side(c, "WAS")["market"] - parlay_boost.no_vig(-200, 168)[0]) < 1e-4)
ok("...and one book's price alone answers nothing: UNAVAILABLE, saying which price moved and when the rest were checked",
   all((s["bet"]["status"], s["bet"]["code"]) == ("UNAVAILABLE", "prices_disagree") and "Dec 20, 5:02 AM ET" in s["bet"]["why"] for s in c["sides"].values()), side(c, "WAS")["bet"])
now = datetime.datetime.fromisoformat(FX["morning"]["now"])
odds = {"home_ml": snap["prices"]["draftkings"]["home"], "away_ml": snap["prices"]["draftkings"]["away"]}
seen = datetime.datetime.fromisoformat(snap["captured_at"].replace("Z", "+00:00"))
hour = datetime.timedelta(hours=1)
ok("an average from the future, or over 30 hours old, is not used",
   pc.consensus(snap, odds, seen + hour) is not None and pc.consensus(snap, odds, seen - hour) is None
   and pc.consensus(snap, odds, seen + 29 * hour) is not None and pc.consensus(snap, odds, seen + 31 * hour) is None)
two = dict(snap, prices={b: snap["prices"][b] for b in ("draftkings", "pinnacle")})
ok("one other book is not an average", pc.consensus(two, odds, seen + hour) is None)
ok("no snapshot, no odds: nothing", pc.consensus(None, odds, now) is None and pc.consensus(snap, {}, now) is None)

# --------------------------------------------------------------- 3. the bet
ok("on the real morning nothing qualifies: eleven checked games are NO BET, and the one whose price the feeds disagreed on is not",
   {k: {s["bet"]["status"] for s in c["sides"].values()} for k, c in M.items()} == {k: {"UNAVAILABLE" if k == "MIA@GB" else "NO BET"} for k in M})
NO = side(M["NO@TB"], "NO")
ok("New Orleans at +264 looked worth +1.3% and is refused: inside the error",
   NO["american"] == 264 and NO["value"] > 0 and "inside the 2-point error" in NO["bet"]["why"], NO["bet"])
ok("value is the market's chance times the payout, less the stake",
   all(abs(s["value"] - (s["market"] * s["decimal"] - 1)) < 1e-3 for c in M.values() for s in c["sides"].values()))
ok("a negative value says what the price needs and what the market says",
   side(M["ATL@WAS"], "WAS")["bet"]["why"] == "The price needs 71.4% and the market says 69.9%.", WAS["bet"])


def reprice(price, shop=None, **fields):
    """WAS at a better DraftKings price everywhere it is stored: the game, the
    snapshot and the confirmed quote."""
    def change(data, snaps):
        g = next(g for g in data["insights"]["games"] if g["home"]["abbr"] == "WAS")
        g["odds"]["home_ml"] = price
        s = next(s for s in snaps if s["prices"]["draftkings"]["home"] == -249)
        s["prices"]["draftkings"]["home"] = price
        leg = next(l for l in data["insights"]["bets"]["legs"] if l["side"] == "WAS")
        leg["shop"] = dict(leg["shop"], draftkings=price if shop is None else shop, **fields)
        if fields.get("gone"):
            leg.pop("shop")
    return change


good = side(built("morning", reprice(-185))[0]["ATL@WAS"], "WAS")
fair, dec = good["market"], 1 + 100 / 185
ok("a confirmed price past the allowance at both references IS a bet",
   good["bet"]["status"] == "BET" and abs(good["bet"]["after_allowance"] - ((fair - .02) * dec - 1)) < 2e-3, good["bet"])
ok("...and carries the moment its price lapses", good["bet"].get("expires_at") == "2026-12-20T10:17:04+00:00")
ok("not confirmed in the last 15 minutes: UNAVAILABLE, not NO BET",
   side(built("morning", reprice(-185, gone=True))[0]["ATL@WAS"], "WAS")["bet"]["status"] == "UNAVAILABLE")
ok("confirmed at another price: UNAVAILABLE",
   side(built("morning", reprice(-185, shop=-240))[0]["ATL@WAS"], "WAS")["bet"]["status"] == "UNAVAILABLE")
b = side(built("morning", reprice(-185, fair=.655))[0]["ATL@WAS"], "WAS")["bet"]
ok("Pinnacle has to agree after its own allowance", b["status"] == "NO BET" and "Pinnacle does not" in b["why"], b)
b = side(built("morning", reprice(-185, fair=None))[0]["ATL@WAS"], "WAS")["bet"]
ok("...and a missing Pinnacle chance is no answer either way", (b["status"], b["code"]) == ("UNAVAILABLE", "no_pinnacle"), b)
b = side(built("morning", reprice(-215))[0]["ATL@WAS"], "WAS")["bet"]
ok("worth a little is not worth enough", b["status"] == "NO BET" and "inside the 2-point" in b["why"], b)


def longshot(data, snaps):       # NO at +330: a large value on a price the market's number was not checked at
    g = next(g for g in data["insights"]["games"] if g["away"]["abbr"] == "NO")
    g["odds"]["away_ml"] = 330
    next(s for s in snaps if s["prices"]["draftkings"]["away"] == 264)["prices"]["draftkings"]["away"] = 330
    leg = next(l for l in data["insights"]["bets"]["legs"] if l["side"] == "NO")
    leg["shop"] = dict(leg["shop"], draftkings=330, fair=.29)


b = side(built("morning", longshot)[0]["NO@TB"], "NO")
ok("a long price is refused however large its value", b["value"] > .15 and b["bet"]["status"] == "NO BET" and "Outside" in b["bet"]["why"], b["bet"])


def sure(data, snaps):           # our model at 95% against the market's 70%
    g = next(g for g in data["insights"]["games"] if g["home"]["abbr"] == "WAS")
    g["win_prob"] = dict(g["win_prob"], home=.95, away=.05)


ok("OUR MODEL DISAGREEING WITH THE MARKET IS NEVER A REASON TO BET",
   side(built("morning", sure)[0]["ATL@WAS"], "WAS")["bet"] == WAS["bet"])

# ------------------------------------- 3b. what the three words mean (2026-12-22)
def old(minutes, change=None):   # the same cards, built that long after the price check
    def both(data, snaps):
        if change:
            change(data, snaps)
        for l in data["insights"]["bets"]["legs"]:
            l.pop("shop", None)  # line_shop.attach gives none to a price this old
    return built("morning", both, at=seen + datetime.timedelta(minutes=minutes))[0]


LATER = old(194)                 # the age of the 44 passes recorded on 2026-12-22
answers = [(k, a, side(M[k], a)["bet"], side(c, a)["bet"]) for k, c in LATER.items() if k != "MIA@GB" for a in (c["home"]["abbr"], c["away"]["abbr"])]
ok("AN OLD COMPARISON IS NOT A PASS: at 194 minutes all 22 sides are UNAVAILABLE", len(answers) == 22
   and all((b["status"], b["code"]) == ("UNAVAILABLE", "comparison_expired") for *_, b in answers), [b["code"] for *_, b in answers])
ok("...and each says what the answer was when it could be given, and when that was", all(
    (b["then"]["status"], b["then"]["code"], b["then"]["why"], b["then"]["at"]) == (a["status"], a["code"], a["why"], "2026-12-20T10:02:55Z") for _, _, a, b in answers))
ok("a checked pass carries its own end, like a bet, and what it then becomes is what the next build says",
   all(a["expires_at"].startswith("2026-12-20T10:1") and a["lapsed"] == b for _, _, a, b in answers), answers[0])
ok("...a bet too", good["bet"]["lapsed"]["status"] == "UNAVAILABLE" and good["bet"]["lapsed"]["then"]["status"] == "BET"
   and side(old(194, reprice(-185))["ATL@WAS"], "WAS")["bet"] == good["bet"]["lapsed"])
ok("just checked and still not matched at DraftKings: not an old comparison, an unconfirmed price",
   side(old(6)["ATL@WAS"], "WAS")["bet"]["code"] == "price_not_confirmed" and side(old(16)["ATL@WAS"], "WAS")["bet"]["code"] == "comparison_expired")
ok("a day with no price check says that", {s["bet"]["code"] for s in built("morning", lambda d, s: s.clear())[0]["ATL@WAS"]["sides"].values()} == {"no_comparison"})
ok("...and one other book says that", {s["bet"]["code"] for s in built("morning", lambda d, s: [x.update(
    prices={b: x["prices"][b] for b in ("draftkings", "pinnacle")}) for x in s])[0]["ATL@WAS"]["sides"].values()} == {"one_other_book"})

# WHICH THING IS MISSING (2026-12-23). Pinnacle had no price on six NBA games that morning,
# and all six cards said DraftKings' price could not be confirmed. Each cause has its own
# code, through the shop's own check of the price (line_shop.attach), as the site runs it.
BOTH = ("home", "away")


def missing(change=None, minutes=6, seconds=0):
    """ATL at WAS's two answers, built that long after the prices were bought."""
    data, _, snaps, _ = payload("morning")
    at = seen + datetime.timedelta(minutes=minutes, seconds=seconds)
    game = next(g for g in data["insights"]["games"] if g["home"]["abbr"] == "WAS")
    snap_ = next(s for s in snaps if str(s["game"]["id"]) == str(game["id"]))
    legs = [l for l in data["insights"]["bets"]["legs"] if str(l["id"]) == str(game["id"])]
    for l in legs:              # the page reads DraftKings' price again as it is built
        l["price_captured_at"] = at.isoformat()
    if change:
        change(game, snap_, legs)
    line_shop.attach(data["insights"]["bets"], snaps, CONFIG, at)
    card_ = next(c for c in pc.build(data, snaps, FX["ledger"], CONFIG, at)["cards"] if c["home"]["abbr"] == "WAS")
    return card_, [card_["sides"][k]["bet"] for k in BOTH]


def drop(*books):
    return lambda g, s, legs: [s["prices"].pop(b) for b in books]


def now_at(home, away, **more):    # DraftKings' price on the page, and on the legs made from it
    def change(g, s, legs):
        g["odds"].update(home_ml=home, away_ml=away, **more)
        for l in legs:
            l["american"] = home if l["side"] == "WAS" else away
    return change


def read_at(book, minutes):        # how old one book's price was when it was bought
    return lambda g, s, legs: s["prices"][book].update(last_update=(seen - datetime.timedelta(minutes=minutes)).isoformat())


def reread(g, s, legs):            # the page's own reading of DraftKings is 16 minutes old
    for l in legs:
        l["price_captured_at"] = (seen - datetime.timedelta(minutes=10)).isoformat()


CAUSES = {"Pinnacle had no price": (drop("pinnacle"), 6, "no_pinnacle", "No current price from Pinnacle"),
          "Pinnacle had a price on one side only": (lambda g, s, legs: s["prices"]["pinnacle"].update(home=None), 6, "no_pinnacle", "No current price from Pinnacle"),
          "DraftKings had no price when they were bought": (drop("draftkings"), 6, "no_draftkings", "DraftKings had no price when the other books were checked (Dec 20, 5:02 AM ET)"),
          "neither had": (drop("draftkings", "pinnacle"), 6, "no_draftkings", "DraftKings had no price"),
          "DraftKings has moved since": (now_at(-200, 168), 6, "prices_disagree", "DraftKings’ price is not the one"),
          "DraftKings has taken it down": (now_at(None, None, moneyline_off=True), 6, "line_off", "taken the line down"),
          "DraftKings has no price now": (now_at(None, None), 6, "no_price", "No two-sided price"),
          "the comparison is 16 minutes old": (None, 16, "comparison_expired", "last compared Dec 20, 5:02 AM ET"),
          "Pinnacle's price was 10 minutes old already": (read_at("pinnacle", 10), 6, "comparison_expired", "from its oldest price"),
          "DraftKings' was": (read_at("draftkings", 10), 6, "comparison_expired", "from its oldest price"),
          "the page could not read DraftKings again": (reread, 6, "price_not_confirmed", "DraftKings’ price could not be confirmed")}
whole = missing()[1]
ok("with everything there the shop vouches for both sides, and the answer is the card's own",
   [(b["status"], b["code"]) for b in whole] == [(M["ATL@WAS"]["sides"][k]["bet"]["status"], M["ATL@WAS"]["sides"][k]["bet"]["code"]) for k in BOTH] and all("expires_at" in b for b in whole), whole)
for what, (change, minutes, code, words) in CAUSES.items():
    got = missing(change, minutes)[1]
    ok("WHICH THING IS MISSING: " + what, all((b["status"], b["code"]) == ("UNAVAILABLE", code) and words in b["why"] for b in got), got)
ok("  and a missing Pinnacle price is still that three hours on, not a comparison that ran out", {b["code"] for b in missing(drop("pinnacle"), 194)[1]} == {"no_pinnacle"})
edge = min(line_shop._instant(snap["prices"][b]["last_update"]) for b in ("draftkings", "pinnacle")) + line_shop.QUOTE_TTL - seen
ok("  an answer ends and the comparison runs out in the same second", edge < line_shop.QUOTE_TTL
   and [[b["code"] for b in missing(None, 0, edge.total_seconds() + s)[1]] for s in (-1, 0)] == [[b["code"] for b in whole], ["comparison_expired"] * 2], edge)
ok("  seven causes, seven reasons", len({c[2] for c in CAUSES.values()}) == len({missing(c[0], c[1])[1][0]["why"] for c in CAUSES.values()}) == 7)
rows_ = {what: decision_log.decision(missing(c[0], c[1])[0], {}, block["versions"], seen, None) for what, c in CAUSES.items()}
ok("  the record keeps the cause, and asking the rule again of the row alone gives the same one", all(
    decision_log.reading(rows_[what], k) == ("UNAVAILABLE", c[2]) and pc.bet(rows_[what], k, None)["code"] == c[2] for what, c in CAUSES.items() for k in BOTH))
before = {**rows_["Pinnacle had no price"], "market": dict(rows_["Pinnacle had no price"]["market"], current=True)}
before["sides"] = {k: dict(s, code="price_not_confirmed") for k, s in before["sides"].items()}
ok("  a row from before this keeps the code it was written with", [decision_log.reading(before, k) for k in BOTH] == [("UNAVAILABLE", "price_not_confirmed")] * 2)

# EVERY KIND OF CARD, against the four requirements written out a second time.
# The same grid shows that not one BET moved when the other words did.
seen_, odd = {"BET": 0, "NO BET": 0, "UNAVAILABLE": 0}, []
for american, dec_ in ((-300, 4 / 3), (-185, 1 + 100 / 185), (-110, 1 + 100 / 110), (100, 2.0), (150, 2.5)):
    for value in (-.06, -.001, .001, .03, .05, .12):
        for pin in (None, -.05, .001, .12):
            for source in ("book", "books"):
                for quote in ("none", "good", "other", "undated"):
                    for doubt_ in (None, {"reason": "unverified_starter", "why": ["x"]}):
                        chance = (1 + value) / dec_
                        fair_ = None if pin is None else (1 + pin) / dec_
                        shop = None if quote == "none" else {"draftkings": american + (quote == "other"), "fair": fair_, "captured_at": "2026-12-20T10:02:55Z",
                                                             "expires_at": None if quote == "undated" else "2026-12-20T10:17:04+00:00"}
                        card_ = {"unverified": doubt_, "line_off": False, "market": {"source": source, "seen_at": "2026-12-20T10:02:55Z", "pinnacle": fair_},
                                 "sides": {"home": {"american": american, "decimal": dec_, "break_even": 1 / dec_, "market": chance}}}
                        verified = source == "books" and quote == "good" and pin is not None and not doubt_
                        passes_ = (chance - .02) * dec_ > 1 and -250 <= american <= 100 and pin is not None and (fair_ - .02) * dec_ > 1
                        want = "UNAVAILABLE" if not verified else "BET" if passes_ else "NO BET"
                        got = pc.bet(card_, "home", shop)["status"]
                        seen_[got] += 1
                        if got != want:
                            odd.append((american, value, pin, source, quote, bool(doubt_), got, want))
ok("ONE DEFINITION, over {:,} kinds of card: BET when all is verified and passes, NO BET when all is verified and it does not, UNAVAILABLE for the rest".format(sum(seen_.values())),
   not odd and all(seen_.values()), odd[:3] or seen_)

# ------------------------------------------------ 4. a question with no answer yet
J = L["JAX@DAL"]
ok("an unverified starter: UNAVAILABLE on both sides, though both have a price",
   all(s["bet"]["status"] == "UNAVAILABLE" and s["american"] is not None for s in J["sides"].values()))
ok("...with the model's answer both ways, and they name different winners",
   J["unverified"]["if_out"]["DAL"] > .5 > J["unverified"]["if_playing"]["DAL"], J["unverified"])
ok("...so our model's view names no winner, and the market's still does", J["unclear"] == ["model"] and all(c["unclear"] == [] for k, c in list(L.items()) + list(M.items()) if k != "JAX@DAL"),
   {k: c["unclear"] for k, c in L.items()})


def no_line(data, snaps):        # EDIT: and the book takes the line down
    next(g for g in data["insights"]["games"] if g["home"]["abbr"] == "DAL")["odds"] = {}


def one_way(data, snaps):        # EDIT: both answers name DAL
    next(g for g in data["insights"]["games"] if g["home"]["abbr"] == "DAL")["reliability"]["if_playing"] = {"DAL": .51, "JAX": .49}


ok("...nor does the likely winner when there is no market either", built("late", no_line)[0]["JAX@DAL"]["unclear"] == ["likely", "model"], built("late", no_line)[0]["JAX@DAL"]["unclear"])
ok("...and two answers that agree are a pick", built("late", one_way)[0]["JAX@DAL"]["unclear"] == [])
ok("...the warning leads the argument against, on either side",
   all("unverified" in s["against"] for s in J["sides"].values()))
ok("...and no reason states that he is out", not any("starting quarterback is out" in f["text"] for f in J["factors"]), J["factors"])


def reasons(card):
    return [f["text"] for f in card["factors"] if "quarterback" in f["text"]]


ok("LAST WEEK'S WORD IS NOT THIS WEEK'S: a status carried forward is never printed as 'is out'",
   reasons(L["NE@NYJ"]) == ["NE’s starting quarterback was out last time, with no official status yet"]
   and reasons(L["CLE@BAL"] if "CLE@BAL" in L else L["NE@NYJ"])[0].endswith("no official status yet"), reasons(L["NE@NYJ"]))
ok("...while this week's own report is", reasons(M["ATL@WAS"]) == ["ATL’s starting quarterback is out"]
   and reasons(M["NO@TB"]) == ["NO’s starting quarterback is out"])


def doubt(data, snaps):          # the bet that qualifies above, with one thing changed
    reprice(-185)(data, snaps)
    next(g for g in data["insights"]["games"] if g["home"]["abbr"] == "WAS")["reliability"] = {
        "level": "reduced", "why": ["WAS starting quarterback unverified"]}


vote = next(v["text"] for v in J["votes"] if v["who"] == "Win Model")
ok("...and the model's one served chance says which reading it is", vote == "53%, counting that quarterback as out", vote)


def plays(data, snaps):
    g = next(g for g in data["insights"]["games"] if g["home"]["abbr"] == "DAL")
    g["win_prob"] = dict(g["win_prob"], home=g["reliability"]["if_playing"]["DAL"], away=g["reliability"]["if_playing"]["JAX"])


vote = next(v["text"] for v in built("late", plays)[0]["JAX@DAL"]["votes"] if v["who"] == "Win Model")
ok("...in either direction", vote == "59%, counting that quarterback as playing", vote)
ok("no price buys its way past it", side(built("morning", doubt)[0]["ATL@WAS"], "WAS")["bet"]
   == {"status": "UNAVAILABLE", "code": "unverified_starter", "why": "WAS starting quarterback unverified"})
N = L["NE@NYJ"]
ok("a line taken down is UNAVAILABLE and says so, with no market chance shown",
   all(s["bet"] == {"status": "UNAVAILABLE", "code": "line_off", "why": "The book has taken the line down."} and s["market"] is None and s["value"] is None
       for s in N["sides"].values()))


def stale(data, snaps):          # the book pulled the line and yesterday's price is still beside it
    g = next(g for g in data["insights"]["games"] if g["home"]["abbr"] == "NYJ")
    g["odds"] = dict(g["odds"], home_ml=120, away_ml=-140, moneyline_off=True)


ok("...even with an old price still stored beside it",
   all(s["bet"]["why"] == "The book has taken the line down." and s["american"] is None for s in built("late", stale)[0]["NE@NYJ"]["sides"].values()))
ok("...and the predicted winner is still there", N["model"]["side"] == "away" and N["model"]["chance"] > .5)


def unread(note, level=None):    # EDIT: the note fetchers.nfl writes when a file is missing
    def change(data, snaps):
        g = next(g for g in data["insights"]["games"] if g["home"]["abbr"] == "WAS")
        g["caution_notes"] = [note]
        if level:
            g["reliability"] = level
    return change


GONE = "No injury report could be read (unavailable): nobody's week 16 status is known."
U = built("morning", unread(GONE))[0]["ATL@WAS"]
ok("a source nobody could read is the argument against, on the face of the card, on either side",
   all(s["against"] == GONE for s in U["sides"].values()), [s["against"] for s in U["sides"].values()])
S = built("morning", unread(GONE, {"level": "reduced", "reason": "missing_statistics", "teams": ["ATL", "WAS"],
                                   "why": ["Team statistics unavailable"]}))[0]["ATL@WAS"]
ok("team statistics gone: UNAVAILABLE, for that reason, and the winner is still named",
   all(s["bet"] == {"status": "UNAVAILABLE", "code": "missing_statistics", "why": "Team statistics unavailable"}
       and s["against"] == "Team statistics unavailable. Every chance here depends on it." for s in S["sides"].values())
   and S["model"]["chance"] >= .5, S["sides"])


def bare(data, snaps):
    for g in data["insights"]["games"]:
        for k in ("odds", "win_prob", "betting_signals", "caution_notes", "factors", "probables", "reliability"):
            g.pop(k, None)


B = built("morning", bare)[0]
ok("a game with no price, no model and no score still gets an honest card",
   len(B) == 12 and all(c["model"] is None and c["market"] is None and c["votes"] == [] for c in B.values())
   and all(s["bet"]["why"] == "No two-sided price yet." and s["against"] is None for c in B.values() for s in c["sides"].values()))

# ----------------------------------------------------------- 4b. two models, named
def leans(abbr, score, game="NE@NYJ"):          # EDIT: the Signal Score on this club
    def change(data, snaps):
        next(g for g in data["insights"]["games"] if g["home"]["abbr"] == game.split("@")[1])["betting_signals"] = {"moneyline": {"side": abbr, "score": score}}
    return built("late", change)[0][game]


ok("THE TWO MODELS NAMING DIFFERENT CLUBS IS SAID, with each one's name, side and number",
   leans("NYJ", 58)["split"] == "Our two models disagree. Win Model: NE, {}. Signal Score: NYJ, 58/100.".format(pc._pct(N["model"]["chance"])), leans("NYJ", 58)["split"])
ok("...not when they agree, nor where only one of them has a view", leans("NE", 58)["split"] is None
   and all(c["split"] is None for c in nba_cfb) and leans(None, None)["split"] is None)
both_ = {k: ({v["who"]: v["side"] for v in c["votes"]}, c["split"]) for k, c in list(M.items()) + list(L.items()) if k != "JAX@DAL"}
ok("...on every real card, exactly when they differ", all(bool(s) == ("Win Model" in v and "Signal Score" in v and v["Win Model"] != v["Signal Score"]) for v, s in both_.values())
   and sum(bool(s) for _, s in both_.values()) >= 1, {k: s for k, (v, s) in both_.items() if s})
two_ways = [leans(club, 58, "JAX@DAL") for club in ("JAX", "DAL")]
ok("...and a Win Model with two answers is unclear, not in disagreement", all(c["split"] is None and "model" in c["unclear"] and any(
    v["who"] == "Signal Score" for v in c["votes"]) for c in two_ways), [(c["split"], c["unclear"]) for c in two_ways])

# ------------------------------------------------------- 5. the argument against
ok("our chance well above the market's: the history of exactly that",
   side(M["CLE@NYG"], "NYG")["against"] == "The market says 58%. On past seasons, when the Win Model stood this far above it, it said 64% and won 48% (930 games, replayed).",
   side(M["CLE@NYG"], "NYG")["against"])
ok("our model on the other side: how often it has been right there",
   side(M["CIN@CAR"], "CIN")["against"].startswith("Our Win Model picks CAR, at 51%. It has been right 41%"), side(M["CIN@CAR"], "CIN")["against"])
ok("a side whose quarterback is on reserve says that first", "reserve list" in side(M["ATL@WAS"], "ATL")["against"])
ok("...one listed Out too", "Tyler Shough: Out" in side(M["NO@TB"], "NO")["against"])
ok("nothing against is None, not a filler", side(M["MIA@GB"], "GB")["against"] is None)
ok("a short gap is not the warning", "stood this far" not in (side(M["ATL@WAS"], "WAS")["against"] or ""))

# --------------------------------------------------------------- 6. the reasons
_, _, _, ents = payload("morning")
bad, seen_words = [], set()
for ent in ents.values():
    inp = ent["inputs"]
    for f in pc.factors(ent, CONFIG):
        for name, (key, has, digits, good, unit) in pc.WORDS[ent["sport"]].items():
            if has + ":" in f["text"]:
                h, a = inp["home_" + key], inp["away_" + key]
                better = "home" if (h - a) * good > 0 else "away"
                seen_words.add(name)
                shown = [pc._signed(v, digits) for v in ((h, a) if better == "home" else (a, h))]
                if f["favors"] != better or not f["text"].startswith(inp[better + "_abbr"]) or " to ".join(shown) not in f["text"] or shown[0] == shown[1]:
                    bad.append(f["text"])
ok("every comparison names the club that is better at it, favors that club, and quotes both", not bad and seen_words == {"margin", "season_margin", "prior", "off"}, bad or seen_words)
nfl = next(e for e in ents.values() if (e["inputs"].get("home_abbr"), e["sport"]) == ("WAS", "nfl"))
feats = nfl["win_prob"]["features"]
base = nfl_winprob.predict(FX["model"], feats)
qb = next(f for f in pc.factors(nfl, CONFIG) if "quarterback" in f["text"])
ok("an NFL reason is sized by what the chance loses without it",
   qb["text"] == "ATL’s starting quarterback is out" and qb["favors"] == "home"
   and abs(qb["size"] - (base - nfl_winprob.predict(FX["model"], dict(feats, qb=0)))) < 1e-4)
# THE NFL FIT GIVES THE DEFENSE THE WRONG SIGN, so no defense line above. With a
# weight of the plain sign it returns, and names the club that allows LESS.
inp, was = nfl["inputs"], FX["model"]["weights"]
lines = {}
for weight in (-2.0, 2.0):
    FX["model"]["weights"] = dict(was, deff=weight)
    lines[weight] = [f["text"] for f in pc.factors(nfl, CONFIG) if "defense" in f["text"]]
FX["model"]["weights"] = was
less = inp["home_abbr"] if inp["home_def_epa_allowed"] < inp["away_def_epa_allowed"] else inp["away_abbr"]
ok("a reason pointing against its own words is left out, and the plain one is not",
   sorted(map(len, lines.values())) == [0, 1] and sum(lines.values(), [])[0].startswith(less + " has the better defense"), lines)
sizes = [f["size"] for f in pc.factors(nfl, CONFIG)]
ok("biggest first", sizes == sorted(sizes, reverse=True) and len(sizes) > 2)
nba = next(e for e in ents.values() if e["sport"] == "nba")
home_line = nba["inputs"]["home_abbr"] + " is at home"
flat = copy.deepcopy(nba)
flat["inputs"]["neutral_site"] = True
ok("home court is its own reason, and a neutral site has none",
   any(f["text"] == home_line for f in pc.factors(nba, CONFIG)) and not any("at home" in f["text"] for f in pc.factors(flat, CONFIG)))
flat = copy.deepcopy(nfl)
flat["inputs"]["neutral_site"] = True
ok("...in the NFL too", not any("at home" in f["text"] for f in pc.factors(flat, CONFIG)))
flat = copy.deepcopy(nba)
flat["inputs"].update(home_season_margin=2.54, away_season_margin=2.51)
ok("two numbers that print the same are no reason", not any("points margin:" in f["text"] for f in pc.factors(flat, CONFIG)))
ok("no inputs, no reasons, no crash", pc.factors({"sport": "nfl"}, CONFIG) == [] and pc.factors({"sport": "mlb", "inputs": {"home_abbr": "A", "away_abbr": "B"}}, CONFIG) == [])

# --------------------------------------------------------------- 7. the record
ok("a favorite is judged by its own ten points of chance",
   WAS["record"] == "Favorites the market put at 60–70% have won 64% (1,471 NFL games since 2010).", WAS["record"])
ok("an underdog gets no favorites' record", all(s["record"] is None for c in M.values() for s in c["sides"].values() if s["market"] < .5))
ok("the win model is judged by its own band", WAS["model_record"] == "On past seasons it had not seen, when the Win Model said 70–80%, it won 72% (593 games since 2015, replayed).", WAS["model_record"])
rec = bet_board.record_for(bet_board.record_table(FX["ledger"]), "nba", side(M["SAC@MIA"], "MIA")["break_even"])
ok("an NBA pick is judged by graded picks at its price",
   rec["proven"] and side(M["SAC@MIA"], "MIA")["model_record"] == "Our NBA picks whose price needed {}: {} of {} won.".format(rec["band"], rec["hits"], rec["n"]))
few = [r for r in FX["ledger"] if r["sport"] == "nba" and .8 <= r["break_even"] < .9][:5]
data, now, snaps, _ = payload("morning")
card = next(c for c in pc.build(data, snaps, few, CONFIG, now)["cards"] if c["home"]["abbr"] == "MIA" and c["sport"] == "nba")
ok("five graded picks are too few to quote as a record", side(card, "MIA")["model_record"] == "Too few graded picks at this price to judge (5).", side(card, "MIA")["model_record"])
ok("the measured tables: every band's stated chance sits inside it, bands climb",
   all(lo <= stated < lo + .1 + (.1 if sport == "nfl" and table is pc.MODEL_HISTORY else 0) and n > 0
       for table in (pc.MARKET_HISTORY, pc.MODEL_HISTORY) for sport, (_, bands) in table.items() for lo, n, stated, won in bands)
   and all([b[0] for b in bands] == sorted(b[0] for b in bands) for table in (pc.MARKET_HISTORY,) for _, bands in table.values()))

# --------------------------------------------------- 8. the block and its failures
starts = [c["start_utc"] for c in block["cards"]]
ok("cards are in kickoff order and carry the allowance and the build time",
   starts == sorted(starts) and block["allowance"] == pc.ALLOWANCE == .02 and block["built_at"] == FX["morning"]["now"])
data, now, snaps, _ = payload("morning")
before = json.dumps(data, sort_keys=True)
pc.build(data, snaps, FX["ledger"], CONFIG, now)
ok("building reads the payload and changes nothing in it", json.dumps(data, sort_keys=True) == before)
ok("a league with no history on file is left out, not guessed at",
   len(built("morning", lambda d, s: d["insights"]["games"][0].update(sport="mlb"))[1]["cards"]) == 11)
ok("the block is plain JSON", json.loads(json.dumps(block)) == block)
clubs = {("nfl", "NO"): "Saints", ("nba", "POR"): "Trail Blazers", ("nfl", "WAS"): "Commanders"}
ok("headlines use a club's own name", all(pc.club(s, {"abbr": a, "name": "x"}) == n for (s, a), n in clubs.items())
   and pc.club("cfb", {"abbr": "ORST", "name": "Oregon State"}) == "Oregon State")

real, out = pc.factors, io.StringIO()
pc.factors = lambda *a: 1 / 0
with contextlib.redirect_stdout(out):
    got = gi._factors(nfl, CONFIG)
pc.factors = real
ok("a failure in the reasons costs the reasons", got == [] and "no factors" in out.getvalue())


def publish(broken=False):
    """line_shop --publish on a site copy: the deploy's own path."""
    data, _, snaps, _ = payload("morning")
    data["insights"]["bets"].update(straight=[], parlay=[], unpriced=[])
    data["insights"]["picks"] = {"cards": ["as built"]}
    real, load, led = pc.build, line_shop.load, line_shop.main
    import signal_report
    ledger = signal_report.load_ledger
    line_shop.load, signal_report.load_ledger = (lambda *a, **k: snaps), (lambda *a, **k: FX["ledger"])
    if broken:
        pc.build = lambda *a, **k: 1 / 0
    try:
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()) as said:
            src, site = os.path.join(d, "src.json"), os.path.join(d, "site.json")
            for p in (src, site):
                with open(p, "w") as fh:
                    json.dump(data, fh)
            code = led(["--data", src, "--publish", site])
            with open(site) as fh:
                return code, json.load(fh)["insights"]["picks"], said.getvalue()
    finally:
        pc.build, line_shop.load, signal_report.load_ledger = real, load, ledger


code, picks, said = publish()
ok("publishing rebuilds the cards with the committed prices", code == 0 and len(picks["cards"]) == 12, picks if len(str(picks)) < 200 else "")
code, picks, said = publish(broken=True)
ok("...and a failure there keeps the cards already built and says so",
   code == 0 and picks == {"cards": ["as built"]} and "not repriced" in said)

for f in _failed:
    print("FAILED:", f)
print("{} checks pass, {} failed".format(_passed, len(_failed)))
sys.exit(1 if _failed else 0)
