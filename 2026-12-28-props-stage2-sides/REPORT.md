# Which row is the over? A credible route exists

December 28, 2026. Research only. No reserved stage 2 game was asked for, no credit spent, no result or projection used. Nothing was implemented, registered, collected or graded.

## Conclusion

**The feed names the over itself, one bet away.** Beside each unlabeled "Total Points" pair, DraftKings sends a "Points Milestones" bet that reads "22+". That is the same bet as over 21.5. Where the thresholds match, its price can be compared with the two rows for **exact equality**. Which price is larger plays no part.

In 16 regular-season games of 2025-26 with this format, 10 had pairs to compare ([output](evidence/milestones.txt)):

| The named over equals | Opening price | Latest price |
| --- | ---: | ---: |
| **The first row only** | **277** | **274** |
| **The second row only** | **0** | **2** |
| Neither row | 55 | 104 |
| Both rows, priced alike | 1 | 4 |
| Named bet at another threshold | 113 | 62 |

It holds in every market tested, at the opening price: threes 77-0, assists 41-0, points 81-0, rebounds 78-0. In the two exceptions the same pair's opening price matches the first row. The other 97 named bets had no pair beside them.

So stage 2 is **not untestable for lack of a side**. It still cannot run as written.

## Is the opening price comparable?

- The named bet carries its own opening threshold and price, and they equal the first row's in 277 of 332 pairs at the same threshold that are not priced alike.
- The new format's field means what the old labeled one did: in all **181,330** labeled DraftKings rows of 2022-23 and 2023-24 for the three markets, `odds.decimal.open` equals `open.over.decimal` or `open.under.decimal` ([output](evidence/fieldsame.txt)). ESPN could have changed its meaning since. Nothing suggests it, and nothing documents it.
- The opening price still has no time attached, as before.

## What else was searched

| Source | Finding | Worth |
| --- | --- | --- |
| ESPN or DraftKings documentation | None found for this feed | No authority exists |
| Any field in a saved row | No saved DraftKings row in this format names a side ([output](evidence/saved.txt)) | None |
| Saved ESPN BET rows, some labeled | Another book. No saved game has both it and unlabeled DraftKings rows | Not used |
| [scl-marketplace #728](https://github.com/Alphakiller1/scl-marketplace/pull/728) | Says the first row is the over, 9 of 9 lines against a paid provider's labeled DraftKings prices | An independent labeled check, but the author's claim. Games and price moment not stated |
| [archer-odds-tool #84](https://github.com/bythebarr/archer-odds-tool/pull/84) | Says over first, checked against the "22+" bets for "every player checked" | The same method as mine. Its number of players is not given |
| [Conquer #17](https://github.com/sellwock/Conquer/pull/17) | Says over first, judged from lopsided prices | **Not used**: price size was ruled out |
| [thelab #42](https://github.com/thelabpicks/thelab/pull/42), [mgpanalytics #31](https://github.com/jerryvix/mgpanalytics/pull/31) | Treat the pair as unlabeled and assign no side | Agree that no label exists |
| [The Odds API history](https://the-odds-api.com/liveapi/guides/v4/) | Labeled over and under, every 5 minutes since May 2023. Paid plans only, 10 credits a market, region and snapshot | About 13,500 credits for one moment of 450 games and three markets. Not proposed |

I read the pull request pages, not their code: that host is blocked here.

## What this establishes, and what it does not

**Established:** in those 10 games, the first row is the over at the opening price wherever the feed's own named bet can decide.

**Not established:**

- **This season.** The fields are the same as in game 401909310, but the check itself has not been made on a 2026-27 game.
- **Every game.** The 277 pairs come from only 10 games. If ESPN flipped whole games, 10 clean ones would still allow up to about one in four at 95% confidence. The pairs are not 277 separate proofs.
- **Pairs the named bet cannot decide**: another threshold, neither price equal, or no such bet. They would rest on consistency within the feed.
- **That the second row is the under.** The named bet proves only the over. When the two opening prices differ at one line, they cannot both be the over's opening. **When the rows are identical, nothing here tells two sides from a duplicate**, so two rows alone must not replace the repeat safeguard.

## If Ryan wants to continue

A new version would have to settle these before any collection, and be reviewed:

1. Read the opening price and line from the new fields.
2. Prove the order **inside stage 2's own feed**, without results: compare every named bet, in every game, and stop if second-row matches go past a limit fixed in advance.
3. Decide what happens to undecided pairs and games. Keeping only proven pairs is safest, but may miss the 85% coverage bar.
4. Keep an identical pair out unless a second kind of evidence shows both sides, and count it.

The model, weights, betting threshold and tests would not change. The frozen reader would, and it would be a third registration.

## Recommendation

**Do not close stage 2 as untestable.** The reason for closing has gone. I recommend one last step: write that version and test it on made-up data plus these 16 non-reserved games, prices only. If the design cannot meet the coverage bar without guessing sides, close it then.

Strongest objection: this is a third version after two stops, and the prize is small. A pass authorizes only a proposal, and a true return of zero would clear stage 2's own bar about one time in five. Closing now by choice, with stage 1 preserved, would also be reasonable. It would be a decision about effort, not about the feed.
