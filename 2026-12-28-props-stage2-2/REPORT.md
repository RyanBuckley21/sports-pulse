# NBA props stage 2: corrections and scoreboard format check

December 28, 2026. Follows `85ebd4b`. **Nothing is registered, and no real stage 2 input was asked for.** All five review findings were right and are fixed. The format check found a sixth problem, also fixed. Model settings, tests, stop limits and dates are unchanged.

## Format check, 2024-25 only

94 days asked, one at a time: October 1 to December 26, 2024, and seven later days up to April 13, 2025. No lines, no modeling, no scores printed. [Output](evidence/format_check.txt).

| Question | Found |
| --- | --- |
| Records as of each game? | **Yes, for 447 of 448** counted games to December 26, both clubs. One game (November 23, 2024) shows both clubs' **final** records of the season. Each club's next game is right again |
| Competition types | `STD`; `CC` for the cup final, December 17; `ALLSTAR` for three All-Star games |
| Postponed and canceled | `STATUS_POSTPONED` (5) and `STATUS_CANCELED` (1), both not completed. No repeated game id |
| Eastern dates | 565 of 565 games fall on the day asked for, though 426 carry the next day in UTC |
| A day without games | Names the NBA, but not the day |

**The first definition would have stopped on that one game for no good reason.** A wrong record is now excused only when the same club's next listed game is right. A missing game still stops it, even straight after a wrong record.

## The five findings

| Finding | Reviewed script, reproduced | Now |
| --- | --- | --- |
| 1. Types removed from the last 15 games | 450 games become 435, coverage 100%, check passes | Unknown type stops. Box scores must match **counted** games |
| 2. Second price page missing, every game | 3,704 bets become 3,233, coverage 100%, check passes | Stops. Counts and pages must agree |
| 3. Lines naming another game and book | Accepted, 3,704 bets | Stops on a single wrong row |
| 4. Made-up registration and the network | Reached | Refused before any request, and at each one |
| 5. A five-name list without the openings | Check passes | Exactly the five names, in the check and the reading |

My second line differs from the review's 2,940 because my made-up first page kept 66 of 84 rows.

**Downloads.** The collector now fetches the two full-season files itself and deletes each right after filtering. Tests confirm both are gone after success, a cut-off download, a broken file and an incomplete one. I also deleted my own full 2025-26 file, left from the first study. Stage 1's own fingerprinted inputs are kept as they are.

## Tests, all on made-up data

| Part | Result |
| --- | --- |
| [Schedule, types, records](evidence/test_schedule.txt) | 29 of 29 |
| [Collection and downloads](evidence/test_collect.txt) | 14 of 14 |
| [Price pages](evidence/test_prices.txt) | 32 of 32 |
| [Findings on the reviewed script](evidence/test_before.txt) | 5 of 5 |
| [Pooling and the final rule](evidence/test_pooled.txt) | 18 of 18 |
| [Damaged or late data](evidence/test_damage.txt) | 10 of 10 |
| [Locks](evidence/test_locks.txt) | 32 of 32 |

Rehearsals: [edge](evidence/rehearsal_edge.txt) holds, [no edge](evidence/rehearsal_noedge.txt) misses, [edge in stage 1 only](evidence/rehearsal_mixed.txt) misses. Their final results are the same as before these corrections.

## What remains uncertain

- The price pages' own format is unchecked, because looking would open lines. The fields for game, book and page count are the ones my first study's download already relied on. The row count and page number are assumed. If wrong, nothing is frozen.
- Whether the public 2026-27 box-score file is complete through December 26.
- A club's last listed game with a wrong record would stop the collection. That would come to Ryan.
- Everything said before about the size of the edge, October-December only, and prices without a time still holds.

## Files

[STAGE2-DEFINITION.md](STAGE2-DEFINITION.md) (revision 2); `scripts/stage2.py`, `collect2.py`, `guard2.py` (what would be registered); `scripts/test_stage2.py`, `make_synthetic2.py`, `format_check.py`. To repeat, as in the folder before, with two more parts: `python test_stage2.py prices` and `before`.
