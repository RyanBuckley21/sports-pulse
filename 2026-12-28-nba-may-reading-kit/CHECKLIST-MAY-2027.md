# NBA movement study: checklist for the May 2027 reading

Version 3, December 28, 2026. It replaces versions 1 and 2. It adds no rule: `docs/nba-movement-plan.md` is the authority, and where this and the plan disagree, the plan wins. Times are Eastern.

**Two things to remember:**

1. The last command can work out and show the slope even when the finding is "Record incomplete". Once a slope has been worked out, there is no second reading.
2. If the last command ends with anything but exit 0 or exit 3, nobody knows yet whether a slope was worked out. **Do not run it again until Ryan has decided.**

`KIT` below is the folder this file came in. `INSPECT` stands for `python3 KIT/report_inspector.py`.

## 1. Before anything runs

- [ ] It is May 1, 2027 or later.
- [ ] The incremental-value plan's own movement question (its "faster hint") has been answered and filed. The program checks only that the file named with `--hint-answer` is not empty, so **a person must confirm it is the real answer**.
- [ ] Ryan has approved this reading in writing. The date alone does not authorize it.
- [ ] A log is open. Every run, error, deletion and decision goes in it with its time.

## 2. One fixed copy of everything

```
git clone https://github.com/RyanBuckley21/sports-pulse.git reading
cd reading
git rev-parse HEAD
git diff --exit-code 8a00224cf5e0f07c12cf748c9697efde8fb07574 HEAD -- tools/nba_movement docs/nba-movement-plan.md espn_dates.py
python3 -m venv ../env && . ../env/bin/activate
pip install -r tools/nba_movement/requirements.txt && pip freeze && pdftotext -v
sha256sum tools/nba_movement/study.py tools/nba_movement/model.py tools/nba_movement/reports.py tools/nba_movement/frozen.json tools/nba_movement/reference.json
sha256sum data/nba_prices.jsonl
mkdir ../work ../work_rehearsal
```

- [ ] Log the commit, every version and **the price file's SHA-256**.
- [ ] **From here to the end, never pull, fetch or edit in this copy.** The project's jobs keep changing `main`.
- [ ] `pdftotext` is 24.02.
- [ ] The `git diff` line prints nothing. If `model.py` or `reports.py` differs, it is only the plan's one allowed repair (a public file's address or format changed), through its own reviewed pull request, and `--repair PR` is added to both `study` commands. Any other difference in `tools/nba_movement` or the plan: **stop**.
- [ ] `espn_dates.py` is not among the plan's frozen files, but the last step uses it for the schedule. If it changed, have the change reviewed before going on.
- [ ] The five fingerprints match:

| File | SHA-256 |
| --- | --- |
| `study.py` | `5125deba5defed37cb0c3d15c754b221e6945582ce0f769dfa4d8d00520671dc` |
| `model.py` | `f5b373f2ee0cb2f580bf293589bda8981e68cb108a77cac5ba6b6602f4fe6f48` |
| `reports.py` | `eb826a8d6a5cfd07fd1480dce0fc1f8a28ead6563173e20dd9dd02b2cf6468f6` |
| `frozen.json` | `6165359450b19ba4b12a01d28a1623efae7f15f145d15002714053c535111912` |
| `reference.json` | `ad868f1efb64b2b82f7be9cf3ce130011b936f848313fe229c2f234c8751fee5` |

- [ ] The work folders are new and empty. **The reference archive is never copied into one.**

## 3. Prepare the forecasts

```
python3 -m tools.nba_movement.study --decisions ../d.json
python3 -m tools.nba_movement.model --decisions ../d.json --out ../f.json --work ../work
sha256sum ../d.json ../f.json
```

- [ ] Make `d.json` once. Log its SHA-256 and use it for every run.
- [ ] **Do not open `d.json` or `f.json`.** One holds prices and the other forecasts. The inspection tool reads them without either.

**Retries are the same for every gap and never depend on a forecast, a price or a club.**

- At most three completed runs of the second command, on three different days, with the same `d.json` and work folder. One is enough if nothing is missing. A new run asks again only for reports that are not in the folder.
- A crash is not a completed run. Log it, use section 4, and run again.
- After the third run, whatever is missing counts as absent, and the plan's own fallback applies.
- If a reference report is still missing after tries on three different days, **stop** and go to Ryan.

## 4. Check the reports

```
INSPECT reports --repo . --decisions ../d.json --work ../work --forecasts ../f.json --out ../reports_1.csv
```

After a crash there is no `f.json`: leave out `--forecasts`. Use a new `--out` name each time. The period must read `2026-12-28 to 2027-04-30`, with no REHEARSAL. It looks at every club of every game, for the study's games and for the 356 reference games.

| It says | What it means | What to do |
| --- | --- | --- |
| `missing` | A newer allowed report was not saved. The league's site answers 403 both for "absent" and "refused" | Run again, under the rule above |
| `damaged ... the program stops here` | `pdftotext` cannot open it, or its time file is broken. Every run will crash | Delete that `.pdf` and its `.pdf.json`, then run again |
| `no printed time` | An older report was used in its place, with no warning | The same |
| `NO PLAYER ROWS` | The report **was used** although it names nobody. Both clubs were treated as unknown | The same |
| `partly read`, or `IN THE PDF AND NOT READ` | Some players or a club were lost | The same |
| `its game is not in the report` | The league's report does not list this game | Look at the PDF. If the game is there, treat it as partly read. If not, it stands |
| `refused: ...` (exit 3) | A file has the wrong period, a date it may not have, or the two files do not belong together. Nothing was looked at | Stop. Find out which file is from another run |
| `the program used ...` | The work folder has changed since the forecasts were made | The same |
| `rightly passed over`, `the league has no entry for it`, `NOT YET SUBMITTED` | Normal | Nothing |

- [ ] If the same bytes come back, the file is not damaged. Then:
- **The PDF shows players and the program reads none:** the layout has changed. That is the plan's allowable repair. Stop and go to Ryan.
- **The league's report really is empty:** it stands, as the plan says.
- **`pdftotext` cannot open it at all:** the program cannot skip it, and the plan does not say what to do. Stop and go to Ryan.
- [ ] Every line under "to look into" is fixed or explained in the log, for the games **and** for the 83 reference reports.

**What normal looks like,** on 128 games to December 21: 112 used the newest allowed report, 16 the one before it because the newest went up seconds too late, and 5 club entries were left out by the league. In the 356 reference games, 13 club entries were left out by the league, and nothing was unread.

## 5. The 356 reference forecasts

- [ ] The run printed `reference forecasts: ... pass`. The limits are an average difference of 0.002 and a largest of 0.02.
- [ ] If it printed FAIL: **do not run the last step.** The program writes the forecasts anyway.
- [ ] All 356 are required. No game is dropped and no limit is loosened.
- [ ] **The archived PDFs are not a substitute.** They may be compared with the live ones. Using one in place of a live report needs a separate review and Ryan's explicit approval first.

## 6. Coverage, before the last step

```
INSPECT coverage --repo . --decisions ../d.json --forecasts ../f.json
```

This asks ESPN's free schedule and counts with the study's own `count_played`, `assemble` and `unverified`. It shows no score.

| | Forecast coverage | Final usable coverage |
| --- | --- | --- |
| Counts games with | A valid starting price and a forecast, for the day the schedule gives | The same, **and** a valid DraftKings closing price |
| Out of | Games played, plus games absent from the schedule | The same |
| Known | Now | Only inside the last step |
| Role | A warning: final coverage cannot be higher | The plan's rule: at least 300 games **and** at least 90%, exactly 90% being enough |

**How the study counts games played.** Do not work it out by hand.

| Case | What the study does |
| --- | --- |
| Finished, regular season, a standard game, both clubs past five games | Counted if **either** ESPN's day **or** the box-score files' day is in the period |
| The two days differ | ESPN's day stands. The game has no forecast, so it counts as missed |
| It moved to another day after we saw a price | Counted once, on the day played. A forecast for the old day does not count |
| Only the box-score files have it | Named, never counted |
| Postponed and not yet played | Not a game. The season is then short of 1,230 |
| Season short of 1,230 finished games | **Each absent game counts as played and missed**, whatever its date. If coverage is then under 90%, the schedule is not verified |
| One game with two days or two pairs of clubs, an event nobody can read, a club over 82 games, more than 30 clubs | The schedule is not verified. Nothing else is looked at |
| The same line twice | Counted once |

**The first line is the answer. Take them in this order:**

| First line | Exit | What to do |
| --- | --- | --- |
| `SCHEDULE NOT VERIFIED` | 4 | **This goes before everything else, whatever share is printed under it.** Wait, and try again on another day. Nothing is used up. **Do not file "Record incomplete".** Only Ryan can decide that the schedule can never be verified. The study then ends as "Record incomplete" with no slope worked out, as the plan says |
| `NOT ENOUGH` | 1 | The schedule is verified and the final number cannot pass. **Do not run the last step:** it would work out a slope. If it adds that the schedule lacks games, try again on another day first. Then, with Ryan's agreement, file "Record incomplete" |
| `ENOUGH SO FAR` | 0 | Go on. Log how many closing prices could be missing. 720 of 800 is exactly enough, and then none can be |
| `refused` or `could not run` | 3, 2 | The files do not belong here or together, or the tool failed. Find out why. It says nothing about coverage |

Example: 300 forecasts for 334 games is 89.8%. With all 334 on the schedule that is `NOT ENOUGH`. With 34 of them absent it is `SCHEDULE NOT VERIFIED`: they may come back.

## 7. Record the fingerprint

- [ ] Write the `forecasts file sha256` into the pull request that will hold the report. Add the commit, the SHA-256 of `d.json` and of the price file, the number of runs, every deletion, every remaining gap, and how many games used an older report.
- [ ] Only then go on. After this, `d.json` and `f.json` are not made again.

## 8. The day of the reading

**First the rehearsal,** on games to December 21 only. It shows whether ESPN's schedule and closing prices are answering. `model.py` takes no `--rehearsal`: it follows the decisions file.

**This will be the first unchanged rehearsal of the last step.** The one in December ran the registered code with 200 resamples in place of 10,000, a replaced schedule function that asked for December a day at a time to the 21st, and season files saved to December 21. The numbers below come from it. If May's differ, or the rehearsal stops with an error, find out why before going on. It is not the reading, so it may be run again.

```
python3 -m tools.nba_movement.study --decisions ../rehearsal_d.json --rehearsal
python3 -m tools.nba_movement.model --decisions ../rehearsal_d.json --out ../rehearsal_f.json --work ../work_rehearsal
python3 -m tools.nba_movement.study --read --forecasts ../rehearsal_f.json --rehearsal
```

- [ ] It ends with `usable 128 of 345 games played`. `Record incomplete` is right here, because 128 is under 300. The slope it prints is an old one, already looked at, and doesn't use up the reading.
- [ ] Its `left out` list has **no** `no closing DraftKings price`. If it has, ESPN's price feed is failing: **wait for another day.**

**Then prove the last step will use the same decisions.** `study --read` never opens `d.json`. It works the decisions out again from the price file. If a price had changed and its time had not, it would go on without a word.

```
sha256sum data/nba_prices.jsonl ../f.json
git status --short
python3 -m tools.nba_movement.study --decisions ../d_again.json
cmp ../d.json ../d_again.json && echo SAME
```

- [ ] Both fingerprints are the logged ones, `git status` prints nothing, and the last line is `SAME`.
- [ ] If not: **do not run the last step.** Go back to the logged commit and find out what changed. Do not make new forecasts to fit.

**Then the one reading.**

- [ ] Ryan has said go, having seen sections 5 to 7 and the two checks above.

```
python3 -m tools.nba_movement.study --read --forecasts ../f.json --hint-answer FILE > ../reading.txt 2> ../reading_errors.txt; echo "exit $?"
```

- [ ] **Log the exit number before opening either file.**

| Exit | Was a slope worked out? | What to do |
| --- | --- | --- |
| 3 | **No.** The registered code gives 3 only before any slope | Not used up. Open `reading.txt`, which says why. If the schedule is not verified, run it again when ESPN answers in full. The text can then read `FINDING: Record incomplete (the count of games played is not verified ...)`. **That is not a finding, and nothing is filed** |
| 0 | **Yes** | This is the reading, and it is used up. If the finding is "Record incomplete" (under 300 games, under 90%, or a failed reference check), the record was **verified but incomplete**: no finding, and the study ends |
| 1, any other number, or no number (closed, killed, power cut) | **Unknown.** It can happen before, during or after the slopes | Follow the steps below. Do not run it again |

**If it ended any other way,** the reading counts as used up until Ryan decides otherwise:

- [ ] **Do not run it again, and do not open, change or delete `reading.txt`.** It could hold part of a result.
- [ ] Log the exit number, the time, the free disk space and `wc -c ../reading.txt ../reading_errors.txt`.
- [ ] Find the place where it failed. This shows places and the kind of error, and none of its words:

```
sed -nE 's/^(  File .*|[A-Za-z_.]*(Error|Exception|Interrupt|Exit)).*/\1/p' ../reading_errors.txt
```

| The lines in `study.py` | What it suggests |
| --- | --- |
| Reach `report`, or anything after it (`slope`, `verdict`, `shared_clubs`, `plain_slope`) | Take a slope as worked out |
| Stop in `main`, or in something it calls before `report` (such as `season_events`, `closing_prices`, `assemble`) | Probably none was worked out. A person must check the line number against `main`: the line that prints the report counts as reached |
| There are none | Nothing can be told from it. A killed program looks like this, and a full disk can |

- [ ] **An empty `reading.txt` proves nothing.** In a test the program was killed after both slopes had been worked out, and the file was empty.
- [ ] Give Ryan the log and the place of failure. **Only Ryan decides, in writing, whether another attempt is permissible,** and before anybody looks further. The plan has no rule for this case, so the report must say what happened either way.

## 9. After a slope has been worked out

- [ ] **No second reading, for any reason:** not for a report found later, a missing closing price, a bug, or a better archive.
- [ ] It counts wherever it was worked out: on screen, in a file, by hand, or in a run that failed and showed nothing. Only Ryan can decide otherwise, by section 8. The rehearsal does not count.
- [ ] A slope printed beside "Record incomplete" is not a finding. Do not quote it as a result or use it to plan another study. Say in the report that it was shown.
- [ ] A mistake found afterwards is written beside the result and never changes it.
- [ ] File `reading.txt`, `reading_errors.txt`, the log, `d.json`, `f.json`, the inspection files, the versions and all fingerprints.
