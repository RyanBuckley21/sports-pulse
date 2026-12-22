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
code = "".join(inspect.getsource(f) for f in (pc.bet, pc.consensus, pc._worth)) + repr((sorted(pc.PRODUCTION.items()), pc.ALLOWANCE, pc.CONSENSUS_MAX_AGE, pc.line_shop.EDGE_BAND,
                                                                                      pc.line_shop.QUOTE_TTL))
# Re-pinned once under the same date: the grading review of 2026-12-22 let the
# report hand a rule in. Old and new code gave the same answer to 45,000 made-up
# prices on the fixture's cards, so it is the same rule.
PINNED = {"2026-12-22": "9b42cce580f56a44"}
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


def text(decisions, monthly=False, now=NOW, folder=None, ledger=LEDGER, register=R):
    return lr.build(ledger, decisions, [], [], register, T.CONFIG, now, monthly, folder)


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
   and "BET 1, NO BET 8, UNAVAILABLE 0" in part and row(part, "Recommended bets", "All time")[8] == "Too few to judge", part[:900])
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
ok("“Winner unclear” is counted as naming no winner, and in no percentage", row(got, "Picks tab: our model", "All time")[2:5] == ["2", "1", "0"]
   and row(got, "Picks tab: likely winners", "All time")[3:5] == ["0", "1"], row(got, "Picks tab: our model", "All time"))
ok("...nor is a chance printed as a range judged as one", lr.stated(T.dl.games(late)) == [] and len(lr.stated(TAB)) == 6, len(lr.stated(TAB)))
got = row(section(body, "Were the chances right?"), "Our model")
ours = lr.stated(TAB)
ok("our chance is scored against the market's on the same games", got[1] == "6" and abs(float(got[3]) - sum(-lr.math.log(i["ours"] if i["home"] else 1 - i["ours"]) for i in ours) / 6) < 1e-4, got)


def unsure(data):
    for g in data["insights"]["games"]:
        if g["home"]["abbr"] == "WAS":
            g["reliability"] = {"level": "reduced", "reason": "unverified_starter", "why": ["x"]}


away, _ = T.dl.capture(T.page(was=-185, change=unsure), [], T.NOW, T.BUILT)
away += T.dl.settle(away, T.answer(), T.day2)
got = text(away)[0]
ok("UNAVAILABLE is in no betting table, and is listed with why", row(got, "Recommended bets", "All time")[2] == "0" and sum(int(r[2]) for r in lr.passes(lr.sides(T.dl.games(away), "NO BET", {}))) == 8
   and "starting quarterback unverified 1 (1 this week)" in section(got, "Data and grading problems"), section(got, "Data and grading problems"))
tie = T.one + T.dl.settle(T.one, T.answer({T.WAS: T.score(20, 20)}), T.day2)
got = row(section(text(tie)[0], "Recommended bets"), "Recommended bets", "All time")
ok("a push is a stake that came back: counted, no units, and the same in the log's own summary", got[2:7] == ["1", "0–0–1", "0 / 0", "+0.0", "+0.0%"]
   and "Recommended bets 1: 0 won, 0 lost, 1 pushed" in T.dl.report(tie), got)
gone = T.one + T.off
ok("a bet given back is counted, and in no return", row(section(text(gone)[0], "Recommended bets"), "Recommended bets", "All time")[2:7] == ["1", "0–0–0", "1 / 0", "—", "—"])

# ------------------------------------------------------- 5. what we passed on
part = section(body, "What we passed on")
ok("what we passed on is apart, by reason, called hypothetical, and not judged on eight games",
   "Hypothetical" in part and "| The price needs more than the market's chance | " in part and part.count("Insufficient evidence") >= 1 and "Prevents losses" not in part and "| bet |" not in part, part)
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

# ------------------------------------- 8. what we learned and what should change
TITLE = "What we learned and what should change"
sun = lambda rows_: [r for r in rows_ if r["slate"] == "2026-12-20"]     # noqa: E731    Monday's game had no page of its own here
first = section(text(sun(WITH))[0], TITLE)
ok("it is the first section, and one lost bet changes nothing", body.index(TITLE) < body.index("## Did we name") and "**No change justified.**" in first
   and "1 finished. Too few to judge the rule" in first, first)
base = dict(offered=[], bets=[], passed=[], ours=[], found=[], reasons=[], trials=[], problems=[], tests=None)
said = lambda **kw: "\n".join(lr.lessons(**dict(base, **kw))[1])     # noqa: E731
strong = picks(600, -.12)
ok("a pattern past its bar is worth a written proposal, never a change", "Worth a written proposal" in said(found=[("x", ("NFL", "all"), strong, lr.judge(strong, 40), lr.spread(strong, lr.gap))])
   and said(found=[("x", ("NFL", "all"), strong, "Continue monitoring", lr.spread(strong, lr.gap))]) == "")
ok("a finished test is put to the owner", "Needs your decision" in said(trials=[(P, "Your decision", "Met.", [])]) and said(trials=[(P, "Under test", "", [])]) == "")
ok("holes in the record come before any rule; a corrected score is not a hole", "Fix the record first" in said(problems=[("no_result", "x")]) and said(problems=[("corrected", "x")]) == "")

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
    ends = {r["key"] for r in FW["results"] if r["winner"]}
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
    ok("...and the report says how many it found", "**Closing price on file:** 1 of 9" in got, section(got, "Data and grading problems"))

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
       and sorted(os.listdir(tmp)) == ["monthly-2026-12.md", "weekly-2026-12-22.md", "weekly-2026-12-29.md"], heard.getvalue())
job = open(os.path.join(REPO, ".github", "workflows", "record-picks.yml"), encoding="utf-8").read()
ok("...and the workflow runs that command, one run at a time", "learning_report.py --forward forward-data --due reports/learning" in job and "group: record-picks" in job and "cancel-in-progress: false" in job)

print("\nlearning reports: {} checks pass".format(_passed) if not _failed else "\n{} FAILED: {}".format(len(_failed), "; ".join(_failed)))
sys.exit(1 if _failed else 0)
