"""The slate-date boundary, and the two failures that came from getting it wrong.

WHAT HAPPENED, because these tests only make sense against it. generate_insights
stamped the games store with `generated_at.date()` -- a UTC date -- while
signal_report graded `yesterday` in US/Eastern. Those agree for any run between
about 04:00 and 23:59 UTC, which the workflow's 13:40/15:40 crons comfortably
were. Then GitHub began firing them nine to eleven hours late:

  run 62  2026-08-27 23:02Z  = 19:02 ET on the 27th  -> yesterday = 08-26  graded
  run 63  2026-08-28 00:34Z  = 20:34 ET on the 27th  -> yesterday = 08-26  again
  run 64  2026-08-28 23:11Z  = 19:11 ET on the 28th  -> yesterday = 08-27  GONE

Both runs of that cycle asked about the same day, so nothing ever asked about
2026-08-27 -- and run 63 rolled the store forward to a UTC date of 08-28,
taking the 27th's pre-game snapshot with it. Two days of MLB picks went
ungraded and were recorded as `no_store`.

Nothing threw. Every run exited the way it was designed to. That is why this is
measured here rather than reasoned about.

THREE GROUPS:

  slate_clock -- one definition of the boundary, pinned at the exact hours that
  broke. Eastern is not a preference: a 10pm ET game on the 28th is on the
  28th's slate and MLB's API returns it under date=2026-08-28, so a UTC date
  names the wrong slate for every late-evening run.

  slate_date -- the store now says which build it is from. `generated_at` could
  not answer that: it is carried forward per row, so on EPL's three-day and
  CFB's seven-day windows a fixture first seen on the 27th reports the 27th
  forever. Both readers (signal_report's diagnostic, generate_insights' overwrite
  guard) prefer the new field and fall back for old rows.

  empty slate -- a league that did not play is not a gap. That branch used to
  die and write a `no_store` row; on the real 08-26..28 window it wrote three
  for CFB and two for EPL on dates neither league had a fixture.

  overnight hold (2026-12-12) -- nothing grades "yesterday" from midnight to
  04:00 Eastern. GitHub's late copy of the 12-10 15:40 UTC entry ran at
  00:04 ET on 12-11, graded 12-10 with three NBA games still in play, and
  rolled the store forward, so those picks stuck at PENDING.
  slate_clock.grading_hold is pinned at the incident instant and either side
  of 04:00 in both halves of the year. The checks also prove that no cron
  entry falls in the hold, and they sweep the daily workflow to show every
  grading, commit and regenerate step reads it. Sabotaged 10 ways
  (tools/verify/README.md).

Offline: no network, no committed file is touched, and the one grading path
exercised uses a stub slate.
"""

import datetime
import io
import json
import os
import sys
import tempfile
import contextlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import slate_clock  # noqa: E402
import signal_report as sr  # noqa: E402
import generate_insights as gi  # noqa: E402

UTC = datetime.timezone.utc
checks = {"pass": 0, "fail": 0}
failures = []


def ok(name, cond, detail=""):
    if cond:
        checks["pass"] += 1
    else:
        checks["fail"] += 1
        failures.append(name + (": " + str(detail) if detail else ""))


# ------------------------------------------------------------- slate_clock
# The exact timestamps from the incident, plus the boundary either side.
CASES = [
    ("2026-08-27T23:02:51Z", datetime.datetime(2026, 8, 27, 23, 2, 51, tzinfo=UTC), "2026-08-27"),
    ("2026-08-28T00:34:53Z", datetime.datetime(2026, 8, 28, 0, 34, 53, tzinfo=UTC), "2026-08-27"),
    ("2026-08-28T23:11:24Z", datetime.datetime(2026, 8, 28, 23, 11, 24, tzinfo=UTC), "2026-08-28"),
    ("2026-08-29T00:04:38Z", datetime.datetime(2026, 8, 29, 0, 4, 38, tzinfo=UTC), "2026-08-28"),
    ("2026-08-29T03:59:00Z", datetime.datetime(2026, 8, 29, 3, 59, 0, tzinfo=UTC), "2026-08-28"),
    ("2026-08-29T04:00:00Z", datetime.datetime(2026, 8, 29, 4, 0, 0, tzinfo=UTC), "2026-08-29"),
    ("2026-08-29T13:40:00Z", datetime.datetime(2026, 8, 29, 13, 40, 0, tzinfo=UTC), "2026-08-29"),
]
for label, when, expect in CASES:
    got = slate_clock.eastern_date(when)
    ok("{} is slate {}".format(label, expect), got == expect, got)

# The whole bug in one assertion: the two runs that straddle UTC midnight are
# the SAME slate day, and .date() on the UTC stamp says otherwise.
a = datetime.datetime(2026, 8, 27, 23, 2, 51, tzinfo=UTC)
b = datetime.datetime(2026, 8, 28, 0, 34, 53, tzinfo=UTC)
ok("the two straddling runs share a slate date",
   slate_clock.eastern_date(a) == slate_clock.eastern_date(b))
ok("  ...which the UTC date does NOT (this was the bug)",
   a.date().isoformat() != b.date().isoformat())

try:
    slate_clock.eastern_date(datetime.datetime(2026, 8, 29, 0, 4))
    ok("a naive datetime raises", False, "it returned instead")
except ValueError:
    ok("a naive datetime raises", True)

ok("yesterday() is one day back from today()",
   (datetime.date.fromisoformat(slate_clock.eastern_date())
    - datetime.date.fromisoformat(slate_clock.yesterday())).days == 1)
ok("signal_report.yesterday_et delegates to it",
   sr.yesterday_et() == slate_clock.yesterday())

# generate_insights must use the same definition, not its own .date().
src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "generate_insights.py")).read()
ok("generate_insights derives game_date from slate_clock",
   "slate_clock.eastern_date(generated_at)" in src)
ok("  and no longer from generated_at.date()",
   "generated_at.date().isoformat()" not in src)


# -------------------------------------------------------------- slate_date
GEN = "2026-08-27T23:03:13.516814+00:00"
new_row = {"slate_date": "2026-08-29", "generated_at": GEN}
old_row = {"generated_at": GEN}

ok("store_slate_dates prefers slate_date",
   sr.store_slate_dates({"1": new_row}) == ["2026-08-29"],
   sr.store_slate_dates({"1": new_row}))
ok("  and falls back to the generated_at day for pre-field rows",
   sr.store_slate_dates({"1": old_row}) == ["2026-08-27"],
   sr.store_slate_dates({"1": old_row}))
ok("  a mixed store reports both, sorted",
   sr.store_slate_dates({"1": new_row, "2": old_row}) == ["2026-08-27", "2026-08-29"])
ok("  a row with neither is dropped rather than reported as ''",
   sr.store_slate_dates({"1": {}}) == [])

ok("_store_covers_date prefers slate_date",
   gi._store_covers_date({"1": new_row}, "2026-08-29") is True)
ok("  ...and is NOT fooled by the carried-forward generated_at",
   gi._store_covers_date({"1": new_row}, "2026-08-27") is False)
ok("  falls back for pre-field rows",
   gi._store_covers_date({"1": old_row}, "2026-08-27") is True)
ok("  and still answers False for a date it does not hold",
   gi._store_covers_date({"1": new_row}, "2026-08-28") is False)

# The stamp itself: fresh every run, never carried, unlike generated_at beside it.
ent = {"away": {"abbr": "AWY"}, "home": {"abbr": "HME"}, "start": "7:05 PM ET",
       "venue": "V", "probables": None, "signals": [], "pulse": None,
       "betting_signals": {}, "standout": None, "status": "Preview"}
prior = {"1": {"generated_at": GEN, "slate_date": "2026-08-27",
               "story": "kept", "summary": None, "betting_note": None}}
out = gi._carry_forward_games_store({"1": ent}, prior, "2026-08-29T12:00:00+00:00", "2026-08-29")
ok("slate_date is stamped fresh on a carried-forward row",
   out["1"]["slate_date"] == "2026-08-29", out["1"]["slate_date"])
ok("  while generated_at IS carried (they answer different questions)",
   out["1"]["generated_at"] == GEN, out["1"]["generated_at"])


# ------------------------------------------------------------- empty slate
def run_grader(slate, argv, store):
    """main() with the slate fetch stubbed. Returns (exit_code, stdout)."""
    fd, path = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w") as f:
        json.dump({"mlb": store}, f)
    real = sr.SPORT_ADAPTERS["mlb"]["fetch_slate"]
    sr.SPORT_ADAPTERS["mlb"]["fetch_slate"] = lambda session, config, date: slate
    # BOTH STREAMS: die() writes to stderr and the clean paths to stdout, and a
    # test that watched only one would call a fatal message "missing".
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            code = sr.main(argv + ["--store", path])
    except SystemExit as e:
        code = e.code
    finally:
        sr.SPORT_ADAPTERS["mlb"]["fetch_slate"] = real
        os.unlink(path)
    return code, buf.getvalue()

STORE = {"777": {"slate_date": "2026-08-29", "generated_at": GEN,
                 "away": {"abbr": "AWY"}, "home": {"abbr": "HME"},
                 "start": "7:05 PM ET", "status": "Preview",
                 "standout": {"bet_type": "moneyline", "side": "HME", "score": 80}}}

code, out = run_grader({}, ["--date", "2026-08-28", "--no-record"], STORE)
ok("an empty slate exits CLEAN, not fatal", code == sr.EXIT_OK, code)
ok("  and says the league did not play", "did not play" in out, out.strip()[:90])
ok("  without claiming a gap", "no_store" not in out and "no gamePk overlap" not in out,
   out.strip()[:90])

# The contrast that makes the above meaningful: a NON-empty slate with no
# overlap is still a real store/date mismatch and must still be fatal.
code, out = run_grader({"999": {}}, ["--date", "2026-08-28", "--no-record"], STORE)
ok("a non-empty slate with no overlap is STILL fatal", code != sr.EXIT_OK, code)
ok("  and names the mismatch", "no gamePk overlap" in out, out.strip()[-90:])
ok("  reporting the slate_date, not the generated_at day",
   "2026-08-29" in out and "covers 2026-08-27" not in out, out.strip()[-120:])


# ------------------------------------------------------- an empty partition
# 2026-09-28: the MLB regular season ended 09-27. The 18:00 UTC run graded it
# (12 picks), then its regenerate cleared MLB's partition for a day with no
# games, and the 19:02 UTC run died on "store is empty (no 'mlb' games)" -- exit
# 2 from the one strict grading step, a red run for a date already in the
# record. An empty partition must go through the same questions as a
# rolled-forward store instead of dying before them.
code, out = run_grader({}, ["--date", "2026-09-28", "--no-record"], {})
ok("an EMPTY store on a day with no games exits clean (the offseason)", code == sr.EXIT_OK, out.strip()[:90])
ok("  and says the league did not play", "did not play" in out, out.strip()[:90])
code, out = run_grader({"999": {}}, ["--date", "2026-09-28", "--no-record"], {})
ok("an empty store on a day WITH games is still fatal (a real gap)", code != sr.EXIT_OK, code)


def run_recordable(slate, date, ledger_rows):
    """A DEFAULT-shaped run (recordable), in a scratch working directory with
    its own config, empty store and ledger -- the committed ledger is never
    opened. Returns (exit_code, stdout, ledger rows after)."""
    repo = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, "data"))
    # MLB IS PUT BACK IN THE PICKS GATE for this scratch run. These assertions
    # are about an ACTIVE sport's gap logic, and production stood MLB down on
    # 2026-10-25 -- copying config.yaml verbatim then sent the ungraded-date case
    # down the stood-down branch (exit 0, no row), which is correct for a
    # stood-down sport and is pinned in test_stand_down, not here.
    import yaml
    with open(os.path.join(repo, "config.yaml")) as src:
        cfg = yaml.safe_load(src)
    cfg["active_game_sports"] = ["mlb"] + [s for s in (cfg.get("active_game_sports") or []) if s != "mlb"]
    with open(os.path.join(d, "config.yaml"), "w") as dst:
        yaml.safe_dump(cfg, dst)
    json.dump({"mlb": {}}, open(os.path.join(d, "data", "insights.games.json"), "w"))
    with open(os.path.join(d, "data", "signal_report_history.jsonl"), "w") as f:
        for r in ledger_rows:
            f.write(json.dumps(r) + "\n")
    real = sr.SPORT_ADAPTERS["mlb"]["fetch_slate"]
    sr.SPORT_ADAPTERS["mlb"]["fetch_slate"] = lambda session, config, date: slate
    cwd, buf = os.getcwd(), io.StringIO()
    os.chdir(d)
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            code = sr.main(["--date", date])
    except SystemExit as e:
        code = e.code
    finally:
        os.chdir(cwd)
        sr.SPORT_ADAPTERS["mlb"]["fetch_slate"] = real
    after = [json.loads(l) for l in open(os.path.join(d, "data", "signal_report_history.jsonl")) if l.strip()]
    return code, buf.getvalue(), after


# The real 09-27 MLB rows, as the 18:00 UTC run wrote them.
_repo = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_graded = [r for r in (json.loads(l) for l in open(os.path.join(_repo, "data", "signal_report_history.jsonl")))
           if r.get("date") == "2026-09-27" and (r.get("sport") or "mlb") == "mlb"
           and r.get("run_id") == "2026-09-28T18:00:21Z"]
ok("the real 09-27 MLB grading is in the ledger (12 picks)", len(_graded) == 12, len(_graded))
code, out, after = run_recordable({"999": {}}, "2026-09-27", _graded)
ok("an empty store for a date ALREADY GRADED exits clean (the 2026-09-28 failure)",
   code == sr.EXIT_OK, out.strip()[:120])
ok("  and writes nothing", len(after) == len(_graded), len(after))
code, out, after = run_recordable({"999": {}}, "2026-09-27", [])
ok("an empty store for an UNGRADED date with games still records the gap and fails",
   code != sr.EXIT_OK and [r.get("status") for r in after] == [sr.STATUS_NO_STORE],
   (code, [r.get("status") for r in after]))


# ------------------------------------------------------- falling forward
# A window tuned for a sport's usual cadence goes blank in any gap longer than
# itself, and then the tab shows nothing while the fixtures it would show sit
# in the schedule already, fully scoreable. NFL hit exactly that: the 2026
# season opened NINE days out against a seven-day window, so week 1 -- whose
# picks come from last season's margin and cannot change between now and
# kickoff -- rendered as an empty tab.
NFL_W1 = ["2026-09-09", "2026-09-10", "2026-09-13", "2026-09-14"]

ok("an empty window falls forward to the next slate",
   slate_clock.window_start(NFL_W1, "2026-08-31", 7) == "2026-09-09",
   slate_clock.window_start(NFL_W1, "2026-08-31", 7))
ok("  and the caller's own window then covers the WHOLE slate, not one game",
   len([d for d in NFL_W1 if "2026-09-09" <= d <= "2026-09-16"]) == 4)
ok("a window that already has fixtures is left alone",
   slate_clock.window_start(NFL_W1, "2026-09-08", 7) == "2026-09-08")
ok("  including when the fixture is on the last day of it",
   slate_clock.window_start(["2026-09-07"], "2026-08-31", 7) == "2026-08-31")

# THE CAP IS THE POINT OF THE FEATURE, not a safety rail on it: a real
# offseason must stay visibly EMPTY. A CFB Games tab quietly showing
# September's opener all through March would be worse than a blank one,
# because "nothing on" is information.
ok("a slate beyond the lookahead does NOT pull forward",
   slate_clock.window_start(["2026-10-01"], "2026-08-31", 7) == "2026-08-31",
   slate_clock.window_start(["2026-10-01"], "2026-08-31", 7))
ok("  exactly at the horizon it does",
   slate_clock.window_start(["2026-09-14"], "2026-08-31", 7) == "2026-09-14")
ok("  one day past it does not",
   slate_clock.window_start(["2026-09-15"], "2026-08-31", 7) == "2026-08-31")
ok("the lookahead is two weeks", slate_clock.SLATE_LOOKAHEAD_DAYS == 14)

# Feed-shaped junk must not raise -- these lists come from CSVs and scoreboards.
ok("no fixtures at all leaves the start alone",
   slate_clock.window_start([], "2026-08-31", 7) == "2026-08-31")
ok("  unparseable entries are skipped, not fatal",
   slate_clock.window_start(["", "NA", None, "2026-09-09"], "2026-08-31", 7) == "2026-09-09")
ok("  past dates are ignored",
   slate_clock.window_start(["2026-01-01", "2026-09-09"], "2026-08-31", 7) == "2026-09-09")
ok("  a full ISO timestamp is accepted (ESPN sends these)",
   slate_clock.window_start(["2026-09-09T23:20Z"], "2026-08-31", 7) == "2026-09-09")
ok("a bad start date returns itself rather than raising",
   slate_clock.window_start(NFL_W1, "not-a-date", 7) == "not-a-date")

# Every windowed fetcher must actually use it. MLB is deliberately absent: it
# is single-date by design ("today's games is already bounded") and plays daily
# in season, so it has no gap to fall across.
import os as _os  # noqa: E402
_root = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
for sport in ("nfl", "cfb", "epl"):
    src = open(_os.path.join(_root, "fetchers", "%s.py" % sport)).read()
    ok("fetchers/{} windows through slate_clock.window_start".format(sport),
       "slate_clock.window_start(" in src)
mlb_src = open(_os.path.join(_root, "fetchers", "mlb.py")).read()
ok("fetchers/mlb does NOT -- it is single-date by design",
   "slate_clock.window_start(" not in mlb_src)


# ----------------------------------------------- one week, not one window
# THE SECOND HALF OF "WHICH GAMES ARE THIS SLATE". window_start decides where
# the slate begins; a fixed window cannot decide where it ENDS, because for a
# weekly sport it always straddles a boundary. Seven days from a Saturday
# reaches the following Thursday -- so on 2026-09-12 the CFB tab served all of
# week 2 AND all of week 3 (104 games on a 47-game Saturday), and the NFL tab
# put a week-3 Thursday nighter among week 2's leans. Both sets were real and
# correctly scored; nothing on the card said which week a game was from.
#
# Shortening the window is NOT the fix: it is what carries the tab across the
# midweek desert, and window_start's fall-forward is measured against it.
CFB_SPAN = [{"week": "2", "season_type": "regular", "id": "sat12"},
            {"week": "3", "season_type": "regular", "id": "thu17"},
            {"week": "3", "season_type": "regular", "id": "sat19"},
            {"week": "2", "season_type": "regular", "id": "sat12b"}]
# THE REAL KEY FUNCTIONS, imported rather than reimplemented -- a local copy
# here would be free to be correct about junk input while production's was not,
# which is exactly the drift these files exist to catch.
from fetchers.cfb import _slate_week_key as _wk  # noqa: E402
from fetchers.nfl import _slate_week_key as _nfl_wk  # noqa: E402
ok("a window spanning two weeks serves only the first",
   [r["id"] for r in slate_clock.first_week(CFB_SPAN, _wk)] == ["sat12", "sat12b"],
   [r["id"] for r in slate_clock.first_week(CFB_SPAN, _wk)])
ok("  in the caller's original order",
   [r["id"] for r in slate_clock.first_week(CFB_SPAN[::-1], _wk)] == ["sat12b", "sat12"])
ok("  a window already inside one week is untouched",
   len(slate_clock.first_week([CFB_SPAN[1], CFB_SPAN[2]], _wk)) == 2)
ok("  a Thursday-through-Saturday week stays whole",
   [r["id"] for r in slate_clock.first_week([CFB_SPAN[1], CFB_SPAN[2]], _wk)]
   == ["thu17", "sat19"])

# SEASON TYPE LEADS FOR CFB, and it must: cfbfastR restarts postseason weeks at
# 1, so a bare week number sorts the national championship ahead of the opener.
BOWLS = [{"week": "1", "season_type": "postseason", "id": "bowl"},
         {"week": "15", "season_type": "regular", "id": "championship-week"}]
ok("a bowl's week=1 does not outrank a week-15 regular-season game",
   [r["id"] for r in slate_clock.first_week(BOWLS, _wk)] == ["championship-week"],
   [r["id"] for r in slate_clock.first_week(BOWLS, _wk)])
ok("  and a bowl slate, all week 1 postseason, stays whole",
   len(slate_clock.first_week([BOWLS[0], dict(BOWLS[0], id="bowl2")], _wk)) == 2)

# Feed-shaped junk, same contract window_start has.
ok("an unclassifiable row is KEPT, not silently dropped",
   [r["id"] for r in slate_clock.first_week(
       [{"week": "2", "season_type": "regular", "id": "ok"},
        {"week": "NA", "season_type": "regular", "id": "junk"}], _wk)] == ["ok", "junk"])
ok("  rows with no usable week at all are all kept",
   len(slate_clock.first_week([{"id": "a"}, {"id": "b"}], _wk)) == 2)
ok("  an empty slate stays empty", slate_clock.first_week([], _wk) == [])
# Week 0 is real in college football and is falsy -- an `or`-based default
# would mistake it for "unknown" and serve week 1 alongside it.
ok("week 0 is a week, not a missing value",
   [r["id"] for r in slate_clock.first_week(
       [{"week": "0", "season_type": "regular", "id": "wk0"},
        {"week": "1", "season_type": "regular", "id": "wk1"}], _wk)] == ["wk0"])

# NFL needs no season-type term: nflverse numbers the postseason straight on
# (WC 19, DIV 20, CON 21, SB 22), so a plain int already sorts the season.
ok("NFL's plain-int key orders the postseason correctly",
   [r["id"] for r in slate_clock.first_week(
       [{"week": 19, "id": "wildcard"}, {"week": 18, "id": "week18"}],
       _nfl_wk)] == ["week18"])

for sport in ("nfl", "cfb"):
    src = open(_os.path.join(_root, "fetchers", "%s.py" % sport)).read()
    ok("fetchers/{} narrows its window to one week".format(sport),
       "slate_clock.first_week(" in src)
# EPL is deliberately absent: its three-day window already fits inside one
# matchweek (Friday to Monday), so there is no boundary for it to straddle.
epl_src = open(_os.path.join(_root, "fetchers", "epl.py")).read()
ok("fetchers/epl does NOT -- its window already fits one matchweek",
   "slate_clock.first_week(" not in epl_src)


# ------------------------------------------------------- dated kickoffs
# MLB's Games tab is one date, so "4:05 PM ET" is unambiguous there. The other
# three span days -- NFL Thursday to Monday, CFB a whole week, EPL a round from
# Friday to Monday -- and they refresh on the pipeline's schedule, not per
# fixture, so a bare time could not say which day OR whether the card was
# current.
ok("a kickoff label carries weekday, month and day",
   slate_clock.kickoff_label("1:00 PM ET", "2026-09-13") == "Sun Sep 13 \u00b7 1:00 PM ET",
   slate_clock.kickoff_label("1:00 PM ET", "2026-09-13"))
ok("  a full ISO timestamp works too",
   slate_clock.kickoff_label("8:20 PM ET", "2026-09-14T20:20Z") == "Mon Sep 14 \u00b7 8:20 PM ET")
ok("  no leading zero on the day", "Sep 3 " in slate_clock.kickoff_label("1:00 PM ET", "2026-09-03"),
   slate_clock.kickoff_label("1:00 PM ET", "2026-09-03"))
ok("  no year -- every fixture these tabs show is inside a fortnight",
   "2026" not in slate_clock.kickoff_label("1:00 PM ET", "2026-09-13"))

# IT IS NEVER RELATIVE, and that is the point rather than an omission. These
# strings are written into the committed store signal_report grades from days
# later, so "Today" would age into a lie in the one place a date gets read back.
ok("today is still stamped absolutely, not as 'Today'",
   "Today" not in slate_clock.kickoff_label("1:00 PM ET", slate_clock.eastern_date()))

ok("a missing date degrades to the bare time",
   slate_clock.kickoff_label("1:00 PM ET", None) == "1:00 PM ET")
ok("  an unparseable one does too",
   slate_clock.kickoff_label("1:00 PM ET", "garbage") == "1:00 PM ET")
ok("a missing time leaves the date alone",
   slate_clock.kickoff_label(None, "2026-09-13") == "Sun Sep 13")
ok("  and neither gives None, which every caller already handles",
   slate_clock.kickoff_label(None, None) is None)

# Which fetchers date their kickoffs, and which deliberately does not.
for sport in ("nfl", "cfb", "epl"):
    src = open(_os.path.join(_root, "fetchers", "%s.py" % sport)).read()
    ok("fetchers/{} dates its kickoffs".format(sport), "slate_clock.kickoff_label(" in src)
ok("fetchers/mlb does NOT -- its tab is a single date, so the time is unambiguous",
   "slate_clock.kickoff_label(" not in mlb_src)

# --- start instants (2026-11-12): what lets the Bets tab drop a started game --
ok("utc_iso reads ESPN's and cfbfastR's stamps as one instant form",
   slate_clock.utc_iso("2026-11-12T00:30Z") == "2026-11-12T00:30:00Z"
   and slate_clock.utc_iso("2026-11-14T17:00:00.000Z") == "2026-11-14T17:00:00Z"
   and slate_clock.utc_iso("2026-11-14T12:00:00-05:00") == "2026-11-14T17:00:00Z")
ok("  a stamp with no zone is refused, never guessed",
   slate_clock.utc_iso("2026-11-14T17:00") is None and slate_clock.utc_iso("") is None
   and slate_clock.utc_iso(None) is None and slate_clock.utc_iso("soon") is None)
ok("an Eastern kickoff becomes the right instant in standard time (1 PM EST = 18:00Z)",
   slate_clock.eastern_to_utc_iso("2026-11-15", "13:00") == "2026-11-15T18:00:00Z")
ok("  and in daylight time, across midnight (8:20 PM EDT = 00:20Z next day)",
   slate_clock.eastern_to_utc_iso("2026-09-13", "20:20") == "2026-09-14T00:20:00Z")
ok("  a missing or unreadable time gives nothing",
   slate_clock.eastern_to_utc_iso("2026-11-15", None) is None
   and slate_clock.eastern_to_utc_iso(None, "13:00") is None
   and slate_clock.eastern_to_utc_iso("2026-11-15", "TBD") is None)
for sport in ("nfl", "cfb", "nba"):
    src = open(_os.path.join(_root, "fetchers", "%s.py" % sport)).read()
    ok("fetchers/{} puts start_utc on its game entities".format(sport), '"start_utc": slate_clock.' in src)


# --- the overnight hold (2026-12-12) -----------------------------------------
# GitHub's late copy of the 12-10 15:40 UTC entry ran at 2026-12-11T05:04:15Z,
# 00:04 EST, graded 12-10 with three NBA games still in play, and rolled the
# store forward, so the three picks stayed PENDING. Midnight to 04:00 Eastern
# is held; everything else, every cron entry included, is not.
H = slate_clock.grading_hold
utc = lambda s: datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
ok("the incident run (05:04Z, 00:04 EST) is held", H(utc("2026-12-11T05:04:15Z")) is True)
ok("  as is 03:59:59 EST", H(utc("2026-12-11T08:59:59Z")) is True)
ok("  but 04:00 EST is not", H(utc("2026-12-11T09:00:00Z")) is False)
ok("  nor 23:59 EST, which grades the day before yesterday (final long ago)",
   H(utc("2026-12-11T04:59:00Z")) is False)
ok("  nor the 10:00Z entry's clock dispatch on the same day (05:04 EST)",
   H(utc("2026-12-11T10:04:25Z")) is False)
ok("in daylight time the hold moves with Eastern: 00:00 EDT (04:00Z) is held",
   H(utc("2026-08-29T04:00:00Z")) is True and H(utc("2026-08-29T07:59:00Z")) is True)
ok("  and 04:00 EDT (08:00Z) is not", H(utc("2026-08-29T08:00:00Z")) is False)
try:
    H(datetime.datetime(2026, 12, 11, 0, 4))
    ok("a naive datetime raises", False, "it returned instead")
except ValueError:
    ok("grading_hold refuses a naive datetime", True)
ok("grading_hold() with no argument answers for now", H() in (True, False))

import re  # noqa: E402
import yaml  # noqa: E402
import workflow_clock  # noqa: E402
_wf = _os.path.join(_root, ".github", "workflows", "daily-stats-and-grade.yml")
_wf_text = open(_wf).read()

# No entry is held, in either half of the year: the hold is for late and
# manual runs, never for the schedule. A slot is checked on time and 30
# minutes late (the clock dispatches within 2-4).
_held = []
for cron in workflow_clock.cron_entries(_wf_text):
    minute, hour = cron.split()[:2]
    if not (minute.isdigit() and hour.isdigit()):
        _held.append((cron, "not a plain daily time; check it by hand"))
        continue
    for day in ("2026-12-11", "2026-07-15"):
        slot = utc("{}T{:02d}:{:02d}:00Z".format(day, int(hour), int(minute)))
        for late in (0, 30):
            if H(slot + datetime.timedelta(minutes=late)):
                _held.append((cron, day, late))
ok("no daily cron entry falls in the hold (winter and summer, on time and 30 min late)",
   not _held and workflow_clock.cron_entries(_wf_text), _held)

# Every step that grades, commits a grade or regenerates reads the hold, and
# the hold runs before all of them. The steps after regenerate (boost log, line
# shop, the stats commit) are gated on its outcome, which a held run skips.
_steps = yaml.safe_load(_wf_text)["jobs"]["grade-and-regenerate"]["steps"]
_ids = [s.get("id") for s in _steps]
_gate = "steps.hold.outputs.hold != 'true'"
ok("the daily job has a hold step", "hold" in _ids, _ids)
_hold_at = _ids.index("hold") if "hold" in _ids else len(_ids)
_ungated, _early, _acting = [], [], []
for i, s in enumerate(_steps):
    run = s.get("run") or ""
    cond = str(s.get("if") or "")
    # Invocations, not mentions: "Annotate failure" names signal_report.py in
    # its messages and acts on nothing.
    acts = bool(re.search(r"python3 (signal_report|generate_stats|boost_log|line_shop)\.py", run)
                or "git commit" in run)
    if not acts:
        continue
    _acting.append(s.get("id") or s.get("name"))
    if i < _hold_at:
        _early.append(s.get("id") or s.get("name"))
    if _gate not in cond and "steps.generate_stats.outcome == 'success'" not in cond:
        _ungated.append(s.get("id") or s.get("name"))
# The sweep must SEE the steps it vouches for, or it passes on nothing.
ok("  the sweep finds the five graders, both commits and regenerate",
   {"grade_picks", "grade_picks_epl", "grade_picks_cfb", "grade_picks_nba",
    "grade_picks_nfl", "commit_grading", "generate_stats", "commit_stats"} <= set(_acting),
   _acting)
ok("  it runs before every step that grades, regenerates or commits", not _early, _early)
ok("  and each of those reads it (directly, or through regenerate's outcome)",
   not _ungated, _ungated)
_gen = [s for s in _steps if s.get("id") == "generate_stats"]
ok("  regenerate itself reads it, so the steps gated on its outcome are held too",
   bool(_gen) and _gate in str(_gen[0].get("if")), _gen and _gen[0].get("if"))
ok("  the strict MLB step keeps success() semantics (no !cancelled() widening)",
   [str(s.get("if")) for s in _steps if s.get("id") == "grade_picks"]
   == ["${{ " + _gate + " }}"])
_hold_run = (_steps[_hold_at].get("run") or "") if _hold_at < len(_steps) else ""
ok("  the hold step asks slate_clock.grading_hold, and fails open",
   "slate_clock.grading_hold()" in _hold_run and "hold=false" in _hold_run
   and _hold_run.index("hold=true") < _hold_run.index("hold=false"))


print("slate dates: {} checks pass".format(checks["pass"]) if not checks["fail"]
      else "slate dates: {} PASS, {} FAIL".format(checks["pass"], checks["fail"]))
for f in failures:
    print("  FAIL " + f)
sys.exit(1 if checks["fail"] else 0)
