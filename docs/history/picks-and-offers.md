# Picks, Parlay, Track record and the offer calculator

> **Archive, not instructions.** Moved word for word from `CLAUDE.md` on December 26, 2026; only the `##` headings that name each note were added.
> Nothing here is kept up to date: a count, a status or an "open" item is as of its own date.
> Current rules are in [`CLAUDE.md`](../../CLAUDE.md), open work in [`docs/backlog.md`](../backlog.md).

How the pages came to work the way they do, review by review.

## Prices and the Track record page

**Prices and the Track record page** (`bet_board.py`, `web/insights/bets.js`; it was the
Bets tab until 2026-12-24, and older notes below still call it that). Both lists
sort by descending Signal Score. Ties use matchup, with lower break-even
first for tied parlay pieces. The ten-point price band describes graded
picks in that sport. At 30 results the record gets `proven=True`, a sample
size label only. It never changes rank and `gap` stays `None`. NFL cards and Bets rows
warn when a starting QB is on the injury report short of Out
(`fetchers.nfl.qb_availability_note`); that warning is **display only**.

## The offer calculator and its private journal (2026-12-24)

**The offer calculator and its private journal (2026-12-24, inside Parlay; `#/offer` opens it
there from inside the app; `web/insights/offer-math.js`, `offer-journal.js`, `offers.js`).** One DraftKings
boost in dollars, with his stake, the offer's stake limit and its two winnings caps,
checked against his slip. Owner-approved as a limited first version. Rules that must hold:

- **It describes and never recommends.** Five readings: positive, positive but gone with
  the allowance, negative, does not fit the offer, not enough information. BET, NO BET and
  UNAVAILABLE stay Picks' words and are printed per leg by `SP.picks.tag`. The owner turned
  down "Worth using (estimate)" on DraftKings' own prices.
- **Corrected 2026-12-24 after the owner's reviewer read `8ed5572`** (all findings
  reproduced there first; browser groups `offer slip` and `offer record`). The lesson: *a
  figure somebody typed belongs to what was on screen when he typed it.*
  - **Slip figures are held to their ticket** (`basis`, `settleSlip` in offers.js). +375 and
    $165.45 left from three legs made two legs worth $27.54, not $5.97, and saved as a bet.
    Each is cleared when what it rests on moves, whatever moved it, and checked again on the
    tap that saves. Never clear by event: the game that starts by itself has none.
  - **Nothing is worked out from figures that do not belong together** (`offerMath.clash`),
    from a stake that is not an amount, or, with the boost, for a ticket that does not fit.
  - **Picks' answer is for Picks' price.** `tag` takes the price printed beside it and will
    not repeat BET or NO BET next to another. The minute timer redraws labels: it must too.
  - **"Highest" is of the tickets checked.** $25 at 100% on up to four legs names three worth
    $15.17; four are worth $15.30 and were not tried. The owner wants it said, not searched.
- **Corrected again the same day, on `d5fb2d9`** (same reviewer, all four reproduced; groups
  `offer limits` and `offer count`). The lesson: *an allowance made for rounding is not an
  allowance for anything else, and "newest wins" is not a rule for money.*
  - **`offerMath.share` is the one place a payout is divided** between ticket and boost, and
    the one judge of whether the offer can have paid it. A typed limit is exact to half a
    cent, and cents over the boost's come from the odds' rounding, so they are the ticket's.
    One allowance of 3% or 50 cents used to cover the limits as well, and $80 typed for a
    $78.25 payout was worth +$0.41 instead of -$0.15.
  - **Refused on the slip is not refused in the journal.** A real receipt that contradicts
    the offer is asked about once and kept on the second tap. Its money counts and is not
    split (`own` and `promo` null): no boost is ever said to have cost $25.
  - **The payout rests on the total odds typed too.** With no legs they are all there is.
  - **A restore keeps what is here, adds what is missing, and says where they disagree**
    (`meet`). The newer copy used to replace the other whole, bet and all, and a bet in an
    older file was "already here". Don't make this a sync.
- **And a third time, on `ebb2f9d`** (three findings, all reproduced; same two groups). The
  lesson: *a tolerance has to come from what it is for*.
  - **The 3% or 50 cents is gone. Rounding moves a printed number by less than one, whichever
    way it goes, and that is the whole allowance** (`apart`, `reach`): the total typed less
    than a point from what the legs make; the payout what the terms pay a point either side of
    that total, the boosted odds on to the next whole number, and a cent. With 10% on $25,
    $80 had passed for $78.08; $3.60 for $3.12 on $1; +193.42 for the +200 an offer needed.
    It was too tight as well: held to $5 it refused $78.50, which is what a book that takes the
    boosted odds up to the next whole number would pay.
  - **Nothing here assumes how DraftKings rounds.** It was not known then. Since 2026-12-26
    its own articles show a parlay's total rounded DOWN (33 of the 34 that can tell; evidence at
    `parlay_boost.own_price`), never to the nearest. The allowance was not narrowed: how it
    rounds BOOSTED odds and the payout is still unseen. The lowest total odds are met by the
    total DraftKings shows, never by one worked out here a fraction below.
  - **A bet the offer does not explain is counted and not split**, whatever is wrong with it:
    the payout, the stake, the lowest total (+200 where it needs +300 credited the boost $25),
    its legs, or odds its legs do not make. `split` judges it from the bet and the terms at
    every read, so no flag is stored.
  - **That prices were typed is a fact of its own** (`began`, the first time), not read off a
    preview: with no ticket that fitted there was no preview to read, and the offer came back
    from a resume or a reload as "no current prices were typed". The prices are never kept.
- **A chance needs both sides at prices under 15 minutes old.** Most visits have none, so
  it names games to look up and asks for the prices. It still says what a ticket pays and
  needs. Pinnacle's chance is used only while the morning's snapshot is itself current:
  retyping an unchanged DraftKings price at 5 PM must not bring it back.
- **Three limits, three meanings**: `maxStake` on the stake, `maxExtra` on what the boost
  adds, `maxWin` on everything won without the stake. A cap changes which ticket is best,
  which is why this is not `suggest` in bets.js. With no cap the two must agree, and a
  check holds them to it. `suggest`, `parlay_boost.py` and `boost_log.py` did not change.
- **The 2-point allowance is a sensitivity test**, never "a range" or proof.
- **The journal never leaves the browser** (`localStorage`, key `sp.offers.v1`). This
  repository is public: no offer, stake or result of his may be committed, logged or put
  in a fixture. A check fails on any request the page makes.
- **It lost offers past 2,000 until 2026-12-27** (the independent review, backlog 77). `book` read the
  first 2,000 and every save writes back what was read, so number 2,001 was saved, reported as saved
  and deleted by the next save, an export's included. There is no count now, only the browser's storage. The
  same read-then-write lost more, all reproduced with made-up offers: an offer's log past 60 lines,
  20 legs and 40 marks; a stored offer the page could not read; a journal it could not read, when there was no
  room for the copy it said it had made; and another tab's save, after a refusal in this one.
  The first fix joined a stale copy in as a restore would, and the second review (same day) broke it: an
  unrelated unsaved offer put another tab's lost bet back to won, a failed read counted as a look at the
  journal, and a restore or an export begun on one saw an empty journal. So a copy now keeps the stored
  text it came from, only its own changes go on what is stored now, and the same offer changed in both
  is refused: export, reload, restore, where the usual rules say what differed.
- **The first finished comparison of an offer is the one that counts**, with its source, and
  "nothing fits" is one (`final`). The page's own current prices finish it by themselves
  (`by: page`, the independent morning benchmark). Typed prices are a preview until he taps
  **Done entering prices** (`by: done`): they come a game at a time, and HOU, LAL, STAN, LIB
  counted $4.25 where STAN, LIB, HOU, LAL counted $5.73. Done waits for every game started
  and counts only what was on screen. An offer never marked done is in the summary as that.
  A later answer is kept beside it (`latest`) and is in no total. Nothing is saved after its first game
  or the offer's end, whichever is sooner, and one dated later is dropped, on a restore too.
- **A bet is in dollars only when `confirmed`**: stake, odds and payout all typed off the
  slip. Anything else is used, unsettleable and in no total until he types them.
- **A suggested ticket counts once every leg is marked, and never with a game called off**,
  win or lose. How many are not settled is printed beside the total. Bets and suggestions
  are settled by separate taps. The same ticket counts once; tickets sharing a game are one
  set. Winnings are split in cents once (`offerMath.split`).
- **`tools/verify/offer_fixture.json`** is the real board of 2026-12-23 at 5:04 AM ET. On it
  the reviewer's figures, worked out before this code existed: ORST + UL $5.92 and $3.74,
  with LIB $6.31 and $3.14, and $2.18 with the extra capped at $25.

Open on it:
- **Not used on a real iPhone yet**: the share sheet, the date field and Safari deleting
  saved data were checked in Chromium or not at all.
- **An independent chance lasts about 12 to 14 minutes a morning** (12-24 to 12-26). Any other time it is
  DraftKings against itself. Typing a second book's two prices would fix that.
- ~~Terms are typed in two places.~~ **One since 2026-12-24**: the calculator's offer is the
  one on the parlay, and Picks' verified answer to a boost reads it too.
- **Two readings of the small print are assumed**: lowest total odds is before the boost,
  and a cap on total winnings leaves the stake out. No real offer has been read yet.
- **A wrong sign on a near-even game is not caught** (+105 and −113 is a possible pair).
- **Done is his to tap, and he has seen the answer by then.** He can add games until one looks
  good, or leave a poor one unfinished. Nothing has been played, so it is not hindsight, but
  the counted tickets are "the best of the games he chose to price": `from` and `of` are kept
  with each and the unfinished are counted. Read a record with many unfinished as partial.
- **A bet or a pass saved without Done has no counted comparison.** The page warns first. He
  may prefer that saving the bet finishes it; that is his call.
- **How DraftKings rounds a payout or boosted odds has not been seen.** A total before the boost
  has (2026-12-26, 76 three-leg parlays and a two): the plain product rounded down, legs not rounded first
  (two-place legs explain 40 of 77 printed totals, whole prices 74). If a longer ticket ever does
  come out more than a point off, the slip says so and will not save it; "I used it" in the
  journal takes it. The first real slips settle this. A payout UNDER the terms is still taken, with a warning, as agreed
  before: a limit nobody typed does that, and it can only lower the estimate.
- **A mark or result cleared here comes back from a file that has it**, and one offer entered
  on two phones is two offers.
- **Correcting an offer's terms starts its comparison over** (logged in the entry, and only
  before the first game).
- **`boost_log.settle` still counts a void beside a loser as a loss** (docs/backlog.md 11).
- **Underdogs, kept for later, on purpose not used.** On 17 stored mornings (12-03 to
  12-23) with a 50% boost, two legs up to +200 were stated at +34.9% per $1 (+22.1% with
  the allowance, cashing 18%) against +26.3% (+17.2%, 30%) for two legs up to +100. The
  allowance has never been measured past +100, and proportional de-vig over-rates sides of
  +200 or longer by 1.4 points. Measure that before moving `SUGGEST_LEG_MAX_AMERICAN`.
- Deferred by the owner: overlapping-ticket optimization, the chance that every ticket
  loses, reading offers automatically, bonus bets, same-game parlays, other books.

## Two questions in five seconds (2026-12-24)

**Two questions in five seconds (owner, 2026-12-24; `picks.js`, `parlay.js`).** "Who should I
pick?" and "What's the suggested parlay?", on an iPhone. The app opens on Picks, which has two
halves, Winners (`#/picks`) and Parlay (`#/parlay`). Bets left the tab bar: followed inside the app,
`#/bets` opens Parlay, `#/offer` the boost calculator in it, and the records are on `#/record`. **A cold
launch lands on Picks whatever its address** (`shell.js`, `start`; true of every tab before too), so a
bookmark of `#/bets` does not open Parlay. An earlier report said old links all did. On the Christmas
Day slate at 390 px, no boost entered, Picks and Bets were 5.7 phone screens and 954 words;
Winners and Parlay are 2.3 and 313. With a 50% boost: 7.4 and 1,066 against 2.6 and 390. Front end only: no
Python, payload, record or study changed. Rules that must hold:

- **One chance a game, the recorded one**: `sides[k].market`, the books' average, DraftKings'
  own as the fallback. A DraftKings-only number was proposed and **the owner refused it**: the
  page must show what `decision_log` grades.
- **A label is a reason** (`WORDS` in picks.js, by `code`). UNAVAILABLE is not printed anywhere;
  it is still the word on record, in `data-status`, beside `data-code`. A new code in
  `prediction_cards.py` needs words, or the browser suite fails.
- **"No bet at 5:04 AM" needs `bet.then`**, which Python writes only when everything had been
  checked. Never infer one from a time or a price.
- **Green is a verified BET and nothing else.** A positive estimate is not green.
- **The suggested parlay** is the likeliest ticket of the day's likely winners, one a game, whose
  WHOLE return is 2x the stake (or 3x, 5x). `likeliest` is exact: a check holds it to trying
  every ticket. It is never forced, never a bet, and has **no record**: do not print one. An
  18-ticket replay done while designing it used DraftKings-only chances and says nothing.
- **A gain names the time of its odds** ("at 5:02 AM odds"), because most are hours old.
- **Verified and estimated stay in two boxes.** The boosted ticket on screen is this page's
  estimate. The other box is `SP.picks.boost`, which `decision_log.boost_answer` mirrors, and
  its ticket is often a different one: its heading says so. A cap on winnings, which that
  search never sees, can take its BET away (`limits`) and can never give one.
- **Corrected 2026-12-24 after the owner's reviewer used `579e813` on that morning's prices**
  (all reproduced; browser group `parlay offer`, on `christmas_eve_fixture.json`). The lesson:
  *a rule kept by not listing something is not kept*, and *an answer is for the prices it was
  given at*.
  - **The offer's day is asked in `offerMath.misfit`**, so the ticket, the slip, the question
    before a receipt is kept, and who gets the winnings all have it. It was kept only by hiding
    other days' games, and a ticket made by hand put December 24's boost on Christmas.
  - **An offer keeps its own day when it is corrected** (`dayFor`). Changing the stake with
    another day on screen used to move it, unsaid.
  - **A receipt the offer does not explain takes the slip's teams with it** when they make the
    odds typed; a bet with no teams was credited to the boost. One saved without teams is still
    split on its money alone.
  - **A price typed for a game behind a verified answer, either side, or a slip of that ticket
    that disagrees, withdraws it** (`withdrawn` in parlay.js). It only takes away. `SP.picks.boost`
    is never told of a typed price: Python mirrors it. Typing the checked odds again brings the
    answer back until it expires; another game's price does nothing.
  - **Capped figures are worked out before the answer is**, expired ones too.
- **Corrected again the same day, on `0401c29`** (same reviewer, all reproduced; same group). The
  lesson: *a whole number off a slip is held to a ticket by rounding, and money by the cent*.
  - **The payout on the slip decides** (`SP.offers.against`), at the checked chance. The page
    compared what the typed ODDS work out to with the exact ones: +226 for +225.81 kept BET over
    a slip paying $65.28 on $17, which loses, and +330 for +330.44 took BET from the page's own
    $59.53. Whether figures belong together is still `offerMath.share`'s and `clash`'s to say.
  - **More than the stake, never the same** (`beats`, `leastBack`, `leastOdds`): one line for the
    withdrawal and for the least the page says to take. $65.36 on $17 beats it and is +284.47;
    the least whole-number price is +285. Print both, and don't derive one from the other.
  - **A BET is good until its prices or its offer run out**, whichever is first, and goes on the
    second (`runsOut` in parlay.js), not at the next tick of a page timer.
  - **A BET is described by the figures it was judged on** (`checkedBoost`; his next review, of
    `a3e6ed7`). With the extra held to $10, $15 and $17 on the slip were worth +2.1% and +0.05%
    and the box said the offer's +10.8% and $38.45 on $10. The slip's stake, payout, odds, return
    and least payout go together or not at all, and the offer's are named as the offer's.
- **`SP.bets.suggest` stays though nothing draws it**: it is `parlay_boost.suggest`'s copy, the
  verified answer is built on it, and the morning's reference log grades the same search.

Open on it:
- **Not seen on a real iPhone.** Checked in Chromium at 320 to 440 px.
- **Odds are as old as the last deploy**, and the comparison is from 5 AM. Refreshing ESPN's
  prices from the page, and logging the suggested parlay each morning, were both deferred.
- **Games are taken as independent**, and nobody has measured the suggestion.
- **"Best value" and "bankroll growth" tickets are no longer drawn.** They are still logged.
- **A single game's label on Winners is not withdrawn by a typed price.** It is for the odds
  printed beside it, and the slip already refuses to repeat it beside others (`tag`).
- ~~A −155 floor refuses a leg at −155 in the verified search.~~ **Fixed 2026-12-26**: the leg's
  American price decides (`parlay_boost.shorter_than`, `shorterThan` in bets.js), because the
  board's decimal is rounded to six places. **Never compare that decimal with an exact price,
  nor a product of them with a total** (−300 and −200 paid "under +100"; `own_price`, `ownPrice`,
  the same day). The tolerance stayed at 1e-9: at 1e-5 it lets in tickets that are short.
- **When an offer ends, the page drops the boost and the reason is folded away**: "That offer has
  ended" is inside the closed calculator.

## The Picks tab (2026-12-22)

**The Picks tab (`prediction_cards.py`, `web/insights/picks.js`, 2026-12-22).**
One card per game, answering who should win and whether to bet as two separate
questions. Display only: it reads finished scores and prices, and `data.json`
gains `insights.picks`. Rules that must hold:

- **Every chance names its owner.** The NBA and college have no validated chance
  of ours, so theirs is the market's, in words, on the card. The Signal Score is
  "x/100, a strength rating" and never carries a percent sign.
- **BET is hard to earn and lapses.** A DraftKings price in −250..+100,
  confirmed within 15 minutes, with value left against Pinnacle AND the average
  of the other books after `ALLOWANCE` (2 points) comes off each. Our model
  disagreeing with the market is never a reason. In real use expect none: 0 of
  78 sides on the 12-20 replay.
- **The books' average is used only while DraftKings' price is unchanged since
  that snapshot.** An average from before a quarterback was ruled out, against a
  price from after it, prints a large value that is not there.
- **UNAVAILABLE says which thing is missing, each by its own code (2026-12-23).**
  `no_pinnacle`, `no_draftkings` (it had no price when the others were bought),
  `prices_disagree` (it has moved since), `comparison_expired` (the oldest price is
  over 15 minutes old), and `price_not_confirmed` for the rest: the page could not
  read DraftKings' price again. That last one used to cover any reason: on 12-23 six
  NBA games Pinnacle had not priced blamed DraftKings. The 12 sides on file keep that
  code, and their row's empty `market.pinnacle` tells them apart. Decided by
  `prediction_cards.stands` and `missing`, **never in `bet`: it is in the fingerprint of
  `no-allowance-2` and of the price study**, and editing it suspends both. `gap` and
  `consensus` are in the dated rule's own digest (`test_learning_report`).
- **Three words, one meaning each (owner, 2026-12-22), for singles, boosts, the
  site, the record and the reports.** BET: every requirement checked and met. NO
  BET: everything needed was checked, and it failed. UNAVAILABLE: something needed
  is missing, expired, contradictory or unconfirmed. So NO BET needs the same proof
  as BET (another book, DraftKings' price unchanged, 15 minutes), lapses with its
  prices, and leaves its last answer beside it (`then`). `prediction_cards.LABELS`
  is the version of these meanings; `RULE` did not change (400,000 made-up cards,
  the same ones a BET).
- **Only Picks recommends.** The Track record page is not advice: every row repeats Picks' word
  for that side, tickets are "Hypothetical", and `SP.picks.boost` answers the same
  promo above them, by the function `decision_log.boost_answer` mirrors.
- **Two models, two names.** "Win Model" is the NFL's chance, "Signal Score" the
  0-100 rating. Never "our model". `card["split"]` is set only when both name a
  winner and they differ, and Picks, Track record and Games all print it.
- **A boost needs terms typed today and prices under 15 minutes old, and each
  leg meets a single's standard**: another book behind its price, the lowest of
  its references as its chance, and the allowance off that. On the fixture the
  ticket is worth +10.5% here against the +24.1% the reference search states. The first cut put
  PIT −142 on a BET ticket while PIT's own card said no other book could vouch
  for the price.
- **No guess stated as a fact.** The first cut listed "JAX's starting
  quarterback is out" as a reason on the card that called him unverified, though
  every field was right. The final previews found it again on NE at NYJ, whose
  only evidence was week 15's status carried forward. Read the drawn card.
- **A factor must read the way it points.** Today's NFL fit gives the defense the
  opposite sign, so no defense reason is printed for the NFL.

Open on it:
- **BET cannot appear on most visits.** Prices are bought once a day, and a
  comparison is good for at most 15 minutes from its oldest price stamp ("How a
  comparison runs out", below). Since the three
  words were fixed, NO BET cannot either: the rest of the day is UNAVAILABLE.
- **The allowance and the records were measured on closing prices**, and the
  average is taken from the morning's.
- **It does not read the independent reviewer** (`experiment/review.py`, in
  the forward test's pinned commit and not on `main`), on purpose while that is on trial. The "Against" line has its own,
  simpler rules.
- `MARKET_HISTORY`, `MODEL_HISTORY` and the rest are frozen counts. Re-run
  `experiment/research/card_history.py` after a season, and after any refit that
  moves the win model.

## One standard for every performance figure (2026-12-22)

**One standard for every performance figure (`evidence.py`, 2026-12-22).** The learning
reports counted a return only at a price somebody could have had (0 of 401 picks), and
the site still printed ROI for the same picks. What the review of every tab found:

- **The ticket record's headline was "+36% per $1"**: 16 winners among 60 tickets for
  promos nobody was offered, where luck alone reaches −55% to +121%. The return is now
  inside the fold, beside that range.
- **"Record at listed odds · W–L & ROI" and "lost money in every league".** Nobody staked
  anything. The wins now sit beside what the prices needed, with the return beneath, labelled.
- **"Unproven" vanished at 30 picks**, so every other row looked proven. Now "too few to
  judge" under 30, and only a count above.
- **The Win Model's history read as live since 2015.** It is a replay, and says so.
- **The ticket builder multiplied past win rates into a second chance** ("18% from
  records"). Removed; the market's chance is the one shown.
- **Model comparison put filters on results already known** in a column headed ROI.

Open on it:
- **The verified record is empty**, and stays so while no bet qualifies.
- **The archived replays (`docs/replays/`) do not carry what their prices needed**, so
  those rows show wins alone. Rebuilding them would add it.
- Older notes in this file still say ROI. They are history and were left.

## Every tab says when its data was built (2026-11-16)

**Every tab says when its data was built (2026-11-16, `web/freshness.js`).**
Owner: "I need a last update time stamp on all relevant pages so I know I'm
playing with stale data." Who's Hot (header and player page) and Games, Bets,
Players and Teams (under the title) show one stamp from one rule:
"Updated 9:05 AM ET · 1 hr ago" when the data was built on today's Eastern
date; **amber "Not updated today · last Fri 4:35 PM ET"** once it is from an
earlier Eastern day; red at two days or more.

- **The rule is the slate day, not an age.** On 2026-11-14 GitHub held all four
  morning updates until 11:26 AM ET; Friday 4:35 PM data was only 19 hours old
  at 11 AM Saturday, so the old 24-hour rule called it fresh while the Bets tab
  had silently dropped Friday night's started NBA games.
- **Ticks by itself** every 30 seconds, so a tab left open goes amber at
  midnight Eastern without a reload. Data re-fetches on a tab switch after
  10 minutes, as before.
- A new local script: it is in `index.html` (after `sport-state.js`) and in the
  deploy's copy list and cache-bust loop.
- Pinned by the browser suite's `freshness` group (23 checks; sabotaged 8 ways).

Open on it: **the stamp tells you the data is stale; it does not fix it.**
~~A trigger independent of GitHub's scheduler is the fix~~ **`clock.yml`
(2026-12-06) dispatches the crons on time from inside Actions**, which needs
no outside service or stored token. It still depends on Actions running at
all, and its own restarter crons are as late as the rest.

## The Bets tab opens on the soonest day with bets (2026-12-06)

**The Bets tab (now Track record) opens on the soonest day with bets (2026-12-06; owner: "I want
this to give me bets every day").** One chip per Eastern day on the board
(Today, Tomorrow, Sun), then All, then the sports; the page opens on the first
day with a game still to start and builds its tickets from that day's legs. A
day with no ticket says whether the whole board has one ("tap All"). This
**replaces the owner's NFL default of 2026-11-11**, which on a weekday listed
only games days away; the NFL rule is kept only for a board whose rows carry
no start instant. The reader's own tap is never overridden by a re-render
(unless the board no longer has that chip). Pinned by the browser group
`bets by day` (11 checks, sabotaged 6 ways).
