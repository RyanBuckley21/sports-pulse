# Sports Pulse

Sports picks that show their work: who should win tonight, whether any price is worth betting, and a
public record that grades every answer.

**Live:** <https://ryanbuckley21.github.io/sports-pulse/> (built for a phone; add it to the home screen
and it runs as an app). It opens on Picks, which answers two questions: who should I pick, and what's the
suggested parlay.

A Python pipeline reads free public feeds, writes one `data.json`, and publishes it beside a plain
JavaScript page. There is no server, no database and no AI at runtime. GitHub Actions runs it on a
schedule and commits its own records back to this repository.

**What it can and can't claim.** The picks name a lot of winners. **They have not been shown to beat the
sportsbook's price**, and most days the answer to "should I bet?" is no. From December 22 to 26, 2026, the
first days on record, no single game met the betting rule. Sample boosts did say BET on most of those
days, because the boost itself adds the value. The site keeps the record that would show otherwise.

## What it shows

| Page | What it answers |
| --- | --- |
| **Picks: Winners** (`#/picks`) | Who should I pick? Today's games, the likeliest winner first, each with its odds, one chance and one label. The chance is the market's, the most accurate forecast tested. Tap a game for reasons, starters, prices and our models' own view. **This is the only list that recommends a bet** |
| **Picks: Parlay** (`#/parlay`) | What's the suggested parlay? The ticket of likely winners most likely to win that returns at least 2, 3 or 5 times the stake. An estimate, never called a bet |
| **Picks: Ideas** (`#/ideas`) | Which NBA players keep clearing a number? Players with a game still to come, ordered by how often they cleared it this season, with any number you type counted the same way. One tap puts one on your ticket. Counts of past games: no odds, no chance for tonight and never a recommendation |
| **Parlay: Build your own** (`#/build`) | What would my own NBA ticket pay? Player lines and teams to win, in one game or several, with the total you read off DraftKings: its payout, what a boost adds, whether it fits the offer, and what one more selection has to do to be worth adding. One tap logs a bet you placed, another settles it, and **Bets** shows what came back, what is open and who it rides on. It never says a ticket is worth betting. Kept in your browser, with its own backup file |
| **Boost calculator** (inside Parlay) | What one DraftKings profit boost is worth in dollars, checked against your slip. It describes and never recommends. Its journal stays in your browser |
| **Track record** (`#/record`) | Verified bets, past picks beside what their prices needed, price edges, sample boost tickets and a comparison of models |
| **Games** (`#/games`) | Each game's Signal Score, key facts, price and warnings, such as an injured or unconfirmed quarterback |
| **Who's Hot** (`#/`) | Player leaderboards over recent games. Descriptive, not graded |
| **Players** (`#/players`) | Player profiles from the same day's games. For the NBA, also a search of every player and team, and a page per player: how often he went over or under any threshold you set, with the full regular-season game log. Counts of past games, never a prediction |
| **Teams** (`#/teams`) | Team profiles from the same day's games |

Every page shows when its data was built and turns amber once that is not today, in Eastern time. A league
whose games or leaderboards failed to load is named rather than left out.

### BET, NO BET and UNAVAILABLE

| Word | Means, for a single bet and a boost alike |
| --- | --- |
| **BET** | Every requirement was checked and met |
| **NO BET** | Everything needed was checked, and it failed the betting rule |
| **UNAVAILABLE** | Something needed is missing, out of date, contradictory or unconfirmed. The page prints the reason instead of the word |

**BET needs** a DraftKings price between −250 and +100, confirmed in the last 15 minutes, worth more than
it costs against both Pinnacle and the average of the other books after 2 points come off each one's
chance. Our own model disagreeing with the market is never a reason. A boost counts only with terms typed
that day, and each leg meets the same test.

Prices are compared once a day, at about 5 AM Eastern, and an answer runs out 15 minutes after the oldest
price in it. So for most of the day no game can say BET. Checks at noon and 6 PM are built and switched off.

## Leagues

| League | Leaderboards | Games and picks | Data |
| --- | --- | --- | --- |
| **NFL** | Yes | Moneyline | nflverse files; ESPN for scores and odds |
| **College football** (FBS) | No, by design | Moneyline | cfbfastR schedules, CollegeFootballData, ESPN |
| **NBA** | Yes, per game over a player's last 5 | Moneyline; no team profiles | ESPN |
| **MLB** | Paused 2026-10-25 | Paused | MLB StatsAPI |
| **EPL** | Paused 2026-11-11 | Paused | ESPN |

Two lists in `config.yaml` decide this: `active_sports` (leaderboards) and `active_game_sports` (picks).
A paused league keeps its code, settings and record. The World Cup is archived until 2030. Adding, pausing
and restoring one:
[`docs/leagues.md`](docs/leagues.md).

## How it works

```
config.yaml ─▶ generate_stats.py
                 ├─ fetchers/<sport>.fetch            leaderboards
                 └─ generate_insights.run             each sport on its own: one feed down never takes the others
                      ├─ fetchers/<sport>.build_game_entities
                      ├─ <sport>_signals ─▶ signal_core      Signal Score (never sees a price)
                      ├─ espn_odds, line_shop                prices, for display and filtering
                      └─ prediction_cards, bet_board         Picks and Track record
                 ▼
     output/data.json (the site)   data/insights.games.json (what was said before the games)
                 ▼                                 ▼
     decision_log.py: what the page        signal_report.py: grades yesterday's picks
     recommended, then how it did          into data/signal_report_history.jsonl
```

- **Signal Score** (0 to 100): how strongly the inputs lean to one side. Each input is a home-minus-away
  gap, scaled and weighted. It is a strength rating, **not a probability**, and no price ever feeds it.
- **Win Model** (NFL only): a real probability, refit every week on finished games. It has been right about
  63% of the time, against about 66% for the closing price. Where they disagree, the price has been the
  better guide.
- **Early in a season** a league falls back to points margins, and never mixes them with the full score.
- **The record is written before the games and never rewritten.** A correction is a new row.
- **Days are Eastern**, whatever the clock in the data says.

**Where the Signal Score's numbers come from.** They are not all of one kind:

| Kind | Which |
| --- | --- |
| Measured on completed seasons, with the derivation in `config.yaml` | Weights and scales for the NFL, college football, the EPL and the NBA, and home-field shifts where one is used |
| Judgment, informed by a measurement | The score a pick has to reach, which overlapping inputs are left out, the price caps, and MLB's weights (a judged split multiplied by measured reliability) |
| Not validated | The 0.30 taken off when an NFL starter is out, and MLB's scales and basic lean bars |

## What kind of number is it?

One standard everywhere (`evidence.py`). The page labels every result with one of these. Three things get
called a bet, and only the first is ever in the verified record: a **single game** Picks recommended; a
**sample boost**, a typical promotion nobody was actually offered, which is hypothetical even when it says
BET; and **your own wagers**, which stay private and are in no figure here.

| Label | What it is |
| --- | --- |
| **Verified** | A single-game bet Picks recommended, at a price two other sources backed within 15 minutes and still good when the page went up |
| **Hypothetical** | What one unit on each would have returned at a price nobody confirmed could be had |
| **Forecast accuracy** | How often a forecast was right. The Win Model's history is a replay of past seasons |
| **Against the market** | Wins beside what the prices needed |
| **Estimate** | What today's price is worth if a chance is right. Not a result |

## What has been measured

Dated figures, all hypothetical or forecasts. The full record is in [`docs/history/`](docs/history/README.md).

- **No model pick is offered as a bet.** By December 7, 2026 one unit on each at the listed price would have
  lost in every active league: NFL 39-25, −13.7%; college 186-67, −7.4%; NBA 61-29, −10.7%. Against the
  market's own chance they won 2.9 points less often than priced (413 picks, 95% range −6.5 to +0.5).
- **The NFL Signal Score's picks showed no edge over the closing price**: they won 0.01 points more often
  than it implied (1,245 picks, 2015 to 2025, 95% range −2.5 to +2.4). That doesn't rule out a small edge
  either way, and it doesn't say whether our models add anything once the price is known.
- **The NBA lean was right 77.9% of the time** on a season held back for the test, against 61.5% for always
  taking the home team in those games. Those are heavy favorites, and whether they beat their price is not
  known. The lean does not know who is resting tonight.
- **No simple moneyline rule beat the sportsbook's cut** in a search of 2006 to 2026.
- **A profit boost can be worth more than its stake.** That value comes from the boost, not from the picks,
  and it is still arithmetic: too few sample tickets have finished to judge.
- **Whether our models add anything to the price is under test**: a [frozen forward test](CLAUDE.md#protected-experiments-and-records)
  and a [fixed plan](docs/incremental-value-plan.md). The plan's main question is due about March 2028.
  Whether the price moves toward a newer NBA player model is [a separate study](docs/nba-movement-plan.md),
  read once from May 2027.

## Running it

Python 3.11 and `python3 -m pip install -r requirements.txt` (`requests` and `PyYAML`).

```bash
python3 signal_report.py --sport nba --date YYYY-MM-DD --no-record    # read-only look at one date's grades
python3 line_shop.py --report              # logged price edges, and what eight other books offered
python3 boost_log.py --report              # sample boost tickets against what their prices implied
python3 price_study.py --report            # what the later price checks added (switched off so far)
python3 -m tools.price_availability        # what fresher prices would cost and find, from our own records
python3 roi_lab.py                         # offline replay of model decisions
python3 -m tools.roi_dashboard             # rebuild the model comparison
python3 -m tools.moneyline_rules --nfl --paths    # re-run the moneyline search (fetches nflverse)
python3 workflow_clock.py --list           # which workflows run when
```

**Build the data** (live fetch → `output/data.json`). ⚠️ `generate_stats.py` **rewrites committed files** in
`data/`, which the scheduled jobs own, so run it in a new scratch copy. Each step runs only if the one
before it worked:

```bash
scratch=$(mktemp -d) \
  && git worktree add --detach "$scratch/sports-pulse" \
  && (cd "$scratch/sports-pulse" && python3 generate_stats.py) \
  && echo "Built in $scratch/sports-pulse"
```

The copy starts from your last commit, without uncommitted edits, and stays there so you can preview it.
To remove it later, find its exact path with `git worktree list` and use `git worktree remove <path>`. Git
refuses while the copy holds generated changes. Add `--force` only once you have checked that the path is
this scratch copy and that you need nothing in it.

If it did run in your own checkout, look at `git status` and `git diff` first, and restore only the files
you are sure that run changed. A blanket restore of `data/` also throws away work that was there before.

| Variable | Effect |
| --- | --- |
| `CFBD_API_KEY` | College football statistics. Free tier: 1,000 calls a month; the pipeline stops itself at 700 |
| `CFB_ALLOW_CFBD=1` | Allows those calls. Only the daily job and the manual backtest set it. Leave it unset locally |
| `ODDS_API_KEY` | Other sportsbooks' prices. Free tier: 500 credits a month, 150 of them always held back |
| `SP_SKIP_INSIGHTS=1` | One of three layers that keep AI calls out of the pipeline |

Without the keys the site still builds: college football runs on saved data or ESPN, and Picks has no other
sportsbook to check DraftKings against.

**Preview the site**, from the scratch copy (`cd "$scratch/sports-pulse"`) or wherever `output/data.json` is

```bash
mkdir -p site && cp web/*.html web/*.css web/*.js site/ && cp -r web/insights assets site/ \
  && cp output/data.json site/data.json && (cd site && python3 -m http.server 8000)
```

**Tests** are offline: `python3 -m tools.verify.test_<name>`, and `node tools/verify/run.js` for the page. See
[`tools/verify/README.md`](tools/verify/README.md).

## Automation

Times are UTC. Each file's header gives the measured reason for its schedule.

| Workflow | When | What it does |
| --- | --- | --- |
| `clock.yml` | Always | Starts the scheduled workflows on time, because GitHub's own scheduler runs hours late. To stop it, disable the workflow |
| `daily-stats-and-grade.yml` | 10:00, 12:00, 13:40, 15:40 | Grades yesterday first, then rebuilds, logs sample boosts, buys other books' prices once a day and starts the deploy. Does nothing from midnight to 4 AM Eastern, when late games are unfinished |
| `deploy-pages.yml` | 14:00, after each daily run, on push to `main` | Builds and publishes the site, and raises the missed-day alarms |
| `record-picks.yml` | After each deploy, and 10:25, 12:25, 14:10, 16:05 | Writes down what the published Picks page said, settles finished games, writes the weekly and monthly reports |
| `capture-nba-prices.yml` | Hourly, 13:20 to 04:20, and 09:20 | Saves NBA prices before they vanish at tip, and last night's box scores |
| `refit-nfl-winprob.yml` | Tuesday and Wednesday, 11:37 | Refits the NFL Win Model. Refuses a fit whose log loss doesn't clearly beat giving every home team the home-win rate of the training seasons, or that has fewer games than before. It doesn't compare it with last week's |
| `forward-test.yml` | 13:05, 17:00, 20:10, 21:35, 00:10 | Writes the frozen models' predictions to their own branch. Nothing on the site reads it |
| `check-prices.yml`, `check-prices-now.yml`, `follow-bets.yml` | Noon and 6 PM Eastern, or by hand | **Switched off.** Later price checks for a 30-day study (`price-check.yml` does the work) |
| `record-watch.yml` | 11:20, GitHub's scheduler only (hours late is fine) | Checks, game by game, that the last two days' forward-test predictions, first Picks page and morning prices were written down. Red when one is missing or it can't tell. Reads only |
| `tests.yml` | Pull requests, push to `main` | Every test suite |
| `cfb-backtest.yml`, `check-nba-builder.yml`, `fetch-logos.yml`, `capture-training-data.yml` | By hand | College refit, a read-only NBA check, team logos, MLB training data (paused with MLB) |

## Where things are

| Path | What is there |
| --- | --- |
| `generate_stats.py`, `generate_insights.py` | The pipeline's entry point, and the games, teams and store |
| `fetchers/`, `espn_dates.py`, `espn_odds.py`, `slate_clock.py`, `team_meta.py` | Feeds, dates, prices from ESPN, team names and colors |
| `signal_core.py`, `*_signals.py`, `betting_signals.py`, `nfl_winprob.py` | Signal Scores (`betting_signals.py` is MLB's) and the NFL Win Model |
| `signal_report.py`, `*_grading.py`, `*_backtest.py` | Grading, the ledger and the measurements behind the weights |
| `prediction_cards.py`, `bet_board.py`, `parlay_boost.py`, `boost_log.py`, `evidence.py` | Picks, Track record, boosts and the labels |
| `nba_player_logs.py` | NBA game logs for the player pages, from public box scores. Nothing else reads them |
| `nfl_player_logs.py` | NFL game logs for the NFL half of Ideas, from five public nflverse files (CC BY 4.0). Nothing else reads them. **Switched off until Ryan approves its release** |
| `line_shop.py`, `price_checks.py`, `price_study.py`, `closing_prices.py`, `nba_price_capture.py` | Buying, checking and storing prices |
| `decision_log.py`, `learning_report.py`, `learning/`, `reports/` | What was recommended, how it did, and rules on trial |
| `roi_lab.py`, `*_challenger.py`, `tools/` | Offline replays, challengers and one-off studies |
| `web/` | The page: `index.html`, `shell.js`, `app.js` (Who's Hot), `insights/` (everything else) |
| `data/` | Stores, append-only records and prices. The scheduled jobs own it |

## Documentation

- [`CLAUDE.md`](CLAUDE.md): the working agreement for anyone changing this repository, AI or not. [`AGENTS.md`](AGENTS.md) points to it
- [`docs/backlog.md`](docs/backlog.md): open work and known limits
- [`docs/history/`](docs/history/README.md): past measurements, incidents and failed ideas. An archive, not instructions
- [`docs/leagues.md`](docs/leagues.md): adding, pausing and restoring a league, and the yearly EPL club update
- [`learning/README.md`](learning/README.md): how a change to a pick or a bet earns its way in
- [`docs/incremental-value-plan.md`](docs/incremental-value-plan.md): the fixed plan for whether our models add to the price
- [`docs/nba-movement-plan.md`](docs/nba-movement-plan.md): the fixed plan for whether the price moves toward the NBA player model
- [`docs/roi.md`](docs/roi.md) and [`SPORTS_PULSE_REVIEW.md`](SPORTS_PULSE_REVIEW.md): model comparisons, all simulated
- [`docs/price-availability.md`](docs/price-availability.md) and [`docs/odds-data-storage.md`](docs/odds-data-storage.md): what fresher prices would cost, and whether the price log may be public
- [`docs/wagers.md`](docs/wagers.md): the private wager journal, kept on your own machine
- [`web/insights/README.md`](web/insights/README.md): how the Insights pages are put together
- [`docs/sports-pulse-schema.md`](docs/sports-pulse-schema.md), [`docs/mlb-api-field-map.md`](docs/mlb-api-field-map.md), [`docs/mlb-availability-field-map.md`](docs/mlb-availability-field-map.md), [`docs/mlb-training-data-phase-1-plan.md`](docs/mlb-training-data-phase-1-plan.md): the original MLB data design
- [`docs/dev-notes.md`](docs/dev-notes.md): a process lesson from July 2026
