# Stage 2 definition: NBA props at the opening price

**PROPOSED. NOT REGISTERED. No real stage 2 input has been asked for.** [Revision 4](../2026-12-28-props-stage1-2/PROPOSED-REGISTRATION.md) stays in force word for word: question, model, weights, settings, betting threshold, tests, ranges, last-price rule and stopping rules. This file adds only what it left open for stage 2. Its "1,230 games or nothing runs" cannot apply to a part season, so section 2 replaces it for 2026-27.

## 1. Dates

| Data | Days asked for | Used for |
| --- | --- | --- |
| 2025-26 schedule and box scores | October 1, 2025 to April 12, 2026, regular season | Player history only. Its lines are never asked for |
| 2026-27 schedule and box scores | October 1 to December 26, 2026 | History, and results of the window's bets |
| DraftKings lines | **Games of October 27 to December 26, 2026** | The bets |

- Days are Eastern. A 10:30 PM game on December 26 counts. December 27 does not.
- The scoreboard is asked one day at a time, so no later day is ever requested. The 2025-26 requests end before the play-in.
- The two box-score files also hold later games. Only the days, rows and 11 columns above are read, and a cut copy is saved. The full downloads are then deleted.
- The check and the reading each test every date again, before anything is worked out. One row outside stops the work.

## 2. A complete part season

Nothing is frozen, checked or read unless all of these hold:

1. **Every day was answered**, October 1 to December 26, each with only its own games. The saved count for each day matches.
2. **Every club's record agrees.** After each listed game, the wins and losses the scoreboard shows for that club must equal those worked out from the listed scores. One missing game breaks this for every later one.
3. **The box-score file agrees.** A game it holds between two NBA clubs that the scoreboard does not list stops the work. This catches a missing last game, which records cannot.
4. Every game is finished and has a winner, no game is listed twice, no club plays twice in a day, and all 30 clubs appear. Postponed and canceled games are left out. So is the cup final, which does not count in records.
5. 2025-26 must be whole: 1,230 games, 82 a club.

**Coverage denominator:** finished regular-season games in the window whose two clubs had both already played that season, games before October 27 included. It comes from the schedule alone, so a game without lines stays in it. Numerator and the 85% bar are as in revision 4.

## 3. Collecting

`collect2.py` runs after registration. Any gap, failed request or box-score file that lacks over 1% of a season's games freezes **nothing**, and it may be run again. Once everything is there it writes `INPUTS.json` with five fingerprints, and cannot run again. That file is committed before the check.

## 4. Pooling

- Stage 1's rows are rebuilt by its own frozen code from its private inputs. Inputs, selections and statuses must match its published fingerprints and counts.
- **Its five test lines must come back character for character before stage 2 is opened.** Otherwise the work stops with stage 2 unread. No other stage 1 figure is worked out, apart from its bets' last-price values, which the pooled last-price rule needs.
- Rows are joined and go through the same function as in stage 1: a bet counts the same in either stage, and test B's averages come from both together.
- **A player keeps one id, so he is one cluster and one resampling unit across both seasons.** Nights never repeat.
- Each stage's projections, eligibility and broken nights are settled separately, before pooling.

## 5. The final reading

| | Stage 2 alone | Pooled |
| --- | --- | --- |
| A, B | Shown | Range above zero |
| C. Return | **Above zero** | Range above zero |
| D. Winnings 4% smaller | **Above zero** | Above zero |
| E. Without players who took part the night before | Shown | Above zero |

- **All seven must hold.** Exactly zero, or a missing number, is a miss.
- The report opens with stage 2 alone: return, range, bets and its last-price word. Next comes revision 4's sentence on what stage 2 can and cannot prove, then its C and D. Only then the pooled result with its own last-price word.
- **A miss closes prop modeling. A pass authorizes only a proposal to collect prices with their times, subject to Ryan's separate approval.** Never a bet, a Pick, a ticket or a production change.

## 6. Order and locks

1. Ryan approves. `REGISTRATION.json` (stage 2) is pushed with fingerprints of this file, the three scripts, stage 1's frozen files and its published result.
2. `collect2.py` freezes the inputs. `INPUTS.json` is pushed.
3. `--check`, once. Selections are written and hashed first. Bets are then joined to who played, never to a statistic. The dry run covers stage 2 and the pooled reading, with coin flips for **both** stages. `CHECK.json` is pushed.
4. `--read`, once, only if the check passed. The final result is on disk before any last price or other optional figure is worked out.

Stop limits are revision 4's: coverage 85%, broken nights 5%, **1,000 bets**, unresolved 1%, voids 10%, invalid box scores 2%, each market in half the games with 50 played bets, 50 rested bets, dry run completed. A void or an error goes to Ryan before any repair or retry.

## Limits, stated in advance

- Stage 2 covers October to December only. A pass says nothing direct about January to April.
- Two scoreboard formats are assumed from its known layout, not checked: that a past game shows the club's record **as of that game**, and the names of the postponed and canceled states. If wrong, collecting stops with nothing frozen.
- The opening price still has no time attached.
