# Where our predictions can still improve: NFL, NBA and college football

December 28, 2026. Strategic assessment. **All new numbers are retrospective forecast accuracy on seasons examined before, so they are
exploratory.** No production file, registered study or forward-test prediction was changed or used. No NBA forecast was made for a
protected game. Log loss: lower is better. "Gap" means how much worse than the closing price.

## Answer

**No, the opportunities are not exhausted. They are in football, and mostly early in the season.** NBA team and player modeling is close to
its limit for now. We have been polishing the league where our best model is nearest the price, and have left the largest gaps alone.

Three assumptions did not hold up:

1. **"Improvements are too small to prove."** True if graded on wins and losses. Graded against the closing price, the same NBA comparisons had 19 to
   45 times less noise (variance). That is a good screen for catching up with the market, and blind to anything the market lacks.
2. **"Nothing we have adds to the close."** Not settled for the NBA player model. See the lead below.
3. **"Our models are as good as free data allows."** Not in the NFL. A standard opponent-adjusted rating beats what the site uses now.

## Where each league stands

| | Our best price-blind model | Winners right | Closing favorite right | Gap |
| --- | --- | --- | --- | --- |
| NBA, 6,755 games, 2020-21 to 2025-26 | Player model N1 (research only) | 67.4% | 68.4% | +0.0095 |
| NFL, 2,884 games, 2015-2025 | Win Model on the site | 63.0% | 66.3% | +0.0308 [+0.0229, +0.0387] |
| College, 769 games, 2026 | Frozen ensemble (forward test's recipe, games before the test began) | 71.0% | 74.0% | +0.0312 [+0.0173, +0.0477] |

The favorite is already about as accurate as these games allow: if NFL closing prices are right, the best possible is about 66%. **Winners already shows
the market's chance, so better models would mainly improve our own opinion, early-season calls and the chance of finding an edge. They would not lift the
displayed winners much.**

## Where the gap is

Results-only rating for college (3,091 games, 2023-2026), Win Model for the NFL. "Market-scored" assumes the close is right.

| Part of season | College, on results | College, market-scored | NFL, on results | NFL, market-scored |
| --- | --- | --- | --- | --- |
| Weeks 1-4 | **+0.0564** [+0.0351, +0.0776] | **+0.0421** | **+0.0447** [+0.0273, +0.0632] | **+0.0338** |
| Weeks 5-9 | +0.0206 | +0.0197 | +0.0111 | +0.0147 |
| Weeks 10+ | +0.0071 [-0.0020, +0.0151] | +0.0116 | +0.0348 | +0.0254 |
| Bowls | +0.0324 (144 games) | +0.0479 | | |

- **College weeks 1 to 4 are 24% of games and about 43% of the market-scored gap.** It repeats in all four seasons (0.034, 0.045, 0.047, 0.045). The richer
  ensemble has the same hole in 2026 (0.036 against 0.014 later). No college model here reads recruiting, transfers or returning production, beyond whether the passer is back. They carry
  last season's rating forward. That missing information is the likely cause, not a proven one.
- **NFL games with a starting quarterback out are 15% of games and 20% to 31% of the gap.** The site's model treats every backup alike.

## The NFL test I ran

| Change to the Win Model, 2015-2025, same 2,884 games | Log loss | Against the Win Model | Winners |
| --- | --- | --- | --- |
| Win Model now | 0.6432 | | 63.0% |
| + opponent-adjusted rating from results (price-blind) | 0.6349 | **-0.0083 [-0.0139, -0.0029]** | 64.1% |
| + the same rating learned from past closing spreads | 0.6291 | -0.0141 [-0.0202, -0.0079] | 64.3% |

The price-blind version closes about 27% of the gap. The control was added after a first look at the others. The forward test
already holds similar models, so this supports a known direction. Learning from past spreads barely wins once market-scored (-0.0076 against -0.0071), so
I would not pursue it.

## The NBA lead, and why not to trust it yet

N1 beat the earlier injury-adjusted team model (D) by 0.0077 on results but only 0.0009 market-scored. So most of its gain went somewhere the closing price did
not. Put beside the close, the difference between the two models has weight **+0.33 [+0.16, +0.51]**, positive in 6 of 6 seasons.

Reasons for doubt: I found it after the fact among 12 looks; walk-forward it improved the close by only 0.0009 [-0.0024, +0.0007]; and a model that leaks
(the archived one told who really played) shows the same pattern. It could be luck, a leak, or a market that underweights line-up quality.
Four earlier positives here vanished when checked. A leak check can use finished seasons. Any test on new games must wait for the May 2027 reading and its own plan, and
needs about 3,700 games even at this strength.

## What is settled, open and overlooked

| Ruled out convincingly | Still open | Overlooked |
| --- | --- | --- |
| Betting where our NFL model disagrees with the close | Whether the NBA ensemble adds to a morning price (registered, about 2028) | Preseason information in college |
| Simple moneyline rules: favorites, home underdogs, following moves | The NBA lead above | Backup quarterback quality on the site |
| More tuning of existing inputs; bigger NBA ensembles | NFL non-quarterback injuries by player quality, not snap share | Grading against the close as a research screen |
| Less NBA player shrinkage; roster fixes as an accuracy project | Shooting luck removed from NBA values | Player props, spreads and totals: no price record, or never tested as bets |

"Ruled out" covers moneylines near the close. Totals and props have not been tested here.

## Winners and profit are different problems

- **Winners:** the price is the best free predictor. Catching up is worthwhile and measurable. Passing it by more than a fraction of a point is unlikely.
- **Profit:** needs information the price lacks *and* a price that beats a margin of about 4%. Closing most of the gap still earns nothing. College openings
  were only 0.0054 worse than the close [+0.0004, +0.0109], and our models trail the openings too.
- **Time to an answer:** a true 2% return takes about 19,600 near-even bets to prove from results, and roughly 100 if judged by movement to the close
  (more once games on one day are treated as related). Any future betting idea should be judged that way first.
- Today the only positive arithmetic is a large boost at fair prices. That is a promotion, not a forecasting edge.

## Ranking

| | Opportunity | Winners | Profit | Evidence | Work and data | Answer in |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | **College preseason ratings**: returning production, transfers, recruiting, coach changes | High in weeks 1-4 | Low, but the most plausible football one | Gap is large and stable; cause likely | Free key already in use; a few calls a season, to be verified | About a week retrospectively; live August 2027 |
| 2 | **NFL Win Model upgrade**: opponent-adjusted rating, then backup quality | Medium, all season | Very low | Measured above | Free files on hand | Days; live September 2027 |
| 3 | **NBA lead: leak check only** | None | Unknown, the only sign of one | Suggestive, after the fact | On hand | Days for the check; years to confirm |
| 4 | **NFL injuries by player quality** | Low to medium | Low | NBA precedent only; snap-share version already in the ensemble | Free snaps, charting, depth charts | Weeks |
| 5 | **Props and totals: is there a free price source?** | None | Unknown; plausibly softer, with low limits | No data here | One feasibility look | A day to rule in or out |
| 6 | **Bowl opt-outs** | Medium on about 45 games a year | Low | Gap large, sample tiny | No structured free source | Poor |

Not recommended: more NBA player-value or minutes work, deep learning on the same inputs, public-rating mashups, or another forward test of current models.

## What I would do first

**College preseason ratings.** One bounded retrospective study: does adding preseason roster information shrink the weeks 1-4 gap?
- Baseline: the same rating with last season carried forward. At most three candidates, plan filed first.
- Screen on the market score, then confirm on results. Weights are fitted on results only, so the model stays price-blind.
- **Abandon it if** it does not recover at least a quarter of the weeks 1-4 gap, in at least three of four seasons.
- Every input must be what was known in August. Ratings that providers later overwrite are the main trap.

**Strongest objection:** this may only catch up with what sportsbooks already know, for one month a year, and the displayed winner is the market's anyway.
If the goal were profit alone, I would do 3 and 5 first.

## Not verified

- College Football Data's free tier for returning production, transfers and recruiting, and how far back each goes: its site is blocked from here.
- Published claims are weak: one study of first games (AP top 10 overvalued) and ESPN's own 58% against the spread over five weeks of one season.
- 2026's weeks 1-4 favorites won more than priced (82.7% against 76.0%), so that season's results-based gap is inflated. The market-scored one is not.
- College prices: the last pre-game price on file, some not a true close. Market scoring assumes that price is right.
- The NBA archive's forecasts were not rebuilt here. ChatGPT reproduced N1 on December 27.
