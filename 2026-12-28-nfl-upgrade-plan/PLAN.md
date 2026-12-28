# NFL Win Model upgrade: implementation plan for the 2027 season

2026-12-28, Eastern. **Planning only. Nothing is built.** Code read: `main` at 5dbb7d0. Evidence for the upgrade: folder `2026-12-28-nfl-adjusted-rating`.

## Recommendation

1. **Adopt R before the first 2027 game**, in two small pull requests: the code after the Super Bowl with nothing visible changing, the switch in late August.
2. **Do not run the two models side by side in public, and do not wait for a season of results.** One season cannot settle it, and about three quarters of the gain comes in the first three weeks.
3. **Do keep the old model computed silently through 2027**, inside the weekly refit that already runs. It costs nothing and gives an honest comparison and a quick way back.
4. **Build R, not the simpler version**, because R is the one that passed rules written in advance. The simpler version is a real alternative: see below.

ChatGPT's three additions check out here: week 2 alone is 43% of the gain, 72% comes from games where both models pick the same winner, and R is better in every season from 2022 on. In my split, week 1 is 17%, week 2 43% and week 3 18%.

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

## R or the simpler version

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

**My reading:** engineering does not separate them, and neither does the evidence (difference 0.0009, about 180 seasons to settle). I choose R only because its rules were written first. **This corrects my last report,** which said the simpler version should first run beside R: that test could never finish. If you prefer simplicity, choosing it now is defensible, as long as the record says it was picked after seeing its result.

## The forward test and the records

| Record | Effect | What the plan does |
| --- | --- | --- |
| **Forward test** (frozen at 5b61cd9) | Its predictions and verdict do not move: it runs its own code and its own copy of the old weights | Nothing in it is touched. `CODE` is not moved for this |
| Its log of the live site | Will show the new chances from the switch on. It is descriptive only | Keep the page's `win_prob` fields as they are, so the reader still works. Tell anyone reading the "live" column the date |
| Its rule about a challenger that beats the frozen copy but trails the live site | The live site gets harder to beat | That is what the protocol intends. No change |
| **Incremental-value plan** | None. It reads the forward test's rows | None |
| **`no-allowance-2`** and the price study | None if the fingerprinted functions stay as they are | Do not edit `prediction_cards.bet`, `judged`, `_worth`, the `decision_log` functions or the betting `RULE` date. Check both fingerprints before and after |
| **Decision record** | Old rows keep the chance they showed. Each row already names the fit's date | Add a model name beside it, so our models' picks are reported before and after the switch and **never pooled** |
| **Learning reports** | They pool the NFL model's chances | Split at the switch. **If a report has by then started a test that corrects our NFL chances, settle that with Ryan first**: the switch would change its subject. None is open today |
| **Signal Score ledger** | None | None |
| **Calibration watch** | Its "jump" check will flag the switch, rightly. Its running count would break, because the old file lacks the new input | Say in its line that the change was meant, and start a new count for the new model |
| `learning/register.json` | One dated entry under `changes`, with how to undo it | At the switch |

**One departure to approve knowingly.** `learning/README.md` says a change is normally tested beside the old one on future games before it ships. Here that would take about 8 seasons at the measured size. The plan replaces it with the replay you and ChatGPT have checked, engineering checks, and a silent comparison.

## Is running both worthwhile?

- **To decide which is better: no.** One season gives 272 games and a standard error of 0.0090, as large as the gain itself.
- **Waiting costs the best part.** A shadow season in 2027 would give up September 2027.
- **As a safety check: yes, silently.** Every game's inputs are already stored, so the weekly refit can grade both models on identical games with no new log, job or page.

## The route

**Step 1. After the Super Bowl, spring 2027: one pull request, nothing visible changes.**

- `fetchers/nfl.py`: one function for the rating, from the schedule file already downloaded. Strictly earlier weeks only.
- `nfl_winprob.py`: the rating becomes an input, and **each model file says which inputs it uses.** Today the code assumes one fixed list, and that is what would make old and new files clash. The weekly job fits both and writes the new one to its own file.
- The page keeps reading the old model.
- A test suite for the rating, and updates to the calibration watch and its study script.

**Step 2. August 2027: rehearsal.** Build the real week 1 slate with both models, privately, on that day's feeds.

**Step 3. Late August, before the first game: the switch, its own small pull request.** The page reads the new file. The records printed on the cards are re-measured (`MODEL_HISTORY`, `ABOVE_MARKET`, `OTHER_SIDE`), the reason line is reworded, and the changelog entry goes in. **Keep it apart from the forward test's season refresh**, which is due at about the same time.

**Step 4. The 2027 season.** Old and new graded silently each week. One comparison after the season, described as such and not as a verdict.

**Way back:** point the page at the old file, which the weekly job keeps current. One line, no data lost.

## What must be true before the switch

1. The new code reproduces the study's 3,107 forecasts to rounding.
2. The chance on the page equals the chance the refit grades, for every 2026 game.
3. Replacing later scores with noise moves no earlier forecast.
4. On a replayed page, every BET, NO BET, ticket, Signal Score, NBA and college value is identical before and after.
5. The fingerprints of `no-allowance-2` and the price study are unchanged.
6. If last season's results are missing or incomplete, no NFL chance is shown and the job says why. It never guesses "average".
7. The week 1 rehearsal shows a rating for all 32 clubs, and no card reason points the wrong way.

**When to go back:** a failure of 2, 3 or 6 on the live site, or a calibration alarm nobody can explain. **Not a bad month.** By luck alone R would trail the old model over a season about one time in six, even if the gain is real.

## Risks and open points

- The evidence is thin at its edge: the range is -0.0176 to -0.0002, on seasons used many times.
- **Playoffs were never tested**, for R or, in the figures here, for today's model. Step 1 should replay past playoff games and report before January 2028.
- R keeps production's own margin input, which gets a small negative weight beside the rating. The arithmetic is fine, but a card must not print it as a reason. The code already drops reasons that read backwards; the new line needs its own check.
- Clubs that change coach or quarterback in the spring still carry 70% of last season's rating.
- The step 3 display figures here come from the study's replay, and must be re-measured with the final code.

## Size

About 100 to 150 lines of production code plus tests, in two pull requests (my estimate). No money, credits, new downloads, dependencies or scheduled jobs. The weekly job stays at its present schedule.

## Decisions for Ryan

1. Approve this route, with step 1 to begin after the Super Bowl?
2. R as recommended, or the simpler version?

**Strongest objection to adopting at all:** the change alters no bet, the gain is thinly proven, and about 10% of picks will differ for a benefit you may not notice in a season. If the Win Model's chances don't matter to how you use the site, leaving it alone is reasonable. My answer: they are the only chances of our own that the site prints, today's are close to a coin flip in September, and the fix is small and reversible.
