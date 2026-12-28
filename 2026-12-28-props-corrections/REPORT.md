# Props analysis: corrections after review

2026-12-28. Research only. Nothing is registered, built or running. Uses NBA 2023-24 and 2024-25 only, plus 2022-23 box scores as player history. No ungraded line was set beside a result, and no 2026-27 game was projected. All returns are **hypothetical** and exploratory.

## Conclusion

**Both faults were real. Fixing them moves the main number from +4.5% to +4.3%.** Opening-price bets above 2%, three markets, fitted on 2023-24 and bet on 2024-25: **+4.3% [+0.8%, +7.9%], 2,806 bets**. 2,802 of them are the published bets.

The lead survives, but it is not more certain than before. The last price still does not clearly back it, and nobody can show when the opening price was offered. **It deserves the registered test proposed in [PROPOSED-REGISTRATION.md](PROPOSED-REGISTRATION.md), and nothing more.**

## The faults

| | What was wrong | Now | Effect on real data |
| --- | --- | --- | --- |
| 1 | `lines.py` chose the pair, and `step2.py` the eligible rows, using latest prices | Opening fields only. A player-market with two different openings is dropped, never chosen | **None on lines or prices.** Every examined player-market had one distinct opening. 8 rows were added |
| 2 | `proj.py` used a whole season's league average, including later games | The league average of the 365 days before each date | Projections move by 0.002 on average, 0.04 at most |
| 3 | `step4.py` divided by the evaluation season's typical miss | Training season only | Small: the wrong scale gives +4.2% on 3,009 bets, the right one +4.3% on 2,806 ([scaling.txt](evidence/scaling.txt)) |
| 4 | **Found here.** On some 2023-24 nights the feed's opening "rebounds" or "assists" are plainly another market's lines (rebounds 16.5 for a man who averages 4) | A book's market is dropped for a night when over 10% of its lines are far from the projections. It reads only the opening line and the projection | None on the main result, because the worst nights are October 24-25, 2023, and a player's first game of a season was already left out |

**Fault 4 matters for the registration.** Let first games in and keep the broken nights, and the answer falls to +2.6% [-0.4%, +5.6%]. A bad line in the *training* season is enough to do it. I saw this after looking at results, so the rule is a choice made with hindsight.

Made-up-data checks: 17 of 17 pass, including both of your cases on the old code (opening line 5.5 became 6.5 when only latest prices changed). Changing, removing or shuffling later prices leaves every opening selection, projection, chance and side identical.

## Opening against latest, like for like

Three markets, one eligibility rule (2-12% margin, no-vig chance 35-65%), fitted on 2023-24 DraftKings, bet on 2024-25 ESPN BET. Ranges allow for the same night and the same player.

| Bets expected to return over | Opening price | Latest price |
| --- | --- | --- |
| 0% | +1.2% [-1.5, +3.9], 4,919 | -1.3% [-3.8, +1.2], 4,843 |
| **2%** | **+4.3% [+0.8, +7.9], 2,806** | -1.1% [-4.8, +2.6], 2,307 |
| 4% | +4.6% [-0.2, +9.5], 1,628 | +0.7% [-4.7, +6.1], 1,112 |

On player-markets eligible at both moments the 2% row is +4.7% [+1.1, +8.2] against -2.3% [-6.7, +2.2].

Weight of the projection beside the no-vig price, both seasons: opening +0.36 (z 11.5), latest +0.21 (z 7.4). These use both seasons, so they are descriptions, not tests.

## What speaks for it

- **Fitting on other books:** +2.5% [-0.9, +5.8] on MGM, +3.9% [+0.5, +7.2] on ESPN BET.
- **The other direction**, fitted on 2024-25 and bet on 2023-24 DraftKings: +7.1% [+3.9, +10.3] on 4,080 bets. New here, on seasons already examined.
- **It is not just "bet unders".** Every under lost 4.7%. The same number of unders picked by price alone lost 5.7%; the chosen unders made 4.1%.
- **Repeated players and nights barely widen the range.** The standard error is 1.80 points either way. The ten most-bet players are 9% of bets.

## What speaks against it

- **The last price does not settle it.**

| Value of the chosen bets at the last price | 2024-25 | 2023-24, other direction |
| --- | --- | --- |
| Margin removed the usual way | -1.9% [-2.5, -1.3] | -3.9% [-4.2, -3.5] |
| Corrected for its lean toward overs, measured on the other season | +1.5% [+0.9, +2.2] | **-1.6% [-2.0, -1.3]** |
| Line moved toward / away from the bet | 21% / 10% | 9% / 8% |

  So part of last time's disagreement came from how the margin was removed. In the other season it remains, and the line did not move our way. Either the last price is wrong too, or we were lucky twice.
- **The price must be the exact one.** Half a point worse turns +4.3% into -12.2%. Winnings 4% smaller leave +2.4%, 8% smaller +0.4%.
- **Timing is unknown.** Leaving out players who also played the night before, whose opening may have come before that game ended, gives +3.2% [-0.8, +7.1].
- **89% unders**, and uneven by month: +8% in November, +9% in March, -7% in April.

**One more check, on missing lines.** If the feed lost a line because of how a player did, one side would look better. Rebounds and threes show no sign of it. For DraftKings assists in 2023-24, 42% of player-markets are missing, mostly low-assist players, and other books' overs did 1.7 points better on the missing ones. That could flatter assists unders a little.

## 2022-23 is partially exposed

Agreed. Its box scores were used to pick the projection's settings and spread. No line from it was set beside a result. The exposure looks harmless: picking the settings on 2023-24 alone gives the same ones (4, 25, 50). The proposal still treats 2022-23 as a screen and never as the final confirmation.

## Reproduce

Inputs as in [the first folder](../2026-12-28-props-and-spreads/REPRODUCE.md). `run.py` section 7 also needs that folder's `step2.py` output. In `scripts/`: `leak_test.py`, `run.py`, `planning.py`, `scaling.py`, `missing.py`. Each takes a minute or less. `core.raw` refuses every season but the two examined. The first folder is left as published; this one replaces its opening-price results.
