"""The forward test across seasons, and results corrected after the fact
(experiment/seasons.py, refresh.py, settle.py).

    python3 -m tools.verify.test_forward_seasons

FOUR FAULTS, each reproduced on 2026-12-22 before it was fixed:
  * a challenger better in two seasons "did not pass", because the plan's own
    refresh between them changed the fingerprint, and that was final;
  * next season would have loaded this season's file without a word;
  * one wrong file for one game read as a failed test, also final;
  * a score corrected the next day stayed wrong for good.

The refresh is checked on small made-up seasons whose answer is worked out here a
second way. The proof on real seasons (it rebuilds the v1 files from the season
before them) needs the research files, so it is in experiment/README.md and not
here. No network.

SABOTAGE-CHECKED: see the table in tools/verify/README.md ("forward seasons").
"""

import contextlib
import copy
import datetime
import io
import json
import math
import os
import subprocess
import sys
import tempfile
from unittest import mock

from collect import store
from experiment import capture, cfb, feeds, model, nba, nfl, refresh, report, seasons, settle, verdicts
from tools.verify import test_forward_verdict as world_of

NEEDED, APPROVED, made_by = world_of.NEEDED, world_of.APPROVED, world_of.made_by
UTC = datetime.timezone.utc
passed = failed = 0


def ok(name, cond, got=""):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
        print("FAIL  {}   {}".format(name, str(got)[:900]))


def section(fn):
    """A crash is one named failure, so it cannot hide the checks after it."""
    try:
        fn()
    except Exception as exc:  # noqa: BLE001
        ok("{} ran to the end".format(fn.__name__), False, "{}: {}".format(type(exc).__name__, exc))


def refused(fn, *args):
    """What it raised, or None."""
    try:
        fn(*args)
    except (seasons.NotApproved, ValueError) as exc:
        return str(exc)
    return None


@contextlib.contextmanager
def experiment(reg=APPROVED, n=NEEDED):
    """test_forward_verdict's world, on a list of approved versions."""
    with mock.patch.object(report, "PLAN", world_of.PLAN), mock.patch.object(seasons, "registry", lambda: reg), tempfile.TemporaryDirectory() as d:
        yield world_of.World(d)


# ------------------------------------------------------ 1. the approved list

def test_what_is_approved_is_what_is_here():
    reg = seasons.registry()
    ok("every approved file is here, under its fingerprint and its season", not [x for x in seasons.status(reg) if "WRONG" in x], seasons.status(reg))
    ok("the code that predicts, judges and refreshes is the approved code", not [x for x in seasons.status(reg) if "NOT APPROVED" in x], seasons.status(reg))
    ok("  and so is the reviewer", seasons.file_digest(os.path.join(seasons.HERE, "review.py")) in seasons.listed(reg, "review"))
    ok("the site's settings here are the ones the versions name",
       {v["config"] for v in reg["versions"]} == {seasons.file_digest(os.path.join(seasons.ROOT, "config.yaml"))})
    with open(os.path.join(seasons.HERE, "PROTOCOL.md"), encoding="utf-8") as fh:
        plan = fh.read()
    ok("version 1 of each sport is the file in the plan's table",
       all("| `{name}` | `{fingerprint}` |".format(**f) in plan for v in reg["versions"] if v["id"].endswith("-v1") for f in v["files"].values()))
    for v in reg["versions"]:
        if v["id"].endswith("-v1"):
            numbers = seasons.load(v["sport"], v["season"])[0]
            edges = v["home_edges"]
            ok("{}: the five home edges on file average to the one it uses".format(v["id"]),
               all(len(edges[m]) == 5 and abs(sum(edges[m]) / 5 - s["hf"]) < 1e-9 for m, s in numbers["ratings"].items()),
               [(m, sum(edges[m]) / 5, s["hf"]) for m, s in numbers["ratings"].items()][:3])
        else:
            ok("{} is a refresh of the season before it and nothing else".format(v["id"]),
               seasons.check(seasons.load(v["sport"], v["season"])[0], dict(reg, versions=[x for x in reg["versions"] if x["id"] != v["id"]])) == [])
    # A capture loads nothing of ours that is not in a row's fingerprint.
    code = ("import sys, os; from experiment import capture; import nfl_signals, nba_signals, cfb_signals\n"
            "root = os.getcwd() + os.sep\n"
            "print('\\n'.join(sorted(m.__file__[len(root):] for m in list(sys.modules.values()) if (getattr(m, '__file__', None) or '').startswith(root))))")
    got = subprocess.run([sys.executable, "-c", code], cwd=seasons.ROOT, capture_output=True, text=True, check=True).stdout.split()
    guard = os.path.join("tools", "verify", "offline", "sitecustomize.py")     # the tests' own network block, which no capture has
    ok("the method's fingerprint covers every file a capture loads", {g for g in got if not g.endswith("__init__.py") and g != guard} == set(seasons.METHOD),
       set(got) ^ set(seasons.METHOD))


def test_the_season_decides_what_is_loaded():
    ok("a day belongs to its sport's own season",
       [seasons.season_of(*x) for x in (("nfl", "2027-01-10"), ("nfl", "2027-09-12"), ("cfb", "2027-01-19"), ("cfb", "2027-08-28"),
                                        ("nba", "2027-04-10"), ("nba", "2027-10-20"))] == [2026, 2027, 2026, 2027, 2027, 2028])
    for sport, season in (("nfl", 2026), ("nba", 2027), ("cfb", 2026)):
        fz, stamp = seasons.load(sport, season)
        ok("{}: what is loaded is this season's, and the stamp is of those bytes".format(sport), (fz["version"], fz["season"]) == (sport + "-v1", season) and
           (stamp["id"], stamp["season"], stamp["frozen"]) == (sport + "-v1", season, seasons.file_digest(os.path.join(seasons.FROZEN, sport + "_v1.json"))), stamp)
        ok("{}: next season with nothing approved is refused, not given this season's".format(sport),
           "no approved version of {} for season {}".format(sport, season + 1) in (refused(feeds.frozen, sport, season + 1) or ""))
        ok("{}: asked without a season, no rating is handed over".format(sport), set(feeds.frozen(sport)) == {"models", "selection"})
    ok("NFL's stamp names the site's win model too", seasons.load("nfl", 2026)[1]["nfl_winprob"] == "87faab924bf53fcb")

    reg = seasons.registry()
    with tempfile.TemporaryDirectory() as d, mock.patch.object(seasons, "FROZEN", d):
        with open(os.path.join(seasons.HERE, "frozen", "nba_v1.json"), "rb") as fh:
            right = fh.read()

        def put(blob, **change):
            """nba_v1.json as `blob`, and a list that approves those very bytes for `change`."""
            with open(os.path.join(d, "nba_v1.json"), "wb") as fh:
                fh.write(blob)
            one = next(v for v in reg["versions"] if v["id"] == "nba-v1")
            files = {"frozen": {"name": "nba_v1.json", "fingerprint": seasons.digest(blob)}}
            return dict(reg, versions=[dict(one, files=files, **change)])
        fixed = put(right)
        ok("the approved bytes load", refused(seasons.load, "nba", 2027, fixed) is None)
        put(right.replace(b'"mu":', b'"mu": ', 1))
        ok("a file changed by one byte is refused", "versions.json approved" in (refused(seasons.load, "nba", 2027, fixed) or ""))
        ok("last season's file approved for this one by mistake is refused", "says it is nba 2027 nba-v1, not nba 2028 nba-v2" in
           (refused(seasons.load, "nba", 2028, put(right, season=2028, id="nba-v2")) or ""))
    nba_v1 = next(v for v in reg["versions"] if v["id"] == "nba-v1")
    for name, more, word in (("two versions for one season", nba_v1, "two versions for one season"),
                             ("a version on other site settings", dict(nba_v1, id="nba-v2", season=2028, config="x"), "new experiment")):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(seasons, "REGISTRY", os.path.join(d, "v.json")):
            with open(seasons.REGISTRY, "w", encoding="utf-8") as fh:
                json.dump(dict(reg, versions=reg["versions"] + [more]), fh)
            ok("a list with {} is refused".format(name), word in (refused(seasons.registry) or ""))


def test_a_row_names_what_made_it():
    fx = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "experiment_fixture.json"), encoding="utf-8"))
    row = next(r for r in fx["rows"] if r["sport"] == "nba")
    fact = {"version": {"id": "nba-v1", "season": 2027, "frozen": "from the build"}, "features": {}, "games": 28, "missing": [], "home": "LAL", "away": "IND", "phase": "REG",
            "models": {k: v for k, v in row["models"].items() if k.startswith("nba")}, "production": {"prob": None, "signal": None}}

    class Feed:
        def __init__(self, day="2026-12-23T00:00Z"):
            self.day, self.asked = day, []
            self.SPORTS = {"nba": lambda s, c, d: {"1": fact}}

        def session(self):
            day = self.day

            class Session:
                def get(self, url, **_):
                    body = {"events": [{"id": "1", "date": day, "status": {"type": {"state": "pre"}}, "competitions": [{"odds": []}]}] if day else []}
                    return type("R", (), {"json": lambda s: body, "raise_for_status": lambda s: None, "status_code": 200, "content": b""})()
            return Session()

        def frozen(self, sport, season=None):
            self.asked.append(season)
            return feeds.frozen(sport, season)

        line_prices = staticmethod(lambda s: [])
        live_site = staticmethod(lambda s: {"error": "down"})

    def run(feed, now):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()) as log:
            return capture.capture(d, "morning", False, {}, clock=lambda: now, feed=feed)[0], store.read(os.path.join(d, capture.FILE)), log.getvalue()
    feed = Feed()
    r, rows, log = run(feed, datetime.datetime(2026, 12, 22, 14, tzinfo=UTC))
    v = rows[0]["version"]
    ok("a row carries the stamp the build loaded, not one looked up beside it", (v["id"], v["season"], v["frozen"]) == ("nba-v1", 2027, "from the build"), v)
    ok("  and the code and settings around it", v["method"] == seasons.method() and v["config"] == seasons.file_digest(os.path.join(seasons.ROOT, "config.yaml")) and len(v["code"]) == 12, v)
    ok("the cut-offs are asked for by season", feed.asked == [2027], feed.asked)
    ok("numbers nobody approved are written, and said, in the run and in the log",
       r["ok"] and "its frozen numbers are from the build" in r["unapproved"][0] and "::warning title=Forward test version::nba" in log, r)
    r, rows, _ = run(Feed("2027-10-21T00:00Z"), datetime.datetime(2027, 10, 20, 14, tzinfo=UTC))
    ok("the first game day of a season nobody approved: the run fails and predicts nothing", not r["ok"] and "no approved version of nba for season 2028" in r["error"] and rows == [], r)
    r, _, _ = run(Feed(None), datetime.datetime(2027, 9, 1, 14, tzinfo=UTC))
    ok("  and a summer day with no games is no failure", r["ok"] and r["games"] == 0, r)


# ------------------------------------------ 2. what an unexpected change does

def row(**over):
    return dict(world_of.game(0), **over)


def test_what_counts_as_explained():
    why = lambda reg=APPROVED, day="2027-01-04", **v: seasons.unexplained(row(slate_date=day, version=made_by(**v)), reg)      # noqa: E731
    ok("a row on its season's approved version is explained", why() is None and why(day="2027-11-01", numbers="b", season=2028) is None, why())
    for name, got, word in (("next season's numbers early", why(numbers="b"), "its frozen numbers are b"), ("last season's numbers late", why(day="2027-11-01"), "its frozen numbers are a"),
                            ("other site settings", why(config="x"), "settings were x"), ("other code", why(method="x"), "(x) is not approved"),
                            ("a season nobody approved", why(day="2028-11-01"), "season 2029 has no approved version"), ("a day before it was approved", why(day="2026-12-21"), "before it was approved"),
                            ("the right numbers under the wrong name", why(id="nba-v2"), "names itself nba-v2")):
        ok("not explained: " + name, word in (got or ""), got)
    real = seasons.registry()
    first = {"code": "8bd8f6689a7c", "frozen": "08fc7b33e195fce0", "config": "92c36f7ef3abdb80"}
    ok("the six rows written before rows named a method are explained by their commit", seasons.unexplained(row(slate_date="2026-12-22", version=first), real) is None)
    ok("  and by no other", "is not approved" in seasons.unexplained(row(slate_date="2026-12-22", version=dict(first, code="0123456789ab")), real))


def test_two_seasons_are_one_experiment():
    n, half = NEEDED, NEEDED // 2

    def two(i, **over):
        """Half in January 2027, half the next November on refreshed numbers."""
        g = world_of.game(i, **over)
        return g if i < half else dict(g, start=store.stamp(world_of.day(i) + datetime.timedelta(days=300)),
                                       slate_date=store.stamp(world_of.day(i) + datetime.timedelta(days=300))[:10], version=made_by("b", 2028))
    late = world_of.day(n) + datetime.timedelta(days=320)
    with experiment() as w:
        page = w.add([two(i) for i in range(n)], [world_of.end(i) for i in range(n)]).week(late)
        ok("better in both seasons, refreshed once between them: it passes", world_of.PASS in world_of.top(page) and len(w.lines()) == 1, world_of.top(page))
        ok("  the two seasons are shown apart, on their own versions, and together",
           "| 2027 | nba-v1 | 28 | 28 |" in page and "| 2028 | nba-v2 | 28 | 28 |" in page and "| **Combined** |  | 56 | 56 |" in page, page[:2600])
        ok("  and the line on file has both", [(s["season"], s["version"], s["games"]) for s in w.lines()[0]["seasons"]] == [(2027, "nba-v1", 28), (2028, "nba-v2", 28)], w.lines())
        s = w.lines()[0]
        ok("  the combined gap is the seasons' gaps, weighted by games", abs(sum(x["gap"] * x["games"] for x in s["seasons"]) / 56 - s["gap"]) < 1e-5, s)
        ok("  and says which judge read it", s["evaluation"] == seasons.evaluation())
    with experiment() as w:                       # the second season goes the other way
        page = w.add([two(i, **({} if i < half else {"chal": .55, "prod": .75})) for i in range(n)], [world_of.end(i) for i in range(n)]).week(late)
        two_lines = [x for x in page.split("\n") if x.startswith(("| 2027 |", "| 2028 |"))]
        ok("a season that goes the other way is in plain sight", "| -0." in two_lines[0] and "| +0." in two_lines[1] and world_of.FAIL in world_of.top(page), two_lines)


def test_an_unexpected_change_suspends():
    n = NEEDED
    now = world_of.after(n)
    ends = [world_of.end(i) for i in range(n)]
    with experiment() as w:
        games = [world_of.game(i, **({"version": made_by("oops")} if i == 5 else {})) for i in range(n)]
        page = w.add(games, ends).week(now)
        ok("one wrong file for one game: suspended, not failed, and nothing on file", "The verdict is suspended." in page and "did not pass" not in page and w.bytes() == b"", world_of.top(page))
        ok("  the page and the log say what, how many and since when", "1 game from 2027-01-04: its frozen numbers are oops, and season 2027 is approved on a" in page and
           "::warning title=Forward test verdict suspended::nba: 1 game" in w.log, world_of.top(page))
        ok("  weeks later it is still suspended", "The verdict is suspended." in w.week(now + datetime.timedelta(days=60)) and w.bytes() == b"")
    with experiment() as w:
        page = w.add(games[:20], ends[:20]).week(now)
        ok("it is suspended as soon as it is seen, long before the planned number", "The verdict is suspended." in page and "20 of 56 planned games are in" in page, world_of.top(page))
    with experiment(dict(APPROVED, set_aside=[{"fingerprint": "oops", "why": "a test"}])) as w:
        more = [world_of.game(n), world_of.game(n + 1)]
        page = w.add(games + more, ends + [world_of.end(n), world_of.end(n + 1)]).week(world_of.after(n + 1))
        ok("set aside by its fingerprint: the row is out, another game takes its place, and it is read", world_of.PASS in world_of.top(page) and
           (w.lines()[0]["games"], w.lines()[0]["rows"], w.lines()[0]["until"][1]) == (56, 57, "00056"), (world_of.top(page), w.lines()))
    many = [world_of.game(i, **({"version": made_by("oops")} if i % 10 == 5 else {})) for i in range(n + 7)]
    with experiment(dict(APPROVED, set_aside=[{"fingerprint": "oops", "why": "a test"}])) as w:
        page = w.add(many, [world_of.end(i) for i in range(n + 7)]).week(world_of.after(n + 7))
        ok("  but every one counts as not covered, so setting many aside fails the test", "enough games covered" in world_of.top(page) and world_of.FAIL in world_of.top(page), world_of.top(page))
    other = copy.deepcopy(APPROVED)
    other["approved"]["evaluation"] = [{"fingerprint": "the judge of last month"}]
    with experiment(other) as w:
        page = w.add([world_of.game(i) for i in range(n)], ends).week(now)
        ok("a judge that changed suspends it too", "the code or the numbers that judge have changed" in page and w.bytes() == b"", world_of.top(page))
    with experiment() as w:
        said = world_of.top(w.add([world_of.game(i) for i in range(n)], ends).week(now))
        kept = w.bytes()
        w.add([world_of.game(n + 3, version=made_by("oops"))], [world_of.end(n + 3)])
        page = w.week(world_of.after(n + 3))
        ok("a change after the verdict leaves it as it was, and is still said", world_of.top(page) == said and w.bytes() == kept and "**Not approved:** 1 game" in page, world_of.top(page))
    with experiment() as w, mock.patch.object(world_of.review, "PLAN_FLAGGED", world_of.FLAGGED):
        world_of.reviews(w, 90, world_of.FLAGGED)
        path = os.path.join(w.out, world_of.review.FILE)
        world_of.rewrite(path, lambda rows: [dict(r, rules="edited") if i == 7 else r for i, r in enumerate(rows)])
        page = verdicts.reviewer_page(w.out, world_of.after(90))
        w.week(world_of.after(90))
        ok("the reviewer's own verdicts are suspended when its rules changed among them", "| suspended |" in page and "the reviewer's rules were edited" in page and
           not [v for v in w.lines() if v["id"].startswith("review|")], page[-600:])


# ------------------------------------------------- 3. a file for a new season

def test_only_a_refresh_may_be_proposed():
    """seasons.check on a file refresh.py would make, and on ones it would not."""
    reg = seasons.registry()
    for sport, season, last in (("nfl", 2026, "2027-02-14"), ("nba", 2027, "2027-04-11"), ("cfb", 2026, "2027-01-25")):
        old = seasons.load(sport, season)[0]
        new = copy.deepcopy(old)
        new.update(version=sport + "-v2", season=season + 1, frozen_on="2027-07-01", home_edges={},
                   refreshed_from={"version": sport + "-v1", "season": season, "refresh": seasons.refresher(), "games": 1, "through": last})
        for k in seasons.REFRESH[sport]:                      # every refreshed part moves a little
            if k == "qb":
                new[k]["league_mean"] += .001
            elif k.startswith("ratings"):
                for m in new[k].values():
                    m["mu"] += .001
            elif isinstance(new[k], float):
                new[k] += .001
            else:
                new[k]["somebody"] = [[1, 2, 3.0, "x"]] if k == "passers" else [1.0, 1.0] if k == "players" else 1.0
        ok("{}: a true refresh may be proposed".format(sport), seasons.check(new, reg) == [], seasons.check(new, reg))

        def bad(word, change):
            x = copy.deepcopy(new)
            change(x)
            got = seasons.check(x, reg)
            return bool(got) and any(word in g for g in got)
        member = "everything"
        coef = sorted(new["models"][member]["coef"])[0]
        ok("{}: a model weight moved is a new experiment".format(sport), bad("models changed. That is a new method", lambda x: x["models"][member]["coef"].update({coef: 9.0})))
        ok("{}: a cut-off moved is a new experiment".format(sport), bad("selection changed. That is a new method", lambda x: x["selection"].update(early_games=1)))
        ok("{}: a carry share or a penalty moved is a new experiment".format(sport), bad("rho changed", lambda x: x["ratings"]["pts"].update(rho=.99)) and
           bad("lam changed", lambda x: x["ratings"]["pts"].update(lam=1)))
        ok("{}: a metric added is a new experiment".format(sport), bad("lam changed", lambda x: x["ratings"].update(extra=dict(x["ratings"]["pts"]))))
        ok("{}: a part still last season's is named".format(sport), bad("elo did not change", lambda x: x.update(elo=old["elo"])))
        ok("{}: a part left empty is named".format(sport), bad("elo is missing or empty", lambda x: x.update(elo={})))
        ok("{}: a season skipped is named".format(sport), bad("does not follow", lambda x: x.update(season=season + 2)))
        ok("{}: made by other code, or by hand, is named".format(sport), bad("not made by the approved refresh", lambda x: x["refreshed_from"].update(refresh="x")) and
           bad("not made by the approved refresh", lambda x: x.pop("refreshed_from")))
        ok("{}: a file that read games of the season it is for is refused".format(sport),
           bad("not the end of season", lambda x: x["refreshed_from"].update(through="2027-12-01")))
    ok("NFL: the passer rule's own constants are the method", "qb: K0 changed" in " ".join(seasons.check(dict(new_nfl(), qb=dict(new_nfl()["qb"], K0=1.0)), reg)))


def new_nfl():
    return dict(seasons.load("nfl", 2026)[0], version="nfl-v2", season=2027)


def club_rows(clubs, results):
    """[(day, home, away, home margin)] -> the rating engine's rows for "pts"."""
    out = []
    for t, h, a, m in results:
        out += [{"t": t, "off": h, "dfn": a, "h": 1.0, "pts": m / 2}, {"t": t, "off": a, "dfn": h, "h": -1.0, "pts": -m / 2}]
    return out


def test_the_refresh():
    """Against the ridge equations solved here a second way (by sweeping), not
    against the function that is being used."""
    clubs = "ABCD"
    results = [(1, "A", "B", 10), (1, "C", "D", 3), (2, "B", "C", -4), (2, "D", "A", -14), (3, "A", "C", 7), (3, "B", "D", 1)]
    state = {"pts": {"lam": 3, "rho": .5, "mu": .25, "hf": 1.5, "prior": {"O|A": 2.0, "D|A": 1.0, "O|B": -1.0, "D|C": .5}}}
    rows, edges = club_rows(clubs, results), {"pts": [1.0, 2.0, 1.5, 1.0, 2.0]}
    got, home = refresh.carried(rows, state, edges)
    s = state["pts"]
    x = {k + "|" + c: s["rho"] * s["prior"].get(k + "|" + c, 0.0) for k in "OD" for c in clubs}
    prior, x["1"] = dict(x), 0.0
    for _ in range(4000):                                     # one unknown at a time until nothing moves
        for k in x:
            num, den = (0.0, 8.0) if k == "1" else (s["lam"] * prior[k], s["lam"])
            for r in rows:
                use = {"O|" + r["off"]: 1.0, "D|" + r["dfn"]: -1.0, "1": 1.0}
                if k in use:
                    rest = r["pts"] - s["mu"] - r["h"] * s["hf"] - sum(c * x[j] for j, c in use.items() if j != k)
                    num, den = num + use[k] * rest, den + 1.0
            x[k] = num / den
    middle = {u: sum(x[u + "|" + c] for c in clubs) / 4 for u in "OD"}
    want = {k: v - middle[k[0]] for k, v in x.items() if k != "1"}
    ok("last season's ratings are carried as solved, centred on the league", set(got["pts"]["prior"]) == set(want) and
       all(abs(got["pts"]["prior"][k] - want[k]) < 1e-9 for k in want), (got["pts"]["prior"], want))
    edge = sum(m for _, _, _, m in results) / 2 / len(results)
    ok("the home edge is the mean of the last five seasons', this one in and the oldest out",
       home["pts"] == [2.0, 1.5, 1.0, 2.0, edge] and abs(got["pts"]["hf"] - (6.5 + edge) / 5) < 1e-12, home)
    ok("the penalty and the carry share are not touched, and the league's mean is this season's",
       (got["pts"]["lam"], got["pts"]["rho"], got["pts"]["mu"]) == (3, .5, 0.0), got["pts"])

    # A whole made-up NBA season of 30 clubs: 82 games each.
    names = ["T{:02d}".format(i) for i in range(30)]
    decided, gid = [], 0
    for lap in range(82):                                    # a round robin; each lap everybody plays once
        order = names[:1] + names[1:][lap % 29:] + names[1:][:lap % 29]
        day = (datetime.date(2026, 10, 20) + datetime.timedelta(days=2 * lap)).isoformat()
        for i in range(15):
            h, a = order[i], order[29 - i]
            gid += 1
            decided.append({"id": str(gid), "slate_date": day, "home": h, "away": a, "neutral_site": False,
                            "home_score": 110 + (int(h[1:]) % 7), "away_score": 105 + (int(a[1:]) % 5)})
    box = {"field_goals_made": 40, "field_goals_attempted": 88, "three_point_field_goals_made": 12, "three_point_field_goals_attempted": 34,
           "free_throws_made": 18, "free_throws_attempted": 22, "offensive_rebounds": 10, "defensive_rebounds": 33, "turnovers": 13}
    teams = [dict(box, game_id=g["id"], team_abbreviation=t, opponent_team_abbreviation=o, team_score=g[s + "_score"], offensive_rebounds=8 + int(t[1:]) % 5)
             for g in decided for t, o, s in ((g["home"], g["away"], "home"), (g["away"], g["home"], "away"))]
    man = {"free_throws_made": 1, "free_throws_attempted": 2, "points": 10, "field_goals_made": 4, "field_goals_attempted": 9, "steals": 1}
    players = [dict(man, game_id=g["id"], team_abbreviation=t, athlete_id=int(t[1:]) + 1, minutes=30) for g in decided for t in (g["home"], g["away"])]
    tables = {"decided": decided, "teams": teams, "players": players}
    old = seasons.load("nba", 2027)[0]
    old = dict(old, elo={t: 1505.0 for t in names})
    edges = next(v for v in seasons.registry()["versions"] if v["id"] == "nba-v1")["home_edges"]
    new = refresh.build("nba", old, edges, tables, "2027-07-01")
    ok("a refreshed file says what it is, what it came from and how far it read", (new["version"], new["season"], new["frozen_on"]) == ("nba-v2", 2028, "2027-07-01") and
       new["refreshed_from"] == {"version": "nba-v1", "season": 2027, "refresh": seasons.refresher(), "games": 1230, "through": max(g["slate_date"] for g in decided)}, new["refreshed_from"])
    ok("the models and the cut-offs are copied to the last digit", json.dumps([new["models"], new["selection"]], sort_keys=True) == json.dumps([old["models"], old["selection"]], sort_keys=True))
    score = 10 + .4 * 4 - .7 * 9 + 1 - .4 * 1
    ok("each man carries his season: minutes and game score", new["players"]["1"] == [82 * 30.0, round(82 * score, 3)] and abs(new["league_gs_per_min"] - score / 30) < 1e-9, new["players"]["1"])
    ok("Elo carries on from the last game", new["elo"] == refresh.rounded(nba.elo_table(decided, old["elo"])))
    ok("  and next season's Elo starts from it", abs(nba.elo_table([], new["elo"])["T03"] - (new["elo"]["T03"] * .75 + 1505 * .25)) < 1e-9)
    fails = lambda t, today="2027-07-01": refused(refresh.build, "nba", old, edges, t, today) or ""       # noqa: E731
    ok("a season that is not over is refused", "is not over" in fails(dict(tables, decided=decided[:-15])))
    ok("a result from the future is refused", "is not in the past" in fails(tables, "2027-01-01"))
    ok("missing box scores are refused", "have no plays or box score" in fails(dict(tables, teams=teams[200:])))

    # The other two sports' own parts.
    qb = {"history": {"a": [[202517, 30, 1.0]], "gone": [[202101, 5, .5]]}, "league_mean": .02, "K0": 200.0, "half": 500.0, "repl": -.15, "last_season": {}}
    metrics = {m: {"lam": 12, "rho": .5, "mu": 0.0, "hf": 0.0, "prior": {}} for m in nfl.METRICS}
    sched = [{"season": "2026", "game_id": "g", "week": "1", "gameday": "2026-09-13", "home_team": "KC", "away_team": "LV", "home_score": "27", "away_score": "20", "location": "Home", "game_type": "SB"}]
    plays = {("g", c): dict({m: .1 for m in nfl.METRICS if m != "pts"}, week=1, dfn=o, home="KC") for c, o in (("KC", "LV"), ("LV", "KC"))}
    out, _ = refresh.nfl_season({"ratings": metrics, "elo": {"KC": 1600.0, "LV": 1400.0}, "qb": qb}, {m: [0.0] * 5 for m in metrics}, 2026,
                                {"schedule": sched, "team_games": plays, "passes": [("g", "KC", 1, "a", 40, 8.0), ("g", "LV", 1, "b", 20, -2.0)]})
    ok("NFL passers: this season joins the history, against the league mean of the season before",
       out["qb"]["history"]["a"] == [[202517, 30, 1.0], [202601, 40, 7.2]] and out["qb"]["history"]["b"] == [[202601, 20, -2.4]] and out["qb"]["history"]["gone"] == qb["history"]["gone"], out["qb"])
    ok("  who threw for each club, and the league's new mean", out["qb"]["last_season"] == {"KC": {"a": 40}, "LV": {"b": 20}} and out["qb"]["league_mean"] == .1, out["qb"])
    ok("  and the constants stay", (out["qb"]["K0"], out["qb"]["half"], out["qb"]["repl"]) == (200.0, 500.0, -.15))
    ok("NFL: no Super Bowl score, no file", "Super Bowl" in refresh.played("nfl", 2026, {"schedule": [dict(sched[0], game_type="CON")], "team_games": plays})[2])
    game = {"id": "1", "season": 2026, "day": datetime.date(2027, 1, 19), "t": 171, "home": "X", "away": "Y", "home_team": "X", "away_team": "Y", "nh": 0.0, "margin": 7.0}
    college = {"ratings": {m: {"lam": 6, "rho": .6, "mu": 0.0, "hf": 0.0, "prior": {}} for m in cfb.METRICS}, "elo": {"X": 1600.0, "Y": 1500.0},
               "passers": {"old": [[2021050, 9, 1.0, "X"]], "kept": [[2025050, 30, 3.0, "X"]]}}
    rates = {("1", c): dict({m: .1 for m in cfb.METRICS if m not in ("pts",)}, dropbacks=30) for c in "XY"}
    tables = {"games": [game], "team_games": rates, "passes": [("1", "X", "new", 30, 4.0), ("1", "Y", "his", 28, 1.0)]}
    out, _ = refresh.cfb_season(college, {m: [0.0] * 5 for m in cfb.METRICS}, 2026, tables)
    ok("college passers: five seasons, the oldest out", set(out["passers"]) == {"kept", "new", "his"} and out["passers"]["new"] == [[2026171, 30, 4.0, "X"]], out["passers"])
    out, _ = refresh.cfb_season(college, {m: [0.0] * 5 for m in cfb.METRICS}, 2026, dict(tables, passes=[("1", "X", "new", 3, 4.0)]))
    ok("  a season whose passers the feed did not name adds nobody", set(out["passers"]) == {"kept"}, out["passers"])
    ok("college: no title game, no file", "no title game" in refresh.played("cfb", 2026, dict(tables, games=[dict(game, day=datetime.date(2027, 1, 2))]))[2])


# ------------------------------------------------ 4. a score corrected later

def scoreboard(home, away, name="STATUS_FINAL", date="2026-12-22T00:30Z", done=True):
    return [{"id": "1", "date": date, "status": {"type": {"name": name, "state": "post", "completed": done}},
             "competitions": [{"competitors": [{"homeAway": "home", "score": str(home)}, {"homeAway": "away", "score": str(away)}]}]}]


def test_a_corrected_score():
    start = datetime.datetime(2026, 12, 22, 0, 30, tzinfo=UTC)
    asked = []

    def readings(*steps, **kw):
        """settle.settle once a day over `steps`; (rows, bytes after each run, log)."""
        kept, log = [], io.StringIO()
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(log):
            store.append(os.path.join(d, capture.FILE), [{"sport": "nba", "id": "1", "start": store.stamp(start), "slate_date": "2026-12-21"}])
            for i, events in enumerate(steps):
                def answer(sport, days, found=events):
                    asked.append(days)
                    if isinstance(found, Exception):
                        raise found
                    return found
                with mock.patch.object(settle.collector, "Collector", lambda *a: mock.Mock(events=answer)):
                    settle.settle(d, start + datetime.timedelta(days=kw.get("every", 1) * i, hours=12), **kw.get("more", {}))
                with open(os.path.join(d, settle.FILE), "rb") as fh:
                    kept.append(fh.read())
            return store.read(os.path.join(d, settle.FILE)), kept, log.getvalue()
    rows, kept, log = readings(scoreboard(101, 100), scoreboard(101, 102), scoreboard(101, 102))
    ok("a corrected score is a new row, once", [(r["type"], r["home_score"], r["away_score"], r["winner"]) for r in rows] ==
       [("result", 101, 100, "home"), ("correction", 101, 102, "away")], rows)
    ok("  the first row is byte for byte what it was", kept[1].startswith(kept[0]) and kept[2] == kept[1])
    ok("  the new one says what it was, and that the outcome changed", rows[1]["was"] == {"status": "final", "home_score": 101, "away_score": 100, "winner": "home"} and rows[1]["material"], rows[1])
    ok("  and the log warns, in words", "::warning title=Forward test result corrected::nba|1: home 101, away 100, corrected to home 101, away 102. The outcome changed" in log, log)
    rows, _, log = readings(scoreboard(101, 100), scoreboard(103, 100))
    ok("a corrected score with the same winner is kept too, and is not material", len(rows) == 2 and rows[1]["material"] is False and "::notice" in log and "::warning" not in log, rows)
    for name, second in (("an unfinished reading", scoreboard(50, 60, "STATUS_IN_PROGRESS", done=False)), ("the same score again", scoreboard(101, 100)), ("a game that is not listed", []),
                         ("a feed that is down", ValueError("down")), ("a score that cannot be read", scoreboard("", 100)), ("a date the feed moved", scoreboard(101, 100, date="2026-12-23T00:30Z"))):
        rows, _, _ = readings(scoreboard(101, 100), second)
        ok("no correction: " + name, len(rows) == 1, rows)
    rows, _, _ = readings(scoreboard(101, 100), scoreboard(0, 0, "STATUS_FORFEIT"))
    ok("a result struck off afterwards is a correction", [r["status"] for r in rows] == ["final", "void"] and rows[1]["material"], rows)
    rows, _, _ = readings(scoreboard(0, 0, "STATUS_POSTPONED"), scoreboard(99, 98))
    ok("called off by mistake, then played that day: corrected", [r["status"] for r in rows] == ["void", "final"] and rows[1]["material"], rows)
    before = len(asked)
    rows, _, _ = readings(scoreboard(101, 100), scoreboard(101, 102), every=settle.RECHECK_DAYS)
    ok("after a week nobody asks", len(rows) == 1 and len(asked) == before + 1, (len(rows), len(asked) - before))
    rows, _, _ = readings(scoreboard(101, 100), scoreboard(101, 102), every=100, more={"recheck": 400})
    ok("  unless told to, by hand", len(rows) == 2, rows)

    with experiment() as w:
        n = NEEDED
        said = world_of.top(w.add([dict(world_of.game(i), home="H", away="A") for i in range(n)], [world_of.end(i) for i in range(n)]).week(world_of.after(n)))
        kept, was = w.bytes(), {"status": "final", "home_score": 101, "away_score": 100, "winner": "home"}
        fix = dict(world_of.end(0, "away"), type="correction", home_score=101, away_score=102, was=was, material=True)
        page = w.add([], [fix]).week(world_of.after(n))
        ok("a correction after the verdict: it stands, its line has not moved, and it is marked for review",
           world_of.top(page) == said and w.bytes() == kept and "**Check this verdict.** The games behind it have changed since it was read" in page, page[:1400])
        ok("  the report lists it beside what it was", "| A at H, 2027-01-04 | home 101, away 100 | home 101, away 102 |" in page and "1 of those changed who won" in page, page[1400:3400])
        ok("  and every table reads the corrected one", next(r for r in report.load(w.out) if r["id"] == "00000")["result"]["winner"] == "away")


if __name__ == "__main__":
    for t in (test_what_is_approved_is_what_is_here, test_the_season_decides_what_is_loaded, test_a_row_names_what_made_it, test_what_counts_as_explained,
              test_two_seasons_are_one_experiment, test_an_unexpected_change_suspends, test_only_a_refresh_may_be_proposed, test_the_refresh, test_a_corrected_score):
        section(t)
    print("{} checks pass, {} failed".format(passed, failed))
    sys.exit(1 if failed else 0)
