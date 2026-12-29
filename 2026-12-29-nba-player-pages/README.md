# NBA player pages: evidence for the pull request

Code: commit [`1fec7df`](https://github.com/RyanBuckley21/sports-pulse/commit/1fec7dfdeea43c701181f428e53b3e0e122dabc3) on `claude/project-thread-8tgwvp`. Box scores only: no price, prop or projection was read.

- [`screens/`](screens/): real data through December 28, 390 points wide, emulated iPhone width in Chromium.
- [`evidence/coverage.txt`](evidence/coverage.txt): games, rows, nights off, clubs, moves.
- [`evidence/season_totals.txt`](evidence/season_totals.txt): each player's totals from the log against ESPN's own season totals.
- [`scripts/`](scripts/): both, run from the root of a checkout of the code commit. The totals change as games are played.

## After the review, December 29, 2026

Revised code: commit [`526a292`](https://github.com/RyanBuckley21/sports-pulse/commit/526a2928532bda4cb7e0f2e1da4dafb95ab6f19f).

- **Qualification of `season_totals.txt`.** The script that made it dropped any figure ESPN did not send and still counted the player as agreeing. So "agree 505" means no figure that came back differed. It does not show that all eight came back for every player, and nothing kept from that run can tell. The script now reports such players as incomplete. It was checked on made-up answers only, and the season totals were not fetched again. The evidence file is as first published.
- Cameron Boozer's rebounds (166 in the log, 165 in ESPN's total) are still unexplained.
- [`evidence/unread_game.txt`](evidence/unread_game.txt), from [`scripts/unread_game.js`](scripts/unread_game.js): the reviewer's case on the committed data, before and after, and every player's figures on unchanged data, before against after.
- [`screens/6-game-unread.png`](screens/6-game-unread.png): that case on the page, with the game taken out for the picture only.
