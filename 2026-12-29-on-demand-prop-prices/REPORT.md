# On-demand NBA prop prices: can the player pages load DraftKings lines?

December 29, 2026, Eastern. Design only. Public documentation and existing code. **No request went to The Odds API's data service, no prop endpoint, live line, credit, account change or protected data.** It corrects two things in the [December 29 revision](../2026-12-29-prop-explorer-revision/REPORT.md), listed at the end.

## 1. Answer

**Yes, on paper, for games you choose. Not for a whole night.** Pick a game, tick statistics, see the cost, tap once. Your phone asks The Odds API directly and shows DraftKings' lines beside the player's own history.

- **Sides are labeled.** Each price comes with the player's name and "Over" or "Under". That is what ESPN lacks.
- **About 257 credits a month are free to use** after everything protected. That is about 32 games with four statistics and full ladders, or 64 with standard lines only.
- **No server is needed.** The provider documents that any website may call it from a browser. The key would live on your phone and never in the site.
- **Three facts are not documented** and decide whether to build: whether DraftKings' ladders are complete, whether they include the standard line, and whether "20+" arrives as 19.5 or 20.

**Recommendation: do not build yet. Approve one check costing at most 3 credits (section 8).** If it passes, build the phone version. If ladders are missing, SportsGameOdds is the best fallback, and its card at signup is your decision.

## 2. What the documentation says about DraftKings

| Question | Finding | Status |
| --- | --- | --- |
| DraftKings on the free plan? | Yes. It is not among the books marked paid-only, and the free plan lists all betting markets. We already buy its moneylines | Documented |
| DraftKings NBA props? | The provider's [NBA page](https://the-odds-api.com/sports/nba-odds.html) shows a DraftKings answer with `player_points` and `player_rebounds` | Shown for two statistics, in an example from February 2025 |
| Other statistics? | Keys exist for assists, threes, steals, blocks, PRA and the pairs | Keys documented. **DraftKings' coverage of each is not** |
| Sides and players? | `name` is Over or Under, `description` is the player, `point` is the line | Documented, with DraftKings examples |
| Alternates? | A separate `_alternate` key for all seven statistics on our pages: "milestones (X+ lines), and markets that sportsbooks label as 'alternate'" | Keys documented. **No DraftKings example found** |
| **Do alternates include the standard line?** | **Not stated.** The [markets page](https://the-odds-api.com/sports-odds-data/betting-markets.html) says game-level alternates return "all available" outcomes, but does not say so for player props | **Unknown. Budget for buying both** |
| Unders on alternates? | The key is described as Over/Under. An X+ bet has only an over | Expect many overs without an under |
| "20+" as 19.5 or 20? | Not stated | **Unknown, and it matters**: read wrongly, every count is off by one |

**The labels do not identify the player by number or club.** We would match by name inside the two clubs. A name that does not match exactly one player is shown with its price and no history, never guessed.

The provider can also send DraftKings' own links and ids "if available", so a tap might open the bet at DraftKings. Whether DraftKings has them for props is not documented.

## 3. The credits really available

A call costs one credit a **market returned**, a game, for up to ten books. Standard and alternate points are two markets. Markets with no data cost nothing. The game list and the balance are free.

| | 31 days | 30 days | 28 days |
| --- | ---: | ---: | ---: |
| Free plan, returning on the 1st | 500 | 500 | 500 |
| Reserve, never touched | −150 | −150 | −150 |
| 5 AM check, three leagues at the most | −93 | −90 | −84 |
| **Free for props** | **257** | **260** | **266** |
| If the price-availability study is switched on | 77 | 80 | 98 |

- The other protected work spends nothing here. The forward test uses no key and **reads the 5 AM file**, and the NBA movement study uses ESPN. So the 5 AM check is what must not go short.
- **The study and props cannot share a month comfortably.** The 77 are already promised to its "Check prices now" button. While that study runs, props should be off.
- From mid-February only the NBA plays, so real spare is higher, up to about 319 in March. I would not plan on it.
- **Not checked:** today's balance. Reading it is free but is a request, so it waits for your approval.

| What you load | Credits | Times a month |
| --- | ---: | ---: |
| One game, one statistic, standard line | 1 | 257 |
| One game, one statistic, standard and ladder | 2 | 128 |
| One game, four statistics, standard | 4 | 64 |
| One game, four statistics, standard and ladder | 8 | 32 |
| Two games, three statistics, standard and ladder | 12 | 21 |
| Every NBA game once, four statistics with ladders (about 220 games) | 1,760 | Not possible free |

Loading the same game again costs the same again. If ladders turn out to contain the standard line, the "and ladder" rows cost half.

**The rule the page would enforce:** never spend below **150 + 3 for each day left this month, today included**. On January 10 that is 216. On the last day of a month it keeps 3 more, because the hour credits return is unknown. It also buys nothing from 4:40 AM until the 5 AM check is in: the morning job works out what an interrupted call cost from the balance, and another purchase in that minute would confuse it.

## 4. Getting prices to the phone without exposing the key

| Way | Key is | Speed | Verdict |
| --- | --- | --- | --- |
| **A. Phone asks directly** | Pasted by you once, kept on that phone only | Seconds | **Recommended.** No server, no cost, nothing public |
| B. GitHub button writes the prices to the site | On GitHub, as now | 2 to 3 minutes a load | Works, but every line becomes a public file, near the provider's rule on "downloadable files", and leaves a history of what you looked at |
| C. Small private server | On the server | Seconds | Safest rule-keeping. Needs a new account, a login and upkeep. Use only if A fails |
| D. Key inside the site | Public | | **Never.** Anybody could spend all 500 |

The provider [documents browser access "from any origin"](https://the-odds-api.com/manage/cors.html). It also warns about keys "used on the frontend of a public-facing website". That is D. In A the published site holds no key, and a visitor without one sees no price button.

**What A does not solve**

- **The 150 is then protected by the page's own arithmetic, not by the provider.** One key opens everything. A stolen phone key could drain the month, 5 AM checks included. You would make a new key in their dashboard and update GitHub's copy.
- **The page must be able to read the balance.** It arrives in a response header, and browsers hide headers unless the provider allows them. Not documented. The free part of section 8 answers it. If hidden, the page counts its own spending against a fixed monthly cap, which is safe only on one phone.
- The key shares browser storage with your other pages at `ryanbuckley21.github.io`. The site loads no outside scripts today, and must stay that way.
- Use the Home Screen version. Safari can clear a site's storage after a week unused, and WebKit treats Home Screen apps separately. You would paste the key again.

Our code sends the key in a header, which keeps it out of addresses and logs. The page should too, if the browser check allows it.

## 5. On the phone

1. **Players tab, "Tonight".** Tap a game. Nothing is bought.
2. **Tick statistics:** Points, Rebounds, Assists, Threes, PRA, Steals, Blocks. A second switch, "Include alternate lines".
3. **The button states the cost:** "Load DraftKings lines · up to 8 credits · 194 left for props". One tap, one request.
4. **Each player page gets a ladder.** History comes from our logs, prices from DraftKings:

   | Line | DraftKings | Last 10 | Season |
   | --- | ---: | ---: | ---: |
   | 15+ | −240 | 9 of 10 | 24 of 28 |
   | 20+ | −115 | 6 of 10 | 17 of 28 |
   | 25+ | +210 | 2 of 10 | 8 of 28 |

   *(Invented numbers.)* Tapping a row sets the threshold already on the page. A row with no price says "not offered here" and is never estimated.
5. Your key and "Remove key from this phone" sit in a small settings panel.

A count of past games stays a count, never a chance. Nothing here is a recommendation, and no price enters any model or score.

**Freshness**

- The provider refreshes props about every 60 seconds and stamps each market. The page shows **that** stamp: "DraftKings, 6:42 PM, 3 minutes ago".
- **Prices never reload by themselves.** Opening, closing or switching players costs nothing: the last answer is kept on the phone.
- "Check again" shows its cost, for the one statistic you are looking at or for all.
- After 15 minutes, our existing limit for a price, it is marked old. At tip-off it is marked closed. The next morning it is deleted. No log, no file on GitHub.
- A failed or partial answer says which statistic is missing. Missing never reads as "not offered".
- The slip at DraftKings always decides.

## 6. Several games, for SGPx

**Yes for choosing among two or three games. No for scanning a night.** Three statistics with ladders across two games is 12 credits, about 21 tickets a month.

To stretch it: browse everyone's history free first, then price only the games and statistics that interest you.

**It cannot price the ticket.** These are single-bet prices. DraftKings sets a same-game price itself, and multiplying the legs does not reproduce it. You would type the slip's price, as already planned.

**Whole nights cost money:** 1,760 credits a month for four statistics once a game fits the $30 plan (20,000). Not proposed.

## 7. The three sources

| | **The Odds API** | **ESPN** | **SportsGameOdds** |
| --- | --- | --- | --- |
| Account | Already have it | None needed | New one, by you |
| Card | No | No | **Treat as yes.** Its setup guide says checkout "may require" one, "never charged" unless you upgrade. Its other pages disagree with each other |
| DraftKings NBA props | Yes, shown in an example | Yes, seen in our earlier work | DraftKings, NBA and props all on the free plan |
| Sides | **Labeled** | **Not labeled.** Only 60% of tested pairs could be confirmed | Labeled over and under |
| Alternates | Separate keys. DraftKings' completeness unknown | Usually one "N+" bet | On the free plan's list, asked for with one setting. Completeness unknown |
| Free allowance for props | About 257 credits | No published limit | 2,500 games a rolling 30 days, any number of statistics. **About 11 loads of every NBA game** |
| Refresh | About 60 seconds | Unknown | **10 minutes** on the free plan |
| From a phone | Documented | Works for scores. Props not tested | **Advises against it**: exposes the key. Suggests a server |
| Showing it on a page | Clearly allowed | No published terms | Allowed inside an app with its own value. Files and feeds barred |
| Next price | $30 a month | | $99 a month paid yearly |
| Main weakness | Few credits | Cannot tell over from under | Card, a server, slower prices |

**SportsGameOdds is the better source for whole nights, and it is not the simplest.** It counts a game once however many statistics you take. But it needs a card and somewhere safe for its key. The free plan stops when it runs out, with an error and not a bill, by its own description.

I read its pricing page directly. Its setup guide, FAQ and terms I could read only through search results, because the connection to your computer dropped and the site is blocked from here.

**Fallbacks, in order**

1. **Ladders missing or thin, standard lines fine:** build standard lines at half the cost, and you type an alternate's price when you want one.
2. **DraftKings props inadequate altogether, or you want whole nights:** SportsGameOdds with a small private server, after you accept the card and read its terms.
3. **Neither:** keep today's pages and type prices.

ESPN is not a fallback for sides. It could be a free second look at a standard line.

## 8. The smallest check that settles it

**At most 3 credits, one game, run once by me through the connection this project already has.** I never see the key.

| Step | Request | Credits | Settles |
| --- | --- | ---: | --- |
| 1 | The sports list, sent as a browser would | 0 | Today's balance, and whether a phone can read it and send the key in a header |
| 2 | Tonight's NBA game list | 0 | The game's id |
| 3 | `/events/{game}/markets`, DraftKings only. **Names of markets, no prices** | 1 | Which statistics and ladders DraftKings has |
| 4 | `/events/{game}/odds`, DraftKings only, `player_points` and `player_points_alternate` | up to 2 | Everything unknown in section 2 |

**You provide:** the game, and about an hour before it starts, screenshots of DraftKings' standard Points page and its points ladder for three players. Crop out balance, name and bets. Send the time.

**Passes if**, for all three players: sides and lines match your screenshots, "20+" can be read without doubt, the ladder has every rung you see, and prices match or moved within the minutes between us. One mismatch on a side or line is a fail. A missing ladder means fallback 1.

**It stops before step 3** if the balance after 3 credits would fall below the rule in section 3. Safest from January 2: credits return on the 1st, at an hour nobody has published.

**Kept:** counts only, such as "ladder complete for 3 of 3". No price, line or player is saved or published. No result, projection, expected minutes or hit rate is joined to these lines.

**What it cannot show:** that every game, statistic and hour is covered. The page has to handle gaps whatever the result.

**Your approval would lift, for this one game only:** your ban on current prop endpoints, and the rule that a session spends no credits. It touches no registration: the closed props stage 2 covers games to December 26, 2026, and nothing is projected or graded.

## 9. If you later approve building it

Its own pull request. Three existing rules would need your agreement, because they say the opposite today:

- `CLAUDE.md` rule 14 says where the key may be set. A phone is not on that list.
- `tools/verify/test_price_checks.py` fails if any page script names the provider's address. That guard would narrow to "no key in the site".
- The player pages promise no line or price.

The shared credit rule needs tests: month end, 5 AM, a failed call, two taps, an unreadable balance.

## 10. Strongest objections

- **DraftKings shows these lines free, and its Stats Hub already shows hit rates.** This earns its place only if seeing price and history on every rung together changes what you look at.
- **It puts the one key that feeds the 5 AM record on a phone.** The harm is a drained month, not money. If you dislike that, choose the private server.

## 11. Decision

**Approve the 3-credit check in section 8?** I recommend yes, on a game from January 2 on. Nothing is built either way.

## Corrections to the December 29 revision

- It said no provider's browser access could be confirmed. The Odds API's is documented.
- It called four alternate markets "4 credits". That buys ladders only. Standard lines too make it 8, unless ladders include them. So "about 65 games a month" becomes about 32.

Sources, with fingerprints: [SOURCES.md](SOURCES.md).
