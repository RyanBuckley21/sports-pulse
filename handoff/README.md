# Start here

State at 2026-12-23 04:30 UTC. This branch holds only this folder, on top of `main`. It is not
for merging. **Nothing is half done: the next step is the owner's.**

To have this folder beside whatever is checked out, from the repository root:
`git fetch origin claude/charming-babbage-kuhnfq && git worktree add --detach /tmp/pickup FETCH_HEAD`.
Every command below then starts `/tmp/pickup/handoff/` in place of `handoff/`.

`CLAUDE.md` on `main` loads by itself. The one on `claude/price-checks` is newer about later price
checks, and the one to read before touching them.

## Where things stand

**Live on `main`:** the Picks tab, its record (`data/decisions/`), the weekly and monthly learning
reports, and the forward test, which runs from pinned commit `5b61cd9` and writes to
`claude/forward-test-data` (first counted predictions: 6 NBA and 5 college).

**Waiting for the owner, in merge order.** All four are finished, green in CI and unmerged.

| Branch | Commit | What it does |
| --- | --- | --- |
| `claude/price-availability` | `abb4893` | Publishes the 5 AM prices about 5 minutes sooner. Free |
| `claude/nfl-calibration-watch` | `de0e099` | Notes what a check on each weekly NFL refit would have said. Decides nothing |
| `claude/price-transparency` | `2ec99a6` | Labels every result: verified, hypothetical, forecast, market or estimate |
| `claude/price-checks` | `b7a730e` | Noon, 6 PM and "Check prices now", and their 30-day study. **Switched off** |

Also unmerged: `claude/promotion-calibration` (`f41d56a`), a calibration requirement for the forward
test. It belongs with the pinned code, not with these four. PR #95 is open and is to be left alone.
Older unmerged branches need nothing. `data-collection`, `forward-test`, `independent-reviewer` and
`forward-test-verdict` are already inside `5b61cd9`.

**Last thing done:** the outside reviewer's second script failed 11 assertions on `dd5d250`. All were
reproduced, then fixed in `b7a730e`.

| | Python suites | Browser checks | Both review scripts |
| --- | --- | --- | --- |
| `b7a730e`, [CI](https://github.com/ryanbuckley21/sports-pulse/actions/runs/51216845926) | 38 pass | 501 pass | 0 failed |
| The four together on `main` at `6e18e19`, tree `cf6e07d2`, **run locally only** | 40 pass | 512 pass | 0 failed |

On `main` at `d363aa8` the four still combine cleanly and both scripts pass. Only NBA price rows had changed.

## Next, in order

1. **Measure the first ordinary morning**, from about 10:30 UTC (5:30 AM Eastern) on December 23.
   Prices are good for 15 minutes. Does the page go up before they run out? It has never been
   measured on the Picks record: December 22 was launch day.
   `git fetch origin main && python3 handoff/morning.py`
2. **Tell the owner, and get the decisions below.**
3. **Only if the merge is approved:** rebuild the combination on that day's `main`, run everything on
   it, then merge in the order above. A push to `main` deploys the site.
4. After it: check the deploy, the recorder's run and the next 5 AM purchase (3 credits, as now).

## Decisions only the owner can make

1. **Merge the four?** Advice given: after step 1.
2. **Day 31.** Scheduled checks stop by themselves after 30 days. The owner's button still buys, up to
   3 credits a tap, until `extra_checks.active` is false. Should it stop as well? Nothing was changed.
3. **Before switching the checks on:** may raw prices sit in a public repository under the provider's
   terms? `docs/odds-data-storage.md` on `claude/price-checks` has the reading and a private
   alternative. Nobody has written to the provider.
4. **`claude/promotion-calibration`:** approve it or not.

## Standing instructions from the owner

- No merge, deploy, activation, subscription or message to the provider without approval.
- **No paid odds calls and no AI calls.** A cloud session may reach `api.the-odds-api.com` with a key
  already attached, so even one test request can spend a credit. Use the fixtures. Last balance seen:
  438 of 500, December 22. The 150-credit reserve stays.
- Betting rule, two-point allowance, model weights, thresholds, `no-allowance-2` and the forward test's
  protocol stay as they are. The weekly NFL refit stays on.
- Every record and registration is append-only. `data/price_study.jsonl` has three lines: a change to
  the study's plan or arithmetic before it begins is a fourth (`python3 price_study.py --register`).
- Reproduce a finding before fixing it, add a permanent test, and break the fix to see the test fail.
- No pull request unless asked.
- Changes to the later checks go on `claude/price-checks`. Keep the three earlier branches as they are.

## Tools here

| | |
| --- | --- |
| `bash handoff/combine.sh <new folder>` | Builds the four-branch combination in a throwaway worktree and settles the six known conflicts, keeping both sides. Stops at any other conflict. `MAIN=6e18e19` gives tree `cf6e07d2` again |
| `python3 -B <path>/handoff/price_followup.py` | The reviewer's second script, unchanged. Run it from the root of the checkout under test |
| `python3 -B <path>/handoff/sports_pulse_price_review.py` | The first one, unchanged |
| `python3 handoff/break.py <checkout of price-checks> --dry` | The 247 deliberate breakages. `--dry` says whether they still apply. `--kind quick --part 0/4` runs a quarter |
| `python3 handoff/morning.py` | Step 1. Reads git only |

CI on a branch: `gh api -X POST repos/ryanbuckley21/sports-pulse/actions/workflows/tests.yml/dispatches -f ref=<branch>`, about 4 minutes.

`test_price_switch` takes about 80 seconds and starts seven other suites. Run it by itself.

## Easy to get wrong

- **"101" is sides, not games**: 0 of 101 sides, in 88 games over 13 days, were worth more than their price.
- **"5 AM decisions are mostly UNAVAILABLE" was said from launch day and has been withdrawn.** Not measured.
- **Added is not missed.** A later bet is one 5 AM *missed* only if that morning's page had a verified NO BET on it.
- **Rolling back is safe.** `main`'s code of December 23 read the new rows correctly. It would count a call
  that failed for free as done for that day.
- **Nothing shows that the later checks help.** 0 of 2,665 past prices would have been a bet. The likely end is to stop them.
