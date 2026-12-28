# Reproduce

1. Rebuild the baseline with the Phase 2B step 0 package Ryan shared (`REPORTS=parsed`), `WORK=/tmp/w0`. About four minutes. Unpack the package to `/tmp/p2b` and the player-strength package to `/tmp/orig`.
2. Player values for 2016-17 and 2017-18: in `/tmp/w0/nba2`, `python3 src/impact.py 400 3000 2017 2018 out/v1718.pkl`.
3. Copy `scripts/` to `/tmp/k`. `odds.py 2017 ... 2026` fetches ESPN's free prices to `/tmp/k/odds/` (not published), then `look.py`.
4. `a.py`, `b.py`, `c3_build.py`, `c.py`, `d.py`, `d2.py`, `e.py`, `f.py`, in that order. Each takes seconds.
5. A2: a copy of `/tmp/w0` in `/tmp/w2` cut at 2025-26, `link_asof.py REPO` in place of `link.py`, then `lineup.py`, `minutes_portable.py`, and `a2.py`. A1: `a1.py DATE` for each line of `dates.txt`.

`evidence/forecasts_no_prices.csv` has both forecasts for every game. Join your own closing prices and results on `game_id` (ESPN's) to check the weights without rebuilding.
