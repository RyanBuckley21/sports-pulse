# Reproduce

Needs the data folder from `2026-12-28-nfl-adjusted-rating` (its REPRODUCE.md, steps 1 and 2) and that folder's `evidence/forecasts.csv`.

- `python3 scripts/cost_and_reliability.py REPO DATA forecasts.csv`: timing, match to the study, effect of one bad score. Scratch code for measuring, not production code.
- `python3 scripts/what_changes.py DATA forecasts.csv`: how far chances and picks move.
- `python3 scripts/recorded_chances.py`, run from a sports-pulse checkout: rebuilds every recorded NFL chance from its saved inputs and the model file it names. Added in revision 2. A shallow clone sees only recent model files; every version the record names was found.
