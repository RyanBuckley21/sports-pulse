---
paths:
  - "web/**"
  - "prediction_cards.py"
  - "parlay_boost.py"
  - "boost_log.py"
  - "bet_board.py"
  - "evidence.py"
  - "tools/verify/run.js"
  - "tools/tokens/**"
---

# The site, Picks, Parlay, boosts and the offer calculator

Evidence, and the review behind each rule: `docs/history/picks-and-offers.md` and `betting.md`.

## The frontend

- Vanilla JS IIFEs registering `SP.views.<name> = {mount, unmount}`, driven by `web/shell.js`. Script
  order in `index.html` matters. `insights.css` is scoped under `body.insights-scope` because it
  collides with `app.css`. The league selection lives only in `sport-state.js`.
- **A new local CSS or JS file goes in the deploy workflow's copy list and its cache-bust loop**, or
  the build fails. Design tokens come from `tools/tokens/tokens.py` (`python3 -m tools.tokens.audit`).
- **Read the drawn page, and look at the picture.** Checks that read fields passed while the page
  named a ruled-out quarterback and printed a line over the teams' names.
- Built for an iPhone: keep the navigation glass, team colors, flat rows and thin dividers, and keep
  what the reader opened open across a redraw. A cold launch lands on Picks whatever its address.
- Every tab shows the freshness stamp (`web/freshness.js`). Its rule is the Eastern slate day, not an age.
- A league that failed to load is **named** (`boards_failed`, `insights.games_failed`). Never say it
  has games, or none: nobody knows.

## Words

- **Only Picks recommends.** Every other page repeats its answer (`SP.picks.tag`, `.standing`, `.boost`),
  and `tag` will not repeat BET or NO BET beside a different price.
- **BET**: every requirement checked and met. **NO BET**: everything needed was checked and it failed.
  **UNAVAILABLE**: something is missing, expired, contradictory or unconfirmed. The page prints the
  *reason* instead of UNAVAILABLE (`WORDS` in `picks.js`, by `code`), so a new code needs words.
- "No bet at 5:04 AM" needs `bet.then` from Python. Never infer one from a time or a price.
- **Two models, two names**: "Win Model" is the NFL's chance, "Signal Score" the 0 to 100 rating, which
  never carries a percent sign. The NBA and college have no chance of ours: theirs is the market's.
- **Every return has a kind** (`evidence.py`): `evidence` in the payload, `data-evidence` and its label
  on the page. Don't print "ROI", "proven" or "unproven".
- Never state a guess as a fact, and print a factor only when it reads the way it points.
- Green is a verified BET and nothing else.

## The betting rule (`prediction_cards.py`)

- BET needs a DraftKings price in −250 to +100, confirmed within 15 minutes, with value left against
  Pinnacle **and** the other books' average after `ALLOWANCE` (2 points) comes off each. Our model
  disagreeing with the market is never a reason.
- The books' average counts only while DraftKings' price has not moved since that snapshot.
- **`bet` and `PRODUCTION` are in the fingerprints of registered tests, and `gap` and `consensus` in the
  dated rule's digest.** Editing the first two suspends those tests. `RULE` dates the betting rule and
  `LABELS` the meaning of the words. What is missing is decided in `stands` and `missing`, never in `bet`.
- "Winner unclear" is decided in Python (`card["unclear"]`): an abstention, never a wrong pick.
- It does not read the forward test's reviewer, on purpose, while that is on trial.

## Winners and Parlay (`picks.js`, `parlay.js`)

- One chance a game, the recorded one (`sides[k].market`): the page must show what `decision_log`
  grades. Ryan turned down a DraftKings-only number.
- The suggested parlay is the likeliest ticket of the day's likely winners, one a game, whose **whole**
  return is 2, 3 or 5 times the stake. Never forced, never a bet, and it has no record to print.
- Print the time of the odds beside a gain. Verified and estimated stay in two boxes, and a cap on
  winnings can take the verified box's BET away but never give one.
- **An answer is for the prices it was given at.** A price typed for a leg, or a slip that disagrees,
  withdraws it (`withdrawn`); it never creates one, and `SP.picks.boost` is not told, because Python
  mirrors it. A BET goes on the second its prices or its offer run out.
- The payout on the slip decides (`SP.offers.against`): more than the stake, never the same. A BET is
  described by the figures it was judged on.
- `SP.bets.suggest` stays though nothing draws it: it is `parlay_boost.suggest`'s copy, and the
  verified answer is built on it.

## The reader's own ticket (`ticket.js`, `build.js`, route `#/build`)

- **It does sums on what the reader typed and knows nothing else**: one total for the whole ticket, read off
  DraftKings before any boost. Never multiply prices (selections in one game are linked), never a chance, a
  value or a BET, and nothing green. It answers to no betting rule, so it borrows none.
- **It stays apart from the moneyline code.** It uses `offerMath.price` and `share` with no legs, never
  `split`, `misfit` or `SP.picks`. `price` lowers a stake over the offer's limit without a word, so `look`
  refuses that stake first.
- **It never reads or writes the offer journal**: a read can move or rewrite a damaged one, and the journal
  drops a leg without a price. Its own journal is `ticket-journal.js`, below.
- A total belongs to the exact selections it was typed for, for 15 minutes (`QUOTE_MS`). A changed line, a
  started game or an ended offer takes its figures away. Clear forgets them all.
- "Each at -500 or longer" is held only to odds read off DraftKings and under 15 minutes old, each by its own
  clock: its own field, or a total typed for exactly that selection or that group alone. **Never work a group's
  odds out from what is in it.** Two that disagree give no boosted figure and no comparison.
- A typed line is saved in its `change` event and drawn after, for the selection its field was drawn for.
- **What is typed or tapped is for the ticket on the screen.** `build.js` compares the stored one (`state`) before
  every change and refuses one meant for another, saying why. A player page left open past tipoff offers his next
  game by name and never uses it by itself.
- **The slip's payout** goes when anything it was read beside changes (`basis`), odds confirmed again included. While
  it stands, every figure is made of it. One that matches nothing, or a boost the terms refuse, stops the comparison.
- Over 19.5, over 20 and 20+ are three selections. A number the page chose (Ideas, or a player page's starting
  threshold) is ours, not DraftKings': `check` blocks every figure until it is confirmed. **One button confirms
  them all, and it carries the list printed above it** (`confirm(keyOf)`): one line changed, added, taken off or
  tipped off since it was drawn, and it confirms nothing. Each is listed with its game, because a club can have two.
- **A line is what is typed or nothing** (`readLine`, one for both views). 21.5 under N+ was once rounded to 22 and
  counted as his own. One that is not a line stays in its field, said, and nothing is confirmed or worked out until it
  is put right. A tap can come with no `change` event, so the click saves the open field first. From the first key in
  a line until it is saved, no figure is on the screen.
- **Odds are for the ticket they were drawn beside** (`misfit`). A line saves before the fields are drawn again, so
  a tap can land on the old ticket's odds: a sign turned there once gave 25+ the total of 20+. Any new control that
  stores a total, a comparison, a payout or one's own odds goes through it.
- **Coming back to the ticket is a full redraw when the stored one has moved** (`fresh`). `draw("own")` is only for a
  change this page has just made: used for a view switch it left +410 in the field over a payout at +210.
- Selections, same-game groups and outer picks are three counts. Where the offer does not say which is a
  "leg" and they disagree, the answer is Check DraftKings. **Hold all the terms to one reading at a time**, then
  put the readings together: one term at a time let 4 selections in 2 picks pass "exactly 3".
- A comparison is the ticket against itself less exactly one selection, at one stake, both totals current.
  What the added one "has to do" is conditional on the rest winning. None is given if anything can push.
- **A tipoff cuts the draft, so the whole ticket is copied first** (`rescue`, `sp.left.*`), in `tidy`, which every
  reader goes through. If the copy cannot be saved the stored draft is not cut. It is a question: only his tap logs
  it, and its odds never go back on the ticket.
- Its classes start with `tk-`.

## Bets he logged (`ticket-journal.js`, the builder's third view)

- **One key for each step of a bet, written once, named by the hash of its text** (`sp.bet.<bet>.<hash>`). Tabs have no
  lock on storage, so never read a record, change it and write it back. A new kind of change is a new step.
- A bet's name is its ticket's `id`, which is what makes a double tap or two tabs one bet. The same ticket built
  again has a new name, and the button says "again".
- Each step names all it was made after. Two ends that differ in amounts, in the ticket first logged or in before or
  after tipoff, or a step that cannot be read, put the bet in **no total and no exposure** until he picks. Never settle
  it by which is newer. The version he picks keeps its own original (`of`).
- **Only a bet that can be read puts a draft away** (`logged`). A key under its name is not proof.
- **A form is for the bet as it stood when it was opened** (`ui.sig`), never as it was last drawn.
- **Nothing is written that could not be read back** (`write` runs `step` first).
- The buttons never offer a boost the typed terms refuse on odds read around then (`options`), and a rescued ticket
  keeps those odds. A boost has a name (`token`): on one bet, it comes off the draft and other kept tickets,
  and a slip's payout typed beside it goes too, or is asked about, plain first. Two open bets with one boost say so and
  have no payout to settle by.
- **Expected and paid are two things.** The first step (ticket, odds, terms, payout expected, time) is never touched.
  Late means logged at or after its first tipoff, by that step alone. Late bets are in the total and on their own line.
- No split between ticket and boost. A void or a new price leaves nobody able to say.
- A stake counts once for a player and once for a game (`exposure`), and those lines are never added up.
- The button may use a total over 15 minutes old, because it records a bet already made. Nothing else may.
- What cannot be read is counted, kept and backed up. A restore only adds keys, the latest steps first.
- **It does not record that a selection came from Ideas**: results by level would grade Ideas. `odds` on a selection
  is the place for one price somebody read, with its time and source.
- Its classes start with `tk-b-`. No real bet in a test, a commit or a log.

## Ideas (`ideas.js`, route `#/ideas`)

- **A section of Picks, one tap from Winners (Ryan, 2026-12-30), and one page with the builder.** `build.js` draws both
  and `go` only changes what is shown, so nothing typed or open is lost and nothing is read again. `#/ideas` always
  opens Ideas, ticket or not; `#/build` always opens the ticket. The name stays "Ideas", with no sport in it.
- **Winners, Parlay and an empty builder ask ESPN nothing.** The logs are read for Ideas alone, the injury list for
  Ideas or a player on the ticket, and going between the two reads neither again. As before, ESPN is asked again on
  coming from another section or back to the app (after 5 minutes, or at once if the last try failed) and on a tap.
- **Each opening of a player is its own place in the phone's history** (`tkIdea`, `visits`), with its game, statistic
  and number. Never find one by the player: back to one game's 23+ once gave the next game's 31+, Add included.

- **It counts past games and says nothing about tonight**: no odds, projection, minutes estimate, chance, value,
  blended score or ticket made for him, and no idea is saved or graded.
- **Never on screen with the ticket**: a count of past games beside a break-even rate reads as a comparison.
- **The rule was fixed, then replayed once** (research/review 53b6ed8). The bars, ladders, levels and season-share
  order go with the 68% shown and 66% seen in "How Ideas works". Change one and those figures are about another
  list: that is Ryan's decision, and those two seasons are used up for choosing between variants.
- Every count is `SP.playerLogs.math`'s. Do not count here a second way.
- **A number is what is typed or nothing**: no rounding, and a bad one never leaves the last good one on the button.
  The button names the selection, and `put` makes it again at the tap and refuses if it differs. A second number for
  a player and statistic already on the ticket is a named change (`swap`), never a silent second selection.
- **ESPN's injury list is read by the phone, and no news is not good news.** Late, failed, empty, over 30 minutes old
  by ESPN's own time, or with entries that match nobody: each is said, and nobody unmarked is called healthy.
  An entry has no id field: it comes from his NBA page links, app links and picture, and all there are must agree.
  Never match a name. A list with no full time, or one from over 5 minutes ahead, is refused, never called new.
- A row, a search result and an open player are each for one game, by its id. Never look a club's game up again.
- Its classes start with `tk-i-`. Tests never ask the real ESPN.

## NFL Ideas (`nfl-ideas.js`, `nfl_player_logs.py`, route `#/ideas/nfl`)

- **Two switches, held together by a test**: `ON` in the page and `LIVE` in the builder. Neither goes on without Ryan's
  approval, and neither moves to `config.yaml`, which the forward test fingerprints.
- **It counts past games.** No odds, projection, opponent rating or chance, nothing goes on a ticket and nothing is stored.
  Never read nflverse's schedule for it (`get_schedule`, games.csv): that file carries betting lines. The next game is our board's.
- **The rule for a usable club game, the labels and the limits are Ryan's, fixed 2026-12-30** (`held`, `LIMITED`, `LOW`, `MOVED`).
  Say "consistency check", never "independent" or "complete": both lists are from one game book.
- **His games come from the snaps, not the statistics**: on the field with nothing credited is a real 0. "Did not play" needs a
  whole club list. A game held out or not confirmed is said on his page, and is in no count.
- **A file can stop at the end of a line and read perfectly.** So a set is held to the one on record: more than a few
  games, men or listings gone (`narrow`), or an older file, refuses all of it, the good file stays and the next morning run
  asks again. A few gone is used, named in the log and read once more. A man dropped from a week's report keeps his status.
- **How old the injury file is stands over the list, the search and every player**, and past 36 hours or with no time it warns.
  An entry that fits no known man leaves every unlisted man of that club uncertain (`lost`).
- **A game to come must be of the file's own season**, read from the game id, so January is still last year's. Season over: no next game, no status.
- A missing game of any club he was on that could have been his is said (`missing`). A share nobody can read is a dash, never 0.
- Playoffs are in no season count. A number is as typed or nothing. Not listed is never healthy, and no report is not "not listed".
- **For one statistic the list holds everybody to one number the reader picks from a fixed row** (`ladder`), never a number chosen
  for each man. **All props is the one exception** (Ryan, 2026-12-30): each man's own, the highest step but the smallest that is inside
  the level, his last 10 must reach its floor, and no lower one is tried. Order: season share, more games, last 10, last 5, as whole
  numbers. Less work, his club's latest game missed, a relief game or no offensive snaps in the last game he played is Check first there, Week 18 too: rest cannot be
  known. A playoff game counts for those warnings only, never for his number, order, windows or workload. A man with any game not settled is left off and counted. Questionable, Doubtful and anybody the report leaves in doubt are apart, with no place. No bar, number
  or order here is ever tuned to how often things were cleared.
- **A picked game comes before everything** (Ryan, 2026-12-31): the two clubs, then the order, the places, Check first, the
  counts and the ten. Never cut a finished list down to a game. Search looks at everybody whatever is picked. A game that
  kicked off or left the board goes back to all games and says so. A club can have two games on the board, so a row and
  its page carry the game's id, and a listing is read for that game's week (`gameFor`).
- **An open player's page never changes its game by itself** (`panelGame`, review of PR 123). Its game started or gone, it
  says so, keeps his counts, shows no injury status and offers his other game as a button. A moved game is the same one.
- **Each half asks only for its own files.** `choice` and `home` are all the shared pages know of this one.
- Its classes start with `ni-`; it borrows the ticket's looks and none of its code.

## Boosts (`parlay_boost.py`, `bets.js`, `boost_log.py`)

- **A boosted ticket is priced from the market, not the model.** The boost multiplies winnings, not the
  payout. The chance is the two-sided price with the vig removed; a one-sided price gives none.
- Ryan's own limits for placing bets (2026-11-10): no single shorter than −150 (`SINGLES_MIN_AMERICAN`),
  and parlays only with a DraftKings profit boost. The betting rule's range is wider, and separate.
- Legs come from every priced side, one a game, none longer than +100 (`SUGGEST_LEG_MAX_AMERICAN`).
  Measure the no-vig method past +100 before moving that.
- **There is no default promo.** `boost_log`'s five reference promos are a measurement, not a default.
- **Compare a leg by its American price, never by the board's six-place decimal**, nor a product of
  those with a total (`shorter_than`, `own_price`; `shorterThan`, `ownPrice`). Keep the tolerance at 1e-9.
- The Python and the JS copies must agree; `run.js` holds them together.
- **NO BET on a boost is a proof, not an empty search.** `suggest` names the ticket from three sizes. `possible`
  looks at every size and names none, and only its `false` allows NO BET (or too few games, with every league
  in). Otherwise UNAVAILABLE: `league_failed`, `sport_not_covered`, `not_all_tried`, `legs_unverified`. BET is asked first.
- A comparison past its `expires_at` caps nothing: the leg counts at the book's own chance less the allowance.
  The search takes time, so the clock is read once after it, for every end at once, and parlay.js takes down an answer that ran out since.
- The ticket log is write-once per day, promo and kind, with one record per ticket rule, never pooled.
  A void leg is not a win. Tickets share legs, so judge them against the simulated range.
- `bet_board` lists sort by Signal Score. A price never re-ranks them.

## The offer calculator and its journal (`offer-math.js`, `offers.js`, `offer-journal.js`)

- **It describes and never recommends.** The journal never leaves the browser, and no real offer, stake
  or result goes in the repository.
- **Nothing is worked out from figures that don't belong together** (`clash`). Slip figures are held to
  the ticket they were typed for and cleared when it changes. The offer's day is asked in `misfit`,
  and an offer keeps its own day when it is corrected.
- "No ticket fits" needs every ticket tried (`partial`). The journal's words cover both, as an entry does not say which.
- `offerMath.share` is the one place a payout is divided between ticket and boost. **Rounding explains
  less than one point of odds or one cent**, and nothing assumes how DraftKings rounds. A real bet the
  offer does not explain is counted and never split.
- A chance needs both sides at prices under 15 minutes old, and Pinnacle's counts only while the morning's
  snapshot is itself current. The three limits mean three things:
  `maxStake` the stake, `maxExtra` what the boost adds, `maxWin` everything won without the stake.
- The first finished comparison is the one that counts (**Done entering prices**, or the page's own
  current prices). A bet is in dollars only when `confirmed` off the slip. A suggested
  ticket counts once every leg is marked, and never with a game called off.
- **A restore keeps what is here, adds what is missing and says where they disagree.** Don't make it a sync.
- **What the journal reads is what its next save writes back**, so nothing is cut for its number, and a
  stored offer it cannot read is carried along (`unread`). A save the browser refused is never called saved.
- **A copy is written only over what it was read from** (`from`, `upon`). A failed read is not an empty journal:
  nothing is restored or called a backup until it opens. The same offer changed in two tabs is never settled by a guess.
- The 2-point allowance is a sensitivity test, never "a range" or proof.

## NBA player pages (`player-logs.js`, `nba_player_logs.py`)

- **They count past games and say nothing else.** No price, line, projection, expected minutes or matchup
  rating: the running NBA studies bar the last ones this season, and Ryan left the rest for later steps.
- Only games **played** fill "last 5". A night off is listed and counted apart, a zero is an under, and a number
  ESPN left out leaves that market's sample. The sample size is always printed.
- A player is his ESPN id. The club is each box score's own, and a DNP for a club he was not with that night is
  dropped (`drop_ghosts`).
- A box score that cannot be read, or does not add up to the score, is named in `missing` and on the page.
- **A game that may have been a player's is not a night off.** One in `missing`, or one with a nameless line on that
  club's side, keeps its place in the season (`unread`, `unclear`): no streak is counted across it, and a window it
  may belong to says "on file". A listed DNP, and a game not in the box score, still join the games either side.
- The two buttons under the threshold add it to the reader's ticket (`SP.ticket.playerBox`). They name no price.
- Its classes start with `nl-`. `pl-` is Parlay's.
- The daily job's logs step stays **before** the regenerate: nothing goes between the price purchase and the deploy.

## Who's Hot

- It is descriptive: production, minutes and the next game. A recent hit rate ("cleared X in 4 of 5") is
  not a probability, so don't print it as one, and no cut-off for a "role change" has been measured. The
  prop builder is parked until there is a free source of prop lines (Ryan, 2026-11-11).
