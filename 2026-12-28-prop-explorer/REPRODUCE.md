# Reproduce

Needs Python with pandas and pyarrow. Nothing here reads a sportsbook line or price.

1. Download `player_box_2024.parquet` and `player_box_2025.parquet` from the sportsdataverse-data release `espn_nba_player_boxscores` (GitHub). Fingerprints: [`evidence/inputs.sha256`](evidence/inputs.sha256). They are not published here.
2. `python -I scripts/matchup.py player_box_2024.parquet player_box_2025.parquet` gives `evidence/matchup.txt`.
3. `python scripts/boost.py` and `python scripts/streaks.py` give the other two. Arithmetic only.
4. `node screens/shoot.js` redraws the screens (Playwright). It loads two fonts from Google.

**Checked live on December 28, 2026, about 10 PM Eastern, headers and one list only:** ESPN's NBA scoreboard, its injury list and `sports.core.api.espn.com/v2/sports/basketball/leagues/nba` all answered with `access-control-allow-origin: *`. No prop address was requested.
