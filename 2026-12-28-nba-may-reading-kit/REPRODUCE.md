# Running the tests again

**Needs:** Python 3.13 with `requests`, and `pdftotext` (24.02.0 was used).

1. **REPO**, a scratch copy of the repository, never a working one. Make a full clone (the tests read the date of the merge from its history), check out `ac2252a7aa8b9737c61ae3dd7790296cc3973219`, and cut its price file at December 21 before anything else. From its folder:

   ```python
   import datetime, json
   from zoneinfo import ZoneInfo
   path = "data/nba_prices.jsonl"
   day = lambda line: datetime.datetime.fromisoformat(json.loads(line)["captured_at"].replace("Z", "+00:00")).astimezone(ZoneInfo("America/New_York")).date().isoformat()
   keep = [line for line in open(path) if day(line) <= "2026-12-21"]
   open(path, "w").writelines(keep)
   ```

   The result has 2,226 lines and the SHA-256 `986c42b8636ae50884dfea5023526f4702a032087faba3c40bd8a0d7253e8fe4`.
2. **ARCHIVE**, the folder that holds `MANIFEST.csv` and the 83 reference reports. They are league PDFs, so they are not here. They are in the package already reviewed, `nba_reference_reports_to_2026-12-21.zip`, SHA-256 `d2724d44992d3a646253cf87cb2337f8e984e428c7c34f3cc0ddfc1618c399b6`.

| Command | Needs | Asks the internet for |
| --- | --- | --- |
| `python tests/exit_codes_check.py REPO` | REPO | nothing |
| `python tests/decisions_check.py REPO` | REPO | nothing |
| `python tests/test_inspector.py REPO ARCHIVE` | both | nothing |
| `python tests/break_on_purpose.py REPO ARCHIVE` | both | nothing |
| `python tests/real_files_check.py REPO D F WORK` | REPO and a rehearsal run | nothing |
| `python tests/rehearsal_check.py REPO D F` | REPO and a rehearsal run | ESPN's schedule and closing prices to December 21 |
| `tests/recover_check.sh` | the scratch paths it ran with | the league's injury reports for one time |

D, F and WORK come from `study --decisions D --rehearsal`, then `model --decisions D --out F --work WORK`, which downloads the public season files and injury reports. **D and F hold prices and forecasts: do not publish them.** The forecasts file should have the SHA-256 in `evidence/commands_verified.txt`, if the public season files have not changed.
