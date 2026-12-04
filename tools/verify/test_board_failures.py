"""Regression tests for a sport whose Who's Hot boards fail to build:
generate_stats.fetch_boards and the `boards_failed` block of data.json.

Run: python3 -m tools.verify.test_board_failures   (from the repo root)

WHY THIS IS PINNED. From 2026-11-26 to 12-03 NBA's boards raised on every run
("ValueError: NBA box score for Nique Clifford on 2026-11-25 has no minutes",
then DeAndre Jordan, 11-29). Per-sport isolation (invariant 5) did its job:
NFL and the picks published and every run was green. The ::error:: annotation
fired every time and nobody saw it, because the owner reads the site, not
Actions. The site said nothing true: NBA stayed in the league picker (it had
games), and Who's Hot answered "No player leaderboards for NBA. Its games and
teams are on the Insights tabs" -- CFB's by-design line -- under a stamp that
said "Updated". data.json now carries `boards_failed`, and the page reads it
(the browser suite's `boards failed` group pins that half).

Pinned here, every one silent if it breaks:
  1. A sport that raises is NAMED, with the exception's type and message, and
     the sport that built publishes every row it would have alone.
  2. The payload gives each failed sport its label and error, and is EMPTY
     (not absent) on a clean run, so the page never mistakes old for new.
  3. A long message is cut to BOARD_ERROR_MAX_CHARS; the traceback stays in
     the log.
  4. Every sport failing still RAISES (no data.json over a good one), exactly
     as before the lift.
  5. main() writes the block into the data.json it publishes.

THE DATA IS REAL: the sport that builds is nba.fetch on
nba_boxscores_fixture.json (117 captured games, the fixture
test_nba_leaderboards reads), and the error raised is the production message
of 2026-11-26, verbatim from the run log. Only the failing fetcher is a stub:
the failure IS the case. main() runs with generate_insights.run replaced by a
no-op (it is the games pipeline, which fetches live) and output to a temporary
directory. Nothing reads or writes data/.

Sabotage-checked 2026-12-04 (PYTHONDONTWRITEBYTECODE=1, under the offline
guard, source byte-identical after), counts measured, of 10:
  failed sport not recorded (failed[...] line removed)    5 fail -- including
                                                           the every-sport
                                                           raise, which reads
                                                           the same dict
  error kept without its type (str(exc) only)              4 fail
  no truncation                                           1 fail
  the every-sport-failed raise removed                    1 fail
  main() not writing boards_failed                        1 fail
  payload None on a clean run instead of {}               1 fail
"""

import contextlib
import copy
import io
import json
import os
import sys
import tempfile

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _ROOT)

import yaml  # noqa: E402

import generate_insights  # noqa: E402
import generate_stats  # noqa: E402
from fetchers import nba  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
checks = {"pass": 0, "fail": 0}
failures = []


def ok(name, cond, detail=""):
    if cond:
        checks["pass"] += 1
    else:
        checks["fail"] += 1
        failures.append(name + (": " + str(detail)[:300] if detail else ""))


with open(os.path.join(_ROOT, "config.yaml")) as fh:
    CONFIG = yaml.safe_load(fh)
with open(os.path.join(HERE, "nba_boxscores_fixture.json")) as fh:
    FX = json.load(fh)
PRODUCTION = "NBA box score for Nique Clifford on 2026-11-25 has no minutes"


class _Resp:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


class _Session:
    """The captured NBA feed: a scoreboard month by `dates`, a summary by id."""

    def get(self, url, params=None, timeout=None):
        params = dict(params or {})
        if url == CONFIG["nba"]["summary_url"]:
            return _Resp(FX["summaries"][params["event"]])
        month = str(params["dates"])[:6]
        return _Resp({"events": [e for e in FX["events"]
                                 if (e.get("date") or "").replace("-", "")[:6] == month]})


def nba_ok(config):
    return nba.fetch(config, today="2026-11-11", session=_Session())


def raising(exc):
    def fetch(config):
        raise exc
    return fetch


@contextlib.contextmanager
def fetchers(**fetch_by_sport):
    """SPORT_FETCHERS with the named sports' fetch replaced, restored after."""
    saved = copy.copy(generate_stats.SPORT_FETCHERS)
    try:
        for sport, fn in fetch_by_sport.items():
            generate_stats.SPORT_FETCHERS[sport] = dict(saved[sport], fetch=fn)
        yield
    finally:
        generate_stats.SPORT_FETCHERS.clear()
        generate_stats.SPORT_FETCHERS.update(saved)


def quiet(fn, *args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            return fn(*args), None, buf.getvalue()
        except Exception as exc:      # noqa: BLE001 -- the check is that it raised
            return None, exc, buf.getvalue()


generate_stats.index_category_labels(CONFIG)

# 1. One sport raises, the other builds.
with fetchers(nba=nba_ok):
    (alone, _), _, _ = quiet(generate_stats.fetch_boards, CONFIG, ["nba"])
with fetchers(nfl=raising(ValueError(PRODUCTION)), nba=nba_ok):
    got, exc, log = quiet(generate_stats.fetch_boards, CONFIG, ["nfl", "nba"])
rows, failed = got if got else ([], {})
ok("one sport raising does not stop the run", exc is None, exc)
ok("the failed sport is named with its exception type and message",
   failed == {"nfl": "ValueError: " + PRODUCTION}, failed)
ok("  and the sport that built publishes every row it would have alone",
   len(rows) == len(alone) > 0 and {r["sport"] for r in rows} == {"nba"}, (len(rows), len(alone)))
ok("  the log still carries the annotation and the traceback",
   "::error title=Sport skipped::nfl" in log and "Traceback" in log, log[-300:])

# 2. The payload.
payload = generate_stats.boards_failed_payload(failed)
ok("the payload gives each failed sport its label and its error",
   payload == {"nfl": {"label": "NFL", "error": "ValueError: " + PRODUCTION}}, payload)
with fetchers(nba=nba_ok):
    got_clean, _, _ = quiet(generate_stats.fetch_boards, CONFIG, ["nba"])
ok("a clean run's payload is an empty block, not missing",
   got_clean is not None and generate_stats.boards_failed_payload(got_clean[1]) == {}, got_clean and got_clean[1])

# 3. Long messages are cut.
with fetchers(nfl=raising(RuntimeError("x" * 1000)), nba=nba_ok):
    got_long, _, _ = quiet(generate_stats.fetch_boards, CONFIG, ["nfl", "nba"])
cut = (got_long or ([], {}))[1].get("nfl", "")
ok("a long message is cut to BOARD_ERROR_MAX_CHARS ({})".format(generate_stats.BOARD_ERROR_MAX_CHARS),
   len(cut) == generate_stats.BOARD_ERROR_MAX_CHARS and cut.startswith("RuntimeError: xxx"), len(cut))

# 4. Every sport failing still raises.
with fetchers(nfl=raising(ValueError(PRODUCTION)), nba=raising(RuntimeError("HTTP 503"))):
    _, exc_all, _ = quiet(generate_stats.fetch_boards, CONFIG, ["nfl", "nba"])
ok("every sport failing raises instead of publishing nothing",
   isinstance(exc_all, RuntimeError) and "every active sport failed" in str(exc_all), exc_all)

# 5. main() publishes the block.
saved_run, saved_load = generate_insights.run, generate_stats.load_config
with tempfile.TemporaryDirectory() as out_dir:
    cfg = dict(copy.deepcopy(CONFIG), output_dir=out_dir, active_sports=["nfl", "nba"])
    generate_insights.run = lambda data, generated_at, config=None: None
    generate_stats.load_config = lambda path=None: cfg
    try:
        with fetchers(nfl=raising(ValueError(PRODUCTION)), nba=nba_ok):
            _, exc_main, _ = quiet(generate_stats.main)
        with open(os.path.join(out_dir, "data.json")) as fh:
            written = json.load(fh)
    finally:
        generate_insights.run, generate_stats.load_config = saved_run, saved_load
ok("main() writes data.json with the failed sport in boards_failed",
   exc_main is None and written.get("boards_failed") ==
   {"nfl": {"label": "NFL", "error": "ValueError: " + PRODUCTION}}, (exc_main, written.get("boards_failed")))
ok("  and the sport that built in sports, the failed one not",
   list(written.get("sports", {})) == ["nba"], list(written.get("sports", {})))

print("board failures: {} checks pass".format(checks["pass"]) if not checks["fail"]
      else "board failures: {} PASS, {} FAIL".format(checks["pass"], checks["fail"]))
for f in failures:
    print("  FAIL " + f)
sys.exit(1 if checks["fail"] else 0)
