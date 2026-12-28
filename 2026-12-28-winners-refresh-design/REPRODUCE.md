# Reproduce

A full clone of `RyanBuckley21/sports-pulse` (made at the `main` commit in `evidence/main.txt`), Python 3 with numpy, and Node with Playwright.

```sh
REPO=/path/to/sports-pulse python3 scripts/run.py            # evidence/results.txt
node scripts/feeds.js                                        # evidence/feeds.txt; live, so it can change
REPO=/path/to/sports-pulse node scripts/mock.js options.png  # invented teams and prices
```

`core.py` is the date-limited reader from the earlier studies. `run.py` calls none of its result functions. A later clone holds more rows, but the date limits keep blocks A to C the same.
