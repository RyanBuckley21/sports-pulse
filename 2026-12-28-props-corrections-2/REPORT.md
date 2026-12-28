# Props analysis: second correction

2026-12-28. Research only. Nothing is registered, built or running. Results come from NBA 2023-24 and 2024-25 only, with 2022-23 box scores as player history. No ungraded line was set beside a result. All returns are **hypothetical** and exploratory.

## Conclusion

**All three faults were real. Together they move the main number from +4.3% to +4.5% [+0.8%, +8.2%], on 2,727 bets.** 2,678 of the bets are the same, all on the same side. The conclusion is unchanged: a lead worth one registered test, not an edge.

**The last price still disagrees in one of the two seasons**, and that must stay in the headline. The revised proposal is in [PROPOSED-REGISTRATION.md](PROPOSED-REGISTRATION.md).

## The faults

| | Was | Now | Effect on the examined seasons |
| --- | --- | --- | --- |
| 1 | Players who sat out were removed before the broken-night rule | Openings, projections, broken nights and bets are fixed first. Who played is joined last | No market-night is dropped in either season, with or without the fix. Adds 17 voided bets in 2024-25 and 126 in 2023-24 |
| 2 | A missing statistic graded as a losing over and a winning under | Played, void or unresolved. Grading and fitting **stop** on a missing result | None: no player who took part lacked a statistic |
| 3 | A second row on the same date fed the later one | Only strictly earlier dates | Only All-Star weekend 2025 had such rows (14 players). **The feed files All-Star games as regular season; they are now out** |

Your 30-player example on the old code: 30 eligible, then 0 when one unrelated player sits out. Now 30 both times. Letting 5%, 30%, 70% or all of a night's players sit out changes nobody's selection that night.

Step by step, bets above 2% on 2024-25: +4.3% (2,806) as published, +4.3% (2,728) with earlier dates and real clubs only, +4.5% (2,727) with selection first. A player who took the floor for under a minute now counts as playing.

**21 of 21 made-up-data checks pass**, with each fault reproduced on the old code first.

## Results

Ranges are the widest of three methods, so slightly wider than before.

| Bets expected to return over | Opening | Latest |
| --- | --- | --- |
| **Fitted on 2023-24 DraftKings, bet on 2024-25 ESPN BET** | | |
| 0% | +1.4% [-1.4, +4.1], 4,817 | -1.3% [-4.0, +1.3], 4,720 |
| **2%** | **+4.5% [+0.8, +8.2], 2,727** | -0.5% [-4.3, +3.4], 2,261 |
| 4% | +6.0% [+1.1, +11.1], 1,591 | +1.4% [-4.2, +7.2], 1,080 |
| **Reverse: fitted on 2024-25, bet on 2023-24 DraftKings** | | |
| 0% | +5.4% [+3.0, +7.7], 7,625 | +4.8% [+1.7, +8.0], 3,063 |
| **2%** | **+6.0% [+2.8, +9.3], 4,440** | +5.8% [-0.8, +12.5], 817 |
| 4% | +6.6% [+2.7, +10.6], 2,634 | +7.2% [-5.3, +19.5], 275 |

**New, and against my earlier wording:** in the reverse direction the latest price also returned a profit at 0%. 2023-24 looks soft at both moments, which may be the season or the feed.

## The last price, stated plainly

| Value of the chosen bets at the last no-vig price | 2024-25 | 2023-24 (reverse) |
| --- | --- | --- |
| As listed | -1.9% [-2.5, -1.2] **disagrees** | -3.9% [-4.3, -3.6] **disagrees** |
| Corrected for its lean toward overs | +1.6% [+0.9, +2.3] agrees | -1.7% [-2.0, -1.3] **disagrees** |
| Actual return minus the corrected value | +3.0% [-0.6, +6.6] | +7.6% [+4.5, +10.8] |

In 2023-24 the bets returned far more than the last price said they were worth. Either that price was wrong, or something flatters the bets. This analysis cannot tell which.

## Test B and its baseline

Test B compares the chosen bets with every eligible bet on the same side of the same market. The first version treated that average as exact. It is now estimated with the bets: +8.5% [+5.0, +12.0] and +8.7% [+5.8, +11.5]. The standard error **falls** (1.61 against 1.78 points), because the chosen bets are part of the average and move with it. On made-up data with no true difference, the range held zero 92% of the time instead of 95%, so it is slightly narrow with only 60 nights.

## Power of the whole rule

The table published before covered the return test only. Simulated here for all tests together, on 2023-24 prices, players and nights ([power.txt](evidence/power.txt)):

| True return | Stage 1 goes on | **Whole rule passes** | Return test alone |
| --- | --- | --- | --- |
| -0.3% | 5% | **0.4%** | 0.5% |
| +1.8% | 45% | **18%** | 26% |
| +4.0% | 92% | **71%** | 88% |
| +6.2% | 99.9% | **96%** | 99.9% |

The stricter stage 2 requirement costs up to about 15 points of power. Stage 2 alone has a range of about **4.6 points either way**, so at a true 4% it would be clear of zero by itself only 32% of the time.

## Limits

- Opening prices still carry no time. Half a point worse gives -12.0% and -8.2%.
- The broken-night rule was chosen after seeing results. It drops nothing in these two seasons as used.
- The simulation assumes results are independent once the true chances are known, and it uses 5,016 stage 1 bets. Fewer bets would mean less power.

Reproduce: inputs as in [the first folder](../2026-12-28-props-and-spreads/REPRODUCE.md), then `leak_test.py`, `run.py`, `power.py` in `scripts/`, each about a minute or less. The faults are reproduced on `../2026-12-28-props-corrections`, which is left as published.
