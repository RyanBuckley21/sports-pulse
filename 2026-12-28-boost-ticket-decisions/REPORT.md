# Does a second book improve boosted-ticket decisions?

December 28, 2026. Research only. Rules fixed first in [PROTOCOL.md](PROTOCOL.md) (commit `83542b2`);
every number is in [evidence/results.txt](evidence/results.txt).

## Conclusion

**Leave the calculator alone. Don't build second-book entry.** A second book changes the ticket most of
the time, but nothing here shows that the changed ticket is better. If Pinnacle were exactly right, a full
lookup of about 12 games would be worth $0.75 on a $25 reference ticket and $0.43 on a typical realistic one. By
the average of eight other books it made the choice slightly worse.

This is **not proof that Pinnacle adds nothing**. It is 12 mornings, and the answer turns on how far
Pinnacle is to be trusted over the other eight books, which this data cannot settle.

## The reviewer's 14 scenarios

Reproduced exactly: **12, 3 and 1 of 14**. The list was not given; these are each morning's own games,
the five reference offers, with and without a $25 limit on what the boost adds. The counts are right.
What they show is less than it looks:

- **They are two mornings, not 14 tests.** Ten come from December 23 and four from a three-game board.
- **Every sign change came under the $25 limit.** None without it.
- **Pinnacle picked the ticket and Pinnacle graded it.** A picker always beats others by its own numbers.
- **Changing the ticket is not evidence.** Split the eight books into two random halves and the halves
  disagree on 41 of 50 offers. Pinnacle and DraftKings disagree on 38 of the same 50.

## The six questions

| | Answer |
| --- | --- |
| 1. How often does the ticket change? | 38 of 50 reference offers on the main boards, 46 of 68 on all. About 67% on realistic offers |
| 2. How often is it better? | Not shown. By eight other books, -1.1 points per $1 [-2.1, -0.3] |
| 3. Is checking the selected ticket enough? | It almost never changes anything: it stopped 4 of 372 realistic tickets and 0 of 50 reference ones |
| 4. Do realistic limits change this? | They shrink the boost's own value a lot and the second book's not at all |
| 5. Manual entry, free alternative, or nothing? | Nothing. The free alternatives tested were no better |
| 6. Does it survive an independent judge? | No |

### Estimated value

Points per $1 staked; 1 point is $0.25 on $25. A pass counts as 0. Ranges resample whole mornings.

| Pinnacle's ticket minus DraftKings' ticket | Reference offers | Realistic grid |
| --- | ---: | ---: |
| Judge: eight other books (**main**) | **-1.12 [-2.08, -0.30]** | -0.41 [-0.86, +0.07] |
| Judge: DraftKings' last price before the start | -8.35 [-17.76, -0.99] | -2.44 [-5.33, +0.17] |
| Judge: Pinnacle itself (circular, the ceiling) | +3.02 [+1.45, +4.76] | +1.72 [+1.04, +2.46] |

For scale, DraftKings' own ticket is worth +24.4 points on reference offers and +7.7 on the grid by the
eight books. **The boost is the value; which book picks the legs is a detail.**

- **Don't read -8.35 as a measured cost.** Two mornings of large NBA line moves are about -50 each. The
  median morning is -0.86. DraftKings' later price moved -0.07 of Pinnacle's gap [-0.87, +0.49], which
  says little either way.
- **Why Pinnacle can lose.** The two differ by 0.7 points a game. The eight books back about a quarter of
  that gap, and Pinnacle's search picks the legs where the gap is widest.
- **Selection bias.** Pinnacle's claim for its own ticket is 4.5 points above the eight books [+2.3, +6.5].
  DraftKings' claim is 0.4 below [-1.3, +0.4].
- **How much trust it takes.** Put the truth somewhere between the eight books and Pinnacle. Pinnacle's
  ticket breaks even about 30% of the way over and reaches my 2-point bar at about 75%.

### One ticket, a short list or the whole board

| Lookup | Games | Judge: eight books | If Pinnacle is exactly right |
| --- | ---: | ---: | ---: |
| DraftKings' ticket only | 3.1 | 0.00 | 0.00 |
| Games in DraftKings' five best tickets | 4.9 | -0.11 [-0.96, +0.59] | +2.29 |
| Whole board | 12.2 | -1.12 | +3.02 |

Checking one ticket captures **none** of the possible benefit, because the benefit would come from
choosing other legs. A short list would keep about three quarters of it, if there is one.

### Realistic limits

45 offers: 20, 30 and 50% boosts; five leg rules; the boost adding at most $25, $10 or no limit; $25 staked.

- In no group by boost, leg rule or limit was Pinnacle's ticket better on average by the eight books (-0.27 to -0.78).
- DraftKings' own prices were enough for take-or-pass: of 372 tickets they called worth more than the
  stake, the eight books disagreed on 6, four of them at a 20% boost. Pinnacle's own picks: 40 of 411.
- **Small boosts are the real risk.** After 2 points off each leg, 82 of 110 tickets at 20% are worth
  nothing or less, against 26 of 131 at 50%. The page already prints that test.
- A stake limit by itself only scales the dollars. These terms are assumptions from public descriptions, not Ryan's
  own offers.

### Calibration

161 games, same games for both. Log loss 0.6209 for each, difference +0.0001 [-0.0023, +0.0024]. Favorites won 107
for DraftKings and 104 for Pinnacle. No difference shown; far too few games to say they are equal.

### Attainable profit

**Not measured.** All prices are one 5 AM look. Nobody confirmed a ticket could be placed, and Ryan's
boosts are unknown here. The values above are arithmetic on prices.

### Hypothetical returns

63 settled reference offers: DraftKings' tickets cashed 11 (+26.9%), Pinnacle's 13 (+43.4%). Only 5 and 6
**different** tickets cashed. By morning the difference is +13.8 points [-158.8, +180.8]. This says nothing: showing
a real 2-point gain from results would take about 220,000 separate offers. It mostly repeats a December 19 replay.

### Other sources

- **FanDuel, a book Ryan could look up:** +0.96 [-0.13, +2.14] with it left out of the judge, but -5.35 [-9.18,
  -1.98] by DraftKings' later price. The judges disagree, so under the rule set beforehand it is not
  established. It also had a better log loss than DraftKings, Pinnacle and the eight-book average on 129 games. It is one of many comparisons, and small.
- **Averaging DraftKings and Pinnacle:** -0.61 [-1.66, +0.32].
- **Power no-vig on DraftKings' prices (free):** -1.56 [-3.37, +0.04].
- **Yesterday's Pinnacle gap carried to today (free, NFL):** gaps do persist (correlation 0.66), but the
  tickets were worse, -3.2 points on 10 mornings from two NFL weeks.

## Recommendation

Leave the calculator and the ticket search as they are, and close this question. Keep Pinnacle's chance
in the few minutes it is current as a second opinion on the ticket, as now. I would not remove it on this evidence either.

**Strongest counterargument.** Pinnacle is widely regarded as the sharpest book. The eight others are retail books like
DraftKings and may share its errors: they sit closer to DraftKings (0.55 points) than to Pinnacle (0.79). If
Pinnacle is right and they are wrong, I am throwing away up to 3 points per $1, more than the bar I set. A
five-game lookup would keep most of it.

**What would change my mind.**

1. Evidence that DraftKings' price moves at least half of the way to Pinnacle's by the start. Roughly half is what break-even
   needs. The range now reaches +0.49, so it is nearly excluded but not quite. About 1,000 more games would narrow
   it to around 0.25 either way, using prices already collected free. That would need its own registration, clear of the
   incremental-value plan, and I don't recommend it at these stakes.
2. Real offers with much larger stakes. At $25 the ceiling is $0.75; at $250 it would be $7.50.
3. Ryan's own offers being mostly small boosts on long parlays, where take-or-pass is closest.

## Limits

- 12 mornings with the eight books, 11 with a reference ticket; 107 of the 162 games are NBA. The 50 offers rest on 18
  different DraftKings tickets.
- These dates had been used before, so this is exploratory. Books copy one another; no judge is the truth.
- One main comparison, and about 60 other ranges with no correction for their number. Several would look real by chance.
- With 11 mornings the ranges are probably too narrow.
- Games are taken as independent, as the site does.

## Departures from the protocol

- Section 2b of the results was added after Pinnacle came out worse, to look for a fault: distances, how far the
  eight books and the later price back Pinnacle's gap, and the trust curve. It decides nothing by itself.
- The later-price judge first found no football prices, because the store has no start time on those dates. Fixed
  by using the price log's. Reference result before and after: -8.37 and -8.35.
- I expected the eight books to favor Pinnacle and said so in the protocol. They sit closer to DraftKings.
- "Keeps 70% of the gain" has no answer under the main judge, because there was no gain to keep.
