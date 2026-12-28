# Operations: leagues stood down, the clock, grading incidents

> **Archive, not instructions.** Moved word for word from `CLAUDE.md` on December 26, 2026; only the `##` headings that name each note were added.
> Nothing here is kept up to date: a count, a status or an "open" item is as of its own date.
> Current rules are in [`CLAUDE.md`](../../CLAUDE.md), open work in [`docs/backlog.md`](../backlog.md).

How MLB and the EPL were stood down, why the clock exists, and the grading and feed failures
behind several rules.

## Next up (set 2026-10-22 by the owner)

Three things, in the owner's words: **make all the MLB stuff inactive**,
**improve the moneyline picks with data**, and **incorporate NBA**. **None is
still to do**: MLB was stood down (decided 2026-10-25, merged 10-29 in #72), the
moneyline question was measured (no edge) and `odds_first_seen` merged on 11-10
(#73), and the NBA went live on 2026-11-11. What was learned, so a new session does
not re-derive it:

### Stand MLB down — DONE 2026-10-25 (this branch)

**EPL was stood down the same way on 2026-11-11** (owner: "Make EPL
inactive"): out of both gates and out of the grading alarm, everything else
kept. `docs/leagues.md` has its re-activation steps. With it gone,
`active_sports` was `[nfl]` and Who's Hot had one league, until NBA's boards
joined it the same night (`[nfl, nba]`).

**Decided: "inactive" means nothing at all.** MLB is out of both gates. Its
last-10-games boards would show a frozen September snapshot all winter, and it
was the site's default sport (EPL after it; **NFL since 2026-11-11**, by
putting `nfl` first in both `active_sports` and `active_game_sports` -- list
order is the default, and out of season the next league leads). The few World Series picks left could
add nothing to the record's open question. The mechanics and the re-activation
steps are in `docs/leagues.md` ("Standing a sport down"). The parts that are
easy to get wrong:

- **The grader now reads the picks gate** (`signal_report.is_game_sport_active`).
  It used to read neither key. A stood-down sport grades its frozen partition
  when that partition covers the date, so the pick shipped by the last
  pre-flip run is settled, not stranded: TB @ MIL NRFI, slate 2026-10-24, was
  live on the day of the flip. On every other day it exits 0 with **no row and
  no StatsAPI call**. `test_stand_down` pins both halves. The MLB step stays
  strict on purpose, because its only remaining failure is a real pick going
  unsettled.
- **The gate has one definition**, `signal_report.configured_game_sports`.
  `generate_insights._active_game_sports` is built on it (that module imports
  `signal_report`, so the definition cannot live there).
- **Switched off in place, to be restored together with MLB:**
  `deploy-pages.yml`'s grading-alarm entry and training-capture alarm, and
  `capture-training-data.yml`'s six crons.
- **Untouched:** `betting_signals.py`, `implied_total.py`, the MLB-only scripts,
  the MLB ledger rows, `data/training/`, and the `mlb:` config block.
- **World Series, as it stood when the PR opened (2026-10-29).** Most
  reports say the Brewers won it in Game 5 on 10-28. The branch sat unmerged
  through Games 3-5, so those picks were graded on the active path (10-26 HIT,
  10-27 MISS). The frozen partition holds the Game 5 pick (slate 10-28, NRFI,
  score 65): whichever grading path runs first settles it.
- **It holds (checked 2026-12-26).** The last MLB ledger row is slate 10-28, the
  frozen store's own. On other days MLB prints `stood down ... nothing it shipped
  is due` and exits 0. If a `no_store` MLB row appears for a later date, the gate
  is not being read on that path.

**Order agreed with the owner:** stand-down first, then `odds_first_seen`,
then NBA registration.

## Known drift and open items (begun 2026-09-26; each note carries its own date)

**Graded record as it stood on 2026-10-22 (latest run per pick; not today's):** 928 graded rows;
123 carry a price and CLV. MLB 51.4% (306-289 on 595 picks over 76 dates), and
still inverted by confidence. CFB 72.2% (192-74 on 266), down from 78% before
the bettability cap. (Corrected 2026-12-06: the cap never took past-cap leans
out of this record -- see "Past-cap leans are graded" -- so the fall was not
the cap's doing.)

**Container note:** in a fresh cloud container `pip` on PATH is Python 3.13's
while `python3` is 3.11, so `pip install -r requirements.txt` installs where
nothing can import it. Use `python3 -m pip install -r requirements.txt`.


The stale docs found in the 2026-09-24 review (leagues.md, the EPL fetcher and
`GAME_BUILDERS` docstrings, config.yaml's gate comments, `signal_core.py`,
`web/insights/README.md`) have been corrected. The pattern that produced them
is worth remembering: **a docstring written at "registered but inactive" time
goes stale the day the sport goes live.** When you activate or migrate
something, grep for the old status (`inactive`, `LEADERBOARD ONLY`,
`not graded`, `NOTHING IMPORTS`) and update it in the same change.

**`signal_core.py` is now the only copy of the Signal Score math**: MLB's
`betting_signals.py` migrated on 2026-09-24, so a change there moves all four
sports' scores, MLB's graded record included. Re-run every sport's backtest
before changing it. The MLB season backtest (`backtest_season.py`) had been
silently grading nothing since 2026-08-27, which the same change fixed; if it
ever reports "0 dates graded" with every date skipped, treat that as a bug, not
a quiet week.

## The clock (2026-12-06)

**The clock (2026-12-06, `clock.yml`, `workflow_clock.py`).** Measured before
it was built: from 2026-11-22 to 12-05 GitHub ran 1 to 4 of NBA price capture's 16
hourly entries a day (UTC), and the daily update's first run arrived 8-9 hours late
on most days, so the Bets tab opened on yesterday's slate until midday. One
job lives 330 minutes, ticks every 3 minutes, and dispatches (a)
every driven workflow's latest due cron slot that has no run created at or
after it, and (b) a deploy after each daily run that no deploy followed. Then
it dispatches its own successor. Pinned by `test_workflow_clock` (40 checks
on real crons and runs, sabotaged 11 ways).

Open on it:
- ~~It has never run in Actions.~~ **Running since 2026-12-06 21:43 UTC; do
  not dispatch another.** First morning, checked 2026-12-07:
  - **The chain held.** 47705616649 (333 min) → 47741222343 (332 min;
    dispatched the 03:20 and 04:20 NBA slots, hourly heartbeat) →
    47783870274.
  - **A late restarter cron is replaced, not run twice.** The 06:11 restarter
    arrived at 07:57 (47776080502). It waited in the `clock` concurrency
    group, and the successor replaced it at 08:49 without it ever starting.
  - **Every overnight NBA slot (23:20 to 04:20) was dispatched within 2-4
    minutes.** GitHub's own late firings (03:36, 08:36) added duplicates,
    which are safe.
  - **The daily update ran at 10:05** (47796510625, dispatched; on 12-06 its
    first run came at 18:35) and the deploy at 10:11 (47797554277).
- ~~Whether a clock-dispatched daily run starts the deploy's `workflow_run`
  trigger is unmeasured.~~ **Measured 2026-12-07: it does not.** No
  `workflow_run` deploy followed 47796510625, and rule (b) dispatched one six
  minutes later. A daily run dispatched by a person (47545813526, 12-05) did
  start one (47545859490), as GitHub documents for `GITHUB_TOKEN` events.
  So rule (b) was the deploy path on clock days; don't remove it.
  **Since 2026-12-23 the daily job starts that deploy itself** ("Publish the site
  now", its last step, `actions: write`), because rule (b)'s five-minute wait came
  out of the fifteen minutes a price comparison is good for: the page went up 6.1 to
  6.9 minutes after the capture on 13 clock days, 0.6 to 0.9 on the 7 others. Rule
  (b) is now the fallback. On the first three clock days, 12-24 to 12-26, the page
  went up 45 to 48 seconds after the capture.
- **It holds one runner all day.** Standard runners cost nothing on a public
  repository, which this is (checked 2026-12-06); it does take one of the
  account's concurrent job slots. **If the repository ever goes private, stop
  the clock first**: about 1,400 runner minutes a day against a 2,000-minute
  monthly allowance.
- **A chain break waits for a restarter cron** (`11 */3 * * *`), which is as
  late as every other cron. A run that dies before 30 minutes does not
  re-dispatch, so a crash cannot loop.

## The overnight hold (2026-12-12)

**The overnight hold (2026-12-12; owner: "Review the performance since your
changes. Make adjustments as needed.").** The review of 12-07..11 found one
defect, and the clock's on-time slots exposed it. GitHub keeps firing its own
copies of the daily entries, now about 13 hours late. On 12-10/11 they ran at
02:02, 04:33, 05:54, 03:06, 05:04, 06:47 and 07:46 UTC, and the ones after
05:00 UTC are past midnight Eastern. The 05:04 UTC copy (00:04 ET on 12-11)
graded 12-10 while HOU @ LAC was in the 3rd quarter and two more games were
unfinished. It wrote MIN −408, LAL −248 and HOU −405 as PENDING, then
regenerated, and every later run read 12-10 as "already graded" with no store
left to re-grade from. Both losses were missing from NBA's record.

- **`slate_clock.grading_hold`**: midnight to 04:00 Eastern, the daily job's
  first step holds the run, so it grades, regenerates and captures nothing.
  The latest finishes are about 02:00 EST for CFB and about 1 AM ET for NBA.
  No cron entry is in the window, so only late or manual runs are held.
  `test_slate_dates` pins the rule, that no entry falls in it, and that every
  grading, commit and regenerate step reads it (16 checks, sabotaged 10 ways).
- **The three picks were re-graded from `53516d4`'s store** (the grading
  commit of that run) as a superseding NBA run for 12-10, the route
  2026-09-27 used: MIN MISS, LAL MISS, HOU HIT (run `2026-12-12T00:14:38Z`,
  six rows appended, none removed). 12-10 is 3-3, and NBA's record at the
  price went from 67-31 (ROI −9.9%) to 68-33 on 101 (ROI −11.3%); against
  the market, −6.0pp [−15.0, +2.7]. The stranding hid two losses at −408 and
  −248, so the record it left was flattering.
- **Nothing else needed changing.** The other two empty days had no counted
  NBA games: 12-09 was a Cup off day, and 12-11 had only SA @ BOS (type 39).
  On both, the line shop spent its NBA credit on the next day's games before
  books had posted them (5 of 13 joined on 12-09, 0 of 8 on 12-11). That is
  one credit on a sport's off day, 471 left. It is left as is.

Open on it:
- **A pick left PENDING by any other cause still sticks**, for example a
  game suspended past midnight. Nothing re-grades it from git history,
  because the daily job's checkout is shallow. `signal_report.latest_run_rows`
  shows such picks. Re-grade by hand with `--rev <the grading commit>`, as
  above.
- **Nothing alarms on a stranded PENDING.** The deploy's grading-drop alarm
  counts rows, and a PENDING row is a row.

## College football dropped out of two pages (2026-12-25)

**College football dropped out of two pages (2026-12-25).** The deploy builds
everything again after the daily job, and `raw.githubusercontent.com` answered
"503 Backend.max_conn reached" for the schedule file at 5:02 and 9:03 AM
Eastern: 2 of 38 builds in two days, both green. Picks left the league out
without a word and Games said "No College Football games in this update".

- **`fetchers.cfb._get_csv` tries three times**, after 2 and 5 seconds, for 500,
  502, 503, 504 and network errors. **One that lasts is raised, never `[]`**:
  `get_schedule` reads `[]` as "not published yet" and asks ESPN, whose ids match
  nothing, and an empty schedule reads as a day off, which clears the store.
- **It adds 7 seconds** when the host answers at once, 47 if it stops answering
  after connecting. `requests` allows its 20 seconds to each address of a host,
  so one with four that never connects could add 167.
- **Picks (both halves) and Games name a league in `games_failed`.** It never
  says there are games: nobody knows. Pinned by `test_cfb_schedule` (25) and the
  browser group `games failed` (13).
- **A missing card writes no decision row.** The first later page that day with
  the card is the primary one. With one paid check a day its comparison has run
  out by then, so it reads UNAVAILABLE; `day_page` would use a later current one.

Open on it:
- **How long the host stays that way has not been measured.** Longer than about
  ten seconds and the page still goes up without the league, now saying so.
- **Teams still says "No College Football team data in this update".**
- **The deploy downloads again what the daily job had seconds before.** Publishing
  that job's own data would remove the risk. Not done: it is a redesign.

## Bowl dates (2026-12-15)

**Bowl dates (2026-12-15; found answering the owner's "Did we lose nba
again").** NBA was not lost (its games had all tipped, so the Bets tab had
dropped them). The check found CFB's grader recording bowl picks under the
wrong dates instead. ESPN's college scoreboard, asked `dates=20261212` and
`dates=20261213` on the mornings of 12-13 and 12-14, answered with bowl games
played 12-15 to 12-18. Four bowl picks (CIN @ ALA −550, KENN @ TLSA,
BUFF @ UNT −440, IU @ BYU +105) were graded PENDING under 12-12 by six runs
and under 12-13 by three. 12-12's first run, still reading the Army-Navy
week's store, found no overlap and wrote a false `no_store` row. By 12-15 the
one-date answers were right again (12-12: Army-Navy only; 12-13: none), but
every month key (`202609`, `202611`, `202612`) still returns the same 47-event
block, 12-15 to 01-25.

- **`cfb_grading.fetch_slate` keeps only events whose own Eastern date is the
  graded date**, the way `nba_grading` always has, and raises `OffDateSlate`
  (a `RequestException`: die, no row, the step fails) when the answer has
  games, none on the date, and the date lies outside their span. A day off
  inside the bowl block (12-17) is still "no games".
- **On a normal day it removes nothing.** One request a day for 151 days,
  2025-08-23..2026-01-20: 958 events, every one listed under its own Eastern
  date, including Hawaii's late kickoffs (03:59Z = 11:59 PM EDT, 04:00Z =
  11 PM EST) and 9 PM ET bowls stamped the next UTC day.
- Pinned by `test_cfb_grading` (129 checks; the bowl block and day answers in
  `cfb_bowl_dates_fixture.json`, captured live), sabotaged 6 ways, and the
  month walk's de-duplication by `test_epl_fetch` (44), sabotaged 2 ways.

Open on it:
- **The 36 PENDING rows stay** (append-only), and a later run cannot
  supersede them: `latest_run_rows` prefers a run with picks, and the honest
  answer for 12-12 and 12-13 has none. They are inert (PENDING is counted
  nowhere, the site shows no PENDING), and each game is graded under its own
  date when played. **They will show up in any check for stranded PENDING
  picks**: 12-12 and 12-13 CFB are these four games, not a grading failure.
- **NFL is not filtered.** (It is since 2026-12-27: "A later run may not undo a day", below.) Its
  scoreboard honoured dates when measured
  (12-13: 13 events, all on 12-13; the month key spread across December), and
  `nfl_grading` joins to nflverse by game id. Re-measure when the playoffs
  start in January, the NFL's own postseason.
- **Every month walk receives the block in bowl season**, once per month
  key. `espn_dates.fetch_window` now keeps each event once by id (it listed a
  December-January window's bowl games twice; `test_epl_fetch`, 44 checks),
  and its callers filter by window or id. `fetch_replay_dates` (CFB's, and
  EPL's, NFL's and MLB's) still names a replay by its UTC date (`[:10]`),
  which only labels "→ played 12-16".

## A later run may not undo a day (2026-12-27)

**What went wrong.** `latest_run_rows` lets the newest run with picks speak for a date. On two MLB dates the
morning's second run came after the store had rolled to the next day. It should have found none of
yesterday's games and stopped. One game had been postponed, and StatsAPI lists such a game on the day it was
called off and on the day it is played, so one shared id let the whole next day's store through.

| Date | The game | On file first | What replaced it |
| --- | --- | --- | --- |
| 2026-07-28 | ATL @ NYM (823598) | 11 picks: 3 hits, 4 misses, 1 push, 2 unpriced, 1 postponed | 12 UNRESOLVED, 1 postponed |
| 2026-09-22 | TOR @ BAL (824785) | 10 picks: 4 hits, 5 misses, 1 postponed | 12 UNRESOLVED, 1 postponed, three times |

Of 288 dates and leagues on file, only these two lost a settled result. Nothing was deleted: the first runs' rows
are still in the ledger. Whether to put them back is open (backlog 78).

**What was changed.** `signal_report.built_after` ignores a stored game whose `slate_date` is later than the
date being graded. `compare_runs` holds every later run to what is on file. `nfl_grading` checks each
event's own Eastern day. A refusal ends the daily job red as its last step, after everything else has run.

- **Why the store check is not enough.** It would have stopped 09-22 and not 07-28, whose store carried no
  build day. And a store that is rightly there twice, because its builder failed (college, 2026-10-17), can meet a short
  answer from the feed: six results became two, or went back to PENDING, in a rehearsal.
- **Why not "nothing is PENDING, so stop".** A first answer with 2 of 6 games leaves nothing PENDING either, and
  that rule would keep the other four out for good.
- **The rule run over every repeat in the ledger:** the re-grades of 09-05, 09-12, 09-19 (college), 08-28
  (MLB) and 12-10 (NBA) go in, the identical ones are not written again, and the bad MLB ones are refused. So
  are the repeats of the four misfiled bowl picks, whose prices had moved.
- **What the independent review of the first version found** (seven cases, all reproduced, all fixed before
  merging). Playoff results graded again without a `season.type` became regular season. A ledger that could
  not be read counted as empty, and a write that failed on the third row left a two-row run speaking for a
  day of six, both with exit 0. `--supersede` with no picks said it had taken over and had not. An NFL
  answer with none of the day's games and one from another day passed as short. A pick could be swapped
  behind a bad answer (waiting, then a 7-7 tie, then the other side). "Final/OT" for "Final" counted as a
  new score. Two runs in one second were both counted.
- **Why the ledger is written beside itself and swapped in.** Appending and cutting the file back after a
  failure needs a second write to work on a disk that has just failed one. This way the ledger is not touched
  until the new file is complete, and the old bytes are in it as they were.
- **What is not covered.** A store with no build day and nothing on file for its date. An *older* MLB store
  graded for a later date through one postponed game, on a first run. A run made by hand on the day itself:
  if prices move before the store is final, the next morning's run is refused as another pick.
- **The NFL filter removes nothing on a real day.** 59 game days from the 2025 playoffs to 2026-12-26: 243
  events, each on its own Eastern date, the same games nflverse has. Five days without games: none.

## Open items as last listed (2026-12-26)

Open, in rough priority:
- ~~The first-capture CLV pool is empty until new picks are graded.~~ **Filling since
  slate 2026-11-10**: 293 ledger rows carry `clv_first` by 12-26. History
  can't move into it: the ledger is append-only, and the 10-22 git-history
  measurement is a one-off. Read the headline once its interval has a few dozen
  picks behind it. Games already in the store when the field shipped anchor on
  the first run after the deploy, which is later than the truth and can only
  shrink the movement credited.
- **The Games card's "Market" row is still the book's open.** It is labelled
  "opened", with a tooltip saying the open can predate the pick. That is
  per-game market display, not a model claim, so it was left as is.
- `tools/clv_first_seen_backfill.py` anchors on the standout side's price only,
  so a standout that flipped sides would compare two different sides' prices.
  Checked 2026-10-29: 0 of its 116 anchors flipped, so the 10-22 table stands.
  The live field keeps both sides.
- ~~NBA prices are being lost every day until something stores them~~
  **Capture built 2026-11-10** (`nba_price_capture.py`,
  `capture-nba-prices.yml`, `test_nba_price_capture`): capture only, appending
  to `data/nba_prices.jsonl`, in no gate and read by nothing in the pipeline
  (`tools/price_availability.py` reads it, by hand). Losses stop from
  its first scheduled run after merge, not before: 121 counted games were
  already gone on 2026-11-04, at about 56 a week. What it leaves open:
  - ~~It has never run against the live feed.~~ **Running since 2026-11-11.** By
    2026-12-26 23:24 UTC GitHub listed 451 runs of the workflow, and the file held 444
    `run` rows and 2,319 `price` rows. They differ on purpose: a run that sees nothing
    priced writes no row. The first saw 20 events and priced 10.
    Zero priced on a day with evening games would mean the feed's shape changed.
  - **The hourly cadence has not been derived from the file yet** (16 entries, 13:20-04:20 UTC, plus
    09:20 since 2026-12-22 for the box scores). After
    two weeks, re-derive it from the file: `run` rows give arrival times,
    `price` rows give how early a line appears and how often it moves.
    Run rows by UTC day: **1 to 4 from 11-11 to 12-05**, 5 on 12-06 (the clock started
    at 21:43 UTC), 16 to 22 from 12-07 to 12-26. Only the days from 12-07 can answer
    this, and the two weeks were up on 12-20.
  - **Nothing alarms on a silent day.** A day with games and no rows is only
    visible by looking. Add an alarm once a normal day's row count is known.
  - **ESPN's `dates=YYYYMMDD` day boundary is still unmeasured.** The capture
    asks for yesterday, today and tomorrow so it does not matter; the file's
    `slate_date` against the day each event was listed under would settle it.
  - **Rows are not filtered by the counted-game rule** (each carries `counted`
    and the raw types), so preseason, Cup-final and future playoff prices are
    kept. Any reader must filter.
- **NBA playoffs and play-in are not handled.** Their competition types were
  never captured, and the counted-game rule keeps regular season only. Capture
  them before the regular season ends in mid-April. (The price capture keeps
  such games anyway, with `counted: false`; their types can be read from its
  rows once April arrives.)
- **NBA team colours collide after the legibility lift:** BKN/SA (`#8C8C8C`)
  and DET/NY/PHI (`#577BC2`). This is display only. Settle it at activation,
  as EPL did with alternate colours.
- ~~NBA logos are not cached.~~ **Cached 2026-11-11**, and `fetch-logos.yml`
  takes a `sports` input so one league can be fetched without the CFBD call
  and the Chromium install a full run costs. (Was:) The
  `/teams` capture carries `logo` URLs; this is due at activation.
- ~~CLV measures from the book's opening price~~ **Measured 2026-10-22, and it
  was the whole signal.** Re-anchored to the first committed store state where a
  pick had both a price and a standout, NFL falls from +7.90pp to −0.50pp
  [−1.69, +0.76] and every sport spans zero (see *Next up*). `odds_first_seen`
  shipped 2026-10-29, so the live report no longer prints the overstated figure
  as a result.
- **A QB who misses every practice doesn't move the score.** Only an official
  Out/Doubtful, injured reserve, or last week's Out before this week's statuses
  are published does (`fetchers.nfl.qb_status`). Changing that is a model change: backtest it
  against nflverse's injury history first.
- **NFL price-band evidence exists historically.** `nfl_odds_backtest.py`'s
  nflverse closing lines (2015-2020) could seed the Bets tab's NFL records now.
  (Its owner-band report, added 2026-11-10, is that evidence in summary.)
- **EPL has no captured prices**, so no Bets rows.
- ~~CFB stats are not adjusted for opponent strength~~ **Closed 2026-09-26:**
  production CFB form is `fetchers.cfb.build_team_form_adjusted` at
  `FORM_SHRINK_GAMES` (4), picked by `cfb_opponent_backtest.py`'s pre-set rule
  (walk-forward 2023-25, k=4 AUC +0.0084, CI [+0.0003, +0.0161]), and CFB's
  weights and scales were re-derived on it (`cfb_backtest.py --form adjusted`,
  78.3% on 961 at t>=40 in-sample; the derivation is in config.yaml). The gain
  is small and **not measurable in weeks 2-5**, so the "Early read" note
  (`fetchers.cfb.early_form_note`) stays. Form and weights move together:
  adjusted PPA gaps are about half as wide as raw, so a change to one without
  re-fitting the other halves or doubles every CFB score. `test_opponent_adjust`
  pins that production and `cfb_backtest.py` use the same form.
- **CFBD revises historical PPA, silently.** The 2026-09-26 re-fit's parity run
  (raw form, #46's exact procedure) did not reproduce #46's weights: same code,
  same games, turnovers identical to four decimals, but PPA r and scales moved
  (off_ppa scale 0.1686 -> 0.1950). The only input left is the PPA CFBD serves
  for 2023-25, which appears to have changed since 2026-08-16. So any CFB
  calibration drifts under a fixed config. Re-run the refit
  (`cfb-backtest.yml`, `mode=refit`) before trusting old CFB numbers, and
  compare its raw run against the last one. Note that the workflow's cache
  pins the data it first fetched, so it will not see a later revision unless
  its cache key changes.
- `cfb_backtest.py` could not reach its weights from #59 (fallback tiers in
  `SIGNAL_SPECS`, no scale) until 2026-09-26. Fixed; the fallback tiers are
  now left out of its measurement and scored with config.yaml's own scales.
- ~~Finished CFB weeks used to reach the cache 5-6 days late~~ **Confirmed
  fixed 2026-09-27:** week 4 (played 09-26) was cached by the next morning's
  run at a cost of 2 CFBD calls (September 86 -> 88), against 5-6 days and
  about 40 calls before `fetchers.cfb._week_complete`.
- ~~The CFB graded record read 25 games a Saturday~~ **Fixed 2026-09-27.**
  `cfb_grading.fetch_slate` asked ESPN for `limit=1000`, which returns 25
  events, so every pick outside them was DEFERRED and never graded (12 of 17 on
  2026-09-26), and picks on programs without a `team_meta` abbreviation
  ("Sacramento State") fell to UNRESOLVED. 2026-09-05/12/19 were re-graded from
  their historical stores as superseding ledger runs (91 rows): 44-14 (76%) on
  58 became 76-33 (70%) on 109. The truncated sample was the prominent games,
  so the old number was biased up, and the Bets tab's CFB price bands learned
  from it. **Check** after the next CFB grading run that its row count matches
  the store's leans for that date.
- Card chips tint a side by its leading token (insights.js `sideColor`), so a
  two-word school name like "Sacramento State" gets no team colour. Display
  only; the grader's version of the same rule is fixed.
- `epl_backtest.py` still builds a `dates=START-END` URL, which ESPN has
  rejected since 2026-09-15. It is a manual script, so nothing runs it, but it
  cannot re-derive EPL's weights until it walks months.
- ~~The one-off CLV review routine fires 2026-10-22~~ **Fired; result above.**

## Operational items (2026-12-26)

Operational items to keep in mind:

- **US DST ends 2026-11-01, and the crons deliberately do NOT shift.** They are
  UTC. Shifting them +1h would cut the pre-kickoff margin for EPL (12:00 UTC
  kickoffs in winter) and gain nothing for grading: the latest late kickoff
  measured in November 2025 was 03:30 UTC, well before the 10:00 UTC run. The
  reasoning is in `daily-stats-and-grade.yml`. Don't "fix" this in the fall.
- **The EPL club table** (`team_meta.EPL_TEAMS`) was pruned to the 20 clubs
  of 2026-27 on 2026-09-24. Next due **late May 2027**: add the promoted three,
  re-run the "Fetch team logos" workflow, prune the relegated three in August.
  See `docs/leagues.md`.
- The grading drop alarm in `deploy-pages.yml` is **per sport** (since
  2026-09-24): each graded sport's ledger rows against its own schedule. Its
  sport list is written out in the workflow (it runs before `pip install`), so
  **a new graded sport must be added there too**, or it is unwatched.
- **MLB is stood down (2026-10-25), so its partition of
  `data/insights.games.json` is frozen on purpose.** It will keep holding
  whatever the last pre-flip run wrote until MLB is re-activated. Don't "clean
  it up": the grader settles that pick from it, and a stood-down sport whose
  store covers no due date costs nothing. Expect **no** MLB ledger rows on
  quiet days. That is the design (a stood-down day is not a gap), which is why
  `mlb` is out of the grading-drop alarm. Re-activate before Opening Day 2027,
  using the checklist in `docs/leagues.md`.
- (Before the stand-down) The MLB season ends in late September. Expect `no_picks`/empty-slate rows and
  quiet MLB alarms from then on, which is not a failure. Training capture has
  nothing to capture in the offseason. **An empty MLB partition no longer fails
  grading** (fixed 2026-09-28): it used to exit 2 from the strict MLB step on
  the first off day after the season (run 184, a date already graded). An empty
  store now exits clean when no games were played or the date is graded, and
  still records `no_store` and fails when games were played and nothing covers
  them.

## College prices stamped after kickoff (2026-12-27)

**The question (backlog 80).** Toledo–Buffalo (401869536, commit `b545a7b`) has a price stamped 17:06:13Z against a
17:00Z schedule. Were such prices taken during play?

**The answer.** 29 captures of 27 games, from 11 runs, are stamped at or after the scheduled start, out of 16,618
captures of 662 games in every committed store from September 24 to December 27. **27 have evidence of being taken
before the real kickoff, 2 fall in the same minute as it, and none is shown to be after it.** No row was
changed or graded again.

- **`captured_at` is our clock when ESPN was read.** ESPN gives no time for the book's quote. The stored `start` is
  the schedule file's and can be old: Auburn–Mississippi State (three captures) and Tulane–Rice really
  started 4¼ and 2½ hours after it.
- **20 were placed by ESPN's play-by-play**, whose first play comes after the capture. Against official box scores of
  19 other games that clock ran from 2.0 minutes early to 1.1 late, so a capture within that was not called.
  The thinnest one called, Colorado State–Utah State, is 1.3 minutes before the first play.
- **Two were placed by official box scores read for this**, both captured under a minute before kickoff:
  [Southern Miss–ULM](https://ulmwarhawks.com/sports/football/stats/2026/southern-miss/boxscore/16562) (19:32Z) and
  [Miami (OH)–Western Michigan](https://wmubroncos.com/sports/football/stats/2026/miami-university-oh-/boxscore/16869)
  (00:05Z).
- **Seven were too close for ESPN's clock.** The independent reviewer found their official box scores. The sites
  could not be opened from here, so those times are as supplied:

| Game | Captured | Official kickoff | Reads as |
| --- | --- | --- | --- |
| [Wake Forest–Miami](https://godeacs.com/sports/football/stats/2026/no-6-miami/boxscore/15010) | 17:06:13Z | 17:08Z | before |
| [FAU–East Carolina](https://fausports.com/sports/football/stats/2026/east-carolina/boxscore/24587) | 18:00:31Z | 18:02Z | before |
| [Southern Miss–Old Dominion](https://southernmiss.com/sports/football/stats/2026/old-dominion/boxscore/12381) | 18:00:31Z | 18:02Z | before |
| [North Dakota State–San José State](https://stats.gobison.com/custompages/fb/2026/ndsu12.htm) | 20:31:30Z | 20:32Z | before, by 30 seconds |
| [Oklahoma–Missouri](https://soonersports.com/sports/football/stats/2026/missouri/boxscore/15633) | 21:19:28Z | 21:20Z | before, by 32 seconds |
| [Tennessee–Texas A&M](https://utsports.com/sports/football/stats/2026/texas-am/boxscore/29984) | 20:03:37Z | 20:03Z | same minute |
| [Ohio State–Nebraska](https://ohiostatebuckeyes.com/sports/football/stats/2026/nebraska/boxscore/22224) | 17:11:45Z | 17:11Z | same minute |

- **Toledo–Buffalo is one of the 20.** ESPN's first play is 17:10:57Z, and the
  [official box score](https://utrockets.com/sports/football/stats/2026/buffalo/boxscore/24884), also as supplied, says
  17:10Z.
- **What this does not show.** Official times are to the minute, so the two calls by half a minute rest on nobody having
  rounded up. Nobody confirmed that any of these prices could be bet. Pages built without a commit can't be
  rebuilt.
- **What rests on the two left open:** one priced, graded pick, Tennessee −115, and the same price was
  captured 69 minutes earlier.
- **Why there is no cutoff at the scheduled time.** It would have thrown away at least 27 good prices of 29. What
  protects a price is ESPN dropping the odds at about the real start: the latest seen was 1.6 minutes after the first play.
  Our own code does not check (backlog 84).

**The defect found on the way, and fixed.** `odds_first_seen` could be taken from a price carried forward. When ESPN
drops the odds, a pick past the price cap has nothing to be held against, so its standout comes back, and the
store anchored it on its own last price. That made 9 of 265 anchors (7 college, 2 NFL), each reading as exactly no
movement. An anchor now needs a price the same run fetched. Run over the committed stores since the field began, the new rule
gives the same 256 anchors and none of the 9.

- **The nine stay in the store's history and the ledger**, and still count in both movement reports. Without them
  college is +0.31 points instead of +0.28, and the NFL −0.14 instead of −0.13. All four ranges include zero.
- **It is about whose fetch the price came from**, not whether the game had started. A feed that kept listing odds
  after kickoff would still be believed (backlog 84).

## The missing-records check (2026-12-28)

**Why.** Three records are gone for good if a day is missed: the forward test's morning predictions, the first Picks page
and the morning's paid prices. `tools/record_watch.py`, run by `record-watch.yml`, asks for them game by game for the last
two finished Eastern days. It can't bring a day back. It ends a fault after a day or two instead of whenever somebody looks.

**Two questions about the Picks record.** Whether every game has a primary decision, and whether that decision is the
morning's. The recorder calls the first page IT read primary, so if the 5 AM page is never read the 7 AM one is marked and
nothing is missing. A page that went up more than 15 minutes after the purchase, the life of its prices, is a later page.
One from before the purchase is no proof either. That the purchase's own page was read is shown by the recorder's `look` at it, or by a
decision from a page that went up in time with a card resting on that purchase.

**Three ways the first version passed with evidence gone**, found by the owner's reviewer before release and reproduced: a
game whose kind the feed left out (NBA season or competition type, college division) counted as excluded; a first page
from a minute before the purchase counted as the purchase's page; and a file with rows but none of the kind asked for
read as a record switched off. Unknown is now "could not tell", and only the site's own setting switches a record off.

**The same code over the past.** All 75 league days from December 3 to 27, of which 48 had a game that counts:

| Told | True? |
| --- | --- |
| College prices, December 12: the purchase matched no game | Yes. The one game, Navy–Army, was not joined |
| College prices, December 16: it matched 14 games, none of them that day's | Yes. South Alabama–Fresno State was not joined. **A check that the run worked, or joined something, passes this day** |
| NBA and college Picks record, December 22: the first page is from 8:18 AM, prices from 5:04 AM | Yes. The record began that day, after the morning |

No false one, and no "could not tell". Looking at two days a run, that is six red runs in 25. The schedule half was
also run on 476 league days, mostly of this season and last, playoffs and bowls included. Two were "could not tell": two days of 2024
on which cfbfastR listed a small-college game (Adrian, Defiance) with no division for either club. Its 2026 file has none.
Four postponed NBA games and one called-off college game in them were read right. No game moved or was called off while the
records were being kept, so **that part of the matching rests on made-up cases**. Settled schedules are kinder than a live
morning, so the replay does not show what a feed that lags would do.

**What the older alarm did.** The grading alarm in `deploy-pages.yml` gave 15 warnings in December, all false (the NBA Cup
final, and a college day with no games), as notes on green runs.

**What it cannot see:**

- A 5 AM page replaced, before the recorder read it, by another that went up while the same prices were good.
- Whether a page was right. It knows when a page went up, not what it should have said.
- Whether the first page is the morning's on a day when nothing was bought. It says so, beside the fault for the purchase.
- A row that is there and wrong in anything but its game, clubs and times.
- A game missing from both schedules. The NBA's second one is ESPN's month: the same host, so one mistake can be in both.
- A game called off with no row. It can't tell whether the row was due before the news, so it says so and passes.
- NBA playoffs and play-in, which the records don't count either (backlog 4). The same rule decides both, so a
  mistake in `is_counted_game` or `_is_fbs_matchup` that says "no" to a real game would hide it from both.
- That a morning's prices cover every game. One game of the day is enough; the rest are named in the log.
- Its own silence. If GitHub drops it for more than two days running, those days are never asked about, and nobody is told.

**What can make it red with nothing lost:** nflverse, cfbfastR or ESPN down through four tries, nflverse slow to list a
playoff game, a kind of NBA game not seen before, a college game with no division, or ESPN and the second schedule disagreeing. These say "COULD NOT TELL".

**The news travels by GitHub's own e-mail**, so it needs Actions notifications by e-mail switched on for the owner. GitHub
sends a scheduled run's to whoever last changed its cron line. Seen: the owner got one for a scheduled "Capture NBA prices" run that
failed on December 24, and that is confirmed. Whether anybody is mailed when a run the clock's bot started
fails is unverified. Until the check first fails,
that its own mail arrives is expected and not shown.
