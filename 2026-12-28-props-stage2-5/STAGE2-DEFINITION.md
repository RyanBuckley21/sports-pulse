# Stage 2 definition, revision 6: NBA props at the opening price

**PROPOSED. NOT REGISTERED.** Revision 5 was registered on December 28, 2026 and its one collection stopped on a schedule error with nothing frozen ([record](../2026-12-28-props-stage2-stopped/REPORT.md)). No 2026-27 result, box score or DraftKings line has been asked for. [Revision 4](../2026-12-28-props-stage1-2/PROPOSED-REGISTRATION.md) stays in force word for word: question, model, weights, settings, betting threshold, tests, ranges, last-price rule and stopping rules. This file adds only what it left open for stage 2. Its "1,230 games or nothing runs" cannot apply to a part season, so section 2 replaces it for 2026-27.

"Revision 4" here always means the proposal above. **Amended from revision 5 (`eb315c8`), after the stop:**

- One exception to the date rule, for a preseason event ESPN files a day early (section 2, item 1).
- Ryan's zero-repeats condition and "any error goes to Ryan", which stood only in the first registration, are now written here too (sections 3 and 6).

Every statistical rule, threshold, date boundary, model setting and completeness check is the same.

## 1. Dates

| Data | Days asked for | Used for |
| --- | --- | --- |
| 2025-26 schedule and box scores | October 1, 2025 to April 12, 2026, regular season | Player history only. Its lines are never asked for |
| 2026-27 schedule and box scores | October 1 to December 26, 2026 | History, and results of the window's bets |
| DraftKings lines | **Games of October 27 to December 26, 2026** | The bets |

- Days are Eastern. A 10:30 PM game on December 26 counts. December 27 does not.
- The scoreboard is asked one day at a time, so no later day is ever requested. The 2025-26 requests end before the play-in.
- The two box-score files also hold later games. The collector downloads each to a temporary folder, reads only the days, regular-season rows and 11 columns it needs, and **deletes the full file at once, also after an error**. Only the cut copy is kept.
- The check and the reading each test every date again, before anything is worked out. One row outside stops the work.

## 2. A complete part season

Nothing is frozen, checked or read unless all of these hold:

1. **Every day was answered**, October 1 to December 26, each with only its own games. The saved count for each day matches.
   - One exception, for 2025-26 too. ESPN files a 5:30 AM Eastern preseason game of October 3, 2025 under October 2. An event dated **the very next day** is left out of the games and listed in `INPUTS.json`, if its season number **and** its name both say preseason, it belongs to the right season and is of the standard type. The answer must also hold at least one event of its own day, and no event may be given twice. **Any other event dated another day still stops the work.** Preseason events are never used, with or without this exception.
2. **Every club's record agrees.** After each listed game, the wins and losses the scoreboard shows for that club must equal those worked out from the listed scores. One missing game breaks this for every later one.
   - One exception, because ESPN's 2024-25 scoreboard had it once in 448 games: a wrong record is excused if the **same club's next listed game is right**, which confirms the count through both. Never the club's last listed game, never two in a row, at most 1% of club-games. The number is reported.
3. **Every game has a known type.** Season type 1 (preseason) or 2, and within 2 only `STD` (counted), `CC` (cup final) or `ALLSTAR`. The last two are the only named exclusions. Any other or missing type stops the work.
4. **The box-score file agrees with the counted games.** Every game it holds between two NBA clubs must be a counted game or a named exclusion. Being listed is not enough: a postponed, preseason or untyped game with a box score stops the work. This also catches a missing last game, which records cannot.
5. Every game is finished and has a winner, no game is listed twice, no club plays twice in a day, and all 30 clubs appear. Games marked `STATUS_POSTPONED` or `STATUS_CANCELED` are left out.
6. 2025-26 must be whole: 1,230 games, 82 a club.

**Coverage denominator:** finished regular-season games in the window whose two clubs had both already played that season, games before October 27 included. It comes from the schedule alone, so a game without lines stays in it. Numerator and the 85% bar are as in revision 4.

## 3. Collecting

`collect2.py` runs after registration. Any gap, failed request or box-score file that lacks over 1% of a season's games freezes **nothing**, and any stop goes to Ryan before another attempt. Once everything is there it writes `INPUTS.json` with five fingerprints, and cannot run again. The check and the reading each require **exactly the five expected names** in that list. That file is committed before the check.

**Price pages.** Every page must state the row count, page number and page count. They must agree from page to page, and the rows received must equal the rows promised. A missing later page stops everything. 

**Repeated rows.** Rows are compared by substance: update stamps and link options are ignored. Anything ambiguous stops everything:

- **Any row on a later page that an earlier page already sent.** There is no tolerance.
- Inside one page, **repeats in two or more player-markets**, in any order, or a page where every row is there twice.

One observation listed again inside one page, or one player-market's rows, is kept and counted in `INPUTS.json` as `single_rows_listed_twice`. **That count must exist and be the integer zero before `--check`** (Ryan, December 28). It is verified by hand. If it is positive, missing or invalid, only collection metadata is reported, and nothing more is done without Ryan's approval.

**Whose player.** Every row of the three target markets must name a valid player: a whole positive number, given directly or in the link. If both are given they must agree. One that does not stops everything. A market that is not a player's may name nobody and is left out.

**Whose lines.** Each game's list of books is asked for first. Book 100 must be the one named DraftKings, because ESPN's number for it has changed: it was 40 in 2023-24. Every row must then name the requested game and book 100, and **an id and its link must agree**. The same holds for DraftKings' entry in the list of books, which may appear once. One row that does not stops everything.

**No lines, or a broken download?** A game counts as having no lines only on evidence:

- a whole answer with zero rows; or
- no such page, **and** a whole list of that game's books that shows no DraftKings player lines.

Anything else stops everything. Games without lines are counted by reason, and stay in the coverage denominator.

**Made-up data can never reach the network**, and real data can come from nowhere else. Both are checked before the first request, and again at each one.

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
2. `collect2.py` freezes the inputs. `INPUTS.json` is pushed. The zero-repeats condition is verified.
3. `--check`, once. Selections are written and hashed first. Bets are then joined to who played, never to a statistic. The dry run covers stage 2 and the pooled reading, with coin flips for **both** stages. `CHECK.json` is pushed.
4. `--read`, once, only if the check passed. The final result is on disk before any last price or other optional figure is worked out.

Stop limits are revision 4's: coverage 85%, broken nights 5%, **1,000 bets**, unresolved 1%, voids 10%, invalid box scores 2%, each market in half the games with 50 played bets, 50 rested bets, dry run completed. A void or an error goes to Ryan before any repair or retry.

## Limits, stated in advance

- Stage 2 covers October to December only. A pass says nothing direct about January to April.
- The scoreboard's format was checked on 2024-25 ([output](../2026-12-28-props-stage2-2/evidence/format_check.txt)). The price pages were checked on one 2023-24 game ([output](../2026-12-28-props-stage2-3/evidence/price_format_check.txt)). October 1-20, 2025 and October 1-19, 2026 were then checked for dates and types ([output](evidence/october_dates.txt)). **October 21, 2025 to April 12, 2026 and October 20 to December 26, 2026 have not been.** If this season's differ, collecting stops with nothing frozen.
- A day without games carries nothing that names the day. Records and the box-score file are what would expose a wrongly empty one.
- The opening price still has no time attached.
