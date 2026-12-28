# Reproduce

Needs Python 3 with numpy, Node, and a full clone of `RyanBuckley21/sports-pulse` (not shallow). Results were made at `main`
commit `4f4f32c`. Nothing is downloaded, written to the clone or bought.

```sh
export REPO=/path/to/sports-pulse
cd scripts
python3 crosscheck.py     # this engine against offer-math.js and parlay_boost.suggest as shipped
python3 scenarios.py      # the reviewer's 14 scenarios, from the two committed fixtures
python3 run.py            # everything else; rewrites ../evidence/per_offer.csv
```

`per_offer.csv` has one row for each morning and offer: leg counts, each picker's claim and what the eight books make of
the ticket, per $1. No sportsbook prices are published here; the scripts read the log already on `main`.
Later commits only add rows after the cutoff. Every date filter is in `core.py` (`CUTOFF`).
