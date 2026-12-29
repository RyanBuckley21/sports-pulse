# NBA props stage 2: why collection stopped, and the correction

December 28, 2026. Follows the stop recorded at `2d01ade`. **Nothing is registered under this version. No recollection, check or reading was made.** The first registration (`2026-12-28-props-stage2-4`) and the failed attempt (`2026-12-28-props-stage2-stopped`) are unchanged.

## Cause: confirmed as a preseason issue

One event, dates and types only ([output](evidence/october_dates.txt)):

| Day asked for | Event | ESPN's time | Eastern date | Season | Type |
| --- | --- | --- | --- | --- | --- |
| October 2, 2025 | 401812481 | 2025-10-03T09:30Z | **October 3**, 5:30 AM | 2026 | 1, `preseason`, `STD`; one club is not an NBA team |

- ESPN gives it only under October 2. October 3's answer does not hold it, so it is neither listed twice nor missing.
- October 1-20, 2025 has 71 events and October 1-19, 2026 has 67. All are preseason. **This is the only one dated another day**, and no event appears twice.

## The correction

Only `schedule()` in `collect2.py` changed, plus one line that lists what was left out in `INPUTS.json`. An event dated another day is left out, not used, only if **all** of this holds. Otherwise everything stops, as before.

- Its season number and its season name both say preseason, for the right season, and it is of the standard type.
- Its Eastern date is the very next day.
- The answer also holds at least one event of its own day, so another day's scoreboard is refused.
- No event is given twice.

The corrected function, run on the approved October days with every score and record removed first, keeps 70 and 67 events and leaves out exactly this one ([output](evidence/october_replay.txt)).

## Amendment

Section 2, item 1 of the [definition](STAGE2-DEFINITION.md) (revision 6) states the exception. It also now holds Ryan's zero-repeats condition and "any stop goes to Ryan", which stood only in the first registration. Statistical rules, thresholds, date boundaries, model settings and completeness checks are the same. `stage2.py` and `guard2.py` are byte for byte the registered ones.

## Tests, made-up data

| Part | Result |
| --- | --- |
| [One event dated another day](evidence/test_dates.txt): wrong-day regular-season games, unknown types, another day's scoreboard, duplicates | 26 of 26 |
| [Schedule and completeness](evidence/test_schedule.txt) | 29 of 29 |
| [Collection](evidence/test_collect.txt) | 14 of 14 |
| [Locks](evidence/test_locks.txt) | 32 of 32 |
| [The stop on the registered script, and after](evidence/test_before.txt) | 4 of 4 |

With such an event planted, the registered script stops with the same message as on December 28. The corrected one gives 3,704 bets with the same selections, fingerprint `886f7e93960b`, and identical box-score and line files. Price pages, pooling and damaged data were not run again: that code is unchanged.

## What remains uncertain

- **The scoreboard for October 21, 2025 to April 12, 2026 and October 20 to December 26, 2026 has not been looked at.** An unfamiliar event type there, such as from a new All-Star format, would stop collection again.
- The 2026-27 box-score file and this season's price pages are also unseen. Any surprise stops with nothing frozen.
- If a regular-season game were wrongly marked preseason and filed a day early, it would be left out here. The club records or the 1,230-game count would then stop the work.

## Files

`STAGE2-DEFINITION.md` (revision 6); `scripts/collect2.py`, `test_stage2.py`, `make_synthetic2.py` (changed); `stage2.py`, `guard2.py` (unchanged); `preseason_dates.py`, `replay_october.py` (new, not part of the registered files).
