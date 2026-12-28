# Reproduce

Python 3 with numpy, pandas, pyarrow. The ensemble rebuild also needs scikit-learn, LightGBM and scipy. Data are not published here; all are free downloads except the closing prices, which are in the project's own repository.

1. `DATA/cfb_YEAR.csv`, 2012 to 2026: cfbfastR-data `schedules/csv/cfb_schedules_YEAR.csv`.
2. `DATA/rel/`: sportsdataverse-data releases `cfb_recruits`, `cfb_poll_analytics`, `espn_cfb_rosters`, `espn_cfb_game_rosters`. `DATA/draft.csv`: nflverse-data release `draft_picks`.
3. `close.jsonl`: `history/closing_2023-2026.jsonl.gz` (unzipped) then `history/closing_2026-27.jsonl` from `claude/forward-test-data`. **Nothing under `live/` is read.**
4. Ensemble: at commit 5b61cd9 take `experiment/research/` `cfb_wf.py` (first part only, up to the line that reads the backtest file), `cfbf.py`, `cfb_feat.py`, `rate.py`, `wfu.py`; play-by-play from the release `cfbfastR_cfb_pbp`; then `scripts/rebuild_ensemble.py`. `exp.csv` is `experiment/research/expected_cfb.csv`.
5. `python3 scripts/inputs.py DATA pre.csv`
6. `python3 scripts/study.py DATA pre.csv ens.csv close.jsonl baseline` then `... score forecasts.csv` (about 30 seconds).

`roster_leak_check.py` needs `player_events.py` first, with cfbfastR-data `player_stats`. Both use fixed paths under the working folder.

`evidence/forecasts.csv` has every model's chance for the home club in the 3,091 games, with results and no prices. `y` is 1 when the home club won. Games after December 21, 2026 are cut. Downloaded 2026-12-28; the sources are updated daily, so 2026 rows can shift slightly.
