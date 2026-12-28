Sizing diagnostics, written before any number. Exploratory; seasons already examined; nothing is tuned on scored seasons.
Cut-off: completed games to 2025 season (NFL), 2023-2026 to Dec 21 2026 (college). No forward-test row, no weight of any frozen ensemble.
Q1 NFL. How much of the gap between our win model and the closing price disappears if team ratings are learned from PAST closing
   spreads instead of past results? This week's line is never used. Settings (half-life, prior-season carry, ridge) chosen on
   2010-2014 by squared error to that week's closing spread. Scored 2015-2025 regular season, walk-forward logistic.
   Arms: A production win model. B market-taught rating + home. C = A's inputs + B. Reference: closing price.
   Baseline for B and C is A, same games. Paired range over season-weeks.
Q2 College. In which part of the season is a results-only rating furthest behind the closing price? Weeks 1-4, 5-9, 10+, bowls.
   Same rating recipe on capped margins, chosen on 2016-2018. Scored on priced FBS games 2023-2026.
   Also the same market-taught rating (from past moneylines), as in Q1.
Q3 Arithmetic: games needed to see an effect with results against with line movement.
Q4 (added after Q1-Q3). How much less noisy is grading a forecast against the closing price than against results?
   Market score = expected log loss if the no-vig close were the true chance. Compare standard errors of the same paired
   model comparisons, both ways. NBA: archived forecasts of finished seasons 2020-21 to 2025-26 only.
Q5 (post hoc, prompted by Q4: N1 beat D by 0.0077 on results but 0.0009 on the market score). Does the part of N1 that differs
   from D explain what the close left over? Logistic on y with the no-vig close; seasons 2020-21 to 2025-26 only; each season;
   walk-forward gain; other archived arms as comparisons, all reported. A yes can mean luck, a leak, or information.
