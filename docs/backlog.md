# Decision tracking: what exists, and the backlog

Set 2026-12-22. Retrospective research is closed: nothing here is a reason for a
new historical search, a new model or a changed weight. Fix defects as they
appear. Everything else waits here.

## Gap assessment

**Already there before 2026-12-22**

| Need | Where |
| --- | --- |
| Signal Score picks, graded at their price, append-only | `signal_report.py`, `data/signal_report_history.jsonl` |
| Closing-line movement from the first sighting | `odds_first_seen`, `clv_first` |
| Reference boost tickets and their legs | `boost_log.py` |
| Price edges, and what eight other books would have offered | `line_shop.py` |
| Shadow models and paper decisions, passes included | `roi_lab.py`, `tools/paper_tracking.py` |
| Real wagers, offers and passes, private and off this repository | `tools/wager_log.py`, `docs/wagers.md` |
| Frozen challengers and the reviewer (code) | `experiment/`, `collect/`, at the commit `forward-test.yml` pins (found on `claude/forward-test-seasons`; not on `main`) |
| Their predictions, objections and collected facts (records) | `live/`, on `claude/forward-test-data`, which holds no code |

**Connected or built with the Picks tab**

| Need | Where |
| --- | --- |
| What every card said, before the game, with versions, reasons and expiry | `decision_log.py`, `data/decisions/` |
| One primary decision a game, so repeated looks cannot inflate a record | the first page built from 5 AM Eastern on game day |
| Wins, losses, ties, games called off or moved, corrected scores | `decision_log.settle`, `profit` |
| Passes graded apart, by the rule that passed, and judged by the closing price too | `decision_log.games`, `learning_report.passes` |
| A bet only with proof a reader could take it, and for how long | `decision_log.offered`, `minutes` |
| Good decisions told apart from good results | `learning_report.quality`, `comparable` |
| Another rule beside the one in use, same games and prices, over its own days, read once | `learning/register.json`, `learning_report.trial`, `verdicts.jsonl` |
| Missing, duplicate, contradictory and late records listed | `decision_log.audit` |
| Weekly and monthly reports, written once and made up when missed | `learning_report.due`, `learning/` |
| A betting rule cannot change without a new date | `test_learning_report` |

**Still missing**

| Gap | Why, and what it would take |
| --- | --- |
| Sportsbook terms for postponed games | Not verified, so such a bet is void and counted apart. Needs DraftKings' written rules for each league |
| The reader's own boost on the record | The terms live in the browser, and this site has nowhere private to send them. Reference promos stand in |
| Payout of a ticket with a leg given back | The book re-prices it. Counted as "reduced" |
| The reviewer's objections on each decision row | Kept apart on purpose while it is on trial. The report reads both by game |
| Fitted answers to "which filter is too tight" | Needs 100 settled passes for a reason, over 20 days |

## Backlog

Limits that are known and small. In rough order of use to a reader.

1. **A BET can be seen for a few minutes, just after 5 AM Eastern.** One paid
   capture a day, good for at most 15 minutes from the oldest price in it. When this
   was written 6 of them went on publishing and 5 to 9 were left; on December 24 to 26,
   12.5 to 14.2 were left when the page went up. No later page
   can say BET. Needs a second capture (about 3 credits a day) or a free second
   book. On 13 game days no price would have qualified at any hour measured.
2. **Prices go stale by the afternoon.** The page is built four times on schedule, the
   last about 10:45 AM Eastern, and again on GitHub's late copies of the same runs (the
   last began between 2:39 and 3:52 PM on December 23 to 26). Other books' prices are
   bought once a day, at about 5 AM. A morning DraftKings NBA price still stood two hours
   later in 54% of games, four hours later in 39% and at tip in 8% (98 games,
   2026-12-07 to 12-21). ESPN lets a browser read its scoreboard directly, so the
   page could check DraftKings' price when it is opened, at no cost. It would
   rarely turn an answer into BET: 0 of 78 sides qualified on the day replayed.
   An afternoon price capture costs about 3 credits a day.
3. **No alarm if the recorder stops.** The report lists games with no decision,
   which shows it within a week.
4. **NBA playoffs and play-in are not handled.** Due before mid-April 2027.
5. **NBA and college have no win chance of their own.** The forward test may give one.
6. **No college injury or opt-out source is free.**
7. **The 0.30 quarterback cut was never fitted** (`learning/register.json`).
8. **37 of 5,862 past schedule rows name the wrong starter with nothing on record
   to show it.** They matter only when a game's player statistics are missing.
9. **`MARKET_HISTORY` and `MODEL_HISTORY` are frozen counts.** Re-run
   `experiment/research/card_history.py` after a season.
10. **Say more clearly when suggested tickets lean on the same games** (owner,
   2026-12-23). That morning all five sample boosts had Oregon State and Louisiana
   in them, and three were the same ticket: five answers, and close to one bet. The
   Bets tab named a leg shared by its two tickets; since 2026-12-24 neither ticket is drawn. The five sample boosts, and what a
   reader stands to lose when one leg does, are said nowhere.
11. **`boost_log.settle` treats a game called off two ways** (found 2026-12-24 while fixing
   the same thing in the offer journal; not changed, for a future review). A void leg
   beside a losing one makes the ticket "lost"; beside winners it makes it "reduced", in no
   comparison. So voids can only take winners out. In the log up to that day 4 of 324
   result rows are losses with a void leg, all one ticket of 2026-12-20 named under four
   sample boosts, and none is "reduced". A fix is a new rule for new rows, never a rewrite:
   the log is append-only.
12. ~~**A shortest-leg term refuses a leg at exactly that price**~~ **Fixed 2026-12-26**
   (`parlay_boost.shorter_than`, `shorterThan` in bets.js; found by the owner's reviewer,
   2026-12-24). `bet_board` stores a leg's decimal price to six places and both copies of the
   boost search compared that: −155 is stored as 1.645161, the minimum is 1.64516129. It was so
   for 145 of the 300 minimums from −101 to −400 (−115, −120, −145, −155, −170 and −300 among
   them; not −150, −200 or −250), and on the morning of 12-24 it turned a BET on Tulane −102 and
   UNLV −155 into **No bet**. The leg's American price now decides. The two reference promos with
   a minimum use −200 and −250, which are exact: the five gave the same answers before and after
   on 45 stored mornings, so nothing on record is affected. **Left as it was**: a leg with no
   American price that was already rounded to six places (`tools/boost_replay.py` makes them, and
   only asks about −200 and −250), and the same rounding in the smallest TOTAL an offer allows,
   which is item 14.
13. ~~**"Skip it if the slip pays less than +284" should say +285**~~ **Fixed 2026-12-24**
   (`SP.offerMath.leastOdds`): the break-even price was rounded to the nearest whole number, and
   +284 returns −0.12% at a chance of 0.260102766. It is now the shortest whole number worth more
   than the stake, so an exact break-even is a skip too, and the smallest payout in cents that is
   (`leastBack`) is printed first, because that is the one a slip can be held to. Page only:
   Python records neither.
14. ~~**A ticket at exactly the lowest total an offer allows is refused**~~ **Fixed 2026-12-26**
   (`parlay_boost.own_price`, `ownPrice` in bets.js; found while fixing item 12). Both copies of
   the boost search multiplied the board's six-place decimals: −300 and −200 make +100 exactly and
   came to 1.9999995. Of the 1,267 tickets of one to three legs (−101 to −400, seven totals) near
   enough a line for rounding to decide, it was wrong on 218: 216 refused, and 2 let in that were
   short. The minimum is now held to the legs' own American prices, at the same 1e-9.
   - **DraftKings gives no slack**, so no wider tolerance would be right. Its terms say "+300 or
     longer" and its house rules (Massachusetts, 2026-10-07, E.iv) pay on American odds; neither
     says how a total is rounded. Of 77 parlays its own articles print within 1.5 points of what
     their legs make (2025-12 to 2026-12, all but one of three legs), 74 are rounded DOWN, 33 of the 34 that can tell down
     from nearest. So a slip shows a whole-number minimum exactly when the total reaches it.
   - **Reference tickets:** all 390 the five promos name on 45 stored mornings are the same, and so
     is every row they would log. Only the count of combinations that qualify moved, on 3 mornings,
     by 1 to 8 in up to 783,731. Nothing records or shows it.
   - **Left as it was**: a leg with no American price, already rounded (`tools/boost_replay.py`);
     what a ticket pays and is worth, which is up to a point of odds more than a total rounded
     down; and the calculator's allowance of a point either way, and its advice to type the total
     DraftKings shows when a ticket is less than a point short. DraftKings would show it short
     too, so that advice could be dropped. It is not wrong: the slip still decides.
