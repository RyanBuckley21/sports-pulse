# CLAUDE.md: working in sports-pulse

The shared working agreement for anyone, person or AI, who changes this repository. `README.md` says
what the project is. This file holds what applies to every change. Rules for one area are in
`.claude/rules/` and past evidence is in `docs/history/`; the table at the end says which to open.

## Who decides, and what matters

- **Ryan (RyanBuckley21) owns the project and makes the final decisions.**
- What matters: predictive accuracy, probability calibration, genuine profitability, honest
  measurement, low running costs and simple use on a phone.
- **A high winning percentage is not profit, and NO BET is a legitimate answer.** Better winner
  accuracy alone does not show calibration, added value over the price, or profit either.
- Use your own technical judgment. Don't agree because Ryan, another AI or an earlier session said
  so: challenge an assumption or a decision with evidence. An explicit decision by Ryan stays in
  force until Ryan changes it.
- Don't invent restrictions. A passing remark, a limit set for one task or an AI's recommendation
  is not a standing rule without evidence that Ryan meant it as one.
- Don't quietly swap one requirement for another or widen the scope. Say where the work departs from
  the request, what is known not to work and what is unfinished.
- **Only with Ryan's authorization:** merging, anything that costs money, reminders, scheduled tasks,
  monitoring subscriptions, and messages to anyone outside the project.

## Start of a session

1. **Fetch before you trust the checkout**: `git fetch origin main`. Bots commit to `main` many times
   a day, and a stale clone has already caused one wrong diagnosis.
2. A fresh container's history is shallow. For archaeology, `git fetch --unshallow origin main`, then
   leave the bots out: `git log --perl-regexp --author='^(?!github-actions)'`.
3. **The why is in the code comments and PR bodies.** Before changing a threshold, weight, cron or
   guard, read the comment block above it: it usually records the incident or measurement that set it.

## Commands

```bash
python3 -m pip install -r requirements.txt     # not bare `pip`: in the cloud container that is another Python
python3 -m tools.verify.test_<name>            # one suite, offline, from the repo root
python3 -m tools.verify.make_fixture && node tools/verify/run.js    # browser suite; VERIFY_GROUPS="picks" runs one group
python3 signal_report.py --sport nba --date YYYY-MM-DD --no-record  # read-only grading look
python3 generate_stats.py                     # live feeds, and REWRITES COMMITTED data/ files: scratch worktree only
```

**Run anything that writes `data/` in a scratch worktree** (steps in `README.md`), so work already in
`data/` is never touched. Don't restore the folder in bulk: put back only files you have confirmed your
own task changed. `tools/verify/README.md` lists what each suite guards.

## Non-negotiable invariants

Code comments cite these by number, so **never renumber them**. Each one fails **silently**: the run
stays green and the damage shows up days later in an append-only file. Don't weaken them.

1. **Signal Scores are deterministic and price-blind.** No odds, line or market number may flow into
   `signal_core`, `betting_signals` or `<sport>_signals`. `espn_odds.py` is for display, filtering and
   closing-line value only. A model that follows the line destroys the only thing its record means.
2. **No AI calls in the pipeline.** `ai_insights.enabled: false`, the `SP_SKIP_INSIGHTS` variable and
   the `claude` CLI probe are three layers kept on purpose. The code that wrote prose is deleted, so
   turning the flag on only un-hides old text. Don't reintroduce `claude -p` calls.
3. **Slate dates are Eastern.** Anything that names "which day's games" goes through `slate_clock`
   (`eastern_date`, `yesterday`). Never call `.date()` on the UTC `generated_at`: that lost two days
   of grading.
4. **The games store (`data/insights.games.json`) is the graded pre-game snapshot.**
   - Once a slate has started, don't overwrite a store that already covers that date
     (`_games_store_writable`).
   - A sport whose builder **failed** keeps its partition **frozen**. A sport with a real **off day**
     has its partition **cleared**. Both give an empty slate, and confusing them destroys what the
     grader reads. A stood-down sport's partition stays frozen on purpose.
   - If every sport fails, **raise**. Never write an empty `data.json` or store over a good one.
   - `odds` is **sticky**: a rebuild never replaces a stored price with `None`, because ESPN drops
     lines at kickoff. `betting_signals` and `standout` *are* rebuilt every run.
   - `odds_first_seen` is **write-once**: both moneylines the first time a run built a game with a
     scored standout and **fetched** a price for its side itself, never the stored one carried forward.
     It is the closing-line baseline. Taking it again later credits the model with nothing; using the
     book's open credits it with moves made before it had an opinion.
5. **Per-sport isolation.** One feed outage must not take other sports down, in
   `generate_stats.main` (leaderboards) or `_build_game_entities` (games). A sport contributes all of
   its rows or none of them.
6. **Append-only files stay append-only.** The ledger (`data/signal_report_history.jsonl`),
   `data/training/*.jsonl`, `data/decisions/`, the logs jobs append to in `data/` (`boost_tickets`,
   `line_prices`, `nba_prices`, `closing_prices`, `nfl_calibration`, `paper_*`, `price_*`) and
   `reports/learning/{registrations,verdicts}.jsonl` are never rewritten or reordered. A correction
   is a new row. The ledger keeps raw `observed` facts so grading rules can be applied again. For
   each date and sport its reader takes the latest run that recorded picks, or the latest of all if
   none did (`signal_report.latest_run_rows`). Gaps are written once, as explicit
   `no_store`/`no_picks` rows. Training capture skips what is present: the earliest pre-game snapshot
   wins.
7. **Grade before regenerate** in `daily-stats-and-grade.yml`: the store holds one slate at a time,
   and regenerating first grades today's games under yesterday's date. **And neither before 04:00
   Eastern** (`slate_clock.grading_hold`): a run after midnight grades late games PENDING, then rolls
   the store forward, and nothing can grade them again.
8. **Calibrated numbers are measured, never guessed**, with the derivation beside them in
   `config.yaml`. Know which kind you are looking at:
   - *Measured on completed games*: weights and scales for the NFL, college, the EPL and the NBA,
     home shifts where used, and the reliability MLB's weights are multiplied by.
   - *Judgment informed by a measurement*: pick thresholds, signals left out for overlapping another,
     MLB's base splits, and the price caps.
   - *Not validated*: the 0.30 taken off for a ruled-out NFL starter, and MLB's scales and its 15 and
     35 lean bars.

   None of it makes a Signal Score a probability. To change one, re-run that sport's `*_backtest.py`
   and update the number *and* its comment with the new evidence. MLB's estimate-graded record
   (totals against `implied_total`) is **not** a tuning target.
9. **CFBD quota safety** (1,000 free calls a month). `CFB_ALLOW_CFBD=1` is set **only** in
   `daily-stats-and-grade.yml`, because only that workflow commits the cache
   (`data/boxscores.json`), and in the manual, capped `cfb-backtest.yml`. Anywhere else, above all
   in `deploy-pages.yml`, it would use more than the month's quota. The pipeline counts its calls and
   stops at `CFBD_MONTHLY_BUDGET` (700). Work outside the pipeline must count its own against the
   other 300.
10. **`deploy-pages.yml` keeps `permissions: contents: read`.** Write access belongs to the workflows
    that commit. The push-deploy throttle uses `actions/cache` precisely to avoid needing it.
11. **ESPN rejects `dates=START-END` ranges** (HTTP 400). Use `espn_dates.fetch_window` (month keys,
    filtered locally). **Never ask for more than `limit=500`** (`espn_dates.SCOREBOARD_LIMIT`): above
    it the college scoreboard silently returns 25 events, and with no limit a month stops at 300.
    Read events through `espn_dates.checked_events`, which raises on a full page. **In bowl season
    the college scoreboard can ignore the date**: a caller that names a day keeps only events whose
    own Eastern date is that day, and refuses an answer whose games all fall outside it
    (`cfb_grading.slate_from_events`).
12. **Caller-contract arity.** `generate_insights._build_game_entities` returns a 3-tuple because
    `implied_total.py` unpacks it. Add new outputs as out-parameters (as `team_entities` and
    `failed_sports` are), never as a 4th return value.
13. **Sport semantics are rules, not accidents.** An NFL tie is a **PUSH**. A college tie is
    **UNRESOLVED** (a bad feed). An EPL draw **wins** `double_chance` and **loses** `match_result`.
    NFL store keys are nflverse `game_id`s, re-keyed from ESPN. College team joins go through
    `_team_ref` (AF/AFA, BUF/BUFF).
14. **Odds API credit safety.** The key is Ryan's FREE one: 500 credits a month, not to be wasted.
    - `line_shop.py` makes at most one 1-credit call per sport per Eastern day (write-once run rows; a
      failed call is made again only when it cost nothing), none for a sport with no game still to
      start, and **none at or below `line_shop.reserve_credits` (150)**, read first with a free call.
    - Name at most 9 books plus the reference: 10 count as one region, 11 cost double.
    - `ODDS_API_KEY` is set only in `daily-stats-and-grade.yml` and, for the later checks, one step of
      `price-check.yml`. In `deploy-pages.yml` it would buy prices nobody commits on every push.
    - Probing from a session spends the same credits. Work from the fixture.
    - **The later checks and the owner's button are built and switched off.** They write
      `data/price_checks.jsonl`, never `data/line_prices.jsonl`, which the forward test reads. Order
      of claim on a credit: the 150, every morning to come, noon and 6 PM, then the button.

## Protected experiments and records

Read `.claude/rules/records-and-research.md` before touching any of these. The betting rule, model
weights, price limits and eligibility change only with Ryan's approval. The weekly NFL refit already
has it.

| Protected | What must not happen |
| --- | --- |
| **Forward test**: code frozen at commit `5b61cd9` (`CODE` in `forward-test.yml`), records on the branch `claude/forward-test-data` | Moving `CODE` without Ryan's approval (an approved season refresh is the planned exception), editing the frozen files, rewriting a record, or a verdict before the planned numbers or while an unapproved change is open |
| **`no-allowance-2`**, the registered betting-rule test | Editing its entry, its registration or the code that judges it: its fingerprints suspend it. Changed judging code needs a new test under a new id |
| **Price-availability study** (`learning/price_checks.json`, `price_study.py`, `data/price_study.jsonl`) | Switching on `line_shop.extra_checks.active` without Ryan, or editing the plan or anything its fingerprint covers |
| **Incremental-value plan** (`docs/incremental-value-plan.md`, `tools/incremental_value.py`) | Changing a rule in it, or working out the ensemble's weight on counted games before the plan's own dates, in a script, a report or a chat |
| **NBA movement study** (`docs/nba-movement-plan.md`, `tools/nba_movement/`) | Changing a rule or a file it fingerprints, or working out its slope or its forecasts for games on or after its start before 2027-05-01 |
| **Registrations, fingerprints, methods, verdicts, reports on file** | Any edit. A correction is a new row, and a finished test stays finished |
| **The private betting journal** (the reader's browser, and `tools/wager_log.py` on Ryan's machine) | Any real offer, stake or result in a commit, a log or a fixture. This repository is public |

## Research

- **Retrospective research is allowed** with controls for leakage, multiple comparisons, overfitting,
  holdout contamination and walk-forward validation. In practice: write the question, the rule and
  the baseline down first, count every alternative tried, and compare on the same games with an
  interval. Fitting parameters, calibration and regularization are ordinary methods under the same
  controls. Search `docs/history/` first: a past failure is evidence to weigh, not a ban.
- **Market-informed forecasting and calibration work is allowed in principle under its own name.** It
  never enters the price-blind production models, Signal Scores, betting rules or the experiments above.
- Four results here looked positive until the baseline was corrected. Name the baseline before the
  number, and treat "the market agrees with us" as unproven until you have.
- **An interval that includes zero says not settled, not zero.** Overall accuracy against the price also
  doesn't say what a model adds once the price is known.
- A good backtest supports a proposal or a forward test. By itself it changes nothing in production.

## How to work here

- **Check what the work rests on.** Where being wrong would matter, test the claim against the code, the
  live feed or real data first, as far as you can reach, and say what you assumed. If scoping shows a
  feature can't work, say so.
- **"Nothing threw" is the common failure.** Ask what the code does on an empty, partial or failed
  answer, then test that. Missing is not an answer: no data is not "nobody is hurt", "no games" or zero.
- **Every result says what kind of number it is** (`evidence.py`): verified, hypothetical, forecast
  accuracy, against the market, or an estimate. Only a single-game BET on Picks that the record can prove
  is verified; the Track record page has the count. A BET on a sample boost is hypothetical, because
  nobody was offered it, and a private wager is in no figure here. A return needs a price somebody could
  have had, and an average says how many it rests on.
- **Comments say why**, with the date, number or incident. Don't strip existing blocks to tidy up.
  When behavior changes, correct the comment's facts.
- **Documentation**: update what your change makes inaccurate or incomplete, in the same PR, and
  nothing unrelated. No file has to change in every PR. Open work goes in `docs/backlog.md`. Keep this
  file short: the story behind a rule belongs in a code comment, the PR or `docs/history/`.
- **Tests fit the risk** (`tools/verify/README.md`). Break guarded code on purpose where that really
  adds confidence: money, credits, historical records, grading, statistics, research integrity. No
  number is required, and the PR is the only place to report it. Don't repeat a finished test without
  a reason.
- **Never read the live `data/` stores in a test**: bots rewrite them daily. Suites are offline and
  write no committed file; CI enforces both.
- **No new dependency casually.** Runtime needs only `requests` and `PyYAML`, and there is no
  `package.json`, on purpose.
- **Adding, pausing or restoring a league** follows `docs/leagues.md`: register first, activate in a
  separate step, and no weight ships without a backtest.
- **Workflows**: cron entries, timeouts and `continue-on-error` have measured reasons in each file's
  header. Every scheduled workflow must be safe to run twice.

## Git and pull requests

- **Developer changes reach `main` by pull request**, unless Ryan explicitly authorizes an exception.
  The workflows' own data commits are normal and stay as they are.
- Work on your own `claude/...` branch and open a PR when Ryan asks for one. Ryan reviews and merges.
- `main` moves under you. Before opening or updating a PR, **merge** `origin/main` in; don't rebase a
  shared branch. A conflict in `data/` almost always resolves to **main's** version.
- Don't commit `data/` files regenerated by a local run unless they are the point of the change.
- A PR says what was wrong and how that was measured, what changed, what was left alone, and what was
  tested with its result. Say each thing once.

## Traps that run green

- **Report evidence, not verdicts.** Give the real result and exit code. A non-zero exit is unresolved
  until explained.
- Stop a background server **by PID** (`srv & SRV=$!; kill $SRV`), never `pkill -f`, which has killed
  its own shell.
- **Stale bytecode fools breakage checks**: a same-length edit restored within one second leaves the
  old `.pyc` running. Use `PYTHONDONTWRITEBYTECODE=1`.
- **GitHub runs crons hours late or not at all**, so `clock.yml` dispatches them on time. The cron
  lines are the schedule: edit those, never the clock. They are in UTC and don't move with US DST.
- **A push made with `GITHUB_TOKEN` starts no workflow.** The token can start one by
  dispatch (`workflow_dispatch`, `repository_dispatch`), but `workflow_run` listeners don't fire after a run it
  started. So a job that needs a deploy dispatches it.
- `signal_core.py` holds the only copy of the Signal Score math. A change there can move every sport.

## Where the rest is

**Before changing a file in the first column, read its rules.** Claude Code loads them by itself when
it opens a matching file; other tools must open them, and so must you if you only edit through a script.

| Changing | Rules | Evidence |
| --- | --- | --- |
| Fetchers, signals, grading, backtests, `config.yaml` | [`sports-data.md`](.claude/rules/sports-data.md) | [NFL](docs/history/nfl.md), [NBA](docs/history/nba.md), [operations](docs/history/operations.md) |
| The site, Picks, Parlay, boosts, the offer calculator | [`picks-and-web.md`](.claude/rules/picks-and-web.md) | [Picks and offers](docs/history/picks-and-offers.md), [betting](docs/history/betting.md) |
| Buying or storing prices | [`prices.md`](.claude/rules/prices.md) | [Betting](docs/history/betting.md), [records](docs/history/records-and-experiments.md) |
| Any workflow, the clock, slate dates | [`automation.md`](.claude/rules/automation.md) | [Operations](docs/history/operations.md) |
| The ledger, decision record, learning reports, experiments | [`records-and-research.md`](.claude/rules/records-and-research.md) | [Records](docs/history/records-and-experiments.md) |
| Tests | [`tools/verify/README.md`](tools/verify/README.md) | [Verification](docs/history/verification.md) |

- **Looking for a section a code comment cites here** ("Add NBA", "Lessons", "Line shopping")? The
  long version of this file moved word for word to `docs/history/`; its
  [index](docs/history/README.md) lists every old section. An "open item in CLAUDE.md" is now in
  [`docs/backlog.md`](docs/backlog.md).
- [`learning/README.md`](learning/README.md): how a change to a pick or a bet earns its way in.
