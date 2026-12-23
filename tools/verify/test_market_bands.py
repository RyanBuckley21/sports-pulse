"""Regression tests for signal_report.market_band_lines: NBA's graded picks
compared with THE MARKET'S chance on the same games, per score band.

Run: python3 -m tools.verify.test_market_bands   (from the repo root)

WHY THIS IS PINNED. On 2026-12-03 NBA's live picks were 66.7% (58-29) against
a backtest of 77.3% over the same calendar weeks of 2023-26, and the 70-79
band went 13-13 -- which reads as "change the weights". The no-vig market
chance on those same 87 picks was 73.1%, so most of the gap was the games, not
the model (-6.4pp [-16.2, +2.9]). This section prints that comparison under
NBA's all-time record. Everything it gets wrong is silent:

  1. THE COMPARISON IS AGAINST THE SAME SIDE'S NO-VIG CHANCE, from the row's
     two-sided `odds`, by parlay_boost.fair_prob. The real numbers are pinned:
     all 58-29, market 73.1%, -6.4pp [-16.2, +2.9]; 90-100 31-8 / 77.8%;
     80-89 14-8 / 70.9%; 70-79 13-13 / 67.8%, -17.8pp [-36.3, +1.1].
  2. LATEST RUN PER SLATE: a date graded twice counts once.
  3. A ROW WITHOUT BOTH MONEYLINES IS EXCLUDED AND COUNTED, never treated as
     a coin flip or as the raw (vig-included) price.
  4. ONLY NBA PRINTS IT, and nothing measurable prints nothing.
  5. The verdict follows the interval (spans / clears / below zero).

The fixture is REAL: market_band_fixture.json holds every nba row of
data/signal_report_history.jsonl at commit dc41c06 (2026-12-03), trimmed to the
fields read, unedited:
    git show dc41c06:data/signal_report_history.jsonl  -> sport == "nba"
Cases 2 and 3 never occurred in NBA's ledger, so each is built in the test from
one real row with ONE field changed (run_id + verdict for a superseded run;
`odds.away_ml` blanked for a one-sided price), documented at the assertion.
Nothing reads data/.

Sabotage-checked when written (2026-12-03, PYTHONDONTWRITEBYTECODE=1),
counts measured, of 17, sources byte-identical after:
  * S1, raw implied price instead of no-vig (each side's own break_even):
    5 fail -- the market reads 76.1%, not 73.1%, and the all-line becomes
    -9.4pp [-19.3, -0.1], "below zero": the vig alone would have printed a
    verdict against the model.
  * S2, every run read instead of the latest run per slate: 1 fails -- the
    superseded run is counted, 59-29.
  * S3, a one-sided price read as 0.5: 3 fail -- the row stays in the pool,
    the exclusion note disappears, and unpriced rows print a section.
  * S4, the sport gate removed: 1 fails -- CFB's report gains the section.
  * S5, "clears zero" tested on the upper bound (ci[1] > 0): 1 fails -- the
    real all-line, which spans zero, prints "interval clears zero".

SECTION 6 (2026-12-06): alltime_lines' priced and CLV lines now read the latest
run per slate, as its headline always did. regrade_fixture.json is CFB's
2026-10-17 (two runs on 10-18, real rows, unedited). Sabotage, of 22:
  * S6, the priced and CLV lines given every run again: 4 fail -- 34-16 on 50,
    the book-open drift line "moved toward 28 of 50", and both split lines.
The same section pins the bettability split of the priced record (past-cap
leans are graded -- the Bets tab's parlay pieces need that record -- and
printed apart from the bettable picks). Of 22:
  * S7, the cap compared with >= (the -1000 lean read as past it): 2 fail.
  * S8, the split removed: 2 fail.
"""

import copy
import json
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _ROOT)

import signal_report as sr  # noqa: E402

checks = {"pass": 0, "fail": 0}
failures = []


def ok(name, cond, detail=""):
    if cond:
        checks["pass"] += 1
    else:
        checks["fail"] += 1
        failures.append(name + (": " + str(detail) if detail else ""))


ROWS = json.load(open(os.path.join(_ROOT, "tools", "verify", "market_band_fixture.json")))["rows"]


def band(lines, label):
    return next((l for l in lines if l.strip().startswith(label + " ")), None)


# 1. The real numbers.
lines = sr.market_band_lines(ROWS)
ok("header names the baseline and the null",
   lines and "no-vig chance of the same side" in lines[0] and "null 0.0pp" in lines[0], lines[:1])
all_line = band(lines, "all")
ok("all: 58-29, hit 66.7%, market 73.1%", all_line and "58-29" in all_line and "hit 66.7%" in all_line
   and "market 73.1%" in all_line, all_line)
ok("all: -6.4pp [-16.2, +2.9], spans zero", all_line and "-6.4pp [-16.2, +2.9]" in all_line
   and "spans zero" in all_line, all_line)
b90, b80, b70 = band(lines, "90-100"), band(lines, "80-89"), band(lines, "70-79")
ok("90-100: 31-8 against a 77.8% market", b90 and "31-8" in b90 and "market 77.8%" in b90, b90)
ok("80-89: 14-8 against a 70.9% market", b80 and "14-8" in b80 and "market 70.9%" in b80, b80)
ok("70-79: 13-13 against 67.8%, -17.8pp [-36.3, +1.1]", b70 and "13-13" in b70
   and "market 67.8%" in b70 and "-17.8pp [-36.3, +1.1]" in b70, b70)
ok("no empty band is printed", band(lines, "under 70") is None, lines)
ok("no exclusion note when every row is priced on both sides",
   not any("excluded" in l for l in lines), lines)
ok("deterministic: a second read prints the same lines", sr.market_band_lines(ROWS) == lines)

# 2. A superseded run counts once. Built: one real row re-labelled as an
# EARLIER run of its own date with the verdict flipped -- the shape a
# PENDING-then-final regrade leaves behind.
row = next(r for r in ROWS if r.get("verdict") == "MISS")
older = dict(copy.deepcopy(row), run_id="2000-01-01T00:00:00Z", verdict="HIT")
ok("an earlier run of the same slate is not counted",
   band(sr.market_band_lines(ROWS + [older]), "all") == all_line,
   band(sr.market_band_lines(ROWS + [older]), "all"))

# 3. A one-sided price is excluded and counted. Built: one real row with
# ONLY odds.away_ml blanked.
one_sided = copy.deepcopy(ROWS)
victim = next(r for r in one_sided if r.get("verdict") == "HIT")
victim["odds"]["away_ml"] = None
l3 = sr.market_band_lines(one_sided)
ok("a one-sided row leaves the pool (57 hits, 86 picks)", "57-29" in band(l3, "all"), band(l3, "all"))
ok("and is counted in the exclusion note",
   any("1 graded pick lack a two-sided price" in l for l in l3), l3[-1:])

# 4. Only NBA prints it; nothing measurable prints nothing.
nba_report = sr.alltime_lines(ROWS)
ok("NBA's all-time report carries the section",
   any(l.startswith("Against the market, by score") for l in nba_report))
cfb_rows = [dict(r, sport="cfb") for r in ROWS]
ok("another sport's report does not",
   not any("Against the market, by score" in l for l in sr.alltime_lines(cfb_rows)))
ok("no measurable row prints nothing, not 0.0pp",
   sr.market_band_lines([dict(r, odds=None) for r in ROWS[:5]]) == [])

# 5. The verdict follows the interval. Built: twenty picks, all hits at a
# 50% market (clears zero) and all misses (below zero).
even = {"home_ml": 100, "away_ml": 100}
mk = lambda v, i: {"date": "2026-01-%02d" % (i + 1), "run_id": "r", "status": "recorded",
                   "sport": "nba", "verdict": v, "score": 75, "side": "A", "home": "A",
                   "away": "B", "odds": even, "bet_type": "moneyline", "basis": "outcome"}
ok("all hits at even money: interval clears zero",
   "clears zero" in band(sr.market_band_lines([mk("HIT", i) for i in range(20)]), "all"))
ok("all misses at even money: interval is below zero",
   "below zero" in band(sr.market_band_lines([mk("MISS", i) for i in range(20)]), "all"))

# 6. Every line of the all-time block reads each slate's LATEST run
# (2026-12-06). regrade_fixture.json is CFB's 2026-10-17, graded by two runs
# on 10-18, 25 priced picks each (real, unedited). The priced line used
# to read every run and printed 34-16 on 50.
REGRADE = json.load(open(os.path.join(_ROOT, "tools", "verify", "regrade_fixture.json")))["rows"]
rg = sr.alltime_lines(REGRADE)
priced = next((l for l in rg if l.startswith("Against the market: ")), "")
ok("a slate graded twice is priced once: 17-8 on 25, as in the headline above it",
   "17-8 on 25 priced picks" in priced and any("17-8 (68%) on 25 picks" in l for l in rg), rg)
ok("  and so does the book-open drift line (14 of 25 moved toward the pick, not 28 of 50)",
   "moved toward 14 of 25" in " ".join(rg) and "of 50" not in " ".join(rg), rg)
# The same real slate carries leans past CFB's bettability cap (-1600, -1450
# twice, -1350) that the grader recorded although the card withheld them, and
# one at exactly -1000, whose stored break-even (0.9091) IS the cap.
ok("past-cap leans are split out of the priced record: 2-2 on 4, would have returned -46.7%",
   any("past the bettability cap (needs over 90.9%; parlay pieces, never bets): 2-2 on 4  ·  would have returned -46.7%" in l
       for l in rg), rg)
ok("  and the bettable picks are printed alone, the -1000 lean (exactly the cap) among them: 15-6 on 21",
   any("bettable picks alone: 15-6 on 21  ·  hit 71.4%  ·  would have returned -9.3%" in l for l in rg), rg)
ok("  a sport with no cap (synthetic rows default to MLB) prints no split",
   not any("bettability cap" in l for l in sr.priced_record_lines(
       [dict(r, sport="mlb") for r in sr.latest_run_rows(REGRADE)[("2026-10-17", "cfb")]])))


print("market bands: {} checks pass".format(checks["pass"]) if not checks["fail"]
      else "market bands: {} PASS, {} FAIL".format(checks["pass"], checks["fail"]))
for f in failures:
    print("  FAIL " + f)
sys.exit(1 if checks["fail"] else 0)
