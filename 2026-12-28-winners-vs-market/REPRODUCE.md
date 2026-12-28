# Reproduce

A full clone of `RyanBuckley21/sports-pulse`, Python 3 with numpy, and nflverse's public
[games.csv](https://github.com/nflverse/nfldata/blob/master/data/games.csv) for NFL scores. Made at `main` commit `bbae3ae`.

```sh
REPO=/path/to/sports-pulse NFL_GAMES=/path/to/games.csv python3 scripts/run.py
```

`core.py` is the date-limited reader from the boost study. The earlier figures quoted are in `docs/history/nfl.md` on `main`.
