# NBA props: final corrections to the stage 1 script

December 28, 2026. Follows `abc96db`. **Nothing is registered, and no stage 1 line has met a result.** All four review findings were right and are fixed. Made-up data only this round: the examined seasons were not touched.

| Finding on revision 3 | Reproduced on its script | Now |
| --- | --- | --- |
| 1. All last prices missing | Check passes with 11,999 bets, then a crash after the reading had started, with no result | Same bets. Tests A to E identical, character for character. The first sentence says the last price is not available |
| 2. Threes missing | Check passes with 9,786 bets, then the same crash | Void before results. Also void when threes appear in one game of five |
| 3. The check joined actual results | Seen in the code | It gets a table of who played and whether each statistic exists. It completes with the results step disabled |
| 4a. Overtime differing between clubs | Seen in the code | Box score invalid |
| 4b. Test E used both clubs' earlier box scores | Seen in the code | Only the player's own club counts |

**Added beyond the four, for review:**

- **A dry run.** The check works out tests A to E on the same data with coin flips for results. Anything that would crash the reading shows up before it is opened.
- **Two small minimums**, 50 played bets a market and 50 rested bets, because no average here is worked out on fewer. Each market must also appear in half the games.
- Tests A to E are saved before anything optional runs, and each optional figure can fail alone.

The model, weights, betting threshold, five tests and earlier stop limits are unchanged. Both rehearsals give the same tests A to E as revision 3.

## Tests

| Check | Result |
| --- | --- |
| [Library](evidence/test_library.txt) | 39 of 39 |
| [Script on damaged box scores](evidence/test_script.txt) | 8 of 8 |
| [Locks](evidence/test_locks.txt) | 17 of 17 |
| [Last prices missing or nonsense](evidence/test_lastprice.txt) | 6 of 6 |
| [Market missing, and the check cannot open results](evidence/test_market.txt) | 6 of 6 |
| [Planted edge](evidence/rehearsal_edge.txt), [no edge](evidence/rehearsal_noedge.txt) | Goes on, stops |

## What remains uncertain

- Whether the 2021-22 and 2022-23 schedules and box scores pass. Looking would open stage 1 inputs. If not, the check stops first.
- The overtime rule has not been tried on real box scores, for the same reason and because development analysis is closed.
- The check still opens whole box-score files: projections need earlier games' statistics. What it cannot do is join one to a chosen bet.
- The 50% market bar is a judgment, not a measurement.
- The opening price has no time attached, half a point worse loses money, and the last price disagreed in one of two seasons.

## Files

[PROPOSED-REGISTRATION.md](PROPOSED-REGISTRATION.md) (revision 4); `scripts/stage1.py`, `lib.py`, `schedule.py`, `guard.py` (what would be registered); `scripts/test_stage1.py`, `make_synthetic.py`; [frozen weights](evidence/frozen_fit.json), unchanged. To repeat, from `scripts/`: `python test_stage1.py library`, and the same with `script`, `locks`, `lastprice` and `market`. The tests also run the two earlier folders' code, so keep them side by side.
