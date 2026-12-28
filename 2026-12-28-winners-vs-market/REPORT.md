# Do the Winners probabilities beat the market at the same moment?

December 28, 2026. An assessment, not a registered test: the checks below were chosen after reading the earlier
work, on dates used before, and are exploratory. Games to December 21 only. Nothing in production or a registered study changed.

## Answer

**They cannot, because the number on Winners is the market.** For every league it is the average no-vig chance of the
other books in the morning's check, or DraftKings' own no-vig chance when that average is missing or DraftKings has
since moved (`prediction_cards.card_for`, `picks.js`). The page labels it "Market's chance". Nothing of ours is in it.
Only a game with no market price falls back to the NFL Win Model.

| Number | Question | Can we tell? |
| --- | --- | --- |
| Winners' headline chance | Does it beat the market? | It is the market |
| The same | Does the average of the books beat DraftKings alone? | Not in practice. 129 games: -0.0002 log loss [-0.0015, +0.0010]. Even if the average were exactly right the gain is 0.0001, which would take about 164,000 games to see |
| NFL Win Model (our only printed chance) | Does it beat the market? | **No, it is worse.** On file: 0.6426 against 0.6121 at the close, 3,105 games replayed 2015-2026 |
| The same, as served and at the same moment | Same | New check: +0.0315 [-0.0436, +0.0920] on 72 games. Same size, too few games to settle alone |
| NBA and college | Does our chance beat the market? | We print none. The Signal Score is not a chance |

Positive means worse than the market. The Win Model rows before December 22 are the version that was live then, which was
missing last season's margin and the longer quarterback rule. Added to the closing price it gave nothing (-0.0004 [-0.0012, +0.0004]).

## What is already being tested

- The forward test records frozen models beside DraftKings' price **at the same moment** for all three leagues.
- The incremental-value plan asks whether the NBA ensemble adds anything to that price. It is read once, about March 2028.
- The decision record grades what Picks showed, market and Win Model, from December 22.

So a new "do we beat the market" test would duplicate these. No result of theirs was read here.

## The gap nobody has measured: the age of the number

The page is built in the morning, and the chance on it is often hours old by the game.

| DraftKings' own price, earlier against last before the start | Games | Average move | Log loss, earlier minus last |
| --- | ---: | ---: | --- |
| Morning check, all three leagues, December 3-21 | 158 | 1.9 points | +0.0049 [-0.0048, +0.0164] |
| 5 to 11 AM, NBA | 98 | 2.4 points | +0.0039 [-0.0137, +0.0231] |
| Opening price, NBA | 145 | 3.7 points | +0.0060 [-0.0184, +0.0290] |

All three point toward the later price and **none settles it**. The rows share games. If the last price were exactly right the gain
would be about 0.002 a game, some twenty times the most that averaging the books could give. Later prices are widely found to be
better, but that is not shown here. Morning winners were right slightly more often (104 against 101 of 158), which is noise.

## Recommendation

**Don't start another accuracy test. Design a free price refresh for Winners** (backlog item 2): when the page opens, read ESPN's
DraftKings price and show the current chance beside the recorded morning one. The recorded number stays as it is, so the decision
record, the betting rule and every registered test are untouched.

Design only at first. It has to settle whether a phone browser can read ESPN's feed reliably, what shows when it can't, and
how the two numbers are labelled. Ryan decided on December 24 that the page shows the number the record grades, and turned down a
DraftKings-only one. This would sit beside it, but it reopens that choice and needs Ryan's yes.

**Strongest counterargument.** This copies the market faster and makes none of our forecasting better. The gain is
small and unproven on our own data, and it would almost never change who is picked or create a bet.

**What would change my mind.** ESPN's feed failing in a phone browser, Ryan mostly opening the page in the morning, or
the forward test showing a model that adds to the price.

## Limits

- The log-loss ranges resample whole game days. No correction for looking at several.
- The 72 NFL games are weeks 10 to 15 of one season. The long NFL comparison uses closing prices, which are later than the
  forecast. A morning price should be a little weaker, but the measured gap is several times the age effect above.
- Other seasons have no morning prices on file, so the age question cannot be answered from history.
