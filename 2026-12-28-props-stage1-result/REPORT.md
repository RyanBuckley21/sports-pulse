# NBA props stage 1: goes on, narrowly, and the last price does not settle it

December 28, 2026. 2022-23 regular season, DraftKings opening prices in ESPN's feed. **Hypothetical bets: nobody is known to have been able to get these prices.** Stage 1 is a screen. It can stop the study and can never pass it.

| Test | Needed | Result | |
| --- | --- | --- | --- |
| A. Weight of the projection beside the opening price | Range above zero | +0.156 [+0.092, +0.219] | Holds |
| B. Chosen minus the same side of the same market | Range above zero | +5.6 points [+3.2, +8.0] | Holds |
| C. **Return**, 6,974 bets | +2% or better | **+2.6% [-0.0, +5.2]** | Holds |
| D. Winnings 4% smaller | Above zero | +0.6% [-2.0, +3.2] | Holds, barely |
| E. Without players who took part the night before, 5,795 bets | Above zero | +2.3% [-0.5, +5.2] | Holds |

**Last price: does not settle it, and a meaningful disagreement.** At the corrected last price the same bets are worth -0.5% [-1.4, +0.4]; as listed, -2.9% [-3.8, -2.1]. The return beats the corrected value by 3.6 points [+1.2, +6.1]. Either the last price was wrong, or the bets were lucky or flattered. 462 bets had no last price.

## How to read it

- **The projection carries information the opening price lacks** (A and B are clear). **Profit is not shown**: the return's range reaches zero.
- The return is about half the development figures (+4.5% and +6.0%).
- Half a point worse loses 16.5%, and the opening price has no time attached. Getting that exact line is everything.
- Shown only, deciding nothing: rebounds +4.5%, threes +1.5%, assists -0.5%. None is clear after Holm's correction. The rule forbids dropping a market.
- The price-only recipe found 12 bets, too few for a return, so that line reads "nan" in the output.

## Execution

| Step | Record |
| --- | --- |
| Registration, revision 4 unchanged | `64c276a204b6d8e0c66854c9131e00c0c7519a78`, pushed before any schedule was fetched or box score joined to a line |
| Reviewed code | Identical to `b50144e547983a4d8e3720e759cf7996bf7584b1` |
| `--check`, once: passed | Filed at `cab88c52202dad85a1b62f33dc054d23fdcd1a14`, before the reading |
| `--read`, once: exit 0 | [results.txt](results.txt), [record](read_record.txt) |

Every stop check passed: coverage 97.4% (1,182 of 1,214 games, needs 85%), market-nights dropped 1 of 474, bets 7,182 (needs 3,000), unresolved 0, voids 2.9% (208), invalid box scores 0 of 2,460, every market in at least 96.7% of games, dry run completed. Input and selection fingerprints are in [CHECK.json](CHECK.json).

176 of the 208 voids are players **not listed** in the box score, 32 are listed as sitting out. The registration names a small gap here: a missing player who scored nothing in a few minutes would look the same.

## What a stage 2 would face

Rough arithmetic from the registered rule, not a new analysis. With about 1,860 bets, stage 2 would need a return near +2% or better, mostly because it must stay above zero after the 4% cut. **If the true return were zero, that would still happen about one time in five.** A pass would support saving prices with their times. It would not prove an edge.

Stage 2 is unopened. Before it could run it needs its own definition of a whole schedule for a part season, a script, a review and Ryan's separate approval.
