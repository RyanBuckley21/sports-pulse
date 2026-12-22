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
import sys

import espn_odds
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
                      ".github/workflows/record-picks.yml"}, sorted(set(readers)))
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
digest = hashlib.sha256(code.encode()).hexdigest()[:16]
ok("the betting rule is the one its date names", PINNED.get(pc.RULE) == digest, "{} {}".format(pc.RULE, digest))
page_code = inspect.getsource(pc).replace(inspect.getsource(pc.bet), "")
ok("...and the page never hands it another one", page_code.count("bet(card, key, ") == 1 and "rule=" not in page_code and pc.PRODUCTION == {
    "allowance": .02, "band": (-250, 100), "pinnacle": True}, pc.PRODUCTION)

# EVERY PROPOSAL SAYS ALL OF IT BEFORE IT IS TESTED.
P = R["proposals"][0]
ok("every proposal says what is wrong, on what evidence, how sure, what changes, what it should do, what could go wrong, how it is tested, "
   "what adopts it, what rejects it and how to undo it", R["proposals"] and all(lr.incomplete(p) == [] for p in R["proposals"]), [lr.incomplete(p) for p in R["proposals"]])
ok("...one that leaves any of it out is named", all(lr.incomplete(dict(P, **{f: ""})) for f in lr.FIELDS)
   and lr.incomplete(dict(P, expected={"accuracy": "x", "calibration": "y"})) == ["expected profitability"] and lr.incomplete(dict(P, rule={"weight": 2})) == ["rule: weight"])
ok("...is dated, against the rule in use, with a planned number of at least {} bets and {} days".format(lr.MIN_N, lr.MIN_DAYS), all(
    datetime.date.fromisoformat(p["registered"]) and p["against"] in PINNED and p["plan"]["bets"] >= lr.MIN_N and p["plan"]["days"] >= lr.MIN_DAYS
    and p["plan"]["by"] > p["registered"] for p in R["proposals"]) and len({p["id"] for p in R["proposals"]}) == len(R["proposals"]))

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
        lr.file_test(filed, p, T.dl.instant(p["registered"] + "T15:00:00Z"), False)
    return filed


def text(decisions, monthly=False, now=NOW, folder=None, ledger=LEDGER, register=R, filed=None):
    return lr.build(ledger, decisions, [], [], register, T.CONFIG, now, monthly, folder, None, begun(register["proposals"]) if filed is None else filed)


def section(body, title):
    return body.split("## " + title)[1].split("\n## ")[0]


def row(body, *start):
    """The cells of the table row that starts with these."""
    return next(([c.strip() for c in line.strip("|").split("|")] for line in body.splitlines() if line.startswith("| " + " | ".join(start) + " |")), None)


body, name = text([])
ok("before the tab is live it says so, and still reports the graded picks", section(body, "Recommended bets").count("the tab is not live") == 1
   and row(body, "Published picks: NFL", "All time") and row(section(body, "Published picks at their price"), "NFL", "All time"))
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
got = section(text([])[0], "Published picks at their price")
ok("this week and all time are two rows, each with its own count", row(got, "All", "This week")[2] == str(len(only)) and 0 < len(only)
   and row(got, "All", "All time")[2] == str(sum(i["offered"] and i["day"] <= "2026-12-21" for i in ALL)) and len(only) < sum(i["offered"] for i in ALL), (len(only), len(ALL)))
cap = T.CONFIG["betting_signals"]["nba"]["max_break_even"]
held = [i for i in ALL if not i["offered"]]
ok("a lean the site graded and never offered (past the price limit) is apart from the picks", held and all(1 / i["decimal"] > T.CONFIG["betting_signals"][i["sport"]]["max_break_even"] for i in held)
   and row(got, "Graded, never offered", "All time")[2] == str(sum(i["day"] <= "2026-12-21" for i in held)) and cap < 1, len(held))
flagged = copy.deepcopy(LEDGER)
hit = next(r for g in lr.signal_report.latest_run_rows(flagged).values() for r in g if lr.ledger_picks([r], T.CONFIG) and lr.ledger_picks([r], T.CONFIG)[0]["offered"])
hit["flags"] = ["unverified_starter"]
ok("...and so is one on a game the site held back", sum(i["offered"] for i in lr.ledger_picks(flagged, T.CONFIG)) == sum(i["offered"] for i in ALL) - 1)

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
ok("a wrong winner on a game with no price is still wrong", a[2:6] == b[2:6] == ["9", "0", "9", "55.6%"] and a[7] != b[7], (a, b))
late = T.rows_ + [T.dl._result("result", T.J, *T.score(20, 27), T.later(days=9))]
got = section(text(late, now=T.later(days=10))[0], "Did we name the winner?")
ok("“Winner unclear” is counted as naming no winner, and in no percentage", row(got, "Picks tab: our models", "All time")[2:5] == ["2", "1", "0"]
   and row(got, "Picks tab: likely winners", "All time")[3:5] == ["0", "1"], row(got, "Picks tab: our models", "All time"))
ok("...nor is a chance printed as a range judged as one", lr.stated(T.dl.games(late)) == [] and len(lr.stated(TAB)) == 6, len(lr.stated(TAB)))
got = row(section(body, "Were the chances right?"), "Win Model")
ours = lr.stated(TAB)
ok("our chance is scored against the market's on the same games", got[1] == "6" and abs(float(got[3]) - sum(-lr.math.log(i["ours"] if i["home"] else 1 - i["ours"]) for i in ours) / 6) < 1e-4, got)


def unsure(data):
    for g in data["insights"]["games"]:
        if g["home"]["abbr"] == "WAS":
            g["reliability"] = {"level": "reduced", "reason": "unverified_starter", "why": ["x"]}


away, _ = T.dl.capture(T.page(was=-185, change=unsure), [], T.NOW, T.BUILT)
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
ok("...right to pass goes by the closing price, whatever the score", lr.passes([dict(p, close=-.03) for p in many("won", 3)] + [dict(p, close=.01) for p in many("lost", 1)])[0][5] == "3 of 4")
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
    raw = T.dl.capture(T.page(change=change), [], T.dl.instant(seen), up)[0]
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
    rows_, _ = T.dl.capture(src, [], T.NOW, T.BUILT)
    return rows_ + T.dl.settle(rows_, T.answer({T.WAS: T.score(24, 20)} if share else {}), T.day2)


N = near(True)
at = next(r for r in N if r.get("key") == T.WAS)["sides"]["home"]
ok("fixture: WAS at -220 is a pass inside the allowance", (at["status"], at["code"]) == ("NO BET", "inside_allowance"), (at["status"], at["code"]))
got = lr.trial(T.dl.games(N), EARLY, CLOSE)
diff = [i for i in got if i["old"] != i["new"]]
ok("THE PROPOSED RULE ON THE SAME GAMES AND PRICES: every game compared, one different, worth its own profit less nothing",
   len(got) == 9 and [(i["key"], i["old"], i["new"]) for i in diff] == [(T.WAS, None, "home")] and abs(diff[0]["x"] - 100 / 220) < 1e-6
   and abs(diff[0]["c"] - (.7 * (1 + 100 / 220) - 1)) < 1e-6 and all(i["x"] == i["c"] == 0 for i in got if i not in diff), diff)
ok("...the rule in use, run the same way, gives back what the page said", all(lr._choice(g["primary"], None) == (g["side"]["key"] if g["status"] == "BET" else None) for g in TAB if g["primary"]))
ok("...games from before it was written down are never used", lr.trial(T.dl.games(N), dict(P, registered="2026-12-20"), CLOSE) == [])
ok("...nor games under another rule", lr.trial(T.dl.games(N), dict(EARLY, against="2026-01-01"), CLOSE) == [])
hidden, _ = T.dl.capture(T.page(was=-220), [], T.NOW, "2026-12-20T10:17:04Z")
ok("...nor a price that had run out before the page went up", not [i for i in lr.trial(T.dl.games(hidden), EARLY, CLOSE) if i["new"]])


def run_of(n, c, x, days_=40, noise=.066, seed=4):
    """MADE UP: n different bets worth `c` at the close, with the spread measured
    on real prices, and `x` units each."""
    r_ = random.Random(seed)
    return [{"day": str(datetime.date(2027, 1, 1) + datetime.timedelta(days=i * days_ // n)), "key": str(i), "old": None, "new": "home",
             "x": x, "c": r_.gauss(c, noise)} for i in range(n)]


plan = lambda items, count=1, today="2027-06-01": lr.verdict(items, P, count, today)[0]     # noqa: E731
ok("NO VERDICT BEFORE THE PLANNED NUMBER, however good it looks", plan(run_of(99, .2, 1.0)) == "Under test" and plan(run_of(150, .2, 1.0, days_=19)) == "Under test")
ok("a real gain at the planned number goes to the owner, and says it changes nothing by itself", plan(run_of(100, .03, .1)) == "Your decision"
   and "unless you approve" in lr.verdict(run_of(100, .03, .1), P, 1, "2027-06-01")[1])
ok("...the same gain with no units behind it does not, nor units with no gain at the close", plan(run_of(100, .03, -.1)) == "Rejected" and plan(run_of(100, -.03, .5)) == "Rejected")
ok("only the planned number is read: a good run after it does not rescue it", plan(run_of(100, -.01, .1) + [
    dict(i, day="2027-03" + i["day"][7:] if i["day"] < "2027-02" else "2027-04" + i["day"][7:], key="z" + i["key"]) for i in run_of(300, .2, 1.0, days_=59)]) == "Rejected")
turned = [dict(i, c=i["c"] + (.12 if i["day"] < "2027-01-21" else -.05)) for i in run_of(100, 0, .1)]
ok("...nor does a gain that was all in the first half", lr.spread(turned, lambda i: i["c"])[1] > 0 and plan(turned) == "Rejected")
edge = next(r_ for r_ in (run_of(100, .016, .1, seed=s) for s in range(200)) if .012 < lr.spread(r_, lambda i: i["c"])[3] < .04 and plan(r_) == "Your decision")
ok("the bar rises with every rule ever put forward", plan(edge, 1) == "Your decision" and plan(edge, 10) == "Rejected")
ok("too rare to matter by its deadline is an answer", plan(run_of(12, .2, 1.0), today="2028-01-01") == "Rejected")
lucky = sum(plan(run_of(100, 0, .1, seed=s)) == "Your decision" for s in range(200))
ok("a rule worth nothing reaches the owner about one time in forty", lucky <= 12, lucky)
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
        body_ = lr.build([], decisions, [], [], dict(R, proposals=[mine] + [dict(SIX, id="other" + str(i), title="Other") for i in range(others)]), T.CONFIG,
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
    ok("...where working it out again would have changed it", told(six, "2027-02-16", [], folder=None)[0] == "Under test")
    changed = [dict(r, type="correction", home_score=20, away_score=24, winner="away", was={k: r[k] for k in ("status", "home_score", "away_score", "winner")}) if r["type"] == "result" and r["slate"] == "2027-01-05" else r for r in six]
    got = told(six + [r for r in changed if r["type"] == "correction"], "2027-02-02", book)
    ok("...a score changed after that is put to the owner, not worked in", got[1] == kept and "was read on 1 result that changed afterwards" in got[2] and "changed afterwards" not in told(six, "2027-02-02", book)[2], got[1])
    ok("...what is kept says what was read, by which rule, against how many", (book[0]["read_to"], book[0]["rules_registered"], book[0]["plan"]["by"], len(book[0]["figures"]["games"]),
       book[0]["figures"]["games"][-1]["day"]) == ("2027-01-25", 1, "2027-01-15", 6, "2027-01-15"), book[0])
    ok("a report for an earlier week, made up after it, does not know the verdict yet", told(six, "2027-01-12", book)[0] == "Under test")
    after_ = [dict(book[0], read_to="2027-02-01")]
    ok("...and when it reaches one of its own, only the first is on file", told(six, "2027-01-26", after_)[0] == "Your decision" and len(after_) == 1, len(after_))
    got = told(FIVE, "2027-01-22", [], by="2027-01-20")
    ok("...nor does one written after the last day close it on days it has not seen", got[0] == "Under test" and "No verdict before then" in got[1][7], got[1])

# ------------------------------------------------------- 8. the ten questions
sun = lambda rows_: [r for r in rows_ if r["slate"] == "2026-12-20"]     # noqa: E731    Monday's game had no page of its own here


def asked(body_):
    """{number: (question, answer)} as the report prints them."""
    return {int(n): (q, a) for n, q, a in lr.re.findall(r"(?m)^(\d+)\. \*\*(.+?)\*\* (.+)$", section(body_, "The ten questions"))}


weekly_, monthly_ = text(sun(WITH), folder=None)[0], text(sun(WITH), monthly=True, now=T.dl.instant("2027-01-02T11:00:00Z"))[0]
ok("EVERY REPORT, WEEKLY OR MONTHLY, ANSWERS THE OWNER'S TEN QUESTIONS FIRST AND IN ORDER", all(
    [q for _, (q, _) in sorted(asked(b).items())] == list(lr.QUESTIONS) and len(lr.QUESTIONS) == 10 and all(len(a) > 5 for _, a in asked(b).values())
    and b.index("## The ten questions") < b.index("# Part 1") for b in (weekly_, monthly_, text([])[0])), asked(weekly_))
heads = [l for l in weekly_.splitlines() if l.startswith("# Part")]
ok("...then forecasts, bets, passes, what could not be judged and boosted tickets, each in its own part", heads == [
    "# Part 1: Forecasts", "# Part 2: Bets", "# Part 3: Passes", "# Part 4: What could not be judged", "# Part 5: Boosted tickets"], heads)
Q = {n: a for n, (_, a) in asked(weekly_).items()}
ok("one lost bet is told as one lost bet, and as too early to say", Q[3].startswith("Too early to say. 1 recommended, 1 finished: −1.0 units"), Q[3])
ok("...with the passes counted on verified prices only, and nothing claimed for them", "None shown yet." in Q[5] and "None shown yet." in Q[6] and "Verified passes finished so far" in Q[5], (Q[5], Q[6]))
ok("...the game nobody could check, by what was missing", "1 game (1 this week): the book's price moved after the comparison (1)" in Q[7], Q[7])
ok("NO CHANGE JUSTIFIED is said in those words, with what stays and on what evidence", Q[9].startswith("**NO CHANGE JUSTIFIED.**") and "2-point allowance (" in Q[10] and "−250 to +100" in Q[10] and "Pinnacle" in Q[10], (Q[9], Q[10]))
# Then each answer when there is enough to say yes or no. MADE UP repeats of real rows.
blank = dict(when="This week", within=lambda x: [], offered=[], bets=[], passed=[], likely=[], ours=[], moved=[], unsure=[], unclear=0, wrong={}, change=[], tests=None)
say = lambda n, **kw: lr.answers(**dict(blank, **kw))[n - 1]     # noqa: E731
wide = lambda items, step=1: [dict(b_, day=str(datetime.date(2026, 1, 1) + datetime.timedelta(days=i % 50))) for i, b_ in enumerate(items)]     # noqa: E731
ok("winners: less often than the market expected, only when the range says so", say(1, offered=picks(600, -.12)).startswith("Less often than the market expected.")
   and say(1, offered=picks(600)).startswith("About as often as the market expected.") and say(1, offered=picks(99, -.5)).startswith("Too early to say."), say(1, offered=picks(600, -.12)))
mixed_days = lambda items: [dict(i, day=str(datetime.date(2026, 1, 1) + datetime.timedelta(days=n // 7))) for n, i in enumerate(items)]     # noqa: E731
chance = lambda right_, n=300: mixed_days([{"ours": right_ if n_ % 10 < 6 else 1 - right_, "market": .6, "home": int(n_ % 10 < 6)} for n_ in range(n)])     # noqa: E731
ok("chances: worse than the market's is no, better is yes, and thirty games is neither", say(2, ours=chance(.3)).startswith("No: the market’s were better.")
   and say(2, ours=chance(.9)).startswith("Yes, and better") and say(2, ours=chance(.9, 30)).startswith("Too early"), say(2, ours=chance(.3)))
lost_, won_ = many("lost", 140) + many("won", 10), many("won", 140) + many("lost", 10)
ok("bets: a profit or a loss is claimed only past its range", say(3, bets=won_).startswith("Yes. 150 recommended") and say(3, bets=lost_).startswith("No. 150 recommended") and say(3, bets=lost_[:50]).startswith("Too early"), say(3, bets=won_))
good = [dict(b_, close=.02 + .01 * (i % 3)) for i, b_ in enumerate(lost_)]
ok("prices: favorable ones are yes though the bets lost", say(4, bets=good).startswith("Yes. 150 of 150 recommended bets beat the closing price") and say(3, bets=good).startswith("No."), say(4, bets=good))
ok("restrictions: one whose passes keep losing is named as preventing losses, and one whose passes keep winning as shutting out winners",
   say(5, passed=lost_).startswith("“The price needs more than the market's chance”: 150 passes returned −") and "None shown yet." in say(6, passed=lost_)
   and say(6, passed=won_).startswith("“The price needs more") and "None shown yet." in say(5, passed=won_), (say(5, passed=lost_), say(6, passed=won_)))
dark = [{"day": "2026-12-22", "code": "comparison_expired", "then": t, "close": c} for t, c in (("BET", .03), ("NO BET", -.02), (None, None))]
ok("missing information: what it might have changed, from the last answer and the closing price", "1 of the 2 unanswered games had been a BET" in say(8, unsure=dark) and "1 of 2 unanswered games were worth taking" in say(8, unsure=dark)
   and lr.missing(dark, lambda x: x[:1]) == [["The comparison was over 15 minutes old", 1, 3, "1 of 2", "1 of 2"]] and "in 2 games our winner depended on it" in say(8, unclear=2), say(8, unsure=dark))

ok("AN EMPTY RECORD IS NOT A CLEAN ONE: before the first decision, “nothing was missing” cannot be said", all("on record yet" in say(n) for n in (7, 8)), (say(7), say(8)))
shown_ = [dict(lost_[0], close=.01)]
ok("...and with verified answers on record, it can", say(7, bets=shown_).startswith("None: every answer on file was verified") and say(8, bets=shown_) == "Nothing was missing.", (say(7, bets=shown_), say(8, bets=shown_)))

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
ok("A NO BET NOBODY HAD CHECKED IS NAMED AS ONE, IN NO CONCLUSION ABOUT PASSING", was > 10 and "{} answers printed NO BET on 2026-12-20 rested on prices nobody had confirmed".format(was) in asked(got)[7][1]
   and "None settled." in section(got, "What we passed on") and "No verified pass has finished." in asked(got)[5][1] and row(got, "2026-12-20", str(was)), (was, asked(got)[7]))
ok("...and its row is kept as it was written", json.dumps(old_[:len(json.loads(frozen))], sort_keys=True) == frozen)

ok("a finished test is put to the owner; holes in the record are apart from any change; a corrected score is not a hole",
   "Needs your decision" in lr.actions([(P, "Your decision", "Met.", {}, False)], [], [])[0][0] and lr.actions([(P, "Under test", "", {}, False)], [], []) == ([], [])
   and lr.actions([], [], [("no_result", "x")])[0] == [] and "Fix the record first" in lr.actions([], [], [("no_result", "x")])[1][0] and lr.actions([], [], [("corrected", "x")]) == ([], []))

# ------------------------------------------- 8b. a pattern becomes a test by itself
strong = picks(600, -.12)
flag = lambda items, where="published picks", key=("NFL", "score: 70–79"): [(where, key, items, lr.judge(items, 40), lr.spread(items, lr.gap))]     # noqa: E731
draft = lambda **kw: lr.drafts(**dict(dict(found=[], passed=[], bets=[], looked=40, tried=1, now=NOW), **kw))     # noqa: E731
made, why = draft(found=flag(strong))
D_ = made[0]
ok("A PATTERN PAST ITS BAR IS WRITTEN UP AS ONE RULE, with everything a proposal must say", len(made) == 1 and lr.incomplete(D_) == [] and D_["picks"] == {
    "from": "published picks", "league": "NFL", "group": "score: 70–79", "do": "leave out"} and D_["against"] == pc.RULE and json.loads(json.dumps(D_)) == D_, (lr.incomplete(D_), why))
ok("...its sample size and last day set before a game is played, and sized for half the effect seen", D_["registered"] == "2026-12-22" and D_["plan"]["by"] > "2027-03-01" and D_["plan"]["days"] == lr.MIN_DAYS
   and D_["plan"]["bets"] == lr.needed(strong, 2) and 300 < lr.needed(strong, 2) < 900 and str(D_["plan"]["bets"]) in D_["adopt_if"] and D_["plan"]["by"] in D_["reject_if"], D_["plan"])
ok("...and one that has not cleared it is not", draft(found=flag(picks(600)))[0] == [] and draft(found=flag(picks(99, -.5)))[0] == [])
thin = [dict(i, decimal=1.4, profit=.4 if i["won"] else -1.0) for i in picks(600, .10)]
ok("winning more than the price said, by less than the margin, is nothing to bet", draft(found=flag(thin))[0] == [] and "less than the book’s margin" in draft(found=flag(thin))[1][0] and draft(found=flag(picks(600, .12)))[0][0]["picks"]["do"] == "bet")
rare = [dict(i, day=str(datetime.date(2016, 1, 1) + datetime.timedelta(days=6 * n))) for n, i in enumerate(picks(600, -.12))]
ok("one too rare to settle in two years is said to be, not registered", draft(found=flag(rare))[0] == [] and "years of them" in draft(found=flag(rare))[1][0], draft(found=flag(rare)))
costly = [dict(i, code=code) for i in won_ for code in ("inside_allowance",)]
ok("a restriction that shuts out winners is tested without it", [d["rule"] for d in draft(passed=costly)[0]] == [{"allowance": 0.0}] and lr.incomplete(draft(passed=costly)[0][0]) == []
   and draft(passed=[dict(i, code="price_too_short") for i in won_])[0] == [] and draft(passed=lost_)[0] == [])
over = [dict(b_, close=-.03 + .01 * (i % 3)) for i, b_ in enumerate(lost_)]
ok("...and bets that keep losing to the close, with twice the allowance", [d["rule"] for d in draft(bets=over)[0]] == [{"allowance": .04}] and draft(bets=good)[0] == [])
side_at = lambda american, chance_, pin, **rule: pc.judged({"american": american, "decimal": espn_odds.american_to_decimal(american), "break_even": 1 / espn_odds.american_to_decimal(american)},     # noqa: E731
                                                              chance_, pin, dict(pc.PRODUCTION, **rule))
for code, blocked in (("inside_allowance", (-110, .53, .53)), ("outside_range", (-300, .80, .80)), ("pinnacle_disagrees", (-110, .56, .53))):
    ok("...the looser rule for “{}” lets through what it stopped".format(code), side_at(*blocked)["code"] == code and side_at(*blocked, **lr.LOOSER[code][0])["status"] == "BET", side_at(*blocked))

# The test itself, on picks made after it was registered.
LEAVE = dict(D_, plan=dict(D_["plan"], bets=300, days=20, by="2027-12-31"))
new_ = lambda edge_, seed, **kw: [dict(i, key=str(n), close=-.04 + .001 * (n % 7), day=str(datetime.date(2027, 1, 1) + datetime.timedelta(days=n // 10)), tags={"score": "70–79"}, **kw)     # noqa: E731
                                  for n, i in enumerate(picks(300, edge_, seed=seed))]
read = lambda p_, items, count=1: lr.verdict(lr.trial_picks(items, p_, {1: 1}, "2028-02-01"), p_, count, "2028-02-01")     # noqa: E731
fair_ = sum(read(LEAVE, new_(0, seed))[0] == "Your decision" for seed in range(150))
ok("LEAVING OUT FAIR PICKS IS NOT A GAIN: judged against their prices, not in money, where leaving out anything would look like one", fair_ <= 9
   and sum(read(LEAVE, new_(-.15, seed))[0] == "Your decision" for seed in range(20)) >= 18, fair_)
mixed = new_(-.15, 1)
for n, i in enumerate(mixed):
    i["tags"]["score"] = "70–79" if n % 2 else "80–89"
got = lr.trial_picks(mixed, LEAVE, {})
ok("...every pick of that kind is compared, and only the group differs", len(got) == 300 and sum(i["old"] != i["new"] for i in got) == 150 and all(i["x"] == i["c"] == 0 for i in got if i["old"] == i["new"]))
ok("...none from the day it was registered or before, nor another league's", lr.trial_picks([dict(i, day="2026-12-22") for i in mixed], LEAVE, {}) == [] and lr.trial_picks([dict(i, sport="nba") for i in mixed], LEAVE, {}) == [])
BETIT = dict(LEAVE, picks=dict(LEAVE["picks"], do="bet"))
ok("betting a group is judged by the closing price and the units", read(BETIT, new_(0, 1))[0] == "Rejected" and read(BETIT, [dict(i, close=.03 + .001 * (n % 7), profit=.1) for n, i in enumerate(new_(0, 1))])[0] == "Your decision"
   and lr.trial_picks(new_(0, 1)[:1], BETIT, {}, "2028-01-01")[0]["wait"] and not lr.trial_picks(new_(0, 1)[:1], LEAVE, {}, "2028-01-01")[0]["wait"])

# The whole way, on a ledger with a flaw planted in it. MADE UP: each real NBA row
# repeated over 60 days, the home side losing far more often than it was priced to.
real_, planted = lr.ledger_picks, [dict(i, sport="nba", offered=True, key="nba|" + str(n), close=-.03) for n, i in enumerate(picks(900, -.12, days=90))]
filed_, shelf = begun(R["proposals"]), []
lr.ledger_picks = lambda rows_, config=None, shut_=None: planted + later_
try:
    later_ = []
    kw = dict(ledger=[], decisions=[], tickets=[], prices=[], register=R, config=T.CONFIG, folder=None, book=shelf, filed=filed_)
    one_ = lr.build(now=T.dl.instant("2026-06-02T12:00:00Z"), monthly=True, **kw)[0]
    ok("a monthly report prints the pattern and begins no test", len(filed_) == 1 and "New test on paper" not in one_)
    two_ = lr.build(now=T.dl.instant("2026-06-02T12:00:00Z"), **kw)[0]
    ok("THE WEEKLY REPORT REGISTERS THE STRONGEST ONE, and only one", len(filed_) == 2 and filed_[1]["drafted_by_report"] and filed_[1]["from"] == "2026-06-02" and "New test on paper" in two_
       and "It changes nothing on the site" in two_ and "NO CHANGE JUSTIFIED" not in two_, [f["proposal"]["id"] for f in filed_])
    three_ = lr.build(now=T.dl.instant("2026-06-02T15:00:00Z"), **kw)[0]
    ok("...and does not register the same one again", [f["proposal"]["id"] for f in filed_].count(filed_[1]["proposal"]["id"]) == 1
       and section(three_, "Would another rule").count("| " + filed_[1]["proposal"]["title"] + " |") == 1, [f["proposal"]["id"] for f in filed_])
    planted, sides_, filed_ = [], lr.sides, begun(R["proposals"])
    lr.sides = lambda tab_, status, shut_: costly if status == "NO BET" else []
    try:
        lr.build(now=T.dl.instant("2026-06-02T12:00:00Z"), **dict(kw, filed=filed_))
    finally:
        lr.sides = sides_
    ok("...nor a rule already under test by another name", [f["proposal"]["id"] for f in filed_] == [P["id"]] and draft(passed=costly)[0][0]["rule"] == P["rule"], [f["proposal"]["id"] for f in filed_])
finally:
    lr.ledger_picks = real_

# ---------------------------------------- 8c. a test is what it was when it began
shape = lambda p_, filed__, **kw: section(text(N, register=dict(R, proposals=[p_]), filed=filed__, **kw)[0], "Would another rule have done better?")     # noqa: E731
at_first = begun([EARLY])
ok("unchanged, it runs", row(shape(EARLY, at_first), P["title"])[6] == "Under test")
for field, new_value in (("rule", {"allowance": .01}), ("plan", dict(P["plan"], bets=101)), ("adopt_if", "Whenever it looks good."), ("title", P["title"] + " ")):
    touched = dict(EARLY, **{field: new_value})
    got = text(N, register=dict(R, proposals=[touched]), filed=copy.deepcopy(at_first))[0]
    ok("A TEST WHOSE {} CHANGED AFTER IT BEGAN IS SUSPENDED".format(field.upper()), "| Suspended | No verdict: its {} changed after it was registered".format(field.replace("_", " ")) in got
       and "**Look into it:**" in got and "NO CHANGE JUSTIFIED" not in got, section(got, "Would another rule have done better?")[:900])
done_ = dict(EARLY, plan={"bets": 1, "days": 1, "by": "2026-12-20"})
shelf_ = []
lr.build(LEDGER, N, [], [], dict(R, proposals=[dict(done_, undo="x")]), T.CONFIG, T.later(days=16), False, None, shelf_, begun([done_]))
ok("...and no verdict is kept for it", shelf_ == [])
real_, lr.method = lr.method, lambda: "another"
try:
    ok("...so is one whose judging code changed", "Suspended | No verdict: the code that judges it changed" in shape(EARLY, copy.deepcopy(at_first)))
finally:
    lr.method = real_
ok("A RULE CANNOT BE ENTERED TODAY AND SCORED ON LAST MONTH: it counts from the day after the report first saw it", row(shape(EARLY, []), P["title"])[1:3] == ["2026-12-22 to 2027-12-31", "0"]
   and row(shape(EARLY, at_first), P["title"])[2] == "9", row(shape(EARLY, []), P["title"]))
got = text(N, register=dict(R, proposals=[]), filed=begun([EARLY]))[0]
ok("one taken out of the register is named, and still raises the bar", "was taken out of the register after it began" in got and "ever put forward (1)" in got)
live_ = {f["proposal"]["id"]: f for f in lr.load_filed(lr.REPORTS)}
shut_ids = {v["proposal"] for v in lr.load_verdicts(lr.REPORTS)}
ok("EVERY OPEN TEST ON FILE IS AS IT BEGAN, words and judging code. If the code changed: a new id for each open test, never an edited row", all(
    p["id"] in live_ and lr.tampered(live_[p["id"]], p) == "" for p in R["proposals"] if p["id"] not in shut_ids), [lr.tampered(live_[p["id"]], p) if p["id"] in live_ else "not on file" for p in R["proposals"]])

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
    real = lr.datetime.datetime
    lr.datetime.datetime = Clock
    try:
        with contextlib.redirect_stdout(io.StringIO()) as heard:
            codes_ = [lr.main(["--due", tmp]) for _ in range(2)]
    finally:
        lr.datetime.datetime = real
    ok("the job's own command writes both once, and the second run writes nothing", codes_ == [0, 0] and heard.getvalue().count("wrote") == 2 and heard.getvalue().strip().endswith("nothing due")
       and sorted(os.listdir(tmp)) == ["monthly-2026-12.md", "registrations.jsonl", "weekly-2026-12-22.md", "weekly-2026-12-29.md"]
       and [json.loads(l)["proposal"]["id"] for l in open(os.path.join(tmp, "registrations.jsonl"), encoding="utf-8")] == [P["id"]], heard.getvalue())
with T.tempfile.TemporaryDirectory() as tmp:
    file_ = os.path.join(tmp, lr.VERDICTS)
    ended = dict(P, registered="2026-12-01", plan={"bets": 1, "days": 1, "by": "2026-12-20"})
    real = lr.datetime.datetime, lr.load_register, lr.decision_log.load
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
        lr.datetime.datetime, lr.load_register, lr.decision_log.load = real
    lines = open(file_, encoding="utf-8").read().splitlines() if os.path.exists(file_) else []
    ok("the job writes a finished test down once, over three runs and two weeks", [json.loads(l)["proposal"] for l in lines] == [P["id"]] and len(glob.glob(tmp + "/weekly-*.md")) == 2, lines)
job = open(os.path.join(REPO, ".github", "workflows", "record-picks.yml"), encoding="utf-8").read()
ok("...and the workflow runs that command, one run at a time", "learning_report.py --forward forward-data --due reports/learning" in job and "group: record-picks" in job and "cancel-in-progress: false" in job)
ok("...and refuses to commit a change to a verdict already written", "-- 'data/decisions/*.jsonl' 'reports/learning/*.jsonl'" in job)

print("\nlearning reports: {} checks pass".format(_passed) if not _failed else "\n{} FAILED: {}".format(len(_failed), "; ".join(_failed)))
sys.exit(1 if _failed else 0)
