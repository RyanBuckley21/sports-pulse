"""A later grading run may add to a day and never undo it (backlog 78).

Run: python3 -m tools.verify.test_regrade   (from the repo root)

WHY. `latest_run_rows` lets the newest run with picks speak for a date, so the
last thing appended wins, better or worse. On 2026-07-28 and 09-22 a rainout put
one MLB game on two days' schedules, the second run of the morning read the next
day's store, and 17 settled picks were replaced by 24 UNRESOLVED ones. Every run
was green. Two rules in signal_report.main stop it, and both are tested here:

  * a store built after a day never grades that day (built_after);
  * a run that would take back what is on file is refused whole, and one that
    adds to it goes in (compare_runs).

THE CASE THAT SHAPED THE SECOND ONE is a feed that lists 2 of 6 finished games:
nothing is PENDING, so "nothing is pending, stop" would have kept the other four
out for good. Part 1 runs it both ways round.

EVERY GAME, CLUB, PRICE AND SCORE HERE IS MADE UP. The answers have to be known,
and no real row is needed: what is tested is what main() does with a run, not how
a feed behaves. Everything goes through main() from the HTTP reply down, with the
real NFL and MLB graders, a scratch directory and no network. The live data/
files are never opened.

Parts 10 to 14 come from the independent review of the first version (0ff6567), which
reproduced each of them: a lost season phase, a ledger that could not be read or
was half written, an override that changed nothing and said it had, two feeds that
disagree on a day, and a pick swapped behind a bad answer.

Checked by running this file against the code as it was at 5707ed5 and at 0ff6567:
the counts are in the pull request.
"""

import contextlib
import copy
import csv
import io
import json
import os
import re
import sys
import tempfile

import yaml

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _ROOT)

import signal_report as sr  # noqa: E402

checks = {"pass": 0, "fail": 0}
failures = []


def ok(name, cond, detail=""):
    if cond:
        checks["pass"] += 1
    else:
        checks["fail"] += 1
        failures.append(name + (": " + str(detail)[:300] if detail != "" else ""))


# ------------------------------------------------------------- a made-up league
DAY, NEXT = "2030-11-17", "2030-11-18"          # a Sunday, and the Monday after it
BEFORE = "2030-11-14"                             # the Thursday before it
BASE = yaml.safe_load(open(os.path.join(_ROOT, "config.yaml")))
REFUSED = getattr(sr, "EXIT_REFUSED", 3)
GAMES = range(1, 7)                               # six Sunday games; the home side is picked in each


def gid(n):
    return "2030_11_A{0}_H{0}".format(n)


def entry(n, built=DAY, **over):
    """One stored NFL game with a pick on its home side."""
    row = {"away": {"abbr": "A%d" % n}, "home": {"abbr": "H%d" % n}, "start": "Sun Nov 17 · 1:00 PM ET",
           "status": "Preview", "generated_at": BEFORE + "T10:00:00+00:00", "slate_date": built, "betting_signals": {},
           "standout": {"bet_type": "moneyline", "side": "H%d" % n, "score": 60 + n, "flags": []},
           "odds": {"home_ml": -140 - n, "away_ml": 120 + n, "captured_at": DAY + "T14:00:00Z"}}
    row.update(over)
    return row


def store(games=GAMES, built=DAY):
    return {gid(n): entry(n, built) for n in games}


def game(n, score=(17, 24), state="final", day=DAY):
    """ESPN's event for game n: away and home points, and where it stands."""
    status = {"final": ("STATUS_FINAL", True, "Final"), "playing": ("STATUS_IN_PROGRESS", False, "In Progress"),
              "off": ("STATUS_POSTPONED", False, "Postponed")}[state]
    return {"id": "9%d" % n, "date": day + "T18:00Z", "season": {"type": 2}, "competitions": [{
        "status": {"type": {"name": status[0], "completed": status[1], "description": status[2], "shortDetail": status[2]}},
        "competitors": [{"homeAway": "home", "score": str(score[1]), "team": {"abbreviation": "H%d" % n}},
                        {"homeAway": "away", "score": str(score[0]), "team": {"abbreviation": "A%d" % n}}]}]}


FULL = [game(n) for n in GAMES]
SCHEDULE = [{"season": "2030", "game_id": gid(n), "gameday": DAY if n < 7 else NEXT, "gametime": "13:00", "espn": "9%d" % n}
            for n in range(1, 10)]


class Reply:
    status_code = 200

    def __init__(self, payload):
        self.payload, self.text, self.headers = payload, payload, {}

    def raise_for_status(self):
        pass

    def json(self):
        return copy.deepcopy(self.payload)


def web(events, games=None):
    """A requests.Session that answers from what a case gives it."""
    text = io.StringIO()
    sheet = csv.DictWriter(text, ["season", "game_id", "gameday", "gametime", "espn"])
    sheet.writeheader()
    sheet.writerows(SCHEDULE)

    class Session:
        def get(self, url, params=None, timeout=None):
            if "statsapi" in url:
                return Reply({"dates": [{"date": DAY, "games": games or []}]})
            return Reply({"events": events}) if "scoreboard" in url else Reply(text.getvalue())
    return Session


CLOCK = iter("{}T{:02d}:{:02d}:00Z".format(NEXT, 10 + i // 60, i % 60) for i in range(600))


def lines_of(raw):
    out = []
    for line in raw.splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def grade(held, events=(), ledger=(), sport="nfl", games=None, argv=(), active=("nfl", "mlb"), at_rev=None, actions=False,
          raw=None, opener=None, beside=None):
    """One run of main() on a store, a feed and a ledger. Returns (exit code, all it
    printed, the rows it added, the ledger's rows after, Actions' output file).

    `raw` is the ledger as bytes, or False for no file at all. `opener` stands in for
    `open` inside signal_report. `beside` is the file a killed run left behind."""
    config = dict(copy.copy(BASE), active_game_sports=list(active))
    d, cwd, said = tempfile.mkdtemp(), os.getcwd(), io.StringIO()
    os.makedirs(os.path.join(d, "data"))
    json.dump({sport: held}, open(os.path.join(d, sr.STORE_PATH), "w"))
    before = raw or b"" if raw is not None else "".join(json.dumps(r, sort_keys=True) + "\n" for r in ledger).encode()
    path = os.path.join(d, sr.LEDGER_PATH)
    if raw is not False:
        with open(path, "wb") as f:
            f.write(before)
    if beside is not None:
        with open(path + ".writing", "w") as f:
            f.write(beside)
    real = sr.load_config, sr._now_iso, sr.requests.Session, sr.load_store, dict(os.environ)
    sr.load_config, sr._now_iso, sr.requests.Session = (lambda *a: copy.copy(config)), (lambda: next(CLOCK)), web(list(events), games)
    # render keeps the stdout it was defined with, so redirecting does not reach it.
    defaults = sr.render.__defaults__
    sr.render.__defaults__ = tuple(said if v is sys.__stdout__ or v is sys.stdout else v for v in defaults)
    if at_rev is not None:
        sr.load_store = lambda path, rev=None: copy.deepcopy({sport: at_rev if rev else held})
    os.environ.pop("GITHUB_ACTIONS", None)
    os.environ.pop("GITHUB_OUTPUT", None)
    if actions:
        os.environ.update(GITHUB_ACTIONS="true", GITHUB_OUTPUT=os.path.join(d, "out"))
    os.chdir(d)
    if opener:
        sr.open = opener
    try:
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            code = sr.main(["--sport", sport, "--date", DAY] + list(argv))
    except SystemExit as e:
        code = e.code
    except (Exception, KeyboardInterrupt) as e:  # noqa: BLE001 -- a crash is a wrong exit code, not the end of the suite
        code = repr(e)
    finally:
        if opener:
            del sr.open
        os.chdir(cwd)
        sr.render.__defaults__ = defaults
        sr.load_config, sr._now_iso, sr.requests.Session, sr.load_store = real[:4]
        os.environ.clear()
        os.environ.update(real[4])
    after = b""
    if os.path.exists(path):
        with open(path, "rb") as f:
            after = f.read()
    ok("every byte already on file is untouched", after.startswith(before), argv)
    left = path + ".writing"
    ok("  and no half-written file is left", (open(left).read() if os.path.exists(left) else None) == beside, argv)
    rows, added = lines_of(after), lines_of(after[len(before):])
    out = open(os.path.join(d, "out")).read() if os.path.exists(os.path.join(d, "out")) else ""
    return code, said.getvalue(), added, rows, out


def view(rows, sport="nfl"):
    """{verdict: how many} for the run that speaks for the day."""
    out = {}
    for r in sr.latest_run_rows(rows).get((DAY, sport), []):
        out[r.get("verdict") or r["status"]] = out.get(r.get("verdict") or r["status"], 0) + 1
    return out


def refused(name, got, want):
    """The run wrote nothing, said so, and the day still reads `want`."""
    code, said, added, rows, _ = got
    ok(name + ": refused, and nothing is written", (code, added) == (REFUSED, []), (code, len(added)))
    ok("  and the day still reads the same", view(rows) == want, view(rows))
    ok("  and it says REFUSED", "REFUSED" in said, said[-200:])


# ------------------------------------------ 1. a short answer, both ways round
# The store is FROZEN (its league's builder failed), so the same day is read again.
code, said, _, six, _ = grade(store(), FULL)
ok("six finished games: six results", (code, view(six)) == (sr.EXIT_OK, {"HIT": 6}), (code, view(six)))

code, said, _, two, _ = grade(store(), FULL[:2])
ok("the feed lists two of the six: two results, and nothing PENDING", (code, view(two)) == (sr.EXIT_OK, {"HIT": 2}), view(two))
code, said, added, rows, _ = grade(store(), FULL, two)
ok("  then the full answer: all six are recorded", (code, view(rows)) == (sr.EXIT_OK, {"HIT": 6}), (code, view(rows)))
ok("  as one whole run, not four rows added to two", len(added) == 6 and len({r["run_id"] for r in added}) == 1, len(added))
ok("  and it says which run it took over from", two[0]["run_id"] in said, said[:200])

refused("six results, then two of the six", grade(store(), FULL[:2], six), {"HIT": 6})
refused("six results, then none of the games but one with no pick",
        grade(dict(store(), **{gid(6): entry(6, standout=None)}), [FULL[5]], six), {"HIT": 6})
refused("six results, then three of them still being played",
        grade(store(), [game(n, state="playing" if n < 4 else "final") for n in GAMES], six), {"HIT": 6})
refused("a result, then the game called off", grade(store(), [game(1, state="off")] + FULL[1:], six), {"HIT": 6})
mixed = grade(store(), FULL[1:], two)
refused("four new results and one gone: no best-of-both day is made", mixed, {"HIT": 2})
ok("  and only the lost one is named", "A1 @ H1" in mixed[1] and "A2 @ H2 (H2) is" not in mixed[1], mixed[1][-400:])

for text, score, verdict in (("a loss", (30, 3), "MISS"), ("a tie", (20, 20), "PUSH")):
    _, _, _, one, _ = grade(store([1]), [game(1, score)])
    ok("{} is a {}".format(text, verdict), view(one) == {verdict: 1}, view(one))
    refused("  and it is kept as a win would be", grade(store([1]), [game(1, score, "playing")], one), {verdict: 1})

# ------------------------------------------------------------- 2. picks waiting
code, said, _, waiting, _ = grade(store(), [game(n, state="playing" if n < 3 else "final") for n in GAMES])
ok("two games still on: PENDING, and the run says so", (code, view(waiting)) == (sr.EXIT_PENDING, {"PENDING": 2, "HIT": 4}), (code, view(waiting)))
code, said, _, rows, _ = grade(store(), [game(1, (30, 3))] + FULL[1:], waiting)
ok("  once they finish, they are recorded, win or lose", view(rows) == {"HIT": 5, "MISS": 1}, view(rows))
refused("  a waiting pick that is not in the next answer", grade(store(), FULL[1:], waiting), {"PENDING": 2, "HIT": 4})
code, said, added, rows, _ = grade(store(), [game(n, state="playing" if n < 3 else "final") for n in GAMES], waiting)
ok("  still on: nothing to write, and still says it is waiting", (code, added) == (sr.EXIT_PENDING, []), (code, len(added)))

# ----------------------------------------------------------- 3. nothing new
code, said, added, rows, _ = grade(store(), FULL, six)
ok("the same answer again: clean, and nothing is written", (code, added) == (sr.EXIT_OK, []), (code, len(added)))
ok("  and it says why", "already says this" in said, said[-300:])
none = {gid(n): entry(n, standout=None) for n in GAMES}
code, said, _, gap, _ = grade(none, FULL)
ok("a day with no pick over the bar is written down", [r["status"] for r in gap] == ["no_picks"], gap)
code, said, added, _, _ = grade(none, FULL, gap)
ok("  once", (code, added) == (sr.EXIT_OK, []), (code, added))
code, said, _, rows, _ = grade(store(), FULL, gap)
ok("  and picks found later still take its place", view(rows) == {"HIT": 6}, view(rows))

# ------------------------------------------------- 4. the same pick, or another
for what, over in (("the side", {"standout": {"bet_type": "moneyline", "side": "A1", "score": 61, "flags": []}}),
                   ("the market", {"standout": {"bet_type": "spread", "side": "H1", "score": 61, "flags": []}}),
                   ("the Signal Score", {"standout": {"bet_type": "moneyline", "side": "H1", "score": 80, "flags": []}}),
                   ("the estimate", {"standout": {"bet_type": "moneyline", "side": "H1", "score": 61, "point": 9, "flags": []}}),
                   ("the price", {"odds": {"home_ml": -400, "away_ml": 121, "captured_at": DAY + "T14:00:00Z"}}),
                   ("the other side's price", {"odds": {"home_ml": -141, "away_ml": 300, "captured_at": DAY + "T14:00:00Z"}}),
                   ("the clubs", {"away": {"abbr": "Z9"}})):
    refused("another store with {} changed".format(what), grade(dict(store(), **{gid(1): entry(1, **over)}), FULL, six), {"HIT": 6})
old = [{k: v for k, v in r.items() if k not in ("odds", "price", "clv_first", "season_phase")} for r in two]
code, said, _, rows, _ = grade(store(), FULL, old)
ok("a row from before prices were kept is not held to a price it never had", view(rows) == {"HIT": 6}, (code, said[-200:]))

# ----------------------------------------------------- 5. corrections, by hand and not
code, said, _, rows, _ = grade(store(), [game(1, (27, 24))] + FULL[1:], six)
ok("a corrected score changes a result by itself", (code, view(rows)) == (sr.EXIT_OK, {"HIT": 5, "MISS": 1}), (code, view(rows)))
ok("  and the run says which", "A1 @ H1 (H1): HIT to MISS" in said, said[:300])
code, said, added, rows, _ = grade(store(), [game(1, (16, 24))] + FULL[1:], six)
ok("a corrected score that changes no result is still written: the facts are kept", len(added) == 6 and view(rows) == {"HIT": 6}, len(added))

adapter, real_grade = sr.SPORT_ADAPTERS["nfl"], sr.SPORT_ADAPTERS["nfl"]["grade"]
adapter["grade"] = lambda pick, event, assume: ("another rule", "MISS", "outcome")
try:
    refused("a new grading rule on the same scores", grade(store(), FULL, six), {"HIT": 6})
    code, said, added, rows, _ = grade(store(), FULL, six, argv=["--supersede", "the owner changed the rule"])
finally:
    adapter["grade"] = real_grade
ok("  a person can record it", (code, view(rows)) == (sr.EXIT_OK, {"MISS": 6}), (code, view(rows)))
ok("  and every row says what it replaced and why",
   {r.get("note") for r in added} == {"supersedes {}: the owner changed the rule".format(six[0]["run_id"])}, added[:1])
code, said, added, _, _ = grade(store(), FULL, six, argv=["--supersede", " "])
ok("  but not without a reason", (code, added) == (sr.EXIT_USAGE, []), (code, len(added)))
code, said, added, rows, _ = grade(store(), FULL, two, argv=["--supersede", "not needed"])
ok("  and a run that only adds carries no note", len(added) == 6 and not any("note" in r for r in added), added[:1])

# ------------------------------------------------- 6. a game that moves to another day
code, said, _, off, _ = grade(store(), [game(1, state="off")] + [game(2, state="playing")] + FULL[2:])
ok("one called off, one still on", view(off) == {"POSTPONED": 1, "PENDING": 1, "HIT": 4}, view(off))
code, said, _, rows, _ = grade(store(), [game(1, state="playing", day=NEXT)] + FULL[1:], off)
ok("  ESPN gives it a new day: the others finish and it leaves this one", (code, view(rows)) == (sr.EXIT_OK, {"HIT": 5}), (code, view(rows)))
code, said, _, rows, _ = grade(store(), FULL, off)
ok("  or it is played after all", view(rows) == {"HIT": 6}, view(rows))

# --------------------------------------------- 7. the normal day: the store rolls
# The job builds today's store straight after grading, so a later run finds none of
# yesterday's games. A short FIRST answer is then only put right by hand.
ahead = {gid(n): entry(n, NEXT) for n in (7, 8, 9)}
code, said, added, _, _ = grade(ahead, FULL, two)
ok("the store has moved on: clean, and nothing is written", (code, added) == (sr.EXIT_OK, []), (code, len(added)))
code, said, _, rows, _ = grade(ahead, FULL, two, argv=["--rev", "abc1234"], at_rev=store())
ok("  a hand re-grade from the day's own store brings back the other four", (code, view(rows)) == (sr.EXIT_OK, {"HIT": 6}), (code, view(rows)))
refused("  a hand re-grade that reads a short answer is held to the same rule",
        grade(ahead, FULL[:2], six, argv=["--rev", "abc1234"], at_rev=store()), {"HIT": 6})

# ------------------------------------------------ 8. a store built after the day
code, said, _, rows, _ = grade(store(built=BEFORE), FULL)
ok("Thursday's store grades Sunday: its week was built before those games", (code, view(rows)) == (sr.EXIT_OK, {"HIT": 6}), (code, view(rows)))
code, said, added, _, _ = grade(store(built=NEXT), FULL)
ok("Monday's store never grades Sunday, whatever it shares with it: a gap, said out loud",
   (code, [r["status"] for r in added]) == (sr.EXIT_USAGE, ["no_store"]), (code, view(added)))
code, said, added, _, _ = grade(store(built=NEXT), FULL, six)
ok("  and with the day already graded there is nothing to do", (code, added) == (sr.EXIT_OK, []), (code, view(added)))
code, said, added, _, _ = grade(store(built=NEXT), FULL, argv=["--no-record"])
ok("  a look at it is told it does not cover the day", (code, added) == (sr.EXIT_USAGE, []) and "covers " + NEXT in said, (code, said[-200:]))
code, said, added, _, _ = grade(ahead, FULL, six, argv=["--rev", "abc1234", "--supersede", "wrong commit"], at_rev=store(built=NEXT))
ok("  and no reason given by hand lets it in", (code, added) == (REFUSED, []) and "NOT SUPERSEDED" in said, (code, view(added)))
code, said, added, _, _ = grade(dict(store([1, 2]), **{gid(3): entry(3, NEXT)}), FULL)
ok("a store with rows from both days gives only the earlier build's picks", view(added) == {"HIT": 2}, view(added))

# MLB: ONE RAINOUT, TWO DAYS. The shape of 2026-07-28 and 09-22 with made-up games:
# StatsAPI lists game 5 on the day it was called off and on the day it is played.


def ball(pk, state="F"):
    status = {"codedGameState": state, "detailedState": "Final" if state == "F" else "Postponed", "reason": "Rain"}
    return {"gamePk": pk, "gameType": "R", "gameNumber": 1, "status": status, "linescore": {"innings": []},
            "teams": {"away": {"score": 2 if state == "F" else None}, "home": {"score": 5 if state == "F" else None}}}


def park(pks, built=DAY, text=DAY):
    return {str(pk): {"away": {"abbr": "A%d" % pk}, "home": {"abbr": "H%d" % pk}, "start": "7:10 PM ET", "status": "Preview",
                      "generated_at": text + "T14:00:00+00:00", "slate_date": built, "betting_signals": {},
                      "standout": {"bet_type": "moneyline", "side": "H%d" % pk, "score": 50 + pk, "flags": []}} for pk in pks}


def undated(rows):
    return {pk: {k: v for k, v in row.items() if k != "slate_date"} for pk, row in rows.items()}


SLATE = [ball(1), ball(2), ball(3), ball(4), ball(5, "D")]
code, said, _, mlb, _ = grade(park([1, 2, 3, 4, 5]), sport="mlb", games=SLATE)
ok("MLB: four results and a rainout", view(mlb, "mlb") == {"HIT": 4, "POSTPONED": 1}, view(mlb, "mlb"))
tomorrow = dict(park([6, 7, 8], NEXT, NEXT), **park([5], NEXT))         # game 5 keeps the old text stamp
code, said, added, rows, _ = grade(tomorrow, ledger=mlb, sport="mlb", games=SLATE)
ok("  the next day's store shares the rainout: it grades nothing here", (code, added) == (sr.EXIT_OK, []), (code, view(added, "mlb")))
ok("  and the four results still speak for the day", view(rows, "mlb") == {"HIT": 4, "POSTPONED": 1}, view(rows, "mlb"))
code, said, added, rows, _ = grade(undated(tomorrow), ledger=mlb, sport="mlb", games=SLATE)
ok("  the same store with no build day (as on 07-28): refused by what it would undo", (code, added) == (REFUSED, []), (code, view(added, "mlb")))
ok("  and generated_at is not taken for the build day: it says it cannot tell", "do not say which day they were built" in " ".join(said.split()), said[:300])
code, said, added, _, _ = grade(undated(park([1, 2, 3, 4, 5], text=NEXT)), sport="mlb", games=SLATE)
ok("  an old store with a late text stamp still grades its own day", view(added, "mlb") == {"HIT": 4, "POSTPONED": 1}, view(added, "mlb"))
code, said, added, rows, _ = grade(park([1, 2, 3, 4, 5]), ledger=mlb, sport="mlb", games=SLATE[:2] + [SLATE[4]])
ok("  a short answer from StatsAPI is refused too (its missing games read UNRESOLVED)", (code, added) == (REFUSED, []), (code, view(added, "mlb")))
_, _, _, late, _ = grade(park([1, 2]), sport="mlb", games=[dict(ball(1), status={"codedGameState": "I", "detailedState": "In Progress"}), ball(2)])
ok("  one of two still on", view(late, "mlb") == {"PENDING": 1, "HIT": 1}, view(late, "mlb"))
code, said, added, rows, _ = grade(park([1, 2]), ledger=late, sport="mlb", games=[ball(2)])
ok("  and it may not go from waiting to UNRESOLVED because an answer left it out", (code, added) == (REFUSED, []), (code, view(added, "mlb")))
code, said, added, _, _ = grade(park([1, 2, 3, 4, 5]), ledger=mlb[:1], sport="mlb", games=SLATE[:2], active=["nfl"])
ok("  and a stood-down league whose store covers a graded day is still left alone", (code, added) == (sr.EXIT_OK, []), (code, len(added)))

# NFL: AN ANSWER FOR ANOTHER DAY IS A FAILED FETCH. No row, so the next run tries again.
for text, events in (("next week's games", [game(n, day="2030-11-24") for n in GAMES]), ("nothing at all", [])):
    code, said, added, _, _ = grade(store(), events)
    ok("NFL: ESPN answers with {}: an error, and nothing is written".format(text), (code, added) == (sr.EXIT_USAGE, []), (code, view(added)))
code, said, added, _, _ = grade(store(), [game(n, day=NEXT) for n in (1, 2)] + FULL[2:])
ok("  two games it puts on Monday are not graded on Sunday", view(added) == {"HIT": 4}, view(added))

# ------------------------------------------------------- 9. where a refusal shows
code, said, added, _, out = grade(store(), FULL[:2], six, actions=True)
ok("in Actions a refusal is an error on the run's page", "::error title=Grading run refused::nfl " + DAY in said, said[-300:])
ok("  on one line", len([line for line in said.splitlines() if line.startswith("::error")]) == 1)
ok("  and an output the workflow can read", out == "refused=true\n", out)
for name, events, had in (("a normal run", FULL, []), ("a run that adds", FULL, two), ("a run with nothing new", FULL, six)):
    code, said, _, _, out = grade(store(), events, had, actions=True)
    ok("  {} sets neither".format(name), "::error" not in said and out == "", (said[:200], out))

# ------------------------------------------------ 10. regular season or playoffs


def phased(events, kind):
    """The events with ESPN's `season.type`: 2 regular, 3 playoffs, None left out."""
    return [{k: v for k, v in dict(e, season={"type": kind}).items() if k != "season" or kind} for e in events]


def counted(rows, phase):
    r = sr.ledger_totals([x for x in rows if x["sport"] == "nfl"], phase)[0]["outcome"]
    return r["HIT"], r["MISS"], r["PUSH"]


WAITING = [game(1, state="playing")] + FULL[1:]
_, _, _, playoffs, _ = grade(store(), phased(WAITING, 3))
ok("five playoff results and one still on", (counted(playoffs, "postseason"), counted(playoffs, "regular")) == ((5, 0, 0), (0, 0, 0)))
got = grade(store(), phased(FULL, None), playoffs)
refused("the next answer has no season type", got, {"HIT": 5, "PENDING": 1})
ok("  none of them became regular season", counted(got[3], "regular") == (0, 0, 0), counted(got[3], "regular"))
ok("  and it names the reason", "season phase (postseason to unknown)" in got[1], got[1][-400:])
refused("the next answer calls them regular season", grade(store(), phased(FULL, 2), playoffs), {"HIT": 5, "PENDING": 1})
code, said, _, rows, _ = grade(store(), phased(FULL, 3), playoffs)
ok("the next answer agrees: all six are playoff results", (code, counted(rows, "postseason")) == (sr.EXIT_OK, (6, 0, 0)), (code, view(rows)))

for kind in (None, 9):
    code, said, added, odd, _ = grade(store(), phased(FULL, kind), actions=True)
    ok("a first answer with season type {}: the results are kept".format(kind), (code, view(odd)) == (sr.EXIT_OK, {"HIT": 6}), (code, view(odd)))
    ok("  and not as regular season", counted(odd, "regular") == (0, 0, 0), counted(odd, "regular"))
    ok("  said out loud, and on their own line of the report", "::warning title=Season phase unknown::" in said and "Phase unknown:" in said, said[-300:])
code, said, added, rows, _ = grade(store(), phased(FULL, 3), odd)
ok("  a later answer that knows says so", (len(added), counted(rows, "postseason")) == (6, (6, 0, 0)), (code, len(added)))
code, said, added, rows, _ = grade(store(), phased(FULL, None), odd)
ok("  and one that still does not is nothing new", (code, added) == (sr.EXIT_OK, []), (code, len(added)))
untagged = [{k: v for k, v in r.items() if k != "season_phase"} for r in six]
code, said, added, rows, _ = grade(store(), FULL, untagged)
ok("rows from before the field read as regular, and still agree with a regular answer", (code, added) == (sr.EXIT_OK, []), (code, len(added)))
refused("  and do not become playoff results", grade(store(), phased(FULL, 3), untagged), {"HIT": 6})

# --------------------------------------------------- 11. the ledger under the run
SIX = "".join(json.dumps(r, sort_keys=True) + "\n" for r in six).encode()


def denied(path, mode="r", *rest, **kw):
    if str(path).endswith(sr.LEDGER_PATH) and "r" in mode:
        raise PermissionError(13, "made up")
    return open(path, mode, *rest, **kw)


got = grade(store(), FULL[:2], six, opener=denied, actions=True)
refused("a ledger that is there and cannot be read is not an empty one", got, {"HIT": 6})
ok("  and the job goes red for it", got[4] == "refused=true\n" and "::error title=Grading run refused::" in got[1], got[1][-300:])
refused("  nor when the answer is good", grade(store(), FULL, six, opener=denied), {"HIT": 6})
refused("  nor for a gap", grade(store(built=NEXT), FULL, six, opener=denied), {"HIT": 6})


def once(path, mode="r", *rest, **kw):
    if str(path).endswith(sr.LEDGER_PATH) and "r" in mode and not tried:
        tried.append(path)
        raise OSError(5, "made up")
    return open(path, mode, *rest, **kw)


tried = []
refused("  nor when only the first look at it failed, and it could be written", grade(store(), FULL[:2], six, opener=once), {"HIT": 6})
ok("    (it did fail once)", len(tried) == 1, tried)
code, said, added, _, _ = grade(store(), FULL, six, argv=["--no-record"], opener=denied)
ok("  a look still works, and says the record cannot be shown", (code, added) == (sr.EXIT_OK, []) and "showing no record" in said, (code, said[:200]))
code, said, _, rows, _ = grade(store(), FULL, raw=False)
ok("no ledger yet is a first run, not a fault", (code, view(rows)) == (sr.EXIT_OK, {"HIT": 6}), (code, view(rows)))


class Failing:
    """A file that takes part of what it is given and then fails, as a full disk does."""

    def __init__(self, f, at):
        self.f, self.at, self.n = f, at, 0

    def write(self, data):
        self.n += 1
        if self.at == "a third write" and self.n < 3:
            return self.f.write(data)
        if self.at == "flush":
            return self.f.write(data)
        self.f.write(data[:len(data) * 2 // 3])
        self.f.flush()
        raise OSError(28, "No space left on device (made up)")

    def flush(self):
        if self.at == "flush":
            raise OSError(5, "made up")
        self.f.flush()

    def __getattr__(self, name):
        return getattr(self.f, name)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.f.close()


def failing(at):
    def fake(path, mode="r", *rest, **kw):
        f = open(path, mode, *rest, **kw)
        return Failing(f, at) if sr.LEDGER_PATH in str(path) and set(mode) & set("awx+") else f
    return fake


CORRECTED = [game(1, (27, 24))] + FULL[1:]
for at in ("the first write", "flush"):
    got = grade(store(), CORRECTED, six, opener=failing(at), actions=True)
    refused("a good correction, and the disk fails at {}".format(at), got, {"HIT": 6})
    ok("  it does not claim to speak for the day", "now speaks for" not in got[1], got[1][:300])
    ok("  and the job goes red", got[4] == "refused=true\n", got[4])
got = grade(store(), CORRECTED, six, opener=failing("a third write"))
ok("a disk that would fail on a third row: the whole run or none of it",
   view(got[3]) in ({"HIT": 6}, {"HIT": 5, "MISS": 1}) and (got[0] == sr.EXIT_OK) == (len(got[2]) == 6), (got[0], view(got[3])))
for name in ("fsync", "replace"):
    real_os, seen = getattr(os, name), []

    def boom(*a, **kw):
        seen.append(name)
        raise OSError(5, "made up")
    setattr(os, name, boom)
    try:
        got = grade(store(), CORRECTED, six)
    finally:
        setattr(os, name, real_os)
    refused("  or at {}".format(name), got, {"HIT": 6})
    ok("    (that step was reached)", seen == [name], seen)
real_os = os.fsync


def stopped(*a):
    raise KeyboardInterrupt


os.fsync = stopped
try:
    got = grade(store(), CORRECTED, six)
finally:
    os.fsync = real_os
ok("a run stopped by hand while it writes leaves the ledger, and nothing beside it", (got[0], got[2]) == ("KeyboardInterrupt()", []), got[0])
got = grade(store(built=NEXT), FULL, opener=failing("the first write"))
ok("a gap that cannot be written is refused too, not reported as recorded", (got[0], got[2]) == (REFUSED, []), (got[0], got[2]))
refused("another run is writing, or was killed while it did", grade(store(), CORRECTED, six, beside="half"), {"HIT": 6})

code, said, added, rows, _ = grade(store(), CORRECTED, raw=SIX[:-1])
ok("a last line with no end does not swallow the first new row", (code, len(added), view(rows)) == (sr.EXIT_OK, 6, {"HIT": 5, "MISS": 1}), (code, len(added), view(rows)))

# A damaged line. The day it could belong to waits; every other day goes on, and so
# does everything that only reads.
row = json.dumps(dict(six[0], date="2030-11-10"), sort_keys=True).encode()
for text, line, stops in (("names another day", row[:-9], False), ("has a bad byte and names another day", row.replace(b"H6", b"\xff6"), False),
                          ("names this day", SIX.splitlines()[0][:-9], True), ("names no day", b'{"away": "A1", "ba', True),
                          ("is a merge marker", b"<<<<<<< HEAD", True), ("is a row with no date", b'{"away": "A1"}', True)):
    raw = line + b"\n" + SIX
    got = grade(store(), CORRECTED, raw=raw)
    if stops:
        refused("a damaged line that {}".format(text), got, {"HIT": 6})
        ok("  and says which line, and what to do", "line 1 of" in got[1] and "git history" in got[1], got[1][-400:])
    else:
        ok("a damaged line that {}: this day is graded".format(text), (got[0], view(got[3])) == (sr.EXIT_OK, {"HIT": 5, "MISS": 1}), (got[0], view(got[3])))
        ok("  and the line is still warned about", "unreadable line" in got[1], got[1][:200])
    code, said, added, _, _ = grade(store(), FULL, raw=raw, argv=["--no-record"])
    ok("  a report that only reads still works", code == sr.EXIT_OK and "Outcome-graded 6-0" in said, (code, said[-300:]))

# ------------------------------------------------- 12. an override that would do nothing
got = grade(none, FULL, six, argv=["--supersede", "made up"])
refused("--supersede with no picks: the reader would still take the six", got, {"HIT": 6})
ok("  it says why", "no picks" in got[1] and "now speaks for" not in got[1], got[1][-400:])
code, said, added, rows, _ = grade(none, FULL, gap, argv=["--supersede", "made up"])
ok("  over a day with no picks either, nothing is new", (code, added) == (sr.EXIT_OK, []), (code, added))
real_clock = CLOCK
for text, early in (("the same second", six[0]["run_id"]), ("a clock that is behind", "2030-11-18T01:00:00Z")):
    CLOCK = iter([early] * 9)
    got = grade(store(), CORRECTED, six)
    refused("a run at {}: the reader would count both, or neither".format(text), got, {"HIT": 6})
    ok("  it says so", "is not later than" in got[1], got[1][-300:])
CLOCK = real_clock
got = grade(store(), FULL[:2], six, argv=["--supersede", "four were called off"])
ok("--supersede with picks still works", (got[0], view(got[3])) == (sr.EXIT_OK, {"HIT": 2}) and "now speaks for" in got[1], (got[0], view(got[3])))
ok("  and the reason is on each row", all("four were called off" in r.get("note", "") for r in got[2]))
got = grade(store(), CORRECTED, six, argv=["--supersede", "not needed"])
ok("  where it was not needed, the run says the reason is not kept", got[0] == sr.EXIT_OK and "was not needed" in got[1], got[1][:300])
for argv in (["--no-record"], ["--all-markets"], ["--min-score", "10"]):
    got = grade(store(), FULL[:2], six, argv=["--supersede", "made up"] + argv)
    ok("--supersede with {} is a contradiction".format(argv[0]), (got[0], got[2]) == (sr.EXIT_USAGE, []), (got[0], len(got[2])))
got = grade(ahead, FULL, six, argv=["--supersede", "made up"])
ok("--supersede on a store that does not cover the day: not done, and not exit 0", (got[0], got[2]) == (REFUSED, []), (got[0], len(got[2])))

# --------------------------------------------------- 13. two feeds, two days for one game
# nflverse has games 1 to 6 on Sunday and game 7 on Monday.
seven = {gid(7): entry(7)}
got = grade(seven, [game(7)])
ok("ESPN's Sunday is game 7 and none of the six: not a short answer, an error", (got[0], got[2]) == (sr.EXIT_USAGE, []), (got[0], view(got[2])))
got = grade(dict(store([1, 2]), **seven), [game(1), game(7)])
ok("  with one of the six beside it, both are graded on ESPN's day", view(got[3]) == {"HIT": 2}, view(got[3]))
ok("  counted against the six that were due, and the seventh named apart",
   "has 1 of the 6 games" in got[1] and "does not: {} (nflverse: {})".format(gid(7), NEXT) in got[1], got[1][:500])

# ------------------------------------------- 14. a pick swapped behind a bad answer
# College's grader: ESPN's own ids are the store's, and a level score is a bad feed.


def college(events, ledger=(), side="H1", keep=(1, 2)):
    held = {"9%d" % n: entry(n) for n in keep}
    if 1 in keep:
        held["91"]["standout"]["side"] = side
    return grade(held, events, ledger, sport="cfb", active=("cfb",))


def sides(rows):
    return {r.get("gamePk"): (r.get("side"), r.get("verdict")) for r in sr.latest_run_rows(rows).get((DAY, "cfb"), [])}


on = college([game(1, state="playing"), game(2)])[3]
got = college([game(1, (7, 7)), game(2)], on)
level = got[3]
ok("college: a pick waits, then its game ends 7-7: UNRESOLVED, with the score", sides(level).get("91") == ("H1", "UNRESOLVED")
   and [r["observed"]["home_score"] for r in got[2] if r["gamePk"] == "91"] == [7], sides(level))
got = college([game(1), game(2)], level, side="A1")
ok("  the score is put right and the pick is now the other side: refused", (got[0], sides(got[3]).get("91")) == (REFUSED, ("H1", "UNRESOLVED")), (got[0], sides(got[3])))
got = college([game(1), game(2)], level)
ok("  the score is put right on the same pick: a result", (got[0], sides(got[3]).get("91")) == (sr.EXIT_OK, ("H1", "HIT")), (got[0], sides(got[3])))
got = college([game(2)], level)
ok("  the game is missing from the next answer: refused, it was played", (got[0], got[2]) == (REFUSED, []), (got[0], sides(got[3])))
got = college([game(1, state="playing"), game(2)], level)
ok("  or it is still on after all", sides(got[3]).get("91") == ("H1", "PENDING"), sides(got[3]))
away = college([game(1, state="off"), game(2)], on)[3]
got = college([game(1), game(2)], away, side="A1")
ok("college: called off, then played with the other side picked: refused", (got[0], got[2]) == (REFUSED, []), (got[0], sides(got[3])))
got = college([game(1), game(2)], away)
ok("  and on the same pick, a result", sides(got[3]).get("91") == ("H1", "HIT"), sides(got[3]))
# Gone from the day and back: the run on file has no such pick, the ones before it do.
_, _, _, left, _ = grade(store(), [game(1, state="playing", day=NEXT)] + FULL[1:], off)
ok("a called-off game leaves the day", view(left) == {"HIT": 5}, view(left))
swapped = dict(store(), **{gid(1): entry(1, standout={"bet_type": "moneyline", "side": "A1", "score": 61, "flags": []})})
refused("  and comes back with the other side picked", grade(swapped, FULL, left), {"HIT": 5})
code, said, _, rows, _ = grade(store(), FULL, left)
ok("  or as the pick it was: recorded", (code, view(rows)) == (sr.EXIT_OK, {"HIT": 6}), (code, view(rows)))

# "Final" and "Final/OT" are one score.
worded = copy.deepcopy(FULL)
for e in worded:
    e["competitions"][0]["status"]["type"]["description"] = "Final/OT"
code, said, added, _, _ = grade(store(), worded, six)
ok("a reworded status is not a corrected score", (code, added) == (sr.EXIT_OK, []), (code, len(added)))
for text, answer in (("a new verdict", ("another rule", "MISS", "outcome")), ("the same verdict against an estimate", ("another rule", "HIT", "estimate"))):
    adapter["grade"] = lambda pick, event, assume: answer
    try:
        refused("  and does not let a new rule in: {}".format(text), grade(store(), worded, six), {"HIT": 6})
    finally:
        adapter["grade"] = real_grade
refused("another store with the flags changed", grade(dict(store(), **{gid(1): entry(1, standout={
    "bet_type": "moneyline", "side": "H1", "score": 61, "flags": ["home_qb_out"]})}), FULL, six), {"HIT": 6})

# --------------------------------------------------------------- the workflow
STEPS = yaml.safe_load(open(os.path.join(_ROOT, ".github", "workflows", "daily-stats-and-grade.yml")))["jobs"]["grade-and-regenerate"]["steps"]
graders = [s for s in STEPS if re.search(r"python3 signal_report\.py", s.get("run") or "") and s.get("id", "").startswith("grade_")]
last = [i for i, s in enumerate(STEPS) if "outputs.refused" in str(s.get("if"))]
ok("the workflow has one step that turns a refusal into a red job", len(last) == 1, last)
if last:
    step = STEPS[last[0]]
    ok("  it reads every grading step", len(graders) == 5 and all("steps.{}.outputs.refused".format(s["id"]) in step["if"] for s in graders), step["if"])
    ok("  runs though the strict one failed, and fails", "!cancelled()" in step["if"] and step["run"].strip().endswith("exit 1") and not step.get("continue-on-error"))
    ok("  and comes after everything that does work",
       all(i < last[0] for i, s in enumerate(STEPS) if re.search(r"python3 .*\.py|git push|gh api", s.get("run") or "")), last)
ok("  the four lenient steps stay lenient, and MLB's strict",
   {s["id"]: bool(s.get("continue-on-error")) for s in graders} == {
       "grade_picks": False, "grade_picks_epl": True, "grade_picks_cfb": True, "grade_picks_nba": True, "grade_picks_nfl": True})

print("regrade: {} checks pass".format(checks["pass"]) if not checks["fail"]
      else "regrade: {} PASS, {} FAIL".format(checks["pass"], checks["fail"]))
for f in failures:
    print("  FAIL " + f)
sys.exit(1 if checks["fail"] else 0)
