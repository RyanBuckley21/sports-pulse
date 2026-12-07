"""Regression tests for the Bets tab's board (bet_board.py).

Run: python3 -m tools.verify.test_bet_board   (from the repo root)

WHY THIS IS PINNED. The board puts a price, what it needs, and the model's own
record side by side, and each of those can be silently wrong in a way that
reads as a recommendation:

  * THE RECORD MUST BE MATCHED ON PRICE. The first cut matched it on score, and
    on the real 2026-09-25 board that set App State (+440, needs 19%, scored 85)
    beside CFB's 44-14 record for 40+ picks -- a record earned almost entirely
    by favourites -- and called it a 65-point edge. Pinned: a record earned at
    one price never judges a pick at another.
  * AN UNPROVEN RECORD MUST NOT RANK. Under PROVEN_MIN_N graded picks the gap is
    None and the row sorts by score, so a 2-0 start cannot top the list.
  * THE SPLIT is the owner's -200 line: -200 itself is a parlay piece.
  * THE BUILD MUST SURVIVE THE BOARD. It is display-only, so an exception in it
    costs the tab and nothing else.

Sabotage-checked when written, counts measured (PYTHONDONTWRITEBYTECODE=1):
matching the record on score instead of price fails 6 of 28; dropping the
PROVEN_MIN_N gate fails 2; putting -200 on the straight side fails 1; letting
postseason rows count fails 1; re-raising from the board's except in
generate_insights fails 1.

THE MARKET LEGS AND THE LEANS' RECORD (2026-12-07, 15 checks, of 43). Since
the leans lost money at the price in every active sport, the page's tickets are
built from `legs`: both sides of every game with a two-sided price, chosen by
nothing but the price. And the leans keep one line, their record at the price
(`lean_record`). Sabotage-checked the same way, source byte-identical after:
  L1 only the home side emitted                4 fail (24 legs, the no-lean
                                                 games, the sums, NYM)
  L2 a pulled (OFF) line kept                  1 fail
  L3 a lone price kept, its break-even as the
     chance (fair_prob or be, continue)        1 fail
  L4 legs not sorted by start                  1 fail
  R1 a hit returns 1/be, not 1/be - 1          1 fail
  R2 the picks gate ignored (MLB counted)      1 fail
`return []` -> `continue` alone is NOT a break: fair_prob needs both prices,
so neither side of a half-priced game can be emitted either way.

The fixture (bets_fixture.json) is REAL: 14 games from the committed store at
f99baf7 and ledger rows from the same commit, trimmed to the fields read. Its
two edits are listed in its own `_edits` field; the -200 boundary test below
edits one price and says so.
"""

import copy
import json
import os
import sys

import yaml

import bet_board
import generate_insights as gi
from tools.verify import test_game_isolation as iso

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))

failures = []
checks = 0


def check(name, cond, detail=""):
    global checks
    checks += 1
    if not cond:
        failures.append(name + (("  (" + str(detail) + ")") if detail != "" else ""))


def _fx():
    return json.load(open(os.path.join(HERE, "bets_fixture.json")))


def _config():
    return yaml.safe_load(open(os.path.join(REPO, "config.yaml")))


def _priced_cfb_rows(fx, n=30):
    """The fixture's real CFB rows with the documented break_even edit."""
    return [dict(r, break_even=0.75) for r in fx["cfb_rows"][:n]]


def _legs(board):
    return {l["side"]: l for l in board["straight"] + board["parlay"]}


def test_the_split_and_what_is_left_out():
    fx = _fx()
    board = bet_board.build(fx["entities"], _config(), fx["ledger_real_priced"])
    straight = {l["side"] for l in board["straight"]}
    parlay = {l["side"] for l in board["parlay"]}
    check("parlay pieces are -200 or shorter: BUF -340, KC -575, CWS -240, BAY -380, TULN -1050",
          {"BUF", "KC", "CWS", "BAY", "TULN"} <= parlay, sorted(parlay))
    check("straight bets are longer than -200: CAR +124, TOR -136, APP +440",
          {"CAR", "TOR", "APP"} <= straight, sorted(straight))
    check("a board with no lean contributes nothing (BAL/DAL, NYM/WSH, MOST/SMU)",
          not ({"BAL", "DAL", "NYM", "WSH", "MOST", "SMU"} & (straight | parlay)))
    check("a lean below its sport's standout bar is left out (MIL scored 15, MLB bar 17)",
          "MIL" not in straight | parlay)
    check("a lean the book pulled (MIA, moneyline OFF) is counted as unpriced, not dropped silently",
          board["unpriced"] == 1 and "MIA" not in straight | parlay, board["unpriced"])
    tuln = _legs(board)["TULN"]
    check("a price past the football -1000 cap is still a parlay piece, flagged",
          tuln["past_cap"] is True and tuln["american"] == -1050, tuln)
    check("  and a price inside it is not flagged", _legs(board)["BUF"]["past_cap"] is False)
    buf = _legs(board)["BUF"]
    check("BUF: price, break-even and decimal odds from espn_odds",
          buf["display"] == "-340" and buf["break_even_display"] == "77%"
          and abs(buf["decimal"] - (1 + 100 / 340.0)) < 1e-6, buf)
    check("  the opponent and venue are named for the picked side",
          buf["opponent"] == "LAC" and buf["at_home"] is True, buf)


def test_minus_200_is_a_parlay_piece():
    fx = _fx()
    ents = copy.deepcopy(fx["entities"])
    # EDIT (one field): TOR's real price was -136. Moved to the owner's line.
    ents["822760"]["odds"]["home_ml"] = -200
    board = bet_board.build(ents, _config(), [])
    check("-200 exactly is a parlay piece", "TOR" in {l["side"] for l in board["parlay"]})
    ents["822760"]["odds"]["home_ml"] = -199
    board = bet_board.build(ents, _config(), [])
    check("-199 is a straight bet", "TOR" in {l["side"] for l in board["straight"]})
    # The owner's SINGLES line (2026-11-10) is narrower than the split and is
    # carried beside it, not instead of it: the page counts the straight bets
    # at -150 or longer and says no edge was measured there.
    check("the board carries the singles line (-150) beside the -200 split",
          board["singles_min"] == -150 and board["parlay_max"] == -200, board.get("singles_min"))
    # EDIT (one field): the fixture's entities predate start_utc.
    ents["822760"]["start_utc"] = "2026-09-25T23:07:00Z"
    board = bet_board.build(ents, _config(), [])
    rows = {l["side"]: l for l in board["straight"] + board["parlay"]}
    check("a row carries its game's start instant, and None when the builder gave none",
          rows["TOR"]["start_utc"] == "2026-09-25T23:07:00Z" and rows["CAR"]["start_utc"] is None,
          (rows["TOR"].get("start_utc"), rows["CAR"].get("start_utc")))


def test_the_record_is_matched_on_price_not_score():
    fx = _fx()
    # The real CFB rows, UNEDITED: none of them was priced.
    board = bet_board.build(fx["entities"], _config(), fx["cfb_rows"])
    app = _legs(board)["APP"]
    check("THE MISLEADING CASE: a +440 underdog is not judged by a record favourites earned",
          app["record"]["n"] == 0 and app["gap"] is None, app["record"])
    check("  and neither is any other CFB leg, since no CFB pick was ever priced",
          all(l["record"]["n"] == 0 for l in board["straight"] + board["parlay"] if l["sport"] == "cfb"))
    # The one real priced row: NFL, needed 71%, MISS.
    board = bet_board.build(fx["entities"], _config(), fx["ledger_real_priced"])
    buf, kc = _legs(board)["BUF"], _legs(board)["KC"]
    check("the real priced NFL MISS (needed 71%) counts for BUF, which needs 77%: same 70-80% band",
          buf["record"]["n"] == 1 and buf["record"]["hits"] == 0 and buf["record"]["band"] == "70-80%",
          buf["record"])
    check("  and not for KC, which needs 85%", kc["record"]["n"] == 0, kc["record"])
    check("  and not for another sport's leg", _legs(board)["TULN"]["record"]["n"] == 0)


def test_a_proven_band_ranks_and_an_unproven_one_does_not():
    fx = _fx()
    rows = _priced_cfb_rows(fx)
    hits = sum(r["verdict"] == "HIT" for r in rows)
    board = bet_board.build(fx["entities"], _config(), rows)
    bay = _legs(board)["BAY"]
    check("30 priced picks in BAY's band make its record proven",
          bay["record"]["proven"] and bay["record"]["n"] == 30 and bay["record"]["hits"] == hits,
          bay["record"])
    check("  and give it a gap: record minus what the price needs",
          bay["gap"] is not None and abs(bay["gap"] - (hits / 30.0 - bay["break_even"])) < 1e-3, bay["gap"])
    check("a proven leg ranks ahead of higher-scored unproven ones",
          board["parlay"][0]["side"] == "BAY", [l["side"] for l in board["parlay"]])
    board = bet_board.build(fx["entities"], _config(), rows[:29])
    bay = _legs(board)["BAY"]
    check("29 picks are unproven: no gap", bay["record"]["proven"] is False and bay["gap"] is None, bay)
    check("  and the list falls back to score order", board["parlay"][0]["side"] == "KC",
          [l["side"] for l in board["parlay"]])


def test_only_the_standing_record_counts():
    fx = _fx()
    rows = _priced_cfb_rows(fx)
    base = _legs(bet_board.build(fx["entities"], _config(), rows))["BAY"]["record"]["n"]
    post = dict(rows[0], season_phase="postseason", date="2027-01-01", run_id="2027-01-02T10:00:00Z")
    check("a postseason row is left out of the regular-season record",
          _legs(bet_board.build(fx["entities"], _config(), rows + [post]))["BAY"]["record"]["n"] == base)
    est = dict(rows[0], basis="estimate", date="2027-01-03", run_id="2027-01-04T10:00:00Z")
    check("an estimate-graded row is left out",
          _legs(bet_board.build(fx["entities"], _config(), rows + [est]))["BAY"]["record"]["n"] == base)
    push = dict(rows[0], verdict="PUSH", date="2027-01-05", run_id="2027-01-06T10:00:00Z")
    check("a push is left out",
          _legs(bet_board.build(fx["entities"], _config(), rows + [push]))["BAY"]["record"]["n"] == base)
    # A superseded run for a date already on file: the ledger's own latest-run
    # rule keeps the newer run, so this older one must not add a pick.
    old = dict(rows[0], run_id="2000-01-01T00:00:00Z")
    check("a superseded run is not double-counted",
          _legs(bet_board.build(fx["entities"], _config(), rows + [old]))["BAY"]["record"]["n"] == base)


def test_the_pipeline_carries_the_board_and_survives_it_failing():
    r = iso._scenario({"mlb": "ok"}, seed=("mlb",))
    bets = (r["data"].get("insights") or {}).get("bets")
    check("run() attaches a bets board beside the games", isinstance(bets, dict)
          and "straight" in bets and "parlay" in bets, type(bets).__name__)
    saved = bet_board.build
    bet_board.build = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("forced board outage"))
    try:
        r = iso._scenario({"mlb": "ok"}, seed=("mlb",))
    finally:
        bet_board.build = saved
    games = (r["data"].get("insights") or {}).get("games") or []
    check("a board that raises does not take the build down", r["raised"] is None and games,
          repr(r["raised"]))
    check("  it only costs the tab", "bets" not in (r["data"].get("insights") or {}))


def test_every_priced_side_is_a_leg():
    """THE LEGS (2026-12-07): both sides of every game with a two-sided price,
    priced by the book alone -- the pool the page builds its tickets from now
    that the model's lean no longer chooses them (bet_board's docstring)."""
    fx = _fx()
    board = bet_board.build(fx["entities"], _config(), fx["ledger_real_priced"])
    legs = board["legs"]
    games = {}
    for l in legs:
        games.setdefault((l["sport"], l["id"]), []).append(l)
    check("24 legs: both sides of the 12 games with a two-sided price",
          len(legs) == 24 and len(games) == 12 and all(len(v) == 2 for v in games.values()),
          (len(legs), len(games)))
    check("  including games with no lean at all (BAL/DAL, NYM/WSH, MOST/SMU) and sides the model faded",
          {"BAL", "DAL", "NYM", "WSH", "MOST", "SMU", "LAC", "CIN"} <= {l["side"] for l in legs})
    check("  and not the game the book pulled (CFB CMU @ MIA, moneyline OFF, no price)",
          not any(l["id"] == "401858238" for l in legs) and "CMU" not in {l["side"] for l in legs})
    check("each game's two market chances sum to 1, and match parlay_boost.fair_prob",
          all(abs(sum(l["fair"] for l in v) - 1.0) < 1e-5 for v in games.values()))
    nym = next((l for l in legs if l["side"] == "NYM"), {})
    check("NYM: -109 away at WSH, decimal 1.917431, needs 52%, market 49.9%",
          (nym["display"], nym["at_home"], nym["opponent"], round(nym["decimal"], 6),
           nym["break_even_display"], round(nym["fair"], 3)) == ("-109", False, "WSH", 1.917431, "52%", 0.499)
          if nym else False, nym)
    check("a leg carries no model field: no score, no record, no lean",
          not any(k in l for l in legs for k in ("score", "record", "gap", "notes", "model_prob")))
    off = copy.deepcopy(fx["entities"])
    # ONE EDIT: the NYM/WSH line marked pulled while its last prices are still
    # stored -- the sticky block keeps a price after the book pulls the line,
    # and a pulled line is not on offer.
    off["822681"]["odds"]["moneyline_off"] = True
    check("a pulled line with a stored price gives no legs (sticky is not on offer)",
          not any(l["side"] in ("NYM", "WSH") for l in bet_board.build(off, _config(), [])["legs"]))
    half = copy.deepcopy(fx["entities"])
    half["822681"]["odds"]["away_ml"] = None      # ONE EDIT: one side unpriced
    check("one side priced alone gives no legs (it cannot say how much of it is margin)",
          not any(l["side"] in ("NYM", "WSH") for l in bet_board.build(half, _config(), [])["legs"]))
    timed = copy.deepcopy(fx["entities"])
    # ONE EDIT per game: start instants, which the fixture predates.
    for i, k in enumerate(sorted(timed)):
        timed[k]["start_utc"] = "2026-09-25T{:02d}:00:00Z".format(23 - i % 3)
    order = [l["start_utc"] for l in bet_board.build(timed, _config(), [])["legs"]]
    check("legs are ordered by start", order == sorted(order), order)


def test_the_leans_record_at_the_price():
    """lean_record: each sport's graded leans settled at their own prices, the
    report's "At the price" figure, with a stood-down sport left out."""
    t = {"nfl": [(0.6, True), (0.5, False)], "mlb": [(0.5, True)], "nba": []}
    r = bet_board.lean_record(t)
    check("a hit returns 1/break_even - 1, a miss loses $1: NFL 1-1 at 0.6 and 0.5 is -16.7%",
          r["nfl"]["hits"] == 1 and r["nfl"]["n"] == 2 and abs(r["nfl"]["roi"] - (-1.0 / 6)) < 1e-4, r)
    check("  a sport with no graded picks is left out", "nba" not in r)
    check("  the picks gate keeps a stood-down sport out", "mlb" not in bet_board.lean_record(t, ["nfl", "nba"]))
    fx = _fx()
    board = bet_board.build(fx["entities"], _config(), _priced_cfb_rows(fx))
    lr = board["lean_record"]
    check("the board carries it from its own record table: CFB's 30 priced rows",
          set(lr) == {"cfb"} and lr["cfb"]["n"] == 30 and lr["cfb"]["sport_label"] == "CFB", lr)


def main():
    for fn in (test_the_split_and_what_is_left_out,
               test_every_priced_side_is_a_leg,
               test_the_leans_record_at_the_price,
               test_minus_200_is_a_parlay_piece,
               test_the_record_is_matched_on_price_not_score,
               test_a_proven_band_ranks_and_an_unproven_one_does_not,
               test_only_the_standing_record_counts,
               test_the_pipeline_carries_the_board_and_survives_it_failing):
        fn()
    if failures:
        print("FAILED (%d of %d checks)" % (len(failures), checks))
        for f in failures:
            print("  " + f)
        return 1
    print("bet board: all %d checks pass" % checks)
    return 0


if __name__ == "__main__":
    sys.exit(main())
