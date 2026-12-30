# Backlog: open work and known limits

The one list of what is still open. Items that used to sit in `CLAUDE.md` moved here in December 2026.
Each says what is wrong or missing, and what it would take. The long versions are in
[`docs/history/`](history/README.md).

**Being on this list authorizes nothing.** Retrospective and market-informed research are allowed in
principle, with the controls in [`CLAUDE.md`](../CLAUDE.md), once Ryan asks for them. Numbers are never
reused: 1 to 14 are as first given, and new items go at the end of their group with the next free number.
Each number is written out in bold and not as a Markdown list, which would count from 1 again.

## With a date on it

| When | What |
| --- | --- |
| January 2027, NFL playoffs | **15.** Check that ESPN's NFL scoreboard still answers for the date it is asked. College's stopped doing so in bowl season. The NFL grader now checks each game's own day, so a wrong answer fails the NFL grading step instead of filing picks on the wrong day |
| Late March 2027, Opening Day | **16.** Decide whether MLB comes back. Steps: [`docs/leagues.md`](leagues.md). **Its score was upside down by confidence and nobody knows why**: 90 and over went 2-5 and 75 to 89 went 14-20, while under 60 won 52.1% (595 picks, 76 dates) |
| Before mid-April 2027 | **4.** **NBA playoffs and play-in are not handled.** Their competition types were never captured. Until they are, no pick or board counts those games, and the boards freeze on the last 16 days of the regular season |
| Late May 2027 | **17.** EPL club table: add three promoted clubs, fetch logos, prune three in August. [`docs/leagues.md`](leagues.md) |
| Late August 2027 (college), early September (NFL), October (NBA) | **18.** **Forward test: the next season's approved file, and `CODE` moved to the commit that has it**, before each first game. Without it that sport's run fails and predicts nothing |
| From 2027-05-01 | **19.** **The incremental-value plan's two early questions**, the hint and late NBA news, are each read once. [The plan](incremental-value-plan.md) is the authority on every date here |
| From 2027-05-01, after 19's hint is on file | **87.** **The NBA movement study**, read once. [Its plan](nba-movement-plan.md) has the steps |
| About March 2028 | **73.** **The plan's main question**, read once, more than 10 days after its game 1,535. Closed as incomplete if that game has not been played by 2028-04-30 |
| By about March 2028 | **74.** **The plan's early NFL prices question**, read once, more than 10 days after the last of its first 200 usable games, or of those played by 2028-02-29 if there are fewer |

## Waiting for Ryan

- **20.** **The later price checks stay off until Ryan switches them on.** Before that, send the provider the
  question in [`docs/odds-data-storage.md`](odds-data-storage.md): the raw log may be outside its terms.
  After it, the first run buys nothing. On the next day read the noon run's summary, and check that
  the recorder has a `look` row for it. Only the switched-off path has ever run in Actions.
- **21.** **Should past-cap leans stay in the headline record?** They are graded, printed apart, and still
  counted in the headline.
- **22.** **Should saving a bet finish the offer's comparison?** Today only "Done entering prices" does, and
  the page warns first.
- **23.** **The parked prop builder** (`claude/prop-builder`) is worth merging only with a free source of prop
  lines. ESPN's core feed may have one; nobody has looked.

## Picks, Parlay and the offer calculator

- **1.** **A single-game BET can be seen for a few minutes, just after 5 AM Eastern.** One paid capture a
  day, good for at most 15 minutes from the oldest price in it. When this was written 6 of them went on publishing and 5
  to 9 were left; on December 24 to 26, 12.5 to 14.2 were left when the page went up. No later page can
  say BET. Needs a second capture (about 3 credits a day) or a free second book. On 13 game days no
  price would have qualified at any hour measured.
- **2.** **Prices go stale by the afternoon.** The page is built four times on schedule, the last about 10:45
  AM Eastern, and again on GitHub's late copies. A morning DraftKings NBA price still stood two hours
  later in 54% of games, four hours later in 39% and at tip in 8% (98 games, 2026-12-07 to 12-21). A
  browser could read ESPN's scoreboard directly, free, when the page opens. It would rarely turn an
  answer into BET: 0 of 78 sides qualified on the day replayed.
- **10.** **Say more clearly when suggested tickets lean on the same games** (owner, 2026-12-23). That morning
  three of the five sample boosts were one ticket: five answers, and close to one bet.
- **24.** **Not checked on a real iPhone**: the two Picks halves, the share sheet, the date field, and Safari
  deleting saved data.
- **25.** **The suggested parlay has no record**, and games are taken as independent. Logging it each morning
  was deferred.
- **26.** **An independent chance lasts about 12 to 14 minutes a morning** in the calculator. After that it is
  DraftKings against itself. Typing a second book's two prices would fix it.
- **27.** **How DraftKings rounds boosted odds and payouts has not been seen**, only totals before the boost
  (rounded down). Two readings of the small print are assumed: lowest total odds is before the boost,
  and a cap on total winnings leaves the stake out. The first real slips settle all of it.
- **81.** **The offer journal ends where the browser's storage does.** It has no limit of its own since 77. A full
  made-up offer takes about 4,200 characters and Chromium stops at 5.2 million for the whole site, so
  roughly 1,200 of them. Safari's figure has not been measured. A refused save is said on the page and
  what is stored stays, but new entries are on that page only until a later one can be saved.
- **28.** **Smaller limits of the calculator**: a wrong sign on a near-even game is not caught; Done is tapped
  after seeing the answer, so read a record with many unfinished offers as partial; one offer entered
  on two phones is two offers; a mark cleared here comes back from a file that has it; correcting an
  offer's terms starts its comparison over.
- **29.** **Smaller limits of the page**: one game's label on Winners is not withdrawn by a typed price; when an
  offer ends the reason is folded inside the closed calculator; a two-word school name ("Sacramento
  State") gets no team color; the Games card's "Market" row is still the book's open, and says so; a
  late-evening board has no NBA legs, because ESPN strips the line at tip.
- **30.** **NBA team colors collide** once lifted for legibility: BKN and SA; DET, NY and PHI.
- **31.** **Teams says "No College Football team data in this update"** whether the league failed or was off.
- **32.** **Deferred by the owner**: overlapping-ticket optimization, the chance that every ticket loses,
  reading offers automatically, bonus bets, same-game parlays in the calculator and its journal, other books. The reader's own
  same-game ticket is `#/build`, with its own journal of bets logged from it (`ticket-journal.js`). Left out of that on
  purpose: which selection lost, what a boost earned, bonus money, bets not built there, and a total with the other journal.
- **33.** **Underdogs in boosts.** Two legs up to +200 were stated at +34.9% per $1 against +26.3% up to +100 (17
  mornings), but the 2-point allowance has never been measured past +100, and the no-vig method
  over-rates sides of +200 or longer. Measure that first.
- **9.** **`MARKET_HISTORY` and `MODEL_HISTORY` are frozen counts.** Re-run `experiment/research/card_history.py`
  after a season, and after a refit that moves the win model.
- **34.** **The 2-point allowance was measured on closing prices**, and the books' average is the morning's.

## Records and reports

- **3.** **An alarm if the recorder stops: `record-watch.yml`** (`tools/record_watch.py`) turns red the next day when a
  game has no primary decision, or the first page on record is not the morning's. A page replaced by another
  one with prices still good, before anybody read it, is still told by nothing.
- **35.** **Nothing raises an alarm** for a missed boost log, a day with no NBA prices, a PENDING pick nobody will grade again, or a failed Who's Hot
  board (the page says so; nothing sends the news). The morning's price purchase, and prices that join no
  game of the day, are covered by `record-watch.yml`.
- **11.** **`boost_log.settle` treats a game called off two ways** (found 2026-12-24). A void leg beside a losing
  one makes the ticket "lost"; beside winners it makes it "reduced", in no comparison. So voids can
  only take winners out. In the log up to that day 4 of 324 result rows are losses with a void leg, all
  one ticket of 2026-12-20 named under four sample boosts, and none is "reduced". A fix is a new rule
  for new rows, never a rewrite: the log is append-only.
- **36.** **A reference ticket with a leg given back has no payout.** The book prices it again; it is counted as
  "reduced". Reference tickets also ignore stake limits, which real boosts have.
- **37.** **What a sportsbook does with a postponed game is not verified.** Such a bet is void and counted apart.
  Needs DraftKings' written rules for each league.
- **38.** **The reader's own boost is not on the record.** The terms live in the browser, and this site has
  nowhere private to send them. Reference promos stand in.
- **39.** **The Win Model's picks are not in the ledger.** Its weekly scorecard grades every game, but
  `signal_report` grades only standouts.
- **40.** **Some pages price a lean at the last price seen**: `signal_report`'s "At the price" lines, the score
  bands and the model comparison. They are records of the leans, not returns anyone could have had.
- **41.** **The market comparison uses the last pre-game price**, not the one at pick time: `clv_first` keeps only
  the picked side's anchor.
- **42.** **The reviewer's objections are not on each decision row**, on purpose while it is on trial. The report
  reads both by game.
- **43.** **Which filter is too tight?** Needs 100 settled passes for a reason, over 20 days. On December 22 all
  five reference boosts said NO BET and were worth +11.7% to +15.3% on the 5:04 AM prices.
- **44.** **A drafted test has never been registered on real data.** Read the first one before trusting it.
- **45.** **The forward test's calibration condition is weak.** In simulation a model 2.7 points too sure passes
  65% of the time at the NFL's number and 54% at the NBA's. The protocol is fixed, so the learning
  report prints each forecaster's calibration beside it.
- **46.** **Archived replays (`docs/replays/`) don't carry what their prices needed**, so those rows show wins alone.
- **47.** **The price-edge record counts mornings only** (`line_shop.py --report`), and needs hundreds of settled
  sides before it means anything.
- **48.** **The paper rule will almost never pick.** It needs a 3% modelled return and a DraftKings price better
  than Pinnacle's chance.
- **69.** **Whether a boosted ticket is worth its stake is still arithmetic, not a result.** The record of tickets
  built from every priced side began 2026-12-07. Read it at a few dozen distinct legs, not tickets.
- **82.** **A short first answer from a scoreboard is still graded short.** On a normal day the store rolls right
  after grading, so a full answer an hour later finds none of yesterday's games. Only a hand re-grade brings
  the rest back (`--rev`, see [the rules](../.claude/rules/records-and-research.md)). The NFL names the
  missing games in a warning. College and the NBA have no second schedule to compare with and say nothing.
- **88.** **The missing-records check can pass two timing faults** (independent review, 2026-12-28; neither blocks it,
  and no fix is authorized). First, a prediction or decision made after ESPN's scheduled start passes when its own
  recorded start is later. Consider flagging a difference between the two starts that changes whether the row was
  pregame. Second, an earlier prediction can excuse a rescheduled game even if it was written after its own
  recorded start, or is filed under a date that does not agree with it.

## NFL

- **7.** **The 0.30 quarterback cut was never fitted** (`learning/register.json`), and a starter who has missed
  five games is treated like one who has missed none. Nothing knows how good the backup is.
- **8.** **37 of 5,862 past schedule rows name the wrong starter with nothing on record to show it.** They matter
  only when a game's player statistics are missing. 19 more, where both men threw, stay wrong.
- **49.** **A quarterback who misses every practice does not move the score**, only an official status does.
  Changing that is a model change: test it on nflverse's injury history first.
- **50.** **nflverse now names starters a week ahead.** It may be the pre-game feed the starter rule lacks, but
  past rows are filled in afterwards, so log it before trusting it.
- **51.** **The refit's own gate checks neither calibration nor last week's model.** It asks for a log
  loss clearly better than the training seasons' home-win rate gives, and no fewer games
  (`nfl_winprob.refusal`). The watch notes calibration and stops nothing. `JUMP` can be proposed as a
  gate after 20 watched refits with no flag nobody can explain, and then needs a way to say "that
  change was meant".
- **70.** **Past seasons could fill the NFL's price bands** on Track record now: `nfl_odds_backtest.py` has the
  closing lines. They would be replays, and would have to say so.

## NBA

- **5.** **The NBA and college have no win chance of their own.** The forward test may give one. No model like the
  NFL's has been built or audited on `main` for either.
- **52.** **The lean does not know who is resting tonight.** No free feed for the injury report has been verified.
  Every card with a pick says so.
- **53.** **Read the live 70 to 79 band again at about 100 picks**, against the market. It hit 13 of 26 by
  December 3, where the market expected 67.8%.
- **54.** **The price capture's hourly cadence was never derived from its file.** Two weeks of rows at the clock's
  full rate were in by December 20.
- **55.** **Limits of the boards**: minutes are what he played, not what he will; "Next" knows only the slate in
  the payload; no boards before a season's third game, and nothing says why; the 3-game floor and the
  5-game window are conventions; no minutes floor.
- **56.** **The builder walks the whole season on every run**, nine requests by June. Cache finished months if it
  ever matters.
- **57.** **ESPN's `dates=YYYYMMDD` day boundary is unmeasured for the NBA.** The capture asks for three days, so it
  does not matter there.

- **89.** **Limits of the NBA player pages**: the regular season only, so nothing from the play-in, the playoffs or the
  Cup final; as fresh as the morning's run; whole minutes, so 33 of the first 10,599 lines read 0; a correction ESPN makes
  more than three days late is missed; "not in the box score" doesn't say why; games between two clubs in a trade
  are not listed as missed; not checked on a real iPhone.

## College football and the EPL

- **6.** **No college injury or opt-out source is free.**
- **58.** **CFBD revises past statistics silently**, so college's calibration drifts under a fixed config. Refit
  before trusting old numbers (`cfb-backtest.yml`, `mode=refit`).
- **59.** **How long the schedule file's host stays down is not known.** Longer than about ten seconds and the page
  goes up without college, and says so. The deploy downloads again what the daily job had seconds before.
- **60.** **`epl_backtest.py` still asks ESPN for a date range**, which it rejects, so it cannot derive the EPL's
  weights again until it walks months.
- **61.** **The EPL has no captured prices.** Due only if it comes back.
- **62.** **13 of 30 NBA club names had been seen in the odds feed** when the join was written. A mismatch shows as
  `games_unjoined` in the run row.
- **71.** **A replayed game is labelled with its UTC date** (`fetch_replay_dates`), so "→ played 12-16" can be a day
  late. A label only: no grade depends on it.

## Running it

- **63.** **If the clock's chain breaks it waits for a restarter cron**, which is as late as every other cron.
- **64.** **If the 09:20 UTC box-score slot fails, three NBA shadow models miss that day**, with a warning.
- **65.** **The hour credits return on the 1st is not known.** If it is after 10:40 AM Eastern and every spare one
  is gone, that morning goes without its check.
- **66.** **A game postponed after 5 AM looks like one that did not load**, so that league's later check reads as
  short. Only once the later checks are on.
- **67.** **ESPN's feeds have no published terms**, the 2-minute price follower's among them.
- **68.** **`tools/clv_first_seen_backfill.py` anchors on the standout side's price only.** A standout that changed
  sides would compare two sides' prices. None had when checked on 2026-10-29. It also still anchors on a price
  carried forward from an earlier run, which the live store stopped doing on 2026-12-27.
- **72.** **On a sport's off day the daily capture can spend its credit on the next day's games** before the books
  have priced them (12-09 and 12-11). One credit; left as it is.

## From the independent integrity audit (added 2026-12-27)

**None of those below is fixed, except the prevention half of 78, and being here authorizes no fix.** *Confirmed* means the behavior was reproduced with
made-up data or read in the code; how often it has mattered is not known, except where an item says. No
outcome or real journal was opened to write 75 to 79. The historical examples there are the independent
reviewer's. 83 to 86 came out of the work on 80, which read the stores and the ledger.

**Confirmed**

- **75.** **The forward test's coverage leaves out games it never predicted.** The 95% condition divides by finished
  games that have a prediction row (`experiment/report.py`, `conditions`), so a game missed entirely is in
  neither number. The report prints games that had started when a run looked, outside the condition, and a
  day with no run at all shows nowhere in it (`record-watch.yml` names each such game the next day). The protocol and code are frozen. Coverage counted against
  the season's schedule can be printed beside a verdict as a supplement. It never enters the frozen
  verdict or its denominator.
- **76.** **The books' average can hold a price that has run out.** `prediction_cards.consensus` asks when the
  snapshot was bought, never how old a surveyed book's own quote is, and counts one with a missing, unreadable
  or future stamp too. With made-up prices this turned a No bet into a BET, and hid another. Pinnacle has to
  clear the rule by its own checked price, so stale books alone cannot make a BET. **Not fixed.** Measured on
  December 27 from time stamps alone, by the bookmaker's `last_update`:
  - **Run out when bought: none on file.** 0 of 6,222 quotes (710 snapshots, December 3 to 26; the oldest was
    14.8 minutes). When the first page of December 23 to 26 went up, 0 of 1,720, of which 437 were for that
    day's games.
  - **Run out before the answer did: usual.** An answer's end counts DraftKings' and Pinnacle's stamps, not the
    other averaged books'. On those four pages, 30 of the 38 same-day comparisons with an end time could outlive
    at least one book's quote, by 1 to 136 seconds.
  - **Neither says that no market was stale, or that no answer was affected.** The provider calls the
    bookmaker's stamp deprecated and defines only the market's own: when it last saw those odds, not when they
    changed. It says a suspended market's stamp stops and the market goes after about 15 minutes, so a
    suspended moneyline may not show in what we have. The market's own stamp is now kept where the feed gives
    one (`market_last_update`). Nothing reads it, and no earlier row has it. Whether any answer would have
    been different was not worked out: a registered test counts those pages.
  - **Direction for later, not approved to build:** check each quote as of the purchase, end an answer when the
    first price it used runs out, and keep the average on the page as history after that. It changes what earns a
    BET, so it needs a new `RULE` date, which suspends `no-allowance-2` with no verdict.
  - **The guard on that date has a gap, open until then.** Its digest (`test_learning_report`) covers `bet`,
    `judged`, `consensus`, `gap` and `_worth`, not `card_for`, `stands` or `line_shop`'s `attach`, `_shop` and
    `fresh_prices`. The same filter put in `card_for` changed answers and passed.
- **78.** **Two MLB dates still read UNRESOLVED where results were on file.** On July 28 and September 22 a later run
  graded the next day's store, let in by one postponed game, and displaced 7 hits, 9 misses and 1 push from
  the latest-run view. **Since December 27 both ways it happened are blocked**, and tested on made-up games
  ([what changed, and what is not covered](history/operations.md)). **Not done: putting the two dates back**, which waits for Ryan. It
  would be new rows, never an edit, and has to settle:
  - which store and which first run each date's picks came from, shown and not assumed;
  - picks stored after first pitch, CLE @ CIN game 1 on July 28 among them. Others like it are already
    counted, which does not make them pregame forecasts: one rule for all of them;
  - `mlb_estimate_calibration.py` reads every row, so restored totals would count twice there.
- **79.** **The NFL refit can miss a changed training set.** `nfl_winprob.unchanged` compares the number of games,
  the seasons and the schema, not which games or their figures, so a swapped game or a corrected
  statistic with the same count is skipped until the next new game. **To investigate:** whether nflverse's
  corrections have ever been missed this way. `--fit --force` refits regardless.

- **83.** **A team whose identifier has more than one word is never priced.** `espn_odds.for_side` and `clv` compare
  the first word of a pick ("North") with the whole identifier ("North Dakota State"), so the pick has no
  price, no price cap and no movement. All 7 graded North Dakota State picks are unpriced: 6 had the game's odds
  stored, and the first (09-19) is from before prices were kept. The cap never held them either, at prices as
  short as −6500. "Sacramento State" is the other such identifier so far. **To fix, in both functions together:**
  match the whole identifier first, and keep the first-word match that the EPL's "ARS or Draw" needs. It
  changes which picks are priced and shown, so it is its own change.
- **86.** **A pick past the price cap comes back on the Games card once ESPN drops the odds.** The cap
  (`espn_odds.apply_bettability`) runs before the stored price is put back, so it has nothing to test. The card
  then changes from "Not offered, −8000" to "Best Angle UGA, −8000", and moves up the list. In the committed
  store: 51 rows of 22 games (19 college, 3 NFL), all after the scheduled start. A failed odds request before
  kickoff would do the same; none is on file, and pages built without a commit can't be checked. **Grading is not
  affected**: the graded pick was the same with and without the returned standout on all 51, because past-cap
  leans are graded either way, and Track record still marks the game past the cap. The false zeros it
  put in the movement record were a separate fault, fixed for new games (80, below). Changing the card needs
  its own decision.

**Needs investigation**

- **84.** **Nothing in the code stops a college or NFL price taken after kickoff.** Their status is only ever "Preview"
  or "Final", so `_games_store_writable` can't see a game in progress. What protects the price today is ESPN
  removing it at about the real start. **The existing freeze is not the answer as it stands**: it holds a
  sport's whole store from the first kickoff, and 449 of 643 college games had their last price taken after
  another game in the store had started. **To weigh first:** a per-game guard on ESPN's own state (`pre`), as the
  NBA capture and the forward test have, and what it does with a missing state. A cutoff at the scheduled time
  is wrong: the evidence puts 27 of the 29 prices past it before the real kickoff
  ([what it is](history/operations.md)).

## Closed

12, 13 and 14 were fixed on December 24 and 26, and 77 (the private journal lost offers past 2,000) on
December 27. What was wrong, and the gap assessment that opened this
file, are in [`docs/history/records-and-experiments.md`](history/records-and-experiments.md).

80 (college prices stamped after the scheduled kickoff) was closed on December 27 as investigated: of 29, the
evidence puts 27 before the real kickoff, 2 are in the same minute and none is shown to be after it. No record was
changed. The evidence, its limits and the one defect fixed on the way are in
[`docs/history/operations.md`](history/operations.md).

85 (the learning report counted line movement on picks never settled there) was fixed on December 27.
`learning_report.closing` now takes only HIT, MISS and PUSH, as `signal_report.clv_record_lines` does. The rows it
drops are 8 PENDING ones: four college bowl games filed under December 12 and 13, then graded on their own
dates. College goes from 103 picks at +0.24 points (−0.3 to +0.8) to 95 at +0.28 (−0.3 to +0.9): not settled either
way, before or after. No NFL or NBA figure changes. The December 22 report stays as written: it says 100 picks
and +0.19 (−0.3 to +0.7), where its 92 settled ones give +0.23 (−0.4 to +0.8).
