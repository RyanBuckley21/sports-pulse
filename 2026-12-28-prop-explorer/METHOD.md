# Method, written before any number was worked out

**Question.** How much of a claim such as "allows the fourth-most assists to guards" is still true in later games, and what is it worth to one player? It decides whether the explorer should show matchup ranks, and how.

**Data.** Public box scores (sportsdataverse, from ESPN), NBA 2023-24 and 2024-25, regular season only. Both seasons were already used in earlier project work, so this is exploratory. No sportsbook line or price, no 2025-26 or 2026-27 game, no play-in or playoff game (dropped as the file is read).

**Positions.** ESPN's label, grouped guard, forward, center: the same three groups the site has.

**Two versions of "allowed", for each defense, position group and statistic** (points, rebounds, assists, threes, steals, blocks):
- **Raw**: what that group made against the defense, a game. This is what the common rankings show.
- **Adjusted**: what the group made minus what the same players would make in the same minutes at their own rate in their other games that season, per 100 possessions.

**Measures**
1. Defenses ranked on their first 30 games. Correlation with the rest of their season, and the share of the five most generous that are still among the five most generous (chance: 5 of 30, 17%).
2. In the rest of the season, how much more than his own rate a player with 20 or more minutes made against those five. 95% range by drawing whole defenses again, 2,000 times, seed 17.

**What it cannot do.** Own rates use the whole season and actual minutes, which nobody has before a game. So this measures the size of a matchup effect, not a forecast. It says nothing about any price. 18 combinations are shown, all of them; none is selected.
