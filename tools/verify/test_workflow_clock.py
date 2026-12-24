"""Regression tests for workflow_clock.py and clock.yml: the job that runs the
scheduled workflows when their cron lines say, because GitHub's scheduler
lands them hours late.

Run: python3 -m tools.verify.test_workflow_clock   (from the repo root)

WHY THIS IS PINNED. From 2026-11-22 to 12-06 the daily update's 5 AM ET entry
first ran at 12:40 PM ET or later on 13 of 15 days, and the hourly NBA capture
ran 1-4 of its 16 times a day. Every run was green. The clock dispatches what
cron should have started, and every way it can go wrong is silent too: a slot
it thinks is covered never runs, a slot dispatched every tick floods the
queue, a crash that re-dispatches itself loops, a commented-out cron that
reads as live revives a stood-down sport's capture.

Pinned here:
  1. The crons it reads are exactly PyYAML's parse of every workflow in the
     repo (commented entries are not schedules), and the driven set is named.
  2. Cron semantics: ranges, steps, lists, day-of-week (0 = Sunday), cron's
     day-of-month OR day-of-week rule, and names refused rather than guessed.
  3. The latest due slot, at the boundaries: exactly on a slot, a minute
     before, the grace period, and a weekly cron found across days.
  4. Owed: on the REAL runs of 2026-12-06, which slots had no run; a cancelled
     run covers nothing; any other run created after the slot does, failed or
     not (a failure is the next entry's job, as under cron).
  5. Deploy after the daily run: only when no deploy followed within the wait,
     never for a run older than the horizon.
  6. A tick dispatches each owed slot ONCE even while the API still lists the
     old runs; one workflow's API error does not cost the others their slot; a
     failed dispatch is retried next tick.
  7. The chain: a run that lived RUN_MINUTES dispatches its successor; one that
     crashed before MIN_CHAIN_MINUTES does not (no crash loop); exit 1 when no
     API call ever succeeded.
  8. A clock started on a branch does nothing.
  9. clock.yml: dispatch permission, one-at-a-time concurrency, a timeout
     between the script's run and GitHub's 360-minute ceiling, restarter
     crons; every driven workflow queues rather than overlaps.

THE DATA IS REAL: clock_runs_fixture.json is the Actions API's run list for the
four driven workflows, captured 2026-12-06 and trimmed to the fields read.
Where a branch needs a state the capture did not have (a cancelled run, a
deploy that did not follow), the test edits the one field that branch reads, on
a copy, and says so beside the check. The workflow files are the repo's own.
No network: the API client is a fake that records its calls.

FOUND BY THIS SUITE, before it ever ran in Actions: a workflow whose run list
could not be read was planned as though it had no runs, and dispatched.
"Unknown" now skips the workflow for that tick.

Sabotage-checked 2026-12-06 (PYTHONDONTWRITEBYTECODE=1, under the offline
guard, source byte-identical after), counts measured, of 40:
  commented cron lines read as live (regex and skip)       5 fail
  day-of-week read as Python's weekday() (Monday = 0)      4 fail
  cron's day-of-month OR day-of-week rule made AND         1 fail
  no grace period                                          1 fail
  a cancelled run counts as covering                       1 fail
  the deploy wait removed                                  1 fail
  the deploy horizon removed                               1 fail
  the per-run `done` set ignored (dispatch every tick)     1 fail
  a successor dispatched however short the run             1 fail
  the branch guard removed                                 1 fail
  an unreadable run list planned as "no runs"              1 fail
"""

import contextlib
import copy
import datetime
import io
import json
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _ROOT)

import yaml  # noqa: E402

import workflow_clock as wc  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
UTC = datetime.timezone.utc
checks = {"pass": 0, "fail": 0}
failures = []


def ok(name, cond, detail=""):
    if cond:
        checks["pass"] += 1
    else:
        checks["fail"] += 1
        failures.append(name + (": " + str(detail)[:300] if detail else ""))


def at(s):
    return datetime.datetime.fromisoformat(s).replace(tzinfo=UTC)


with open(os.path.join(HERE, "clock_runs_fixture.json")) as fh:
    RUNS = json.load(fh)["runs"]

# 1. The crons are the workflows' own, exactly as YAML reads them.
wf_dir = wc.WORKFLOWS_DIR
mismatch, dispatch_mismatch = [], []
for name in sorted(os.listdir(wf_dir)):
    if not name.endswith(".yml"):
        continue
    text = open(os.path.join(wf_dir, name)).read()
    doc = yaml.safe_load(text)
    on = doc.get("on", doc.get(True)) or {}       # YAML 1.1 reads `on:` as True
    want = [e["cron"] for e in (on.get("schedule") or [])] if isinstance(on, dict) else []
    if wc.cron_entries(text) != want:
        mismatch.append((name, wc.cron_entries(text), want))
    if wc.dispatchable(text) != (isinstance(on, dict) and "workflow_dispatch" in on):
        dispatch_mismatch.append(name)
ok("the crons read are PyYAML's parse of every workflow file", not mismatch, mismatch)
ok("  and so is the workflow_dispatch trigger", not dispatch_mismatch, dispatch_mismatch)
driven = wc.driven_workflows()
ok("the driven set: every scheduled, dispatchable workflow but the clock itself",
   sorted(driven) == ["capture-nba-prices.yml", "check-prices.yml", "daily-stats-and-grade.yml",
                      "deploy-pages.yml", "forward-test.yml", "record-picks.yml", "refit-nfl-winprob.yml"], sorted(driven))
ok("  capture-training-data's commented-out crons are not a schedule (MLB is stood down)",
   "capture-training-data.yml" not in driven
   and wc.cron_entries(open(os.path.join(wf_dir, "capture-training-data.yml")).read()) == [])

# The sections below replay the real runs of 2026-12-06, captured before
# forward-test.yml, record-picks.yml and check-prices.yml existed, so they read the four workflows those runs are of.
driven = {name: crons for name, crons in driven.items() if name in RUNS}

# 2. Cron semantics.
nba = [wc.Cron(e) for e in ("20 13-23 * * *", "20 0-4 * * *")]
ok("an hourly range matches its ends and nothing outside",
   all(any(c.matches(at("2026-12-06T%02d:20" % h)) for c in nba) for h in list(range(13, 24)) + list(range(0, 5)))
   and not any(c.matches(at("2026-12-06T%02d:20" % h)) for c in nba for h in range(5, 13))
   and not any(c.matches(at("2026-12-06T13:21")) for c in nba))
refit = wc.Cron("37 11 * * 2,3")
ok("day-of-week: '2,3' is Tuesday and Wednesday (cron counts from Sunday = 0)",
   refit.matches(at("2026-12-08T11:37")) and refit.matches(at("2026-12-09T11:37"))
   and not refit.matches(at("2026-12-07T11:37")) and not refit.matches(at("2026-12-10T11:37")))
ok("  and 7 is Sunday too", wc.Cron("0 9 * * 7").matches(at("2026-12-06T09:00"))
   and wc.Cron("0 9 * * 0").matches(at("2026-12-06T09:00")))
ok("steps: '*/15' and '5/20'",
   [m for m in range(60) if wc.Cron("*/15 * * * *").matches(at("2026-12-06T10:%02d" % m))] == [0, 15, 30, 45]
   and [m for m in range(60) if wc.Cron("5/20 * * * *").matches(at("2026-12-06T10:%02d" % m))] == [5, 25, 45])
both = wc.Cron("0 12 1 * 1")       # the 1st of the month, OR any Monday
ok("both day fields restricted: either one matching is enough (cron's rule)",
   both.matches(at("2026-12-01T12:00")) and both.matches(at("2026-12-07T12:00"))
   and not both.matches(at("2026-12-08T12:00")))
refused = []
for bad in ("0 12 * * MON", "61 * * * *", "0 12 * *", "0 */0 * * *"):
    try:
        wc.Cron(bad)
    except ValueError:
        refused.append(bad)
ok("names, out-of-range values, missing fields and a zero step are refused",
   len(refused) == 4, refused)

# 3. The latest due slot.
daily = driven["daily-stats-and-grade.yml"]
ok("latest due: the afternoon reads the day's last entry (15:40)",
   wc.latest_due(daily, at("2026-12-06T19:00")) == at("2026-12-06T15:40"))
ok("  exactly on a slot is that slot; a minute before is the day before's last",
   wc.latest_due(daily, at("2026-12-07T10:00")) == at("2026-12-07T10:00")
   and wc.latest_due(daily, at("2026-12-07T09:59")) == at("2026-12-06T15:40"))
ok("  a weekly cron is found across days (Sunday reads Wednesday's refit)",
   wc.latest_due([refit], at("2026-12-06T19:00")) == at("2026-12-02T11:37"))

# 4. Owed, on the real runs of 2026-12-06.
now = at("2026-12-06T19:50")
ok("19:50 UTC on 12-06: the daily update is covered (runs at 18:35 and 19:43 follow 15:40)",
   wc.owed(daily, RUNS["daily-stats-and-grade.yml"], now) is None)
ok("  the NBA capture is owed its 19:20 slot (its last run was 07:50)",
   wc.owed(nba, RUNS["capture-nba-prices.yml"], now) == at("2026-12-06T19:20"))
ok("  Wednesday's refit is covered by the run that landed Thursday",
   wc.owed([refit], RUNS["refit-nfl-winprob.yml"], now) is None)
ok("next morning: 10:02 is owed 10:00; 10:01 is still inside the grace period",
   wc.owed(daily, RUNS["daily-stats-and-grade.yml"], at("2026-12-07T10:02")) == at("2026-12-07T10:00")
   and wc.owed(daily, RUNS["daily-stats-and-grade.yml"], at("2026-12-07T10:01")) is None)
# Edited copy: the two runs after 15:40 marked cancelled (`conclusion`, the
# only field that branch reads).
cancelled = copy.deepcopy(RUNS["daily-stats-and-grade.yml"])
for r in cancelled:
    if r["created_at"] >= "2026-12-06T15:40":
        r["conclusion"] = "cancelled"
ok("a cancelled run covers nothing: the 15:40 slot is owed again",
   wc.owed(daily, cancelled, now) == at("2026-12-06T15:40"))
# Edited copy: the same two runs marked failed.
failed = copy.deepcopy(RUNS["daily-stats-and-grade.yml"])
for r in failed:
    if r["created_at"] >= "2026-12-06T15:40":
        r["conclusion"] = "failure"
ok("  a failed run does cover its slot (no retry loop; the next entry runs, as under cron)",
   wc.owed(daily, failed, now) is None)

# 5. Deploy after the daily run.
deploys = RUNS["deploy-pages.yml"]
dailies = RUNS["daily-stats-and-grade.yml"]
ok("the real 19:44 deploy followed the 19:44 daily run: nothing owed",
   wc.deploy_owed(dailies, deploys, at("2026-12-06T19:55")) is None)
# Edited copy: the workflow_run deploy that followed removed (the case where
# workflow_run does not fire for a clock-dispatched run).
no_follow = [r for r in deploys if r["created_at"] != "2026-12-06T19:44:29Z"]
ok("no deploy followed: owed once the wait has passed, not before",
   wc.deploy_owed(dailies, no_follow, at("2026-12-06T19:47")) is None
   and wc.deploy_owed(dailies, no_follow, at("2026-12-06T19:50")) == at("2026-12-06T19:44:26"))
ok("  never for a daily run older than the horizon (a cold start does not redeploy history)",
   wc.deploy_owed(dailies, no_follow, at("2026-12-07T02:00")) is None)
# Edited copies: a deploy created 30 s, then 3 min, before the run's last update.
just_before = no_follow + [{"created_at": "2026-12-06T19:43:56Z", "conclusion": "success", "status": "completed"}]
too_early = no_follow + [{"created_at": "2026-12-06T19:41:26Z", "conclusion": "success", "status": "completed"}]
ok("  a deploy inside the slack counts; one started minutes before the run finished does not",
   wc.deploy_owed(dailies, just_before, at("2026-12-06T19:50")) is None
   and wc.deploy_owed(dailies, too_early, at("2026-12-06T19:50")) == at("2026-12-06T19:44:26"))
# The daily job's own last step (2026-12-22): a deploy created seconds before the run
# it belongs to is marked finished, so the clock must not start a second.
own = no_follow + [{"created_at": "2026-12-06T19:44:23Z", "conclusion": None, "status": "in_progress"}]
ok("  the deploy the daily job starts itself, seconds before it ends, is that deploy",
   wc.deploy_owed(dailies, own, at("2026-12-06T19:50")) is None)
with open(os.path.join(wf_dir, "daily-stats-and-grade.yml"), encoding="utf-8") as fh:
    job = yaml.safe_load(fh)
steps = job["jobs"]["grade-and-regenerate"]["steps"]
names = [s.get("name") for s in steps]
publish = steps[names.index("Publish the site now")] if "Publish the site now" in names else {}
ok("the daily job publishes the site itself, after its commit",
   publish and names.index("Publish the site now") > names.index("Commit stats and signals"), names)
ok("  deploy-pages, on main", "/actions/workflows/deploy-pages.yml/dispatches" in publish.get("run", "") and "ref=main" in publish.get("run", ""))
ok("  only once the commit worked, and only for the clock's runs (workflow_run deploys the others)",
   all(w in publish.get("if", "") for w in ("steps.commit_stats.outcome == 'success'", "github.event_name == 'workflow_dispatch'", "github.actor == 'github-actions[bot]'")), publish.get("if"))
ok("  a failed dispatch is a warning, never a failed job", "|| echo \"::warning" in publish.get("run", ""))
ok("  it may dispatch, and deploy-pages may be dispatched", job["permissions"] == {"contents": "write", "actions": "write"}
   and "workflow_dispatch" in (lambda d: d.get("on") or d.get(True))(yaml.safe_load(open(os.path.join(wf_dir, "deploy-pages.yml")))))
running = copy.deepcopy(dailies)
running[0]["status"], running[0]["conclusion"] = "in_progress", None
ok("  a daily run still in progress is not finished", wc.deploy_owed(running, no_follow, at("2026-12-06T19:50"))
   != at("2026-12-06T19:44:26"))

# The whole plan at one instant.
p = wc.plan(driven, RUNS, now)
ok("plan at 19:50 on 12-06: only the NBA capture", [x[0] for x in p] == ["capture-nba-prices.yml"], p)


# 6. Ticks, with a fake client.
class Fake:
    def __init__(self, runs, fail_list=(), fail_dispatch=()):
        self.data, self.fail_list, self.fail_dispatch = runs, set(fail_list), set(fail_dispatch)
        self.sent, self.listed = [], 0

    def runs(self, name):
        self.listed += 1
        if name in self.fail_list:
            raise OSError("HTTP 502")
        return self.data.get(name, [])

    def dispatch(self, name, ref=wc.REF):
        if name in self.fail_dispatch:
            raise OSError("HTTP 403: Resource not accessible by integration")
        self.sent.append(name)


log = []
morning = at("2026-12-07T10:05")
fake = Fake(RUNS)
done = set()
wc.tick(fake, driven, morning, done, log.append)
first = list(fake.sent)
wc.tick(fake, driven, morning + datetime.timedelta(minutes=3), done, log.append)
ok("10:05 on 12-07: the daily update and the NBA capture's 09:20 slot dispatched once",
   sorted(first) == ["capture-nba-prices.yml", "daily-stats-and-grade.yml"], first)
ok("  a second tick on the same stale run list dispatches nothing again", fake.sent == first, fake.sent)
fake = Fake(RUNS, fail_list={"capture-nba-prices.yml"})
log = []
wc.tick(fake, driven, morning, set(), log.append)
ok("one workflow's list call failing does not cost the others their slot",
   fake.sent == ["daily-stats-and-grade.yml"] and any("::warning" in m and "capture-nba-prices" in m for m in log),
   (fake.sent, log))
fake = Fake(RUNS, fail_dispatch={"daily-stats-and-grade.yml"})
done, log = set(), []
wc.tick(fake, driven, morning, done, log.append)
fake.fail_dispatch = set()
wc.tick(fake, driven, morning + datetime.timedelta(minutes=3), done, log.append)
ok("a failed dispatch is logged as an error and retried on the next tick",
   any("::error" in m for m in log) and fake.sent.count("daily-stats-and-grade.yml") == 1, (fake.sent, log))


# 7. The chain.
class Clock:
    def __init__(self, start, crash_at=None):
        self.t, self.crash_at, self.start = start, crash_at, start

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += datetime.timedelta(seconds=s)
        if self.crash_at is not None and self.t - self.start >= datetime.timedelta(minutes=self.crash_at):
            raise RuntimeError("boom")


def chain(minutes, crash_at=None, runs=None, fail_list=()):
    fake = Fake(runs if runs is not None else RUNS, fail_list=fail_list)
    clk = Clock(at("2026-12-06T19:50"), crash_at)
    out, exc = [], None
    try:
        code = wc.run(fake, driven, run_minutes=minutes, now=clk.now, sleep=clk.sleep, log=out.append)
    except RuntimeError as e:
        code, exc = None, e
    return fake, code, exc, out


fake, code, _, out = chain(wc.RUN_MINUTES)
ok("a full run dispatches its successor once, at the end",
   fake.sent.count(wc.CLOCK_FILE) == 1 and fake.sent[-1] == wc.CLOCK_FILE and code == 0, (fake.sent[-3:], code))
fake, _, exc, out = chain(wc.RUN_MINUTES, crash_at=6)
ok("a crash six minutes in dispatches no successor (a crash must not loop)",
   exc is not None and wc.CLOCK_FILE not in fake.sent and any("no successor" in m for m in out), (fake.sent, out[-1:]))
fake, _, exc, out = chain(wc.RUN_MINUTES, crash_at=45)
ok("  a crash after MIN_CHAIN_MINUTES does chain", exc is not None and fake.sent.count(wc.CLOCK_FILE) == 1)
fake, code, _, _ = chain(10, fail_list=set(driven))
ok("exit 1 when no API call succeeded all run", code == 1, code)

# 8. A branch's clock does nothing.
saved = dict(os.environ)
try:
    os.environ["GITHUB_REF_NAME"] = "claude/some-branch"
    os.environ.pop("GITHUB_TOKEN", None)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = wc.main(["--run", "--minutes", "0"])
finally:
    os.environ.clear()
    os.environ.update(saved)
ok("a clock started on a branch exits 0 without touching the API",
   code == 0 and "runs only on 'main'" in buf.getvalue(), (code, buf.getvalue()))

# 9. clock.yml and the workflows it drives.
clock_doc = yaml.safe_load(open(os.path.join(wf_dir, wc.CLOCK_FILE)))
job = next(iter(clock_doc["jobs"].values()))
steps_text = json.dumps(job["steps"])
ok("clock.yml can dispatch (actions: write) and commits nothing (contents: read)",
   clock_doc["permissions"] == {"actions": "write", "contents": "read"}, clock_doc["permissions"])
ok("  one clock at a time, queued not cancelled",
   clock_doc["concurrency"] == {"group": "clock", "cancel-in-progress": False}, clock_doc["concurrency"])
ok("  its timeout sits between the script's run and GitHub's 360-minute ceiling",
   wc.RUN_MINUTES + 10 <= job["timeout-minutes"] < 360, job["timeout-minutes"])
ok("  it runs the script on a checkout that includes the script and the workflows",
   "workflow_clock.py --run" in steps_text and "workflow_clock.py" in json.dumps(job["steps"][0])
   and ".github/workflows" in json.dumps(job["steps"][0]))
clock_on = clock_doc.get("on", clock_doc.get(True))
ok("  it has restarter crons and can itself be dispatched (the chain)",
   bool(clock_on.get("schedule")) and "workflow_dispatch" in clock_on)
overlap = []
for name in driven:
    d = yaml.safe_load(open(os.path.join(wf_dir, name)))
    if not (d.get("concurrency") or {}).get("group"):
        overlap.append(name)
ok("every driven workflow has a concurrency group, so a second run of a slot queues, never overlaps",
   not overlap, overlap)

print("workflow clock: {} checks pass".format(checks["pass"]) if not checks["fail"]
      else "workflow clock: {} PASS, {} FAIL".format(checks["pass"], checks["fail"]))
for f in failures:
    print("  FAIL " + f)
sys.exit(1 if checks["fail"] else 0)
