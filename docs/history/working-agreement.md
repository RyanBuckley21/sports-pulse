# The working agreement up to December 26, 2026

> **Archive, not instructions.** Moved word for word from `CLAUDE.md` on December 26, 2026; only the `##` headings that name each note were added.
> Nothing here is kept up to date: a count, a status or an "open" item is as of its own date.
> Current rules are in [`CLAUDE.md`](../../CLAUDE.md), open work in [`docs/backlog.md`](../backlog.md).

The instructions `CLAUDE.md` gave before it was shortened. **They are superseded**: where this
file and `CLAUDE.md` differ, `CLAUDE.md` is right. Kept for the reasons and incidents behind each rule.

## The file's opening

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
