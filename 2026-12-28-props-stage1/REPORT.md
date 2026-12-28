# NBA props: the stage 1 script, rehearsed on made-up data

December 28, 2026. Third review round, after `adb43e6`. **Nothing is registered, and no stage 1 line has met a result.** The three review findings were right and are fixed. The script is ready for review.

## What changed

| Finding on revision 2 | Reproduced on its code | Now |
| --- | --- | --- |
| Box score removed before selection | 30 selected bets become 0 | 30 stay selected, all unresolved |
| One participant left in the box score | 29 false voids | 30 unresolved, no void |
| One player listed twice | 31 graded from 30 | 30 unresolved |
| Test E, night-before minutes recorded as zero | Keeps 30 of 30 | Keeps 0 |
| Test E, an unrelated statistic missing | Keeps 30 of 30 | Keeps 0 |
| Whole-rule power | Not labelled as rough | Labelled approximate, with its three shortcuts. No new study |

- The schedule now comes from ESPN's scoreboard and must be whole: 1,230 games, 82 a club.
- Every box score is checked against that schedule and the final score before anything in it is used.
- Weights, settings, thresholds and the five tests are unchanged.

## Tests

| Check | Result |
| --- | --- |
| [Library](evidence/test_library.txt): the findings, 8 other kinds of damage, the schedule | 29 of 29 |
| [The actual script](evidence/test_script.txt) on a whole made-up season, then with three damaged box scores, then 37 missing | 8 of 8 |
| [Locks](evidence/test_locks.txt): no registration, changed file, second check, second read, crash part way | 17 of 17 |
| [Rehearsal with a planted edge](evidence/rehearsal_edge.txt) | Goes on, all five tests hold |
| [Rehearsal with no edge](evidence/rehearsal_noedge.txt) | Stops, all five tests miss |

The planted edge is far larger than any real one could be. It shows the script can say both answers, not that it can find a small edge.

## One pass over the two examined seasons

The new library was compared with revision 2's stored selections, to catch an accidental change. **No setting came from it.** [Output](evidence/same_as_before.txt).

- All 2,460 box scores pass the new checks.
- With the two cup finals put back, all 64,415 player-markets, projections and results are identical.
- The independent schedule leaves cup finals out. That moves 2024-25 from 2,727 to 2,742 bets, still +4.5% [+0.8, +8.1], and 2023-24 from 4,440 to 4,430, +6.1% [+2.8, +9.4]. The cup began in 2023-24, so stage 1 has none.
- Test E's fault had wrongly kept one bet in the two seasons. Its published figures stand to within 0.1 points.

## What remains uncertain

- **Whether the 2021-22 and 2022-23 schedules and box scores pass the new checks.** Looking would open stage 1 inputs. If they fail, the script stops before any result.
- A player missing from the file who scored nothing in under about 5 minutes could still pass as "not listed", a void.
- The locks stop a mistake. They cannot stop somebody who edits the files on purpose; the commit history shows that.
- Everything said before still holds: the opening price has no time attached, half a point worse loses, and the last price disagreed in one of two seasons.

## Files

- [PROPOSED-REGISTRATION.md](PROPOSED-REGISTRATION.md): revision 3.
- [scripts/stage1.py](scripts/stage1.py), [lib.py](scripts/lib.py), [schedule.py](scripts/schedule.py), [guard.py](scripts/guard.py): what would be registered.
- [scripts/test_stage1.py](scripts/test_stage1.py), [make_synthetic.py](scripts/make_synthetic.py): checks and made-up data. [same_as_before.py](scripts/same_as_before.py), [price_only.py](scripts/price_only.py) need the private development files.
- [evidence/frozen_fit.json](evidence/frozen_fit.json): revision 2's weights, plus the price-only baseline from the same two seasons, which decides nothing.

To repeat, with Python 3, NumPy, pandas, SciPy and pyarrow, from `scripts/`: `python test_stage1.py library`, then `script`, then `locks`; `python make_synthetic.py DIR edge`, `python stage1.py --check DIR`, `python stage1.py --read DIR`.
