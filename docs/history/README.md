# History: the index

**An archive, not instructions, and nothing loads it by itself.** It keeps the measurements, incidents,
failed ideas and reasons behind the current rules, word for word as they stood on December 26, 2026.
Entries are not kept up to date or rewritten. Current rules are in [`CLAUDE.md`](../../CLAUDE.md) and
`.claude/rules/`, open work in [`docs/backlog.md`](../backlog.md).

**Two things in the archive not to repeat:**

- It advises `git checkout -- data/` after a local run. That can discard unrelated work. Use a scratch
  worktree (`README.md`, "Running it").
- It says the NFL model "carries no information the closing price does not". The measurement was +0.01
  points with a range of −2.5 to +2.4 on the Signal Score's picks: no edge shown, not proof of none.

| File | What is in it |
| --- | --- |
| [`working-agreement.md`](working-agreement.md) | The old instructions in full: commands, invariants, conventions, git, lessons. Superseded |
| [`operations.md`](operations.md) | MLB and the EPL stood down, the clock, the overnight hold, feed and grading incidents |
| [`betting.md`](betting.md) | Every search for an edge, the owner's constraints measured, boosts, the ticket log, line shopping |
| [`picks-and-offers.md`](picks-and-offers.md) | Picks, Parlay, Track record and the offer calculator, review by review |
| [`records-and-experiments.md`](records-and-experiments.md) | The decision record, learning reports, later price checks, the forward test, paper decisions |
| [`nfl.md`](nfl.md) | The win model, its inputs, the starter and missing-file repairs, the calibration watch |
| [`nba.md`](nba.md) | What the feed is, the backtest, the boards, live picks against the market |
| [`project-overview.md`](project-overview.md) | The longer sections of `README.md`: tabs in detail, key ideas, automation, caveats |
| [`verification.md`](verification.md) | The old `tools/verify/README.md`: the incident behind each suite and what was broken to test it |

A story worth keeping that fits neither a code comment nor a PR can be added here, dated, at the end of its file. Search before starting an idea: `grep -rn "<word>" docs/history`.

## Where each old section of `CLAUDE.md` went

Code comments cite some of these by title.

| Section | Now in |
| --- | --- |
| Start of every session | [`working-agreement.md`](working-agreement.md) |
| Commands | [`working-agreement.md`](working-agreement.md) |
| Non-negotiable invariants | [`working-agreement.md`](working-agreement.md) |
| Conventions the owner expects | [`working-agreement.md`](working-agreement.md) |
| Git / PR workflow | [`working-agreement.md`](working-agreement.md) |
| Lessons from previous sessions | [`working-agreement.md`](working-agreement.md) |
| Next up (set 2026-10-22 by the owner) | [`operations.md`](operations.md) |
| Stand MLB down — DONE 2026-10-25 (this branch) | [`operations.md`](operations.md) |
| Improve the moneyline picks with data | [`betting.md`](betting.md) |
| Add NBA — DONE: picks and leaderboards live since 2026-11-11 | [`nba.md`](nba.md) |
| Known drift and open items (begun 2026-09-26; each note carries its own date) | [`operations.md`](operations.md) |
| Prices and the Track record page | [`picks-and-offers.md`](picks-and-offers.md) |
| Shadow models and forward results | [`records-and-experiments.md`](records-and-experiments.md) |
| Paper-tracking fixes (2026-12-22) | [`records-and-experiments.md`](records-and-experiments.md) |
| The owner's betting constraints, measured (2026-11-10) | [`betting.md`](betting.md) |
| The Bets tab names the tickets (2026-11-12) | [`betting.md`](betting.md) |
| The offer calculator and its private journal (2026-12-24) | [`picks-and-offers.md`](picks-and-offers.md) |
| The boost-ticket log (2026-11-12) | [`betting.md`](betting.md) |
| NFL win probability: a predictor that learns, and is not an edge (2026-11-11) | [`nfl.md`](nfl.md) |
| Two questions in five seconds (2026-12-24) | [`picks-and-offers.md`](picks-and-offers.md) |
| The Picks tab (2026-12-22) | [`picks-and-offers.md`](picks-and-offers.md) |
| Later price checks and their 30-day study (2026-12-22) | [`records-and-experiments.md`](records-and-experiments.md) |
| The Picks tab's record and the learning reports (2026-12-22) | [`records-and-experiments.md`](records-and-experiments.md) |
| The grading review of 2026-12-22 | [`records-and-experiments.md`](records-and-experiments.md) |
| Two NFL inputs repaired (2026-12-22) | [`nfl.md`](nfl.md) |
| The card named the man it ruled out (2026-12-22) | [`nfl.md`](nfl.md) |
| The schedule names men who did not play (2026-12-22) | [`nfl.md`](nfl.md) |
| Missing evidence is not evidence that he played (2026-12-22) | [`nfl.md`](nfl.md) |
| An empty file is not good news (2026-12-22) | [`nfl.md`](nfl.md) |
| The forward test (forward-test.yml, 2026-12-22) | [`records-and-experiments.md`](records-and-experiments.md) |
| The refit's calibration watch (2026-12-22) | [`nfl.md`](nfl.md) |
| One standard for every performance figure (2026-12-22) | [`picks-and-offers.md`](picks-and-offers.md) |
| NBA picks against the market, per score band (2026-12-03) | [`nba.md`](nba.md) |
| Line shopping (2026-12-03) | [`betting.md`](betting.md) |
| Every tab says when its data was built (2026-11-16) | [`picks-and-offers.md`](picks-and-offers.md) |
| The clock (2026-12-06) | [`operations.md`](operations.md) |
| The overnight hold (2026-12-12) | [`operations.md`](operations.md) |
| College football dropped out of two pages (2026-12-25) | [`operations.md`](operations.md) |
| Bowl dates (2026-12-15) | [`operations.md`](operations.md) |
| The Bets tab opens on the soonest day with bets (2026-12-06) | [`picks-and-offers.md`](picks-and-offers.md) |
| Only bets worth their stake (2026-12-07) | [`betting.md`](betting.md) |
| Searched for a positive-ROI moneyline rule (2026-12-07) | [`betting.md`](betting.md) |
| First real ROI (2026-10-29): CFB is negative | [`betting.md`](betting.md) |
| A later run may not undo a day (2026-12-27) | [`operations.md`](operations.md) |
| College prices stamped after kickoff (2026-12-27) | [`operations.md`](operations.md) |
| Open items as last listed (2026-12-26) | [`operations.md`](operations.md) |
| Operational items (2026-12-26) | [`operations.md`](operations.md) |
| docs/backlog.md: the gap assessment (2026-12-22) | [`records-and-experiments.md`](records-and-experiments.md) |
| docs/backlog.md: items 12 to 14, fixed | [`records-and-experiments.md`](records-and-experiments.md) |

The suites in `tools/verify/` cite sections of their README by title: those are in [`verification.md`](verification.md), under the same titles.
