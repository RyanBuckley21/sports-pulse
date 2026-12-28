# Player props and spreads: is either worth adding?

Research only, 2026-12-28. Nothing was built, no credit was spent, and no protected NBA game was projected or graded. Every figure here is exploratory. Returns are **hypothetical**: a price on file, nobody confirmed it could be had.

## Conclusion

1. **The blocker is gone.** ESPN's free feed carries DraftKings player props. For the NBA it has the line and both prices, and it still holds most of three past seasons. The prop builder was parked for want of exactly this.
2. **Props are not shown to be easier to beat.** They cost more (about 7% margin, so 53.5% must win, against 52.4% on a spread), and the line beat my projections in most markets.
3. **There is one real lead, in NBA rebounds, assists and threes.** A simple projection adds information the last price lacks (z 4.0 to 4.7 over two seasons). At the last price that did not turn into profit. At the *opening* price, one blind test returned **+4.5% [+1.2%, +7.8%]** on 3,045 bets, but checks on it disagree (below).
4. **Spreads: do not build.** NFL shows nothing. NBA is the lead already parked, about four seasons from an answer.

**Recommendation: one registered test of the lead on old seasons nobody has graded.** It is free, touches no protected game, and decides whether props deserve any building.

## 1. Where DraftKings props can be had free

| Source | NBA | NFL | Checked how |
| --- | --- | --- | --- |
| **ESPN core feed** (`.../odds/100/propBets`) | Line, over and under price, opening and latest. About 200 main rows and 14-15 players a game. All 95 games on 12 sampled days this season | **Line only, no price, this season.** Games on 4 past Sundays all had lines | Called today, no key |
| **The Odds API**, free plan | Has the markets | Has the markets | Free endpoints and its documentation only. **DraftKings prop coverage not verified** |
| DraftKings directly | | | Blocked from our machine. Not tried another way |
| DunkAPI (NBA props since May 2023, 500 free credits a month, by its own page) | Unverified | None claimed | Site blocked from our machine |

What to know about ESPN's feed:
- **Its time stamps run three hours ahead.** They say UTC, but 62 to 300 rows a game were stamped later than ESPN's own server clock. Uncorrected, a pre-game line looks like an in-game one.
- With that removed, this season's lines stop at the tip or kickoff. NBA props for tomorrow were not up at 3 PM Eastern today.
- It is undocumented and has failed before: only 13 NBA games with props from December 2025 to the end of that season.
- **Not checked: that ESPN's price equals the one in the DraftKings app.** One Odds API credit, or Ryan's phone, would settle it.

**Odds API cost** is one credit a market a game. DraftKings alone: NBA with 3 markets is about 675 a month, NBA with 1 market about 225, NFL with 4 markets about 260. We have 500, keep 150 in reserve and use about 90, so **about 260 are free**. It cannot carry NBA props. It could just carry NFL props once a week, with nothing left over. Paid: $30 a month for 20,000. Its prop history starts May 2023 at ten times the price.

## 2. History for an honest backtest

| Season | Games with two-sided main lines | Books | Used here? |
| --- | --- | --- | --- |
| NBA 2022-23 | 1,227 | DraftKings (1,198), MGM, Caesars, SugarHouse | **No. Ungraded** |
| NBA 2023-24 | 1,209 | DraftKings (1,120), MGM, Caesars, ESPN BET, SugarHouse | Yes |
| NBA 2024-25 | 1,073 | ESPN BET only | Yes |
| NBA 2025-26 | about 310, nearly all October and November | ESPN BET; DraftKings 13 | **No. Ungraded** |
| NBA 2026-27 | Every sampled day | DraftKings | **No. Ungraded** |
| NFL 2024 / 2025 | 271 / 193 | ESPN BET | 2024 only |

Player statistics and minutes (box scores), NFL injuries (2022-2026) and the NBA's injury reports are free and already known to the project.

**Are the stored lines honest?** Mostly yes, with one gap.
- They did not see the game. Players who left early show no drop in their line (+0.04 points in 2023-24, -0.20 in 2024-25, on lines of 8 to 12). Line moves were worth about what they claimed (slope 0.9 to 1.0 for points).
- **The time of the opening price is not recorded.** It cannot be proved that anybody could have bet it when our projection would have been ready.
- Never split these rows by their stamp: a row's stamp depends on how the player did.

## 3. Can we project players credibly?

Yes, but not better than the line. Average miss, both seasons, same player-games:

| Market | Season average | Last 10 | Simple projection | Line | With minutes known afterwards |
| --- | --- | --- | --- | --- | --- |
| Points 2023-24 / 2024-25 | 5.35 / 5.24 | 5.37 / 5.26 | 5.24 / 5.12 | **5.03 / 4.87** | 4.36 |
| Rebounds | 2.12 / 2.08 | 2.12 / 2.08 | 2.07 / 2.03 | **2.04 / 1.99** | 1.80 |
| Assists | 1.90 / 1.53 | 1.90 / 1.54 | 1.85 / 1.51 | **1.83 / 1.48** | 1.54 |
| Points + rebounds + assists (2024-25) | 6.76 | 6.71 | 6.57 | **6.13** | |

The last column is hindsight, both seasons together, and slightly fewer games. Threes are left out: a mean and a half-point line are not comparable there.

The simple projection is recent minutes times a recency-weighted rate per minute, pulled toward the league. It ignores injuries, opponent and pace.

- **Minutes are the lever.** The simple rule misses them by 4.75 a game.
- **Distributions.** An average is not enough. Poisson is too narrow for points, rebounds and assists. A negative binomial, or a player's own past ratios, does better. All are overconfident when set against a line: where the negative binomial said 21%, points overs hit 48%. **Without the price, the projection was worse than a coin flip on points, rebounds and assists.** It must never be shown as a chance.
- **Best approach if this goes on:** start from the no-vig price and let the projection move it slightly. That uses prices, so it would need its own name and stay out of Signal Scores and the price-blind models.

## 4. Does a projection know something the price does not?

Weight of the projection beside the last no-vig price. The filed bar was z 2.6.

| Market | 2023-24 DraftKings | 2024-25 ESPN BET | Both |
| --- | --- | --- | --- |
| Rebounds | +0.25, z 4.4 | +0.12, z 2.1 | **z 4.7** |
| Assists | +0.21, z 3.4 | +0.10, z 1.9 | **z 4.0** |
| Threes | +0.32, z 4.1 | +0.13, z 1.7 | **z 4.2** |
| Points | +0.10, z 2.0 | +0.02, z 0.4 | z 1.8 |
| Points + rebounds + assists | | -0.06, z -1.4 | |

It held beside each other large sportsbook in 2023-24, and beside their average for rebounds (z 4.0) and threes (z 3.3), less so for assists (z 1.9). It shrank by half or more the next season, when no market passed alone. Two books and two seasons differ at once, so I cannot say which is the reason.

**At the last price there is no profit.** Fitted on 2023-24 and bet blind on 2024-25: -1.2% [-3.6%, +1.1%] on 4,983 bets.

**At the opening price** the same recipe gave +4.5% [+1.2%, +7.8%] on 3,045 bets expected to return over 2%. Reasons to doubt it:
- It was not in the filed plan. It came after I had seen the main result.
- **Where the line never moved, the last no-vig price valued those bets at -2.6%.** They returned +4.9%. Either the last price was wrong too, or this was luck.
- Fitted on MGM or ESPN BET instead, it falls to +1.7% and +2.6%, both with ranges including zero.
- It is 90% unders, uneven by month (+11% in March, -9% in April), and at a sportsbook whose feed ESPN no longer carries.
- Winnings 4% smaller cut it to +0.3%.

In its favor: when a line later moved, it moved toward the bet almost twice as often as away (22% against 12%).

**A plain finding worth keeping: NBA overs are the expensive side.** Over two seasons every over lost 7% to 11%, every under 2% to 6%. Neither is a bet. But the usual way of removing the margin **flatters an over by about 0.4 (assists) to 2.4 points (rebounds)**, which matters most for a boosted over.

**NFL 2024** (one season, lines and prices from ESPN BET): the line beat the projection in all four markets, and no added weight was shown (z -0.4 to +1.0). The over penalty did not appear in receiving yards. One season cannot settle it.

## 5. Spreads

| Test | Result |
| --- | --- |
| Six NFL signals against the spread, 2010-2025 (PR #61) | 51.0% right; 52.4% breaks even |
| **New:** the accepted NFL rating R beside the closing spread, 3,107 games | Adds nothing shown (z 0.4). 49.7% right over 2,282 games |
| NBA player model beside the spread (parked today) | 51.7% [50.4%, 52.9%]. About 4,900 games to settle |
| **New:** six-point teasers through 3 and 7 | 74.7% (+-4.1) since 2021, on 427 legs. 73.9% breaks even at -120. Not settled, and DraftKings' teaser price was not checked |

**A dedicated margin model is not a new source of information.** It would use the same facts about the same teams. Margins do help *measure* a model, because the size of a win says more than who won. Use them for that.

## 6. Cost and time to an answer

| | NBA props | NFL props | Spreads |
| --- | --- | --- | --- |
| Price data | Free (ESPN) | Free lines. Prices need nearly all spare credits, or $30 a month | Already have |
| Chances to learn | About 50 priced props a game in four markets, 1,230 games | About 2,000 a season in the largest markets | 1,230 or 272 games |
| Is there added information? | **One to two seasons, and unseen seasons are on file** | About 7 seasons a market | NBA about 4 seasons |
| Is there profit? (80% chance to detect) | 5% return: 2,900 bets. 3%: 8,100. 2%: 18,200. At about 3,000 bets a season: 1, 3 and 6 seasons | Longer | Longer still |
| Upkeep | High: late injuries, role changes, and a feed that can vanish | High | Low |

DraftKings may also limit accounts that win on props. I did not verify how often.

## 7. Ranking

| | Opportunity | Usefulness | Chance of real added value | Feasible? | Verdict |
| --- | --- | --- | --- | --- | --- |
| 1 | **NBA rebounds, assists, threes against early prices** | High if real | The best lead we have, unproven | Yes, free | **One registered test on ungraded seasons** |
| 2 | **Fair-price check for NBA prop boosts**, no projection: DraftKings' own two prices, with a charge on overs | High, works any day | None claimed. It judges a boost | Yes, free, after checking ESPN against the app | Second. Useful even if 1 fails |
| 3 | NBA points and combinations | High | Low: the price already has it | Yes | Don't model |
| 4 | NFL props | Medium | Unknown | Prices not free enough | Wait |
| 5 | NBA spreads | Medium | Small, parked | Yes | Stay parked |
| 6 | NFL spreads | Medium | None shown | Yes | Don't build |

**The parked builder** (`claude/prop-builder`) counts how often a player cleared a line the reader types. Do not merge it. A count over a few games is not a chance, typing was the reason Ryan parked it, and it has no price check. Its slip and price-entry screens could be reused for number 2.

## 8. The proposed test, and the protected games

- **Seasons:** NBA 2022-23 (DraftKings) and October-November 2025. Optionally October 27 to December 26, 2026, which has DraftKings' own lines and ends before both protected studies begin. That option needs Ryan's yes.
- **Never:** games from December 28, 2026 until the May 2027 reading is filed, or any play-in or playoff game. A prop model needs expected minutes, which the project's rules bar for those games. So **no live prop projections this season**, whatever the test says. The earliest live use is 2027-28.
- **Fixed first:** three markets, this projection, weights from 2023-24 and 2024-25, bets over 2%, opening price.
- **Pass:** the added weight clears its bar, **and** the return's range is above zero, **and** the last price agrees the bets were good. **Fail on any: props modeling closes.**
- With about 1.6 seasons at most it can show a return near 4%, not 2%. Even a pass leaves the opening price's timing open, so next would be a timestamped capture, not a bet.

**Strongest objection:** the lead shrank in its second season, and the closing price disagrees with it. It may well fail. That is the case for this test: it costs nothing and ends the question cheaply.

## Limits

- About 25 results on the added weight and 15 on returns were looked at. Filed first ([PLAN.md](PLAN.md)): the average misses, the weights in section 4's table, returns by size of disagreement, every over and every under, NFL 2024, rating R and the teasers. Everything about blind betting, the opening price, other books and distributions (steps 3 to 5) came after.
- Only players who played are graded, as the sportsbook voids the rest.
- The projection's settings came from 2022-23 box scores, so that season is unseen for prices, not for player statistics.
- NBA main lines in 2024-25 come from a ladder. I took the pair priced closest to even.
- I found no peer-reviewed study of prop pricing in a short search. That is not proof there is none.

Sources: [The Odds API documentation](https://the-odds-api.com/liveapi/guides/v4/), [its plans](https://the-odds-api.com/), [DunkAPI's sample project](https://github.com/sports-data-hq/nba-props-backtest), ESPN's core feed, sportsdataverse box scores, nflverse.
