# Does our model know anything the price does not?

**Status: DRAFT of 2026-12-26, for Ryan and the independent reviewer. Nothing here is
registered, running or built.** Start date, filled in only on approval: `START: ____-__-__`

This plan reads records the forward test already writes. It changes no model, rule,
workflow, schedule, registration or credit limit, and cannot change the forward test's
verdict.

## The question

**On the morning of an NBA game, once DraftKings' no-vig chance is known, does our
independent ensemble's chance help say who will win?**

One sport, one question, one reading. The NFL and college get the same measurement without
a verdict, because neither collects enough games soon enough.

## What already exists

My December 26 assessment said no registered test asks this. It passed over `combined`, one
of the forward test's seven selection rules: a frozen mix of market and ensemble
(`experiment/capture.py`), in log odds, with no constant term.

| | Market weight | Ensemble weight | Rough 95% range for the ensemble weight | Games fitted |
| --- | --- | --- | --- | --- |
| NFL | 1.277 | −0.285 | −0.73 to +0.16 | 1,355 |
| NBA | 1.117 | −0.117 | −0.26 to +0.03 | 5,572 |
| College | 0.951 | +0.121 | −0.07 to +0.31 | 3,261 |

The ranges are my estimate, from the number of games and how far the ensemble strays from
the market this season. The frozen files record none.

**Confirmed**
- The mix can be rebuilt from the saved rows: all 80 match to within rounding.
- The weights were fitted on closing prices (for the NBA and college, the last price on
  file). The forward test applies them to the price at prediction time.
- No market-only version was fitted beside them, so the mix alone cannot separate what the
  model adds from what rescaling the market adds.

**What it means**
- **None of the three is clearly different from zero.** The honest reading is "adds little
  or nothing at closing prices", not "the model is backwards".
- **It is not a contrarian signal.** The mix sides with the market in 219 of 221 NFL, 415 of
  424 NBA and 762 of 769 college games this season, and moves the chance by 0.8 to 1.4
  points on average. DraftKings' margin is about 2 points a side.

**Is it enough? As data, yes. As the test, no.** Confirming a weight as small as its own
would take about 17,000 NBA games, or about 68,000 by comparing log loss. So the main test
measures the weight afresh, and the frozen mix is scored beside it.

## The main test

**Measurement.** One logistic fit, made once:

`log odds of a home win = a + s × market + w × ensemble`

`a` and `s` let the market correct itself. With `w` at zero this is the calibrated
market-only benchmark, so whatever `w` adds is the model's. **The finding rests on `w`
alone; 0 means the model adds nothing.**

**Games.** Every NBA regular-season game from the start date with a `morning` row that is
not a trial, was written before tip by an approved version, and holds both
`market.decision.fair_home` and `models.nba_ensemble.prob`. Picked or not, one row a game.
Left out and counted: no row, no price, no final result, or not played on the day predicted.

**Uncertainty.** Resample whole game days 2,000 times (seed 17, as the forward test does),
refit each time, take the middle 95%.

**Planned number: 1,535 games, read once.** This is the NBA forward test's own number. It
has an 82% chance of finding a weight of 0.40, and the same chance of ruling 0.40 out if
the true weight is zero. At 0.40 the model would move about half of NBA chances by more
than DraftKings' margin. **A smaller real weight could be missed.**

| What the 95% range shows | Finding | What follows |
| --- | --- | --- |
| All above 0 | The model adds something | Propose a new forward test of a combined chance. No bet changes |
| All below 0 | Its disagreement points the wrong way | Use the market's chance. Betting against the model would need its own test at real prices |
| Includes 0, top below 0.40 | Nothing big enough to matter | Use the market's chance, as the NBA cards already do |
| Includes 0, top 0.40 or more | Not settled | Say so. Going on is a new plan, not an extension |
| Any, with under 90% of games counted | Record incomplete | No finding |

**Stopping.** Read once every counted result is a week old. It ends early, with no finding,
only if the ensemble's recipe changes, DraftKings' price stops coming, or Ryan ends it;
never because of how it looks. Nobody works out `w` before then. The forward test's Tuesday
report does show running scores for the same games, which is why the rules are fixed now.

**Scores beside it, on identical games**: log loss, Brier score and calibration (slope,
home lean, said against won in bands of at least 100 games) for

1. DraftKings as it stands
2. DraftKings recalibrated
3. DraftKings recalibrated, plus the ensemble
4. the frozen mix
5. the ensemble alone

2 against 1 is what recalibration is worth, 3 against 2 is what the model adds, and 4
against 1 is the formula written before these games. For 2 and 3, each week is scored by a
fit that never saw it. These are paired differences with ranges and do not decide the
finding: even a weight of 0.40 needs about 5,800 games to show in log loss.

**Three checks, named now, that cannot change the finding:** leave out the home term;
resample clubs instead of days; use the 5 AM average of all books instead of DraftKings.

### A faster hint, not a verdict

If the closing price is about right, anything the ensemble knows that the morning price
does not should show up as the price moving its way. That is far less noisy than who wins.

- **Fit once**, same NBA games, DraftKings log odds, prices marked `close`:
  `close − morning = a + s × market + w × ensemble`
- **Read** after the 2026-27 regular season (April 2027): about 700 games, ±0.04.
- **It cannot replace the main test.** It assumes the close is right, misses anything the
  market never learns, and a move is not a profit.

### By sport

| | Games | When | Precision of `w` | What it can say |
| --- | --- | --- | --- | --- |
| NBA | 1,535 | about February 2028 | ±0.27 | The one verdict |
| College | 1,090 | about October 2028 | ±0.33 | A range, no verdict |
| NFL | 1,070 | the 2030 season | ±0.51 | A range too wide to be useful |

- The numbers are the forward test's own. Sports are never pooled.
- **College:** no free source for injuries or opt-outs, some games with no moneyline, and a
  frozen weight fitted partly on "last quoted" prices. Bowl and playoff games are reported
  apart. Real counting starts in August 2027.
- **NFL:** the saved rows have no all-books average, because two files name games
  differently. It can be matched later by teams and date. DraftKings is unaffected.

## Secondary question 1: early prices (NFL)

**When DraftKings is out of line three days before a game, does it move back, and does
Pinnacle add anything beyond the other books?**

- **One observation a game:** the daily snapshot exactly three days before the game's
  Eastern date (on file for 34 of 37 recent NFL games). Missing or unusable means left out
  and counted, never replaced by another day.
- **Every such game counts**, not only those that looked like value.
- **Usable:** DraftKings, Pinnacle and at least five other books, both sides updated within
  15 minutes, plus a DraftKings price marked `close`.
- **Fit once**, home side, log odds:
  `close − early = a + b × (other books − DraftKings) + c × (Pinnacle − other books)`.
  `b` is broad disagreement; `c` is Pinnacle's own.
- **One check:** repeat with the power method of removing the margin. All six games that
  prompted this were favorites, so the arithmetic may be the cause.
- **Read** at 200 usable games, about February 2028 (±0.39 on `b`). College is printed
  beside it and will be too noisy to use. The NBA is out: no recent game had a price three
  days ahead.

## Secondary question 2: late news (NBA)

**When a regular is newly ruled out during the day, has DraftKings' evening price already
taken it in?**

- **One observation a game:** its morning row matched with its late row. Matinees have no
  late row; they are counted as left out.
- **Two separate numbers**, home side, log odds, from `tonight's list` in `reviews.jsonl`
  (nobody newly out means 0; no usable injury list means left out):
  `known`, the morning adjustment, and `new`, the late adjustment minus the morning one.
  Together they are the full adjustment, so old news is never credited as new.
- **Fit once:** `close − late = a + b × new + c × known + d × (late − morning price)`.
  `b` is the answer. `d` allows for how far the price had already moved.
- **Against leakage:** a player is out only from when we saw it (`seen_at`), never from
  ESPN's own time. The price is read last. Only the closing price comes from later.
- **Read** after the 2026-27 regular season, about 500 pairs (±0.16 on `b`).
- **A zero would not mean injuries are worthless.** Our source may be slower than the
  sportsbook.

Late rows never enter the main test. All of this can be read later from `predictions.jsonl`,
`reviews.jsonl` and `closing.jsonl` without touching the pinned code. **Neither secondary
question can show a profit or stand in for results.** At best each suggests a new test.

## Real promotions: a checklist for Ryan

Offers, stakes and results stay in your browser. They must never go in this repository,
which is public.

1. **Enter every offer you see** before deciding, including ones you expect to skip.
2. **Copy every limit**: boost, legs, shortest odds, lowest total, stake, both winnings
   limits, and when it ends.
3. **Don't keep adding games until one looks good.** Price the ones the page names, in its
   order, then tap **Done entering prices**.
4. **If you bet**, type the stake, total odds and payout off the slip, then tap **I placed
   this bet**.
5. **If you don't**, tap **I passed on this offer**. Passes matter as much as bets.
6. **If DraftKings refuses the ticket or cuts the stake**, keep your own note of why. The
   journal has no place for it.
7. **After the games**, mark the bet and every leg, including the suggested ticket if you
   bet something else. Use **Off** for a game that was called off.
8. **Tap Export once a month** and keep the file somewhere private.

**After 10 to 20 slips** you will know whether limits, rounding and payouts work as we
think. **From winnings alone** it takes far longer: about 330 separate single-game 50%
boosts, or 1,000 separate three-leg tickets. Tickets that share a game count as one set.

## How sure the numbers are

- **Existing games were used only to plan**: how far forecasts differ, how much prices move,
  how complete the records are. I did not score them against results for this plan, and none
  counts in any test here.
- **Sample sizes assume** games as spread out as this season's. Those for the secondary
  questions rest on 45 NFL games and 21 NBA pairs and could be well off.
- **Games on the same day** are handled by resampling whole days. The same club playing
  often does not cause false alarms: if the price is right, results owe nothing to our model.
- **Many looks:** one main test read once needs no correction. The hint and the two
  secondary questions give five more ranges. With nothing there, there is still about a 23%
  chance that one looks real, so none of them is a verdict.

| Answerable | What |
| --- | --- |
| This season | Whether the closing price moves our way, and whether late news is already priced (NBA) |
| About two seasons | The main NBA question, for a weight of about 0.40. Early NFL prices |
| Three or more | An NBA weight of 0.30 |
| Not realistically | The NFL question, or a small betting edge from results alone |

## Where this differs from the reviewer's outline

1. **Log loss is reported but does not decide.** The fitted weight asks the same question
   with about a quarter of the games.
2. **The frozen mix is scored, not the main test**, for the reasons above.
3. **No market-only benchmark is fitted to old games.** The test carries its own.
4. **One sport gets a verdict, not three.**
5. **One addition:** the closing-price hint, which could show within months whether the long
   test has much chance.

## Start, cost and what it depends on

- **Start:** the first Eastern game day after Ryan approves in writing. The date goes on the
  `START` line in one commit, merged before that day's first forward-test run (13:05 UTC);
  otherwise it is the next day. Every earlier row, today's 80 included, is out for good.
- **Cost:** no money, credits, collection, jobs or schedules beyond what already runs. Later,
  if approved, one small read-only script outside the pinned files, tested on made-up
  numbers, and three readings: April 2027, February 2028 and October 2028.
- **Depends on** the NBA season file the forward test already needs in October 2027. The
  early-price part also needs the price log to continue
  ([open question](odds-data-storage.md)).

## Decisions for Ryan

1. **Approve the question and method?** This sets the start date.
2. **1,535 games or 2,600?** 2,600 would find a weight of 0.30 instead of 0.40, a year later
   (early 2029). I recommend 1,535: both NBA answers then arrive together.
3. **Allow the small reading script, before any reading?** I recommend writing it soon after
   approval, so its arithmetic is fixed before there is anything to see.
4. **Keep the two secondary questions?** I would. They cost nothing and can be dropped
   without touching the main test.
