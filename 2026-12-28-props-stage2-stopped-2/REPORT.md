# NBA props stage 2, revision 6: collection stopped, nothing frozen

December 28, 2026. Registered at `45e0d7d9d81b29c431d0ab190d9a5332c3b61313`, reviewed code `750c160`. **This is an error, not a result. It says nothing about the props model.** The first registration and the first stop are unchanged.

The one collection run stopped after 2 minutes 13 seconds ([output](evidence/collect_output.txt)):

> STOPPED. 401909310 lines: page 1 repeats its own rows in more than one player-market

## How far it got

| Step | Outcome |
| --- | --- |
| Both schedules | Collected and accepted. The script cannot reach the lines otherwise: every day answered, known types, club records, 1,230 games for 2025-26 |
| Both box-score files | Cut to the allowed days and accepted against the schedule, at most 1% of games missing. The full downloads were deleted |
| DraftKings lines | Requests began. **Game 401909310 broke the repeat rule** |
| Preseason exceptions, `single_rows_listed_twice` | Not available: both are written only in `INPUTS.json`, which does not exist |
| `--check`, `--read` | Not run |

- **Nothing was saved.** Lines received for some games were held in memory and lost when the script ended. How many is not known. No line, price, selection or result was printed or looked at.
- No retry, repair or further request since.

## What the message means

One page of that game's lines held rows that were the same in substance as other rows on it, update stamps aside, in two or more player-markets; or every row on it twice. The script does not say which, how many, or which markets.

This rule was tightened in revision 5, and its report warned that it could refuse an honest feed. Two readings are possible and **I have not established which is true**:

1. ESPN lists some rows twice and nothing is missing. The rule is then too strict.
2. The repeats took the place of other rows. The stop is then right, and that game's lines are incomplete.

## What a decision has to cover

- Whether to look at that game's page by structure only: rows, repeats, which markets, and whether every player-market is there in full. No price, line, box score or result.
- Other games may hold repeats too. The run stopped at the first one reported.
- Any rule that lets repeats through also runs into the registered condition that `single_rows_listed_twice` is zero. Changing that is Ryan's decision.
- A correction would need review and a third registration.
