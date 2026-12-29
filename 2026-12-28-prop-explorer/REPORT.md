# Player prop explorer and SGPx builder: should we build it, and what would it look like?

December 28, 2026, Eastern. Feasibility and design only. Nothing was built, no credit was spent, and **no player prop line was requested, opened or read for this assessment.** Facts about the prop feed come from reports already published on this branch.

## 1. Recommendation

**Build it, NBA only, but smaller than asked and in a different order.** Start with the ticket and boost check, then player pages, then live lines.

- **It is feasible and free.** Box scores, injuries, and DraftKings lines are all in ESPN's free feeds, and your phone can probably read them directly when you open the page. No new job, no credits.
- **Browsing trends is not where we would add much.** DraftKings already gives away a trends tool, [Stats Hub](https://sportsbook.draftkings.com/stats-hub), with hit rates by market, home or road, sample size, over or under, and a button to the betslip. We would be rebuilding it with a weaker price feed.
- **Two things I did not find there or in the other tools I looked up**, and they are the reason to build:
  1. **The case against each trend**, printed beside it.
  2. **Whether your boost is large enough to pay for the ticket.** This works on SGPx without knowing how the legs are linked (section 5).
- **It would be a research tool, not an edge.** It can say what happened, what the price needs, and what the boost pays for. It cannot say a prop is a good bet.

Before any code: spend ten minutes in Stats Hub on your phone. If it already does your browsing well, build only phase 1.

## 2. What the screens look like

All players, clubs, lines and prices are invented. [Source](screens/mockups.html).

| Find | All props | Player |
| --- | --- | --- |
| ![Find](screens/1-find.png) | ![All](screens/2-all.png) | ![Player](screens/3-player.png) |

| Matchup | Ticket | Boost |
| --- | --- | --- |
| ![Matchup](screens/4-matchup.png) | ![Ticket](screens/5-ticket.png) | ![Boost](screens/6-boost.png) |

- **Find** surfaces props by a plain reason: in a row, more minutes, matchup, unders, fits a boost. Every card has the count, one reason for, one against, and the win rate its price needs. There is no score.
- **All** is the full list with search and filters. It sorts by the low end of each count's range, so 5 of 5 does not outrank 22 of 28.
- **Player** has the chart, the counts, splits, minutes and per-36 rates.
- **Ticket** needs one typed number: DraftKings' combined odds. Everything else is tapped.
- **Navigation goes from five tabs to four**: Picks, Props, Games, Teams. Who's Hot and Players show largely the same leaders today, and both move inside Props.

## 3. What we can reuse

| Have | Use |
| --- | --- |
| NBA box-score reader (`fetchers/nba.py`): every player, minutes, all seven markets, players who sat out handled | As is. It reads 16 days now and would need the season |
| Minutes, per-36 and next game (Who's Hot) | Moves to the player page |
| Boost and payout arithmetic (`offer-math.js`), which already checks a payout against the slip | As is. It refuses same-game tickets today, so that needs a new path |
| Private journal (`offer-journal.js`) | Its leg format needs a player, statistic and line. It never leaves the phone |
| `claude/prop-builder` | **Do not merge.** The tray it edits has been rewritten since. Copy over its range formula, push handling, slip and tests |

The branch covers the NFL only, has no lines, and requires typing. That is why you parked it, and the reason has now largely gone.

## 4. Data: what is confirmed and what is not

| Need | Source | Status |
| --- | --- | --- |
| Game logs, minutes, home and away | ESPN box scores | **Confirmed**, live on the site |
| Season of logs on a phone | Same | **Estimated.** 117 games came to 21 KB compressed, so about 225 KB for a season. Reading 117 games took 8 seconds, so finished games should be kept, not re-read |
| Main line and both prices, latest | ESPN's DraftKings feed | **Confirmed present** on all 12 sampled days this season. Undocumented, and it failed for months in 2025-26 |
| **Which price is the over** | Same | **Not labeled this season.** In 11 games of 2025-26 the first row was the over in all 196 pairs that could be checked, but only 60% could. Not checked on 2026-27 |
| Overs that name themselves ("6+ assists") | Same | **Labeled.** Same bet as over 5.5. Under side never shown |
| **Alternate lines** | Same | **Mostly not available.** Usually one "N+" bet a player and market, not a ladder |
| Points, rebounds, assists, threes | Same | Present |
| PRA, steals and blocks lines | Same | **Not established** for DraftKings' current feed by our reports. PRA was there from another book in 2024-25 |
| Does ESPN's price match your app? How late is it? | | **Unknown.** The largest open question |
| Injuries | ESPN's list | **Confirmed today**: 111 players, as "Out" or "Day-To-Day" only. The NBA's own report is finer (questionable, doubtful) but is a PDF |
| Can a phone read ESPN directly? | | **Header confirmed** on the scoreboard, injury list and the root of the feed that carries props: all allow any website. The prop page itself was not requested |
| DraftKings' combined SGPx price | None | **Not available.** You copy it from the slip |
| The Odds API | | Cannot carry NBA props: about 675 credits a month for three markets, about 260 spare |

**If lines fail,** the player page still works. You tap the line up or down instead of typing, and only the price is typed.

**Reading lines from the phone when the page opens is the main design idea.** Prices are as fresh as ESPN has them, nothing is stored, and no reserved line ends up in the repository. I did not review ESPN's terms for this use, and the site is public.

## 5. What the numbers may and may not say

**Trends.** On a 7-game night there are about 686 player lines. **If every one were a coin flip, about 43 would still show five or more in a row**, and 11 would show seven ([output](evidence/streaks.txt)). Five of five fits a true rate anywhere from 57% to 100%. So the page says how many streaks luck alone would give.

**Matchups.** I measured this on two finished seasons ([method, written first](METHOD.md); [output](evidence/matchup.txt)). Ranks used each defense's first 30 games and were checked on the rest.

| | Common ranking (allowed a game) | Adjusted for who they faced, and pace |
| --- | ---: | ---: |
| Agreement between early and later games, average of 18 position and market pairs | 0.25 | **0.46** |
| "Five most generous" still in the five later (luck: 17%) | 29% | **41%** |
| The same, points to guards | 1 of 10 | 5 of 10 |
| The same, **assists to guards** (your example) | 5 of 10 | 6 of 10 |

- **Your example is one of the few that holds.** Points and rebounds by position mostly do not, in the common version.
- **The effect is real but small.** Against the five most generous, a guard playing 20 or more minutes had 0.35 more assists than his own rate (range 0.15 to 0.52), about 9%. DraftKings can see this too. Whether its line already includes it was not measured.
- **Design rule:** the adjusted version only, after 25 games, cut by about half toward average, in words with its range. Never a bare rank. ESPN's positions are guard, forward and center, so "comparable guards" cannot be finer.
- **Opponent history** is one to four games a season. Show the games, never a rate.

**Boosts: the most useful number here.** A boost pays for DraftKings' built-in charge up to a fixed size, set only by the odds and the boost ([output](evidence/boost.txt)):

| Total odds before the boost | 20% | 30% | 50% | 100% |
| --- | ---: | ---: | ---: | ---: |
| +300 | 13.0% | 18.4% | 27.3% | 42.9% |
| +600 | 14.6% | 20.5% | 30.0% | 46.2% |

| Charge that builds up across different games | 2 legs | 3 legs | 4 legs |
| --- | ---: | ---: | ---: |
| Player props (7.0% margin each) | 12.7% | 18.4% | 23.7% |
| Game winners (4.1% margin each) | 7.7% | 11.4% | 14.8% |

- A 30% boost on three props at +300 is about break-even before any skill. **At 20% it loses on average.**
- **The same boost goes further on game winners**, if the offer allows them.
- Same-game parlays cost more, but nobody outside can see how much. Trade estimates range from about 15% to 40%. I read those as search summaries, not audited figures ([one](https://www.covers.com/industry/sportsbooks-increased-figures-same-game-parlays-october-26-2022), [another](https://track360.io/blog/same-game-parlay-sgp-operator-economics-affiliate-attribution-2026)).
- So an SGPx answer is "the boost pays for up to 20%, and we cannot see the charge". It is never a win chance, and legs are never multiplied into one.

**Three things kept apart on every screen**

| | Shown as | Today |
| --- | --- | --- |
| What happened | "15 of 30", never as a chance | Available |
| A probability | DraftKings' two prices with its margin removed, named as DraftKings' | Main lines, once sides are proven. It flatters overs by 0.4 to 2.4 points |
| A demonstrated edge | Nothing | **None exists.** No BET label and no green |

**Unders need equal billing.** In 2023-24 and 2024-25, backing every over lost 7% to 11% and every under 2% to 6%. Trend tools lean toward overs, the expensive side.

## 6. Where this meets protected work

| Feature | Conflict | My reading |
| --- | --- | --- |
| Showing tonight's DraftKings lines | 2026-27 lines are to stay ungraded, and access needs your approval | **Stopped here.** Exact request in section 10 |
| "5 of his last 5 over tonight's line" | Sets a 2026-27 line beside this season's earlier results | Not grading, since the line's own game is unplayed. Still needs your yes |
| A record of how surfaced props did | That is grading 2026-27 lines | **Not this season.** So nobody will know whether Find is any good |
| Projected probabilities, expected minutes | Barred for this season's games until the May 2027 reading and your later approval | **Left out** |
| Recent and earlier minutes | The site shows them already | Fine as past averages. Never one figure for tonight |
| "With Reyes out, he averaged 35" beside tonight's injury list | Comes close to an expected-minutes forecast | Show the past games only. I want your ruling |

`picks-and-web.md` also says the builder is parked and hit rates are not printed as probabilities. The first line would change. The second stays true.

## 7. The first version

**In:** NBA; points, rebounds, assists and threes, plus PRA if phase 0 finds its lines; main lines and the "N+" bets the feed has; player page; Find with four reasons; ticket with conflict checks; boost check; save to the journal.

**Out:** projections, any score, a record of picks, alternate ladders, steals and blocks until their lines are confirmed, automatic SGPx pricing, NFL.

**Find's rule, fixed in advance:** a card needs a count *and* one supporting fact, and always carries the strongest fact against. If nothing qualifies, it says so.

## 8. Roadmap

| Phase | What | Size | Waits for |
| --- | --- | --- | --- |
| 0 | You try Stats Hub. You and I compare 20 lines on one evening, ESPN against your app | None | Your yes |
| **1** | **Ticket and boost check**: add legs by tapping or typing, copy DraftKings' total, see what the boost pays for | Small, one PR | Nothing. Uses no prop feed |
| 2 | Season game logs, player page, chart, counts against a line you tap | Medium, one PR | Nothing protected |
| 3 | Live lines, All, Find | Medium to large, one or two PRs | Phase 0 passing |
| 4 | Adjusted matchups and injuries | Medium, one PR | Phase 3, and your ruling on teammates |
| 5 | NFL | Medium | Next season. ESPN has NFL lines but **no prices** this year |

**Phase 0 passes if** all 20 sides are right and at least 18 prices match or are explained by a move you can see in the app. If it fails, phases 1 and 2 still stand and 3 is dropped.

**Stop rule:** if you have not used phase 1 on at least five real offers in a month, stop there.

## 9. Cost and the case against

**Running cost: $0.** No credits, no new schedule, no subscription. The real cost is upkeep: an undocumented feed that changed its format last season and has vanished before.

**Strongest arguments against building**

1. **DraftKings already offers the browsing part, free.** [Linemate](https://www.betsmart.co/tool-reviews/linemate) is reported to have a free tier, and [Outlier and Props.Cash](https://www.betsmart.co/comparison-tool/outlier-vs-props-cash) to cost about $20 a month. They have maintained data.
2. **It could make betting feel better informed without making it better.** Trends are visible to DraftKings before you open the page. A page that always finds something interesting invites more tickets, and most tickets lose money.
3. **It cannot be judged this season**, because grading is off limits.
4. **It takes effort from forecasting**, where something can be shown to work.
5. SGPx is among DraftKings' most profitable products by trade estimates. A builder makes it easier to buy.

I still recommend phase 1 because it answers 2 and 5 directly: it is as likely to talk you out of a ticket as into one.

## 10. Decisions for you

1. **Order and scope:** approve phase 1 alone, as described?
2. **Exact data request for phase 0:** the latest DraftKings prop lines of **one regular-season game on one evening**, before it starts, from ESPN's feed. 20 lines compared with your app. Nothing saved, nothing published but the count that matched, no result or projection ever joined.
3. **For phase 3, later:** may the site show 2026-27 lines for games not yet started, beside earlier results, with nothing stored or graded?
4. **Teammate splits:** past games only, as I read it, or leave them out until May?
5. **Tabs:** fold Who's Hot and Players into Props?

## Limits

- The stats files hold 1,231 games a season, so each includes the NBA Cup final, which does not count toward the 82. One game cannot move these figures.
- Matchup sizes use minutes actually played and whole-season rates, which nobody has beforehand. They measure size, not a forecast. All 18 pairs are shown.
- The current rules of your offers were not found in public. Past NBA offers asked for three legs, with minimum odds that varied. Enter what your offer says. How a boost is treated when an SGPx leg is voided was not found either.
- Stats Hub and the other tools were read through search results, not opened. Your ten minutes will tell you more.
- Not tested on an iPhone. The screens are pictures, not a working page.
