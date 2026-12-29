# Research and independent review

Research reports, scripts, methods and test evidence for Sports Pulse, kept here so that they can be checked independently. One dated folder for each assignment.

- **Never merge this branch and never open a pull request from it.** It shares no history with `main` and holds no part of the site, the pipeline or the workflows.
- Nothing here runs by itself, changes production or changes a registered study. The registered files on `main` are the authority.
- Not published here: private information, credentials, betting records, raw sportsbook prices, source datasets and league PDFs. Where a check needs one of them, the folder says so.

| Folder | Assignment |
| --- | --- |
| [`2026-12-28-nba-may-reading-kit`](2026-12-28-nba-may-reading-kit/) | Checklist and read-only inspection tool for the May 2027 reading of the NBA movement study |
| [`2026-12-28-boost-ticket-decisions`](2026-12-28-boost-ticket-decisions/) | Whether a second sportsbook's chances improve boosted-ticket selection |
| [`2026-12-28-winners-vs-market`](2026-12-28-winners-vs-market/) | Whether the Winners probabilities beat the market at the same moment |
| [`2026-12-28-winners-refresh-design`](2026-12-28-winners-refresh-design/) | Whether Winners should show later prices, and how: design only |
| [`2026-12-28-modeling-strategy`](2026-12-28-modeling-strategy/) | Where NFL, NBA and college predictions can still improve, ranked: strategy only |
| [`2026-12-28-college-preseason`](2026-12-28-college-preseason/) | Whether facts known before the season improve early college football predictions: three candidates, none survived |
| [`2026-12-28-nfl-adjusted-rating`](2026-12-28-nfl-adjusted-rating/) | Whether a stronger team rating improves the NFL Win Model: it survives, but not because of opponent adjustment; backup quarterback quality adds nothing shown |
| [`2026-12-28-nfl-upgrade-plan`](2026-12-28-nfl-upgrade-plan/) | How the NFL Win Model upgrade would reach the site for 2027, and what it would and would not change: plan only (revision 2) |
| [`2026-12-28-nba-n1-d`](2026-12-28-nba-n1-d/) | Whether the NBA player model knows something the closing price does not: no leak found, probably small and real, not confirmed by replication: park |
| [`2026-12-28-props-and-spreads`](2026-12-28-props-and-spreads/) | Whether to add player props or spreads: free DraftKings NBA props found, one unproven lead, spreads not worth building: feasibility only |
| [`2026-12-28-props-corrections`](2026-12-28-props-corrections/) | Corrects the opening-price results of the folder above after review (+4.5% becomes +4.3%), and proposes a registration: nothing registered |
| [`2026-12-28-props-corrections-2`](2026-12-28-props-corrections-2/) | Second correction after review (selection before participation, missing results, same-day rows), +4.3% becomes +4.5%, whole-rule power, and revision 2 of the proposed registration: nothing registered |
| [`2026-12-28-props-stage1`](2026-12-28-props-stage1/) | The stage 1 script for NBA props, locked and rehearsed on made-up seasons only, and revision 3 of the proposed registration: nothing registered |
| [`2026-12-28-props-stage1-2`](2026-12-28-props-stage1-2/) | Final corrections to that script after review (missing last prices or markets, a check that cannot see results, overtime, prior night) and revision 4 of the proposal: nothing registered |
| [`2026-12-28-props-stage1-result`](2026-12-28-props-stage1-result/) | NBA props stage 1, registered and run once: all five tests hold, narrowly (+2.6% [-0.0, +5.2]), and the last price does not settle it. Stage 2 not opened |
| [`2026-12-28-props-stage2`](2026-12-28-props-stage2/) | Definition and locked script for NBA props stage 2 (part season, date limits, pooling with stage 1), rehearsed on made-up data only: nothing registered, no real input opened |
| [`2026-12-28-props-stage2-2`](2026-12-28-props-stage2-2/) | Corrections to the stage 2 collector and schedule rules after review, with a format check of ESPN's 2024-25 scoreboard: nothing registered, no real stage 2 input opened |
| [`2026-12-28-props-stage2-3`](2026-12-28-props-stage2-3/) | Last two collection fixes for stage 2 (missing players, repeated pages) and a structure check of one 2023-24 price page, which found a third: nothing registered |
| [`2026-12-28-evidence-loss-check`](2026-12-28-evidence-loss-check/) | Whether collection or grading can fail without anyone noticing, and the smallest check worth adding: assessment only |
| [`2026-12-28-props-access-correction`](2026-12-28-props-access-correction/) | Correction: 16 games and other prop lines read in `6685a91` and `be876fe` were reserved, not "non-reserved". Never graded. Original reports unchanged |
| [`2026-12-28-prop-explorer`](2026-12-28-prop-explorer/) | Whether to build a player prop explorer and SGPx builder, with sample iPhone screens: feasible and free, start with the ticket and boost check. Design only, no prop line read |
| [`2026-12-29-prop-explorer-revision`](2026-12-29-prop-explorer-revision/) | Revises the folder above after review: explorer first, how any threshold works without alternate lines, the exact one-game comparison, and corrections. Design only |
| [`2026-12-29-nba-player-pages`](2026-12-29-nba-player-pages/) | Screenshots and data checks for the NBA player pages pull request. The code is on its own branch |
| [`2026-12-29-on-demand-prop-prices`](2026-12-29-on-demand-prop-prices/) | Whether a phone can load DraftKings prop lines for a chosen game through The Odds API, the credits really free, key safety, and a 3-credit check to settle what is undocumented. Design only, no request to the data service |
| [`2026-12-29-prop-ideas`](2026-12-29-prop-ideas/) | Ranked NBA prop ideas inside the ticket builder: what may be ranked without prices, how a number is chosen, sample screens and conflicts with registered studies. Design only, invented players |
| [`2026-12-29-prop-ideas-replay`](2026-12-29-prop-ideas-replay/) | One exploratory replay of the Ideas order on 2023-24 and 2024-25 box scores. Rules frozen first. No lines or prices |
