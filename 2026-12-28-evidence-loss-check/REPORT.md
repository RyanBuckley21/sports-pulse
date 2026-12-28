# Can we lose evidence without noticing?

December 28, 2026. Read-only. Code read at `main` 0ffbe44; records at `main` 0ffbe44 and `claude/forward-test-data` 593b887.
Only ids, dates, times, statuses and "is it there" were read. No forecast, price, score, winner or result was printed, compared or kept.

## Conclusion

1. **Nothing is missing today.** Every game that should be in the forward test and the decision record is there.
2. **Detection is weaker than it looks, because the warnings reach nobody.** The jobs do notice many failures. They say so in a yellow note on a green run, or in a red run started by a robot account.
3. **Two records can be lost for good and also go unnoticed: the forward test's morning predictions and the decision record's first page of the day.** The morning prices are third. The rest can be rebuilt or already has a second copy.
4. **Recommendation: one small daily check, in its own file, that turns red when one of those three is missing.** It cannot bring back a lost day. It limits an unnoticed fault to about a day or two. It is not urgent. Have it in place before the August 2027 season change.
5. **First, a free test that could change this design:** did Ryan get GitHub's failure email for "Capture NBA prices", December 24, 7:22 PM Eastern?

## What is on file

| Record | Period | Should be there | Is there |
| --- | --- | --- | --- |
| Forward test, morning (the one that counts) | Dec 22-28 | 79 games | 79 |
| Forward test, settled | same | 72 finished games | 72 |
| Decision record, first page of the day | Dec 22-28 | 79 games | 79 |
| Decision record, results | to Dec 27 | every finished game | all |
| Morning prices, a purchase on file | Dec 3-28 | 52 league days | 52 |
| NBA hourly prices, at least one before tip | Nov 12-Dec 27 | 308 games | 308 |
| Ledger, a row for the day | Nov 10-Dec 27 | 95 league days | 94; the other is the NBA Cup final, not graded by design |
| Ledger, picks still PENDING with no grade on any date | since the first graded day | 0 | 0. Eight old PENDING labels (college, December 12 and 13) are games graded later on their own dates |
| Picks on the last committed board that never reached the ledger | same | 0 of 301 | 0 |

The forward test and decision record are one week old, so "nothing lost" there is a short history, not a rate. "On file" does not mean "usable":
the morning price runs of December 22 and 23 are on file, but the recorder's page check for them is marked incomplete.
On December 11 (NBA) and 12 (college) the purchase ran and matched no game on the board.

## Who hears about a failure

- **Warnings on green runs.** GitHub sends no message for these. The existing "whole day's grading is missing" alarm works this way.
  In December it spoke on 10 of 288 deploys, 15 warnings, **all false and all about December 11**: 10 for the NBA Cup final, which is not graded,
  and 5 for college, which had no game that day. No project document mentions them.
- **Red runs.** GitHub's documentation says messages go to the person who triggered the run, or for a schedule to the last person who edited it.
  Since December 6 our clock starts most slots as `github-actions[bot]`. The two failed recorder runs on December 25 were both the bot's.
  **Inference, not tested:** no person is told about those. I read the documentation through a search summary, because its site is blocked from this machine.
- **Steps allowed to fail.** Four of five grading steps, the boost log, the price purchase and the paper log leave the job green when they fail.
- **Weekly report.** It lists games with no decision, on Tuesdays. It has to be opened, and it runs in the same workflow it reports on.

From December 1 to 28, 5 of 1,042 runs failed, clock excluded (274 scheduled, 606 dispatched, 162 following another run).

## What can be lost for good

| Failure | Gone for good? | Who would notice now | Verdict |
| --- | --- | --- | --- |
| **#75, #3 Forward test makes no morning predictions** (whole run, one league, or a game listed as `unknown` on a green run) | **Yes.** It must be written before the game | Nobody. A missing day appears nowhere, and the 95% condition cannot see it | **Real gap** |
| **#3 Recorder misses the first page of the day** | **Yes.** The page is overwritten | Weekly report, within 7 days | **Gap**, softened by four slots a day |
| **#35 Morning price purchase fails** | **Yes**, for that morning's books | Nobody directly; the step may fail quietly | **Smaller gap.** Up to four tries a day when a failed try was free |
| #35 A league's prices stop matching | Partly. The purchase is paid once and kept by game | The run row names the unmatched games | Minor. Check that something matched; a few unmatched names are normal in bowl season |
| #35 A day with no NBA prices | Partly | Nobody | **Covered well enough.** 16 tries a day. The forward test separately keeps two DraftKings prices a day and the close |
| #35 Boost log missed | Yes, but low value | Nobody | **Leave.** "No ticket" is often right: December 8 had 4 priced legs and no ticket worth naming |
| #35 PENDING pick nobody grades again | **No.** Board is in git history, score is public | Nobody | **Leave.** 0 ungraded now; a hand re-grade fixes it |
| **#82 Short first answer from a scoreboard** | **No**, same reason. The September college case (12 of 17 left out) was re-graded | NFL warns; NBA and college do not | **Leave.** 0 of 301 now |
| #35 Who's Hot board fails | Not evidence | The page says so | Leave |

**#75, more exactly.** The frozen verdict must not change and does not need to. Coverage against the full schedule can be worked out at any later date
from public schedules, so nothing is lost by not printing it today. What can be lost is the predictions themselves.

**The forward test's morning has one try.** Predictions count as morning only from 12:45 to 16:30 UTC. One slot falls inside (13:05); the next, 17:00, is too late.
From December 23 to 28 GitHub's own late copy never arrived inside the window: 0 of 6 days. The clock does not repeat a failed run.

**The most predictable failure is already on the calendar (#18).** Each league stops predicting at its first game next season unless an approved file is in place.
That failure would be red, started by the bot, every day.

## How much would a loss matter?

| | One lost day | One unnoticed week |
| --- | --- | --- |
| NBA (needs 1,535 games) | about 0.5% | about 3% |
| NFL (needs 1,070) | up to about 1.3% (a full Sunday) | about 1.5% |
| College (needs 1,090) | up to about 5% (a full Saturday) | about 5% |

These are my estimates from normal schedules. A random lost day mostly makes the test take longer. A long outage tied to one kind of game could also
tilt the sample, and the frozen 95% condition would not show it. That is the case worth catching.

## Options

| Option | Stops the loss? | Reaches Ryan? | Cost | View |
| --- | --- | --- | --- | --- |
| A. Nothing | No | Only if someone looks | None | Defensible: no loss on file |
| B. Add checks to the deploy's alarm | No | **No.** Same unread warnings, already 15 for 15 false | Small | Reject |
| **C. One daily check in its own file** | No; limits it to 1-2 days | **Yes, if the email test passes** | Small | **Recommend** |
| D. A second morning try for the forward test | **Yes, for brief outages** | n/a | One schedule line | Hold. It touches a protected experiment, needs separate approval, and one lost day is under 1% for the NBA |
| E. Outside monitoring service or a daily Claude task | No | Yes | An account, or daily AI use | Reject for now |

### What C would be

- One workflow file with **a schedule and no manual trigger**. That keeps it off our clock, which only drives workflows that have both, so it does not share the clock's failure, and GitHub credits the run to a person. It still shares GitHub itself.
- Read-only permission, no key, no credit, no AI. It changes no record and touches no protected file or branch.
- For the last two days it asks ESPN which ordinary games finished, then whether each has a morning prediction and a first-page decision, matched **by game id and not by day** so a moved game is not a false alarm. For prices it asks for a successful purchase with at least one match.
- Missing means red. An unreadable schedule after several tries is also red, never "fine".
- It prints ids and counts only, never a forecast or result.

**Upkeep.** About 90 lines and one offline test. One or two edits a year: a league added or paused, and play-in and playoff game types. Under a minute of free machine time a day.

**False alarms.** `replay.py` applied a day-level version to every league day on file: forward test 13, decisions 13, prices 48. It fired on none.
Taking away any whole day made it fire every time, and so did taking away one game from the first two. 74 clean checks still allow a true rate up to about 4% per check, and they overlap, so this is weak comfort.
My judgment is 2 to 5 false alarms a year: ESPN outages, special games, unusual reschedules, GitHub's own faults. A real gap would send at most two messages.
The replay is not the finished check: it did not test matching prices, email, or an ESPN outage. The price rule as described ("at least one match") would have fired on December 11 and 12. December 11 is excused as the Cup final. December 12, one college game that matched nothing, is a true hit.

**What it would not catch.** GitHub being down or skipping the check for more than two days; rows that exist but are wrong; a game missing from ESPN's own schedule; anything in time to save that same day.

## Strongest objection

It is infrastructure for a loss that has not happened, and it cannot undo one. If Ryan or Claude looks at the forward test every few days anyway, option A costs little.
I still favor C because the forward test runs into 2028, is the only evidence nobody can recreate, is not shown on the site, and has a known failure date each autumn.

## Recommended order

1. Ryan looks for GitHub's email about the December 24, 7:22 PM Eastern failure (a schedule run, credited to Ryan). If there is one, look also for December 25, 5:29 and 9:12 AM (the bot's runs). The first proves C would reach Ryan; the absence of the others proves the present gap.
2. If the first email never came, fix the GitHub notification setting before building anything.
3. If Ryan approves, build C as one ordinary pull request. Leave #35's other parts, #75's report supplement and #82 alone.

## Limits

- The run history covers December 1 to 28 only. Rates of rare failures from four weeks are rough.
- The board check used the last committed board for each game. A pick withdrawn before that, or shown only on an uncommitted build, is not in it.
- ESPN is both the source of the records and the schedule they were checked against, so a game ESPN never listed is invisible here.
- NFL decision rows use another id system, so `coverage.py` matches them by day and count, not by game: 1, 3, 2, 9 and 1 games, 16 of 16.

## Reproduce

`python3 schedule.py 2026-11-10 2026-12-28 sched.json`, then `python3 coverage.py REPO sched.json` and `python3 replay.py REPO sched.json`.
`REPO` is a full clone at `main` 0ffbe44 with `origin/claude/forward-test-data` at 593b887. `alarm_history.py` needs a list of runs from the Actions API.
The schedule file is not published here; a later download will show today's games as finished.
