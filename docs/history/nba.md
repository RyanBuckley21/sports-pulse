# NBA: the data, the backtest, the boards and the live record

> **Archive, not instructions.** Moved word for word from `CLAUDE.md` on December 26, 2026; only the `##` headings that name each note were added.
> Nothing here is kept up to date: a count, a status or an "open" item is as of its own date.
> Current rules are in [`CLAUDE.md`](../../CLAUDE.md), open work in [`docs/backlog.md`](../backlog.md).

What the feed is, what the signals measured, and the live picks against the market.

### Add NBA — DONE: picks and leaderboards live since 2026-11-11

**Activated the same evening** (`active_game_sports: [nfl, cfb, nba]`), after
`check-nba-builder.yml` ran the builder against the live feed (run
43122746230): 10 games, all priced, every lean on this season's margin, 4 over
the bar and 2 of those withheld for price (−1180, −840). The two picks that
shipped were NY −205 and **MEM +136 against a −161 favourite** -- a lean the
market does not share. In the NFL, where it can be measured, that is the kind
of pick that underperforms its price; here it most likely means an injury the
model cannot see. Watch those first when the record fills.

The grading alarm watches NBA from 2026-11-12, its first stored slate.

**Step 2 ran on 2026-11-11** (owner: "Put NBA on there"). `nba_backtest.py
--fit` fitted on 2023-24 and 2024-25 and tested once on 2025-26;
`nba_signals.py` scores on the result; `fetchers.nba.build_game_entities` is
`GAME_BUILDERS["nba"]`; `SPORT_ADAPTERS["nba"]` grades it; `test_nba_live`
pins all of it.

| | value | how |
| --- | --- | --- |
| signal | season points margin / game, both clubs at 5 games | part 1 below |
| fallback | last season's margin, only until then | part 1 below |
| scales | 8.5151 / 7.8801 pts | sd of each tier's gap, fit seasons |
| home shift | +2.502 / +2.784 pts | OLS intercept / slope, not the folk 3 |
| threshold | 70 | largest of 0..70 naming a side in a third of games |
| bettability cap | 0.8391 | best held-out band's hit rate (scores 90+) |

**Held-out 2025-26, scored once: 535 picks (43% of games), 77.9% right,
always-home 61.5% on the same games, +16.5pp [+12.0, +21.0].** Home leans
78.9% (365), road leans 75.9% (170). Cold start (79 games): +2.5pp
[−11.4, +16.5], not established.

What it does not know, and says on the card:
- **Tonight's injury report.** NBA clubs rest stars on a report published
  hours before tip. No free feed for it has been verified, so the lean is the
  standings and nothing else. NFL's QB-out override has no NBA counterpart.
- **Whether it beats the price.** Not established. `data/nba_prices.jsonl` (started
  2026-11-11) has less than a season; for older closing prices see "NFL only", below.
  Do not present 77.9% as value.

Still open for NBA:
- ~~No leaderboards~~ **Built 2026-11-11** (owner: "Who's hot should also
  have NBA"); see "NBA on Who's Hot" below.
- ~~Logos are not cached~~ **Cached 2026-11-11** (30, `assets/logos/nba/`).
  **Team colours still collide** (BKN/SA, DET/NY/PHI). Display only.
- **Playoff and play-in types are not handled**; due before mid-April.
- **The builder walks the whole season each run** (two requests in November,
  nine by June). Cheap now; cache finished months if it ever matters.

**NBA on Who's Hot (2026-11-11).** `fetchers.nba.fetch` is
`SPORT_FETCHERS["nba"]`, and `nba` is second in `active_sports` (NFL stays the
default). Seven boards, all per-game averages over a player's last 5 games
**played**, 3-game floor: points, rebounds, assists, their sum, threes made,
steals, blocks (`nba.stat_categories`; keys end `_pg` because `CATEGORY_META`
is one namespace and EPL owns `assists`). Pinned by `test_nba_leaderboards` on
117 real box scores.

How it was built without ESPN access, for the next time: a temporary step on
the feature branch's copy of `check-nba-builder.yml` (dispatchable with
`ref=<branch>` because the workflow exists on `main`) ran
`tools/capture_nba_boxscores.py` on a runner and committed the fixture to the
branch. The step was removed before the PR. The same route fetched the logos.

What the feed is (measured on 117 games, 2026-10-26..11-10; the comment block
in `fetchers/nba.py` has all of it):
- The source is `summary?event=<id>`, `boxscore.players`: one statistics group
  per team, values beside a list of keys. **Read by key**, and shooting splits
  arrive paired (`"3-6"`).
- **`didNotPlay` rows are not appearances** (457 of 3,108). `reason` reads
  "COACH'S DECISION" even on players who played, so it means nothing alone.
- **Nor is a blank-minutes zero line** (2026-12-04): `didNotPlay` false,
  minutes `"--"`, every stat zero. 4 of 7,052 played rows, 10-21..12-03; no row
  with any stat lacked minutes, and `active` means nothing (3,844 real lines
  carry `false`). **The minutes context of 11-12 raised on them, and NBA's
  boards failed every daily run from 11-26 to 12-03** with the run green and
  **no NBA boards on the site at all** (the deploy rebuilds `data.json`
  and leaves a failed sport out). Now skipped (`is_blank_line`) and named in
  the run log; a blank-minutes line with any stat still raises. Measured by a
  temporary probe step on `check-nba-builder.yml` (run 47263532707), removed
  before the PR.
- **One played row had no athlete at all** (no id, name or position). Skipped.
- **A blank or missing stat raises.** One failed summary raises. NBA
  contributes all of its rows or none (invariant 5).
- **The window ends on the last day the league played**, not today, and reaches
  back 16 days (every club 6 to 9 games; 14 days gives 5 to 8). About 117
  summary requests a run, 8 seconds, uncached.

**Minutes and the next game on every row (2026-11-12).** Who's Hot ranked who
has been producing and said nothing about why or about tonight. Each NBA row
now carries `usage`: minutes a game over the window, the stat **per 36
minutes** (total over total, never an average of per-game rates), and his
minutes in the games **just before** the window when there are at least two
(`MIN_PRIOR_GAMES`, a convention). Each game in the series carries its `min`.
Example from the fixture: Wembanyama 26.6 minutes now, 33.3 before, 44.1 per
36 -- a 32.6-point average on shrinking minutes.

- **No threshold calls anything a "role change".** Two numbers are shown and
  the reader judges; a cut-off would be a constant nobody measured.
- **Why minutes and not a hit rate:** see "Who's Hot and props: what NOT to
  build" below.
- **"Next: vs OPP · time"** on every row and player page, all sports, joined in
  `app.js` (`nextGame`) from `insights.games` on the team abbreviation. The
  games section now carries `start_utc`; a game that has started is skipped, a
  game with no instant is still named, and a club not on the slate prints
  nothing.
- Pinned by `test_nba_leaderboards` (minutes, 9 checks) and the browser
  suite's `hot context` group (11 checks); sabotaged 6 and 6 ways.

Open on the boards:
- **Minutes are not a projection.** The row shows what his minutes were, not
  what they will be tonight; no injury report or starting lineup is read.
- **"Next" is the picks slate, so it exists only for sports with a games
  builder** and only for the slate in the payload (tonight for NBA, the week
  for NFL). A player whose club plays tomorrow shows nothing today.
- **Per 36 is only as good as the window**: five games.
- ~~It has never run in the pipeline against the live feed~~ **Ran
  2026-11-11**: `whos-hot(nba): 116 games 2026-10-27..2026-11-11, 441
  players, 2510 rows, depth 5 of 5`.
- **Playoffs are not counted** (same gap as the picks). From mid-April the
  boards freeze on the regular season's last 16 days and the log says how many
  days old they are; nothing on the page does beyond each row's last game date.
- ~~Nothing alarms when one sport's boards fail~~ **The page says so
  (2026-12-04).** NBA's boards were absent for a week (11-26..12-03) while
  the run's `::error::` fired unread and Who's Hot told the reader "No player
  leaderboards for NBA. Its games and teams are on the Insights tabs" (CFB's
  by-design line). `generate_stats.fetch_boards` (the per-sport loop, lifted
  out of `main()` so it can be tested) returns `{sport: "Type: message"}`;
  `boards_failed_payload` writes it to `data.json` as `boards_failed` (always
  present, `{}` on a clean run; errors cut to 240 characters); the picker
  keeps a failed league (`sport-state.js` `options`), and `renderNoBoards`
  says its boards failed this update, in the warning colour, with the error.
  Pinned by `test_board_failures` (10 checks, sabotaged 6 ways) and the
  browser group `boards failed` (8, sabotaged 4 ways). Still open: **nothing
  pushes the news** -- it shows only to a reader who picks that league. A
  failure on the picks side has its own list, `insights.games_failed`, which
  Picks and Games read since 2026-12-25 ("College football dropped out of two
  pages", below).
- **Before a season's third game there are no boards**, and nothing says why
  (`NO_DATA_SPORTS` is EPL only).
- **The 3-game floor is a convention** (EPL's), not a measurement, and so is
  the choice of 5 games.
- **No minutes floor.** A per-game board cannot be topped by a bench player in
  practice, but nothing prevents it.
- **Prop lines are still not captured**, so the `pra_pg` board is the stat
  only. The prop builder stays parked (see below).

**Three steps (kept for the record).**
1. **Data layer (done):** `fetchers/nba.py`, `nba_grading.py`, `NBA_TEAMS`, an
   `nba:` config block with no weights, and `test_nba`. Nothing in the
   pipeline imports any of it.
2. **Backtest, then build:** `nba_backtest.py` measures each signal's
   reliability. Then come `nba_signals.py` and `build_game_entities`, the
   `GAME_BUILDERS` entry, and the `SPORT_ADAPTERS` entry (adding
   `list_markets`/`top_market` to `nba_grading`). It is still in neither gate.
3. **Activation:** the gates, a `continue-on-error` grading step, and the
   `deploy-pages.yml` alarm list. **Hard prerequisite: `odds_first_seen`
   (#73) is merged.** It merged on 2026-11-10 (`132964b`). NBA activated without it would have no first-capture anchor,
   and its CLV would inherit the book-open confound #73 was built to remove.

When these steps were written no weight existed for the NBA. A builder can't
produce a standout without one, so it waited for the backtest instead of shipping
a placeholder (invariant 8); the weights came on 2026-11-11 (above). The fixtures and the measurements below come from a separate session with
ESPN access. This sandbox's proxy blocks `site.api.espn.com`.

Measured, and pinned in `test_nba` where a test can pin it:

- **A counted game needs `season.type == 2` AND `competitions[0].type.id ==
  "1"` (STD).** Neither half is enough. Season type 2 also admits All-Star
  games (ALLSTAR, id 4: STARS/WORLD/STRIPES) and the NBA Cup final (CC, id 39).
  STD also admits preseason (67 of October 2026's 155 events). For 2025-26
  the rule gives 1,232-1,235 games a season, because **postponed shells pass
  it**: ESPN keeps the called-off event beside its makeup, with state `post`,
  `completed` false and scores "0"/"0". Only the **decided** subset is 1,230
  games, 30 teams and 82 each, in all three seasons 2023-26. Count nothing
  before filtering decided. Unfiltered (no rule at all), 2025-26 gives 1,235
  games and 33 "teams".
- **`neutralSite` is not a filter.** Five games that count are at neutral sites
  (2 Cup semifinals, Mexico City, Berlin, London), while All-Star games report
  `False`.
- **Slate dates are Eastern** (invariant 3). Most games tip after 8 PM ET and
  carry the next UTC date: the Mexico City game is `2025-11-02T02:00Z`, played
  on November 1. `nba_grading.fetch_slate` walks both days' months and keeps
  the Eastern date, rather than trusting ESPN's unmeasured `dates=` day
  boundary.
- **ESPN names a season for the year it ENDS.** 2026-27 is `season.year`
  2027. nflverse does the opposite.
- **Prices are live-only and intermittent.** This corrects the 2026-10-22 note
  that said "odds coverage 100%". ESPN strips the odds block when a game
  completes: 0 of 12 on 10-28, 0 of 170 in February 2026. Before tip it may or
  may not carry one: 10 of 10 a day ahead on 10-29, but 0 of 15 for 11-02 on
  10-31. **NBA has no price history on this endpoint** (the scoreboard; since 12-22 we
  know ESPN's core feed does keep closing prices, see "NFL only" below). So, as written
  on 10-31:
  - price capture must be sticky and close to tip;
  - a missed pre-game snapshot is gone for good;
  - `odds_first_seen` is the only CLV baseline NBA will ever have;
  - the Bets tab's NBA bands can only fill going forward.
- **Home court is well under the usual ~3-point quote, every season.** Pooled
  over 2023-26 on 3,678 true-home decided games: **+1.854 pts [+1.316,
  +2.370]**, home win rate **0.5473**. Per season: 2023-24 +2.143, 2024-25
  +1.692, 2025-26 +1.727 (4,000 resamples, seed 17; re-derived from
  `tools/verify/nba_seasons_2024_2026.json`). In 2025-26 alone, including all
  1,230 games gives +1.737, so dropping the
  Cup final changes nothing. The shift gets fitted by the backtest, never
  assumed at 3.

**Step 2, part 1 (2026-10-31): the signals measured** (`nba_backtest.py`,
offline on `tools/verify/nba_seasons_2024_2026.json`, 3,690 decided games
2023-26, no look-ahead, pinned in `test_nba`). Every signal is compared with
always-home on the same true-home games, with a paired 95% bootstrap interval:

| signal | n | r [95%] | accuracy | minus always-home |
| --- | --- | --- | --- | --- |
| season margin, 5-game floor | 3,452 | +0.391 [+0.365, +0.418] | 0.657 | **+10.9pp [+8.6, +13.3]** |
| last-10 margin | 3,224 | +0.353 [+0.323, +0.381] | 0.653 | +11.0pp [+8.6, +13.5] |
| rest difference | 3,643 | +0.057 [+0.025, +0.089] | 0.545 | −0.1pp [−3.3, +3.2] |
| prior-season margin | 2,460 | +0.251 [+0.214, +0.287] | 0.590 | +3.9pp [+1.2, +6.8] |

**THIS IS ACCURACY, NOT EDGE. Do not read the table as "NBA has edge".**
Always-home is a weak baseline, and beating it says nothing about beating the
market. This repo has the precedent: CFB hits 70.7% and returns −10.3%. And
whether 65.7% is above or below the market couldn't be checked on 10-31, because NBA has
no price history on this endpoint. **NBA's accuracy is measurable; its edge is
not**, and won't be until prices accumulate going forward through
`odds_first_seen`. Any claim that NBA picks have edge needs that forward
record and its named baseline, never this table.

- **Season margin is the signal, at a 5-game floor, and the floor must not be
  "tuned" upward.** Signal accuracy is flat across floors, but always-home
  *decays* on the subset as the floor rises, so the paired gap grows without
  the model improving:

  | floor | n | signal acc | always-home, same games | paired |
  | --- | --- | --- | --- | --- |
  | 5 | 3,440 | 0.6570 | 0.5477 | +10.9pp [+8.6, +13.3] |
  | 10 | 3,215 | 0.6594 | 0.5428 | +11.7pp |
  | 20 | 2,754 | 0.6583 | 0.5378 | +12.1pp |

  The +12.1pp at floor 20 is the baseline weakening late in a season. Raising
  the floor "improves" NBA by measuring nothing and costs coverage. (These
  true-home figures were reproduced exactly by an independent review session's
  walk-forward, which shares no code with `nba_backtest.py`.)
- **Last-10 margin is excluded as collinear:** r = +0.806 with season margin
  on 3,224 games, on the same side 79.9% of the time. Where they disagree (647
  games), season margin is right 51.8%. That is a coin flip, so it is **not**
  evidence that season margin is the better of the two, only that last-10 adds
  nothing.
- **Rest difference does not beat always-home.** Its r clears zero, but only
  barely.
- **Prior-season margin: two different quantities, don't merge them.**
  - The table row (+3.9pp [+1.2, +6.8], n = 2,460, 67% coverage) is measured
    on *every* game where both teams have a prior season. It is not a
    cold-start figure. Coverage is 67% because 2022-23 is not in the dataset.
  - The true **cold-start** sample, games before both teams reach 5, is only
    **157** (78 in 2024-25, 79 in 2025-26). It is too small to settle how the
    fallback tier should behave. Part 2 reports it separately.
- **These are single signals, and none includes the home shift.** Part 2
  combines season margin with the fitted shift, fits on 2023-25 and tests on
  2025-26, and only then writes weights. Two rules for its report:
  - every figure states **always-home on its own subset**, never the global
    0.5473, which moves with the floor as shown above;
  - the shift is stated as **fitted on 3,678 true-home games, pooled +1.854
    [+1.316, +2.370]**, so the interval it carries is visible wherever it is
    used.

**Baselines, named before any NBA number exists:**
- **Hit rate** is judged against the break-even of the graded price.
- **CLV** is measured from `odds_first_seen` only.
- **Backtest accuracy** must beat **always-home, 0.5473** (pooled 2023-26,
  3,678 true-home decided games; 0.5543 was one season). "Always the favourite" is not available historically,
  because the scoreboard keeps no historical prices; when this was written it could only
  be measured going forward.
- **Cold start** uses prior-season margin (`build_prior_season_margin`, which
  returns game counts so the backtest picks the floor) plus the fitted home
  shift.

## NBA picks against the market, per score band (2026-12-03)

**NBA picks against the market, per score band (2026-12-03,
`signal_report.market_band_lines`).** Owner: "review the picks and see if we
need to change the weights". The answer was **no**, and the report now prints
the evidence under NBA's all-time record. Live NBA hit 66.7% (58-29) against a
backtest of 77.3% over the same weeks of 2023-26, which looks like the model
breaking. But the market's no-vig chance on the same picks was 73.1%: most of
the gap came from the games. The model's part was −6.4pp [−16.2, +2.9], with
90-100 at +1.6pp (31-8), 80-89 at −7.3pp (14-8) and 70-79 at −17.8pp
[−36.3, +1.1] (13-13). Every interval spans zero. The same review across
sports (latest run per slate, same method): CFB −1.3pp [−6.4, +3.6] on 251,
NFL −5.6pp [−16.7, +5.6] on 64. No active sport's picks beat the market's
chance.

- **Don't raise NBA's threshold to 80 on the 70-79 band.** The threshold came
  from a rule fixed before testing (the largest that names a side in a third of
  games). In the full held-out season, 70-74 hit 73.5% and 75-89 hit 73.4%; the
  backtest's 70-79 band was also weak early in 2025-26 (45.5% on 22), but that
  is 22 games. Re-read the band at about 100 live picks, against the market.
  `nba_backtest.py --fit` reproduces config.yaml exactly (re-run 2026-12-03).
- **The comparison is the same side's no-vig chance** (`parlay_boost.fair_prob`)
  from the row's stored, sticky `odds` block, so the market here is the last
  pre-game price, not the first capture. With the vig left in, the all-line
  reads −9.4pp "below zero": the vig alone would print a verdict.
- NBA only (`MARKET_BAND_SPORTS`). The function is sport-agnostic, and other
  sports' output is unchanged. Pinned by `test_market_bands` (17 checks,
  sabotaged 5 ways).

Open on it:
- ~~Pre-existing: the "At the price" and CLV lines read every run, not the
  latest per slate.~~ **Fixed 2026-12-06** ("fix everything"). The 25 extra
  rows were CFB's 2026-10-17, graded by two runs on 10-18 (not the 09-27
  re-grades, as this said). CFB's priced line went from 203-75 on 278 (ROI
  −8.1%) to 186-67 on 253 (−7.4%), and its book-open drift line from +1.83pp
  on 278 to +1.70pp on 253. NBA, NFL and MLB unchanged. Pinned in
  `test_market_bands` section 6 on the real 10-17 rows.
- **Past-cap leans are graded (found 2026-12-06).** `apply_bettability`
  blanks the standout and its docstring said the pick "stops reaching the
  ledger"; `collect_picks` falls back to the top market when the standout is
  blank, so 41 CFB (34-7), 21 NBA (16-5) and 2 NFL (2-0) past-cap leans are in
  the record since 09-24. **Kept, and printed apart**: the Bets tab lists
  those games as parlay pieces (owner's request), and their record at that
  price is the only evidence beside them. "At the price" now adds the past-cap
  line and "bettable picks alone" (CFB 152-60, 71.7%, ROI −6.4%; NBA 45-24,
  ROI −9.8%; NFL 37-25, ROI −14.3%). The headline still includes them; making
  the grader skip them (or the headline exclude them) is the owner's call.
- **The market chance is the close-ish price, not the price at pick time.**
  `clv_first` keeps only the picked side's anchor, so a no-vig chance at first
  capture cannot be computed from the ledger.
