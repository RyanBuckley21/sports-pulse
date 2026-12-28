# College preseason ratings: the plan, filed before any candidate was scored

Written 2026-12-28. At this commit no candidate has been fitted on its real inputs. The scoring script has run only on the baselines (`evidence/baselines_before_scoring.txt`) and once with the inputs shuffled between clubs, to test the code. Football from 2023 to 2026 has been looked at many times in this project, so everything here is **exploratory**, not an untouched test.

## Question

Do facts known before the season's first kickoff make college predictions in weeks 1 to 4 better, measured on who won?

## Which inputs are allowed

An input is in only if it can be shown to have been fixed before the season.

| Input | Decision | Why |
| --- | --- | --- |
| Clubs' results in earlier seasons | **In** | Finished games |
| NFL draft picks taken from each club that April | **In** | Dated public event, four months before kickoff |
| Recruiting classes, **S-4 to S-1 only** | **In, with a caveat** | The newest class used signed over a year before the season. There is no dated copy of the ratings, so "never re-rated later" is supported by spot checks (future stars keep modest marks: Purdy 85.9, Zach Wilson 85.4), not proven. The current year's class is left out |
| AP and coaches polls, first ballot | **In** | Published in August. The file's 2024 ballot (Georgia 46 first-place votes and 1,532 points, Ohio State 1,490) equals the AP poll reported on August 12, 2024 |
| Returning production and transfer portal files | **Out** | Built from a roster that was edited during the season, see below |
| CFBD's own returning production and talent | **Out** | Needs a key this session does not have, and the site shows no dated copies |
| Preseason FPI, SP+ and recruiting projections | **Out** | May use betting lines, or are overwritten later |
| Coaching changes | **Out** | No free dated source found |

**The roster file leaks.** Players used at least 15 times in weeks 1 to 3 who then disappeared by week 9 are missing from that season's roster file far more often than players who stayed: 29% against 6% in 2024, 29% against 7% in 2025, 18% against 7% in 2026 (`evidence/roster_leak_check.txt`). They were on the team in August. So the file knows about departures that had not happened yet. This removes the input I expected to matter most.

## Baselines

- **B1, results only.** Last season's final rating times 0.85, updated each week. Settings were chosen on 2016 to 2018 and are unchanged.
- **B2, the strongest price-blind college model we have:** the forward test's ensemble, rebuilt walk-forward for 2018 to 2026 with the frozen research recipe. Against the 784 forecasts filed for 2026 the average difference is 0.4 points and the correlation 0.999.
- **K, a control, not a candidate.** The candidates' machinery with last season's rating as its only input. It shows how much of a gain comes from the method and not from the new facts.

## Candidates, three and no more

- **C1.** Preseason rating from the last three seasons' final ratings, recruiting and draft losses.
- **C2.** C1 plus the August polls.
- **C3.** B2 blended with C2 in log odds, with C2 allowed a different weight in the first five weeks.

The preseason rating is a ridge regression of game margins on the inputs. For each scored season, everything is fitted on earlier seasons only: coefficients, **scaling**, the prior's weight and the final chance. **Training uses every FBS game, priced or not.** No price enters any model. These repair, for this study, the two faults found in the NFL check.

## Scoring

- Games: FBS against FBS, 2023 to 2026 through December 21, 2026, with a closing price (needed only to measure the gap). Weeks 1 to 4 of the regular season: 748 games (216, 160, 170, 202).
- **Primary measure: log loss on actual results, weeks 1 to 4, pooled.**
- **Share of the gap recovered** = (baseline loss minus candidate loss) / (baseline loss minus closing-price loss), each averaged over the same 748 games.

| | Baseline | Close | Gap | 25% means at least |
| --- | --- | --- | --- | --- |
| Against B1 | 0.5317 | 0.4753 | 0.0564 | 0.0141 better |
| Against B2 | 0.5211 | 0.4753 | 0.0458 | 0.0115 better |

A candidate **survives** only if all of this holds, against B1 **and** against B2:

1. It recovers at least 25% of the gap.
2. Its log loss in weeks 1 to 4 is lower in at least **3 of the 4 seasons**, each season counted once.
3. Leaving out 2026, it still recovers at least 25%.
4. After week 4 (weeks 5 and on, and bowls, 2,343 games) its loss is no more than 0.0010 worse.

Meeting all four against B1 only is reported as "improves the simple rating, not our best model". It is not a pass. A candidate that passes but whose 98.3% interval (95% corrected for three candidates) includes zero is called "passes, not settled". A close miss is a miss. If none survives, the recommendation is to stop with these inputs.

**Uncertainty.** 4,000 resamples, two ways: by season-week, and by club-season. The wider one is reported.

**Diagnostics that cannot change the verdict:** scoring against the closing price, 2019 to 2022 weeks 1 to 4 without prices, accuracy, Brier, calibration slope, and three versions of C2 with inputs removed.

One scoring run. Any later change is listed in the report as a change.
