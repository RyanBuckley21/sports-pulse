# Why game 401909310 stopped collection, and a larger fault it exposed

December 28, 2026. Structure only, one game. Follows the stop at `56c9fde`. No registered file or rule was changed; no recollection, registration, check or reading. Everything was compared in memory: no player, line value, price, time, box score, projection or result was shown or saved.

## Conclusion

1. **The repeats look harmless.** They are three pairs outside the three target markets. They fit two sides of one bet that carry the same price.
2. **Stage 2 as registered cannot work on this season's feed.** The rows name no side, and their prices sit in a field the frozen code never reads. It finds **0 usable prices in this game's 70 target rows**. The likely end was a void or an error, not a result.
3. **I should have caught this before registration.** My first feasibility script already treated DraftKings' newer rows as unlabeled and read the other field. I did not carry that into the frozen reader or tell the reviewers. All made-up data used the old format, so every test passed.

## The five questions

[Repeats](evidence/repeats.txt), [fields](evidence/fields.txt), [pairs and reader](evidence/reader.txt).

**1. Which markets?** 497 rows. The three target markets hold 70 and repeat **none**. Of the other 427, three repeat: `1st Team FG Scorer Exact`, `2nd Half Total` and `Team Total Points`, one each. The points and blocks case the review tried is not what happened here.

**2. Exact or not?** All three are exact, update stamp included. Removing stamps and link options finds no more.

**3. How often, and what?** Each appears twice, side by side. Every one of these markets has exactly two rows for each player or team, and so do the three pairs with a repeat. So **no row in those pairs was replaced**: the pair is there, and its two rows are identical. The feed names no side, so two sides with the same line and price look like a repeat. That is an inference, since nothing in a row says which side it is.

**4. Page sizes.** 1,000, 500, 100, 43, 17 and 7 gave the same rows, the same multiplicities and the same order. At size 100 one identical pair fell across two pages, so the "no row on a later page" rule would misfire too.

**5. Target player-markets.** 35: rebounds 13, assists 12, threes 10. All have exactly two neighboring rows at one line. **Neither side is named in any.** No pair has two equal prices, so none could be mistaken for a repeat in this game.

## What the frozen code expects and what the feed holds

| | 2022-23, stage 1 | This game |
| --- | --- | --- |
| Side | Named: `open.over` or `open.under` | Not named anywhere, 0 of 497 rows |
| Opening price | `open.over.decimal` | `odds.decimal.open` |
| Latest price | `current.over.decimal` | `odds.decimal.value` |
| Line | `open.target.value` | The same |

Only this game was looked at now. The published December 28 coverage run read its prices from `odds.decimal` on 95 games of 12 days this season and found them on every sampled day, so the format is probably season-wide.

**Which row is the over?** My first script assumed the first one, with a comment saying `step1.py` checked it. I find no such check there. **Treat that order as unproven.**

## Established, and still unknown

| Established for this game | Not established |
| --- | --- |
| The answer is stable across six page sizes, and its count matches | Whether whole player-markets were never sent. Complete pairs cannot show that |
| No target row repeats, and no observed target pair is broken | Any outside check: DraftKings is the only book listed for this game |
| The repeated pairs lost no row | Whether the first row is the over |
| The frozen reader gets nothing from it | Other games, beyond the coverage run above |

17 players have some line; 8 have all three target markets, 4 two, 3 one and 2 none. That may be normal, and it proves nothing either way.

## Recommendations

- **Broader repeat diagnostic: not justified.** It cannot change the conclusion that the reader does not fit the feed.
- **Zero-repeat condition: leave it as it is for now.** No registered run can use it. It does not suit this feed: a target pair priced alike on both sides would trip it, and dropping one row would lose a real side. If stage 2 is ever reopened, "every target player-market has exactly two rows" would be the better test, reviewed first.
- **Do not register again on this code.** Stage 2 needs a new reader and proof of which row is the over. With the sides unknown, half the bets could be graded backwards.
- **One bounded step, if Ryan wants to continue:** look for a source that names the sides, so the row order can be proven without any result. I do not know that one exists. If it cannot be proven, close stage 2 as **untestable on this feed**, which is not a statistical miss.
