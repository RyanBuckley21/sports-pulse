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
  7. WHAT WAS NOT COLLECTED IS NOT EVIDENCE. For, against, not enough, not collected.
  8. NO AVERAGE WITHOUT HOW MANY IT RESTS ON, and a missing closing price is asked for
     again before a report is written.
  9. A PRICE NOBODY CONFIRMED IS IN NO FINDING.

The day is the real Sunday of 2026-12-20 (tools/verify/price_day.py). Its closing prices
are set here by hand, and so are the 30-day totals the verdict is asked about: both are
said where they are used. Nothing under data/ is read but the registration itself, which
is written once and by hand.

SABOTAGE: see tools/verify/README.md, "The price availability study".
"""

import contextlib
import datetime
import io
import json
import os
import tempfile

import requests

import closing_prices
import decision_log as dl
import espn_odds
import learning_report as lr
import line_shop
import prediction_cards
import price_checks as pc
import price_study as ps
from tools.verify.price_day import CAUGHT, GAME, LAG, OKC, ON, Day, Feed, at, begun, board, page as page_at, stamp

_passed, _failed = 0, []


def ok(name, cond, detail=""):
    global _passed
    if cond:
        _passed += 1
        print("ok   " + name)
    else:
        _failed.append(name)
        print("FAIL " + name + (" -- {}".format(detail) if detail != "" else ""))


with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "closing_prices_fixture.json"), encoding="utf-8") as fh:
    CLOSE = json.load(fh)
PLAN = ps.load_plan()
STUDY = begun()
SPAN = ps.days(STUDY)

# ------------------------------------------------------------- 1. fixed beforehand
filed = ps.load()
OVER = os.path.exists(os.path.join(ps.ROOT, "reports", "price-checks", "final.md"))
ok("the study is registered, and what is registered is what is here, until its last report is written",
   [r["type"] for r in filed][:1] == ["registration"] and (OVER or ps.broken(filed) is None),
   "{}. If it has not begun, file it again: python3 price_study.py --register".format(ps.broken(filed)))
ok("  the first one filed is still the first, word for word", filed[0]["written_at"] == "2026-12-22T20:14:04Z" and (filed[0]["fingerprint"], filed[0]["method"]) == ("b3840507fb5a8011", "31786b2586c18aeb")
   and ps.fingerprint(filed[0]["plan"]) == filed[0]["fingerprint"])
begun_at = next((r["written_at"] for r in filed if r["type"] == "begin"), "9999")
ok("  and every correction was filed before the study began, whatever the switch says now", all(r["written_at"] < begun_at for r in filed if r["type"] == "registration") and [r["written_at"] for r in filed] == sorted(r["written_at"] for r in filed))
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
ok("the plan says what each result leads to, and what it cannot show", PLAN["days"] == 30 and PLAN["review_at"] == 3 and PLAN["coverage"] == 0.8 and len(PLAN["decide"]) == 7 and (PLAN["min_games"], PLAN["min_days"], PLAN["close_coverage"]) == (100, 20, 0.8)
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
ps.load, pc.settings, pc._now = lambda: [dict(reg, method="x"), STUDY[1]], lambda config: {"active": True, "windows": PLAN["windows"]}, lambda: at(12, 3) + datetime.timedelta(days=30)
said = io.StringIO()
with contextlib.redirect_stdout(said):
    quiet = [pc.main(["--due", "--trigger", t]) for t in ("schedule", "manual")] + [pc.main(["--check", "--trigger", "manual"])]
ps.load, pc.settings, pc._now = kept
ok("AFTER THE LAST DAY A RUN SAYS THE STUDY HAS ENDED, buys nothing and is no error, whatever has changed in the code since", quiet == [0, 0, 0] and said.getvalue().count("Nothing bought: the study ended on 2027-01-18") == 3 and "::error" not in said.getvalue(), (quiet, said.getvalue()))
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
            ps.quality(known, [r for r in day.morning + day.extra if r["type"] == "snapshot"], shut, span, until, looks), ps.asked_for(tab, known, list(followed), shut, games, span, until))


def text(day, until="2026-12-20", followed=(), study=STUDY, shut=SHUT):
    keep = ps.broken
    ps.broken = lambda filed: None
    out = ps.build(day.decisions, day.morning, day.extra, list(followed), shut, study, until)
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
ok("a bet the morning made too is the same bet in both strategies, and was not missed", one["old"] == one["new"] and one["old"]["window"] == "morning" and w3["nba", "noon"]["added"] == [])
late = sunday((at(12, 3), LAG, "schedule"), (at(5, 5, day=21), {}, "schedule"))
ok("a game no morning check had priced is not one of the games both could see", [g["same"] for g in figures(late)[0] if g["key"] == GAME] == [False] and ps.missed_bets(figures(late)[0]) == [])
ok("the days, the checks, the credits and the record are counted for each league and window",
   {k: (w["days"], w["answered"], w["bought"], w["recorded"], w["credits"]) for k, w in windows.items() if k[0] != "nfl"} == {
       ("nba", "morning"): (1, 1, 1, 1, 1), ("nba", "noon"): (1, 1, 1, 1, 1), ("nba", "evening"): (1, 1, 1, 1, 1),
       ("cfb", "morning"): (1, 1, 1, 0, 1), ("cfb", "noon"): (1, 1, 0, 0, 0), ("cfb", "evening"): (1, 1, 0, 0, 0)}, windows)
ok("  5 AM also priced college that Sunday, for a game on Wednesday: a credit, and no game of that day to find a bet on", dict(windows["cfb", "morning"]["why"]) == {"no_game": 1} and ps.collected(windows, False) == (2, 2), windows["cfb", "morning"])
ok("  a day passed over for want of a game was answered, at no cost", windows["nfl", "evening"]["answered"] == 1 and windows["nfl", "evening"]["credits"] == 0)
# Stanford at Oregon State, Wednesday the 23rd: one game on the board for several days.
ORST, TXST = "401915245", "401874408"
WED = {ORST: {"others": (-170, 145)}}
MON = {ORST: WED[ORST], TXST: {"others": (-185, 155), "draftkings": (-180, 150)}}      # Monday's bowl, brought into range so that noon buys college
week = Day(STUDY)
week.check(at(5, 5), WED), week.check(at(5, 5, day=21), WED)
bets = [ps.offers(next(g for g in dl.games(week.decisions) if g["key"] == "cfb|" + ORST), {(c["sport"], c["captured_at"]): c for c in pc.checks(week.morning, week.extra)},
                  (datetime.date(2026, 12, first), datetime.date(2027, 1, 19)), "2026-12-31") for first in (20, 21)]
ok("a bet first made before the study began is not one of its bets, however often it is shown again", [len(b) for b in bets] == [2, 0], [len(b) for b in bets])
mon = Day(STUDY)
mon.check(at(5, 5, day=21)), mon.check(at(12, 3, day=21), MON), mon.check(at(5, 5, day=22), WED)
g4, w4, _, _ = figures(mon, until="2026-12-22")
wed = next(g for g in g4 if g["key"] == "cfb|" + ORST)
ok("  and one noon made on Monday and 5 AM made on Tuesday, before Wednesday's game, was found earlier and was not missed",
   (wed["new"]["at"][:13], wed["old"]["at"][:13]) == ("2026-12-21T17", "2026-12-22T10") and len(w4["cfb", "noon"]["bets"]) == 1 and w4["cfb", "noon"]["added"] == [], wed)
tue = Day(STUDY)
tue.check(at(5, 5, day=21), record=False), tue.check(at(12, 3, day=21), MON), tue.check(at(5, 5, day=23), MON), tue.check(at(12, 3, day=23), MON)
wed = next(g for g in figures(tue, until="2026-12-23")[0] if g["key"] == "cfb|" + ORST)
ok("  a bet of Monday's is matched by Monday's 5 AM page and by no other day's", (wed["new"]["at"][:13], wed["said"], wed["same"]) == ("2026-12-21T17", "unrecorded", False), wed)
for name, days_, want in (("nor by an earlier day's", (("5", 20, None, True), ("5", 21, None, False), ("12", 21, MON, True)), ("2026-12-21T17", "unrecorded", False)),
                          ("nor is a 5 AM bet matched by two pages of a later day", (("5", 21, WED, True), ("5", 23, MON, True), ("12", 23, MON, True)), ("2026-12-21T10", "BET", False))):
    other = Day(STUDY)
    for hour_, day_, moves_, kept_ in days_:
        other.check(at(int(hour_), 5 if hour_ == "5" else 3, day=day_), moves_, record=kept_)
    wed = next(g for g in figures(other, until="2026-12-23")[0] if g["key"] == "cfb|" + ORST)
    ok("  " + name, (wed["new"]["at"][:13], wed["said"], wed["same"]) == want, wed)
slow_ = Day(STUDY)
slow_.check(at(12, 3), LAG)
slow_.morning += line_shop.capture(board(at(12, 40)), slow_.morning, Feed(at(12, 40)), ON, at(12, 40))[0]      # the 5 AM purchase, made at last by the noon run of the daily job
slow_.data = page_at(at(12, 41), slow_.morning, slow_.extra, STUDY)
slow_.read(at(12, 43), at(12, 42)), slow_.check(at(18, 3), LAG), slow_.settle()
g_ = next(g for g in figures(slow_)[0] if g["key"] == GAME)
ok("  a 5 AM check made after noon's bet missed nothing, whatever 6 PM's page says of the game", GAME.split("|")[1] in pc.checks(slow_.morning, slow_.extra)[-1]["games"] and (g_["new"]["window"], g_["old"], g_["said"], g_["same"]) == ("noon", None, "not priced", False), g_)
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
ok("how long the price lasted comes from the row that ended it", ps._lasted([bet["new"]], ends) == "at least 14 min, 1 of 1 followed: 1 got worse" and ps._lasted([bet["new"]], []) == "not followed" and ps._lasted([], []) == "—", ps._lasted([bet["new"]], ends))


def lasted(**end):
    return ps._lasted([bet["new"]], [dict({"bet": name, "minutes": 60}, **end)])


ok("  A PRICE NOBODY COULD READ IS NEVER 'STILL GOOD'", (lasted(ended="unread", held=None), lasted(ended="unread", held=10.0), lasted(ended="hour_up", held=60.0), lasted(ended="worse", held=None)) == (
    "1 of 1 followed: 1 never read", "at least 10 min, 1 of 1 followed: 1 lost sight of", "at least 60 min, 1 of 1 followed: 1 still good at the end", "1 of 1 followed: 1 got worse"),
   (lasted(ended="unread", held=None), lasted(ended="unread", held=10.0), lasted(ended="hour_up", held=60.0), lasted(ended="worse", held=None)))
ok("  and the follower and the study name a bet alike", pc.to_follow(full.decisions, [], at(12, 7))[0]["bet"] == name)

# --------------------------------------------------------------------- 6. the verdict
three = sunday((at(5, 5), {}, "schedule"), (at(12, 3), THREE, "schedule"), (at(18, 3), CAUGHT, "schedule"))
g3, w3, b3, _ = figures(three)
added = [g for g in g3 if g["new"] and not g["old"]]
ok("three bets on the first day", sorted((g["new"]["side"], g["new"]["american"]) for g in added) == [("CAR", 144), ("NYG", -147), ("OKC", -112)] or len(added) == 3, [(g["new"]["side"], g["new"]["american"]) for g in added])
state, words = ps.verdict(w3, g3, b3, PLAN, SPAN, "2026-12-20")
ok("THE THIRD ADDED BET ASKS FOR A REVIEW ON THE DAY IT COMES, and says it cannot show a profit", state == "REVIEW REQUESTED" and "3 bets cannot show a profit, and this does not justify a subscription" in words, words)
ok("  with one there is no verdict before the last day", ps.verdict(windows, games, better, PLAN, SPAN, "2026-12-20")[0] == "UNDER WAY" and ps.verdict(windows, games, better, PLAN, SPAN, "2027-01-17")[0] == "UNDER WAY")
known_one = {("nba", OKC): (.42, .58)}
words = ps.verdict(*[figures(three, shut=known_one)[n] for n in (1, 0, 2)], PLAN, SPAN, "2026-12-20")[1]
ok("AN AVERAGE SAYS HOW MANY IT RESTS ON: three bets and one closing price is one of three", "value at the closing price: +9.8%, 1 of 3 known (33%)" in words, words)


# Thirty days of totals, by hand: the verdict reads only these. `kept` is of the 20 later
# checks that had something to look at in each league and window; `games` had a verified answer.
def month(kept=20, morning=30, games=5, why="unread"):
    usable = {("2027-01-{:02d}".format(1 + n % 25), "g{}".format(n)) for n in range(games * 25)}
    return {(s, w): {"days": 30, "answered": 30, "bought": 30 if w == "morning" else 20, "recorded": morning if w == "morning" else kept, "credits": 20,
                     "why": {"kept": morning if w == "morning" else kept, why: (30 - morning) if w == "morning" else 20 - kept, "no_game": 0 if w == "morning" else 10},
                     "usable": usable if w == "noon" else set()} for s in PLAN["sports"] for w in ("morning", "noon", "evening")}


def found(n, close=.03, old=None, window="noon", spread=.01, same=True):
    """`close` for each, a little either side of it by day; None is a closing price nobody
    has. `same`: whether 5 AM had a verified answer to set beside it."""
    return [{"new": {"window": window, "close": None if close is None else close + spread * (k % 3 - 1), "day": "2027-01-{:02d}".format(2 + k % 24), "outcome": "won"}, "old": old, "same": same} for k in range(n)]


def said(windows, games, better=()):
    return ps.verdict(windows, games, list(better), PLAN, SPAN, "2027-01-18")


LOST, FEW, DARK = "INCONCLUSIVE: THE EVIDENCE WAS NOT COLLECTED", "INCONCLUSIVE: TOO FEW GAMES", "INCONCLUSIVE: CLOSING PRICES ARE MISSING"
ok("WHAT WAS NOT COLLECTED IS NO ANSWER, whatever was found: under 8 in 10 of the later checks, or of the mornings",
   [said(month(**kw), found(n))[0] for kw in ({"kept": 15}, {"morning": 23}) for n in (0, 2, 9)] == [LOST] * 6 and said(month(kept=16, morning=24), found(30))[0] != LOST)
dark = said(month(kept=5), [])
ok("  it says what was lost, that this is no evidence either way, and that they have stopped", "30 of 120 later ones" in dark[1] and "Lost: 90 page never recorded." in dark[1] and "no evidence for the later checks and none against them" in dark[1], dark)
ok("  90 mornings that ran do not carry later checks that did not", said(month(kept=10), [])[0] == LOST)
none = {k: dict(w, recorded=0, bought=0, answered=30 if k[1] == "morning" else 0, days=30, usable=set(), why={"no_credits": 30}) for k, w in month().items()}
none.update({k: w for k, w in month().items() if k[1] == "morning"})
ok("  EVERY LATER CHECK REFUSED FOR WANT OF CREDITS is not a month without improvement", said(none, [])[0] == LOST and "no credits to spare" in said(none, [])[1], said(none, []))
idle = {k: dict(w, days=30, answered=30, bought=0, recorded=0, usable=set(), why={"no_game": 30}) if k[1] != "morning" else w for k, w in month().items()}
ok("  and a month with no games at all is one with too few of them", said(idle, [])[0] == FEW, said(idle, []))
ok("UNDER 100 GAMES WITH A VERIFIED ANSWER, or under 20 days of them, is too few to say", said(month(games=3), found(2))[0] == FEW and said({k: dict(w, usable={(d, g) for d, g in w["usable"] if d < "2027-01-20"} | {("2027-01-01", "x{}".format(n)) for n in range(99)}) for k, w in month().items()}, found(2))[0] == FEW
   and said(month(games=4), found(2))[0] != FEW, said(month(games=3), found(2)))
ok("  a pair of games is a pair, however many windows looked at it", len(ps.looked_at({("nba", "noon"): {"usable": {("d", "g")}}, ("nba", "evening"): {"usable": {("d", "g")}}, ("nba", "morning"): {"usable": {("d", "h")}}})) == 1)
few = said(month(), found(2))
ok("fewer than three added, in games enough: stop, it says so in so many words, AND HOW MANY COULD STILL HAVE BEEN THERE", few[0] == "NO MEANINGFUL IMPROVEMENT: STOP" and "I recommend against continuing" in few[1] and "125 games looked at, for 120 credits" in few[1]
   and "As many as 7 in 30 days cannot be ruled out, so this means rare and not never" in few[1], few)
ok("  three times in the dark is still up to three (the rule of three), and the bound grows with what was lost", [round(ps.at_most(n), 2) for n in (0, 1, 2)] == [3.0, 4.74, 6.3] and "As many as 8 in" in said(month(kept=16), found(2))[1], said(month(kept=16), found(2)))
ok("  a bet the morning made as well, or made alone, was not added", said(month(), found(5, old={"close": .03}) + found(5, window="morning"))[0] == "NO MEANINGFUL IMPROVEMENT: STOP")
busy = said(month(), found(40, close=-.03))
ok("many added and the whole range below zero: more activity, not better decisions", busy[0] == "MORE ACTIVITY, NOT BETTER DECISIONS: STOP" and "recommend against continuing" in busy[1] and "40 of 40 known (100%)" in busy[1], busy)
out = said(month(), found(12, close=None))
ok("NO CLOSING PRICE FOR ANY OF THEM IS NOT A BAD PRICE: the owner gets the list, and the question stays open", out[0] == DARK and "0 of 12 known (0%)" in out[1] and "is for the owner to look at" in out[1] and "STOP" not in out[0], out)
ok("  nor is one known in five a good one", said(month(), found(9, close=.09) + found(3, close=None))[0] == DARK and said(month(), found(12, close=.09) + found(3, close=None))[0] == "OWNER'S REVIEW: THE ADDED BETS BEAT THE CLOSE",
   said(month(), found(9, close=.09) + found(3, close=None)))
flat, down = said(month(), found(12, close=.005, spread=.05)), said(month(), found(12, close=-.005, spread=.05))
ok("a range with zero inside settles nothing, whichever way it leans, and leaning the wrong way is told to stop", flat[0] == down[0] == "OWNER'S REVIEW: NOT SETTLED" and "It points their way and does not show it" in flat[1] and "recommend against continuing" in down[1] and "recommend against" not in flat[1], (flat, down))
good = said(month(), found(40))
ok("the whole range above zero: the owner's to judge, with no profit claimed", good[0] == "OWNER'S REVIEW: THE ADDED BETS BEAT THE CLOSE" and "40 bets cannot show a profit, and this does not justify a subscription" in good[1], good)
# WHAT 5 AM MISSED IS SAID ONLY WHERE 5 AM HAD ANSWERED (the second review, 2026-12-23).
LONE = "INCONCLUSIVE: NOTHING TO COMPARE THEM WITH"
lone, some = said(month(), found(12, same=False)), said(month(), found(10, same=False) + found(2))
ok("ADDED BETS ON GAMES 5 AM NEVER ANSWERED ARE NOT ONES IT MISSED, however good their prices: the owner still gets the list", lone[0] == some[0] == LONE and "On 0 of 12 the 5 AM page had looked" in lone[1] and "On 2 of 12" in some[1] and "nothing shows that 5 AM missed them" in some[1]
   and "too few to say 5 AM misses bets" in some[1] and "is for the owner to look at" in some[1], (lone, some))
ok("  with three that can be compared the prices are judged as before, and the others are still told apart", said(month(), found(9, same=False) + found(3))[0] == good[0] and "For the other 9 there is no verified 5 AM answer" in said(month(), found(9, same=False) + found(3))[1])
two_ = {n: ps.answers({"plan": PLAN, "windows": month(), "better": [], "games": found(k, same=s)})[1][1:] for n, k, s in (("matched", 12, True), ("not", 12, False), ("few", 2, True))}
ok("  the report's own answer to 'does 5 AM miss bets' goes by the ones that can be compared", [two_[n][0] for n in ("matched", "not", "few")] == [ps.FOR, ps.THIN, ps.AGAINST] and "12 added in 125 games looked at, 0 of them on a game with a verified 5 AM answer" in two_["not"][1], two_)
ok("  the whole range below zero is a reason to stop whatever 5 AM said, and a missing close comes first", said(month(), found(12, close=-.03, same=False))[0] == busy[0] and said(month(), found(12, close=None, same=False))[0] == DARK)
ok("  no state is a success", not any(w in s for s in ("REVIEW REQUESTED", LONE, LOST, FEW, DARK, busy[0], few[0], good[0], flat[0]) for w in ("PROFIT", "PASS", "PROVEN", "ADOPT")))
ok("THE FOUR ANSWERS, for any list of values", [ps.finding([{"day": "d{}".format(n), "x": x + .01 * (n % 3 - 1)} for n in range(k)], t, PLAN) for x, k, t in ((.03, 30, 30), (-.03, 30, 30), (0, 30, 30), (.03, 30, 60), (.03, 1, 1))]
   == [ps.FOR, ps.AGAINST, ps.THIN, ps.LOST, ps.THIN])

# --------------------------------------------- what became of each check, one by one
DAYS5 = ("2026-12-21", "2026-12-25")


def fate(tab=(), known=(), looks=None, runs=(), window="noon", sport="nba", day="2026-12-21", now=None):
    checks = {(c["sport"], c["captured_at"]): c for c in known}
    return ps.became(list(tab), checks, looks or {}, list(runs), PLAN, tuple(map(datetime.date.fromisoformat, DAYS5)), "2026-12-25", now).get((sport, window, day))


def row(**kw):
    return dict({"type": "run", "trigger": "schedule", "sport": "nba", "window": "noon", "capture_date": "2026-12-21", "credits_used": 0}, **kw)


CHECK = {"sport": "nba", "window": "noon", "trigger": "schedule", "day": "2026-12-21", "id": "c", "captured_at": "2026-12-21T17:03:00Z", "games": {"a", "b"}, "credits": 1, "asked": 2, "short": [], "code": None, "expect": {"a": "2026-12-22T00:00:00Z"}}
GAME21 = [{"sport": "nba", "slate": "2026-12-21"}]
whole = {"c": {"missed": False, "complete": True}}
ok("  windows staged without a list of what became of each check are read, and none is excused", ps.collected({("nba", w): {"recorded": 1, "days": 3} for w in (ps.MORNING, "noon")}, True) == (1, 3))
got = [fate(known=[CHECK], looks=whole), fate(known=[dict(CHECK, short=["a"])], looks=whole), fate(known=[CHECK], looks={"c": {"missed": False, "complete": False}}), fate(known=[CHECK], looks={"c": {"missed": True}}), fate(known=[CHECK]),
       fate(runs=[row(skipped="x", code="no_credits")]), fate(runs=[row(failed="503", code="provider")]), fate(runs=[row(skipped="x", code="no_price")]), fate(runs=[row(skipped="x", code="no_game")]), fate(runs=[row(skipped="x", code="out_of_range")]),
       fate(runs=[row(skipped="for some reason")]), fate(GAME21), fate(), fate(runs=[row(failed="gone", code="not_loaded")])]
ok("NO GAME, NO CREDITS, THE PROVIDER, THE PAGE AND THE RECORD ARE TOLD APART", got == ["kept", "partial", "incomplete", "unread", "unread", "no_credits", "provider", "no_price", "no_game", "out_of_range", "unknown", "not_run", "not_run", "not_loaded"], got)
EMPTY = dict(CHECK, window="morning", games=set(), asked=3, short=["a", "b", "d"], expect={})
ok("AN EMPTY ANSWER ON A DAY OF GAMES IS A GAP, at 5 AM as at noon; with none to find it is nothing to look at; and one that does not say what it was for is not known to be whole",
   [fate(GAME21, known=[c], looks=whole, window="morning") for c in (EMPTY, dict(EMPTY, asked=0, short=[], code="no_game"), dict(EMPTY, asked=0, short=[], code="out_of_range"), dict(EMPTY, asked=0, short=[], code="not_loaded"), dict(EMPTY, asked=None, short=[]))]
   == ["partial", "no_game", "out_of_range", "unknown", "unknown"] and fate(known=[dict(EMPTY, window="noon")], looks=whole) == "partial")
ok("  a check that did not run is excused only by another of that day saying the league had no game", fate(runs=[row(window="evening", skipped="x", code="no_game")]) == "no_game" and fate(GAME21, runs=[row(window="evening", skipped="x", code="no_game")]) == "not_run"
   and fate(runs=[row(window="evening", skipped="x", code="no_game")], known=[dict(CHECK, window="morning")]) == "not_run")
ok("  a failed call that a later try made good is made good", fate(known=[CHECK], looks=whole, runs=[row(failed="503", code="provider")]) == "kept" and fate(runs=[row(failed="503", code="provider"), row(skipped="x", code="no_game")]) == "no_game")
ok("  and one whose hour has not passed is not a check that did not run", [fate(now=at(*t, day=21)) for t in ((12, 30), (13, 1))] == [None, "not_run"])
ok("only 'no game' and 'no price in range' are nothing to look at", ps.NOTHING_THERE == ("no_game", "out_of_range") and set(ps.NOTHING_THERE) < set(ps.WHY))

# ---------------------------------------------------- verified, and what nobody confirmed
SILENT = {OKC: {"others": (126, -150), "draftkings": (102, -122)}}      # the paid feed says -122 at noon; ESPN's copy still -112
mute = Day(STUDY)
mute.check(at(5, 5)), mute.check(at(12, 3), SILENT, espn=LAG), mute.check(at(18, 3), CAUGHT)
mute.settle()
looks = {r["check"]: r for r in mute.decisions if r["type"] == "look"}
checks = {(c["sport"], c["captured_at"]): c for c in pc.checks(mute.morning, mute.extra)}
snaps = [r for r in mute.morning + mute.extra if r["type"] == "snapshot"]
raw = {(i["id"], i["window"]): i["verified"] for i in ps.research(checks, snaps, SHUT, SPAN, "2026-12-20", looks)}
ok("A PRICE THE PAGE COULD NOT CONFIRM IS MARKET RESEARCH: noon's OKC is in the raw table and in no comparison", raw[OKC, "noon"] is False and raw[OKC, "evening"] is True
   and (OKC, "noon") not in {(i["id"], i["window"]) for i in ps.quality(checks, snaps, SHUT, SPAN, "2026-12-20", looks)}, raw)
ok("  with no record of any page nothing at all is verified", ps.quality(checks, snaps, SHUT, SPAN, "2026-12-20") == [] and len(ps.research(checks, snaps, SHUT, SPAN, "2026-12-20")) == len(raw))
ok("  it is the side's own answer that counts, not the other side's", ps.side_said("g", "home", {"id": "c", "captured_at": "t"}, {"c": {"missed": False, "absent": {}, "answers": {"g": {"home": ["UNAVAILABLE", "x", None], "away": ["NO BET", "x", "t"]}}}}) == "UNAVAILABLE")


def passes_of(day):
    looks_, checks_ = {r["check"]: r for r in day.decisions if r["type"] == "look"}, {(c["sport"], c["captured_at"]): c for c in pc.checks(day.morning, day.extra)}
    snaps_ = [r for r in day.morning + day.extra if r["type"] == "snapshot"]
    return [len(v) for v in ps.passed_on(checks_, snaps_, looks_, SHUT, SPAN, "2026-12-20").values()]


ok("  A PASS IS A GAME THE PAGE PASSED ON: not one nobody could confirm (noon's OKC here), and not a bet (noon's OKC there)", passes_of(mute) == [4, 3, 1] and passes_of(full)[:2] == [4, 3], (passes_of(mute), passes_of(full)))
page = text(mute)
sect = lambda page, a, b: page[page.index(a):page.index(b)]  # noqa: E731
ok("  the report keeps the two in tables of their own, and says what the raw one is", "| All, Noon |" in sect(page, "## Market research", "# Checks the owner") and "In no finding and no verdict" in page
   and "NBA, Noon" not in sect(page, "## Better prices", "## Market research"), sect(page, "## Better prices", "# Checks the owner"))
ok("PASSES ARE HYPOTHETICAL: apart from the bets, with how many of them had a closing price", "Nobody was told to bet these" in page and "| 5 AM | 4 | −2.0%, 4 of 4 known (100%) | 2 of 4 |" in sect(page, "## Passes", "## Better prices") and "4 of 4 known (100%)" not in sect(page, "# Verified bets", "# Not bets"), sect(page, "## Passes", "## Better prices"))

# --------------------------------------------------------------------- the report
page = text(full)
ok("the report opens with where it stands and which of the four answers each question has, and keeps bets, passes, raw prices and the owner's checks apart",
   page.startswith("# Price checks, to 2026-12-20\n\n**UNDER WAY.**") and [l for l in page.splitlines() if l.startswith("#")][1:] ==
   ["## What the evidence says", "## Each check", "# Verified bets", "## What the 5 AM check missed", "## The same games, two ways", "# Not bets", "## Passes (hypothetical)", "## Better prices, or only later ones",
    "## Market research: prices nobody confirmed", "# Checks the owner asked for"], [l for l in page.splitlines() if l.startswith("#")])


def cells(page, start):
    line = next((l for l in page.splitlines() if l.startswith(start)), "")
    return [c.strip() for c in line.strip("|").split("|")][1:]


ok("  each check: days, nothing to look at, on record, lost, credits, what each addition cost", cells(page, "| NBA, Noon | 1 | 0") == ["1", "0", "1", "none", "1", "1"] and cells(page, "| College, Noon | 1 | 1") == ["1", "1", "0", "none", "0", "—"], [l for l in page.splitlines() if "Noon |" in l])
ok("  the bet: worth at the close AND HOW MANY ARE KNOWN, won against needed, return at the price shown", "| NBA, Noon | 1 | +9.8%, 1 of 1 known (100%) | 1 of 1 (100.0%), needs 52.8% | +89.3% on 1 |" in page, [l for l in page.splitlines() if "needs" in l])
ok("  what the morning missed, and what it had said", "| 2026-12-20 | OKC vs ATL | OKC -112 | Noon | No bet | +9.8% | won |" in page, [l for l in page.splitlines() if "OKC" in l])
ok("  one good bet is not enough evidence, and is said to be that", cells(page, "| Were the bets they added good prices?")[0] == ps.THIN and cells(page, "| Do later checks find bets")[0] == ps.THIN, sect(page, "## What the evidence", "## Each check"))
bare = text(full, shut={})
ok("WITH NO CLOSING PRICE NOTHING IS WORTH ANYTHING OR NOTHING: 0 of 1, 'not known', and evidence not collected", "| NBA, Noon | 1 | 0 of 1 known (0%) |" in bare and "| No bet | not known | won |" in bare and cells(bare, "| Were the bets they added good prices?")[0] == ps.LOST, [l for l in bare.splitlines() if "known" in l])
ok("  and it ends on what it cannot show", page.rstrip().endswith(PLAN["not_shown"]))
ok("before it begins it says only that", "has not begun" in ps.build([], [], [], [], {}, [reg], "2026-12-22") and "has not begun" in ps.build([], [], [], [], {}, STUDY, "2026-12-19"))
ps.broken, keep = (lambda filed: "the study's plan changed after it was registered"), ps.broken
ok("  a changed plan is written across the top, over any result", ps.build(three.decisions, three.morning, three.extra, [], SHUT, STUDY, "2026-12-20").split("\n")[2].startswith("**SUSPENDED.**"))
ps.broken = keep
with tempfile.TemporaryDirectory() as folder:
    names = lambda *a: [n for n, _ in ps.due(STUDY, datetime.date(*a[0]), folder, *a[1:])]  # noqa: E731
    ok("a report is due every seventh day and once the last day's games are settled, once each",
       names((2026, 12, 26)) == [] and ps.due(STUDY, datetime.date(2026, 12, 27), folder) == [("2026-12-26.md", "2026-12-26")]
       and names((2027, 2, 1)) == ["2026-12-26.md", "2027-01-02.md", "2027-01-09.md", "2027-01-16.md", "final.md"])
    ok("THE THIRD ADDED BET'S LIST IS DUE THAT SAME DAY, a Wednesday or any other, and up to the minute", ps.due(STUDY, datetime.date(2026, 12, 23), folder, 3) == [("review.md", "2026-12-23")] and names((2026, 12, 23), 2) == [])
    ok("  the last report waits for results and closing prices, a week at the most", "final.md" not in names((2027, 1, 21), 0, False) and "final.md" not in names((2027, 1, 27), 0, False) and "final.md" in names((2027, 1, 28), 0, False)
       and "final.md" in names((2027, 1, 21), 0, True) and "final.md" not in names((2027, 1, 20), 0, True))
    for name_ in ("2026-12-26.md", "review.md"):
        open(os.path.join(folder, name_), "w").close()
    ok("  none is written over, and the owner is asked once", names((2026, 12, 27)) == [] and names((2026, 12, 27), 5) == [] and ps.due([reg], datetime.date(2027, 2, 1), folder) == [])


# ------------------------------------------- the command, on the day of the third bet
class Closed:
    """ESPN's answers of 2026-12-22 for the games of that Sunday, after they were played
    (closing_prices_fixture.json), and a feed that is down when told to be."""

    def __init__(self, down=False):
        self.down, self.asked = down, []

    def get(self, url, params=None, timeout=None):
        self.asked.append(url)
        if self.down:
            raise IOError("503 from ESPN")
        sport = next((s for s, p in espn_odds.LEAGUE_PATHS.items() if url.endswith(p + "/scoreboard")), None)
        body = {"events": CLOSE["boards"].get(sport, []) if (params or {}).get("dates") == "20261220" else []} if sport else CLOSE["odds"].get(url.split("/events/")[1].split("/")[0], {"items": []})
        return type("R", (), {"raise_for_status": lambda s: None, "json": lambda s: body})()


def command(day, when, folder, filed=None, feed=None, followed=()):
    """main(["--due"]) as the recorder's job runs it: (exit code, printed, outputs, study rows, closing rows)."""
    outputs, rows, closes, filed = {}, [], [], list(filed or STUDY)
    fake = type("When", (datetime.datetime,), {"now": classmethod(lambda cls, tz=None: when)})
    keep = [(ps, n, getattr(ps, n)) for n in ("load", "append", "broken")] + [(dl, "load", dl.load), (line_shop, "load", line_shop.load), (pc, "load", pc.load), (pc, "_output", pc._output),
                                                                       (closing_prices, "load", closing_prices.load), (closing_prices, "append", closing_prices.append), (datetime, "datetime", datetime.datetime), (requests, "Session", requests.Session)]
    ps.load, ps.append, ps.broken = lambda *a: filed, lambda new, *a: rows.extend(new), lambda f: None
    dl.load, line_shop.load, pc.load = lambda *a: day.decisions, lambda *a: day.morning, lambda path=None: list(followed) if path == pc.FOLLOW_PATH else day.extra
    pc._output = outputs.__setitem__
    closing_prices.load, closing_prices.append = lambda *a: list(closes), lambda new, *a: closes.extend(new)
    requests.Session = lambda: feed or Closed()
    heard = io.StringIO()
    try:
        datetime.datetime = fake
        with contextlib.redirect_stdout(heard):
            code = ps.main(["--due", folder])
    finally:
        for module, n, was_ in keep:
            setattr(module, n, was_)
    return code, heard.getvalue(), outputs, rows, closes


def fresh(*checks):
    """The Sunday as it stood the moment the last of these checks was recorded: no results."""
    day = Day(STUDY)
    for when, moves, trigger in checks:
        day.check(when, moves, trigger=trigger)
    return day


with tempfile.TemporaryDirectory() as folder:
    two = fresh((at(5, 5), {}, "schedule"), (at(12, 3), {k: THREE[k] for k in (OKC, CAR)}, "schedule"))
    code, printed, outputs, _, _ = command(two, at(12, 9), folder)
    ok("two added bets, a Sunday noon: nothing is asked of the owner", code == 0 and os.listdir(folder) == [] and "review" not in outputs, (os.listdir(folder), printed))
    code, printed, outputs, _, closes = command(fresh((at(5, 5), {}, "schedule"), (at(12, 3), THREE, "schedule")), at(12, 9), folder)
    words = open(os.path.join(folder, "review.md"), encoding="utf-8").read() if os.listdir(folder) else ""
    ok("THE THIRD, FOUR MINUTES AFTER ITS PAGE WENT UP: the list is written, the run says so, and the page is told to show it", code == 0 and os.listdir(folder) == ["review.md"] and outputs == {"review": "true"}
       and "::warning title=Price checks: your review::3 bets" in printed and "They cannot show a profit" in printed, (os.listdir(folder), outputs, printed))
    ok("  it names the three, with no result and no closing price yet, and claims neither", words.startswith("# Price checks, to 2026-12-20\n\n**REVIEW REQUESTED.** Day 1 of 30. 3 bets added, value at the closing price: 0 of 3 known (0%).") and words.count("| Noon | No bet | not known | waiting |") == 3, words[:900])
    code, printed, outputs, _, _ = command(fresh((at(5, 5), {}, "schedule"), (at(12, 3), THREE, "schedule"), (at(18, 3), THREE, "schedule")), at(18, 9), folder)
    ok("  and the owner is asked once, not at every check after it", outputs == {} and "wrote" not in printed)

done = sunday((at(5, 5), {}, "schedule"), (at(12, 3), THREE, "schedule"), (at(18, 3), CAUGHT, "schedule"))
with tempfile.TemporaryDirectory() as folder:
    code, printed, _, rows, closes = command(done, at(9, day=27), folder)
    weekly = open(os.path.join(folder, "2026-12-26.md"), encoding="utf-8").read()
    ok("MISSING CLOSING PRICES ARE ASKED FOR AGAIN BEFORE A REPORT IS WRITTEN, free, from ESPN's record of the finished games", {(r["sport"], r["id"], r["home_close"], r["away_close"]) for r in closes} >= {("nba", OKC, -111, -107), ("nfl", CAR, 158, -189)}
       and "value at the closing price: " in weekly and "2 of 3 known (67%)" in weekly, (closes, weekly[:600], printed))
with tempfile.TemporaryDirectory() as folder:
    code, printed, _, rows, closes = command(done, at(9, day=27), folder, feed=Closed(down=True))
    ok("  with ESPN down the report is written and says none is known: no guess, and no failure of the run", code == 0 and closes == [] and "0 of 3 known (0%)" in open(os.path.join(folder, "2026-12-26.md"), encoding="utf-8").read(), printed)
with tempfile.TemporaryDirectory() as folder:
    code, printed, outputs, rows, _ = command(done, at(9) + datetime.timedelta(days=39), folder)
    ok("the study closes with one row beside its registration, whatever it found", sorted(os.listdir(folder)) == ["2026-12-26.md", "2027-01-02.md", "2027-01-09.md", "2027-01-16.md", "final.md", "review.md"]
       and [(r["type"], r["state"], r["added"], r["closing_prices_known"], r["closing_prices_wanted"]) for r in rows] == [("verdict", LOST, 3, 2, 3)], (os.listdir(folder), rows))
    ok("  and says how each question was answered", set(rows[0]["findings"].values()) <= {ps.FOR, ps.AGAINST, ps.THIN, ps.LOST} and len(rows[0]["findings"]) == 4, rows[0]["findings"])
with tempfile.TemporaryDirectory() as folder:
    ok("  after which nothing more is written", command(done, at(9) + datetime.timedelta(days=60), folder, filed=STUDY + rows)[:3] == (0, "", {}) and os.listdir(folder) == [])
    ok("  nor anything before it begins", command(done, at(9, day=19), folder)[:3] == (0, "", {}) and command(done, at(9), folder, filed=STUDY[:1])[:3] == (0, "", {}) and os.listdir(folder) == [])

# What may be called a close: real answers, and EDITS said beside each.
kansas = CLOSE["odds"]["401873127"]
ok("the close is DraftKings' last price before the start, and never its live book's, whichever ESPN lists first", closing_prices.closing(kansas) == closing_prices.closing({"items": kansas["items"][::-1]}) == (-307, 249)
   and closing_prices.closing({"items": kansas["items"][1:]}) is None)
half = json.loads(json.dumps(kansas))
del half["items"][0]["homeTeamOdds"]["close"]
ok("  half a close is none", closing_prices.closing(half) is None and closing_prices.closing({}) is None)
SUN = [{"sport": "nba", "id": OKC, "day": "2026-12-20", "home": "ATL"}, {"sport": "nfl", "id": CAR, "day": "2026-12-20", "home": "CAR"}]


class Broken(Closed):
    """The first game's odds are down and the other's are not."""

    def get(self, url, params=None, timeout=None):
        if "/events/" + OKC in url:
            raise IOError("503 from ESPN")
        return super().get(url, params, timeout)


rows_, notes_ = closing_prices.reread(Broken(), SUN, at(9))
ok("  one game's outage is that game's, and is said", [r["id"] for r in rows_] == [CAR] and len(notes_) == 1 and "503" in notes_[0], (rows_, notes_))
playing = json.loads(json.dumps(CLOSE["boards"]["nba"]))
for event_ in playing:
    event_["status"]["type"]["completed"] = False
ok("  a game still being played has not closed", closing_prices._event(playing, SUN[0]) == (None, 0) and closing_prices._event(CLOSE["boards"]["nba"], SUN[0])[0] is not None)
ok("  and a game with no result yet, or called off, is not asked about", closing_prices.missing([{"key": "nba|1", "sport": "nba", "slate": "x", "home": "x", "result": r} for r in (None, {"status": "void"})], {}) == []
   and len(closing_prices.missing([{"key": "nba|1", "sport": "nba", "slate": "x", "home": "x", "result": {"status": "final"}}], {})) == 1)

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

def unnamed(day):
    """The same day as schema 2 wrote it: no price says which check it came from."""
    old = Day(STUDY)
    old.decisions = json.loads(json.dumps(day.decisions))
    for r in old.decisions:
        for side_ in (r.get("sides") or {}).values() if r["type"] == "decision" else ():
            (side_["shop"] or {}).pop("check", None)
    return old


ok("  rows that do not say which check they stand on are told apart by the list of later ones, the owner's among them", [filed_test(unnamed(d)) for d in (thin, taps)] == [[["new"], ["unchanged"]]] * 2, [filed_test(unnamed(d)) for d in (thin, taps)])
first_look = sunday((at(5, 5), THIN, "schedule"), (at(12, 3), THIN, "schedule"))
ok("  and what 5 AM showed is in it as before", filed_test(first_look) == [["new"], ["new"]], filed_test(first_look))
ok("  every page is still in the record itself", len(thin.game()["pages"]) == 3 and len(lr.one_look(thin.decisions)) < len(thin.decisions))

# --------------------------------- the first look wrong, and put right (the second review)
# EDIT: noon's page as it would be had OKC's leg kept the 5 AM stamp. Everything else on it
# is noon's own, the other two games included. This is the case the job had always caught
# and the study believed.
def misbuilt(now=None, block=True, game=OKC):
    """The noon page with that game's price under the 5 AM stamp, and with or without the
    page's list of its checks."""
    def edit(insights):
        for leg in insights["bets"]["legs"]:
            if str(leg["id"]) == game and leg.get("shop"):
                leg["shop"]["captured_at"] = stamp(at(5, 5))
        for card in insights["picks"]["cards"]:
            for side in card["sides"].values():
                if card["id"] == game and (side.get("shop") or {}).get("captured_at"):
                    side["shop"]["captured_at"] = stamp(at(5, 5))
        if not block:
            insights.pop("price_checks")
    return edit


def noon_day(*edits, trigger="schedule", when=at(12, 3)):
    """5 AM, then one later check at `when`, its page read once for each edit, two minutes
    apart: (the day, what the job said was missing after each)."""
    day, gone = Day(STUDY), []
    day.check(at(5, 5)), day.check(when, LAG, trigger=trigger, record=False)
    clean = json.dumps(day.data)
    for n, edit in enumerate(edits):
        day.data = json.loads(clean)
        if edit:
            edit(day.data["insights"])
        day.read(when + datetime.timedelta(minutes=3 + 2 * n), when + datetime.timedelta(minutes=2 + 2 * n))
        gone.append([g for g in pc.unrecorded(day.extra, day.decisions, when + datetime.timedelta(minutes=4 + 2 * n)) if g.startswith("nba")])
    day.settle()
    return day, gone


def noon_of(day):
    """(what became of NBA's noon check, whether OKC's pair of prices is verified, its bet's
    window, how the matched pair stands, the 5 AM test's kind for it, how it was graded there)."""
    g_, w_, b_, _ = figures(day)
    mine_ = next((g for g in g_ if g["key"] == GAME), {})
    alone_ = next(g for g in dl.games(lr.one_look(day.decisions)) if g["key"] == GAME)
    return (dict(w_["nba", "noon"]["why"]), any((i["id"], i["window"]) == (OKC, "noon") for i in b_), (mine_.get("new") or {}).get("window"), mine_.get("same"), alone_["status"])


wrong, gone_ = noon_day(misbuilt())
ok("A PAGE THAT PUT ONE GAME ON THE WRONG CHECK IS WHOLE TO NOBODY: the job, the study and the prices compared", len(gone_[0]) == 1 and "1 of 3 games" in gone_[0][0] and noon_of(wrong) == ({"incomplete": 1}, False, None, False, "NO BET")
   and ps.standing(wrong.game(), next(c for c in pc.checks(wrong.morning, wrong.extra) if (c["sport"], c["window"]) == ("nba", "noon")), {r["check"]: r for r in wrong.decisions if r["type"] == "look"}) == "unrecorded", (gone_, noon_of(wrong)))
ok("  its bet stays on record, is said to be in no figure, and is not put down to 5 AM", wrong.game()["status"] == "BET" and ps.unplaced(dl.games(wrong.decisions), {(c["sport"], c["captured_at"]): c for c in pc.checks(wrong.morning, wrong.extra)}, SPAN, "2026-12-20") == ["OKC vs ATL, 2026-12-20"]
   and "**Bets nobody can put down to a check:** OKC vs ATL, 2026-12-20." in text(wrong) and any(code == "check_unknown" and "OKC said BET" in m for code, m in dl.audit(wrong.decisions, [], at(9, day=21))))


def outlives(insights):
    """OKC's leg under noon's own stamp, and good for longer than any check is."""
    for leg in insights["bets"]["legs"]:
        if str(leg["id"]) == OKC and leg.get("shop"):
            leg["shop"]["expires_at"] = "2026-12-20T17:19:00Z"
    for card in insights["picks"]["cards"]:
        for side in card["sides"].values():
            if card["id"] == OKC and (side.get("shop") or {}).get("expires_at"):
                side["shop"]["expires_at"] = "2026-12-20T17:19:00Z"


long_, _ = noon_day(outlives)
ok("  nor is one whose price nothing proves is this check's, though it says so", noon_of(long_)[:3] == ({"incomplete": 1}, False, None) and [r["absent"] for r in long_.decisions if r["type"] == "look" and (r["sport"], r["window"]) == ("nba", "noon")] == [{OKC: "nothing proves which check its price came from"}], noon_of(long_))
ONE = {"id": "c", "captured_at": "t"}
ok("  AN ANSWER IS THE CHECK'S ONLY IF IT RESTS ON IT", [ps.standing({"key": "nba|g"}, ONE, {"c": {"missed": False, "absent": gone, "answers": {"g": {"home": ["NO BET", "x", at_, -110], "away": ["UNAVAILABLE", "x", None, -110]}}}}) for gone, at_ in (({}, "t"), ({}, "s"), ({"g": "why"}, "t"))]
   == ["NO BET", "UNAVAILABLE", "unrecorded"])
fixed, gone_ = noon_day(misbuilt(), None)
was_ = [json.dumps(r, sort_keys=True) for r in wrong.decisions if r["type"] != "result"]
ok("THE CLEAN PAGE THREE MINUTES LATER PUTS IT RIGHT, all the way through: the record, the check, the pair, noon's bet, and a 5 AM test that has none", gone_[1] == [] and noon_of(fixed) == ({"kept": 1}, True, "noon", True, "NO BET") and ps.missed_bets(figures(fixed)[0])[0]["side"] == "OKC", (gone_, noon_of(fixed)))
ok("  the first reading is still there, as it was", [json.dumps(r, sort_keys=True) for r in fixed.decisions][:len(was_)] == was_ and [r["complete"] for r in fixed.decisions if r["type"] == "look" and (r["sport"], r["window"]) == ("nba", "noon")] == [False, True])
ok("  what the registered 5 AM test makes of the game is what it made of 5 AM's page", [i["kind"] for i in lr.trial(dl.games(lr.one_look(fixed.decisions)), RUN, SHUT, "2026-12-20") if i["key"] == GAME] == ["unchanged"] == [i["kind"] for i in lr.trial(dl.games(lr.one_look(sunday((at(5, 5), {}, "schedule")).decisions)), RUN, SHUT, "2026-12-20") if i["key"] == GAME])
for name, kw in (("noon", {}), ("the owner's", {"trigger": "manual", "when": at(14, 3)})):
    bare_day, _ = noon_day(misbuilt(block=False, game=None), **kw)
    ok("A PAGE WITHOUT ITS LIST OF CHECKS CANNOT PUT {} BET INTO THE 5 AM INPUT: the receipts name it".format(name.upper()), bare_day.game()["status"] == "BET" and noon_of(bare_day)[4] == "NO BET"
       and bare_day.game()["pages"][-1]["sides"]["away"]["shop"]["check"]["window"] == ("manual" if kw else "noon"), noon_of(bare_day))
unproved = [json.loads(json.dumps(r)) for r in bare_day.decisions]
for r in unproved:
    if r["type"] == "decision" and r["key"] == GAME and r["sides"]["away"]["shop"] and r["sides"]["away"]["shop"]["captured_at"] > "2026-12-20T12":
        for side_ in r["sides"].values():
            side_["shop"]["check"] = None
kept_ = [r for r in lr.one_look(unproved) if r["type"] == "decision" and r["key"] == GAME]
ok("  with nothing to name it either, its page stays and answers nothing", len(kept_) == 2 and kept_[-1]["sides"]["away"]["shop"] is None and unproved[-1] == bare_day.decisions[-1] and dl.games(kept_)[0]["status"] == "NO BET", [r["sides"]["away"]["shop"] for r in kept_])
only_noon = [r for r in full.decisions if not (r["type"] == "decision" and r["key"] == GAME and r["seen_at"] < "2026-12-20T12")]
kept_ = [r for r in lr.one_look(only_noon) if r["type"] == "decision" and r["key"] == GAME]
ok("  a game with no 5 AM page of its own is one nobody answered, not one that never was", len(kept_) == 1 and all(s["shop"] is None for s in kept_[0]["sides"].values()) and [i["kind"] for i in lr.trial(dl.games(kept_), RUN, SHUT, "2026-12-20")] != ["new"], len(kept_))
moved_day = Day(STUDY)
moved_day.check(at(5, 5)), moved_day.check(at(12, 3), SILENT, espn=LAG)
moved_day.settle()
ok("DRAFTKINGS REALLY MOVING IS NOT A HOLE: the check is whole, that game is unavailable, and it is in no pair", noon_of(moved_day) == ({"kept": 1}, False, None, False, "NO BET") and pc.unrecorded(moved_day.extra, moved_day.decisions, at(12, 10)) == []
   and ps.standing(moved_day.game(), next(c for c in pc.checks(moved_day.morning, moved_day.extra) if (c["sport"], c["window"]) == ("nba", "noon")), {r["check"]: r for r in moved_day.decisions if r["type"] == "look"}) == "UNAVAILABLE", noon_of(moved_day))

# ------------------------------------------- what 5 AM missed, and what it never answered
def without_five(how):
    """The Sunday of three added bets, with 5 AM's page never read, or unable to confirm."""
    day = Day(STUDY)
    if how == "unrecorded":
        day.check(at(5, 5), record=False)
    else:       # EDIT: ESPN's copy of DraftKings is a point off the paid price of each of the three
        day.check(at(5, 5), {}, espn={g: {"draftkings": p} for g, p in ((OKC, (-108, -110)), (CAR, (146, -174)), (NYG, (-149, 125)))})
    day.check(at(12, 3), THREE), day.settle()
    return day


for how, word in (("unrecorded", "unrecorded"), ("unconfirmed", "UNAVAILABLE")):
    day_ = without_five(how)
    g_, w_, b_, _ = figures(day_)
    adds = [g for g in g_ if g["new"] and not g["old"]]
    page_ = text(day_)
    state, words = ps.verdict(w_, g_, b_, PLAN, SPAN, "2026-12-20")
    ok("THREE BETS AT NOON AND NO 5 AM ANSWER ({}): added, asked about, and NOT ones 5 AM missed".format(how), len(adds) == 3 and {g["said"] for g in adds} == {word} and not any(g["same"] for g in adds) and ps.missed_bets(g_) == [] and state == "REVIEW REQUESTED"
       and "On 0 of 3 the 5 AM page had looked" in words and "nothing shows that 5 AM missed them" in words, ([(g["key"], g["said"], g["same"]) for g in adds], state, words))
    ok("  the report lists them apart from any it did miss, and the two strategies are compared without them", "## Added later, with no verified 5 AM answer to compare" in page_ and "## What the 5 AM check missed" not in page_
       and "| All three checks | 0 |" in page_, [l for l in page_.splitlines() if "All three" in l or l.startswith("#")])
ok("  with 5 AM's answers on record the same three are ones it missed", len(ps.missed_bets(g3)) == 3 and all(g["same"] for g in g3 if g["new"]) and "## What the 5 AM check missed" in text(three) and "## Added later" not in text(three) and "On each the 5 AM page had looked" in ps.verdict(w3, g3, b3, PLAN, SPAN, "2026-12-20")[1])

# ----------------------------------------------- an empty answer, and what a failure cost
void = Day(STUDY)
void.check(at(5, 5), empty=("nba",)), void.settle()
_, wv, _, _ = figures(void)
ok("NO NBA PRICES AT 5 AM ON A DAY WITH A GAME TO BET ON IS A GAP, and college with none that day is nothing to look at", dict(wv["nba", "morning"]["why"]) == {"partial": 1} and dict(wv["cfb", "morning"]["why"]) == {"no_game": 1} and ps.collected(wv, False) == (1, 2)
   and [r["short"] for r in void.decisions if r["type"] == "look" and r["sport"] == "nba"] == [[OKC]], [wv[s, "morning"]["why"] for s in PLAN["sports"]])
ok("  the recorder says so in its log", "and 1 it was bought for that the feed did not price" in dl._on_look(next(r for r in void.decisions if r["type"] == "look" and r["sport"] == "nba")))
paid_ = [row(trigger=t, window=w, failed="503", code="provider", capture_date="2026-12-20", charge=c, credits_used=u) for t, w, c, u in (("schedule", "noon", "charged", 1), ("schedule", "evening", "unknown", 1), ("manual", "manual", "charged", 1), ("manual", "manual", "free", 0))]
five_ = [{"type": "run", "sport": "nba", "capture_date": "2026-12-20", "captured_at": "2026-12-20T10:05:00Z", "failed": "503", "charge": "charged", "credits_used": 1}]
keep_ = ps.broken
ps.broken = lambda filed: None
spent_ = ps.figures([], five_, paid_, [], {}, STUDY, "2026-12-20")
page_ = ps.build([], five_, paid_, [], {}, STUDY, "2026-12-20")
ps.broken = keep_
ok("WHAT FAILED AND WAS CHARGED IS IN THE CREDITS, 5 AM's and the owner's too, and one nobody is sure of is said to be", [spent_["windows"]["nba", w]["credits"] for w in ("morning", "noon", "evening")] == [1, 1, 1] and dict(spent_["windows"]["nba", "morning"]["why"]) == {"provider": 1}
   and (spent_["asked"]["nba"]["checks"], spent_["asked"]["nba"]["credits"]) == (1, 1) and "| 1 (1 not certain) |" in page_, (spent_["windows"], spent_["asked"]))

# ------------------------------- every link from the purchase to the bet (the third review)
# 5 AM finds nothing, and at 12:03 three bets are paid for. Each edit breaks one link of
# OKC's, before the page is read or after, and nobody downstream may still count it.
def dropped(gid, rows):
    """EDIT: the paid file without that game's snapshot."""
    return [r for r in rows if not (r["type"] == "snapshot" and str(r["game"]["id"]) == gid)]


def no_receipt(day):
    day.extra = dropped(OKC, day.extra)


def other_price(day):
    """EDIT: the receipt has DraftKings at -150 where the page had -112."""
    day.extra = json.loads(json.dumps(day.extra))
    for r in day.extra:
        if r["type"] == "snapshot" and str(r["game"]["id"]) == OKC:
            r["prices"]["draftkings"].update(home=126, away=-150)


def off_page(day):
    """EDIT: OKC off the page and off the page's own list of what noon bought."""
    page_ = day.data["insights"]
    page_["picks"]["cards"] = [c for c in page_["picks"]["cards"] if str(c["id"]) != OKC]
    page_["games"] = [g for g in page_["games"] if str(g["id"]) != OKC]
    page_["bets"]["legs"] = [l for l in page_["bets"]["legs"] if str(l["id"]) != OKC]
    for c in page_["price_checks"]["checks"]:
        c["expect"].pop(OKC, None)


FILED = [dict(STUDY[0], plan=ps.load_plan(), fingerprint=ps.fingerprint(ps.load_plan()), method=ps.method()), STUDY[1]]      # as registered today


def three_at_noon(edit=None, after=False, up=at(12, 5)):
    day = Day(STUDY)
    day.check(at(5, 5)), day.check(at(12, 3), THREE, record=False)
    if edit and not after:
        edit(day)
    day.read(at(12, 6), up)
    if edit and after:
        edit(day)
    return day


def recorded_as(**kw):
    """What the recorder itself wrote of NBA's noon check: (whole, what is missing of OKC)."""
    look = next(r for r in three_at_noon(**kw).decisions if r["type"] == "look" and (r["sport"], r["window"]) == ("nba", "noon"))
    return look["complete"], look["absent"].get(OKC)


def linked(edit=None, after=False, up=at(12, 5)):
    """(bets added, the state, NBA noon on record whole, OKC's pair kept, whether the job is content)."""
    day = three_at_noon(edit, after, up)
    f = ps.figures(day.decisions, day.morning, day.extra, [], SHUT, FILED, "2026-12-20", at(19))
    return len(ps.added_bets(f["games"])), f["state"], f["windows"]["nba", "noon"]["recorded"], any(i["id"] == OKC for i in f["better"]), not pc.unrecorded(day.extra, day.decisions, at(12, 7))


ok("THREE BETS WITH EVERY LINK IN PLACE ask for the owner's review", linked() == (3, "REVIEW REQUESTED", 1, True, True), linked())
for what, edit in (("NO RECEIPT FOR ITS PRICE", no_receipt), ("A RECEIPT AT ANOTHER PRICE", other_price)):
    got_ = [linked(edit, after) for after in (False, True)]
    ok("{}: that bet is not one of them, and no third-bet notice goes out, whenever the receipt was lost".format(what), got_ == [(2, "UNDER WAY", 0, False, False)] * 2, got_)
ok("A PAGE FROM BEFORE THE PURCHASE shows none of it", linked(up=at(12, 2)) == (0, "UNDER WAY", 0, False, False), linked(up=at(12, 2)))
ok("  one that went up the second it was made can", linked(up=at(12, 3)) == linked(), linked(up=at(12, 3)))
ok("A GAME GONE FROM THE CARDS AND FROM THE PAGE'S OWN LIST is a hole to the study as it is to the job", linked(off_page) == (2, "UNDER WAY", 0, False, False), linked(off_page))

ok("  the recorder's own row says each of them, and why", [recorded_as(), recorded_as(edit=no_receipt), recorded_as(edit=other_price), recorded_as(up=at(12, 2)), recorded_as(edit=off_page)]
   == [(True, None), (False, pc.NO_RECEIPT), (False, "its card gives another price than the one paid for"), (False, pc.EARLY), (False, "no card, or one side of it missing")],
   [recorded_as(), recorded_as(edit=no_receipt), recorded_as(edit=other_price), recorded_as(up=at(12, 2)), recorded_as(edit=off_page)])


# The 5 AM test on file, from the same broken link: OKC's price paid for and shown, and its
# snapshot gone from the recorder's copy of the paid file. It was a new bet of the test's.
def on_trial(prices, day):
    return [i["kind"] for i in lr.trial(dl.games(lr.one_look(day.decisions, prices)), RUN, SHUT, "2026-12-20") if i["key"] == GAME]


bought_ = Day(STUDY)
bought_.check(at(5, 5), THIN)
unread = Day(STUDY)
unread.check(at(5, 5), THIN, record=False)
unread.morning = dropped(OKC, unread.morning)
unread.read(at(5, 8), at(5, 7))
ok("A 5 AM PRICE WITH NO RECEIPT IS NOT IN THE TEST ON FILE, and with one it is", (on_trial(bought_.morning, bought_), on_trial(unread.morning, unread)) == (["new"], ["unavailable"]), (on_trial(bought_.morning, bought_), on_trial(unread.morning, unread)))
ok("  the row's own word is not taken for it: nor when the receipt goes later, nor from an empty file", on_trial(dropped(OKC, bought_.morning), bought_) == on_trial([], bought_) == on_trial([], unnamed(bought_)) == ["unavailable"] and on_trial(bought_.morning, unnamed(bought_)) == ["new"])
ok("  and its page stays in the record as it was read", any(r["type"] == "decision" and r["key"] == GAME and r["sides"]["away"]["shop"] for r in unread.decisions))

# ------------------------------------------------- one bad event on the day's scoreboard
NEIGHBOR = {"id": "x", "competitions": []}      # EDIT: an event of nobody's, as the reviewer had it


def beside(events):
    """The real boards with these events in front of the NBA's."""
    keep, espn_odds._fetch_events = espn_odds._fetch_events, lambda session, sport, dates: events + CLOSE["boards"].get(sport, [])
    try:
        return closing_prices.reread(Closed(), SUN, at(9))
    finally:
        espn_odds._fetch_events = keep


sure_ = beside([])
ok("ANOTHER GAME'S BAD ENTRY DOES NOT COST OURS ITS CLOSE", len(sure_[0]) == len(SUN) and all(beside([bad]) == sure_ for bad in (NEIGHBOR, None, {}, {"id": OKC}, "x", {"id": "x", "competitions": [{"competitors": [{"homeAway": "home"}]}], "date": "?"})), (sure_[1], beside([NEIGHBOR])))
real_ = CLOSE["boards"]["nba"]
CLOSE["boards"]["nba"] = [dict(e, competitions=[]) if str(e["id"]) == OKC else e for e in real_]
rows_, notes_ = beside([])
with tempfile.TemporaryDirectory() as folder_, contextlib.redirect_stdout(io.StringIO()) as heard_:
    keep_ = closing_prices.known, closing_prices.append, closing_prices.reread
    closing_prices.known, closing_prices.append, closing_prices.reread = lambda folder: {}, lambda rows: None, lambda *a: (rows_, notes_)
    played_ = [{"key": "{}|{}".format(g["sport"], g["id"]), "sport": g["sport"], "slate": g["day"], "home": g["home"], "result": {"status": "final"}} for g in SUN]
    closing_prices.fill(played_, folder_, at(9), object())
    asked_again = [g["id"] for g in closing_prices.missing(played_, {})]
    closing_prices.known, closing_prices.append, closing_prices.reread = keep_
CLOSE["boards"]["nba"] = real_
ok("  OURS UNREADABLE IS SAID, kept without a close, and asked for again", [r["id"] for r in rows_] == [CAR] and notes_ == ["nba|{}: not among that day's finished games, of which 1 could not be read".format(OKC)]
   and "::warning title=Closing prices::still not known, and asked for again before the next report: nba|{}".format(OKC) in heard_.getvalue() and OKC in asked_again, (notes_, heard_.getvalue()))


# --------------------------------------- the 61st game (the third review): it never had a turn
def reports(listed, days=(21, 22, 23)):
    """(OKC's close, the requests each report made, the turns on file) with sixty games ESPN
    has no price for ahead of it. `listed`: whether they are on ESPN's board at all."""
    file_, calls_ = [], []
    sixty = ["9{:08d}".format(n) for n in range(60)]
    real_okc = next(e for e in CLOSE["boards"]["nba"] if str(e["id"]) == OKC)
    tab_ = [{"key": "nba|" + gid, "sport": "nba", "slate": "2026-12-20", "home": "ATL", "result": {"status": "final"}} for gid in sixty + [OKC]]

    class Only(Closed):
        def get(self, url, **kw):
            calls_[-1] += 1
            if "/events/" + OKC not in url:
                raise IOError("404")
            return super().get(url, **kw)

    def boards(session, sport, dates):
        calls_[-1] += 1
        return CLOSE["boards"]["nba"] + ([dict(real_okc, id=gid) for gid in sixty] if listed else [])

    keep = espn_odds._fetch_events, closing_prices.load, closing_prices.append
    espn_odds._fetch_events, closing_prices.load, closing_prices.append = boards, lambda *a: list(file_), lambda new, *a: file_.extend(new)
    try:
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            for day in days:
                calls_.append(0)
                closing_prices.fill(tab_, folder, at(9, day=day), Only())
    finally:
        espn_odds._fetch_events, closing_prices.load, closing_prices.append = keep
    return [r["id"] for r in file_ if r["type"] == "close"], calls_, [r for r in file_ if r["type"] == "turn"]


close_, calls_, turns_ = reports(True)
ok("A GAME PAST THE LIMIT IS ASKED ABOUT FIRST NEXT TIME: sixty with no price ahead of it cannot keep it out", close_ == [OKC] and "nba|" + OKC in turns_[0]["left"] and turns_[1]["asked"][0] != turns_[0]["asked"][0], (close_, calls_, [t["left"] for t in turns_]))
ok("  no report asks for more than the limit, a day's board included", calls_ == [closing_prices.MOST] * 3, calls_)
ok("  games ESPN does not list cost nothing, and nobody waits", (reports(False)[0], reports(False)[2]) == ([OKC], []) and max(reports(False)[1]) == 2, reports(False)[:2])
source = open(lr.__file__, encoding="utf-8").read()
ok("  no test and no search for one is given the whole record", source.count("one_look(decisions, prices)") == source.count("one_look(decisions") == 1 and "trial(once, run, shut, until) if not wants else trial_bets(once, run," in source and "= changes(once, config, shut)" in source)

print()
if _failed:
    print("{} FAILED: {}".format(len(_failed), "; ".join(_failed)))
    raise SystemExit(1)
print("price study: {} checks pass".format(_passed))
