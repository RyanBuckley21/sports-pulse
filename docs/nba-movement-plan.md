# Does DraftKings' price move toward the player model?

**A fixed research protocol for one question about the rest of the 2026-27 NBA season.** It takes effect
when the pull request that adds this file is merged, and not before.

**START is the first full Eastern calendar day after that merge.** The rule sets it, never a person: the
script reads the merge from git. Nothing from before START counts, including games of the merge day.
Changing a rule here after START ends the study. There is no new START this season.

**What it is: a preregistered future-sample reconstruction.** The rules, the model and the code are fixed
before the games. The *prices* are recorded as they happen, by the hourly job that already runs. The
*forecasts* are worked out after the season from public files, each using only what was public before its
price. Nobody records a forecast at the time, so this is weaker than a live record.
[What that leaves open](#what-the-reconstruction-cannot-prove) is listed below.

It runs no job, spends no credit and changes nothing on the site. Nothing here can show a profit.

## The question

**After a price we could see, does DraftKings' price move toward the player model by an amount that could
matter?** Three claims, kept apart:

1. **Movement**: the price later goes the model's way. This study asks only this.
2. **Better forecasts**: the model beats the closing price on who wins. Not asked: no game result is used
   except as an earlier game feeding a later forecast.
3. **Profit**: somebody could have been paid. Not asked, and not implied by any finding here.

**Expect a no.** On 129 games to 2026-12-21, already looked at and never counted here, the model showed no
such movement (−0.02, range −0.11 to +0.05). This study settles it on new games.

## The model

The player model from the December 2026 research, unchanged: Elo, points rating, home court, back-to-backs,
rest, games in seven days, and the value of tonight's expected line-up from the injury report. Its weights,
its status-to-minutes table and last season's closing club ratings are in
[`frozen.json`](../tools/nba_movement/frozen.json). They were fitted on 8,501 games ending 2026-04-12 and are
never refitted. Player values are worked out each Monday, by the fixed recipe, from games before that Monday.

The one difference from the research: it reads the report nearest the price instead of always the 5:30 PM one.

## Which games, and which price

A **counted game** is one of the 82 (not preseason, the play-in, the playoffs, the All-Star game or the NBA
Cup final), played from START to the last day of the 2026-27 regular season (2027-04-11 on the schedule now),
with both clubs past five games.

**How many were played comes from ESPN's season schedule, never from anything a forecast needs.** The script asks
for it itself at the reading, October to June, and uses the project's own rule for a counted game: regular season,
standard game, finished. Every such game counts against coverage, whatever is missing: its price, its box score, its
play-by-play, its injury report or its forecast.

| If | Then |
| --- | --- |
| A month fails after three tries, comes back cut short, or has no list of games | **Not verified** |
| An event cannot be read, one game is listed twice with different days or clubs, or a club has over 82 games | **Not verified** |
| Fewer than the league's 1,230 games are listed as finished (a hole in the answer, or a game canceled for good) | Each absent one is **counted as played in the period and missed**. If coverage is then under 90%: **not verified** |
| The box-score files lack a game that the schedule has | It counts, and has no forecast |
| They have it on another day | The schedule's day stands. It has no forecast, and it counts if *either* day is in the period |
| They have a game the schedule does not | It is named in the report and never counted. If it was a real one, it is already among the absent |

**Not verified means no finding of any kind.** The script stops before any slope is worked out, so the one reading is
not used up, and it may be run again when ESPN answers in full. If the count can never be verified, the study ends as
"record incomplete" with the slope never worked out.

**The decision window** comes from the scheduled start alone:

- **opens** at 5:30 PM Eastern, or 90 minutes before the scheduled start if that is earlier
- **closes** 90 minutes after it opens, or 30 minutes before the scheduled start if that is earlier

**The starting price is the first valid price seen inside the window.** The rule never asks whether another
capture is coming, so somebody following along would have picked the same one. (The proposal said "the last
capture at least 35 minutes before tip", which can only be known afterwards.)

A price is **valid** when all of these hold:

- That run **saw the game**. The recorder writes a price only when something changes, and lists every game it
  saw. Listed with no new price is *unchanged* and counts, at that run's time. Not listed is *missing*. It is
  never filled in from an earlier run.
- The book is **DraftKings**. ESPN spells it two ways ("DraftKings", "Draft Kings"), and both are accepted. Its live
  book is not.
- **Both moneylines** are there, each 100 or longer, with a margin above 0 and under 15%. The home chance is
  the no-vig one, margin removed in proportion.

**Time.** The recorder stamps the *start* of its run, before it fetches the scoreboard. In 353 runs the file was
committed a median 0 and at most 5 seconds after that stamp. The price can only be fresher than its stamp, and
every cut-off here is measured from the stamp.

**The closing price** is DraftKings' `close` moneyline in ESPN's free record, under the same validity rules.
There is no stand-in for a missing one. To 2026-12-21 it was there for 345 of 345 games, and matched our last
capture exactly in 21 of the 30 games where that came within 10 minutes of the start.

**Moved games.**

- Eligibility uses the start **as captured by the time of the price**, and nothing later.
- If the tip then slips, or the game moves by hours on the same Eastern day, the game **stays in** and is listed.
  Example: 401910129 on 2026-12-16 was listed for 9:30 PM and began at 9:47. Its price stays the 6:22 PM one.
- If it is played on another day, the earlier price is dropped and counted, and the game is judged afresh on
  the day it is played.
- **Known gap:** the recorder does not write a row when *only* the start changes, so we can miss a new time
  until the price moves. No captured start changed in the 274 games to December 21.

## What each forecast may use

| Input | Only if |
| --- | --- |
| Injury report | Its name, its printed time **and** its upload time are all at least **10 minutes before the price**, with no allowance the other way. The newest such report. None within three hours: the game is unusable |
| A file already downloaded | It passes the same test again each time it is chosen. Saving a file never approves it |
| Names on the report | Matched only with box scores of **earlier days**: club, then league, then any earlier game, then surname and first three letters at that club. More than one fit is no fit. An unmatched name is counted and never patched by hand |
| A club that has not reported | Treated as unknown, not healthy, exactly as in the research. Counted |
| Club ratings, schedule, minutes | Games on earlier days |
| Player values | Games before the Monday of that week |

## The one endpoint

`close − price = a + c × price + b × model`

All three are DraftKings' or the model's **home log odds**, `ln(p / (1 − p))`. Least squares. **The finding
rests on `b`**: how far the price goes toward the model for each unit the model stands apart.

**95% range:** whole Eastern game days are drawn again 10,000 times (seed 17) and `b` is refitted each time.

**Why the starting price is in the equation.** The simple version puts it on both sides, as (close − price)
against (model − price). Any passing noise in it then pushes both the same way, and a model that knows
nothing looks useful. In the tests' made-up data such a model gets a clearly positive simple slope, and a `b` of
zero. With the price in the equation, using the close or the change gives the same `b` exactly.

**One control, because that is not a complete cure.** If the starting price is noisy, a model that is only a
rough copy of the market can still help correct it. So the fit is repeated with **DraftKings' own previous
valid price** (the capture before, within 24 hours) added. If an older price explains the movement as well, the
model has shown nothing of its own. No other control or variant is tried.

**The control has its own coverage rule: at least 90% of the usable games must have that earlier price**, exactly 90%
included (270 of 300 is enough, 269 is not). It runs on the games that have one. If too few do, or the fit fails, the
control is *unavailable*, and then:

- **no positive finding is possible**, neither "meaningful" nor "positive but insufficient"
- a whole range below 0.10 is still "evidence against movement of the meaningful size", which needs no control
- anything else is inconclusive, and the report says the control could not be run

## When it is read, and what each answer means

**Once, on or after 2027-05-01**, and only after the incremental-value plan's own movement question has been
answered and filed. No early look. No extension.

| In this order | Finding | What follows |
| --- | --- | --- |
| Count of games played not verified, under 300 usable games, usable games under 90% of games played (exactly 90% is enough), or the forecasts are not reproduced | **Record incomplete** | No finding. Stop |
| Whole range below 0.10, and above 0 both alone and with the control | **Positive but economically insufficient movement** | Real, and too small. Deprioritize |
| Whole range below 0.10 otherwise | **Evidence against movement of the meaningful size** | Deprioritize |
| Whole range above 0.10, and the control's range is above 0 with its estimate at least 0.10 | **Economically meaningful movement** | Worth proposing a study of results and obtainable prices. Not a bet |
| Anything else | **Inconclusive** | Says which: 0 and 0.10 both possible, or above 0 with the size open, or not beyond DraftKings' own earlier price. Deprioritize; not extended |

**"Deprioritize" means this one hypothesis**: that this model leads DraftKings' evening price in 2026-27. It does
not show that every betting use of the model is worthless, that other books, times or markets behave the same, or
anything about how good the model is at picking winners.

**Printed beside the finding and unable to change it:** the range if any two games sharing a club are related;
the simple slope; how many prices never changed, and how many of the others went the model's way; games whose
start moved; names not matched; clubs that had not reported.

## Why 0.10

It is **a floor under what could matter, not a level where betting pays.**

- DraftKings' margin was a median 4.1% to December 21. In an even game a side must be about 2 points better than its
  no-vig chance to be worth its price: 0.08 in log odds.
- The model stood a median 3.6 points from the price, and 8 points or more in a tenth of games.
- So even if the *whole* movement were value, a slope of 0.10 would make the better side worth its price in few games:

| True slope | 0.05 | **0.10** | 0.15 | 0.20 | 0.30 | 0.50 |
| --- | --- | --- | --- | --- | --- | --- |
| Games worth DraftKings' price (4.1% margin) | 0% | **2%** | 3% | 9% | 20% | 44% |
| The same at a 2% margin, if somebody could get it | 2% | **11%** | 22% | 30% | 54% | 66% |

Below 0.10 there is almost nothing to act on, even at a better price than DraftKings'. Above it there might be, and
that would need its own study. These shares are from 128 games on 20 days and could be well off.

**A price recorded is not a bet placed.** The rule could be followed live, but the recorder can run late or fail, ESPN's
copy may lag DraftKings, and nobody checked that a stake would have been taken at that price. Nor does this measure
other books. This is a research observation, not an executable result.

## What 300 or 600 games can settle

If the merge is by early January about 700 counted games remain; 617 from January 15; 489 from February 1; 320 from
March 1. Since the clock began running the captures on December 7, 97 of 98 games were usable.

How often each finding would come out, from 2,000 made-up studies built from those 128 games. "Wider" multiplies the
scatter, because 20 days is a small sample:

| Games, scatter | Typical error | True 0 | True 0.05 | True 0.10 | True 0.15 | True 0.20 | True 0.30 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 300, as seen | 0.030 | 98% no | 45% no, 55% open | 5% yes, 92% open | 41% yes | 84% yes | 100% yes |
| 300, 1.5 times wider | 0.045 | 72% no | 21% no, 79% open | 5% yes, 92% open | 26% yes | 58% yes | 96% yes |
| 300, twice as wide | 0.059 | 45% no | 13% no, 86% open | 5% yes, 92% open | 18% yes | 41% yes | 84% yes |
| 600, as seen | 0.020 | 100% no | 76% no, 24% open | 4% yes, 94% open | 64% yes | 99% yes | 100% yes |
| 600, 1.5 times wider | 0.030 | 96% no | 40% no, 60% open | 4% yes, 94% open | 38% yes | 86% yes | 100% yes |
| 600, twice as wide | 0.041 | 76% no | 23% no, 76% open | 4% yes, 94% open | 25% yes | 64% yes | 99% yes |

"Yes" is meaningful movement, "no" is either finding that the slope is under 0.10, "open" is inconclusive.

- **A true slope close to 0.10 will almost always come out inconclusive.** That is what asking for the whole range on one
  side costs. "Meaningful" needs a true slope of about 0.17 at 600 games, or 0.20 at 300.
- The range is slightly too narrow: it held the truth 94% of the time at 600 games and 92% at 300. With a true slope of
  exactly 0.10, "meaningful" would come out about 4 or 5 times in 100 instead of 2.5.

## What the reconstruction cannot prove

| Risk | What is done | What is left |
| --- | --- | --- |
| A public file is revised after the fact | Every earlier season is fingerprinted in `frozen.json`, and a change is named in the output | Box scores and play-by-play from December 22 on have no earlier copy to compare with. Small corrections would go unseen |
| The code or a package behaves differently | Before anything else it must reproduce [356 forecasts](../tools/nba_movement/reference.json) of games to December 21: average miss at most 0.002, largest at most 0.02. When written, the largest was 0.0000005. A fail is "record incomplete" | That checks the model, not each new input |
| An injury report is replaced or removed | A replaced file carries a later upload time, so it is refused | Such games fall back to an earlier report, or are lost and counted |
| A player's identity or club is known only later | Names come from earlier days only | A new player is unmatched until his first game. He has no minutes in the model by then either |
| The box-score files lack a game | It still counts, as above, and the number is printed | Later forecasts of those two clubs miss that game too |
| Weights learn from the games they predict | None is fitted after 2026-04-12 | None |
| Somebody looks early | The script gives counts only until the date. The forecast code refuses later games too | Nothing stops a person calling the functions by hand. **Don't** |
| It shows a live run would work | It doesn't | A feed that fails, a late report or a slow job would only show in a live run |

Saving each report and box score as it came out would close the first gap. That is a new job, and it is not part of this.

**A repair** may only let the code read a public file whose format or address changed. It goes through its own reviewed
pull request, touches only `model.py` or `reports.py`, is named in the report, and must still pass the 356 forecasts. The
judge, the frozen numbers and the rules here are never repaired.

## Beside the other studies

| Other work | Why this cannot touch it |
| --- | --- |
| Forward test | Its records, branch and code are never opened. No prediction of the ensemble, the baseline or a Signal Score is set beside a price here |
| [Incremental-value plan](incremental-value-plan.md) | That one asks about the **ensemble**: against results, and, as a hint, against movement. This one asks about the **player model**, movement only, and is no part of that plan's sample, findings or count of ranges. The two models overlap, so an answer here would hint at the answer there. That is why this one is read second |
| Price-availability study | That one buys prices from The Odds API and is switched off. This one uses no key, no credit and none of its files |
| `no-allowance-2`, Picks, the learning reports | Not registered in `learning/`, whose fingerprints are unchanged. Nothing reads this |

What they do share is `data/nba_prices.jsonl`, which is only read, and ESPN's closing prices and schedule, which are public.

**This adds one finding to a season that already has several.** With nothing there, the chance of a false "meaningful"
is well under 1 in 100, but it should still be read as one of several questions asked of the same season.

## Running it

```bash
python3 -m tools.nba_movement.study --status      # counts only, any time
# From 2027-05-01, once:
pip install -r tools/nba_movement/requirements.txt        # everything it needs, in a new environment; also pdftotext
python3 -m tools.nba_movement.study --decisions d.json --hint-answer FILE
python3 -m tools.nba_movement.model --decisions d.json --out f.json --work FOLDER
python3 -m tools.nba_movement.study --read --forecasts f.json --hint-answer FILE
```

The second step prints the forecasts' fingerprint. **Write it down in the pull request that will hold the report before
running the last step.** Where a script and this document disagree, this document wins and the script is wrong.
`--rehearsal` runs the same steps on games to 2026-12-21, which are not evidence.

**The files as merged.** The reading refuses any that differ from the merge:

| File | SHA-256 |
| --- | --- |
| `study.py` | `5125deba5defed37cb0c3d15c754b221e6945582ce0f769dfa4d8d00520671dc` |
| `model.py` | `f5b373f2ee0cb2f580bf293589bda8981e68cb108a77cac5ba6b6602f4fe6f48` |
| `reports.py` | `eb826a8d6a5cfd07fd1480dce0fc1f8a28ead6563173e20dd9dd02b2cf6468f6` |
| `frozen.json` | `6165359450b19ba4b12a01d28a1623efae7f15f145d15002714053c535111912` |
| `reference.json` | `ad868f1efb64b2b82f7be9cf3ce130011b936f848313fe229c2f234c8751fee5` |
