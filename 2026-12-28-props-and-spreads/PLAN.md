# Plan, filed before any prop line was set beside a result

Written 2026-12-28 after checking only that ESPN's feed answers, which seasons it holds, and how its rows look. No line had been compared with what a player did.

## Limits
- **Results are used from finished seasons only: NBA 2023-24 and 2024-25, NFL 2024, regular season.**
- **NBA 2025-26 and NFL 2025 are counted for coverage and left ungraded**, so that a later registered test still has seasons nobody has looked at.
- 2026-27 (NBA) and 2026 (NFL) are looked at for coverage, timing and the sportsbook's margin only. No projection, expected minutes or result for any of those games. Nothing from play-in or playoff games.
- No Odds API credits: only its free endpoints.

## Questions, in order
1. **Can the stored line be trusted as a pre-game line?** ESPN's update stamps on old games are later than tip. If "current" moved during games, it knows the result. Test: does the move from open to current predict (actual - open) with a slope well above 1, and is "current" far closer to the result than "open"? Split by stamp before and after the scheduled start. If "current" fails, use "open" only.
2. **How good are simple projections?** Points, rebounds, assists, threes, and points+rebounds+assists. Built only from that player's earlier games:
   - B0 season average; B1 last ten games; B2 recency-weighted per-minute rate, pulled toward the season's typical player, times recency-weighted minutes.
   - B2's settings are chosen on 2022-23 box scores with no price in sight.
   - Players who did not play are left out, as the bet is void. That is known only afterwards and is the same for the line and for each projection.
3. **Does B2 know anything the line does not?** One test a market: over (yes/no) on the no-vig chance of the over and (B2 - line) / typical miss. Range by game day. Five markets, so the bar is z 2.6, not 2.0. Also the return at the stored price from backing B2's side when it differs from the line by more than one half, one and two units of the stat, always reported with the return of backing every over and every under.
4. **Is there a plain bias (overs too expensive)?** Same prices, every over against every under.
5. **NFL 2024, lines only** (receiving yards, rushing yards, receptions, passing yards): miss of a B2-style projection against miss of the line.
6. **Spreads.** Use the finished studies. One new check: does the accepted NFL rating R, already filed walk-forward, predict (margin - closing spread), 2015-2026? And six-point teasers through 3 and 7 on closing spreads, a rule from the literature, set out before looking: underdogs +1.5 to +2.5 and favorites -7.5 to -8.5.

## What the answers may do
Everything here is exploratory. A positive result supports a proposal for a registered test, never a bet. A projection worse than the line with no added weight means a stronger one is needed, not that props are efficient.
