"""Regression tests for the NFL calibration watch (nfl_calibration.py), which runs
beside the weekly refit and decides nothing.

Run: python3 -m tools.verify.test_nfl_calibration   (from the repo root)

WHAT IS PINNED, and why each would fail in silence:

  * IT CANNOT REACH THE REFIT. The model file is byte for byte the same and the
    exit code is the same with the watch, without it, and with it broken: on a good
    refit, a refused one and a quiet week.
  * NO GAME IS GRADED BY A VERSION THAT HAD SEEN IT. That would make every new
    fit look right. New games go to the version that was on file, each once, and
    only when the last line is about that very file.
  * THE LINES. 3.0 and not 1.96: at 1.96 a valid refit is refused in 15% of weeks.
    A real week's refit is far inside the jump line and a stretch of a tenth is out.
  * THE RUNNING BET IS FAIR. If the chances are right it has no edge, summed over
    every way the games could come out, so 20 to 1 means what it says.
  * THE LOG IS APPEND-ONLY, and a damaged one is an error and not an empty one.

Fixture: nfl_winprob_fixture.json, 1,355 REAL decided games of 2021-2025 (see
test_nfl_winprob). Faults are put into copies of it, one field each, as said.

Breakages tried when written are listed in tools/verify/README.md.
"""

import contextlib
import copy
import datetime
import io
import itertools
import json
import math
import os
import re
import sys
import tempfile

import yaml

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _ROOT)

import nfl_calibration as nc  # noqa: E402
import nfl_winprob as wp  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
checks = {"pass": 0, "fail": 0}
failures = []


def ok(name, cond, detail=""):
    checks["pass" if cond else "fail"] += 1
    if not cond:
        failures.append(name + (": " + str(detail)[:300] if detail != "" else ""))


ROWS = sorted(json.load(open(os.path.join(HERE, "nfl_winprob_fixture.json")))["rows"], key=lambda r: (r["season"], r["week"]))
UTC = datetime.timezone.utc
# The pipeline's first graded season has five behind it. This fixture starts in
# 2021, so its 2022 has one, and that fit really is too sure (the first check of
# section 2). Everywhere else here grading starts in 2024.
every = wp.walk_forward
wp.walk_forward = lambda rows: every(rows, first_test=2024)
upto = lambda season, week: [r for r in ROWS if (r["season"], r["week"]) <= (season, week)]


def made(rows, day):
    return dict(wp.fit(rows), fitted_at=day, games=len(rows))


def scaled(model, k):
    return dict(model, weights={c: k * w for c, w in model["weights"].items()})


W14, W15, W16 = upto(2025, 14), upto(2025, 15), upto(2025, 16)
A, B, C = made(W14, "2025-12-09"), made(W15, "2025-12-16"), made(W16, "2025-12-23")

# ---------------------------------------------------------------- 1. the jump
j = nc.jump(W15, B, A)
ok("a real week's refit is nowhere near a jump", not j["flag"] and .98 < j["stretch"] < 1.02 and j["move"] < .004, j)
ok("  asked about this season's games and last season's", j["games"] == sum(r["season"] >= 2024 for r in W15), j)
for k, want in ((.90, True), (.94, True), (.96, False), (1.04, False), (1.06, True), (1.10, True)):
    got = nc.jump(W15, scaled(B, k), B)
    ok("every chance stretched x{}: {}".format(k, "a jump" if want else "not a jump"), got["flag"] is want and abs(got["stretch"] - k) < 1e-3, got)
ok("  at x1.06 it is the stretch that says so: the chances moved less than a point", nc.jump(W15, scaled(B, 1.06), B)["move"] < nc.MOVE)
flipped = copy.deepcopy(W15)
for r in flipped:
    if r["season"] >= 2024 and r["features"]["margin"] is not None:
        r["features"]["margin"] *= -1
got = nc.jump(flipped, made(flipped, "x"), A)
ok("a sign flipped in two seasons' margins is a jump",
   got["flag"], got)
sideways = dict(B, weights=dict(B["weights"], home=B["weights"]["home"] + .06))
got = nc.jump(W15, sideways, B)
ok("the home edge moved for every game: no stretch at all, and still a jump, by how far the chances moved",
   got["flag"] and abs(got["stretch"] - 1) < .01 and got["move"] > nc.MOVE, got)
other = copy.deepcopy(B)            # the same version written in other units: its averages and scales belong to it
other["mu"]["margin"], other["sd"]["margin"] = 100.0, 1.0
ok("each version is read with its own averages and scales", nc.jump(W15, other, B)["flag"] and nc.jump(W15, B, B) == dict(j, stretch=1.0, move=0.0, flag=False))
ok("no earlier version: nothing to compare, and no flag", nc.jump(W15, B, None) is None)

# -------------------------------------------------------------- 2. the record
r0 = nc.record(every(ROWS))
ok("fits with one season to learn from are too sure, and the record says so", r0["flag"] and r0["slope"] < .8 and r0["slope_errors"] < -3, r0)
TESTED = wp.walk_forward(ROWS)
r0 = nc.record(TESTED)
ok("with three seasons or more behind them they are not flagged", not r0["flag"] and r0["games"] == len(TESTED), r0)


def stretched(k):
    return [dict(r, p_model=wp._sigmoid(k * nc._logit(r["p_model"]))) for r in TESTED]


big, shy = nc.record(stretched(2)), nc.record(stretched(.3))
ok("chances said far too sure: flagged, slope under 1, favorites short of what was said",
   big["flag"] and big["slope"] < .8 and big["slope_errors"] < -3 and big["won"] < big["said"] and big["gap_errors"] < -3, big)
ok("  far too shy: flagged the other way", shy["flag"] and shy["slope"] > 1.2 and shy["slope_errors"] > 3 and shy["gap_errors"] > 2, shy)
mid = next(x for x in (nc.record(stretched(1 + i / 50)) for i in range(60)) if max(abs(x["slope_errors"]), abs(x["gap_errors"])) > 2.2)
ok("2.2 standard errors is not flagged: the line allows for reading the same games every week", not mid["flag"], mid)
# Home sides only, each winning less than said by the same step in log odds: the
# order of the chances is right and every one of them is too high.
less = [{"p_model": p, "home_won": int(i < 400 * wp._sigmoid(nc._logit(p) - .35))} for p in (.6, .7, .8) for i in range(400)]
got = nc.record(less)
ok("favorites falling short is flagged on its own; a home edge set wrong is not read as a slope",
   got["flag"] and got["gap_errors"] < -3 and abs(got["slope_errors"]) < .5, got)
ok("favorites are counted on the side the model favored", nc.record([
    {"p_model": .3, "home_won": 0}, {"p_model": .8, "home_won": 1}, {"p_model": .6, "home_won": 0}])["won"] == round(2 / 3, 4))
wild = nc.record([dict(r, p_model=(1.0 if i % 2 else 0.0) if i % 9 == 0 else r["p_model"]) for i, r in enumerate(TESTED)])
ok("chances of exactly 0 and 1, from a broken input, are flagged and do not break it", wild["flag"], wild)

# ------------------------------------------------------------ 3. the running bet
ok("no games: even odds, nothing flagged", nc.running([]) == {"games": 0, "odds": 1.0, "peak": 1.0, "fits": None, "flag": False})
chances = [.62, .35, .8, .55, .71]
edge = sum(math.prod(p if w else 1 - p for p, w in zip(chances, way)) * nc.running([["g", p, w] for p, w in zip(chances, way)])["odds"]
           for way in itertools.product((0, 1), repeat=5))
ok("if the chances are right the bet against them has no edge (every outcome of five games, weighed)", abs(edge - 1) < 1e-3, edge)
sure = [["g{}".format(i), .8, int(i % 2)] for i in range(80)]             # said 80%, won half
got = nc.running(sure)
ok("said 80% and won half: past 20 to 1, and the story that fits is `too sure`", got["flag"] and got["odds"] > 20 and got["fits"] < 1, got)
got = nc.running([["g{}".format(i), .6, 1] for i in range(80)])
ok("said 60% and always won: `too shy`", got["flag"] and got["fits"] > 1, got)
back = nc.running(sure + [["h{}".format(i), .8, int(i % 5 != 0)] for i in range(400)])
ok("once past the line it stays flagged, though later games bring the odds down", back["flag"] and back["peak"] > 20 > back["odds"], back)
ok("a home side given 20% that loses counts as an 80% that won", nc.running([["g", .2, 0]]) == nc.running([["g", .8, 1]]))

# ------------------------------------------------------ 4. who is graded by what
now = datetime.datetime(2025, 12, 16, 12, tzinfo=UTC)
one = nc.line(W15, B, A, None, [], now)
ok("the first line grades nothing and says so", one["graded"] == [] and "first line" in one["not_graded"] and one["on_file"] == {
    "fitted_at": "2025-12-16", "games": len(W15), "through": [2025, 15]}, one["on_file"])
two = nc.line(W16, C, B, None, [one], now)
week = [r for r in W16 if (r["season"], r["week"]) == (2025, 16)]
ok("the next line grades that week's games and no others", len(two["graded"]) == len(week) > 10 and all(g[0].startswith("2025_16_") for g in two["graded"]), two["graded"][:2])
want = {"2025_16_{}_{}".format(r["away"], r["home"]): (round(wp.predict(B, r["features"]), 5), r["home_won"]) for r in week}
ok("  at the chance of the version that had NOT seen them", {g[0]: (g[1], g[2]) for g in two["graded"]} == want)
ok("  which is not the new version's", any(abs(wp.predict(C, r["features"]) - want["2025_16_{}_{}".format(r["away"], r["home"])][0]) > 1e-4 for r in week))
again = nc.line(W16, C, C, None, [one, two], now)
ok("no game is graded twice", again["graded"] == [] and again["checks"]["running"]["games"] == len(week), again["checks"]["running"])
late = upto(2025, 17)
three = nc.line(late, made(late, "2025-12-30"), C, None, [one, two], now)
ok("the bet runs on across lines", three["checks"]["running"] == nc.running(two["graded"] + three["graded"]) and len(three["graded"]) > 10)
gone = nc.line(late, made(late, "2025-12-30"), C, None, [one], now)       # two is missing from the log
ok("a line is missing, so the version on file may have seen them: nothing is graded, and it says why",
   gone["graded"] == [] and "not the one the last line describes" in gone["not_graded"], gone["not_graded"])
ok("  and counting picks up from the line that says so", nc.line(ROWS, made(ROWS, "2026-01-06"), made(late, "2025-12-30"), None, [one, gone], now)["graded"] != [])
no = nc.line(W16, C, B, "found 5 games, fewer", [one], now)
ok("a refused refit is watched too, and the version that stays is still the old one", no["refit"]["refused"] and no["on_file"] == one["on_file"], no["on_file"])
after = nc.line(late, made(late, "2025-12-30"), B, None, [one, no], now)
ok("  so it goes on being graded, each game once", len({g[0] for g in no["graded"] + after["graded"]}) == len(no["graded"]) + len(after["graded"])
   and {g[0][5:7] for g in after["graded"]} == {"17"}, len(after["graded"]))
ok("lines of another version are never read together", nc.line(W16, C, B, None, [dict(one, version=0)], now)["graded"] == [])

# ------------------------------------------------------------ 5. what it would do
ok("an honest refit: nothing", not two["would_refuse"] and two["would_warn"] == [])
bad = nc.line(W16, scaled(C, 1.25), B, None, [one], now)
ok("a jump would be refused", bad["would_refuse"] and "REFUSED" in nc.words(bad)[0], nc.words(bad)[0])
poor = dict(two, checks=dict(two["checks"], record=dict(two["checks"]["record"], flag=True)), would_warn=["record"])
ok("a bad record alone would warn, never refuse: last week's version has the same record",
   not poor["would_refuse"] and "let it through and warned about the long record" in nc.words(poor)[0], nc.words(poor)[0])
keep, wp.walk_forward = wp.walk_forward, lambda rows: stretched(2)
warned = nc.line(W16, C, B, None, [one], now)
wp.walk_forward = keep
ok("  and line() agrees", warned["would_warn"] == ["record"] and not warned["would_refuse"], warned["would_warn"])
ok("every line says it is in observation", all(x["mode"] == "observation" for x in (one, two, bad)))

# ------------------------------------------- 6. it cannot reach the refit (nfl_winprob.main)
SMALL = ROWS
FEWER = [r for r in SMALL if (r["season"], r["week"]) <= (2025, 16)]
real_collect = wp.collect


def run(rows, before, watch, broken=False):
    """(exit code, the model file's bytes, the log's bytes, what was printed)."""
    with tempfile.TemporaryDirectory() as d:
        model, log = os.path.join(d, "m.json"), os.path.join(d, "log.jsonl")
        if before is not None:
            open(model, "w").write(before)
        if watch and not broken:
            open(log, "w").write(json.dumps(one) + "\n")
        out, wp.collect, kept = io.StringIO(), lambda *a, **k: rows, nc.line
        if broken:
            nc.line = lambda *a: 1 / 0
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                code = wp.main(["--fit", "--path", model] + (["--watch", log] if watch else []))
        except Exception as exc:  # noqa: BLE001 -- a check below must fail, not this suite
            code = type(exc).__name__
        finally:
            wp.collect, nc.line = real_collect, kept
        read = lambda p: open(p).read() if os.path.exists(p) else None
        return code, read(model), read(log), out.getvalue()


plain = run(FEWER, None, False)
OLD = plain[1]
good = run(SMALL, OLD, False)
for name, rows, before, want in (("a good refit", SMALL, OLD, 0), ("a refused refit", FEWER, good[1], 1), ("a quiet week", SMALL, good[1], 0)):
    a, b, c = run(rows, before, False), run(rows, before, True), run(rows, before, True, broken=True)
    ok(name + ": same exit code and the same model file, byte for byte, watched, not watched and with the watch broken",
       a[:2] == b[:2] == c[:2] and a[0] == want, [x[0] for x in (a, b, c)])
    lines = (b[2] or "").splitlines()
    added = json.loads(lines[1]) if len(lines) > 1 else {"refit": {"refused": None}}
    if name == "a quiet week":
        ok("  no new games, no line", len(lines) == 1, len(lines))
    else:
        ok("  one line is added after what was there", len(lines) == 2 and json.loads(lines[0]) == json.loads(json.dumps(one)), len(lines))
        ok("  and says whether the refit was refused", len(lines) == 2 and bool(added["refit"]["refused"]) is (want == 1))
        ok("  a broken watch is a warning in the job", "::warning title=NFL calibration watch did not run::ZeroDivisionError" in c[3] and c[2] is None, c[3][-200:])
with tempfile.TemporaryDirectory() as d:
    path = os.path.join(d, "log.jsonl")
    ok("no log yet reads as empty", nc.read(path) == [])
    open(path, "w").write(json.dumps(one) + "\n{broken\n")
    try:
        nc.read(path)
        ok("a damaged log is an error", False)
    except ValueError:
        ok("a damaged log is an error", True)
    open(path, "w").write("".join(json.dumps(x) + "\n" for x in (one, two, bad)))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        nc.main(["--report", "--path", path])
    ok("the report counts what would have happened", "3 refits watched, 1 it would have refused, 0 with a warning" in out.getvalue(), out.getvalue()[:200])

# --------------------------------------------------------------- 7. the workflow
with open(os.path.join(_ROOT, ".github", "workflows", "refit-nfl-winprob.yml")) as fh:
    flow = yaml.safe_load(fh)
steps = {s.get("id") or s.get("name"): s for s in flow["jobs"]["refit"]["steps"]}
commit = steps["Commit the model and the watch"]
ok("the weekly job watches", steps["refit"]["run"].split() == ["python3", "nfl_winprob.py", "--fit", "--watch", nc.FILE], steps["refit"]["run"])
ok("the line is kept after a refusal, and the model only after a refit that ran to the end",
   commit.get("if") == "${{ !cancelled() }}" and commit["env"]["REFIT"] == "${{ steps.refit.outcome }}"
   and re.search(r'if \[ "\$REFIT" = success \]; then\s+git add data/nfl_winprob\.json\s+fi', commit["run"]) is not None, commit)
ok("nothing in the job reads what the watch said", not re.search(r"would_|nfl_calibration\.py", commit["run"]))
imports = [f for f in os.listdir(_ROOT) if f.endswith(".py") and f not in ("nfl_calibration.py", "nfl_winprob.py")
           and "nfl_calibration" in open(os.path.join(_ROOT, f), encoding="utf-8").read()]
ok("no page, pick or other job reads it", imports == [], imports)
ok("no price is an input: a gate that follows the line would break invariant 1", not re.search(r"p_market|_ml\b|fair_prob|no_vig", open(nc.__file__).read()))

print("{} checks {}".format(checks["pass"], "pass" if not failures else "passed, {} FAILED".format(checks["fail"])))
for f in failures:
    print("  FAIL", f)
sys.exit(1 if failures else 0)
