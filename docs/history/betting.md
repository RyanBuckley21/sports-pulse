# Betting: what was measured, and what did not work

> **Archive, not instructions.** Moved word for word from `CLAUDE.md` on December 26, 2026; only the `##` headings that name each note were added.
> Nothing here is kept up to date: a count, a status or an "open" item is as of its own date.
> Current rules are in [`CLAUDE.md`](../../CLAUDE.md), open work in [`docs/backlog.md`](../backlog.md).

The searches for an edge, the owner's constraints measured, boosts, the ticket log and line shopping.

### Improve the moneyline picks with data

**Measured 2026-10-22, and the answer is no edge.** This section previously
reported NFL line movement of +7.90pp toward shipped picks with a CI clearing
zero, as the project's first evidence of edge. That number was an artefact of
the baseline, and the corrected measurement kills it.

The stored `*_ml_open` is **ESPN's own opening number**, which can predate our
first sighting of a game by days. The honest baseline is the price at the moment
the pick existed. The committed games store already answers that without any new
data: it is written several times a day, so the first commit in which a gamePk
carried BOTH a price AND a standout is what the board actually came in at.
Re-measured against that anchor (122 store commits since 09-20, 116 of 123 picks
anchored; bootstrap CIs, 4,000 resamples, seed 17, null = 0.0pp):

| sport | n | from the book's open | from OUR first capture |
| --- | --- | --- | --- |
| NFL | 28 | +7.90pp [+3.78, +12.22] | **−0.50pp [−1.69, +0.76]** |
| CFB | 80 | +1.55pp [+0.37, +2.84] | **+0.70pp [−0.10, +1.50]** |
| MLB | 8 | −0.14pp [−1.92, +1.60] | −0.25pp [−0.92, +0.40] |
| all | 116 | +2.96pp [+1.56, +4.41] | **+0.35pp [−0.31, +0.99]** |

Every interval spans zero and NFL's point estimate turns slightly negative.
`2026_05_PHI_JAX` is the mechanism in one line: the book opened JAX **+110**,
our first capture already read **−285**, and it closed **−395**. From the open
that is +32.2pp; from where the board actually came in, +5.8pp. The move was
over before the model had an opinion.

**This is the fourth positive result in this repo to evaporate under a corrected
baseline** (see the opponent adjustment's +2.1pp -> −0.2%). Treat any new
"the market agrees with us" claim as guilty until the baseline is named.

**`odds_first_seen` SHIPPED 2026-10-29** (branch `claude/odds-first-seen`):
the store anchor, `clv_first`/`clv_first_delta` on ledger pick rows (schema
4), and a report whose headline is first capture, with a 95% bootstrap
interval (the 10-22 table's exact procedure) and a verdict. The book-open line
is always labelled "MARKET DRIFT, NOT A MODEL RESULT" and gets no verdict. The
first-capture pool **starts empty**: the ledger is append-only, so history is
not back-filled, and the headline reads "none measured yet" until newly graded
picks arrive. Pinned by `test_clv_first_seen`.

What followed from it (kept for the record):

- **Ship `odds_first_seen`** — a price snapshot written once and never
  overwritten, with its capture timestamp — and make the first-capture figure
  the headline CLV. Keep the book-open figure if useful, but the report must not
  present it as a model result. This is a correctness fix, not a discovery.
- ~~The reported "Line movement" line overstates by about 8pp on NFL~~ It is now
  labelled as book-open market drift and carries no verdict. On 2026-10-29,
  before the fix, CFB's +1.87pp on 133 picks printed with no caveat at all,
  because the only caveat was `n < 100`.
- **No model change is justified by CLV yet**, and three prior negative results
  stand against reaching for one: the picks do not beat a closing line, no
  combination of current signals out-predicts a spread, and MLB's score is
  inverted by confidence (90+ band 2-5, 75-89 band 14-20, under-60 52.1%, over
  595 picks and 76 dates). That inversion remains the most interesting
  unexplained thing here, and it is a data question, not a tuning one.

## The owner's betting constraints, measured (2026-11-10)

**The owner's betting constraints, measured (2026-11-10).** Singles: nothing
shorter than −150. Parlays: only with a DraftKings profit boost, whose terms
change daily. `nfl_odds_backtest.py` now reports both, on 1,245 NFL picks at
closing prices (2015-2025; 658 out-of-sample):

| | n | result |
| --- | --- | --- |
| win rate minus the no-vig closing probability, all picks | 1,245 | **+0.01pp [−2.5, +2.4]** |
| singles, −150 or longer, ROI | 279 | −7.4% [−19.9, +5.7] (out-of-sample: −11.2% on 154) |
| parlay legs, −300…−150, ROI | 457 | +0.7% [−5.7, +6.7] |

**The model carries no information the closing price does not.** That agrees
in sign with the live ledger at the singles floor (12-28, ROI −40.2%
[−67.2, −12.0], measured the same day). So:

- **Singles at −150 or longer have no measured edge.** Do not build a singles
  selector on the current signals; the question is closed until a band's
  interval clears zero on prices earlier than the close (none are stored for
  NFL history; `odds_first_seen` is the forward record).
- **Boosted parlays are priced from the market, not the model**
  (`parlay_boost.py`, the Bets tray). A leg's chance is its two-sided price
  with the vig removed; the Signal Score is not consulted. The value comes
  from the boost: three legs at +312 lose 12.3% unboosted and are worth +20.9%
  at a 50% boost. The no-vig method was measured on 5,788 NFL sides
  (`tools/devig_calibration.py`): no band is measurably off, and each is only
  known to about ±3.5pp, which the page says beside the tickets, just above
  the tray, and in its help section (since 2026-12-10; until then it was
  printed under every value).
- **There is no default promo.** Every term is typed by the reader. Since
  2026-11-12 what he typed is remembered in his browser (`localStorage`,
  guarded); that is his last entry coming back, still not a default.

## The Bets tab names the tickets (2026-11-12)

**The Bets tab names the tickets (2026-11-12).** Owner: "identify bets each
day ... highlight parlay pieces", and of a builder he had to drive, "doesn't
seem too useful if I have to do it myself". `parlay_boost.suggest` (copied in
`bets.js`, pinned to each other by `run.js`) takes the promo and the board's
legs and names two tickets: **best value per dollar**, and **best for
bankroll growth** (Kelly).

- **What the arithmetic says, which the old headings got backwards.** Boosted
  value is `k(1+b) - bP - 1` with `k = P*D`, about 0.96 a leg. So it rises as
  the chance falls and drops with every leg: the best ticket is the **fewest
  legs at the longest prices the terms allow**, not a stack of heavy
  favourites. On the real board of 2026-11-12 (29 priced leans, 50%, 3+ legs,
  +300): three legs at −105/−125/−135 are worth +24.6% and cash 14.4%; the
  best ticket made only of −250-or-shorter legs is +12.6% on five legs. A +300
  minimum on three legs needs them to average −170, so three "parlay pieces"
  at −300 do not qualify at all.
- **Favourites only**: no leg past +100 (`SUGGEST_LEG_MAX_AMERICAN`). It
  began as the owner's rule, and the evidence backs it: longshots are the
  side proportional de-vig over-rates (see the method test below), so a
  boosted value that leans on a long dog is the least trustworthy number the
  page could print. Without the cap the arithmetic always reaches for one.
- **The chance is the market's, and since 2026-12-07 so is the choice of
  legs.** The model is not consulted. Until then the legs were its leans
  (the owner's "keep it to the lean" of 2026-11-10); that was reversed after
  the leans were shown to lose at the price (see "Only bets worth their
  stake" below).
- **The second ticket is the Kelly-growth ticket** (`f* = EV / b`,
  `g = P ln(1 + f*b) + (1−P) ln(1 − f*)`), and each card prints `f*` as a
  ceiling ("Kelly: at most 4.8% of bankroll"). It replaced, the same day, a
  rule of mine ("the likeliest ticket keeping half the best value") after the
  owner asked for what the outside literature uses and not his or my
  one-off rules. Kelly needs no constant. Take the value ticket when the
  promo caps the stake (most do); the growth ticket cashes more often. On the
  2026-11-12 board: value +24.6% / 14.4% grows a Kelly bankroll 0.37% a bet,
  growth +21.7% / 21.9% grows it 0.49%.
- **Proportional de-vig was tested against power, Shin, additive and
  odds-ratio** (`python3 -m tools.devig_calibration --methods`), because the
  literature calls proportional the weakest under favourite-longshot bias. On
  4,161 NFL games the alternatives are better by 0.0002 log loss, intervals
  spanning zero; the bias shows at the extremes (−500 or shorter: +2.8pp
  under-rated; +200 or longer: −1.4pp) and not across −250…+100, where boost
  legs live. **Kept proportional. Re-measure before pricing long underdogs.**
- **Shared legs are named, not avoided (2026-12-03).** The boost log showed the
  two tickets almost always overlap: of 95 promo-days with both, 88 shared a
  leg, 7 were the same ticket, none was disjoint, and each leg sat on about
  2.5 tickets. That is why 98 settled tickets cashed 9.2% against 22.8%
  stated, while the 69 distinct legs won 59.4% against a 64.4% market chance
  (−5.0pp [−16.3, +6.0], within noise): six NFL legs lost and took many
  tickets with them. Forcing the second ticket onto other legs was measured on
  boards rebuilt from the store's history and costs too much: no ticket worth
  its stake on 18 of 21, and +19.1% → +11.5% per $1 on the other 3. So
  `suggest` returns `shared`, and the second card says "Shares CAR -148 with
  the ticket above: if it loses, both tickets lose." Overlap changes the swing,
  not the average. **Since 2026-12-07 `opposed` too**: with both sides of a
  game available, the two tickets can take opposite sides (the fixture's NYM
  and WSH), and then they can never both cash. Named on the second card, not
  avoided, for the same reason.
- **No boost, no suggestion**; and when no ticket is worth its stake the page
  says so and offers no button.
- **A started game leaves the board.** Game entities carry `start_utc`
  (`slate_clock.utc_iso`), the row carries it, and the page compares it with
  the reader's clock. Found on 2026-11-11 at 11:44 PM: two 7:30 PM kickoffs
  were still listed as bets. A row with no instant is kept.
- **The owner's singles line (−150 or longer) is counted on the Straight
  list**, with the measured result beside it (no edge). The −200 split itself
  is unchanged; it is his line from 2026-09-25.

## The boost-ticket log (2026-11-12)

**The boost-ticket log (2026-11-12, `boost_log.py`,
`data/boost_tickets.jsonl`).** The page's "+24.6% per $1" is arithmetic on
prices, never checked against results. Once a day the daily workflow now logs
the value and growth tickets `suggest` names for five **reference promos** (the
owner's own description of his offers: 3+ legs at +300 or +400, with a −200 or
−250 leg floor, or 2 legs at +100, all at 50%), then settles them through the
graders' own adapters when the games finish. `python3 boost_log.py --report`
prints stated chance against cash rate and stated value against return, with
paired bootstrap intervals; the Bets tab shows one sentence of it.

- **The reader's real promo never reaches the pipeline** (it lives in his
  browser), so the log is of reference tickets, not of what he saw or took.
  The grid is a measurement, **not a default promo**; the form still starts
  blank and a test pins it.
- **Append-only, write-once per (day, promo, kind)**: the first capture wins,
  for `odds_first_seen`'s reason. Only legs with a known start still in the
  future can be on a ticket.
- **A void leg makes a ticket "reduced"**, counted apart and in neither
  comparison: a book re-prices it and the stated chance was for another ticket.
- **One ticket under several promos is counted once** in the record (the
  best-value ticket was the same three legs under all five on 2026-11-12).
- **How long before it means anything:** about 4 distinct tickets a day. A
  ticket cashes roughly one time in five, so the cash-rate gap needs a few
  dozen and the return needs hundreds. Tickets from one day share legs, so
  the printed intervals are too narrow; the report says so.

Open on the log:
- ~~Settlement has never run against live results.~~ **It runs daily**:
  103 tickets settled by 2026-12-06, and 23 more on 12-07 (run 47796510625,
  `boost log: settled 23 tickets`). A count stuck at 0 with open tickets would
  still mean an adapter's slate is not keyed the way the board's ids are.
- ~~The intervals ignore the overlap between a day's tickets.~~ **Fixed
  2026-12-06.** The per-ticket interval is gone (it read −13.0% [−18.4, −6.9]
  on 103 tickets, which looked like proof the boost arithmetic was wrong). The
  record now sets the tickets against a range simulated with each distinct leg
  drawn once per world: cashed 9.7% against 22.7% stated, inside 6.8%–49.5%
  (p 0.19). The legs, which are separate games, get their own line with an
  interval over game days: 72 legs, 58.3% against 64.9%, −6.5 points
  [−19.3, +3.8]. Neither is evidence yet.
- **Schema 3 (2026-12-07): tickets from every priced side** (`pool:
  "market"`), as the page now builds them. `boost_log.ticket_rule` sorts
  rows into "market" (schema 3) and "lean" (schemas 1-2), and the report,
  `summary()` and the page keep **one record per rule**, never pooled: the
  103 settled lean tickets (−52.5%) say nothing about the new rule.
- **Tickets are logged from the capture day's games only since 2026-12-06**
  (schema 2, `pool: "game day"`), matching the page's new default. Schema-1
  rows drew on the whole board, so one leg sat on many days' tickets
  (Louisville on 54 of 200); they stay as written, and the simulation handles
  their overlap. A day whose games give fewer legs than a promo needs logs no
  ticket for it.
- **Nothing alarms if the step stops running** (it is `continue-on-error`).
- **A reduced ticket's real payout is not computed.**

Open on the boost work:
- ~~The search is by sport filter, not by day.~~ **Day chips since
  2026-12-06**, and the page opens on one. All still mixes days.
- **NBA legs appear only while the feed prices them** (ESPN strips the line
  at tip), so a late-evening board has none.
- ~~Predicted vs realised is not tracked.~~ **Logged from 2026-11-12** (above),
  for reference tickets. Which tickets the owner actually takes is still
  unrecorded: a static page has nowhere to write it.
- ~~The no-vig chance is measured on NFL closing lines only.~~ **Measured on NBA and
  college closing prices too since 2026-12-22**: sides −250 to +100 (the table above
  `ALLOWANCE` in `prediction_cards.py`) and favorites at each market chance
  (`MARKET_HISTORY`).
- **No stake cap is modelled.** Boosts cap the stake, so the percentage is
  per dollar staked, not a dollar value.
- ~~**The tray prices the board's leans only** (owner, 2026-11-10: keep it
  to the lean).~~ **Reversed 2026-12-07** (owner: "Negative ROI is trash"):
  every priced side up to +100 is a leg, chosen by the price alone. Evidence
  below.

## Line shopping (2026-12-03)

**Line shopping (2026-12-03, `line_shop.py`, `data/line_prices.jsonl`).**
Owner: "The end goal is a positive ROI. Let's get there", then "line shopping
with the free key". The model cannot get there: its picks lose at the price in
every sport, and fading it breaks even (NFL walk-forward 2015-2026, model's
side disagreeing with the close by 5+ points: follow −9.0% [−15.1, −2.2],
fade +1.2% [−3.0, +5.0] on 1,856, +0.2% / +2.0% / +3.5% by period). The two
returns that need no model are the best price and a price that beats the
sharp market, so:

- **Once a day per sport**, the daily workflow buys one call (1 credit) from
  The Odds API. The reference is Pinnacle, the configured book is
  DraftKings, and eight survey books are logged for research only.
  Match both clubs on the Eastern game date. `--settle` uses the graders'
  adapters.
- **Live comparisons** require both current DraftKings sides to match.
  `QUOTE_TTL` is 15 minutes from the oldest required input, capped at
  kickoff. The browser also expires comparisons in an open tab. Price
  edges require positive estimated value at a configured book.
- **Price snapshots** are display-only. The daily job builds stats before
  capture, and Pages can reuse cached stats. During packaging, `--publish`
  rejoins the committed log offline without touching the stats cache or
  changing the timestamps. A pair valid at capture for the same matchup
  and start appears in `price_snapshots` until the earlier feed or board
  start. Show its capture date and Eastern time even if the line has since
  moved. Never use this field for live edges, minimums, tickets, paper
  decisions or ROI. The browser hides the duplicate row while live.
- **Edges only for sides Pinnacle prices −250…+100.** Outside that range,
  proportional de-vig is measured to be off (long underdogs over-rated by
  1.4pp), which is larger than the edges. The first capture's only raw edge,
  WSH +370 at BetRivers (+1.7%), was exactly that.
- **Not yet proven here.** Pinnacle as the reference comes from the betting
  literature, not from this repo. `python3 line_shop.py --report` prints the
  record (cash rate against the stated chance, return at the best price, with
  intervals); the page says "not yet proven" until that record is in.

Open on it:
- ~~The `ODDS_API_KEY` repository secret must be added~~ **Added by the owner
  2026-12-03, and joining**: on 2026-12-07 (run 47796510625) every board
  game joined in all three sports (NBA 4 of 4, NFL 1 of 1, CFB 1 of 1), 3
  credits, 483 left.
- **DraftKings is the only book** (owner, 2026-12-03: "I use DraftKings almost
  exclusively"), so the call names Pinnacle and DraftKings and "Price edges"
  means DraftKings bets priced above Pinnacle's chance. Each row's line shows
  the sharp chance and the edge, not a repeat of the price. DraftKings' margin
  is wider than Pinnacle's, so expect few edges. Up to nine books cost the same
  1 credit if he opens other accounts.
- **Eight more books are surveyed on the same call (2026-12-07)**:
  `line_shop.survey` (FanDuel, BetMGM, BetRivers, ESPN BET, Hard Rock, Bally,
  betPARX, Fliff). With Pinnacle and DraftKings that is ten names, so still
  one region and one credit; `settings()` raises on an eleventh rather than
  truncate. They are logged, never offered: the page's best price and edges
  come from `books` alone. `--report` adds a survey line that counts edges at
  DraftKings against edges at any priced book, and settles apart the sides
  only another book had. That answers "would a second account pay?" with no
  credit spent. Snapshots before 12-07 carry DraftKings and Pinnacle only, so
  the count starts with the first capture after merge. ~~Check that capture's
  snapshot carries the surveyed books~~ **Checked 2026-12-08** (run
  48035963645): all eight priced on 18 of 18 snapshots (NBA 2, NFL 15, CFB 1),
  1 credit per sport, 480 left; the run log's survey line read 0 edges at
  DraftKings against 0 at any book. The API now titles `espnbet` "theScore
  Bet"; the key is unchanged. **First answer (2026-12-12, snapshots 12-05..11):
  no.** In Pinnacle's −250…+100 range, no surveyed book priced a side above
  Pinnacle's no-vig chance (58 sides each; Fliff 36, BetMGM 47; FanDuel's
  best −0.04%, every book's median −3.2% to −5.7%). DraftKings did once in
  98 (PHI −183 against Pinnacle −203 on 12-05, +0.37%), and that side lost.
  A second account would not have found an edge. A free-plan book the API stops serving would
  simply be absent, not an error.
- **One snapshot a day, from the first daily run** (about 5-11 AM ET). Prices
  move by game time, and the page prints the capture time. An afternoon
  capture would cost about one more credit per sport per day, still inside the
  budget, but it is the owner's call. **Costed 2026-12-22 in
  `docs/price-availability.md`** (`python3 -m tools.price_availability`): noon and
  6 PM ET too is 206 credits a month against 93. Under the Picks rule, 0 of 2,665
  prices at nine books cleared the margin on 15 mornings, so nothing here says to pay.
- **Don't use Kalshi's data here.** Its developer agreement (3.1) allows it only for
  your own trading there: no storing, no showing. Pinnacle's own feed closed in 2025.
- **NBA names**: 13 of 30 were seen in the feed; the other 17 come from
  `team_meta` comments. A mismatch shows as `games_unjoined` in the run row.
- **No alarm** if the step stops or a sport stops joining.
- **Edges are small and sides of one game are correlated**, so the record
  needs hundreds of settled sides before it means anything.

## Only bets worth their stake (2026-12-07)

**Only bets worth their stake (2026-12-07; owner: "Negative ROI is
trash").** The page used to present the model's leans as the bets (the
2026-09-25 Parlay pieces / Straight bets lists, and boost tickets built only
from leans). Graded at the price, every active sport's leans had lost money
(latest run per slate: NFL 39-25, −13.7%; CFB 186-67, −7.4%; NBA 61-29,
−10.7%), and against the market's own no-vig chance they won 2.9 points less
often than priced (413 picks, [−6.5, +0.5], game days resampled; 7.5 points in
the −250…+100 range boost legs come from, 107 [−15.7, +1.0]). No interval
clears zero, but nothing anywhere says the lean adds to the price. So:

- **`bet_board.build` returns `legs`**: both sides of every game with a
  two-sided price (not a pulled line, not a half-priced game), priced by the
  book alone, no model field. `parlay_boost.suggest` and its `bets.js` copy
  build the tickets from them, never two sides of one game on one ticket.
- **Replayed on the 24 game days 2026-11-12..12-06** (the store's first commit
  after each 10:00 UTC slot, `boost_log`'s five reference promos): a ticket
  worth its stake on 107 of 120 promo-days from every side against 49 from
  the leans, 24 of 24 days against 20, and +24.4% against +18.8% stated on
  the 49 promo-days both had. **Stated, not realised**: the arithmetic of the
  boost on the book's prices.
- **Mobile layout.** Keep the Liquid Glass navigation, vivid team colors, flat rows
  and thin dividers, and preserve the reader's open sections on re-render. The page
  described here is `#/record` since 2026-12-24, without its tickets, promo form and
  custom builder ("Two questions in five seconds", above); its two lists are named
  Longer odds and Shorter odds, because it no longer offers bets or parlay pieces.
- `line_shop.attach` shops the legs as well as the leans.
- Pinned by `test_bet_board` (43), `test_parlay_boost` section 8 (94),
  `test_boost_log` (59), `test_line_shop` (38), and the browser `bets` and
  `bets by day` groups (suite 338); sabotaged 12 ways in Python and 9 in
  `bets.js`. The layout of the same evening: the browser suite at 350,
  sabotaged 8 more ways in `bets.js` (tools/verify/README.md).
- **Simpler (2026-12-10; owner: "The bets UI page is crazy busy. Simplify
  it without losing important data.").** Measured on the real board of
  12-10 at 430px with a promo saved: 2,524px and 780 words before, about
  1,760px and 370 words after. About 490 of the old words were eight
  explanatory paragraphs; every number stayed, and the prose moved:
  - **No intro paragraph.** Each section keeps one line, and the
    definitions and caveats (needs, market, score, the record band, how
    price edges are judged, the singles line's missing edge, which ticket
    to take and Kelly, the ±3.5-point chance, the Eastern day chips) live
    in ONE closed **"How to read this page"** at the foot (`helpBox`).
  - **The boost is one block**: heading, the terms, the tickets. The terms
    **fold to a one-line summary** ("50% boost · 3+ legs · pays +300 or
    more") once a boost is saved, and are open while none is. The tray
    stays a child of the page, because its sticky position is bounded by
    its parent.
  - **The ticket record is folded**, its headline in the summary ("1 of 4
    cashed · −14% per $1 against +22% stated"), the two sentences word for
    word inside.
  - **A row prints one fair chance**: Pinnacle's, where prices were shopped
    ("Pinnacle 68.1% · worth −3.4% per $1"), the book's own ("market 68%")
    otherwise. They were two estimates of one number on one row.
  - Each list's line is in its heading ("Parlay pieces 5 · -200 or
    shorter"), an empty list is left out, and the price-edges section is
    one line when there is no edge.
  - Every closed section keeps the reader's open or close across the
    re-render each tap causes.
  - **Found on the way**: the check "the tickets are already on screen
    without retyping" read the tickets block's heading, which was printed
    whatever the promo, so it could not fail. It now counts the tickets.
  - Browser suite 361 (11 new checks, 20 rewritten); sabotaged 14 ways in
    `bets.js` (tools/verify/README.md).

Open on it:
- **"Worth its stake" is still a promise, not a result.** The only settled
  tickets (103, all from leans) cashed 9.7% against 22.7% stated, inside the
  range their shared legs allow (p 0.19). The market rule's record starts
  empty on 2026-12-07; read it at a few dozen distinct legs, not tickets.
  Its first capture (12-07, run 47796510625) logged a ticket for all five
  reference promos from 10 legs on a board with two leans (where the old
  rule could not make a 3-leg ticket). Value: IND −119 / GS −148 / CHI
  −155, +611 boosted, 17.4%, +24.0%.
- **The leans are still graded, and shown as the model's picks**, open,
  with their record. Nothing found makes them pay at the price (below).
  Re-ranking them by price would break invariant 1.
- **Within a game the value search prefers the longer side.** Proportional
  de-vig gives both sides the same `k` (1 / the game's overround), and value
  rises as the chance falls, so tickets drift toward near-even games (NYM
  −109 over WSH −110 on the fixture). The +100 cap still bars underdogs, and
  the de-vig was measured sound across −250…+100.
- **Price edges remain the only bet that needs no boost**, and DraftKings'
  margin makes them rare: 1 in 98 sides through 12-11 (see the survey
  above), settled 0-1. The boost tickets' record is still noise (12-12:
  market rule 10 tickets, 3 cashed, +48.7% against +22.7% stated, range
  −100% to +269%; 15 legs 66.7% against 61.8% priced).

## Searched for a positive-ROI moneyline rule (2026-12-07)

**Searched for a positive-ROI moneyline rule (2026-12-07; owner: "Improve
the ROI. Positive. Figure it out. You have so much data.").** The answer is
no. `python3 -m tools.moneyline_rules --nfl --paths` re-runs all of it in
about five seconds.

- **NFL closing moneylines, 2006-2026.** Three rules from the literature were
  set before looking, trained on 2006-2017 and tested once on 2018-2026 at the
  side's own price (vig in, tie a push, intervals by season-week, overround
  1.02-1.08):

  | rule | test ROI |
  | --- | --- |
  | every side (the vig) | −4.09% |
  | favourites the market rates 75%+ | −1.82% [−6.05, +2.19] |
  | home underdogs | −6.81% |
  | sides the spread prices better than the moneyline | +2.68% [−3.94, +9.49] on 1,065 |

  The spread rule lost in training (−2.16%), split 11 seasons up and 10
  down, and its raw result had rested on prices with impossible overrounds.
- **The store's own price paths** (389 commits, 1,029 games), bet at the
  first capture and judged against the last price's no-vig chance (expected
  ROI):

  | rule | expected ROI |
  | --- | --- |
  | every side | −3.55% |
  | follow a 2+ point move from the open | −4.39% |
  | fade it | −2.97% [−4.42, −0.62] |
  | fade a 4+ point move | −2.49% [−4.64, +1.29] |

- **DraftKings against Pinnacle, 12-03..07:** 174 sides, median −3.9%, and
  1 of 40 inside −250…+100 above Pinnacle's chance (+0.37%).
- **What the page does with it.** The moneyline returns the vig and nothing
  else, so the bets with a positive expected value are the two that need no
  rule:
  - **a boost**: since this change a single straight bet too (Max legs 1,
    `parlay_boost` section 9). A 50% boost on the fixture's NYM −109 is
    +18.5% per $1;
  - **a price edge**: now measured across nine books, with the eight
    surveyed ones logged but not offered.
- **What would change the answer** is information the price does not have
  (none found: `nfl_winprob --audit`), or prices earlier than the first
  capture. The second means more Odds API calls a day: the owner's call, at
  about one credit per sport per extra capture.

## First real ROI (2026-10-29): CFB is negative

**First real ROI (2026-10-29): CFB is negative.** At the price, 94-39 on 133
priced picks: a 70.7% hit rate against the 76.2% the prices needed, **ROI
−10.3%**. It is the first sport past the 30-pick gate, and it is the bettability
story out loud: right more often than not, money still going the wrong way.
MLB's "+11.9% ROI" in the same block is 7 picks of noise. Don't let the sign
fool anyone.
