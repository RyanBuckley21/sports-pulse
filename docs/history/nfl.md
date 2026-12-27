# NFL: the win model, its inputs and its calibration

> **Archive, not instructions.** Moved word for word from `CLAUDE.md` on December 26, 2026; only the `##` headings that name each note were added.
> Nothing here is kept up to date: a count, a status or an "open" item is as of its own date.
> Current rules are in [`CLAUDE.md`](../../CLAUDE.md), open work in [`docs/backlog.md`](../backlog.md).

What was measured for the NFL and the input failures found in December 2026.

## NFL win probability: a predictor that learns, and is not an edge (2026-11-11)

**NFL win probability: a predictor that learns, and is not an edge
(2026-11-11).** What the owner asked for (2026-11-10): bets identified each
day as singles with parlay pieces highlighted, NFL predictors every week, and
models that are "graded, learn from those grades, and adjust". `nfl_winprob.py`
is the learning part: a price-blind logistic model on the builder's own seven
inputs, **refit weekly on every completed game** (`refit-nfl-winprob.yml`,
Tuesday and Wednesday), with its walk-forward grade stored beside the weights
in `data/nfl_winprob.json`. Every NFL game now carries `win_prob` (chance for
each side plus the raw features) in the graded store, a "Model pick" line on
its card, and the Signal Score is untouched.

Measured before it was built (`python3 nfl_winprob.py --audit`; 4,297 decided
games 2010 to week 10 of 2026, walk-forward 2015-2026 on 3,020):

| | accuracy | log loss |
| --- | --- | --- |
| always-home | 54.4% | 0.690 |
| the model | 62.9% | 0.647 |
| closing price | 66.4% | 0.613 |

- **No input predicts what the price left over.** Each of the seven correlates
  with results (+0.03 to +0.25) and with the price's residual at ~0; only
  defensive EPA's interval excludes zero (−0.04 [−0.07, −0.01]).
- **Model minus price, log loss: +0.034 [+0.026, +0.043].** Stacked on the
  price it adds nothing (−0.0004 [−0.0012, +0.0004]).
- **Where it disagrees with the price, the price is right.** A side the model
  rates 5+ points above the no-vig price wins 2.4 points less often than
  priced [−4.5, −0.3], n=1,829 (10 points: −2.1 [−5.0, +0.9]; 15: −3.5).
  Singles at −150 or longer on sides it likes by 10+ points return −10.4%
  [−20.3, +0.0], against −4.3% for every side in that range.
- **This season so far** (by fits that never saw it): 87 of 135, 64.4%,
  against the price's 68.1% and always-home's 49.6%.

So: **do not present the model's chance as value.** The card prints the
market's chance for the same side beside it and says in the line that it has
not beaten the market. `bet_board` adds a caution to a row when the model is
5+ points above the market; that evidence is thin and it is a note, never a
filter or a sort key.

Rules for working on it:
- **Improve it by adding information, not by tuning.** The L2 penalty is flat
  from 0.01 to 100 (0.6466 to 0.6456). A change counts only if walk-forward
  log loss improves with an interval, on the same games.
- **The weights are data, not config.** They live in `data/nfl_winprob.json`
  with their scorecard, are written only by `--fit`, and `--fit` refuses a fit
  that is no better than always-home or built on fewer games than the file's.
- **It is price-blind (invariant 1).** Prices appear only in `--audit` and at
  display.

Open on it:
- ~~The refit job has never run in Actions.~~ **Running since 2026-11-11**: 19 runs
  by 12-26, all green, six of them with new games to fit (five on a Tuesday), so
  nflverse publishes in time and the cron stands.
- **The model's picks are not in the ledger.** The weekly scorecard grades
  every game, but `signal_report` still grades only standouts. A per-game
  graded row for the model's pick is the next step if the owner wants the
  record on the Model Review tab.
- **NFL only.** No win model of this kind has been built or audited on `main` for the NBA
  or college. This used to say neither had prices to audit against, which is out of date
  (corrected 2026-12-26):
  - `data/nba_prices.jsonl` has pre-game NBA prices from 2026-11-11 on, which is less than
    a season.
  - ESPN's scoreboard drops a finished game's price, but its core feed keeps closing
    moneylines. On 12-22 they were saved for 3,690 NBA and 2,320 college games of 2023-24
    to 2025-26, in `history/` on `claude/forward-test-data`. Nothing on `main` reads them,
    some are the last price quoted and not a true close, and the college rows have no scores.
  - CFBD still revises college's inputs.
- **Who's Hot and props: what NOT to build** (2026-11-12). A "cleared X in 4 of
  his last 5" ladder was proposed and withdrawn: a recent hit rate is not a
  probability (window choice is arbitrary, context is ignored), and published
  projection practice is per-minute production × projected minutes with recent
  games weighted, minutes being the input that matters most. The next step for
  the NBA boards is therefore minutes and per-minute rates, role changes
  (minutes up or down), and who plays tonight, not hit-rate ladders.
- **"Use the Who's Hot board to build my own"** (owner, 2026-11-10) means
  player-prop parlays from the leaderboards. A builder exists on
  `claude/prop-builder` and is **PARKED, not merged** (owner, 2026-11-11:
  "doesn't seem too useful if I have to do it myself. I don't want anything
  paid"). The site captures no prop lines, so the reader had to type the line
  and price. It becomes worth merging only with a FREE prop-line source. One
  untested candidate: ESPN's core API may expose prop bets per event; the build
  sandbox cannot reach ESPN, so it would have to be probed from Actions.

## Two NFL inputs repaired (2026-12-22)

**Two NFL inputs repaired (2026-12-22, from the owner-requested audit).** Both
ran green for weeks, because the backtests graded one thing and the site served
another. `test_nfl_live_inputs` now pins that served equals graded.

- **Last season's margin reached the win model only in week 1.**
  `build_game_entities` loaded it for a cold start and nothing else, while
  `nfl_winprob` was fitted and graded with it on every game (null in 88 of 88
  stored games). The Signal Score never reads it once a club has form, and did
  not move in any of 3,982 such games.
- **The quarterback rule lasted one game.** It checked the last man to start,
  who after one missed game is the healthy backup, and never saw injured
  reserve. `fetchers.nfl.qb_status` replaces it; the rule, its evidence and its
  limits are in the block above it. It reads one more nflverse file a run
  (`roster_weekly`, ~12MB, free), and a failure there costs only the reserve
  list, with a `::warning::`.

| regular season 2015-2026, 3,105 games | accuracy | log loss |
| --- | --- | --- |
| win model as served | 61.5% | 0.6553 |
| + last season's margin | 62.9% | 0.6464 |
| + quarterback rule | 63.2% | 0.6426 |
| closing price | 66.4% | 0.6121 |

Both together: log loss −0.0127 [−0.0180, −0.0075], accuracy +1.7 points
[+0.4, +3.1]. **Still not an edge**: the Signal Score's picks go from −5.1% to
−2.5% at closing prices, 2016-2026.

## The card named the man it ruled out (2026-12-22)

**The card named the man it ruled out (found by the owner, same day).** The
builder now knew Maye was out and printed "Starters: Josh Allen vs Drake Maye"
above the note saying so, in BUF at NE (week 13) and JAX at HOU (week 15): the
last man to start, as the schedule had it, was the man who was out. 205 of 5,714
team-games since 2016 read that way, with 230 checks green, because every check
read a field and none read the card. `fetchers.nfl.qb_expected` now gives each
side a name and a state, and the card prints both:

- **projected**: the starter, or the man who started last while he is out. An
  inference, never an announcement. When it names a backup he is the one who
  starts 264 times in 309.
- **unknown**, "Starter TBD": the starter is out and nobody is left to name (188
  first missed games since 2016, 14 where the backup was out too).
- **confirmed**: nothing in the NFL pipeline sets it. No feed here confirms a
  starter before kickoff.

The notes say which kind of word they are: "official week 13 injury report",
"practice report, no game status", or "Out in week 15, carried forward (no
official week 16 status yet)". Pinned by `test_nfl_live_inputs` and, on the
rendered page, the browser group `nfl starters` (27 checks). **When a check
guards what a reader sees, read the page.** (Again on 2026-12-23: the models'
disagreement was printed over the teams' names on Games. **Look at the picture too.**)

## The schedule names men who did not play (2026-12-22)

**The schedule names men who did not play (found the same night, while building
the forward test).** nflverse's games.csv has Lawrence starting JAX at HOU, a
game he was ruled out of; Quinn Ewers took all 69 snaps. 14 of 446 team-games of
2026 are wrong, 37 of 544 in 2024, and nobody corrects them (Seattle's weeks 3
to 6 still say Lock for Darnold). Unrepaired, the release would have projected
Lawrence for week 16 with no warning, and it was why BUF at NE looked like a
first missed game: DeVito had already started in week 12.
`fetchers.nfl.correct_starters` replaces a named man who never dropped back with
the club's leading passer in that game (59 rows fixed since 2015, none broken).

- **All 18 "flagged men who started anyway" were these rows.** Corrected, nobody
  the quarterback rule has ruled out started: 0 of 506 since 2016.
- **It is a truer input, not a better forecast.** Ten of 3,106 games change;
  log loss +0.0004 [−0.0001, +0.0009], so the quarterback row above reads 63.1%
  and 0.6429 on corrected starters. The Signal Score's picks do not move.
- It reads `stats_player_week` (~8MB, free, already used by Who's Hot). A game
  counts as settled only when its player rows add up to the club's attempts in
  the team file, as they do in 5,968 of 5,968 team-games since 2016.
- The weekly refit and both NFL backtests read the same corrected rows.

## Missing evidence is not evidence that he played (2026-12-22)

**Missing evidence is not evidence that he played (2026-12-22, found by the
owner's reviewer).** Without week 15's player statistics that release believed
the schedule again: Lawrence projected, no warning, Dallas 66.84% → 55.76%
(the trimmed fixture's numbers; on that night's full files 53.0% → 41.3%, which
flips the pick). Now
a finished game that the statistics cannot settle, whose named starter was
documented absent (Out, Doubtful, inactive or on reserve), names nobody. Such a
man sat out 22 of 22 times since 2016.

- **The card says "Starter unverified"**, gives both claims and how old each
  source is, says "Reduced reliability" and shows the win model's own answer
  with him out and with him playing. No probability is adjusted: in the 13 such
  cases since played he missed the next game 7 times and came back 6.
- **No bet.** The pick is withheld, and `bet_board.build` keeps both sides off
  every list (leans, `legs`, so boosted tickets and price edges too) and names
  the game in `held`. The lean is still graded, flagged `unverified_starter` in
  the ledger row, for the reason past-cap leans are.
- **This week's official report settles it**, and so do the statistics.
- **An unread roster file is treated the same way**: a starter who missed the
  last game is unverified, not benched (484 of 5,472 team-weeks; he sat in 423
  of the 464 played). It would hold 6 of this week's 16 games, so a day with
  many "held back" games means that file is down.
- Missing the last game's statistics everywhere would hold 14 of 5,470
  team-weeks. No starter in 6,600 past rows changed, so no measured number did.

## An empty file is not good news (2026-12-22)

**An empty file is not good news (2026-12-22, found by the owner's reviewer).**
A roster that failed to connect held its games back; the same file answering 404,
or 200 with nothing in it, came back as `[]` and read as "nobody is hurt". New
England went from 48.94% to 60.52% and changed the pick, unwarned. The injury
report had the same hole. `fetchers.nfl._believable` now asks each file whether it
covers the weeks already played; one that does not is `None`, the same as an
outage, never `[]`. The rules and their evidence are in the block above it:

- **Missed the last game, and the report or roster is gone:** unverified, no bet.
- **Played the last game:** eligible until this week's statuses are due (the day
  before kickoff), then held if there is no report. The card says it is missing
  from the start.
- **A report that stopped updating** is caught on the day of a Saturday, Sunday
  or Monday game: at least one of the two clubs had a status by then in 2,064 of
  2,065 games. Not asked on Thursdays (58 of 149 had none that morning).
- **Team statistics gone:** every game held, `no_bet.reason` and the ledger flag
  `missing_statistics`. Both models would be running on points margins alone.
- **Legitimately empty:** before the first finished game, and a club with no
  rows in a week other clubs have (7 of 5,724 club-weeks).
- **Checked on complete files, 2016-2026:** no prediction moved in 2,984 games,
  and 11 became held (10 playoff games whose week the report never covered). On
  12-22's live files the output was identical; with each file knocked out, every
  game whose number moved was held.

Open on it:
- **A schedule row that is wrong with no absence on record still stands** when
  the statistics are missing (37 of 5,862 since 2016; Seattle's weeks 3 to 6).
  Nothing in hand can tell which rows those are.
- ~~An injury report that 404s in mid-season reads as "nobody is hurt".~~
  **Fixed the same day**; see below.
- ~~`data/nfl_winprob.json` was fitted on the old quarterback flag.~~ **Replaced by
  the refit of 2026-12-22** (run 51048331538, on code with both repairs). On the
  same games the flag's weight barely moved (0.53 to 0.55).
- **The 0.30 penalty has never been fitted**, and the score treats a starter
  who has missed five games like one who has missed none.
- **Nothing knows the backup**, or a starter hurt before his first start.
- nflverse's schedule now names starters a week ahead (seen 2026-12-22). It
  may be the pregame feed this rule lacks, but past rows are filled in
  afterwards (and see above), so it cannot be backtested. Log it before
  trusting it.
- **19 wrong rows since 2015 stay wrong**, all games where both men threw.

## The refit's calibration watch (2026-12-22)

**The refit's calibration watch (`nfl_calibration.py`, 2026-12-22). In observation:
it decides nothing.** The refit's own gate accepts a model whose every chance is
stretched by half. After each refit, three checks add one line to
`data/nfl_calibration.jsonl` saying what they would have done. The measurements are
in the file's docstring; `tools/nfl_calibration_study.py` re-derives them.

- **Only a jump would refuse.** This week's weights and last week's on the same
  games: 0 of 206 real refits and 0 of 156,600 simulated ones moved that far.
- **A bad record would only warn.** Refusing keeps last week's version, which has
  the same record on all but 16 games. The rule first proposed (a 95% range, weekly)
  would have refused valid refits in 15% of weeks, usually for 34 weeks at a time.
- **Results are slow.** A model that becomes a quarter too sure is noticed within
  two seasons one time in four. No check on results alone does better.
- **Nothing may read the log to decide anything** without the owner. `JUMP` can be
  proposed after 20 watched refits with no flag nobody can explain, and it then
  needs a way to say "yes, that change was meant".
- **Don't move a line because of what it flagged.** A new line is a new `VERSION`.
