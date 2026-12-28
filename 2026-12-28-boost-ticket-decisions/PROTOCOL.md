# Protocol: does a second book improve boosted-ticket decisions?

Written on December 28, 2026, before any ticket was scored under the rules below. What was looked at
first: the code, earlier findings, and how many games and books each morning has (no values, no results).
**Everything here is exploratory.** The price log for these dates has been used before, by
`tools/boost_replay.py` among others, so nothing below is an untouched test.

## Already known, not repeated

- `docs/roi.md` (December 19): over 60 settled reference offers, Pinnacle picked a different ticket on
  38, won 13 against 11, and the difference in return ran from -198.5 to +216.9 points. Results alone
  could not separate the two.
- `docs/history/betting.md`: 0 of 2,665 prices cleared the single-bet rule. No-vig methods agree to
  within half a point between -250 and +100.
- What is new here: a judge that is neither DraftKings nor Pinnacle, the value of checking one ticket
  only, realistic caps, and a free alternative.

## Data and protected work

- `data/line_prices.jsonl` on `main`: captures and games dated **December 3 to 21, 2026** only.
- December 23 and 24 are used once, to check the reviewer's 14 scenarios, from the two committed test
  fixtures, prices only. No result of those games is read and they enter no other figure.
- DraftKings' later price: `data/nba_prices.jsonl`, and for football the games store in git history,
  same dates, last one before the start.
- Not read: `claude/forward-test-data`, any model output, any forward-test, `no-allowance-2`,
  price-study or incremental-value answer. The incremental-value plan's regressions are not run, not
  even on older games. Its first counted day is December 27.

## Boards

- **Same-day (main):** the first capture of each morning, games of that Eastern day, both DraftKings
  and Pinnacle priced both ways. One board a day.
- **NFL week (secondary, prices only):** every NFL game on a morning's capture. The same games come back
  each morning, so the cluster is the NFL week and there are only a few.

## Who picks (a leg's chance; price paid is always DraftKings')

Proportional no-vig throughout unless said. Legs up to +100, one side a game, the calculator's sizes.

| Name | Chance |
| --- | --- |
| DK | DraftKings' own two prices (today's fallback) |
| PIN | Pinnacle's |
| DK-power | DraftKings', power method (free) |
| MIX | average of DK and PIN |
| FD | FanDuel's (a book Ryan could really look up) |
| VETO | DK's ticket, passed if PIN says it is worth nothing or less |
| SHORT | best by PIN using only the games in DK's five best tickets |
| CARRY (NFL week) | DraftKings' price now, moved by yesterday's Pinnacle-DraftKings gap in log odds (free) |

## Who judges (never the picker)

1. **Main: the average no-vig chance of the eight surveyed books**, at least five needed. Neither
   DraftKings nor Pinnacle is in it. For FD, FanDuel is taken out as well.
2. DraftKings' last price before the start.
3. Results.

None is the truth. Books copy one another and probably Pinnacle, which favors PIN under judge 1.
DraftKings' own habits last from morning to close, which favors DK under judge 2. Results favor nobody
and are very noisy. **A benefit is called established only if 1 and 2 agree and results do not
contradict it.**

## Offers

- **Reference (main):** the five reference promos in `boost_log.py`, 50%.
- **Realistic grid (secondary):** boost 20, 30, 50% x (exactly 1 leg; 2+ at +100; 3+ at +300; 3+ at +300
  with no leg shorter than -200; 4+ at +300) x boost adds at most: no limit, $25, $10. Stake $25, the
  figure public descriptions of these offers give most often. A stake limit alone only scales dollars.

## Main measure and what would matter

Value per $1 under judge 1, PIN's ticket minus DK's, averaged over the offers of a day, then over days.
95% range from resampling whole days (10,000, seed 17), with a sign-flip test because there are few days.

**Worth it means at least 2 points per $1 ($0.50 on a $25 ticket).** That is my judgment of what repays
looking up a full board, set before seeing any value.

- Range above 0 and average at least 2 points: material.
- Range above 0 and average under 2 points: real but small.
- Otherwise: not settled.

**Checking one ticket "captures most"** if VETO, or SHORT, keeps at least 70% of the full gain.

## Also reported

- How often the ticket changes, next to how often it changes between two random halves of the eight
  books. If two equally good sources disagree as often, a change is not evidence of anything.
- What each picker claims for its own ticket minus what the judge says (selection bias).
- Sign changes: DK's ticket worth nothing or less under the judge, with and without the 2-point allowance.
- Calibration: log loss, Brier, and winners on the same games, DK, PIN and the eight books.
- Hypothetical returns, and how many offers a real 2-point gain would need.

One main comparison. The rest is description, counted in the report, with no claim from any single
range. Stop there: no tuning, no extra variants after seeing results. Any departure is listed.
