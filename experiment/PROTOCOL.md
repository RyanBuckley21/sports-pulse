# Forward test: the plan, written before the first counted prediction

Fixed 2026-12-22. Changing anything below starts a new experiment with a new
name; the old record is kept and is not pooled with it.

## What is being compared

| Sport | Production, frozen | Challengers, frozen |
| --- | --- | --- |
| NFL | The corrected release: Signal Score, and its win model on the weights of 2026-12-15 | `nfl_elo_qb`: Elo plus who is out at quarterback. `nfl_ensemble` |
| NBA | Signal Score (season points margin) | `nba_strength_absence`: opponent-adjusted strength, schedule, and regulars missing from the last game. `nba_ensemble`. `nba_elo` is logged as a reference |
| College | Signal Score (opponent-adjusted form) | `cfb_adj_points`: opponent-adjusted points margin. `cfb_elo`. `cfb_ensemble` |

Each ensemble is the mean log odds of three members: a small regression, a
large one, and boosted trees. Every number comes from `experiment/frozen/`,
fitted on seasons before this one. Every model above is price-blind.

The frozen files, by the first 16 characters of their SHA-256. Every row carries
them, and a test fails if a file no longer matches:

| File | Fingerprint |
| --- | --- |
| `cfb_v1.json` | `2b357127828030ea` |
| `nba_v1.json` | `08fc7b33e195fce0` |
| `nfl_v1.json` | `476e9503394480cd` |
| `nfl_winprob.json` | `87faab924bf53fcb` |

The market is a benchmark in each sport, three ways that are never mixed:
DraftKings when the prediction was made, the mean of up to ten books from that
morning's snapshot, and DraftKings at the close.

NBA and college production have no win probability. For log loss and Brier only,
their score is read through a curve fitted on earlier seasons. It is this
experiment's reading of the score and the site does not show it.

## What is written down, and when

- **Morning**, about 8 AM Eastern: the primary record. **Late**, about 4:30 PM
  Eastern: a second record, to see what later news is worth. They are reported
  apart. A late job still counts as morning until 16:30 UTC and as late from
  21:00 to 23:30 UTC; outside those windows nothing is predicted. Every row
  carries its own time.
- Every game on that Eastern date that has not started, picked or not, priced
  or not. A game that had already started is counted as missed.
- Once per game and slot, never edited. Results and closing prices go in other
  files.
- A missing injury report is stored as unknown (null), never as "nobody hurt".
- Rows marked `pilot` are trials and are never counted.

## What is measured

1. **Picking winners**: share right, log loss, Brier, and stated against won by
   band, on games every compared forecaster covered. Ties are left out.
2. **Choosing games**: seven rules (`capture.STRATEGIES`), each at the top 10%,
   30% and 50%, using cut-offs frozen from earlier seasons, so a rule never
   sees the day's other games. The 30% cut is primary, and is also run at
   prices no shorter than -300 and -150.
3. **Betting**: flat one unit at the price seen when the prediction was made.
   Return, average price, the market's own chance for the same picks, and how
   far the closing price moved toward the pick.

Accuracy is always printed beside the price. Choosing shorter favourites raises
the share right without adding skill, so the number to read is accuracy minus
"priced at".

Ranges are 95% bootstrap ranges over game days (2,000 resamples, seed 17).

## When it is read

- **Weekly**: a progress report. It says how many games are in and prints the
  tables. It is not a test, and nothing is promoted or dropped because of it.
- **Once per sport**, when the primary comparison reaches its planned number:

| Sport | Games | Roughly |
| --- | --- | --- |
| NFL | 1,070 | four seasons |
| NBA | 1,535 | a season and a half |
| College | 1,090 | a season and a half |

Those give an 80% chance of seeing the log-loss gap the back-test measured, if
the gap is real. If it is smaller than that, the test will probably miss it.

## What a challenger must do to be proposed

The primary challenger is the ensemble in each sport. All of these, on the
morning record:

1. Log loss below production's, with the whole 95% range below zero.
2. Accuracy no more than one point below production's.
3. No stated-chance band with 100 or more games misses by more than 2.6
   standard errors. (A fixed "within four points" would fail a perfect
   forecaster often: chance alone moves a 100-game band by 4 or 5 points.)
4. The log-loss gap has the same sign in both halves of the sample.
5. At least 95% of games covered, and no unexplained change of version.

Passing earns a proposal, not a release. The owner approves any change to the
site. The other challengers are secondary: one that beats the ensemble is a
hypothesis for the next experiment.

## What a betting claim must do

Separate from the above, and harder. For the rule named, at the 30% cut:

1. At least 300 settled bets.
2. The whole 95% range of the return above zero.
3. The closing price moved toward the picks, whole range above zero.

There are 21 rule-and-coverage pairs per sport. Even if every true return were
zero, each would clear its range by luck about one time in forty, so a single
winner is a hypothesis until it repeats on new games.

**Expect this to stay unproven for a long time.** At an average price of -250 a
true 3% edge needs about 3,500 bets to show, and a true 10% edge about 320.
Closing-price movement answers sooner, a few hundred bets, which is why it is
tracked.

## Known weaknesses

- The ensemble recipe was chosen after this season's games had been looked at.
  Its weights were not fitted on them, but the choice was not blind. Only games
  from the first counted morning on are a clean test.
- College Signal Score weights were fitted on 2023-25, so its frozen cut-offs
  come from seasons it had already seen.
- NBA challengers know who missed the last game, not who is out tonight.
  Tonight's list is logged beside each prediction and does not move it.
- The mean across books is a snapshot from about 5 AM Eastern, older than the
  DraftKings price beside it.
- Bowl games turn on opt-outs, and no free source holds them.
- A season boundary needs new ratings. They are refitted by the same recipe as
  `v2` and the report refuses to pool them silently.

## Added on 2026-12-22, before the first counted prediction

Nothing above this line was changed, and nothing below it can promote, demote or
select anything.

- **The live site is logged beside the frozen one.** "Production" in the tables
  above is a frozen copy, but the real site refits its NFL weights every week and
  keeps doing so. Each row's `live` block holds what the public page said at that
  moment: its chance, score and pick, when the page was built, the date its
  weights were fitted, and the fingerprints of its settings. The report compares
  the challenger and the frozen copy with it on the same games. It is secondary
  and descriptive: the five conditions still read the frozen copy, because a
  benchmark that changes weekly cannot be tested once at a planned number. If a
  challenger passes against the frozen copy and trails the live site, it is not
  ready to be proposed, and the proposal must say so.
- **A game the site holds back is held out here too**, with the site's reason: an
  injury report, roster or statistics file that is missing, stops short or is
  overdue. It is still predicted and logged.
- **The reviewer** (`experiment/review.py`) writes its objections beside the
  predictions. It cannot change a row, a pick or the site.

## Added on 2026-12-22, after 6 counted predictions and before any result

Nothing above this line was changed. This says how two lines above work across
seasons, because the code did not do what they say.

- **"No unexplained change of version"** (condition 5) was coded as "one version".
  The plan expects two to four seasons a verdict and new ratings each season, so
  no challenger could ever have passed. Now a version is explained when it is on
  the approved list for its season (`experiment/versions.json`), and nothing else
  is.
- **"Refitted by the same recipe as `v2`"** means the ratings, and only them:
  what last season's games say about each club and player, the league's average
  and its home edge. `experiment/refresh.py` is that recipe, reading finished
  games only. The models' weights, trees and inputs, the penalties, the carry
  shares, the cut-offs, the calibration, the site's settings and the frozen NFL
  win model stay as they were on 2026-12-22 for the whole experiment. The model
  judged at the end is the one that started.
- **An unapproved change suspends the verdict.** Different numbers, settings or
  code in any row, or a change to the code that judges: nothing is read until
  the owner has looked. The owner then approves it (the numbers were the same),
  sets that fingerprint aside whole (its games count as not covered), or starts a
  new experiment (the method changed). Never game by game.
- **A season with no approved version is not predicted.**
- **Results are asked about for a week after the game**, and a correction is a
  new row. A verdict waits that week. One already on file never changes: a later
  correction marks it for a look.
- **Each season is shown beside the combined result.** The five conditions still
  read the combined one, at the planned numbers above.
