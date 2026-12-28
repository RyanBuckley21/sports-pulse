# Reproduce

No key and no credits. Prices stay in `/tmp/d` and are not published here.

1. Into `/tmp/d`: `player_box_{2023,2024,2025,2026}.parquet` from sportsdataverse-data (release `espn_nba_player_boxscores`) saved as `pb{year}.parquet`; from nflverse-data `players/players.csv`, `schedules/games.csv`, and `stats_player/stats_player_week_{2022,2023,2024}.csv` saved as `sp{year}.csv`.
2. `pip install pandas pyarrow scipy requests`. In `scripts/`: `pull.py nba 2023`, `2024`, `2025`, `2026`; `pull.py nfl 2023`, `2024`, `2025`. Each takes under two minutes.
3. `lines.py`, `proj.py`, `step1.py`, `step2.py 4 25 50`, then `step3.py`, `step4.py`, `step5.py`, `contam.py`, `nfl_spreads.py` (reads the filed forecasts in `../2026-12-28-nfl-adjusted-rating`, at `/tmp/rr`).
4. `live.py` and `stamp_offset.py` ask ESPN about this season. Their answers change by the hour.

`step1.graded` refuses NBA seasons after 2024-25, so the ungraded seasons stay ungraded. ESPN's 2024 is the 2023-24 NBA season.
