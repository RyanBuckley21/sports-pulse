# Proposed registration: NBA props at the opening price

**PROPOSED. NOT REGISTERED. Nothing below may be run until Ryan approves it.** If approved, the text, the code and [proposed_fit.json](evidence/proposed_fit.json) are fingerprinted first, in a commit made before any stage 1 line meets a result.

## Question

At the **opening price in ESPN's feed**, do bets chosen by a frozen projection on NBA rebounds, assists and threes make money? A yes means the feed's opening prices were beatable. **It would not show that anybody could have bet them.**

## Samples

| | Games | Role |
| --- | --- | --- |
| Development | 2023-24 DraftKings, 2024-25 ESPN BET | Used up. Every number is fitted here |
| **Stage 1** | 2022-23 regular season, DraftKings (1,198 games with lines) | **Screen.** Partially exposed: its box scores helped pick settings |
| **Stage 2** | October 27 to December 26, 2026, DraftKings (about 420 games) | **Separate validation.** Opened only if stage 1 passes, and only with Ryan's own yes at that point |
| Reserved | 2025-26, NFL 2025, all other books in 2022-23 | Not touched by either stage |

Stage 2 ends before the incremental-value plan (December 27) and the NBA movement study (December 28) start. Its script must cut every input at December 26 **before** working out anything, so no projection or expected minutes exist for a protected game. No play-in or playoff game is ever used.

## Frozen rules

1. **Opening pair.** From the opening fields only. Exactly one distinct pair, over and under at one line. None or several: the player-market is out.
2. **Eligible.** Margin 2-12%, no-vig chance 35-65%, five or more earlier games, at least one of them this season.
3. **Broken nights.** A market is dropped for a night when 3 or more, and over 10%, of its opening lines are over 2 typical misses from the projections (typical miss: rebounds 2.6, assists 2.1, threes 1.4). List every night dropped.
4. **Projection.** Settings 4 / 25 / 50. Games on earlier dates only. League average from the 365 days before. 2021-22 box scores supply the history for stage 1.
5. **Chance.** The no-vig price and the projection, with the weights in `proposed_fit.json`. No refit at any stage.
6. **Bet.** One unit on the better side when its expected return is over 2%. All three markets. No cap a player or a night.
7. **Result.** A player who did not play is no bet. A push returns zero.

## Tests

One hypothesis: the three markets pooled, above 2%. **All of these must hold, so no allowance for several tests is needed inside a stage:**

| | Test | Stage 1 | Final (both stages pooled) |
| --- | --- | --- | --- |
| A | Weight of the projection beside the opening no-vig price, one weight for all markets | Range above zero | Range above zero |
| B | Chosen bets against **every bet on the same side of the same market** | Range above zero | Range above zero |
| C | **Return** | +2% or better | **Range above zero**, and stage 2 alone better than zero |
| D | Return with winnings 4% smaller | Better than zero | Better than zero |
| E | Return without players who played the night before | Better than zero | Better than zero |

- **Stage 1 can stop the study and can never pass it.** There is one final reading of C, so the 2.5% chance of a false yes is not spent twice.
- **Baselines reported beside it:** every over, every under, the price-only version of the same recipe, and the same number of unders a market picked by price alone.
- **Described, never decisive:** each market (with Holm's correction for three), 0% and 4% thresholds, months, overs and unders, other fits.
- The opening price was singled out after looking at development results. That is why development counts for nothing in the final reading.

**Dependence.** Every range is clustered by night, which holds the game, **and** by player. A resampling of whole nights and one of whole players are run beside it. The widest of the three is the one used.

## The last price

For every chosen bet: its value at the last no-vig price, moved to the opening line by the frozen spread. Shown as listed and with the frozen correction for the lean toward overs. Also the share of lines that moved toward and away, against player-markets not bet. A missing last price is counted and never removes a bet.

**It is reported, and it sets the wording. It is not one of the tests.** If the corrected value's range is not above zero, a pass must be written as "**not confirmed by the last price**".

Why not a test: on development data it came out +1.5% in one direction and -1.6% in the other, while both returned a profit. It cannot tell "the last price is wrong too" from "lucky". **The strongest objection is that this makes a pass easier. If ChatGPT or Ryan prefers the stricter version, make it test F. I would then expect the study to fail.**

## Timing

The feed gives no time for an opening price, and no analysis can repair that. So:
- Tests D and E stand in for a slower bettor. They do not prove anything was available.
- Always report the return at half a point worse (-12.2% in development).
- **A pass leads to one thing only: a proposal to save prices with their times.** Never a bet, a Pick, a ticket or a production change.

## Power

Planned on 4.4 bets a game: about 4,800 in stage 1 and 1,800 in stage 2. The reverse check gave 3.7 a game, so 4,100 is possible.

| True return | Goes to stage 2 | Passes test C at the end |
| --- | --- | --- |
| 0% | 8% | 1.9% |
| 2% | 50% | 32% |
| 3% | 76% | 63% |
| 4% | 92% | 87% |
| 5% | 98% | 97% |

It can find a return of about 4%. **It will usually miss one of 2%**, and a stop must not be read as proof of none. Needing all five tests lowers these a little.

## Stopping

- **Run once a stage.** No second threshold, market, book or season afterwards.
- **Void, nothing read:** under 90% of the stage's games give an eligible pair, under 3,000 bets in stage 1 or 1,000 in stage 2, over 5% of nights dropped as broken, or a fingerprint that does not match. These counts are made **before** results are joined. A void may be repaired and run only for a file that could not be read.
- **Stage 1 misses any test: prop modeling closes**, and stage 2 stays unopened for something better.
- **Stage 2 or the final reading misses: closed.** No further search on these markets without new data and Ryan's approval.
- An error after results are joined counts as the one reading, unless Ryan decides otherwise having seen only the error message.

## Decisions for Ryan

1. Approve stage 1 as written?
2. Last price: reported (my recommendation) or a sixth test?
3. Stage 2 needs a separate yes later. Nothing to decide now.
