# NBA props stage 2: last two collection fixes and a price page check

December 28, 2026. Follows `7e8cf08`. **Nothing is registered, and no real stage 2 input was asked for.** Both false passes were right and are fixed. The one-game check found a third fault that would have stopped every real collection. Only `collect2.py` changed among the scripts to be registered, plus the definition's text.

## Price page check, 2023-24

One DraftKings game. Structure and field names only: no line, price or result printed or kept. [Output](evidence/price_format_check.txt).

| Question | Found |
| --- | --- |
| Pages | `count`, `pageIndex`, `pageSize`, `pageCount`. All 170 rows fit on one page of 1,000. Asked for in pages of 43, the four pages held exactly the same rows in the same order |
| Repeats | No identical rows, on one page or across pages |
| Game | All 170 rows name the right one |
| **Book** | A line names its book as `.../casinos/40`, **not `.../providers/40`**. The reviewed script looked only for the second form and **would have refused every real line** |
| **DraftKings' number** | **40 in 2023-24**, 100 this season |
| Players | All 170 rows name one, in all seven markets. The three target names match |
| A game without DraftKings lines | Its page answers 404, and its list of books shows DraftKings without player lines: the evidence the collector asks for |

Two other games were touched. My first pick had no DraftKings lines, which is where the last row comes from. I read only its list of books. Two early requests failed on the number 100 before I found it was 40.

## The two false passes

84 rows a game on two pages of 42, no-edge feed, [reproduced](evidence/test_before.txt) with the review's exact numbers:

| Case | Reviewed script | Now |
| --- | --- | --- |
| Clean | 3,704 bets | **3,704 bets, identical selections** (same fingerprint) |
| 1. Player field gone from page two | Check passes, 1,753 bets, coverage 100%, no away player | Stops, nothing frozen |
| 2. Page one sent again as page two | The same | Stops, nothing frozen |

- **Players.** Every row of the three target markets must name a valid player. A market that is not a player's may name nobody.
- **Repeats.** Over 3 rows already seen on earlier pages stops the collection. Up to 3 are kept and counted. The limit of 3 is my judgment; the real game had none.
- **Book.** Both forms are read. Each game's list of books must show number 100 under the name DraftKings, or everything stops. That is one more free request a game.

## Tests, made-up data

| Part | Result |
| --- | --- |
| [Price pages](evidence/test_prices.txt) | 50 of 50 |
| [Collection and downloads](evidence/test_collect.txt) | 14 of 14 |
| [Locks](evidence/test_locks.txt) | 32 of 32 |
| [Both findings, before and after, and the clean feed](evidence/test_before.txt) | 5 of 5 |
| [Full no-edge rehearsal](evidence/rehearsal_noedge.txt) | Same final result as `7e8cf08` |

The schedule, pooling and damaged-data parts were not run again: `stage2.py` and `guard2.py` are unchanged, and the frozen made-up inputs give identical selections.

## What remains uncertain

- The check used 2023-24. If this season's pages differ, collecting stops with nothing frozen.
- Whether the public 2026-27 box-score file is complete through December 26.
- Earlier limits stand: October to December only, prices without a time, and a true return of zero clearing stage 2's own bar about one time in five.

## Files

[STAGE2-DEFINITION.md](STAGE2-DEFINITION.md) (revision 3); `scripts/collect2.py` (changed), `stage2.py` and `guard2.py` (unchanged); `scripts/test_stage2.py`, `make_synthetic2.py`, `price_format_check.py`.
