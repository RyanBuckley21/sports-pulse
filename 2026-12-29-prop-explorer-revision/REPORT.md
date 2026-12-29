# Prop explorer, revised: explorer first, boost check later

December 29, 2026, Eastern. Answers Ryan's review of [`c0d6070`](../2026-12-28-prop-explorer/REPORT.md), which stays as published. Where they differ, this one stands. **No prop endpoint, reserved line, paid call, new measurement or test.** Provider facts come from public pages, most read through search results because the sites are blocked here.

## 1. Recommendation

**Start with player pages (step 2). They need no sportsbook data, and they solve adjustable thresholds by themselves.** Settle the price source (step 1) alongside, because only step 3 waits for it.

**Alternate lines are two problems:**

- **Any threshold's history** needs only game logs. Tap 4.5, 5.5 or 6.5 and every count updates. This works with no feed at all.
- **That threshold's price** needs DraftKings. ESPN gives the main line and usually one "N+" bet. The best free lead for the rest is SportsGameOdds (section 3). Until it is proven, you type the price, and only for a prop you want to add.

A missing price is never estimated from its neighbors.

## 2. Revised roadmap

| Step | What | Ready when | Needs from you |
| --- | --- | --- | --- |
| **1. Data feasibility** | The one-game comparison (section 4), then a decision on the price source | We know whether ESPN matches your app, and which source has alternates | Approval, and about 10 minutes |
| **2. Player logs and pages** | Every NBA game this season, all seven statistics, over and under, any threshold, last 5, 10, 20 and season, streaks, splits, minutes and per-36 | Counts match box scores, and a season loads fast on your phone | Approval to build. **No protected data** |
| **3. Browse and discover** | Tonight's lines, search, filters, Find | Step 1 gives a usable source | Permission to show this season's lines |
| **4. Matchups and injuries** | What a defense allows, who is out, reasons for and against | Section 5's cautions are built in | A ruling on teammate splits |
| **5. SGPx and boosts** | Ticket, three separate counts, boost arithmetic, journal | Eligibility never guesses | Real offer terms |
| **6. NFL** | Same pages | Next season | ESPN has no NFL prop prices this year |

The five-offer stop rule is gone. You were right: it would have measured the calculator, not the explorer.

If step 1 finds nothing usable, step 3 becomes a search of player trends at thresholds you set, with typed prices.

![Player page at a threshold with no price](screens/3-player.png)

## 3. Where alternate prices could come from

| Source | Alternates and DraftKings | Free allowance, as published | Catch |
| --- | --- | --- | --- |
| **ESPN** | Main line, usually one "N+" bet | No stated limit | Sides unlabeled, undocumented |
| **[SportsGameOdds](https://sportsgameodds.com/faq), best lead** | Its FAQ says props are on every plan and alternates cover props. DraftKings is among [the free plan's nine books](https://sportsgameodds.com/bookmakers) | 2,500 "objects" a month, updated every 10 minutes. If one game is one object, that is about 11 reads of each NBA game | **Not stated that alternates are free.** Card at signup. The key must stay secret |
| **[The Odds API](https://the-odds-api.com/sports-odds-data/betting-markets.html), which we have** | Documented keys for alternates in points, rebounds, assists, threes, steals, blocks and PRA, "X+" bets included. DraftKings' prop coverage unverified | 1 credit a market a game. About 260 spare a month | Too few for a full slate. **Enough for a game you pick**: four alternate markets is 4 credits, or about 65 games a month if nothing else uses the spare |
| [PropLine](https://prop-line.com/docs) | Lists DraftKings NBA props. Alternates claimed, not documented where I looked | 1,000 requests a day, no card | It says DraftKings data comes from scraping. I would not build on it |
| [OddsPapi](https://sportsapis.dev/apis/oddspapi), [TheRundown](https://therundown.io/player-props-api) | Props are on paid plans | Game lines only | |
| DraftKings directly | Everything | None | Its terms are reported to bar automated collection. No |

**A secret key changes the design.** A key in a public page can be copied. Either a job reads the prices and publishes them, or you paste the key into your own phone. The first raises both providers' limits on republishing. The second needs their servers to accept calls from a browser, which I could not confirm. ESPN needs no key.

**Paid, for scale. Not proposed.**

| | Price a month | What it buys |
| --- | ---: | --- |
| The Odds API | $30 | 20,000 credits. Five markets with alternates for every NBA game, once a day, is about 2,250. Eight times a day fits |
| TheRundown | $69 | Props and alternates |
| SportsGameOdds | $99 to $149 | Same feed, faster |
| BALLDONTLIE | about $40 | DraftKings is not among its listed prop books |

If free sources fail and you want full ladders, $30 is the realistic cost. A secret key and the republishing limits still apply.

## 4. The one-game live comparison, exactly

**What it can settle:** whether ESPN's lines, prices and sides match your app on one evening. **What it cannot:** whether sides can be assigned automatically. Even 20 of 20 correct leaves room for about 14% wrong, and all 20 come from one game, so a feed that flips by game would not show.

**You provide**

1. The game: one regular-season NBA game, on a day you choose.
2. 30 to 60 minutes before the start, screenshots of DraftKings' **Points, Rebounds, Assists and Threes** pages for that game, first five players on each. For two players, also the alternate ladder. Say whether PRA, steals and blocks are offered.
3. **Crop out your balance, name, betslip and bets.** Send all within about two minutes, with the time.
4. One more look at any line that disagrees.

**I then do this, in this order**

1. Fix the 20 lines from your screenshots, **before** asking ESPN for anything.
2. Ask ESPN for that game only:
   - `site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=YYYYMMDD` for the game's number. We already use it.
   - `site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{club}/roster`, both clubs, for player names.
   - `sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{game}/competitions/{game}/odds/100/propBets?limit=1000&page=1`, and further pages if there are any. **This is the only prop address.**
3. Ask for the prop address once more, about 15 minutes later, to see movement. Then stop. Nothing after the start.
4. Read only: player, market, latest line, latest price, update time, and whether a phone may read the address. Opening prices arrive in the same answer and are not used.
5. Compare. Each line is one of: same, moved (your second look agrees with ESPN), different, or missing. The first-row-is-the-over rule is scored against your labels.

**Kept and published:** counts only, such as "18 of 20 the same", the delay, which markets exist and how many N+ bets each player has. ESPN's answer stays in memory. No price, line or player is saved or published. Your screenshots land in this project's private uploads, and I delete them afterwards if you say so.

**Never done:** a result, a projection, expected minutes, a hit rate against these lines, or a second game.

**Which protections need an exception**

| Protection | Needed? |
| --- | --- |
| Your message today: no current prop endpoints | **Yes.** Your approval must lift it for this one game |
| Project rule: access to possibly restricted data needs your explicit yes, format checks included | **Yes**, the same approval |
| 2026-27 prop lines stay unprojected and ungraded | **No.** Neither happens |
| Registered props stage 2: games of October 27 to December 26, 2026 | **No.** The game is later. I called all of this season's lines "reserved" before. The registration names only that window and older groups. The wider limit is your rule, and I treat it as binding |
| NBA movement study, which covers this game | **No.** It bars player-model forecasts and expected minutes. None is made |
| Odds API credits, price-availability study, forward test | **No.** Not touched |

**After a clean result,** showing sides still needs one of two things. Either each pair is confirmed by its own "N+" bet, which worked for 60% of pairs in older games, or a source labels the sides itself. Anything else shows the line with "check side on DraftKings". A wider check would need its own approval: about 60 clean games would be needed to rule out flips in more than 5% of games.

## 5. Your review findings

| Finding | Answer |
| --- | --- |
| **Whole-season player rates in early rankings** | **Correct, and it matters.** The adjusted ranking after 30 games compared players with rates that included games not yet played. That ranking could not have existed then, so **its 0.46 agreement and 41% repeat rate cannot be promised live**. They may be lower. The common ranking (0.25, 29%) used no player rates, so it stands. The lift figures for both use hindsight rates and actual minutes. Live, a player's rate may use only earlier games, pulled toward average early on, and that version is **untested** |
| **25 games and 50% shrinkage** | **My judgment, not measured.** I wrongly wrote them as a design rule. Withdrawn as numbers: the page shows how many games a figure rests on |
| **Raw and adjusted guard assists both +0.35** | **Correct** (0.15 to 0.52, and 0.15 to 0.51). For your own example, adjusting added nothing to the lift. Across all 18 pairs the adjusted lift was larger in 10, smaller in 5 and tied in 3, mostly with overlapping ranges. **So "adjusted only" is withdrawn.** Step 4 shows both, plain one first, and claims neither is better |
| **Sportsbook charge comparisons** | **Removed** from every screen. The boost page shows what the ticket pays and how often it must win, with and without the boost |
| **SGP as one pick** | **My screen was wrong**: it ticked "3 legs" for an SGPx. It now counts selections, same-game groups and outer picks separately. I could not find DraftKings' own wording. A summary of a [December 7 offer](https://basketball.realgm.com/betting/news/nba/draftkings-nba-30-sgp-boost-dec-7/) asks for three *selections*, so offers do differ |
| **Eligibility** | Three answers only: meets it, does not meet it, **check DraftKings**. "3+ legs" on 3 selections and 2 picks is the third. Only your slip confirms a boost |
| **Twenty sides is not validation** | **Agreed.** Section 4 |
| **Streak warning** | Moved behind an information button. For and against stay on each card |

| Find | Matchup | Ticket | Boost |
| --- | --- | --- | --- |
| ![Find](screens/1-find.png) | ![Matchup](screens/4-matchup.png) | ![Ticket](screens/5-ticket.png) | ![Boost](screens/6-boost.png) |

All players, clubs and prices are invented. [Source](screens/mockups.html).

## 6. Decisions

1. **Approve building step 2** as its own pull request? It uses box scores the site already reads. I recommend yes, now.
2. **Approve the one-game comparison** exactly as in section 4, for a game you name?
3. **Alternates, if wanted beyond ESPN:** shall I draft a short email for you to send SportsGameOdds? It would ask whether alternates are on the free plan, whether a personal page may show them, and whether a phone may call it. No account is opened.

Later: permission to show this season's lines (step 3), and teammate splits (step 4).

**Strongest objection to starting with step 2:** without tonight's lines, it may feel like a statistics page, and DraftKings' free Stats Hub already shows hit rates. The answer is that every later step stands on these logs, and any-threshold counts work even on a night the feed fails.
