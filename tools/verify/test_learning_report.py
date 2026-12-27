"""Regression tests for the learning reports (learning_report.py).

Run: python3 -m tools.verify.test_learning_report   (from the repo root)

WHY THIS IS PINNED. A report that calls luck a pattern does more harm than none:

  * IT CANNOT CHANGE ANYTHING. Nothing in the pipeline reads it or its register.
  * LUCK IS NOT A PATTERN. Coin flips at fair prices must not come out as worth
    testing, however many ways they are cut. A real, lasting effect must.
  * NO STATE IS CLAIMED WITHOUT ITS EVIDENCE.
  * A BETTING RULE CANNOT CHANGE QUIETLY: a new rule needs a new date. A proposed
    one runs beside it on the same games and prices, is read once at its planned
    number, and is put to the owner. Nothing adopts it.
  * A RESULT IS NOT A DECISION. Who won, whether the chance was right, whether the
    price was good and what it paid are four answers in four places.
  * MONEY NEEDS A PRICE SOMEBODY COULD HAVE HAD. Games nobody could verify count as
    forecasts, and never as a return, as evidence for a bet or in a bet's test.
  * A RULE IS CREDITED WITH WHAT IT CHANGES. The same side at the same price is a
    difference of zero, and a bet the page made earlier is the page's.
  * CALIBRATION IS SAID AGAINST HAPPENED, and nothing about the market.
  * A TEST'S CONDITIONS ARE FIXED WHEN IT BEGINS. Later tests do not move its bar.
  * A MISSING CLOSING PRICE SUPPORTS NOTHING, and every average says how many it rests on.
  * ONE CLUB IN EIGHTY ALWAYS LOOKS BAD. The furthest is set beside seasons of fair prices.
  * EVERY REPORT IS WRITTEN ONCE, and a day of failed runs does not lose one.
  * A FINISHED TEST STAYS FINISHED. Only decisions made for its own days count,
    whenever their results are posted, and its verdict is read once and kept.

The patterns are tested on MADE-UP picks with a known answer, because the thing
under test is arithmetic: real picks have no answer key. The records are the
real games of test_decision_log.

SABOTAGE: see tools/verify/README.md, "The learning reports".
"""

import contextlib
import datetime
import copy
import glob
import hashlib
import inspect
import io
import json
import os
import random
import subprocess
import sys

import closing_prices
import espn_odds
import learning_patterns as pat
import learning_report as lr
import prediction_cards as pc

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


# ------------------------------------------------------- 1. it changes nothing
readers = [os.path.relpath(p, REPO) for ext in ("py", "js", "yml", "html", "yaml") for p in
           glob.glob(os.path.join(REPO, "**", "*." + ext), recursive=True) + glob.glob(os.path.join(REPO, ".github", "workflows", "*." + ext))
           if any(w in open(p, encoding="utf-8", errors="ignore").read() for w in ("learning_report", "learning/register"))]
ok("only its tests, their fixture and its scheduled job name it",
   set(readers) <= {"learning_report.py", "tools/verify/test_learning_report.py", "tools/verify/test_decision_log.py", "tools/verify/make_fixture.py",
                      "price_study.py", "tools/verify/test_price_study.py", ".github/workflows/record-picks.yml",
                      # Its own two parts. Neither is read by anything but reports (below).
                      "learning_patterns.py", "closing_prices.py", "tools/verify/test_price_switch.py"}, sorted(set(readers)))
loaded = subprocess.run([sys.executable, "-c", "import sys, generate_stats, generate_insights, prediction_cards, bet_board, price_checks, decision_log; print(sorted(m for m in sys.modules if m in "
                         "('learning_report', 'learning_patterns', 'closing_prices')))"], cwd=REPO, capture_output=True, text=True, timeout=120)
ok("...and the site is built without loading any of it", loaded.stdout.strip() == "[]", loaded.stdout + loaded.stderr[-300:])
R = lr.load_register()
ok("every idea is in one of the seven states, and names what is known and what comes next",
   all(h["state"] in lr.STATES and h["evidence"] and h["next"] for h in R["hypotheses"]) and len({h["id"] for h in R["hypotheses"]}) == len(R["hypotheses"]))
ok("a forward test in progress names its protocol", all(h.get("test") for h in R["hypotheses"] if h["state"] == "Forward test in progress"))
ok("validated or recommended needs a finished forward test on file",
   all(h.get("test") and h.get("result") for h in R["hypotheses"] if h["state"] in ("Validated improvement", "Recommended for production")))
ok("every change in use is dated and says how to undo it", all(datetime.date.fromisoformat(c["adopted"]) and c["undo"] for c in R["changes"]))

# THE BETTING RULE AND ITS DATE. A record is grouped by RULE, so changed code
# under an old date would mix two rules into one record. If this fails after a
# change the owner approved: give RULE that day's date, then update the digest.
code = "".join(inspect.getsource(f) for f in (pc.bet, pc.judged, pc.consensus, pc.gap, pc._worth)) + repr((sorted(pc.PRODUCTION.items()), pc.ALLOWANCE, pc.CONSENSUS_MAX_AGE, pc.line_shop.EDGE_BAND,
                                                                                      pc.line_shop.QUOTE_TTL))
# Re-pinned once under the same date: the grading review of 2026-12-22 let the
# report hand a rule in. Old and new code gave the same answer to 45,000 made-up
# prices on the fixture's cards, so it is the same rule. And once more that day,
# when NO BET stopped being said without verified prices (pc.LABELS 2): over
# 400,000 made-up cards the same ones are a BET, at the same value.
PINNED = {"2026-12-22": "b3a63f8251d28937"}
CAUSES = ("no_pinnacle", "no_draftkings", "prices_disagree", "comparison_expired", "price_not_confirmed", "line_off", "no_price", "no_comparison", "one_other_book")
ok("each thing that can be missing has words of its own in the reports", len({lr.RULES[c] for c in CAUSES}) == len(CAUSES))
digest = hashlib.sha256(code.encode()).hexdigest()[:16]
ok("the betting rule is the one its date names", PINNED.get(pc.RULE) == digest, "{} {}".format(pc.RULE, digest))
page_code = inspect.getsource(pc).replace(inspect.getsource(pc.bet), "")
ok("...and the page never hands it another one", page_code.count("bet(card, key, ") == 1 and "rule=" not in page_code and pc.PRODUCTION == {
    "allowance": .02, "band": (-250, 100), "pinnacle": True}, pc.PRODUCTION)

# EVERY PROPOSAL SAYS ALL OF IT BEFORE IT IS TESTED.
ON_FILE = lr.load_filed(lr.REPORTS)
BACK = lr.withdrawals(ON_FILE)
P = next(p for p in R["proposals"] if p["id"] == "no-allowance-2")
ok("every proposal says what is wrong, on what evidence, how sure, what changes, what it should do, what could go wrong, how it is tested, "
   "what adopts it, what rejects it and how to undo it", R["proposals"] and all(lr.incomplete(p) == [] for p in R["proposals"]), [lr.incomplete(p) for p in R["proposals"]])
ok("...one that leaves any of it out is named", all(lr.incomplete(dict(P, **{f: ""})) for f in lr.FIELDS)
   and lr.incomplete(dict(P, expected={"accuracy": "x", "calibration": "y"})) == ["expected profitability"] and lr.incomplete(dict(P, rule={"weight": 2})) == ["rule: weight"])
ok("...is dated, against the rule in use, with a planned number of at least {} bets and {} days".format(lr.MIN_N, lr.MIN_DAYS), all(
    datetime.date.fromisoformat(p["registered"]) and p["against"] in PINNED and p["plan"]["bets"] >= lr.MIN_N and p["plan"]["days"] >= lr.MIN_DAYS
    and p["plan"]["by"] > p["registered"] for p in R["proposals"]) and len({p["id"] for p in R["proposals"]}) == len(R["proposals"]))

# From here on, one test: the ones taken back before they began are on file only.
R = dict(R, proposals=[P])

# ---------------------------------------------------------- 2. luck and pattern


def picks(n, edge=0.0, seed=1, days=60, late_only=False, sport="nfl"):
    """MADE UP: n picks at 60%, won at 60% plus `edge`, over `days` days."""
    rng, out = random.Random(seed), []
    for i in range(n):
        day = i * days // n
        real = .6 + (edge if not late_only or day >= days // 2 else -edge / 3)
        won = rng.random() < real
        out.append(lr._item(str(datetime.date(2026, 1, 1) + datetime.timedelta(days=day)), sport, "won" if won else "lost", .6, 1.6, -167,
                            tags={"score": rng.choice(("60–69", "70–79")), "side": rng.choice(("home", "away"))}))
    return out


alarms = 0
for seed in range(60):
    got = lr.groups(picks(400, seed=seed))
    alarms += any(lr.judge(items, len(got)) == "Worth testing" for items in got.values())
ok("fair coin flips cut every way: at most a few seasons in sixty raise a flag", alarms <= 5, alarms)
ok("a real, lasting 12-point shortfall is found", lr.judge(picks(600, -.12), 40) == "Worth testing")
ok("...and one that turned round halfway is watched, not acted on", lr.judge(picks(600, .27, late_only=True), 10) == "Continue monitoring"
   and lr.spread(picks(600, .27, late_only=True), lr.gap)[3] * 10 < .05)
ok("under 100 picks nothing is judged, however bad", lr.judge(picks(99, -.5), 1) == "Insufficient evidence")
ok("nor under twenty days", lr.judge(picks(400, -.5, days=19), 1) == "Insufficient evidence")
modest = next(p for p in (picks(400, -.05, seed=s) for s in range(99)) if .01 < lr.spread(p, lr.gap)[3] < .04)
ok("the more ways the picks were cut, the higher the bar", lr.judge(modest, 1) == "Worth testing" and lr.judge(modest, 40) == "Continue monitoring")
together = [dict(p, day=p["day"]) for p in picks(300, seed=3) for _ in range(2)]
ok("a day's games count as one draw: doubling every pick does not narrow the range",
   abs((lr.spread(together, lr.gap)[2] - lr.spread(together, lr.gap)[1]) / (lr.spread(picks(300, seed=3), lr.gap)[2] - lr.spread(picks(300, seed=3), lr.gap)[1]) - 1) < .02)
ok("Student's t, against the printed tables", all(abs(lr.reach(level, df) - want) < .001 for level, df, want in
   ((.05, 1, 12.706), (.05, 4, 2.776), (.05, 5, 2.571), (.05, 19, 2.093), (.05, 200, 1.972), (.01, 10, 3.169), (.10, 7, 1.895))) and abs(lr.tail(1.96, 4) - .1216) < .001)
rng, miss = random.Random(5), 0
for _ in range(2000):
    got = lr.spread([{"day": d, "x": rng.gauss(0, 1)} for d in range(5)], lambda i: i["x"])
    miss += not got[1] <= 0 <= got[2]
ok("...so a 95% range over five days misses one time in twenty, not one in eight", .035 < miss / 2000 < .065, miss / 2000)
ok("under five days there is no range, nor when every result is the same", lr.spread(picks(50, days=4), lr.gap) is None and lr.spread(picks(50, days=5), lr.gap)
   and lr.spread([dict(p, won=0) for p in picks(40, days=10)], lr.gap) is None)
same = lr.groups([dict(p, tags={"season": "regular"}) for p in picks(200)])
ok("a group that is the whole league is not a second look", list(same) == [("NFL", "all")], list(same))

# ------------------------------------------------------------- 3. what it prints
with contextlib.redirect_stdout(io.StringIO()):
    import tools.verify.test_decision_log as T
with open(os.path.join(HERE, "learning_fixture.json"), encoding="utf-8") as fh:
    FW = json.load(fh)
LEDGER, NOW = FW["ledger"], T.later(days=2)        # Tuesday Dec 22


def begun(proposals):
    """The registrations as they would be on file: each written the day it is dated."""
    filed = []
    for p in proposals:
        lr.file_test(filed, p, T.dl.instant(p["registered"] + "T15:00:00Z"), False, T.CONFIG)
    return filed


def text(decisions, monthly=False, now=NOW, folder=None, ledger=LEDGER, register=R, filed=None):
    return lr.build(ledger, decisions, [], None, register, T.CONFIG, now, monthly, folder, None, begun(register["proposals"]) if filed is None else filed)


def section(body, title):
    return body.split("## " + title)[1].split("\n## ")[0]


def row(body, *start):
    """The cells of the table row that starts with these."""
    return next(([c.strip() for c in line.strip("|").split("|")] for line in body.splitlines() if line.startswith("| " + " | ".join(start) + " |")), None)


body, name = text([])
ok("before the tab is live it says so, and still reports the graded picks", section(body, "Recommended bets").count("the tab is not live") == 1
   and row(body, "Published picks: NFL", "All time") and row(section(body, "Published picks at a verified price"), "NFL", "All time"))
ok("the week is the seven days that ended on Monday", name == "weekly-2026-12-22" and body.startswith("# Weekly learning report: 2026-12-15 to 2026-12-21"))
# MADE UP: the same picks and pages again, dated Wednesday, as a late report would find them.
after = [dict(r, date="2026-12-23", run_id=r["run_id"].replace(r["date"], "2026-12-23")) for r in LEDGER if r["date"] == "2026-12-20"]
sunday_ = [r for r in T.rows if r["slate"] == "2026-12-20"]
wednesday = [dict(r, slate="2026-12-23", key=r.get("key", "") + "x") for r in sunday_ if r["type"] != "boost"]
on_time, on_friday = text(sunday_), text(sunday_ + wednesday, now=T.later(days=5), ledger=LEDGER + after)
ok("A REPORT WRITTEN LATE IS THE SAME REPORT: Friday's still covers that week, and nothing after it is counted, in any table",
   after and on_friday[1] == on_time[1] and [l for l in on_time[0].splitlines()[4:] if l.startswith("|")] == [l for l in on_friday[0].splitlines()[4:] if l.startswith("|")],
   [(x, y) for x, y in zip([l for l in on_time[0].splitlines() if l.startswith("|")], [l for l in on_friday[0].splitlines() if l.startswith("|")]) if x != y][:3])
body, name = text([], monthly=True, now=T.dl.instant("2027-01-02T11:00:00Z"))
ok("the month is the one that just ended", name == "monthly-2026-12" and "December 2026" in body.splitlines()[0] and "## Month by month" in body)
ALL = lr.ledger_picks(LEDGER, T.CONFIG)
only = [i for i in ALL if i["offered"] and "2026-12-15" <= i["day"] <= "2026-12-21"]
got = section(text([])[0], "Did we name the winner?")
ok("this week and all time are two rows, each with its own count", row(got, "Published picks: all", "This week")[2] == str(len(only)) and 0 < len(only)
   and row(got, "Published picks: all", "All time")[2] == str(sum(i["offered"] and i["day"] <= "2026-12-21" for i in ALL)) and len(only) < sum(i["offered"] for i in ALL), (len(only), len(ALL)))
cap = T.CONFIG["betting_signals"]["nba"]["max_break_even"]
held = [i for i in ALL if not i["offered"]]
ok("a lean the site graded and never offered (past the price limit) is apart from the picks", held and all(1 / i["decimal"] > T.CONFIG["betting_signals"][i["sport"]]["max_break_even"] for i in held)
   and row(got, "Graded, never offered", "All time")[2] == str(sum(i["day"] <= "2026-12-21" for i in held)) and cap < 1, len(held))
flagged = copy.deepcopy(LEDGER)
hit = next(r for g in lr.signal_report.latest_run_rows(flagged).values() for r in g if lr.ledger_picks([r], T.CONFIG) and lr.ledger_picks([r], T.CONFIG)[0]["offered"])
hit["flags"] = ["unverified_starter"]
ok("...and so is one on a game the site held back", sum(i["offered"] for i in lr.ledger_picks(flagged, T.CONFIG)) == sum(i["offered"] for i in ALL) - 1)


# LINE MOVEMENT RESTS ON SETTLED PICKS (backlog 85). A PENDING pick carries a movement as real
# looking as a settled one's, and four bowl games filed under two wrong days, then graded on
# their own, were counted three times each: 100 college picks printed where 92 were settled.
def moved(day, game, verdict, delta, run="10:00:00Z"):
    """MADE UP: one ledger row, with nothing on it that this figure does not read."""
    return {"date": day, "sport": "cfb", "gamePk": str(game), "status": "recorded", "bet_type": "moneyline", "verdict": verdict, "clv_first_delta": delta, "run_id": day + "T" + run}


SETTLED = [moved("2027-02-0{}".format(d), d, v, x) for d, v, x in ((1, "HIT", .01), (2, "MISS", -.02), (3, "PUSH", .04), (4, "HIT", 0.0), (5, "MISS", .02), (6, "HIT", 0.0))]
WHOLE = lr.closing(SETTLED)
ok("a win, a loss and a push each count toward line movement, and so does a price that did not move", [r[:3] for r in WHOLE] == [["College", 6, "+0.83 points"]], WHOLE)
ok("  over the range a day's picks give together", WHOLE[0][3] == lr.span(lr.spread([{"day": r["date"], "x": r["clv_first_delta"]} for r in SETTLED], lambda i: i["x"])) != "—", WHOLE)
UNSETTLED = ("PENDING", "UNRESOLVED", "POSTPONED", "UNPRICED", None)
ok("a pick that is not settled does not, whatever movement it carries", all(lr.closing(SETTLED + [moved("2027-02-06", 7, v, .5)]) == WHOLE for v in UNSETTLED)
   and lr.closing([moved("2027-02-06", 7, v, .5) for v in UNSETTLED]) == [], [lr.closing(SETTLED + [moved("2027-02-06", 7, v, .5)]) for v in UNSETTLED])
stranded = [moved(day, 6, "PENDING", x) for day, x in (("2027-01-30", 0.0), ("2027-01-31", -.0173))]
ok("A GAME LEFT PENDING ON TWO EARLIER DAYS AND SETTLED ON ITS OWN COUNTS ONCE, on the day it was settled", lr.closing(stranded + SETTLED) == lr.closing(SETTLED + stranded) == WHOLE
   and lr.closing(stranded + SETTLED, until="2027-01-31") == [], lr.closing(stranded + SETTLED))
gone = moved("2027-02-06", 8, "HIT", None)
ok("a settled pick with no movement on file is left out, and is not a zero", lr.closing(SETTLED + [gone, {k: v for k, v in gone.items() if k != "clv_first_delta"}]) == WHOLE)
ok("the first and the last day asked for are both in it, and nothing past them", [r[:3] for r in lr.closing(SETTLED, since="2027-02-02", until="2027-02-03")] == [["College", 2, "+1.00 points"]]
   and lr.closing(SETTLED, since="2027-02-07") == [], lr.closing(SETTLED, since="2027-02-02", until="2027-02-03"))
waiting = [dict(r, verdict="PENDING", clv_first_delta=.3, run_id=r["date"] + "T05:00:00Z") for r in SETTLED]
empty = [{"date": "2027-02-06", "sport": "cfb", "status": "no_picks", "run_id": "2027-02-06T23:00:00Z"}]
ok("a day speaks through its latest run with picks: an earlier look at it, or a later one that found none, changes nothing", lr.closing(waiting + SETTLED + empty) == WHOLE, lr.closing(waiting + SETTLED + empty))
ok("  ...and a result that run no longer stands by is not brought back from an older one",
   [r[:2] for r in lr.closing(SETTLED + [moved("2027-02-06", 6, "UNRESOLVED", 0.0, run="12:00:00Z")])] == [["College", 5]])
for v in ("HIT", "MISS", "PUSH") + UNSETTLED:
    one, other = lr.closing([moved("2027-02-06", 7, v, .0123)]), lr.signal_report.clv_record_lines([moved("2027-02-06", 7, v, .0123)])
    ok("  the ledger's own line and this one agree on whether {} counts".format(v or "a row with no verdict"), bool(one) == bool(other) and (not one or one[0][1] == 1 and "+1.23pp" in other[1]), (one, other))
stood = [r for g in lr.signal_report.latest_run_rows(LEDGER).values() for r in g if r["sport"] == "cfb" and r.get("clv_first_delta") is not None]
ok("THE REPORT PRINTS THE SETTLED COUNT: on the real rows of those four games' week it says 4 college picks, not 12",
   (len(stood), sum(r["verdict"] == "PENDING" for r in stood)) == (12, 8) and row(section(text([])[0], "Did we beat the market?"), "College")[1] == "4",
   (len(stood), row(section(text([])[0], "Did we beat the market?"), "College")))

# ------------------------------------------------- 4. four answers, four places
CLOSE = {("nfl", "2026-12-20", "WAS"): (.70, .30)}      # MADE UP closing chance: 70% for WAS
WITH = T.one + T.dl.settle(T.one, T.answer(), T.day2)
body = text(WITH)[0]
part = section(body, "Recommended bets")
ok("a recommended bet is counted as one: WAS at -185, lost", row(part, "Recommended bets", "All time")[2:7] == ["1", "0–1–0", "0 / 0", "−1.0", "−100.0%"]
   and "BET 1, NO BET 7, UNAVAILABLE 1" in part and row(part, "Recommended bets", "All time")[8] == "Too few to judge", part[:900])
ok("...with how long anyone had to take it", "On the page for 8 minutes at the middle bet" in part)
ok("the week it happened and all time are apart", row(section(text(WITH, now=T.later(days=16))[0], "Recommended bets"), "Recommended bets", "This week")[2] == "0"
   and row(section(text(WITH, now=T.later(days=16))[0], "Recommended bets"), "Recommended bets", "All time")[2] == "1")
TAB = T.dl.games(WITH)
bets, passed = lr.sides(TAB, "BET", CLOSE), lr.sides(TAB, "NO BET", CLOSE)
ok("A LOSING BET CAN BE A GOOD ONE: at a 70% close, -185 was worth +7.8%, and it is a good price that lost",
   abs(bets[0]["close"] - (.70 * (1 + 100 / 185) - 1)) < 1e-6 and lr.quality("Bet", bets)[0][1:3] == [0, 1] and lr.quality("Bet", bets)[1][1:3] == [0, 0], lr.quality("Bet", bets))
ok("...the away side is priced from its own chance", abs(lr._at_close({"key": T.WAS, "sport": "nfl", "slate": "2026-12-20", "home": "WAS"}, {"key": "away", "decimal": 3.0}, CLOSE) + .1) < 1e-9)
short = lr.sides(TAB, "BET", {("nfl", "2026-12-20", "WAS"): (.60, .40)})
ok("...and a winning one can be a poor one", lr.quality("Bet", [dict(short[0], outcome="won", won=1)])[1][1:3] == [1, 0])
fwd = section(body, "Did we name the winner?")
priced_out = [dict(copy.deepcopy(r)) for r in T.first]
for r in priced_out:
    if r.get("key") == T.WAS:
        r["market"] = None
        for s in r["sides"].values():
            s.update(american=None, decimal=None, market=None, break_even=None, value=None, status="UNAVAILABLE", code="no_price")
plain = T.first + T.dl.settle(T.first, T.answer(), T.day2)
bare = priced_out + T.dl.settle(priced_out, T.answer(), T.day2)
a, b = (row(section(text(r)[0], "Did we name the winner?"), "Picks tab: likely winners", "All time") for r in (plain, bare))
ok("a wrong winner on a game with no price is still wrong", a[2:6] == b[2:6] == ["9", "0", "9", "55.6%"], (a, b))
a, b = (row(section(text(r)[0], "Did we beat the market?"), "Picks tab: likely winners", "All time") for r in (plain, bare))
ok("...and is not set against a price it did not have", (a[2], b[2]) == ("9", "8") and a[5] != b[5], (a, b))
late = T.rows_ + [T.dl._result("result", T.J, *T.score(20, 27), T.later(days=9))]
got = section(text(late, now=T.later(days=10))[0], "Did we name the winner?")
ok("“Winner unclear” is counted as naming no winner, and in no percentage", row(got, "Picks tab: our models", "All time")[2:5] == ["2", "1", "0"]
   and row(got, "Picks tab: likely winners", "All time")[3:5] == ["0", "1"], row(got, "Picks tab: our models", "All time"))
ok("...nor is a chance printed as a range judged as one", lr.stated(T.dl.games(late)) == [] and len(lr.stated(TAB)) == 6, len(lr.stated(TAB)))
got = row(section(body, "Did we beat the market?"), "Win Model")
ours = lr.stated(TAB)
ok("our chance is scored against the market's on the same games", got[1] == "6" and abs(float(got[3]) - sum(-lr.math.log(i["ours"] if i["home"] else 1 - i["ours"]) for i in ours) / 6) < 1e-4, got)


def unsure(data):
    for g in data["insights"]["games"]:
        if g["home"]["abbr"] == "WAS":
            g["reliability"] = {"level": "reduced", "reason": "unverified_starter", "why": ["x"]}


away, _ = T.capture(T.page(was=-185, change=unsure), [], T.NOW, T.BUILT)
away += T.dl.settle(away, T.answer(), T.day2)
got = text(away)[0]
ok("UNAVAILABLE is in no betting table, and is listed with why", row(got, "Recommended bets", "All time")[2] == "0" and sum(int(r[2]) for r in lr.passes(lr.sides(T.dl.games(away), "NO BET", {}))) == 7
   and row(got, "Starting quarterback unverified", "1", "1") and row(got, "The book's price moved after the comparison", "1", "1"), section(got, "Data and grading problems"))
tie = T.one + T.dl.settle(T.one, T.answer({T.WAS: T.score(20, 20)}), T.day2)
got = row(section(text(tie)[0], "Recommended bets"), "Recommended bets", "All time")
ok("a push is a stake that came back: counted, no units, and the same in the log's own summary", got[2:7] == ["1", "0–0–1", "0 / 0", "+0.0", "+0.0%"]
   and "Recommended bets 1: 0 won, 0 lost, 1 pushed" in T.dl.report(tie), got)
gone = T.one + T.off
ok("a bet given back is counted, and in no return", row(section(text(gone)[0], "Recommended bets"), "Recommended bets", "All time")[2:7] == ["1", "0–0–0", "1 / 0", "—", "—"])

# ------------------------------------------------------- 5. what we passed on
part = section(body, "What we passed on")
ok("what we passed on is apart, by reason, called hypothetical, and not judged on seven games",
   "Hypothetical" in part and "Only passes on verified prices" in part and "| The price needs more than the market's chance | " in part and part.count("Insufficient evidence") >= 1 and "Prevents losses" not in part and "| bet |" not in part, part)
won = [g for g in T.dl.games(T.rows)]
hyp = lr.sides(won, "NO BET", {})
rows = lr.passes(hyp)
ok("...with the return those prices would have paid", abs(sum(p["profit"] for p in hyp if p["outcome"]) - sum(int(r[2]) * float(r[3].replace("−", "-").rstrip("%")) / 100 for r in rows)) < .02, rows)


def many(outcome, n=150):
    """The same settled pass on many days: MADE UP repeats of one real game."""
    p = next(p for p in hyp if p["outcome"] == outcome)
    return [dict(p, code="price_too_short", day=str(datetime.date(2026, 1, 1) + datetime.timedelta(days=i % 50))) for i in range(n)]


ok("a reason whose passes keep losing is marked as preventing losses", lr.passes(many("lost", 140) + many("won", 10))[0][-1] == "Prevents losses")
close = [dict(g, day=str(datetime.date(2026, 1, 1) + datetime.timedelta(days=i * 7 % 50))) for i, g in enumerate(many("lost", 62) + many("won", 88))]
ok("...one a little behind is no measurable effect", lr.passes(close)[0][3].startswith("−") and lr.passes(close)[0][-1] == "No measurable effect yet", lr.passes(close))
ok("...and one whose passes keep winning, as worth a looser test", "looser" in lr.passes(many("won", 140) + many("lost", 10))[0][-1])
shuffled = lambda items: [dict(g, day=str(datetime.date(2026, 1, 1) + datetime.timedelta(days=i * 7 % 50))) for i, g in enumerate(items)]     # noqa: E731
faint = next(m for m in (shuffled(many("lost", k) + many("won", 150 - k)) for k in range(60, 120)) if lr.spread(m, lr.back)[0] < 0 and .006 < lr.spread(m, lr.back)[3] < .04)
ok("...the more reasons are weighed at once, the higher the bar", [lr.weigh(faint, n_)[0] for n_ in (1, 10)] == [lr.SAVES, "No measurable effect yet"], lr.weigh(faint))
ok("...and beside it, what the prices alone expected, whoever won", lr.margin(many("lost", 3)) == lr.margin([dict(i, won=1, outcome="won") for i in many("lost", 3)]) and abs(
    lr.margin(many("lost", 3)) - (many("lost", 1)[0]["fair"] * many("lost", 1)[0]["decimal"] - 1)) < 1e-9 and [r[6] for r in rows] == [lr.pct(lr.margin(m), True) for _, m in lr.by_reason(hyp)], [r[6] for r in rows])
ok("...right to pass goes by the closing price, whatever the score", lr.passes([dict(p, close=-.03) for p in many("won", 3)] + [dict(p, close=.01) for p in many("lost", 1)])[0][5] == "3 of 4; 4 of 4 known (100%)")
ok("...with how many closing prices that rests on, and none is not zero", lr.passes([dict(p, close=-.03) for p in many("won", 1)] + many("lost", 3))[0][5] == "1 of 1; 1 of 4 known (25%)"
   and lr.passes(many("lost", 3))[0][5] == "0 of 3 known (0%)", lr.passes(many("lost", 3))[0][5])
b = [dict(many("won", 1)[0], price=-150, decimal=1.6667, profit=.6667, close=.02), dict(many("lost", 1)[0], price=300, decimal=4.0, profit=-1.0, close=.01)]
got = lr.comparable(b, [dict(many("lost", 1)[0], price=-160, profit=-1.0, close=-.04), dict(many("won", 1)[0], price=-120, profit=.8333, close=-.02), dict(many("won", 1)[0], price=-900, profit=.11, close=.05)])
ok("a bet is set against passes at a similar price only, and one with none like it is left out", len(got) == 1 and abs(got[0]["x"] - (.6667 - (-1 + .8333) / 2)) < 1e-6
   and abs(got[0]["c"] - .05) < 1e-9, got)

# ---------------------------------------------------------- 6. boosted tickets
got = section(text(T.rows)[0], "Boosted tickets")
ok("FIVE PROMOS, TWO TICKETS: counted once each, and never called a recommendation or anyone's wager", row(got, "All time")[1:4] == ["2", "3", "0 of 2"]
   and row(got, "All time")[5:7] == ["−2.0", "−2.0"] and "no recommendation and no wager" in got, row(got, "All time"))
paid = T.dl.tickets(T.win)
got = row(section(text(T.win)[0], "Boosted tickets"), "All time")
ok("...with and without the boost side by side", got[3] == "2 of 2" and float(got[6]) > float(got[5]) > 0 and abs(float(got[6]) - sum(t["profit"] for t in paid)) < .06, got)

# THE REVIEWER'S CASE (2026-12-22). The old report counted reference tickets the page
# had turned down: five NO BET promos, each with legs it could have used, printed as
# "5 settled, 0 cashed, -5.0 units" beside a bets table that rightly said none.
# EDIT: only three legs shopped, each 6 points under its own no-vig chance.


def turned_down(data):
    for leg in data["insights"]["bets"]["legs"]:
        if leg["side"] not in ("ATL", "NYG", "CIN"):
            leg.pop("shop", None)
        if leg.get("shop"):
            leg["shop"]["fair"] = leg["fair"] - .06


def boosts_of(change, seen, up):
    raw = T.capture(T.page(change=change), [], T.dl.instant(seen), up)[0]
    settled = raw + T.dl.settle(raw, T.answer(), T.day2)
    mine = [r for r in raw if r["type"] == "boost"]
    return ({r["status"] for r in mine}, len(mine), len({tuple(sorted(l["id"] for l in r["legs"])) for r in mine if r["legs"]}),
            T.dl.tickets(settled), section(text(settled)[0], "Boosted tickets"))


none = "None recorded from the Picks tab yet."
said_, promos, sets, graded, got = boosts_of(turned_down, "2026-12-20T10:12:00Z", "2026-12-20T10:11:40Z")
ok("A TICKET THE PAGE TURNED DOWN IS NOT A LOSS: five promos with no BET are no tickets and no units, in the week they were played",
   "BET" not in said_ and (promos, sets, graded) == (5, 0, []) and none in got and "2026-12-15 to 2026-12-21" in text([])[0], (said_, promos, sets, graded, got))
said_, promos, sets, graded, got = boosts_of(None, "2026-12-20T10:26:00Z", "2026-12-20T10:25:00Z")
ok("...nor one on prices that had run out", (said_, promos, graded) == ({"UNAVAILABLE"}, 5, []) and none in got, (said_, promos, graded))
said_, promos, sets, graded, got = boosts_of(None, "2026-12-20T10:12:00Z", "2026-12-20T10:11:40Z")
ok("...and the same day's five BETs are two tickets, this week and in all", (said_, promos, len(graded)) == ({"BET"}, 5, 2)
   and [row(got, w)[1:4] for w in ("This week", "All time")] == [["2", "3", "0 of 2"]] * 2, (said_, promos, len(graded), got))

# --------------------------------------------------------- 7. rules under test
sunday = [dict(copy.deepcopy(r)) for r in T.first]
EARLY = dict(P, registered="2026-12-19")


def near(share):
    """The real Sunday, with WAS's price a little better than its chance but inside
    the allowance: today's rule passes and the proposed one bets."""
    src = T.page(was=-220)
    rows_, _ = T.capture(src, [], T.NOW, T.BUILT)
    return rows_ + T.dl.settle(rows_, T.answer({T.WAS: T.score(24, 20)} if share else {}), T.day2)


N = near(True)
at = next(r for r in N if r.get("key") == T.WAS)["sides"]["home"]
ok("fixture: WAS at -220 is a pass inside the allowance", (at["status"], at["code"]) == ("NO BET", "inside_allowance"), (at["status"], at["code"]))
got = lr.trial(T.dl.games(N), EARLY, CLOSE)
diff = [i for i in got if i["old"] != i["new"]]
count = lambda items: dict(lr.collections.Counter(i["kind"] for i in items))     # noqa: E731
ok("THE PROPOSED RULE ON THE SAME GAMES AND PRICES: every game compared, one different, worth its own profit less nothing, and the one nobody could verify is neither",
   count(got) == {"unchanged": 10, "unavailable": 1, "new": 1} and [(i["key"], i["old"], i["new"]) for i in diff] == [(T.WAS, None, "home")] and abs(diff[0]["x"] - 100 / 220) < 1e-6
   and abs(diff[0]["c"] - (.7 * (1 + 100 / 220) - 1)) < 1e-6 and all(i["x"] == i["c"] == 0 for i in got if i not in diff), diff)
ok("...the rule in use, run the same way, gives back what the page said", all(lr._choice(g["primary"], None) == (g["side"]["key"] if g["status"] == "BET" else None) for g in TAB if g["primary"]))
ok("...games from before it was written down are never used", lr.trial(T.dl.games(N), dict(P, registered="2026-12-20"), CLOSE) == [])
ok("...nor games under another rule", lr.trial(T.dl.games(N), dict(EARLY, against="2026-01-01"), CLOSE) == [])
hidden, _ = T.capture(T.page(was=-220), [], T.NOW, "2026-12-20T10:17:04Z")
ok("...nor a price that had run out before the page went up", not [i for i in lr.trial(T.dl.games(hidden), EARLY, CLOSE) if i["new"]])


def run_of(n, c, x, days_=40, noise=.066, seed=4):
    """MADE UP: n different bets worth `c` at the close, with the spread measured
    on real prices, and `x` units each."""
    r_ = random.Random(seed)
    return [{"day": str(datetime.date(2027, 1, 1) + datetime.timedelta(days=i * days_ // n)), "key": str(i), "old": None, "new": "home",
             "x": x, "c": r_.gauss(c, noise)} for i in range(n)]


plan = lambda items, place=1, today="2027-06-01": lr.verdict(items, P, place, today)[0]     # noqa: E731
ok("NO VERDICT BEFORE THE PLANNED NUMBER, however good it looks", plan(run_of(99, .2, 1.0)) == "Under test" and plan(run_of(150, .2, 1.0, days_=19)) == "Under test")
ok("a real gain at the planned number goes to the owner, and says it changes nothing by itself", plan(run_of(100, .03, .1)) == "Your decision"
   and "unless you approve" in lr.verdict(run_of(100, .03, .1), P, 1, "2027-06-01")[1])
ok("...the same gain with no units behind it does not, nor units with no gain at the close", plan(run_of(100, .03, -.1)) == "Rejected" and plan(run_of(100, -.03, .5)) == "Rejected")
ok("only the planned number is read: a good run after it does not rescue it", plan(run_of(100, -.01, .1) + [
    dict(i, day="2027-03" + i["day"][7:] if i["day"] < "2027-02" else "2027-04" + i["day"][7:], key="z" + i["key"]) for i in run_of(300, .2, 1.0, days_=59)]) == "Rejected")
turned = [dict(i, c=i["c"] + (.12 if i["day"] < "2027-01-21" else -.05)) for i in run_of(100, 0, .1)]
ok("...nor does a gain that was all in the first half", lr.spread(turned, lambda i: i["c"])[1] > 0 and plan(turned) == "Rejected")
edge = next(r_ for r_ in (run_of(100, .016, .1, seed=s) for s in range(200)) if .012 < lr.spread(r_, lambda i: i["c"])[3] < .04 and plan(r_) == "Your decision")
ok("a later test starts with a higher bar", plan(edge, 1) == "Your decision" and plan(edge, 10) == "Rejected")
ok("...and all the tests there could ever be share one chance in twenty", lr.bar(1) == .025 and all(lr.bar(n + 1) < lr.bar(n) for n in range(1, 50)) and .049 < sum(map(lr.bar, range(1, 5000))) < .05)
ok("too rare to matter by its deadline is an answer", plan(run_of(12, .2, 1.0), today="2028-01-01") == "Rejected")
lucky = sum(plan(run_of(100, 0, .1, seed=s)) == "Your decision" for s in range(200))
ok("a rule worth nothing reaches the owner less than one time in forty", lucky <= 8, lucky)
holes = [dict(i, c=None) if n % 8 == 0 else i for n, i in enumerate(run_of(130, .03, .1))]
ok("one with a closing price missing from more than a tenth of its bets is no fair sample, however good the rest look", lr.verdict(holes, P, 1, "2027-06-01")[0] == "Rejected"
   and "had no result or closing price" in lr.verdict(holes, P, 1, "2027-06-01")[1] and plan([i for i in holes if i["c"] is not None]) == "Your decision", lr.verdict(holes, P, 1, "2027-06-01")[1])
got = section(text(N, register=dict(R, proposals=[EARLY]))[0], "Would another rule have done better?")
ok("the report shows it beside the rule in use, with no verdict", row(got, P["title"])[2:5] == ["9", "1", "+0.5"] and "0 of 100" in got or "1 of 100" in got, got)
got = text(N, register=dict(R, proposals=[dict(EARLY, undo="")]))[0]
ok("a proposal that does not say how to undo it is not tested, and is listed", "is not tested: it does not say undo" in got and "None under test" in got)
full = section(text(N, monthly=True, now=T.dl.instant("2027-01-02T11:00:00Z"))[0], "Would another rule have done better?")
ok("the monthly report prints everything a proposal has said", all("- **{}:**".format(f.replace("_", " ").capitalize()) in full for f in lr.FIELDS))

# 7b. ITS LAST DAY. First the reviewer's own numbers: 99 bets by December 31, 2027.
upto = [dict(day=str(datetime.date(2027, 8, 1) + datetime.timedelta(days=i)), key=str(i), old=None, new="home", x=1 if i % 5 else -1, c=.03 if i % 2 else .01) for i in range(99)]
one_more = lambda day, **kw: upto + [dict(upto[0], day=day, key="100", **kw)]     # noqa: E731
ok("THE LAST DAY IS THE LAST DAY: 99 by then is rejected, a 100th on it goes to the owner, and one the day after changes nothing",
   [plan(i, today="2028-01-04") for i in (upto, one_more("2027-12-31"), one_more("2028-01-01"))] == ["Rejected", "Your decision", "Rejected"])
ok("...neither in the state nor in a word or number of the evidence", lr.verdict(upto, P, 1, "2028-01-04") == lr.verdict(one_more("2028-01-01"), P, 1, "2028-01-04")
   and lr.verdict(upto, P, 1, "2028-01-04")[2]["different"] == 99 and "Only 99 of 100" in lr.verdict(upto, P, 1, "2028-01-04")[1], lr.verdict(one_more("2028-01-01"), P, 1, "2028-01-04")[1])
ok("...and a bet from the day it was registered, or before, is not in it either", plan(one_more(P["registered"]), today="2028-01-04") == "Rejected")
ok("...the last day itself is not over until it has been seen", plan(upto, today="2027-12-30") == "Under test" and plan(upto, today="2027-12-31") == "Rejected")
inside = lambda by: len(lr.trial(T.dl.games(N), dict(EARLY, plan=dict(P["plan"], by=by)), CLOSE))     # noqa: E731
ok("...the games themselves are cut at it, by the day of the decision", (inside("2026-12-20"), inside("2026-12-19")) == (9, 0), (inside("2026-12-20"), inside("2026-12-19")))
packed = [dict(i, day=str(datetime.date(2027, 8, 1) + datetime.timedelta(days=n // 10))) for n, i in enumerate(one_more("2027-12-31"))]
ok("100 bets on ten days wait for twenty days, and are then read", plan(packed) == "Under test" and plan(packed + [dict(upto[n], day="2027-09-{:02}".format(n + 1), key="s" + str(n)) for n in range(12)]) == "Your decision")


# Then whole reports, week after week, on real rows. EDIT: the WAS decision and result
# of N moved to other days, each its own game, with a closing price made up for each.
def on(day, score=(24, 20)):
    mine = [r for r in N if r.get("key") == T.WAS and (r["type"] == "decision" or score)]
    return [dict(copy.deepcopy(r), key="nfl|" + day, id=day, slate=day, start=day + "T18:00:00Z",
                 **({} if r["type"] == "decision" else {"home_score": score[0], "away_score": score[1], "winner": "home" if score[0] > score[1] else "away"})) for r in mine]


SIX = dict(EARLY, plan={"bets": 6, "days": 6, "by": "2027-01-15"})
FIVE = [r for d in ("05", "06", "07", "08", "09") for r in on("2027-01-" + d)]
with T.tempfile.TemporaryDirectory() as shut_:
    os.makedirs(os.path.join(shut_, "live"))
    with open(os.path.join(shut_, "live", "closing.jsonl"), "w", encoding="utf-8") as fh:
        for d in range(1, 32):
            home = -330 - 5 * (d % 4)
            fh.write(json.dumps({"key": "nfl|x" + str(d), "fact": {"sport": "nfl", "id": str(d), "home": "WSH", "away": "ATL", "start": "2027-01-{:02}T18:00Z".format(d),
                     "books": [{"provider": "DraftKings", "basis": "close", "home_close": home, "away_close": -home - 60}]}}) + "\n")

    def told(decisions, tuesday, book, folder=shut_, others=0, by=None):
        """(state, the whole row) as that Tuesday's report prints it."""
        mine = dict(SIX, plan=dict(SIX["plan"], by=by)) if by else SIX
        body_ = lr.build([], decisions, [], None, dict(R, proposals=[mine] + [dict(SIX, id="other" + str(i), title="Other") for i in range(others)]), T.CONFIG,
                         T.dl.instant(tuesday + "T12:00:00Z"), False, folder, book, begun([mine] + [dict(SIX, id="other" + str(i), title="Other") for i in range(others)]))[0]
        line = row(section(body_, "Would another rule have done better?"), P["title"])
        return line[6], line, body_

    book = []
    ok("five by the last day: rejected in the next report", told(FIVE, "2027-01-19", book)[0] == "Rejected", told(FIVE, "2027-01-19", [])[1])
    ok("...AND STILL REJECTED, WORD FOR WORD, after a sixth on the 16th and in every later week",
       len({tuple(told(FIVE + on("2027-01-16") + on("2027-01-20"), t, book)[1]) for t in ("2027-01-19", "2027-01-26", "2027-02-02", "2027-06-01")} | {tuple(told(FIVE, "2027-01-19", [])[1])}) == 1 and len(book) == 1,
       [told(FIVE + on("2027-01-16"), t, book)[1] for t in ("2027-01-19", "2027-06-01")])
    ok("...even worked out afresh, with nothing on file", told(FIVE + on("2027-01-16"), "2027-06-01", [])[0] == "Rejected")
    book, open_ = [], FIVE + on("2027-01-15", None)
    got = told(open_, "2027-01-19", book)
    ok("A BET MADE IN TIME WITH NO RESULT YET IS WAITED FOR, not counted out", got[0] == "Under test" and "Waiting until 1 result" in got[1][7] and book == [], got[1])
    ok("...a result can be corrected for a week, so one posted at once waits too", told(FIVE + on("2027-01-15"), "2027-01-19", book)[0] == "Under test" and book == [])
    got = told(FIVE + on("2027-01-15"), "2027-01-26", book)
    ok("...then it counts on the day it was made, however late it was posted", got[0] == "Your decision" and got[1][2:4] == ["6", "6"] and len(book) == 1, got[1])
    never = told(open_, "2027-01-26", [])
    ok("...and one never posted is left out, of the figures too", never[0] == "Rejected" and "1 without a result or a closing price" in never[1][7] and never[1][2:4] == ["6", "5"], never[1])
    early = [told(FIVE + on("2027-01-15"), t, [], by="2027-03-31") for t in ("2027-01-19", "2027-01-26")]
    ok("...the same when the planned number comes long before the last day", [e[0] for e in early] == ["Under test", "Your decision"] and "Waiting until 1 result" in early[0][1][7], [e[1] for e in early])
    kept, six = got[1], FIVE + on("2027-01-15")
    lost_run = [r for d in range(17, 24) for r in on("2027-01-" + str(d), (3, 30))]
    ok("A FINISHED TEST STAYS FINISHED: a losing run after it, ten more rules, or no price file, and its row does not move",
       [told(six + lost_run, "2027-02-02", book)[1], told(six, "2027-02-09", book, others=10)[1], told(six, "2027-02-16", book, folder=None)[1]] == [kept] * 3
       and [v["proposal"] for v in book].count(P["id"]) == 1)
    crowded = []
    ok("LATER TESTS DO NOT MOVE ITS BAR: with ten more registered before it is read, it says the same, word for word, at the first test's bar", told(six, "2027-01-26", crowded, others=10)[1] == kept
       and [(v["place"], v["figures"]["bar"]) for v in crowded if v["proposal"] == P["id"]] == [(1, lr.bar(1))] and sorted(v["place"] for v in crowded) == list(range(1, 12)), [(v["proposal"], v["place"]) for v in crowded])
    ok("...where working it out again would have changed it", told(six, "2027-02-16", [], folder=None)[0] == "Under test")
    changed = [dict(r, type="correction", home_score=20, away_score=24, winner="away", was={k: r[k] for k in ("status", "home_score", "away_score", "winner")}) if r["type"] == "result" and r["slate"] == "2027-01-05" else r for r in six]
    got = told(six + [r for r in changed if r["type"] == "correction"], "2027-02-02", book)
    ok("...a score changed after that is put to the owner, not worked in", got[1] == kept and "was read on 1 result that changed afterwards" in got[2] and "changed afterwards" not in told(six, "2027-02-02", book)[2], got[1])
    ok("...what is kept says what was read, by which rule, at which bar", (book[0]["read_to"], book[0]["place"], book[0]["plan"]["by"], len(book[0]["figures"]["games"]),
       book[0]["figures"]["games"][-1]["day"]) == ("2027-01-25", 1, "2027-01-15", 6, "2027-01-15"), book[0])
    ok("a report for an earlier week, made up after it, does not know the verdict yet", told(six, "2027-01-12", book)[0] == "Under test")
    after_ = [dict(book[0], read_to="2027-02-01")]
    ok("...and when it reaches one of its own, only the first is on file", told(six, "2027-01-26", after_)[0] == "Your decision" and len(after_) == 1, len(after_))
    got = told(FIVE, "2027-01-22", [], by="2027-01-20")
    ok("...nor does one written after the last day close it on days it has not seen", got[0] == "Under test" and "No verdict before then" in got[1][7], got[1])

# ------------------------------------------------------- 8. the owner's questions
sun = lambda rows_: [r for r in rows_ if r["slate"] == "2026-12-20"]     # noqa: E731    Monday's game had no page of its own here


def asked(body_):
    """{number: (question, answer)} as the report prints them."""
    return {int(n): (q, a) for n, q, a in lr.re.findall(r"(?m)^(\d+)\. \*\*(.+?)\*\* (.+)$", section(body_, "Your questions"))}


weekly_, monthly_ = text(sun(WITH), folder=None)[0], text(sun(WITH), monthly=True, now=T.dl.instant("2027-01-02T11:00:00Z"))[0]
ok("EVERY REPORT, WEEKLY OR MONTHLY, ANSWERS THE OWNER'S TEN QUESTIONS FIRST AND IN ORDER, then the two kept from before", all(
    [q for _, (q, _) in sorted(asked(b).items())] == list(lr.QUESTIONS) and len(lr.QUESTIONS) == 12 and all(len(a) > 5 for _, a in asked(b).values())
    and b.index("## Your questions") < b.index("# Part 1") for b in (weekly_, monthly_, text([])[0])), asked(weekly_))
heads = [l for l in weekly_.splitlines() if l.startswith("# Part")]
ok("...then forecasts, bets, passes, what could not be judged and boosted tickets, each in its own part", heads == [
    "# Part 1: Forecasts", "# Part 2: Bets", "# Part 3: Passes", "# Part 4: What could not be judged", "# Part 5: Boosted tickets"], heads)
Q = {n: a for n, (_, a) in asked(weekly_).items()}
print("asks: " + " | ".join(lr.QUESTIONS[:10]))
ok("what was predicted is said before how it went, each list with what its prices expected", Q[1].startswith("This week: ") and "expected" in Q[1] and "Bets recommended: 1." in Q[1] and "right" not in Q[1]
   and " right (" in Q[2] and "where prices expected" in Q[2] and "Bets this period: 0 won, 1 lost" in Q[2], (Q[1], Q[2]))
ok("one lost bet is told as one lost bet, and as too early to say", Q[5].startswith("Too early to say. 1 recommended, 1 finished.") and "Return: −1.0 units" in Q[5] and "too few to call" in Q[5], Q[5])
ok("...whose price is worth nothing anybody knows, with no closing price on file", "No closing price is known for any of the 1, so their worth is unknown." in Q[5], Q[5])
ok("...with the passes counted on verified prices only, and nothing claimed for them", Q[6].count("none shown yet.") == 2 and "Verified passes finished so far" in Q[6] and "Right to pass, by the closing price: 0 of 7 known (0%)." in Q[6], Q[6])
ok("...the game nobody could check, by what was missing, and its share of all of them", "1 game (1 this week): the book's price moved after the comparison (1)" in Q[11] and "That is 11% of the 9 games the page has answered for." in Q[11], Q[11])
ok("NO CHANGE JUSTIFIED is said in those words, with what stays and on what evidence", Q[9].startswith("**NO CHANGE JUSTIFIED.**") and "2-point allowance (" in Q[12] and "−250 to +100" in Q[12] and "Pinnacle" in Q[12], (Q[9], Q[12]))
# Then each answer when there is enough to say yes or no. MADE UP repeats of real rows.
blank = dict(when="This week", within=lambda x: [], offered=[], bets=[], passed=[], likely=[], model=[], ours=[], unsure=[], unclear=0, wrong={}, change=[], tests=None)
say = lambda n, **kw: lr.answers(**dict(blank, **kw))[n - 1]     # noqa: E731
wide = lambda items, step=1: [dict(b_, day=str(datetime.date(2026, 1, 1) + datetime.timedelta(days=i % 50))) for i, b_ in enumerate(items)]     # noqa: E731
ok("winners: accuracy, and apart from it whether that beat the prices, only when the range says so", "published picks 264 of 600 right (44.0%), where prices expected 360.0" in say(2, offered=picks(600, -.12))
   and "right less often than their prices expected" in say(2, offered=picks(600, -.12)) and "about as often as their prices expected" in say(2, offered=picks(600)) and "too few" in say(2, offered=picks(99, -.5)).lower(), say(2, offered=picks(600, -.12)))


# CALIBRATION IS WHAT WAS SAID AGAINST WHAT HAPPENED. Until 2026-12-22 it was the gap
# to the market's log loss. The first case is the owner's reviewer's own.
def said(chances, market=.95, days_=100):
    """MADE UP: [(chance given to the home side, share of those it wins, games)], shuffled over `days_` days."""
    out = [{"ours": p_, "market": market, "home": int(n < round(won * games))} for p_, won, games in chances for n in range(games)]
    random.Random(7).shuffle(out)
    return [dict(i, day=str(datetime.date(2026, 1, 1) + datetime.timedelta(days=n * days_ // len(out)))) for n, i in enumerate(out)]


calib = lambda *chances, **kw: say(3, ours=said(chances, **kw))     # noqa: E731
got = calib((.72, .60, 200))
ok("SAID 72%, WON 60%: the answer is no, however much worse the market did, with the games and the range", got.startswith("No. 200 finished games") and "72.0% on average, and that side won 60.0%" in got
   and "too sure" in got and lr.re.search(r"\(5\d\.\d% to 6\d\.\d%\)", got), got)
ok("...the market is no part of it: the same words whatever the market said", len({calib((.72, .60, 200), market=m) for m in (.05, .5, .6, .95)}) == 1 and len({calib((.6, .6, 400), market=m) for m in (.05, .6, .95)}) == 1)
got = calib((.6, .6, 400), market=.9)
ok("right as often as it said, on 400 games: no miss shown, which it says is not a yes, and how far off it could be", got.startswith("No miss shown so far, which is not yet a yes.") and "could still be" in got, got)
ok("...yes only when the whole range is inside two points", calib((.6, .6, 20000), days_=300).startswith("Yes, to within 2 points.") and not calib((.6, .6, 1500), days_=300).startswith("Yes"), calib((.6, .6, 20000), days_=300))
ok("...and too early under a hundred games or twenty days, however wrong", calib((.9, .5, 99)).startswith("Too early") and calib((.9, .5, 400), days_=19).startswith("Too early"))
got = calib((.55, .67, 300), (.75, .63, 300))
ok("A MISS THAT CANCELS OUT IS STILL A MISS: 55% won 67% and 75% won 63%, right on average", got.startswith("No.") and "at 50–60%" in got and "not sure enough" in got and "at 70–80%" in got and "Where it is off: the side" not in got, got)
got = calib((.62, .74, 300), (.38, .50, 300))
ok("...and so is one between home and away, right on the side it favored", got.startswith("No.") and "home teams" in got and "rated too low" in got and "Where it is off: the side" not in got, got)
sweep = lr.calibrated([{"day": i["day"], "fair": i["ours"], "won": i["home"]} for i in said([(.97, 1, 120)])])
ok("120 wins in 120 at 97% is a good run and not a finding: the range is never narrower than luck alone", sweep["state"] != lr.OFF and sweep["looks"][0]["range"], sweep)
rng = random.Random(11)
honest = [[{"day": str(datetime.date(2026, 1, 1) + datetime.timedelta(days=n // 8)), "fair": p_, "won": int(rng.random() < p_), "side": "home"} for n in range(600) for p_ in [rng.uniform(.2, .9)]] for _ in range(120)]
wrong_ = sum(lr.calibrated(h)["state"] == lr.OFF for h in honest)
ok("an honest forecaster is told no about one time in twenty, over all the places it looks", wrong_ <= 12, wrong_)
ok("...and one 8 points too sure of itself nearly always", sum(lr.calibrated([dict(i, fair=i["fair"] + (.08 if i["fair"] > .5 else -.08)) for i in h])["state"] == lr.OFF for h in honest[:40]) >= 36)
got = say(2, ours=said([(.9, .60, 200)], market=.6))
ok("whether it beat the market is said beside the results, by log loss", "worse than the market’s on the same 200 games (log loss" in got and "better than the market’s" in say(2, ours=said([(.6, .6, 400)], market=.95)), got)
ok("a finished test that met its conditions is evidence for a change, and one that only began is not", say(9, change=["x"]).startswith("1 finished test met every condition set before it began")
   and "NO CHANGE JUSTIFIED" not in say(9, change=["x"], begun=1) and say(9, begun=1).startswith("**NO CHANGE JUSTIFIED.** No finished test has met its conditions.")
   and say(10, begun=1).startswith("**Yes, to test, and not yet to change.** A new test began on paper") and say(10).startswith("**No.** Nothing new has cleared the bar"), (say(9, change=["x"]), say(10, begun=1)))
lost_, won_ = many("lost", 140) + many("won", 10), many("won", 140) + many("lost", 10)
ok("bets: a profit or a loss is claimed only past its range", "a profit beyond luck" in say(5, bets=won_) and "a loss beyond luck" in say(5, bets=lost_) and "too few to call a profit or a loss" in say(5, bets=lost_[:50]), say(5, bets=won_))
good = [dict(b_, close=.02 + .01 * (i % 3)) for i, b_ in enumerate(lost_)]
ok("prices: worth it is yes though the bets lost, because the price is what was decided", say(5, bets=good).startswith("Yes. 150 recommended, 150 finished. Closing prices are known for 150 of 150 (100%): 150 of those were worth more than was paid")
   and "a loss beyond luck" in say(5, bets=good) and say(5, bets=[dict(b_, close=-b_["close"]) for b_ in good]).startswith("No."), say(5, bets=good))
# THE OWNER'S REVIEWER'S OWN CASE (2026-12-22): three bets, one closing price, printed as +9.8% for all three.
three = [dict(lost_[0], close=.098), dict(lost_[1], close=None), dict(won_[0], close=None)]
ok("ONE KNOWN CLOSING PRICE IN THREE IS NEVER THE WORTH OF ALL THREE", "Closing prices are known for 1 of 3 (33%): 1 of those was worth more than was paid, by +9.8% on average. Nothing is known of the other 2." in say(5, bets=three)
   and say(5, bets=three).startswith("Too early") and lr.quality("Bet", three)[-1] == ["Bet: all", 1, 2, "+9.8%; 1 of 3 known (33%)"] and lr.quality("Bet", three)[2] == ["Bet: not known: no closing price", 1, 1, "—"], (say(5, bets=three), lr.quality("Bet", three)))
some = lambda k: [dict(b_, close=b_["close"] if i % 20 >= k else None) for i, b_ in enumerate(good)]     # noqa: E731    k in twenty missing
ok("...and with more than one in ten missing nothing is concluded, however good the rest look", say(5, bets=some(3)).startswith("Too early") and "126 of 150 (84%)" in say(5, bets=some(3)) and say(5, bets=some(1)).startswith("Yes."), (say(5, bets=some(3)), say(5, bets=some(1))))
called = [dict(three[0], outcome="void", won=None, close=None)]
ok("...while a game called off has no closing price to miss", lr.of_known(three[:1] + called) == "+9.8%; 1 of 1 known (100%)" and lr.of_known(called) == "—", lr.of_known(three[:1] + called))
ok("restrictions: one whose passes keep losing is named as preventing losses, and one whose passes keep winning as shutting out winners",
   say(6, passed=lost_).startswith("**Avoided losses:** “The price needs more than the market's chance”: 150 passes returned −") and "**Missed opportunities:** none shown yet." in say(6, passed=lost_)
   and "**Missed opportunities:** “The price needs more" in say(6, passed=won_) and "**Avoided losses:** none shown yet." in say(6, passed=won_), (say(6, passed=lost_), say(6, passed=won_)))
dark = [{"day": "2026-12-22", "code": "comparison_expired", "then": t, "close": c, "outcome": o} for t, c, o in (("BET", .03, "won"), ("NO BET", -.02, "lost"), (None, None, "won"), (None, None, None))]
ok("missing information: what it might have changed, from the last answer and the closing price", "1 of the 2 unanswered games had been a BET" in say(11, unsure=dark) and "which nobody had confirmed: 1 of 2; 2 of 3 known (67%)." in say(11, unsure=dark)
   and lr.missing(dark, lambda x: x[:1]) == [["The comparison was over 15 minutes old", 1, 4, "1 of 2", "1 of 2; 2 of 3 known (67%)"]] and "In 2 games our winner depended on a quarterback nobody could confirm" in say(7, unclear=2), say(11, unsure=dark))

ok("AN EMPTY RECORD IS NOT A CLEAN ONE: before the first decision, “nothing was missing” cannot be said", "on record yet" in say(11), say(11))
shown_ = [dict(lost_[0], close=.01)]
ok("...and with verified answers on record, it can", say(11, bets=shown_).startswith("None: every answer on file was verified"), say(11, bets=shown_))
ok("later checks: nothing is known while they are off, and the study speaks for itself once it has begun", say(8).startswith("**Not known.**") and "switch them on" in say(8)
   and say(8, later=("inconclusive: too few games", "Only 12 of 100.")) == "**Inconclusive: too few games.** Only 12 of 100.", say(8))

# ------------------------------------------------- 8b. teams and situations


def season(n=1200, off=None, by=0.0, seed=1, clubs_=30, days_=150):
    """MADE UP: a season between 30 clubs at chances of 30 to 80%, every one true but
    the games of club `off`, which wins `by` more often than priced."""
    rng, out = random.Random(seed), []
    for i in range(n):
        a, b_ = rng.sample(["C{:02d}".format(k) for k in range(clubs_)], 2)
        p_ = rng.uniform(.3, .8)
        real = p_ + (by if a == off else -by if b_ == off else 0)
        won = int(rng.random() < real)
        out.append(lr._item(str(datetime.date(2026, 1, 1) + datetime.timedelta(days=i * days_ // n)), "nba", "won" if won else "lost", p_, 1 / p_, -150, teams=(a, b_), tags={}))
    return out


NBA_ = {"nba": "NBA"}
draws_, pat.DRAWS = pat.DRAWS, 200        # a thousand in use: the test needs the shape and not the third decimal
fair_ = [pat.clubs(season(300, seed=n), NBA_)[0] for n in range(60)]
ok("SOMEBODY IS ALWAYS THE FURTHEST: of 60 records with nothing wrong in them, at most about one in twenty has a club called beyond luck", sum(c["beyond"] for c in fair_) <= 6, sum(c["beyond"] for c in fair_))
naive = sum(abs(c["z"]) > 1.96 for c in fair_)
ok("...where each club on its own would have been called off in most of them", naive > 40, naive)
got = [pat.clubs(season(1200, "C07", .22, seed=n), NBA_)[0] for n in range(4)]
ok("a club that wins 22 points more often than priced is found, by name, and as underrated", all(c["club"] == "C07" and c["beyond"] and c["z"] > 0 for c in got), got)
got = [pat.clubs(season(1200, "C07", -.22, seed=n), NBA_)[0] for n in range(4)]
ok("...and one that wins less often, as overrated, whichever side of it we took", all(c["club"] == "C07" and c["beyond"] and c["z"] < 0 for c in got), got)
one = season(300, seed=4)
ok("which side was picked is no part of it: the same games told from the other side give the same club", [
    pat.clubs([dict(i, teams=i["teams"][::-1], fair=1 - i["fair"], won=1 - i["won"]) for i in one], NBA_)[0][k] for k in ("club", "n", "won")] == [pat.clubs(one, NBA_)[0][k] for k in ("club", "n", "won")])
edge_ = next(g for g in (season(300, "C07", .2, seed=n) for n in range(99)) if .02 < pat.clubs(g, NBA_)[0]["luck"] < .045)
three_ = pat.clubs(edge_ + [dict(i, sport="nfl") for i in one] + [dict(i, sport="cfb") for i in one], lr.NAMES)
ok("...and the more leagues are asked, the higher the bar", pat.clubs(edge_, NBA_)[0]["beyond"] and len(three_) == 3 and not [c for c in three_ if c["beyond"]], three_)
few = lr.groups([dict(i, tags={"side": "home" if n % 2 else "away"}) for n, i in enumerate(season(1200))])
ok("A CLUB WITH TOO FEW PICKS IS NOT A LOOK: it cannot be judged and must not raise the bar for what can", not [k for k in few if k[1].startswith("picked")] and len(few) == 5, list(few))
many_ = lr.groups(season(1200, clubs_=6))
ok("...and one with a hundred is", ("NBA", "picked: C01") in many_ and ("NBA", "picked against: C01") in many_, list(many_))
told = say(4, clubs=pat.clubs(season(1200, "C07", .22), NBA_))
ok("the answer names it, which way, and on how many games", "**C07 (underestimated)** beyond luck" in told and "games we took a side in" in told, told)

pat.DRAWS = draws_

# WHAT WAS KNOWN BEFORE THE GAME, AND NO MORE
G_ = [("2026-12-{:02d}".format(d), h, a, p_) for d, h, a, p_ in ((1, "BOS", "NY", .70), (3, "BOS", "LAL", .80), (5, "BOS", "MIA", .75), (8, "NY", "BOS", .10), (9, "NY", "LAL", .5))]
seen_ = {"fair": {}, "days": {"nba": {"2026-12-08", "2026-12-09"}}}
for d, h, a, p_ in G_:
    seen_["fair"].setdefault(("nba", h), {})[d] = p_
    seen_["fair"].setdefault(("nba", a), {})[d] = 1 - p_
ok("an opponent's usual price is from its earlier games only", pat.around(seen_, "nba", "2026-12-08", "NY", "BOS")["opponent"] == "usually rated 60% or more" and pat.around(seen_, "nba", "2026-12-05", "MIA", "BOS")["opponent"] is None,
   pat.around(seen_, "nba", "2026-12-08", "NY", "BOS"))
ok("back to back: who played the day before is known when that day was recorded", pat.around(seen_, "nba", "2026-12-09", "NY", "LAL")["the day before"] == "our pick played" and pat.around(seen_, "nba", "2026-12-09", "LAL", "NY")["the day before"] == "its opponent played"
   and pat.around(seen_, "nba", "2026-12-10", "MIA", "BOS")["the day before"] == "neither played" and pat.around(seen_, "nba", "2026-12-09", "NY", "BOS")["the day before"] == "both played", pat.around(seen_, "nba", "2026-12-09", "NY", "LAL"))
ok("...A DAY NOBODY RECORDED IS NOT A DAY OFF, and no other league plays on consecutive days", pat.around(seen_, "nba", "2026-12-04", "MIA", "NY")["the day before"] is None and pat.around(seen_, "nfl", "2026-12-09", "NY", "LAL")["the day before"] is None)
past_ = lr.ledger_picks(LEDGER, T.CONFIG)
homes_ = {"{}|{}".format(x["sport"], x["id"]): x["matchup"].split(" @ ") for x in lr.roi_lab.ledger(LEDGER)}
ok("every graded pick knows its two clubs, its own first", past_ and all(list(i["teams"]) == homes_[i["key"]][::-1 if i["tags"]["side"] == "home" else 1] for i in past_), past_[:1])
told = say(7, found=[("published picks", ("NBA", "the day before: our pick played"), picks(300, -.1), "Worth testing", lr.spread(picks(300, -.1), lr.gap)), ("published picks", ("NFL", "price: −200 to −110"), picks(300), "Continue monitoring", lr.spread(picks(300), lr.gap))])
ok("each factor answers for its own groups, and one that is not on record is not cleared", "**Scheduling.** Beyond luck: NBA, published picks, the day before: our pick played" in told and "**Opponent strength.** 1 group with enough picks, and none" in told
   and "**Injuries.** Too early to say." in told and "cannot be ruled out" in told, told)

# ------------------------------------------ 8c. our own chance, corrected on paper


def spoken(n=400, stretch=1.0, shift=0.0, start="2026-01-01", days_=100, seed=2, name="m"):
    """MADE UP: n games where the page's chance is the true one pulled by the opposite of
    a correction, so that (shift, stretch) would mend it."""
    rng, out = random.Random(seed), []
    for i in range(n):
        ours_ = rng.uniform(.12, .88)
        home = int(rng.random() < pat.corrected(ours_, shift, stretch))
        out.append({"day": str(datetime.date.fromisoformat(start) + datetime.timedelta(days=i * days_ // n)), "key": "nfl|{}{}".format(name, i), "sport": "nfl", "teams": ("A", "B"), "ours": ours_, "market": .5,
                    "home": home, "won": home, "winner": "home" if home else "away"})
    return out


got = pat.correction(spoken(20000, .6, .3))
ok("a correction is found from the games: too sure of itself, and the home side too low", abs(got[0] - .3) < .06 and abs(got[1] - .6) < .06, got)
ok("...and one that needs none is left nearly as it was", all(abs(x - y) < .06 for x, y in zip(pat.correction(spoken(20000)), (0, 1))), pat.correction(spoken(20000)))
write_ = lambda ours_: lr.drafts([], [], [], 1, 2, at_("2026-05-01T12:00:00Z"), ours_)     # noqa: E731
at_ = T.dl.instant
(made,), none_ = write_(spoken(1200, .45, 0))
ok("CHANCES THAT DO NOT COME TRUE BECOME A TEST: one correction, its numbers, its length and its last day fixed first", made["forecast"]["stretch"] < .7 and made["plan"]["bets"] >= lr.MIN_N and not none_ and lr.incomplete(made) == []
   and "Old games: a reason to test, not to change." in made["evidence"] and "None claimed" in made["expected"]["profitability"] and "closing price" not in made["adopt_if"], (made, none_))
ok("...and chances that do, do not", write_(spoken(1200)) == ([], []), write_(spoken(1200)))
row_ = []
filed_ = lr.file_test(row_, made, at_("2026-05-01T12:00:00Z"), True, T.CONFIG)
place_ = row_[0]["place"]
run_ = lambda stretch: lr.verdict(lr.trial_chances(spoken(made["plan"]["bets"] + 60, stretch, 0, "2026-05-02", 60, 9), dict(made, registered="2026-05-01"), "2026-12-31"), dict(made, registered="2026-05-01"), place_, "2026-12-31")     # noqa: E731
ok("ON GAMES PLAYED AFTER IT WAS WRITTEN: a miss that was real goes to the owner", run_(.45)[0] == "Your decision" and run_(.45)[2]["kinds"][0]["kind"] == "chance", run_(.45)[:2])
ok("...and one that was luck is rejected, and kept on file as rejected", run_(1.0)[0] == "Rejected", run_(1.0)[:2])
ok("...games from before it was written are not in it", lr.trial_chances(spoken(400, .45), dict(made, registered="2026-05-01")) == [])
ok("no money is claimed for it anywhere", lr.valued(.0123, 40, 40, chance=True) == "+0.0123 of log loss a game, on 40", lr.valued(.0123, 40, 40, chance=True))
ok("a hand edit to its numbers stops it", "its words" in lr.tampered(row_[0], dict(made, forecast=dict(made["forecast"], stretch=.5))) or lr.tampered(row_[0], dict(made, forecast=dict(made["forecast"], stretch=.5))) != "", lr.tampered(row_[0], made))
ok("...and with nothing touched it runs", lr.tampered(row_[0], made) == "")
ok("a proposal that leaves out one of its two numbers is not tested", lr.incomplete(dict(made, forecast={"from": "x", "shift": 0.0})) == ["forecast: stretch"], lr.incomplete(dict(made, forecast={"from": "x", "shift": 0.0})))

# WHAT THE PAGE ONCE CALLED NO BET AND COULD NOT KNOW (2026-12-22: 78 sides and 5
# boosts). EDIT: the first day's rows as they were written, with no comparison.
old_ = copy.deepcopy(T.first)
for r_ in old_:
    r_["versions"] = {k: v for k, v in r_["versions"].items() if k != "labels"}
    if r_["type"] == "decision":
        for side_ in r_["sides"].values():
            side_["shop"] = None
frozen = json.dumps(old_, sort_keys=True)
old_ += T.dl.settle(old_, T.answer(), T.day2)
got, was = text(sun(old_))[0], sum(s_["status"] == "NO BET" for r_ in sun(old_) if r_["type"] == "decision" for s_ in r_["sides"].values())
ok("A NO BET NOBODY HAD CHECKED IS NAMED AS ONE, IN NO CONCLUSION ABOUT PASSING", was > 10 and "{} answers printed NO BET on 2026-12-20 rested on prices nobody had confirmed".format(was) in asked(got)[11][1]
   and "None settled." in section(got, "What we passed on") and "No verified pass has finished." in asked(got)[6][1] and row(got, "2026-12-20", str(was)), (was, asked(got)[11]))
ok("...and its row is kept as it was written", json.dumps(old_[:len(json.loads(frozen))], sort_keys=True) == frozen)

ok("a finished test is put to the owner; holes in the record are apart from any change; a corrected score is not a hole",
   "Needs your decision" in lr.actions([(P, "Your decision", "Met.", {}, False)], [], [])[0][0] and lr.actions([(P, "Under test", "", {}, False)], [], []) == ([], [])
   and lr.actions([], [], [("no_result", "x")])[0] == [] and "Fix the record first" in lr.actions([], [], [("no_result", "x")])[1][0] and lr.actions([], [], [("corrected", "x")]) == ([], []))

# --------------------------------------- 8b. a price somebody could have had
# The real Sunday's page again on other days, each game its own: MADE UP scores and
# closing prices, so that what a report should say is known.


def again(rows_, first_, days_, wins=lambda n: True, only_=None, close=.70, was=None):
    """(rows, closing chances) for the page `rows_` on `days_` days. `wins(n)`: does the likely winner win."""
    out, shut__, n = [], {}, 0
    base = [r for r in rows_ if r["type"] == "decision" and r["slate"] == "2026-12-20" and (only_ is None or r["key"] == only_)]
    for d in range(days_):
        day, shift = first_ + datetime.timedelta(days=d), first_ + datetime.timedelta(days=d) - datetime.date(2026, 12, 20)
        late_ = lambda t: t and T.dl._iso(T.dl.instant(t) + shift)     # noqa: E731
        for r in base:
            c = dict(copy.deepcopy(r), key="{}|{}{}".format(r["sport"], day, r["home"]), id="{}{}".format(day, r["home"]), slate=str(day), **{k: late_(r[k]) for k in ("start", "seen_at", "built_at", "published_at")})
            for side_ in c["sides"].values():
                side_["expires_at"] = late_(side_.get("expires_at"))
                if side_.get("shop"):
                    side_["shop"]["expires_at"] = late_(side_["shop"]["expires_at"])
            out.append(c)
            if r["primary"]:
                like = r["views"]["likely"] or "home"
                home_ = (like == "home") == bool(wins(n))
                out.append(T.dl._result("result", c, "final", {"home_score": 27 if home_ else 20, "away_score": 20 if home_ else 27, "result": "H" if home_ else "A"}, T.dl.instant(str(day) + "T23:59:00Z")))
                chance_ = r["sides"][like]["market"] + close if close < .5 else close
                chance_ += .002 * (n % 5)
                shut__[r["sport"], c["id"]] = shut__["nfl", str(day), r["home"]] = (chance_, 1 - chance_) if like == "home" else (1 - chance_, chance_)
                n += 1
    return out, shut__


@contextlib.contextmanager
def closing_at(shut__):
    """The report reading these closing chances."""
    def made_up(folder_):
        return shut__
    real__, lr.closes = lr.closes, made_up
    try:
        yield
    finally:
        lr.closes = real__


JAN, four_in_five = datetime.date(2026, 1, 5), lambda n: n % 5 != 0
stale_, _ = T.capture(T.page(), [], T.later(hours=3), "2026-12-20T13:10:00Z")      # the page three hours after its price check
dark_, shut_dark = again(stale_, JAN, 40, four_in_five, close=.08)
tab_dark = T.dl.games(dark_)
ok("fixture: 360 games, not one of them an answer", len(tab_dark) == 360 and {g["status"] for g in tab_dark} == {"UNAVAILABLE"} and lr.sides(tab_dark, "BET", {}) == lr.sides(tab_dark, "NO BET", {}) == [])
filed_, shelf = [], []
with closing_at(shut_dark):
    got = lr.build([], dark_, [], None, dict(R, proposals=[]), T.CONFIG, T.dl.instant("2026-02-17T15:00:00Z"), False, None, shelf, filed_)[0]
ok("PRICES NOBODY VERIFIED PROPOSE NO BET: 360 such games, winning four in five and beating the close, begin no test of a bet", not [f for f in filed_ if (f["proposal"].get("picks") or {}).get("do") == "bet" or f["proposal"].get("rule")]
   and "Needs your decision" not in got and "NO CHANGE JUSTIFIED" in got, [f["proposal"]["title"] for f in filed_])
ok("...though they beat the market as forecasts, which is said, with why it cannot be bet", row(section(got, "Did we name the winner?"), "Picks tab: likely winners", "All time")[2] == "360" and "None of them had a verified price" in got, section(got, "Your questions")[-1500:])
ok("...and have no return anywhere", all(row(section(got, title), who, "All time")[2] == "0" for title, who in (("Published picks at a verified price", "All"), ("Recommended bets", "Recommended bets"))) and "None settled." in section(got, "What we passed on"))
bet_on = lambda where, league="NFL", group="all": dict(P, id="bet", registered="2025-12-31", picks={"from": where, "league": league, "group": group, "do": "bet"}, rule=None, plan={"bets": 100, "days": 20, "by": "2026-12-31"})     # noqa: E731
for where in (lr.PUBLISHED, *lr.VIEWS):
    mine = lr.trial_bets(tab_dark, bet_on(where), shut_dark, "2026-12-31", T.CONFIG)
    state_, words_, n_ = lr.verdict(mine, bet_on(where), 1, "2026-12-31")
    ok("...nor can a test of betting the {} count one: no bet, no game compared, and never the owner’s decision".format(where), len(mine) > 100 and count(mine) == {"unavailable": len(mine)}
       and state_ == "Rejected" and (n_["different"], n_["compared"], n_["unavailable"], n_["units"]) == (0, 0, len(mine), 0), (state_, words_, count(mine)))

# One requirement gone at a time, from an offer that had them all. WAS at -249: a good
# price confirmed, and a NO BET, so only the value a BET needs is waived.
good_ = next(g for g in T.dl.games(T.first) if g["key"] == T.WAS)


def lacking(change):
    page_ = copy.deepcopy(good_["basis"])
    change(page_)
    for k in T.dl.KEYS:                 # the rule answers again on what is left, as the page would have
        page_["sides"][k].update(T.dl.replay(page_, k))
    return lr.offer(dict(good_, basis=page_), "likely winners", T.CONFIG)


def each(**kw):
    return lambda r_: [s_["shop"].update(kw) for s_ in r_["sides"].values()]


def no_shop(r_, **market_):
    r_["market"].update(market_)
    for s_ in r_["sides"].values():
        s_["shop"] = None


ok("a verified pass can be bet on paper, at the price the page showed", good_["status"] == "NO BET" and all(lr.offer(good_, where, T.CONFIG)["decimal"] == good_["basis"]["sides"]["home"]["decimal"]
   for where in (lr.PUBLISHED, *lr.VIEWS)))
ok("...and stays one when nothing is taken away", lacking(lambda r_: None) is not None)
for what, change in (("no comparison with other books", lambda r_: no_shop(r_, source="book", books=1, gap="no_comparison", current=False)), ("only one other book", lambda r_: no_shop(r_, source="book", books=1, gap="no_second_book")),
                     ("a price that had run out before the page went up", each(expires_at="2026-12-20T10:11:00Z")), ("a comparison over 15 minutes old", lambda r_: no_shop(r_, current=False)),
                     ("no proof of when the page went up", lambda r_: r_.update(published_at=None)), ("a starter nobody could verify", lambda r_: r_.update(unverified={"reason": "unverified_starter", "why": ["x"]})),
                     ("no current price from Pinnacle", each(fair=None)), ("a price that moved after the comparison", each(draftkings=-300)),
                     ("a line the book had taken down", lambda r_: (r_.update(line_off=True, market=None), no_shop(dict(r_, market={})))),
                     ("no winner named", lambda r_: r_.update(unclear=["likely", "model"])), ("a price outside −250 to +100", lambda r_: [s_.update(american=-260, decimal=1 + 100 / 260) or s_["shop"].update(draftkings=-260) for s_ in [r_["sides"]["home"]]])):
    ok("...with {}, it is no bet".format(what), lacking(change) is None)
faded = copy.deepcopy(good_["basis"])
faded["sides"]["home"]["score"] = T.CONFIG["betting_signals"]["nfl"]["standout_threshold"] - 1
ok("a published pick is the side the list named ON THAT PAGE: a point under the cut-off it is not one yet, whatever it became by the afternoon", lr.offer(dict(good_, basis=faded), lr.PUBLISHED, T.CONFIG) is None and lr.offer(dict(good_, basis=faded), "likely winners", T.CONFIG))
part = section(text(plain)[0], "Published picks at a verified price")
none_ = section(text(stale_)[0], "Published picks at a verified price")
ok("...and none at all, over every pick graded, when no page could vouch for one", row(none_, "All", "All time")[2:6] == ["0", "0–0–0", "0 / 0", "—"] and "picks have been graded and 0 had one" in none_, none_)
ok("published picks have a return only where the page had a verified price for them", 0 < int(row(part, "All", "All time")[2]) < len(ALL) and "For the rest there is no return" in part, part)

# TWO LISTS, ONE NAME (2026-12-23). The bets' comparison with similar passes took the name of
# the list this section counts. With closing prices the report stopped on KeyError: 'outcome'
# and none was written; without them it said no published pick had a verified price. It takes a
# BET beside a verified pass in one league and price range, and there had been no BET. The real
# page has both (WAS -200; CAR -171 and NYG -147), here on five days with made-up scores.
# Its published picks are -185 and -326 each day, 4-1 apiece: +1.4 units on 10, +13.9%.
beside, shut_beside = again(T.one, JAN, 5, four_in_five)
for known_, shut_ in (("with", shut_beside), ("without", {})):
    try:
        with closing_at(shut_):
            got = lr.build([], beside, [], None, dict(R, proposals=[]), T.CONFIG, T.dl.instant("2026-01-13T15:00:00Z"), False, None, [], [])[0]
        set_beside, part = section(got, "Recommended bets"), section(got, "Published picks at a verified price")
    except KeyError as exc:
        set_beside, part = "", "no report: KeyError {}".format(exc)
    ok("a bet set beside similar passes, {} closing prices, leaves the published picks their count and their return".format(known_),
       "in the same league:** 5 bets" in set_beside and ("on the 5 of 5 where both have one" in set_beside) == bool(shut_)
       and "and 10 had one." in part and row(part, "All", "All time")[2:7] == ["10", "8–2–0", "0 / 0", "+1.4", "+13.9%"], (set_beside[-300:], part[-700:]))

# ------------------------------- 8c. beside what the page really recommended
one_day = lambda rows_, wins=four_in_five, only_=None, n=120, **kw: again(rows_, JAN, n, wins, only_, **kw)     # noqa: E731
bets_, shut_b = one_day(T.one, only_=T.WAS)                       # 120 days of WAS at -185, each a BET, four in five won
tab_b = T.dl.games(bets_)
paid_ = sum(g["side"]["profit"] for g in tab_b)
ok("fixture: 120 bets the page itself made, all told up over 25 units", {g["status"] for g in tab_b} == {"BET"} and paid_ > 25, paid_)
for where in (lr.PUBLISHED, *lr.VIEWS):
    mine = lr.trial_bets(tab_b, bet_on(where), shut_b, "2026-12-31", T.CONFIG)
    ok("THE SAME BET AT THE SAME PRICE IS A DIFFERENCE OF EXACTLY ZERO: betting the {} adds nothing to 120 bets already made".format(where), count(mine) == {"unchanged": 120}
       and all(i["x"] == i["c"] == 0 and i["old"] == i["new"] == "home" for i in mine) and lr.verdict(mine, bet_on(where), 1, "2026-06-30")[2]["different"] == 0, count(mine))
loose = lr.trial(tab_b, dict(P, registered="2025-12-31", plan=dict(P["plan"], by="2026-12-31")), shut_b, "2026-12-31")
ok("...and so for another rule that would have made them too", count(loose) == {"unchanged": 120} and not any(i["x"] or i["c"] for i in loose))
ok("...so profits already made are evidence for nothing: of every change looked at, none has a single different bet", all(lr._differ(c["items"])[0] == [] for c in lr.changes(tab_b, T.CONFIG, shut_b) if c["id"] != "tighter-allowance"))

# The four ways to differ, each on its own.
moved_rows, shut_m = again(T.capture(T.page(was=-220), [], T.NOW, T.BUILT)[0], JAN, 1, only_=T.WAS)
g_, h_ = tab_b[1], T.dl.games(moved_rows)[0]
cheap, dear_ = g_["basis"], dict(copy.deepcopy(g_["basis"]))
dear_["sides"]["home"].update(american=-220, decimal=1 + 100 / 220)
ways = {"new": (None, (cheap, "home")), "removed": ((cheap, "home"), None), "side": ((cheap, "home"), (cheap, "away")), "price": ((cheap, "home"), (dear_, "home")), "unchanged": ((cheap, "home"), (cheap, "home"))}
got = {k: lr.against(g_, a_, b_, shut_b) for k, (a_, b_) in ways.items()}
up = 100 / 185
ok("NEW, REMOVED, CHANGED SIDE, ANOTHER PRICE AND UNCHANGED are told apart, each worth new less old", all(got[k]["kind"] == k for k in ways) and [round(got[k]["x"], 4) for k in ways] == [
    round(up, 4), round(-up, 4), round(-1 - up, 4), round(100 / 220 - up, 4), 0] and got["new"]["c"] == -got["removed"]["c"] > 0 > got["price"]["c"], got)
lost_g = dict(g_, result=dict(g_["result"], winner="away", home_score=1, away_score=9))
ok("...a losing bet no longer made is a unit saved", lr.against(lost_g, *ways["removed"], shut_b)["x"] == 1 and lr.against(lost_g, *ways["price"], shut_b)["x"] == 0)
gone_g = dict(g_, result=dict(g_["result"], status="called_off", winner=None))
ok("...one with no result yet has no worth, and is waited for", lr.against(dict(g_, result=None), *ways["new"], shut_b, "2026-01-06")["x"] is None and lr.against(dict(g_, result=None), *ways["new"], shut_b, "2026-01-06")["wait"]
   and lr.against(gone_g, *ways["new"], shut_b)["x"] is None and not lr.against(dict(g_, result=None), *ways["unchanged"], shut_b, "2026-01-06")["wait"])
mixed_ = [lr.against(g, *w, shut_b) for w in ways.values() for g in tab_b[:2]]
n_ = lr.verdict(mixed_, bet_on(lr.PUBLISHED), 1, "2026-06-30")[2]
ok("...and counted apart in the evidence, unchanged games in none of it", [(k["kind"], k["n"]) for k in n_["kinds"]] == [("new", 2), ("removed", 2), ("side", 2), ("price", 2), ("unchanged", 2)] and n_["different"] == 8 and n_["compared"] == 10, n_["kinds"])
tight = lr.trial(T.dl.games(again(T.capture(T.page(was=-200), [], T.NOW, T.BUILT)[0], JAN, 3, only_=T.WAS)[0]), dict(P, registered="2025-12-31", rule=lr.TIGHTER[0], plan=dict(P["plan"], by="2026-12-31")), shut_b)
ok("...a tighter rule on real pages removes a bet, and is charged the profit it gives up", count(tight) == {"removed": 3} and all(i["x"] == -.5 for i in tight), tight)

# A BET THE PAGE MADE EARLIER IS THE PAGE'S, whatever a later page said of the same game.
eve = [r for r in again(T.one, datetime.date(2026, 12, 19), 1, only_=T.WAS)[0] if r["type"] == "decision"]
eve = [dict(r, key=T.WAS, id=good_["key"].split("|")[1], slate="2026-12-20", start=good_["basis"]["start"], primary=False) for r in eve]     # EDIT: Sunday's page as if read on Saturday, for Sunday's game
both = eve + [r for r in N if r.get("key") == T.WAS]
g_ = T.dl.games(both)[0]
ok("fixture: a BET on Saturday, and on Sunday a pass inside the allowance", [T.dl.shown(r, "home") for r in g_["pages"]] == ["BET", "NO BET"] and g_["status"] == "BET", [T.dl.shown(r, "home") for r in g_["pages"]])
FRI = dict(P, registered="2026-12-18")
ok("A BET THE PAGE MADE ON AN EARLIER DAY IS NOT A NEW ONE because a later page passed", count(lr.trial([g_], FRI, CLOSE)) == {"unchanged": 1}
   and count(lr.trial_bets([g_], dict(bet_on("likely winners"), registered="2026-12-18"), CLOSE, None, T.CONFIG)) == {"unchanged": 1}, lr.trial([g_], FRI, CLOSE))
ok("...and a game bet on before the test began is in neither side of it", lr.trial([g_], dict(P, registered="2026-12-19"), CLOSE) == [] and lr.trial_bets([g_], dict(bet_on("likely winners"), registered="2026-12-19"), CLOSE, None, T.CONFIG) == [])
waits_ = lr.trial_bets(T.dl.games([r for r in N if r["type"] == "decision"]), dict(bet_on("likely winners"), registered="2026-12-19"), CLOSE, "2026-12-20", T.CONFIG)
ok("a bet in a group with no result yet is there, and waited for", count(waits_).get("new", 0) == 3 and all(i["wait"] for i in waits_ if i["kind"] == "new"), count(waits_))

# ------------------------------------------- 8d. a pattern becomes a test by itself
strong = picks(600, -.12)
flag = lambda items, where="published picks", key=("NFL", "score: 70–79"): [(where, key, items, lr.judge(items, 40), lr.spread(items, lr.gap))]     # noqa: E731
draft = lambda **kw: lr.drafts(**dict(dict(found=[], tried_out=[], passed=[], looked=40, place=1, now=NOW), **kw))     # noqa: E731
made, why = draft(found=flag(strong))
D_ = made[0]
ok("A PATTERN PAST ITS BAR IS WRITTEN UP AS ONE RULE, with everything a proposal must say", len(made) == 1 and lr.incomplete(D_) == [] and D_["picks"] == {
    "from": "published picks", "league": "NFL", "group": "score: 70–79", "do": "leave out"} and D_["against"] == pc.RULE and json.loads(json.dumps(D_)) == D_, (lr.incomplete(D_), why))
ok("...its sample size and last day set before a game is played, and sized for half the effect seen", D_["registered"] == "2026-12-22" and D_["plan"]["by"] > "2027-03-01" and D_["plan"]["days"] == lr.MIN_DAYS
   and D_["plan"]["bets"] == lr.needed(strong, 1) and 300 < lr.needed(strong, 1) < lr.needed(strong, 3) < 900 and str(D_["plan"]["bets"]) in D_["adopt_if"] and D_["plan"]["by"] in D_["reject_if"], D_["plan"])
ok("...with the bar it will be read at, in words", "1 in 40" in D_["adopt_if"] and "1 in 240" in draft(found=flag(strong), place=3)[0][0]["adopt_if"], D_["adopt_if"])
ok("...and leaving picks out claims nothing in money", D_["expected"]["profitability"].startswith("None claimed"))
ok("...and one that has not cleared it is not", draft(found=flag(picks(600)))[0] == [] and draft(found=flag(picks(99, -.5)))[0] == [])
won_more = draft(found=flag(picks(600, .12)))
ok("A FORECAST THAT BEATS THE MARKET IS NOT A BET: it says how many had a verified price, and proposes nothing", won_more[0] == [] and "beat the market’s chance on 600 picks. That is a forecast. None of them had a verified price" in won_more[1][0], won_more)
rare = [dict(i, day=str(datetime.date(2016, 1, 1) + datetime.timedelta(days=6 * n))) for n, i in enumerate(picks(600, -.12))]
ok("one too rare to settle in two years is said to be, not registered", draft(found=flag(rare))[0] == [] and "years of them" in draft(found=flag(rare))[1][0], draft(found=flag(rare)))
for code, blocked in (("inside_allowance", (-110, .53, .53)), ("outside_range", (-300, .80, .80)), ("pinnacle_disagrees", (-110, .56, .53))):
    side_at = lambda american, chance_, pin, **rule: pc.judged({"american": american, "decimal": espn_odds.american_to_decimal(american), "break_even": 1 / espn_odds.american_to_decimal(american)},     # noqa: E731
                                                                  chance_, pin, dict(pc.PRODUCTION, **rule))
    ok("...the looser rule for “{}” lets through what it stopped".format(code), side_at(*blocked)["code"] == code and side_at(*blocked, **lr.LOOSER[code][0])["status"] == "BET", side_at(*blocked))

# A change to the betting rule, from 120 verified passes inside the allowance (WAS -220).
inside_, _ = T.capture(T.page(was=-220), [], T.NOW, T.BUILT)
tried = lambda rows_, close, wins=four_in_five, n=120: (lambda r_, c_: lr.changes(T.dl.games(r_), T.CONFIG, c_))(*again(rows_, JAN, n, wins, T.WAS, close))     # noqa: E731
ids = lambda made_: sorted(d["id"] for d in made_[0])     # noqa: E731
got = draft(tried_out=tried(inside_, .75))
ok("a rule that would have found better bets, at prices that could have been had, is written up from those bets alone", "looser-inside-allowance" in ids(got) and all(lr.incomplete(d) == [] for d in got[0])
   and "120 bets would have differed from the page’s over 120 days (120 new), at verified prices" in next(d for d in got[0] if d["rule" if "rule" in d else "id"] == {"allowance": 0.0})["evidence"], (ids(got), got[1]))
ok("...not when only the results were good: at a poor closing price, 96 wins in 120 propose nothing", ids(draft(tried_out=tried(inside_, .66))) == [] and sum(i["x"] for i in next(c for c in tried(inside_, .66) if c["id"] == "looser-inside-allowance")["items"]) > 15)
ok("...nor on 99 of them, or 19 days", ids(draft(tried_out=tried(inside_, .75, n=99))) == [])
one_way = [dict(next(c for c in tried(inside_, .75) if c["id"] == "looser-inside-allowance"), items=edge)]
ok("...and the more changes looked at, the higher the bar", (ids(draft(tried_out=one_way, looked=1)), ids(draft(tried_out=one_way, looked=400))) == (["looser-inside-allowance"], []))
ok("PROFITS THE PAGE ALREADY MADE PROPOSE NOTHING: 120 of its own bets, winning and beating the close", ids(draft(tried_out=tried(T.one, .75))) == [])
got = draft(tried_out=tried(T.capture(T.page(was=-200), [], T.NOW, T.BUILT)[0], .60))
ok("bets that keep losing to the close propose twice the allowance only if dropping them gained units too", ids(got) == [] and ids(draft(tried_out=tried(T.capture(T.page(was=-200), [], T.NOW, T.BUILT)[0], .60, lambda n: n % 5 == 0))) == ["tighter-allowance"], ids(got))
filed_ = []
with closing_at(again(inside_, JAN, 120, four_in_five, T.WAS, .75)[1]):
    for props, want in (([dict(P, registered="2025-12-31", plan=dict(P["plan"], by="2026-12-31"))], True), ([], False)):
        filed_ = begun(props)
        body = lr.build([], again(inside_, JAN, 120, four_in_five, T.WAS, .75)[0], [], None, dict(R, proposals=props), T.CONFIG, T.dl.instant("2026-05-12T15:00:00Z"), False, None, [], filed_)[0]
        ok("...a rule already under test is not begun again by another name" if want else "...and the report begins it by itself where nothing like it is running, still saying that no change is justified",
           ("looser-inside-allowance" in [f["proposal"]["id"] for f in filed_]) is False if want else (len(filed_) == 1 and "New test on paper" in body and "NO CHANGE JUSTIFIED" in body and "A new test began on paper" in body),
           [f["proposal"]["id"] for f in filed_])

# The test itself, on picks made after it was registered.
LEAVE = dict(D_, plan=dict(D_["plan"], bets=300, days=20, by="2027-12-31"))
new_ = lambda edge_, seed, **kw: [dict(i, key=str(n), close=-.04 + .001 * (n % 7), day=str(datetime.date(2027, 1, 1) + datetime.timedelta(days=n // 10)), tags={"score": "70–79"}, **kw)     # noqa: E731
                                  for n, i in enumerate(picks(300, edge_, seed=seed))]
read = lambda p_, items, place=1: lr.verdict(lr.trial_picks(items, p_, {1: 1}, "2028-02-01"), p_, place, "2028-02-01")     # noqa: E731
fair_ = sum(read(LEAVE, new_(0, seed))[0] == "Your decision" for seed in range(150))
ok("LEAVING OUT FAIR PICKS IS NOT A GAIN: judged against their prices, not in money, where leaving out anything would look like one", fair_ <= 9
   and sum(read(LEAVE, new_(-.15, seed))[0] == "Your decision" for seed in range(20)) >= 18, fair_)
mixed = new_(-.15, 1)
for n, i in enumerate(mixed):
    i["tags"]["score"] = "70–79" if n % 2 else "80–89"
got = lr.trial_picks(mixed, LEAVE, {})
ok("...every pick of that kind is compared, and only the group differs", len(got) == 300 and sum(i["old"] != i["new"] for i in got) == 150 and all(i["x"] == i["c"] == 0 for i in got if i["old"] == i["new"]))
ok("...none from the day it was registered or before, nor another league's", lr.trial_picks([dict(i, day="2026-12-22") for i in mixed], LEAVE, {}) == [] and lr.trial_picks([dict(i, sport="nba") for i in mixed], LEAVE, {}) == [])
ok("...in wins, the picks taken out counted apart from the ones kept", [(k["kind"], k["n"]) for k in read(LEAVE, mixed)[2]["kinds"]] == [("removed", 150), ("unchanged", 150)], read(LEAVE, mixed)[2]["kinds"])

# The whole way, on a ledger with a flaw planted in it. MADE UP: each real NBA row
# repeated over 60 days, the home side losing far more often than it was priced to.
real_, planted = lr.ledger_picks, [dict(i, sport="nba", offered=True, key="nba|" + str(n), close=-.03) for n, i in enumerate(picks(900, -.12, days=90))]
filed_, shelf = begun(R["proposals"]), []


def flawed(rows_, config=None, shut_=None, seen=None):
    return planted + later_


lr.ledger_picks = flawed
try:
    later_ = []
    kw = dict(ledger=[], decisions=[], tickets=[], prices=[], register=R, config=T.CONFIG, folder=None, book=shelf, filed=filed_)
    one_ = lr.build(now=T.dl.instant("2026-06-02T12:00:00Z"), monthly=True, **kw)[0]
    ok("a monthly report prints the pattern and begins no test", len(filed_) == 1 and "New test on paper" not in one_)
    two_ = lr.build(now=T.dl.instant("2026-06-02T12:00:00Z"), **kw)[0]
    ok("THE WEEKLY REPORT REGISTERS THE STRONGEST ONE, and only one", len(filed_) == 2 and filed_[1]["drafted_by_report"] and filed_[1]["from"] == "2026-06-02" and "New test on paper" in two_
       and "It changes nothing on the site" in two_ and "NO CHANGE JUSTIFIED" in two_ and "A new test began on paper" in two_ and filed_[1]["place"] == 2, [f["proposal"]["id"] for f in filed_])
    three_ = lr.build(now=T.dl.instant("2026-06-02T15:00:00Z"), **kw)[0]
    ok("...and does not register the same one again", [f["proposal"]["id"] for f in filed_].count(filed_[1]["proposal"]["id"]) == 1
       and section(three_, "Would another rule").count("| " + filed_[1]["proposal"]["title"] + " |") == 1, [f["proposal"]["id"] for f in filed_])
finally:
    lr.ledger_picks = real_

# ---------------------------------------- 8e. a test is what it was when it began
shape = lambda p_, filed__, **kw: section(text(N, register=dict(R, proposals=[p_]), filed=filed__, **kw)[0], "Would another rule have done better?")     # noqa: E731
at_first = begun([EARLY])
ok("unchanged, it runs", row(shape(EARLY, at_first), P["title"])[6] == "Under test")
for field, new_value in (("rule", {"allowance": .01}), ("plan", dict(P["plan"], bets=101)), ("adopt_if", "Whenever it looks good."), ("title", P["title"] + " ")):
    touched = dict(EARLY, **{field: new_value})
    got = text(N, register=dict(R, proposals=[touched]), filed=copy.deepcopy(at_first))[0]
    ok("A TEST WHOSE {} CHANGED AFTER IT BEGAN IS SUSPENDED".format(field.upper()), "| Suspended | No verdict: its {} changed after it was registered".format(field.replace("_", " ")) in got
       and "**Look into it:**" in got and "NO CHANGE JUSTIFIED" in got, section(got, "Would another rule have done better?")[:900])
done_ = dict(EARLY, plan={"bets": 1, "days": 1, "by": "2026-12-20"})
shelf_ = []
lr.build(LEDGER, N, [], None, dict(R, proposals=[dict(done_, undo="x")]), T.CONFIG, T.later(days=16), False, None, shelf_, begun([done_]))
ok("...and no verdict is kept for it", shelf_ == [])
real_, lr.method = lr.method, lambda p_: "another"
try:
    ok("...so is one whose judging code changed", "Suspended | No verdict: the code that judges it changed" in shape(EARLY, copy.deepcopy(at_first)))
finally:
    lr.method = real_
ok("A RULE CANNOT BE ENTERED TODAY AND SCORED ON LAST MONTH: it counts from the day after the report first saw it", row(shape(EARLY, []), P["title"])[1:3] == ["2026-12-22 to 2027-12-31", "0"]
   and row(shape(EARLY, at_first), P["title"])[2] == "9", row(shape(EARLY, []), P["title"]))
got = text(N, register=dict(R, proposals=[]), filed=begun([EARLY]))[0]
ok("one taken out of the register is named, and keeps its place in line", "was taken out of the register after it began. It keeps its place in line" in got and "(1 begun so far)" in got)


@contextlib.contextmanager
def swapped(module, name, new):
    real__ = getattr(module, name)
    setattr(module, name, new)
    try:
        yield
    finally:
        setattr(module, name, real__)


# What would let a test be scored another way without a word: which prices could have
# been had, how a bet is graded, what the page had recommended, the day's page.
RULE_, GROUP_, LIST_ = P, bet_on(lr.PUBLISHED), LEAVE
was_ = {k: lr.method(p_) for k, p_ in (("rule", RULE_), ("bet", GROUP_), ("list", LIST_))}
for module, name, kinds_ in ((T.dl, "offered", "rule bet"), (T.dl, "reading", "rule bet"), (T.dl, "_graded", "rule bet"), (T.dl, "profit", "rule bet"), (T.dl, "replay", "rule"), (T.dl, "day_page", "bet"), (T.dl, "games", "rule bet"), (lr, "_both_ways", "bet"), (lr, "_item", "bet list"), (lr, "recommended", "rule bet"),
                             (lr, "against", "rule bet"), (lr, "_window", "rule bet"), (lr, "closes", "rule bet"), (lr, "offer", "bet"), (lr, "_picked", "bet"), (lr, "gap", "list"), (lr, "gains", "rule bet list"),
                             (lr, "verdict", "rule bet list"), (lr, "bar", "rule bet list"), (pc, "judged", "rule bet")):
    with swapped(module, name, T.page):
        hit = {k for k, p_ in (("rule", RULE_), ("bet", GROUP_), ("list", LIST_)) if lr.method(p_) != was_[k]}
    ok("...so is a change to {}.{}, for the tests it could move and no others".format(module.__name__, name), hit == set(kinds_.split()), hit)
with swapped(lr, "MAX_DARK", .5):
    ok("...or to a number it is judged by", all(lr.method(p_) != was_[k] for k, p_ in (("rule", RULE_), ("bet", GROUP_), ("list", LIST_))))
with swapped(pc, "PRODUCTION", dict(pc.PRODUCTION, allowance=.03)):
    ok("...or to the rule in use", lr.method(RULE_) != was_["rule"])


def noted(x):
    """Words."""
    # why
    return x + 1  # one more


def plain_(x):
    return x + 1


ok("...while its comments and descriptions may be corrected", lr._source(noted).split("\n")[1:] == lr._source(plain_).split("\n")[1:], lr._source(noted))

# NOTHING A LATER TEST DOES REACHES ONE ALREADY ON FILE. `wide` asks to leave out
# the published NFL picks, so it depends on more settings than a rule test does.
wide = dict(LEAVE, id="wide", title="Leave these out", registered="2026-11-01", picks={"do": "leave out", "from": lr.PUBLISHED, "league": "NFL", "group": "all"}, plan={"bets": 5, "days": 3, "by": "2026-12-20"})
PAIR = [EARLY, wide]


def alone(filed__, config=T.CONFIG, extra=(), book=None):
    """The two tests' own rows, their bars and conditions, whatever else is on file."""
    book = [] if book is None else book
    got_ = lr.build(LEDGER, N, [], None, dict(R, proposals=PAIR + list(extra)), config, T.later(days=16), False, None, book, filed__)[0]
    part_ = section(got_, "Would another rule have done better?")
    return [row(part_, p_["title"]) for p_ in PAIR], [(v["proposal"], v["state"], v["place"], v["figures"]["bar"], v["figures"]["units"], v["figures"]["compared"]) for v in book], got_


first_ = begun(PAIR)
kept_, book_ = json.dumps(first_, sort_keys=True), []
before_ = alone(copy.deepcopy(first_), book=book_)
ok("the two tests used below are read: one runs, one has a verdict", before_[0][0][6] == "Under test" and before_[1] and before_[1][0][0] == "wide", before_[:2])
crowd = [dict(EARLY, id="later" + str(n), title="Later idea {}".format(n), rule={"allowance": .001 * n}, registered="2026-12-22") for n in range(1, 13)]
crowded = copy.deepcopy(first_)
after_ = alone(crowded, extra=crowd)
ok("TWELVE LATER TESTS LEAVE THE EARLIER ONES' BAR, CONDITIONS, GAMES AND VERDICT EXACTLY AS THEY WERE", after_[:2] == before_[:2] and json.dumps(crowded[:2], sort_keys=True) == kept_
   and [f["place"] for f in crowded] == list(range(1, 15)), (before_[:2], after_[:2]))
tighter = copy.deepcopy(T.CONFIG)
tighter["betting_signals"]["nfl"].update(standout_threshold=80, max_break_even=.6)
ok("...NOR DOES ADOPTING ONE: other cut-offs for a published pick change what is published, not which picks an earlier test is about",
   len([i for i in lr.ledger_picks(LEDGER, tighter) if i["offered"] and i["sport"] == "nfl"]) < len([i for i in ALL if i["offered"] and i["sport"] == "nfl"])
   and alone(copy.deepcopy(first_), tighter)[:2] == before_[:2], alone(copy.deepcopy(first_), tighter)[:2])
ok("...the cut-offs are on file with the test, for its own league, and only where it asks for them", first_[1]["cutoffs"] == {"nfl": {k: T.CONFIG["betting_signals"]["nfl"].get(k) for k in ("standout_threshold", "max_break_even")}}
   and first_[0]["cutoffs"] is None)
ok("...nor is a finished test said to rest on results that changed, when only the cut-offs did", "was read on" not in alone(copy.deepcopy(first_), tighter, book=copy.deepcopy(book_))[2])
with swapped(pc, "RULE", "2027-01-01"):
    got = alone(copy.deepcopy(first_))
ok("...and when another rule is adopted, a test beside the old one stops without a verdict. It is not scored against the new one", got[0][0][6] == "Suspended" and "is no longer the one in use" in got[0][0][7]
   and got[1] == before_[1], got[0])
for field, value in (("place", 1), ("from", "2026-10-01"), ("cutoffs", {"nfl": {"standout_threshold": 10, "max_break_even": .99}})):
    edited = copy.deepcopy(first_)
    edited[1][field] = value
    got = alone(edited)
    ok("...and a hand edit to the {} on file stops it too".format(field), got[0][1][6] == "Suspended" and "the row it was registered in was edited" in got[0][1][7] and got[1] == [], got[0][1])
reused = [EARLY, dict(wide, title="Something else now", plan={"bets": 1, "days": 1, "by": "2027-12-31"})]
got = lr.build(LEDGER, N, [], None, dict(R, proposals=reused), T.CONFIG, T.later(days=16), False, None, copy.deepcopy(book_), copy.deepcopy(first_))[0]
ok("A FINISHED TEST'S VERDICT STAYS WITH THE WORDS IT WAS GIVEN FOR: its id cannot be used for another question", row(section(got, "Would another rule have done better?"), "Leave these out")
   and not row(section(got, "Would another rule have done better?"), "Something else now") and "“Something else now” uses the id of the finished test “Leave these out”" in got)

# TAKING A TEST BACK, only before it could count a game.
mine = begun([P])
first_row = json.dumps(mine[0], sort_keys=True)
at_ = lambda d_: T.dl.instant(d_ + "T18:00:00Z")     # noqa: E731
lr.withdraw(mine, P["id"], at_("2026-12-22"), "Mended.", "other")
OTHER = dict(P, id="other", title="The other")
next_ = lr.file_test(mine, OTHER, at_("2026-12-22"), False, T.CONFIG)
ok("a test may be withdrawn the day it was registered: its row stays as written, and it holds no place", json.dumps(mine[0], sort_keys=True) == first_row and [f["type"] for f in mine] == ["registration", "withdrawal", "registration"]
   and next_["place"] == 1 and mine[1]["games_counted"] == 0)
try:
    lr.withdraw(begun([P]), P["id"], at_("2026-12-23"), "It is losing.", None)
    refused = False
except ValueError as e:
    refused = "has begun" in str(e)
ok("...AND NOT ONCE A GAME COULD COUNT, when it would be a way to drop one that is losing", refused)
got = text(N, register=dict(R, proposals=[P, OTHER]), filed=mine)[0]
ok("...the report lists it as withdrawn, with why, and runs the other", row(section(got, "Would another rule have done better?"), P["title"])[6] == "Withdrawn" and row(section(got, "Would another rule have done better?"), "The other")[6] == "Under test"
   and "**Withdrawn before it began:**" in got and len(mine) == 3)
forged = begun([P]) + [dict(mine[1], on="2026-12-29")]
ok("...a withdrawal written later than that is called what it is", "was withdrawn on 2026-12-29, after it began. Count it as rejected" in text(N, filed=forged, now=T.later(days=16))[0])
with open(os.path.join(lr.REPORTS, lr.REGISTRATIONS), "rb") as fh:
    began = fh.read().split(b"\n")[0]
ok("THE FIRST TEST'S REGISTRATION IS AS IT WAS WRITTEN, byte for byte, with its withdrawal after it", hashlib.sha256(began).hexdigest()[:16] == "91ef7b2d874cd9fb" and "no-allowance" in BACK
   and BACK["no-allowance"]["on"] == ON_FILE[0]["from"] and BACK["no-allowance"]["replaced_by"] == P["id"], hashlib.sha256(began).hexdigest()[:16])
live_ = {f["proposal"]["id"]: f for f in lr.registrations(ON_FILE)}
ok("...and its replacement asks the same question of the same number of bets by the same day", all(live_[P["id"]]["proposal"][k] == ON_FILE[0]["proposal"][k] for k in ("rule", "plan", "against", "registered", "change", "undo"))
   and live_[P["id"]]["place"] == 1)
shut_ids = {v["proposal"] for v in lr.load_verdicts(lr.REPORTS)}
ok("EVERY OPEN TEST ON FILE IS AS IT BEGAN, words and judging code. If the code changed: a new id for each open test, never an edited row", all(
    p["id"] in live_ and lr.tampered(live_[p["id"]], p) == "" for p in R["proposals"] if p["id"] not in shut_ids), [lr.tampered(live_[p["id"]], p) if p["id"] in live_ else "not on file" for p in R["proposals"]])

ok("before and after a change are different games, and the table says that proves nothing", "is not proof that a change worked" in section(weekly_, "Changes in use"))

part = section(text(sun(T.part))[0], "Data and grading problems")
ok("a clean record says so", "None found" in part)
part = section(text(T.part, now=T.later(days=4))[0], "Data and grading problems")
ok("a game with no result is in the report until it has one", "has had no result for 4 days" in part and T.WAS in part, part)

# ------------------------------------------------------------ 9. the forward test
with T.tempfile.TemporaryDirectory() as tmp:
    ok("no forward record: said, not counted as zero", "not read in this run" in section(text([], folder=tmp)[0], "Production against"))
    os.makedirs(os.path.join(tmp, "live"))

    def put(pilot, slot=None):
        for name in ("predictions", "results", "reviews"):
            with open(os.path.join(tmp, "live", name + ".jsonl"), "w") as fh:
                for r in FW[name]:
                    more = {"pilot": pilot, "slot": slot or r.get("slot")}
                    r = dict(r, **{k: v for k, v in more.items() if k in r})
                    if name == "reviews":           # EDIT: moved onto the two games that have a result
                        r["prediction"] = r["prediction"].replace("401910169|morning", "401910167|late").replace("401910170|morning", "401910168|late")
                    if name == "predictions":       # ADDED: the numbers the pilot rows carry, trimmed from the fixture
                        r.update(slate_date="2026-12-21", market={"decision": {"fair_home": .55}}, models={
                            "production_score": {"prob": .6}, r["sport"] + "_ensemble": {"prob": .3}})
                    fh.write(json.dumps(r) + "\n")
    put(True)
    ok("trial rows are never counted", row(text([], folder=tmp)[0], "NBA", "0", "0", "0", "1,535"))
    put(False)
    ok("the late look at a game is not the counted one", row(text([], folder=tmp)[0], "NBA", "3", "0", "0", "1,535"))
    put(False, "morning")
    got = section(text([], folder=tmp)[0], "Production against")
    nba = [p for p in FW["predictions"] if p["sport"] == "nba"]
    ok("counted ones are, against the number the plan needs, this week and all time", row(got, "NBA", str(len(nba)), "2", "2", "1,535") and row(got, "NFL", "0", "0", "0", "1,070")
       and row(text([], folder=tmp, now=T.later(days=9))[0], "NBA", str(len(nba)), "0", "2", "1,535"), got)
    ok("production, the challenger and the market are scored on the same games", row(got, "NBA: Production")[1] == row(got, "NBA: Challenger")[1] == row(got, "NBA: Market")[1] == "2"
       and row(got, "NBA: Production")[3] != row(got, "NBA: Challenger")[3])
    wins_ = [r for r in FW["results"] if r["winner"]]
    with open(os.path.join(tmp, "live", "results.jsonl"), "a") as fh:      # MADE UP: the feed took one winner away, a day later
        fh.write(json.dumps(dict(wins_[0], type="correction", winner=None, was={"winner": wins_[0]["winner"]})) + "\n")
    fixed = section(text([], folder=tmp)[0], "Production against")
    ok("A SCORE CORRECTED TO NO WINNER LEAVES THE COUNT, and the report says a score was corrected", row(fixed, "NBA", str(len(nba)), "1", "1", "1,535") and "1 final score was corrected" in fixed
       and "corrected" not in got, fixed[:900])
    ends = {r["key"] for r in wins_}
    reviews = [r for r in FW["reviews"] if r["prediction"].split("|")[1] in ("401910169", "401910170")]
    table_ = [row(got, who + ", " + word) for who in ("Production", "Challenger") for word in ("serious objection", "none")]
    ok("ONE GAME IS NOT TWO REVIEWS: each forecaster has its own rows", len(reviews) == 4 and len(ends) == 2
       and int(table_[0][1]) + int(table_[1][1]) == int(table_[2][1]) + int(table_[3][1]) == len(reviews) // 2, table_)
    with open(os.path.join(tmp, "live", "closing.jsonl"), "w") as fh:
        for r in FW["closing"]:
            fh.write(json.dumps(r) + "\n")
    shut = lr.closes(tmp)
    ok("a closing price joins its game: by id, and for the NFL by day and club, where ESPN's WSH is our WAS", len(shut) == len(FW["closing"])
       and lr._at_close({"key": T.WAS, "sport": "nfl", "slate": "2026-12-20", "home": "WAS"}, {"key": "home", "decimal": 1.5}, shut) is not None
       and all(lr._at_close({"key": r["key"], "sport": "nba", "slate": "x", "home": "x"}, {"key": "away", "decimal": 2.0}, shut) is not None
               for r in FW["closing"] if r["fact"]["sport"] == "nba"), sorted(shut))
    more = [{"sport": "nba", "id": "77", "day": "2026-12-22", "home": "X", "home_close": -150, "away_close": 130}, dict(sport="nba", id=next(gid for lg, *gid in shut if lg == "nba")[0], day="x", home="x", home_close=-900, away_close=600)]
    both_ = closing_prices.known(tmp, more)
    ok("THE CLOSING PRICES READ AGAIN JOIN THE FORWARD TEST'S LOG, whose own number stands where both have one", ("nba", more[1]["id"]) in shut and len(both_) == len(shut) + 1
       and all(both_[k] == v for k, v in shut.items()) and ("nba", "77") in both_, (sorted(map(str, both_)), sorted(map(str, shut))))
    got = text(WITH, folder=tmp)[0]
    ok("...and the report says how many it found", "**Closing price on file:** 1 of 8" in got, section(got, "Data and grading problems"))

# ------------------------------------------------------- 10. written once, on time
at = lambda s: T.dl.instant(s)     # noqa: E731
with T.tempfile.TemporaryDirectory() as tmp:
    def names(when):
        return [lr.period(at(when), m)[3] for m in lr.due(at(when), tmp)]
    ok("nothing before 5 AM Eastern on Tuesday; then the week", names("2026-12-22T09:59:00Z") == ["weekly-2026-12-15"] and names("2026-12-22T10:00:00Z") == ["weekly-2026-12-22"])
    open(os.path.join(tmp, "weekly-2026-12-22.md"), "w").close()
    ok("ONCE: the file is there, so every later run that week writes nothing", [names("2026-12-{}T{}:25:00Z".format(d, h)) for d, h in ((22, 12), (23, 10), (28, 16), (29, "09"))] == [[]] * 4)
    ok("A TUESDAY OF FAILED RUNS IS MADE UP ON WEDNESDAY, as the same report", names("2026-12-30T15:00:00Z") == ["weekly-2026-12-29"])
    ok("the month from the 2nd, once its last day is graded, and up to two weeks late", [names(d + "T12:00:00Z") for d in ("2027-01-01", "2027-01-02", "2027-01-16", "2027-01-17")]
       == [["weekly-2026-12-29"], ["weekly-2026-12-29", "monthly-2026-12"], ["weekly-2027-01-12", "monthly-2026-12"], ["weekly-2027-01-12"]])

    class Clock(datetime.datetime):
        @classmethod
        def now(cls, tz=None):
            return at("2027-01-02T12:00:00Z")
    real, asked_ = (lr.datetime.datetime, lr.decision_log.load, closing_prices.fill), []
    lr.datetime.datetime, lr.decision_log.load = Clock, lambda folder=None: WITH
    closing_prices.fill = lambda games_, folder, now: asked_.append([g["status"] for g in games_]) or closing_prices.known(folder, [])
    try:
        with contextlib.redirect_stdout(io.StringIO()) as heard:
            codes_ = [lr.main(["--due", tmp]) for _ in range(2)]
    finally:
        lr.datetime.datetime, lr.decision_log.load, closing_prices.fill = real
    ok("BEFORE A REPORT IS WRITTEN the closing prices it lacks are asked for once more, the bets first, and not on a day without one", len(asked_) == 1 and asked_[0][0] == "BET"
       and asked_[0] == sorted(asked_[0], key=lambda x: {"BET": 0, "NO BET": 1}.get(x, 2)) and len(asked_[0]) > 5, asked_)
    ok("the job's own command writes both once, and the second run writes nothing", codes_ == [0, 0] and heard.getvalue().count("wrote") == 2 and heard.getvalue().strip().endswith("nothing due")
       and sorted(os.listdir(tmp)) == ["monthly-2026-12.md", "registrations.jsonl", "weekly-2026-12-22.md", "weekly-2026-12-29.md"]
       and [json.loads(l)["proposal"]["id"] for l in open(os.path.join(tmp, "registrations.jsonl"), encoding="utf-8")] == [p["id"] for p in lr.load_register()["proposals"]], heard.getvalue())
with T.tempfile.TemporaryDirectory() as tmp:
    file_ = os.path.join(tmp, lr.VERDICTS)
    ended = dict(P, registered="2026-12-01", plan={"bets": 1, "days": 1, "by": "2026-12-20"})
    real = lr.datetime.datetime, lr.load_register, lr.decision_log.load, closing_prices.fill
    closing_prices.fill = lambda games_, folder, now: closing_prices.known(folder, [])
    with open(os.path.join(tmp, lr.REGISTRATIONS), "w", encoding="utf-8") as fh:
        fh.write(json.dumps(begun([ended])[0], ensure_ascii=False) + "\n")
    lr.load_register, lr.decision_log.load = lambda path=None: dict(R, proposals=[ended]), lambda folder=None: T.first
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            for when in ("2026-12-29T12:00:00Z", "2026-12-29T16:00:00Z", "2027-01-05T12:00:00Z"):
                lr.datetime.datetime = type("Clock", (datetime.datetime,), {"now": classmethod(lambda cls, tz=None, when=when: at(when))})
                lr.main(["--due", tmp])
                lr.datetime.datetime = real[0]
    finally:
        lr.datetime.datetime, lr.load_register, lr.decision_log.load, closing_prices.fill = real
    lines = open(file_, encoding="utf-8").read().splitlines() if os.path.exists(file_) else []
    ok("the job writes a finished test down once, over three runs and two weeks", [json.loads(l)["proposal"] for l in lines] == [P["id"]] and len(glob.glob(tmp + "/weekly-*.md")) == 2, lines)
job = open(os.path.join(REPO, ".github", "workflows", "record-picks.yml"), encoding="utf-8").read()
ok("...and the workflow runs that command, one run at a time", "learning_report.py --forward forward-data --due reports/learning" in job and "group: record-picks" in job and "cancel-in-progress: false" in job)
ok("...and refuses to commit a change to a verdict already written", "-- 'data/decisions/*.jsonl' 'data/*.jsonl' 'reports/learning/*.jsonl'" in job)

print("\nlearning reports: {} checks pass".format(_passed) if not _failed else "\n{} FAILED: {}".format(len(_failed), "; ".join(_failed)))
sys.exit(1 if _failed else 0)
