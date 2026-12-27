# Getting fresher prices we can check

Research of 2026-12-22, for the owner's decision. Nothing here spends money or credits.
One free fix is built on this branch; everything else is a proposal.
`python3 -m tools.price_availability` prints the measured numbers from our own records.

> **Update, 2026-12-26.** Fix 1 is live. On December 24, 25 and 26 the page was up 45 to 48
> seconds after the prices were bought, with 12.5 to 14.2 of the 15 minutes left. The rest
> did not go on publishing. The 15 minutes run from the **oldest** price in a comparison, by
> each sportsbook's own time stamp, not from the moment we buy (or from our last look at
> DraftKings' price, if that is older). At purchase the older of DraftKings' and Pinnacle's
> stamps was already 15 to 179 seconds old: each day's median, December 7 to 26, of
> `captured_at` less the older `last_update`, over the 602 snapshots in
> `data/line_prices.jsonl` that have both. The figures below are as written on December 22,
> and count publishing only.

## The answer

1. **Most of the lost time was our own waiting.** Prices are good for 15 minutes. The
   page went up 6 to 7 minutes after they were read, 5 of them a fixed wait in our
   clock. **Fixed here, free**: about 13½ minutes instead of 8 to 9 (an estimate until
   it runs).
2. **Next, a "Check prices now" button.** Tap it when you are ready to bet, and fresh
   prices are on the page about 2 minutes later. It fits inside the free plan. It needs
   your approval, because today's rule allows one check per sport per day.
3. **Do not pay yet.** On 15 mornings, 2,665 prices at nine books, **one** was worth more
   than it cost by both references and **none** cleared the 2-point margin. Fresher
   prices would mostly turn UNAVAILABLE into NO BET. Two free checks a day for a month
   will show whether later prices are any better.

## Where the minutes went

Minutes from reading prices to the page being live, December 3 to 22:

| Update started by | Days | Page live after | Left of 15 |
| --- | --- | --- | --- |
| GitHub's own schedule, or a person | 7 | 0.6 to 0.9 | about 14 |
| Our clock | 13 | 6.1 to 6.9 | 8.1 to 8.9 |

GitHub starts the deploy by itself after the first kind of run and not after the second,
so the clock waited 5 minutes for a deploy that never came. The daily job now starts it
as its last step. The clock's wait stays as the fallback. Expected: about 1½ minutes
(the deploy itself took 80 seconds on December 22). Seen since: under 1 (the update above).

## The options

The Odds API's free plan gives 500 credits a month. We keep 150 in reserve, so 350 can be
used, and today's one check a day uses about 93. A check costs 1 credit a sport, for up to
ten books.

| Option | Money | Credits a month | What it gives | Drawback |
| --- | --- | --- | --- | --- |
| **A. Publish at once** (built here) | $0 | 93, no change | 5 more minutes each morning | Still 5 AM, a median 14 hours before the games |
| **B. "Check prices now" button** | $0 | up to 3 a tap | A fresh window when you want one | You have to tap; needs your approval |
| **C. Also noon and 6 PM ET** | $0 | 206 | 58% of games checked within 2 hours of the start, against 0% | Windows still open and close without you |
| **B and C together** | $0 | 206, plus 48 taps | Both | Uses the whole allowance above the reserve |
| **D. Live DraftKings price on the page** | $0 | 0 | The page says when the price has moved since the check | Only half a comparison; an undocumented source |
| **E. Paid plan, every 15 minutes, 10 AM to 10 PM** | $30 | 2,440 of 20,000 | Nearly always fresh | $360 a year, and nothing yet says there is a bet to find |

Every 5 minutes (7,294 credits) also fits the $30 plan. Hourly (629) does not fit the free
one.

**D is worth having for safety.** DraftKings' NBA price changed within an hour in 25% to
39% of looks, and by 2 points or more in 11% of looks in the last 3 hours before a game.

## The sources

| Source | Cost | Use it? | Evidence |
| --- | --- | --- | --- |
| **The Odds API** (today's) | Free, then $30 | **Yes** | Refreshed every 60 seconds before a game. Has DraftKings, Pinnacle and 8 more. Its terms allow storing and showing the data |
| **ESPN's DraftKings price** | Free | **Yes, for DraftKings only** | Same as the paid feed in 98% of 536 pairs read within 10 seconds of each other, never more than 1.3 points apart ([how close in time](#how-close-in-time-espn-and-the-paid-feed-were)). A browser may read it. No published terms or promise it will stay |
| **Kalshi** | Free to read | **No** | Its developer agreement (3.1) allows the data only for your own trading there: no storing, no sharing without written permission |
| **Pinnacle's own feed** | – | **No** | Closed to the public since July 23, 2025 |
| **SharpAPI** | Free, or $399 | **No** | Free plan has DraftKings and FanDuel only. Pinnacle needs the $399 plan |
| **Polymarket** | Free to read | **Not now** | A browser may read it, but I could not read its full terms |
| **OddsPapi** | Free, 250 a month | **Maybe, as a backup** | Says it includes Pinnacle. That is its own claim; not tested, terms not read |

### How close in time ESPN and the paid feed were

Corrected December 22. The first version of this page called the pairs "same-minute". Its
script only required that they came from the same run, within four minutes.

- **The two reads: 2 seconds apart at the median, 10 at most.** So "same-minute" holds for
  the moment we looked.
- **It does not hold for the prices themselves.** The paid feed stamps each book's price.
  That stamp was 35 seconds old at the median and 230 at most, and inside a minute for 402
  of 536. ESPN gives no stamp at all.
- **ESPN did keep up.** A price that has not moved agrees with itself, so the harder test is
  the 241 times a game's price had moved since our last look. ESPN was on the new price 235
  times and on the old one never.
- **Close to a start there is almost nothing:** 8 pairs within 3 hours, 6 of them identical.

**More books would not help.** The same table by book: 0 of 303 at DraftKings, 1 of 305 at
FanDuel, 0 at the other seven.

## What was built (options B and C, switched off)

Approved December 22, built on `claude/price-checks`. `line_shop.extra_checks.active` in
`config.yaml` turns both on, and is false.

- **Noon and 6 PM ET**, for each sport with a game still to start that day and a
  DraftKings price between −250 and +100 to find. Its credits come after the 150 in
  reserve and every morning still to come.
- **"Check prices now"**, a link on Picks to GitHub, where only the owner can start it. It
  may spend only what no scheduled check needs, and buys nothing in the 20 minutes before one.
- **A 30-day study**, its plan and arithmetic fixed first: `learning/price_checks.json`.
  Every extra check stops by itself when it ends, the button too.

## Before paying

Set now, before any result:

- Run option C for 30 days on free credits.
- Count sides from −250 to +100 that clear Picks' own rule: both references, 2-point
  margin, current price.
- **Fewer than 3, in at least 100 games looked at on 20 days: do not pay.** If the checks did
  not run, or too few games were seen, the answer is INCONCLUSIVE and says nothing either way.
  3 or more: bring the list back for a decision. It would
  show that bets exist, not that they win.

A second reason to wait: 0 of 15 mornings still allows for a good price on as many as one
morning in five. That is what the 30 days would narrow.

## The credits, month by month

Read December 22 on [the provider's own page](https://the-odds-api.com/manage/faqs.html):
"Usage credits are automatically reset on the first of every month." An earlier version of
this work said they did not say. It gives no hour, and we have not seen a reset.

| A 31-day month with all of it on | Credits |
| --- | --- |
| Free plan | 500 |
| Held in reserve | 150 |
| 5 AM, 3 sports, 31 days | 93 |
| Noon and 6 PM, 3 sports, at most 30 days | 180 |
| **Left for the button** | **77**, about 25 taps of 3 sports |

Counted at the dearest, a credit for every sport at every check. A sport with no game costs
nothing.

## What is not known

- **The hour the credits return.** If it is after 10:40 AM ET on the 1st, and every spare
  credit was used by then, that one morning would go without its check.
- All 15 mornings were read between midnight and 5:05 AM ET. Nothing here says what
  noon or 6 PM look like.
- The nine books' prices move together, so 2,665 prices are far fewer separate chances.
- The 2-minute button is a sum of measured steps, not a measured run. (So was the 13½
  minutes, until the update at the top.)
- ESPN's price was compared 452 times overnight or at 5 AM and 84 times between noon and
  6 PM, and only 8 times within 3 hours of a start.

## Two things to know

- **Kalshi.** To test it I began downloading its price history, then read the agreement,
  stopped, and deleted what I had. No Kalshi number is used here or stored anywhere.
- **Our own price log is public.** Probably allowed and not certainly:
  [what the terms say, what to ask, and where else it could live](odds-data-storage.md).

## Where this comes from

- The Odds API: [prices](https://the-odds-api.com/),
  [credits](https://the-odds-api.com/liveapi/guides/v4/),
  [refresh times](https://the-odds-api.com/sports-odds-data/update-intervals.html),
  [terms](https://the-odds-api.com/terms-and-conditions.html)
- [Kalshi developer agreement](https://kalshi-public-docs.s3.amazonaws.com/Kalshi-Developer-Agreement.pdf)
- [Pinnacle's notice](https://github.com/pinnacleapi/pinnacleapi-documentation)
- SharpAPI: [books by plan](https://docs.sharpapi.io/en/api-reference/sportsbooks/),
  [Pinnacle](https://sharpapi.io/sportsbooks/pinnacle-odds-api) (from search results; pages not opened)
- OddsPapi: [its own comparison](https://oddspapi.io/blog/odds-api-pricing-2026-comparison/) (from search results; page not opened)
