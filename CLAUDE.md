# CLAUDE.md: working in sports-pulse

Read `README.md` first for what the project is and how the pipeline fits
together. This file covers **how to work here safely**: the invariants you must
not break, the conventions the owner expects, and lessons earned in previous
sessions.

## Start of every session

1. **Fetch before you trust the checkout.** Bots commit to `main` several times a
   day (grading, regenerate, training capture), and a stale clone has already
   caused one session to misdiagnose "missing" changes.
   `git fetch origin main && git log --oneline origin/main -5`.
2. **The history in a fresh container is shallow.** Run `git fetch --unshallow origin main`
   before any `git log`/`blame` archaeology. Bot commits drown out everything
   else, so filter them:
   `git log --format='%h %ad %s' --date=short | grep -vE "Regenerate stats|Grade yesterday|Capture MLB|Capture NBA|Refit NFL"`.
3. **The why lives in the code comments and PR bodies**, and in the dated notes
   further down this file. Before changing a threshold,
   weight, cron or guard, read the comment block above it. It almost always
   records the incident or measurement that set it.

## Commands

```bash
pip install -r requirements.txt                  # requests, PyYAML (Python 3.11)

# Python suites: offline, deterministic, run from the repo root; each prints "N checks pass"
python3 -m tools.verify.test_game_isolation      # per-sport store freeze vs. off-day clear
python3 -m tools.verify.test_slate_dates         # Eastern slate boundary, fall-forward window; empty-store grading exits; the overnight hold
python3 -m tools.verify.test_odds                # sticky price, OFF lines, bettability, CLV
python3 -m tools.verify.test_clv_first_seen      # write-once CLV anchor; report names every baseline, never pools them
python3 -m tools.verify.test_market_bands        # NBA hit rate vs the no-vig market chance per score band; latest run only; past-cap split
python3 -m tools.verify.test_line_shop           # credit budget, join, live expiry, offline snapshots, survey exclusions
python3 -m tools.verify.test_roi_lab             # replay, shadow models, paper decisions and settlement, expired quotes
python3 roi_lab.py                               # offline replay of model decisions
python3 -m tools.roi_dashboard                   # rebuild the Track record comparison data and report offline
python3 line_shop.py --publish site/data.json    # offline join from output/data.json into an existing site directory
python3 -m tools.verify.test_nfl                 # NFL tiers + grading (tie = PUSH)
python3 -m tools.verify.test_nfl_winprob         # NFL win probability: no leakage, price-blind, refit refusal, card line + row note
python3 -m tools.verify.test_nfl_calibration     # the refit's calibration watch: cannot reach the refit, no game graded by a version that had seen it, the lines, append-only
python3 -m tools.verify.test_nfl_live_inputs     # NFL live inputs: served equals graded, a quarterback's absence, return, benching, playoffs, conflicting reports; the starters line never names a man ruled out; schedule rows naming a man who sat; missing, empty or stale statistics, roster or injury report: unverified, no bet
python3 -m tools.verify.test_cfb_signals         # CFB fallback-tier gating
python3 -m tools.verify.test_cfb_schedule        # CFB schedule file: three tries at a temporary fault; one that lasts is raised, never an empty schedule or ESPN's ids; optional 404 as before; the store frozen
python3 -m tools.verify.test_cfb_grading         # CFB grading (tie = UNRESOLVED); ESPN page limit; unabbreviated sides; bowl-season dates
python3 -m tools.verify.test_epl_grading         # draw rules: wins double_chance, loses match_result
python3 -m tools.verify.test_epl_coldstart       # EPL below MIN_MATCHES
python3 -m tools.verify.test_epl_fetch           # ESPN month-window walk (one event once); sweeps all callers for date ranges
python3 -m tools.verify.test_season_phase        # postseason/preseason picks kept out of the regular-season record
python3 -m tools.verify.test_nba                 # NBA data layer: counted-game rule, postponed shells, Eastern dates, grading
python3 -m tools.verify.test_nba_live            # NBA picks: site scores what the backtest measured, config is the fit, builder
python3 -m tools.verify.test_nba_price_capture   # NBA price capture: pre-game only, change-only rows + run row, append-only
python3 -m tools.verify.test_nba_leaderboards    # NBA Who's Hot: DNP is not a zero, stats by key, Eastern days, last-5 window, all-or-nothing, minutes context, blank-minutes lines
python3 -m tools.verify.test_board_failures      # a sport whose boards raise: named in data.json's boards_failed, others publish, all-fail still raises
python3 -m tools.verify.test_stand_down          # stood-down sport: grades what its frozen store holds, else no row, no fetch
python3 -m tools.verify.test_backtest_season     # backtest_season exits 1 when it skipped every date
python3 -m tools.verify.test_workflow_clock      # the clock: crons read as YAML reads them, owed slots on real runs, no crash loop
python3 -m tools.verify.test_mlb_odds            # MLB price join (names, doubleheaders); moneyline-only market gate
python3 -m tools.verify.test_bet_board           # Track record's lists split at -200, Signal Score ranking, descriptive price bands, market legs and ROI
python3 -m tools.verify.test_evidence            # what kind of number each result is: one set of words, no return without a kind, only a BET is verified, the reports say it too
python3 -m tools.verify.test_prediction_cards    # Picks tab cards: whose chance it is, what earns BET, UNAVAILABLE is not NO BET, no guess stated as fact
python3 -m tools.verify.test_decision_log        # the Picks tab's record: before the start only, one primary decision a game, a bet only with proof it could be taken, passes apart, unclear = abstained, a moved game in either order, one ticket once
python3 -m tools.verify.test_learning_report     # weekly and monthly reports: luck is not a pattern, the owner's ten questions in order and two more, the furthest club against fair seasons, missing closing prices counted and never read as an answer, a drafted test registered before its games and suspended if it changes, a proposed rule beside what the page really recommended, at verified prices, over its own days only, at a bar fixed when it begins, read once; calibration as said against happened; nothing reads them
python3 -m tools.verify.test_parlay_boost        # boosted parlays: boost on winnings, no-vig chance, promo terms as hard lines, a leg at exactly the shortest price allowed and a ticket at exactly the lowest total, which ticket to suggest, never two sides of a game, a boosted single (Max legs)
python3 -m tools.verify.test_boost_log           # boost-ticket log: today's games only, pre-game, write-once a day, settles by side, void is not a win, shared-leg record, one record per leg rule, append-only
python3 -m tools.verify.test_caution_notes       # card cautions: NFL QB injury report, CFB early read (display only)
python3 -m tools.verify.test_cfbd_budget         # CFBD monthly budget: count survives every return, no call past it
python3 -m tools.verify.test_opponent_adjust     # CFB opponent-adjusted form (production since 09-26) + the walk-forward, paired harness
python3 -m tools.tokens.test_colorkit

# Browser suite (Playwright; Chromium is preinstalled in the cloud container)
python3 -m tools.verify.make_fixture && node tools/verify/run.js      # expect "0 failed" (703 passed on main, 2026-12-26); VERIFY_GROUPS="nfl starters" runs one group

# Pipeline (hits live APIs and REWRITES COMMITTED data/ files, so restore afterwards)
python3 generate_stats.py && git checkout -- data/
python3 signal_report.py --sport mlb --date YYYY-MM-DD --no-record  # read-only grading look
python3 signal_report.py --date D --rev <sha> --no-record           # grade from a past store
python3 -m tools.verify.test_price_checks       # noon, 6 PM and "Check prices now": reserve then mornings then schedule then the owner, never twice, the morning's file untouched, no key on the page, every game paid for found on its page or the job is red, a league that did not load is not a day off, an unchanged price is not a worse one at any price
python3 -m tools.verify.test_price_switch       # config.yaml as committed with the switch BOTH ways, through the real workflow files in a throwaway git world: off does nothing, the third added bet asks the same hour, one bet from the page to a corrected score and the reports
python3 -m tools.verify.test_price_study        # the 30-day study: plan and arithmetic fixed first, one recommendation one bet, morning only against all three on the same games, the owner's own apart, no verdict early, 3 bets a review, what was not collected is not evidence, no average without its count; later checks kept out of the registered rule tests
python3 -m tools.verify.test_incremental_value  # the plan for whether our model adds to the price: which games count and in what order, a day never run counts against us, no forecast sees its own week, not knowing is not zero, refuses to answer early; made-up rows on purpose
python3 -m tools.incremental_value --status    # how many games that plan has so far; never a weight
python3 -m tools.price_availability            # what fresher prices would cost and find, from our own records (read-only, offline)
python3 -m tools.moneyline_rules --nfl --paths  # the 2026-12-07 search for a positive-ROI moneyline rule (read-only; --nfl fetches nflverse)
```

**The browser job is pinned to `ubuntu-24.04`** (2026-11-11). `ubuntu-latest`
became 26.04, which the pinned Playwright refuses, and the job was red on
`main` from 2026-11-10 without running a single check. Move the image and the
Playwright pin together or not at all.

**CI runs every suite** (`.github/workflows/tests.yml`, since 2026-09-24) on each
pull request and each push to `main`: all `tools/verify/test_*.py` and
`tools/tokens/test_*.py` found by glob, with the network blocked by
`tools/verify/offline/sitecustomize.py`, then `git diff --exit-code`, then the
browser suite. So a new suite must be **offline** (a live request fails CI) and
must **not write committed files**. Still run the relevant suites locally before
pushing, and paste the real output and exit codes; CI is the backstop, not the
first check. Locally in a proxied container, reproduce the guard with
`env -u HTTPS_PROXY -u HTTP_PROXY PYTHONPATH=tools/verify/offline python3 -m ...`,
because a loopback proxy otherwise slips past it.

## Non-negotiable invariants

Each of these fails **silently**: the run stays green and the damage shows up
days later in an append-only file. Most have a test. Don't weaken them.

1. **Signal Scores are deterministic and price-blind.** No odds, line or market
   number may flow into `signal_core`, `betting_signals`, or `<sport>_signals`.
   `espn_odds.py` is display, filtering and CLV only. A model that follows the
   line destroys the only thing its record means.
2. **No AI calls in the pipeline.** `ai_insights.enabled: false`, the
   `SP_SKIP_INSIGHTS` env var and the `claude` CLI probe are three layers kept
   deliberately. The prose-generation code was deleted, so flipping the flag
   only un-hides old stored text. Don't reintroduce `claude -p` calls.
3. **Slate dates are Eastern.** Anything that names "which day's games" goes
   through `slate_clock` (`eastern_date`, `yesterday`). Never call `.date()` on the
   UTC `generated_at`. That exact bug lost two days of grading (2026-08-27/28).
4. **The games store (`data/insights.games.json`) is the graded pre-game snapshot.**
   - Once a slate has started, don't overwrite a store that already covers that
     date (`_games_store_writable`).
   - A sport whose builder **failed** keeps its partition **frozen**. A sport with
     a genuine **off day** has its partition **cleared**. Both yield an empty slate,
     and confusing them destroys what the grader reads.
   - If every sport fails, **raise**. Never write an empty `data.json` or store over
     a good one.
   - `odds` is **sticky**: a rebuild never replaces a stored price with `None`,
     because ESPN drops lines at kickoff. `betting_signals`/`standout` *are*
     rebuilt every run.
   - `odds_first_seen` is **write-once** (since 2026-10-29): both moneylines
     the first time a game carried a scored standout and a price for its side.
     It is the CLV baseline. Re-taking it on a later run walks the anchor to
     the close and credits the model with nothing; using the book's open
     instead credits it with moves that were over before it had an opinion.
5. **Per-sport isolation.** One feed outage must not take other sports down, in
   either `generate_stats.main` (leaderboards) or `_build_game_entities` (games).
   A sport contributes all of its rows or none of them.
6. **Append-only files stay append-only.** `data/signal_report_history.jsonl`
   and `data/training/*.jsonl` are never rewritten or reordered. Corrections are
   new rows. The ledger stores raw `observed` facts so grading rules can be
   re-applied. For each date and sport the ledger reader takes the latest run
   that recorded picks, or the latest of all if none did
   (`signal_report.latest_run_rows`). Gaps are
   written once, as explicit `no_store`/`no_picks` rows. Training capture is
   skip-if-present: the earliest pre-game snapshot wins.
7. **Grade before regenerate** in `daily-stats-and-grade.yml`. The store holds one
   slate at a time, and regenerating first grades today's gamePks under
   yesterday's date. **And neither before 04:00 Eastern**
   (`slate_clock.grading_hold`, since 2026-12-12): a run after midnight grades
   yesterday's late games PENDING, then rolls the store forward, and nothing
   can re-grade them. The daily job's first step holds such a run.
8. **Calibrated numbers are measured, never guessed.** Not every number is a
   calibrated one, though this used to say so (corrected 2026-12-26):
   - *Measured on completed games*, derivation beside it in `config.yaml`: weights
     and scales for the NFL, college, the EPL and the NBA, home shifts where one
     is used, and the reliability MLB's weights are multiplied by.
   - *Judgment informed by a measurement*: the pick thresholds (mostly "still names
     a side in a third of games", read off a measured table), signals left out for
     overlapping another, MLB's base splits, and the price caps (college's rests on
     11 picks and the NFL's is borrowed from it).
   - *Not validated*: the 0.30 taken off for a ruled-out NFL starter
     (`nfl_signals.py`), and MLB's scales and its 15 and 35 lean bars, which came
     with the first version and have no measurement on record.

   None of it makes a Signal Score a probability.
   To change one, re-run the relevant `*_backtest.py`, then
   update the number *and* its comment with the new evidence. The
   estimate-graded MLB record (totals vs. `implied_total`) is **not** a tuning
   target (see `signal_report.py`).
9. **CFBD quota safety.** `CFB_ALLOW_CFBD=1` is set **only** in
   `daily-stats-and-grade.yml`, because only that workflow commits
   `data/boxscores.json` (the per-(season, week) cache), and in the manual
   `cfb-backtest.yml`, which is hard-capped per run (`--cfbd-budget`, default 60)
   and keeps what it buys with `actions/cache`, so a rerun costs 0. Setting it
   anywhere else, especially in `deploy-pages.yml`, burns roughly 1,400 of the
   1,000 monthly free calls. Since 2026-09-26 the pipeline also counts its calls per UTC month
   (`cfbd_usage` in `data/boxscores.json`) and stops at `CFBD_MONTHLY_BUDGET`
   (700), leaving 300 for the backtest and logo scripts, which it can't see.
   Every run logs `CFBD calls -- this run N, YYYY-MM so far M of a 700 budget`.
   Any CFBD work outside the pipeline must count its own calls against that
   300.
10. **`deploy-pages.yml` keeps `permissions: contents: read`.** Write access is
    scoped to the workflows that commit. The push-deploy throttle uses
    `actions/cache` precisely to avoid needing write access.
11. **ESPN rejects `dates=START-END` ranges** (HTTP 400 since 2026-09-15). Use
    `espn_dates.fetch_window` (month keys, filtered locally). `test_epl_fetch` sweeps
    every ESPN caller for range-shaped requests. **And never ask for more than
    `limit=500`** (`espn_dates.SCOREBOARD_LIMIT`): above it the college-football
    scoreboard silently returns 25 events (HTTP 200), and with no limit a month
    stops at 300. Read events through `espn_dates.checked_events`, which raises
    on a full page. `test_cfb_grading` sweeps every caller for a limit over 500.
    **And in bowl season the college scoreboard ignores the date**
    (2026-12-15): every month key returns the same postseason block, and on
    12-13/14 the one-date requests did too. A caller that names a day keeps
    only events whose own Eastern date is that day
    (`cfb_grading.slate_from_events`), and refuses an answer whose games all
    fall outside it. See "Bowl dates" below.
12. **Caller-contract arity.** `generate_insights._build_game_entities` returns a
    3-tuple because `implied_total.py` unpacks it. Add new outputs as
    out-parameters (the pattern `team_entities` / `failed_sports` use), not as a
    4th return value.
13. **Sport semantics are rules, not accidents.** An NFL tie is a **PUSH**. A CFB
    tie is **UNRESOLVED** (bad feed). An EPL draw **wins** `double_chance` and
    **loses** `match_result`. NFL store keys are nflverse `game_id`s, re-keyed
    from ESPN. CFB team joins go through `_team_ref` (AF/AFA, BUF/BUFF).
14. **Odds API credit safety (since 2026-12-03).** The key is the owner's FREE
    one (500 credits a month; owner: "don't go wasting all 500 credits").
    `line_shop.py` makes at most one 1-credit `/odds` call per sport per
    Eastern day (write-once run rows; a call that FAILED leaves a row with its
    cost, and is made again only when it cost nothing, 2026-12-23), none for a
    sport with no game still to start, and none at or below `line_shop.reserve_credits` (150), which a
    FREE `/sports` call reads first. Name at most 9 books plus the reference:
    10 bookmakers count as one region, 11 cost double. `ODDS_API_KEY` is set
    in `daily-stats-and-grade.yml`, and for the later checks below in
    `price-check.yml` (one step), which `check-prices.yml` and
    `check-prices-now.yml` pass it to; anywhere else (especially
    `deploy-pages.yml`, which runs on every push) it would buy prices nobody
    commits. Ad-hoc probing from a session spends the same credits: the
    2026-12-03 build spent 2, then worked from the fixture.
    **Later checks have their own file and their own rules (2026-12-22,
    `price_checks.py`), and are off.** They write `data/price_checks.jsonl` and never
    `data/line_prices.jsonl`: the forward test reads that one from `main`, and its
    "one look a day" would have changed without a word of it changing. Order of
    claim on a credit: the 150, then every morning to come, then noon and 6 PM,
    then the owner's button, which stops 20 minutes before each scheduled check
    (11:54 by hand and 12:01 on schedule bought the same sports twice). Credits
    come back on the 1st (the provider's FAQ).

## Conventions the owner expects

- **Comments explain *why*, with evidence.** This codebase is densely commented
  on purpose: dates, measured numbers, incident references, and what would break
  otherwise. Match that density and tone in any code you touch. Don't strip or
  "tidy" these blocks, and when behaviour changes, update the comment's facts.
- **Every result says what kind of number it is** (2026-12-22, `evidence.py`):
  verified, hypothetical, forecast accuracy, against the market, or an estimate.
  Only a BET the Picks tab gave is verified, and there is none yet. Everything else
  called "ROI", "returned" or "lost money" in this file is hypothetical: a listed
  price nobody confirmed could be had. A new return in a payload needs `evidence` on it or
  above it, and on a page needs `data-evidence` and its label. The browser group
  `evidence` opens every fold on every tab and fails on one without. Don't use "ROI",
  "proven" or "unproven" on the page.
- **Measure, don't reason.** Verify claims against live feeds or real data
  before building on them, as PR #61 did when it measured ESPN's range rejection
  across nine widths. When scoping shows a feature can't work, say so; PR #61
  dropped a planned spread model after walk-forward tests.
- **Tests are sabotage-checked.** When you add a test, break the code it guards
  in each direction and confirm that exactly the expected assertions fail. Record
  this in the suite's docstring and in `tools/verify/README.md`.
- **Fixtures are real captured API data**, trimmed to the fields read and never
  hand-written. **Never read the live `data/` stores in a test**: the bot
  rewrites them daily, so a test seeded from them passes only while a league is
  in season (`test_game_isolation` and `test_bet_board` broke on MLB's first
  off day, 2026-09-28). **`data/nfl_winprob.json` is one of them**: the first
  weekly refit after the NFL repair (2026-12-22) failed 39 checks on `main` with
  nothing wrong. Pin `nfl_winprob.current_model` to
  `tools/verify/nfl_model_fixture.json`. Capture a fixture from a named commit instead. Where an edge case was never observed (postponed games), edit
  only the one field that branch reads, and document the edit.
- **No new dependencies casually.** Runtime deps are `requests` and `PyYAML`
  only. The feeds are fetched as plain CSV/JSON over `requests` on purpose
  (no nflreadpy, polars or cfbfastR). There is no `package.json`, and Playwright
  is used only by the verify suite.
- **Frontend is vanilla JS IIFEs** registering `SP.views.<name> = {mount, unmount}`
  and driven by `web/shell.js` (hash router: GitHub Pages has no SPA fallback).
  Script load order in `index.html` matters. `insights.css` is scoped under
  `body.insights-scope` because it collides with `app.css`. The league selection
  lives only in `sport-state.js`. Any new local CSS/JS file must be added to the
  deploy workflow's copy list **and** its cache-bust loop, otherwise the build fails.
- **Design tokens** are sourced in `tools/tokens/tokens.py` (audit:
  `python3 -m tools.tokens.audit`; preview: `web/tokens.html`).
- **Adding a sport** follows `docs/leagues.md`: a fetcher, entries in
  `SPORT_FETCHERS` and/or `GAME_BUILDERS`, a config block, `APPROVED_CATEGORIES`
  and `CATEGORY_META`, `team_meta`, logos, a grading adapter in
  `signal_report.SPORT_ADAPTERS`, a new `continue-on-error` grading step in the
  daily workflow, and a backtest before any weight ships. Register the sport
  first and activate it in a separate step.
- **Workflows**: every cron entry, timeout and `continue-on-error` has a
  measured reason in the file header. Only MLB's grading step is strict.

## Git / PR workflow

- Work on your `claude/...` branch. The owner (RyanBuckley21) reviews and merges.
  Don't open a PR unless asked.
- `main` moves under you (bot data commits). Before opening or updating a PR,
  **merge** `origin/main` in (don't rebase shared branches). Conflicts in
  `data/*.json(l)` almost always resolve to **main's** version, because CI owns
  those files.
- Don't commit regenerated `data/` files from a local run unless the change is
  specifically about them (e.g. a deliberate backfill; see `dd3f8a0`).
- PR bodies in this repo are long-form: the problem with its measured evidence,
  what changed, what was deliberately *not* done, and test results with check
  counts. Follow that pattern.
- **Every PR updates `CLAUDE.md` and `README.md` before it merges** (owner's
  standing request, 2026-09-26). Put the docs change in the PR itself, not in a
  follow-up, so `main` is never ahead of its docs:
  - README: new tabs, files, commands and behaviour a user or reader sees;
  - CLAUDE.md: new suites in Commands, new invariants or conventions, and the
    "Known drift and open items" section (add what the PR left open, strike
    what it closed).
  If a PR changes neither, say so in its body.

## Lessons from previous sessions

- **Report evidence, not verdicts** (`docs/dev-notes.md`). Paste actual output
  and exit codes. A non-zero exit stays unresolved until it's explained. Kill
  background servers **by PID** (`srv & SRV=$!; kill $SRV`), never
  `pkill -f <pattern>`, which killed its own shell once (exit 144).
- **Sabotage checks can be fooled by stale bytecode.** Python trusts a cached
  `.pyc` whose source has the same **size** and the same **mtime second**. A
  same-length sabotage (`>= 2` → `>= 1`) restored with `cp` inside one second
  leaves the sabotaged bytecode running against the restored source, so the
  restored code "fails". It happened on 2026-09-25. Run sabotage loops with
  `PYTHONDONTWRITEBYTECODE=1`, or clear `__pycache__` before trusting a
  post-restore run.
- **"Nothing threw" is the common failure mode here.** Past bugs (UTC slate
  date, `OFF` odds read as missing, EPL's nine-day outage, unreachable CFB tab,
  rest_diff suppressing NFL week-1 fallbacks) all ran green. When touching
  pipeline logic, ask "what does this do on an empty or failed input?", then test
  that.
- **GitHub's scheduler is unreliable**: runs are 3–9h late, and some days all of
  them get dropped. Design for it (redundant crons, cross-workflow alarms,
  freeze guards). Don't assume a cron fires on time. **Since 2026-12-06
  `clock.yml` fires the crons** (`workflow_clock.py`): a chained job reads
  every workflow's own cron lines and dispatches each slot with no run, because
  a `workflow_dispatch` is not delayed. The cron lines stay the schedule, so
  edit those, never the clock; a new scheduled workflow with a
  `workflow_dispatch` trigger is driven automatically. Every driven workflow
  must stay safe to run twice per slot (GitHub's own late firing still
  arrives, and since the clock it can arrive ~13 hours late, after midnight
  Eastern; see "The overnight hold" below). To stop the clock, disable the workflow; cancelling a run past 30
  minutes dispatches its successor.
- **Bot pushes made with `GITHUB_TOKEN` do not trigger other workflows.** That's
  why `deploy-pages.yml` also listens for `workflow_run`.
- **Hit rate ≠ edge.** The NFL picks don't beat the closing line (PR #56). CFB's
  record was inflated by −3000 favourites, hence the bettability cap of −1000
  (break-even 0.9091). Don't present accuracy as profitability.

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

**Prices and the Track record page** (`bet_board.py`, `web/insights/bets.js`; it was the
Bets tab until 2026-12-24, and older notes below still call it that). Both lists
sort by descending Signal Score. Ties use matchup, with lower break-even
first for tied parlay pieces. The ten-point price band describes graded
picks in that sport. At 30 results the record gets `proven=True`, a sample
size label only. It never changes rank and `gap` stays `None`. NFL cards and Bets rows
warn when a starting QB is on the injury report short of Out
(`fetchers.nfl.qb_availability_note`); that warning is **display only**.

**Shadow models and forward results.** NBA, NFL and CFB challengers run
alongside the price-blind live models. Each has its own failure handling.
A missing challenger must leave the live pick intact. The daily job runs
`python3 roi_lab.py --capture` after line shopping. It rechecks the quotes
and records decisions including passes. Keep `data/paper_decisions.jsonl`,
`data/paper_promos.jsonl` and `data/paper_results.jsonl` append-only.
`tools/paper_tracking.py` freezes promos and records outcomes.
`tools/roi_dashboard.py` builds the comparison for Bets. Keep simulated
replays separate from forward results. Testing many variants can produce
a lucky winner. Require independent forward evidence before promotion.
See `SPORTS_PULSE_REVIEW.md` for the comparisons and uncertainty.

**Paper-tracking fixes (2026-12-22), from a review of the betting logic:**
- **One feed down no longer blocks every sport.** All three settlers (paper,
  boost log, line shop) save after their whole loop, so one sport's error
  discarded the others' results on every run. `boost_log.adapter_resolver` now
  catches a slate it cannot read, leaves that sport's games open and warns.
- **NBA box scores have their own slot, 09:20 UTC.** The net, garbage and paint
  models need last night's summaries before the 10:00 run freezes the day's
  comparison. No cron entry fell between 11:20 PM and 8:20 AM Eastern, and on
  8 of the 23 mornings 11-29..12-21 no late run filled the gap.
  `capture_nba_replay` also holds until 4 AM Eastern: a 00:20 run could mark
  the night done with a West Coast game unfinished. A missing summary now warns.
- **A pass names its gate.** "Outside reference range" (Pinnacle's price is
  outside −250..+100) and "Line pulled" were both logged as "No fresh pair".
- **One usable observation per game per Eastern day.** Repeats were 78% of the
  file; `compare_forward` gives the same answer without them on all 548 rows to
  12-22 (90 kept). **Usable means offered**: a game held back for its starter
  keeps being logged until a fresh quote comes after the hold, and so does one
  picked on an earlier day (`usable_quote`; found by the owner's reviewer
  2026-12-23, before any such row was on file).
- **Still true: the paper rule will almost never pick.** It needs a 3% modelled
  return (2 of 283 replayed picks) and a DraftKings price better than
  Pinnacle's chance (0 of the 66 graded leans with a snapshot). The gates were
  left alone. Do not read its empty record as a result either way.
- **Open:** a wrong cron order fails `test_roi_lab`, but if the 09:20 slot
  itself fails, those three models still miss that day (with a warning).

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

**The offer calculator and its private journal (2026-12-24, inside Parlay; `#/offer` opens it
there from inside the app; `web/insights/offer-math.js`, `offer-journal.js`, `offers.js`).** One DraftKings
boost in dollars, with his stake, the offer's stake limit and its two winnings caps,
checked against his slip. Owner-approved as a limited first version. Rules that must hold:

- **It describes and never recommends.** Five readings: positive, positive but gone with
  the allowance, negative, does not fit the offer, not enough information. BET, NO BET and
  UNAVAILABLE stay Picks' words and are printed per leg by `SP.picks.tag`. The owner turned
  down "Worth using (estimate)" on DraftKings' own prices.
- **Corrected 2026-12-24 after the owner's reviewer read `8ed5572`** (all findings
  reproduced there first; browser groups `offer slip` and `offer record`). The lesson: *a
  figure somebody typed belongs to what was on screen when he typed it.*
  - **Slip figures are held to their ticket** (`basis`, `settleSlip` in offers.js). +375 and
    $165.45 left from three legs made two legs worth $27.54, not $5.97, and saved as a bet.
    Each is cleared when what it rests on moves, whatever moved it, and checked again on the
    tap that saves. Never clear by event: the game that starts by itself has none.
  - **Nothing is worked out from figures that do not belong together** (`offerMath.clash`),
    from a stake that is not an amount, or, with the boost, for a ticket that does not fit.
  - **Picks' answer is for Picks' price.** `tag` takes the price printed beside it and will
    not repeat BET or NO BET next to another. The minute timer redraws labels: it must too.
  - **"Highest" is of the tickets checked.** $25 at 100% on up to four legs names three worth
    $15.17; four are worth $15.30 and were not tried. The owner wants it said, not searched.
- **Corrected again the same day, on `d5fb2d9`** (same reviewer, all four reproduced; groups
  `offer limits` and `offer count`). The lesson: *an allowance made for rounding is not an
  allowance for anything else, and "newest wins" is not a rule for money.*
  - **`offerMath.share` is the one place a payout is divided** between ticket and boost, and
    the one judge of whether the offer can have paid it. A typed limit is exact to half a
    cent, and cents over the boost's come from the odds' rounding, so they are the ticket's.
    One allowance of 3% or 50 cents used to cover the limits as well, and $80 typed for a
    $78.25 payout was worth +$0.41 instead of -$0.15.
  - **Refused on the slip is not refused in the journal.** A real receipt that contradicts
    the offer is asked about once and kept on the second tap. Its money counts and is not
    split (`own` and `promo` null): no boost is ever said to have cost $25.
  - **The payout rests on the total odds typed too.** With no legs they are all there is.
  - **A restore keeps what is here, adds what is missing, and says where they disagree**
    (`meet`). The newer copy used to replace the other whole, bet and all, and a bet in an
    older file was "already here". Don't make this a sync.
- **And a third time, on `ebb2f9d`** (three findings, all reproduced; same two groups). The
  lesson: *a tolerance has to come from what it is for*.
  - **The 3% or 50 cents is gone. Rounding moves a printed number by less than one, whichever
    way it goes, and that is the whole allowance** (`apart`, `reach`): the total typed less
    than a point from what the legs make; the payout what the terms pay a point either side of
    that total, the boosted odds on to the next whole number, and a cent. With 10% on $25,
    $80 had passed for $78.08; $3.60 for $3.12 on $1; +193.42 for the +200 an offer needed.
    It was too tight as well: held to $5 it refused $78.50, which is what a book that takes the
    boosted odds up to the next whole number would pay.
  - **Nothing here assumes how DraftKings rounds.** It was not known then. Since 2026-12-26
    its own articles show a parlay's total rounded DOWN (33 of the 34 that can tell; evidence at
    `parlay_boost.own_price`), never to the nearest. The allowance was not narrowed: how it
    rounds BOOSTED odds and the payout is still unseen. The lowest total odds are met by the
    total DraftKings shows, never by one worked out here a fraction below.
  - **A bet the offer does not explain is counted and not split**, whatever is wrong with it:
    the payout, the stake, the lowest total (+200 where it needs +300 credited the boost $25),
    its legs, or odds its legs do not make. `split` judges it from the bet and the terms at
    every read, so no flag is stored.
  - **That prices were typed is a fact of its own** (`began`, the first time), not read off a
    preview: with no ticket that fitted there was no preview to read, and the offer came back
    from a resume or a reload as "no current prices were typed". The prices are never kept.
- **A chance needs both sides at prices under 15 minutes old.** Most visits have none, so
  it names games to look up and asks for the prices. It still says what a ticket pays and
  needs. Pinnacle's chance is used only while the morning's snapshot is itself current:
  retyping an unchanged DraftKings price at 5 PM must not bring it back.
- **Three limits, three meanings**: `maxStake` on the stake, `maxExtra` on what the boost
  adds, `maxWin` on everything won without the stake. A cap changes which ticket is best,
  which is why this is not `suggest` in bets.js. With no cap the two must agree, and a
  check holds them to it. `suggest`, `parlay_boost.py` and `boost_log.py` did not change.
- **The 2-point allowance is a sensitivity test**, never "a range" or proof.
- **The journal never leaves the browser** (`localStorage`, key `sp.offers.v1`). This
  repository is public: no offer, stake or result of his may be committed, logged or put
  in a fixture. A check fails on any request the page makes.
- **The first finished comparison of an offer is the one that counts**, with its source, and
  "nothing fits" is one (`final`). The page's own current prices finish it by themselves
  (`by: page`, the independent morning benchmark). Typed prices are a preview until he taps
  **Done entering prices** (`by: done`): they come a game at a time, and HOU, LAL, STAN, LIB
  counted $4.25 where STAN, LIB, HOU, LAL counted $5.73. Done waits for every game started
  and counts only what was on screen. An offer never marked done is in the summary as that.
  A later answer is kept beside it (`latest`) and is in no total. Nothing is saved after its first game
  or the offer's end, whichever is sooner, and one dated later is dropped, on a restore too.
- **A bet is in dollars only when `confirmed`**: stake, odds and payout all typed off the
  slip. Anything else is used, unsettleable and in no total until he types them.
- **A suggested ticket counts once every leg is marked, and never with a game called off**,
  win or lose. How many are not settled is printed beside the total. Bets and suggestions
  are settled by separate taps. The same ticket counts once; tickets sharing a game are one
  set. Winnings are split in cents once (`offerMath.split`).
- **`tools/verify/offer_fixture.json`** is the real board of 2026-12-23 at 5:04 AM ET. On it
  the reviewer's figures, worked out before this code existed: ORST + UL $5.92 and $3.74,
  with LIB $6.31 and $3.14, and $2.18 with the extra capped at $25.

Open on it:
- **Not used on a real iPhone yet**: the share sheet, the date field and Safari deleting
  saved data were checked in Chromium or not at all.
- **An independent chance lasts about 12 to 14 minutes a morning** (12-24 to 12-26). Any other time it is
  DraftKings against itself. Typing a second book's two prices would fix that.
- ~~Terms are typed in two places.~~ **One since 2026-12-24**: the calculator's offer is the
  one on the parlay, and Picks' verified answer to a boost reads it too.
- **Two readings of the small print are assumed**: lowest total odds is before the boost,
  and a cap on total winnings leaves the stake out. No real offer has been read yet.
- **A wrong sign on a near-even game is not caught** (+105 and −113 is a possible pair).
- **Done is his to tap, and he has seen the answer by then.** He can add games until one looks
  good, or leave a poor one unfinished. Nothing has been played, so it is not hindsight, but
  the counted tickets are "the best of the games he chose to price": `from` and `of` are kept
  with each and the unfinished are counted. Read a record with many unfinished as partial.
- **A bet or a pass saved without Done has no counted comparison.** The page warns first. He
  may prefer that saving the bet finishes it; that is his call.
- **How DraftKings rounds a payout or boosted odds has not been seen.** A total before the boost
  has (2026-12-26, 76 three-leg parlays and a two): the plain product rounded down, legs not rounded first
  (two-place legs explain 40 of 77 printed totals, whole prices 74). If a longer ticket ever does
  come out more than a point off, the slip says so and will not save it; "I used it" in the
  journal takes it. The first real slips settle this. A payout UNDER the terms is still taken, with a warning, as agreed
  before: a limit nobody typed does that, and it can only lower the estimate.
- **A mark or result cleared here comes back from a file that has it**, and one offer entered
  on two phones is two offers.
- **Correcting an offer's terms starts its comparison over** (logged in the entry, and only
  before the first game).
- **`boost_log.settle` still counts a void beside a loser as a loss** (docs/backlog.md 11).
- **Underdogs, kept for later, on purpose not used.** On 17 stored mornings (12-03 to
  12-23) with a 50% boost, two legs up to +200 were stated at +34.9% per $1 (+22.1% with
  the allowance, cashing 18%) against +26.3% (+17.2%, 30%) for two legs up to +100. The
  allowance has never been measured past +100, and proportional de-vig over-rates sides of
  +200 or longer by 1.4 points. Measure that before moving `SUGGEST_LEG_MAX_AMERICAN`.
- Deferred by the owner: overlapping-ticket optimization, the chance that every ticket
  loses, reading offers automatically, bonus bets, same-game parlays, other books.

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

**Two questions in five seconds (owner, 2026-12-24; `picks.js`, `parlay.js`).** "Who should I
pick?" and "What's the suggested parlay?", on an iPhone. The app opens on Picks, which has two
halves, Winners (`#/picks`) and Parlay (`#/parlay`). Bets left the tab bar: followed inside the app,
`#/bets` opens Parlay, `#/offer` the boost calculator in it, and the records are on `#/record`. **A cold
launch lands on Picks whatever its address** (`shell.js`, `start`; true of every tab before too), so a
bookmark of `#/bets` does not open Parlay. An earlier report said old links all did. On the Christmas
Day slate at 390 px, no boost entered, Picks and Bets were 5.7 phone screens and 954 words;
Winners and Parlay are 2.3 and 313. With a 50% boost: 7.4 and 1,066 against 2.6 and 390. Front end only: no
Python, payload, record or study changed. Rules that must hold:

- **One chance a game, the recorded one**: `sides[k].market`, the books' average, DraftKings'
  own as the fallback. A DraftKings-only number was proposed and **the owner refused it**: the
  page must show what `decision_log` grades.
- **A label is a reason** (`WORDS` in picks.js, by `code`). UNAVAILABLE is not printed anywhere;
  it is still the word on record, in `data-status`, beside `data-code`. A new code in
  `prediction_cards.py` needs words, or the browser suite fails.
- **"No bet at 5:04 AM" needs `bet.then`**, which Python writes only when everything had been
  checked. Never infer one from a time or a price.
- **Green is a verified BET and nothing else.** A positive estimate is not green.
- **The suggested parlay** is the likeliest ticket of the day's likely winners, one a game, whose
  WHOLE return is 2x the stake (or 3x, 5x). `likeliest` is exact: a check holds it to trying
  every ticket. It is never forced, never a bet, and has **no record**: do not print one. An
  18-ticket replay done while designing it used DraftKings-only chances and says nothing.
- **A gain names the time of its odds** ("at 5:02 AM odds"), because most are hours old.
- **Verified and estimated stay in two boxes.** The boosted ticket on screen is this page's
  estimate. The other box is `SP.picks.boost`, which `decision_log.boost_answer` mirrors, and
  its ticket is often a different one: its heading says so. A cap on winnings, which that
  search never sees, can take its BET away (`limits`) and can never give one.
- **Corrected 2026-12-24 after the owner's reviewer used `579e813` on that morning's prices**
  (all reproduced; browser group `parlay offer`, on `christmas_eve_fixture.json`). The lesson:
  *a rule kept by not listing something is not kept*, and *an answer is for the prices it was
  given at*.
  - **The offer's day is asked in `offerMath.misfit`**, so the ticket, the slip, the question
    before a receipt is kept, and who gets the winnings all have it. It was kept only by hiding
    other days' games, and a ticket made by hand put December 24's boost on Christmas.
  - **An offer keeps its own day when it is corrected** (`dayFor`). Changing the stake with
    another day on screen used to move it, unsaid.
  - **A receipt the offer does not explain takes the slip's teams with it** when they make the
    odds typed; a bet with no teams was credited to the boost. One saved without teams is still
    split on its money alone.
  - **A price typed for a game behind a verified answer, either side, or a slip of that ticket
    that disagrees, withdraws it** (`withdrawn` in parlay.js). It only takes away. `SP.picks.boost`
    is never told of a typed price: Python mirrors it. Typing the checked odds again brings the
    answer back until it expires; another game's price does nothing.
  - **Capped figures are worked out before the answer is**, expired ones too.
- **Corrected again the same day, on `0401c29`** (same reviewer, all reproduced; same group). The
  lesson: *a whole number off a slip is held to a ticket by rounding, and money by the cent*.
  - **The payout on the slip decides** (`SP.offers.against`), at the checked chance. The page
    compared what the typed ODDS work out to with the exact ones: +226 for +225.81 kept BET over
    a slip paying $65.28 on $17, which loses, and +330 for +330.44 took BET from the page's own
    $59.53. Whether figures belong together is still `offerMath.share`'s and `clash`'s to say.
  - **More than the stake, never the same** (`beats`, `leastBack`, `leastOdds`): one line for the
    withdrawal and for the least the page says to take. $65.36 on $17 beats it and is +284.47;
    the least whole-number price is +285. Print both, and don't derive one from the other.
  - **A BET is good until its prices or its offer run out**, whichever is first, and goes on the
    second (`runsOut` in parlay.js), not at the next tick of a page timer.
  - **A BET is described by the figures it was judged on** (`checkedBoost`; his next review, of
    `a3e6ed7`). With the extra held to $10, $15 and $17 on the slip were worth +2.1% and +0.05%
    and the box said the offer's +10.8% and $38.45 on $10. The slip's stake, payout, odds, return
    and least payout go together or not at all, and the offer's are named as the offer's.
- **`SP.bets.suggest` stays though nothing draws it**: it is `parlay_boost.suggest`'s copy, the
  verified answer is built on it, and the morning's reference log grades the same search.

Open on it:
- **Not seen on a real iPhone.** Checked in Chromium at 320 to 440 px.
- **Odds are as old as the last deploy**, and the comparison is from 5 AM. Refreshing ESPN's
  prices from the page, and logging the suggested parlay each morning, were both deferred.
- **Games are taken as independent**, and nobody has measured the suggestion.
- **"Best value" and "bankroll growth" tickets are no longer drawn.** They are still logged.
- **A single game's label on Winners is not withdrawn by a typed price.** It is for the odds
  printed beside it, and the slip already refuses to repeat it beside others (`tag`).
- ~~A −155 floor refuses a leg at −155 in the verified search.~~ **Fixed 2026-12-26**: the leg's
  American price decides (`parlay_boost.shorter_than`, `shorterThan` in bets.js), because the
  board's decimal is rounded to six places. **Never compare that decimal with an exact price,
  nor a product of them with a total** (−300 and −200 paid "under +100"; `own_price`, `ownPrice`,
  the same day). The tolerance stayed at 1e-9: at 1e-5 it lets in tickets that are short.
- **When an offer ends, the page drops the boost and the reason is folded away**: "That offer has
  ended" is inside the closed calculator.

**The Picks tab (`prediction_cards.py`, `web/insights/picks.js`, 2026-12-22).**
One card per game, answering who should win and whether to bet as two separate
questions. Display only: it reads finished scores and prices, and `data.json`
gains `insights.picks`. Rules that must hold:

- **Every chance names its owner.** The NBA and college have no validated chance
  of ours, so theirs is the market's, in words, on the card. The Signal Score is
  "x/100, a strength rating" and never carries a percent sign.
- **BET is hard to earn and lapses.** A DraftKings price in −250..+100,
  confirmed within 15 minutes, with value left against Pinnacle AND the average
  of the other books after `ALLOWANCE` (2 points) comes off each. Our model
  disagreeing with the market is never a reason. In real use expect none: 0 of
  78 sides on the 12-20 replay.
- **The books' average is used only while DraftKings' price is unchanged since
  that snapshot.** An average from before a quarterback was ruled out, against a
  price from after it, prints a large value that is not there.
- **UNAVAILABLE says which thing is missing, each by its own code (2026-12-23).**
  `no_pinnacle`, `no_draftkings` (it had no price when the others were bought),
  `prices_disagree` (it has moved since), `comparison_expired` (the oldest price is
  over 15 minutes old), and `price_not_confirmed` for the rest: the page could not
  read DraftKings' price again. That last one used to cover any reason: on 12-23 six
  NBA games Pinnacle had not priced blamed DraftKings. The 12 sides on file keep that
  code, and their row's empty `market.pinnacle` tells them apart. Decided by
  `prediction_cards.stands` and `missing`, **never in `bet`: it is in the fingerprint of
  `no-allowance-2` and of the price study**, and editing it suspends both. `gap` and
  `consensus` are in the dated rule's own digest (`test_learning_report`).
- **Three words, one meaning each (owner, 2026-12-22), for singles, boosts, the
  site, the record and the reports.** BET: every requirement checked and met. NO
  BET: everything needed was checked, and it failed. UNAVAILABLE: something needed
  is missing, expired, contradictory or unconfirmed. So NO BET needs the same proof
  as BET (another book, DraftKings' price unchanged, 15 minutes), lapses with its
  prices, and leaves its last answer beside it (`then`). `prediction_cards.LABELS`
  is the version of these meanings; `RULE` did not change (400,000 made-up cards,
  the same ones a BET).
- **Only Picks recommends.** The Track record page is not advice: every row repeats Picks' word
  for that side, tickets are "Hypothetical", and `SP.picks.boost` answers the same
  promo above them, by the function `decision_log.boost_answer` mirrors.
- **Two models, two names.** "Win Model" is the NFL's chance, "Signal Score" the
  0-100 rating. Never "our model". `card["split"]` is set only when both name a
  winner and they differ, and Picks, Track record and Games all print it.
- **A boost needs terms typed today and prices under 15 minutes old, and each
  leg meets a single's standard**: another book behind its price, the lowest of
  its references as its chance, and the allowance off that. On the fixture the
  ticket is worth +10.5% here against the +24.1% the reference search states. The first cut put
  PIT −142 on a BET ticket while PIT's own card said no other book could vouch
  for the price.
- **No guess stated as a fact.** The first cut listed "JAX's starting
  quarterback is out" as a reason on the card that called him unverified, though
  every field was right. The final previews found it again on NE at NYJ, whose
  only evidence was week 15's status carried forward. Read the drawn card.
- **A factor must read the way it points.** Today's NFL fit gives the defense the
  opposite sign, so no defense reason is printed for the NFL.

Open on it:
- **BET cannot appear on most visits.** Prices are bought once a day, and a
  comparison is good for at most 15 minutes from its oldest price stamp ("How a
  comparison runs out", below). Since the three
  words were fixed, NO BET cannot either: the rest of the day is UNAVAILABLE.
- **The allowance and the records were measured on closing prices**, and the
  average is taken from the morning's.
- **It does not read the independent reviewer** (`experiment/review.py`, in
  the forward test's pinned commit and not on `main`), on purpose while that is on trial. The "Against" line has its own,
  simpler rules.
- `MARKET_HISTORY`, `MODEL_HISTORY` and the rest are frozen counts. Re-run
  `experiment/research/card_history.py` after a season, and after any refit that
  moves the win model.

**Later price checks and their 30-day study (2026-12-22, `price_checks.py`,
`price_study.py`; owner-approved, BUILT AND SWITCHED OFF).** Noon and 6 PM Eastern and a
"Check prices now" link, on the free plan. To start: set
`line_shop.extra_checks.active: true`. The next run writes the first day (tomorrow) to
`data/price_study.jsonl`, and every extra check stops by itself 30 days later.

- **Corrected the same day, before anything was bought** (owner's reviewer: 10 failed
  assertions, 2 policy concerns, all reproduced on `81f79bf`). The lesson in all of
  them is one: *missing was read as an answer*. No bets because no check ran was "no
  improvement"; no closing price was "not better decisions"; three cards gone was
  "recorded"; no price read was "still good". Whatever you add here, ask what it says
  when nothing came back.
- **Corrected again on 2026-12-23, still before anything was bought** (the same reviewer:
  11 more, all reproduced on `dd5d250`). The rule that came out of it: *an answer belongs
  to a check only when its own record proves it*.
  - `decision_log.purchase` names the paid check behind every price, from the receipts
    (both price files), and never one whose price outlives it. What
    cannot be named stays on record and is in no comparison (`check_unknown` in `decision_log.audit`,
    `price_study.unplaced`, a blank page in `learning_report.one_look`).
  - **One question, one function**: whether a check is whole is `price_checks.held`, asked
    by the recorder, the job and the study. They used to ask apart and disagree. A page that
    went up after the prices ran out is a hole too.
  - **Added is not missed.** `added_bets` is the owner's list and the third-bet trigger.
    `missed_bets` is those whose 5 AM page of the same day had a verified NO BET.
    `compared`'s `same` means both answers verified, never both bought.
  - **An answer is held to what it was for, 5 AM's too** (`wanted` on every run row). An
    empty one on a day of games is `partial`. A morning row without `wanted` (all of them
    up to 2026-12-22) is lost: "its own record does not say enough to judge it".
  - **Nothing after a purchase may raise** (`line_shop.bought`, for both paths): a bad
    event costs that event, a bad answer that league. `charge` on a failed row is
    `charged`, `free` or `unknown`. The next run's free balance settles `unknown`, and
    when it cannot, the league is not bought twice.
- **And a third time that day** (the same reviewer: 5 findings, all reproduced on
  `b7a730e`; `test_price_study`, `test_line_shop` and `test_price_checks` pin each). *A label
  is not evidence, and nor is an estimate of ours*.
  - **A receipt is the game, the side's DraftKings price, Pinnacle's chance and the time.**
    The league and the minute used to do, so a bet counted with no receipt for its game, with
    one at -150 for a card at -112, and on a page up before the purchase. The page's own list
    of its checks proves nothing now. DraftKings moving after a purchase is still not a hole:
    the page then shows no confirmed price.
  - **`one_look` checks the 5 AM label against `line_prices.jsonl`** before the registered
    tests see it. `None` for the prices means "labels only" and is for tests; an empty file
    proves nothing. The tests' own code did not change (`method` f7db5b6affe5c583).
  - **`line_shop.Purse` keeps the provider's balance apart from what we allow for.** They
    were one number, so an unknown cost hid the next league's charge and it was bought twice.
    `credits_left` on a row is only ever the provider's, or None. `cost_from` on a run row is
    `balance` or `assumed` when the answer did not name its cost.
  - **Two calls lost in one job, one of them free, and neither is bought again**: the
    balance shows that one was charged and not which. A missed check costs less than one paid
    for twice.
  - **`closing_prices` asks first for whoever was left out last time** (`turn` rows in its
    file). `MOST` (60) counts requests, not games.
- **Day 30 ends all of it, the owner's button too** (his decision, 2026-12-23;
  `price_study.closed`), with the switch still on. The review link stays until the last
  report is written, and a later edit to the study's code no longer turns a run red
  (`price_study.over`). **`check` asks `due` again before every paid request**, by the clock
  at that moment: waits between tries run to minutes, and a tap at 11:59:55 PM bought two
  leagues on day 31. There is no extension: `register` and `begin` refuse a second start,
  so going on is a new study, and needs his word.
- **Both positions of the switch are tested** (`test_price_switch`, `price_job.py`).
  Never read `extra_checks.active` in a fixture: `price_day.OFF` and `ON` are the two.
- **A check is on record only WHOLE** (`decision_log.looks`: `expected`, `absent`,
  `complete`; `price_checks.holes`). One that is not is published and read once more,
  then is red, and the study counts it as lost.
- **An empty league is not a day off until something says so.** The build names the
  leagues that failed (`insights.games_failed`), and a game 5 AM priced that is gone
  from the noon list is `not_loaded`. Found rereading this, after the review.
- **Four findings, never two** (`price_study.finding`), and every average carries its
  count (`worth`). `became` says what happened to each scheduled check.
- **The third added bet writes `reports/price-checks/review.md` the same hour**, warns
  in the run, and deploys the page again with a link to it.
- **There is no evidence that it helps.** 0 of 2,665 in-range prices cleared the betting
  rule on 15 mornings. The plan says when to stop, and stopping is the likely end.
- **The plan and the arithmetic are digested** (`price_study.method`). Editing any
  function it lists, `prediction_cards.PRODUCTION` or `learning/price_checks.json`
  suspends the study and stops the buying. Before its first day, file a correction
  (`python3 price_study.py --register` adds a row); after it, that is a new study.
- **Two workflows on purpose.** The clock takes any run since a slot as that slot's run,
  so a tap at 12:01 would have cancelled noon. For the same reason a SKIPPED run no
  longer stands for its slot (`workflow_clock._counts`).
- **The job checks out `main`, never its own commit**: a queued run otherwise misses
  the rows of the one before it and buys twice.
- **A dispatch with the job's token wakes nothing**, so the job starts the deploy, then
  the recorder, then checks its own row is there (`--recorded`) and is red if not.
- **`look` rows** in `data/decisions/`: what a page said of every game at each paid
  check, or `missed`. `news()` also writes a row when a BET rests on a newer check.
  One bet a game still (`games`).
- **`learning_report.one_look`** keeps these pages out of the registered rule tests.

Open on it:
- **Only the switched-off path has run in Actions**: `check-prices.yml` 28 times from
  12-23 to 12-26, buying nothing each time; the button and `follow-bets.yml` never.
  After switching on: the first run writes `begin` and
  buys nothing; the next day read the noon run's summary, and that the recorder has a
  `look` row for it.
- **Credits return on the 1st; the hour is not given** and has not been seen. On a
  month's last day taps are held to the whole next month's checks as well. Left open:
  if they return after 10:40 AM Eastern and every spare one is gone, that morning goes
  without its check.
- **A game postponed after 5 AM looks like one that did not load**: that league's noon
  check is short by it, or red if it was the only one.
- **How a comparison runs out, and whether a 5 AM page beats it.** It ends 15 minutes after
  the OLDEST of three times: DraftKings' own stamp on its price, Pinnacle's on its, and the
  page's last look at DraftKings' price on ESPN; or at the start (`line_shop._shop`). So
  publishing is one part of the wait and the books' stamps are another: at capture the older
  of the two was already 15 to 179 seconds old (each day's median, 12-07 to 12-26, over
  the 602 snapshots that have both).
  - **12-24, 12-25 and 12-26, the first mornings on the faster path:** page up 45 to 48
    seconds after the capture, with 12.5 to 14.2 minutes left on each side it had confirmed.
  - **12-23, on the older path:** 6.4 minutes after, with 7.8 to 8.6 left.
  - December 22 was launch day (prices read 05:04:42 Eastern, first page recorded 08:18:33)
    and is not a measurement.
- **The raw log may be outside the provider's terms**: `docs/odds-data-storage.md`.
  Ask them before switching this on.
- The price-edge record (`line_shop.py --report`) still counts mornings only.
- ESPN is read every 2 minutes for an hour after a BET. It has no published terms.

**The Picks tab's record and the learning reports (2026-12-22, `decision_log.py`,
`learning_report.py`, `record-picks.yml`).** Owner: learn from bets AND passes,
with every decision written before the game. `decision_log` reads the PUBLISHED
page back (a rebuild a minute later can say something else) and appends to
`data/decisions/YYYY-MM.jsonl`. Rules that must hold:

- **One game, one count.** The primary decision is the first page built from 5 AM
  Eastern on game day. Later pages are kept as history. A BET is the exception:
  it counts from the first page that offered it, at that page's price.
- **No proof, no bet** (`offered`). A BET, or a boost ticket, needs the time the
  page went up and a price with at least a minute left (`PUBLISH_LAG`): GitHub
  stamps Last-Modified before readers have the page, by 7 seconds at the median
  and once by 41 over 120 deploys. Otherwise it is UNAVAILABLE.
- **Passes are graded as hypothetical, by the rule that passed (`code`)**, and
  never join the bets' return. Never reuse a `code` for a new rule. UNAVAILABLE
  has no outcome at all.
- **"Winner unclear" is decided in Python** (`card["unclear"]`) and the page and
  the record both read it. It is an abstention, never a wrong pick.
- **A game moved to another day is two entries**: the old day given back, the new
  day with its own decision and result. The first cut graded the old bet on the
  new day's score when it met the new date before the postponement.
- **Five reference promos often name one ticket. It is one result** (`tickets`).
- **`prediction_cards.RULE` is the betting rule's version.** Change the rule or
  `ALLOWANCE` and `test_learning_report` fails until RULE has a new date.
- **Money needs a price somebody could have had** (`learning_report.offer`). A
  return, evidence for a betting rule, or a bet in a test needs a page that could
  answer for that side: UNAVAILABLE is a forecast and nothing else. The first cut
  priced lists of picks off unconfirmed numbers, and with 100 UNAVAILABLE games it
  wrote itself a betting test, passed it and put it to the owner (his reviewer,
  2026-12-22). No return is printed for published picks without a verified price,
  which is all 401 of them so far.
- **A new rule is set beside what the page really recommended** (`against`,
  `recommended`), on any page of the game. Same side, same price: exactly zero. New,
  removed, changed side, other price, unchanged and unverified are counted apart.
- **Calibration is said against happened** (`calibrated`), never the gap to the
  market. It looks at the favored side, home teams and each band, because misses
  cancel. "No miss shown" is not a yes. Accuracy, calibration and performance
  against the market are three findings in three places.
- **A test's bar is its `place` in line, written on its registration** (`bar`). It
  used to be set when the test was read, by however many others had begun since.
- **A new paper test is not evidence**: question 9 still says NO CHANGE JUSTIFIED.
- **`withdraw` only on the day of registering.** `no-allowance` was withdrawn that
  way and replaced by `no-allowance-2`: same question, same plan, mended code.
- **The reports change nothing**, and a test checks that nothing reads them. A
  pattern has to clear a bar raised for the number of groups looked at and point
  the same way in both halves of its history. Steps and states:
  `learning/README.md`.
- **Real wagers never go here** (public repository). `tools/wager_log.py` keeps
  them on the owner's own machine.
- **A result is not a decision.** The reports keep four answers apart: who won,
  whether the chance was right, whether the price was good (against DraftKings'
  closing price, from `claude/forward-test-data`), and what it paid.
- **Another rule is tested by running it beside this one**, never by a search
  over old games: `proposals` in `learning/register.json`, ten fields each,
  replayed by `prediction_cards.judged(..., rule)` on the same pages from the day
  after it is registered to its last day (`in_test`), read once at its planned
  number. The owner decides.
- **A finished test stays finished** (`verdicts.jsonl`, beside the reports). The
  first cut checked only the start, so a game on January 1 could turn a rule
  rejected on December 31 into "Your decision" (found by the owner's reviewer).
  The day is the DECISION's, never the result's; nothing is read while a result
  can still be corrected; and the end of a test is judged by the last day the
  report has seen (`until`), not by the day it was written.
- **The report opens with the owner's ten questions and two more** (`QUESTIONS`, `answers`),
  then forecasts, bets, passes, what could not be judged and boosts, each apart.
  Yes or no needs 100 picks and 20 days and a range clear of zero. Passes count
  only on verified prices.
- **Old rows keep the word they were written with.** `decision_log.misread` lists
  the ones that said NO BET on prices nobody had confirmed (83 on 2026-12-22: 44
  on a comparison three hours old, 34 with no second book, 5 boosts). Reports read
  them as UNAVAILABLE and in no figure about passing.
- **A pattern past its bar becomes one test on paper** (`drafts`, one a weekly
  report). `reports/learning/registrations.jsonl` holds each as it began, with a
  fingerprint of its words and of the code that judges it (`method`). Either
  changes: Suspended, no verdict. So **editing that code needs a new id for every
  open test**, never an edited row, and `test_learning_report` fails until it has
  one. A test counts from the day after the report first saw it, whatever date it
  carries.
- **Nothing a later test does may reach one on file.** Its bar (`place`) and the
  published-pick cut-offs it reads (`cutoffs`) are in its own row, which is sealed.
  Twelve more tests, or new cut-offs in config.yaml, leave its games, bar and
  verdict as they were. Adopting another betting rule ends a test beside the old
  one with no verdict (`against`): it is never scored against the new one.
- **Leaving picks out is judged in wins against their prices**, not in money:
  leaving out anything at all saves the vig.
- **Clubs and situations** (`learning_patterns.py`, 2026-12-22). The furthest club is set
  beside 1,000 seasons of fair prices, over the number of leagues: one club in eighty
  always looks bad. Opponent strength reads earlier games only; an unrecorded day is not
  a rest day. A calibration miss past its bar becomes a `forecast` proposal, judged by log
  loss on future games.
- **An average at the close says how many it rests on** (`of_known`), and past
  `MAX_DARK` missing it supports nothing. `closing_prices.fill` asks for the missing ones
  again before a report, bets first. The registered tests never read those.
- **`learning_report.due` decides what to write**, not the workflow. The file is
  the record that a report was written; a missed Tuesday is made up on Wednesday.

Open on the learning process (reported to the owner, not changed):

- **The weekly NFL refit does not check calibration.** `nfl_winprob.refusal` asks
  for log loss better than always-home. Measured on 3,107 walk-forward games: a fit
  stretched to say 69.1% where it wins 63.1% passes. The live one is not like that
  (said 63.8%, won 63.1%, −0.7 [−2.5, +1.0]), though home teams come out 2.0 points
  too high [−3.6, −0.3].
- **The forward test's calibration condition is weak** (no band of 100 games off by
  2.6 standard errors). In simulation a model 2.7 points too sure passes 65% of the
  time at the NFL's planned number and 54% at the NBA's; 5 points too sure, 10% and
  2%. The protocol is fixed, so the learning report prints each forecaster's
  calibration beside it instead.
- **Other pages still price picks at the last price seen**: `signal_report`'s "At
  the price" lines, the Bets tab's score bands and its model comparison. They are
  records of the leans, not returns anyone could have had.

**The grading review of 2026-12-22** (owner: "an independent review ... identified
five potential grading defects"; the attached script never reached the session).
Sixteen checks written against 9d0e70d failed before a line was changed. The
fixes are above. The betting rule did not change: old and new `bet()` gave the
same answer to 45,000 made-up prices.

**What it found about the tab itself.** Two limits a grading fix cannot remove:

- **A BET can only be seen for a few minutes a day, just after 5 AM Eastern.** One paid
  capture a day, good for at most 15 minutes from its oldest price stamp. On the mornings
  of 12-07 to 12-22 publishing took 6 of them, which left 5 to 9; on 12-24 to 12-26 it took
  under one and left 12.5 to 14.2 ("How a comparison runs out", above). Later pages have no
  fresh second book, so they say UNAVAILABLE. A later capture costs about 3 credits a day.
- **The rule has never had a price to accept.** On 13 game days to 12-22, 0 of
  101 sides between −250 and +100 (in 88 games, each on its own day) were worth more
  than DraftKings' price by the average of the other books, even with no allowance.
  The best was 1.7% short.
  Loosening the rule would not change that.

Open on it: `docs/backlog.md` has the gap assessment and the backlog. **First run checked
2026-12-22** (51067556931, one minute after the deploy): 38 cards, 43 rows, 6
primary, and `weekly-2026-12-22.md`. All 120 cards drawn on the live site matched
their rows. A second run added nothing. The three labelling faults found that day
(NO BET for "cannot tell", Bets naming a ticket Picks turned down, one name for two
models) were fixed on the owner's word the same day, as above. Still open:

- **All five reference boosts that said NO BET on 12-22 were worth +11.7% to +15.3%
  on the 5:04 AM prices.** Nobody could have seen it: the prices ran out before a
  reader was up. More looks a day is a question about credits, not about the rule.
- **A drafted test has never been registered on real data.** Its first will come
  from a pattern on 100 picks over 20 days. Read that report before trusting it.
- **Most of what a report can answer is "too early".** The record began 12-22.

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

**`forward-test.yml` (activated 2026-12-22) is the forward test's only file on
`main`.** Its code and its record are in two places. **The code** is one fixed commit,
`CODE` in the workflow (5b61cd9), which is not in `main`'s history; the branch
`claude/forward-test-seasons` is only where to find it, and moving that branch changes
nothing. **The record** is the branch `claude/forward-test-data`, which holds rows and
reports and no code. Five runs
a day write three frozen models' predictions, the reviewer's objections and what
each free source said, before the games. It never commits to `main`, buys
nothing, makes no AI call, and nothing on the site reads it.

- **Moving `CODE` changes what is being tested**: read `experiment/PROTOCOL.md`
  at that commit first. The frozen files never change; a better idea is a new
  experiment.
- **`refit-nfl-winprob.yml` stays on (owner, 2026-12-22).** The frozen copy is
  the baseline; every row also logs what the live page said and which weights
  made it, so a challenger is compared with both.
- **A trial run** (`workflow_dispatch` with `pilot`) writes to `pilot/`, never
  counted. A game is written once per slot, so never put one in `live/`.
- **No verdict before NFL 1,070, NBA 1,535 and college 1,090 games.** The Tuesday
  report on the data branch is progress, not evidence.
- **A finished verdict is read once and kept** (`experiment/verdicts.py` at the
  pinned commit, `live/verdicts.jsonl` on the data branch). Read weekly from every game
  so far, a challenger no better than production passes 10.2% of the time against
  2.5% (1,000 simulated records). A correction is named beside a verdict and
  never changes it. The commit step already refuses a changed or removed line.
- **One experiment over several seasons (owner, 2026-12-22).** Every planned number
  takes more than one. `experiment/versions.json` at the pinned commit lists the approved
  files, settings and code of each season by fingerprint, the loader refuses
  anything else, and each row names what made it. A seasonal refresh moves ratings
  only, never a weight or a cut-off. An unapproved change suspends the verdict.
- **It already holds a frozen market-and-model mix (`combined` in `experiment/capture.py`).**
  Ensemble weights: NFL −0.285, NBA −0.117, college +0.121, fitted on closing prices with no
  uncertainty recorded. A session told the owner nothing here asked whether the model adds to
  the price, and had missed it. A negative weight is not a bet against the model: the mix sides
  with the market in 1,396 of 1,414 games.
- **Whether the ensemble adds to DraftKings' price is a fixed protocol**
  (`docs/incremental-value-plan.md`, approved by the owner 2026-12-26; PR #101 was merged that
  day, so START is 2026-12-27). NBA, 1,535 games, read once, about March 2028.
  **Nobody works out the ensemble's weight on counted games before then**, in a script, a
  report or a chat. Changing a rule in it after that day is a new plan with a new start.
  `tools/incremental_value.py` does the arithmetic and refuses to before the plan's own dates
  (exit 3). **A deadline is asked before a count**: its first version let a game in October 2028
  complete a plan that had closed in April. Where it and the document disagree, the document wins and the script is a bug. Its
  functions can be called by hand and nothing stops that, so don't. **Its test data is made up on
  purpose** (owner's request): a fixture cut from the real rows would show their weight early.
- **Due before each season's first game: the next approved file, and `CODE` moved to
  the commit that has it.** College in late August 2027, the NFL in early
  September, the NBA in October. Without it that sport's run fails and predicts
  nothing, on purpose.
- **A finished game is asked about again for a week.** A corrected score is a new
  row in `results.jsonl` (`type: correction`); readers take a game's last row.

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

**One standard for every performance figure (`evidence.py`, 2026-12-22).** The learning
reports counted a return only at a price somebody could have had (0 of 401 picks), and
the site still printed ROI for the same picks. What the review of every tab found:

- **The ticket record's headline was "+36% per $1"**: 16 winners among 60 tickets for
  promos nobody was offered, where luck alone reaches −55% to +121%. The return is now
  inside the fold, beside that range.
- **"Record at listed odds · W–L & ROI" and "lost money in every league".** Nobody staked
  anything. The wins now sit beside what the prices needed, with the return beneath, labelled.
- **"Unproven" vanished at 30 picks**, so every other row looked proven. Now "too few to
  judge" under 30, and only a count above.
- **The Win Model's history read as live since 2015.** It is a replay, and says so.
- **The ticket builder multiplied past win rates into a second chance** ("18% from
  records"). Removed; the market's chance is the one shown.
- **Model comparison put filters on results already known** in a column headed ROI.

Open on it:
- **The verified record is empty**, and stays so while no bet qualifies.
- **The archived replays (`docs/replays/`) do not carry what their prices needed**, so
  those rows show wins alone. Rebuilding them would add it.
- Older notes in this file still say ROI. They are history and were left.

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

**Every tab says when its data was built (2026-11-16, `web/freshness.js`).**
Owner: "I need a last update time stamp on all relevant pages so I know I'm
playing with stale data." Who's Hot (header and player page) and Games, Bets,
Players and Teams (under the title) show one stamp from one rule:
"Updated 9:05 AM ET · 1 hr ago" when the data was built on today's Eastern
date; **amber "Not updated today · last Fri 4:35 PM ET"** once it is from an
earlier Eastern day; red at two days or more.

- **The rule is the slate day, not an age.** On 2026-11-14 GitHub held all four
  morning updates until 11:26 AM ET; Friday 4:35 PM data was only 19 hours old
  at 11 AM Saturday, so the old 24-hour rule called it fresh while the Bets tab
  had silently dropped Friday night's started NBA games.
- **Ticks by itself** every 30 seconds, so a tab left open goes amber at
  midnight Eastern without a reload. Data re-fetches on a tab switch after
  10 minutes, as before.
- A new local script: it is in `index.html` (after `sport-state.js`) and in the
  deploy's copy list and cache-bust loop.
- Pinned by the browser suite's `freshness` group (23 checks; sabotaged 8 ways).

Open on it: **the stamp tells you the data is stale; it does not fix it.**
~~A trigger independent of GitHub's scheduler is the fix~~ **`clock.yml`
(2026-12-06) dispatches the crons on time from inside Actions**, which needs
no outside service or stored token. It still depends on Actions running at
all, and its own restarter crons are as late as the rest.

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
- **NFL is not filtered.** Its scoreboard honoured dates when measured
  (12-13: 13 events, all on 12-13; the month key spread across December), and
  `nfl_grading` joins to nflverse by game id. Re-measure when the playoffs
  start in January, the NFL's own postseason.
- **Every month walk receives the block in bowl season**, once per month
  key. `espn_dates.fetch_window` now keeps each event once by id (it listed a
  December-January window's bowl games twice; `test_epl_fetch`, 44 checks),
  and its callers filter by window or id. `fetch_replay_dates` (CFB's, and
  EPL's, NFL's and MLB's) still names a replay by its UTC date (`[:10]`),
  which only labels "→ played 12-16".

**The Bets tab (now Track record) opens on the soonest day with bets (2026-12-06; owner: "I want
this to give me bets every day").** One chip per Eastern day on the board
(Today, Tomorrow, Sun), then All, then the sports; the page opens on the first
day with a game still to start and builds its tickets from that day's legs. A
day with no ticket says whether the whole board has one ("tap All"). This
**replaces the owner's NFL default of 2026-11-11**, which on a weekday listed
only games days away; the NFL rule is kept only for a board whose rows carry
no start instant. The reader's own tap is never overridden by a re-render
(unless the board no longer has that chip). Pinned by the browser group
`bets by day` (11 checks, sabotaged 6 ways).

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

**First real ROI (2026-10-29): CFB is negative.** At the price, 94-39 on 133
priced picks: a 70.7% hit rate against the 76.2% the prices needed, **ROI
−10.3%**. It is the first sport past the 30-pick gate, and it is the bettability
story out loud: right more often than not, money still going the wrong way.
MLB's "+11.9% ROI" in the same block is 7 picks of noise. Don't let the sign
fool anyone.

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
