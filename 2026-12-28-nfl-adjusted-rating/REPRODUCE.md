# Reproduce

Python 3 with numpy, pandas, requests and PyYAML. About two minutes in all. The downloads are free nflverse files and are not published here; `evidence/input_fingerprints.txt` has their SHA-256. nflverse updates them daily, so a later download can differ slightly.

1. `git archive 5dbb7d08657c0f401afe2fcc6454d50ea9dcddab | tar x -C REPO` (a copy of `main`).
2. `mkdir -p DATA/raw`, then `python3 scripts/collect.py REPO DATA` with full paths. It runs production's own `nfl_winprob.collect` and also keeps what `fetchers.nfl.qb_status` said about each quarterback.
3. `python3 scripts/study.py REPO DATA baseline`, `stage1`, then `stage2 forecasts.csv`. `scramble` is the code test.
4. `python3 scripts/checks.py REPO DATA forecasts.csv`: second calculation, seeds, leak test.

`evidence/forecasts.csv` holds each model's home-win chance for all 3,107 games, with results and no prices. The closing prices are the moneylines in nflverse's `games.csv`.
