# Sports Pulse model comparison

> **Every return on this page is hypothetical** (added 2026-12-22; the figures are as
> first written). They are simulations at a price that was listed, which nobody
> confirmed could be had, and nobody was told to make these bets. `evidence.py` has
> the standard. A better row here is a place to look and not evidence: the rules were
> compared on results already known.

This study starts at Git revision `8320a67` with results through December 19, 2026. The production Signal Scores and thresholds stay in place. The Bets tab (the Track record page since 2026-12-24) orders the existing picks by score, with the old price-band history shown only for context. The new models run in parallel. None places wagers.

## Read the results

One simulated unit per qualifying pick at that arm's price. A miss loses a unit and a push returns the stake. Drawdown is the largest fall from a previous end-of-day high. Historical model and pricing experiments have different dates and eligibility rules. Compare within a row. The compiled results are in [replays](replays/).

| Experiment | Existing rule | Alternative | Difference in units |
|---|---|---|---:|
| CFB first game-day quote | 145/202, −6.03% | Schedule adjustment 155/201, −0.81% | +10.56 |
| CFB first game-day quote | 145/202, −6.03% | Both agree 80/99, −0.64% | +11.54 |
| NFL closing prices, 2021–25 | 316/491, −7.68% | Backup proxy 308/476, −7.58% | +1.62 |
| NFL 2026 pregame prices | 37/61, −13.26% | Skip adverse moves 29/43, −3.79% | +6.46 |
| NBA 15-minute cutoff | 58/90, −9.23% | Gradual blend 49/75, −11.76% | −0.52 |
| MLB archived moneylines | 27/37, +20.81% | Complete pitching and OPS data 19/25, +23.28% | −1.88 |
| Boosts on matched promotions | 11/60, +33.24% | Pinnacle reference 13/60, +50.54% | +10.38 |

### College football

The 2023–25 file stores historical predictions. The existing archived picks won 679 of 877 regular-season games. The new opponent-adjusted scoring margins won 608 of 745. Those games have no archived prices. Ratings use earlier FBS regular-season weeks with at least three games, four games of shrinkage toward zero, capped margins, an adjustment for venue, and no bowl picks. The current production PPA model already adjusts for opposition. The challenger tests a separate margin signal.

A first look limited to regular-season games already selected and priced by the grader showed +0.69% on 104 challenger picks versus −6.36% on 212 current picks. That restricted sample omits many games the challenger could select. The broader 580-game test above uses the first fresh game-day quote found in the Git history for each game, before kickoff. The last same-day quote gave −6.07% for the archived signal versus −0.66% for the challenger. The first-quote change in ROI was +5.22 percentage points with an exploratory 95% paired week bootstrap of +0.63 to +9.95 points. This measures improvement relative to the baseline. The challenger still lost money. The archived models are the ones then in use, including any changes during the season.

### NFL

The closing-line replay rebuilds the current score from [nflverse schedules](https://github.com/nflverse/nfldata) and [historical team stats and injury reports](https://github.com/nflverse/nflverse-data). The backup proxy uses the most recent available different starter from earlier weeks and shrinks his team's prior margins toward a four-point penalty. It passes if there is no proxy. Skipping QB flags returned −7.63%, adjusting EPA for opponents −8.23%, and counting line and defensive absences −7.92%. The backup model's paired week interval for ROI change was −1.19 to +1.30 points. Historical injury files can include later revisions. This replay does not know confirmed starter announcements. Closing lines are benchmarks, with no assurance of a fill.

The 2026 movement study uses the last fresh same-day snapshot at least 30 minutes before kickoff. It compares proportional no-vig probabilities with the first archived quote. The 18 picks that moved against the selection by at least two percentage points lost 6.46 units. This is a small descriptive result, with no attribution to specific news events.

### NBA

The [ESPN summary archive](../data/nba_replay_2027.json) covers 414 completed, counted games. The replay joins 230 to a DraftKings quote change recorded after 8 am Eastern and by the cutoff. The feed stores changes, so the last recorded price could be stale. A withdrawn or incomplete pair is excluded. The unpriced 2025–26 check covers 1,230 games. The current rule won 417/535 and the rest/travel rule won 385/473. At the newer priced 15-minute cutoff, all six challengers underperformed, and all paired intervals included zero. The result persisted at 60 minutes.

Blend uses ten prior games of weight. Schedule adjusts for opponents and venue. Rest/travel adds a back-to-back penalty and a venue-change proxy. Net adds estimated possessions. Garbage freezes late runaway leads. Paint adds a matchup term based on paint scoring and defense. All use previous days only. These choices were exploratory. No thresholds were promoted. See [NBA implementation](../nba_challenger.py).

### Baseball and promotions

MLB remains paused. The test evaluates only the moneyline market at the existing threshold. The feature archive spans several schema versions. 886 games had pregame features and results, with 248/425 correct on the baseline and 211/352 with complete starter ERA, bullpen ERA, OPS and no scratched starter flag. Just 84 had matched pregame prices. Complete data raised the observed ROI but lost 1.88 units relative to keeping all 37 baseline bets. The 95% interval for ROI change ran from −12.73 to +26.67 points. Removing either the bullpen or starter input reduced historical returns.

[MLB public schedule](https://statsapi.mlb.com/api/v1/schedule?sportId=1&date=2026-09-25&hydrate=linescore) and daily byDateRange pitching records provided the extra checks in data/mlb_replay_2026.json. Across all 84 games with prices the workload filter passed on teams whose relievers had thrown at least 180 pitches over the previous three calendar days. It kept 21 picks, won 17 and returned +35.64%, but earned 7.48 units versus 7.70 for all 37. That difference in ROI has a paired interval from −7.72 to +39.69 percentage points. Daily pitching counts exclude pitchers who also started that day. Off days contribute zero. The park filter passed on venues averaging more than 10 runs after shrinking toward nine runs with 20 games of prior weight. Only results logged before feature capture were used. It kept 34 picks for +22.23%.

The first-five moneyline scored 167 wins, 113 losses and 52 ties across 332 observations. No separate first-five prices were available. Requiring the first-five prediction to agree with the full-game side yielded 20/27 and +20.78% at the full-game odds.

The matched boost comparison is separate from the previously logged 49 distinct market tickets. Each strategy gets at most one ticket per reference promotion per date, with 75 offers on 15 dates. The reference strategy changed 38 of 60 settled tickets. Without boosts the same two sets returned −5.06% and +7.58%. The boosted difference's date interval was −198.51 to +216.92 points. Tickets share games and offers may be unavailable. The null simulator now draws one outcome per game so opponents cannot both win. The [private journal](wagers.md) records actual accepted tickets and stake-weighted returns separately.

### Decision engine and execution

The ledger contains 390 cap-eligible priced picks across the active sports, 265 wins and −33.19 units. A ridge logistic adjustment to the sportsbook's no-vig log odds uses score and price, fit separately by sport. It requires at least 40 previous regular-season grades and a 3% estimated-return buffer. Both are research defaults. Training is locked before the earlier of the quote and midnight UTC of the listed game date. This uses revised ledger rows with pre-cutoff grading timestamps. Across 274 eligible observations after warmup, adjusted log loss was 0.5733 versus 0.5756 for market alone. Only MOST −118 (loss) and USU −185 (win) passed the historical model filter. Combined result −0.46 units on two picks.

Live paper selection also requires an in-band Pinnacle reference supporting the exact DraftKings quote. The matched archive had 47 comparisons across 24 games and zero selections. Every model estimate was below the buffer, even granting regular-season eligibility. The zero-stake ROI is undefined. A different exercise, choosing the first positive reference comparison per game, found three DraftKings candidates and 16 in the survey. Only four surveyed picks had results. For those four, shopping improved −14.75% to −12.12%. The board still offers only configured books.

The workflow logs pregame decisions and passes in data/paper_decisions.jsonl after price capture. A selected entry freezes once per version and game. All displayed comparisons expire 15 minutes after the oldest input or at game start, whichever is earlier. The ESPN pair must exactly match the DraftKings snapshot. No additional paid calls are made. With daily book snapshots, empty boards are expected. The forward record resolves against the ledger or captured game results and retains the entry price. Last-quote CLV uses entry decimal odds times the later pregame fair probability minus one. Missing outcomes stay pending. Separate sport variants use the first fresh game-day pair on observed games with outcomes. Compare feature coverage before drawing conclusions.

### Missing inputs

Optional data/pregame_context.jsonl rows use sport, id, home, away, source, and an ISO captured_at with offset. The paper log records warnings for unconfirmed QBs, starter changes, wind exposure on pass-heavy teams, transfer absences, low returning production and opt-outs. See [field names](../context_signals.py). NBA accepts data/nba_lineups.json as an array of timestamped event reports with id, home, away, source, captured_at, home_delta and away_delta in projected points. Both feeds default to absent. Do not put private data in the public repository.

Historical pregame weather, player availability impacts, transfer and opt-out reports, confirmed lineups, and news timestamps were unavailable. The optional checks have no historical ROI evidence. MLB weather modeling, lineup strength and a priced first-five comparison remain untested and outside the live workflow. No decisions are inferred from postgame starting lineups. These are exploratory replays of existing data with multiple alternatives, without an untouched confirmation period. Freeze rules and evaluate on new fixtures before adoption.

## Reproduce

Use Python 3.11 with requirements.txt and full Git history. The site build needs only the committed results and logs. Replaying NFL and CFB from an empty cache fetches public CSVs. External files may change. To reproduce the historical window use the source data at 8320a67. The Git history tools use HEAD.

```sh
python3 roi_lab.py
python3 -m tools.roi_dashboard
python3 line_shop.py --replay
python3 -m tools.paired_replay
python3 -m tools.boost_replay
python3 -m tools.nfl_replay /tmp/nfl-cache
python3 -m tools.cfb_replay /tmp/cfb-cache
python3 -m tools.archive_quotes > /tmp/prices.jsonl
# Optional remote refresh of the committed MLB file via python3 -m tools.mlb_archive
python3 -m tools.entry_replay /tmp/prices.jsonl /tmp/cfb-cache
python3 -m tools.nfl_movement /tmp/prices.jsonl /tmp/nfl-cache/games.csv
python3 -m tools.nba_shadow_report --through 2026-12-19 --details /tmp/nba-details.jsonl
python3 -m tools.pick_changes /tmp/prices.jsonl /tmp/cfb-cache /tmp/nfl-cache /tmp/nba-details.jsonl data/nba_replay_2027.json output/pick_changes.csv
python3 -m tools.verify.test_roi_lab
```

Open output/sports-pulse.html locally. On Pages the same comparison is under Model comparison on the Track record page. The static experiment summaries stay fixed until deliberately rebuilt. The ledger, first-entry survey and paper record refresh with each site build. The pick changes CSV shows one row per changed game and variant. Do not sum across variants.

## Forward tracking

Track record → Model comparison lists each active league after its first regular-season games settle. The first fresh same-day quote is shared by the current model and its challengers. Each model can pass. Counts cover eligible graded selections, so compare volume alongside ROI. Games with no production lean get their own scoreboard lookup via data/paper_results.jsonl. Boosts use the first available matched same-day pairs on each date and freeze all approaches together in data/paper_promos.jsonl. Void or unresolved tickets are excluded. MLB stays inactive and CFB waits out bowl season.
