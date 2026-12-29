# NBA props stage 2: collection stopped, nothing frozen

December 28, 2026. Registered at `c9ebabc8a481ad83e39aea147e40d6cc6e1f5e3e`, reviewed code `eb315c8`. **This is an error, not a result. It says nothing about the props model.**

The one collection run stopped after three seconds, on its second day of schedule ([output](evidence/collect_output.txt)):

> STOPPED. 2025-10-02: the answer holds another day

| | |
| --- | --- |
| What it had asked for | ESPN's scoreboard for October 1 and 2, 2025. These are 2025-26 preseason days, used for player history only |
| Never asked for | Any 2026-27 schedule, any box-score file, any DraftKings line |
| Frozen or saved | Nothing. There is no `INPUTS.json`, so the added zero-repeats condition was never reached |
| `--check`, `--read` | Not run |
| After the stop | No retry, no repair, no further request |

## Why it stopped

The script refuses a day's answer if it holds a game whose own Eastern date is a different day. For October 2, 2025, at least one game did. The script does not say which, and I have not asked ESPN again.

**My guess, not checked:** a preseason game played abroad, filed by ESPN under a neighboring day. The format check on 2024-25 found all 565 games on their own day, but its days did not test this. Preseason games are never used in the study.

## What a decision has to cover

The same request will probably fail again, so a plain retry is unlikely to help. The preseason days of October 2026 could fail the same way.

1. A look at how the scoreboard files October 1 to 20, 2025 and October 1 to 19, 2026: game id, date and season type only. No score, line, box score or result.
2. A correction to that one date rule in `collect2.py`, tested on made-up data and reviewed.
3. A new registration for the corrected file, then the single run. The statistical rules, tests and stop limits would not change. No stage 2 line or result has been seen.
