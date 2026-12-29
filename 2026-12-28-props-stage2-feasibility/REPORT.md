# Can the over be confirmed often enough for stage 2?

December 28, 2026. Follows `6685a91`. Prototype and count only, on the same 16 non-reserved games of 2025-26, opening information only. No stage 2 game, result or projection. No registered file touched, nothing registered or run.

## Conclusion: not well enough. I recommend closing stage 2

The method works where it applies, but it confirms only **60%** of target player-markets (196 of 325).

- **Coverage would probably miss the registered 85% bar.** Rough estimate: about 81%, with roughly a one-in-three chance of reaching 85%.
- **It would test a different population.** The confirmed pairs are more evenly priced, and lean toward threes and away from assists. Stage 1 bet on all pairs, so the result would not answer the registered question.

This is a limit of the feed, not a statistical miss. Stage 1 stands as published.

## The four corrections

| Finding | Correction | Effect |
| --- | --- | --- |
| Started from milestones | Starts from every target player-market | 12 pairs without a milestone now appear |
| Missing prices could match | Both rows and the milestone need complete, finite, possible prices, decimal and American | None missing in these games |
| Conflicting milestones used the first | Rejected and counted | None in these games |
| Rounded to three decimals | Compared unrounded | **181,330 of 181,330 exactly equal**, largest difference 0, American too ([output](evidence/fieldsame_exact.txt)) |

All four were real faults. None changed a target match here. The earlier 277 to 0 included 81 pairs in points, which is not a target market. **For the target markets it is 196 to 0.**

## Opening evidence

[Output](evidence/feasibility.txt). 11 of the 16 games had target lines; the other 5 had 1 to 6 rows in all.

| | Rebounds | Assists | Threes | All |
| --- | ---: | ---: | ---: | ---: |
| **All target player-markets** | 135 | 88 | 102 | **325** |
| **Confirmed, first row is the over** | 78 | 41 | 77 | **196** |
| Confirmed, second row is the over | 0 | 0 | 0 | **0** |
| No milestone at this threshold | 35 | 27 | 15 | 77 |
| Milestone equals neither row | 16 | 15 | 9 | 40 |
| No milestone at all | 6 | 5 | 1 | 12 |
| Rows priced alike, conflicting milestones, missing prices, not two rows, two lines | 0 | 0 | 0 | 0 |
| **Confirmed share** | 58% | 47% | 75% | **60%** |

## Coverage

| | Games |
| --- | ---: |
| With target lines | 11 of 16 |
| With at least 10 target player-markets | 11 |
| **With at least 10 confirmed**, before any history or price filter | **9** |

Confirmed in each game with lines: 0, 9, 16, 17, 20, 21, 21, 21, 23, 24, 24.

**This is not registered coverage.** That counts games with 10 player-markets left *after* the player-history and price filters, out of all eligible games on the schedule. In stage 1's October to December games those filters kept 92%. Applying that game by game leaves about 81% of games with lines at 10 or more. Redrawing the 11 games gives 55% to 100%, and 36% of draws reach 85% ([output](evidence/retention.txt)). It is a rough figure from 11 games of another season, and it assumes every stage 2 game has lines. The published coverage run found lines in all 95 games it sampled.

Bets would be near 1,190 against a floor of 1,000, so that limit is close too.

## Is it the same population?

Openings only, all complete pairs. Medians:

| | Gap between the two sides, confirmed | Not confirmed | Line, confirmed | Not confirmed |
| --- | ---: | ---: | ---: | ---: |
| Rebounds | 8.1 points | 11.3 | 4.5 | 4.5 |
| Assists | 7.1 | 16.3 | 4.5 | 2.5 |
| Threes | 12.4 | 24.8 | 1.5 | 1.5 |

The gap is the difference between the two sides' price-implied chances. **Lopsided pairs drop out most**, and in assists so do low lines. The likely reason is that DraftKings sets one milestone for each player, often at another threshold. The sportsbook's margin is about 7% in both groups. Whether the model would do better or worse on the pairs left is unknown, and looking would use results.

## Repeat safeguards and amendments, if stage 2 were ever reopened

Proposed for review. None is written into a registered file.

1. **Side.** A pair counts only if exactly one opening row equals the named bet, by the rules in [`sides.py`](scripts/sides.py). Order is never used.
2. **Stop on conflict.** Count second-row matches and conflicting milestones. They are kept out, and a limit is fixed before collection.
3. **Two rows are necessary, never sufficient.** One, three or more rows, two lines, a missing price or two rows priced alike are kept out and counted by reason.
4. **Repeats.** In the target markets, any two rows the same in substance keep that player-market out. Elsewhere they are counted. Across pages, compare the whole answer at two page sizes and stop if they differ, instead of stopping on any repeat. The zero-repeat condition would then cover target rows only.
5. **The second row as the under stays an inference.** Two different opening prices at one line cannot both be the over's opening. No field confirms the under.
6. **Reader.** Line from `open.target.value`, price from `odds.decimal.open`. This replaces a frozen file, so it needs a new registration.
7. **Population.** The registration would have to say that it tests confirmed pairs only, and report their share by market. Stage 1 could not be pooled as it stands, since its bets were not restricted that way.
8. **Coverage bar.** Keep 85%. Lowering it after seeing these counts would be fitting the rule to the feed.

**The alternative I do not recommend:** in a game where many pairs confirm one order and none reverses it, apply that order to the rest. It would keep most of the population, and 196 to 0 makes it plausible. But it assumes an order for exactly the pairs that could not be checked.

## Tests, made-up rows

[32 of 32](evidence/test_sides.txt): missing, empty, infinite and impossible prices; conflicting milestones in both orders; reversed rows; missing milestones; other thresholds, players and statistics; equal prices; rounding; and a latest price that says the opposite.

## Recommendation

**Close stage 2 as not testable on this feed without changing the question.** Keep stage 1 as published, and park historical prop modeling with no rescue experiments.

Strongest objection: 196 to 0 is strong evidence that the order is consistent, so closing gives up a test that might be sound. I still recommend it: it needs an assumption that cannot be checked where it matters, a third registration, and a pass would authorize only a proposal.
