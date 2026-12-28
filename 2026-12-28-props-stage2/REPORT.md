# NBA props stage 2: definition and script, rehearsed on made-up data

December 28, 2026. **Nothing is registered. No real stage 2 schedule, line, box score or result was asked for or opened.** Stage 1 was not rerun or regrouped. Revision 4's model, weights, thresholds, tests and stopping rules are untouched, because stage 2 imports stage 1's registered code instead of copying it.

| Asked for | How it works |
| --- | --- |
| Part-season schedule | Every day answered, every club's record after every game, and the box-score file as a second source |
| Coverage denominator | From the schedule alone; a game without lines stays in it |
| Dates | No request goes past December 26. Dates are tested again before any calculation |
| 2025-26 box scores | History only, regular season only. Its lines are never requested |
| Pooling | Stage 1 rebuilt from fingerprinted inputs and must reproduce its five published lines first. One player is one cluster across seasons |
| Stage 2 first | Return, range, last price, then its own test after the 4% cut |
| Locks | Separate registration, one freeze, one check, one reading |

## Tests, all on made-up data

| Part | Result |
| --- | --- |
| [Schedule and denominator](evidence/test_schedule.txt) | 18 of 18 |
| [Collection](evidence/test_collect.txt) | 11 of 11 |
| [Pooling and the final rule](evidence/test_pooled.txt) | 18 of 18 |
| [Damaged or late data](evidence/test_damage.txt) | 10 of 10 |
| [Locks](evidence/test_locks.txt) | 23 of 23 |

Three full rehearsals ran the real scripts, collection included, against a made-up scoreboard and line feed:

| Made-up truth | Final |
| --- | --- |
| [Edge in both stages](evidence/rehearsal_edge.txt) | Every test holds |
| [No edge](evidence/rehearsal_noedge.txt) | Misses |
| [Edge in stage 1 only](evidence/rehearsal_mixed.txt) | **Every pooled test holds, and it still misses, because stage 2 alone loses** |

One check worth naming: 17,304 made-up rows after December 26 were changed at the source. All five frozen files stayed identical, byte for byte.

## What remains uncertain

- **Two scoreboard formats are unchecked**, because this round was made-up data only: that a past game shows the club's record as of that game, and the names of postponed states. If wrong, collecting stops harmlessly, but the definition would need another revision. One look at a finished 2024-25 day would settle the first.
- Whether the public 2026-27 box-score file is complete through December 26 is unknown. If not, nothing is frozen and collecting can be repeated.
- About 72% of stage 1's profit came in October and November, which I reproduce from its published monthly line. Exploratory only, and nothing here adjusts for it. Stage 2 covers the same part of the season, so a pass could not say whether the edge lasts beyond December.
- Stage 2 needs roughly a +2% return. A true return of zero would still clear that about one time in five.

## Files

[STAGE2-DEFINITION.md](STAGE2-DEFINITION.md); `scripts/stage2.py`, `collect2.py`, `guard2.py` (what would be registered); `scripts/test_stage2.py`, `make_synthetic2.py`. Keep the folders `2026-12-28-props-stage1-2` and `2026-12-28-props-stage1-result` beside this one. To repeat, from `scripts/`: `python make_synthetic2.py DIR edge`, `python stage2.py --check DIR`, `python stage2.py --read DIR`; `python test_stage2.py schedule`, and the same with `collect`, `pooled`, `damage`, `locks`.
