# College preseason ratings: result

2026-12-28. Plan filed first at commit f9890acf85a7cb5429b58840217c6141e44af4d4, then one scoring run. Exploratory: these seasons have been studied before.

## Conclusion

**No candidate survives. I recommend stopping with these inputs and changing nothing.**

Recruiting does help the simple results-only rating early in the season: it closes about 28% of the gap to the closing price. But our strongest college model already has most of that improvement. Against it the best candidate closes 12.6%, half of the 25% the plan required, and the range includes zero.

## The main numbers: weeks 1 to 4, log loss on actual results, 748 games

| | Log loss | Winners right | Gap recovered vs results-only | Gap recovered vs strongest model | Verdict |
| --- | --- | --- | --- | --- | --- |
| Results-only rating (B1) | 0.5317 | 71.5% | | | |
| Strongest price-blind model (B2) | 0.5211 | 73.3% | | | |
| Control: last season only (K) | 0.5304 | 72.2% | 2.4% | -20.3% | |
| C1: three seasons, recruiting, draft losses | 0.5157 | 73.8% | **28.5%** | 11.8% | Improves the simple rating only |
| C2: C1 plus August polls | 0.5159 | 74.3% | **28.1%** | 11.3% | Improves the simple rating only |
| C3: strongest model blended with C2 | 0.5153 | 74.6% | **29.1%** | 12.6% | Improves the simple rating only |
| Closing price | 0.4753 | 76.3% | | | |

## The rules, one by one

| Rule | C1 vs B1 | C2 vs B1 | C3 vs B1 | C1 vs B2 | C2 vs B2 | C3 vs B2 |
| --- | --- | --- | --- | --- | --- | --- |
| 1. At least 25% recovered | 28.5% | 28.1% | 29.1% | **11.8% fail** | **11.3% fail** | **12.6% fail** |
| 2. Better in 3 of 4 seasons | 3 | 3 | 3 | 3 | 3 | 3 |
| 3. At least 25% without 2026 | 26.9% | 26.6% | 25.04% | **14.4% fail** | **14.0% fail** | **12.2% fail** |
| 4. After week 4, at most 0.0010 worse | -0.0011 | -0.0018 | -0.0040 | **+0.0028 fail** | **+0.0021 fail** | -0.0001 |

C3 clears rule 3 against B1 by a hair.

## Uncertainty

Change in log loss, weeks 1 to 4 (negative is better), wider of two bootstraps:

| | Change | 95% range | 98.3% range | Without 2026 |
| --- | --- | --- | --- | --- |
| C1 vs B1 | -0.0161 | -0.0344 to +0.0023 | -0.0388 to +0.0069 | -0.0115 (-0.0331 to +0.0098) |
| C2 vs B1 | -0.0158 | -0.0340 to +0.0030 | -0.0388 to +0.0080 | -0.0114 (-0.0336 to +0.0114) |
| C3 vs B1 | -0.0164 | -0.0315 to -0.0006 | -0.0349 to +0.0028 | -0.0107 (-0.0287 to +0.0075) |
| C1 vs B2 | -0.0054 | -0.0237 to +0.0141 | -0.0279 to +0.0182 | -0.0053 (-0.0269 to +0.0173) |
| C2 vs B2 | -0.0052 | -0.0240 to +0.0147 | -0.0287 to +0.0201 | -0.0051 (-0.0278 to +0.0191) |
| C3 vs B2 | -0.0058 | -0.0195 to +0.0096 | -0.0227 to +0.0134 | -0.0044 (-0.0203 to +0.0132) |

By season against B2, C3 was better in 2023 (-0.0087), 2024 (-0.0112) and 2026 (-0.0093), and worse in 2025 (+0.0073). **All three candidates were worse in 2025 against both baselines.** The gain does not come only from 2026, but no result here is settled. If C3's true edge over B2 is the 0.0058 seen, a 95% range clear of zero needs roughly 25 seasons of weeks 1 to 4 (my estimate from the width above).

## Did early gains cost later weeks?

- Against the simple rating: no. All three are slightly better after week 4, ranges include zero.
- Against the strongest model: C1 and C2 lose a little after week 10 (+0.0061 and +0.0053), so they fail rule 4. C3 does not (-0.0001 after week 4).
- C1 and C2 are also worse than both baselines in bowls (144 games, +0.0039 to +0.0080). Too few games to read much into.

## What the pieces say (diagnostics, not part of the verdict)

- **Recruiting is the active ingredient.** Last season plus recruiting alone recovers 27.6% against B1. Removing recruiting from C2 halves the gain to 13.5%.
- **August polls add nothing** once recruiting is in.
- **It is the facts, not the method.** The same machinery with last season only recovers 2.4%.
- **A much simpler model ties our strongest one.** C1 uses scores, recruiting and the draft. Over all 3,091 games it scores 0.5540 against 0.5532 for the play-by-play ensemble: difference +0.0008 (-0.0066 to +0.0083).
- Scored against the closing price, C3 beats B2 by 0.0057 (0.0023 to 0.0095) in weeks 1 to 4. That hints that a small real gain exists. By the plan it cannot rescue a candidate, and even there it recovers 17.3%, under 25%.
- 2019 to 2022, no prices: C1 and C2 mixed (worse in 2019 and 2020, better in 2021 and 2022). C3, 2021 and 2022 only, better by 0.0074 (standard error 0.0041).

## What was excluded, and why it matters

Returning production and transfers were the inputs I expected most from. **The free files are not a true August picture.** They come from roster files edited during the season: early-season regulars who later vanished are missing about 29% of the time in 2024 and 2025, against 6 to 7% for players who stayed. Using them would let the model see departures before they happened. So this study says nothing about whether *properly dated* returning production would help.

My earlier assessment expected this data to be usable. That was wrong for the free files.

## Limits

- **All the gain rests on recruiting ratings, the one admitted input without a dated copy.** Only classes a year or more old were used and spot checks look right, but later re-rating cannot be ruled out. It would inflate the gain, so it does not threaten a negative verdict.
- About 4% of drafted value belongs to clubs outside FBS or not matched.
- Recruits who later transferred still count for their first club.
- B2's recipe was chosen in earlier research that had seen 2018 to 2026, which may flatter B2. B1's settings used 2016 to 2018 only.
- The baselines' week 1 to 4 numbers and the price gap were known before the plan. The candidates' were not.

## Tests

- B1 reproduces the earlier study: 748 and 3,091 games, 0.5317 and 0.5587.
- B2 rebuilt: 784 of 784 filed 2026 forecasts matched to a game, average difference 0.4 points, correlation 0.999. Not identical: the source files have been updated since, my guess at the cause.
- Shuffled inputs (before the plan): C1 and C2 much worse than B1, as they should be. After that run one input was repaired before the plan was filed: Hawaii had no club id in the recruiting file.
- The headline losses, season counts and shares were recalculated separately from the saved forecasts and agree (`evidence/exact_check.txt`).
- No production code changed, so no repository tests were run.

## Recommendation

1. **Close this study. Do not build a college preseason rating now.**
2. Go to the NFL investigation next, with the two corrections already agreed. Its first look (-0.0083, range -0.0139 to -0.0029) is stronger than anything here, though it had those two faults and must be redone first.
3. Optional and small: save a dated copy of rosters and returning production each August, starting in 2027. Only that makes a fair test of that input possible for free. Needs Ryan's approval.

**Strongest objection:** the blend beat our best model in 3 of 4 seasons, did no harm later, and scored better against the closing price. Stopping may leave a small real gain unused. My answer: the most likely size is about 0.006 in a quarter of the season, it cannot be confirmed for decades on results, and the college site shows no model chance today that it would improve.
