"""A forward-test verdict is read once and cannot change quietly
(experiment/verdicts.py).

    python3 -m tools.verify.test_forward_verdict

Everything runs through the files the weekly job uses: predictions and results
are appended, `report.main --write` is called, and what is checked is the page
and the bytes on disk. The rows are built here, because no sport is within a
season of its planned number, so no real one exists; their shape is
test_experiment's. The planned numbers are cut to 56 games and 40 flagged picks
to keep it quick. test_experiment pins the real ones to PROTOCOL.md.

EVERY WORLD TURNS ROUND AFTER THE PLANNED NUMBER, and the first check in each
section proves it does: judged on every game the answer would be the opposite.
Without that, a report that still re-read everything would pass here.

SABOTAGE-CHECKED: see the table in tools/verify/README.md ("forward verdict").
"""

import contextlib
import datetime
import io
import json
import os
import subprocess
import sys
import tempfile
from unittest import mock

from collect import store
from experiment import capture, report, review, seasons, settle, verdicts

NEEDED, FLAGGED = 56, 40
FIRST = datetime.datetime(2027, 1, 4, 0, 30, tzinfo=datetime.timezone.utc)      # one minute apart, 8 a day
PLAN = dict(report.PLAN, nba=dict(report.PLAN["nba"], games=NEEDED))
# What the owner has approved, for these worlds: nba-v1 on numbers "a", then
# nba-v2 on "b" for the season after. The real list is test_forward_seasons'.
FILES = {"a": {"frozen": {"name": "nba_v1.json", "fingerprint": "a"}}, "b": {"frozen": {"name": "nba_v2.json", "fingerprint": "b"}}}
APPROVED = {"versions": [{"id": "nba-v1", "sport": "nba", "season": 2027, "from": "2026-12-22", "config": "c", "files": FILES["a"]},
                         {"id": "nba-v2", "sport": "nba", "season": 2028, "from": "2027-08-01", "config": "c", "files": FILES["b"]}],
            "code_before_method": {}, "set_aside": [],
            "approved": {"method": [{"fingerprint": "m"}], "evaluation": [{"fingerprint": seasons.evaluation()}], "refresh": [], "review": [{"fingerprint": "r"}]}}
passed = failed = 0


def made_by(numbers="a", season=2027, **over):
    """A row's version: which season's numbers, and the code that used them."""
    return dict({"code": "x", "method": "m", "config": "c", "id": "nba-v{}".format(season - 2026), "season": season, "frozen": numbers}, **over)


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
        with mock.patch.object(report, "PLAN", PLAN), mock.patch.object(review, "PLAN_FLAGGED", FLAGGED), \
             mock.patch.object(seasons, "registry", lambda: APPROVED):
            fn()
    except Exception as exc:  # noqa: BLE001
        ok("{} ran to the end".format(fn.__name__), False, "{}: {}".format(type(exc).__name__, exc))


# -------------------------------------------------------------- the world

def day(i):
    return FIRST + datetime.timedelta(days=i // 8, minutes=i % 8)


def game(i, chal=.75, prod=.55, **over):
    """Game i. Both models take the home side; the challenger is surer."""
    start, price = store.stamp(day(i)), capture.decision_price({"home_ml": -150, "away_ml": 130}, "t")
    row = {"type": "prediction", "key": "nba|{:05d}|morning".format(i), "sport": "nba", "id": "{:05d}".format(i), "slot": "morning",
           "pilot": False, "start": start, "slate_date": start[:10], "eligible": True, "why_not": [],
           "models": {"production_score": {"prob": prod}, "nba_ensemble": {"prob": chal}}, "version": made_by(code=str(i)),
           "market": {"decision": price, "consensus": None}, "rules": {}}
    return dict(row, **over)


def home_wins(i):
    """Three in four up to the planned number, so the surer model is right to be;
    one in four from there on, so it is wrong to be."""
    return i % 4 != 3 if i < NEEDED else i % 4 == 3


def end(i, winner=None, at=None):
    return {"type": "result", "key": "nba|{:05d}".format(i), "status": "final", "settled_at": store.stamp(at or day(i) + datetime.timedelta(hours=4)),
            "winner": winner or ("home" if home_wins(i) else "away")}


def called_off(i, at=None):
    """settle.outcome's row for a postponed game: it names no winner."""
    return {"type": "result", "key": "nba|{:05d}".format(i), "status": "void", "why": "STATUS_POSTPONED", "settled_at": store.stamp(at or day(i))}


class World:
    """A record on disk, and the weekly job run on it."""

    def __init__(self, folder):
        self.out = folder
        self.file = os.path.join(folder, verdicts.FILE)

    def add(self, games=(), ends=()):
        store.append(os.path.join(self.out, capture.FILE), list(games))
        store.append(os.path.join(self.out, settle.FILE), list(ends))
        return self

    def week(self, now, write=True):
        """The page the job writes at `now`; its log is kept in self.log."""
        page, log = os.path.join(self.out, "page.md"), io.StringIO()
        real = datetime.datetime

        class Clock(real):
            @classmethod
            def now(cls, tz=None):
                return now
        with contextlib.redirect_stdout(log), mock.patch.object(verdicts.datetime, "datetime", Clock):
            report.main(["--out", self.out] + (["--write", page] if write else []))
        self.log = log.getvalue()
        if not write:
            return self.log
        with open(page, encoding="utf-8") as fh:
            return fh.read()

    def bytes(self):
        if not os.path.exists(self.file):
            return b""
        with open(self.file, "rb") as fh:
            return fh.read()

    def lines(self):
        return store.read(self.file)


@contextlib.contextmanager
def world(n=0):
    with tempfile.TemporaryDirectory() as d:
        yield World(d).add([game(i) for i in range(n)], [end(i) for i in range(n)])


def after(i, days=settle.RECHECK_DAYS + 1):
    """When game i can no longer be corrected. test_it_waits asks sooner."""
    return day(i) + datetime.timedelta(days=days)


def top(page):
    """The verdict paragraph and the line under it."""
    return "\n".join(page.split("## NBA\n\n")[1].split("\n\n")[:2])


PASS, FAIL = "met every condition", "did not pass"


# ------------------------------------------------------ 1. read once, and kept

def test_read_once():
    with world(NEEDED * 4) as w:
        rows = [r for r in report.load(w.out)]
        now_all = [m for _, m in report.conditions(rows, "nba_ensemble", "production_score")]
        first = [m for _, m in report.conditions(rows[:NEEDED], "nba_ensemble", "production_score")]
        ok("the world turns round: on every game the challenger fails, on the first {} it passes".format(NEEDED), all(first) and not all(now_all), (first, now_all))

    with world() as w:
        pages, kept = [], []
        for week in range(8):
            some = range(week * 28, week * 28 + 28)
            w.add([game(i) for i in some], [end(i) for i in some])
            pages.append(w.week(after(some[-1])))
            kept.append(w.bytes())
        ok("before the planned number there is no verdict and nothing on file", "28 of 56 planned games. No verdict before then." in pages[0] and kept[0] == b"", top(pages[0]))
        ok("at the planned number it is read and written down, once", len(w.lines()) == 1 and PASS in top(pages[1]), top(pages[1]))
        ok("seven weeks later not one byte of it has moved", len(set(kept[1:])) == 1 and kept[1], [len(k) for k in kept])
        ok("  and every page since says the same words", len({top(p) for p in pages[1:]}) == 1, {top(p) for p in pages[1:]})
        ok("  while the tables go on counting", "| nba_ensemble | 224 |" in pages[-1], pages[-1][:900])
        ok("the page says when it was read, on which games, and that it is final",
           "Read once, on {}, from the first 56 games, through {}. It is final".format(after(55).date(), day(55).date()) in pages[-1], top(pages[-1]))
        ok("  and nothing is wrong with it", "Check this verdict" not in pages[-1] and "::warning" not in w.log, w.log[:300])
        line = w.lines()[0]
        ok("the line holds what it was read on and why", (line["id"], line["games"], line["rows"], line["until"], line["failed"]) ==
           ("nba", 56, 56, [store.stamp(day(55)), "00055"], []) and line["gap"] < 0 and line["range"][1] < 0 and line["read_at"] == store.stamp(after(55)), line)
        before = w.bytes()
        w.week(after(300))
        w.week(after(300))
        ok("the job run twice in a day writes no second line", w.bytes() == before)

    with world(NEEDED * 4) as w:
        late = w.week(after(NEEDED * 4))
        ok("a job that first looks long after the planned number still reads only the first 56", PASS in top(late) and w.lines()[0]["until"][1] == "00055", w.lines())

    with world(NEEDED) as w:
        page = w.week(after(NEEDED), write=False)
        ok("looking writes nothing, and says so", PASS in page and "Not written down yet" in page and w.bytes() == b"", top(page))

    with world() as w:
        w.add([game(i, chal=.55, prod=.75) for i in range(NEEDED * 3)], [end(i) for i in range(NEEDED * 3)])
        ok("a verdict against the challenger is as final as one for it", FAIL in top(w.week(after(400))) and FAIL in w.lines()[0]["text"] and
           w.lines()[0]["failed"], w.lines())


# ------------------------------------------- 2. which games, whenever it is read

def test_it_waits_for_earlier_games():
    with world() as w:
        n = NEEDED + 1
        w.add([game(i) for i in range(n)], [end(i) for i in range(n) if i != 50])
        page = w.week(after(n))
        ok("an earlier game with no result yet: the verdict waits", "1 of them may still finish or be corrected, so the verdict waits." in page and w.bytes() == b"", top(page))
        w.add([], [end(50)])
        page = w.week(after(n))
        ok("  and when it is in, the first 56 are the first 56 played", w.lines()[0]["until"][1] == "00055" and w.lines()[0]["rows"] == 56, w.lines())
    with world() as w:
        w.add([game(i) for i in range(n)], [end(i) for i in range(n) if i != 20])
        page = w.week(after(n))                      # game 20 is past its ten days
        ok("a game nobody will ask about again is not waited for", len(w.lines()) == 1 and w.lines()[0]["until"][1] == "00056" and
           (w.lines()[0]["games"], w.lines()[0]["rows"]) == (56, 57), (top(page), w.lines()))
    with world(NEEDED) as w:                     # the last of the 56 can be corrected for a week
        w.add([game(NEEDED)])
        page = w.week(day(55) + datetime.timedelta(days=settle.RECHECK_DAYS, minutes=-1))
        ok("a result that can still be corrected is waited for", "1 of them may still finish or be corrected" in page and w.bytes() == b"", top(page))
        w.week(day(55) + datetime.timedelta(days=settle.RECHECK_DAYS))
        ok("a later game still to finish does not hold it up", len(w.lines()) == 1, w.lines())
    with world() as w:
        w.add([game(i) for i in range(n + 1)], [called_off(i) if i == 9 else end(i, "tie") if i == 30 else end(i) for i in range(n + 1)])
        w.week(after(n + 1))
        ok("a called-off game and a tie are not among the 56, and are not waited for", 
           [(v["until"][1], v["games"], v["rows"]) for v in w.lines()] == [("00057", 56, 58)], w.lines())
    with world() as w:
        alone = {"production_score": {"prob": .55}}
        w.add([game(i, models=alone) if i == 5 else game(i) for i in range(n)], [end(i) for i in range(n)])
        w.week(after(n))
        ok("a game only one of the two forecast is not one of the 56", [(v["until"][1], v["games"], v["rows"]) for v in w.lines()] == [("00056", 56, 57)], w.lines())
    with world() as w:                            # ids that run against the clock
        flip = {i: "nba|{:05d}".format(90000 - i) for i in range(NEEDED * 2)}
        w.add([dict(game(i), id=k[4:]) for i, k in flip.items()], [dict(end(i), key=k) for i, k in flip.items()])
        ok("the first 56 are the first played, not the first numbered", PASS in top(w.week(after(200))) and w.lines()[0]["until"] == [store.stamp(day(55)), "89945"], w.lines())
    with world() as w:
        w.add([game(i, version=made_by("a" if i < NEEDED else "b")) for i in range(NEEDED * 2)], [end(i) for i in range(NEEDED * 2)])
        ok("new frozen numbers after the planned games do not undo it", PASS in top(w.week(after(200))), w.lines())
    with world() as w:
        w.add([game(i, version=made_by("a" if i < NEEDED - 1 else "b")) for i in range(NEEDED)], [end(i) for i in range(NEEDED)])
        ok("  and inside them nothing is read at all", "The verdict is suspended." in top(w.week(after(200))) and w.bytes() == b"", w.lines())


# --------------------------------------------- 3. nothing changes it quietly

def rewrite(path, change):
    rows = store.read(path)
    os.remove(path)
    store.append(path, change(rows))


def test_it_cannot_change_quietly():
    now = after(NEEDED + 8)
    with world(NEEDED * 2) as w:
        said, before = top(w.week(now)), w.bytes()
        w.add([], [end(i, "away", now) for i in range(40)])       # forty results corrected
        page = w.week(after(NEEDED + 16))
        ok("corrected results: the verdict and its line stay as they were", top(page) == said and w.bytes() == before, top(page))
        ok("  and the page says so, with what it would say now", "**Check this verdict.** The games behind it have changed since it was read (56 of 56 still count). "
           "Read again they would say: The planned sample is in and the challenger did not pass" in page and "It has not been changed." in page, page[:1500])
        ok("  and so does the job's log", "::warning title=Forward test verdict::nba: The games behind it have changed" in w.log, w.log[:300])
    with world(NEEDED * 2) as w:
        said, before = top(w.week(now)), w.bytes()
        w.add([], [end(3, "home", now)])                          # one, which does not turn it
        page = w.week(now)
        ok("a correction that would not matter is named too, and called that", "Read again they would say: the same." in page and w.bytes() == before, page[:1200])
    for name, over in (("a stated chance", {"models": {"production_score": {"prob": .55}, "nba_ensemble": {"prob": .751}}}),
                       ("its day", {"slate_date": "2027-01-09"}), ("its frozen numbers", {"version": made_by("b")})):
        with world(NEEDED * 2) as w:
            said, before = top(w.week(now)), w.bytes()
            rewrite(os.path.join(w.out, capture.FILE), lambda rows: [dict(r, **over) if r["id"] == "00007" else r for r in rows])
            page = w.week(now)
            ok("a prediction behind it edited afterwards ({}) is noticed".format(name), "The games behind it have changed" in page and top(page) == said and w.bytes() == before, page[:900])
    with world(NEEDED * 2) as w:
        said, before = top(w.week(now)), w.bytes()
        w.add([], [called_off(3, now)])
        ok("a game called off afterwards: 55 of 56 still count, no 57th is pulled in", "(55 of 56 still count)" in w.week(now) and w.bytes() == before)

    for name, change in (("the words", lambda v: dict(v, text=v["text"].replace("met every condition", "failed"))),
                         ("a figure", lambda v: dict(v, gap=v["gap"] / 2)), ("the list of failed conditions", lambda v: dict(v, failed=["x"]))):
        with world(NEEDED * 2) as w:
            w.week(now)
            rewrite(w.file, lambda rows: [change(rows[0])])
            before = w.bytes()
            page = w.week(now)
            ok("a line on file edited by hand ({}) is called out, not repaired".format(name), "What is on file is not what its games say." in page and
               PASS in page and w.bytes() == before, page[:1200])
    with world(NEEDED * 2) as w:
        said = top(w.week(now))
        store.append(w.file, [dict(w.lines()[0], text="The challenger did not pass.", read_at="2028-01-01T00:00:00Z")])
        page = w.week(now)
        ok("a second line for the same verdict: the first stands, and the page says there are two", top(page) == said and "1 later line is on file for it. The first one stands." in page, page[:1200])
    with world(NEEDED) as w:
        said, kept = top(w.week(now)), w.lines()[0]
        w.add([game(i) for i in range(NEEDED, NEEDED * 4)], [end(i) for i in range(NEEDED, NEEDED * 4)])
        os.remove(w.file)
        w.week(after(NEEDED * 4))
        ok("the file lost and read again long afterwards gives the same answer, figure for figure",
           {k: v for k, v in w.lines()[0].items() if k != "read_at"} == {k: v for k, v in kept.items() if k != "read_at"}, (kept, w.lines()))
    with world(NEEDED * 2) as w:
        w.week(now)
        with open(w.file, "a", encoding="utf-8") as fh:
            fh.write('{"id": "nb')
        before = w.bytes()
        try:
            w.week(now)
            ok("a damaged file stops the job", False)
        except ValueError:
            ok("a damaged file stops the job, and is not written over", w.bytes() == before)
    with world(NEEDED * 2) as w:
        w.week(now)
        rewrite(os.path.join(w.out, settle.FILE), lambda rows: rows[:1])
        ok("a record that has lost its results is said to have", "Only 1 of its 56 games are on file now." in w.week(now) and PASS in top(w.week(now)))
    with world(NEEDED * 2) as w:
        said = top(w.week(now))
        with mock.patch.object(report, "PLAN", dict(PLAN, nba=dict(PLAN["nba"], games=90))):
            page = w.week(now)
        ok("a planned number moved afterwards does not reopen it", top(page) == said and len(w.lines()) == 1, top(page))


# ------------------------------------------------- 4. the reviewer's warnings

def reviews(w, n, turn):
    """Flags on two picks in three. Flagged picks said 75% and win half up to
    `turn`, then every time; the rest always win three in four."""
    games, ends, rows, flags = [], [], [], 0
    for i in range(n):
        flagged = i % 3 != 2
        flags += flagged
        won = (flags % 2 == 0 if flags <= turn else True) if flagged else (i // 3) % 4 != 3
        games.append(game(i))
        ends.append(end(i, "home" if won else "away"))
        rows.append({"type": "review", "key": "nba|{:05d}|morning|nba_ensemble".format(i), "prediction": "nba|{:05d}|morning".format(i),
                     "forecaster": "nba_ensemble", "sport": "nba", "pilot": False, "slot": "morning", "side": "home", "pick": "H", "chance": .75,
                     "rules": "r", "objections": [{"code": "market", "material": True}] if flagged else []})
    w.add(games, ends)
    store.append(os.path.join(w.out, review.FILE), rows)


def test_the_reviewer():
    with world() as w:
        reviews(w, 240, FLAGGED)
        with contextlib.redirect_stdout(io.StringIO()):
            old = review.worth(review.joined(w.out), "market")
        ok("the world turns round here too: on every pick the warning has not helped", old["word"] == "has not helped" and old["flagged"] == 160, old)
        look = verdicts.reviewer_page(w.out, after(240))
        ok("looking says it is not written down", "earns its place (not written down yet)" in look and w.bytes() == b"", look[-700:])
        w.week(after(240))
        mine = [v for v in w.lines() if v["id"].startswith("review|")]
        ok("a warning is judged on its first {} flagged picks".format(FLAGGED), [(v["id"], v["games"], v["text"]) for v in mine] ==
           [("review|nba|nba_ensemble|market", FLAGGED, "earns its place")] and mine[0]["until"][1] == "{:05d}".format(58), mine)
        before, page = w.bytes(), verdicts.reviewer_page(w.out, after(300))
        ok("  and its page prints the one on file, with its date", "| market | 160 |" in page and "earns its place. Read once, " + mine[0]["read_at"][:10] in page and "Check" not in page, page[-700:])
        w.add([], [end(i, "home", after(300)) for i in range(60)])
        page = verdicts.reviewer_page(w.out, after(300))
        w.week(after(300))
        ok("  a correction is named and changes nothing", "**Check the verdict on market.**" in page and "earns its place. Read once" in page and w.bytes().startswith(before) and
           len([v for v in w.lines() if v["id"].startswith("review|")]) == 1, page[-900:])
    with world() as w:
        reviews(w, 30, FLAGGED)
        ok("before that, how far along it is", "20 of {} needed".format(FLAGGED) in verdicts.reviewer_page(w.out, after(30)), verdicts.reviewer_page(w.out, after(30))[-500:])
    with world() as w:
        reviews(w, 90, FLAGGED)
        rewrite(os.path.join(w.out, settle.FILE), lambda rows: [r for r in rows if r["key"] != "nba|00047"])
        ok("it waits for an earlier pick, flagged or not", "1 may still finish or be corrected" in verdicts.reviewer_page(w.out, day(58) + datetime.timedelta(days=7)))
    with world() as w:
        reviews(w, 90, FLAGGED)
        extra = [game(5, key="nba|00005|late", slot="late"), game(400, start=store.stamp(day(6)), pilot=True)]
        w.add(extra)
        store.append(os.path.join(w.out, review.FILE), [
            {"type": "review", "key": g["key"] + "|nba_ensemble", "prediction": g["key"], "forecaster": "nba_ensemble", "sport": "nba", "pilot": g["pilot"],
             "slot": g["slot"], "rules": "r", "side": "home", "pick": "H", "chance": .75, "objections": [{"code": "market", "material": True}]} for g in extra])
        w.week(after(58))
        ok("a trial or a late review is not counted, and not waited for", [v["until"][1] for v in w.lines() if v["id"].startswith("review|")] == ["00058"], w.lines())
    with world() as w:
        ok("with nothing finished the page says so", "No counted, finished picks yet." in verdicts.reviewer_page(w.out))


# ------------------------------------------------- 5. what must not have moved

def test_the_rules_are_untouched():
    """The reading rule changed. What is read did not."""
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ok("review.py is the file whose fingerprint is on every review already written",
       capture.digest(os.path.join(here, "experiment", "review.py")) == "b4379d979f7152e0")
    with open(os.path.join(here, "experiment", "PROTOCOL.md"), "rb") as fh:
        plan = fh.read()
    ok("the plan was added to and not edited", seasons.digest(plan[:7580]) == "91b31eb1b1f161f7", len(plan))


def test_the_job_refuses_an_edit():
    """The append-only guard, word for word from forward-test.yml on main, on a
    verdict that was changed and on one that was added."""
    guard = "git diff --staged --numstat -- 'live/*.jsonl' 'pilot/*.jsonl' | awk '$2 != 0 {bad=1} END {exit !bad}'"

    def git(d, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"] + list(args), cwd=d, check=True, capture_output=True)
    with tempfile.TemporaryDirectory() as d:
        git(d, "init", "-q")
        path = os.path.join(d, "live", verdicts.FILE)
        store.append(path, [{"id": "nba", "text": "one"}])
        git(d, "add", "-A")
        git(d, "commit", "-qm", "x")
        store.append(path, [{"id": "cfb", "text": "two"}])
        git(d, "add", "-A")
        ok("a new verdict is let through", subprocess.run(guard, shell=True, cwd=d).returncode == 1)
        for name, change in (("changed", lambda rows: [dict(rows[0], text="other"), rows[1]]), ("removed", lambda rows: rows[1:])):
            rewrite(path, change)
            git(d, "add", "-A")
            ok("a verdict that was {} is not".format(name), subprocess.run(guard, shell=True, cwd=d).returncode == 0)
            git(d, "reset", "-q", "--hard")


if __name__ == "__main__":
    for t in (test_read_once, test_it_waits_for_earlier_games, test_it_cannot_change_quietly, test_the_reviewer,
              test_the_rules_are_untouched, test_the_job_refuses_an_edit):
        section(t)
    print("{} checks pass, {} failed".format(passed, failed))
    sys.exit(1 if failed else 0)
