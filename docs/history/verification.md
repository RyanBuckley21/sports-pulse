# Verification evidence up to December 26, 2026

> **Archive, not instructions.** Moved word for word from `tools/verify/README.md` on December 26, 2026.
> Nothing here is kept up to date: a count, a status or an "open" item is as of its own date.
> Current rules are in [`CLAUDE.md`](../../CLAUDE.md), open work in [`docs/backlog.md`](../backlog.md).

`tools/verify/README.md` as it stood: for each suite, the incident behind it and what was broken to
show that it can fail. Tests cite sections here by title.

# Browser verification suite

```
python3 -m tools.verify.make_fixture   # once per checkout, writes web/data.json
node tools/verify/run.js               # from the repo root
```

Exits non-zero on any failure. Serves `web/` on an ephemeral port with a tiny
built-in static server, and maps `/assets/...` back to the repo root so the
served tree matches what the deploy workflow assembles (it copies `web/*` and
`assets/*` side by side into the site root).

To verify a built artefact rather than the source tree:

```
VERIFY_ROOT=/path/to/site node tools/verify/run.js
```

That runs everything against the real deployed layout with the cache-busted
`?v=` URLs in place — the only way to catch breakage that exists solely after
the workflow assembles things.

Google Fonts requests are blocked, so the suite is offline-deterministic. That
means it verifies behaviour and layout, not the webfonts themselves.

## What it covers, and why each group exists

**`insights-scope-leak-check`** — the regression guard for a bug found while
scoping `insights.css`. That file redefines four classes `app.css` already owns
(`.breakdown-label` and the three `.vs-starter-*` rules), all of which the
Who's Hot player detail renders. Once both stylesheets live in one document,
`insights.css` loads second and its versions would silently win there. Nothing
throws when this breaks — the detail view just quietly looks wrong — so the
check loads both stylesheets together and asserts the computed values with the
scope class off (must equal `app.css`) and on (must equal `insights.css`).
Reasoning about cascade specificity is exactly the thing that is easy to get
subtly wrong, so this measures rather than argues.

**`re-entry`** — `app.js` and `insights.js` are mounted repeatedly by the
router instead of being re-loaded per page. This asserts the properties that
buys and the ones it puts at risk: cache keyed by source file rather than view,
the staleness window firing only past its threshold, `unmount()` resetting the
detail view, document scroll resetting on mount, and — the two most easily
broken — the games accordion collapsing when you leave and return, and
delegated click handlers surviving repeated mounts without being lost or
double-bound.

**`game-only-league`** — a league that publishes GAMES AND TEAMS BUT NO PLAYER
LEADERBOARDS. `cfb` is exactly that by design (no player props to bet, so no
player boards are built), and it broke the app in two ways that a normal run
never surfaces. The sport picker was derived from `data.json`'s `sports` block,
which only holds leagues WITH leaderboards — so cfb's games and teams shipped in
the payload, correctly scoped, with no control anywhere in the app that could
select them. Nothing threw; the league was simply unreachable. And once it *is*
selectable, walking from Games back to Who's Hot handed `renderChipRow` an
undefined sport and threw. This splices real cfb rows into whatever payload the
suite is serving and walks Games → Teams → Who's Hot and back, asserting both
halves: the league is offered and scopes both tabs, and Who's Hot names it
rather than crashing — without quietly resetting the selection, which would undo
a switch made one tab over.

Sabotage-checked in both directions when written: dropping the
`insights.ui.sport_labels` union fails exactly the "picker offers it" assertion
(and then cannot proceed); removing the no-leaderboards branch in `app.js`
fails exactly the three Who's Hot assertions, with the page both rendering the
PREVIOUS league's boards and throwing.

`test_slate_dates` also covers **dated kickoffs**. MLB's tab is a single date,
so "4:05 PM ET" is unambiguous there and `fetchers/mlb` keeps emitting exactly
that — the test asserts it stays that way. The other three span days (NFL
Thursday to Monday, CFB a week, EPL a round Friday to Monday) and refresh on
the pipeline's schedule rather than per fixture, so a bare time could say
neither which day nor whether the card was current. The stamp is deliberately
never relative: these strings are written into the committed store
`signal_report` grades from days later, so "Today" would age into a lie in the
one place a date gets read back. Sabotage-checked by making it relative.

The `game-only-league` browser group carries the other half — that eleven extra
characters land on a 430px row already holding two team chips and a Pulse
without the page scrolling sideways or a row overflowing its own box. Nothing
throws when that breaks, the row just goes ragged, so it is measured.

`test_slate_dates` also covers **an empty partition** (since 2026-09-28, 81
checks). `signal_report` used to die on "store is empty (no 'mlb' games)"
before asking whether the league played or the date was already graded, so the
first MLB off day after the regular season red-lined the daily run from its one
strict step, for a date already in the record. Four checks: an empty store on a
no-games day exits clean; on a games day with the date already graded (the real
12 rows from 09-27) it exits clean and writes nothing; on a games day with no
grading it records `no_store` and fails. The recordable runs happen in a scratch
working directory with its own ledger. Restoring the early exit fails exactly
those four, with the CI run's own message.

`test_slate_dates` also covers **falling forward**: a window tuned for a
sport's usual cadence goes blank in any gap longer than itself, and then the
tab shows nothing while the fixtures it would show sit in the schedule already,
fully scoreable. NFL hit exactly that — the 2026 season opened nine days out
against a seven-day window, so week 1, whose picks come from last season's
margin and cannot change between then and kickoff, rendered as an empty tab.
The lookahead CAP is tested as hard as the fall-forward itself, because it is
the point rather than a safety rail: a real offseason has to stay visibly
empty, since "nothing on" is information. Sabotage-checked both ways — never
falling forward, and removing the cap.

`test_slate_dates` also covers **the overnight hold** (2026-12-12, 89 -> 106
checks). GitHub's own late copy of the daily update's 12-10 15:40 UTC entry ran
at 2026-12-11T05:04:15Z, 00:04 Eastern, about 13 hours late and after
`clock.yml` had already run that slot. Its grading asked for "yesterday",
12-10, while three NBA games were still in the 3rd and 4th quarters, and wrote
them PENDING. Its regenerate then rolled the store to 12-11, so every later run
found 12-10 "already graded" with no store to re-grade it from. MIN −408 and
LAL −248 (both losses) and HOU −405 stayed out of the record until they were
re-graded from that commit's store. `slate_clock.grading_hold` now holds
midnight to 04:00 Eastern, and the daily job's first step reads it. The checks:

- the incident instant is held, as are 03:59:59 EST and 00:00 EDT;
- 04:00 EST, 04:00 EDT, 23:59 EST and the 10:00 UTC entry's own dispatch
  (05:04 EST) are not held;
- a naive datetime raises;
- **no cron entry in the workflow falls in the hold**, on time or 30 minutes
  late, in winter and in summer. The crons are read with `workflow_clock`'s
  own reader.
- A sweep of the workflow (PyYAML) checks that the hold step runs before every
  step that invokes the grader, regenerate, the boost log or the line shop, or
  commits. Each of those steps must read the hold, either directly or through
  regenerate's outcome, and the sweep must find all eight of the steps it
  vouches for. The strict MLB step keeps `success()` semantics, and the step
  fails open.

Sabotaged 10 ways (`PYTHONDONTWRITEBYTECODE=1`); each failed exactly the
expected checks, and the restored files pass 106:

| sabotage | failed |
| --- | --- |
| `grading_hold` always False | 3 (incident, 03:59:59, 00:00 EDT) |
| hold until 05:00 | 2 (04:00 EST, 04:00 EDT) |
| UTC hour instead of Eastern | 3 (incident, 03:59:59, 00:00 EDT) |
| `<=` instead of `<` | 2 (04:00 EST, 04:00 EDT) |
| NBA grading step without the hold | 1 (the sweep names `grade_picks_nba`) |
| hold step moved after MLB grading | 1 (runs before every step: `grade_picks`) |
| a cron entry at 08:00 UTC (03:00 EST) | 1 (no entry held: winter, on time and late) |
| MLB step widened to `!cancelled()` | 1 (keeps `success()`) |
| hold step fails closed | 1 (fails open) |
| regenerate without the hold | 2 (the sweep, and regenerate reads it) |

The hold to 05:00 does not trip the cron check, which is correct: the 10:00
UTC entry is 05:00 EST, and `< 5` does not hold 05:00.

It also pins the `qualifier` a Pulse carries when it was computed over a
different window than the card implies — CFB week 0, where a program's only
form is last season's. Two assertions with opposite failure modes: the text
missing entirely, and the season folded into the band WORD, which would miss
`pulseBand()`'s lookup table and silently drop every one of those cards to the
grey "cool" band.

`game_only_league_fixture.json` is REAL pipeline output — a captured 2026-08-29
cfb opening slate, four games and six team profiles, exactly as
`generate_insights` emits them. Real rather than hand-written for the same reason the EPL fixture
below is: the shape of a row from a league with no leaderboards behind it is the
thing under test. The suite tags the served payload's own rows with its first
league on the way past, because `scoped()` deliberately keeps an UNTAGGED row
and a two-league payload with half its rows untagged is not one the pipeline can
produce.

**`router`** — hash routing, the cold-launch normalisation (including that a
*valid* saved `#/games` is still normalised to `#/`, which the unknown-hash
fallback would otherwise honour), the `#/components` exemption, symmetric
container toggling, exactly one active tab, back/forward, and the
single-document guarantee. That last one pins a value to `window` and asserts
it survives every navigation: a real page load would wipe it. Playwright's
`framenavigated` fires for same-document hash changes too, so it cannot tell
the two apart.

**`standalone`** — the home-screen declarations whose absence was the original
bug: exactly one `apple-mobile-web-app-capable`, plus `viewport-fit=cover` and
the tab bar's safe-area padding, plainly wrong on a notched device.

## Pipeline tests (Python, no browser)

```
python3 -m tools.verify.test_game_isolation   # from the repo root
```

**`test_game_isolation`** — per-sport isolation in
`generate_insights._build_game_entities`, and specifically the pair of
behaviours that look identical from outside: a sport whose BUILDER FAILED has
its committed store partition frozen, while a sport having a genuine OFF DAY
still has its partition cleared. Both produce an empty slate, both log a similar
line, and getting them backwards destroys the pre-game snapshot
`signal_report.py` grades against — silently, with the run still green, until a
grading run comes up empty weeks later. Nothing throws when this breaks, which
is why it is measured rather than reasoned about. Also pins that total failure
stays fatal and that a caller passing no `failed_sports` (`implied_total.py`)
keeps the old fail-loud contract.

Both directions were sabotage-checked when written: disabling the freeze guard
fails exactly the freeze assertion, disabling the total-failure guard fails
exactly the two fatality assertions.

No network. Succeeding builders return real MLB entities from
`game_isolation_fixture.json` (MLB's partition of both stores at `579b1e8`, the
2026-09-27 regenerate, unedited), and every store is redirected to a temp copy,
so a run cannot touch anything committed. Until 2026-09-28 they were read from
the live `data/insights.games.json`, which the bot rewrites daily; on MLB's first
off day after the season that partition was empty and this suite and
`test_bet_board` (which uses its `_scenario`) failed on an unchanged main.

```
python3 -m tools.verify.test_epl_grading      # from the repo root
```

**`test_epl_grading`** — the pair of rules that decide what a DRAW does to an
EPL pick: it WINS a `double_chance` bet and LOSES a `match_result` one. Getting
those backwards throws nothing. It writes a confident wrong verdict into an
append-only ledger, on roughly one pick in four (draws are 23.6% of matches),
and makes a winning market read as a losing system. Also covers the unsettled
and malformed paths (PENDING, POSTPONED, a side naming neither club, a market
with no rule) and the adapter boundary itself — MLB's `SPORT_ADAPTERS` entries
must still be MLB's own functions, which is the property that keeps an EPL
change from reaching an MLB verdict.

Sabotage-checked in both directions when written: swapping the draw rules fails
exactly the double-chance assertions, making `match_result` push on a draw fails
exactly the match-result ones.

Also pins that `collect_picks` called with **no adapter** ranks through the one
its `sport_key` names. `backtest_season.py` calls it that way, and from the EPL
grading change until 2026-09-24 the default was `None`: every backtest date
raised, was logged and skipped, and the script exited 0 having graded nothing.
Sabotage-checked by removing the default, which fails exactly the two
`collect_picks` assertions.

Offline and deterministic. `epl_matches_fixture.json` is REAL ESPN data captured
from live responses over four 2025/26 matchdays — 21 completed matches, 7 home
wins, 8 draws, 6 away wins — trimmed to the fields the adapter reads. Real
rather than hand-written because a hand-written draw is a guess about the shape
ESPN emits for one, and that shape is exactly what is being parsed.


```
python3 -m tools.verify.test_cfb_signals      # from the repo root
```

**`test_cfb_signals`** — the rule that decides WHICH signals a CFB lean is
built from. Before the fallback tiers, a game with no CFBD team form scored 0
and read "No clear lean": every week-0 and week-1 game, and every game of a
season running on the ESPN fallback schedule. Two schedule-derived margin
signals now fill that gap — this season's, then last season's — and both
failure modes are silent. Letting `prior_margin` into a November lean would
drag last season into a calibrated answer that was measured without it, shifting
every mid-season score with nothing to say so; letting both margin tiers in at
once would double-count one quantity over two windows. The strongest assertion
here needs no golden value: the same PPA inputs with and without the margins
attached must produce the identical dict, even with the margins pointed the
opposite way at full strength.

Sabotage-checked in both directions when written: removing the tier gate fails
exactly the four non-perturbation assertions (a calibrated 89 becomes a 37 "No
clear lean"), and reversing the tier order fails exactly the precedence one.

No network and no fixture — every input is a number handed straight to
score_game, because the gating rule is what is under test, not anybody's feed.
Whether the resulting picks win is a backtest, and those numbers live in
config.yaml's comments and `cfb_signals._FALLBACK_TIERS`.

```
python3 -m tools.verify.test_cfb_grading      # from the repo root
```

**`test_cfb_grading`** — CFB's verdicts, and four things that fail without
throwing. A TIE must be UNRESOLVED, not MISS: overtime has settled every
regulation tie since 1996, so a level score means the feed is wrong, and MISS
would write a confident wrong verdict into an append-only ledger. An OVERTIME
final must grade — ESPN keeps `name: STATUS_FINAL` and moves the overtime into
`detail: "Final/OT"`, so a grader matching the detail string would quietly
defer every OT result as PENDING. The TEAM-NAME JOIN must go through
`_team_ref` on both sides: measured over 300 competitors across six real 2025
dates, our abbreviations and ESPN's disagree for Air Force (AF vs AFA) and
Buffalo (BUF vs BUFF) — rare enough to survive spot-checking and to fail
silently in November, and comparing the two vocabularies directly would grade
every Air Force pick UNRESOLVED, making a real record read as an empty one.
And the ADAPTER BOUNDARY: MLB's and EPL's `SPORT_ADAPTERS` entries must still be
their own functions. Also pins that `config.yaml`'s `cfb.scoreboard_url` equals
`fetchers/cfb.ESPN_CFB_SCOREBOARD` — two copies for two real consumers, and
nothing else stops the grader reading a different endpoint from the builder.

Sabotage-checked in both directions when written: grading a tie as a result
fails exactly the four tie assertions, and trusting ESPN's `abbreviation` field
fails exactly the Air Force and Buffalo ones.

Since 2026-09-27 (105 checks) it also pins two ways the CFB record was quietly
wrong. THE PAGE LIMIT: above `limit=500` ESPN's college scoreboard returns 25
events with HTTP 200, so the grader saw 25 of a Saturday's 65 games and
deferred the rest, never graded. A stub that answers the way ESPN does must
yield all 65; a page as long as the limit must be refused
(`espn_dates.checked_events`); and a sweep fails any ESPN caller asking for
more than 500. Putting `fetch_slate` back on 1000 fails 4, dropping the
truncation check fails 1, NFL's replay lookup at 1000 fails 1. AN UNABBREVIATED
PROGRAM: a side like "Sacramento State" must grade, not fall to UNRESOLVED
through the leading-token rule; removing the whole-name match fails 1.

Since 2026-12-15 (129 checks) it pins THE DATE ESPN WAS ASKED. In bowl season
ESPN's college scoreboard stopped honouring the date: on the mornings of 12-13
and 12-14 the grader's one-date requests for 12-12 and 12-13 came back with
bowl games played 12-15..12-18, so four bowl picks (ALA −550, TLSA, UNT −440,
IU +105) were graded PENDING under the wrong dates by nine runs, and 12-12's
first run wrote a false `no_store` row. Every month key still returns the same
47-event bowl block. `cfb_bowl_dates_fixture.json` is that block and the real
one-date answers for 12-12, 12-13 and 12-15, captured live on 2026-12-15,
trimmed to `id`, `date`, `shortName` and `season.type`. `fetch_slate` now keeps
only events whose own Eastern date is the graded date
(`cfb_grading.slate_from_events`), and raises `OffDateSlate` (a
`RequestException`, so the grader dies with no ledger row) when the answer has
games but none on the date and the date lies outside the span it returned. On
a normal day the filter removes nothing: one request a day for 151 days,
2025-08-23..2026-01-20, listed 958 events, every one on its own Eastern date,
Hawaii's 11:59 PM ET kickoffs included.

| sabotage | fails |
| --- | --- |
| no date filter | 14 (the refusals, the 12-15 slate, the Eastern conversion, the four stranded picks, …) |
| the UTC date instead of the Eastern | 11 (BUFF @ UNT at 02:00Z, IU @ BYU at 01:00Z, the empty 12-17, …) |
| never refuse | 6 (both refusals and their messages, a date after the span, `fetch_slate`'s refusal) |
| always refuse an answer with nothing on the date | 1 (12-17, a day off inside the bowl block) |
| refuse only dates before the span | 1 (a date after it) |
| `fetch_slate` skipping the filter | 2 (both `fetch_slate` checks through the stub) |

The page-limit stub's events were moved onto the Saturday they are asked for
(a second edited field beside `id`), because the filter would otherwise drop
the fixture's 2025 dates.

The same block exposed a second defect, pinned in **`test_epl_fetch`** (44
checks), the suite that owns `espn_dates.fetch_window`: a month walk across
December and January received the block once per month key and listed every
bowl game twice. `fetch_window` now keeps an event's first appearance by id.
Dropping the id check fails exactly the block check (94 events, not 47);
de-duplicating events that carry no id fails exactly the no-id check.

Offline and deterministic. `cfb_games_fixture.json` is REAL ESPN data captured
from live responses across four 2025 dates — thirteen games including a genuine
overtime final (SMU 26-20 Miami) and both abbreviation mismatches — trimmed to
the fields the adapter reads. The POSTPONED and PENDING cases are built by
editing a real event's status block, because no postponed FBS game appeared on
any date sampled; the edit is confined to the one field those branches read.

```
python3 -m tools.verify.test_slate_dates      # from the repo root
```

**`test_slate_dates`** — the boundary between one day's games and the next, and
the two bugs that came from the pipeline holding two different answers.
`generate_insights` stamped the store with `generated_at.date()` — a UTC date —
while `signal_report` graded `yesterday` in US/Eastern. Those agree for any run
between about 04:00 and 23:59 UTC, which the workflow's 13:40/15:40 crons
comfortably were, so it sat there invisible. Then GitHub began firing them nine
to eleven hours late:

```
run 62  2026-08-27 23:02Z = 19:02 ET on the 27th -> yesterday = 08-26  graded
run 63  2026-08-28 00:34Z = 20:34 ET on the 27th -> yesterday = 08-26  again
run 64  2026-08-28 23:11Z = 19:11 ET on the 28th -> yesterday = 08-27  GONE
```

Both runs of that cycle asked about the same day, so nothing ever asked about
the 27th — and run 63 rolled the store forward to a UTC date of the 28th,
taking the 27th's pre-game snapshot with it. Two days of MLB picks went
ungraded and were written into an append-only ledger as `no_store` gaps. Every
run exited exactly as designed; nothing threw. The exact timestamps are pinned
here, along with the boundary either side of 04:00 UTC.

It also covers the two consequences. `slate_date` is a new per-row stamp saying
which BUILD a row came from, because `generated_at` could not answer that — it
is carried forward per row, so on EPL's three-day and CFB's seven-day fixture
windows a fixture first seen on the 27th reports the 27th forever. That fed
both the grader's diagnostic (which printed the genuinely baffling `covers
2026-08-27/2026-08-28 …, not 2026-08-28`) and `generate_insights`' overwrite
guard, which decides whether a late run may replace a clean pre-game snapshot
with a mid-game one. Both readers now prefer the new field and fall back for
pre-field rows. And an EMPTY SLATE — a league that simply did not play — is no
longer treated as a store/date mismatch: it used to die and write a `no_store`
row, which on the real 08-26..28 window produced three phantom gaps for CFB and
two for EPL on dates neither league had a single fixture. A non-empty slate
with no overlap is still fatal, and that contrast is asserted.

Sabotage-checked in all three directions when written: reverting the slate date
to UTC fails exactly the two source assertions, carrying `slate_date` forward
like `generated_at` fails exactly the freshness one, and removing the
empty-slate branch fails exactly the three clean-exit ones.

Offline: no network, no committed file touched, and the one grading path
exercised uses a stub slate. Both stdout and stderr are captured, because
`die()` writes to stderr and a test watching one stream would call a fatal
message "missing".

```
python3 -m tools.verify.test_nfl              # from the repo root
```

**`test_nfl`** — NFL's fallback tiers and its grading rules. Two groups, both
covering things that fail silently.

The tiers exist because nflverse publishes a season's `stats_team` release only
once that season has games, so **every week-1 game scored 0 / "No clear lean",
every year**. Two schedule-derived margin tiers fill it, and the property under
test is that a calibrated lean never contains one and a fallback lean never
contains more than one. THE BUG THAT MADE THIS FILE NECESSARY is pinned
explicitly: tier 0 is "the signals this bet type WEIGHTS", not "every declared
spec". NFL declares two specs carrying no weight — `scoring_margin` (excluded
for collinearity with off_epa) and `rest_diff` (dropped by the calibration) —
and `games.csv` publishes rest for FUTURE games. So a week-1 matchup with no
play data at all still had a non-None `rest_diff`; reading that as "tier 0 has
something" suppressed both fallbacks, while rest, carrying no weight,
contributed nothing in their place. Every opening-weekend game scored 0 — the
exact state the fallbacks exist to end. It was found by building the real 2026
opener, not by reasoning, which is why it is measured here now.

On grading, **a tie is a PUSH**. NFL overtime need not produce a winner and
about one game a season ends level; every book returns the stake. `cfb_grading`
returns UNRESOLVED for the same score line, because college football abolished
ties in 1996 and there a level score means the feed is broken — same shape,
opposite meaning, which is why the two are separate files rather than one
"football" grader. Grading a tie MISS is a quiet once-a-season wrong verdict in
an append-only ledger. And **the store's key is not the feed's key**: the store
is keyed by nflverse's `game_id` (`2026_01_DAL_PHI`), which ESPN has never heard
of, so `fetch_slate` re-keys the scoreboard through `games.csv`'s `espn` column
and drops any ESPN event with no nflverse counterpart rather than keeping it
under an id the store can never match.

Sabotage-checked in three directions when written: keying tier 0 on declared
specs rather than weights fails exactly the three unweighted-spec assertions,
grading a tie as a result fails exactly the four tie assertions, and keying the
slate by ESPN's id yields ids no store can match.

`nfl_games_fixture.json` is REAL ESPN data captured across five dates — 11
games including overtime finals and the genuine 40-40 GB-at-DAL tie of
2025-09-28, found by scanning `games.csv` for `result=0` rather than hoping one
turned up in a sample. PENDING and POSTPONED are built by editing a real
event's status block; no postponed game appeared on any date sampled.

```
python3 -m tools.verify.test_epl_coldstart    # from the repo root
```

**`test_epl_coldstart`** — what August scores on. EPL form never crosses a
season boundary (promotion and relegation turn over three clubs a summer, so
last season's table is a different league), so below `MIN_MATCHES` `score_game`
returned `{}` for every fixture: no lean, no Signal Score, **nothing to bet**,
through the whole of August and most of September, every season. EPL was the
last active sport producing no scores at all.

ONE TIER, not the two CFB and NFL carry, and the asymmetry is deliberate: those
sports need a mid-season fallback because their calibrated signals vanish for
reasons unrelated to the calendar (no CFBD budget, an unjoinable schedule
source, an unpublished nflverse release). EPL's inputs come from the same
scoreboard as its fixtures, so above the gate the weighted model is always
there — and `MIN_MATCHES = 5` already puts the handoff at match 6, which is
where the measurement puts it.

Four things are pinned, all silent when wrong. **The `{}` contract survives** —
a cold match whose fallback is also empty (a promoted club, no prior Premier
League season) must still return `{}`, or the store fills with markets reading
"No clear lean" at score 0. **Above the gate nothing changes**, even with a
prior-season number pointing hard the other way. **Both markets, one lean** —
double_chance and match_result score off the same lean at bars 55 and 75, and
the fallback feeds both. And **the card cannot lie**: unlike CFB and NFL, an EPL
club under the gate usually HAS played, so the card would print "3.00 goals per
match" off a single 3-0 beside a lean that deliberately ignored it. The
prior-season row leads and the in-season rows carry their denominator.

Sabotage-checked in three directions: not dropping the fallback above the gate
fails exactly the four no-change assertions, removing the `{}` guard fails
exactly the three promoted-club ones, and dropping the half-season floor fails
exactly the exclusion ones.

No network — every input is a number handed straight to `score_game`.

```
python3 -m tools.verify.test_season_phase     # from the repo root
```

**`test_season_phase`** — every ledger pick row names its season phase, and
the all-time record keeps each phase apart. Nothing in the pipeline filters by
game type, so MLB's playoffs and spring training, CFB's bowls and NFL's playoffs
are scored and graded like any other slate. Without the tag they would fold
silently into the regular-season headline and change what it means. Pinned:
each adapter reads its own feed (MLB `gameType`, ESPN `season.type`; EPL is
always regular), and an unknown code maps to None rather than "regular"; every
pick row is stamped; an untagged row, meaning every row written before the
field existed, reads as regular and reports byte-identically; and once a
postseason pick exists, the headline is regular season only, with the
postseason on its own line and its own date count.

Sabotage-checked in three directions: mapping MLB's wild-card `F` to regular
fails 8 of 53, dropping the phase filter from `ledger_totals` fails 3, and
defaulting an untagged row to None fails 3. The second also caught a real bug
before commit: a 19-character label left no space before the record.

`season_phase_fixture.json` is REAL StatsAPI and ESPN data captured 2026-09-24
across dates that cover every phase: MLB R/F/D/W/S, NFL preseason, regular
season and postseason, CFB regular season, a bowl and the championship, and
EPL.

```
python3 -m tools.verify.test_backtest_season  # from the repo root
```

**`test_backtest_season`** pins `backtest_season.py`'s exit code. From
2026-08-27 to 2026-09-24 every date raised, was logged and skipped, and the
script still exited 0 ("0 dates graded, 7 skipped"). The suite drives the real
`main()` with only `backtest_date` stubbed:
- every date skipped exits 1, for both a TypeError and a network error;
- an all-off-days range (an offseason) exits 0;
- a partial skip exits 0 with a WARNING naming how many dates are missing;
- a clean run is quiet.

Sabotage-checked: removing the all-skipped branch fails 4 of 10 checks, and
counting off days as skips fails 2.

```
python3 -m tools.verify.test_mlb_odds         # from the repo root
```

**`test_mlb_odds`** covers MLB price capture, added 2026-09-25, and the
market gate it needed. Three silent failures are pinned:
- **The join.** MLB is keyed by StatsAPI `gamePk`, and the feeds' abbreviations
  disagree for two clubs (StatsAPI AZ/CWS, ESPN ARI/CHW). So the join uses full
  team names, and all 30 match.
- **Doubleheaders.** Our side is ordered by game number, because StatsAPI
  listed BAL@NYY game 2 at a placeholder 20:10Z when the real start was
  23:05Z. A pair whose game count differs between the feeds is left unpriced
  rather than guessed.
- **The market gate** (`espn_odds.PRICED_MARKETS`). A price is matched to a
  pick by the leading team token of its side, so without the gate an MLB
  `team_total`, `run_line` or `first_five_moneyline` pick would carry the
  full-game moneyline. This is checked at the helpers, the ledger and the card.

Sabotage counts: removing the gate fails 9 of 29, reading ESPN's abbreviation
instead of its name fails 10, dropping the count check fails 2, and ordering
by start time fails 1. `mlb_odds_fixture.json` is the real 2026-09-25 ESPN MLB
scoreboard and StatsAPI schedule, chosen because that slate had both
doubleheaders and both abbreviation mismatches.

```
python3 -m tools.verify.test_bet_board        # from the repo root
```

**`test_bet_board`** covers the Track record page's board (`bet_board.py`; the Bets tab until 2026-12-24), added
2026-09-25. Four silent failures are pinned:
- **The record is matched on price, not score.** Matching on score set App
  State (+440, needs 19%) beside CFB's 44-14 record for 40+ picks, which
  favourites had earned, and read it as a 65-point edge.
- **Signal Score ranks both lists.** At 30 graded picks the price band's
  sample label changes. The rank stays independent of the band and
  `gap` stays `None`.
- **The split.** −200 exactly is a parlay piece; −199 is a straight bet.
- **The build survives the board.** An exception in it costs the tab, not the
  run.

Sabotage counts: score-matching fails 6 of 28, dropping the 30-pick gate fails
2, moving −200 to the straight side fails 1, counting postseason rows fails 1,
and re-raising from the board's `except` fails 1. `bets_fixture.json` is 14
real games from the store at `f99baf7` plus real ledger rows. Its two edits are
listed in its `_edits` field.

**The market legs and the leans' record (2026-12-07, 43 checks).** The
leans lost money at the price in every active sport, so the page's tickets are
now built from `legs`: both sides of every game with a two-sided price, chosen
by the price alone and carrying no model field. Pinned on the same fixture: 24
legs from 12 games, including the three games the model had no lean on; not the
game whose line was pulled (OFF, with a stored price); each game's two market
chances sum to 1; a side priced alone gives no leg; legs come in start order.
`lean_record` is the report's "At the price" figure (a hit returns
1/break-even − 1, a miss loses $1) with a stood-down sport left out. Sabotaged
six ways (4, 1, 1, 1, 1, 1 fail). One planned cut, `return []` → `continue`
on a missing price, turned out not to be a break at all: `fair_prob` needs
both prices, so neither side of a half-priced game is emitted either way. The
check was re-sabotaged with a lone price standing in as its own chance.

```
python3 -m tools.verify.test_caution_notes   # from the repo root
```

**`test_caution_notes`** covers the starting-QB warning, added
2026-09-25, on the card and the Bets row. The model's QB override acts only on
an official Out or Doubtful, so a starter who missed every practice before
Saturday's final report looked healthy. Caleb Williams was that case on
2026-09-25, with CHI as the model's pick at 62. Pinned:
- A starter who did not practice, with no status yet, gets a note.
- A clean bill (Full practice, no status) gets none.
- The note reaches the card and the Bets row, and nothing in scoring reads it.

Sabotage counts: noting only rows with a game status fails 3 of 12, noting
Full practice fails 2, and dropping the field from the games section or the
Bets row fails 1 each. `nfl_injuries_fixture.json` is five real rows from
nflverse's `injuries_2026.csv` as published 2026-09-25, unedited.

Since 2026-09-26 it also covers the **CFB early-read note**
(`fetchers.cfb.early_form_note`): a lean resting on three or fewer FBS games per
team, unadjusted for opponent, says so. App State +440 at NC State (two games
each) was the case. The 2023-25 backtest puts the cost at 66% in weeks 2-4 vs
78% from week 8. Moving the bar to "two or fewer" fails 1 of the suite's 17.

```
python3 -m tools.verify.test_cfbd_budget      # from the repo root
```

**`test_cfbd_budget`** covers the CFBD monthly budget, added 2026-09-26. The
only guard before it was 12 calls per run, which allows 1,440 a month. Pinned:
- A month with no stored count starts from the measured seed (86 for
  September 2026), not zero.
- At the budget, no further request goes out, and the refused calls return
  empty rather than raising.
- The count survives every return path, including the early ones that replace
  the committed cfb cache.

Sabotage counts: capping at the per-run ceiling only fails 4 of 15, dropping
the count from the no-schedule return fails 1, ignoring the seed fails 1, and
rebuilding the cache from scratch in `fetch_team_form_data` fails 1.
No network: a stub session stands in, and the env flags are set inside the test.

Since 2026-09-26 it also covers **caching a week when its data is complete**
(`fetchers.cfb._week_complete`). cfbfastR's `completed` flag runs days behind,
so weeks 1-3 of 2026 each reached the cache 5-6 days late, and every run in
between re-fetched them. A real week 3 whose flag is edited to read incomplete
(the one documented edit) must be cached from its complete CFBD data. With one
team's row dropped, it must not be. Removing the rule fails 1 of 18, and
ignoring the missing row fails 1.

```
python3 -m tools.verify.test_opponent_adjust  # from the repo root
```

**`test_opponent_adjust`** covers the CFB opponent adjustment, added
2026-09-26: `fetchers.cfb.build_team_form_adjusted`, which production scores
on since that day, and the `cfb_opponent_backtest.py` harness whose verdict
switched it. Pinned:
- The adjustment moves the right way on real data. App State, after East
  Carolina and Charlotte, is rated as allowing more; NC State, after Virginia
  and Vanderbilt, as scoring more.
- It stays point-in-time: a week-W form never sees week W.
- The harness is walk-forward (training strictly before testing) and paired.
- The AUC handles ties (a no-lean game scores 0).
- A backtest's own CFBD cap holds.
- Production scores on the form the weights were fit on: the real
  `build_game_entities` on the fixture's week-3 slate carries
  `build_team_form_adjusted`'s values at `FORM_SHRINK_GAMES`, the card labels
  say "opp-adj", and `cfb_backtest.py` defaults to that same form.

Sabotage counts (26 checks): flipping the opponent correction's sign, leaking
week W, training on the test season, ignoring tied ranks and resampling the
two variants separately each fail 1. Production back on raw form fails 2;
production at a different shrink, the label without "opp-adj" and the
backtest defaulting to raw each fail 1. The unpaired sabotage first passed
undetected, because a perfectly separating lean scores AUC 1.0 on every
resample; the check now uses noisy leans. `cfb_form_fixture.json` is the real
2026 schedule for weeks 1-3 and the CFBD rows for those weeks as
`data/boxscores.json` cached them, unedited.

```bash
python3 -m tools.verify.test_stand_down       # from the repo root
```

**`test_stand_down`** (added 2026-10-25, 31 checks) covers standing a sport down,
meaning leaving it out of `active_game_sports`. MLB was stood down mid-World
Series, when its frozen partition still held a live pick. The suite pins
behaviour on both sides of that:

- A stood-down sport whose store **covers** the date grades it exactly as an
  active sport would. Its rows match an active run's, and its verdicts match
  the live ledger's for the same picks (both MISS).
- An already-graded date is not graded again, and makes no fetch.
- A store for **another** date, or an empty one, exits clean with **no row
  and no fetch**.
- With the same inputs and the sport **active**, the run still records
  `no_store` and fails.

It also pins `configured_game_sports` as the gate's one definition: the
`is None` kill switch, the fallback, and `generate_insights` built on it.

The fixtures are real. `stand_down_fixture.json` is commit `f3bf07f`'s MLB
partition (2026-09-23), trimmed. The finals are the StatsAPI games already in
`season_phase_fixture.json`. Every run uses a scratch directory, and the live
`data/` files are never opened.

Sabotage-checked in three directions, with measured counts:

- Disabling the branch fails 9 of 31: the World Series false gap, reproduced,
  and a second same-day run re-appending both rows.
- Skipping a stood-down sport outright fails 5: the stranded pick.
- Using `or` instead of `is None` fails the 3 kill-switch checks.

```bash
python3 -m tools.verify.test_clv_first_seen   # from the repo root
```

**`test_clv_first_seen`** (added 2026-10-29, 37 checks) covers measuring CLV
from our first capture rather than the book's open. On 2026-10-22 the
book-open baseline turned out to be the whole of NFL's "+7.90pp". Then on
2026-10-29 production printed CFB's book-open +1.87pp on 133 picks with no
caveat, because the only caveat was `n < 100`. The suite pins four rules:

- **The anchor is written once**, on real PHI @ JAX history: it holds −285
  while the line runs to −410 and closes at −395. A game first stored unpriced
  (CFB 401856713), or with no scored standout (IND @ WAS), anchors only once it
  has both.
- **The graded side reads its own anchor price** from a snapshot of both sides.
- **The ledger row carries both baselines, each named**: +5.8pp and +32.2pp on
  PHI @ JAX. The second is the real 2026-10-11 row's value.
- **The report names every baseline.** First capture is the headline, with an
  interval and a verdict. The book-open line is labelled "not a model result"
  and gets no verdict at any n. The two pools never merge.

`first_seen_fixture.json` holds real committed store states at named commits.
Two edges were never observed, so each is built by editing exactly one field:
a dropped line (`odds` blanked), and a standout with a side but score 0.

Sabotage-checked five ways, sources byte-identical afterwards:

- Re-taking the snapshot every run fails 6.
- Dropping the scored-standout requirement fails 1. It passed silently until
  the score-0 edge was added, because an absent standout already has no side.
- Reading the snapshot's side instead of the graded side fails 1.
- A verdict on the book-open line fails 1.
- Pooling the two baselines fails 3.

```bash
python3 -m tools.verify.test_market_bands     # from the repo root
```

**`test_market_bands`** (added 2026-12-03, 22 checks since 2026-12-06) covers the "Against the
market, by score" section under NBA's all-time record
(`signal_report.market_band_lines`). On 2026-12-03 NBA's live picks were 66.7%
against a backtest of 77.3% over the same weeks of earlier seasons, which reads
as a reason to change the weights. But the market's no-vig chance on the same 87
picks was 73.1%, so most of that gap came from the games, not the model. The
suite pins five rules:

- **Hit rate is compared with the no-vig chance of the same side**
  (`parlay_boost.fair_prob`), and the real numbers are pinned: all 58-29
  against 73.1%, −6.4pp [−16.2, +2.9]; 70-79 13-13 against 67.8%.
- **The latest run per slate**: a date graded twice counts once.
- **A row without both moneylines is excluded and counted**, never read as
  a coin flip.
- **Only NBA prints it**, and a ledger with nothing measurable prints nothing.
- **The verdict follows the interval.**

`market_band_fixture.json` holds every NBA ledger row at `dc41c06`, trimmed.
A superseded run and a one-sided price never occurred in NBA's ledger, so each
is built from one real row with one field changed.

Sabotage-checked five ways, sources byte-identical afterwards:

- The raw (vig-included) price instead of no-vig fails 5. The all-line then
  reads −9.4pp, "below zero": the vig alone would have printed a verdict
  against the model.
- Reading every run, not the latest per slate, fails 1.

Section 6 (2026-12-06) pins two things about the all-time block on
`regrade_fixture.json`, CFB's 2026-10-17 graded by two runs on 10-18 (real,
unedited). **Every line reads each slate's latest run**: "At the price" printed
34-16 on 50 there before, and the book-open drift line counted 28 of 50. And
**leans past the bettability cap are printed apart from the bettable picks**
(2-2 on 4 past it; 15-6 on 21 bettable, the −1000 lean exactly at the cap among
them). Sabotaged: every run read again fails 4; the cap compared with `>=`
fails 2; the split removed fails 2.
- Reading a one-sided price as 0.5 fails 3.
- Removing the sport gate fails 1.
- Testing "clears zero" on the upper bound fails 1.

```bash
python3 -m tools.verify.test_line_shop        # from the repo root
```

**`test_line_shop`** (added 2026-12-03, 115 checks since 2026-12-23; five pin the owner's
DraftKings-only config, and one, since 2026-12-07, that the board's market
`legs` get the same line as a lean, sabotaged once: 1 fail) covers
`line_shop.py`: every
book's moneyline from The Odds API, the best price among the reader's books,
and its edge against Pinnacle's no-vig chance. The suite pins five rules:

- **The credit budget.** One paid call per sport per Eastern day, after a free
  balance check. Nothing is bought at or below the 150-credit reserve or for a
  sport with no game still to start, and no key means no call.
- **The join**: same Eastern date and both clubs. ESPN's 7:30 tip still joins
  the feed's 7:40, and CFB's "Texas" names neither "Texas Tech Red Raiders"
  nor (as "Miami") "Miami (OH) RedHawks".
- **The prices.** The best price is taken from the configured books only. The
  chance is the reference's no-vig price, and no edge is claimed outside
  −250…+100: WSH +370, the capture's only raw edge, gets none.
- **The board**: a best price on each row, and edges sorted largest first for
  games still to start.
- **Settle and report**: append-only and write-once, settled by the home side's
  result, with no report figure until an edge has settled.

`line_shop_fixture.json` holds the real paid NBA response of 2026-12-03, the
three free `/events` responses, and the store at `dc41c06`. Two inputs are
derived or edited, each documented: `start_utc` from the store's own start
time, and one price (BetRivers CLE −180 → −150) to make an in-band edge.

**The survey (section 7, 2026-12-07, 47 checks).** Eight more books
(`line_shop.survey`: FanDuel, BetMGM, BetRivers, ESPN BET, Hard Rock, Bally,
betPARX, Fliff) ride on the same call. Pinnacle, DraftKings and the eight make
ten names: still one region and one credit. They are logged and never offered.
A row's best price is still DraftKings' own (−179, not BetMGM's −175), and a
surveyed book's edge is not on the page. The report's survey line counts edges
at DraftKings against edges at any priced book, and settles apart the sides
only another book had. An eleventh name raises (it would double every call's
cost), and a survey that repeats the book or the reference is de-duplicated.
Sabotaged six ways: 1 / 4 / 3 / 1 / 1 / 1 fail.

Sabotaged eight ways in Python (1 / 1 / 1 / 4 (the suite stops) / 3 / 2 / 4 / 3
failures; see the docstring) and three ways in the browser suite's line-shop
checks: the edge never printed (1), edges not following the sport filter (1),
and the section shown with no capture (5, including two section-count
checks it pushes out of order). A fourth, the "best elsewhere" line shown
when DraftKings is the best price, fails 1.

```bash
python3 -m tools.verify.test_nba              # from the repo root
```

**`test_nba`** (added 2026-10-31, 92 checks) pins the NBA data layer (the picks and the
boards built on it have their own suites, below). Every rule it checks fails silently:

- **The counted-game rule needs both halves.** `season.type == 2` alone admits
  All-Star games and the NBA Cup final. Competition type STD alone admits
  preseason. `neutralSite` separates nothing.
- **Slate dates are Eastern.** Three fixture games cross UTC midnight.
- **Form reads only decided, counted games.** ATL has a preseason game, NY the
  Cup final and CLE an unplayed 0-0, each beside a counted game, so a leak
  shows up as a wrong game count.
- **A level score is UNRESOLVED,** because the NBA cannot tie.
- **Postponed shells are not games.** These are real: all four of 2025-26's.
  Each passes the counted-game rule and reads state `post` with "0"/"0", yet
  must grade POSTPONED and count toward nothing. The makeup gets a new id.
- **`NBA_TEAMS` equals the `/teams` capture.**

The expected counted set is read from the capture's own case labels
(`_provenance.cases`), not computed by the code under test.

It also pins that `nba_backtest.point_in_time` never lets a game see its
own result or a later one, checked on 400 real 2025-26 games.

Sabotage-checked eleven ways: 7 / 15 / 14 / 6 / 2 / 1 / 1 / 1 failures, 4 and
7 for the two postponed-shell cuts, and 3 for a game seeing its own result. Cut S3
(filtering on `neutralSite`) fails in both directions.

```bash
python3 -m tools.verify.test_nba_price_capture   # from the repo root
```

**`test_nba_price_capture`** (added 2026-11-10, 58 checks) pins the NBA price
capture (`nba_price_capture.py`, `capture-nba-prices.yml`). NBA prices exist
only before tip, so every mistake is unrecoverable and silent:

- **What is kept:** status `pre` plus an odds block, nothing else. The expected
  three events are read from the fixture's own labels. The counted-game rule
  must not drop rows, a started game is never stored, and an `OFF` moneyline
  is kept as a refusal to quote.
- **Change-only price rows plus a run row.** An unchanged quote writes no price
  row; a moved one writes exactly one; a line moving back is judged against
  the latest row. Each run that saw a price lists the ids it saw.
- **Append-only.** Existing bytes stay in place, a torn last line cannot fuse
  with a new row, and an unparseable line neither stops the capture nor is
  repaired.
- **Failure writes nothing wrong.** Every request failing exits 1 with the file
  byte-identical; one day failing still captures the rest; an idle run and
  `--dry-run` leave the file untouched; a full 500-event page is refused.
- **Days asked are yesterday, today and tomorrow, Eastern**, one single-day
  request each at `limit=500`.
- **Capture only:** the module reads neither gate (the NBA was in neither when this was
  written, and has been in both since 2026-11-11), it imports no builder, grader or
  store, and the workflow commits only the price file and, since 2026-12-21, the saved
  box scores.

The fixture is `nba_games_fixture.json`, unedited. Four edges were never
observed, so each edits one field of a real event: a moved line, a started
game still carrying odds, an `OFF` moneyline, and an unknown competition type.

Sabotage-checked seventeen ways, source byte-identical afterwards: 2 / 2 / 1 /
8 / 3 / 10 / 3 / 6 / 2 / 4 / 1 / 3 / 1 / 4 / 1 / 1 / 1 failures (the table is
in the suite's docstring). Two cuts first crashed the suite instead of
failing checks; the lookups were made tolerant.

```bash
python3 -m tools.verify.test_parlay_boost     # from the repo root
```

**`test_parlay_boost`** (added 2026-11-10; 78 checks since 2026-11-12, when
section 7 added `suggest`, the value and Kelly-growth tickets the page names,
sabotage-checked 16 ways in the suite's docstring) pins what the Bets tray
says a profit boost is worth (`parlay_boost.py`, and `fair` on each
`bet_board` leg). Every way the number can be wrong reads as a reason to bet:

- **The boost multiplies winnings, not the payout:** +312 at 50% pays +468.
- **The chance is the market's, vig removed,** from both sides' prices. A
  one-sided price gives none.
- **Vig compounds:** the break-even boost rises with each leg.
- **Promo terms are hard lines:** a −200 floor admits −200 and refuses −201;
  a +300 minimum admits +300; every unmet term is listed.
- **No chance beats a wrong one:** same-game legs and legs without a market
  chance get no probability and no value.
- **No default promo and no score in the price.**
- **Shared legs are named** (since 2026-12-03, 80 checks): `suggest`'s
  `shared` lists the legs two different tickets have in common (CAR on the
  fixture board), and is empty when the two are the same ticket. The browser
  suite checks the second card says so and the first, or a single ticket,
  does not. Sabotaged four ways, one check each: `shared` filled for one
  ticket, or with the legs not in common, in each copy.

The board is the real `bets_fixture.json`. Sabotage-checked thirteen ways:
5 / 8 / 2 / 2 / 6 / 1 / 1 / 1 / 1 / 2 / 1 failures in `parlay_boost.py`, and
8 / 9 for the two `bet_board` cuts.

**Every priced side (section 8, 2026-12-07, 94 checks).** The legs are now
both sides of every priced game, so the suite pins two rules that a lean pool
never needed: no ticket carries two sides of one game (swept over four promos),
and `opposed` names the game where the two tickets take opposite sides, since
they can then never both cash. The fixture board's real answer: value NYM TOR
CAR (+686, 15.7%, +23.7%), better than the lean pool's best (+20.9%) on the same
board; growth WSH CAR BAY (+456, 21.8%); opposed NYM/WSH; shared CAR. A −120
leg floor leaves only WSH and NYM, one game, so no ticket. Sabotaged three ways
(8, 8, 1 fail).

**A boosted single (section 9, 2026-12-07, 105 checks).** DraftKings also
boosts a single straight bet, so the promo gained a **Max legs** term. Min legs
1 searches singles as well as parlays, Max legs 1 searches singles only, and a
blank minimum still means 2. On the fixture board a 50% boost on one bet names
NYM −109 alone: pays +138, cashes 49.9%, worth +18.5% (Kelly 13.5%). At 25% it
is worth +7.1%. With Min 1 and no maximum, the value ticket stays the
three-leg parlay (+23.7%) and the growth ticket becomes the single. A maximum
under the minimum names nothing and says why. Sabotaged four ways in Python
(5 / 5 / 1 / 1 fail) and four in `bets.js`: the minimum floored at 2 fails 3
browser checks, the maximum ignored by the search 2, the tray ignoring it 1,
and a maximum under the minimum searched anyway 1.

**A leg at exactly the shortest price an offer allows (section 10, 2026-12-26, 116 checks; 3
browser checks in `track record`, 2 in `parlay offer`).** The board stores −155 as 1.645161 and the
minimum is 1.6451612903, so −155 was refused as "shorter than −155", as was the leg at 145 of the
300 minimums from −101 to −400. `make_fixture._leg_minimum` writes down Python's own answers: every
minimum with the leg a point shorter, at it and a point longer, and the real offer of 2026-12-24
that went from BET to No bet. `run.js` holds the page to them. On the code before the fix 5 Python
checks and 4 browser checks fail. Sabotaged 9 ways in Python and 7 in `bets.js`:

| Broken | Python fails | Page fails |
| --- | --- | --- |
| the rounded decimal compared again | 5 (`check` alone 2, `eligible_legs` alone 5) | 4 |
| the minimum itself refused | 7 | 5 |
| a point shorter allowed | 6 | 5 |
| American prices compared as plain numbers (−100 under +100) | 2 | 2 |
| legs with no American price not checked | 7 | 1 |
| the tolerance widened to 1e-6 / removed | 1 / 1 | 1 / not tried |
| the minimum ignored | not tried | 6 |

**A ticket at exactly the lowest total an offer allows (section 11, 2026-12-26, 129 checks; 5
browser checks in `track record`).** The same rounding, multiplied: −300 and −200 make +100 and were
refused as "pays under +100". `make_fixture._total_minimum` lists the 1,267 tickets of one to three
legs from −101 to −400 that are within 5 in a million of one of seven totals (six places can move
three legs by 1.5), judged in whole numbers: 444 exactly on the line, 408 just over, 415 just under.
Python, the page and the boost calculator, which never had the fault, are each held to all of them.
The code before the fix is wrong on 218: 214 on the line, 2 just over it, and **2 let in just under
it**, which is why the tolerance is pinned from both sides. Seven totals DraftKings printed itself
(+599 for legs that make +599.904) are held to the same answer. 6 Python checks and 4 browser checks fail
on that code. Sabotaged 10 ways in Python and 6 in `bets.js`:

| Broken | Python fails | Page fails |
| --- | --- | --- |
| the rounded prices multiplied again | 6 (`check` alone 5, `suggest` alone 6) | 4 |
| the line itself refused | 7 in `suggest`, 8 in `check` | 3 |
| no tolerance (4/3 is not exact in a float) | 1 | 1 |
| the tolerance widened to 1e-6 | 2 | 2 |
| the tolerance widened to half a point | 7 | not tried |
| the ticket paid at its own prices, not the board's | 1 | 1 |
| no fallback for a leg with no American price | the suite stops with an error | not tried |
| the lowest total ignored | not tried | 4 |

The browser suite's `bets` group (now 235 checks in all, was 218) pins the
page's numbers to that module on the same board, plus two bugs it found while
being written: a promo change that rebuilt the rows swallowed a tap made in
the same gesture, and the nested render threw. Sabotaged six ways: payout
multiplied (3 fail), floor reversed (3), whole-view re-render on a promo
change (1, the lost tap), a non-number read as zero (1), break-evens used as
the chance (4), break-even boost rounded down (1). The non-number check first
**passed under sabotage** (it typed into the floor field, where a zero is
inert) and was moved to the boost field.

**The tickets the page names (2026-11-12, 18 browser checks in `bets`;
numbers updated 2026-12-07 for the market legs, below).**
`bets.js` copies `parlay_boost.suggest`, and the browser checks are that
module's own numbers on the same fixture board, so the copies cannot drift:
50% / 3+ legs / +300 names TOR CAR CWS at +468, 21.3%, +20.9%; with no total
minimum the value ticket is unchanged and the Kelly-growth ticket is CAR BUF
BAY (+261, 32.2%, +16.2%, Kelly 6.2%). Also pinned:
the underdog is never a leg, the tickets follow the sport filter, "Use these
legs" loads exactly the ticket shown, a 5% boost gets no recommendation and no
button, the promo is remembered across a reload and unreadable saved terms are
a blank form, a row shows the market's chance, the Straight list counts the
owner's singles line, and a game that has started leaves the board while a row
with no start instant stays. Sabotaged nine ways in `bets.js` (boost on the
whole payout 4, underdogs as legs 5, started games kept 2, promo not saved 2,
the wrong ticket loaded 1, the filter ignored 1, "likelier" with no bar 2, a
losing ticket given a button 1, saved terms unguarded 1), suite 264 of 264
again after each restore.

```bash
python3 -m tools.verify.test_nfl_winprob      # from the repo root
```

**`test_nfl_winprob`** (added 2026-11-11, 63 checks) pins the NFL
win-probability model (`nfl_winprob.py`), which a weekly job refits, plus the
card line and Bets row note built from it. Each failure it guards is silent:

- **No leakage:** flipping every result in the tested season leaves that
  season's predictions unchanged (and flipping an earlier one moves them).
- **Price-blind:** removing or inverting every market number on the training
  rows leaves the fit identical.
- **Direction:** home minus away; a better home team, an away QB out and a
  true home venue each raise the home chance.
- **Unknown is not even:** a missing gap is centred and flagged in its own
  column.
- **The fit is the optimum** (penalised gradient zero) and deterministic.
- **A bad refit is refused:** no better than always-home, or built on fewer
  games than the model on file. A quiet week rewrites nothing.
- **A missing model costs the probability, not the slate,** and the raw
  features are still recorded.
- **The row note is one-sided:** model at least 5 points above the market.

Fixture: `nfl_winprob_fixture.json`, 1,355 real decided games 2021-2025
captured through the production builder. Sabotage-checked 22 ways (table in
the suite's docstring); three of its own checks were wrong when first written
and are recorded there. The browser suite (now 240 checks) pins the card's
model line and was sabotaged three ways (1 / 1 / 4 failures).

```bash
python3 -m tools.verify.test_nfl_live_inputs  # from the repo root
```

**`test_nfl_live_inputs`** (added 2026-12-22, 201 checks) pins what the live NFL
builder hands its models. It exists because the site served something other than
what the backtests graded, twice, with every run green:

- **Served equals graded.** For two real week-14 games, `build_game_entities`
  and `nfl_winprob.collect` must give the win model identical features. Last
  season's margin had reached the live model in week 1 only.
- **A quarterback's absence lasts as long as it lasts**, on the report or on
  injured reserve, until the backup has more than half the season's starts.
- **A returning starter** is not an absence, even when his fill-in is listed;
  **a benched one** hurt later is not either; **a rested one** is still the
  starter in the playoffs.
- **Conflicts:** this week's reserve list beats a Questionable; this week's
  report beats last week's roster; before statuses are published last week's
  Out stands unless he has practised fully.
- **The schedule's starter is checked against who threw.** It names Lawrence for
  a game Ewers played and Lock for four of Darnold's; `correct_starters` puts
  them right, leaves games where both men threw alone, and the weekly refit
  reads the same rows. No player file, no correction, no lost slate.
- **Missing statistics are not evidence that he played.** The reviewer's case,
  five ways (week not published, rows short of the club's attempts, no team row,
  no file, outage): Lawrence is unverified, Dallas stays at 66.84%, the note gives
  both claims and each source's age, and there is no bet. This week's report
  settles it either way. Questionable, an unplayed game and a man with no
  absence on record are not conflicts.
- **A lost roster file costs the reserve list, not the slate**, and a starter who
  missed the last game is then unverified, not benched.
- **An unverified game is on no bet list**: not the card, the leans, the market
  legs behind tickets and price edges, or the paper trader; its graded lean is
  flagged.
- **The card never starts a man it rules out.** A first missed game, or a backup
  who is out too, reads "Starter TBD". Swept over every game in the fixture, and
  checked again on the rendered page by the browser group `nfl starters`, on fifteen
  cards the live builder made (`make_fixture._nfl_cards`). Two of them are the
  cards the owner found.
- **Official, practice and carried-forward words are told apart.**

- **The win model is a stored fit** (`nfl_model_fixture.json`, 2026-12-15), here
  and on the browser suite's quarterback cards. The live file changes every
  Tuesday: the refit of 2026-12-22 failed 39 checks here and 7 in the browser
  with nothing wrong. Checked by running both suites over the live fits of 12-15
  and 12-22 and over one with every weight reversed: the same results, and the
  same cards to the last number.

Every case is a real club season run through the real builder, so the suite
does not care how the rule is written: it ran unchanged against the old code
(28 of its first 54 checks failed). Fixture: `nfl_live_inputs_fixture.json`,
unedited nflverse rows, plus one healthy quarterback and one lineman a week for
each opponent (the capture is trimmed to one club, and a club nobody lists is how
a broken file looks). Sabotage-checked 94 ways, tables in the docstring.

- **A file that is not there is not good news.** The injury report, the roster
  and the team statistics are each lost five ways (404, 200 with nothing in it, a
  page of HTML, a file that stops short, an outage), alone and together. All five
  must give one answer: the game held back wherever the loss hides something,
  the card and the log naming the file, and never a changed prediction without a
  warning. A club with nobody hurt, week 1, and a report not yet due must not
  trip it, and no complete-file game of the fifteen captured seasons may.

```bash
python3 -m tools.verify.test_nba_live         # from the repo root
```

**`test_nba_live`** (added 2026-11-11, 63 checks) pins the NBA picks path:
`nba_signals`, the fit `config.yaml` ships, and `fetchers.nba`'s games builder.
It was built in a sandbox that cannot reach ESPN, so the checks carry what a
live run would otherwise have shown:

- **The site scores what the backtest measured:** the live path's own
  functions reproduce `nba_backtest.score_record` on all 1,230 games of
  2025-26.
- **Config is the fit:** scales, home shifts, thresholds and the bettability
  cap are re-derived from the dataset and compared with `config.yaml`.
- **No look-ahead; tiers do not mix; a neutral site gets no home shift.**
- **Only counted games, on the Eastern date; an off day serves the next slate.**
- **A price is display, never an input:** a game scores identically with its
  odds block removed.
- **A season that cannot be read raises; one unreadable game costs only itself.**

Fixtures are the real `nba_games_fixture.json` and `nba_seasons_2024_2026.json`.
Sabotage-checked 17 ways that fail (1 to 7 checks each; table in the suite's
docstring), plus two cuts that fail nothing because the rule they remove is
enforced a second time elsewhere, which the docstring records.

```bash
python3 -m tools.verify.test_nba_leaderboards # from the repo root
```

**`test_nba_leaderboards`** (added 2026-11-11; 69 checks since 2026-12-04: nine
pin the minutes context on each row, sabotaged six ways, and eleven the
blank-minutes rule, sabotaged five) pins NBA's Who's Hot
boards: `fetchers.nba.fetch` and the box-score reading under it. Every failure
it guards still renders ten names with plausible numbers:

- **A night off is not a game with zeros.** 457 of the fixture's 3,108 rows are
  did-not-plays; Pascal Siakam sat out 11-02 and his window reaches back past it.
- **Stats are read by key**, paired splits ("3-6") are split, and a blank stat
  raises instead of reading as 0.
- **Days are Eastern:** 94 of the 117 games carry the next UTC date.
- **Only decided, counted games, none after today, one request each.**
- **The window is the last 5 games played, with a 3-game floor**, and a traded
  player shows his current club.
- **It ends on the last day the league played**, so the boards survive a break.
- **One failed box score raises** (invariant 5).
- **A blank-minutes zero line is a DNP, not an outage** (2026-12-04). ESPN
  listed four players as played with minutes "--" and only zeros (4 of 7,052
  played rows, 10-21..12-03); the minutes context raised on them and NBA's
  boards failed every run from 11-26 to 12-03. Such a line is now skipped and
  named in the run log; one with any stat still raises. Fixture:
  `nba_nominutes_fixture.json`, the 16 SAC and NO games of 11-14..11-30 that
  broke production, captured from a runner.
- **The payload:** seven rate boards, ten deep, with club colours, and every
  top-ten value re-derived by a reader that shares no code with the fetcher.

The fixture is `nba_boxscores_fixture.json`: 117 real box scores, 2026-10-26 to
2026-11-10, captured from a GitHub runner by `tools/capture_nba_boxscores.py`
and trimmed to the fields read. Three edges were never observed and are made
by editing one field of a real row in a copy (preseason, a postponed shell, a
blank stat). Sabotage-checked 16 ways, each failing 1 to 12 checks; the table,
including one cut that is guarded twice, is in the suite's docstring.

**Boards that failed to build (2026-12-04, 8 browser checks, group `boards
failed`).** From 11-26 to 12-03 NBA's boards raised on every run, and Who's
Hot answered "No player leaderboards for NBA. Its games and teams are on the
Insights tabs" -- CFB's by-design line. The fixture copy carries
`boards_failed: {nba: ...}` with the production error verbatim, and NBA has
no games or label anywhere else. Pinned: the picker still offers NBA; the
default league is unchanged; choosing NBA says its leaderboards failed to
build in this update, never the by-design line, and names the error; cfb (a
label only) keeps the by-design line. Sabotaged four ways: the picker
dropping a failed league (1 fail, then the group crashes on the missing
button), the failure ignored (3; the page prints the old false line
verbatim), any failure shown for every boardless league (1), the error not
shown (1).

```bash
python3 -m tools.verify.test_board_failures   # from the repo root
```

**`test_board_failures`** (added 2026-12-04, 10 checks) pins
`generate_stats.fetch_boards` and `data.json`'s `boards_failed`. The sport that
builds is `nba.fetch` on `nba_boxscores_fixture.json`; the one that fails
raises the production error of 2026-11-26 verbatim; `main()` runs end to end
with the games pipeline stubbed and output to a temporary directory. Pinned: a
failed sport is named with its exception type and message; the other sport
publishes every row it would alone; the payload carries label and error, and
is `{}` on a clean run; a long message is cut to 240 characters; every sport
failing still raises; `main()` writes the block, with the failed sport absent
from `sports`. Sabotaged six ways (5, 4, 1, 1, 1, 1 fail; table in the suite's
docstring).

**Who's Hot context (2026-11-12, 11 browser checks, group `hot context`).**
The fixture's sport carries neither minutes nor a slate for its leaders, so
both are set on its own top rows in a copy. Pinned: a row shows minutes, the
earlier minutes and the per-36 rate; with one earlier game there is no "was";
the next game is named home ("vs") or away ("@") with its time; a game that
has started is not next; a game with no start instant still is; the player
page repeats the next game and lists the minutes lines, with each game's
minutes under its bar. Sabotaged six ways in `app.js`, each failing 1 to 3.

```bash
python3 -m tools.verify.test_boost_log        # from the repo root
```

**`test_boost_log`** (added 2026-11-12, 40 checks) pins the record of the
tickets the Bets tab would name and what happened to them (`boost_log.py`).
Each failure it guards makes the page's promise look better or worse than the
truth without throwing: a ticket logged after a game began, a later capture
replacing the first, a leg settled on the wrong side, a void leg counted as a
win, one ticket counted once per promo, the file rewritten. The board is
make_fixture's (real, with `start_utc` set on its rows, the one edit); the
resolver is checked on three real decided NBA games through `nba_grading`.
Sabotaged 14 ways, each failing 1 to 3 checks; the table is in the docstring.
Two browser checks pin the one-sentence record on the Bets tab.

**Re-checked 2026-12-06, 53 checks**, for two changes. Tickets are now logged
from **the capture day's games only** (schema 2), as the page builds its own:
a leg on a later day is on none of today's tickets, and the day is the
Eastern date (a 9 PM ET tip at 01:00 UTC is today's). And the record **no
longer gives tickets a per-ticket interval**, because they share legs: it
sets them against a range simulated with each distinct leg drawn once per
world, and counts each leg once at the chance it was first logged at. The
shared-leg checks build three tickets by hand (two sharing a leg, one a
repeat of the first on another day) so the overlap is exact: all three cash
together in 21% of worlds (0.5 × 0.6 × 0.7), not the 3% independent draws
would give. Sabotaged seven more ways (2, 1, 4, 1, 1, 1, 1 fail). Three
browser checks pin the record's sentence: counts, the range and where the
tickets landed, the legs with their interval.

**Re-checked 2026-12-07, 59 checks**, for schema 3: tickets are named from
every priced side (pool `"market"`), never two sides of one game, and the
record is kept **per leg rule**, so the lean-only tickets of schemas 1 and 2
(103 settled, −52.5%) are not pooled with the new rule's. Pinned on the
fixture: the capture logs NYM TOR CAR at +686 (NYM was never a lean), a −120
floor logs nothing, `ticket_rule` sorts schemas 1-3, each rule's record reads
only its own tickets and legs, and the report prints the market rule first.
Sabotaged five ways (4, 5, 5, 4, 3 fail).

**The update stamp (2026-11-16, 23 browser checks, group `freshness`).** Every
tab says when its data was built (`web/freshness.js`). Fresh fixture: Who's
Hot and all four insights tabs carry the same "Updated ... ET · ..." stamp, the
mock gallery none. The rule on chosen instants: same-day plain; 11:59 PM read
two minutes later amber; Friday 4:35 PM read Saturday 11:22 AM (the
2026-11-14 case, 19 hours old) amber; two days red; July in EDT; an unreadable
stamp says so. A page left open re-judges itself on the timer's path. A copy
of the data exactly two days old (generated_at the one field edited) shows red
on the header, its dot, a player's page and all four tabs, and the header
wraps rather than cutting the time off. Sabotaged 8 ways: a 24-hour age for the
Eastern day 2 fail, UTC for Eastern 5, tabs unstamped 8, no player-page stamp
1, the timer inert 1, red only at three days 7, the header truncating 1, the
gallery stamped 1.

**The Bets tab leads with what is worth its stake (2026-12-07, `bets` and
`bets by day` groups, suite 338 checks).** Owner: "Negative ROI is trash."
The page now opens with the tickets, then the price edges, then **Boost legs**
(every priced side up to +100, by price alone, no score or record), then the
ticket record. The model's leans close into a `<details>` at the foot, "Model
leans: not bets", with each sport's record at the price. Pinned on the fixture
board: the legs on NFL (BAL, CAR, BUF, KC, where BAL had no lean) and on All
(13, NYM and WSH in, APP +440 out); the tickets are `parlay_boost.suggest`'s
section-8 numbers (value NYM TOR CAR +686, 15.7%, +23.7%, Kelly 3.4%; growth
WSH CAR BAY +456; with no total minimum WSH CAR SMU +335, Kelly 6.0%); the
growth card names the game it takes the other side of; the leans section is
closed. The "lost money" verdict shows only when every sport's record is below
zero. The fixture's CFB is +6.7% on its 30 edited rows, so it reads neutral,
and the real 2026-12-07 figures, injected, read "every sport's leans have lost
money" in the section and the intro. The ticket record has one line per leg
rule. Sabotaged nine ways in `bets.js`: no leg list (9 fail and the group
crashes), the page's search allowing two sides of one game 5, the opposed line
never printed 1, tickets from the leans again 7, the verdict always "lost
money" 1, never 1, the leans open 1, a score on a leg row 1, the old rule's
record dropped 1. A row's text names its opponent ("SMU vs APP"), so the
APP check reads each row's key, not its text. A first draft of one check
passed under every input (a stray `|| true`) and was fixed before the
sabotage run.

**Edges first, then the picks (2026-12-07, later the same day; suite 350).**
The owner wanted the picks back ("I wanted ML picks to place bets on") and
chose "Both, edges first". The order is now Price edges, Model picks (open),
the boost form, tickets and tray, then Build your own ticket (closed, one row
per game). The paragraph above describes the layout this replaced; its counts
stand for the cuts it made. Pinned on the fixture board:

- **Picks, NFL**: 3, under "Model picks" with Parlay pieces 2 and Straight
  bets 1; on All, 8. They must be *visible*. The first form of that check
  (no closed `<details>` ancestor) passed with the picks wrapped in a closed
  one, which a sabotage run caught.
- **The picks' note** gives each sport's record at the price, with no "lost
  money" while CFB is +6.7%.
- **The games**: 4 NFL games, 12 on All, each one row with two sides, away @
  home (NYM@WSH, APP@NCSU). A + sits only on sides up to +100 (BAL, BUF, CAR,
  KC on NFL; 13 on All), and APP +440 shows its price with no +.
- **A tick is shared**: a side picked in the picks list shows ticked on its
  game row too. A + on a game row adds that side (BAL), and the section stays
  open after the tap re-renders the view.
- **Order**: the edges section sits above the picks on the line-shop board,
  and says it is the only bet worth its stake unboosted.

Sabotaged eight ways in `bets.js`:

| cut | fails |
| --- | --- |
| the + reading the row's key instead of the side's | 1 |
| the picks hidden, or wrapped in a closed `<details>` | 1 each, and the group stops (its clicks find nothing visible) |
| the games section open on arrival | 1, and the group stops |
| its open state not kept across a render | 1, and the group stops |
| a + on sides past +100 | 7 |
| one row per side instead of per game | 3 |
| the picks above the edges | 1 |
| the verdict always "lost money" | 1 |

**Simpler (2026-12-10, suite 361: 11 new checks, 20 rewritten).** Owner: "The
bets UI page is crazy busy. Simplify it without losing important data." On
the real board of 12-10 at 430px the page went from 2,524px and 780 words to
about 1,760px and 370. The prose moved and the numbers stayed, so the checks
pin both halves:

- **No intro**: the chips are the page's first element.
- **The boost is one block**: the terms box, then the tickets, inside
  `.bet-boost`; the tray, the games and the help follow it as children of the
  page, in that order.
- **The terms fold**: the summary reads what was typed ("50% boost · 3+ legs
  · pays +300 or more") as soon as a field commits. After a reload with a
  saved boost the box is closed and its fields hidden; a tap on the summary
  opens it, and it stays open through a re-render. Unreadable saved terms
  give an open, blank box.
- **The help**: closed, last on the page, its terms exactly Needs, Market,
  Score, Record at this price, Price edges, Model picks, Boost tickets,
  Chances, Days; it stays open through a re-render once opened. The caveats
  that left the sections (not the model's chance, ±3.5 points; no edge at the
  singles line; market against market, −250…+100, not yet proven) are read
  from it.
- **The record folds**: closed, its summary "Ticket record 2 of 6 cashed ·
  +40% per $1 against +22% stated" (the current rule's, not the lean-only
  record's), its sentences hidden.
- **One fair chance per row**: a shopped row (KC) has no "market"; an
  unshopped one (CAR) keeps it. The shop line reads "Pinnacle 61.0% · worth
  −4.4% per $1".
- **An empty list is left out**: day B's two picks are both parlay pieces,
  and no "Straight bets 0" is printed.
- **Price edges with no edge** is the heading and one line, with no list.

One old check was found unable to fail: "the tickets are already on screen
without retyping" read the tickets block's heading, which was printed whatever
the promo. It now counts the tickets, after widening to All (on NFL no three
legs reach the +400 it reloads with).

Sabotaged 14 ways in `bets.js`, each restored byte-identical (the suite at
`VERIFY_TIMEOUT_MS=4000`):

| cut | fails |
| --- | --- |
| the intro paragraph put back | 1 |
| the terms box always open | 2 |
| its open state not kept across a render | the group stops: the box closes under the typist and the next field cannot be filled |
| the summary not rewritten when a field commits | 1 |
| the summary dropping the total | 2 |
| the help missing "Days" | 1 |
| the help's open state not kept | 1 |
| the record open on arrival | 1 |
| the record's summary from the lean-only rule | 1 |
| "market" on a shopped row too | 1 |
| "market" on no row | 2 |
| an empty list printed | 1 |
| the tray inside the boost block | 1 |
| the no-edge line back to its old text | 1 |

**Bets by day (2026-12-06, 11 browser checks, group `bets by day`).** Owner:
"give me bets every day." The tab opens on the soonest Eastern day with a game
still to start and builds its tickets from that day's legs. The fixture's rows
carry no start instant, so `start_utc` is set on six of them relative to the
suite's own clock (two hours, a day and two days out; the last placed in the
evening Eastern, when the UTC date is already the next day). Pinned: one chip
per day, soonest first, then All, then the sports; the first labelled Today
(or Tomorrow late at night); the tab opens on it showing only its games; the
day's ticket is TOR CAR CWS at +468, +20.9% (unchanged on the market legs
since 2026-12-07: those three are the day's only sides up to +100, and a
start instant set on a lean now reaches both of its game's legs); the next
day's two legs make no
3-leg ticket and the page points at All; undated rows are under All only; once
a day's games have all started, the tab opens on the next. The `bets` group's
started-game check now widens to All first. Sabotaged six ways in `bets.js`:
the default ignoring days 5 fail, days in UTC 1, tickets from every day 2, no
pointer to All 1, days counted from started games 1, the ticket record's
range verdict inverted 1.

**A flaky stamp check, fixed (2026-12-06).** `freshness`'s "carries the same
stamp under its title" compared two reads of a relative age, and failed when a
minute turned over between them ("3 min ago" against "4 min ago"). It now
compares the stamps without the age.

```bash
python3 -m tools.verify.test_workflow_clock   # from the repo root
```

**`test_workflow_clock`** (added 2026-12-06, 46 checks) pins `workflow_clock.py`
and `clock.yml`, the job that dispatches the scheduled workflows when their
cron lines say, because GitHub's scheduler lands them hours late. The crons it
reads are checked against PyYAML's parse of every workflow in the repo
(commented entries are not schedules), the driven set is named, and cron
semantics are pinned (ranges, steps, lists, Sunday as 0 and 7, the day-of-month
OR day-of-week rule, names refused). On the Actions API's real run list of
2026-12-06 (`clock_runs_fixture.json`, trimmed): which slots were owed at
19:50 UTC (only the NBA capture's 19:20), the grace period at the next
morning's 10:00, a cancelled run covering nothing and a failed one covering
its slot, a deploy owed only when none followed the daily run within five
minutes, and never for a run past the six-hour horizon. A tick dispatches each
slot once while the API still lists stale runs; an unreadable run list skips
that workflow (the suite found that bug: it was planned as "no runs" and
dispatched); a failed dispatch is retried. The chain: a full run dispatches its
successor; a crash before 30 minutes does not, so a crash cannot loop. A clock
started on a branch does nothing. Sabotaged eleven ways (5, 4, 1, 1, 1, 1, 1,
1, 1, 1, 1 fail; table in the docstring). Six checks since 2026-12-22 pin the daily
job's last step, which publishes the page at once instead of leaving it to the clock's
five-minute wait. Broken eight more ways: the step removed (4 fail), before the commit,
another workflow, every kind of run, whether or not the commit worked, no permission, a
failed dispatch failing the job (1 each), the clock deploying again (2).

## Evidence: what kind of number is it? (2026-12-22)

```
python3 -m tools.verify.test_evidence        # 33 checks: the words, the data, the reports, the verified record
VERIFY_GROUPS=evidence node tools/verify/run.js   # 10 checks: every tab, every fold open
```

The browser group is not a list of known places. It reads every visible sentence and
cell on every tab, on two staged mornings, and fails on any that states a result
outside a label. It found two the review had missed: the "Against" line quoting the
Win Model's replayed record, and "Worth +4.5% after a 2-point allowance" under a
decision (that one only once a breakage showed the reader did not know the phrase).

Broken on purpose, 20 ways in Python and 20 in the browser, each caught (and a changed
comment in each is not):

| Broken | Checks that fail |
| --- | --- |
| the page's words drift from the pipeline's / an unknown kind drawn as verified / not cache-busted | 1 each |
| the search skips lists, or takes any word for a kind | 1 each |
| the picks, the ticket record or the comparison lose their kind, or are called verified | 1 to 2 |
| what the prices needed is wrong | 1 |
| passes counted as bets / no bets as a zero return / an unread record stops the cards or reads as no bets / repriced cards lose it | 1 to 6 |
| any report prints ROI, "returned", or drops the word | 1 to 2 |
| the Win Model's replay reads as live | 1 |
| on the page: any label or kind dropped, ROI or "unproven" back, the return back in the ticket headline, a loss said when one league is up | 1 to 6 |
| on the page: no bet yet as a return, an unread record as no bets, few bets without the warning | 1 each |

## Price snapshots and paper decisions (2026-12-21)

`python3 -m tools.verify.test_line_shop` tests the offline publish step,
the 15-minute comparison limit and the separate archive through kickoff.
In-memory mutations that added an edge to history, kept a started game,
accepted a future capture, ignored a changed start or venue, or skipped
the publish join each failed one check. Bypassing book freshness at
capture failed three checks.

`python3 -m tools.verify.test_roi_lab` covers replay, paper selections,
promo tracking and settlement. Extending the quote lifetime to a day
failed `test_capture` because a 16-minute-old pair entered a paper record.
Six tests added 2026-12-22 (reasons, one observation a day, one feed down,
the 09:20 slot, the 4 AM hold, the missing-summary warning) were sabotaged 12
ways, each in its own copy of the tree, and each failed exactly its own test:
the band and pulled-line reasons dropped, repeats logged, unusable rows
counted, the day ignored, the resolver's error escaping or not cached, the cron
removed, inside the hold or after the daily run, the hold removed, the gap
silent. A seventh (2026-12-23) runs every order of four captures of one game,
held back, stale or fresh, picked on an earlier day or not. It failed 71 of
its 162 cases on the code before it.
In a temporary copy of the browser fixture, showing a duplicate price,
dropping the market fallback, ignoring the sport filter, claiming EV on
history and keeping started games failed all five new browser checks.

## The Picks tab (2026-12-22)

`test_prediction_cards` (106 checks) pins what the cards say; the browser group
`picks` (58) reads the drawn page. Both use `prediction_cards_fixture.json`, 15
real games. **Sabotaged 40 ways in Python and 29 in the page**, each on a copy
with one line broken:

| Broken in `prediction_cards.py` | Checks that fail |
| --- | --- |
| DraftKings counted in the average it is judged against | 3 |
| an average kept after DraftKings has moved | 2 |
| the unverified-starter rule dropped | 2 |
| the 2-point allowance ignored | 2 |
| a long price allowed / one book enough / a changed quote accepted | 1 each |
| Pinnacle not asked / its missing number read as agreement | 1 each |
| **our model's chance used to value a bet** | 5 |
| the market's chance stored as our own for NBA and college | 2 |
| "is out" printed under an unverified starter | 1 |
| a reason that contradicts its own words | 2 |

One Python break changes nothing: an underdog already has no favorites' record,
because `history` starts at 50%. **Four breaks first passed**, and each now has a
check: the Signal Score's bar, two numbers that print the same offered as a
reason, a record quoted from five picks, and an old price beside a line that has
been taken down.

| Broken in the page | Checks that fail |
| --- | --- |
| a BET that never lapses / the page's one-minute refresh off | 1 each |
| started games kept | 2 |
| a range across 50% still naming a winner | 2 |
| an unverified quarterback printed as "TBD" | 1 |
| a boost with no terms, yesterday's terms, or old prices accepted | 1 each |
| the allowance left out of a boost leg / the kindest reference used instead of the lowest / a leg no other book backs | 1 to 3 |
| typing a boost not dated | 1 |
| the market's chance not labelled | 4 |
| the Signal Score printed with a percent sign | 1 |
| likely winners led by our model instead of the market | 1 |
| our picks ordered by Signal Score alone / every list upside down | 2 / 7 |
| names not escaped | 2 |
| three columns too wide for a phone | 2 |

Seventeen of the checks (2026-12-23) take one card through `line_shop.attach` with one
thing missing at a time, eleven ways. Seven failed on the code before: a missing Pinnacle
price and a price that had run out were filed as "DraftKings' price could not be
confirmed", and a DraftKings price that was never there as one that had moved.

The other ten page breaks (a leg named by its three letters, opened cards, focus, the empty messages, the league
filter, uncounted games, the repeated injury line, the data source) fail one to
three each.

`experiment/research/card_history.py` prints every measured number the cards
quote. Rerunning it corrected one before release: the win model's "80% or more"
record had counted 80 to 90% only (223 games, not 238).

## The Picks tab's record (2026-12-22)

`test_decision_log` (123 checks) runs the real cards of 2026-12-20 through
`decision_log.py` and grades them with that day's real final scores. Broken 64
ways, one line at a time, on a copy:

| Broken | What fails |
| --- | --- |
| a started game written down / a page without picks taken for an empty day | 1 each |
| every look written / the primary marked twice / a night page made primary | 1 to 3 |
| an older cached page accepted | 1 |
| a bet counted with no publish time, no expiry, or under a minute left | 1 to 2 |
| only the primary page's bets counted, or only the last page's | 1 each |
| "Winner unclear" graded as a pick | 2 |
| a game that could not be answered given an outcome | 1 to 2 |
| a moved game graded on its new day's score / its new day lost | 1 to 3 |
| a game called off graded as a loss / a college tie or a final with no winner graded | 1 each |
| a changed score ignored, looked for on one day only, or written every day | 1 to 2 |
| passes counted with the bets / a push left out of the units | 1 |
| a boost ticket on old prices / one ticket counted under each promo / the boost paid twice | 1 to 2 |
| the allowance left off a boost leg / an unverified starter's leg allowed | 1 each |
| the file rewritten instead of appended to | 1 |
| each audit line switched off, the rule not run again on its own rows among them | 1 each |

**One break found a real defect**, not a missing check: a bet that had run out on
one page and was live on the next looked like the same decision, so it was never
logged. In the review of 2026-12-22 three breaks first passed (a bet shown only on
a middle page, a second good boost page, a game moved before its day came) and
have checks now.

## The learning reports (2026-12-22)

`test_learning_report` (295 checks). Patterns are tested on made-up picks with a
known answer, because real ones have none: sixty seasons of fair coin flips, cut
every way the report cuts them, must almost never be called worth testing. The
range is held to the printed t tables, and to missing one time in twenty over
five days. A proposed rule worth nothing must almost never reach the owner.

Broken 73 ways, and 48 more for the corrections below: the bar not raised for the number of groups, one half
of the history ignored, a floor dropped, a day's games counted as separate draws,
1.96 whatever the days, passes mixed with bets, a wrong winner without a price
left out, the closing price joined to the wrong side, a proposal read before its
planned number or on more than it, trial rows counted, a late report counting
later games, a report written twice. Each fails 1 to 3 checks. It also pins the
betting rule to its date.

**One name for two lists** (found 2026-12-23). The bets set beside similar passes
took the name of the published picks' own list, which the next section counts. It
needs a settled BET and a verified pass in one league and price range, and there had
been no BET, so 293 checks passed. The two new ones run the whole report on such a
page. On the old code both fail: with closing prices no report is written
(`KeyError: 'outcome'`), and without them it counts 0 published picks, not 10.

**A rule test's last day** (the owner's reviewer, 2026-12-22). With 99 of 100 bets
at the deadline, one more on January 1 turned "Rejected" into "Your decision". The
reviewer's three cases are pinned as given (99; a 100th on December 31; on January
1), then whole weekly reports are run past the end of a test on real rows moved to
other days. Of the 27 breaks aimed at this part:

| Broken | What fails |
| --- | --- |
| no last day, or the last day itself left out / the day of registering let in | 2 to 3 |
| the games not cut, or only the verdict not cut | 1 to 3 |
| a result not waited for, before or at the last day / its week of corrections ignored | 1 to 3 |
| read with no closing prices loaded | 1 |
| the end judged by the day of writing, not the last day seen | 1 |
| a finished verdict worked out again, written twice, or never written | 1 to 3 |
| a score corrected afterwards not mentioned | 1 |
| 100 bets on too few days closing the test, or never read | 1 to 2 |
| a commit that rewrites a verdict allowed | 1 |

Before the fix a date filter alone passed all 87 checks here, and still let a late
result, a report made up late and a new proposal change a finished verdict. Nine
breaks in all first passed in this suite, and have checks now.

**Tickets the page turned down** are the reviewer's other case: five promos with no BET,
each with legs, once printed as five losses (−5.0 units). They are no tickets here,
in the week they were played as well as in all.

**The ten questions, and tests the report starts itself** (same day). One season of
made-up picks with a known flaw planted in it is taken the whole way: a monthly
report prints the pattern and starts nothing, a weekly one registers it once, the
next does not register it again. Leaving out fair picks must almost never look like
a gain (at most 9 of 150). `registrations.jsonl` in the repository is held to the
code that judges it, so an edit there fails until each open test has a new id.

**Corrections to the learning process** (the owner's reviewer and the audit that
followed, 2026-12-22). The reviewer's three cases are pinned, on the real Sunday page
repeated over other days with made-up scores: 360 UNAVAILABLE games that win four in
five and beat the close, 120 bets the page itself made, and a chance of 72% that came
true 60% of the time. Broken 61 ways:

| Broken | What fails |
| --- | --- |
| a list's pick bet on without a verified price, outside the price range, with no winner named, or before it had the score | 1 to 2 (the first stops the suite) |
| published picks given a return at the ledger's price | 1 |
| a winning forecast written up as a bet | 2 |
| an unverified game counted as compared, or as a decision to pass | 6 to 7 |
| the page's own bet worth nothing, or not looked for, or only on the day's page | 2 to 6 |
| the same bet worked out as new, or another price called the same | 3 to 10 |
| a bet from earlier that week offered again / a game bet on before the test let in | 1 to 2 |
| a changed side called new, a pending bet dropped, unchanged games in the evidence | 1 to 10 |
| calibration answered by the market, or "no miss" called a yes | 2 to 7 |
| the bands, or home teams, not looked at / each look given its own one in twenty | 1 each |
| a range narrower than luck, a yes on a wide range, a verdict on a few games | 1 to 2 |
| a later test moving an earlier one's bar / every test given the first one's | 1 to 5 |
| missing closing prices ignored / a new paper test called evidence | 2 each |
| a losing test withdrawn, a late withdrawal not mentioned, a withdrawn test still running or holding its place | 1 each |
| the fingerprint missing who could have had the price, how a bet is graded, what the page recommended, or the numbers / moving with a comment | 2 to 3 |
| pass reasons sharing no bar / a change drafted on results, on 99 bets, or at an unraised bar | 1 each |
| a game held back given a return on the Bets comparison | 1 (`test_roi_lab`) |
| **nothing later reaches a test on file:** every bar moved by every test, a published pick's cut-offs read from today's settings or not written down, a filed row edited by hand | 1 to 3 |
| a test run on beside a rule no longer in use, or a list test stopped by it | 1 each |
| a finished verdict printed beside other words, its id used again, or new cut-offs read as results that changed | 1 each |
| a change's before and after offered as proof | 1 |
| an unchecked leg given less, or more, than the rule could ever give it | 2 each (`test_decision_log`) |

Two first passed: published picks' return at the ledger's price, and a later test
moving an earlier bar. So did one from the older list, a finished test reported as no
change. All three have checks now.

## Three words, one voice, two models (2026-12-22)

Broken 56 ways, one line at a time, on copies: 35 in Python, 21 in the page. A
control copy with one comment changed fails nothing.

| Broken | What fails |
| --- | --- |
| a pass counted with no second book, after its prices ran out, or once DraftKings had moved | 1 to 2 (the first stops the suite) |
| a boost says NO BET with legs unchecked, on old prices, or with a game nobody could read | 1 each |
| NO BET never lapses, in Python or on the page / nothing lapses | 1 to 2 |
| the last answer not kept, or "nothing qualifies" said when nothing could be checked | 1 each |
| UNAVAILABLE on a card with no reason beside it / Picks' badge drawn over the words below it on Bets | 1 to 2 |
| an unchecked leg on the ticket / the ticket never expiring / too few games ignored | 1 to 3 |
| the first day's misnamed rows not listed, or not mentioned in the report | 1 each |
| Bets without Picks' word on its rows, over its boost, or in its first line; its tickets not called hypothetical; rows left stale | 1 each |
| the two models' disagreement unsaid on Picks, Bets or Games; said when they agree; said when the Win Model has two answers | 1 to 2 |
| "Model pick" or "Model picks" back on Games or Bets | 1 to 4 |
| a question dropped, answered from the wrong figures, or answered yes or no on a handful | 1 each |
| NO CHANGE JUSTIFIED while a finished test waits for the owner | 1 |
| "nothing was missing" said of an empty record | 1 |
| a changed test running on, or keeping its verdict / its judging code changed | 1 to 5 |
| a rule entered today scored on last month / a removed test not named | 1 each |
| a draft for a pattern short of its bar, sized for the whole effect, too rare to finish, or resting on a few bets | 1 to 2 |
| leaving picks out judged in money / another league's picks let in | 2 each |
| a test begun by a monthly report, begun twice, or not written down | 1 to 2 |
| a score corrected to no winner still counted | 1 |

Three first passed: a pass counted though DraftKings had moved, a Win Model with two
answers called a disagreement, and one rule registered under two names. Each has a
check now.

## The refit's calibration watch (2026-12-22)

```
python3 -m tools.verify.test_nfl_calibration   # 61 checks, about 10 s
```

`nfl_calibration.py` runs beside the weekly NFL refit and decides nothing. The suite
runs `nfl_winprob.main` itself on 1,355 real games: watched, not watched and with
the watch broken, on a good refit, a refused one and a quiet week. The model file
must be the same bytes and the exit code the same.

Broken on purpose, 38 ways, each caught (and a changed comment is not):

| Broken | What fails |
| --- | --- |
| the line at 1.96, as first proposed / no line at all | 1 to 4 |
| only the slope judged, or only the favorites / favorites counted on the home side / the home edge read as a slope / the slope the wrong way round | 1 to 6 |
| the jump line too tight or too wide / a move without a stretch missed / the versions swapped / one read with the other's scales / asked about one season | 1 to 6 |
| new games graded by the version that had seen them / twice / by a version the log does not describe / from the first line | 1 to 4 |
| a refused version taken for the one on file / lines of two versions read together | 1 to 2 |
| the running bet with an edge, knowing one story, starting again each week, or its flag going away | 1 to 2 |
| a bad record refusing / a jump not refusing / a warning not said | 1 to 2 |
| the log rewritten / a damaged log read as empty | 1 to 4 |
| a broken watch stopping the job / the watch deciding / a refused refit not watched / a quiet week watched | 1 to 4 |
| the job not watching / a refused model committed / its line lost / a page reading the watch | 1 each |

Three first passed: only the slope judged, the home edge read as a slope, and a jump
line four times too wide. Each has a check now. Four stopped the suite and now fail a
named check.

## The later price checks (2026-12-22)

`test_price_checks` (177 checks) and the browser's `picks` group. The day is the real
Sunday of December 20 (`price_day.py`). Nobody has ever checked at noon or 6 PM, so a
later check is that morning's answer with the time and the named prices changed.

Broken one at a time, with the checks that failed:

| Broken | Failed |
| --- | --- |
| switched off still buys; scheduled checks outlive the study; bought before it begins | 1 each |
| the reserve, the mornings or the later checks are not set aside | 2, 4, 3 |
| the set-aside stops at the month's end; today's bought morning counted again | 1, 2 |
| a manual check takes what is promised, or buys part of what it can | 1 each |
| a scheduled check ignores the mornings, or the reserve between purchases; an unread balance buys | 1 each |
| a game about to start, tomorrow's game, any price, an old price; no reason kept | 1, 4, 1, 1, 3 |
| the same window, league or tap twice; a tap beside noon | 1, 1, 2, 1 |
| runs do not queue; a run starts from the old commit | 1 each |
| one failure loses the rest, or is quiet | 1, 2 |
| the window never closes; no noon in summer; no 6 PM in winter; a skipped run stands for its slot | 1 each |
| anybody may press; a re-run counts as the owner's; a person starts the scheduled one; a tap filed as scheduled | 1 each |
| the key in every step, or in the deploy; the page starts the job itself | 1 each |
| the morning's file takes the later rows, or is committed; the page or the deploy reads the morning's alone | 1, 1, 1, 2 |
| a fault in the block costs the cards; the job does not look for its record; an empty answer is not published | 1 each |
| a lost check is not said, not audited, or counts as recorded; no look kept; a repeated bet leaves no row | 3, 1, 1, 9, 2 |
| a deploy from yesterday will do; a cancelled one is a failure | 1 each |
| a worse price is not the end; an unread one is; held counts the wrong look; followed twice; another game's price | 2, 1, 2, 1, 1 |
| the button: drawn while an answer is current, while off, with no credits, on every view, to any address, too small, or without "Owner only" | 1 each |
| CONTROL: a comment, in each language | 0 |

Two first passed and have a check now: the reserve was only compared with our own count
of credits, never with the provider's, and the key could have been given to every step.

## The price availability study (2026-12-22)

`test_price_study` (150 checks). The closing prices, and the 30-day totals the verdict is
asked about, are set by hand and said to be where they are used.

| Broken | Failed |
| --- | --- |
| a changed plan or changed arithmetic is not noticed; a suspended study still buys, or shows its result | 1, 3, 1, 1 |
| it counts the day it was switched on, or a day not over | 3, 1 |
| a bet belongs to the last window; a bet from before the study counts | 2, 1 |
| what the morning found too was missed; games only one could see are compared | 1 each |
| a manual bet, price or credit is in the schedule | 2, 1, 1 |
| a check nobody read is a pass, or counts as kept | 1 each |
| a verdict before the last day; the third bet asks for nothing | 3, 1 |
| three bets are enough whatever they were worth; too few checks is fair; a review reads as a profit | 1 each |
| a finished report is written again; the plan filed again after it began; the first filing rules, not the last | 1 each |
| the later checks, or only the asked-for ones, reach the registered rule test; it, or the search for new ones, is given the whole record | 3, 1, 1, 1 |
| CONTROL: a comment | 0 |

## Missing is not an answer (2026-12-22)

The owner's reviewer ran a script against `81f79bf`: 10 assertions failed and 2 choices were
questioned. All 12 were reproduced on that commit before a line was changed. **They were one
mistake made in several places: something that never arrived was read as an answer.** Reading
the code again for that one mistake found more of them.

| Broken | Noticed |
| --- | --- |
| the follower runs with the checks off, after the study, or without asking | yes |
| the recorder calls what it found the whole check; an incomplete reading is final; a worse one replaces a better | yes |
| one side of a card is a card; a card on another check's price passes; one right to doubt the price is a hole | yes |
| a page nobody can date, or from before the check, is its page; a check replaced unread, or on no page, is recorded | yes |
| a broken card is passed over, or stops the rest; a listed game has no card; the run ends green all the same | yes |
| a league that did not load is a day off: to the build, the 5 AM purchase, the noon check, the recorder or the study | yes |
| a failed call is not made again, is an answer, loses the others' paid rows, or is quiet; a refused or charged one is repeated | yes |
| a partial answer is whole; one reference is enough | yes |
| an unchanged price is worse by rounding; one cent worse is not; silence is a price that held; an old look is a last look | yes |
| a tap beside noon, 6 PM or 5 AM buys; it is stopped only 5 minutes before; it takes the place of a failed check | yes |
| the last evening of a month spends the next one's; a month has thirty days | yes |
| too few checks, or no games, is a fair test; mornings make up for lost checks; no credits is nothing to look at | yes |
| no closing price is a bad one; an average hides how many it rests on; the last report does not wait; nothing is asked for again | yes |
| a live book's close, half a close, or an unfinished game's; one outage loses the rest | yes |
| raw prices, or another side's answer, in the comparison; a pass is a return | yes |
| the third bet waits for its week, is not announced, or starts no deploy; the link stays after the study, or goes with the button | yes |
| a club is judged as if it were the only one; three leagues are one look; an opponent rated with later games; an unrecorded day is a rest day | yes |
| a correction fitted on nothing, or tested on old games | yes |
| CONTROL: a comment, in each language | nothing fails |

Twelve first passed and have a check now: five in the recorder (a page with no date, one from
before the check, one side of a card, a broken card with no check, a single reference), five in
the closing-price reader, one in the passes, and the review link after the study.

## Whose answer is it (2026-12-23)

The same reviewer's second script against `dd5d250`: 11 assertions failed, all reproduced
there first. Two were live with the extra checks off: one bad start time in the second
league's paid answer lost the first league's prices, and one empty entry on ESPN's
scoreboard stopped the weekly report. The rest are one mistake: **an answer was taken for a
check's without proof that it was, and a comparison was made with an answer nobody had.**

| Broken | Noticed |
| --- | --- |
| one bad event loses its league; one bad answer loses the others; either is passed over, or cost nothing | yes |
| a start that is no time, a club with no name, an answer that is no list; our own bad list found out after buying | yes |
| a failed call leaves no row, at 5 AM or noon; a charged one is owed; a free one is charged; no balance means free | yes |
| an uncertain cost is never looked into, or never tried again; the credits came back and it was free; another purchase is taken for its price, or one made before it for one after | yes |
| the button buys at once after a charged failure, or is held all day; lost credits, 5 AM's or the owner's, are in no count; an uncertain one is sure | yes |
| one bad event ends the closing prices; the unread are not counted; a close still missing is not said | yes |
| a stamp is proof enough; a check nobody lists is 5 AM's; the receipts are not read, or not handed over | yes |
| the recorder does not ask what the job asks; a card on another check, or with no receipt, is whole; an answer that can now be named is no news | yes |
| a page put up too late is whole; one only read late is late; a late one turns the recorder red | yes |
| an answer on another check, or from a game listed as not whole, counts; its pair of prices is verified | yes |
| a bet nobody can place is its stamp's, wipes the game, or is not mentioned; its page is 5 AM's, or gone; the record itself is blanked | yes |
| two bought prices are a matched pair; another day's answer matches; UNAVAILABLE is an answer; a 5 AM check made after noon missed noon's bet | yes |
| every added bet was missed at 5 AM: in the count, the table, the finding or the verdict; the review waits for matched ones | yes |
| an empty 5 AM answer is whole; one that does not say what it was for is; no game that day is a gap; any reason is nothing to look at | yes |

80 of them, beside the 167 from before. Ten of the 80 and one of the earlier ones first
passed. One of those had been aimed at nothing; the other ten have a check now.

## The receipt behind each bet (2026-12-23)

The same reviewer's third audit, against `b7a730e`: 5 findings, all reproduced there first.
The links from a purchase to a bet are broken one at a time in `test_price_study`, before the
page is read and after; the billing cases are in `test_line_shop` and `test_price_checks`.
Only the new safeguards were broken, 13 of them:

| Broken | Noticed |
| --- | --- |
| our estimate of the balance is evidence, in the same job or the next; a call of assumed cost explains it; a cost not named is nothing spent | yes |
| the registered test takes the row's word for its receipt | yes |
| a game the receipt does not have; a price it does not have, on the row or on the look; a page from before the purchase, on either | yes |
| the page's own list of its games is believed; the study believes the recorder | yes |
| a game left out does not go first | yes |

Two first passed (a page from before the purchase, and the page's own list, on the
recorder's own row): the study caught both anyway. The row itself has a check now.

## The switch (2026-12-22)

`test_price_switch` (37 checks, about 45 seconds). `price_job.py` runs the steps of the REAL
workflow files, their shell and their git, in a throwaway repository; only the provider, ESPN,
GitHub's API and the clock are stood in for. Nothing is asked of any of them.

- `config.yaml` as committed, with one word changed, in each position. The seven suites that
  read it pass both ways.
- OFF: a bet at 5 AM, noon, 6 PM and the owner's button. Nothing bought, published or followed.
- ON: from the first run to the third added bet, the review, a score posted the wrong way round
  and corrected the next day, the weekly learning report and the study's own.
- A page that loses its NBA cards once, and for good. A league that fails to load once, and for
  good. A provider that refuses one league.

Broken: one round of publishing; green in spite of a hole; the board built once; no commit when
one league failed; no deploy for the review; a follower for any bet; the study's report or the
closing prices not committed; the switch read as on. All noticed.

## From the drawn card to the report (2026-12-22)

In the browser suite's `picks` group. `decision_log.py` reads `data.json`, not the
screen, so the page and the record could part without either being wrong alone.
They had: the page printed "Winner unclear" and the record graded a pick. All 55
cards drawn in the three views, over three boards, are read as text and held to
the row the record writes for them: the winner or none, the status, the price.
Then the one BET (EDIT: WAS at −185) is followed on through the real final (ATL
22, WAS 21) to its line in the report.

## The college schedule file (2026-12-25)

```
python3 -m tools.verify.test_cfb_schedule        # 25 checks: the retry, its end, the optional 404, the frozen store
VERIFY_GROUPS="games failed" node tools/verify/run.js   # 13 checks: a league that did not load against a day off
```

Two builds on 12-25 lost college football to a 503. The Python suite uses real
schedule rows and answers in place of the host; it never waits. The last three
checks run CFB's real builder inside the real `generate_insights.run`, beside a
sport that works. The browser group takes the real morning of 2026-12-20 without
its college games, once with `games_failed` and once without: nothing else in the
payload tells an outage from a day off.

Broken on purpose, 11 ways in Python and 9 in the browser, each caught:

| Broken | Checks that fail |
| --- | --- |
| no retry (the code before) | 14 |
| a lasting 503 returned as an empty list / `get_schedule` turning to ESPN for it | 4 / 6 |
| a lasting timeout swallowed / a fourth try / a shorter timeout | 1 / 4 / 2 |
| 404 / 429 tried again; 502 / network errors not; a required 404 returned as empty | 3 / 1; 1 / 5; 1 |
| Picks silent / warning with nothing failed / plain grey / the name not escaped | 6 / 3 / 1 / 1 |
| "No games left today" beside the warning | 1 |
| Winners, or Parlay, silent when nothing is listed | 2 each |
| Games silent / Games blaming every league | 1 / 2 |

## What it cannot cover

`navigator.standalone` is Safari-only and iOS standalone semantics cannot be
reproduced in Chromium. The meaningful half — no navigation ever leaves the
document — is asserted above, but launching from the home screen still needs a
real device: add to home screen, launch, tap every tab, confirm no Safari chrome
appears, force-quit and relaunch, confirm the start route, and confirm fresh
data after a deploy.

## Dependencies

Playwright is resolved from `./node_modules` if present, otherwise from the
global install. This repo intentionally has no `package.json`. CI
(`.github/workflows/tests.yml`, added 2026-09-24) installs a pinned
`playwright@1.56.1` with `npm install --no-save` into the gitignored
`node_modules/`, then `npx playwright install --with-deps chromium`, and runs the
suite on every pull request. 1.56.1 is the version the 186 checks were verified
on; bump it deliberately and re-verify.

The same workflow runs every Python suite, found by glob, under
`PYTHONPATH=tools/verify/offline`. That directory's `sitecustomize.py` refuses
any non-loopback connection, so the "offline and deterministic" claim above is
enforced, not just stated. It then runs `git diff --exit-code`, so a suite that
writes to a committed file fails CI.

## The offer calculator and its journal (2026-12-24)

Browser groups `offers` (52 checks) and `offer journal` (28), on `offer_fixture.json`: the
real board of 2026-12-23, 5:04 AM ET, built by `bet_board.build` and `line_shop.attach`
from the store in `bccac93` and that morning's rows of `data/line_prices.jsonl`. Its known
answers were worked out by the owner's independent reviewer before the code existed. Every
clock is set by the test and nothing in them is a real offer or wager.

- **The search is compared with every ticket of the sizes it checks** (up to two legs over
  the fewest allowed), on 60 mixed offers (boosts, stakes, leg counts, floors, minimum odds,
  all three limits), and with Bets' own search on Bets' own board, where no cap applies.
  Until the review below this said "every ticket there is", and the check stopped at the same
  size as the code it was checking.
- **Sabotaged 32 ways**, each in its own copy, and each fails at least one check: every cap
  ignored or misread, the allowance taken off the ticket instead of the leg, one price or an
  impossible pair giving a chance, no 15-minute limit, DraftKings called independent, two
  sides of a game multiplied, a locked suggestion rewritten or let in by a file, a bet filled
  in from a suggestion, repeats and overlaps counted, an older copy winning a restore, a
  closed share sheet counted as an export, one request sent.
- **Two of them got through at first, with the code right.** Nothing asked whether the
  morning's Pinnacle chance comes back when DraftKings' price is retyped unchanged at 5 PM,
  and the check for started games passed only because the ticket did not use the one that had
  started. Both now look at the thing itself.
- Run two groups at once only from two copies of the tree: the suite writes
  `web/__leak.html`, and side-by-side runs in one tree delete each other's.
- **Not covered:** a real iPhone (share sheet, date field, Safari deleting saved data).

### What the first review found (2026-12-24)

Groups `offer slip` (18 checks) and `offer record` (11). (Seven checks in the four older groups
changed their steps, words or counts with the second review, below.) The owner's reviewer ran `8ed5572`
and every finding was reproduced on it before anything changed. **Against that commit's
`web/`, 15 of the 18 and 9 of the 11 fail.** The other 5 are the two privacy and two
no-errors checks and "nothing is cleared while the slip is the same", which guards the
correction from going too far. Each step turns a throw into a failure, so the old code can be run through
all of them: copy this `run.js` over an old tree and use `VERIFY_GROUPS`.

- **Why 80 green checks missed it.** They filled a slip once, for one ticket, and read it.
  None changed the ticket under a filled slip, typed a zero, put a price beside a Picks label
  that was not Picks' price, or looked for a ticket larger than the search looks for.
- **One new check passed on the old code at first:** the cents, because its payout was already
  rounded. $93.64 + $46.82 needs the payout with its fraction of a cent, as the page works it out.
- **The fixture's BET is not the page's price.** `verify_picks.bet` was made by editing Picks'
  side to −185 and leaves the board at −249, so that board shows the fault before anything is
  typed. The check puts the board at −185 first and then types −249, as a reader would.
- **Sabotaged 30 ways** in the corrected code, each in its own copy, and 29 fail at least one
  check. The thirtieth, letting an unconfirmed bet into the totals, changes nothing alone:
  such a bet cannot be given a result, on the page or by a file, and both of those are caught.

### What the second review found (2026-12-24)

Groups `offer limits` (13 checks) and `offer count` (15), on `d5fb2d9`. **Against that commit's
`web/`, 10 of the 13 and 13 of the 15 fail.** The other 5 are the two privacy and two no-errors
checks, and the stake limit on the slip, which already held. Of the 23, five fail only because
what they test was not there yet (the shared-payout function, the Done button twice, and the
fields that say how a comparison was finished, twice); the other 18 show a fault. Its own figures appear in the
failures: +$0.41 at $80, a boost of −$25.00, a $140.45 bet gone after a restore, and HOU + LAL
at 4.25 against LIB + STAN at 5.73.

- **Why the first review's checks missed them.** The payout check typed a figure far past the
  limit ($165 for $97), never one just past it. The restore checks changed one copy and not the
  other. Every evening check typed its games in one order.
- **Two of the first review's checks had pinned the old restore**: a newer file with nothing new
  in it counted as "1 updated". It is now "already here".
- **Not sabotaged again** (the owner asked for no second round). What shows these can fail is
  the old commit.

### What the third review found (2026-12-24)

Same two groups, now 18 checks and 17. **On `ebb2f9d`'s `web/`, 6 of the 18 and 2 of the 17
fail**: +$0.41 at $80 and a yes to $3.60 on a $1 stake, +200 taken for +193.42, $25 credited to
the boost on a +200 receipt for a +300 offer, and "no current prices were typed" for two games
that were. One of the 6 is an older check with new figures (`$78.50` and `$97.75`, the most
rounding can explain).

- **The rounding check tries every way there is**, not one: to the nearest, down and up, at the
  total, at the boosted odds and at the cent, paid from the exact odds or the printed ones, on
  six tickets, three stakes and three sets of limits. All 5,832 have to pass, and five points
  over must not. The old allowance refused 111 of the 5,832, and took all 432 of the ones five
  points over that had no limit typed.
- **One older check had saved a bet no slip could show**: ORST alone at -118, paying +180. It is
  now priced at +180. The page was right to ask.

## The disagreement line on Games (2026-12-23)

"Our two models disagree" was printed over the teams' names in the closed row on Games,
from 2026-12-22, with every check green: they read its words, and the fixture's game had a
badge that held it off. No game on the site has that badge. The browser group `picks` now
asks whether the line covers anything inside the row, on a game without one. Without the
fix it fails, naming the two teams, the @ and the time.

## Two questions in five seconds (2026-12-24)

The redesign of Picks and Bets (CLAUDE.md has the rules). Groups `picks` (rewritten, 67 checks)
and `parlay` (new, 49) read the drawn pages. `track record` and `track record by day` are the old
`bets` and `bets by day`, less what the page no longer draws. Before anything was rewritten the
old suite was run once against the new pages: 212 passed, 70 failed and 12 groups stopped,
nearly all because it looked for the old layout.

- **Drawn against recorded.** Every winner, model pick and closest price drawn on the four
  fixture pages (69) is held to `decision_log`'s row: the side or none, the answer, the odds, and
  the chance.
- **The ticket is worked out twice.** `parlay` works out each figure from `data.json` by trying
  every ticket, and holds the page's search to the same on 400 made-up boards. It shares no code
  with the page.
- **Page and Python agree on a boost** for all the reference promos on three pages. The page's
  own two codes (`old_terms`, `limits`) can only take a BET away.
- **The fixture has two clubs called MIA on one day.** Name a side by its whole key.
- **Run groups side by side** (`VERIFY_GROUPS="picks"` in one process, `"parlay"` in another). The
  leak check used to write a page into `web/`, and two runs deleted it under each other; it is now
  answered from memory. Jump the clock with `fastForward` over hours: `runFor` draws every minute.
- **Found on the way, and live since the calculator shipped:** when two games it was pricing
  began at the same minute, its refresh stopped, and the answer from before kickoff stayed until
  the next tap. The loop removed rows from a list that closes up as it goes.

**Sabotaged 24 ways**, each in its own copy of `web/`, by the group named. Every one failed at
least one check.

| Broken | Fails |
| --- | --- |
| DraftKings' own chance instead of the books' average | `picks` 3 |
| the other club named on one game | `picks` 8 |
| "No bet at 5:04 AM" where no answer was on file | `picks` 1 |
| one word for every reason / "Odds changed" drawn as "No bet" | `picks` 9 / 5 |
| an answer that never lapses / a started game that stays | `picks` 13 / 5 |
| yesterday's time without its date | `picks` 1 |
| the Signal Score as a percentage | `picks` 2 |
| no word that a model picks the other club | `picks` 3 |
| a No bet in green / an estimate in green | `picks` 2 / `parlay` 4 |
| 2x read as winnings, not the whole return | `parlay` 9 |
| the search stopping a little early | `parlay` 7 |
| a ticket forced when none pays enough | `parlay` 2 |
| both sides of one game / an unconfirmed starter on a ticket | `parlay` 4 / 2 |
| a gain without the time of its odds | `parlay` 3 |
| an offer for today on tomorrow's ticket / yesterday's terms still a bet | `parlay` 1 / 1 |
| a cap the verified answer forgets / a stake limit ignored | `parlay` 1 / 1 |
| the calculator's rows skipped again | `parlay` 1 |
| the app opening on Who's Hot | `router` 7 |

One passed at first and the check was at fault: the Signal Score printed as "96%" got by a
pattern that skipped the list it was in. It now reads the first number after the name, everywhere.

### What its first review found (2026-12-24)

Group `parlay offer` (21 checks then, 28 now), on `christmas_eve_fixture.json`: the page of 2026-12-24 at 5:05
AM ET, that day's three games and Christmas Day's eight, with the prices, labels and reasons of
`data/decisions` on all 22 sides. The reviewer's own cases, and what lies beside them. Run against
`579e813`, 16 fail. Four pass there and are kept to stop a fix going too far: an offer for any
day, a price typed for another game, a slip of other teams, and an answer already expired. (The
last of the 21, "no errors", needs the icons beside `web/`.)

**Sabotaged 15 ways**, each in its own copy of `web/`:

| Broken | Fails |
| --- | --- |
| no day rule / an offer for any day held to one | 4 / 1 |
| a leg on the ticket without its start time | 2 |
| a corrected offer takes the day on screen | 1 |
| a receipt kept without its teams / its day not asked about | 1 / 1 |
| typed prices ignored / the slip ignored | 4 / 1 |
| any typed price withdraws the answer / any slip does | 1 / 1 |
| limits left out once the prices expire / only one of the two limits | 2 / 1 |
| "this" and "a different parlay" swapped | 1 |
| an offer whose day is over still answered | 1 |
| the page not held still under a field being typed in | 1 |

The last passed at first: Chromium keeps a page still by itself and Safari does not, so the check
now runs a second time with that switched off.

**Its second review (on `0401c29`) added six**: the two slips he entered, no slip making a bet, the
offer's end first and second, and the least it can pay. On `0401c29` five fail; the sixth ("no slip
makes one") held there and is kept. Sabotaged 10 ways, each failing the check it is for:

| Broken | Fails |
| --- | --- |
| the payout the typed odds make, not the slip's | 1 |
| a payout under its odds no clash / figures that cannot go together ignored | 2 / 2 |
| a slip can turn "capped" into BET | 4 |
| the offer's end left out / used even when it is the later | 1 / 1 |
| the answer goes at the next tick | 2 |
| least odds to the nearest / least payout to the nearest cent | 1 / 1 |
| breaking even is enough | 1 |

**Its third (on `a3e6ed7`) added one**: the verified box describes the slip it was judged on, through
three stakes under a limit, the first stake again, other teams and back, and the expiry. It fails on
`a3e6ed7`, and when the least payout is worked out on the offer's stake.

Outside the suite, `leastOdds` and `leastBack` were set against whole-number arithmetic on 87,144
chances and 471,960 payouts: none differed.

```bash
python3 -m tools.verify.test_incremental_value     # from the repo root
```

**`test_incremental_value`** (2026-12-26, 134 checks) covers `tools/incremental_value.py`, the
arithmetic of `docs/incremental-value-plan.md`. **Its rows are made up, unlike every other suite's.**
The real ones are the experiment, and a fixture cut from them would show their weight to whoever ran
it. They have the forward test's shape, and the wins are drawn from a weight the suite chose, so there
is a right answer to find. The day range and the club range are each checked the slow way.

Sabotaged 39 ways, all caught, most by one or two checks. Two got through the first time and have a
check now: a tie counted as a loss for the home team, and the "no home term" check repeating the main
fit. The ones that matter most:

| Sabotage | Checks that fail |
| --- | --- |
| a forecast sees its own week / the final word on an old game | 2 / 2 |
| coverage measured on the days we ran | 1 |
| every game used, not the first 1,535 | 1 |
| a missing injury list, or no review, read as zero | 2 / 1 |
| a player restored by evening ignored | 1 |
| the pick's side not turned to the home team | 1 |
| rows from before START | 1 |
| the club range decides the finding | 1 |
| `--status` fits anything | 1 |

**Corrected the same day, before merging**, after the owner's reviewer read `a3f6e15` (both of their
findings reproduced first). 16 checks were added and 11 of them fail on that version:

- **A plan that had closed could be completed later.** With 1,534 games by April 30, 2028, one in
  October 2028 made the sample whole. The deadline is now asked before the count, and `--status` asks
  the same function. It had also counted early NFL prices past their own last day.
- **A day-11 correction taught later forecasts** though the finding ignored it. Training now stops at
  the earlier of that Monday and the game's own ten days.
- **Any provider with "draft" in its name passed for DraftKings.** Now it is the whole name, spaced or not.

Taking out any one of the three fails only its own checks: 3, 3 and 2.
