# Is our odds log allowed to be public, and where else could it live

Written 2026-12-22 for the owner's decision. Nothing here is built. I am not a lawyer:
this is a careful reading of the provider's page, not advice.

## The answer

**Probably allowed, not certainly. Ask them; it is free.** Until they answer, the raw
file is the one part of this project I would not defend as clearly inside the terms.

The Odds API's terms (updated August 31, 2026) say both of these:

| Allowed | Not allowed |
| --- | --- |
| "Storing our data and retaining it indefinitely" | "Do not resell, repackage, or redistribute our data as a standalone data product. This includes, but is not limited to, offering our data through your own API, data feed, **downloadable files**, or any other format **intended to serve as a source of raw data for others**." |
| "Displaying our data in a UI, website, or mobile app, including for commercial use" | |
| "Using our data to train statistical and machine learning models" | |

They add: "We mainly prohibit reselling the data as a raw data feed, i.e. a competing
product." And if they suspect a violation they may revoke the key.

**Reading it for us:** the site and its picks are a display. The log is there to keep our
record honest, and nobody is offered it.

**Reading it against us:** `data/line_prices.jsonl` is a downloadable file of raw prices
from ten books, about 750 KB and 1,000 lines so far, in a repository anybody can read. The
rule turns on what it is intended for, and a stranger can only see what it is.

**The later checks would add to it**: `data/price_checks.jsonl`, the same kind of rows.
`data/closing_prices.jsonl` is not theirs: it is ESPN's record of DraftKings' last price.

## What to ask

> Hello. I run a small free website that shows sports picks, using your free plan. To keep
> its track record honest, the code repository is public, and it includes a log of the
> prices each pick was judged against: about ten bookmakers' moneylines for each game, one
> to three times a day. It is not offered as a data product or feed. Is that within your
> terms, or would you like the raw log kept private?

Send it to team@the-odds-api.com. I have not sent anything.

## If it has to be private

| Option | Cost | For | Against |
| --- | --- | --- | --- |
| **1. A private repository for the raw files** (my choice) | $0 | Append-only history stays readable and checkable. A key that opens that one repository, held as a secret | One more secret. If it breaks, the page loses its price comparisons that day |
| 2. The same files, encrypted, where they are | $0 | No second repository | Nobody can review a change by reading it. Lose the key, lose the record |
| 3. GitHub's build storage | $0 | – | Files expire, and those of a public repository are not private |
| 4. Stop keeping raw prices | $0 | Simplest | The record could never be checked again, and no test could be rerun |

Three GitHub facts there come from general knowledge, because its help pages could not be
opened from here: free private repositories, keys limited to one repository, and how long
build files last. Confirm them before building.

**How option 1 would work**

1. The jobs that buy prices write the full rows to the private repository.
2. The public repository keeps what a reader needs to check us: the game, the time, the
   DraftKings price, Pinnacle's chance, the other books' average chance, and a fingerprint
   of the full row. The fingerprint proves later that the private row was not changed.
3. The page, the reports and the replays read the private files through the same key.

**What stands in the way**

- **The forward test reads `data/line_prices.jsonl` from the public address**, in code that
  is frozen while it runs. Move that file and its market average goes blank. It is a
  benchmark there and not an input to any model, so no prediction would change, but the
  comparison would. **So the morning's file should wait for the provider's answer**, and if
  it must move, the forward test needs a new version first.
- The later checks' file has no such reader and could be private from its first day.
- **Old prices stay in the public history** until it is rewritten. Rewriting it would break
  the links every record here rests on, so I would do it only if they ask for it.

## What I recommend

1. Send the question before switching the later checks on.
2. If they say yes, change nothing.
3. If they say no, or do not answer within two weeks: put the later checks' file in a
   private repository first, then plan the forward test's new version and move the morning's.
