# How a change earns its way in

`learning_report.py` writes a weekly report and a fuller monthly one. They open
with the owner's ten questions and two more (what could not be judged, and what should stay
as it is), and say what worked, what did not, and which ideas are worth testing. **They change
nothing.** No file in the pipeline reads this folder, and
`test_learning_report` keeps it that way.

`register.json` holds every idea and every change in use. Each idea has one state:

| State | Means |
| --- | --- |
| Insufficient evidence | Under 100 picks or 20 days. Not judged |
| Continue monitoring | Enough picks, and no effect larger than luck explains |
| Worth testing | Clears a bar raised for the number of groups looked at, and points the same way in both halves of its history |
| Forward test in progress | Frozen and written down before the games, in `experiment/` |
| Validated improvement | A finished forward test met the conditions fixed before it began |
| Rejected hypothesis | Tested and failed. Kept, so nobody tries it again by accident |
| Recommended for production | Validated, and waiting for the owner |

## The steps

1. **Name the problem**, with how often it happens and what it costs.
2. **Check there is enough to judge.** One loss, one bad week or one odd game is never enough.
3. **Say why the fix should work** before looking at whether it does.
4. **Count the alternatives tried.** The report raises its bar for this. A person has to as well.
5. **Write the proposal** (below) and register it. That changes nothing on the site. The report does this step itself for a pattern that has cleared its bar.
6. **Let it run beside the rule in use**, on games not yet played, at verified prices. Never edit a running test.
7. **Judge it once**, at its planned number, by the conditions written before it began.
8. **Ask the owner.** Betting rules, price limits, eligibility and model design change only with approval.
9. **Ship it dated and reversible**: a new `RULE` in `prediction_cards.py` or a dated entry under `changes`, with how to undo it. The report then compares before and after.

A losing streak, a winning streak or an interesting pattern in old games is a
reason for step 1, never for step 9.

## Tests the report starts by itself

A weekly report turns the strongest pattern past its bar into one test on paper,
at most one a week. Its sample size, last day and conditions are fixed first.

| What it found | The rule it tests |
| --- | --- |
| Run over the pages on record, a looser setting, twice the allowance, or one unit on a group of picks would have beaten **what the page really recommended**, on 100 bets that differ, by value at the closing price | That change |
| A group of picks trails its prices | The list without that group, judged in wins against the prices |
| A group of picks beats its prices as a forecast | None. The report says how many of them had a verified price, and what a test would need |
| A group too rare to settle in two years | None. The report says why |
| Our own NFL chances are off by more than luck explains | The same chances corrected (`forecast`: a shift and a stretch, both written down first), judged by log loss on the same future games. No bet comes into it |

Most weeks it says **NO CHANGE JUSTIFIED**, and that is an answer. It says so even
in a week when a test begins: a new test is a question, not evidence.

**These tests see one price check a day**, the one they were registered under. Pages that
rest on a noon, 6 PM or asked-for check are left out of them (`learning_report.one_look`):
more looks find more bets whatever the rule.

## Clubs and situations

- **Clubs.** Every club with 8 finished picks is asked whether it won more or less often than
  the market said. One out of 80 always looks bad, so the furthest one is set beside 1,000
  seasons in which every price was right. Only a miss that fewer than 1 in 20 of those show,
  after allowing for the number of leagues, is called one. A club becomes a group a test could
  use at 100 picks, which few will reach.
- **Situations.** How the opponent is usually rated, from earlier games only, and in the NBA who
  played the day before. A day that was not recorded is unknown, never a rest day.
- **What it cannot see.** Injuries outside the NFL's quarterbacks, and travel. The report says so.

## No closing price is an answer of its own

Every average at the closing price says how many bets it rests on: "+9.8%; 1 of 3 known (33%)".
With more than 1 in 10 missing it supports nothing, for or against. Missing ones are asked for
again, free, before a report is written (`closing_prices.py`), and a game one report had no
room for goes first in the next. **The registered tests do not
read those**: they were filed as reading the forward test's log, and still do.

## The price check study

`price_checks.json` is the plan for a different question: whether checking at noon and
6 PM as well makes better decisions, or only more of them. It has its own code
(`price_study.py`), its own registration (`data/price_study.jsonl`) and its own reports
(`reports/price-checks/`). It runs 30 days from the day after the owner switches it on.
It gives one of four answers to each question: evidence for, evidence against, not enough
evidence, or **evidence not collected**. Fewer than 3 added bets means stop, but only when 8 in
10 of the checks are on record whole and 100 games on 20 days were looked at. Otherwise it is
INCONCLUSIVE. The third added bet asks the owner to look the same hour
(`reports/price-checks/review.md`, with a link on Picks). None of this shows a profit.

**An added bet is not yet one that 5 AM missed.** It is called missed only when that day's
5 AM page had looked at the game with every price verified and said no bet. The others are
listed apart, still ask for the review, and prove nothing about 5 AM. With fewer than 3 that can
be compared, the study is INCONCLUSIVE on that question. The mornings are held to the games
they were bought for, as the later checks are.

The owner's button is in no comparison, and ends with the 30 days as the scheduled checks do.
Going on for longer would be a new study, filed on the owner's word.

`data/price_study.jsonl` keeps every registration as it was written. The first called missing
evidence a negative result. The second called a game matched when 5 AM had only bought its
price. The third took the league and the minute for proof that a price had been paid for: now
the receipt has to have that game at that price, and the page has to have gone up after it. The
fourth let the owner's button go on after the last day, and he decided that it should not.
Each was corrected by another line before anything was bought.

## What may be counted as money

**Only a price somebody could have had.** A return, evidence for a betting rule, or
a bet inside a test needs all of this on the page it came from:

- DraftKings' price confirmed beside other books in the last 15 minutes, and not moved since
- Pinnacle's current price, and more than one book
- proof that the page was up with a minute to spare
- no starter in doubt
- for a test, a price between −250 and +100

One missing and the game is UNAVAILABLE: no return, no bet, no pass. It still
counts as a **forecast**, because who won does not depend on a price. This covers
published picks, likely winners, model picks and every test the report writes.

## Three separate findings

| Question | Measured by |
| --- | --- |
| **Did we name the winner?** Accuracy | Share right, with its range |
| **Were the chances right?** Calibration | What was said against how often it happened, on the side favored, on home teams and in each ten-point band, with games and range. No other forecaster comes into it |
| **Did we beat the market?** | Picks against what their prices expected, and log loss against the market on the same games |

"No miss shown" is not a yes. The report says yes only when the whole range is
within 2 points of what was said, which takes well over 2,000 games.

**Every test is kept as it began**, in `reports/learning/registrations.jsonl`:
its words, a fingerprint of them, and a fingerprint of the code that will judge
it. If either changes the state is **Suspended**, no verdict is given, and the
report says what changed. Put it back, or register it again under a new `id`. A
test counts from the day after the report first saw it, so a rule cannot be
entered today with last month's date on it.

## A proposal for the betting rule

An entry under `proposals`. The report will not test one that leaves anything out.

| Field | Says |
| --- | --- |
| `problem` | What is wrong now |
| `evidence` | What supports it, and on how many games |
| `uncertainty` | How far that could be off |
| `change`, and `rule` or `picks` | The new rule, in words and as the settings to run. `picks` names a group instead: `{"from": "published picks", "league": "NFL", "group": "score: 70–79", "do": "leave out"}`, or `"bet"` |
| `expected` | What it should do to `accuracy`, `calibration` and `profitability` |
| `risks` | What could go wrong |
| `test`, `plan` | How it is compared, how many different bets, over how many days, and the last date |
| `adopt_if`, `reject_if` | What would settle it either way, written before it starts |
| `undo` | How to put it back |

**How it is tested.** The new way is set beside **what the page really
recommended** on the same game, one bet a game each. Pages count from the day after
`registered`, and a game bet on before then is in neither.

| What the new way did | Counted as |
| --- | --- |
| The same side at the same price, or no bet either way | **Unchanged: exactly zero**, however well the bet did |
| A bet the page never made | New: its own result |
| No bet where the page made one | Removed: the page's result, turned round |
| The other side, or the same side at another price | Changed: new less old |
| No page of the game could be verified | In neither, and counted apart |

The bets that differ are judged by the value at the closing price, which settles a
question with far fewer bets than results do; the units have to agree, and so do
both halves. A day's games count as one draw. If more than one in ten of them has no
result or closing price, the rest are not a fair sample and the test fails.

**Nothing registered later can reach a test on file.** Its bar, its place in line, the
day it counts from and the cut-offs that say what a published pick is are written in
its own row, and the row is sealed: an edit suspends it. If another change is adopted
and the betting rule moves, a test beside the old rule stops with no verdict.

**The bar is fixed when the test begins**, by its place in line: under 1 chance in
40 of a lucky pass for the first, 1 in 120 for the second, 1 in 240 for the third,
and under 1 in 20 for all there could ever be. A later test never moves an earlier one's.

**What counts, and when it is read.**

| Case | What happens |
| --- | --- |
| A decision made on the last day, `by` | Counts. The day is the day the bet was for, not the day its result was posted |
| A decision made the day after, or on the day of registering | Never counts, in the verdict or in any number shown |
| A result posted late | Counts on its own day, until the test is read |
| A result that could still change | The record re-reads a score for a week. While any bet the verdict would rest on is inside that week, or closing prices could not be loaded, the state is *Under test* and says how many it is waiting for |
| No result or no closing price after that week | Left out, and the report says how many |
| A game moved to another day | The first bet is given back and left out. The new day has its own decision, which counts only if that day does |
| The planned number falls on too few days | The test runs on until it has both, or until its last day |

**A verdict is read once.** It goes into `reports/learning/verdicts.jsonl`, with
the bets it was read on, and every later report prints that line. Later games, late
scores, a missing price file or more rules in the register do not change it. If a
score it was read on is corrected afterwards, the report says so under data
problems and leaves the verdict alone: that is for a person to look at. To ask the
question again, register a new proposal with a new `id`.

**What it can end as.** *Under test*, *Your decision* (it met every condition, and
waits for the owner), *Rejected*, *Suspended* (it changed after it began), or
*Withdrawn*. There is no state that adopts it.

**Withdrawn** is for a test found to be wrongly set up on the day it was
registered, before any game counted (`withdraw`). Its registration stays as written
and a second line says why. Later than that it is refused: it would be a way to drop
a test that is losing.

**What happened to `no-allowance`.** Registered 2026-12-22 and withdrawn the same
day with no game counted, because the code that would have judged it was wrong: it
set a rule against the day's one decision instead of what the page had recommended,
and its bar would have moved with every later test. `no-allowance-2` asks the same
question with the same plan (100 bets, 20 days, by 2027-12-31) under the mended code.

The weekly refit of the NFL win model is already approved and is not a change of
this kind: it refuses a worse fit, and every record carries the date of the fit
that made it.
