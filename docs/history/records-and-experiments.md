# Records, learning reports, price checks and the forward test

> **Archive, not instructions.** Moved word for word from `CLAUDE.md` on December 26, 2026; only the `##` headings that name each note were added.
> Nothing here is kept up to date: a count, a status or an "open" item is as of its own date.
> Current rules are in [`CLAUDE.md`](../../CLAUDE.md), open work in [`docs/backlog.md`](../backlog.md).

How the decision record, the reports and the registered experiments came to work the way they do, and
what each review found.

## Shadow models and forward results

**Shadow models and forward results.** NBA, NFL and CFB challengers run
alongside the price-blind live models. Each has its own failure handling.
A missing challenger must leave the live pick intact. The daily job runs
`python3 roi_lab.py --capture` after line shopping. It rechecks the quotes
and records decisions including passes. Keep `data/paper_decisions.jsonl`,
`data/paper_promos.jsonl` and `data/paper_results.jsonl` append-only.
`tools/paper_tracking.py` freezes promos and records outcomes.
`tools/roi_dashboard.py` builds the comparison for Bets. Keep simulated
replays separate from forward results. Testing many variants can produce
a lucky winner. Require independent forward evidence before promotion.
See `SPORTS_PULSE_REVIEW.md` for the comparisons and uncertainty.

## Paper-tracking fixes (2026-12-22)

**Paper-tracking fixes (2026-12-22), from a review of the betting logic:**
- **One feed down no longer blocks every sport.** All three settlers (paper,
  boost log, line shop) save after their whole loop, so one sport's error
  discarded the others' results on every run. `boost_log.adapter_resolver` now
  catches a slate it cannot read, leaves that sport's games open and warns.
- **NBA box scores have their own slot, 09:20 UTC.** The net, garbage and paint
  models need last night's summaries before the 10:00 run freezes the day's
  comparison. No cron entry fell between 11:20 PM and 8:20 AM Eastern, and on
  8 of the 23 mornings 11-29..12-21 no late run filled the gap.
  `capture_nba_replay` also holds until 4 AM Eastern: a 00:20 run could mark
  the night done with a West Coast game unfinished. A missing summary now warns.
- **A pass names its gate.** "Outside reference range" (Pinnacle's price is
  outside −250..+100) and "Line pulled" were both logged as "No fresh pair".
- **One usable observation per game per Eastern day.** Repeats were 78% of the
  file; `compare_forward` gives the same answer without them on all 548 rows to
  12-22 (90 kept). **Usable means offered**: a game held back for its starter
  keeps being logged until a fresh quote comes after the hold, and so does one
  picked on an earlier day (`usable_quote`; found by the owner's reviewer
  2026-12-23, before any such row was on file).
- **Still true: the paper rule will almost never pick.** It needs a 3% modelled
  return (2 of 283 replayed picks) and a DraftKings price better than
  Pinnacle's chance (0 of the 66 graded leans with a snapshot). The gates were
  left alone. Do not read its empty record as a result either way.
- **Open:** a wrong cron order fails `test_roi_lab`, but if the 09:20 slot
  itself fails, those three models still miss that day (with a warning).

## Later price checks and their 30-day study (2026-12-22)

**Later price checks and their 30-day study (2026-12-22, `price_checks.py`,
`price_study.py`; owner-approved, BUILT AND SWITCHED OFF).** Noon and 6 PM Eastern and a
"Check prices now" link, on the free plan. To start: set
`line_shop.extra_checks.active: true`. The next run writes the first day (tomorrow) to
`data/price_study.jsonl`, and every extra check stops by itself 30 days later.

- **Corrected the same day, before anything was bought** (owner's reviewer: 10 failed
  assertions, 2 policy concerns, all reproduced on `81f79bf`). The lesson in all of
  them is one: *missing was read as an answer*. No bets because no check ran was "no
  improvement"; no closing price was "not better decisions"; three cards gone was
  "recorded"; no price read was "still good". Whatever you add here, ask what it says
  when nothing came back.
- **Corrected again on 2026-12-23, still before anything was bought** (the same reviewer:
  11 more, all reproduced on `dd5d250`). The rule that came out of it: *an answer belongs
  to a check only when its own record proves it*.
  - `decision_log.purchase` names the paid check behind every price, from the receipts
    (both price files), and never one whose price outlives it. What
    cannot be named stays on record and is in no comparison (`check_unknown` in `decision_log.audit`,
    `price_study.unplaced`, a blank page in `learning_report.one_look`).
  - **One question, one function**: whether a check is whole is `price_checks.held`, asked
    by the recorder, the job and the study. They used to ask apart and disagree. A page that
    went up after the prices ran out is a hole too.
  - **Added is not missed.** `added_bets` is the owner's list and the third-bet trigger.
    `missed_bets` is those whose 5 AM page of the same day had a verified NO BET.
    `compared`'s `same` means both answers verified, never both bought.
  - **An answer is held to what it was for, 5 AM's too** (`wanted` on every run row). An
    empty one on a day of games is `partial`. A morning row without `wanted` (all of them
    up to 2026-12-22) is lost: "its own record does not say enough to judge it".
  - **Nothing after a purchase may raise** (`line_shop.bought`, for both paths): a bad
    event costs that event, a bad answer that league. `charge` on a failed row is
    `charged`, `free` or `unknown`. The next run's free balance settles `unknown`, and
    when it cannot, the league is not bought twice.
- **And a third time that day** (the same reviewer: 5 findings, all reproduced on
  `b7a730e`; `test_price_study`, `test_line_shop` and `test_price_checks` pin each). *A label
  is not evidence, and nor is an estimate of ours*.
  - **A receipt is the game, the side's DraftKings price, Pinnacle's chance and the time.**
    The league and the minute used to do, so a bet counted with no receipt for its game, with
    one at -150 for a card at -112, and on a page up before the purchase. The page's own list
    of its checks proves nothing now. DraftKings moving after a purchase is still not a hole:
    the page then shows no confirmed price.
  - **`one_look` checks the 5 AM label against `line_prices.jsonl`** before the registered
    tests see it. `None` for the prices means "labels only" and is for tests; an empty file
    proves nothing. The tests' own code did not change (`method` f7db5b6affe5c583).
  - **`line_shop.Purse` keeps the provider's balance apart from what we allow for.** They
    were one number, so an unknown cost hid the next league's charge and it was bought twice.
    `credits_left` on a row is only ever the provider's, or None. `cost_from` on a run row is
    `balance` or `assumed` when the answer did not name its cost.
  - **Two calls lost in one job, one of them free, and neither is bought again**: the
    balance shows that one was charged and not which. A missed check costs less than one paid
    for twice.
  - **`closing_prices` asks first for whoever was left out last time** (`turn` rows in its
    file). `MOST` (60) counts requests, not games.
- **Day 30 ends all of it, the owner's button too** (his decision, 2026-12-23;
  `price_study.closed`), with the switch still on. The review link stays until the last
  report is written, and a later edit to the study's code no longer turns a run red
  (`price_study.over`). **`check` asks `due` again before every paid request**, by the clock
  at that moment: waits between tries run to minutes, and a tap at 11:59:55 PM bought two
  leagues on day 31. There is no extension: `register` and `begin` refuse a second start,
  so going on is a new study, and needs his word.
- **Both positions of the switch are tested** (`test_price_switch`, `price_job.py`).
  Never read `extra_checks.active` in a fixture: `price_day.OFF` and `ON` are the two.
- **A check is on record only WHOLE** (`decision_log.looks`: `expected`, `absent`,
  `complete`; `price_checks.holes`). One that is not is published and read once more,
  then is red, and the study counts it as lost.
- **An empty league is not a day off until something says so.** The build names the
  leagues that failed (`insights.games_failed`), and a game 5 AM priced that is gone
  from the noon list is `not_loaded`. Found rereading this, after the review.
- **Four findings, never two** (`price_study.finding`), and every average carries its
  count (`worth`). `became` says what happened to each scheduled check.
- **The third added bet writes `reports/price-checks/review.md` the same hour**, warns
  in the run, and deploys the page again with a link to it.
- **There is no evidence that it helps.** 0 of 2,665 in-range prices cleared the betting
  rule on 15 mornings. The plan says when to stop, and stopping is the likely end.
- **The plan and the arithmetic are digested** (`price_study.method`). Editing any
  function it lists, `prediction_cards.PRODUCTION` or `learning/price_checks.json`
  suspends the study and stops the buying. Before its first day, file a correction
  (`python3 price_study.py --register` adds a row); after it, that is a new study.
- **Two workflows on purpose.** The clock takes any run since a slot as that slot's run,
  so a tap at 12:01 would have cancelled noon. For the same reason a SKIPPED run no
  longer stands for its slot (`workflow_clock._counts`).
- **The job checks out `main`, never its own commit**: a queued run otherwise misses
  the rows of the one before it and buys twice.
- **A dispatch with the job's token wakes nothing**, so the job starts the deploy, then
  the recorder, then checks its own row is there (`--recorded`) and is red if not.
- **`look` rows** in `data/decisions/`: what a page said of every game at each paid
  check, or `missed`. `news()` also writes a row when a BET rests on a newer check.
  One bet a game still (`games`).
- **`learning_report.one_look`** keeps these pages out of the registered rule tests.

Open on it:
- **Only the switched-off path has run in Actions**: `check-prices.yml` 28 times from
  12-23 to 12-26, buying nothing each time; the button and `follow-bets.yml` never.
  After switching on: the first run writes `begin` and
  buys nothing; the next day read the noon run's summary, and that the recorder has a
  `look` row for it.
- **Credits return on the 1st; the hour is not given** and has not been seen. On a
  month's last day taps are held to the whole next month's checks as well. Left open:
  if they return after 10:40 AM Eastern and every spare one is gone, that morning goes
  without its check.
- **A game postponed after 5 AM looks like one that did not load**: that league's noon
  check is short by it, or red if it was the only one.
- **How a comparison runs out, and whether a 5 AM page beats it.** It ends 15 minutes after
  the OLDEST of three times: DraftKings' own stamp on its price, Pinnacle's on its, and the
  page's last look at DraftKings' price on ESPN; or at the start (`line_shop._shop`). So
  publishing is one part of the wait and the books' stamps are another: at capture the older
  of the two was already 15 to 179 seconds old (each day's median, 12-07 to 12-26, over
  the 602 snapshots that have both).
  - **12-24, 12-25 and 12-26, the first mornings on the faster path:** page up 45 to 48
    seconds after the capture, with 12.5 to 14.2 minutes left on each side it had confirmed.
  - **12-23, on the older path:** 6.4 minutes after, with 7.8 to 8.6 left.
  - December 22 was launch day (prices read 05:04:42 Eastern, first page recorded 08:18:33)
    and is not a measurement.
- **The raw log may be outside the provider's terms**: `docs/odds-data-storage.md`.
  Ask them before switching this on.
- The price-edge record (`line_shop.py --report`) still counts mornings only.
- ESPN is read every 2 minutes for an hour after a BET. It has no published terms.

## The Picks tab's record and the learning reports (2026-12-22)

**The Picks tab's record and the learning reports (2026-12-22, `decision_log.py`,
`learning_report.py`, `record-picks.yml`).** Owner: learn from bets AND passes,
with every decision written before the game. `decision_log` reads the PUBLISHED
page back (a rebuild a minute later can say something else) and appends to
`data/decisions/YYYY-MM.jsonl`. Rules that must hold:

- **One game, one count.** The primary decision is the first page built from 5 AM
  Eastern on game day. Later pages are kept as history. A BET is the exception:
  it counts from the first page that offered it, at that page's price.
- **No proof, no bet** (`offered`). A BET, or a boost ticket, needs the time the
  page went up and a price with at least a minute left (`PUBLISH_LAG`): GitHub
  stamps Last-Modified before readers have the page, by 7 seconds at the median
  and once by 41 over 120 deploys. Otherwise it is UNAVAILABLE.
- **Passes are graded as hypothetical, by the rule that passed (`code`)**, and
  never join the bets' return. Never reuse a `code` for a new rule. UNAVAILABLE
  has no outcome at all.
- **"Winner unclear" is decided in Python** (`card["unclear"]`) and the page and
  the record both read it. It is an abstention, never a wrong pick.
- **A game moved to another day is two entries**: the old day given back, the new
  day with its own decision and result. The first cut graded the old bet on the
  new day's score when it met the new date before the postponement.
- **Five reference promos often name one ticket. It is one result** (`tickets`).
- **`prediction_cards.RULE` is the betting rule's version.** Change the rule or
  `ALLOWANCE` and `test_learning_report` fails until RULE has a new date.
- **Money needs a price somebody could have had** (`learning_report.offer`). A
  return, evidence for a betting rule, or a bet in a test needs a page that could
  answer for that side: UNAVAILABLE is a forecast and nothing else. The first cut
  priced lists of picks off unconfirmed numbers, and with 100 UNAVAILABLE games it
  wrote itself a betting test, passed it and put it to the owner (his reviewer,
  2026-12-22). No return is printed for published picks without a verified price,
  which is all 401 of them so far.
- **A new rule is set beside what the page really recommended** (`against`,
  `recommended`), on any page of the game. Same side, same price: exactly zero. New,
  removed, changed side, other price, unchanged and unverified are counted apart.
- **Calibration is said against happened** (`calibrated`), never the gap to the
  market. It looks at the favored side, home teams and each band, because misses
  cancel. "No miss shown" is not a yes. Accuracy, calibration and performance
  against the market are three findings in three places.
- **A test's bar is its `place` in line, written on its registration** (`bar`). It
  used to be set when the test was read, by however many others had begun since.
- **A new paper test is not evidence**: question 9 still says NO CHANGE JUSTIFIED.
- **`withdraw` only on the day of registering.** `no-allowance` was withdrawn that
  way and replaced by `no-allowance-2`: same question, same plan, mended code.
- **The reports change nothing**, and a test checks that nothing reads them. A
  pattern has to clear a bar raised for the number of groups looked at and point
  the same way in both halves of its history. Steps and states:
  `learning/README.md`.
- **Real wagers never go here** (public repository). `tools/wager_log.py` keeps
  them on the owner's own machine.
- **A result is not a decision.** The reports keep four answers apart: who won,
  whether the chance was right, whether the price was good (against DraftKings'
  closing price, from `claude/forward-test-data`), and what it paid.
- **Another rule is tested by running it beside this one**, never by a search
  over old games: `proposals` in `learning/register.json`, ten fields each,
  replayed by `prediction_cards.judged(..., rule)` on the same pages from the day
  after it is registered to its last day (`in_test`), read once at its planned
  number. The owner decides.
- **A finished test stays finished** (`verdicts.jsonl`, beside the reports). The
  first cut checked only the start, so a game on January 1 could turn a rule
  rejected on December 31 into "Your decision" (found by the owner's reviewer).
  The day is the DECISION's, never the result's; nothing is read while a result
  can still be corrected; and the end of a test is judged by the last day the
  report has seen (`until`), not by the day it was written.
- **The report opens with the owner's ten questions and two more** (`QUESTIONS`, `answers`),
  then forecasts, bets, passes, what could not be judged and boosts, each apart.
  Yes or no needs 100 picks and 20 days and a range clear of zero. Passes count
  only on verified prices.
- **Old rows keep the word they were written with.** `decision_log.misread` lists
  the ones that said NO BET on prices nobody had confirmed (83 on 2026-12-22: 44
  on a comparison three hours old, 34 with no second book, 5 boosts). Reports read
  them as UNAVAILABLE and in no figure about passing.
- **A pattern past its bar becomes one test on paper** (`drafts`, one a weekly
  report). `reports/learning/registrations.jsonl` holds each as it began, with a
  fingerprint of its words and of the code that judges it (`method`). Either
  changes: Suspended, no verdict. So **editing that code needs a new id for every
  open test**, never an edited row, and `test_learning_report` fails until it has
  one. A test counts from the day after the report first saw it, whatever date it
  carries.
- **Nothing a later test does may reach one on file.** Its bar (`place`) and the
  published-pick cut-offs it reads (`cutoffs`) are in its own row, which is sealed.
  Twelve more tests, or new cut-offs in config.yaml, leave its games, bar and
  verdict as they were. Adopting another betting rule ends a test beside the old
  one with no verdict (`against`): it is never scored against the new one.
- **Leaving picks out is judged in wins against their prices**, not in money:
  leaving out anything at all saves the vig.
- **Clubs and situations** (`learning_patterns.py`, 2026-12-22). The furthest club is set
  beside 1,000 seasons of fair prices, over the number of leagues: one club in eighty
  always looks bad. Opponent strength reads earlier games only; an unrecorded day is not
  a rest day. A calibration miss past its bar becomes a `forecast` proposal, judged by log
  loss on future games.
- **An average at the close says how many it rests on** (`of_known`), and past
  `MAX_DARK` missing it supports nothing. `closing_prices.fill` asks for the missing ones
  again before a report, bets first. The registered tests never read those.
- **`learning_report.due` decides what to write**, not the workflow. The file is
  the record that a report was written; a missed Tuesday is made up on Wednesday.

Open on the learning process (reported to the owner, not changed):

- **The weekly NFL refit does not check calibration.** `nfl_winprob.refusal` asks
  for log loss better than always-home. Measured on 3,107 walk-forward games: a fit
  stretched to say 69.1% where it wins 63.1% passes. The live one is not like that
  (said 63.8%, won 63.1%, −0.7 [−2.5, +1.0]), though home teams come out 2.0 points
  too high [−3.6, −0.3].
- **The forward test's calibration condition is weak** (no band of 100 games off by
  2.6 standard errors). In simulation a model 2.7 points too sure passes 65% of the
  time at the NFL's planned number and 54% at the NBA's; 5 points too sure, 10% and
  2%. The protocol is fixed, so the learning report prints each forecaster's
  calibration beside it instead.
- **Other pages still price picks at the last price seen**: `signal_report`'s "At
  the price" lines, the Bets tab's score bands and its model comparison. They are
  records of the leans, not returns anyone could have had.

## The grading review of 2026-12-22

**The grading review of 2026-12-22** (owner: "an independent review ... identified
five potential grading defects"; the attached script never reached the session).
Sixteen checks written against 9d0e70d failed before a line was changed. The
fixes are above. The betting rule did not change: old and new `bet()` gave the
same answer to 45,000 made-up prices.

**What it found about the tab itself.** Two limits a grading fix cannot remove:

- **A BET can only be seen for a few minutes a day, just after 5 AM Eastern.** One paid
  capture a day, good for at most 15 minutes from its oldest price stamp. On the mornings
  of 12-07 to 12-22 publishing took 6 of them, which left 5 to 9; on 12-24 to 12-26 it took
  under one and left 12.5 to 14.2 ("How a comparison runs out", above). Later pages have no
  fresh second book, so they say UNAVAILABLE. A later capture costs about 3 credits a day.
- **The rule has never had a price to accept.** On 13 game days to 12-22, 0 of
  101 sides between −250 and +100 (in 88 games, each on its own day) were worth more
  than DraftKings' price by the average of the other books, even with no allowance.
  The best was 1.7% short.
  Loosening the rule would not change that.

Open on it: `docs/backlog.md` has the gap assessment and the backlog. **First run checked
2026-12-22** (51067556931, one minute after the deploy): 38 cards, 43 rows, 6
primary, and `weekly-2026-12-22.md`. All 120 cards drawn on the live site matched
their rows. A second run added nothing. The three labelling faults found that day
(NO BET for "cannot tell", Bets naming a ticket Picks turned down, one name for two
models) were fixed on the owner's word the same day, as above. Still open:

- **All five reference boosts that said NO BET on 12-22 were worth +11.7% to +15.3%
  on the 5:04 AM prices.** Nobody could have seen it: the prices ran out before a
  reader was up. More looks a day is a question about credits, not about the rule.
- **A drafted test has never been registered on real data.** Its first will come
  from a pattern on 100 picks over 20 days. Read that report before trusting it.
- **Most of what a report can answer is "too early".** The record began 12-22.

## The forward test (forward-test.yml, 2026-12-22)

**`forward-test.yml` (activated 2026-12-22) is the forward test's only file on
`main`.** Its code and its record are in two places. **The code** is one fixed commit,
`CODE` in the workflow (5b61cd9), which is not in `main`'s history; the branch
`claude/forward-test-seasons` is only where to find it, and moving that branch changes
nothing. **The record** is the branch `claude/forward-test-data`, which holds rows and
reports and no code. Five runs
a day write three frozen models' predictions, the reviewer's objections and what
each free source said, before the games. It never commits to `main`, buys
nothing, makes no AI call, and nothing on the site reads it.

- **Moving `CODE` changes what is being tested**: read `experiment/PROTOCOL.md`
  at that commit first. The frozen files never change; a better idea is a new
  experiment.
- **`refit-nfl-winprob.yml` stays on (owner, 2026-12-22).** The frozen copy is
  the baseline; every row also logs what the live page said and which weights
  made it, so a challenger is compared with both.
- **A trial run** (`workflow_dispatch` with `pilot`) writes to `pilot/`, never
  counted. A game is written once per slot, so never put one in `live/`.
- **No verdict before NFL 1,070, NBA 1,535 and college 1,090 games.** The Tuesday
  report on the data branch is progress, not evidence.
- **A finished verdict is read once and kept** (`experiment/verdicts.py` at the
  pinned commit, `live/verdicts.jsonl` on the data branch). Read weekly from every game
  so far, a challenger no better than production passes 10.2% of the time against
  2.5% (1,000 simulated records). A correction is named beside a verdict and
  never changes it. The commit step already refuses a changed or removed line.
- **One experiment over several seasons (owner, 2026-12-22).** Every planned number
  takes more than one. `experiment/versions.json` at the pinned commit lists the approved
  files, settings and code of each season by fingerprint, the loader refuses
  anything else, and each row names what made it. A seasonal refresh moves ratings
  only, never a weight or a cut-off. An unapproved change suspends the verdict.
- **It already holds a frozen market-and-model mix (`combined` in `experiment/capture.py`).**
  Ensemble weights: NFL −0.285, NBA −0.117, college +0.121, fitted on closing prices with no
  uncertainty recorded. A session told the owner nothing here asked whether the model adds to
  the price, and had missed it. A negative weight is not a bet against the model: the mix sides
  with the market in 1,396 of 1,414 games.
- **Whether the ensemble adds to DraftKings' price is a fixed protocol**
  (`docs/incremental-value-plan.md`, approved by the owner 2026-12-26; PR #101 was merged that
  day, so START is 2026-12-27). NBA, 1,535 games, read once, about March 2028.
  **Nobody works out the ensemble's weight on counted games before then**, in a script, a
  report or a chat. Changing a rule in it after that day is a new plan with a new start.
  `tools/incremental_value.py` does the arithmetic and refuses to before the plan's own dates
  (exit 3). **A deadline is asked before a count**: its first version let a game in October 2028
  complete a plan that had closed in April. Where it and the document disagree, the document wins and the script is a bug. Its
  functions can be called by hand and nothing stops that, so don't. **Its test data is made up on
  purpose** (owner's request): a fixture cut from the real rows would show their weight early.
- **Due before each season's first game: the next approved file, and `CODE` moved to
  the commit that has it.** College in late August 2027, the NFL in early
  September, the NBA in October. Without it that sport's run fails and predicts
  nothing, on purpose.
- **A finished game is asked about again for a week.** A corrected score is a new
  row in `results.jsonl` (`type: correction`); readers take a game's last row.

## From docs/backlog.md: the gap assessment (2026-12-22)

> Moved word for word from `docs/backlog.md` on December 26, 2026.

**Already there before 2026-12-22**

| Need | Where |
| --- | --- |
| Signal Score picks, graded at their price, append-only | `signal_report.py`, `data/signal_report_history.jsonl` |
| Closing-line movement from the first sighting | `odds_first_seen`, `clv_first` |
| Reference boost tickets and their legs | `boost_log.py` |
| Price edges, and what eight other books would have offered | `line_shop.py` |
| Shadow models and paper decisions, passes included | `roi_lab.py`, `tools/paper_tracking.py` |
| Real wagers, offers and passes, private and off this repository | `tools/wager_log.py`, `docs/wagers.md` |
| Frozen challengers and the reviewer (code) | `experiment/`, `collect/`, at the commit `forward-test.yml` pins (found on `claude/forward-test-seasons`; not on `main`) |
| Their predictions, objections and collected facts (records) | `live/`, on `claude/forward-test-data`, which holds no code |

**Connected or built with the Picks tab**

| Need | Where |
| --- | --- |
| What every card said, before the game, with versions, reasons and expiry | `decision_log.py`, `data/decisions/` |
| One primary decision a game, so repeated looks cannot inflate a record | the first page built from 5 AM Eastern on game day |
| Wins, losses, ties, games called off or moved, corrected scores | `decision_log.settle`, `profit` |
| Passes graded apart, by the rule that passed, and judged by the closing price too | `decision_log.games`, `learning_report.passes` |
| A bet only with proof a reader could take it, and for how long | `decision_log.offered`, `minutes` |
| Good decisions told apart from good results | `learning_report.quality`, `comparable` |
| Another rule beside the one in use, same games and prices, over its own days, read once | `learning/register.json`, `learning_report.trial`, `verdicts.jsonl` |
| Missing, duplicate, contradictory and late records listed | `decision_log.audit` |
| Weekly and monthly reports, written once and made up when missed | `learning_report.due`, `learning/` |
| A betting rule cannot change without a new date | `test_learning_report` |

**Still missing**

| Gap | Why, and what it would take |
| --- | --- |
| Sportsbook terms for postponed games | Not verified, so such a bet is void and counted apart. Needs DraftKings' written rules for each league |
| The reader's own boost on the record | The terms live in the browser, and this site has nowhere private to send them. Reference promos stand in |
| Payout of a ticket with a leg given back | The book re-prices it. Counted as "reduced" |
| The reviewer's objections on each decision row | Kept apart on purpose while it is on trial. The report reads both by game |
| Fitted answers to "which filter is too tight" | Needs 100 settled passes for a reason, over 20 days |

## From docs/backlog.md: items 12 to 14, fixed

> Moved word for word from `docs/backlog.md` on December 26, 2026.

12. ~~**A shortest-leg term refuses a leg at exactly that price**~~ **Fixed 2026-12-26**
   (`parlay_boost.shorter_than`, `shorterThan` in bets.js; found by the owner's reviewer,
   2026-12-24). `bet_board` stores a leg's decimal price to six places and both copies of the
   boost search compared that: −155 is stored as 1.645161, the minimum is 1.64516129. It was so
   for 145 of the 300 minimums from −101 to −400 (−115, −120, −145, −155, −170 and −300 among
   them; not −150, −200 or −250), and on the morning of 12-24 it turned a BET on Tulane −102 and
   UNLV −155 into **No bet**. The leg's American price now decides. The two reference promos with
   a minimum use −200 and −250, which are exact: the five gave the same answers before and after
   on 45 stored mornings, so nothing on record is affected. **Left as it was**: a leg with no
   American price that was already rounded to six places (`tools/boost_replay.py` makes them, and
   only asks about −200 and −250), and the same rounding in the smallest TOTAL an offer allows,
   which is item 14.
13. ~~**"Skip it if the slip pays less than +284" should say +285**~~ **Fixed 2026-12-24**
   (`SP.offerMath.leastOdds`): the break-even price was rounded to the nearest whole number, and
   +284 returns −0.12% at a chance of 0.260102766. It is now the shortest whole number worth more
   than the stake, so an exact break-even is a skip too, and the smallest payout in cents that is
   (`leastBack`) is printed first, because that is the one a slip can be held to. Page only:
   Python records neither.
14. ~~**A ticket at exactly the lowest total an offer allows is refused**~~ **Fixed 2026-12-26**
   (`parlay_boost.own_price`, `ownPrice` in bets.js; found while fixing item 12). Both copies of
   the boost search multiplied the board's six-place decimals: −300 and −200 make +100 exactly and
   came to 1.9999995. Of the 1,267 tickets of one to three legs (−101 to −400, seven totals) near
   enough a line for rounding to decide, it was wrong on 218: 216 refused, and 2 let in that were
   short. The minimum is now held to the legs' own American prices, at the same 1e-9.
   - **DraftKings gives no slack**, so no wider tolerance would be right. Its terms say "+300 or
     longer" and its house rules (Massachusetts, 2026-10-07, E.iv) pay on American odds; neither
     says how a total is rounded. Of 77 parlays its own articles print within 1.5 points of what
     their legs make (2025-12 to 2026-12, all but one of three legs), 74 are rounded DOWN, 33 of the 34 that can tell down
     from nearest. So a slip shows a whole-number minimum exactly when the total reaches it.
   - **Reference tickets:** all 390 the five promos name on 45 stored mornings are the same, and so
     is every row they would log. Only the count of combinations that qualify moved, on 3 mornings,
     by 1 to 8 in up to 783,731. Nothing records or shows it.
   - **Left as it was**: a leg with no American price, already rounded (`tools/boost_replay.py`);
     what a ticket pays and is worth, which is up to a point of odds more than a total rounded
     down; and the calculator's allowance of a point either way, and its advice to type the total
     DraftKings shows when a ticket is less than a point short. DraftKings would show it short
     too, so that advice could be dropped. It is not wrong: the slip still decides.
