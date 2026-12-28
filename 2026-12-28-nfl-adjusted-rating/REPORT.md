# NFL opponent-adjusted rating: result

2026-12-28. Plan filed first at 98bf2144c460f49b3ff0d23820c48d44edf16162, then one scoring run per stage. Exploratory: these seasons have been used before.

## Conclusion

1. **The improvement survives both corrections.** Added to the exact production Win Model, the rating lowers log loss by 0.0090 on 3,107 identical games (0.6430 to 0.6341) and recovers 29% of the gap to the closing price. All three rules filed in advance are met, the first one narrowly.
2. **Opponent adjustment is not what helps.** The same rating without it does just as well. What helps is using scores better: counting recent games more, carrying over part of last season and not trusting two or three games too much.
3. **Backup quarterback quality: no added value shown.**
4. It is still not a betting edge. The closing price remains clearly better (0.6125).

## Stage 1: the rules

| Rule, filed before scoring | Result | |
| --- | --- | --- |
| Lower log loss, 95% range excludes zero | -0.0090 [-0.0176, -0.0002] | Pass, barely |
| Better in at least 8 of 12 seasons | 9 of 12 | Pass |
| At least 10% of the gap to the close recovered | 29.2% | Pass |

The range shown is the wider of the two planned. It touches -0.0001 to -0.0004 with other random seeds. The season-week range is firmer, about -0.0146 to -0.0035.

| 3,107 games, 2015 to December 21, 2026 | Log loss | Winners right | Brier | Calibration slope |
| --- | --- | --- | --- | --- |
| Production Win Model | 0.6430 | 63.1% | 0.2258 | 0.94 |
| R, rating added | 0.6341 | 64.2% | 0.2218 | 0.95 |
| Closing price (3,106) | 0.6125 | 66.4% | 0.2123 | 1.05 |

- **Winners right: +1.1 points [-0.95, +3.1]. Not settled.**
- 2026 alone, which my first look had not used: -0.0174 [-0.0563, +0.0168], 222 games. The right direction, far too few games.
- 2015 to 2025: -0.0083 [-0.0173, +0.0004]. The first look also said -0.0083. **The two faults had not produced the gain:** the scaling fault was worth 0.0000, and only one row in 4,384 had no price.
- With both models refitted before every week, as production does live: -0.0089.
- Diagnostic, scored against the closing price: -0.0072 [-0.0095, -0.0051].

By season: 2015 -0.0159, 2016 -0.0018, 2017 -0.0170, 2018 +0.0020, 2019 -0.0126, 2020 +0.0064, 2021 +0.0017, 2022 -0.0179, 2023 -0.0061, 2024 -0.0162, 2025 -0.0131, 2026 -0.0174.

## Stage 2A: where it helps

| Games | Number | Change | 99.5% range |
| --- | --- | --- | --- |
| Weeks 1-4 | 756 | -0.0276 | -0.0649 to +0.0107 |
| Weeks 5-9 | 851 | +0.0017 | -0.0162 to +0.0189 |
| Weeks 10+ | 1,500 | -0.0056 | -0.0214 to +0.0113 |
| Starting quarterback out | 502 | -0.0141 | -0.0539 to +0.0197 |
| Nobody out | 2,605 | -0.0080 | -0.0209 to +0.0064 |
| Production under 60% | 1,325 | -0.0067 | -0.0252 to +0.0110 |
| Production 60-70% | 983 | -0.0110 | -0.0292 to +0.0092 |
| Production 70%+ | 799 | -0.0102 | -0.0437 to +0.0194 |
| Most unequal schedules, week 5+ | 784 | -0.0064 | -0.0275 to +0.0153 |
| Other games, week 5+ | 1,567 | -0.0012 | -0.0154 to +0.0133 |

**No group is settled by itself** at the filed standard. The pattern worth noticing is September: weeks 1 to 4 are 24% of the games and 75% of the gain.

Not in the plan, worked out afterwards: in weeks 1 to 4 production scores 0.6851, close to a coin flip (0.693). R scores 0.6575 and the close 0.6397. From week 5 on R recovers only 11% of the gap.

**A likely reason, read in the code:** production's scoring margin is a plain season average (`fetchers.nfl.build_scoring_margins`). After one game a 30-point win counts as +30 a game, the same weight as after 15 games. The rating pulls a short record toward last season. This explains the pattern; it was not tested on its own.

## Stage 2B: what does the work (diagnostics)

| Version | Change against production | R against it |
| --- | --- | --- |
| R as filed | -0.0090 | |
| Without opponent adjustment | -0.0098 [-0.0187, -0.0013] | +0.0009 [-0.0034, +0.0052] |
| Without last season | -0.0061 [-0.0144, +0.0017] | -0.0029 [-0.0072, +0.0016] |
| R in place of production's margin and last-season inputs | -0.0082 [-0.0167, +0.0002] | -0.0008 [-0.0029, +0.0013] |

The data cannot tell the first and last versions from R. By the plan none of these can be recommended from this study: they were looked at after R passed.

## Stage 2C: backup quarterback quality

502 games with a starting quarterback out:

| | Log loss | Against R, 97.5% range |
| --- | --- | --- |
| Production | 0.6301 | |
| R | 0.6160 | |
| Q1: quality of the starter lost | 0.6173 | +0.0013 [-0.0036, +0.0066] |
| Q2: plus quality of the backup | 0.6307 | +0.0147 [-0.0232, +0.0627] |
| Closing price | 0.5697 | |

- **Q2 against Q1, the direct test of backup quality: +0.0134 [-0.0250, +0.0618].** Worse in both halves (+0.0216 and +0.0081), so it fails the filed rule.
- **Even knowing who really played did not help** (hindsight ceiling, not usable): +0.0039 against Q1. Better guessing of the backup is not the missing piece.
- The expected backup was right 83% of the time when production named him and 79% when taken from the roster.
- The weight given to the backup shrank from 0.20 to 0.03 as data grew, which is how noise behaves. Before 2016 few backups could be named, so early fits rest on little, and that hurts 2015-2020 most.
- **This does not prove backups don't matter.** The range is wide, and past EPA per dropback says little about men who have hardly played. Those 502 games are 16% of the season and 34% of the gap still left after R, so something the market knows about them is still missing.

## Tests

- Production rebuilt from its own code on `main` (5dbb7d0): 3,107 games, 0.6430119 and 0.6308336, identical to the filed scorecard in `data/nfl_winprob.json`. My copy of the fit differs by at most 2e-16.
- Shuffled inputs, before the plan: R +0.0002, no false gain.
- **Leak test:** every score from week 10 of 2022 on replaced with noise. None of the 1,950 forecasts up to and including that week moved.
- Headline numbers recalculated separately from the saved forecasts (`evidence/checks.txt`).
- No production code changed, so no repository tests were run.

## Limits

- The main range clears zero by 0.0002. A slightly different resampling could tip it. The season pattern and the scoring against the close support the gain, but they come from the same games.
- Settings were picked on 2010 to 2014 only, but the idea itself came from looking at 2015 to 2025.
- Regular season only. Nothing here was tested on playoff games.
- Nothing here was compared with the forward test's NFL ensemble, which already has recent-form ratings and quarterback quality. That experiment is running and was not touched.

## Recommendation

1. **Accept R as a real but modest improvement, and approve implementation planning only,** aimed at a switch before the 2027 season. The gain is mostly in September, so there is nothing to win by rushing it into the last weeks and the playoffs.
2. In that plan, call it what it is: a steadier scoring-margin rating, not "opponent-adjusted". R is the only version that passed. If the simpler one is preferred, it should be named in the plan and run beside R in 2027 before it replaces it.
3. **Close backup quarterback quality** in this form.

**Strongest objection:** the gain barely clears its own bar, on seasons used many times, and winners right are not settled. Waiting costs little: run R silently beside production in 2027 and decide after. My answer: a season gives 272 games, which cannot settle a 0.009 difference. The flaw it repairs is plain in the code, and the change stays price-blind and small.
