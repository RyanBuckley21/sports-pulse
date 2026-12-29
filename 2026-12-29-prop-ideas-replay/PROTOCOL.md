# Protocol: does the Ideas order say anything about the next game?

**Frozen before any box score was opened.** Ryan approved one exploratory replay on December 29, 2026. The commit that adds this file is the freeze. The run happens once, afterwards, in a later commit.

This tests a list order. It is not a betting study: no line, price, projection or return is involved, and nothing here changes production or a registered study.

## Questions

1. Does ordering by a player's **weakest window** put better ideas on top than plain **season share**, by enough to justify its extra complexity?
2. Does either order beat **no order** among the same players?
3. Do the counts shown describe the next game honestly?

## Data and restrictions

| | |
| --- | --- |
| Files | `player_box_2024.parquet`, `player_box_2025.parquet`, sportsdataverse's public copy of ESPN box scores: 2023-24 and 2024-25 |
| Rows | Regular season only, filtered inside the file reader. No play-in, playoff, Cup final, preseason or All-Star row is used |
| Status | Both seasons were examined in earlier prop work, points to blocks included. **Exploratory, not a fresh test** |
| Never touched | 2025-26, 2026-27, any prop line or price, any protected record |
| Must be whole | 1,230 games and 82 a club, or the run stops |

## The rule under test

It is the proposed default screen, in [`rule.js`](code/rule.js). Counts come from the **live player pages' own code** (`web/insights/player-logs.js`, SHA-256 `af0d173dfbe2458b2bc908578a800b223a06a0572706026a98737197df644a7f`, checked at run time), fed the same file layout the site uses.

- **Players are ESPN ids.** Names are not even in the files the rule reads.
- **Before each night, only games of earlier days exist.** The night itself supplies one thing: which clubs meet. His club is that of his latest box-score listing before the night.
- **Listed if:** 15+ games for that club, and 20+ minutes in 7+ of his last 10 games played.
- **Numbers:** points 10 to 40 by 5; rebounds 4 to 14 by 2; assists 2 to 12 by 2; threes 1 to 6; PRA 15 to 50 by 5; steals and blocks 1 to 3. With all statistics together, each ladder's smallest number is left out.
- **Level, by season share:** Most games 70% to 85%, Over half 50% up to 70%, Under half 30% up to 50%. The highest number inside the level is taken. His last 10 and last 20 must reach the level's floor too.
- **One card a player**, clean players first, then Check first: missed his club's latest game, started 0-1 of 5 after 8+ of 10 (or 4-5 after 0-2), 20+ minutes in 3 or fewer of his last 5, or a recent game that cannot be read.
- **As on the player pages:** a night off never fills a window. A missing number leaves that statistic's sample. PRA needs all three. An unreadable game is never counted as a night off. After a trade, counts keep the old club's games. **Added here:** a statistic needs 15 games with a number.
- **Ties, always the same:** weakest window, season share, more games, lower ESPN id, then points, rebounds, assists, threes, PRA, steals, blocks. The season order starts at season share.

## What is compared

Same night, same eligible clean players and cards for every arm. **Choosing which statistic a player shows** and **ordering the players** are separated:

| Player's card chosen by | Players ordered by | |
| --- | --- | --- |
| Weakest window | Weakest window | The proposal |
| Weakest window | Season share | |
| Season share | Weakest window | |
| Season share | Season share | The simpler rule |
| Weakest window, or season share | Random | What ordering adds |
| Random | Random | No rule at all |

Random arms are exact averages over every order, not one lucky draw.

**Primary:** Over half, all seven statistics, top 10, nights with **more than 10** clean players. On other nights every order shows the same people. Those nights are counted and reported.

**Measure:** share of shown cards cleared, among players who appeared. Nonappearances are reported apart, by kind, and are neither hits nor misses.

**Uncertainty:** 95% range from 10,000 redraws of whole nights and, separately, of whole players. The wider end is used each time. Each season is also shown alone.

**Described only, deciding nothing:** the other two levels, top 5, each statistic alone, Check first, results by statistic. That is 10 more comparisons, so one or two may look clear by luck.

## Decisions, fixed now

| | Kept only if | Otherwise |
| --- | --- | --- |
| **1. Weakest window** | It beats season share by **1.0 point or more**, the range is above zero, **and** both seasons are above zero | Use season share, the simpler rule |
| **2. Rank numbers** | The order chosen in 1 beats random order with a range above zero, and in both seasons | List by game, no numbers |
| **3. Overstatement** | Season share shown exceeds what happened by 3.0 points or less | The page must say by how much |
| **4. Level names** | Each level's top 10 clears its floor (70%, 50%, 30%), pooled and in both seasons | That level is renamed or dropped |

- **This reverses my earlier suggestion** to keep the weakest window if the two could not be told apart. Ryan asked whether it earns its complexity, so a tie now goes to the simpler rule.
- **The test can easily miss a small gain.** In made-up seasons the range was about 2 points either way. A drop would mean "not shown", not "shown useless".
- Decision 2 is easier to pass than it sounds. Players with a higher past share should clear more often. It shows the order is not noise. It does not show value.

## Order of work

1. Push this file, the code and the made-up test output.
2. Convert both files and check that they are whole. The full files are deleted.
3. Write every card of every night, and fingerprint that file. No result has been joined.
4. Recount every card with a second program that shares no code.
5. Join results and print everything, **once**. A mark is left before it starts.

Only a file that cannot be read may cause a repair, before step 5. No number, level, minimum, window or threshold changes after step 5, and no second version is run.

## How this differs from the live screen

| Live | Replay |
| --- | --- |
| **Injury list removes players who are out and moves doubtful ones down** | **None exists for these seasons.** Players ruled out that day stay in, so nonappearances are higher than live. Others may play hurt |
| Schedule known in the morning | Taken from games actually played, so a postponed game is not a night |
| Logs as they stood that morning | Final, corrected box scores |
| ESPN box scores read by our job | A public copy of them, in the same layout |
| You choose the level, game and number | Default screen only |
| DraftKings may not offer the number | Unknown, and not looked at |

## Published

Totals by night and arm, all printed results, code and fingerprints. Not published: the box scores, or lists of real players' cards.
