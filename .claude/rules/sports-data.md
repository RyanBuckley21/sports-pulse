---
paths:
  - "fetchers/**"
  - "*_signals.py"
  - "*_grading.py"
  - "*_backtest.py"
  - "*_challenger.py"
  - "signal_core.py"
  - "signal_report.py"
  - "implied_total.py"
  - "espn_dates.py"
  - "espn_odds.py"
  - "nfl_winprob.py"
  - "nfl_calibration.py"
  - "generate_stats.py"
  - "generate_insights.py"
  - "team_meta.py"
  - "config.yaml"
  - "docs/leagues.md"
---

# Feeds, scores, grading and backtests

The invariants in `CLAUDE.md` come first (1, 3 to 8, 11 and 13 above all). Evidence:
`docs/history/nfl.md`, `nba.md` and `operations.md`.

## Every sport

- **A changed `signal_core.py` moves every sport's scores.** Re-run every sport's backtest. If
  `backtest_season.py` reports "0 dates graded" with every date skipped, that is a bug, not a quiet week.
- **A feed that keeps failing is raised, never returned as `[]`.** An empty answer reads as a day off,
  and a day off clears the store.
- **Served must equal graded.** A backtest has to score on the inputs the live builder hands the model.
- Improve a model by adding information, not by tuning. A change counts only if it improves
  walk-forward on the same games, with an interval.
- **Accuracy is not edge.** No active sport's picks beat the market's chance. The NFL model knows nothing the
  closing price does not (+0.01 points on 1,245 picks), so don't build a singles selector on the
  current signals.
- **The price caps are thin**: college's rests on 11 picks, and the NFL's is borrowed from it. Leans past
  the cap are withheld from the card, still graded, and reported on their own line.
- Closing-line value is measured from `odds_first_seen` only. The book's open is printed as "MARKET
  DRIFT, NOT A MODEL RESULT" and never gets a verdict.
- Card cautions (`qb_availability_note`, `early_form_note`) are display only. Letting one move a score
  is a model change and needs a backtest first.
- **A docstring written while a sport was inactive goes stale the day it goes live.** Search for the
  old status (`inactive`, `LEADERBOARD ONLY`, `not graded`) in the same change.

## Stood-down leagues (MLB, EPL)

- `signal_report.configured_game_sports` is the one definition of the picks gate. A stood-down sport
  grades a pick its frozen store still holds, and otherwise exits 0 with no row and no fetch.
- **Don't clean up a frozen partition**, and don't read `data/insights.games.json` for display without
  the gate: it would bring an old pick back onto the site. Steps to restore: `docs/leagues.md`.

## NFL

- **An absent or empty source is not good news.** `fetchers.nfl._believable` asks whether each file
  covers the weeks already played. One that does not is `None`, the same as an outage, never `[]`.
- `qb_status` decides who is out. `correct_starters` repairs schedule rows naming a man who did not
  play, from the player statistics; the backtests and the refit read the same corrected rows.
- **A starter the sources disagree on, or a source could not be read for, is "unverified": no bet**,
  on any list or ticket. The lean is still graded, flagged `unverified_starter`. With team statistics
  missing, every NFL game is held (`missing_statistics`). No probability is adjusted for it.
- The starters line says *projected*, *TBD* or *unverified*. No feed here confirms a starter, so
  nothing may set *confirmed*. **Check the drawn card, not only the field.**
- `data/nfl_winprob.json` holds the win model's weights. Only `nfl_winprob.py --fit` writes it, and it
  refuses a worse fit. It is price-blind; prices appear only in `--audit` and on display. The weekly
  refit stays on (Ryan, 2026-12-22).
- **Never present the model's chance as value.** Where it stands 5 or more points above the price, the
  price has been right. The caution on such a row is a note, never a filter or a sort key.
- **The calibration watch (`nfl_calibration.py`) decides nothing**, and nothing may read its log to
  decide anything without Ryan. Don't move a line because of what it flagged: a new line is a new
  `VERSION`.

## NBA

- **A counted game needs `season.type == 2` AND competition type STD.** Neither half is enough, and
  `neutralSite` is not a filter. Postponed shells pass the rule, so count only **decided** games.
- ESPN names a season for the year it **ends**; nflverse does the opposite.
- Box scores are read **by key**. `didNotPlay` rows and blank-minutes lines with every stat at zero are
  not appearances. A blank stat beside real ones **raises**, and one failed summary fails the board.
- **Don't raise the 5-game floor**: accuracy is flat and the baseline weakens, so it only looks better.
- **Don't raise the threshold to 80** on the live 70 to 79 band. It was set by a rule fixed before
  testing. Read the band again at about 100 live picks, against the market.
- Baselines: hit rate against the graded price's break-even, backtests against always-home on the
  same games. A figure with the home shift says it was fitted.
- Playoff and play-in games are not handled yet (`docs/backlog.md`).

## College football

- **Opponent-adjusted form and the weights move together.** Adjusted gaps are about half as wide as
  raw ones, so changing one without refitting the other halves or doubles every score.
- **CFBD revises past PPA silently.** Refit (`cfb-backtest.yml`, `mode=refit`) before trusting old
  college numbers. That workflow's cache keeps the data it first fetched.
- The schedule file is tried three times. A fault that lasts is raised, never turned into an empty
  schedule or ESPN's ids, which match nothing.
