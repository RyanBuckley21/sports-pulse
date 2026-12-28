# NFL Win Model upgrade: implementation plan for the 2027 season

2026-12-28, Eastern, **revision 2** (revision 1 is commit 8d45b27). **Planning only. Nothing is built.** Code read: `main` at 5dbb7d0. Evidence for the upgrade: folder `2026-12-28-nfl-adjusted-rating`.

## Decided by Ryan, 2026-12-28

- **R**, not the simpler version. Two pull requests, the first after the Super Bowl. Approved in principle; nothing is to be built now.
- **An exception to the usual forward test before release**, for this upgrade only. See "The approved exception".
- **The switch itself needs Ryan's separate approval**, when everything below is done.

**What revision 2 changes.** Revision 1 said going back was one line, "point the page at the old file". That was wrong: the frozen forward test reads a file by its name, and going back must also restore the cards' records, reasons and calibration count. It also said the weekly refit gives an honest comparison. It does not, because it rebuilds inputs after the games. Both are replaced below, and the playoff replay now has to finish before the switch.

## The plan in short

1. After the Super Bowl: the code, with nothing visible changing, and the playoff replay.
2. Late August 2027: the switch, if every condition is met and Ryan approves it.
3. Through the 2027 season: both models' chances saved before each kickoff, from the same inputs, without showing the second one.

ChatGPT's additions check out here: week 2 alone is 43% of the gain, 72% comes from games where both models pick the same winner, and R is better in every season from 2022 on.

## What changes for you

| On the site | Changes? |
| --- | --- |
| Picks, **Our models’ picks** list: which NFL team, its chance, the order of the games | **Yes** |
| The Win Model line and its chance on an NFL card, on Picks and Games | **Yes** |
| The reasons listed on an NFL card | **Yes.** Today's "better points margin" reason would disappear, and a new line about recent results takes its place |
| Warnings: "the market says..." and "our two models disagree" | **Yes**, they appear on different games, with re-measured records |
| Win Model range when a quarterback is unverified | **Yes**, new numbers |
| Picks, **likely winners**, when the market has a price | **No.** It follows the market |
| Likely winners when there is **no** price yet | **Yes.** It falls back on the Win Model |
| **BET, NO BET and UNAVAILABLE** | **No.** They compare DraftKings with other books and Pinnacle |
| **Boosted tickets, parlays and the offer calculator** | **No.** They use the market's chances |
| **Signal Score, its picks, its warnings threshold and its graded record** | **No** |
| NBA and college | **No** |

So: **better NFL chances and picks to read, and no different bets.** The one indirect effect is a caution line beside some prices, which never filters or sorts.

How much moves, from replaying 2015 to 2026 (`evidence/what_changes.txt`):

| | Weeks 1-4 | Week 5 on |
| --- | --- | --- |
| Typical move in the chance | 5.0 points | 3.9 points |
| Moves of 10 points or more | 20% of games | 9% |
| Our pick changes | 15% of games, about 10 a season | 10%, about 20 a season |
| When it changes, the new pick won | 54% of 117 | 56% of 232 |

An example, chosen because the change is large, so not typical: 2026 week 2, Raiders at Chargers. Today's model gave the Chargers 45%, R 66%, and the Raiders won. In the same week it gave the Rams 65% instead of 36%, and they won. **It will still be wrong often.**

R also stands 5 or more points above the market in 27% of games (29% today), and those picks said 65.0% and won 50.8%. **So the warning against treating it as value must stay.**

## Why R and not the simpler version

Both were written in plain Python, as the site needs, and timed (`scripts/cost_and_reliability.py`).

| | R, opponent-adjusted | Simpler, unadjusted |
| --- | --- | --- |
| Log loss, 3,107 games (production 0.6430) | 0.6341 | 0.6332 |
| Better than production in | 9 of 12 seasons | 12 of 12 seasons |
| Passed rules written in advance | **Yes** | No, it was looked at afterwards |
| New downloads, dependencies, jobs, cost | None | None |
| Time added to the weekly refit | About a third of a second for the ratings | Almost none |
| Extra code | A 32-by-32 solve, which `nfl_winprob._solve` already does | A weighted average, perhaps 10 lines shorter |
| Reproduces the study with production's own fitting code | To rounding | To rounding |
| One 30-point win recorded backwards in week 3, seen in week 4 | Two clubs move up to 8.8 points, all others up to 1.3 | Two clubs up to 9.9, others 0 |
| The same error by week 12 | 2.5 and 0.3 | 2.6 and 0 |
| Easy to explain on a card | Fairly | Yes |

They pick the same side in 95% of games and typically differ by 2.0 points.

Neither engineering nor the evidence separates them (difference 0.0009, about 180 seasons to settle). **R is chosen because its rules were written before it was scored.**

## The forward test and the records

| Record | Effect | What the plan does |
| --- | --- | --- |
| **Forward test** (frozen at 5b61cd9) | Its predictions and verdict do not move: it runs its own code and its own copy of the old weights | Nothing in it is touched. `CODE` is not moved for this |
| Its log of the live site | Will show the new chances from the switch on. It is descriptive only | The active model always sits in `data/nfl_winprob.json`. See "One file name for the active model" |
| Its rule about a challenger that beats the frozen copy but trails the live site | The live site gets harder to beat | That is what the protocol intends. No change |
| **Incremental-value plan** | None. It reads the forward test's rows | None |
| **`no-allowance-2`** and the price study | None if the fingerprinted functions stay as they are | Do not edit `prediction_cards.bet`, `judged`, `_worth`, any fingerprinted `decision_log` function or the betting `RULE` date. Check both fingerprints before and after |
| **Decision record** | Old rows keep the chance they showed. Each row already names the fit's date | Add a model name beside it, so our models' picks are reported before and after the switch and **never pooled** |
| **Learning reports** | They pool the NFL model's chances | Split at the switch. **If a report has by then started a test that corrects our NFL chances, settle that with Ryan first**: the switch would change its subject. None is open today |
| **Signal Score ledger** | None | None |
| **Calibration watch** | Its running count would mix two models, and its "jump" check would compare one with the other | One count per model, both kept going. See "Going back" |
| `learning/register.json` | One dated entry under `changes`, with how to undo it | At the switch |

## The approved exception

`learning/README.md` says a change is normally tested beside the old one on future games before it ships. **On 2026-12-28 Ryan knowingly approved skipping that for this upgrade**, in writing in the project.

- **Covers:** adopting R in the NFL Win Model for 2027. Nothing else: not the simpler version, a later change to R, another league, or any betting rule.
- **Why:** at the measured size that test needs about 8 seasons, and a shadow year would give up September, where most of the gain is.
- **What stands in for it:** rules filed before scoring, the replay of 3,107 games that ChatGPT reproduced, the conditions below, and both models saved before every 2027 kickoff.
- **What it does not do:** it does not approve the switch, and it does not make the replay a forward test. Nothing may describe R as proven on new games.
- **Where it is written:** here now, and at the switch in the dated entry in `learning/register.json`, which links to this file.

## One file name for the active model

The frozen forward test logs, beside the page's chance, a fingerprint of `data/nfl_winprob.json` on `main`. If the page read another file, that log would name a model that did not make the chance.

| File (new names are proposals) | Before the switch | After it | After going back |
| --- | --- | --- | --- |
| `data/nfl_winprob.json` | Today's model | **R** | Today's model |
| `data/nfl_winprob_next.json` | R | Gone | R |
| `data/nfl_winprob_previous.json` | None | Today's model | Gone |

- **The page only ever reads the first file.** Each file carries its model's name and its own list of inputs.
- One setting in the code says which model is active, so the weekly refit writes each to the right file. It must not go in `config.yaml`, which the frozen test also fingerprints.
- **No code, setting or record of the frozen test changes.**

**Two gaps found in the code, and how to close them:**

1. **The page and the file are read separately.** The weekly refit commits a new file but its commit starts no deploy, so until the next page build the fingerprint can name a newer file than the one behind the chance. This exists today. *Fix:* the page also publishes the fingerprint of the file it actually used, and our decision record keeps it. The frozen test already logs the page's build time, so a later reader can match the two exactly.
2. **The fit date alone cannot tell the models apart.** The frozen report groups the live site by fit date, and both files are fitted on the same day. *Fix:* fit R afresh on the day of the switch, and the old model afresh on any day we go back, so each date the page has shown belongs to one model.

**Do recorded chances match their model today?** Yes, as far as the record goes. I rebuilt all 448 NFL rows in the decision record (16 games, one fit) from their saved inputs and the model file they name: **largest difference 0.00005, which is rounding** (`evidence/recorded_chances.txt`). I did not open the forward test's own rows, and the plan never needs to.

**At the switch:** merge when no NFL game is waiting to be logged, force a fresh page build rather than a cached one, then confirm that the page's model name and fingerprint match the file on `main`, and that every chance on the page can be rebuilt from its saved inputs. Repeat the check after the first refit of the season. A mismatch is written down with its rows, never repaired in a record.

## Both models saved before kickoff

**Why the current watch is not enough.** After the games it rebuilds inputs from files that have since been corrected, with starters who actually played. That can catch drift. It cannot show what each model would have said on the day.

- **One set of inputs, two answers.** The page build prepares each game's inputs once, and both models read that same set. R's rating is one extra value in it.
- **Saved by the job that already records Picks**, which writes only games that have not started. Each game's row gains, for both models: name, file fingerprint, fit date and chance, beside the inputs, build time and publication time it already keeps. No new job or schedule.
- **The row that counts** is the one Picks already uses: the first page built from 5 AM Eastern on game day. One per game.
- **Nothing is filled in later.** A game missing either chance is counted as missing. The report gives coverage first.
- **Not shown on the site.** The second chance does sit in the page's public data file, where anyone who looks can read it.
- **Safe for the registered tests:** the function that builds the row is not in either fingerprint, and the fields are not part of what decides whether a new row is written. The fingerprinted functions stay untouched.
- **Counting starts with the first regular-season game of 2027.** Anything saved earlier is rehearsal.

**The comparison, fixed now:** after the last regular-season game, log loss of R minus the old model on the same games, actual results, with its range. Playoffs apart. **It is a description, not a verdict**: 272 games give a standard error near 0.0090, as large as the gain. It cannot by itself prove R or send us back.

## Playoffs, before the switch

Today's site shows a Win Model chance in the playoffs, but the model is fitted and graded on regular-season games only, and neither model was scored there.

1. **File the rules first**, on the research branch: games, how January is handled, measure and decision rule.
2. **Replay the 133 playoff games from 2015 to 2025**, both models, same games, each fitted only on earlier seasons, using inputs exactly as the site would build them.
3. **Settle by rule, not by trying versions:** how far playoff results move the rating, how they carry into the next season, and the neutral-site Super Bowl. The starting point is R exactly as studied.
4. **Report to Ryan before the switch is proposed.**

**What it can tell us: little.** I expect a standard error near 0.02, more than twice R's whole gain. It can catch a fault or serious harm, not confirm a benefit.

**Proposed behavior:** one model all season, so R in the playoffs too, **unless** it is worse there by more than 0.02 or a fault appears. In that case the default is to show no Win Model chance in the playoffs, and Ryan decides whether that is acceptable or the switch waits. I advise against quietly using the old model in January: it would be a second switch each year, with the file, records and count changing each time.

## Going back

Going back is its own small pull request, prepared and tested **before** the switch. It changes the active model and swaps the two files. Everything tied to a model is stored under that model's name and follows the active file:

| Must come back with the model | How |
| --- | --- |
| Chance, winner, order of games | The old file, kept current by the weekly refit |
| Records printed on cards (its history, when it stands above the market, when our models disagree) | One set per model, chosen by name |
| Reasons and wording | One set per model. R has a recent-results line; the old model has its points-margin line |
| Caution lines beside prices | Same records, so they follow |
| **Calibration count** | One running count per model in the same append-only log, both updated weekly, so neither restarts. Jumps are measured only within one model |
| Results of our models' picks | Grouped by the model that made them, never pooled |

Records already written stay as they are. **The test:** switch and go back on a replayed page. Everything must equal the original page, apart from the fit date and fingerprint.

## The route

**Step 1. After the Super Bowl, spring 2027: one pull request, nothing visible changes.**

- The rating, from the schedule file already downloaded, strictly earlier games only.
- Model files that name their model and inputs; the weekly refit fits both.
- Cards' records, reasons and calibration counts stored per model.
- Both chances and the file fingerprint in the pre-kickoff record.
- The going-back test.

**Alongside it: the playoff replay**, reported on the research branch.

**Step 2. August 2027: rehearsal.** Build the real week 1 slate with both models on that day's feeds, and check the saved pairs.

**Step 3. Late August, before the first game: the switch, only with Ryan's separate approval.** Its own small pull request: swap the files, re-measure the records printed on cards, add the changelog entry with the exception. **Keep it apart from the forward test's season refresh**, due at about the same time.

**Step 4. The 2027 season.** Both saved before each kickoff, one comparison at the end.

## What must be true before the switch

1. The new code reproduces the study's 3,107 forecasts to rounding.
2. The chance on the page equals the chance the refit grades, for every 2026 game.
3. Replacing later scores with noise moves no earlier forecast.
4. On a replayed page, every BET, NO BET, ticket, Signal Score, NBA and college value is identical before and after.
5. The fingerprints of `no-allowance-2` and the price study are unchanged.
6. If last season's results are missing or incomplete, no NFL chance is shown and the job says why. It never guesses "average".
7. **Playoffs:** the replay is reported and January's behavior is settled.
8. **Files:** the page's chances, model name and fingerprint match `data/nfl_winprob.json`, before the switch in rehearsal and on the live page straight after it.
9. **Pairs:** in rehearsal every game not yet started has both chances from one set of inputs, and a started game is refused.
10. **Going back:** the test above passes.
11. The week 1 rehearsal shows a rating for all 32 clubs, and no card reason points the wrong way.

**When to go back:** a failure of 2, 3, 6 or 8 on the live site, or a calibration alarm nobody can explain. **Not a bad month.** By luck alone R would trail the old model over a season about one time in six, even if the gain is real.

## Risks and open points

- The evidence is thin at its edge: the range is -0.0176 to -0.0002, on seasons used many times.
- **Playoffs are untested** until the replay is done, and will stay thinly tested after it.
- The two models can only be compared on 2027 games if the recording job runs. Its gaps are reported, not filled.
- R keeps production's own margin input, which gets a small negative weight beside the rating. The arithmetic is fine, but a card must not print it as a reason. The code already drops reasons that read backwards; the new line needs its own check.
- Clubs that change coach or quarterback in the spring still carry 70% of last season's rating.
- The step 3 display figures here come from the study's replay, and must be re-measured with the final code.

## Size

About 200 to 300 lines of production code plus tests, in two pull requests (my estimate, up from 100 to 150 because of the per-model records and the pre-kickoff pairs). No money, credits, new downloads, dependencies or scheduled jobs. File and field names here are proposals, to be checked against `main` as it stands in February.

## Decisions for Ryan

None now. Later, each on its own:

1. After the Super Bowl: start step 1, then merge it.
2. After the replay: January's behavior.
3. Late August: **the switch**.

**Strongest objection to adopting at all:** the change alters no bet, the gain is thinly proven, and this revision roughly doubles the code for a benefit you may not notice in a season. My answer: these are the only chances of our own that the site prints, today's are close to a coin flip in September, and the added code is what makes the change honest and reversible.
