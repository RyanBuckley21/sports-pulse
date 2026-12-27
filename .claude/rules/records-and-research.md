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
  `learning/register.json`), never adopted from a search of old ones.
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
- A date and sport left PENDING is not graded again by itself. By hand:
  `signal_report.py --date D --rev <the grading commit>`. College 2026-12-12 and 12-13 are not
  failures (four bowl picks filed under the wrong dates).

## The forward test

- `CODE` in `forward-test.yml` is commit 5b61cd9, which is not in `main`'s history. **Moving it changes
  what is being tested**: read `experiment/PROTOCOL.md` at that commit first. The frozen files never
  change, and a better idea is a new experiment. Its record is `claude/forward-test-data`, rows only.
- **No verdict before 1,070 NFL, 1,535 NBA and 1,090 college games.** The Tuesday report is progress,
  not evidence. A verdict is read once and kept; a later correction is named beside it and never changes
  it.
- A seasonal refresh moves ratings only, never a weight or a cut-off, and needs an approved file and
  `CODE` moved **before that sport's first game** (dates in `docs/backlog.md`).
- A trial run writes to `pilot/`. Never put one in `live/`. Readers take a game's last row.
- It already holds a frozen market-and-model mix (`combined`). A negative ensemble weight there is not a
  bet against the model.

## The incremental-value plan

- `docs/incremental-value-plan.md` is fixed, and its START is 2026-12-27. **Nobody works out the ensemble's
  weight on counted games before the plan's own date**, in a script, a report or a chat. The functions
  can be called by hand and nothing stops that, so don't. `--status` counts games and nothing else.
- Where the document and `tools/incremental_value.py` disagree, the document wins and the script is a
  bug. Its test data is made up on purpose: real rows would show their weight early.

## Shadow models and paper decisions (`roi_lab.py`, `tools/paper_tracking.py`)

- A challenger that fails must leave the live pick intact. One sport's outage must not block another's.
- Keep replays apart from forward results. Trying many variants can produce a lucky winner, so promotion
  needs independent forward evidence. An empty paper record is not a result either way.
