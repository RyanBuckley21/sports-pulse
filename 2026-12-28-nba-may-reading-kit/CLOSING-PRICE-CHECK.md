# Could we check that closing prices are available without seeing them?

An assessment only. Nothing here was built. December 28, 2026.

## Answer

**The plan does not forbid it after May 1, and does not provide for it either.** A strict version, one that gives two totals and nothing else, would not bias the result. **I recommend not building it.** The plan's own rehearsal tests the same feed with no protected data, and the extra check would remove little of the remaining risk.

## Why anybody would want it

The last step asks ESPN for each game's closing price, three times in a row without a pause. If all three fail, it drops the game and says so only in the final text. I tested this on games to December 21 by making the feed fail after 60 games: the command ended normally, dropped 68 games, and **printed a slope beside "Record incomplete"**. In the real reading that would be final.

A broken *schedule* is different. It stopped the command before any price was asked for, with no slope.

## What the plan says

| Passage | What it means here |
| --- | --- |
| "Once, on or after 2027-05-01 ... No early look" | Rules out any check before the reading is open. After that, a count is not a look at the answer |
| "There is no stand-in for a missing one" | A check may never fill, repair or replace a closing price |
| "Not verified ... may be run again when ESPN answers in full" | Written for the schedule only. The plan gives closing prices no such second chance |
| Usable games under 90%: "Record incomplete. No finding. Stop" | Waiting for prices to come back turns some "incomplete" endings into findings. That is a new go or no-go rule, so it needs Ryan's approval |
| "Nothing stops a person calling the functions by hand. **Don't**" | Written about looking early, but it argues for as few extra tools as possible |

## The three risks

| Risk | Judgment |
| --- | --- |
| **Selection bias** | None if the check gives one yes or no for the whole reading, by a rule fixed beforehand. It would start if anybody retried chosen games, saw *which* games lack a price, or waited until the missing list looked better |
| **Change of method** | None if the last step still fetches every price itself and nothing is passed to it. Keeping prices from the check, or leaving out games because of it, would change the method |
| **Protected information** | **This is the weak point.** ESPN sends the closing price in one answer with the opening price, the current price, and two fields that say who won: `moneylineWinner` and `spreadWinner`. A check must load all of that. Judging whether a price is *valid* also means working with the price itself. The inspection tool never has to do this |

## Why it adds little

- **It cannot see the future.** The feed can still fail a minute later, during the reading.
- **It doubles the load,** about 800 extra requests just before the real ones. I don't know ESPN's limits, so it could cause the failure it looks for.
- **The rehearsal already tests the feed.** It asks for 128 old closing prices from the same place. All 128 came today, and the plan found all 345 to December 21.
- **A change of bookmaker would mostly show earlier.** The starting prices are DraftKings' too, so forecast coverage would fall first.

What only the full check could catch: starting prices present and closing prices missing, for many of the newer games. I have seen no case of it.

## If Ryan still wants it

These conditions would have to be written down and reviewed first:

1. Only after May 1, the earlier study's answer, the fingerprint and Ryan's go-ahead.
2. It shows two totals, asked and available. No game, date, club, price or reason.
3. It keeps nothing and passes nothing to the last step.
4. One rule, fixed now: go if the available total reaches the number the coverage check says is needed. If not, wait a day. At most three checks.
5. No retry or repair for a single game.
6. Its use, and every count, is stated in the final report.

**Strongest argument for it:** the reading can never be repeated, and this check is cheap. If Ryan weighs that more heavily than the exposure, the strict version is defensible.
