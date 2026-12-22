# Forward-test records

Data only. The code is on `claude/forward-test` and `claude/data-collection`;
the plan is `experiment/PROTOCOL.md` there. Nothing on the site reads this
branch, and it is never merged into `main`.

| Folder | What | Counted? |
| --- | --- | --- |
| `live/` | What each source said, when it was seen, and every prediction, written by the scheduled job. Empty until that job is approved | Yes |
| `reports/` | Weekly progress reports | |
| `pilot/` | One trial run by hand, 2026-12-22 02:50 UTC | **No.** Rows are marked `pilot` |
| `history/` | Opening and closing moneylines of games already played, fetched 2026-12-22 | **No.** Fetched afterwards, so never something a prediction knew |

Files in `live/` only ever grow. The job refuses to commit if a recorded line
would change.

`history/closing_2023-2026.jsonl.gz`: 6,010 NBA and college games, seasons
2023-24 to 2025-26. College rows have no scores. `history/closing_2026-27.jsonl`:
239 NFL, 428 NBA and 837 college games of this season; 76 college games had no
price. `basis` says whether a price is a real close or only the last one quoted.

From ESPN and nflverse, both free. No paid credit was spent.
