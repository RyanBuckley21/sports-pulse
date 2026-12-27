---
paths:
  - "line_shop.py"
  - "price_checks.py"
  - "price_study.py"
  - "closing_prices.py"
  - "nba_price_capture.py"
  - "tools/price_availability.py"
  - "tools/verify/price_*.py"
  - ".github/workflows/*price*.yml"
  - ".github/workflows/follow-bets.yml"
  - "learning/price_checks.json"
---

# Buying, storing and comparing prices

Invariant 14 in `CLAUDE.md` is the credit budget. Evidence: `docs/history/betting.md` ("Line shopping")
and `records-and-experiments.md` ("Later price checks"). Whether the raw log may stay public is an open
question for the provider: `docs/odds-data-storage.md`.

## The daily capture (`line_shop.py`)

- One call per sport per Eastern day. Pinnacle is the reference and DraftKings the only book offered.
  Eight more are surveyed on the same call: **logged, never offered**. An eleventh name raises.
- A comparison lives 15 minutes from its **oldest** input (`QUOTE_TTL`): DraftKings' own stamp,
  Pinnacle's, or the page's last look. It ends at the start of the game.
- Edges only for sides Pinnacle prices −250 to +100. Outside that the no-vig method is off by more than
  the edges are worth.
- **Price snapshots are display only.** Never use one for a live edge, a minimum, a ticket, a paper
  decision or a return.
- Don't use Kalshi's data here: its developer agreement forbids storing or showing it.

## The later checks and their 30-day study (built, switched off)

- `line_shop.extra_checks.active` stays `false` until Ryan switches it on. Ask the provider about the
  public log first. **Day 30 ends all of it**, the owner's button too, and there is no extension: going
  on is a new study.
- **The plan and the arithmetic are fingerprinted** (`price_study.method`). Editing a function it lists,
  `prediction_cards.PRODUCTION` or `learning/price_checks.json` suspends the study. Before its first
  day, file a correction (`price_study.py --register` adds a row). After that it is a new study.
- Two workflows on purpose: the clock takes any run since a slot as that slot's run, so a tap at 12:01
  would have cancelled noon.
- The job checks out `main`, never its own commit, or a queued run would buy twice. `check` asks `due`
  again before every paid request.

**Missing was read as an answer in every fault found here.** So:

- **A label is not evidence.** A bet or answer belongs to a check only when that check's receipt has the
  game, DraftKings' price for the side, Pinnacle's chance and an earlier time (`decision_log.purchase`,
  `price_checks.held`). What can't be named stays on record and in no comparison.
- **A check counts only when it is whole** (`decision_log.looks`). A 5 AM answer is held to what it was
  for too (`wanted`).
- **Nothing after a purchase may raise** (`line_shop.bought`): a bad event costs that event, a bad
  answer that league. `line_shop.Purse` keeps the provider's balance apart from our own estimate, and
  a league whose cost is unknown is not bought twice.
- An empty league is not a day off until something says so (`insights.games_failed`, `not_loaded`).
- **Added is not missed.** A bet was missed at 5 AM only if that day's 5 AM page had a verified NO BET.
- `learning_report.one_look` keeps these pages out of the registered rule tests.
- In a test, never read `extra_checks.active`: use `price_day.OFF` and `price_day.ON`.

## Stored prices

- ESPN drops a game's line when it ends, so a missed pre-game price is gone. `nba_price_capture.py` is
  capture only, and its rows are **not** filtered by the counted-game rule: a reader must filter them.
- An average at the close says how many bets it rests on. The registered tests never read the closing
  prices filled in afterwards (`closing_prices.fill`).
