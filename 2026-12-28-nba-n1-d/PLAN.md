# NBA N1 minus D beside the closing price: plan

Filed December 28, 2026, before any test below was run. Already known: the lead itself (+0.33 [+0.16, +0.51], 6,755 games, 2020-21 to 2025-26),
everything in `2026-12-28-modeling-strategy`, and how many books ESPN's free feed holds per season (looked at to plan section B).

**Question.** Logistic model of the home win on the no-vig closing price plus `logit(N1) - logit(D)`. Is the positive weight leakage, selection,
an artifact of method, or information? N1 = club ratings + player values. D = the same club ratings + an older absence adjustment. Both use the same expected minutes and injury reports.

**Boundaries.** Finished regular seasons to 2025-26 only. No 2026-27 game, no play-in or playoff game, no forward-test record, no change to a
registered study, no new model. Nothing here is a clean test of the lead except section C3.

## A. Leakage
- A1. Rebuild end to end with every file cut at a date and that day's results and box scores replaced by noise, for 12 dates (seed 17, two a season). Every N1 and D input for that date must be unchanged.
- A2. Names on injury reports were matched with whole-season rosters. Match again with earlier games only and refit.
- A3. A contrast with no injury report at all: N6 minus C.
- A4. Player values 1, 2, 4 and 8 weeks old, and frozen at the end of last season. Positive control: values one week in the FUTURE. A leak should show as a jump, and fade fast with age.
- Leakage is called if A1 fails, or if A2, A3 or the 4-week-old values cut the weight by more than half.

## B. The market baseline
- B1. Other closes: margin removed by the power method; each recorded book group; the spread; all of them combined; free shape (cubic in log odds); season intercepts and slopes.
- B2. Does the weight sit where the recorded close looks stale (books far apart, or price unlike the spread)?
- Artifact is called if a fair alternative cuts the weight below +0.15 or its 95% range includes zero in most of them.

## C. Selection
- C1. Simulate winners from the close alone, 2,000 times, and refit the 12 looks taken; also a wider family of every pair of non-leaking forecasts. How often does the best |z| reach the one seen?
- C2. **Margin given the winner.** The lead was picked on who won. If the close misses something real, the size of the win must show it too, among games with the same winner and price. This part of the outcome played no role in finding the lead.
- C3. **Replication on seasons never set beside a price here:** 2016-17 to 2019-20. From December 20, 2018 with injury reports (N1 minus D); before, the no-report versions (N6 minus C). Model weights fitted on 2020-21 to 2025-26 only, so no scored game feeds its own weights. One pooled weight, 95% range by game day. Caveat: the player values' two settings were chosen on margins of 2017-18 to 2019-20 (not beside a price).
  Expected if the lead is true at full size: about z 3. At half size: about z 1.5, so a miss there is not a disproof.
  Supporting: the margin version of the same fit.

## D. If anything is left
- D1. Which ingredient carries it (player level, absence value, club ratings), in which part of the season, and whether a few team-seasons make it. Range by team-season as well as by day.
- D2. What it is worth: walk-forward gain over the close, and hypothetical bets at the recorded closing price. Hypothetical only.

## Decision rule
- **Pursue** (design a prospective test): no leak, weight survives B, C2 one-sided p < 0.05, **and** C3 weight above zero with one-sided p < 0.05.
- **Park** (no work, keep the note): no leak, survives B, C3 positive but not settled.
- **Drop**: a leak or artifact is found, or the C3 weight is zero or negative.
- Everything run is reported, including looks added later, which will be marked.
