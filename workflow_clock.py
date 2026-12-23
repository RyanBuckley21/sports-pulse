"""Run this repo's scheduled workflows when their own cron lines say, because
GitHub's scheduler no longer does.

    python3 workflow_clock.py --run      # the Clock workflow (clock.yml); needs GITHUB_TOKEN
    python3 workflow_clock.py --list     # offline: which workflows it drives, and their crons

WHY (measured 2026-12-06 from the Actions API). The daily update's first
entry is 10:00 UTC (5 AM ET). From 2026-11-22 to 12-06 the first run after it
came 2.0 to 21.7 hours late, and on 13 of those 15 days 7.7 hours late or
more: at 12:40 PM ET at the earliest, usually around 2 PM, and on 11-30 and
12-01 not until that evening or the next morning. The other three entries
arrive bunched behind it. The hourly NBA price capture (16 entries a day)
ran 1 to 4 times a day over the same two weeks. Nothing failed and every run
was green; the day's bets just reached the site after lunch, and NBA's prices
were caught a few times a day instead of every hour. This is the "correlated
delay" that daily-stats-and-grade.yml's header names as its residual risk,
and it is now the normal day, not the bad one.

WHAT THIS DOES. A `workflow_dispatch` run starts within seconds; only the
cron trigger is late. So one long-lived job (clock.yml) wakes every
TICK_SECONDS, and for every workflow that has an active cron line and a
`workflow_dispatch` trigger:

  * finds the latest instant its crons name (latest_due), and
  * dispatches it on `main` if no run of it has been created since that instant
    (owed). A run created at or after the instant covers it, whatever its event
    (GitHub's own late cron, a manual dispatch, this clock) and its outcome, so
    a failed run is NOT retried: that is the next entry's job, exactly as it was
    under cron. A cancelled run does not count; the run that replaced it does. Nor
    does one that skipped its jobs.

Plus one rule that is not a cron: after each daily update finishes, the site is
deployed (deploy_owed). deploy-pages.yml already listens for that with
`workflow_run`, so this fires only when no deploy has started within
DEPLOY_WAIT of the daily run finishing. Whether `workflow_run` fires for a run
started by this clock's GITHUB_TOKEN dispatch was not measurable before this
merged; this rule makes the answer not matter. (Measured 2026-12-07: it does not.
Since 2026-12-22 the daily job starts that deploy itself as its last step, and this
rule is the fallback for when it could not.)

THE CRON LINES STAY THE SCHEDULE. Every reason recorded beside each entry
(grade after the last late game, every entry before the first pitch, the
hourly NBA window, Tuesday and Wednesday refits) still decides WHEN; this file
holds no times of its own. GitHub's own cron still fires too, hours late, so a
slot may run twice. Every driven workflow is already safe to run twice: the
games store freezes once a slate starts, grading of a graded date exits,
line_shop and boost_log are write-once per day, and the NBA capture writes
change-only rows.

ONE JOB, CHAINED. A hosted job may run six hours, so each run works for
RUN_MINUTES and then dispatches its successor; clock.yml's concurrency group
holds the successor until this one exits. If a run dies early (an exception
before MIN_CHAIN_MINUTES), it does NOT dispatch a successor -- that would loop
a crash every few seconds -- and clock.yml's own cron entries (late, as
everything is, but they do land several times a day) restart the chain. The
repository is public, so the job's minutes cost nothing; it sleeps between
ticks.

API BUDGET. One list-runs call per driven workflow per tick (4 now) every 3
minutes is 80 requests an hour, against GITHUB_TOKEN's 1,000 per hour per
repository. Dispatches add about 25 a day.

stdlib only (urllib), so the job needs no pip install.
"""

import argparse
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

UTC = datetime.timezone.utc
WORKFLOWS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".github", "workflows")
CLOCK_FILE = "clock.yml"
DAILY_FILE = "daily-stats-and-grade.yml"
DEPLOY_FILE = "deploy-pages.yml"
REF = "main"

# 3 minutes: the crons name minutes, and the slowest-moving thing driven (the
# 10-minute daily job) does not care about three. 80 requests an hour.
TICK_SECONDS = 180
# A hosted job is killed at 360 minutes and clock.yml's own timeout is 350;
# 330 leaves the successor dispatch twenty minutes of room.
RUN_MINUTES = 330
# A run that dies before this does not dispatch a successor (see the
# docstring: a crash must not become a loop). Thirty minutes of ticks is ten.
MIN_CHAIN_MINUTES = 30
# GitHub's own cron is given this long to fire on time before the clock
# dispatches. It never has, lately; two minutes costs nothing.
GRACE = datetime.timedelta(minutes=2)
# The longest gap between two entries of any driven workflow is a week
# (refit-nfl-winprob: Tuesday and Wednesday), so a week and a day always finds
# the latest one.
LOOKBACK = datetime.timedelta(days=8)
# deploy-pages' workflow_run deploy was created 3 seconds after the daily run
# it followed on 2026-12-06 (fixture). Five minutes is that with room; a
# deploy created up to SLACK before the daily run's last update still counts,
# because updated_at can trail the commit by a few seconds.
DEPLOY_WAIT = datetime.timedelta(minutes=5)
DEPLOY_SLACK = datetime.timedelta(minutes=1)
# A run of a daily workflow older than this is history, not a deploy owed:
# a clock starting cold must not redeploy last week.
DEPLOY_HORIZON = datetime.timedelta(hours=6)


# ------------------------------------------------------------- the crons

_CRON_LINE = re.compile(r"""^\s*-\s*cron:\s*["']([^"']+)["']\s*(?:#.*)?$""")
_DISPATCH_LINE = re.compile(r"^\s*workflow_dispatch\s*:")


def cron_entries(text):
    """Every ACTIVE `- cron: "..."` line of a workflow file. A commented-out
    entry (capture-training-data.yml's six, switched off with MLB) is not a
    schedule. Read as text so the job needs no PyYAML; test_workflow_clock
    pins it to PyYAML's own parse of every workflow in the repo."""
    out = []
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            continue
        m = _CRON_LINE.match(line)
        if m:
            out.append(m.group(1).strip())
    return out


def dispatchable(text):
    return any(_DISPATCH_LINE.match(line) for line in text.splitlines()
               if not line.lstrip().startswith("#"))


def _field(spec, lo, hi):
    out = set()
    for part in spec.split(","):
        step = 1
        if "/" in part:
            part, s = part.split("/", 1)
            step = int(s)
            if step < 1:
                raise ValueError("cron step must be positive: " + spec)
        if part == "*":
            a, b = lo, hi
        elif "-" in part:
            a, b = (int(x) for x in part.split("-", 1))
        else:
            a = int(part)
            b = hi if step > 1 else a
        if not lo <= a <= b <= hi:
            raise ValueError("cron field {!r} outside {}-{}".format(spec, lo, hi))
        out.update(range(a, b + 1, step))
    return out


class Cron:
    """A five-field cron line, numeric forms only (*, a, a-b, */n, a-b/n,
    lists) -- what every workflow here uses. Names (MON, JAN) raise rather than
    being guessed at. Day-of-month and day-of-week follow cron's rule: when
    both are restricted, either one matching is enough."""

    def __init__(self, expr):
        fields = expr.split()
        if len(fields) != 5:
            raise ValueError("cron needs five fields: " + expr)
        self.expr = expr
        self.minute = _field(fields[0], 0, 59)
        self.hour = _field(fields[1], 0, 23)
        self.dom = _field(fields[2], 1, 31)
        self.month = _field(fields[3], 1, 12)
        self.dow = {d % 7 for d in _field(fields[4], 0, 7)}
        self.dom_any = fields[2] == "*"
        self.dow_any = fields[4] == "*"

    def matches(self, t):
        if t.minute not in self.minute or t.hour not in self.hour or t.month not in self.month:
            return False
        dom_ok = t.day in self.dom
        dow_ok = (t.weekday() + 1) % 7 in self.dow     # cron: 0 = Sunday
        if self.dom_any or self.dow_any:
            return dom_ok and dow_ok
        return dom_ok or dow_ok


def latest_due(crons, now, lookback=LOOKBACK):
    """The latest whole minute at or before `now` that any of `crons` names,
    or None within `lookback`. A plain walk back a minute at a time: 11,520
    steps for a week and a day, a few milliseconds, and obviously right."""
    t = now.astimezone(UTC).replace(second=0, microsecond=0)
    stop = now - lookback
    while t >= stop:
        if any(c.matches(t) for c in crons):
            return t
        t -= datetime.timedelta(minutes=1)
    return None


def driven_workflows(workflows_dir=WORKFLOWS_DIR):
    """{file: [Cron, ...]} for every workflow with an active cron AND a
    workflow_dispatch trigger, except the clock itself. A new scheduled
    workflow is driven from the day it lands; test_workflow_clock names the
    current set so that is never a surprise."""
    out = {}
    for name in sorted(os.listdir(workflows_dir)):
        if not name.endswith((".yml", ".yaml")) or name == CLOCK_FILE:
            continue
        with open(os.path.join(workflows_dir, name)) as fh:
            text = fh.read()
        crons = cron_entries(text)
        if crons and dispatchable(text):
            out[name] = [Cron(c) for c in crons]
    return out


# ------------------------------------------------------------ decisions

def _ts(s):
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def _counts(run):
    """A SKIPPED RUN DID NOTHING EITHER (2026-12-22). The recorder skips itself after a
    failed deploy, and check-prices.yml when a person starts it: each would have stood
    for the slot it landed in, and the slot's own run would never have come."""
    return run.get("conclusion") not in ("cancelled", "skipped")


def owed(crons, runs, now):
    """The cron instant this workflow is owed a run for, or None. `runs` are
    the API's run objects (created_at, conclusion); any run created at or
    after the instant covers it unless it was cancelled."""
    due = latest_due(crons, now - GRACE)
    if due is None:
        return None
    for r in runs:
        created = _ts(r.get("created_at"))
        if created is not None and created >= due and _counts(r):
            return None
    return due


def deploy_owed(daily_runs, deploy_runs, now):
    """The finish time of the latest daily run that no deploy followed, once
    DEPLOY_WAIT has passed for workflow_run to do it, or None."""
    done = [r for r in daily_runs if r.get("status") == "completed" and _counts(r)
            and _ts(r.get("updated_at"))]
    if not done:
        return None
    finished = max(_ts(r["updated_at"]) for r in done)
    if now < finished + DEPLOY_WAIT or now - finished > DEPLOY_HORIZON:
        return None
    for r in deploy_runs:
        created = _ts(r.get("created_at"))
        if created is not None and created >= finished - DEPLOY_SLACK and _counts(r):
            return None
    return finished


def plan(workflows, runs_by_file, now):
    """[(file, key, why)] to dispatch now. `key` identifies the slot, so one
    clock run never dispatches the same slot twice while the API catches up."""
    out = []
    for name, crons in sorted(workflows.items()):
        # A workflow whose runs could not be read is skipped, never treated as
        # having none: "unknown" is not "owed" (the same rule as a failed
        # sport's frozen store partition). The next tick reads it again.
        if name not in runs_by_file:
            continue
        due = owed(crons, runs_by_file[name], now)
        if due is not None:
            out.append((name, "cron:" + due.isoformat(),
                        "cron slot {} has no run".format(due.strftime("%Y-%m-%d %H:%M UTC"))))
    if DAILY_FILE in runs_by_file and DEPLOY_FILE in runs_by_file:
        fin = deploy_owed(runs_by_file[DAILY_FILE], runs_by_file[DEPLOY_FILE], now)
        if fin is not None:
            out.append((DEPLOY_FILE, "deploy:" + fin.isoformat(),
                        "daily run finished {} and no deploy followed".format(fin.strftime("%H:%M UTC"))))
    return out


# ---------------------------------------------------------------- the API

class GitHub:
    """The two REST calls the clock makes, with GITHUB_TOKEN."""

    def __init__(self, repo, token, api="https://api.github.com"):
        self.repo, self.token, self.api = repo, token, api.rstrip("/")

    def _call(self, method, path, body=None, attempts=3):
        data = json.dumps(body).encode() if body is not None else None
        for i in range(attempts):
            req = urllib.request.Request(
                self.api + path, data=data, method=method,
                headers={"Authorization": "Bearer " + self.token,
                         "Accept": "application/vnd.github+json",
                         "X-GitHub-Api-Version": "2022-11-28",
                         "User-Agent": "sports-pulse-clock"})
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    raw = resp.read()
                    return json.loads(raw) if raw else None
            except urllib.error.HTTPError as exc:
                # 4xx is an answer, not a blip: a missing permission does not
                # fix itself on retry.
                if exc.code < 500 or i == attempts - 1:
                    raise
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                if i == attempts - 1:
                    raise
            time.sleep(5 * (i + 1))

    def runs(self, workflow):
        got = self._call("GET", "/repos/{}/actions/workflows/{}/runs?per_page=10".format(self.repo, workflow))
        return (got or {}).get("workflow_runs") or []

    def dispatch(self, workflow, ref=REF):
        self._call("POST", "/repos/{}/actions/workflows/{}/dispatches".format(self.repo, workflow),
                   {"ref": ref})


# ---------------------------------------------------------------- the loop

def _now():
    return datetime.datetime.now(UTC)


def tick(client, workflows, now, done, log=print):
    """One look: read each driven workflow's runs, dispatch what is owed.
    Returns (dispatched, errors). An API error is logged and the tick goes
    on: one bad call must not cost the other workflows their slot."""
    runs_by_file, errors, sent = {}, 0, 0
    for name in workflows:
        try:
            runs_by_file[name] = client.runs(name)
        except Exception as exc:       # noqa: BLE001 -- logged, the next tick retries
            errors += 1
            log("::warning title=Clock::could not list runs of {}: {}: {}".format(
                name, type(exc).__name__, exc))
    for name, key, why in plan(workflows, runs_by_file, now):
        if key in done:
            continue
        try:
            client.dispatch(name)
            done.add(key)
            sent += 1
            log("clock: dispatched {} -- {}".format(name, why))
        except Exception as exc:       # noqa: BLE001
            errors += 1
            log("::error title=Clock::could not dispatch {}: {}: {}".format(
                name, type(exc).__name__, exc))
    return sent, errors


def run(client, workflows, run_minutes=RUN_MINUTES, tick_seconds=TICK_SECONDS,
        now=_now, sleep=time.sleep, log=print):
    """Tick until run_minutes have passed, then dispatch the next clock run.
    Returns the process exit code: 1 when no API call succeeded all run (the
    token is wrong or the API is down), so the run shows red."""
    start = now()
    done, sent, ticks, bad_ticks = set(), 0, 0, 0
    last_beat = None
    try:
        while True:
            t = now()
            s, e = tick(client, workflows, t, done, log)
            sent, ticks = sent + s, ticks + 1
            bad_ticks += 1 if e and e >= len(workflows) else 0
            if last_beat is None or t - last_beat >= datetime.timedelta(hours=1):
                log("clock: {} -- tick {}, {} dispatched so far, driving {}".format(
                    t.strftime("%Y-%m-%d %H:%M UTC"), ticks, sent, ", ".join(sorted(workflows))))
                last_beat = t
            if t - start >= datetime.timedelta(minutes=run_minutes):
                break
            sleep(tick_seconds)
    finally:
        lived = now() - start
        if lived >= datetime.timedelta(minutes=MIN_CHAIN_MINUTES):
            try:
                client.dispatch(CLOCK_FILE)
                log("clock: ran {:.0f} min, {} dispatched; next clock run dispatched".format(
                    lived.total_seconds() / 60, sent))
            except Exception as exc:   # noqa: BLE001
                log("::error title=Clock::could not dispatch the next clock run ({}: {}); "
                    "clock.yml's cron entries will restart it".format(type(exc).__name__, exc))
        else:
            log("::error title=Clock::stopped after {:.0f} min, before {}: no successor "
                "dispatched, so a crash cannot loop; clock.yml's cron entries restart it".format(
                    lived.total_seconds() / 60, MIN_CHAIN_MINUTES))
    return 1 if ticks and bad_ticks == ticks else 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--run", action="store_true", help="tick for RUN_MINUTES, then chain")
    p.add_argument("--list", action="store_true", help="print the driven workflows and their crons")
    p.add_argument("--minutes", type=float, default=RUN_MINUTES)
    args = p.parse_args(argv)
    workflows = driven_workflows()
    if args.list or not args.run:
        for name, crons in workflows.items():
            print("{}: {}".format(name, ", ".join(c.expr for c in crons)))
        return 0
    ref = os.environ.get("GITHUB_REF_NAME")
    if ref and ref != REF:
        # A clock started on a branch would dispatch main's workflows from a
        # branch's copy of their schedule. Only main's clock runs.
        print("clock: started on {!r}, runs only on {!r}; nothing done".format(ref, REF))
        return 0
    token, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not token or not repo:
        print("::error title=Clock::GITHUB_TOKEN and GITHUB_REPOSITORY are required")
        return 1
    client = GitHub(repo, token, os.environ.get("GITHUB_API_URL", "https://api.github.com"))
    return run(client, workflows, run_minutes=args.minutes, log=lambda m: print(m, flush=True))


if __name__ == "__main__":
    sys.exit(main())
