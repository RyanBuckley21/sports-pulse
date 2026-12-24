"""Regression tests for boost_log: the record of the tickets the Bets tab would
name, and what happened to them.

Run: python3 -m tools.verify.test_boost_log   (from the repo root)

WHY THIS IS PINNED. The log exists to check the page's own promise ("worth
+24.6% per $1") against results. Every way it can go wrong makes that check
look better or worse than the truth, and none of them throws:

  * A TICKET LOGGED AFTER A GAME BEGAN knows something the morning board did
    not. Only legs with a known start still in the future may be on one.
  * THE FIRST CAPTURE OF A DAY WINS. Re-capturing later walks the ticket
    toward the closing price, the same error odds_first_seen was built to end.
  * A LEG SETTLES BY WHICH SIDE IT IS ON. Home and away swapped turns every
    result over.
  * A VOID LEG IS NOT A WIN. A book re-prices the ticket without it; the
    stated chance was for a different ticket, so it is counted apart.
  * ONE TICKET UNDER FIVE PROMOS IS ONE TICKET in the record.
  * THE FILE IS APPEND-ONLY (invariant 6).
  * TODAY'S GAMES ONLY (schema 2, 2026-12-06): a ticket is built from legs on
    the capture's Eastern date, as the page now builds its own.
  * TICKETS SHARE LEGS, so the record has no per-ticket interval. It sets the
    tickets against a simulated range in which each DISTINCT leg is drawn once
    per world, and counts each leg once, at the chance it was first logged at.

THE BOARD is make_fixture's, built by the real bet_board.build from real
2026-09-25 games. Its rows predate `start_utc`, so ONE field is set on them
here (7 PM Eastern on the capture's day). THE RESULTS for the
resolver checks are real: three decided NBA games from
nba_boxscores_fixture.json, read through nba_grading exactly as the grader
reads them. Ticket outcomes in the settle checks are stated in each assertion,
the way test_parlay_boost states prices.

SABOTAGE-CHECKED 2026-11-12 with PYTHONDONTWRITEBYTECODE=1, fourteen cuts, the
suite clean again after each:
  started legs allowed on a ticket             1 fail
  undated legs allowed                         2 fail
  write-once dropped (re-capture each run)     2 fail
  a ticket not worth its stake logged          1 fail
  a side that is neither club kept             1 fail
  home and away swapped at settlement          3 fail
  a void leg counted as a win                  2 fail
  a pending leg settled as won                 1 fail
  settled before the last game's day is over   1 fail
  a ticket settled twice                       1 fail
  the same ticket counted once per promo       1 fail
  reduced tickets counted in the record        1 fail
  the win paid without the boost               2 fail
  the file rewritten instead of appended       1 fail

RE-CHECKED 2026-12-06 for the game-day capture and the shared-leg record, of
53, seven cuts, source byte-identical after:
  capture from the whole board                 2 fail
  the game day read in UTC                     1 fail
  a leg keeps its LAST logged chance           4 fail
  the null draws legs per ticket               1 fail
  the same ticket counted once per promo       1 fail
  a leg no ticket learned counted as lost      1 fail
  a per-ticket interval put back               1 fail
The shared-leg checks build their tickets by hand, in the shape capture()
and settle() write, because the overlap has to be exact to be asserted.

RE-CHECKED 2026-12-07 for schema 3 (tickets from EVERY priced side, pool
"market") and the one-record-per-rule split, of 59, five cuts, source
byte-identical after:
  only the home side as a leg (bet_board)      4 fail
  two sides of one game on a ticket            5 fail
  capture stamps the old pool ("game day")     5 fail
  every row read as the market rule            4 fail
  the board's legs ignored (leans only)        3 fail
"""

import copy
import datetime
import json
import os
import sys
import tempfile

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _ROOT)

import boost_log as bl  # noqa: E402
import nba_grading  # noqa: E402
import parlay_boost as pb  # noqa: E402
import signal_report  # noqa: E402
from fetchers import nba  # noqa: E402
from tools.verify import make_fixture  # noqa: E402

checks = {"pass": 0, "fail": 0}
failures = []


def ok(name, cond, detail=""):
    if cond:
        checks["pass"] += 1
    else:
        checks["fail"] += 1
        failures.append(name + (": " + str(detail)[:300] if detail else ""))


def near(a, b, tol=1e-9):
    return a is not None and b is not None and abs(a - b) <= tol


NOW = datetime.datetime(2026, 9, 25, 14, 0, tzinfo=datetime.timezone.utc)
LATER = "2026-09-25T23:00:00Z"          # every game that evening, 7 PM Eastern
BOARD = make_fixture._bets()


def rows_of(board):
    """Every row capture could read: the market legs (since 2026-12-07) and
    the leans, so an edit to a game reaches whichever list is used."""
    return board.get("legs", []) + board["straight"] + board["parlay"]


for _row in rows_of(BOARD):
    _row["start_utc"] = LATER           # THE ONE EDIT: the fixture predates the field
TOR_GAME = next(r["id"] for r in BOARD["legs"] if r["side"] == "TOR")


def redated(board, start):
    out = copy.deepcopy(board)
    for row in rows_of(out):
        row["start_utc"] = start
    return out


def tor_game(board, **fields):
    """Both sides of TOR's game (TOR and CIN) get `fields`: a start belongs to
    a game, not to one side of it."""
    out = copy.deepcopy(board)
    for row in rows_of(out):
        if row["id"] == TOR_GAME:
            row.update(fields)
    return out


def sides(row):
    return sorted(l["side"] for l in row["legs"])


def by_key(rows):
    return {(r["promo_id"], r["kind"]): r for r in rows}


# --- capture -----------------------------------------------------------------
ROWS = bl.capture(BOARD, [], now=NOW)
K = by_key(ROWS)
want = pb.suggest([dict(game=l["sport"] + ":" + str(l["id"]), decimal=l["decimal"], fair=l["fair"],
                        label=l["side"]) for l in BOARD["legs"]],
                  dict(bl.REFERENCE_PROMOS)["b50-3leg-300"])
v = K.get(("b50-3leg-300", "value"))
ok("capture logs the ticket suggest() names from EVERY priced side: NYM TOR CAR, 15.7%, +23.7%",
   v is not None and sides(v) == ["CAR", "NYM", "TOR"] and near(v["win_prob"], want["value"]["win_prob"])
   and near(v["ev_boosted"], want["value"]["ev_boosted"]) and v["boosted_american"] == 686, v)
ok("  NYM is a side the model never leaned on: the legs are chosen by the price alone",
   "NYM" not in {r["side"] for r in BOARD["straight"] + BOARD["parlay"]})
ok("  no logged ticket carries two sides of one game (WSH -110 and NYM -109 both fit +100)",
   all(len({(l["sport"], l["id"]) for l in r["legs"]}) == len(r["legs"]) for r in ROWS)
   and any("WSH" in sides(r) for r in ROWS) and any("NYM" in sides(r) for r in ROWS))
ok("  a ticket row carries what settling and auditing need",
   v is not None and v["type"] == "ticket" and v["slate_date"] == "2026-09-25"
   and v["captured_at"] == "2026-09-25T14:00:00Z" and v["promo"]["boost_pct"] == 50
   and v["schema"] == 3 and v["pool"] == "market" and bl.ticket_rule(v) == "market"
   and all(set(l) == {"sport", "id", "side", "side_is_home", "american", "decimal", "fair",
                      "start_utc", "game_date"} for l in v["legs"])
   and all(l["game_date"] == "2026-09-25" for l in v["legs"]), v)
home = {r["side"]: r["side"] == r["home"] for r in BOARD["legs"]}
ok("  each leg records which side of its game it is on",
   v is not None and all(l["side_is_home"] == home[l["side"]] for l in v["legs"])
   and len({l["side_is_home"] for r in ROWS for l in r["legs"]}) == 2)
ok("both kinds are logged for every reference promo that has a ticket, each key once",
   len({bl.ticket_key(r) for r in ROWS}) == len(ROWS) and {r["kind"] for r in ROWS} == {"value", "growth"}
   and ("b50-2leg-100", "growth") in K, sorted(K))
_saved = bl.REFERENCE_PROMOS
bl.REFERENCE_PROMOS = [("b50-2leg-floor120", {"boost_pct": 50, "min_legs": 2, "leg_floor_american": -120})]
try:
    ok("a promo no ticket can meet logs nothing (a -120 floor leaves WSH and NYM: one game, not two legs)",
       bl.capture(BOARD, [], now=NOW) == [])
finally:
    bl.REFERENCE_PROMOS = _saved
ok("WRITE-ONCE: the same day captured again adds nothing", bl.capture(BOARD, ROWS, now=NOW) == [])
moved = copy.deepcopy(BOARD)
for _row in rows_of(moved):
    if _row["side"] == "TOR":
        _row["decimal"], _row["american"] = 1.5, -200
ok("  even when the prices have moved since: the first capture stands",
   bl.capture(moved, ROWS, now=NOW + datetime.timedelta(hours=6)) == [])
ok("  and the next day is a new day",
   len(bl.capture(redated(BOARD, "2026-09-26T23:00:00Z"), ROWS, now=NOW + datetime.timedelta(hours=20))) == len(ROWS))
# THE GAME DAY (schema 2, 2026-12-06): only legs whose game is on the
# capture's Eastern date. TOR moved to tomorrow evening; then every game moved
# to 9 PM Eastern, which is already 01:00 UTC on the 26th.
later = tor_game(BOARD, start_utc="2026-09-26T23:00:00Z")
ok("a leg on a later day is on none of today's tickets",
   all("TOR" not in sides(r) for r in bl.capture(later, [], now=NOW)) and bl.capture(later, [], now=NOW))
late = bl.capture(redated(BOARD, "2026-09-26T01:00:00Z"), [], now=NOW)
ok("  the day is the EASTERN date: a 9 PM ET tip (01:00 UTC tomorrow) is today's",
   len(late) == len(ROWS) and all(l["game_date"] == "2026-09-25" for r in late for l in r["legs"]))
ok("  a board whose games are all on another day logs nothing today",
   bl.capture(redated(BOARD, "2026-09-27T23:00:00Z"), [], now=NOW) == [])

started = tor_game(BOARD, start_utc="2026-09-25T13:00:00Z")       # an hour before the capture
ok("a game that has started is on no ticket",
   all("TOR" not in sides(r) for r in bl.capture(started, [], now=NOW))
   and any("TOR" in sides(r) for r in ROWS))
undated = tor_game(BOARD, start_utc=None)
ok("a leg with no start instant is on no ticket (it cannot be shown to be pre-game)",
   all("TOR" not in sides(r) for r in bl.capture(undated, [], now=NOW)))
blank = redated(BOARD, None)
ok("  a board with no instants at all logs nothing", bl.capture(blank, [], now=NOW) == [])
ok("  and so does an empty or missing board", bl.capture({}, [], now=NOW) == [] and bl.capture(None, [], now=NOW) == [])
odd = copy.deepcopy(BOARD)
for _row in rows_of(odd):
    if _row["side"] == "TOR":
        _row["home"] = _row["away"] = "ELSE"
ok("a row whose side is neither of its clubs is left out, not settled on a guess",
   all("TOR" not in sides(r) for r in bl.capture(odd, [], now=NOW)))
_saved = bl.REFERENCE_PROMOS
bl.REFERENCE_PROMOS = [("b5-3leg", {"boost_pct": 5, "min_legs": 3})]
try:
    ok("a ticket not worth its stake is not logged (a 5% boost cannot beat the vig)",
       bl.capture(BOARD, [], now=NOW) == [])
finally:
    bl.REFERENCE_PROMOS = _saved
ok("the reference promo ids are unique, and every one is a 50% boost with a 2+ leg minimum",
   len({i for i, _ in bl.REFERENCE_PROMOS}) == len(bl.REFERENCE_PROMOS) == 5
   and all(p["boost_pct"] == 50 and p["min_legs"] >= 2 for _, p in bl.REFERENCE_PROMOS))
# The one form is the calculator's since 2026-12-24 (offers.js, inside Parlay).
JS = open(os.path.join(_ROOT, "web", "insights", "offers.js")).read()
ok("they are a measurement grid, not a default: the page's promo still starts blank",
   'var BLANK = { boost: "", stake: "", min: "", max: "", floor: "", total: "", maxStake: "", maxExtra: "", maxWin: "", expires: "", sports: [], day: "soonest" };' in JS
   and "b50-3leg" not in JS)

# --- one leg, from real results ----------------------------------------------
with open(os.path.join(_ROOT, "tools", "verify", "nba_boxscores_fixture.json")) as fh:
    EVENTS = json.load(fh)["events"]
DAY = "2026-11-10"
SLATE = nba_grading.slate_from_events(EVENTS, DAY)
home_win = next(e for e in SLATE.values() if nba_grading.observed_facts(e)["result"] == "H")
away_win = next(e for e in SLATE.values() if nba_grading.observed_facts(e)["result"] == "A")


def leg(event, is_home, sport="nba", day=DAY):
    return {"sport": sport, "id": str(event["id"]), "side": "X", "side_is_home": is_home, "game_date": day}


ok("a real home win: the home leg won and the away leg lost",
   bl.leg_result(leg(home_win, True), nba_grading.observed_facts(home_win), False) == "won"
   and bl.leg_result(leg(home_win, False), nba_grading.observed_facts(home_win), False) == "lost")
ok("a real away win: the other way round",
   bl.leg_result(leg(away_win, False), nba_grading.observed_facts(away_win), False) == "won"
   and bl.leg_result(leg(away_win, True), nba_grading.observed_facts(away_win), False) == "lost")
ok("a tie or a called-off game voids the leg; an undecided one is not settled",
   bl.leg_result(leg(home_win, True), {"result": "T"}, False) == "void"
   and bl.leg_result(leg(home_win, True), None, True) == "void"
   and bl.leg_result(leg(home_win, True), None, False) is None
   and bl.leg_result(leg(home_win, True), {}, False) is None)

calls = []
_real = signal_report.SPORT_ADAPTERS["nba"]["fetch_slate"]
signal_report.SPORT_ADAPTERS["nba"]["fetch_slate"] = (
    lambda session, config, date: calls.append(date) or nba_grading.slate_from_events(EVENTS, date))
try:
    resolve = bl.adapter_resolver(None, {})
    got = [resolve(leg(home_win, True)), resolve(leg(away_win, True)), resolve(leg(away_win, False)),
           resolve(dict(leg(home_win, True), id="0")), resolve(leg(home_win, True, sport="curling"))]
finally:
    signal_report.SPORT_ADAPTERS["nba"]["fetch_slate"] = _real
ok("the resolver settles legs through the grader's own adapter",
   got == ["won", "lost", "won", None, None], got)
ok("  and reads each sport-day's slate once, however many legs are on it", calls == [DAY], calls)

# --- a ticket ------------------------------------------------------------------
T = K[("b50-3leg-300", "value")]
ORDER = [l["side"] for l in T["legs"]]


def settle_with(outcomes, rows=None, today="2026-09-27", seen=None):
    """Settle with stated per-side outcomes; `seen` collects the legs asked about."""
    def resolve(l):
        if seen is not None:
            seen.append(l["side"])
        return outcomes.get(l["side"])
    return bl.settle(rows if rows is not None else [T], resolve, today=today, now=NOW)


won = settle_with({s: "won" for s in ORDER})
ok("every leg won: the ticket won, paid at ITS boost ((dec-1) x 1.5 per $1)",
   len(won) == 1 and won[0]["outcome"] == "won" and won[0]["key"] == list(bl.ticket_key(T))
   and near(won[0]["return_per_dollar"], (T["decimal"] - 1.0) * 1.5)
   and round(won[0]["return_per_dollar"], 2) == 6.86, won)
ok("  the result row names each leg's result",
   [(l["id"], l["result"]) for l in won[0]["legs"]] == [(l["id"], "won") for l in T["legs"]])
lost = settle_with({ORDER[0]: "won", ORDER[1]: "lost", ORDER[2]: "won"})
ok("one leg lost: the ticket lost its stake", lost[0]["outcome"] == "lost" and lost[0]["return_per_dollar"] == -1.0)
early = settle_with({ORDER[0]: "lost"})
ok("  a loss settles it even while other legs are undecided: nothing can undo it",
   len(early) == 1 and early[0]["outcome"] == "lost")
ok("no loss and one leg undecided: not settled, left for the next run",
   settle_with({ORDER[0]: "won", ORDER[1]: "won"}) == [])
void = settle_with({ORDER[0]: "won", ORDER[1]: "void", ORDER[2]: "won"})
ok("a void leg: 'reduced', with no return claimed -- not a win at the stated price",
   void[0]["outcome"] == "reduced" and void[0]["return_per_dollar"] is None)
asked = []
ok("not looked at until its last game's day is over: no result, and no slate requested",
   settle_with({s: "won" for s in ORDER}, today="2026-09-25", seen=asked) == [] and asked == [])
ok("a settled ticket is never settled again", settle_with({s: "won" for s in ORDER}, rows=[T] + won) == [])

# --- the record ----------------------------------------------------------------
ok("nothing settled: every figure is None, nothing is invented",
   bl.summary(ROWS)["settled"] == 0 and bl.summary(ROWS)["cash_rate"] is None
   and bl.summary([])["logged"] == 0 and "none settled yet" in bl.report(ROWS))
same = [r for r in ROWS if sides(r) == sides(T)]
ok("the fixture holds the case: the same three legs are logged under several promos and kinds",
   len(same) >= 3 and len({bl.ticket_key(r) for r in same}) == len(same), [bl.ticket_key(r) for r in same])
all_won = [x for r in ROWS for x in bl.settle([r], lambda l: "won", today="2026-09-27", now=NOW)]
distinct = {(r["slate_date"], tuple(sides(r))) for r in ROWS}
s_all = bl.summary(ROWS + all_won)
ok("ONE TICKET IS COUNTED ONCE: {} rows, {} distinct tickets, {} in the record".format(
    len(ROWS), len(distinct), s_all["settled"]),
   s_all["settled"] == s_all["logged"] == len(distinct) < len(ROWS), s_all)
two = [T, K[("b50-2leg-100", "growth")]]
res = (bl.settle([two[0]], lambda l: "won", today="2026-09-27", now=NOW)
       + bl.settle([two[1]], lambda l: "lost", today="2026-09-27", now=NOW))
s2 = bl.summary(two + res)
ok("one won, one lost: cash rate 50% against the mean stated chance",
   s2["settled"] == 2 and s2["cashed"] == 1 and s2["cash_rate"] == 0.5
   and near(s2["expected_rate"], (two[0]["win_prob"] + two[1]["win_prob"]) / 2), s2)
ok("  return is the mean of +6.86 and -1.00 per $1, against the mean stated value",
   near(s2["roi"], ((two[0]["decimal"] - 1) * 1.5 - 1.0) / 2)
   and near(s2["expected_roi"], (two[0]["ev_boosted"] + two[1]["ev_boosted"]) / 2), s2)
ok("  and NO per-ticket interval: tickets share legs, so one would claim a precision the log lacks",
   not any(k.endswith("_ci") for k in s2) and s2["null"] is not None
   and all(len(s2["null"][k]) == 2 for k in ("cash", "roi")), sorted(s2))
red = bl.settle([two[1]], lambda l: "void", today="2026-09-27", now=NOW)
s3 = bl.summary(two + res[:1] + red)
ok("a reduced ticket is counted apart and is in neither comparison",
   s3["reduced"] == 1 and s3["settled"] == 1 and s3["cash_rate"] == 1.0, s3)
ok("the per-kind record reads only that kind",
   bl.summary(two + res, "value")["settled"] == 1 and bl.summary(two + res, "growth")["cashed"] == 0)
ok("the report says what it cannot claim",
   "counted once" in bl.report(two + res) and "simulated from the legs" in bl.report(two + res)
   and "if the prices were right" in bl.report(two + res))

# --- one record per leg rule (2026-12-07) --------------------------------------
# A schema-2 row is the lean rule; a schema-3 row the market rule. The page
# reports the rule it uses, and the old tickets cannot speak for it.
OLD = dict(T, schema=2, pool="game day", slate_date="2026-09-24")
OLD_RES = bl.settle([OLD], lambda l: "lost", today="2026-09-27", now=NOW)
MIX = [T, OLD] + won + OLD_RES
ok("ticket_rule: schema 3 'market' is the market rule; schema 2 and schema 1 are the lean rule",
   bl.ticket_rule(T) == "market" and bl.ticket_rule(OLD) == "lean"
   and bl.ticket_rule({k: v for k, v in OLD.items() if k not in ("schema", "pool")}) == "lean")
ok("  each rule's record reads only its own tickets: market 1 won, lean 1 lost, together 2",
   bl.summary(MIX, rule="market")["cashed"] == 1 and bl.summary(MIX, rule="market")["settled"] == 1
   and bl.summary(MIX, rule="lean")["cashed"] == 0 and bl.summary(MIX, rule="lean")["settled"] == 1
   and bl.summary(MIX)["settled"] == 2)
ok("  and its legs too: the same three legs, won 3 of 3 by the market ticket and 0 of 3 by the lean one",
   (bl.summary(MIX, rule="market")["legs"]["n"], bl.summary(MIX, rule="market")["legs"]["won"]) == (3, 3)
   and (bl.summary(MIX, rule="lean")["legs"]["n"], bl.summary(MIX, rule="lean")["legs"]["won"]) == (3, 0)
   and bl.summary(MIX, rule="market")["null"] is not None)
rep_text = bl.report(MIX)
ok("the report prints the market rule first, then the lean rule, each with its own record",
   rep_text.index("EVERY PRICED SIDE") < rep_text.index("LEANS ONLY")
   and rep_text.count("all tickets  1 settled of 1 logged") == 2, rep_text)

# --- shared legs: the null and the leg record ------------------------------------
# Tickets built here, the way settle() and capture() write them, so the
# overlap is exact: X shares leg A with Y, and Z is X's two legs again on a
# second day (the schema-1 pattern). Chances 0.5, 0.6, 0.7; A logged at 0.5
# first and at 0.9 the next day.


def tk(day, kind, legs, decimal):
    return {"type": "ticket", "slate_date": day, "promo_id": "p", "kind": kind, "captured_at": day + "T14:00:00Z",
            "promo": {"boost_pct": 50}, "decimal": decimal, "win_prob": 0.3, "ev_boosted": 0.1,
            "legs": [{"sport": "nba", "id": i, "side": side, "fair": f, "game_date": g}
                     for i, side, f, g in legs]}


def rs(t, outcome, results):
    return {"type": "result", "key": [t["slate_date"], t["promo_id"], t["kind"]], "outcome": outcome,
            "legs": [{"sport": "nba", "id": l["id"], "result": r} for l, r in zip(t["legs"], results)],
            "return_per_dollar": (t["decimal"] - 1) * 1.5 if outcome == "won" else -1.0}


A, B, C = ("1", "AAA", 0.5, "2026-11-01"), ("2", "BBB", 0.6, "2026-11-01"), ("3", "CCC", 0.7, "2026-11-02")
X = tk("2026-11-01", "value", [A, B], 3.0)
Y = tk("2026-11-01", "growth", [A, C], 2.5)
Z = tk("2026-11-02", "value", [(A[0], A[1], 0.9, A[3]), B], 1.5)
SHARED = [X, Y, Z, rs(X, "won", ["won", "won"]), rs(Y, "lost", ["won", "lost"]), rs(Z, "won", ["won", "won"])]
lr = bl.leg_record(SHARED)
ok("leg record: three distinct legs from six ticket-legs, each counted once",
   sorted(k[2] for k in lr) == ["AAA", "BBB", "CCC"], sorted(lr))
ok("  a leg logged on two days keeps the chance of its FIRST logging (0.5, not 0.9)",
   lr[("nba", "1", "AAA")]["fair"] == 0.5, lr)
ls = bl.leg_summary(SHARED)
ok("leg summary: 2 of 3 won against a mean chance of 0.6, gap +6.7 points, over 2 game days",
   ls["n"] == 3 and ls["won"] == 2 and near(ls["fair"], 0.6) and near(ls["gap"], 2 / 3 - 0.6)
   and ls["days"] == 2 and ls["gap_ci"] is not None and ls["gap_ci"][0] <= ls["gap"] <= ls["gap_ci"][1], ls)
one_day = [X, rs(X, "won", ["won", "won"])]
ok("  one game day gives no interval (resampling one day says nothing)",
   bl.leg_summary(one_day)["gap_ci"] is None and bl.leg_summary(one_day)["n"] == 2)
early_loss = [Y, rs(Y, "lost", [None, "lost"])]
ok("  a leg no settled ticket learned (a ticket lost early) is not counted as decided",
   bl.leg_summary(early_loss)["n"] == 1 and bl.leg_summary(early_loss)["won"] == 0)
worlds = []
nl = bl.ticket_null(SHARED, _worlds=worlds)
# Exact, with A, B, C drawn once per world at 0.5, 0.6, 0.7: X and Z are the
# same two legs, so they cash together. All three cash only when A, B and C
# all win: 0.5 * 0.6 * 0.7 = 0.21. Drawn per ticket instead, that would be
# 0.5*0.6 * 0.5*0.7 * 0.5*0.6 = 0.0315.
all3 = sum(1 for w in worlds if w == 1.0) / len(worlds)
ok("null: every distinct leg is drawn ONCE per world: all three tickets cash together 21% of the time",
   abs(all3 - 0.21) < 0.02 and len(worlds) == bl.BOOTSTRAP_ITERS, all3)
mean = sum(worlds) / len(worlds)
ok("  its mean cash rate is the tickets' exact expectation, (0.30 + 0.35 + 0.30) / 3",
   abs(mean - (0.30 + 0.35 + 0.30) / 3) < 0.015, mean)
ok("  and the range and p-values are well-formed",
   0.0 <= nl["cash"][0] <= nl["cash"][1] <= 1.0 and nl["roi"][0] <= nl["roi"][1]
   and 0.0 <= nl["cash_p"] <= 1.0 and 0.0 <= nl["roi_p"] <= 1.0, nl)
ok("  the same seed gives the same range (a re-run prints the same report)",
   bl.ticket_null(SHARED) == nl and bl.ticket_null([]) is None)

# --- the file ------------------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "data", "boost_tickets.jsonl")
    ok("a log that does not exist yet reads as empty", bl.load(path) == [])
    bl.append(ROWS[:2], path)
    first = open(path).read()
    bl.append(won, path)
    bl.append([], path)
    after = open(path).read()
    ok("APPEND-ONLY: what was written is still there, byte for byte, with the new row after it",
       after.startswith(first) and len(after) > len(first) and bl.load(path) == ROWS[:2] + won)
ok("the committed log is never written by this suite", bl.LOG_PATH.endswith(os.path.join("data", "boost_tickets.jsonl")))

print("boost log: {} checks pass".format(checks["pass"]) if not checks["fail"]
      else "boost log: {} PASS, {} FAIL".format(checks["pass"], checks["fail"]))
for fl in failures:
    print("  FAIL " + fl)
sys.exit(1 if checks["fail"] else 0)
