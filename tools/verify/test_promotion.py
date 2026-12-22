"""The promotion requirement behind the forward test's verdict (experiment/promotion.py,
experiment/PROMOTION.md).

    python3 -m tools.verify.test_promotion

WHAT IS PINNED, and why each would fail in silence:
  * IT CHANGES NO VERDICT. The protocol, the plan and the code that judges are the ones
    approved, and a run of this leaves verdicts.jsonl as it was.
  * NO PEEKING. No figure before a verdict is on file, none for one that failed.
  * THE VERDICT'S GAMES, ONCE. Later games cannot reach it, and a record that changed is
    said and not re-read.
  * WHAT IT CATCHES. On each sport's own past chances: honest ones mostly pass and a
    quarter too sure mostly do not. This is what the page promises.
  * THE PLAN'S NUMBERS ARE THE CODE'S.

Worlds are test_forward_verdict's: a record on disk and the weekly job run on it.
No network.

SABOTAGE-CHECKED: see the table in tools/verify/README.md ("promotion").
"""

import contextlib
import csv
import datetime
import hashlib
import io
import math
import os
import random
import re
import sys
from unittest import mock

from collect import store
from experiment import promotion, report, seasons, settle, verdicts
from tools.verify import test_forward_verdict as world_of

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
passed = failed = 0


def ok(name, cond, got=""):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
        print("FAIL  {}   {}".format(name, str(got)[:900]))


def section(fn):
    try:
        fn()
    except Exception as exc:  # noqa: BLE001 -- a crash is one named failure
        ok("{} ran to the end".format(fn.__name__), False, "{}: {}".format(type(exc).__name__, exc))


def text(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as fh:
        return fh.read()


def test_the_verdict_is_left_alone():
    plan = hashlib.sha256(text("experiment", "PROTOCOL.md").encode()).hexdigest()[:16]
    ok("the plan is the one in force", plan == "5eea3ea28c35ec76", plan)
    ok("the code and numbers that judge are the approved ones", seasons.evaluation() in seasons.listed(seasons.registry(), "evaluation"))
    ok("nothing that predicts or judges knows about this",
       not [f for f in seasons.METHOD + seasons.JUDGE if re.search(r"import .*\bpromotion|promotion\.(py|jsonl)|PROMOTION", text(*f.split("/")))])
    ok("the planned numbers are the plan's", {s: v["games"] for s, v in report.PLAN.items()} == {"nfl": 1070, "nba": 1535, "cfb": 1090})


def test_the_two_numbers():
    pairs = [(.7, 1)] * 70 + [(.7, 0)] * 30 + [(.4, 1)] * 40 + [(.4, 0)] * 60
    f = promotion.figures(pairs)
    ok("results exactly as said: both numbers are zero and it is met", (f["strength"], f["home"], f["met"]) == (0, 0, True), f)
    f = promotion.figures([(.8, 1)] * 260 + [(.8, 0)] * 140 + [(.2, 1)] * 140 + [(.2, 0)] * 260)       # said 80, won 65, both ways round
    ok("said 80%, won 65%, home and away alike: too sure, and home teams are not blamed",
       not f["met"] and f["failed"] == ["the chances were too sure"] and f["strength"] < -5 and f["home"] == 0 and f["follows"] < 1, f)
    f = promotion.figures([(.6, 1)] * 330 + [(.6, 0)] * 70 + [(.4, 1)] * 70 + [(.4, 0)] * 330)
    ok("said 60%, won 82%: too shy", f["failed"] == ["the chances were too shy"] and f["strength"] > 5 and f["follows"] > 1, f)
    f = promotion.figures([(.6, 1)] * 200 + [(.6, 0)] * 200 + [(.4, 1)] * 120 + [(.4, 0)] * 280)       # both sides' home teams 10 points short
    ok("home teams ten points short of what was said, favorites and underdogs alike: only the home edge is wrong",
       f["failed"] == ["home teams won less often than said"] and f["home"] < -4 and abs(f["strength"]) < 1, f)
    ok("  the other way", promotion.figures([(.6, 1)] * 280 + [(.6, 0)] * 120 + [(.4, 1)] * 200 + [(.4, 0)] * 200)["failed"] == ["home teams won more often than said"])
    # Hand-worked: 100 games at 60%, 52 won. off = -8, spread = sqrt(24): -1.633. The same number for strength, one chance for all.
    f = promotion.figures([(.6, 1)] * 52 + [(.6, 0)] * 48)
    ok("the arithmetic, worked by hand", (f["home"], f["strength"], f["home_said"], f["home_won"]) == (-1.633, -1.633, .6, .52), f)
    # 100 at 60% (50 won) and 100 at 90% (90 won): ln 1.5 x -10 = -4.055, over the root of 24 x .1644 + 9 x 4.8278 = 47.40.
    f = promotion.figures([(.6, 1)] * 50 + [(.6, 0)] * 50 + [(.9, 1)] * 90 + [(.9, 0)] * 10)
    ok("  a game counts by how far from even it was said to be", abs(f["strength"] + .589) < .001, f)
    at = lambda won: promotion.figures([(.6, 1)] * won + [(.6, 0)] * (10000 - won))
    ok("strength stops at 1.96 and home at 2.58", (at(5904)["failed"], at(5903)["failed"], at(5874)["failed"], at(5873)["failed"]) == (
        [], ["the chances were too sure"], ["the chances were too sure"], ["the chances were too sure", "home teams won less often than said"]), [at(x) for x in (5904, 5903)])


def test_the_plan_says_what_the_code_does():
    plan = text("experiment", "PROMOTION.md")
    ok("the lines", re.search(r"\*\*Strength\*\*.*\| ([\d.]+) standard", plan).group(1) == str(promotion.STRENGTH) and
       re.search(r"\*\*Home edge\*\*.*\| ([\d.]+) standard", plan).group(1) == str(promotion.HOME))
    ok("the date", "Fixed {}.".format(promotion.PLAN) in plan)
    ok("the numbers of games", all("{:,}".format(v["games"]) in plan for v in report.PLAN.values()))


def look(w, now, write=False):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        if write:
            promotion.record(w.out, now)
    return promotion.page(w.out, now), store.read(os.path.join(w.out, promotion.FILE))


NBA = lambda page: page.split("## NBA\n\n")[1].split("\n## ")[0]


@mock.patch.object(report, "PLAN", world_of.PLAN)
@mock.patch.object(seasons, "registry", lambda: world_of.APPROVED)
def test_when_it_is_asked():
    N = world_of.NEEDED
    with world_of.world(N - 1) as w:
        now = world_of.after(200)
        w.week(now)
        page, lines = look(w, now, True)
        ok("before the planned number: not asked, no figure, nothing written", "Not asked yet" in NBA(page) and not re.search(r"\d%", page) and lines == [], NBA(page))
    with world_of.world(N) as w:
        page, lines = look(w, now, True)
        ok("the games are in but the verdict is not on file: still not asked", "Not asked yet" in NBA(page) and not re.search(r"\d%", page) and lines == [], NBA(page))
        w.week(now)
        kept = w.bytes()
        page, lines = look(w, now)
        ok("a verdict passed: read, on its games", world_of.PASS in w.lines()[0]["text"] and "On {} games".format(N) in NBA(page), NBA(page))
        ok("  looking writes nothing and says so", lines == [] and "Not written down yet" in NBA(page))
        page, lines = look(w, now, True)
        ok("  recorded once, with the plan, its lines and the verdict it stands behind", len(lines) == 1 and lines[0]["id"] == "nba" and
           lines[0]["plan"] == promotion.PLAN and lines[0]["lines"] == {"strength": 1.96, "home": 2.58} and
           lines[0]["verdict"]["sample"] == w.lines()[0]["sample"] and lines[0]["figures"]["games"] == N, lines)
        said = NBA(page)
        w.add([world_of.game(i) for i in range(N, N + 30)], [world_of.end(i, "away") for i in range(N, N + 30)])       # thirty favorites lose
        page, lines = look(w, now + datetime.timedelta(days=90), True)
        ok("  thirty later games, all lost, cannot reach it", NBA(page) == said and len(lines) == 1, NBA(page))
        ok("  and the verdict's file was not touched", w.bytes() == kept)
        games = [(.75, int(world_of.home_wins(i))) for i in range(N)]
        ok("  the figures are those of the challenger's chances and these results", lines[0]["figures"] == promotion.figures(games), (lines[0]["figures"], promotion.figures(games)))
        w.add(ends=[world_of.end(3, "away" if world_of.home_wins(3) else "home", world_of.day(3) + datetime.timedelta(days=300))])
        page, lines = look(w, now + datetime.timedelta(days=301), True)
        ok("  a result corrected afterwards is said, and the answer stays", "Check this." in page and "changed since it was read" in page and said.strip() in NBA(page) and len(lines) == 1, NBA(page))
        store.append(os.path.join(w.out, promotion.FILE), [dict(lines[0], figures=dict(lines[0]["figures"], met=False, failed=["x"]))])
        ok("  a second line does not replace the first", said.strip() in NBA(look(w, now)[0]) and "The first stands" in NBA(look(w, now)[0]))
    with world_of.world(N) as w:
        w.week(now)
        w.add(ends=[world_of.end(3, "away" if world_of.home_wins(3) else "home", world_of.day(3) + datetime.timedelta(days=300))])
        page, lines = look(w, now + datetime.timedelta(days=301), True)
        ok("the games changed between the verdict and this: held for the owner, no figure, nothing written", "**Held.**" in NBA(page) and "strength" not in NBA(page) and lines == [], NBA(page))
    with world_of.world() as w:                   # the challenger is worse: it fails its verdict
        w.add([world_of.game(i, chal=.45, prod=.75) for i in range(N)], [world_of.end(i) for i in range(N)]).week(now)
        page, lines = look(w, now, True)
        ok("a challenger that failed its verdict is not asked", world_of.FAIL in w.lines()[0]["text"] and "Not asked: the challenger did not pass" in NBA(page) and lines == [], NBA(page))
    with world_of.world() as w:                   # better than production, and far too sure
        w.add([world_of.game(i, chal=.90, prod=.30) for i in range(N)], [world_of.end(i) for i in range(N)])
        with mock.patch.object(report, "BAND_GAMES", 10 ** 6):       # 56 games: no band has the 100 condition 3 needs
            w.week(now)
            page, lines = look(w, now, True)
        ok("one that passed and is too sure: not met, in words, and no promise of a second try on the same games",
           world_of.PASS in w.lines()[0]["text"] and "**Not met: the chances were too sure" in NBA(page) and "a new version with a new record" in NBA(page) and
           lines[0]["figures"]["met"] is False, NBA(page))


def test_what_it_catches():
    with open(os.path.join(ROOT, "experiment", "research", "history_chances.csv"), encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    ok("12,353 past games, three sports", len(rows) == 12353 and {r["sport"] for r in rows} == set(report.PLAN))
    for sport, most in (("nfl", 45), ("nba", 25), ("cfb", 25)):
        past, rng = [float(r["chance"]) for r in rows if r["sport"] == sport], random.Random(5)

        def rate(k, worlds=120):
            met = 0
            for _ in range(worlds):
                true = rng.choices(past, k=report.PLAN[sport]["games"])
                met += promotion.figures([(1 / (1 + math.exp(-k * math.log(p / (1 - p)))), int(rng.random() < p)) for p in true])["met"]
            return 100 * met / worlds
        honest, sure = rate(1), rate(1.25)
        ok("{}, on its own past chances: honest ones pass, a quarter too sure mostly do not".format(sport), honest >= 85 and sure <= most, (honest, sure))


if __name__ == "__main__":
    for t in (test_the_verdict_is_left_alone, test_the_two_numbers, test_the_plan_says_what_the_code_does, test_when_it_is_asked, test_what_it_catches):
        section(t)
    print("{} checks pass".format(passed) if not failed else "{} pass, {} FAIL".format(passed, failed))
    sys.exit(1 if failed else 0)
