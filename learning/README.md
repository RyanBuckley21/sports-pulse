# How a change earns its way in

`learning_report.py` writes a weekly report and a fuller monthly one. They say
what worked, what did not, and which ideas are worth testing. **They change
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
6. **Let it run beside the rule in use**, on games not yet played, at the same prices. Never edit a running test.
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
| Verified passes for one reason keep paying | The looser setting that lets them through |
| Recommended bets keep losing to the closing price | Twice the allowance |
| A group of published picks trails its prices | The list without that group, judged in wins against the prices |
| A group of published picks beats its prices by more than the book's margin | One unit on that group |
| Winning by less than the margin, or a group too rare to settle in two years | None. The report says why |

Most weeks it says **NO CHANGE JUSTIFIED**, and that is an answer.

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

**How it is tested.** Each day's one decision on each game is run through both
rules: same games, same prices, same proof that a reader could have acted. A
decision nobody could verify is in neither. Only
games from the day after `registered` count. The games where they differ are
judged by the value at the closing price, which settles a question with far fewer
bets than results do; the units have to agree, and so do both halves. A day's
games count as one draw. The bar rises with every rule ever put forward, dropped
ones included, so do not delete one: that would lower it for the rest.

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
waits for the owner), *Rejected*, or *Suspended* (it changed after it began). There
is no state that adopts it.

The weekly refit of the NFL win model is already approved and is not a change of
this kind: it refuses a worse fit, and every record carries the date of the fit
that made it.
