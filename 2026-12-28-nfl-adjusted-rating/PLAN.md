# NFL opponent-adjusted rating: the plan, filed before scoring

Written 2026-12-28, Eastern. Research only: production, the forward test and every registered study are untouched.

At this commit the corrected version has **not** been scored. The script has run on production alone (`evidence/baseline_before_scoring.txt`) and with the rating and the quarterback values shuffled, to test the code (`evidence/scrambled_inputs_test.txt`).

**What I already know, so nobody mistakes this for a blind test.** The first look (2026-12-28, folder `2026-12-28-modeling-strategy`) had this idea at -0.0083 log loss, range -0.0139 to -0.0029, over 2,884 games of 2015 to 2025, with two faults. The question is whether that survives the repairs. The 2026 season (222 games) was not in that look, though other research has used it.

## The two repairs, and a third point

1. **Scaling.** Means and spreads now come from the training seasons only. The first look used all seasons.
2. **Price filter.** Nothing is dropped from training, from the rating or from choosing its settings because a price is missing.
3. **The exact production model.** The baseline is production's own rows (`nfl_winprob.collect` on `main` at 5dbb7d0) and its walk-forward fit. My copy of the fit agrees with production's code to 2e-16 and reproduces the filed scorecard exactly: 3,107 games, log loss 0.6430119, accuracy 0.6308336.

## Games and timing

All decided regular-season games 2015 to 2026 played before December 22, 2026: 3,107. Each season is predicted by a fit on earlier seasons from 2010 on. Production and the candidate are always compared on the same games.

Everything a forecast uses is from strictly earlier weeks, plus that week's injury report as production reads it. No week in the file overlaps the next. No price enters any model.

## Stage 1: does the improvement survive?

**One candidate, R:** production's model with one more column, the opponent-adjusted rating difference. The rating is a ridge fit of scoring margins on both clubs, recent weeks counting more, starting from a share of last season's rating. Its three settings are picked on 2010 to 2014 only, from the same 36 combinations as in the first look. No other version will be tried.

R **survives** only if all three hold on actual results:

1. Log loss lower than production's, with a 95% range that excludes zero.
2. Lower in at least 8 of the 12 seasons.
3. At least 10% of production's gap to the closing price recovered (gap 0.0307, so at least 0.0031 better).

The range is the wider of two bootstraps (4,000 resamples), by season-week and by club-season. Reported and not decisive: 2026 alone, both models refitted before every week as production does live, accuracy, Brier, calibration, and scoring against the closing price.

If R fails, stage 2 is not run.

## Stage 2, only if R survives

**A. Where it helps.** Ten groups, fixed now: weeks 1-4, 5-9, 10+; a starting quarterback out or not; production's favorite under 60%, 60-70%, 70%+; the third of games with the most unequal schedules so far, and the rest. Ranges are 99.5% (95% corrected for ten looks). A group counts as different only on that evidence. Everything else is description.

**B. What does the work.** Three diagnostics: the same rating without opponent adjustment, without last season, and R with production's own margin and last-season inputs removed. None can be recommended from this study.

**C. Backup quarterback quality.** Two candidates on top of R:

- **Q1** adds the quality of the starter who is out.
- **Q2** adds the quality of the expected backup to Q1.

Quality is earlier EPA per dropback, shrunk toward a fixed level for an unknown man, with settings picked on 2010 to 2014. The expected backup is the man production already projects; when it says "Starter TBD", it is the healthy or inactive quarterback on that week's roster with the most dropbacks for the club this season, then in his career. **Who really played is never used**, except in one version marked HINDSIGHT, a ceiling that nobody could have used.

Primary measure: log loss in games with a starting quarterback out (502 games). Backup quality **adds independent value** only if Q2 beats **both** Q1 and R there, with a 97.5% range (two candidates) that excludes zero, and in the same direction in 2015-2020 and 2021-2026. Otherwise the answer is "not shown".

**Known weakness, stated now:** 502 games can only show a large effect. In the shuffled test the 97.5% range was about 0.016 either side. So "not shown" will not mean "no value".

One scoring run per stage. Any change is listed in the report.

## Limits known in advance

- These seasons have been used many times in this project. The result is exploratory.
- Closing prices are nflverse's moneylines. One game has none.
- EPA values come from today's version of nflverse's model, for production and for the quarterback ratings alike.
- Before 2016 the weekly roster file cannot be trusted, so in training an unnamed backup counts as unknown.
