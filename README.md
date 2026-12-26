# Sports Pulse

A static, multi-sport "who's hot" dashboard with deterministic per-game betting
signals, and a ledger that grades every one of them in public.

**Live:** <https://ryanbuckley21.github.io/sports-pulse/> (GitHub Pages, installable
to the iOS home screen as a standalone app titled "Who's Hot"). It opens on Picks,
which answers two questions: who should I pick, and what's the suggested parlay.

The whole thing is a Python pipeline that pulls from free public feeds, all but two
of them keyless (free-tier keys for college football's statistics and for other
sportsbooks' prices), writes a single `data.json`, and ships
it next to a vanilla-JS single-page app. It has no backend and no database, and it
makes no AI calls at runtime. GitHub Actions runs everything on a schedule and
commits its own state back to the repo.

---

## What it shows

| Tab | What it is | Source in `data.json` |
| --- | --- | --- |
| **Picks: Winners** (`#/picks`, where the app opens) | **Who should I pick?** Today's games still to come, the likeliest winner first: the club, its odds, one chance, and one label. Other days and one league are a tap away. The chance is the market's (the average of the other books while DraftKings has not moved since they were compared, DraftKings' own otherwise), the most accurate forecast tested and the one the prediction record grades. The label is **BET**, **No bet**, or the plain reason there is no answer. A tap opens a game: reasons for and against, who is playing, the price and what it needs, the bet check, our models, their record, and how fresh each number is. A model that picks the other club says so on the row, and **Our models' picks** lists all of them: the **Win Model**'s chance for the NFL, the **Signal Score** out of 100 for the NBA and college, never as a chance. **This is the only list that recommends a bet.** | `insights.picks` |
| **Picks: Parlay** (`#/parlay`) | **What's the suggested parlay?** Of the day's likely winners, one a game, the ticket most likely to win that pays back at least 2× the stake, with 3× and 5× beside it. The stake is counted in that. It shows each team's odds and chance, the parlay odds, the chance, the payout, and the expected loss in dollars, which is DraftKings' cut. When too few games are left it names none. **Change teams** builds your own; **Add a boost** puts a DraftKings offer on it. It is an estimate at the odds shown, never green and never called a bet. With a boost, a separate box gives the verified answer, which has its own test. It says whether it is about this parlay or a different one, and when its odds were checked; type a different price for one of its games and it is no longer a verified bet. | `insights.picks` |
| **Boost calculator** (inside Parlay; a link to `#/offer` followed in the app opens it there, and a bookmark opens Picks, like every address) | Works out one DraftKings profit boost in dollars: your stake, the offer's stake limit and winnings caps, odds before and with the boost, break-even, expected profit, and the same with 2 points off every leg. It names the most valuable of the tickets it checked (up to two legs over the fewest allowed, and it says so), sets a simpler one beside it, and checks the stake, odds and payout on your slip: figures typed for another ticket are cleared, a ticket the offer will not take gets no boosted value, and a payout past what the offer can pay, rounding aside, is refused. It gives a chance only when both sides of every game have a price under 15 minutes old, and says whether that chance is independent or DraftKings' own. **It describes and never recommends.** Every offer worked out is saved in a private journal kept only in your browser, with export and restore. The journal counts the first finished comparison of each offer (prices you type are a preview until you tap Done entering prices), and your own bets only with the amounts off your slip. A restore never deletes or changes a bet saved in the browser; it says where the file disagreed. | `insights.bets.legs` |
| **Track record** (`#/record`, linked from both) | Verified bets so far (none yet), the Signal Score's picks for the games ahead with their record at similar prices, live price edges and dated snapshots, the reference boost tickets, a comparison of models, and what every word on the site means. It repeats Picks' label for every side and gives no answer of its own. | `insights.bets` |
| **Games** (`#/games`) | Today's slate per league: a 0–100 **Pulse** ("how notable"), key signals, and **Signal Scores**, which give a 0–100 conviction toward a named side for each market. The strongest market that clears the bar is the game's **standout** (the pick). Where a price exists it shows the price, break-even, spread and line movement as labelled rows. Cards warn in amber about things the score can't act on: an NFL starting QB on the injury report short of an official Out ("did not practice", "Questionable"), and a CFB lean resting on three or fewer games per team ("Early read": opponent adjustment doesn't measurably help that early). Both are display only and never move the score. An NFL starter who is ruled out does move it, for as long as he is out and the season's numbers are still mostly his: on the injury report, on injured reserve, or ruled out last week with no new status yet. The card names him and says which. Its starters line prints how far each name can be trusted: "Projected starters", "Starter TBD" when the starter is out and nobody is known to replace him, or "Starter unverified" when the sources disagree or one could not be read. An unverified game shows what disagrees and how old each source is, is marked "Reduced reliability" with the model's answer both ways, and is held back from every bet list until it is settled. A source that answers with nothing (a 404, an empty file, one that stops short) counts as unread, never as "nobody is hurt"; with the team statistics gone every NFL game is held. | `insights.games` |
| **Who's Hot** (`#/`) | Player leaderboards ranked by raw production over a rolling window (last 10 G, last 20 G, active streaks, …). Descriptive only: no weights and nothing graded. | `sports.<sport>.categories` |
| **Players** (`#/players`) | Top players by Pulse, with signals and matchup angles. | `insights.players` |
| **Teams** (`#/teams`) | Team Pulse profiles built from the same slate. | `insights.teams` |

**Checking prices later in the day (built, switched off).** Prices are compared with other
books once a day, at 5 AM ET. `line_shop.extra_checks.active: true` in `config.yaml` adds
noon and 6 PM ET for 30 days, and a **Check prices now** link on Picks. The link opens
GitHub, where only the repository's owner can start the check: tap **Run workflow**, then
reload Picks in about 3 minutes. The button stops 20 minutes before a scheduled check, which
comes first. The third bet that 5 AM did not show puts a link to the owner's review on Picks the
same hour. No key is on the page. The study's plan, fixed before the
first check, is `learning/price_checks.json`; its reports go to `reports/price-checks/`.
**Everything stops by itself after the 30 days**, the button too, even with `active` left on.

**What earns BET on Picks.** A DraftKings price between −250 and +100,
confirmed in the last 15 minutes, worth more than it costs against both
Pinnacle and the average of the other books after 2 points come off each one's
chance. The 2 points are a margin for error in the market's own number: on past
games at closing prices it ran 0.3 to 0.7 points high for sides in that range, which
could be chance, and 2.0 is the worst end of the three leagues' 95% intervals. Our
model disagreeing with the market is never a reason: where the NFL model stood
5 or more points above it, it said 64% and won 48% (930 games). A boost counts only
with terms typed today, and each leg has to meet the same price test as a single bet.

| Word | Means, for a single bet and a boost alike |
| --- | --- |
| **BET** | Every requirement was checked and met |
| **NO BET** | Everything needed was checked, and it failed the betting rule |
| **UNAVAILABLE** | Something needed is missing, out of date, contradictory or unconfirmed |

Those are the words on record. **On the page, UNAVAILABLE is never printed: the reason
is** ("Odds changed", "Comparison expired", "No Pinnacle price", "Starter unconfirmed",
"Line pulled"), and the panel under "No verified bets" says what each one on screen means.
Both BET and NO BET run out with the prices they rest on: 15 minutes after the
oldest of DraftKings' own time stamp, Pinnacle's, and this site's last look at
DraftKings' price, or at the start of the game. From 2026-12-24 to 12-26 that left
12.5 to 14.2 minutes once the morning's page was up. For most of the day a row therefore reads "No bet at 5:04 AM", and only
where that answer was really given with everything checked. A boost says NO BET only when every
game that day could be read, or its terms cannot be met at all.

**Reading prices on Track record.** The daily capture uses at most one paid call
per sport. A live edge requires matching DraftKings prices and a positive
estimated return against Pinnacle's no-vig probability in its −250 to +100
range. Live comparisons expire within 15 minutes of the oldest required
input. **Price snapshots** show what the books quoted at the displayed
Eastern date and time. They disappear at kickoff and never influence
picks, tickets or tracked returns.

**Forward tracking.** The NBA, NFL and CFB challengers run alongside the
current models. After capture, `roi_lab.py --capture` records paper decisions,
promos and outcomes in append-only `data/paper_*.jsonl` files. See
[the review](SPORTS_PULSE_REVIEW.md) for the simulated comparisons. A
winning backtest alone does not change the live picks.

A league picker in the header scopes every tab to one sport (`web/sport-state.js`).
Every tab says when its data was built: "Updated 9:05 AM ET · 1 hr ago", turning
**amber ("Not updated today · last Fri 4:35 PM ET") once the data is from an
earlier Eastern day** and red at two days, so a late or missed update is visible
instead of silently showing yesterday's slate (`web/freshness.js`).
`#/components` is a hidden card gallery that renders `web/insights/mock-insights.json`.

## Sports

Controlled by two independent keys in `config.yaml`:

| Key | Pipeline | Current value |
| --- | --- | --- |
| `active_sports` | Leaderboards: `generate_stats.SPORT_FETCHERS` | `[nfl, nba]` (first is the default league) |
| `active_game_sports` | Scored picks: `generate_insights.GAME_BUILDERS` | `[nfl, cfb, nba]` |

| Sport | Leaderboards | Games / Teams / picks | Graded | Data sources |
| --- | --- | --- | --- | --- |
| **MLB** | ⏸ stood down | ⏸ stood down (was 6 markets: moneyline, run line, game total, first-five ML, NRFI/YRFI, team total) | its 747 ledger rows stay in the record | MLB StatsAPI (`statsapi.mlb.com`) |
| **NFL** | ✅ | ✅ moneyline | ✅ | nflverse CSV releases, plus the ESPN scoreboard for results and odds |
| **CFB** (FBS) | ❌ (by design) | ✅ moneyline | ✅ | cfbfastR schedule CSVs, CollegeFootballData (CFBD, keyed), and the ESPN scoreboard |
| **EPL** | ⏸ stood down 2026-11-11 | ⏸ stood down (was double chance and 3-way match result) | its ledger rows stay in the record | ESPN soccer site API |
| **NBA** | ✅ seven per-game boards over a player's last 5 games played (since 2026-11-11) | ✅ moneyline, on points margin per game; no Teams profiles | ✅ | ESPN scoreboard and game summaries (`fetchers/nba.py`) |
| World Cup | archived until 2030 | none | none | ESPN (`fetchers/worldcup.py`, unregistered) |

**MLB was stood down on 2026-10-25**, mid-World Series, and is out of both
gates. Its code, config, ledger rows and training data all stay. It is off the
site, and the grader settles only a pick its frozen store still holds. How that
works, and the steps to re-activate it for 2027, are in
[`docs/leagues.md`](docs/leagues.md#standing-a-sport-down--mlb-since-2026-10-25).

**Where the Signal Score's numbers come from.** They are not all of one kind:

| Kind | Which |
| --- | --- |
| Measured on completed seasons, with the derivation beside it in `config.yaml` | The weights and scales for the NFL, college football, the EPL and the NBA, and home-field shifts where one is used |
| Judgment, informed by a measurement | The score a pick has to reach (mostly the highest tested that still names a side in a third of games), which overlapping signals are left out, the price caps, and MLB's weights (a judged split multiplied by measured reliability) |
| Not validated | The 0.30 taken off when an NFL starter is out, and MLB's scales and basic lean bars |

None of this makes a Signal Score a probability, and a number fitted on past results is
not evidence that the picks beat a price.

---

## How it works

```
                 ┌────────────────────────── generate_stats.py (entry point) ─────────────────────────┐
config.yaml ───▶ │ SPORT_FETCHERS[sport].fetch()  → normalizer.normalize() → rank_records() → build_data│
                 │        (isolated per sport: one feed down never takes the others with it)         │
                 │                                   │                                                │
                 │                    generate_insights.run(data)                                     │
                 │   ├─ training_capture.resolve_outcomes()      (label yesterday's MLB games)        │
                 │   ├─ GAME_BUILDERS[sport](config, date, cache) (isolated per sport)                │
                 │   │     fetchers/<sport>.build_game_entities → <sport>_signals.score_game          │
                 │   │     → signal_core (shared tanh-lean math) → standout + Team Pulse              │
                 │   │     → espn_odds price capture (NFL, CFB, NBA, MLB) + bettability (not MLB)      │
                 │   ├─ training_capture.capture_features()      (append-only MLB pre-game rows)      │
                 │   └─ merge committed stores → data["insights"] {players, games, teams, ui}         │
                 └──────────────────────────────────────┬──────────────────────────────────────────────┘
                                                        ▼
                     output/data.json  +  data/insights.games.json  +  data/boxscores.json
                                                        │
          next day:  signal_report.py --sport <s>  ─────┴──▶ grades yesterday's standouts
                                                             → data/signal_report_history.jsonl
```

### Key ideas

- **Pulse** (`pulse.py`) is one shared 0–100 vocabulary: Scorching ≥85, Hot ≥70,
  Warm ≥55, Notable ≥30, Cold. Players, games and teams compute their score
  differently but all name it the same way.
- **Signal Score.** Every signal is a home-minus-away gap squashed through `tanh`
  by a scale (measured, except MLB's). The signals are combined by market-specific weights into a
  lean, and at least two signals must agree before a side is named. Below
  `min_threshold` a market reports "No clear lean". The shared math lives in
  `signal_core.py`; each sport keeps its own wiring in `<sport>_signals.py`
  (MLB's is `betting_signals.py`).
- **CFB form is opponent-adjusted** (since 2026-09-26). A team's offense and
  defense PPA are rated against the defenses and offenses it actually faced
  (a ridge fit, `fetchers.cfb.build_team_form_adjusted`, k=4), not raw season
  averages, and CFB's weights were re-derived on that form. Card chips say
  "opp-adj". It beat raw form in a walk-forward backtest over 2023-25, by a
  small margin and not measurably in weeks 2-5.
- **Cold-start tiers.** NFL, CFB, EPL and NBA fall back to schedule-derived margins
  (this season's first in the NFL and CFB, last season's in all four) when calibrated form doesn't exist yet, as in
  week 1 or the start of a new EPL season. A fallback is never mixed into a
  calibrated lean.
- **The picks do not beat the market, and the record says so.** Measured
  2026-10-22, line movement toward a shipped pick is +0.35pp across 116 priced
  picks (95% CI [-0.31, +0.99]) once measured from the price the board actually
  came in at rather than the book's opening number. Every sport's interval spans
  zero. A high Signal Score means "wins more often", never "is mispriced".
  Since 2026-10-29 the store keeps that price live (`odds_first_seen`: both
  moneylines the first time a game has a scored pick and a price, written once).
  Each ledger pick row carries `clv_first` from it, beside the book-open `clv`.
  The grading report's headline is first-capture movement, with a 95% bootstrap
  interval and a verdict. The book-open figure is still printed, but it is always
  labelled **market drift, not a model result**.
- **Every result says what kind of number it is** (since 2026-12-22,
  `evidence.py`). See "What kind of number is it?" below. No return on this site or
  in this file is one anybody made: the picks were never bets, and 0 of 401 had a
  price somebody confirmed could be had.
- **The picks win less often than their prices need.** On 2026-10-29 CFB became the
  first sport with enough priced picks to read: 94-39 on 133, a 70.7% hit rate
  against the 76.2% its prices needed. One unit on each at the listed price would
  have returned −10.3% (hypothetical). That is what "hit rate is not edge" looks
  like in practice.
- **NBA's report compares each score band with the market** (since
  2026-12-03). Under its all-time record, the grading report prints hit rate
  minus the no-vig market chance of the same side, overall and for scores
  90-100, 80-89 and 70-79, each with a 95% interval. On the first 87 picks: 66.7%
  against a market expecting 73.1%, −6.4pp [−16.2, +2.9], and every band spans
  zero. This, not the backtest's 77.9%, is the comparison a weight or threshold
  change would have to move.
- **Prices are for display only.** `espn_odds.py` captures the pre-kickoff line
  for NFL, CFB, NBA and MLB and keeps it ("sticky price", since ESPN drops odds at
  kickoff). It records closing-line value, and prices **moneyline picks only**:
  an MLB run line, team total or first-five pick has no price rather than the
  wrong one. For NFL, CFB and NBA it also filters out picks too short to bet (worse
  than −1000, or about −520 in the NBA, or `OFF`); MLB has no measured cap, so it gets none. **No price
  ever feeds back into a Signal Score.**
- **The games store is a pre-game snapshot.** Once a slate has started, a late
  run can't overwrite the committed snapshot the grader reads. A failed builder
  freezes its own sport's partition, and an off day clears it.
- **Slate dates are US/Eastern** (`slate_clock.py`), never `.date()` on a UTC
  timestamp.

---

## Running locally

Requires Python 3.11 and `pip install -r requirements.txt` (`requests`, `PyYAML`).

```bash
python3 generate_stats.py            # live fetch → output/data.json (+ updates data/*.json stores)
python3 signal_report.py             # grade yesterday's MLB standouts (stood down: only what its frozen store holds)
python3 signal_report.py --sport cfb --date 2026-09-20 --no-record   # read-only look at any date
python3 signal_report.py --sport nba --date YYYY-MM-DD --no-record   # NBA's record ends with "Against the market, by score"
python3 roi_lab.py                   # offline strategy replay
python3 -m tools.roi_dashboard       # rebuild the Track record comparison
python3 price_study.py --report      # what the noon and 6 PM checks have added so far (offline)
python3 line_shop.py --report        # how the logged price edges have done, and the 8-book survey's count (no request, no credit)
python3 -m tools.moneyline_rules --nfl --paths   # re-run the 2026-12-07 search for a moneyline rule that beats the vig (none does)
python3 boost_log.py --report        # the logged boost tickets against the range their prices imply, and their legs
python3 workflow_clock.py --list     # which workflows the clock drives, and their cron lines
python3 capture_training_data.py     # standalone MLB training capture
```

> ⚠️ `generate_stats.py` **rewrites committed files** (`data/insights.games.json`,
> `data/insights.json`, `data/boxscores.json`, `data/training/*`). CI owns those
> files. Run `git checkout -- data/` afterwards unless you meant to change them.

Useful environment variables:

| Var | Effect |
| --- | --- |
| `SP_SKIP_INSIGHTS=1` | Belt-and-braces "no AI calls" (the AI prose path is already removed and disabled in config). |
| `CFBD_API_KEY` | CollegeFootballData key. Free tier is **1,000 calls/month**. The pipeline counts its own calls per month and stops at a 700 budget (`CFBD_MONTHLY_BUDGET` in `fetchers/cfb.py`), logging the running total on every run. |
| `CFB_ALLOW_CFBD=1` | Allows CFBD network calls. **Only the daily workflow sets this** (it commits the cache), plus the manual, capped CFB backtest workflow. Leave it unset locally so you don't burn quota. |

**Preview the site** (mirrors what `deploy-pages.yml` assembles):

```bash
mkdir -p site && cp web/*.html web/*.css web/*.js site/ && cp -r web/insights assets site/ \
  && cp output/data.json site/data.json && (cd site && python3 -m http.server 8000)
```

Or run offline against a fixture: `python3 -m tools.verify.make_fixture` writes
`web/data.json` (gitignored).

## Tests

No pytest and no `package.json`. Each suite is a plain module that prints its
check count and exits non-zero on failure. All of them are offline and
deterministic, and most use **real captured API payloads** as fixtures.

```bash
# Python pipeline suites (run from the repo root)
for f in tools/verify/test_*.py tools/tokens/test_*.py; do
  m=${f%.py}; python3 -m ${m//\//.} || echo "FAILED: $m"
done

# Browser suite (Playwright + Chromium)
python3 -m tools.verify.make_fixture && node tools/verify/run.js
```

See [`tools/verify/README.md`](tools/verify/README.md) for what each suite guards
and why. The **Tests** workflow (`.github/workflows/tests.yml`) runs all of them
on every pull request and push to `main`, with the network blocked so a suite
that starts calling a live API fails instead of flaking. Run the ones your
change touches locally first anyway.

---

## Automation (`.github/workflows/`)

| Workflow | When (UTC) | What | Writes |
| --- | --- | --- | --- |
| `clock.yml` | always (one chained job; restarted by its own crons every 3 h) | **Fires the scheduled workflows on time.** Reads every workflow's own cron lines and dispatches each slot that has no run, plus a deploy after a daily run nothing followed (`workflow_clock.py`; the daily update now starts its own, so prices were on the page 45 to 48 seconds after they were read on 2026-12-24, 12-25 and 12-26). To stop it, disable the workflow | nothing (`actions: write`, `contents: read`) |
| `daily-stats-and-grade.yml` | 10:00, 12:00, 13:40, 15:40 | **Grades first** (MLB strict; EPL, CFB, NBA and NFL `continue-on-error`), **then** regenerates, logs the boost tickets, buys other books' prices once a day, freezes the paper decisions and starts the deploy. GitHub's own late copies of the same four run too | ledger, `insights*.json`, `boxscores.json`, `boost_tickets.jsonl`, `line_prices.jsonl`, `paper_*.jsonl` |
| `capture-nba-prices.yml` | hourly at :20, 13:20–04:20 (a starting cadence, not yet derived from the file), and 09:20 for last night's box scores | **Capture only.** Appends pre-game NBA prices to an append-only file, because they vanish when a game ends, and saves finished games' box scores for the NBA shadow models. Touches no gate, store or page | `data/nba_prices.jsonl`, `data/nba_replay_*.json` |
| `forward-test.yml` | 13:05, 17:00, 20:10, 21:35 and 00:10 | **Forward test.** Runs three frozen models and a rule-based reviewer from one pinned commit and writes their predictions and objections down before each game, beside what the live page said. Nothing on the site reads it. Tick `pilot` for a trial run that is never counted | only the branch `claude/forward-test-data` |
| `check-prices.yml` | noon and 6 PM Eastern (16:00, 17:00, 22:00, 23:00) | **Off until `extra_checks.active`.** Buys prices for sports with a game left today, publishes them, and fails unless the recorder read back every game it paid for, both sides | `data/price_checks.jsonl`, `data/price_study.jsonl` |
| `check-prices-now.yml` | the owner's button | The same job (`price-check.yml`), only for the repository's owner and only with credits no scheduled check needs | `data/price_checks.jsonl` |
| `follow-bets.yml` | when a new BET is recorded, only while the study runs | Reads ESPN's copy of DraftKings' price every 2 minutes for an hour, free, to see how long the bet lasted | `data/price_follow.jsonl` |
| `record-picks.yml` | after each deploy and price check, and 10:25, 12:25, 14:10, 16:05 | **Records the Picks tab.** Reads the published page back, writes down each card's decision before the game, settles finished games, and writes the learning reports (weekly on Tuesdays, monthly on the 2nd) | `data/decisions/`, `data/closing_prices.jsonl`, `reports/learning/` (with `verdicts.jsonl`, each finished rule test once), `reports/price-checks/` |
| `check-nba-builder.yml` | **manual only** | Read only. Builds one NBA slate against the live feed and prints it; commits nothing. For checking the builder before activation, or why a slate came out empty | none |
| `refit-nfl-winprob.yml` | Tue + Wed 11:37 | **The learning step.** Refits the NFL win-probability model on every completed game since 2010, re-grades it walk-forward, and commits the weights with their scorecard. Refuses a fit that is no better than always-home; rewrites nothing in a week with no new games. Then writes down what three calibration checks would have said (`nfl_calibration.py`), which decide nothing | `data/nfl_winprob.json`, `data/nfl_calibration.jsonl` |
| `capture-training-data.yml` | **manual only** while MLB is stood down (its six crons are commented out, to be restored with MLB) | MLB pre-game features and post-game outcomes | `data/training/` |
| `deploy-pages.yml` | 14:00, on push to `main`, and after each daily run | Builds `data.json` and deploys Pages. Also hosts the "missed day" alarms. | nothing (`contents: read`) |
| `fetch-logos.yml` | manual | Caches team logos into `assets/logos/`. Its `sports` input fetches one league alone (`nba`); blank runs all of them, which spends a CFBD call and installs Chromium for MLB | `assets/logos/` |
| `tests.yml` | pull requests, push to `main` | Every Python suite (network blocked), a clean-tree check, then the browser suite | nothing (`contents: read`) |
| `cfb-backtest.yml` | manual only | `mode=compare`: `cfb_opponent_backtest.py`, opponent-adjusted CFB form vs raw, walk-forward and paired. `mode=refit`: `cfb_backtest.py` re-derives CFB's weights on the adjusted form, with a raw run beside it as a parity check. CFBD capped per run; cache kept so reruns are free | nothing (`contents: read`); report in the job summary and an artifact |

GitHub's scheduler is routinely hours late and sometimes drops runs. That's why
there are several redundant cron entries and cross-workflow alarms, and why
several invariants are enforced in code. The workflow headers record the measured
reasons. From 2026-11-22 the daily update's 5 AM ET entry first ran at 12:40 PM
ET or later on 13 of 15 days, so since 2026-12-06 **`clock.yml` dispatches the
scheduled workflows at the times their cron lines name** (a dispatch is not
delayed; only cron is). The cron lines remain the schedule, and GitHub's own late
firing is a harmless second run, except between midnight and 4 AM Eastern: there
it would grade last night's late games before they finish, so the daily update
holds any run in that window and does nothing (`slate_clock.grading_hold`, since
2026-12-12). Commit messages carry the Eastern date. Cron times are fixed in UTC and are deliberately **not** shifted when US
DST ends. The measured reasons are in `daily-stats-and-grade.yml`.

Secrets, both optional:

- `CFBD_API_KEY`: college football's statistics. Read by `daily-stats-and-grade.yml`,
  `deploy-pages.yml`, `cfb-backtest.yml` and `fetch-logos.yml`. Without it CFB runs on the
  committed cache or the ESPN fallback.
- `ODDS_API_KEY`: other sportsbooks' prices. Read by `daily-stats-and-grade.yml` and by
  `price-check.yml` (handed on by `check-prices.yml` and `check-prices-now.yml`), whose later
  checks are switched off. Without it no other book's price is bought, so Picks has nothing
  to check DraftKings against.

---

## Repository layout

```
generate_stats.py        entry point: leaderboards + calls generate_insights.run
generate_insights.py     game/team builder orchestration, store protection, data["insights"]
signal_report.py         grading CLI + append-only ledger; per-sport SPORT_ADAPTERS
line_shop.py             daily multi-book moneylines (The Odds API, free key, 1 credit/sport/day) → best price, sharp-price edges; 8 more books surveyed on the same call, logged only
{epl,cfb,nfl}_grading.py grading adapters for signal_report
betting_signals.py       MLB Signal Scores     {nfl,cfb,epl}_signals.py  other sports
signal_core.py           shared lean math      pulse.py                  Pulse band ladder
implied_total.py         MLB run estimate (display + estimate-graded totals)
espn_odds.py             price capture, bettability filter, CLV
nba_signals.py           NBA Signal Score: points margin per game, last season's as the cold-start fallback
nba_backtest.py          NBA signal measurements, and `--fit` for the numbers config.yaml ships
nfl_winprob.py           NFL win probability: price-blind, refit weekly from results, graded against the closing price
nfl_calibration.py       watches each weekly refit: did the chances jump, are they still right? In observation: it decides nothing
parlay_boost.py          boosted-parlay arithmetic: no-vig chance, promo terms (a leg at exactly the shortest price allowed counts, and a ticket at exactly the lowest total), value of a profit boost
espn_dates.py            ESPN month-window fetch (ESPN stopped accepting date ranges 2026-09-15)
slate_clock.py           Eastern slate boundary, kickoff labels, fall-forward window
training_capture.py      MLB append-only feature/outcome stores
nba_price_capture.py     NBA pre-game prices, append-only (capture only; nothing in the pipeline reads them)
price_checks.py          the noon, 6 PM and asked-for price checks: when, for which sports, with which credits (off by default)
price_study.py           the 30-day study of those checks: morning only against all three on the same games, the owner's own apart; for, against, not enough evidence, or evidence not collected
closing_prices.py        DraftKings' closing prices the forward test's log lacks, read again free before a report (data/closing_prices.jsonl)
learning_patterns.py     what the learning report looks for beyond groups of picks: clubs, opponents, back-to-backs, and a correction to our chances
prediction_cards.py      the Picks tab: one card per game, whose chance is whose, and the test a bet has to pass (display only)
decision_log.py          writes down what the published Picks tab said before each game, then grades it: bets a reader could take, passes apart (data/decisions/)
evidence.py              what kind of number each result is (verified, hypothetical, forecast, market, estimate), and the verified betting record
learning_report.py       weekly and monthly learning reports (reports/learning/): twelve questions answered first, then forecasts (accuracy, calibration and performance against the market as separate findings), bets at verified prices, passes, what could not be judged and boosts, each apart; registers new rules to test on paper beside what the page recommended; changes nothing
learning/                the register of ideas, rules under test and approved changes, and the steps a change goes through
boost_log.py             logs five reference boost tickets for each day's games and settles them (data/boost_tickets.jsonl)
workflow_clock.py        the clock (clock.yml): dispatches each scheduled workflow when its cron lines say
team_meta.py             abbreviations + brand colours (legibility-lifted)
nba_grading.py           NBA grading rules (written; registered with the NBA builder)
nba_backtest.py          NBA signal measurement, offline on a captured 2023-26 dataset; writes nothing
normalizer.py            common leaderboard record schema
fetchers/                mlb, nfl, cfb, epl, nba (+ archived worldcup)
*_backtest.py            standalone calibration/backtests (never touch the live ledger)
nfl_odds_backtest.py     NFL picks vs the closing line, and at the owner's price bands
tools/devig_calibration.py  how well a no-vig price predicts NFL results, by price band
tools/incremental_value.py  the arithmetic of docs/incremental-value-plan.md; counts games now, refuses to answer before its dates
tools/moneyline_rules.py    pre-set moneyline rules (NFL closing lines 2006-26, the store's price paths): none beats the vig
cfb_opponent_backtest.py CFB: opponent-adjusted form vs raw, walk-forward (run via cfb-backtest.yml)
mlb_estimate_calibration.py  implied_total vs actual runs
web/                     index.html shell, app.js (Who's Hot), insights/ (Picks, Parlay, Track record, Games, Players, Teams), freshness.js (the update stamp)
tools/verify/            test suites + real-data fixtures
tools/tokens/            design-token source of truth, contrast audit, preview renderer
scripts/                 fetch_logos.py, gen_cfb_teams.py
data/                    committed stores, ledger, training data, backtest outputs
docs/                    schema, league how-to, MLB API field maps, dev notes
```

## Docs

- [`docs/leagues.md`](docs/leagues.md): the two sport gates, adding a league, reviving the World Cup, and the **annual EPL club-table refresh**
- [`docs/sports-pulse-schema.md`](docs/sports-pulse-schema.md): the Insights data contract as first written, for MLB; the payload has grown since
- [`docs/mlb-api-field-map.md`](docs/mlb-api-field-map.md), [`docs/mlb-availability-field-map.md`](docs/mlb-availability-field-map.md): StatsAPI reality checks
- [`docs/mlb-training-data-phase-1-plan.md`](docs/mlb-training-data-phase-1-plan.md): the training-data capture design
- [`docs/dev-notes.md`](docs/dev-notes.md): process lessons
- [`docs/odds-data-storage.md`](docs/odds-data-storage.md): whether the odds log may be public, what to ask the provider, and where else it could live
- [`docs/price-availability.md`](docs/price-availability.md): where fresher prices could come from, what each way costs, and what to see before paying
- [`docs/incremental-value-plan.md`](docs/incremental-value-plan.md): the fixed plan for finding out whether our model adds anything to the sportsbook's price, plus early prices, late news and a checklist for real promotions
- [`CLAUDE.md`](CLAUDE.md): working agreement for AI coding sessions in this repo

## Honest caveats

**NBA on Who's Hot (2026-11-11).** Seven boards: points, rebounds, assists,
points + rebounds + assists, threes made, steals and blocks, each a per-game
average over a player's last 5 games *he played in*, with a 3-game floor. A
night off is not a zero: it moves his window back. The numbers come from
ESPN's box score for every regular-season game in the 16 days up to the last
day the league played (about 117 requests a run, 8 seconds), so the boards
stay whole over the All-Star break and say how old they are. Playoff games
are not counted yet. `fetchers.nba.fetch`, pinned by `test_nba_leaderboards`
on 117 real box scores. Since 2026-11-12 each row also shows his **minutes** a
game, what they were in the games just before, and the stat **per 36
minutes**, and every Who's Hot row (any sport) names the player's **next
game** from the slate: opponent, home or away, and when.
A player ESPN lists as played but records nothing for (minutes "--", every
stat zero) is treated as a night off, and the run log names him; before
2026-12-04 one such line took NBA off Who's Hot for a week (11-26 to 12-03).

**A league whose boards fail to build says so.** Each sport's leaderboards
build on their own, so one feed's outage leaves the others up. Since
2026-12-04 the league stays in the picker and Who's Hot reads "NBA's
leaderboards failed to build in this update", with the error, instead of
the line meant for a league that has no boards (`data.json`'s
`boards_failed`, written by `generate_stats.boards_failed_payload`).

**A league whose games fail to load says so too** (2026-12-25). Picks, both
halves, and Games read "College Football games did not load in this update",
from `data.json`'s `insights.games_failed`, instead of leaving the league out or
saying it has no games. The college schedule file is asked for up to three times
first: its host turned away two site builds on Christmas morning.

**NBA picks are often right, which is forecast accuracy and not a result.** On the held-out 2025-26 season the
NBA lean named a side in 43% of games and was right 77.9% of the time, against
61.5% for always picking the home team in those games. A 78% pick is a heavy
favourite, and whether it beats its price cannot be measured yet: NBA prices
only began being stored on 2026-11-11. The lean also does not know who is
resting tonight, and every card with a pick says so.

**The NFL "Win Model pick" is a prediction, not a bet.** Every NFL card shows the
model's pick and chance with the market's chance for the same side beside it.
The model is refit each week from results and is right about 63% of the time;
the closing price is right about 66%. Where the two disagree, the price has
been the better guide.

**Singles have no measured edge; boosted parlays are priced from the market.**
Over 1,245 NFL picks at closing prices the model's win rate minus the no-vig
closing probability is +0.01pp [−2.5, +2.4]: it knows nothing the price does
not. At −150 or longer its picks would have returned −7.4% [−19.9, +5.7]. A profit boost
can still make a parlay worth more than its stake, and the Parlay page works
that out from the market's prices. That value comes from the boost, not
from the picks.

**No model pick is offered as a bet (2026-12-07).** One unit on each at the
last listed price would have lost in every active sport (hypothetical: NFL 39-25,
−13.7%; CFB 186-67, −7.4%; NBA 61-29, −10.7%), and against
the market's own chance they won 2.9 points less often than priced (413 picks,
interval −6.5 to +0.5). So the reference boost tickets are built from every priced
side, chosen by the price alone. Replayed on the 24 game days from 2026-11-12
to 12-06, that left a ticket worth its stake on every day (against 20 of 24
from the leans) and on 107 of 120 promo-days (against 49). These values are
arithmetic on the book's prices and the boost. The tickets
named under the old rule (103 settled, all from the leans) cashed 9.7% against
22.7% stated, inside the range their shared legs allow, so there is no evidence
either way.

**Leans priced past the bettability cap are graded, and reported apart.** The
card withholds a pick priced past what the model has ever cleared (−1000 in
college and pro football, about −520 in the NBA) but the grader still records
the lean, because the Track record page lists those games among the picks and
their record at that price is the evidence beside them. The record prints them on
their own line, with the bettable picks alone beneath (CFB on 2026-12-06:
past the cap 34-7, bettable 152-60, which would have returned −6.4%). Every line of the all-time
record reads each slate's latest grading run, so a date graded twice counts
once.

**The boost-ticket record does not pretend its tickets are independent.** The
tickets the page names share legs (one lost leg sinks every ticket it is on),
so the record sets the tickets' cash rate against the range they would land in
if every leg won as often as its price said, simulated with each distinct leg
drawn once. On 2026-12-06: 103 settled tickets cashed 9.7% against 22.7%
stated, inside a 6.8%–49.5% range; their 72 legs won 58.3% against 64.9% by
their prices (−6.5 points, −19.3 to +3.8). Not yet evidence either way.

### What kind of number is it?

One standard, everywhere (`evidence.py`; the page draws the labels from
`web/insights/evidence.js`):

| Label | What it is | Where |
| --- | --- | --- |
| **Verified** | A bet Picks recommended, at a price two other sources backed within 15 minutes and still good when the page went up | Track record, "Verified bets". The only one: no bet yet |
| **Hypothetical** | What one unit on each would have returned at a price nobody confirmed could be had | Track record: past picks, the ticket record, Model comparison. The grading, ticket and price-edge reports |
| **Forecast accuracy** | How often a forecast was right. The Win Model's history is a replay of past seasons, and says so | Picks: Track record. The grading report's first line |
| **Against the market** | Wins beside what the prices needed | Track record: past picks and every row. The grading report |
| **Estimate** | What today's price is worth if a chance is right. Not a result | "Est. value", "worth", every parlay and boost |

A figure with no label is drawn as hypothetical. Stored records did not change; only
the words beside them did.

The ledger records hit rates, and a hit rate is not an edge. `nfl_odds_backtest.py`
found that the NFL picks **do not beat the closing line**, and a walk-forward
spread model on these inputs came in below break-even. The site explains games
and records its own accuracy. It does not claim to beat the market.

The CFB record was re-graded on 2026-09-27. Until then the grader read only
25 of each Saturday's games (an ESPN page limit that fails silently) and
recorded roughly the most prominent quarter of the slate: 44-14 (76%) on 58
picks. With every pick graded, the same Saturdays read 76-33 (70%) on 109.
The corrections are new ledger rows that supersede the old ones for their
dates; nothing was rewritten.

**In bowl season ESPN can answer a date with other days' games.** On the
mornings of 2026-12-13 and 12-14 the college scoreboard, asked for 12-12 and
12-13, returned bowl games played 12-15 to 12-18, and the grader recorded four
bowl picks as PENDING under the wrong dates. PENDING is not counted, so the
record was not changed, and each game is graded under its own date once it is
played. The CFB grader now keeps only games whose own Eastern start date is the
date it grades, and stops with an error when ESPN's answer plainly belongs to
other days. On a normal day this removes nothing (958 games on 151 days of
2025-26, every one listed under its own Eastern date).

## Model comparisons

See [replay results, assumptions and commands](docs/roi.md) and the [private wager journal](docs/wagers.md). Run `python3 -m tools.roi_dashboard` for the standalone local report. The Track record page also loads the comparison from roi.json.
