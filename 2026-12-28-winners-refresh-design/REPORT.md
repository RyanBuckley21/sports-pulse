# A free price refresh for Winners: design assessment

December 28, 2026. Design only. Nothing on the site, in a workflow or in a protected study was changed, and no game result was read.

## Recommendation

**Leave Winners as it is.** A refresh can be built free and safely, but it would rarely change a decision, and the games where it would are ones the page already lists as close calls.

If Ryan wants it anyway, build option 3 (one number, a mark only when something meaningful moved, details behind the tap), for the NBA only, from a file the repository already commits every hour. Do not build two numbers side by side. That was my own proposal, and the measurements argue against it.

## What it would change

Morning DraftKings price against the last one before the start, both without the book's cut, games to December 21:

| | Games | Favorite changed | Moved 5+ points | Either |
| --- | --- | --- | --- | --- |
| NBA | 105 | 8 | 17 | 22 |
| NFL | 37 | 0 | 0 | 0 |
| College | 17 | 0 | 0 | 0 |

- The eight favorites that changed began at 50, 51, 51, 51, 51, 52, 55 and 57%. Every one was already under "Close calls, under 60%".
- At 5 PM ET, against the price then standing: 6 of 98 NBA favorites had changed and 8 had moved 5 points or more.
- **Best case for picking winners:** if the later price were exactly right, following every changed favorite adds 0.2 to 0.5 right picks per 100 NBA games at the hours from 11 AM to 5 PM. That is an upper-end arithmetic figure, not a measured gain.
- **Betting:** a refresh cannot produce a BET, which needs other books at the same moment. The DraftKings slip already shows the current price, and the offer calculator uses the prices typed into it.

ChatGPT's NBA counts (7 changed favorites and 15 moves of 5+ points in 98 games) use a slightly different set and agree in substance. The football samples are small: none in 54 games does not mean never, and a late quarterback change is the obvious case.

## Options compared

![Three options at phone width, with invented teams and prices](options.png)

| | 1. Leave alone | 2. Two numbers | 3. Mark plus tap |
| --- | --- | --- | --- |
| Main screen | One number | Two numbers on every row, usually nearly the same | One number. 22 marks in 17 days, on 11 of them |
| Height of the four-row mockup | 323 px | 398 px | About one extra line for each marked game |
| Can mislead | The morning favorite can be out of date | The first number averages other books and the second is DraftKings alone, so they differ even when nothing moved | "No mark" can be read as "no movement" unless the recheck time is shown |
| Record | Untouched | Untouched, but two numbers invite "which one counts?" | Untouched |
| Upkeep | None | A second source on every row | A second source, matching, failure states and tests |

Replacing the number live was rejected: the page would drift further from what is graded.

## Reliability and freshness

- **ESPN read by the phone, my earlier idea, is not dependable.** From the live site's own origin, a phone-sized Chromium was refused: HTTP 403 from ESPN's edge network, with no permission header, so the page learns only that it failed. A plain `curl` from the same machine succeeded. The refusal may be aimed at cloud machines and not happen on a home or mobile connection. I did not try to get around it, and I could not test Safari on a real iPhone.
- **A better source exists.** `data/nba_prices.jsonl` is committed hourly by a job that already runs. The same browser read it from GitHub in about 0.2 seconds on most loads (one took 16), about 60 KB compressed. From December 7 to 21 it had 274 runs with no failed request. At noon, 3 PM, 5 PM and 6:30 PM ET it listed every NBA game still to start, and its reading was typically 6 to 36 minutes old and at worst 97. It costs no credits and needs no workflow change.
- It covers the NBA only, which is where all the movement was.

## The recorded number

The number on the page already stops matching the graded one during the day. When a later scheduled build finds that DraftKings has moved, it switches from the average of other books to DraftKings' own chance. From December 22 to 26, 44 of 49 games with a later page on file ended up showing a different whole percentage from the one graded (those days include extra builds from development, and I did not count how large the differences were). The record itself is safe: it keeps the first page of the day. This is existing, intended behavior, but **the page does not say so**. It deserves one plain sentence behind the tap the next time that file is changed for another reason. It does not justify a release by itself.

## If option 3 is chosen

- Mark a game only if the favorite changed ("Ridge is now the favorite") or it moved 5 points or more. Dropping below 60% adds nothing the reader can act on.
- Compare DraftKings with DraftKings. Never compare the other books' average with DraftKings.
- Never change the number, the named winner, the order, the bet label, Parlay, the calculator or the record.
- Show the recheck time. If the file is missing, older than two hours, or does not list the game as priced, say "not rechecked", never "no change". The file writes a row only when a price changes, so "unchanged" must come from its run rows.
- Drop the mark when the game starts. No comparison with our models beside it.
- About one small file and its tests, by normal pull request. No paid credits.

## Strongest objection to doing nothing

About one NBA favorite in 16 is wrong by late afternoon, and the page still names the morning team as likelier. A page that answers "who should I pick?" should arguably not do that when a free, tested source could correct it. My answer is that these are near coin flips and the page already labels them so. If Ryan usually makes picks after about 3 PM, option 3 becomes reasonable.

## Limits

- 17 days, one book, and three leagues of very different size. The rates could be off by half or more.
- "Exactly right" for the later price is an assumption that favors the refresh.
- The first draft of block B counted only games with a price change in that hour and so overstated movement. It was corrected before this report.
- Browser tests used Chromium only.
