# Ideas replay: findings and the revised design

December 29, 2026, Eastern. One run, on rules frozen first at [`28146d6`](https://github.com/RyanBuckley21/sports-pulse/tree/28146d6f9cf5d0bb264fa66f8fa1ad46dc9c69c9/2026-12-29-prop-ideas-replay) ([protocol](PROTOCOL.md), [every figure](RESULTS.txt)). This replaces the ordering rule in the [first design](../2026-12-29-prop-ideas/REPORT.md). Nothing was built.

## 1. Conclusion

**Build Ideas with the simpler order: season share. Drop the weakest window.** My idea did not earn its complexity by the test we fixed beforehand.

| Fixed decision | Result | Outcome |
| --- | --- | --- |
| **1. Weakest window** over season share | +1.0 points [-0.8, +2.8]. +1.9 in 2023-24, **-0.1 in 2024-25** | **Drop.** Needed a range above zero and both seasons |
| **2. Rank numbers** | Season order beat random order by +3.9 [+2.1, +5.7], in both seasons | **Keep** |
| **3. Overstatement** | Shown 68.3%, happened 65.8%: 2.4 too high [+0.5, +4.3] | Under the 3.0 limit, no figure required. Real all the same |
| **4. Level names** | Most games 80.1%, Over half 65.8%, Under half 48.7% cleared | **All hold**, in both seasons |

The weakest window is **not settled, not shown useless**. A real gain of a point or two would often be missed. It may not be tried again on these two seasons.

**This shows the list is honest history that carries over to the next game. It does not show value.** Players with a higher past share clear more often, and DraftKings prices that.

## 2. What the replay found

Over half, all seven statistics, top 10, one card a player. 262 nights, 131 in each season, about 2,410 appearances an arm. Cleared next game, among players who appeared:

| Card shown / player order | 2023-24 | 2024-25 | Both | 95% range |
| --- | --- | --- | --- | --- |
| Weakest / weakest (my proposal) | 67.6% | 66.0% | 66.8% | 64.7 to 68.8 |
| Weakest / season | 66.4% | 66.2% | 66.3% | 64.3 to 68.2 |
| Season / weakest | 68.1% | 65.7% | 66.9% | 65.0 to 68.9 |
| **Season / season (chosen)** | **65.6%** | **66.1%** | **65.8%** | 63.9 to 67.8 |
| Season / random | 62.0% | 61.8% | 61.9% | 60.8 to 63.0 |
| Random / random | 60.7% | 59.1% | 59.9% | 59.0 to 60.8 |

**Where the 5.9 points over random come from (season rule):**

- **Ordering the players: +3.9** [+2.1, +5.7]
- **Choosing which statistic a player shows: +2.0** [+1.5, +2.5]

**Weakest window against season share, taken apart:** the order alone gives +0.5 to +1.1 points and the card alone -0.1 to +0.4. Every pooled range includes zero.

**The two lists look different and do about equally well.** On 83% of nights, 3 or more of the 10 rows differed. The first row matched on 56%. So **the gap between third and eighth place should not be taken seriously**, and the page should not highlight its first row.

| Also reported | |
| --- | --- |
| Did not appear | 8.1% of season-order rows: 2.3% listed and did not play, 5.7% not in the box score. Weakest order 7.7% |
| Nights without enough players | 54 of 323 had none, mostly each season's first weeks. 7 had 1 to 10. Both are outside the comparison |
| Clean players on a usual night | 54 at "Over half" |
| **Check first** | **Only 38% appeared.** Those who did cleared 57%, against 60% shown. Keep this group last |
| Other views | In 10 further comparisons the weakest window was never clearly better or worse |
| Threes in the top 10 | 64% against 68% shown. Steals and blocks were rare there (5 and 58 rows). Described only: changing the rule now would be tuning |

## 3. How it was run

- **Your corrections are in.** Players are ESPN ids, and names never reach the rule. Counts come from the live player pages' own code, so missing statistics, incomplete PRA, unreadable games, trades and nights off work as they do there.
- **Nothing from the night itself reaches a pick**, except which clubs meet. Emptying, scrambling or removing every later box score left the picks identical.
- **Data:** both seasons whole, 1,230 games each. No missing number, unreadable game or unnamed line occurred, so those paths were exercised only in tests.
- **Checks:** 26 on made-up games before the freeze. All 207,156 real cards recounted by a second program, no disagreement. After the run, a third program worked out the two whole rules again with no shared code and landed on the same totals: 1,615 of 2,418 and 1,586 of 2,409.
- No line, price, credit, 2025-26 or 2026-27 data, play-in or playoff row was used.

**How live will differ**

- **Old injury lists are not available.** Live, players ruled out disappear, so fewer than 8% should fail to appear. How much fewer is unknown.
- The replay used corrected box scores and games actually played, and only the default screen.
- It cannot say whether DraftKings offered these numbers.
- **Not tested:** whether requiring last 10 and last 20 to reach the level's floor helps. Both arms had it. I keep it because the results rest on it, and because the level's name is then true in all three.
- Both seasons had been examined before. This is exploratory.

## 4. The revised design

![Revised screens](design/screens/all-screens.png)

All players are invented. [Screen source](design/mock.js).

**Levels now say what they measure.** The heading is "How often he cleared it this season". Most games 70% to 85%, Over half 50% to 70%, Under half 30% to 50%. They describe the season, not risk and not tonight.

**The row shows season first**, then last 20 and last 10. The list opens with "Most often cleared this season first. Past games, not tonight's chance."

**"How it works" says**, in short: the order is season share; places close together mean nothing; in two past seasons, top-10 ideas at "Over half" cleared about 66% of the time against 68% shown; that is not a chance for tonight or a reason to bet.

**Your own number**

- Open any idea, or find any player with a game tonight, and type or step to any number. **N+, Over and Under** all work.
- Last 5, 10, 20 and season change as you type. They come from the same code as the player page, so the two always agree.
- **The button names exactly what it adds**: "Add 22+ points". Over 21.5 and 22+ stay separate selections, as now.
- A number you chose needs no second check. One of ours does. One button confirms all of ours together, and figures stay blocked until then.
- If that player and statistic are already on the ticket, the button says "Change 20+ to 22+", so you never hold two by accident.
- Your own number has no place in the ranking. An invalid number adds nothing and keeps the last good one.
- Changing the ticket still clears the typed total, and a started game still cannot be added.

**Unchanged from the first design:** who is listed, the number ladders, Check first, one row a player, game and statistic filters, separate Ideas and Ticket views, all boost math and safeguards. No blended score, projection, value claim or automatic SGPx. Suggested ideas are not saved or graded.

## 5. Recommendation

**Approve one pull request to build it.** It adds `ideas.js` and changes `build.js`, `ticket.js`, their tests and the page rules. $0, no credits, no new data file. It includes three things that need your explicit yes:

1. **One file name added to `deploy-pages.yml`**, so phones load the new version. It is a workflow file.
2. **ESPN's free injury list, read by your phone.** Status words only. If it fails, the page says nobody is confirmed as playing.
3. **One confirm button** for all of our numbers, in place of one each.

You would review it before any merge. January 2 stays separate and is not needed.

**Strongest objection:** 66% against 60% for random picks is modest, and it is mostly an easier number, not a better bet. If you want help finding value, this is not it. If you want to fill a ticket quickly with honest history beside each pick, it is.
