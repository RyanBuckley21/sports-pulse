# Sports Pulse | Pick quality and ROI review

> **Every return on this page is hypothetical** (added 2026-12-22; the figures are as
> first written). They are simulations at a price that was listed, which nobody
> confirmed could be had, and nobody was told to make these bets. `evidence.py` has
> the standard. A better row here is a place to look and not evidence: the rules were
> compared on results already known.

[GitHub snapshot 8320a67](https://github.com/RyanBuckley21/sports-pulse/tree/8320a67) · December 20, 2026 · graded through December 19

## What Sports Pulse is doing

The project has three distinct jobs. Who’s Hot describes player production. Games uses a deterministic Signal Score to pick a side and explain team form. Bets asks whether a price or a promotion is attractive. The distinction matters because a team can be the correct favorite at a poor price. Pulse measures how notable a performance is. Signal Score measures conviction. Neither is a calibrated win probability.

GitHub Actions collects feeds, builds the static site and retains game state for grading. The grader writes an append-only ledger. NFL, college football and NBA are the active moneyline products. MLB and EPL are paused and their older markets are excluded here. NFL also has a refitted probability model. The Bets page combines model leans, a separate comparison with Pinnacle and a ticket builder that now draws from both sides of priced games. A gain in one product says little about the others.

## Reconstructed returns

One unit per priced, settled pick using the latest pick-bearing run per sport and date. The price caps are today's rules applied retrospectively. The grading price can differ from an earlier screen quote. These are simulated returns, with no personal account history.

| Sample | Wins / picks | Net units | ROI | Approx. 95% date bootstrap |
|---|---:|---:|---:|---:|
| All active leans including postseason | 323 / 461 | −41.42 | −8.99% | −13.97 to −4.18% |
| Within current caps | 265 / 390 | −33.19 | −8.51% | −14.14 to −3.16% |
| NFL within cap | 46 / 76 | −11.28 | −14.84% | −30.49 to +0.44% |
| CFB within cap | 155 / 216 | −13.55 | −6.27% | −12.42 to −0.37% |
| NBA within cap | 64 / 98 | −8.36 | −8.53% | −20.26 to +4.19% |

Of the 390 picks, 366 were favorites. Normalizing both sides' implied probabilities to sum to one gives 273.64 expected wins. At those probabilities the offered prices alone imply −4.04% average return, about −15.76 units. The remaining difference from −33.19 units could reflect model error, randomness or a biased probability benchmark. CFB illustrates the problem best. The market expected 155.11 wins and the picks delivered 155, yet the payout mix lost 13.55 units.

### How the board's filters did

The board uses regular season games, so the denominator changes to 457. These are overlapping diagnostics, not strategies selected on untouched data.

| Regular season filter | Wins / picks | ROI |
|---|---:|---:|
| Straight list, longer than −200 | 50 / 103 | −15.75% |
| User's singles range, −150 or better | 22 / 59 | −27.06% |
| Parlay pieces, −200 or shorter, graded individually | 270 / 354 | −7.10% |
| Signal Score 90+ | 58 / 73 | −2.37% |
| Positive historical gap, prior-date approximation | 40 / 46 | +2.24% |

The last row is worth tracking prospectively. All 46 were CFB, spanning only 15 dates, with a date bootstrap of −9.36% to +12.73%. It uses prior game dates and final ledger prices. Late corrections and publication timing mean this cannot establish what was visible on the day.

## Implementation priorities

### 1. Make the displayed price auditable

[Shop attachment](https://github.com/RyanBuckley21/sports-pulse/blob/8320a67/line_shop.py#L378-L418) and [card rendering](https://github.com/RyanBuckley21/sports-pulse/blob/8320a67/web/insights/bets.js#L319-L345) can pair a later ESPN DraftKings price with an earlier comparison. [GS at MIL](https://github.com/RyanBuckley21/sports-pulse/blob/8320a67/data/insights.games.json#L2307-L2345) displayed −188 while the [comparison](https://github.com/RyanBuckley21/sports-pulse/blob/8320a67/data/line_prices.jsonl#L806) used −215. Holding the earlier reference probability fixed changes estimated return from −5.86% to −1.57%. The latter is a sensitivity calculation, not a fresh quote.

* Store both books, both sides, book update times, capture time, game, selection, model version and expiry as one immutable observation. Hide the estimate when prices differ or either feed goes stale. Show the exact comparison odds and minimum acceptable price. Test stale, missing, moved and suspended quotes.
* Reserve API credits to refresh candidate pairs before publication. The snapshot has only four positive DraftKings observations across three games, each below 1%. Track whether the quote survives refresh. Count one qualifying entry per game per strategy. Keep repeats as quote history.
* Log recommendations separately from accepted tickets. Preserve the stake, accepted price, promotion eligibility, cap, actual settlement, voids and payout. Report simulated and realized ROI separately. Measure closing value as original decimal odds times final pregame no-vig probability minus one. Label the last available observation and its age if a true close is unavailable.

### 2. Change how picks earn a recommendation

[Board records](https://github.com/RyanBuckley21/sports-pulse/blob/8320a67/bet_board.py#L111-L125) group prices in ten-point bands. [Sorting](https://github.com/RyanBuckley21/sports-pulse/blob/8320a67/bet_board.py#L258-L304) subtracts today's exact break-even probability from the band hit rate after 30 picks. A band winning 78% creates a green +7 points for a game needing 71% even if the old picks averaged 78% fair probability. A one-tick change across a boundary can also change the rank sharply.

Keep the historical record as context. Start the decision forecast at the same-time no-vig reference. Fit a small regularized adjustment to its log odds using only features available then. Shrink adjustments toward zero for sparse groups. Require a forecast that beats the offered break-even probability after an allowance for quote movement and estimation error. Derive that allowance on earlier data and freeze it before testing. Show a pass when no quote qualifies. Keep all raw picks visible and graded.

### 3. Test better prices on exactly the same opportunities

On the first snapshot per game containing DraftKings, Pinnacle and a survey book, 104 sides met the current reference band. FanDuel improved 54 prices. Taking the better of the two moved mean reference-implied EV from −3.74% to −2.85%. The best across all surveyed books improved 85 prices and reached −2.25%. These are idealized comparisons across eligible sides, independent of the model. They assume simultaneous access and do not measure realized returns. Keep unavailable books in research mode. Compare any extra source on matched quotes after latency and availability checks.

### 4. Run sport-specific challengers in shadow mode

* **NFL** — [3,091 walk-forward priced games](https://github.com/RyanBuckley21/sports-pulse/blob/8320a67/data/nfl_winprob.json#L40-L91) gave a paired model log loss disadvantage of 0.0345 versus the market average of 0.6119 for closing prices, where lower is better. [Earlier stacking](https://github.com/RyanBuckley21/sports-pulse/blob/8320a67/nfl_winprob.py#L37-L49) yielded no reliable gain. Test timestamped starter changes and replacement quality against the current [QB-out override](https://github.com/RyanBuckley21/sports-pulse/blob/8320a67/nfl_signals.py#L203-L225). Avoid historical injury labels learned after kickoff.
* **NBA** — Replace the [five-game switch](https://github.com/RyanBuckley21/sports-pulse/blob/8320a67/nba_signals.py#L63-L66) in a challenger with gradual shrinkage toward the preseason prior. Test opponent-adjusted possession margin, then lineup availability as a separate experiment. Compare the same games at the same lead time.
* **CFB** — Test schedule-adjusted margin with shrinkage for sparse schedules. Separate bowls and neutral sites. Existing [opponent adjustment research](https://github.com/RyanBuckley21/sports-pulse/blob/8320a67/cfb_opponent_backtest.py) should be the starting point. Require incremental value against prices before changing weights.
* **Inactive leagues** — Require date-correct, two-sided historical odds and a frozen replay before restoring anything to the actionable board.

### 5. Audit promotions independently

The [ticket log](https://github.com/RyanBuckley21/sports-pulse/blob/8320a67/boost_log.py#L315-L336) deduplicates by slate and leg set, keeping the first promotion. Lean-based tickets returned −42.33% on 122 settled tickets. Market-based tickets returned +66.02% on 49 tickets over ten settled slate dates. December 12 and 15 supplied 32.09 of 32.35 profit units. The date bootstrap spans roughly −17% to +164%. The pools ran at different times and reference promos may not have been available. Compare both algorithms on the same future offers and log one actual decision per available token, including passes.

[Simulation](https://github.com/RyanBuckley21/sports-pulse/blob/8320a67/boost_log.py#L393-L406) keys draws by side. Opposite sides appear in settled tickets for NBA games 401910091, 401910110 and 401910139. Draw one outcome per game, including applicable void rules, and apply it to every ticket. Add a test that opposing legs cannot both win. This changes uncertainty estimates, not settled profit.

## Decision rule for the next release

Freeze a baseline, one candidate per sport, the decision time and eligibility rules before collecting the next evaluation window. Capture every game, including passes. Train chronologically and reserve an untouched final block. Compare probability calibration, paired log loss versus the same-time market, closing value, flat ROI, total units, drawdown and selection rate. Report by sport and overall. Cluster football by week and NBA by slate, keeping shared games together. Avoid repeatedly peeking and changing thresholds. If there is insufficient evidence after the test window, continue shadow grading. A system that passes every game has zero exposure and undefined ROI.

## Reproduction

Run `python3 pulse_audit.py /path/to/sports-pulse` at the linked revision. The companion script uses the Python standard library and reads three committed JSONL logs. Intervals use 4,000 whole-date resamples with seed 17. Dates can still share teams, games and changing model versions. Intervals are descriptive and omit strategy selection effects. The review covered source and saved observations, without live sportsbook access, private statements or a fresh external feed rebuild.
