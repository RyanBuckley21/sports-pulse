"""Regression tests for the learning reports (learning_report.py).

Run: python3 -m tools.verify.test_learning_report   (from the repo root)

WHY THIS IS PINNED. A report that calls luck a pattern does more harm than none:

  * IT CANNOT CHANGE ANYTHING. Nothing in the pipeline reads it or its register.
  * LUCK IS NOT A PATTERN. Coin flips at fair prices must not come out as worth
    testing, however many ways they are cut. A real, lasting effect must.
  * NO STATE IS CLAIMED WITHOUT ITS EVIDENCE.
  * A BETTING RULE CANNOT CHANGE QUIETLY: a new rule needs a new date.

The patterns are tested on MADE-UP picks with a known answer, because the thing
under test is arithmetic: real picks have no answer key. The records are the
real games of test_decision_log.

SABOTAGE: see tools/verify/README.md, "The learning reports".
"""

import contextlib
import datetime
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
ok("only the two tests and its scheduled job name it",
   set(readers) <= {"learning_report.py", "tools/verify/test_learning_report.py", "tools/verify/test_decision_log.py", ".github/workflows/record-picks.yml"}, sorted(set(readers)))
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
code = "".join(inspect.getsource(f) for f in (pc.bet, pc.consensus, pc._worth)) + repr((pc.ALLOWANCE, pc.CONSENSUS_MAX_AGE, pc.line_shop.EDGE_BAND,
                                                                                      pc.line_shop.QUOTE_TTL))
PINNED = {"2026-12-22": "8de50d0d2565f34e"}
digest = hashlib.sha256(code.encode()).hexdigest()[:16]
ok("the betting rule is the one its date names", PINNED.get(pc.RULE) == digest, "{} {}".format(pc.RULE, digest))

# ---------------------------------------------------------- 2. luck and pattern


def picks(n, edge=0.0, seed=1, days=60, late_only=False, sport="nfl"):
    """MADE UP: n picks at 60%, won at 60% plus `edge`, over `days` days."""
    rng, out = random.Random(seed), []
    for i in range(n):
        day = i * days // n
        real = .6 + (edge if not late_only or day >= days // 2 else -edge / 3)
        out.append({"day": str(datetime.date(2026, 1, 1) + datetime.timedelta(days=day)), "sport": sport, "won": int(rng.random() < real),
                    "fair": .6, "decimal": 1.6, "price": -167, "tags": {"score": rng.choice(("60–69", "70–79")), "side": rng.choice(("home", "away"))}})
    return out


alarms = 0
for seed in range(60):
    got = lr.groups(picks(400, seed=seed))
    alarms += any(lr.judge(items, len(got)) == "Worth testing" for items in got.values())
ok("fair coin flips cut every way: at most a few seasons in sixty raise a flag", alarms <= 5, alarms)
ok("a real, lasting 12-point shortfall is found", lr.judge(picks(600, -.12), 40) == "Worth testing")
ok("...and one that turned round halfway is watched, not acted on", lr.judge(picks(600, .24, late_only=True), 10) == "Continue monitoring"
   and lr.spread(picks(600, .24, late_only=True), lr.gap)[3] * 10 < .05)
ok("under 100 picks nothing is judged, however bad", lr.judge(picks(99, -.5), 1) == "Insufficient evidence")
ok("nor under twenty days", lr.judge(picks(400, -.5, days=19), 1) == "Insufficient evidence")
modest = next(p for p in (picks(400, -.05, seed=s) for s in range(99)) if .01 < lr.spread(p, lr.gap)[3] < .04)
ok("the more ways the picks were cut, the higher the bar", lr.judge(modest, 1) == "Worth testing" and lr.judge(modest, 40) == "Continue monitoring")
together = [dict(p, day=p["day"]) for p in picks(300, seed=3) for _ in range(2)]
ok("a day's games count as one draw: doubling every pick does not narrow the range",
   abs((lr.spread(together, lr.gap)[2] - lr.spread(together, lr.gap)[1]) / (lr.spread(picks(300, seed=3), lr.gap)[2] - lr.spread(picks(300, seed=3), lr.gap)[1]) - 1) < .02)
same = lr.groups([dict(p, tags={"season": "regular"}) for p in picks(200)])
ok("a group that is the whole league is not a second look", list(same) == [("NFL", "all")], list(same))

# ------------------------------------------------------------- 3. what it prints
with contextlib.redirect_stdout(io.StringIO()):
    import tools.verify.test_decision_log as T
with open(os.path.join(HERE, "learning_fixture.json"), encoding="utf-8") as fh:
    FW = json.load(fh)
LEDGER, NOW = FW["ledger"], T.later(days=2)        # Tuesday Dec 22


def text(decisions, monthly=False, now=NOW, folder=None, ledger=LEDGER):
    return lr.build(ledger, decisions, [], [], R, T.CONFIG, now, monthly, folder)


def section(body, title):
    return body.split("## " + title)[1].split("\n## ")[0]


body, name = text([])
ok("before the tab is live it says so, and still reports the graded picks", "the tab is not live" in section(body, "The Picks tab")
   and "| NFL |" in section(body, "The model's published picks"))
ok("the week is the seven days that ended yesterday", name == "weekly-2026-12-22" and body.startswith("# Weekly learning report: 2026-12-15 to 2026-12-21"))
body, name = text([], monthly=True, now=T.dl.instant("2027-01-01T11:00:00Z"))
ok("the month is the one that just ended", name == "monthly-2026-12" and "December 2026" in body.splitlines()[0] and "## Month by month" in body)
only = [i for i in lr.ledger_picks(LEDGER) if "2026-12-15" <= i["day"] <= "2026-12-21"]
week = section(text([])[0], "The model's published picks").split("**All graded")[0]
ok("the week's row counts the week's picks", "| All | {} |".format(len(only)) in week and 0 < len(only) < len(lr.ledger_picks(LEDGER)), len(only))

WITH = T.one + T.dl.settle(T.one, T.answer(), T.day2)
part = section(text(WITH)[0], "The Picks tab")
ok("a recommended bet is counted as one: WAS at -185, lost", "| Recommended bets | 1 | 0.0% |" in part and "−1.0 | −100.0%" in part and "BET 1, NO BET 8, UNAVAILABLE 0" in part, part[:700])
passed = part.split("What we passed on")[1]
ok("what we passed on is apart, by reason, called hypothetical, and not judged on eight games",
   "Hypothetical" in passed and "| The price needs more than the market's chance | " in passed and passed.count("Insufficient evidence") >= 1 and "Prevents losses" not in passed
   and "| bet |" not in passed, passed)
won = {g["key"]: g for g in T.dl.games(T.rows)}
hyp = [g["side"] for g in won.values() if g["status"] == "NO BET" and g["side"]["outcome"]]
rows = {r[0]: r for r in lr.passes(list(won.values()))}
ok("...with the return those prices would have paid", abs(sum(p["profit"] for p in hyp) - sum(
    int(r[1]) * float(r[3].replace("−", "-").rstrip("%")) / 100 for r in rows.values())) < .02, rows)


def many(profit_side, n=150):
    """The same settled pass on many days: MADE UP repeats of one real game."""
    g = next(g for g in won.values() if g["status"] == "NO BET" and g["side"]["outcome"] == profit_side)
    return [dict(g, slate=str(datetime.date(2026, 1, 1) + datetime.timedelta(days=i % 50))) for i in range(n)]


mixed = many("lost", 140) + many("won", 10)
ok("a reason whose passes keep losing is marked as preventing losses", lr.passes(mixed)[0][5] == "Prevents losses", lr.passes(mixed))
close = many("lost", 62) + many("won", 88)
close = [dict(g, slate=str(datetime.date(2026, 1, 1) + datetime.timedelta(days=i * 7 % 50))) for i, g in enumerate(close)]
ok("...one a little behind is no measurable effect", lr.passes(close)[0][3].startswith("−") and lr.passes(close)[0][5] == "No measurable effect yet", lr.passes(close))
ok("...and one whose passes keep winning, as worth a looser test", "looser" in lr.passes(many("won", 140) + many("lost", 10))[0][5])
sunday = [r for r in T.part if r["slate"] == "2026-12-20"]       # Monday's game had no page of its own here
part = section(text(sunday)[0], "Record problems")
ok("a clean record says so", "None found" in part)
part = section(text(T.part, now=T.later(days=4))[0], "Record problems")
ok("a game with no result is in the report until it has one", "has had no result for 4 days" in part and T.WAS in part, part)

with T.tempfile.TemporaryDirectory() as tmp:
    ok("no forward record: said, not counted as zero", "not read in this run" in section(text([], folder=tmp)[0], "Forward test"))
    os.makedirs(os.path.join(tmp, "live"))

    def put(pilot, slot=None):
        for name in ("predictions", "results", "reviews"):
            with open(os.path.join(tmp, "live", name + ".jsonl"), "w") as fh:
                for r in FW[name]:
                    fh.write(json.dumps(dict(r, **{k: v for k, v in {"pilot": pilot, "slot": slot or r.get("slot")}.items() if k in r})) + "\n")
    put(True)
    ok("trial rows are never counted", "| NBA | 0 | 0 | 1,535 |" in text([], folder=tmp)[0])
    put(False)
    ok("the late look at a game is not the counted one", "| NBA | 3 | 0 | 1,535 |" in text([], folder=tmp)[0])
    put(False, "morning")
    got = section(text([], folder=tmp)[0], "Forward test")
    nba = [p for p in FW["predictions"] if p["sport"] == "nba"]
    ok("counted ones are, against the number the plan needs", "| NBA | {} | 2 | 1,535 |".format(len(nba)) in got and "| NFL | 0 | 0 | 1,070 |" in got, got)

print("\nlearning reports: {} checks pass".format(_passed) if not _failed else "\n{} FAILED: {}".format(len(_failed), "; ".join(_failed)))
sys.exit(1 if _failed else 0)
