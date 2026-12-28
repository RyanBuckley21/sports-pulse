# NBA: is "N1 minus D beside the closing price" real?

December 28, 2026. Finished regular seasons only, 2016-17 to 2025-26. No 2026-27, play-in or playoff game was used, and no registered study was read or changed.
**Kind of number: retrospective, against the market. Bets are hypothetical.** Plan filed first: commit `4eac23c`, before any test here.

## Answer

| Explanation | Verdict |
| --- | --- |
| Leakage | **Not found**, and the usual routes are closed |
| Artifact of the method or of the closing price | **No** |
| Statistical selection | **Explains part of the size, not all of it.** On seasons that had not suggested the lead, the weight is about half: +0.16 [-0.10, +0.41], against +0.33 |
| Genuine information | **Probably yes, small, and not shown to be usable** |

**Recommendation: park it.** The rule filed in the plan asks for a replication clear of zero before pursuing. It was positive and not settled (one-sided p 0.11), which is "park". Nothing should be built, and nothing on the site changes.

## 1. The finding, restated

Beside the no-vig close, the gap between two of our models, N1 (club results plus player values) and D (club results plus an older absence adjustment), has weight +0.33 [+0.16, +0.51] on 6,755 games. It reproduces.

**It was never independent of what prompted it.** N1 beat D by 0.0077 on results but 0.0009 scored against the price. That discrepancy, 0.0068, is by arithmetic the average of (result minus price) x (N1 minus D). The lead is the same number, retested. "Six of six seasons" is therefore not extra evidence.

## 2. Leakage

| Test | Result |
| --- | --- |
| Rebuild from files cut at 12 dates, that day's scores and box scores replaced by noise | **Nothing moved** (97 games, largest change 1e-13). Columns meant to leak did move, so the test works |
| Injury-report names matched with earlier games only, not whole-season rosters | No N1 or D forecast changes |
| No injury report in either model (N6 minus C) | +0.35 [+0.15, +0.55]. **The report is not the source** |
| Player values 1, 2, 4, 8 weeks old | +0.32, +0.35, +0.38, +0.31. No fading |
| Player values frozen at the end of last season | +0.26 [+0.09, +0.43] |
| Both at once: no injury report and last season's player values (added later) | +0.30 [+0.08, +0.51] |
| **Planted leak**: values from one week ahead | +0.80, z 17. The test does catch a leak |

A result that survives with last season's player values and no injury report cannot come from late news or from the game itself. A leak nobody thought to test can never be ruled out completely.

## 3. The closing price

- Eight other versions of the price (two other ways of removing the margin, the spread, price and spread together, curved, a level and slope per season, every book at once) leave the weight at +0.33 to +0.35. Seven of eight single books give +0.41 to +0.50; ESPN BET gives +0.17, not settled.
- It is not concentrated where the books disagree (+0.54 where they agree most, +0.33 where they agree least).
- **Weak spot:** from 2020-21 to 2023-24 the close is a median of about ten books and the weight is +0.43. In the last two seasons the feed has one book and the weight is +0.17 [-0.10, +0.44].

## 4. Selection

**Luck among many looks.** With winners drawn 20,000 times from the closing price alone, the best of the 12 looks reaches this strength 0.13% of the time, and the best of 55 possible looks 0.4%. Many looks do not explain it by themselves.

**Size of the win.** The lead was picked on who won. If the price really misses something, margins must show it even among games with the same winner and a similar price. They do: z 3.6, against 3.4 expected if the lead were true. Beside the closing spread, one unit of the gap is worth +2.8 points [+1.8, +3.8] (a typical gap is 0.3 units, about 0.9 points).

**Replication, 2016-17 to 2019-20.** Never set beside a price here before. Model weights came from other seasons.

| | Winners (the filed test) | Margin beside the spread |
| --- | --- | --- |
| Lead seasons, 6,755 games | +0.33 [+0.16, +0.51] | +2.8 [+1.8, +3.8] |
| **Replication, 4,388 games** | **+0.16 [-0.10, +0.41]** | +1.9 [+0.5, +3.3] |
| of which 2016-17 | +0.60 [+0.08, +1.13] | +4.8 [+1.8, +7.9] |
| of which the other three | +0.07 [-0.23, +0.36] | +1.3 [-0.3, +2.8] |
| of which games with injury reports, the true N1 and D | +0.07 [-0.32, +0.45] | |

- The replication does not contradict the lead (the difference is 1.1 standard errors) and does not confirm it on winners.
- **Most of it is one season.** 2016-17 is also the season whose no-report shares were borrowed from 2017-18. Every book gives the same answer there, so it is not a bad price.
- The margin result is the strongest evidence for something real. It was filed as supporting, so it does not overrule the filed test.

## 5. What seems to be going on

- The signal is mostly **player level**: the long-run quality of tonight's expected line-up. It is positive beside the price by itself, on winners and margins, in both samples (z 2.0 and 4.7, then 2.0 and 3.1). Elo and the old absence value carry negative weights beside it. That fits a market leaning slightly too much on team results. It is a description, not a proven cause.
- It is strongest late in the season (+0.54 from game 62), but it stays without those games (+0.27). No single team-season makes it. Dropping the ten that help most halves it, as such a drop would for any effect.
- Capping blowouts does not remove it.

## 6. What it is worth

| Hypothetical, closing prices | Result |
| --- | --- |
| Log loss against the recalibrated close, walk-forward (minus is better) | -0.0009 [-0.0024, +0.0007], not settled |
| Shift it puts on a typical chance | 2.1 points at full size, 1.1 at half |
| Moneyline bets at the median recorded price | +1.1% [-4.3%, +6.7%]; fitted on all earlier seasons, -1.4% [-7.3%, +4.9%] |
| Right side of the spread, all games | 51.7% [50.4%, 52.9%]. Break-even at -110 is 52.4% |
| Right side, predicted miss over 1 point | 52.6% [50.4%, 54.9%], 1,916 games |

**Even if true, it is about the size of the sportsbook's margin.** Best-of-books prices look better (+3.0% [-1.4%, +7.6%]) but some of those were probably stale, so they are not offers anybody had.

## 7. What would settle it

At the replication's size, 80% power needs about 23,500 games on winners, or **4,900 on margin beside the closing spread, about four seasons**. Old seasons are now used up for this question.

**If it is ever reopened:** one test, margin beside the closing spread, player level only, its plan registered before anybody computes a forecast. Games from December 28, 2026 stay protected until the May 2027 reading, and a use of them for results would need its own approval. A pass would show information, not profit.

**Strongest objection to parking.** The margin evidence points the same way in both samples (z 5.4 and 2.7), and this is the only sign we have of anything the close lacks. True. But the return is not shown to clear the margin, a decisive test takes about four seasons, and those forecasts can be rebuilt later from public files, so waiting costs little.

## Limits

- All ten seasons are finished, and 2020-21 on had been examined many times. In the replication seasons, the player values' two settings had been chosen on margins of 2017-18 to 2019-20, though not beside a price.
- Before December 20, 2018 there are no injury reports, so 2,642 replication games use the no-report versions of both models.
- ESPN's feed does not say when its last price was recorded. 44 games of 2016-17 have none.
- One of the 12 rebuild dates was run twice: the first noise made a tied score, which the code drops as unplayed.
- N7 (8:30 AM report) comes from the filed forecasts. It was not rebuilt.
- `d2` (part) and `e`, `f` were added after seeing results: the every-earlier-season fit, blowout caps, player level alone, games needed, and the 2016-17 price check.
- Section B's all-books fit is in sample on purpose, to give the price its best case.
