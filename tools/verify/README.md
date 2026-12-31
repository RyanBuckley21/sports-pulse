# Tests: how to run them, and what each one guards

No pytest and no `package.json`. A Python suite is a plain module that prints its check count and exits
non-zero on failure. The browser suite is one script, `run.js`. All of it is offline.

```bash
python3 -m tools.verify.test_line_shop                 # one Python suite, from the repo root

( bad=0                                                # all of them: fails if any one does
  for f in tools/verify/test_*.py tools/tokens/test_*.py; do
    m=${f%.py}; python3 -m "${m//\//.}" || { echo "FAILED: $m"; bad=1; }
  done
  exit $bad )

python3 -m tools.verify.make_fixture                   # once per checkout: writes web/data.json (gitignored)
node tools/verify/run.js                               # the whole browser suite: expect "0 failed"
VERIFY_GROUPS="picks,parlay" node tools/verify/run.js  # some groups, while working on them
VERIFY_ROOT=/path/to/site node tools/verify/run.js     # a built site, with its cache-busted URLs
```

**CI** (`.github/workflows/tests.yml`) runs every suite on each pull request and push to `main`. It finds
them by glob, blocks the network (`tools/verify/offline/sitecustomize.py`), and fails if a suite changed
a committed file. To get the same block here, where the proxy is on loopback and would slip past it:

```bash
env -u HTTPS_PROXY -u HTTP_PROXY PYTHONPATH=tools/verify/offline python3 -m tools.verify.test_line_shop
```

## How much to test

**Fit the check to the risk.** Run the suites your change touches; CI runs the rest. Don't repeat a test
that has passed on the same code without a reason. A change to documents needs its links and references
checked, not the suites.

| The change touches | Worth doing |
| --- | --- |
| Money, credits, historical records, grading, statistics, research integrity | A check that fails without the change. **Break the guarded code on purpose** where that adds real confidence |
| Pipeline logic | What it does on an empty, partial or failed answer |
| What a reader sees | Read the drawn page, not only the field, and look at the picture |
| Anything else | The suites that already cover it |

- No number of breakages is required. Report what mattered once, in the PR.
- **Restored code can still run the broken bytecode**: Python trusts a cached `.pyc` whose source has the
  same size and the same second. Use `PYTHONDONTWRITEBYTECODE=1`, or a copy of the tree.
- A check can pass for the wrong reason: a heading that is always printed, a field nobody draws. If
  breaking the code changes nothing, the check is what needs fixing.

## Writing one

- **Offline, and no committed file written.** Send every store to a temporary copy.
- **Never read the live `data/` stores.** Bots rewrite them daily, so such a test passes only while a
  league is in season. `data/nfl_winprob.json` is one of them: pin `nfl_winprob.current_model` to
  `nfl_model_fixture.json`. Take a store fixture from a named commit.
- **`extra_checks.active` is a switch, not a constant**: use `price_day.OFF` and `price_day.ON`.
- **Real captured data for how a feed behaves**, trimmed to the fields that are read. The bugs here have
  been in shapes nobody would have invented. If a case was never observed, edit the one field that branch
  reads and say so.
- **Made-up data where the answer must be known**: statistics, controlled edge cases, and research whose
  real rows must not be looked at (`test_incremental_value`). Say in the file that it is made up.
- The browser suite blocks Google Fonts, so it checks behavior and layout and not the webfonts. Move the
  clock with `fastForward` over hours, because `runFor` draws every minute.

## The Python suites

| Suite (`tools.verify.`) | Guards |
| --- | --- |
| **The store, dates and isolation** | |
| `test_game_isolation` | One sport's failure freezes its own games; an off day clears them; total failure raises |
| `test_board_failures` | A league whose boards raise is named, the others publish |
| `test_slate_dates` | The Eastern slate, falling forward over a gap, an empty store, the hold until 4 AM |
| `test_stand_down` | A paused league still settles its last pick, with no row and no fetch after that |
| `test_regrade` | A later run may add to a graded day and not take back from it; a store dated after the day does not grade it; a ledger that cannot be read or written whole stops the run; a refusal turns the job red |
| `test_season_phase` | Preseason and postseason picks stay out of the regular-season record |
| `test_backtest_season` | The season backtest fails when it skipped every date |
| `test_record_watch` | The missing-records check: a doubled, swapped, late or missing row, a price match for another day only, a schedule nobody can read, moved and uncounted games, and a workflow only the scheduler can start |
| `test_workflow_clock` | Which cron slots the clock owes, on real runs, and no crash loop |
| **Prices** | |
| `test_odds` | Sticky price, pulled lines, the price cap, closing-line value |
| `test_clv_first_seen` | The write-once first price, from the same run's own fetch, and a report that names each baseline |
| `test_mlb_odds` | The MLB price join, doubleheaders, moneyline picks only |
| `test_line_shop` | The credit budget, the join, 15-minute expiry, snapshots, the survey, what a failed call costs |
| `test_nba_price_capture` | Pre-game only, a row only when the price moves, append-only |
| `test_price_checks` | The later checks: reserve, who may start one, never twice, whole or red |
| `test_price_switch` | The real workflow files with the later checks off and on, start to finish (the slowest suite) |
| `test_price_study` | The 30-day study: its fixed plan, what counts, a receipt behind each bet, no early verdict |
| **Scores and grading** | |
| `test_nfl` | The NFL's fallback tiers, a tie is a push, the store's key is not ESPN's, an answer for another day is an error |
| `test_nfl_live_inputs` | What is served equals what was graded; a quarterback's absence; missing or stale sources mean no bet |
| `test_nfl_winprob` | No leakage, price-blind, a refit refused if its log loss doesn't beat the training seasons' home-win rate, or it lost games |
| `test_nfl_calibration` | The refit's watch decides nothing and never sees its own games |
| `test_cfb_signals`, `test_opponent_adjust` | College's fallback tiers; opponent-adjusted form and weights from the same form |
| `test_cfb_grading`, `test_cfb_schedule` | A tie is unresolved, ESPN's page limit, bowl dates; a schedule fault is raised |
| `test_cfbd_budget` | The monthly count survives every return, and no call goes past it |
| `test_epl_grading`, `test_epl_coldstart`, `test_epl_fetch` | What a draw does; August; month windows, and no date ranges or oversized pages anywhere |
| `test_nba`, `test_nba_live` | Which events are games; the site scores what the backtest measured |
| `test_nba_player_logs` | The player pages' game logs: every row equals ESPN's, a night off is not a zero, an unread game is named and asked for again, no price gets in |
| `test_nfl_player_logs` | The NFL half of Ideas' game logs, on an invented league: each part of the frozen rule at its edge, a game with no statistics row is kept, anything unreadable refuses the whole set, each file cut at the end of a line costs nothing on record and leaves the same day free to try again, one good set a day, nothing asked for while switched off, and no price gets in |
| `test_nba_leaderboards` | A night off is not a zero, stats by key, all or nothing |
| `test_market_bands` | NBA hit rate against the no-vig market, latest run only |
| `test_caution_notes` | The quarterback and early-read notes are display only |
| **Picks, boosts and the record** | |
| `test_prediction_cards` | Whose chance it is, what earns BET, UNAVAILABLE is not NO BET |
| `test_bet_board` | Track record's lists, market legs, returns |
| `test_parlay_boost` | Boost arithmetic, promo terms as hard lines, never two sides of a game |
| `test_boost_log` | Reference tickets: pre-game, once a day, a void is not a win |
| `test_decision_log` | One decision a game, a bet only with proof, passes apart, moved games |
| `test_evidence` | One set of words for what kind of number a result is |
| `test_learning_report` | Luck is not a pattern; registered tests cannot be moved, read early or read twice |
| `test_incremental_value` | The fixed plan's arithmetic, and its refusal to answer early. **Made-up rows on purpose** |
| `test_nba_movement` | The NBA movement study: a price chosen as it could have been at the time, no late report, no later game naming a player, games played counted from the schedule alone, every finding at its edge, no early answer, no changed file |
| `test_roi_lab` | Replays, paper decisions, expired quotes, one feed down |
| `tools.tokens.test_colorkit` | Color arithmetic, against reference values |

`price_day.py`, `price_job.py` and `make_fixture.py` are helpers. `price_job.py` runs the steps of the real
workflow files in a throwaway repository.

## The browser groups

| Group | Guards |
| --- | --- |
| `picks`, `parlay`, `parlay offer` | What Winners and Parlay draw, held to the record's own rows; when an answer lapses |
| `offers`, `offer slip`, `offer journal`, `offer kept`, `offer record`, `offer limits`, `offer count` | The offer calculator and its private journal, that nothing in it goes missing, and that the page sends nothing anywhere |
| `player logs` | The NBA player pages: every count against a second one made from the raw box scores, trades, nights off, missing numbers, no streak or exact window across a game nobody can read, and no price or prediction. Its day is fixed |
| `ticket rules`, `ticket`, `ticket failures`, `ticket review`, `ticket odds` | The reader's own ticket, on made-up games: what cannot win or adds nothing against a count of every box score, payouts and with-or-without rates against sums done by hand, legs counted two ways, totals that go old, the draft through a reload, and not a byte of the journal moved; a second tab, a tipoff or a changed offer while he types; each one's own odds missing, old or in conflict |
| `ideas`, `ideas confirm`, `ideas injuries`, `ideas failures`, `ideas review`, `ideas games`, `ideas list`, `ideas section`, `ideas history`, `ticket late` | Ideas on a made-up league counted by hand: who is listed and in what order, level edges, exact thresholds and pushes, nonsense that must add nothing, one confirm button against a second tab, an edit and a tipoff, and every way ESPN's injury list can be missing, old or unmatched; and the review of PR 115: fields that must follow a ticket changed elsewhere, lines that are not lines, a club with two games to come, whose entry it is, and a tap or key on odds in the moment after a line changed |
| `nfl off`, `nfl player`, `nfl edges`, `nfl ways`, `nfl ranks`, `nfl all`, `nfl games`, `nfl game kept`, `nfl layout` | The NFL half of Ideas on an invented league counted by hand: nothing at all while it is switched off; exact counts, pushes and limits, made zeros, games held out or not confirmed, playoffs apart, old or missing reports; which files each half asks for, back and forward, and that the ticket, offers and journal do not move; the ranked list, with each way on and off it at its edge; All props, on one set of 36 made-up men, one for each edge of its levels, order and Check first; one game picked before the order and the ten, what keeps it, a kickoff, a game gone, and a club with two; a player's page left open while its game starts, moves or goes; and four phone widths |
| `bets log`, `bets twice`, `bets tipoff`, `bets settle`, `bets restore`, `bets review`, `bets draft`, `bets boost`, `bets layout` | Bets logged from that ticket, all made up: what one tap saves, one bet from two tabs with the worst order forced, the ticket kept whole through a tipoff however the page is opened, sums done by hand, stakes counted once, late bets on their own line, two histories that disagree, damage, and a restore cut off after each write; and the review of PR 116: a boost its terms refuse, a form older than the bet, the original of the version he picks, a draft beside half a record, a boost used twice, the slip payout typed beside it, in both orders, and a payout in whole cents |
| `track record`, `track record by day`, `evidence` | Past picks and prices; every result on every tab has its label |
| `nfl starters`, `boards failed`, `games failed`, `freshness`, `hot context` | What the page says when something is missing, unverified or old |
| `router`, `re-entry`, `detail-history`, `player-detail`, `game-only-league`, `ai-note` | Navigation in one document, and leagues with no boards |
| `insights-scope-leak-check`, `safe-area`, `standalone` | The two stylesheets kept apart, and the phone's edges |

**What it can't cover**: Safari and a real home-screen launch. If a change could affect launch, navigation
or the screen's edges, it is worth opening on an iPhone from the home screen. If nobody could, say so in
the PR. Other shell changes don't need it.

**Playwright** comes from `./node_modules` if present, or the global install. CI pins `playwright@1.56.1` on
`ubuntu-24.04`. Move the two together, deliberately, and re-verify.

## The evidence behind each suite

The incident each suite came from, where its fixture was captured and what was broken to test it are in
[`docs/history/verification.md`](../../docs/history/verification.md). **Suites cite sections of this file
by title** ("The learning reports", "The switch"): those sections are there, under the same titles.
