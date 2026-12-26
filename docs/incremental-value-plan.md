# Does our model know anything the price does not?

**A fixed research protocol. It takes effect when [PR #101](https://github.com/RyanBuckley21/sports-pulse/pull/101)
is merged, with the direction approved by Ryan on 2026-12-26.**

**START is the first full Eastern calendar day after that merge** (GitHub's `merged_at`). The
rule sets it, never a person, and it is never moved earlier. Nothing collected before START
counts anywhere in this plan. Changing any rule here after START ends this plan and begins a
new one with a new START.

The plan only reads records the forward test and the price log already write. It changes no
model, rule, workflow, schedule, registration or credit limit, and cannot change the forward
test's own verdict.

## The question

**Primary, and the only test with a finding:** on the morning of an NBA game, once
DraftKings' no-vig chance is allowed for, is our ensemble's chance still associated with who
wins?

Three different claims, kept apart throughout:

1. **Association**: the ensemble's number carries information the price does not. The main
   test asks this.
2. **Better forecasts**: using it would have improved predictions of later games. The scores
   ask this.
3. **Profit**: bets at real prices would have made money. **Nothing here asks this**, and no
   result here is a reason to bet.

## What already exists

The forward test already records a frozen mix of market and ensemble (`combined` in
`experiment/capture.py`). My December 26 assessment passed over it.

| | Market weight | Ensemble weight | Approximate planning range for the ensemble weight | Games fitted |
| --- | --- | --- | --- | --- |
| NFL | 1.277 | −0.285 | −0.73 to +0.16 | 1,355 |
| NBA | 1.117 | −0.117 | −0.26 to +0.03 | 5,572 |
| College | 0.951 | +0.121 | −0.07 to +0.31 | 3,261 |

**The ranges are my planning estimates, not confidence intervals from the original fits,
which recorded no uncertainty.** I worked them out from the number of games and how far the
ensemble strays from the market this season.

- All 80 saved rows rebuild the mix to within rounding.
- The weights were fitted on closing prices (for the NBA and college, the last price on
  file), but are applied to the price at prediction time. No market-only version was fitted
  beside them, so the mix cannot separate the model from a rescaled market.
- It sides with the market in 1,396 of 1,414 games this season. It is not a bet against the
  model.
- Confirming its own NBA weight would take roughly 17,000 games, so the main test estimates
  the weight afresh and the frozen mix is scored beside it.

## The main test

`log odds(home team wins) = a + s × market + w × ensemble`

Both predictors are **home-team log odds**, `ln(p / (1 − p))`:

- `market`: `p` is `market.decision.fair_home`, DraftKings' two-sided moneyline at prediction
  time with the margin removed in proportion.
- `ensemble`: `p` is `models.nba_ensemble.prob`, the home team's chance.

`a` and `s` let the market correct itself, so with `w` at zero this is a calibrated
market-only forecast. The finding rests on `w` alone.

### Which games

A game **qualifies** when all of these hold in the forward test's files:

1. It has a prediction row with `experiment` 2026-12, `sport` nba, `slot` morning, `pilot` false,
   `phase` REG, a `slate_date` on or after START, and `predicted_at` before `start`. A new model
   recipe is a new experiment and never joins this one.
2. The row's own `eligible` flag is true (a two-sided price and no missing input), the price is
   DraftKings', and both chances lie strictly between 0 and 1.
3. Its season, numbers, settings and code are ones `experiment/versions.json` approves, at
   the commit `forward-test.yml` names, and are not set aside there.
4. Its result is `final`, with a home or away winner.

- **Duplicates:** the first row on file for a game counts. Any later one is ignored and listed.
- **Postponed games:** the recorder never writes a second morning row for a game, so one
  played on another day settles as `void` or never settles, and does not qualify.
- **Final results:** the last result or correction recorded within 10 days of the game's
  start. Anything later is listed and changes nothing.
- **Order:** by `start`, then by game ID as a number. **The sample is the first 1,535
  qualifying games in that order.**

**Coverage** is qualifying games divided by games played, over every Eastern date from START
to the date of game 1,535. Games played come from ESPN's season schedule under the site's own
counted-game rule (`fetchers.nba.fetch_season_games`), not from our logs, so a day we never
collected counts fully against us. Dates with games and no qualifying row are listed.

### When it is read

**Once**, when more than 10 days have passed since the Eastern date of game 1,535: about March
2028. There is no extension and no early look. If game 1,535 has not been played by 2028-04-30, the
plan closes as "record incomplete". Until then nobody works out `w`. The forward test's Tuesday
report does show running scores for the same games, which is why these rules are fixed now.

### Uncertainty and finding

The 95% range comes from resampling whole game days 2,000 times (seed 17, as the forward test
does) and refitting each time.

| In this order | Finding | What it does and does not mean |
| --- | --- | --- |
| Coverage under 90% | Record incomplete | No finding. The numbers are printed and marked so |
| Whole range above 0 | Positive association | The ensemble carries information beyond this price. Not yet a better forecast, and not a bet |
| Whole range below 0 | Negative association | Also information, if real: given the price, home teams the ensemble likes more win less often. It can come from how closely the two numbers overlap. Not proof the model is backwards, and not a reason to bet against it |
| Includes 0, top below +0.40 | Not established; +0.40 or more excluded | **Does not show the model adds nothing.** Smaller positive effects, and negative ones inside the range, remain possible |
| Includes 0, top +0.40 or more | Not settled | Cannot tell a sizeable contribution from none |

**+0.40 is a planning size, not a betting threshold.** At 1,535 games there is about an 82%
chance of a range clear of zero if the true weight is 0.40, and about the same chance of
excluding +0.40 if it is zero. A weight of 0.40 would move about half of NBA chances by more
than DraftKings' margin. That describes the size of the move, not whether bets on it would win.

**Repeated clubs.** Each club appears many times. A second range treats any two games that
share a club as possibly related (a two-club cluster-robust error, with one fewer degree of
freedom than there are clubs). It is printed beside the first. If it would give a different finding, the report says the result is sensitive to
repeated clubs. **The finding stays with the day-based range.**

**Two more checks, also unable to change the finding:** leaving out `a`, and using the morning
average of all books (`market.consensus.fair_home`) where one is on file.

### Would it have made better forecasts?

Log loss, Brier score and calibration, **paired on identical games**, for:

1. DraftKings as it stands
2. DraftKings recalibrated (`a + s × market`)
3. DraftKings recalibrated, plus the ensemble
4. the frozen mix
5. the ensemble alone

- **First training period:** the sample's 2026-27 games (about 700).
- **Scored games:** the sample's 2027-28 games (about 800), the same ones for all five.
- **Strictly in time order:** before each Monday-to-Sunday week (Eastern), 2 and 3 are refitted
  on every sample game whose result was on file before that Monday at 00:00, using the result
  as it stood then. Nothing from that week or later is used.
- **Reported:** 3 against 2 (what the ensemble adds), 2 against 1 (what recalibration adds) and
  4 against 1 (the frozen mix as written), each with a 95% range over game days. Calibration is
  the slope (1 is right), the average home chance minus the share of home wins, and said against
  won for the favored side in ten-point bands of at least 100 games.
- These are reported beside the finding even where they disagree with it. **They will probably
  be inconclusive.** As a planning estimate, a paired log-loss comparison needs about four times
  the games that estimating `w` does for the same effect. The two measure different things, so
  that is a guide and not an equivalence.

### A faster hint, not a finding

`close − morning = a + s × market + w × ensemble`, in DraftKings home-team log odds, on every
row meeting rules 1 to 3 in the 2026-27 regular season that has a DraftKings price marked
`close`. Least squares, read once, from 2027-05-01, about 700 games. It asks
whether the price tends to move toward the ensemble. It needs no results, assumes the close is
the better number, and cannot replace the main test.

### Other sports

The same fit and game rules, regular season only, **with a range and no finding**: college at
1,090 games (about October 2028) and the NFL at 1,070 (the 2030 season). Never pooled. College
has no free source for injuries or opt-outs and some games with no moneyline. The NFL range
will be too wide to be useful.

## Secondary question 1: early prices (NFL)

**When DraftKings is out of line three days before a game, does it move back, and does
Pinnacle add anything beyond the other books?**

`close − early = a + b × (others − DraftKings) + c × (Pinnacle − others)`, home-team log odds.

- **One observation a game:** the price-log snapshot whose `capture_date` is exactly three days
  before `game_date` **and on or after START**. Never another day's.
- **`others`:** the average no-vig home chance of the eight surveyed books (FanDuel, BetMGM,
  BetRivers, ESPN BET, Hard Rock, Bally, betPARX, Fliff), turned into log odds. Pinnacle and
  DraftKings are never in it. At least five are needed.
- **Fresh:** a book counts only with both prices, updated no more than 15 minutes before
  `captured_at`. DraftKings and Pinnacle must both be fresh.
- **Matching:** the price log uses nflverse IDs and the closing file ESPN's. A game is matched by
  away club, home club and Eastern date, after `WSH`→`WAS` and `LAR`→`LA`, and must match exactly
  one game. All 45 played by December 21 do. None or several means left out and counted.
- **Sample:** the first 200 usable games by kickoff, or those played by 2028-02-29 if there are
  fewer. Read once, more than 10 days after the last of them. Every usable game counts, not only those that looked like value.
- **One check:** repeat with the power method of removing the margin, because all six games that
  prompted this were favorites. College is printed beside it, matched by ESPN ID.

## Secondary question 2: late news (NBA)

**Has DraftKings' evening price already taken in what changed on the injury list since the
morning?**

`close − late = a + b × new + c × known + d × (late − morning price)`, home-team log odds.

- **One observation a game:** its morning and late rows, both written on or after START and both
  meeting rules 1 to 3 for their slot, to the end of the 2026-27 regular season (about 500). Read
  once, from 2027-05-01.
- **The adjustment** in each slot comes from that row's `nba_ensemble` review. Its `chance` and
  its `tonight's list` answer are for the side picked, so both are first turned to the home
  team's chance. Adjustment = log odds(tonight's list) − log odds(chance).
- **Zero:** the injury list had answered, and no regular who played last time was Out. The review
  then gives no `tonight's list` answer.
- **Missing, never zero:** `availability` is null, there is no such review, or either club has no
  list of regulars. The pair is left out and counted by reason.
- **`known`** is the morning adjustment. **`new`** is the late adjustment minus the morning one.
- **Reversals:** a player Out in the morning and not Out by evening moves `new` back toward his
  club. Games with players newly out, players no longer out, or both are counted separately.
- **Same inputs:** if the ensemble's own chance differs between the two rows, something other than
  the injury list changed, and the pair is left out and counted.
- **Leakage:** a player counts as Out only from when we saw it (`seen_at`), never ESPN's own time,
  and each price is read after the list. Only the close comes from later.
- **Limits:** a regular who missed the last game and returns tonight is invisible to this answer.
  Finding nothing may only mean our source is slower than the sportsbook.

Both use least squares, with the 95% range over game days. Closing prices, here and in the hint, are
DraftKings' last `close` row recorded within 10 days of the game. **Neither is a finding, shows a profit, or
stands in for results.**

## Real promotions: a checklist for Ryan

Offers, stakes and results stay in your browser. They must never go in this repository, which
is public.

1. **Enter every offer you see** before deciding, including ones you expect to skip.
2. **Copy every limit**: boost, legs, shortest odds, lowest total, stake, both winnings limits,
   and when it ends.
3. **Don't keep adding games until one looks good.** Price the ones the page names, in its order,
   then tap **Done entering prices**.
4. **If you bet**, type the stake, total odds and payout off the slip, then tap **I placed this
   bet**.
5. **If you don't**, tap **I passed on this offer**. Passes matter as much as bets.
6. **If DraftKings refuses the ticket or cuts the stake**, keep your own note of why. The journal
   has no place for it.
7. **After the games**, mark the bet and every leg, including the suggested ticket if you bet
   something else. Use **Off** for a game that was called off.
8. **Tap Export once a month** and keep the file somewhere private.

After 10 to 20 slips you will know whether limits, rounding and payouts work as we think. From
winnings alone it takes far longer: roughly 330 separate single-game 50% boosts, or 1,000 separate
three-leg tickets. Tickets that share a game count as one set.

## How sure the numbers are

- **Existing games were used only to plan**: how far forecasts differ, how much prices move and
  how complete the records are. They were not scored against results for this plan.
- **Every sample size and chance here is a planning estimate.** They assume games as spread out as
  this season's. The secondary ones rest on 45 NFL games and 21 NBA pairs and could be well off.
- **One finding, read once, needs no correction for many looks.** The hint and the two secondary
  questions print five more ranges. With nothing there, there is still about a 23% chance that at
  least one looks real.
- **One season** can answer the hint and the late-news question. **Two** can answer the main one, at
  about 0.40. A weight near 0.30 would take three. The NFL question, or a small betting edge from
  results alone, is not realistically answerable.

## Cost and upkeep

No money, credits, collection, jobs or schedules beyond what already runs. A small read-only script,
reviewed separately, will do the arithmetic; where it and this document disagree, this document wins.
The main test depends on the NBA season file the forward test already needs in October 2027, and the
early-price part on the price log continuing ([open question](odds-data-storage.md)).
