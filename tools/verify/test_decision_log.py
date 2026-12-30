"""Regression tests for the Picks tab's record (decision_log.py).

Run: python3 -m tools.verify.test_decision_log   (from the repo root)

WHY THIS IS PINNED. Each failure here would flatter or ruin a record months
later while every run stayed green:

  * WRITTEN BEFORE THE GAME, NEVER AFTER, and never changed.
  * LOOKING TWICE IS NOT TWO DECISIONS. One primary decision a game.
  * A BET COUNTS WHEREVER IT WAS SHOWN, once, at the price it was shown at, and
    only with PROOF that a reader could act: when the page went up, and a price
    with a minute still to run.
  * A PASS IS NOT A BET. Its result is hypothetical and kept apart. UNAVAILABLE
    is neither, and "Winner unclear" is an abstention, not a wrong pick.
  * A MOVED GAME IS THE SAME GAME IN EITHER ORDER: the old day given back, the
    new day graded, whichever the feed showed first.
  * FIVE PROMOS ON ONE TICKET ARE ONE TICKET.
  * A MISSING RESULT IS LISTED until it comes, and a changed one is a new row.

Cards are built by the real prediction_cards.build from the real games of
2026-12-20; final scores are the real ones (decision_log_fixture.json). Changes
are made on copies, in the line that says so.

SABOTAGE: see tools/verify/README.md, "The Picks tab's record".
"""

import copy
import datetime
import itertools
import json
import math
import os
import sys
import tempfile

import yaml

import boost_log
import decision_log as dl
import nfl_winprob
import parlay_boost
import prediction_cards as pc
import signal_report
from tools.verify import make_fixture

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
_passed, _failed = 0, []


def ok(name, cond, detail=""):
    global _passed
    if cond:
        _passed += 1
        print("ok   " + name)
    else:
        _failed.append(name)
        print("FAIL " + name + (" -- {}".format(detail) if detail != "" else ""))


with open(os.path.join(HERE, "prediction_cards_fixture.json"), encoding="utf-8") as fh:
    FX = json.load(fh)
with open(os.path.join(HERE, "decision_log_fixture.json"), encoding="utf-8") as fh:
    FINAL = json.load(fh)["results"]
with open(os.path.join(REPO, "config.yaml"), encoding="utf-8") as fh:
    CONFIG = yaml.safe_load(fh)
nfl_winprob.current_model = lambda path=None: FX["model"]
NOW = datetime.datetime.fromisoformat(FX["morning"]["now"])          # 5:08 AM Eastern, Sunday Dec 20
WAS, STAN = "nfl|2026_15_ATL_WAS", next(k for k, v in FINAL.items() if v is None)


def later(**kw):
    return NOW + datetime.timedelta(**kw)


def page(was=None, at=None, change=None):
    """data.json as the deploy would publish it. `was`: DraftKings has WAS at
    this price everywhere it is stored. `at`: when it was built."""
    src = copy.deepcopy(FX["morning"])
    when = at or NOW
    for g in src["games"]:
        g["factors"] = pc.factors(dict(src["entities"][str(g["id"])], caution_notes=g.get("caution_notes")), CONFIG)
        if was and g["home"]["abbr"] == "WAS":
            g["odds"]["home_ml"] = was
    if was:
        next(s for s in src["snapshots"] if s["prices"]["draftkings"]["home"] == -249)["prices"]["draftkings"]["home"] = was
        leg = next(l for l in src["legs"] if l["side"] == "WAS")
        leg["shop"]["draftkings"] = was
        leg["american"], leg["decimal"] = was, 1 + 100 / -was
    data = {"generated_at": when.isoformat(), "insights": {"games": src["games"], "bets": {"legs": src["legs"]}}}
    if change:
        change(data)
    data["insights"]["picks"] = pc.build(data, src["snapshots"], FX["ledger"], CONFIG, when)
    return data


# The morning's purchase, as line_prices.jsonl has it: a paid answer for each league.
RECEIPTS = FX["morning"]["snapshots"] + [{"type": "run", "sport": sport, "captured_at": when, "capture_date": "2026-12-20", "credits_used": 1}
                                         for sport, when in sorted({(s["sport"], s["captured_at"]) for s in FX["morning"]["snapshots"]})]


def receipts(was):
    """EDIT: the morning's receipts with DraftKings' price on WAS as paid for at `was`: the
    page's own edit (`page`), made where the money was spent too."""
    out = copy.deepcopy(RECEIPTS)
    next(r for r in out if r["type"] == "snapshot" and r["prices"]["draftkings"]["home"] == -249)["prices"]["draftkings"]["home"] = was
    return out


def capture(data, *args, **kw):
    """The recorder as its job runs it: with the receipts beside the page, for its prices."""
    was = next((l["shop"]["draftkings"] for l in ((data.get("insights") or {}).get("bets") or {}).get("legs", []) if l["side"] == "WAS" and (l.get("shop") or {}).get("draftkings")), -249)
    return dl.capture(data, *args, **dict({"paid": receipts(was)}, **kw))


def answer(results=None):
    """read() from the real finals, with `results` laid over them."""
    table = dict(FINAL, **(results or {}))
    return lambda sport, slate, gid: tuple(table[sport + "|" + gid]) if table.get(sport + "|" + gid) else None


def by_key(rows):
    """The latest entry of each game; `days` below reads a moved one."""
    return {g["key"]: g for g in dl.games(rows)}


def days(rows, key):
    return {g["slate"]: g for g in dl.games(rows) if g["key"] == key}


def score(home, away):
    return ["final", {"home_score": home, "away_score": away, "result": "H" if home > away else "A" if away > home else "T"}]


# ------------------------------------------------------ 1. what is written down
first, notes = capture(page(), [], NOW, "2026-12-20T10:11:40Z")
D = {r["key"]: r for r in first if r["type"] == "decision"}
R = D[WAS]
ok("the first look writes a row for every game", len(D) == 12 and notes[0].startswith("12 cards, 17 rows added"), notes)
ok("a row carries when, which versions, and how long before the start",
   R["seen_at"] == "2026-12-20T10:08:00Z" and R["built_at"] and R["published_at"] == "2026-12-20T10:11:40Z" and R["minutes_to_start"] == 472
   and R["versions"] == {"rule": pc.RULE, "labels": pc.LABELS, "win_model": "2026-12-15", "signals": pc.versions(CONFIG)["signals"]}, R["versions"])
H = R["sides"]["home"]
ok("...the price, what it needs, the market's chance, ours, the score, the value and the reason",
   (H["american"], H["break_even"], H["market"], H["model"], H["score"], H["value"], H["status"], H["code"])
   == (-249, .7135, .6986, .7129, 91, -.0209, "NO BET", "price_too_short") and H["why"].startswith("The price needs"), H)
ok("...the side every view featured, who disagreed, the inputs and the injury lines",
   R["views"] == {"likely": "home", "model": "home", "value": "home"} and len(R["votes"]) == 3 and R["inputs"]["qb"] == 1
   and R["warnings"] and R["starters"]["home"]["name"] == "Jayden Daniels" and R["factors"])
ok("...and a straight bet names no promo", all(r["promo"] is None for r in D.values()))
ok("what it says is the card's own words", all(
    r["sides"][k]["why"] == c["sides"][k]["bet"]["why"] and r["sides"][k]["against"] == c["sides"][k]["against"]
    for c in page()["insights"]["picks"]["cards"] for r in [D[c["sport"] + "|" + str(c["id"])]] for k in dl.KEYS))
ok("only a game played that day gets its primary decision", {r["slate"] for r in D.values() if r["primary"]} == {"2026-12-20"}
   and sum(r["primary"] for r in D.values()) == 9 and not D[STAN]["primary"])

# ------------------------------------------------- 2. looking twice is one decision
ok("the same page again adds nothing", capture(page(), first, later(minutes=20))[0] == [])
ok("a new page that says the same adds nothing", capture(page(at=later(hours=2)), first, later(hours=2, minutes=5))[0] == [])
moved, _ = capture(page(was=-260, at=later(hours=2)), first, later(hours=2, minutes=5))
ok("a moved price adds one row for that game, and it is not a second primary",
   [(r["key"], r["primary"], r["sides"]["home"]["american"]) for r in moved] == [(WAS, False, -260)], moved)
ok("...the first row is still there, unchanged, and still the one that counts",
   by_key(first + moved)[WAS]["primary"] is R and by_key(first + moved)[WAS]["versions_seen"] == 2)
ok("an older copy of the page, out of a cache, is ignored", capture(page(), first + moved, later(hours=3))[0] == [])
new_rule = page(at=later(hours=2))
new_rule["insights"]["picks"]["versions"]["rule"] = "2027-01-01"
ok("the same words under a new rule are a new decision", len(capture(new_rule, first, later(hours=2))[0]) == 12)

night = NOW - datetime.timedelta(hours=8)                             # 9:08 PM Saturday
early, _ = capture(page(at=night), [], night)
early = [r for r in early if r["type"] == "decision"]
ok("Saturday night's page is logged and is nobody's primary decision", len(early) == 12 and not any(r["primary"] for r in early))
small = NOW - datetime.timedelta(hours=4)                             # 1:08 AM Sunday
ok("nor is a page built after midnight, before the day's prices", not any(
    r.get("primary") or r["type"] == "boost" for r in capture(page(at=small), early, small)[0]))
again, _ = capture(page(), early, NOW)
ok("the day's page is written even when nothing changed overnight, because that is the one that counts",
   sum(r["type"] == "decision" and r["primary"] for r in again) == 9)

# ------------------------------------------------------------ 3. before the game only
kick = dl.instant(R["start"])
late = capture(page(at=kick), [], kick)[0]
ok("a game that has started is not written down", late and all(r["start"] > r["seen_at"] for r in late if r["type"] == "decision") and WAS not in {r.get("key") for r in late})


def undated(data):
    next(g for g in data["insights"]["games"] if g["home"]["abbr"] == "WAS")["start_utc"] = None


rows, notes = capture(page(change=undated), [], NOW)
ok("a game with no start time cannot be proved pregame: left out, and said", WAS not in {r.get("key") for r in rows} and WAS in notes[1], notes)
try:
    capture({"insights": {}}, [], NOW)
    ok("a page without picks is an error, not an empty day", False)
except ValueError as exc:
    ok("a page without picks is an error, not an empty day", "no picks" in str(exc))

# ---------------------------------------------------------------- 4. the results
day2, day3 = later(days=1), later(days=2)
done = dl.settle(first, answer(), day2)
ok("nine games settle the next morning; tomorrow's and later ones wait", len(done) == 9 and {r["status"] for r in done} == {"final"}
   and not dl.settle(first, answer(), NOW))
rows = first + done
ok("settling twice adds nothing", dl.settle(rows, answer(), day2) == [])
T = by_key(rows)
G = T[WAS]
ok("ATL 22, WAS 21: the winner we named lost, and the pass on it saved a unit, hypothetically",
   G["likely"]["outcome"] == "lost" and G["model"]["outcome"] == "lost" and G["status"] == "NO BET"
   and (G["side"]["outcome"], G["side"]["profit"], G["side"]["code"]) == ("lost", -1.0, "price_too_short"), G["side"])
GB = next(g for g in T.values() if g["home"] == "GB")
ok("GB won: the winner is right, at the price on the page", GB["likely"]["outcome"] == "won"
   and abs(GB["likely"]["profit"] - 100 / 930) < 1e-5, GB["likely"])
ok("a game with no result yet has no outcome", T[STAN]["result"] is None and T[STAN]["status"] is None)
said = dl.report(rows).splitlines()
ok("passes never reach the bets, and are called hypothetical", said[1].startswith("BET 0, NO BET 8, UNAVAILABLE 1") and said[3].startswith("Recommended bets 0: 0 won")
   and said[4].startswith("Passed on (hypothetical) 8: 4 won, 4 lost"), said)
G = T["nfl|2026_15_MIA_GB"]
ok("...and MIA at GB, where the two feeds had DraftKings at different prices, is neither", (G["status"], G["side"]["code"], G["side"]["outcome"], G["likely"]["outcome"])
   == ("UNAVAILABLE", "prices_disagree", None, "won"), G["side"])

# ------------------------------------------------------------------- 5. a bet
BUILT = "2026-12-20T10:09:00Z"
one, _ = capture(page(was=-185), [], NOW, BUILT)
gone, _ = capture(page(was=-240, at=later(hours=2)), one, later(hours=2), "2026-12-20T12:09:00Z")
G = by_key(one + gone + dl.settle(one, answer(), day2))[WAS]
ok("fixture: WAS at -185 is a BET", next(r for r in one if r.get("key") == WAS)["sides"]["home"]["status"] == "BET")
ok("a bet stays a bet, at the price it was shown at, after the page changes its mind",
   (G["status"], G["side"]["american"], G["side"]["profit"], G["last"]["sides"]["home"]["american"]) == ("BET", -185, -1.0, -240), G["side"])
lapsed, _ = capture(page(was=-185), [], NOW, "2026-12-20T10:17:04Z")
G = by_key(lapsed)[WAS]
ok("a bet whose price ran out before the page went up was never offered",
   (G["status"], G["side"]["code"]) == ("UNAVAILABLE", "expired_before_published"), G["status"])


def reconfirmed(data):           # EDIT: the same price, confirmed again at 10:20 UTC
    next(l for l in data["insights"]["bets"]["legs"] if l["side"] == "WAS")["shop"]["expires_at"] = "2026-12-20T10:35:00+00:00"


again = page(was=-185, at=later(minutes=12), change=reconfirmed)
G = by_key(first + capture(again, first, later(minutes=14), "2026-12-20T10:22:00Z")[0])[WAS]
ok("a bet first shown after the primary decision counts too, once", G["status"] == "BET" and G["primary"]["sides"]["home"]["status"] == "NO BET")
middle = first + capture(again, first, later(minutes=14), "2026-12-20T10:22:00Z")[0]
middle += capture(page(was=-240, at=later(hours=2)), middle, later(hours=2), "2026-12-20T12:09:00Z")[0]
G = by_key(middle)[WAS]
ok("...even when neither the first page nor the last one said it", (G["status"], G["side"]["american"], G["versions_seen"]) == ("BET", -185, 3), (G["status"], G["versions_seen"]))
G = by_key(first + capture(again, first, later(minutes=14), "2026-12-20T10:22:00Z")[0])[WAS]
ok("...and the record says how long anyone had", G["side"]["minutes"] == 13 and by_key(one)[WAS]["side"]["minutes"] == 8, G["side"]["minutes"])
ok("...and the next page, with the price confirmed again, is the one that offered it", by_key(
    lapsed + capture(again, lapsed, later(minutes=14), "2026-12-20T10:22:00Z")[0])[WAS]["status"] == "BET")
ends = dl.instant(next(r for r in one if r.get("key") == WAS)["sides"]["home"]["expires_at"])


def at_edge(seconds):
    rows_ = capture(page(was=-185), [], NOW, dl._iso(ends - datetime.timedelta(seconds=seconds)))[0]
    return by_key(rows_)[WAS]["status"]


ok("NO PROOF, NO BET: a price with under a minute left when the server stamped the page may have run out before readers had it",
   (at_edge(59), at_edge(60)) == ("UNAVAILABLE", "BET"), (at_edge(59), at_edge(60)))


def no_expiry(data):
    next(l for l in data["insights"]["bets"]["legs"] if l["side"] == "WAS")["shop"].pop("expires_at")


for what, rows_ in (("when the page went up", capture(page(was=-185), [], NOW, None)[0]),
                    ("when the price ran out", capture(page(was=-185, change=no_expiry), [], NOW, BUILT)[0])):
    G = by_key(rows_ + dl.settle(rows_, answer(), day2))[WAS]
    ok("...nor a page with no record of " + what, (G["status"], G["side"]["code"], G["side"]["outcome"], G["side"]["profit"])
       == ("UNAVAILABLE", "not_proven_shown" if "went up" in what else "price_not_confirmed", None, None), G["side"])

# WHICH PURCHASE AN ANSWER RESTS ON (the second outside review, 2026-12-23). A noon bet on a
# page that still carried the 5 AM stamp was filed as a 5 AM bet.
CHECK = {"id": "nfl|2026-12-20T10:02:55Z", "window": "morning", "trigger": "schedule"}


def stood(rows_, key="home"):
    side = by_key(rows_)[WAS]["pages"][-1]["sides"][key]
    return side["status"], (side["shop"] or {}).get("check"), dl.named(by_key(rows_)[WAS]["pages"][-1], key)


def of_check(stamp_=None, until=None, listed=None):
    """An edit of the page: Washington's price stamped, or running out, at another time, and
    the page's own list of checks."""
    def edit(data):
        for leg in data["insights"]["bets"]["legs"]:
            if leg["side"] == "WAS":
                leg["shop"].update({k: v for k, v in (("captured_at", stamp_), ("expires_at", until)) if v})
        if listed:
            data["insights"]["price_checks"] = {"checks": listed}
    return edit


def listed_as(window, at_="2026-12-20T10:02:55Z"):
    return [{"id": "nfl|" + at_, "sport": "nfl", "window": window, "trigger": "schedule", "captured_at": at_, "expect": {}, "credits": 1, "day": "2026-12-20"}]


ok("EVERY PRICE NAMES THE PAID CHECK IT CAME FROM, by the receipts", stood(one) == ("BET", CHECK, True) and one[0]["schema"] == dl.SCHEMA == 3, stood(one))
no_receipt, _ = capture(page(was=-185), [], NOW, BUILT, paid=())
ok("  with none on file and none on the page nothing names it: the answer stays on record, and belongs to no check", stood(no_receipt) == ("BET", None, False), stood(no_receipt))
ok("  THE PAGE'S OWN LIST IS NOT PROOF, and where both speak the receipts are believed", stood(capture(page(was=-185, change=of_check(listed=listed_as("noon"))), [], NOW, BUILT, paid=())[0]) == ("BET", None, False)
   and stood(capture(page(was=-185, change=of_check(listed=listed_as("noon"))), [], NOW, BUILT)[0]) == ("BET", CHECK, True))
# WHAT THE RECEIPT HAS TO SAY (the third outside review, 2026-12-23). The league and the
# minute used to do, so each of these was a verified bet of that morning.
WAS_ROW = next(i for i, r in enumerate(RECEIPTS) if r["type"] == "snapshot" and r["prices"]["draftkings"]["home"] == -249)


def with_receipt(change, built=BUILT):
    """(the answer, its check, whether it is named) with Washington's own receipt edited."""
    mine = receipts(-185)
    change(mine)
    return stood(capture(page(was=-185), [], NOW, built, paid=mine)[0])


for what, edit_ in (("no price for that game", lambda rows_: rows_.pop(WAS_ROW)),
                    ("another DraftKings price for it", lambda rows_: rows_[WAS_ROW]["prices"]["draftkings"].update(home=-186)),
                    ("no DraftKings price for it", lambda rows_: rows_[WAS_ROW]["prices"].pop("draftkings")),
                    ("another Pinnacle price for it", lambda rows_: rows_[WAS_ROW]["prices"][rows_[WAS_ROW]["reference"]].update(home=-300))):
    ok("  A RECEIPT WITH {} IS NOT ITS PROOF".format(what.upper()), with_receipt(edit_) == ("BET", None, False), with_receipt(edit_))
ok("  nor is one bought after the page went up: a page cannot show what nobody had paid for", with_receipt(lambda rows_: None, "2026-12-20T10:02:54Z")[1:] == (None, False)
   and with_receipt(lambda rows_: None, "2026-12-20T10:02:55Z")[1:] == (CHECK, True), with_receipt(lambda rows_: None, "2026-12-20T10:02:54Z"))
ok("  A PRICE THAT OUTLIVES ITS CHECK CAME FROM ANOTHER ONE, whatever its stamp says", stood(capture(page(was=-185, change=of_check(until="2026-12-20T17:18:00Z")), [], NOW, BUILT)[0])[1:] == (None, False))
ok("  so did one stamped with a check nobody bought", stood(capture(page(was=-185, change=of_check(stamp_="2026-12-20T10:02:54Z")), [], NOW, BUILT)[0])[1:] == (None, False))
named_now = capture(page(was=-185, at=later(minutes=1)), no_receipt, later(minutes=3), "2026-12-20T10:10:30Z")[0]
ok("  the same answer is written down again when its check can be named, and only then", [r["key"] for r in named_now if r["type"] == "decision" and r["key"] == WAS] == [WAS] and stood(no_receipt + named_now) == ("BET", CHECK, True)
   and not [r for r in capture(page(was=-185, at=later(minutes=2)), no_receipt + named_now, later(minutes=4), "2026-12-20T10:11:30Z")[0] if r["type"] == "decision"], [r["key"] for r in named_now])
said_ = [m for code, m in dl.audit(no_receipt, [], NOW) if code == "check_unknown" and m.startswith(WAS)]
ok("  the check of the record lists it, and no other", len(said_) == 2 and "WAS said BET" in " ".join(said_) and not [m for code, m in dl.audit(one, [], NOW) if code == "check_unknown"], said_)
old_row = json.loads(json.dumps(by_key(one)[WAS]["pages"][-1]))
del old_row["sides"]["home"]["shop"]["check"]
ok("  a row from before this was kept had only the morning's to come from", dl.named(old_row, "home") and not dl.named(dict(old_row, sides={"home": dict(old_row["sides"]["home"], shop=None)}), "home"))
ok("a bet confirmed again is not a second decision", capture(again, one, later(minutes=14), "2026-12-20T10:22:00Z")[0] == [])
G = by_key(one + dl.settle(one, answer({WAS: score(24, 20)}), day2))[WAS]
ok("a win pays the price", G["side"]["outcome"] == "won" and abs(G["side"]["profit"] - 100 / 185) < 1e-6)
G = by_key(one + dl.settle(one, answer({WAS: score(20, 20)}), day2))[WAS]
ok("an NFL tie gives the stake back and is not a right pick", (G["side"]["outcome"], G["side"]["profit"], G["likely"]["outcome"]) == ("push", 0.0, "push"))
ok("a college tie, or a final that names no winner, is a bad feed: graded nothing, never a loss",
   dl.profit("home", 1.9, {"status": "final", "winner": "tie", "sport": "cfb"}) == dl.profit("home", 1.9, {"status": "final", "winner": None, "sport": "nfl"}) == (None, None))
bad = dl._result("result", next(r for r in one if r.get("key") == WAS), "final", {"home_score": None, "away_score": None, "result": None}, day2)
ok("...and the audit lists it until it is right", [c for c, _ in dl.audit(one + [bad], [], day2)].count("bad_result") == 1)


def unverified(data):
    for g in data["insights"]["games"]:
        if g["home"]["abbr"] == "WAS":
            g["reliability"] = {"level": "reduced", "reason": "unverified_starter", "why": ["x"]}


rows_, _ = capture(page(was=-185, change=unverified), [], NOW, BUILT)
G = by_key(rows_ + dl.settle(rows_, answer(), day2))[WAS]
ok("UNAVAILABLE IS NOT A BET AND NOT A PASS: no outcome, no units, though the game was played and the winner we named is still graded",
   (G["status"], G["side"]["code"], G["side"]["outcome"], G["side"]["profit"], G["likely"]["outcome"]) == ("UNAVAILABLE", "unverified_starter", None, None, "lost"), G["side"])

# "WINNER UNCLEAR", from the real page of 2026-12-21: JAX's quarterback was
# unverified, and the win model said 47% or 59% for DAL depending on him.
LATE = copy.deepcopy(FX["late"])
for g in LATE["games"]:
    g["factors"] = pc.factors(dict(LATE["entities"][str(g["id"])], caution_notes=g.get("caution_notes")), CONFIG)
when = dl.instant("2026-12-27T10:12:00Z")           # EDIT: read on the morning of the game
late_page = {"generated_at": "2026-12-27T10:05:00+00:00", "insights": {"games": LATE["games"], "bets": {"legs": LATE["legs"]}}}
late_page["insights"]["picks"] = pc.build(late_page, LATE["snapshots"], FX["ledger"], CONFIG, when)
rows_, _ = capture(late_page, [], when, "2026-12-27T10:11:00Z")
J = next(r for r in rows_ if r.get("home") == "DAL")
for home, away in ((27, 20), (20, 27)):
    G = by_key(rows_ + [dl._result("result", J, *score(home, away), later(days=8))])[J["key"]]
    ok("“Winner unclear” is an abstention whoever wins: never right, never wrong ({}–{})".format(away, home),
       G["model"] is None and G["abstained"] == {"model": "unclear"} and G["likely"]["outcome"] in ("won", "lost"), (G["model"], G["abstained"]))

# ------------------------------------------------- 6. called off, moved, missing
off = dl.settle(one, answer({WAS: ["called_off", None]}), day2)
G = by_key(one + off)[WAS]
ok("a game called off voids the bet, it is in no return, and the audit asks for the book's terms", (G["side"]["outcome"], G["side"]["profit"]) == ("void", 0.0)
   and "Recommended bets 1: 0 won, 0 lost, 0 pushed, 1 given back, 0 waiting" in dl.report(one + off).splitlines()
   and [c for c, _ in dl.audit(one + off, [], day2)].count("bet_given_back") == 1, dl.report(one + off))


def tuesday(data):
    next(g for g in data["insights"]["games"] if g["home"]["abbr"] == "WAS")["start_utc"] = "2026-12-22T18:00:00Z"


tue = dl.instant("2026-12-22T11:00:00Z")
# The feed answers for the day it is asked about: nothing on Sunday any more.
only_tuesday = lambda sport, slate, gid: answer({WAS: score(30, 10)})(sport, slate, gid) if slate == "2026-12-22" else None     # noqa: E731


def replayed(before, change=tuesday, up=None):
    """`before`, then Tuesday's page, then Tuesday's result."""
    rows_ = before + capture(page(was=-185 if up else None, at=tue, change=change), before, tue, up)[0]
    return rows_ + dl.settle(rows_, only_tuesday, later(days=3))


ways = [days(replayed(before), WAS) for before in (one + off, one)]
ok("A MOVED GAME, IN EITHER ORDER (called off read first, or the new date first): Sunday's bet is given back, not graded on Tuesday's win",
   all((w["2026-12-20"]["status"], w["2026-12-20"]["side"]["outcome"], w["2026-12-20"]["side"]["profit"]) == ("BET", "void", 0.0) for w in ways),
   [w["2026-12-20"]["side"] for w in ways])
ok("...and Tuesday has its own decision and its own result", all(w["2026-12-22"]["primary"]["slate"] == "2026-12-22"
   and w["2026-12-22"]["likely"]["outcome"] == "won" and (w["2026-12-22"]["status"], w["2026-12-22"]["side"]["code"]) == ("UNAVAILABLE", "no_comparison") for w in ways),
   [w["2026-12-22"]["side"] for w in ways])


def tuesday_bet(data):           # EDIT: the price confirmed again on Tuesday morning
    tuesday(data)
    next(l for l in data["insights"]["bets"]["legs"] if l["side"] == "WAS")["shop"]["expires_at"] = "2026-12-22T11:14:00+00:00"


FXS = copy.deepcopy(FX["morning"]["snapshots"])
next(s for s in FXS if s["prices"]["draftkings"]["home"] == -249)["captured_at"] = "2026-12-22T10:55:00Z"
keep, FX["morning"]["snapshots"] = FX["morning"]["snapshots"], FXS
W = days(replayed(one + off, tuesday_bet, "2026-12-22T11:02:00Z"), WAS)
FX["morning"]["snapshots"] = keep
ok("...and a bet offered again for Tuesday is graded on Tuesday", (W["2026-12-20"]["side"]["outcome"], W["2026-12-22"]["status"], W["2026-12-22"]["side"]["outcome"])
   == ("void", "BET", "won"), (W["2026-12-22"]["status"], W["2026-12-22"]["side"]))
flexed, _ = capture(page(at=later(hours=2), change=tuesday), first, later(hours=2))
ok("a game moved before it was played is waited for on the new day only",
   WAS not in {r["key"] for r in dl.waiting(first + flexed, "2026-12-21")} and WAS in {r["key"] for r in dl.waiting(first + flexed, "2026-12-23")})
shifted = first + [dict(copy.deepcopy(D[STAN]), slate="2026-12-29", start="2026-12-29T20:00:00Z")]
ok("...and one moved before its day came is one game, not two", list(days(shifted, STAN)) == ["2026-12-29"], list(days(shifted, STAN)))
part = first + dl.settle(first, answer({WAS: None}), day2)
ok("a result nobody has is asked for again, and settles when it comes",
   WAS in {r["key"] for r in dl.waiting(part, "2026-12-21")} and [r["key"] for r in dl.settle(part, answer({"cfb|x": None}), day2)] == [WAS])
codes = lambda rows, ledger, when: [c for c, _ in dl.audit(rows, ledger, when)]     # noqa: E731
ok("...and is listed as a problem after two days, for as long as it takes",
   "no_result" not in codes(part, [], day3) and codes(part, [], later(days=3)).count("no_result") >= 1 and "no_result" in codes(part, [], later(days=60)))

# --------------------------------------------------------------- 7. corrections
fixed = dl.settle(rows, answer({WAS: score(23, 22)}), later(days=3))
C = [r for r in fixed if r["type"] == "correction"]
ok("a changed final adds a row that keeps the old one", len(C) == 1 and C[0]["was"] == {"status": "final", "home_score": 21, "away_score": 22, "winner": "away"}
   and C[0]["winner"] == "home" and rows == first + done, fixed)
ok("...the grade follows it, and the audit shows it", by_key(rows + fixed)[WAS]["likely"]["outcome"] == "won" and "corrected" in codes(rows + fixed, [], later(days=3)))
ok("...once", not [r for r in dl.settle(rows + fixed, answer({WAS: score(23, 22)}), later(days=3)) if r["type"] == "correction"])
look = lambda n: [r["key"] for r in dl.settle(rows, answer({WAS: score(23, 22)}), later(days=n)) if r["type"] == "correction"]     # noqa: E731
ok("EVERY DAY FOR A WEEK, so a day of failed runs does not lose it", [look(n) for n in range(1, 9)] == [[WAS]] * 7 + [[]], [look(n) for n in range(1, 9)])
back_on = [r for r in dl.settle(one + off, answer({WAS: score(23, 22)}), later(days=6)) if r["type"] == "correction"]
G = by_key(one + off + back_on)[WAS]
ok("a game called off and then finished the same week is graded after all, and the audit says so in words", len(back_on) == 1 and G["side"]["outcome"] == "won"
   and any(t.endswith("called off is now 22–23") for _, t in dl.audit(one + off + back_on, [], later(days=6))), dl.audit(one + off + back_on, [], later(days=6)))
ok("an unchanged final adds nothing", not [r for r in dl.settle(rows, answer(), later(days=3)) if r["type"] == "correction"])

# ----------------------------------------------------------------- 8. the audit
PICK = {"sport": "nfl", "gamePk": WAS.split("|")[1], "date": "2026-12-20", "observed": {"home_score": 21, "away_score": 22}}
before = [dict(copy.deepcopy(R), key="nfl|earlier", slate="2026-12-19", start="2026-12-19T18:00:00Z", seen_at="2026-12-19T15:00:00Z")]
log = before + rows
ok("a clean day has nothing to report", [c for c in codes(log, [PICK], day2)] == [], dl.audit(log, [PICK], day2))
ok("a score that disagrees with the graded ledger is reported",
   codes(log, [dict(PICK, observed={"home_score": 28, "away_score": 22})], day2) == ["contradiction"])
ok("a graded pick with no decision here is reported", codes(log, [dict(PICK, gamePk="2026_15_XX_YY")], day2) == ["not_logged"])
ok("...but not from before the log began", codes(log, [dict(PICK, gamePk="2026_14_XX_YY", date="2026-12-13")], day2) == [])
ok("a duplicate is reported, a boost ticket's too", codes(log + [copy.deepcopy(R)], [], day2) == ["duplicate"]
   and codes(log + [copy.deepcopy(next(r for r in first if r["type"] == "boost"))], [], day2) == ["duplicate"])
ok("THE RULE RUN AGAIN ON THE ROW SAYS WHAT THE PAGE SAID, for every side of every game", all(
    (a["status"], a["code"], a["why"]) == tuple(r["sides"][k][f] for f in ("status", "code", "why"))
    for r in json.loads(json.dumps(one + rows_)) if r["type"] == "decision" for k in dl.KEYS for a in [dl.replay(r, k)]))
wrong = copy.deepcopy(R)
wrong["sides"]["home"].update(status="BET", code="bet")
ok("...and a row it does not fit is reported", codes(before + [wrong], [], NOW) == ["not_reproduced"], codes(before + [wrong], [], NOW))
ok("a game whose day had no page is reported", codes(before + early + dl.settle(early, answer(), day2), [], day2).count("no_primary") == 9)
ok("a row written after the start is reported", "after_start" in codes(log + [dict(R, primary=False, seen_at=R["start"])], [], day2))

# --------------------------------------------------------------- 9. boost tickets
B = [r for r in first if r["type"] == "boost"]
ok("one answer for each reference promo, marked as a reference", [r["promo_id"] for r in B] == [p for p, _ in boost_log.REFERENCE_PROMOS]
   and {r["basis"] for r in B} == {"reference promo"})
ok("...once a day", not [r for r in capture(page(was=-260, at=later(hours=2)), first, later(hours=2))[0] if r["type"] == "boost"])
twice, _ = capture(page(was=-186, at=later(minutes=2)), first, later(minutes=5), "2026-12-20T10:12:00Z")
ok("...even from a second page whose prices are still good", {r["status"] for r in B} == {"BET"} and not [r for r in twice if r["type"] == "boost"], [r["status"] for r in twice if r["type"] == "boost"])
stale = [dict(r, status="UNAVAILABLE", code="expired_before_published") if r["type"] == "boost" else r for r in first]
ok("...but a page that could not answer does not use up the day", {r["status"] for r in capture(page(was=-186, at=later(minutes=2)), stale, later(minutes=5), "2026-12-20T10:12:00Z")[0]
   if r["type"] == "boost"} == {"BET"})
sides = {(c["sport"], str(c["id"]), c["sides"][k]["abbr"]): c["sides"][k] for c in page()["insights"]["picks"]["cards"] for k in dl.KEYS}
raw = {(l["sport"], str(l["id"]), l["side"]): l for l in FX["morning"]["legs"]}
ok("...each leg at the lowest of three chances, less the allowance", all(
    abs(l["fair"] - (min(sides[k]["market"], raw[k]["shop"]["fair"], raw[k]["fair"]) - pc.ALLOWANCE)) < 1e-9
    for r in B for l in r["legs"] for k in [(l["sport"], l["id"], l["side"])]) and any(r["legs"] for r in B))


def unsure(data):
    for g in data["insights"]["games"]:
        g["reliability"] = {"level": "reduced", "reason": "unverified_starter", "why": ["x"]}


ok("...never a leg from a game with an unverified starter",
   all(r["status"] == "UNAVAILABLE" and r["legs_allowed"] == 0 for r in capture(page(change=unsure), [], NOW)[0] if r["type"] == "boost"))
TK = dl.tickets(rows)
same = {tuple(sorted((l["sport"], l["id"], l["side"]) for l in r["legs"])) for r in B if r["status"] == "BET"}
ok("FIVE PROMOS, TWO DIFFERENT TICKETS, TWO RESULTS: the same legs under four promos are one ticket that names them",
   len(B) == 5 and len(TK) == len(same) == 2 and sorted(len(t["promos"]) for t in TK) == [1, 4], [(t["promos"], t["outcome"]) for t in TK])
ok("a ticket settles from its legs' own games", TK and all(
    t["outcome"] == ("lost" if "lost" in t["leg_outcomes"] else "won" if set(t["leg_outcomes"]) == {"won"} else None) for t in TK), [t["leg_outcomes"] for t in TK])
t = TK[0]
win = first + [dl._result("result", D[l["sport"] + "|" + l["id"]], *score(*((9, 1) if l["side_is_home"] else (1, 9))), day2) for l in t["legs"]]
got = next(x for x in dl.tickets(win) if x["promo_id"] == t["promo_id"])
ok("...a winner pays the boosted price, and what it would have paid without the boost is kept beside it", got["outcome"] == "won"
   and abs(got["profit"] - (t["decimal"] - 1) * (1 + t["promo"]["boost_pct"] / 100)) < 1e-9 and abs(got["unboosted"] - (t["decimal"] - 1)) < 1e-9)
old, _ = capture(page(at=later(hours=2)), [], later(hours=2), "2026-12-20T12:09:00Z")
OB = [r for r in old if r["type"] == "boost"]
ok("A TICKET ON PRICES TWO HOURS OLD IS NO TICKET: the page says UNAVAILABLE and so does the record",
   {(r["status"], r["code"]) for r in OB} == {("UNAVAILABLE", "expired_before_published")} and dl.tickets(old) == [], [(r["status"], r["code"]) for r in OB])
ok("...nor one from a page with no publish time", {r["code"] for r in capture(page(), [], NOW, None)[0] if r["type"] == "boost"} == {"not_proven_shown"})
fresh_again = [r for r in capture(page(), old, later(hours=3), None)[0] if r["type"] == "boost"]
ok("...a second page that cannot answer either adds nothing", fresh_again == [])
moved_leg = [dict(r, slate="2026-12-22", start="2026-12-22T18:00:00Z", primary=False) for r in first if r.get("key") == "{sport}|{id}".format(**t["legs"][0])]
got = next(x for x in dl.tickets(win + moved_leg) if x["promo_id"] == t["promo_id"])
ok("...and one whose leg moved to another day is reduced, like one called off", (got["outcome"], got["profit"]) == ("reduced", None), got["outcome"])
leg = t["legs"][0]
void = [dict(r, status="called_off", winner=None) if r["type"] == "result" and r["id"] == leg["id"] else r for r in win]
got = next(x for x in dl.tickets(void) if x["promo_id"] == t["promo_id"])
ok("...and one with a leg given back is reduced, with no made-up payout", (got["outcome"], got["profit"]) == ("reduced", None))

# ------------------------------------- 10. what the three words mean (2026-12-22)
# EDIT: the first day's rows, as they were written: no `labels`, and NO BET on a
# comparison three hours old (44 sides), or with no other book's price still good
# (34). Built by today's code from the real page, then put back into those words.
NOON = later(hours=3)


def unshopped(data):             # line_shop.attach gives a price this old no comparison
    for l in data["insights"]["bets"]["legs"]:
        l.pop("shop", None)


old_rows, _ = capture(page(at=NOON, change=unshopped), [], NOON, dl._iso(NOON))
old_rows = [r for r in old_rows if r["type"] == "decision"]
for r in old_rows:
    r["schema"], r["versions"] = 1, {k: v for k, v in r["versions"].items() if k != "labels"}
    for s in r["sides"].values():
        s.update(s.pop("then", None) or {"status": "NO BET", "code": "no_second_book"})
        s.pop("at", None)
five = [{"type": "boost", "schema": 1, "slate": "2026-12-20", "promo_id": p, "promo": m, "status": "NO BET", "code": "no_ticket_worth_it", "legs_allowed": 0,
         "legs": [], "versions": dict(old_rows[0]["versions"])} for p, m in boost_log.REFERENCE_PROMOS]
kept = copy.deepcopy(old_rows + five)
BAD = dl.misread(old_rows + five)
ok("THE FIRST DAY'S PASSES WERE NEVER CHECKED: every one is listed, with the word printed and the word it should have been",
   len(BAD) == 24 + 5 and {x[2:4] for x in BAD} == {("NO BET", "UNAVAILABLE")} and {x[4] for x in BAD} == {"comparison_expired", "no_second_book", "legs_unverified"},
   (len(BAD), {x[2:] for x in BAD}))
was = dl.games(old_rows + dl.settle(old_rows, answer(), day2))
ok("...none counts as a pass, none has a hypothetical result, and the winners named that day are still graded",
   {g["status"] for g in was if g["primary"]} == {"UNAVAILABLE"} and all(g["side"]["outcome"] is None and g["side"]["profit"] is None for g in was if g["primary"])
   and sum(g["likely"]["outcome"] in ("won", "lost") for g in was if g["likely"]) == 9)
ok("...the rows are read, never changed", old_rows + five == kept)
apart = copy.deepcopy(D[WAS])
apart["sides"]["home"]["shop"]["draftkings"] = -240       # EDIT: the comparison was made with another DraftKings price
ok("...nor does a pass count when the books were compared with a price that has since moved", dl.shown(D[WAS], "home") == "NO BET"
   and dl.reading(apart, "home") == ("UNAVAILABLE", "price_not_confirmed"), dl.reading(apart, "home"))
ok("...the audit asks an old row only for its bets", codes(old_rows, [], NOON) == [], codes(old_rows, [], NOON))
wrong = copy.deepcopy(old_rows[0])
wrong["sides"]["home"].update(status="BET", code="bet")
ok("...and does ask for those", codes([wrong], [], NOON) == ["not_reproduced"])
ok("today's own rows are none of them misread, on time or late", dl.misread(first) == [] and dl.misread(capture(page(at=NOON, change=unshopped), [], NOON, dl._iso(NOON))[0]) == [])

LATE_UP, _ = capture(page(), [], NOW, "2026-12-20T10:17:04Z")
ok("A PASS NEEDS THE SAME PROOF AS A BET: one whose prices ran out before the page went up is UNAVAILABLE",
   by_key(LATE_UP)[WAS]["status"] == "UNAVAILABLE" and by_key(LATE_UP)[WAS]["side"]["code"] == "expired_before_published" and by_key(first)[WAS]["status"] == "NO BET")
later_page = {r["key"]: r for r in capture(page(at=NOON, change=unshopped), [], NOON, dl._iso(NOON))[0] if r["type"] == "decision"}
H = later_page[WAS]["sides"]["home"]
ok("three hours on the page cannot answer, and says what it said when it could",
   (H["status"], H["code"], H["then"]["status"], H["then"]["code"], H["then"]["at"]) == ("UNAVAILABLE", "comparison_expired", "NO BET", "price_too_short", "2026-12-20T10:02:55Z"), H)
ok("...prices running out is not a new decision, so nothing is logged for it", capture(page(at=NOON, change=unshopped), first, NOON, dl._iso(NOON))[0] == [])
ok("...but prices checked again are: an answer is logged once it is verified", {r["key"] for r in capture(page(), LATE_UP, later(minutes=5), "2026-12-20T10:11:40Z")[0]
   if r["type"] == "decision"} == {r["key"] for r in first if r["type"] == "decision" and any(dl.shown(r, k) == "NO BET" for k in dl.KEYS)})
push = NOW - datetime.timedelta(minutes=6)       # a deploy at 5:02, just before the price check
snaps_, FX["morning"]["snapshots"] = FX["morning"]["snapshots"], []
blind, _ = capture(page(at=push, change=unshopped), [], push, dl._iso(push))
FX["morning"]["snapshots"] = snaps_
both = blind + capture(page(), blind, NOW, "2026-12-20T10:11:40Z")[0]
G = by_key(both)[WAS]
ok("a page between 5 AM and the price check does not use up the day: the first answer with current prices is the pass",
   by_key(blind)[WAS]["status"] == "UNAVAILABLE" and G["primary"] is not G["basis"] and (G["status"], G["side"]["code"]) == ("NO BET", "price_too_short"), (G["status"], G["side"]["code"]))
ok("...and yesterday's answer about today's game is not one", all(g["status"] is None for g in dl.games(early)))

# BOOSTS, by the same three words. The board of 2026-12-20, five reference promos.
def tickets_on(change=None, at=NOW, up="2026-12-20T10:11:40Z"):
    return {r["promo_id"]: r for r in capture(page(at=at, change=change), [], at, up)[0] if r["type"] == "boost"}


def board(data):
    return data["insights"]["bets"]


def dear(data):                  # EDIT: every price so short that no ticket is worth it, checked or not
    for l in board(data)["legs"]:
        l["fair"], l["shop"] = .02, dict(l["shop"] or {}, fair=.02) if l.get("shop") else None


def dear_and_dark(data):         # EDIT: the same, with one game's prices missing
    dear(data)
    board(data)["legs"] = [l for l in board(data)["legs"] if l["side"] not in ("WAS", "ATL") or l["sport"] != "nfl"]


def two_games(data):             # EDIT: two games that day, and three legs wanted
    keep = [g["id"] for g in data["insights"]["games"]][:2]
    data["insights"]["games"] = [g for g in data["insights"]["games"] if g["id"] in keep]


said_ = {name: {(r["status"], r["code"]) for r in tickets_on(change).values()} for name, change in
         (("whole", None), ("unchecked", unshopped), ("dear", dear), ("dark", dear_and_dark))}
ok("a boost ticket of checked legs worth its stake: BET", said_["whole"] == {("BET", "bet")}, said_["whole"])
ok("NO CHECKED LEGS IS NOT NO BET: five promos were called that on 2026-12-22 with no leg allowed at all", said_["unchecked"] == {("UNAVAILABLE", "legs_unverified")}
   and all(r["legs_allowed"] == 0 and r["legs_unverified"] > 0 for r in tickets_on(unshopped).values()), said_["unchecked"])
ok("nothing worth its stake even at the unchecked legs' best: NO BET", said_["dear"] == {("NO BET", "no_ticket_worth_it")}, said_["dear"])
ok("...unless a game that day has no price to read at all", said_["dark"] == {("UNAVAILABLE", "legs_unverified")}, said_["dark"])
ok("...or the prices themselves have run out", {(r["status"], r["code"]) for r in tickets_on(dear, NOON, dl._iso(NOON)).values()} == {("UNAVAILABLE", "legs_unverified")})


# THE REVIEWER'S PASS PAGE (2026-12-22), as they wrote it: every comparison gone but
# three clubs', and what is left priced six points too short. Two promos could still
# be saved by a leg nobody checked and three could not. Every ticket is tried here
# without the site's own search, so the two cannot share a mistake.
def their_page(strip):
    def change(data):
        for l in board(data)["legs"]:
            if strip and l["side"] not in ("ATL", "NYG", "CIN"):
                l.pop("shop", None)
            if l.get("shop"):
                l["shop"]["fair"] = l["fair"] - .06
    return change


def most_possible(data, promo):
    """The best any ticket could be worth: a checked leg at the lowest of its
    chances, an unchecked one at the book's own, each less the allowance."""
    cards_, legs = {(c["sport"], str(c["id"])): c for c in data["insights"]["picks"]["cards"]}, []
    for l in board(data)["legs"]:
        card = cards_[l["sport"], str(l["id"])]
        if dl._day(dl.instant(card["start_utc"])) != "2026-12-20" or not promo.get("leg_floor_american", -10**9) <= l["american"] <= 100:
            continue
        side = next(x for x in card["sides"].values() if x["abbr"] == l["side"])
        chance = min([l["fair"]] + ([l["shop"]["fair"], side["market"]] if l.get("shop") else []))
        legs.append((card["id"], 1 + (l["american"] / 100 if l["american"] > 0 else 100 / -l["american"]), chance - data["insights"]["picks"]["allowance"]))
    best = -1
    for size in range(promo["min_legs"], len(legs) + 1):
        for t in itertools.combinations(legs, size):
            pays, chance = math.prod(x[1] for x in t), math.prod(x[2] for x in t)
            if len({x[0] for x in t}) == size and pays - 1 >= promo["min_total_american"] / 100 - 1e-9:
                best = max(best, chance * (1 + (pays - 1) * (1 + promo["boost_pct"] / 100)) - 1)
    return best


for label, strip, want in (("NO BET WITH LEGS UNCHECKED ONLY WHERE NONE OF THEM COULD SAVE A TICKET", True, ["NO BET"] * 3 + ["UNAVAILABLE"] * 2),
                           ("...and with every leg checked and too short, NO BET throughout", False, ["NO BET"] * 5)):
    said__, most = tickets_on(their_page(strip)), {p: most_possible(page(change=their_page(strip)), m) for p, m in boost_log.REFERENCE_PROMOS}
    ok(label, sorted(r["status"] for r in said__.values()) == want and all((most[p] > 0) == (r["status"] == "UNAVAILABLE") for p, r in said__.items()), most)
    raw_ = list(said__.values())
    ok("...no ticket is graded from it, as nobody was told to take one", dl.tickets(raw_ + dl.settle(raw_, answer(), day2)) == [])
few = tickets_on(two_games)
ok("two games cannot fill three legs, whatever the prices: NO BET for the 3-leg promos and not for the 2-leg one",
   {p: r["code"] for p, r in few.items()} == {p: "too_few_games" if m["min_legs"] > 2 else few["b50-2leg-100"]["code"] for p, m in boost_log.REFERENCE_PROMOS}
   and few["b50-2leg-100"]["code"] != "too_few_games", {p: r["code"] for p, r in few.items()})
short = tickets_on(lambda d: [l["shop"].update(expires_at="2026-12-20T10:12:00+00:00") for l in board(d)["legs"] if l.get("shop")])
ok("a ticket lasts as long as its first leg's comparison, not only its own price", {(r["status"], r["code"], r["expires_at"]) for r in short.values()}
   == {("UNAVAILABLE", "expired_before_published", "2026-12-20T10:12:00Z")}, {(r["status"], r["expires_at"]) for r in short.values()})
none_yet = [dict(r, status="UNAVAILABLE", code="legs_unverified", legs=[]) if r["type"] == "boost" else r for r in first]
ok("a day that began unable to say is answered by the next page that can, NO BET included", {r["status"] for r in capture(page(change=dear, at=later(minutes=2)), none_yet,
   later(minutes=5), "2026-12-20T10:12:00Z")[0] if r["type"] == "boost"} == {"NO BET"})

# NO BET IS A PROOF, NOT AN EMPTY SEARCH (2026-12-30). make_fixture._boost_proofs puts these
# made-up boards through the real code, and run.js holds the page to the same answers.
PROOFS = make_fixture._boost_proofs()
said_ = {c["name"]: (tuple(c["python"]) + (c["legs"],)) for c in PROOFS["cases"] if "python" in c}
NO, OUT, FEW, MANY, LOST, OPEN = (("NO BET", "no_ticket_worth_it", 0), ("BET", "bet", 5), ("NO BET", "too_few_games", 0),
                                 ("UNAVAILABLE", "not_all_tried", 0), ("UNAVAILABLE", "league_failed", 0), ("UNAVAILABLE", "legs_unverified", 0))
for why, want in (
        ("THE SAME FIVE-LEG TICKET IS NOT A BET AT 3 TO 5 LEGS AND A PASS AT 2 TO 5", {"2 to 5 legs": MANY, "3 to 5 legs": OUT, "2 to 4 legs": NO, "2 legs, no most": MANY}),
        ("ONE MORE GAME DOES NOT TURN A BET INTO A PASS, and a pass is still given where it is proven", {"46 games": OUT, "47 games": MANY, "47 games, a boost nothing is worth": NO}),
        ("A LEAGUE THAT DID NOT LOAD IS NOT A LEAGUE WITH NO GAMES", {"a league missing, nothing here": LOST, "a league missing, too few here": LOST, "a league missing, nothing here worth it": LOST}),
        ("...and takes no BET away from the games that did", {"a league missing, the games here worth it": OUT}),
        ("too few games is still NO BET when every league loaded", {"too few": FEW, "no games": FEW}),
        ("A COMPARISON THAT RAN OUT FIVE SECONDS AGO PROVES NOTHING: as if it were not there", {"the comparison current": NO, "the comparison out five seconds": OPEN, "no comparison": OPEN}),
        ("a leg nobody checked, or a game with no price, is still the reason given when it is the reason", {"one leg of five checked": OPEN, "nothing worth it, one game with no price": OPEN, "nothing worth it": NO})):
    ok(why, {k: said_[k] for k in want} == want, {k: said_[k] for k in want})
steps, parlay_boost.POSSIBLE_STEPS = parlay_boost.POSSIBLE_STEPS, 1
try:
    cut = {c["name"]: tuple(c.get("python") or ()) for c in make_fixture._boost_proofs()["cases"]}
finally:
    parlay_boost.POSSIBLE_STEPS = steps
ok("A CHECK THAT RAN OUT OF STEPS IS NOT A PASS, and a BET does not wait for one", cut["nothing worth it"] == ("UNAVAILABLE", "not_all_tried")
   and cut["3 to 5 legs"] == ("BET", "bet") and ("NO BET", "no_ticket_worth_it") not in {v for k, v in cut.items() if "47" in k or k == "nothing worth it"}, cut)

# ------------------------------------------------------- 11. the files and the feeds
with tempfile.TemporaryDirectory() as tmp:
    dl.append(first, NOW, tmp)
    path = os.path.join(tmp, "2026-12.jsonl")
    with open(path, "rb") as fh:
        old = fh.read()
    dl.append(done, day2, tmp)
    dl.append(moved, dl.instant("2027-01-01T03:00:00Z"), tmp)
    with open(path, "rb") as fh:
        ok("the file only grows, one a month", fh.read().startswith(old) and sorted(os.listdir(tmp)) == ["2026-12.jsonl", "2027-01.jsonl"])
    ok("...and reads back as it was written", dl.load(tmp) == json.loads(json.dumps(first + done + moved)))


def broken(session, config, slate):
    raise OSError("feed down")


real, said = signal_report.SPORT_ADAPTERS, []
signal_report.SPORT_ADAPTERS = {
    "nfl": dict(real["nfl"], fetch_slate=broken),
    "nba": dict(real["nba"], fetch_slate=lambda s, c, d: {k.split("|")[1]: v for k, v in FINAL.items() if k.startswith("nba") and v},
                is_called_off=lambda e: False, observed_facts=lambda e: e[1])}
try:
    read = dl.reader(None, {}, said)
    got = dl.settle([r for r in first if r["sport" if "sport" in r else "type"] in ("nfl", "nba")], read, day2)
finally:
    signal_report.SPORT_ADAPTERS = real
ok("one league's outage settles the others, is said once, and leaves its games open",
   {r["sport"] for r in got} == {"nba"} and len(got) == 3 and len(said) == 1 and "nfl" in said[0], said)


class Page:
    headers = {"Last-Modified": "Sun, 20 Dec 2026 10:11:40 GMT"}

    def get(self, url, params, timeout):
        self.asked = (url, params)
        return self

    def raise_for_status(self):
        pass

    def json(self):
        return {"x": 1}


P = Page()
ok("the page is read past its cache, with the moment it went up",
   dl.fetch(P, NOW) == ({"x": 1}, "2026-12-20T10:11:40Z") and P.asked[1]["t"] == int(NOW.timestamp()))

# test_learning_report imports this module for its rows, so the verdict is only
# printed when it is run itself.
if __name__ == "__main__":
    print("\ndecision log: {} checks pass".format(_passed) if not _failed else "\n{} FAILED: {}".format(len(_failed), "; ".join(_failed)))
    sys.exit(1 if _failed else 0)
