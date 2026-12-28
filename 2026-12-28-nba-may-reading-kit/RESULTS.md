# May 2027 reading kit: results of the final revision

December 28, 2026. For independent review. Nothing on `main`, in the registered study, the private trial or production was changed.

## Result

**All four corrections are made, and I reproduced each finding first.** ChatGPT was right on all of them. The kit's tools and checklist are the only things changed.

| Finding | What was wrong | Now |
| --- | --- | --- |
| **1. Schedule first** | With 300 of 334 and 34 games absent, the tool said `NOT ENOUGH`, and the checklist led to filing "Record incomplete" | Any reason from the registered `unverified` comes first, with its own exit code 4: `SCHEDULE NOT VERIFIED`, wait, try again, file nothing. A month that ESPN doesn't send, or sends cut short, now gets the same answer |
| **2. Exit 1** | The checklist said that no slope had been worked out and the reading was not used up. That was wrong | Exit 0 and exit 3 are the only ends with a known meaning. After any other, the reading counts as used up until Ryan decides: no second run, nothing opened, the place of failure found without showing results |
| **3. Both files** | Only the decisions file's dates were checked. A January row in the forecasts file was let through | Each file is checked by itself, down to every row's day, price time and box-score day. Then the two are checked against each other. Any fault is refused before anything is looked at |
| **4. Rehearsal** | "The registered program, from start to finish" was too much | Described below and in the checklist, with every change named |
| **Reference reports** | Only the whole report was checked | Every club of all 356 reference games is now looked for in its report. **None is unread.** The league had left out 13 club entries |

## What the exit codes prove

I ran the registered last step on made-up data, once for each way of ending, and counted the slopes it worked out.

| How it ended | Exit | Slopes worked out | `reading.txt` |
| --- | --- | --- | --- |
| Normally | 0 | 2 | The finding and slopes |
| One game listed on two days | 3 | 0 | "No slope was worked out" |
| 81 games absent, 719 of 800 usable | 3 | 0 | **"FINDING: Record incomplete"**, and "No slope was worked out" |
| Error before any slope | **1** | **0** | Empty |
| Error after both slopes, before the report returned | **1** | **2** | Only the forecasts file's fingerprint |
| Killed after both slopes | 137 | 2 | **Empty** |
| Disk full | 120 | 2 | Nothing could be written |

The third row matters for finding 1 too: the registered program itself prints "Record incomplete" for an unverified schedule. The checklist now says that exit 3 decides, and not those words.

## What the December rehearsal was

It was **not** an unchanged run from start to finish. The registered decisions and forecast programs ran as they are, and the code of the last step ran with these changes:

1. **200 resamples** for each slope, not the registered 10,000.
2. **A replaced schedule function.** December was asked for a day at a time, to the 21st. The registered code asks for the whole month in one request, which would have fetched later games.
3. Closing prices were fetched once and given again to the later runs.
4. The price file was cut at December 21, and the four 2026-27 season files were saved copies ending that day.

So a last step with 10,000 resamples and whole-month schedule requests has not been run on the real files. The checklist's own rehearsal in May will be the first.

## Tests

All offline.

| Test | Result |
| --- | --- |
| `test_inspector.py` | 93 checks, 0 failed. It was 50 |
| Coverage beside the registered functions, ten cases, with a complete schedule and with games absent | All agree. **720 of 800 passes both ways. 719 of 800 is not enough with a complete schedule, and not verified with 20 games absent** |
| Mixed and altered input files, 24 cases, through both commands | All refused before anything was looked at |
| `real_files_check.py`: the genuine December files, and five altered copies | Genuine pair accepted, five refused. None of the 429 real prices and forecasts is shown |
| `exit_codes_check.py` | The table above |
| `break_on_purpose.py`: the tool broken in 14 ways | All 14 caught. The script now also fails if a test run crashes. Before, a wrong folder counted as "caught" |

**Not run again:** `rehearsal_check.py` and `recover_check.sh`, because they need the internet. Their evidence is from the first version and says so. The changes to `rehearsal_check.py` (its description, its labels and one part moved out) were only checked for syntax.

## Remaining concerns

1. **The plan has no rule for a failed last step.** The checklist sends it to Ryan. A rule agreed before May would be better than one made on the day.
2. **A price-feed failure during the reading is still final.** The rehearsal lowers the risk and cannot remove it.
3. **`espn_dates.py` is used by the last step and is not frozen.** The checklist looks for a change.
4. **A PDF broken for good on the league's site** still stops the program, and the plan does not say what to do.
5. **A new report layout could fool both ways of counting players.** The tool was tested only on today's layout.

The blind closing-price check was not built. `CLOSING-PRICE-CHECK.md` is unchanged, and I still advise against it.

## Files

| Item | What it is |
| --- | --- |
| `CHECKLIST-MAY-2027.md` | Version 3, readable by itself |
| `report_inspector.py` | The read-only tool |
| `CLOSING-PRICE-CHECK.md` | The assessment, as first delivered |
| `REPRODUCE.md` | How to run the tests |
| `tests/`, `evidence/` | The test scripts, and what each one printed |
| `SHA256SUMS.txt` | Fingerprints of all of it |

No price, forecast or slope from real games is in this folder.
