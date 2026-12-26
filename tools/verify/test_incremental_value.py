"""Offline checks for tools/incremental_value.py, the arithmetic of
docs/incremental-value-plan.md.

    python3 -m tools.verify.test_incremental_value     # from the repo root

EVERY ROW HERE IS MADE UP, on purpose and at the owner's request (2026-12-26). The
house rule is real captured data. This is the exception, because the real rows are the
experiment: a fixture cut from them would show their weight to whoever runs the suite,
years before it may be read. The rows have the forward test's own shape, and the wins
are drawn from a weight this file chose, so there is a right answer to find.

What it holds: the fit finds a weight that was put there; both ranges are what their
definitions say, checked the slow way; which games count, in what order, and what a late
or corrected result does; coverage counts a day that never ran; nothing before START; no
forecast sees its own week or a correction past its game's ten days; a plan that has closed
is never completed later; nobody newly out is zero and not knowing is not; the NFL match;
every finding at its edge; and that it will not answer early.

Sabotage: see tools/verify/README.md.
"""

import contextlib
import copy
import datetime
import io
import json
import math
import os
import random
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _ROOT)

from tools import incremental_value as iv  # noqa: E402

checks = {"pass": 0, "fail": 0}
failures = []


def ok(what, cond, detail=""):
    checks["pass" if cond else "fail"] += 1
    if not cond:
        failures.append("{}  {}".format(what, detail).strip())


def raises(kind, fn, *a, **k):
    try:
        fn(*a, **k)
    except kind as exc:
        return str(exc) or kind.__name__
    return None


def tried(fn, *a, **k):
    """What it gives, or the error itself: a check must fail, not end the run."""
    try:
        return fn(*a, **k)
    except Exception as exc:  # noqa: BLE001
        return "{}: {}".format(type(exc).__name__, exc), [], {}


START = "2027-01-01"
CLUBS = ["ATL", "BKN", "BOS", "CHA", "CHI", "CLE", "DAL", "DEN", "DET", "GS"]
VERSION = {"config": "c1", "frozen": "f1", "method": "m1", "code": "abc", "id": "nba-v1", "season": 2027}
REG = {"versions": [{"id": "nba-v1", "sport": "nba", "season": 2027, "from": "2026-12-22", "config": "c1", "files": {"frozen": {"fingerprint": "f1"}}},
                    {"id": "nba-v2", "sport": "nba", "season": 2028, "from": "2027-10-01", "config": "c2", "files": {"frozen": {"fingerprint": "f2"}}}],
       "approved": {"method": [{"fingerprint": "m1"}]}, "code_before_method": {"old1": "the first release"}, "set_aside": []}
OUT = "tonight's list"


def add(day, n):
    return (datetime.date.fromisoformat(day) + datetime.timedelta(days=n)).isoformat()


def next_day(day):
    return add(day, 1)


def row(gid, day="2027-01-05", slot="morning", q=.6, p=.55, hour=0, **over):
    """One forward-test row. Tip-off is 00:00Z the next day, 7 PM Eastern."""
    season = 2027 if day < "2027-08-01" else 2028
    r = {"type": "prediction", "experiment": "2026-12", "schema": 3, "pilot": False, "sport": "nba", "slot": slot, "id": str(gid),
         "key": "nba|{}|{}".format(gid, slot), "phase": "REG", "slate_date": day, "home": "BOS", "away": "ATL",
         "predicted_at": day + ("T15:00:00Z" if slot == "morning" else "T22:30:00Z"), "start": "{}T{:02d}:00:00Z".format(next_day(day), hour),
         "eligible": True, "why_not": [], "version": dict(VERSION) if season == 2027 else dict(VERSION, config="c2", frozen="f2", id="nba-v2", season=2028),
         "market": {"decision": {"provider": "Draft Kings", "home": -150, "away": 130, "fair_home": q}, "consensus": {"fair_home": q, "books": 9}},
         "models": {"nba_ensemble": {"prob": p}}, "rules": {"combined": {"side": "home", "strength": .5}},
         "availability": {"home": [], "away": []},
         "what_if": {"home": [{"id": "1", "last": True, "worth": 3}], "away": [{"id": "2", "last": True, "worth": 3}]}}
    r.update(over)
    return r


def result(gid, winner="home", at="2027-01-07T12:00:00Z", status="final", kind="result"):
    return {"type": kind, "key": "nba|{}".format(gid), "status": status, "winner": winner, "settled_at": at}


def closing(gid, home=-150, away=130, at="2027-01-07T12:00:00Z", start="2027-01-06T00:00:00Z", sport="nba", clubs=("ATL", "BOS"), basis="close"):
    return {"event": "new", "key": "{}|{}".format(sport, gid), "seen_at": at,
            "fact": {"sport": sport, "id": str(gid), "away": clubs[0], "home": clubs[1], "start": start,
                     "books": [{"provider": "DraftKings", "home_close": home, "away_close": away, "basis": basis}]}}


def files(**k):
    return dict({"predictions": [], "results": [], "reviews": [], "closing": [], "lines": [], "versions": REG}, **k)


def american(p):
    """A price whose no-vig pair gives p back, near enough."""
    return -100 * p / (1 - p) if p >= .5 else 100 * (1 - p) / p


# ------------------------------------------------------------------- START
ok("merged at 7 PM Eastern on the 26th: START is the 27th", iv.first_full_day("2026-12-27T00:00:00Z") == "2026-12-27")
ok("merged at 12:30 AM Eastern on the 27th: START is the 28th, never the day already begun",
   iv.first_full_day("2026-12-27T05:30:00Z") == "2026-12-28")
ok("midnight Eastern is 05:00Z in winter and 04:00Z in summer",
   iv.midnight("2027-01-01").hour == 5 and iv.midnight("2027-07-01").hour == 4)
ok("a week begins on Monday", iv.monday("2027-01-03") == "2026-12-28" and iv.monday("2027-01-04") == "2027-01-04")
ok("PR #101 was merged at 1:16 PM Eastern on December 26, so START is December 27", (iv.MERGED_AT, iv.first_full_day(iv.MERGED_AT)) == ("2026-12-26T18:16:05Z", "2026-12-27"))
ok("the plan's numbers are the plan's", (iv.PLANNED["nba"], iv.SETTLE_DAYS, iv.MIN_COVERAGE, iv.PLANNING_SIZE, iv.SEED, iv.RESAMPLES)
   == (1535, 10, .9, .4, 17, 2000))

# --------------------------------------------------------------- arithmetic
rng = random.Random(5)
xs, ys, days, clubs = [], [], [], []
for i in range(6000):
    m = rng.gauss(0, 1)
    e = .7 * m + rng.gauss(0, .6)
    xs.append([1.0, m, e])
    ys.append(1 if rng.random() < iv.sigmoid(.1 + .9 * m + .5 * e) else 0)
    days.append(add(START, i // 60))
    clubs.append(tuple(rng.sample(CLUBS, 2)))
b = iv.logistic(xs, ys)
ok("a weight of 0.50 put into the wins is found again (within three standard errors, 0.15)", abs(b[2] - .5) < .15, b)
score = [sum(x[j] * (y - iv.sigmoid(sum(c * v for c, v in zip(b, x)))) for x, y in zip(xs, ys)) for j in range(3)]
ok("and it is the maximum: every slope of the likelihood is zero there", max(map(abs, score)) < 1e-5, score)
ok("two predictors that are the same one: no answer, not a number", iv.logistic([[1.0, x[1], x[1]] for x in xs[:200]], ys[:200]) is None)
ok("wins a predictor separates perfectly: no answer", iv.logistic([[1.0, float(i - 10)] for i in range(21)], [int(i > 10) for i in range(21)]) is None)
line = iv.least_squares([[1.0, float(i), float(i * i % 7)] for i in range(30)], [2 + 3 * i - .5 * (i * i % 7) for i in range(30)])
ok("least squares finds an exact line", max(abs(a - c) for a, c in zip(line, (2, 3, -.5))) < 1e-8, line)

keep = iv.RESAMPLES
iv.RESAMPLES = 40
sx, sy, sd = xs[:400], ys[:400], [add(START, i // 40) for i in range(400)]
got = iv.day_range(iv.logistic, sx, sy, sd, 2)
r2, slow, keys = random.Random(17), [], sorted(set(sd))
for _ in range(40):
    idx = [i for _ in keys for d in [keys[r2.randrange(len(keys))]] for i in range(400) if sd[i] == d]
    slow.append(iv.logistic([sx[i] for i in idx], [sy[i] for i in idx])[2])
slow.sort()
ok("the range is whole days drawn with replacement, seed 17, and a fresh fit each time (checked by copying the rows out)",
   max(abs(a - c) for a, c in zip(got, (slow[1], slow[38]))) < 1e-6, (got, slow[1], slow[38]))
ok("four days are too few for a range", iv.day_range(iv.logistic, sx[:160], sy[:160], sd[:160], 2) is None)
vals = [rng.gauss(0, 1) for _ in range(400)]
r2 = random.Random(17)
slow = sorted(sum(vals[i] for i in idx) / len(idx) for idx in
              ([i for _ in keys for d in [keys[r2.randrange(len(keys))]] for i in range(400) if sd[i] == d] for _ in range(40)))
ok("a mean's range is drawn the same way", max(abs(a - c) for a, c in zip(iv.mean_range(vals, sd), (slow[1], slow[38]))) < 1e-9)
iv.RESAMPLES = keep

n = 150
bb = iv.logistic(xs[:n], ys[:n])
ps = [iv.sigmoid(sum(c * v for c, v in zip(bb, x))) for x in xs[:n]]
s = [[x[j] * (y - p) for j in range(3)] for x, y, p in zip(xs[:n], ys[:n], ps)]
meat = [[sum(s[i][a] * s[j][c] for i in range(n) for j in range(n) if set(clubs[i]) & set(clubs[j])) for c in range(3)] for a in range(3)]
bread = [[sum(p * (1 - p) * x[a] * x[c] for x, p in zip(xs[:n], ps)) for c in range(3)] for a in range(3)]
inv = [iv.solve(bread, [float(i == j) for i in range(3)]) for j in range(3)]
var = sum(inv[2][a] * meat[a][c] * inv[2][c] for a in range(3) for c in range(3))
low, high = iv.club_range(xs[:n], ys[:n], clubs[:n], bb, 2)
ok("the club range allows for every two games that share a club, rematches once (checked over all 22,500 pairs)",
   abs((high - low) / 2 - 2.262157 * math.sqrt(var)) < 2e-3, (high - low, var))
ok("Student's t at 29 is 2.045 and at 9 is 2.262", abs(iv.t_critical(29) - 2.04523) < 1e-3 and abs(iv.t_critical(9) - 2.26216) < 1e-3)

# --------------------------------------------------------- the five findings
for rngs, share, want in (((.01, .8), .95, "Positive association"), ((.01, .8), .8999, "Record incomplete"), ((.01, .8), .90, "Positive association"),
                          ((-.8, -.01), .95, "Negative association"), ((-.2, .3999), .95, "Not established; +0.40 or more excluded"),
                          ((-.2, .40), .95, "Not settled"), ((0, .39), .95, "Not established; +0.40 or more excluded"), ((-.3, 0), .95, "Not established; +0.40 or more excluded")):
    ok("range {} at {:.2%} covered reads: {}".format(rngs, share, want), iv.finding(rngs, share) == want, iv.finding(rngs, share))
ok("a range with zero in it is never said to show the model adds nothing",
   "does not show the model adds nothing" in iv.MEANS["Not established; +0.40 or more excluded"])
ok("no finding calls itself a bet, for or against", all(w in iv.MEANS[k] for k, w in (("Positive association", "not a bet"), ("Negative association", "not a reason to bet against it"))))

# ------------------------------------------------------- which games count
good, why, again = iv.qualifying(files(predictions=[row(1)], results=[result(1)]), "nba", START)
ok("a plain game counts", [g["id"] for g in good] == ["1"] and good[0]["won"] == 1)
ok("both predictors are the home team's log odds",
   abs(iv.market(row(1, q=.6)) - math.log(1.5)) < 1e-12 and abs(iv.ensemble(row(1, p=.25)) - math.log(1 / 3)) < 1e-12)


def left(why_word, **over):
    """The made-up row fails for this reason and no other."""
    g, w, _ = iv.qualifying(files(predictions=[row(1, **over)], results=[result(1)]), "nba", START)
    ok("left out: " + why_word, not g and list(w) == [why_word], dict(w))


price = row(1)["market"]["decision"]
left("not this experiment", pilot=True)
left("not this experiment", experiment="2027-10")
left("not the regular season", phase="POST")
left("before START", slate_date="2026-12-31")
left("before START", predicted_at="2027-01-01T04:59:59Z")
left("written after the start", predicted_at="2027-01-06T00:00:00Z")
left("not eligible: no two-sided moneyline", eligible=False, why_not=["no two-sided moneyline"])
left("not DraftKings' price", market={"decision": dict(price, provider="ESPN BET")})
left("not DraftKings' price", market={"decision": dict(price, provider="Draft Day Sports")})
ok("DraftKings is known by its whole name, however it is spaced or capitalised",
   all(map(iv.draftkings, ("DraftKings", "Draft Kings", "draftkings", " Draft  Kings "))))
ok("and nothing that only looks like it is",
   not any(map(iv.draftkings, ("Draft Day Sports", "Overdraft", "DraftKings - Live Odds", "DraftKings Pick6", "Kings", "", None))))
left("no usable chance", market={"decision": dict(price, fair_home=1.0)})
left("no usable chance", models={"nba_ensemble": {"prob": None}})
left("numbers not approved", version=dict(VERSION, frozen="f9"))
left("settings not approved", version=dict(VERSION, config="c9"))
left("code not approved", version=dict(VERSION, method="m9"))
left("code not approved", version={"config": "c1", "frozen": "f1", "code": "unknown"})
g, _, _ = iv.qualifying(files(predictions=[row(1, version={"config": "c1", "frozen": "f1", "code": "old1"})], results=[result(1)]), "nba", START)
ok("a row from before rows named their method counts when its commit is on the list", len(g) == 1)
aside = dict(REG, set_aside=[{"fingerprint": "m1"}])
ok("left out: set aside by the owner", list(iv.qualifying(files(predictions=[row(1)], results=[result(1)], versions=aside), "nba", START)[1]) == ["set aside by the owner"])
gap = copy.deepcopy(row(1, day="2027-10-20"))
ok("a new season needs its own approved numbers", iv.unapproved(gap, REG) is None and iv.unapproved(dict(gap, version=VERSION), REG) == "numbers not approved"
   and iv.unapproved(dict(gap, slate_date="2027-09-30"), REG) == "season not approved")
ok("college in January belongs to the season before", iv.unapproved(dict(row(1), sport="cfb"), {"versions": [
    {"id": "nba-v1", "sport": "cfb", "season": 2026, "from": "2026-12-22", "config": "c1", "files": {}}], "approved": REG["approved"], "code_before_method": {}, "set_aside": []}) == "code not approved")

g, w, again = iv.qualifying(files(predictions=[row(1, p=.55), row(1, p=.9), row(1, slot="late", p=.8)], results=[result(1)]), "nba", START)
ok("a game written twice counts once, as first written, and is named; its late row is not a second look",
   [x["models"]["nba_ensemble"]["prob"] for x in g] == [.55] and again == ["nba|1|morning"])
g, w, _ = iv.qualifying(files(predictions=[row(1, eligible=False, why_not=["x"]), row(1)], results=[result(1)]), "nba", START)
ok("a second row does not rescue a first that failed", not g and dict(w) == {"not eligible: x": 1})
for name, rs, want in (("a tie, or a final with no winner named", [result(1, "tie")], "no final result on file"), ("postponed", [result(1, None, status="void")], "called off or moved"), ("never settled", [], "no final result on file"),
                       ("settled ten days later or more", [result(1, at="2027-01-16T00:00:00Z")], "no final result on file"),
                       ("final, then called off", [result(1), result(1, None, "2027-01-08T00:00:00Z", "void", "correction")], "called off or moved")):
    g, w, _ = iv.qualifying(files(predictions=[row(1)], results=rs), "nba", START)
    ok("no result, no game: " + name, not g and dict(w) == {want: 1}, dict(w))
g, _, _ = iv.qualifying(files(predictions=[row(1)], results=[result(1), result(1, "away", "2027-01-15T23:59:59Z", kind="correction")]), "nba", START)
ok("a correction inside ten days is the result", g[0]["won"] == 0 and g[0]["late_words"] == 0)
g, _, _ = iv.qualifying(files(predictions=[row(1)], results=[result(1), result(1, "away", "2027-01-16T00:00:00Z", kind="correction")]), "nba", START)
ok("one after that changes nothing and is counted", g[0]["won"] == 1 and g[0]["late_words"] == 1)
mixed = [row(10, hour=2), row(9, hour=2), row(30, hour=0), row(5, day="2027-01-06")]
g, _, _ = iv.qualifying(files(predictions=mixed, results=[result(i, at="2027-01-08T00:00:00Z") for i in (5, 9, 10, 30)]), "nba", START)
ok("the order is tip-off, then the game's number (9 before 10), whatever order the file has", [x["id"] for x in g] == ["30", "9", "10", "5"])

# ---------------------------------------------------------------- coverage
sched = [{"id": str(i), "slate_date": d, "completed": c} for i, d, c in
         ((1, "2026-12-31", True), (2, "2027-01-01", True), (3, "2027-01-01", True), (4, "2027-01-02", True), (5, "2027-01-03", False), (6, "2027-01-03", True), (7, "2027-01-04", True))]
got = iv.coverage([{"id": "2", "slate_date": "2027-01-01"}, {"id": "6", "slate_date": "2027-01-03"}], "2027-01-03", sched, START)
ok("coverage is counted games over games played, START to the last date: a whole day never run counts, a game not played does not",
   (got["counted"], got["played"], got["blank_days"]) == (2, 4, ["2027-01-02"]), got)
ok("a schedule missing one of our own games is refused, not divided by",
   raises(ValueError, iv.coverage, [{"id": "99", "slate_date": "2027-01-01"}], "2027-01-03", sched, START))
ok("and so is one with no games", raises(ValueError, iv.coverage, [], "2027-01-03", [], START))

# --------------------------------------------------------- when it may be read
iv.PLANNED["nba"] = 3
three = [dict(row(i), won=1, history=[]) for i in range(3)]
ok("the tenth day after the last game is too early", raises(iv.NotYet, iv.reading_day, three, "nba", "2027-01-15"))
ok("the eleventh is not", iv.reading_day(three, "nba", "2027-01-16") == (three, "2027-01-05", True))
ok("a fourth game changes nothing: the first three are the sample",
   tried(iv.reading_day, three + [dict(row(9, day="2027-02-01"), won=0)], "nba", "2027-01-16")[0] == three)
ok("one game short is too early however late it is", raises(iv.NotYet, iv.reading_day, three[:2], "nba", "2028-05-10"))
ok("until the plan closes, incomplete", iv.reading_day(three[:2], "nba", "2028-05-11")[2] is False)
short = files(predictions=[row(1)], results=[result(1)])
text = "\n".join(iv.read_main(short, START, "2028-05-11", schedule=[]))
ok("a closed plan says so and prints no weight", "Record incomplete" in text and "Weight" not in text)

# The deadline comes before the count (the owner's reviewer, 2026-12-26). At a3f6e15 a game
# played in October 2028 completed a sample that had closed one short in April.
def ends(*days):
    """Two games in 2027 and one on each of these days, all with results."""
    return three[:2] + [dict(row(100 + i, day=d), won=1, history=[]) for i, d in enumerate(days)]


ok("a last game played on April 30, 2028 is in time, and is read once its ten days are up",
   tried(iv.reading_day, ends("2028-04-30"), "nba", "2028-05-11")[1:] == ("2028-04-30", True)
   and raises(iv.NotYet, iv.reading_day, ends("2028-04-30"), "nba", "2028-05-10"))
ok("one played on May 1 is not, on the first day it could be asked or years later",
   all(tried(iv.reading_day, ends("2028-05-01"), "nba", d) == (three[:2], "2028-04-30", False) for d in ("2028-05-11", "2028-05-12", "2030-01-01")))
ok("nor does a whole later season complete it", all(
   tried(iv.reading_day, ends("2028-10-24", "2028-10-25", "2028-10-26"), "nba", d) == (three[:2], "2028-04-30", False) for d in ("2028-11-20", "2029-06-01")))
ok("before the ten days are up it is still too early, not closed", raises(iv.NotYet, iv.reading_day, ends("2028-05-01"), "nba", "2028-05-10"))
iv.PLANNED["nba"] = 1535
many = [dict(row(i), won=1, history=[]) for i in range(1534)] + [dict(row(1534, day="2028-10-24"), won=1, history=[])]
got = tried(iv.reading_day, many, "nba", "2028-11-20")
ok("at the real size: 1,534 by the deadline and one in October 2028 is incomplete", (len(got[0]), got[1], got[2]) == (1534, "2028-04-30", False), got[1:])
iv.PLANNED["nba"] = 3
V3 = dict(VERSION, config="c2", frozen="f2", id="nba-v3", season=2029)
later = files(predictions=[row(1), row(2), row(3, day="2028-10-24", version=V3)],
              results=[result(1), result(2), result(3, at="2028-10-26T12:00:00Z")],
              versions=dict(REG, versions=REG["versions"] + [dict(REG["versions"][1], id="nba-v3", season=2029, **{"from": "2028-10-01"})]))
text = "\n".join(iv.status(later, START, "2028-11-20"))
ok("--status counts as the reading does: 2 of 3, closed, and the late game under its own reason",
   "NBA: 2 of 3 games. Closed: record incomplete" in text and "after the plan closed: 1" in text, text)
ok("and does not call it closed while a result may still come", "Closed" not in "\n".join(iv.status(later, START, "2028-05-10")))
text = str(tried(iv.read_main, later, START, "2028-11-20", schedule=[]))
ok("the reading itself: incomplete, 2 of 3, and no weight", "**Record incomplete.** 2 of 3 games" in text and "Weight" not in text, text[:200])
iv.PLANNED["nba"] = 1535
ok("neither the hint nor the late news before May 2027", raises(iv.NotYet, iv.read_hint, files(), START, "2027-04-30")
   and raises(iv.NotYet, iv.read_late, files(), START, "2027-04-30") and raises(iv.NotYet, iv.read_early, files(), START, "2028-03-10"))

# --------------------------------------------- forecasts in strict time order
rng = random.Random(8)
P, R, SCHED, gid = [], [], [], 1000
for first, count in (("2027-01-04", 50), ("2027-10-25", 40)):
    for d in range(count):
        day = add(first, d)
        for g in range(8):
            gid += 1
            m = rng.gauss(0, .9)
            e = .8 * m + rng.gauss(0, .5)
            home, away = rng.sample(CLUBS, 2)
            P.append(row(gid, day=day, q=iv.sigmoid(m), p=iv.sigmoid(e), hour=g % 3, home=home, away=away,
                         rules={"combined": {"side": "home" if m > 0 else "away", "strength": abs(m)}}))
            R.append(result(gid, "home" if rng.random() < iv.sigmoid(m + .3 * e) else "away", add(day, 1) + "T12:00:00Z"))
            SCHED.append({"id": str(gid), "slate_date": day, "completed": True})
world = files(predictions=P, results=R)
sample, _, _ = iv.qualifying(world, "nba", START)
table = iv.in_time_order(sample)
ok("only the second season is scored, every forecast on the same games", len(table) == 320 and all(r["slate_date"] > "2027-10-01" and len(c) == 5 for r, c in table))
ok("DraftKings as it stands, the frozen mix and the ensemble are the row's own numbers",
   all(abs(c[0] - r["market"]["decision"]["fair_home"]) < 1e-9 and abs(c[4] - r["models"]["nba_ensemble"]["prob"]) < 1e-9
       and abs(iv.logit(c[3]) - iv.market(r)) < 1e-9 for r, c in table))
week = "2027-11-15"
flipped = copy.deepcopy(world)
for r in flipped["results"]:
    if iv.instant(r["settled_at"]) >= iv.midnight(week):
        r["winner"] = "away" if r["winner"] == "home" else "home"
other = iv.in_time_order(iv.qualifying(flipped, "nba", START)[0])
upto = [i for i, (r, _) in enumerate(table) if r["slate_date"] < iv.plus(week, 7)]
after = [i for i, (r, _) in enumerate(table) if r["slate_date"] >= iv.plus(week, 7)]
ok("turning over every result from a Monday on moves no forecast through that whole week", all(table[i][1] == other[i][1] for i in upto) and len(upto) > 100)
ok("and does move the weeks after it", any(table[i][1] != other[i][1] for i in after))
fixed = copy.deepcopy(world)
fixed["results"].append(dict(R[0], winner="away" if R[0]["winner"] == "home" else "home", type="correction", settled_at="2027-01-12T12:00:00Z"))
ok("a correction already on file is learned from", iv.in_time_order(iv.qualifying(fixed, "nba", START)[0])[0][1] != table[0][1])
i = next(i for i, (r, _) in enumerate(table) if r["slate_date"] == "2027-11-07")
sunday = copy.deepcopy(world)
target = next(r for r in sunday["results"] if r["key"] == "nba|" + table[i][0]["id"])
sunday["results"].append(dict(target, winner="away" if target["winner"] == "home" else "home", type="correction", settled_at="2027-11-10T12:00:00Z"))
other = iv.in_time_order(iv.qualifying(sunday, "nba", START)[0])
ok("a correction filed on Wednesday is not known on the Monday before it, and is on the next",
   next((r["slate_date"] for (r, c), (_, d) in zip(table, other) if c != d), None) == "2027-11-15")

# Training keeps each game's own ten days too (the same reviewer). At a3f6e15 a correction on
# day 11 left the finding alone and moved every forecast from the next Monday on.
def corrected(late, **word):
    """The forecasts, and the results graded, when one November game is changed this long after its start."""
    w = copy.deepcopy(world)
    when = (iv.instant(table[i][0]["start"]) + late).isoformat()
    w["results"].append(dict(target_was, **dict({"winner": flip, "type": "correction", "settled_at": when}, **word)))
    g = iv.qualifying(w, "nba", START)[0]
    return [c for _, c in iv.in_time_order(g)], [r["won"] for r in g], sum(r["late_words"] for r in g)


target_was = next(r for r in world["results"] if r["key"] == "nba|" + table[i][0]["id"])
flip = "away" if target_was["winner"] == "home" else "home"
plain, graded = [c for _, c in table], [r["won"] for r in sample]
ten = datetime.timedelta(days=10)
for name, late, word in (("on day 11", datetime.timedelta(days=11), {}), ("at ten days to the second", ten, {}),
                         ("on day 11, called off", datetime.timedelta(days=11), {"status": "void", "winner": None})):
    ok("a correction {} changes no grade and no later week's training, and is counted".format(name), corrected(late, **word) == (plain, graded, 1))
got = corrected(ten - datetime.timedelta(seconds=1))
moved = [r["slate_date"] for (r, c), d in zip(table, got[0]) if c != d]
ok("one second earlier it is the result: graded, and learned from on the next Monday and not before",
   got[1] != graded and got[2] == 0 and moved[:1] == ["2027-11-22"], moved[:1])

iv.RESAMPLES = 40
iv.PLANNED["nba"] = len(sample)
fit, X, Y = iv.association(sample), [[iv.market(r), iv.ensemble(r)] for r in sample], [r["won"] for r in sample]
ok("the check with no home term is its own fit, and the all-books one has as many games as had an average",
   abs(fit["no_home"][0] - iv.logistic(X, Y)[1]) < 1e-9 and fit["no_home"][0] != fit["b"][2] and fit["all_books"][2] == 720
   and iv.association([dict(r, market=dict(r["market"], consensus=None)) if i < 20 else r for i, r in enumerate(sample)])["all_books"][2] == 700)
text = "\n".join(iv.read_main(world, START, "2028-03-01", schedule=SCHED))
ok("the whole reading: one finding, the weight and its range, coverage, both ranges, five forecasts",
   text.count("**Finding: ") == 1 and "Coverage: 720 of 720 games played, 100.0%" in text and "Repeated clubs" in text
   and all("| " + n + " |" in text for n in iv.NAMES) and "320 games of 2027-28" in text, text[:300])
ok("read twice, the same words", text == "\n".join(iv.read_main(world, START, "2028-03-01", schedule=SCHED)))
missed = SCHED + [{"id": str(9000 + i), "slate_date": "2027-02-20", "completed": True} for i in range(90)]
text = "\n".join(iv.read_main(world, START, "2028-03-01", schedule=missed))
ok("90 games on days we never ran: incomplete, whatever the range", "**Finding: Record incomplete.**" in text and "88.9%" in text, text[:200])
ok("no schedule, no reading", raises(ValueError, iv.read_main, world, START, "2028-03-01"))

# ------------------------------------------------- the main checks' own guard
real_club = iv.club_range
iv.club_range = lambda *a: (-5.0, 5.0)
said = "\n".join(iv.read_main(world, START, "2028-03-01", schedule=SCHED))
iv.club_range = lambda *a: (.1, .2)
other_said = "\n".join(iv.read_main(world, START, "2028-03-01", schedule=SCHED))
iv.club_range = real_club
heads = [t.splitlines()[2] for t in (said, other_said)]
ok("the club range is reported beside the finding and never becomes it", heads[0] == heads[1] and ("Sensitive to repeated clubs" in said or "Sensitive to repeated clubs" in other_said), heads)
iv.RESAMPLES, iv.PLANNED["nba"] = keep, 1535

# ------------------------------------------------------------ late injury news
def review(gid, slot, side="home", chance=.55, tonight=None):
    return {"forecaster": "nba_ensemble", "prediction": "nba|{}|{}".format(gid, slot), "key": "x", "side": side, "chance": chance,
            "sensitivity": {} if tonight is None else {OUT: tonight}}


up = iv.logit(.5) - iv.logit(.55)
ok("the pick is the home team and drops to 50%: the home team's log odds fall", abs(iv.adjustment(row(1), review(1, "morning", tonight=.5))[0] - up) < 1e-12)
ok("the same drop for a road pick lifts the home team", abs(iv.adjustment(row(1), review(1, "morning", "away", tonight=.5))[0] + up) < 1e-12)
ok("the list answered and nobody newly out: zero", iv.adjustment(row(1), review(1, "morning")) == (0.0, None))
for name, r, v in (("the list had not answered", row(1, availability=None), review(1, "morning")), ("no review", row(1), None),
                   ("no regulars for one club", row(1, what_if={"home": [{"id": "1", "last": True}], "away": []}), review(1, "morning")),
                   ("no regulars at all", row(1, what_if=None), review(1, "morning"))):
    ok("missing, never zero: " + name, iv.adjustment(r, v)[0] is None and iv.adjustment(r, v)[1])

SIT = {"home": [["A", "G", "Out", "", "1"]], "away": []}


def pair(gid, was=None, now=None, a=None, z=None, **late):
    empty = {"home": [], "away": []}
    return ([row(gid, availability=a or empty), row(gid, slot="late", **dict({"availability": z or empty}, **late))], [review(gid, "morning", tonight=was), review(gid, "late", tonight=now)])


def pairs(*made, **k):
    return iv.late_pairs(files(predictions=[r for m in made for r in m[0]], reviews=[r for m in made for r in m[1]],
                               closing=k.get("closing", [closing(m[0][0]["id"]) for m in made])), START)


use, why, kinds = pairs(pair(1, None, .5, z=SIT), pair(2, .5, None, a=SIT), pair(3, .5, .5, a=SIT, z=SIT), pair(4))
new, known = {u[0]["id"]: u[1][1] for u in use}, {u[0]["id"]: u[1][2] for u in use}
ok("ruled out since the morning is new; out all day is known; nothing is zero twice",
   abs(new["1"] - up) < 1e-12 and known["1"] == 0 and new["3"] == 0 and abs(known["3"] - up) < 1e-12 and (new["4"], known["4"]) == (0, 0), (new, known))
ok("a man restored by the evening moves it back the other way by as much", abs(new["2"] + up) < 1e-12 and abs(known["2"] - up) < 1e-12)
ok("newly out, restored and unchanged are counted apart", dict(kinds) == {"newly out": 1, "no longer out": 1, "no change": 2}, dict(kinds))
both = pairs(pair(1, .5, .52, a=SIT, z={"home": [], "away": [["B", "G", "Out", "", "2"]]}))[2]
ok("and a game with both is called both", dict(both) == {"both": 1})
use, why, _ = pairs(pair(1, z=SIT, models={"nba_ensemble": {"prob": .6}}))
ok("the ensemble's own chance moved: left out and counted", not use and dict(why) == {"the ensemble's own inputs changed": 1})
use, why, _ = tried(pairs, pair(1, availability=None))
ok("no list by the evening: left out and counted, not zero", not use and dict(why) == {"late: no injury list had answered": 1}, dict(why))
early = pair(1)
early[0][0].update(slate_date="2026-12-31")
ok("a pair whose morning was before START is not used", not pairs(early)[0])
use, _, _ = pairs(pair(1, None, .5, z=SIT, market={"decision": dict(price, fair_home=.65)}), closing=[closing(1, -200, 170)])
fair = iv.parlay_boost.no_vig(-200, 170)[0]
ok("the answer is the evening price to the close, and the morning's move is its own column",
   abs(use[0][2] - (iv.logit(fair) - iv.logit(.65))) < 1e-9 and abs(use[0][1][3] - (iv.logit(.65) - iv.logit(.6))) < 1e-9)

# -------------------------------------------------------------- the close
start = iv.instant("2027-01-06T00:00:00Z")
known = iv.closes([closing(1), closing(1, -200, 170, "2027-01-08T00:00:00Z"), closing(1, 300, -400, "2027-01-16T00:00:00Z"),
                   closing(1, 500, -700, "2027-01-09T00:00:00Z", basis="last quoted"), dict(closing(1, 900, -1500, "2027-01-10T00:00:00Z"), event="cleared")])
ok("the close is DraftKings' last one marked close inside ten days", abs(iv.close_of(known["nba|1"], start)[2] - fair) < 1e-12)
use, why = iv.hint(files(predictions=[row(1), row(2), row(3, day="2027-10-20")], closing=[closing(1, -200, 170), closing(3)]), START)
ok("the hint: morning to close, first season only, and no close is counted",
   [(u[0]["id"], round(u[1], 6)) for u in use] == [("1", round(iv.logit(fair) - iv.logit(.6), 6))] and dict(why) == {"no closing price": 1, "after the first season": 1}, dict(why))

# --------------------------------------------------------- early NFL prices
def snap(gid="2026_18_WAS_LA", away="WAS", home="LA", day="2027-01-10", took=None, stale=(), without=(), sport="nfl", minutes=5, dk=-110):
    took = took or iv.plus(day, -3)
    at = iv.instant(took + "T10:00:00Z")
    old = lambda b: (at - datetime.timedelta(minutes=16 if b in stale else minutes)).isoformat()          # noqa: E731
    quote = lambda b: {"home": dk if b == "draftkings" else -130, "away": -110 if b == "draftkings" else 110, "last_update": old(b)}   # noqa: E731
    return {"type": "snapshot", "sport": sport, "capture_date": took, "captured_at": took + "T10:00:00Z",
            "game": {"id": gid, "away": away, "home": home, "game_date": day, "start_utc": iv.plus(day, 1) + "T01:00:00Z"},
            "prices": {b: quote(b) for b in ("draftkings", "pinnacle") + iv.SURVEY if b not in without}}


def close_nfl(gid="4017", away="WSH", home="LAR", start="2027-01-11T01:00:00Z", **k):
    return closing(gid, at="2027-01-12T12:00:00Z", start=start, sport="nfl", clubs=(away, home), **k)


def early_of(lines, closes, sport="nfl"):
    return iv.early_games(files(lines=lines, closing=closes), START, sport)


use, why = early_of([snap()], [close_nfl()])
ok("an 8 PM kickoff matches across both files' names and dates: WAS at LA is WSH at LAR", len(use) == 1 and len(use[0]["others"]) == 8, dict(why))
for name, lines, ends, want in (
        ("the wrong day's snapshot is never used instead", [snap(took="2027-01-08"), snap(took="2027-01-06")], [close_nfl()], "no snapshot three days before"),
        ("a snapshot from before START, for a game after it", [snap(day="2027-01-03")], [close_nfl(start="2027-01-04T01:00:00Z")], "before START"),
        ("four fresh other books", [snap(stale=iv.SURVEY[:4])], [close_nfl()], "too few fresh prices"),
        ("a stale Pinnacle", [snap(stale=("pinnacle",))], [close_nfl()], "too few fresh prices"),
        ("a missing DraftKings", [snap(without=("draftkings",))], [close_nfl()], "too few fresh prices"),
        ("a price stamped after the capture", [snap(minutes=-1)], [close_nfl()], "too few fresh prices"),
        ("the same clubs the other way round", [snap()], [close_nfl(away="LAR", home="WSH")], "no closing price matched"),
        ("the same clubs on another day", [snap()], [close_nfl(start="2027-01-10T01:00:00Z")], "no closing price matched"),
        ("two games that both fit", [snap()], [close_nfl(), close_nfl("4018")], "matches several games")):
    use, why = early_of(lines, ends)
    ok("left out and counted: " + name, not use and dict(why) == {want: 1}, dict(why))
ok("five fresh books are enough", len(early_of([snap(stale=iv.SURVEY[:3])], [close_nfl()])[0]) == 1)
ok("a game with several mornings on file is one game", len(early_of([snap(took="2027-01-06"), snap(), snap(took="2027-01-08")], [close_nfl()])[0]) == 1)
ok("college is matched by its number", len(early_of([snap("77", "UL", "STAN", sport="cfb")], [closing("77", at="2027-01-12T12:00:00Z", start="2027-01-11T01:00:00Z", sport="cfb", clubs=("ULL", "STAN"))], "cfb")[0]) == 1)

use = [snap(g, day=d) for g, d in (("a", "2028-02-29"), ("b", "2028-03-01"))]
text = "\n".join(iv.status(files(lines=use, closing=[close_nfl("1", start="2028-03-01T01:00:00Z"), close_nfl("2", start="2028-03-02T01:00:00Z")]), START, "2028-03-20"))
ok("--status counts early prices to their own last day, February 29, 2028, as the reading does", "Early prices: 1 of 200 NFL games" in text, text)

rng, made = random.Random(3), []
for i in range(60):
    dk, others = rng.gauss(0, .8), 0
    others = dk + rng.gauss(0, .1)
    pin = others + rng.gauss(0, .05)
    end = dk + .02 + .6 * (others - dk) + .3 * (pin - others)
    two = lambda z: (american(iv.sigmoid(z)), american(iv.sigmoid(-z)))          # noqa: E731
    made.append({"day": add(START, i // 6), "dk": two(dk), "pin": two(pin), "others": [two(others)] * 5, "close": two(end)})
iv.RESAMPLES = 40
fit = iv.early_fit(made, iv.proportional)
ok("the early-price fit gives back the 0.6 and 0.3 that were put in", abs(fit["terms"][0][1] - .6) < 1e-6 and abs(fit["terms"][1][1] - .3) < 1e-6, fit)
ok("and the power method is the other way of removing the margin", abs(iv.power(-200, 170) - iv.proportional(-200, 170)) > .001 and 0 < iv.power(-200, 170) < 1)
iv.RESAMPLES = keep

# ----------------------------------------------------------- the command line
def run(argv, data, today):
    keep_c, keep_e, asked = iv.committed, iv.espn_schedule, []
    iv.committed, iv.espn_schedule = (lambda: (data, ["- files"])), (lambda t: asked.append(t) or [])
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            code = iv.main(argv, today=today)
    finally:
        iv.committed, iv.espn_schedule = keep_c, keep_e
    return code, out.getvalue(), asked


for what in ("main", "hint", "late", "early"):
    code, text, asked = run(["--read", what], world, "2027-02-01")
    ok("--read {} too early: exit 3, no number but a count, and ESPN is not asked".format(what),
       code == 3 and text.startswith("Not yet: ") and "Weight" not in text and "range" not in text and not asked, (code, text))
real = iv.logistic, iv.least_squares
iv.logistic = iv.least_squares = lambda *a, **k: (_ for _ in ()).throw(AssertionError("fitted"))
code, text, asked = tried(run, ["--status"], world, "2027-02-01")
iv.logistic, iv.least_squares = real
ok("--status counts and never fits", code == 0 and text and "NBA: " in text and "of 1,535 games" in text and not asked, text)
src = open(os.path.join(_ROOT, "tools", "incremental_value.py"), encoding="utf-8").read()
ok("nothing in it writes: no file opened to write, no git command but show",
   '"w"' not in src and '"a"' not in src and "write(" not in src and src.count("subprocess.run(") == 1 and '["git", "show"' in src)
flows = os.path.join(_ROOT, ".github", "workflows")
ok("no workflow runs it", not any("incremental_value" in open(os.path.join(flows, f), encoding="utf-8").read() for f in os.listdir(flows)))
doc = open(os.path.join(_ROOT, "docs", "incremental-value-plan.md"), encoding="utf-8").read()
ok("the plan still says what the script does",
   all(w in doc for w in ("first 1,535", "within 10 days", "under 90%", "+0.40", "2,000 times (seed 17", "2028-04-30", "2027-05-01", "first 200 usable", "2028-02-29", "15 minutes", "At least five")))

print("incremental value: {} checks pass".format(checks["pass"]) if not checks["fail"]
      else "incremental value: {} PASS, {} FAIL".format(checks["pass"], checks["fail"]))
for f in failures:
    print("  FAIL " + f)
sys.exit(1 if checks["fail"] else 0)
