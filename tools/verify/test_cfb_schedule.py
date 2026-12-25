"""College football's schedule file: a short retry, then the failure it always was.

Run: python3 -m tools.verify.test_cfb_schedule   (from the repo root)

WHY THIS IS PINNED. On 2026-12-25 the file's host answered "503 Backend.max_conn
reached" to the 5:02 and 9:03 AM site builds, and both pages went up with no
college game on them. fetchers.cfb._get_csv now asks up to three times.

The danger in a retry here is the ending, not the waiting. An empty list from
_get_csv means "not published yet", and get_schedule then asks ESPN, whose game
ids match nothing in the store. An empty schedule from get_schedule means "no
games", and generate_insights then CLEARS the snapshot the grader needs. Either
would run green. So a failure that lasts must come out as the same exception it
was before, and the real builder is run through generate_insights to show that
college football's stored games are frozen, the other sport publishes, and the
page is told which league is missing.

NO NETWORK AND NO WAITING: a stub session answers, and time.sleep is replaced by
a list that keeps what it was asked for. The rows are the first 40 of
cfb_form_fixture.json's schedule, which is the real 2026 file. The error's words
are the production ones.

Sabotage-checked when written (PYTHONDONTWRITEBYTECODE=1); see
tools/verify/README.md, "The college schedule file".
"""

import csv
import io
import json
import os
import sys

import requests

from fetchers import cfb
from tools.verify import test_game_isolation as iso

HERE = os.path.dirname(os.path.abspath(__file__))
ROWS = json.load(open(os.path.join(HERE, "cfb_form_fixture.json")))["schedule"][:40]
URL = cfb._schedule_url(2026)

failures = []
checks = 0


def ok(name, cond, detail=""):
    global checks
    checks += 1
    if not cond:
        failures.append(name + ("  (" + str(detail) + ")" if detail != "" else ""))


def _csv():
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=list(ROWS[0]))
    w.writeheader()
    w.writerows(ROWS)
    return out.getvalue()


def answer(status, body=""):
    r = requests.Response()
    r.status_code, r.url, r._content = status, URL, body.encode()
    r.reason = "Backend.max_conn reached" if status == 503 else "Some reason"
    return r


GOOD = answer(200, _csv())


class Session:
    """Answers the schedule file from `script`, one entry a request, the last one
    for ever. Every other address is ESPN's scoreboard: an empty month."""

    def __init__(self, *script):
        self.script, self.asked, self.timeouts, self.espn = list(script), 0, [], 0

    def get(self, url, params=None, headers=None, timeout=None):
        if url != URL:
            self.espn += 1
            return answer(200, '{"events": []}')
        step = self.script[min(self.asked, len(self.script) - 1)]
        self.asked += 1
        self.timeouts.append(timeout)
        if isinstance(step, Exception):
            raise step
        return step


def run(fn, *script):
    """(what came back or was raised, the session, the seconds it asked to wait)."""
    s, waits, saved = Session(*script), [], cfb.time.sleep
    cfb.time.sleep = waits.append
    try:
        got = fn(s)
    except Exception as exc:  # noqa: BLE001 -- the outcome under test
        got = exc
    finally:
        cfb.time.sleep = saved
    return got, s, waits


def fetch(s):
    return cfb._get_csv(s, URL, required=False)


def schedule(s):
    return cfb.get_schedule(s, 2026)


# ---------------------------------------------------------------- it works first time
got, s, waits = run(schedule, GOOD)
ok("a good answer is used at once: one request, no wait", got == ROWS and s.asked == 1 and waits == [], (s.asked, waits))
ok("  with the timeout it always had, and nobody else is asked", s.timeouts == [cfb.REQUEST_TIMEOUT] and cfb.REQUEST_TIMEOUT == 20 and s.espn == 0, (s.timeouts, s.espn))

# ---------------------------------------------------------------- it fails, then works
got, s, waits = run(schedule, answer(503), GOOD)
ok("503 AND THEN THE FILE: the whole schedule, from the second try", got == ROWS and s.asked == 2 and waits == [2], (s.asked, waits))
ok("  still cfbfastR's rows, and ESPN was never asked", isinstance(got, list) and cfb.schedule_source(got) == "cfbfastr" and s.espn == 0, s.espn)
got, s, waits = run(schedule, answer(503), answer(503), GOOD)
ok("  and from the third", got == ROWS and s.asked == 3 and waits == [2, 5], (s.asked, waits))
for name, fault in (("500", answer(500)), ("502", answer(502)), ("504", answer(504)),
                    ("a dropped connection", requests.ConnectionError("reset")),
                    ("a connection that timed out", requests.ConnectTimeout("slow")),
                    ("an answer that timed out", requests.ReadTimeout("slow")),
                    ("an answer cut off half way", requests.exceptions.ChunkedEncodingError("cut"))):
    got, s, waits = run(schedule, fault, GOOD)
    ok("  the same for " + name, got == ROWS and s.asked == 2 and s.espn == 0, (got if isinstance(got, Exception) else len(got), s.asked))

# ---------------------------------------------------------------- it keeps failing
got, s, waits = run(schedule, answer(503))
ok("503 EVERY TIME IS RAISED, in the words it had before, never an empty schedule",
   isinstance(got, requests.HTTPError) and str(got).startswith("503 Server Error: Backend.max_conn reached for url: " + URL), repr(got)[:160])
ok("  after three requests and 7 seconds of waiting, no more", s.asked == 3 and sum(waits) == 7, (s.asked, waits))
ok("  AND ESPN IS NOT ASKED INSTEAD: its game ids match nothing in the store", s.espn == 0, s.espn)
ok("  each try with the same timeout", s.timeouts == [cfb.REQUEST_TIMEOUT] * 3, s.timeouts)
slow = requests.ReadTimeout("slow")
got, s, waits = run(schedule, slow)
ok("  a timeout every time is raised as that timeout", got is slow and s.asked == 3 and s.espn == 0, (repr(got), s.asked, s.espn))

# ---------------------------------------------------------------- an answer is not a fault
got, s, waits = run(fetch, answer(404))
ok("404 WHERE THE FILE IS OPTIONAL is an empty list at once, as before", got == [] and s.asked == 1 and waits == [], (got, s.asked, waits))
got, s, waits = run(schedule, answer(404))
ok("  and get_schedule then turns to ESPN, as before", got == [] and s.asked == 1 and s.espn > 0, (got, s.asked, s.espn))
got, s, waits = run(lambda s: cfb._get_csv(s, URL), answer(404))
ok("  where it is required, 404 is raised at once, as before", isinstance(got, requests.HTTPError) and s.asked == 1, (repr(got), s.asked))
for status in (403, 429):
    got, s, waits = run(schedule, answer(status))
    ok("  {} is raised at once: asking again is no help".format(status), isinstance(got, requests.HTTPError) and s.asked == 1 and s.espn == 0, (repr(got), s.asked))


# ---------------------------------------------------------------- what the run does with it
def through_the_build(*script):
    """The real builder inside the real run(), beside a sport that works. Its stored
    partition is the isolation fixture's, so there is something to lose."""
    s, saved = Session(*script), cfb.requests.Session
    waits, sleep = [], cfb.time.sleep
    cfb.requests.Session, cfb.time.sleep = (lambda: s), waits.append
    try:
        return iso._scenario({"mlb": "ok", "cfb": cfb.build_game_entities}, seed=("mlb", "cfb")), s
    finally:
        cfb.requests.Session, cfb.time.sleep = saved, sleep


r, s = through_the_build(answer(503))
ins = r["data"].get("insights") or {}
ok("THROUGH THE WHOLE BUILD: a file that never comes costs college football and nothing else",
   r["raised"] is None and s.asked == 3 and {g["sport"] for g in ins["games"]} == {"mlb"} and len(ins["games"]) == len(r["entities"]), (repr(r["raised"]), s.asked))
ok("  the page is told which league is missing", ins.get("games_failed") == ["cfb"], ins.get("games_failed"))
ok("  ITS STORED GAMES ARE FROZEN, byte for byte, and so is its cache",
   bool(r["before_games"]["cfb"]) and r["games"]["cfb"] == r["before_games"]["cfb"] and r["box"]["cfb"] == r["before_box"]["cfb"])

print("cfb schedule: " + ("all {} checks pass".format(checks) if not failures else "{} of {} checks FAILED".format(len(failures), checks)))
for f in failures:
    print("  FAIL " + f)
sys.exit(1 if failures else 0)
