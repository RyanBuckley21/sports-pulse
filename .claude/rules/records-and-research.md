---
paths:
  - "decision_log.py"
  - "learning_report.py"
  - "learning_patterns.py"
  - "signal_report.py"
  - "price_study.py"
  - "roi_lab.py"
  - "nfl_calibration.py"
  - "experiment/**"
  - "learning/**"
  - "reports/**"
  - "docs/incremental-value-plan.md"
  - "tools/incremental_value.py"
  - "docs/nba-movement-plan.md"
  - "tools/nba_movement/**"
  - "tools/paper_tracking.py"
  - "tools/wager_log.py"
  - ".github/workflows/forward-test.yml"
  - ".github/workflows/record-picks.yml"
---

# Records, learning reports and experiments

`learning/README.md` has the steps a change goes through. Evidence:
`docs/history/records-and-experiments.md`. Reports change nothing, and a test checks that nothing reads them.

## The decision record (`decision_log.py`)

- It reads the **published** page back. **One game, one count**: the primary decision is the first page
  built from 5 AM Eastern on game day. A BET counts from the first page that offered it, at its price.
- **No proof, no bet** (`offered`): a BET needs the time its page went up and a price with at least a
  minute left (`PUBLISH_LAG`). Otherwise it is UNAVAILABLE.
- Passes are graded as hypothetical by the rule that passed (`code`) and never join the bets' return.
  Never reuse a `code` for a new rule. UNAVAILABLE has no outcome at all.
- A game moved to another day is two entries. Five reference promos naming one ticket are one result.
- Old rows keep the word they were written with (`misread` lists the ones that said NO BET unproven).

## The learning reports (`learning_report.py`)

- **Money needs a price somebody could have had** (`offer`). Everything else is a forecast.
- Accuracy, calibration and performance against the market are **three findings in three places**.
  Calibration is what was said against what happened, never the gap to the market, and "no miss shown" is
  not a yes.
- Another betting rule is tested by running it beside this one on later games (`proposals` in
  `learning/register.json`). A search of old games can suggest one and is not enough to adopt it.
- **Editing the code that judges a test needs a new id for every open test**, never an edited row
  (`method`, `registrations.jsonl`). A test counts from the day after the report first saw it, and
  `withdraw` works only on the day of registering.
- **A finished test stays finished** (`verdicts.jsonl`). Nothing registered later may reach its bar
  (`place`), cut-offs or games. A new paper test is not evidence.
- Changing the betting rule or `ALLOWANCE` needs a new `prediction_cards.RULE` date.
- A pattern must clear a bar raised for the number of groups looked at, in both halves of its history.
  The furthest club is set beside seasons of fair prices, because one in eighty always looks bad.

## The ledger (`signal_report.py`)

- First-capture movement is the headline. The market comparison uses the same side's no-vig chance: with
  the vig left in, the vig alone prints a verdict.
- A date and sport left PENDING is not graded again by itself. **Look first, which writes nothing:**
  `signal_report.py --sport cfb --date D --rev <commit whose store holds that slate> --no-record`. Always
  name the sport: the default is MLB. **Without `--no-record` it adds rows to the ledger for good**, and
  the newest run with picks then speaks for that date, so do that only when Ryan has asked for the
  regrade. A stood-down league's graded date can only be looked at (`--no-record`). College 2026-12-12 and 12-13 are not failures (four bowl picks filed under the wrong dates).
- **A later run may add to a date and not take back from it** (`compare_runs`). Losing a finished or PENDING pick,
  changing what any pick was, or changing a known season phase refuses the **whole** run: exit 3, nothing
  written, the daily job red. Added picks, a PENDING one settling and a corrected score go in. The same
  answer again is not written. Never merge two runs' rows.
- When the refused run is the right one (a waiting game moved to another day, a changed grading rule), record
  it by hand with `--supersede "why"`, which is written on every row, and only when Ryan has asked. Never
  put that flag in a workflow. It cannot make a run without picks speak for a day that has some, because
  the reader (`latest_run_rows`) keeps the picks, so that is refused too.
- **A run goes on file whole or not at all** (`append_ledger`), and only when the date's history can be read
  (`history_of`). `load_ledger` is for showing: it answers `[]` for a file it cannot open. A damaged line stops
  the day it names, or every day if it names none, until it is put back from git history.
- **A game whose feed gives no season type is `unknown`**, on its own line and out of the regular-season
  record. `None` means there was no game. Rows from before 2026-09-24 have no field and are regular season.
- **A store dated after a day does not grade it** (`built_after`, on `slate_date`): one rainout is on two days'
  schedules. `generated_at` is not a build day. Stores from before 2026-08-31 have none, and the run says so.

## The forward test

- `CODE` in `forward-test.yml` is commit 5b61cd9, which is not in `main`'s history. `experiment/PROTOCOL.md`
  at that commit is the authority; this is a summary. Its record is `claude/forward-test-data`, rows only.
- **Moving `CODE` without approval changes what is being tested.** The frozen files on file never change,
  and a better idea is a new experiment.
- **An unapproved change suspends the verdict**: numbers, settings or code in any row that
  `experiment/versions.json` doesn't approve for that season, or a change to the code that judges. Nothing
  is read until Ryan has looked. Ryan then approves it, sets that fingerprint aside whole (its games count
  as not covered), or starts a new experiment. Never game by game.
- **No verdict before 1,070 NFL, 1,535 NBA and 1,090 college games.** The Tuesday report is progress,
  not evidence. A verdict is read once and kept; a later correction is named beside it and never changes
  it.
- **An approved season refresh is part of the protocol, not a breach of the freeze.**
  `experiment/refresh.py` makes the new season's ratings and nothing else: no weight, cut-off, calibration
  or setting. Ryan approves the file, it is added to `versions.json`, and `CODE` moves to the commit that
  has it **before that sport's first game** (dates in `docs/backlog.md`). A season with no approved version
  is not predicted.
- A trial run writes to `pilot/`. Never put one in `live/`. Readers take a game's last row.
- It already holds a frozen market-and-model mix (`combined`). A negative ensemble weight there is not a
  bet against the model.

## The incremental-value plan

- `docs/incremental-value-plan.md` is fixed, its START is 2026-12-27, and it alone sets the dates. The main
  question and the secondary ones have **different reading dates**, each read once: main, more than 10 days
  after game 1,535 (about March 2028); the hint and the late-news question, from 2027-05-01; early NFL
  prices, more than 10 days after the last game of their own sample.
- **Nobody works out an answer on counted games before its own date**, above all the ensemble's weight, in a
  script, a report or a chat. The functions can be called by hand and nothing stops that, so don't.
  `--status` counts games and nothing else.
- Where the document and `tools/incremental_value.py` disagree, the document wins and the script is a
  bug. Its test data is made up on purpose: real rows would show their weight early.

## The NBA movement study

- `docs/nba-movement-plan.md` is fixed from its merge. START is the next full Eastern day, read from git. Read
  once, from 2027-05-01, **after** the incremental-value plan's hint is on file. `--status` only counts.
- **Editing a file in its table of fingerprints ends or blocks the study**, and `test_nba_movement` fails. Don't
  "fix" the table. Only reading a public file whose format changed may be repaired, as the plan says.
- It is a forecast rebuilt afterwards, not one recorded at the time, and its answer is about movement, not profit.

## Shadow models and paper decisions (`roi_lab.py`, `tools/paper_tracking.py`)

- A challenger that fails must leave the live pick intact. One sport's outage must not block another's.
- Keep replays apart from forward results. Trying many variants can produce a lucky winner, so promotion
  needs independent forward evidence. An empty paper record is not a result either way.
