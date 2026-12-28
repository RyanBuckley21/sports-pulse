---
paths:
  - ".github/workflows/**"
  - "workflow_clock.py"
  - "slate_clock.py"
---

# Workflows, the clock and slate dates

Invariants 3, 7, 9, 10 and 14 in `CLAUDE.md` live in these files. Each header records why its crons,
timeouts and permissions are what they are. Evidence: `docs/history/operations.md`.

- **The cron lines are the schedule.** `clock.yml` reads them and dispatches any slot with no run, so a
  new scheduled workflow with a `workflow_dispatch` trigger is driven automatically. GitHub's own late
  copy still arrives, up to about 13 hours later, so **every driven workflow must be safe to run twice**.
- **`record-watch.yml` has no `workflow_dispatch` on purpose.** The clock would then start it as
  `github-actions[bot]`. A failed scheduled run is known to be mailed to Ryan; for the bot's that is
  unverified. It also has to work when the clock doesn't.
  A new record that can't be made again is added to `tools/record_watch.py`.
- To stop the clock, **disable the workflow**. Cancelling a run past 30 minutes dispatches its successor.
  It holds a runner all day, which costs nothing on a public repository: if this one ever goes private,
  stop the clock first. It is one chained job: never dispatch a second.
- **The daily job grades and rebuilds nothing between midnight and 4 AM Eastern** (`grading_hold`, its first
  step), and neither does the night's NBA box-score capture (`tools/capture_nba_replay.py`). Keep that
  job's cron entries out of the window. Other workflows are not held: deploys, NBA prices and the forward
  test may run then.
- Crons are in UTC and **don't shift with US DST**. The reasoning is in `daily-stats-and-grade.yml`.
- **What `GITHUB_TOKEN` can start:** a push made with it starts nothing. A `workflow_dispatch` or
  `repository_dispatch` made with it does start a workflow, which is how the clock works, but
  `workflow_run` listeners don't fire when that run ends (measured 2026-12-07). So the daily job
  dispatches the deploy itself once everything is committed; the clock's own deploy rule is the fallback, so keep both.
- `deploy-pages.yml`'s grading alarm lists its sports by hand, because it runs before `pip install`. A new
  graded sport must be added there or nobody is watching it.
- Only MLB's grading step is strict. The others are `continue-on-error`, for reasons in the header. A
  **refused** grading run (it would undo results on file) is the exception: the daily job's last step reads
  every grader's `refused` output and ends the job red. A new graded sport is added there too.
- MLB's capture crons, training-capture alarm and grading alarm are switched off in place, to be restored
  together (`docs/leagues.md`).
- **The browser job is pinned to `ubuntu-24.04`.** Move the image and the Playwright pin together or not
  at all: `ubuntu-latest` once left it red without running a check.
- CI finds suites by glob, blocks the network, and fails on a changed committed file.
