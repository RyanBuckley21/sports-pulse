# Proposed registration, revision 2: NBA props at the opening price

**PROPOSED. NOT REGISTERED. Nothing below may be run until Ryan approves it.** If approved, this text, the code and [proposed_fit.json](evidence/proposed_fit.json) are fingerprinted in a commit made before any stage 1 line meets a result. The stage scripts are still to be written: today's code refuses those seasons.

## Question

At the **opening price in ESPN's feed**, do bets chosen by a frozen projection on NBA rebounds, assists and threes make money? A yes would **not** show that anybody could have bet them.

## Samples

| | Games | Role |
| --- | --- | --- |
| Development | 2023-24 DraftKings, 2024-25 ESPN BET | Used up. Everything is fitted here |
| **Stage 1** | 2022-23 regular season, DraftKings | **Screen.** Partially exposed: its box scores helped pick settings |
| **Stage 2** | October 27 to December 26, 2026, DraftKings | **Separate validation.** Opened only if stage 1 goes on, and only with Ryan's own yes then |
| Reserved | Lines of 2025-26, NFL 2025, and other books in 2022-23 | Not touched |

- Player history needs box scores, not lines: 2021-22 for stage 1 and 2025-26 for stage 2. That exposes 2025-26 player statistics. Its lines stay ungraded.
- Stage 2 cuts every input at December 26, 2026 **before** working anything out. No projection or expected minutes exist for a protected game. No play-in, playoff or All-Star game.

## Order of work, fixed

Each step may read only what is listed. Nothing later may change an earlier step.

1. **Openings.** Opening fields only. Exactly one distinct pair, over and under at one line. Otherwise out.
2. **Projection.** Games on strictly earlier dates. Settings 4 / 25 / 50. League average from the 365 days before the date. A history game with a missing statistic or minutes is left out whole.
3. **Eligible.** Margin 2-12%, no-vig chance 35-65%, five or more earlier games, one of them this season. It applies to every listed player, whether or not he later plays.
4. **Broken nights.** Per book, market and night. **Denominator: that night's player-markets passing 1 to 3.** Numerator: those whose line is over 2 typical misses from the projection (rebounds 2.6, assists 2.1, threes 1.4). Dropped whole when the numerator is 3 or more **and** over 10%.
5. **Bets.** Chance from the frozen weights. One unit on the better side when its expected return is over 2%. No refit, no cap.
6. **Coverage counts and stop checks** (below). Still no results.
7. **Who played, then results.** Listed out, or not listed in a game that has a box score: **void**. Took part but the statistic is missing, or no box score: **unresolved**, never a win or a loss. A push returns zero.

## Tests

One hypothesis: three markets pooled, above 2%. **All must hold.**

| | Test | To leave stage 1 | Final: both stages pooled | Final: stage 2 alone |
| --- | --- | --- | --- | --- |
| A | Weight of the projection beside the opening no-vig price | Range above zero | Range above zero | Shown |
| B | Chosen bets minus every eligible bet on the same side of the same market | Range above zero | Range above zero | Shown |
| C | **Return** | +2% or better | **Range above zero** | **Above zero** |
| D | Return with winnings 4% smaller | Above zero | Above zero | **Above zero** |
| E | Return without players who played the night before | Above zero | Above zero | Shown |

- "Range above zero" means the whole 95% range. "Above zero" means the estimate itself.
- **Stage 1 can stop the study and can never pass it.** C has one final reading, so the chance of a false yes is not spent twice.
- **No correction for several tests is needed inside the rule**, because every test must hold. The three markets shown separately carry Holm's correction and decide nothing.
- Shown beside it: every over, every under, the price-only recipe, the same number of unders picked by price alone, half a point worse, 0% and 4% thresholds, months.

**Stage 2 goes first in the report, on its own line**: return, range, bets, and this sentence: "By itself stage 2 has a range of about 4.6 points either way. It can agree with the pooled result. It can rarely prove it."

## Ranges

- **Two-way clustering** by night (which holds the game) and by player: night plus player, minus their overlap, 1.96 standard errors.
- **Resampling**, for B to E: 10,000 draws of whole nights, then separately 10,000 draws of whole players. Each draw takes as many nights (or players) as there are, with replacement, keeps all their rows, and recomputes the whole statistic. 2.5th and 97.5th percentiles. NumPy `default_rng(20261228)`, started afresh for each statistic.
- **The range used is the widest:** the lowest lower end and the highest upper end of the three. A uses two-way clustering only.
- **Test B's baseline is estimated, not assumed.** Each side-and-market average comes from the same sample, chosen bets included, weighted as the chosen bets are. Its error, and its link with the bets, are in the formula. Every draw recomputes both the averages and the weights.

## The last price: reported, never a test

Each bet's value at the last no-vig price, moved to the opening line with the frozen spread, as listed and with the frozen correction for the lean toward overs. The corrected value decides the word:

| Its 95% range | The report must say |
| --- | --- |
| Above zero | "The last price **agrees**" |
| Includes zero | "The last price **does not settle it**" |
| Below zero | "The last price **disagrees**" |

- The word goes in the **first sentence** of any result, for each stage and pooled. The return minus the last-price value is shown with its range.
- If the word is "disagrees", or that difference is clear of zero, the result is called a **meaningful disagreement**, with the two readings side by side: the last price was wrong, or the bets were lucky or flattered.
- Development gave one "agrees" (2024-25) and one "disagrees" (2023-24). A pass with "disagrees" is likely enough that it should surprise nobody.
- A bet with no eligible last price is counted and stays in every test.

## Stop checks, all before results

| Check | Exact count | Void if |
| --- | --- | --- |
| Coverage | **Numerator:** games with 10 or more player-markets left after step 4. **Denominator:** finished regular-season games between two NBA clubs in the stage's dates, both having played earlier that season | Under 85% |
| Broken nights | **Numerator:** market-nights dropped in step 4. **Denominator:** market-nights with at least one player-market passing 1 to 3 | Over 5% |
| Bets | Chosen in step 5 | Under 3,000 (stage 1) or 1,000 (stage 2) |
| Unresolved | Unresolved among chosen bets, counted from status alone | Over 1% |
| Fingerprints | Text, code, weights | Any mismatch |

Coverage was 91% on 2023-24 DraftKings and 64% on 2024-25 ESPN BET, whose feed often opens on lopsided prices. My earlier 90% bar left almost no room, so it is now 85%. If any bet is unresolved, the return is also shown with all of them lost.

## Power

**Whole rule**, simulated on 2023-24 prices, players and nights with about 5,000 stage 1 bets and 1,860 stage 2 bets:

| True return | Leaves stage 1 | **Passes everything** | Test C alone |
| --- | --- | --- | --- |
| -0.3% | 5% | **0.4%** | 0.5% |
| +1.8% | 45% | **18%** | 26% |
| +4.0% | 92% | **71%** | 88% |
| +6.2% | 99.9% | **96%** | 99.9% |

The table in the first proposal covered **test C only**. This rule will usually miss a true 2%, so a stop is not proof of none.

## Stopping

- Each stage is run once. No second threshold, market, book or season.
- **Stage 1 misses any test: prop modeling closes**, and stage 2 stays unopened.
- **The final reading misses any test: closed.** No further search on these markets without new data and Ryan's approval.
- A void may be repaired only for a file that could not be read, and only before results are joined.
- An error after results are joined counts as the one reading, unless Ryan decides otherwise having seen only the error message.
- **A pass leads to one thing: a proposal to save prices with their times.** Never a bet, a Pick, a ticket or a production change.

## Decision for Ryan

Approve registering this and running stage 1, after review? Stage 2 needs a separate yes later.
