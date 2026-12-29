# NBA props stage 2: repeated rows and conflicting ids

December 28, 2026. Follows `bc402a0`. **Nothing is registered, no real stage 2 input was asked for, and no historical format check was run.** Both findings were right and are fixed. Of the scripts to be registered only `collect2.py` changed, plus section 3 of the definition.

## The findings, reproduced

84 rows a game, 450 games, no-edge feed. [Output](evidence/test_before.txt).

| Case | Reviewed script | Now |
| --- | --- | --- |
| Clean | 3,704 bets | **3,704 bets, identical selections**, fingerprint `886f7e93960b` |
| Page one again as page two, only `lastUpdated` changed | Passes: 1,753 bets, coverage 100%, no away player, 0 repeats | Stops |
| Three repeated rows on every second page | Passes: 3,429 bets, 1,350 repeats | Stops |
| One answer holding its first half twice | Passes: 1,753 bets, coverage 100%, no away player | Stops |
| Id 100 with a link to book 58, or the reverse | Reads the id, ignores the link | Stops |
| Player id `abc` | Accepted | Stops |

## What changed

- **Across pages:** rows are compared without update stamps or link options. Any row an earlier page already sent stops everything. The limit of 3 is gone.
- **Inside one page:** repeats in two or more player-markets stop everything, in any order. So does a page where every row is there twice.
- **Kept:** one observation, or one player-market's rows, listed again inside one page. It is counted.
- **Ids:** an id and its link must agree, for the book, the game and the player. Player ids must be whole positive numbers. DraftKings' entry in the list of books must agree with itself and appear once.

My first version of the inside-one-page rule looked at row order. A shuffled copy would have passed, so I replaced it before publishing.

## Tests, made-up data

| Part | Result |
| --- | --- |
| [Price pages](evidence/test_prices.txt) | 91 of 91 |
| [Collection and downloads](evidence/test_collect.txt) | 14 of 14 |
| [Locks](evidence/test_locks.txt) | 32 of 32 |
| [Findings before and after, and the clean feed](evidence/test_before.txt) | 8 of 8 |

Not run again: the schedule, pooling and damaged-data parts and the full rehearsal. `stage2.py` and `guard2.py` are unchanged and the clean selections are identical.

## What remains uncertain

- **The strict rule can refuse an honest feed.** If ESPN really lists single rows of two markets twice in one game, collection stops with nothing frozen, and loosening it would need a new review. The one real game looked at earlier had no identical rows.
- A copy confined to one player-market is kept, so one market of one player could be lost that way. The count shows how often repeats occur.
- This season's pages may differ from 2023-24, and the 2026-27 box-score file may be incomplete. Either stops collection.
- October to December only, prices without a time, and a true return of zero clears stage 2's own bar about one time in five.

## Files

[STAGE2-DEFINITION.md](STAGE2-DEFINITION.md) (revision 5); `scripts/collect2.py` (changed), `stage2.py` and `guard2.py` (unchanged); `scripts/test_stage2.py` (changed), `make_synthetic2.py`. Run a part with `python3 test_stage2.py prices`, `collect`, `locks` or `before` from `scripts`.
