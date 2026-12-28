# Proposed registration, revision 4: NBA props at the opening price

**PROPOSED. NOT REGISTERED. Nothing below may be run on real data until Ryan approves it.** If approved, a `REGISTRATION.json` is committed holding Ryan's approval and the sha256 of this text, [the frozen weights](evidence/frozen_fit.json), the four scripts, and the stage 1 openings file (`0cb4823fb9c9a96ae3ab197690b67c674df841cc3e52b0532fbeeb60abd47f08`). `stage1.py` refuses to start unless every one matches.

Changed from revision 3: stops for a missing market, too few rested bets and a failed dry run; the check joins who played and never a statistic; an optional reading can no longer cost the result; overtime must match between clubs; the night before is judged by the player's own club. The weights, settings, betting threshold and tests are the same.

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
- **The stage 1 script covers stage 1 only.** Stage 2 needs its own script, review and approval.
- Stage 2 cuts every input at December 26, 2026 **before** working anything out. No projection or expected minutes exist for a protected game. No play-in, playoff or All-Star game.

## Schedule and box scores

- **The schedule comes from ESPN's scoreboard, never from the box-score file.** It decides which games exist and on which Eastern day. Each season must have exactly 1,230 finished games and 82 a club, or nothing runs. Cup finals, All-Star, play-in and playoff games are out.
- **A box score is valid only if** both scheduled clubs and no other are in it, on the scheduled day; nobody is listed twice, or in two games that day; everyone is marked as having played or not; each club's points add up to its score; and, where every minute is recorded, each club's minutes are within 5 of 240 plus 25 for each overtime, with **the same number of overtimes for both clubs**.
- **An invalid or missing box score changes no selection in its game.** Its bets are **unresolved**, never void. It is left out of player history whole.
- One gap remains: a player missing from the file who scored nothing in under about 5 minutes, or in a game with missing minutes, would pass as "not listed". Those voids are counted separately from "listed out".

## Order of work, fixed

Each step may read only what is listed. Nothing later may change an earlier step.

1. **Openings.** Opening fields only. Exactly one distinct pair, over and under at one line. Otherwise out.
2. **Projection.** Games on strictly earlier dates. Settings 4 / 25 / 50. League average from the 365 days before the date. A history game with a missing statistic or minutes is left out whole.
3. **Eligible.** Margin 2-12%, no-vig chance 35-65%, five or more earlier games, one of them this season. It applies to every listed player, whether or not he later plays.
4. **Broken nights.** Per book, market and night. **Denominator: that night's player-markets passing 1 to 3.** Numerator: those whose line is over 2 typical misses from the projection (rebounds 2.6, assists 2.1, threes 1.4). Dropped whole when the numerator is 3 or more **and** over 10%.
5. **Bets.** Chance from the frozen weights. One unit on the better side when its expected return is over 2%. No refit, no cap.
6. **Coverage counts and stop checks** (below). Still no results.
7. **Who played, then results.** In a valid box score, listed out or not listed: **void**. Took part but the statistic is missing, or no valid box score: **unresolved**, never a win or a loss. Every bet gets exactly one status, and played + void + unresolved must equal the bets. A push returns zero.

## Tests

One hypothesis: three markets pooled, above 2%. **All must hold.**

| | Test | To leave stage 1 | Final: both stages pooled | Final: stage 2 alone |
| --- | --- | --- | --- | --- |
| A | Weight of the projection beside the opening no-vig price | Range above zero | Range above zero | Shown |
| B | Chosen bets minus every eligible bet on the same side of the same market | Range above zero | Range above zero | Shown |
| C | **Return** | +2% or better | **Range above zero** | **Above zero** |
| D | Return with winnings 4% smaller | Above zero | Above zero | **Above zero** |
| E | Return without players who took part the night before | Above zero | Above zero | Shown |

- "Range above zero" means the whole 95% range. "Above zero" means the estimate itself.
- **Test E reads the box scores, not the projection history.** A player took part if his club's box score the night before does not mark him as sitting out, whatever his minutes or statistics say. His club is the one in tonight's box score. If **that club** played the night before and the box score is not valid, or he is listed in an invalid one, it is unknown and he is left out of E. The other club's box score does not matter.
- **Stage 1 can stop the study and can never pass it.** C has one final reading, so the chance of a false yes is not spent twice.
- **No correction for several tests is needed inside the rule**, because every test must hold. The three markets shown separately carry Holm's correction and decide nothing.
- Shown beside it: every over, every under, the price-only recipe (weights frozen from the same two seasons), as many unders as the rule bets, picked by that recipe, half a point worse, 0% and 4% thresholds, months.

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
- **If fewer than 50 bets have one, or the working fails, the word is "NOT AVAILABLE".** Tests A to E are saved first and do not change. The check counts last prices and never stops on them. The other figures shown beside the tests work the same way, one by one.

## Stop checks, all before results

`--check` writes and hashes the selections **first**, then joins the bets to who played and to whether each statistic exists, **never to its value**, then prints these counts. The box-score files are open in full, because projections need earlier games' statistics and completeness needs points. It is made once. `--read` works out the selections again and refuses if they, or any input, differ.

| Check | Exact count | Void if |
| --- | --- | --- |
| Coverage | **Numerator:** games with 10 or more player-markets left after step 4. **Denominator:** finished regular-season games between two NBA clubs in the stage's dates, both having played earlier that season | Under 85% |
| Broken nights | **Numerator:** market-nights dropped in step 4. **Denominator:** market-nights with at least one player-market passing 1 to 3 | Over 5% |
| Bets | Chosen in step 5 | Under 3,000 (stage 1) or 1,000 (stage 2) |
| Unresolved | Unresolved among chosen bets, counted from status alone | Over 1% |
| **Voids (new)** | Void among chosen bets. Development: 0.6% and 2.8% | Over 10% |
| **Box scores (new)** | Invalid or missing, of all games in the stage and its history season. Development: 0 of 2,460 | Over 2% |
| **Each market (new)** | For rebounds, assists and threes separately: share of the coverage denominator's games with one or more player-markets left after step 4 | Any under 50% |
| **Bets by market (new)** | Bets whose status is played, for each market | Any under 50, the least any average here needs |
| **Rested bets (new)** | Played bets on players known not to have taken part the night before | Under 50 |
| **Dry run (new)** | Tests A to E worked out on this data with coin flips in place of results | Error, or a test without a number |
| Fingerprints | Text, code, weights | Any mismatch |

Coverage was 91% on 2023-24 DraftKings and 64% on 2024-25 ESPN BET, whose feed often opens on lopsided prices. My earlier 90% bar left almost no room, so it is now 85%. If any bet is unresolved, the return is also shown with all of them lost.

## Power

**Approximate whole-rule power**, simulated on 2023-24 prices, players and nights with about 5,000 stage 1 bets and 1,860 stage 2 bets:

| True return | Leaves stage 1 | **Passes everything, about** | Test C alone |
| --- | --- | --- | --- |
| -0.3% | 5% | **0.4%** | 0.5% |
| +1.8% | 45% | **18%** | 26% |
| +4.0% | 92% | **71%** | 88% |
| +6.2% | 99.9% | **96%** | 99.9% |

**This is an approximation, not the registered procedure.** The simulation draws results independently, uses an ordinary range widened by 5% in place of night-and-player clustering and the widest-of-three rule, and uses the return's standard error for test B. The true figures could be somewhat higher or lower.

The table in the first proposal covered **test C only**. This rule will usually miss a true 2%, so a stop is not proof of none.

## Stopping

- Each stage is run once. No second threshold, market, book or season.
- **Stage 1 misses any test: prop modeling closes**, and stage 2 stays unopened. Ryan, December 28, 2026: no alternative thresholds, additional markets or rescue experiments.
- **The final reading misses any test: closed.** No further search on these markets without new data and Ryan's approval.
- A void goes back to Ryan. It may be repaired only for a file that could not be read or was damaged, and only before results are joined.
- `--read` leaves a mark before it joins results, and will not start twice. An error after that counts as the one reading, unless Ryan decides otherwise having seen only the error message.
- **A pass leads to one thing: a proposal to save prices with their times.** Never a bet, a Pick, a ticket or a production change.

## Decision for Ryan

Approve registering this and running stage 1, after review? Stage 2 needs a separate yes later.

**Not checked, because it would open stage 1 inputs:** whether the 2021-22 and 2022-23 schedules and box scores pass the tests above. If they do not, `--check` says so before any result and the study stops for Ryan.
