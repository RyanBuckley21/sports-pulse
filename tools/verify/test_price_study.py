"""Regression tests for the 30-day price availability study (price_study.py).

Run: python3 -m tools.verify.test_price_study   (from the repo root)

WHY THIS IS PINNED. A study goes wrong quietly, by answering a question nobody asked:

  1. THE PLAN AND ITS ARITHMETIC ARE FIXED BEFORE THE FIRST CHECK. Change either and
     nothing more is bought and no result is read out.
  2. A DAY COUNTS WHOLE OR NOT AT ALL, and 30 of them count.
  3. ONE RECOMMENDATION IS ONE BET, at the window that made it first, at that price.
  4. MORNING-ONLY AGAINST ALL THREE, ON THE SAME GAMES.
  5. WHAT THE OWNER ASKED FOR IS IN NO COMPARISON.
  6. NO VERDICT EARLY, THREE BETS ARE A REVIEW, AND NO RESULT SAYS "PROFIT".

The day is the real Sunday of 2026-12-20 (tools/verify/price_day.py). Its closing prices
are set here by hand, and so are the 30-day totals the verdict is asked about: both are
said where they are used. Nothing under data/ is read but the registration itself, which
is written once and by hand.

SABOTAGE: see tools/verify/README.md, "The price availability study".
"""

import contextlib
import datetime
import io
import os
import tempfile

import decision_log as dl
import learning_report as lr
import prediction_cards
import price_checks as pc
import price_study as ps
from tools.verify.price_day import CAUGHT, GAME, LAG, OFF, OKC, ON, Day, at, begun, stamp

_passed, _failed = 0, []


def ok(name, cond, detail=""):
    global _passed
    if cond:
        _passed += 1
        print("ok   " + name)
    else:
        _failed.append(name)
        print("FAIL " + name + (" -- {}".format(detail) if detail != "" else ""))


PLAN = ps.load_plan()
STUDY = begun()
SPAN = ps.days(STUDY)

# ------------------------------------------------------------- 1. fixed beforehand
filed = ps.load()
OVER = os.path.exists(os.path.join(ps.ROOT, "reports", "price-checks", "final.md"))
ok("the study is registered, and what is registered is what is here, until its last report is written",
   [r["type"] for r in filed][:1] == ["registration"] and (OVER or ps.broken(filed) is None),
   "{}. If it has not begun, file it again: python3 price_study.py --register".format(ps.broken(filed)))
ok("  before any later check: switched off as shipped, so none can have been bought", OFF["line_shop"]["extra_checks"]["active"] is False)
now = at(9, day=22)
reg = ps.register([], now)
ok("the row holds the plan, both digests and the time", (reg["id"], reg["plan"], reg["written_at"]) == ("price-checks", PLAN, stamp(now)) and reg["fingerprint"] != reg["method"])


def refused(filed):
    try:
        return not ps.register(filed, now)
    except ValueError:
        return True


late = [dict(reg, method="as it was"), ps.begin([reg], now)]
ok("  it is filed once; before the first day a correction is another row, and the study runs under that one",
   refused([reg]) and ps.register([dict(reg, method="as it was")], now) == reg and ps.broken([dict(reg, method="as it was"), reg]) is None and "code that measures" in ps.broken([reg, dict(reg, method="x")]))
ok("  and from the first day there is no other", refused(late) and refused([reg, late[1]]))
ok("the plan says what each result leads to, and what it cannot show", PLAN["days"] == 30 and PLAN["review_at"] == 3 and PLAN["coverage"] == 0.8 and len(PLAN["decide"]) == 4
   and "Nothing here can establish a profit or justify a subscription" in PLAN["not_shown"])
ok("  and its windows are the ones that are checked", PLAN["windows"] == pc.settings(ON)["windows"] and PLAN["sports"] == ["nba", "nfl", "cfb"])
other = dict(reg, plan=dict(PLAN, review_at=1))
ok("a changed plan suspends it, whichever copy was changed", "plan changed" in ps.broken([other]) and "plan changed" in ps.broken([dict(other, fingerprint=ps.fingerprint(other["plan"]))]))


def compared(tab, known, looks, shut, span, until):
    return []


real, ps.compared = ps.compared, compared
changed_code = ps.broken([reg])
ps.compared = real
ok("  so does changed arithmetic, and putting it back lifts it", "code that measures" in (changed_code or "") and ps.broken([reg]) is None, changed_code)
was = prediction_cards.PRODUCTION
prediction_cards.PRODUCTION = {k: (v + 0.01 if isinstance(v, float) else v) for k, v in was.items()}
moved = ps.broken([reg])
prediction_cards.PRODUCTION = was
ok("  and a changed betting margin: that would be another rule's study", "code that measures" in (moved or ""), moved)


def spoken(a):
    """One comment."""
    # And another.
    return a + 1    # and a third


one = ps._source(spoken)
ok("  a comment may be corrected without ending it", "comment" not in one and one == "def spoken(a):\n    return a + 1", one)
kept = (ps.load, pc.settings, pc._now)
ps.load, pc.settings, pc._now = lambda: [dict(reg, method="x"), STUDY[1]], lambda config: {"active": True, "windows": PLAN["windows"]}, lambda: at(12, 3)
heard = io.StringIO()
with contextlib.redirect_stdout(heard):
    stopped = [pc.main(["--due", "--trigger", t]) for t in ("schedule", "manual")] + [pc.main(["--check"])]
ps.load, pc.settings, pc._now = kept
ok("no check is bought while it is suspended, on a schedule or by hand, and the run is an error", stopped == [1, 1, 1] and heard.getvalue().count("::error title=Price checks stopped::the code that measures") == 3, heard.getvalue())

# ----------------------------------------------------------------- 2. whole days
row = ps.begin([reg], at(12, 3, day=23))
ok("it counts from the day after it is switched on, for 30 days", (row["from"], row["to"]) == ("2026-12-24", "2027-01-22") and ps.begin([reg, row], now) is None and ps.begin([], now) is None, row)
ok("  by the Eastern date: 11 PM in New York is not tomorrow", ps.begin([reg], at(23, 0, day=23))["from"] == "2026-12-24")
ok("a check counts from the first day to the last, and only once its day is over",
   [ps._in(d, SPAN, "2027-03-01") for d in ("2026-12-19", "2026-12-20", "2027-01-18", "2027-01-19")] == [False, True, True, False] and not ps._in("2026-12-21", SPAN, "2026-12-20"))

# ---------------------------------------------------------------- 3 and 4. one Sunday
CAR, NYG = "2026_15_CIN_CAR", "2026_15_CLE_NYG"
# Three real games DraftKings has not caught up on at noon, each (home, away) at the other nine.
THREE = dict(LAG, **{CAR: {"others": (190, -230)}, NYG: {"others": (-200, 165)}})
# Closing chances (home, away), set by hand: OKC closed at 58%, Carolina and New York as at the other books.
SHUT = {("nba", OKC): (.42, .58), ("nba", "401910150"): (.29, .71), ("nba", "401910153"): (.83, .17), ("nfl", "2026-12-20", "WAS"): (.69, .31),
        ("nfl", "2026-12-20", "CAR"): (.33, .67), ("nfl", "2026-12-20", "NYG"): (.64, .36), ("nfl", "2026-12-20", "LV"): (.28, .72)}


def sunday(*checks, **kw):
    day = Day(STUDY)
    for when, moves, trigger in checks:
        day.check(when, moves, trigger=trigger)
    day.settle()
    return day


def figures(day, until="2026-12-20", shut=SHUT, followed=(), span=SPAN):
    known = {(c["sport"], c["captured_at"]): c for c in pc.checks(day.morning, day.extra)}
    looks = {r["check"]: r for r in day.decisions if r["type"] == "look"}
    tab = dl.games(day.decisions)
    games = ps.compared(tab, known, looks, shut, span, until)
    return (games, ps.window_rows(tab, known, looks, games, day.extra, list(followed), shut, PLAN, span, until),
            ps.quality(known, [r for r in day.morning + day.extra if r["type"] == "snapshot"], shut, span, until), ps.asked_for(tab, known, list(followed), shut, games, span, until))


def text(day, until="2026-12-20", followed=(), study=STUDY):
    keep = ps.broken
    ps.broken = lambda filed: None
    out = ps.build(day.decisions, day.morning, day.extra, list(followed), SHUT, study, until)
    ps.broken = keep
    return out


full = sunday((at(5, 5), {}, "schedule"), (at(12, 3), LAG, "schedule"), (at(18, 3), CAUGHT, "schedule"))
games, windows, better, asked = figures(full)
bet = next(g for g in games if g["key"] == GAME)
ok("BETWEEN TWO NO BETS: one bet, noon's, which the morning missed", (bet["old"], bet["new"]["window"], bet["new"]["american"], bet["said"], bet["same"]) == (None, "noon", -112, "NO BET", True), bet)
ok("  worth 9.8% at the close it is graded against, and won", round(bet["new"]["close"], 3) == 0.098 and bet["new"]["outcome"] == "won" and round(bet["new"]["profit"], 3) == .893)
ok("  6 PM found nothing of its own, and passed", windows["nba", "evening"]["bets"] == [] and windows["nba", "evening"]["said"]["NO BET"] == 1)
again = sunday((at(5, 5), {}, "schedule"), (at(12, 3), LAG, "schedule"), (at(18, 3), LAG, "schedule"))
g2, w2, _, _ = figures(again)
ok("THE SAME BET SHOWN AT NOON AND AT 6 PM is noon's and is counted once, though both checks said it", [len(w2["nba", w]["bets"]) for w in ("morning", "noon", "evening")] == [0, 1, 0]
   and [w2["nba", w]["said"]["BET"] for w in ("morning", "noon", "evening")] == [0, 1, 1])
early = sunday((at(5, 5), LAG, "schedule"), (at(12, 3), LAG, "schedule"), (at(18, 3), CAUGHT, "schedule"))
g3, w3, _, _ = figures(early)
one = next(g for g in g3 if g["key"] == GAME)
ok("a bet the morning made too is the same bet in both strategies, and was not missed", one["old"] == one["new"] and one["old"]["window"] == "morning" and w3["nba", "noon"]["missed"] == [])
late = sunday((at(12, 3), LAG, "schedule"), (at(5, 5, day=21), {}, "schedule"))
ok("a game no morning check had priced is not one of the games both could see", [g["same"] for g in figures(late)[0] if g["key"] == GAME] == [False])
ok("the days, the checks, the credits and the record are counted for each league and window",
   {k: (w["days"], w["answered"], w["bought"], w["recorded"], w["credits"]) for k, w in windows.items() if k[0] != "nfl"} == {
       ("nba", "morning"): (1, 1, 1, 1, 1), ("nba", "noon"): (1, 1, 1, 1, 1), ("nba", "evening"): (1, 1, 1, 1, 1),
       ("cfb", "morning"): (1, 1, 1, 1, 1), ("cfb", "noon"): (1, 1, 0, 0, 0), ("cfb", "evening"): (1, 1, 0, 0, 0)}, windows)
ok("  a day passed over for want of a game was answered, at no cost", windows["nfl", "evening"]["answered"] == 1 and windows["nfl", "evening"]["credits"] == 0)
# Stanford at Oregon State, Wednesday the 23rd: one game on the board for several days.
ORST, TXST = "401915245", "401874408"
WED = {ORST: {"others": (-170, 145)}}
MON = {ORST: WED[ORST], TXST: {"others": (-185, 155), "draftkings": (-180, 150)}}      # Monday's bowl, brought into range so that noon buys college
week = Day(STUDY)
week.check(at(5, 5), WED), week.check(at(5, 5, day=21), WED)
bets = [ps.offers(next(g for g in dl.games(week.decisions) if g["key"] == "cfb|" + ORST), {("cfb", c["captured_at"]): c for c in pc.checks(week.morning, week.extra)},
                  (datetime.date(2026, 12, first), datetime.date(2027, 1, 19)), "2026-12-31") for first in (20, 21)]
ok("a bet first made before the study began is not one of its bets, however often it is shown again", [len(b) for b in bets] == [2, 0], [len(b) for b in bets])
mon = Day(STUDY)
mon.check(at(5, 5, day=21)), mon.check(at(12, 3, day=21), MON), mon.check(at(5, 5, day=22), WED)
g4, w4, _, _ = figures(mon, until="2026-12-22")
wed = next(g for g in g4 if g["key"] == "cfb|" + ORST)
ok("  and one noon made on Monday and 5 AM made on Tuesday, before Wednesday's game, was found earlier and was not missed",
   (wed["new"]["at"][:13], wed["old"]["at"][:13]) == ("2026-12-21T17", "2026-12-22T10") and len(w4["cfb", "noon"]["bets"]) == 1 and w4["cfb", "noon"]["missed"] == [], wed)
blind = Day(STUDY)
blind.check(at(5, 5)), blind.check(at(12, 3), LAG, record=False), blind.check(at(18, 3), CAUGHT)
_, wb, _, _ = figures(blind)
ok("a check the recorder never read is bought, not on record, and its games are 'unrecorded', never a pass",
   (wb["nba", "noon"]["bought"], wb["nba", "noon"]["recorded"], wb["nba", "noon"]["said"]["unrecorded"], wb["nba", "noon"]["said"]["NO BET"]) == (1, 0, 3, 0), wb["nba", "noon"])
mine = [i for i in better if i["sport"] == "nba"]
ok("THE PRICE ON EVERY GAME: the same game at 5 AM and at each later check, bet or not", {i["window"] for i in better} == {"noon", "evening"} and all(i["day"] == "2026-12-20" for i in better)
   and len(mine) == 2 and len([i for i in better if i["sport"] == "nfl"]) == 3, better)
gone = next(i for i in mine if i["window"] == "evening")
ok("  at 6 PM, with DraftKings caught up, OKC at -150 was worth less than nothing", gone["later"] < 0 < next(i for i in mine if i["window"] == "noon")["later"], gone)

# ------------------------------------------------------------ 5. what the owner asked
hand = sunday((at(5, 5), {}, "schedule"), (at(10, 0), LAG, "manual"), (at(12, 3), LAG, "schedule"), (at(18, 3), CAUGHT, "schedule"))
gh, wh, bh, ah = figures(hand)
ok("A BET ONLY THE OWNER'S CHECK FOUND FIRST is in their table, and noon still gets its own",
   (len(ah["nba"]["bets"]), ah["nba"]["also"], ah["nba"]["bets"][0]["at"]) == (1, 1, "2026-12-20T15:02:00Z") and [b["at"] for b in wh["nba", "noon"]["bets"]] == ["2026-12-20T17:05:00Z"], ah)
ok("  its credits are in no window", sum(w["credits"] for w in wh.values()) == sum(w["credits"] for w in windows.values()) and ah["nba"]["credits"] + ah["nfl"]["credits"] == 2)
ok("  nor its prices in the comparison of prices", bh == better)
alone = sunday((at(5, 5), {}, "schedule"), (at(14, 0), LAG, "manual"), (at(18, 3), CAUGHT, "schedule"))
ga, wa, _, aa = figures(alone)
ok("  and one no scheduled check saw is in neither strategy", next(g for g in ga if g["key"] == GAME)["new"] is None and (len(aa["nba"]["bets"]), aa["nba"]["also"]) == (1, 0))

# --------------------------------------------------------------- how long it lasted
name = bet["new"]["bet"]
ends = [{"bet": name, "ended": None, "held": 2.0, "minutes": 2}, {"bet": name, "ended": "worse", "held": 14.0, "minutes": 16}]
ok("how long the price lasted comes from the row that ended it", ps._lasted([bet["new"]], ends) == "14 min or more, 1 followed, 0 still good at the end" and ps._lasted([bet["new"]], []) == "—")
ok("  and the follower and the study name a bet alike", pc.to_follow(full.decisions, [], at(12, 7))[0]["bet"] == name)

# --------------------------------------------------------------------- 6. the verdict
three = sunday((at(5, 5), {}, "schedule"), (at(12, 3), THREE, "schedule"), (at(18, 3), CAUGHT, "schedule"))
g3, w3, b3, _ = figures(three)
added = [g for g in g3 if g["new"] and not g["old"]]
ok("three bets on the first day", sorted((g["new"]["side"], g["new"]["american"]) for g in added) == [("CAR", 144), ("NYG", -147), ("OKC", -112)] or len(added) == 3, [(g["new"]["side"], g["new"]["american"]) for g in added])
state, words = ps.verdict(w3, g3, b3, PLAN, SPAN, "2026-12-20")
ok("THE THIRD ADDED BET ASKS FOR A REVIEW ON THE DAY IT COMES, and says it shows no profit", state == "REVIEW REQUESTED" and "does not show a profit and does not justify a subscription" in words, state)
ok("  with one there is no verdict before the last day", ps.verdict(windows, games, better, PLAN, SPAN, "2026-12-20")[0] == "UNDER WAY" and ps.verdict(windows, games, better, PLAN, SPAN, "2027-01-17")[0] == "UNDER WAY")


# Thirty days of totals, by hand: the verdict reads only these.
def month(answered=30, recorded=None, bought=20):
    return {(s, w): {"days": 30, "answered": answered, "bought": bought, "recorded": bought if recorded is None else recorded, "credits": 20}
            for s in PLAN["sports"] for w in ("morning", "noon", "evening")}


def found(n, close=.03, old=None, window="noon"):
    return [{"new": {"window": window, "close": close, "day": "2027-01-02"}, "old": old, "same": True} for _ in range(n)]


def said(windows, games, better=()):
    return ps.verdict(windows, games, list(better), PLAN, SPAN, "2027-01-18")


ok("on the last day: too few checks made or kept is not a fair test, whatever was found",
   said(month(answered=23), found(9))[0] == said(month(recorded=13), found(9))[0] == "NOT A FAIR TEST: STOP" and said(month(answered=24), found(9))[0] == "OWNER'S REVIEW")
few = said(month(), found(2))
ok("  fewer than three added: stop, and it says so in so many words", few[0] == "NO MEANINGFUL IMPROVEMENT: STOP" and "I recommend against continuing" in few[1] and "120 credits" in few[1], few)
ok("  a bet the morning made as well, or made alone, was not added", said(month(), found(5, old={"close": .03}) + found(5, window="morning"))[0] == "NO MEANINGFUL IMPROVEMENT: STOP")
busy = said(month(), found(12, close=-.01))
ok("  many added and worth nothing at the close: more activity, not better decisions", busy[0] == "MORE ACTIVITY, NOT BETTER DECISIONS: STOP" and "recommend against continuing" in busy[1], busy)
ok("  exactly nothing, or never known, is not better either", said(month(), found(12, close=0.0))[0] == said(month(), found(12, close=None))[0] == busy[0])
good = said(month(), found(12), [{"day": "2027-01-{:02d}".format(d), "morning": -.03, "later": -.03 - .001 * (d % 5) - .01} for d in range(1, 21)])
ok("  many, worth something: the owner's to judge, with no profit claimed, and what later checking did to every game's price",
   good[0] == "OWNER'S REVIEW" and "does not show a profit and does not justify a subscription" in good[1] and "worse than the morning's" in good[1], good)
ok("  no state is a success", not any(w in s for s in ("REVIEW REQUESTED", "OWNER'S REVIEW", busy[0], few[0]) for w in ("PROFIT", "PASS", "PROVEN", "ADOPT")))

# --------------------------------------------------------------------- the report
page = text(full)
ok("the report opens with where it stands, and keeps the three strategies, the bets and the owner's checks in tables of their own",
   page.startswith("# Price checks, to 2026-12-20\n\n**UNDER WAY.**") and [l for l in page.splitlines() if l.startswith("#")][1:] ==
   ["## Each window", "## The bets", "### What the morning missed", "## The same games, two ways", "## Better decisions, or more of them", "## Checks the owner asked for"])
line = next(l for l in page.splitlines() if l.startswith("| NBA, Noon | 1 of 1"))
ok("  each league and window: checks, record, credits, what it said, what it added and what each addition cost", [c.strip() for c in line.strip("|").split("|")][1:] == ["1 of 1", "1 of 1", "1", "1", "2", "0", "1", "1"], line)
ok("  the bet: worth at the close, won against needed, return at the price shown", "| NBA, Noon | 1 | +9.8% (1) | 1 of 1 (100.0%), needs 52.8% | +89.3% on 1 |" in page, [l for l in page.splitlines() if "needs" in l])
ok("  what the morning missed, and what it had said", "| 2026-12-20 | OKC vs ATL | OKC -112 | Noon | No bet | +9.8% | won |" in page, [l for l in page.splitlines() if "OKC" in l])
ok("  and it ends on what it cannot show", page.rstrip().endswith(PLAN["not_shown"]))
ok("before it begins it says only that", "has not begun" in ps.build([], [], [], [], {}, [reg], "2026-12-22") and "has not begun" in ps.build([], [], [], [], {}, STUDY, "2026-12-19"))
ps.broken, keep = (lambda filed: "the study's plan changed after it was registered"), ps.broken
ok("  a changed plan is written across the top, over any result", ps.build(three.decisions, three.morning, three.extra, [], SHUT, STUDY, "2026-12-20").split("\n")[2].startswith("**SUSPENDED.**"))
ps.broken = keep
with tempfile.TemporaryDirectory() as folder:
    ok("a report is due every seventh day and once the last day's games are settled, once each",
       ps.due(STUDY, datetime.date(2026, 12, 26), folder) == [] and ps.due(STUDY, datetime.date(2026, 12, 27), folder) == [("2026-12-26.md", "2026-12-26")]
       and [n for n, _ in ps.due(STUDY, datetime.date(2027, 2, 1), folder)] == ["2026-12-26.md", "2027-01-02.md", "2027-01-09.md", "2027-01-16.md", "final.md"])
    open(os.path.join(folder, "2026-12-26.md"), "w").close()
    ok("  none is written over", ps.due(STUDY, datetime.date(2026, 12, 27), folder) == [] and ps.due([reg], datetime.date(2027, 2, 1), folder) == [])

# ------------------------------------------------- what was registered before this one
want = {"no-allowance": ("489fd57bff3129e1", "f7db5b6affe5c583"), "no-allowance-2": ("2bc00bff64cfd6cf", "f7db5b6affe5c583")}
ok("both betting-rule tests filed before this one are untouched, plan and arithmetic",
   {p["id"]: (lr.fingerprint(p), lr.method(p)) for p in lr.load_register()["proposals"]} == want, {p["id"]: (lr.fingerprint(p), lr.method(p)) for p in lr.load_register()["proposals"]})

RUN = dict(next(p for p in lr.load_register()["proposals"] if p["id"] == "no-allowance-2"), registered="2026-12-19")


def filed_test(day):
    """What the registered test of no allowance makes of OKC at ATL: from every page, and
    from the pages it is given."""
    return [[i["kind"] for i in lr.trial(dl.games(rows), RUN, SHUT, "2026-12-20") if i["key"] == GAME] for rows in (day.decisions, lr.one_look(day.decisions))]


# At noon the other nine have OKC at -130 to DraftKings' -112: worth more than its price,
# and by less than the 2 points. No bet on the page, and a bet under the rule on trial.
THIN = {OKC: {"others": (108, -130)}}
thin = sunday((at(5, 5), {}, "schedule"), (at(12, 3), THIN, "schedule"), (at(18, 3), CAUGHT, "schedule"))
seen = filed_test(thin)
ok("THE TEST FILED FOR ONE LOOK A DAY STILL HAS ONE LOOK A DAY: what noon showed would have been a bet in it, and is not",
   thin.game()["status"] == "NO BET" and seen == [["new"], ["unchanged"]], (thin.game()["status"], seen))
taps = sunday((at(5, 5), {}, "schedule"), (at(10, 0), THIN, "manual"))
ok("  nor is what the owner asked for", filed_test(taps) == [["new"], ["unchanged"]], filed_test(taps))
first_look = sunday((at(5, 5), THIN, "schedule"), (at(12, 3), THIN, "schedule"))
ok("  and what 5 AM showed is in it as before", filed_test(first_look) == [["new"], ["new"]], filed_test(first_look))
ok("  every page is still in the record itself", len(thin.game()["pages"]) == 3 and len(lr.one_look(thin.decisions)) < len(thin.decisions))
source = open(lr.__file__, encoding="utf-8").read()
ok("  no test and no search for one is given the whole record", source.count("one_look(decisions)") == 1 and "(trial(once, run, shut, until) if not wants else trial_bets(once, run," in source and "= changes(once, config, shut)" in source)

print()
if _failed:
    print("{} FAILED: {}".format(len(_failed), "; ".join(_failed)))
    raise SystemExit(1)
print("price study: {} checks pass".format(_passed))
