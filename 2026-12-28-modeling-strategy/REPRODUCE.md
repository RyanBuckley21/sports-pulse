# Reproduce

Python 3 with numpy and pandas. The scripts are as run, with fixed paths under `/tmp/w`, and hold no data.

1. `git archive` of `main` (3f8b535) into `/tmp/w/repo`; run `scripts/nfl_rows.py` from there. It reads nflverse only and checks against the filed 0.643 and 0.612.
2. nflverse `games.csv` and cfbfastR `cfb_schedules_2015..2026.csv`, saved as `/tmp/w/games.csv` and `/tmp/w/cfb_YEAR.csv`.
3. `history/closing_2023-2026.jsonl.gz` (unzipped) then `history/closing_2026-27.jsonl`, from `claude/forward-test-data`, joined as `/tmp/w/close.jsonl`. **Nothing under `live/` is read.**
   A full clone at `/home/user/sports-pulse` must hold commit 5b61cd9.
4. `gaps.py nfl`, `gaps.py cfb`, `college_open_close.py`. The other scripts load their helpers from `/tmp/w/q.py`, which is `gaps.py`.
5. `market_scoring.py` and `beyond_close.py` need `forecasts-2.csv` from the NBA player-strength package Ryan already shared (not published: it holds prices).
   Seasons to 2025-26 only.

Games after December 21, 2026 are cut. Intervals resample season-weeks (football) or days (NBA), seed 17.
