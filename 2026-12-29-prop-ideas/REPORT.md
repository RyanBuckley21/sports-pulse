# Ranked NBA prop ideas inside the ticket builder: assessment and design

December 29, 2026, Eastern. Read against `main` at `323d944`. Design only: nothing built, no prop line or price requested, no credit used, no real player ranked. Every player, club and count below is invented.

## 1. Recommendation

**Build it, as an "Ideas" list that opens first in the builder. Do not call the order a prediction.**

- **You choose how often** a player has cleared a number: most games, over half, or under half.
- **The app picks the number**: the highest common N+ that fits that level.
- **The list is ordered by his weakest window**: the lowest of his last 10, last 20 and season shares. Hot streaks do not decide it.
- **One tap adds it.** You check the numbers on your DraftKings slip once, then type the total. The boost math does not change.

It needs no prices, credits, new data file or job. The game logs and tonight's games are already on the site.

**What it is not:** a list of likely winners or good bets. The top idea is mostly an easier number, and DraftKings normally charges for that. Without prices nobody can say which idea is worth betting.

**Before building, I would run one check on old box scores** (section 7). The order is my judgment and is untested.

![Sample screens](screens/all-screens.png)

## 2. Challenges

### To your request

| You asked | My answer |
| --- | --- |
| Ranked suggestions | **Yes to ranked history, no to ranked bets.** The page must say which it is |
| Conservative, balanced, aggressive | **Keep three levels, change the names.** Those words describe risk, and risk depends on the odds. "Most games", "Over half" and "Under half" say what was measured |
| Streaks in the ranking | **Show them, never rank by them.** See the test below |
| Avoid trivial numbers | **Agree, and a hit-rate limit alone does not do it.** My first draft filled the top with "1+ steals" and "4+ rebounds". So with all statistics together, each ladder's smallest number is left out. Its own filter still shows it |
| N+ milestones | **Yes, with a warning.** They are all overs. Over two past seasons of standard lines, blindly backing every over lost 7% to 11%, and every under 2% to 6% ([source](../2026-12-28-props-and-spreads/REPORT.md)). That was not measured on N+ lines. Unders stay on the player page |
| Skip individual odds | **Fine for building a ticket, and it costs the most here.** Odds are the one thing that would show whether an idea is overpriced |

### To one blended score

Asking for form, minutes, consistency and matchup together invites one. A 0 to 100 mix of form, minutes, matchup and consistency would look precise and mean nothing. No weight in it has been measured, and it would sit beside the site's real Signal Score. One stated rule that you can check by eye is better.

### Why not rank by last 5 or last 10

I tested the ordering on **made-up players** whose true rates are known ([code](luck.py), [output](luck.txt)). Points only, 150 players a night, top 10, "Over half" level:

| Ordered by | Share the page would show | True rate, nobody's role changed | True rate, 1 in 5 changed role |
| --- | --- | --- | --- |
| Last 5 | 93% to 95% | 60% | 65% |
| Last 10 | 83% to 84% | 62% | 67% |
| Season | 69% | 67% | 67% |
| **Lowest of the three** | **67%** | **66%** | **68%** |

- **Streak lists mostly show luck.** With 1,050 counts a night at a true 60%, about 82 would be 5 for 5.
- The lowest-of-three order shows a figure close to the truth. It does not find much better players than season share. **Its gain is honesty, not skill.**
- In all three levels, ordering by last 5 or last 10 found no better players than lowest-of-three, and overstated them by 13 to 34 points.
- Real players may behave differently.

### Strongest objection to the whole idea

DraftKings' own Stats Hub already shows hit rates, with a button to its slip. Ours adds a weakest-window order, both sides of the evidence, and a ticket that carries into your boost math. If that would not change what you do, use Stats Hub.

## 3. The rule

| Step | Rule | Basis |
| --- | --- | --- |
| **Who** | His club plays tonight. 15 or more games for this club. 20+ minutes in 7 or more of his last 10. Not ruled out | Judgment |
| **Numbers** | Points 10 to 40 by 5. Rebounds 4 to 14 by 2. Assists 2 to 12 by 2. Threes 1 to 6. PRA 15 to 50 by 5. Steals and blocks 1 to 3 | **Common milestones, not confirmed as DraftKings' ladder.** Its site is blocked here |
| **Level** | Season share: Most games 70% to 85%, Over half 50% to 70%, Under half 30% to 50% | Judgment |
| **Pick** | The highest number inside the level | Avoids the easiest one |
| **Hold** | Last 10 and last 20 must reach the level's floor too | So the label is true in all three |
| **Order** | Lowest of the three shares, highest first. Ties go to season share, then more games | Section 2 |
| **Check first** | Same rule, listed last with the reason: questionable, missed his club's last game, starting role changed, or 20+ minutes in 3 or fewer of his last 5 | Judgment |
| **Variety** | One row a player. His others are inside it | Points and PRA are largely the same evidence |

**Nothing cleared in more than 85% of games is ever listed**, and a player with no number in the level is left out. A short list or an empty one is a correct answer.

**I would start on "Over half".** If a share were his exact true chance, fair odds would run from about +100 to -233 there, and -233 to -567 in "Most games". Your own floor for singles is -150, or 60%. These conversions explain the levels and would never appear on the page.

**"Most games" is not a safe ticket.** Four unrelated picks that each truly land 75% of the time all land only 32% of the time. The page never multiplies shares.

### Example, from the rule run on invented players

56 players, 4 games, "Over half" ([code](ideas.js), [all three levels](ideas.txt)):

| | Player | Idea | Last 10 | Last 20 | Season | Lowest |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Malik Dunmore | 8+ rebounds | 7/10 | 14/20 | 17/25 | 68% |
| 2 | Malik Ibarra | 4+ assists | 8/10 | 14/20 | 20/30 | 67% |
| 3 | Emeka Moreau | 30+ PRA | 7/10 | 13/20 | 18/26 | 65% |
| 4 | Rui Dunmore | 20+ points | 7/10 | 13/20 | 20/29 | 65% |
| Check first | Kofi Falk | 10+ rebounds | 6/10 | 12/20 | 19/28 | 60%, missed 2 games |
| Check first | Caleb Falk | 2+ threes | 5/10 | 13/20 | 16/26 | 50%, questionable |

First place is one point ahead of second. **That gap means nothing**, and "How it works" should say so.

## 4. Three things to keep apart

| | What it is | Do we have it? |
| --- | --- | --- |
| **Past consistency** | How often he cleared this number | Yes. The only thing ranked |
| **Projected chance** | How likely he is to clear it tonight | **No.** Our earlier simple projection, used without the price, did worse than a coin flip on points, rebounds and assists. Projections are also barred this season |
| **Betting value** | Whether the odds pay more than the chance deserves | **No.** It needs a tested chance and a real price |

The page prints counts first, never "likely", "edge", "value", "confidence" or a star rating. Ideas and the break-even figures stay on separate screens, because "14/20" beside "needs 61%" would read as an edge.

## 5. Context

| Item | First release | Limit |
| --- | --- | --- |
| Minutes and role | "Started 10 of his last 10", "20+ minutes in 9 of 10" | Counts only. Never an estimate of tonight |
| His own injury status | Out removes him. Questionable moves him down | **The site has no NBA injury feed today.** ESPN's free list can be read by the phone. If it fails, the page says nobody is confirmed. Not re-tested today |
| Missed games, trades, unreadable box scores | Already handled in the logs | Under 15 games for a new club: left out |
| **Opponent defense** | **Second release, as a fact, never in the order** | Earlier work: the common ranking barely repeated (0.25). Guard assists were the clearest link |
| **Teammate out** | Second release, as one fact: "Starter X is out" | No "without X" counts and no claimed effect. Counts need your ruling |

## 6. Does this conflict with a registered study?

I read the registrations before designing. **I find no conflict for the rule above. Several easy "improvements" would conflict.**

| Protection | This design | What would break it |
| --- | --- | --- |
| **NBA movement study** (bars win chances, expected minutes, line-up strength) | Counts of finished games. No model | **Its starting figure for tonight's minutes is the average of a player's last 10 games** (`tools/nba_movement/model.py:342`). So Ideas must not rank by, scale by or present that as tonight's minutes, or shift minutes when a teammate is out. It uses yes/no counts instead |
| **Props Stage 1 and 2** (closed) | No DraftKings line, projection or result joined to one | Pulling rates toward an average, minutes times rate, or an opponent factor. That is the parked projection again |
| **Your rule: do not project or grade October 27 to December 26 props** | Counts include box scores from those dates, at round numbers we chose, with no DraftKings line. Player pages already do this | Saving tonight's ideas and scoring them later |
| **Play-in and playoff games** | Not in the logs | |
| **Price study, credits** | No request | |
| **Forward test, `no-allowance-2`, incremental-value plan, Signal Scores** | Not read or changed | Feeding ideas into Picks |

**Two readings I want you to confirm**, because the wider limits are yours:

1. Choosing a number automatically from past counts is a description, not a projection.
2. Scanning every player this way is the same permission as the player pages, only larger.

**Also worth knowing:** player pages already show average minutes over the last 10 games, as history. You approved that and I would leave it. Ideas should not reuse it.

**No record is kept** of what was suggested or how it did. So this season cannot tell us whether Ideas works. That is the cost of respecting the protections.

## 7. The one check I recommend first

**Question:** on old box scores, how often did the listed number actually happen next game, against the share shown, and does this order beat plain season share?

- **Data:** 2023-24 and 2024-25 regular-season box scores, already examined. No lines, no prices, nothing from this season.
- **Fixed before running:** the rule in section 3, two orders (lowest of three, season share), top 10 a night, one season checked against the other, ranges by night and by player.
- **Then:** if the share shown runs more than 3 points above what happened, the page says by how much. If the two orders cannot be told apart, keep lowest-of-three as the more honest display. If neither beats a random order within the level, **drop the rank numbers and list by game**.
- **Limits:** exploratory, free, run once. It says nothing about profit.

It needs your yes, because prop modeling is parked. This tests a list order, not a betting model, but you should decide that.

## 8. How it fits the builder

- **Ideas and Ticket become two views** of Build your own. Empty ticket opens Ideas. **+ Player** becomes **+ Ideas**. Search for any player stays there.
- Filters: game, statistic, level. Tapping a row opens nearby numbers with all four windows, then for, against and not known.
- The ticket bar stays on screen, as now.
- **One safeguard changes.** Today each number the app chose must be confirmed one by one. With four ideas that is four taps, so I would add one button: "All of these are on my slip". Figures still stay blocked until it is tapped. Changing a number yourself still counts as confirming it.
- **Unchanged:** the 15-minute total, boost limits, comparison, conflict checks, three counts and slip check.
- If the logs, games or injury list fail, the page says which. It never shows an empty list as "no ideas tonight".

New file `ideas.js`, small changes to `build.js` and `ticket.js`, and one name added to the file list in `deploy-pages.yml` so phones load the new version. That last one is a workflow file, so it needs your explicit yes.

## 9. Now, and after January 2

| | Now | If the January 2 check passes | Still missing |
| --- | --- | --- | --- |
| Ideas at common N+ numbers | Yes | Same | |
| Whether DraftKings offers that number | You look | One game's points ladder is confirmed. Others would need more checks | |
| Odds beside each idea | You type them | Possible for a game you pick: about 1 credit a statistic a game | A full 8-game night with 7 statistics is up to 56 credits. About 260 are spare a month |
| Better order | No | **No.** Odds alone do not improve it | A tested chance |
| Value | No | **No.** N+ ladders normally show one side, so the margin cannot be removed | Both sides, and a tested chance |

January 2 could make the numbers match DraftKings. It cannot make the ideas better. **Do not wait for it.**

## 10. Suggesting a complete SGPx

**Not now, and perhaps never.** It would need, in order:

1. A chance for each selection, tested on new games.
2. How selections in the same game move together, tested separately.
3. DraftKings' actual combined price. I found no documented source, so only your slip has it.
4. A registered forward test showing the tickets return money after that price.

None can start while this season's projections are barred. Searching thousands of combinations for the best history would also pick the luckiest one. **A "fill my ticket" button would look like advice we cannot support.** You choose, and the builder checks for conflicts.

## 11. Decisions

1. **Approve the one check in section 7?** I recommend yes, first. It could change the order before you get used to it.
2. **Confirm the two readings in section 6?** I recommend yes. Nothing should be built without this.
3. **Then approve building Ideas as one pull request**, with the single confirm button and the ESPN injury list? I recommend yes. Opponent facts come later.

A free help: one look at DraftKings' N+ numbers for each statistic, so the ladders in section 3 match.

## 12. What is uncertain

- How many ideas a real night gives. I did not run the rule on real players.
- Whether the minimums (15 games, 20 minutes, the level edges) are good ones. They are judgment.
- DraftKings' real ladders, and Stats Hub's current features, which I know only from search summaries.
- Whether shares this season hold up in later games. Section 7 only checks earlier seasons.
