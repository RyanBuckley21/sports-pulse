"""Writes a small web/data.json so the browser suite can run without network.

web/data.json is the real path the app fetches and is gitignored (it is a build
artefact of generate_stats.py), so writing it here does not dirty the tree. A
real `python3 generate_stats.py` run produces the same file with live data; this
just makes the suite runnable offline and deterministic.

    python3 -m tools.verify.make_fixture
"""

import datetime
import json
import os

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(REPO, "web", "data.json")
MOCK = os.path.join(REPO, "web", "insights", "mock-insights.json")

# Enough ranks to cover the zero-padding boundary (09 -> 10), which is where the
# leaderboard's rank column is most likely to show a layout problem.
ROSTER = [
    ("Aaron Judge", "NYY", "#003087"), ("Shohei Ohtani", "LAD", "#005A9C"),
    ("Juan Soto", "NYM", "#FF5910"), ("Kyle Schwarber", "PHI", "#E81828"),
    ("Pete Alonso", "NYM", "#FF5910"), ("Matt Olson", "ATL", "#CE1141"),
    ("Corbin Carroll", "ARI", "#A71930"), ("Bobby Witt Jr.", "KC", "#004687"),
    ("Gunnar Henderson", "BAL", "#DF4601"), ("Yordan Alvarez", "HOU", "#EB6E1F"),
    ("Freddie Freeman", "LAD", "#005A9C"),
]
# name -> (abbr, colour). Skubal is not on the hitting roster: he exists only
# to populate the one-board pitching category.
TEAMS = {name: (abbr, color) for name, abbr, color in ROSTER}
TEAMS["Tarik Skubal"] = ("DET", "#0C2340")

#: The fixture used to carry TWO count categories over one shared player list,
#: which was enough while the detail page rendered only the single category you
#: tapped in from. It is not enough now that the page lists EVERY board a player
#: qualifies on, ranks them by heat, and opens each into a per-category
#: breakdown: with two categories the ordering is barely exercised, and with no
#: `series` at all every expanded section rendered "No per-game data available
#: yet" instead of the bar chart that is most of its height.
#:
#: So the boards below mirror the real shape from generate_stats.py's
#: APPROVED_CATEGORIES / CATEGORY_META -- real keys, real `kind` values, real
#: `sub` strings -- with deliberately different orderings per board so a player's
#: rank VARIES across categories. A fixture where everyone is #1 everywhere
#: would let a broken sort pass.
#:
#: Membership is built to cover the two cases that behave differently:
#:   * Aaron Judge appears on five boards at ranks 1/2/3/4/6 -- the multi-board
#:     player the page is designed around.
#:   * Tarik Skubal appears on exactly one -- the N=1 case, which auto-expands
#:     because there is no other category for a collapsed row to defer to.
#: Every `kind` is represented (count / rate / threshold / streak) so each
#: branch of buildBreakdownRows renders under test rather than in production.
BOARDS = [
    {"key": "home_runs", "label": "Home Runs", "short_label": "HR",
     "sub": "Last 10 G", "kind": "count",
     "order": ["Shohei Ohtani", "Aaron Judge", "Kyle Schwarber", "Pete Alonso",
               "Matt Olson", "Juan Soto", "Yordan Alvarez", "Gunnar Henderson",
               "Corbin Carroll", "Bobby Witt Jr.", "Freddie Freeman"],
     "top": 14},
    {"key": "total_bases", "label": "Total Bases / G", "short_label": "TB",
     "sub": "Last 10 G", "kind": "rate",
     "order": ["Aaron Judge", "Juan Soto", "Shohei Ohtani", "Yordan Alvarez",
               "Matt Olson", "Freddie Freeman"],
     "top": 3.4},
    {"key": "hits_runs_rbi", "label": "H+R+RBI / G", "short_label": "H+R+RBI",
     "sub": "Last 10 G", "kind": "rate",
     "order": ["Bobby Witt Jr.", "Shohei Ohtani", "Juan Soto", "Aaron Judge",
               "Corbin Carroll"],
     "top": 2.9},
    {"key": "hit_rate", "label": "Hit Rate", "short_label": "HIT%",
     "sub": "1+ H \u00b7 Last 20 G", "kind": "threshold",
     "order": ["Freddie Freeman", "Bobby Witt Jr.", "Corbin Carroll",
               "Gunnar Henderson", "Juan Soto", "Aaron Judge"],
     "top": 0.90},
    {"key": "hit_streak", "label": "Hit Streak", "short_label": "STREAK",
     "sub": "Active", "kind": "streak",
     "order": ["Yordan Alvarez", "Corbin Carroll", "Aaron Judge", "Pete Alonso"],
     "top": 15},
    # Pitchers, and deliberately a board of ONE so the auto-expand case exists.
    {"key": "strikeouts", "label": "Strikeouts / G", "short_label": "K",
     "sub": "Starters", "kind": "rate",
     "order": ["Tarik Skubal"],
     "top": 9.6},
]


def _series(kind, value, n, seed):
    """Deterministic per-game series matching what each `kind` expects.

    Shapes copied from what the real enrichment emits, because renderDetail
    branches on them: threshold series are binary met/miss with a `raw` count
    for the label, streak series are per-game hit counts, and count/rate series
    are plain per-game values.
    """
    out = []
    for i in range(n):
        wobble = ((seed * 7 + i * 13) % 5) - 2
        day = "2026-07-%02d" % (i + 1)
        if kind == "threshold":
            raw = max(0, 1 + wobble + (1 if i % 3 else 0))
            out.append({"date": day, "value": 1 if raw else 0, "raw": raw})
        elif kind == "streak":
            out.append({"date": day, "value": max(1, 1 + (wobble % 3))})
        else:
            base = float(value) if value else 1.0
            v = max(0, round(base * (0.55 + ((seed + i) % 6) * 0.15), 1))
            out.append({"date": day, "value": int(v) if kind == "count" else v})
    return out


#: Attached to Aaron Judge on every HITTING board he appears on (never on
#: strikeouts, which is Skubal-only anyway) -- the SAME object each time, on
#: purpose. That mirrors fetchers/mlb.py's enrich_with_vs_next_starter, which
#: caches the next opposing starter per TEAM and the career line per (batter,
#: pitcher) pair, not per stat category -- so every hitting-category record for
#: one player carries an identical vs_next_starter. Giving every board its own
#: distinct copy here would test a scenario the real pipeline cannot produce,
#: and would hide a regression where playerVsNextStarter() started reading a
#: per-category field instead of the shared one.
VS_NEXT_STARTER = {
    "pitcher_name": "Chris Sale", "game_date": "2026-07-29",
    "hits": 3, "ab": 11, "hr": 1, "rbi": 2, "avg": ".273",
}


def _board(board):
    """One category, ranks 1..n over its own ordering of the roster."""
    n = len(board["order"])
    players = []
    for i, name in enumerate(board["order"]):
        # Values descend from the board's top so rank and value never disagree.
        if board["kind"] == "threshold":
            value = round(board["top"] - i * 0.06, 2)
            met, window = int(round(value * 20)), 20
        elif board["kind"] == "count":
            value = max(1, int(board["top"]) - i)
            met, window = None, None
        elif board["kind"] == "streak":
            value = max(1, int(board["top"]) - i * 2)
            met, window = None, None
        else:
            value = round(board["top"] - i * 0.35, 2)
            met, window = None, None
        span = 20 if board["kind"] == "threshold" else 10
        players.append({
            "rank": i + 1, "entity": name, "team": "Sample Club",
            "team_abbr": TEAMS[name][0],
            "team_color": TEAMS[name][1],
            "logo_path": "assets/logos/mlb/147.png",
            "position": "SP" if name == "Tarik Skubal" else "RF",
            "value": value, "total_qualified": 142, "window": window, "met": met,
            "series": _series(board["kind"], value, span, i + 1),
            "vs_next_starter": VS_NEXT_STARTER if name == "Aaron Judge" else None,
        })
    return {
        "key": board["key"], "label": board["label"],
        "short_label": board["short_label"], "unit": "",
        "kind": board["kind"], "sub": board["sub"], "players": players,
    }


#: The committed mock carries `summary` but no `story`, so every AI note in the
#: suite renders as a single sentence. The REAL pipeline populates both --
#: generate_insights.py asks the model for a 2-3 sentence story alongside the
#: one-line summary and passes it through to insights.players / insights.games
#: -- which means the mock alone can never exercise the AI note at the length it
#: actually ships at, and the note is the tallest thing in an expanded card.
#: Same reasoning as the synthesised signal scores below.
STORY = (
    "The road offence has been the more consistent of the two all month, and "
    "the bullpen gap is what keeps showing up in the late innings rather than "
    "anything in the starting matchup. Neither side has faced this rotation "
    "since the last series."
)


def _with_signals(game, i):
    """Attach a best angle, ranked signal scores and an AI story to a mock game.

    Cards.gameRow renders up to three chips from best_angle + signal_scores,
    deduped on market|side. Long market labels on purpose: they are what makes
    the strip wrap to a second line, which is the case worth rendering.
    """
    away = (game.get("away") or {}).get("abbr") or "AWY"
    home = (game.get("home") or {}).get("abbr") or "HME"
    game = dict(game)
    game["best_angle"] = {
        "market": "First Five Moneyline", "side": away,
        "bet_type": "f5_moneyline", "score": 78 - i * 4,
    }
    game["signal_scores"] = [
        {"market": "Team Total Over", "side": home, "score": 71 - i * 3},
        {"market": "Run Line", "side": away, "score": 64 - i * 2},
        {"market": "Game Total Under", "side": None, "score": 58 - i},
    ]
    # THE FIRST GAME IS PRICED AND THE REST ARE NOT, on purpose: both states have
    # to render and the UNPRICED one is the half that regresses silently. ESPN
    # drops a game's odds block at kickoff, so most live cards lose their price
    # mid-game -- an empty row or a stray "undefined" there would sit on screen
    # for hours. Shaped exactly like generate_insights._price_block's output.
    if i == 0:
        game["price"] = {
            "american": -180, "display": "-180",
            "break_even": 0.6429, "break_even_display": "64%",
            "provider": "DraftKings", "spread": "BOS -1.5",
            # The market's own opinion, alongside the model's: this line
            # shortened after the pick existed. Plus the game's shape, which is
            # display only -- nothing here predicts margin or total.
            "opened": "-150", "move_display": "+3.5pp", "move_direction": "toward",
            "spread_move": "-1 → -1.5", "total": 8.5,
            # The plain-words fields the card prints (2026-09-25 redesign).
            "market_display": "-150 → -180", "move_text": "moved toward " + away,
            "spread_text": "BOS -1.5 (opened BOS -1)",
        }
        # A real availability note, verbatim from fetchers.nfl.qb_availability_note
        # on nflverse's 2026-09-25 injury report (see test_caution_notes).
        game["caution_notes"] = [
            "CHI QB Caleb Williams: did not practice (hamstring) (week 3 practice report, no game status)"]
        # The model's pick line, shaped exactly as nfl_winprob.display returns
        # it (test_nfl_winprob pins that shape; this pins the renderer).
        game["model_pick"] = {"side": home, "chance": 0.6312, "market_chance": 0.5874,
                              "fitted_at": "2026-11-10"}
    # THE THIRD GAME IS SUPPRESSED FOR PRICE, and it keeps its Signal Scores.
    # That combination is the whole point of the bettability filter: the model
    # still has an opinion, it just is not backable at -8000, and a card that
    # simply went quiet would be indistinguishable from one where the model saw
    # nothing. Shaped exactly like espn_odds.apply_bettability's output.
    if i == 2:
        game["best_angle"] = None
        game["no_bet"] = {
            "reason": "price", "american": -8000, "display": "-8000",
            "break_even": 0.9877, "break_even_display": "99%",
            "cap_display": "91%", "spread": "HOU -29.5",
            "score": 91, "side": home,
        }
    game.setdefault("story", STORY)
    return game


def _with_story(player):
    """Same gap on the players side: mock players carry summary, never story."""
    player = dict(player)
    player.setdefault("story", STORY)
    return player


def _as_team_profile(team):
    """Reshape a mock team into the profile the pipeline actually emits.

    The mock is the deferred Phase 2 fixture: it keys the brand colour as
    `color` and carries AI `headline`/`summary`. The real builder keys
    `team_color` and emits neither, so a fixture that kept the mock's shape
    would test a card this app no longer renders -- and in particular would
    never catch teamTag falling back to the placeholder grey. Identity, pulse
    and signals carry over unchanged; they are the same shape either way."""
    return {
        "id": team.get("id"),
        "sport": "mlb",
        "abbr": team.get("abbr"),
        "name": team.get("name"),
        "team_color": team.get("color"),
        "pulse": team.get("pulse"),
        "signals": team.get("signals"),
    }


def _bets():
    """The Bets tab's board, built by the REAL bet_board.build from real games
    (tools/verify/bets_fixture.json) rather than shaped by hand, so the page is
    tested against exactly what the pipeline emits. The ledger is the fixture's
    one real priced NFL row plus its 30 real CFB rows with the documented
    break_even edit, so both the unproven and the proven state render."""
    import yaml
    import bet_board
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "bets_fixture.json")) as fh:
        fx = json.load(fh)
    with open(os.path.join(REPO, "config.yaml")) as fh:
        config = yaml.safe_load(fh)
    ledger = fx["ledger_real_priced"] + [dict(r, break_even=0.75) for r in fx["cfb_rows"]]
    return bet_board.build(fx["entities"], config, ledger)


#: The quarterback cards, by (case, club, week) of nfl_live_inputs_fixture.json.
#: The first two are the cards the owner found contradicting themselves.
NFL_CARDS = {
    "first missed game, home": ("2026_SEA", "SEA", 9),
    "first missed game, away": ("2026_JAX", "JAX", 15),
    "second missed game": ("2026_NE", "NE", 13),
    "fourth missed game": ("2026_NE", "NE", 15),
    "carried forward": ("2026_NE", "NE", 16),
    "reserve list": ("2020_DAL", "DAL", 7),
    "backup out too": ("2020_DAL", "DAL", 8),
    "backup on reserve too": ("2022_NE", "NE", 5),
    "back from injury": ("2021_CHI", "CHI", 14),
    "schedule named a man who sat": ("2026_JAX", "JAX", 16),
    "nobody has started": ("2026_NE", "NE", 1),
    # The reviewer's case, 2026-12-22: the same game with week 15's player
    # statistics late, half published and gone; then the roster file gone.
    "statistics delayed": ("2026_JAX", "JAX", 16, "delayed"),
    "statistics partial": ("2026_JAX", "JAX", 16, "partial"),
    "statistics unavailable": ("2026_JAX", "JAX", 16, "players"),
    "roster unavailable": ("2026_MIA", "MIA", 11, "rosters"),
    # The same day's second case: a file that answers, with nothing in it.
    "injury report 404": ("2026_JAX", "JAX", 16, "404", "injuries"),
    "injury report empty": ("2026_NE", "NE", 9, "empty", "injuries"),
    "roster empty": ("2026_NE", "NE", 14, "empty", "rosters"),
    "team statistics empty": ("2026_NE", "NE", 9, "empty", "stats"),
}


def _nfl_cards():
    """{name: card}, each the REAL builder's entity for a real game, put through
    the pipeline's own _build_games_section. run.js renders them and reads the
    page, because every check on this defect used to read a field and pass while
    the card contradicted itself. Their chances come from nfl_model_fixture.json,
    which nfl_cases puts in place of the fit the weekly job rewrites."""
    import generate_insights
    from tools.verify import test_nfl_live_inputs as nfl_cases
    out = {}
    for name, (key, team, week, *missing) in NFL_CARDS.items():
        tables, fail = nfl_cases.case(key), ()
        if missing == ["delayed"]:
            tables = nfl_cases.without(tables, week - 1)
        elif missing == ["partial"]:
            tables = nfl_cases.halved(tables, week - 1)
        elif missing and missing[0] in ("404", "empty"):
            tables = dict(tables, **{missing[1]: None if missing[0] == "404" else []})
        elif missing:
            fail = missing
        game = next(g for g in tables["games"] if g["week"] == str(week)
                    and team in (g["home_team"], g["away_team"]))
        entities, _ = nfl_cases.build(tables, game["gameday"], fail=fail)
        entity = dict(entities[game["game_id"]], gamePk=name)
        out[name] = generate_insights._build_games_section({name: entity}, {})[0]
    return out


def _picks(logs=None):
    """The Picks tab's block for run.js's `picks` group, built by the REAL
    prediction_cards.build from real games (prediction_cards_fixture.json):
      morning  the 12 games of 2026-12-20, where nothing qualifies
      late     the unverified quarterback and the line taken down
      bet      EDIT: morning with WAS at -185 in the game, the snapshot and the
               confirmed quote, the one case where a single is a BET
      afternoon
               EDIT: morning's own prices on a page built at 2 PM ET, hours after
               their fifteen minutes, with four games left
      eve      the 5 AM page of 2026-12-24, that day's 3 games and Christmas Day's 8
               (christmas_eve_fixture.json): two days on one board, and a boosted BET
    and each board, for the boost: `boosts` is decision_log's answer to the five
    reference promos, to a 5% boost nothing is worth, and to a five-leg one. The model is the fixture's own: the
    weekly refit rewrites the live file.

    `record` is what decision_log.py writes down for the same cards, so run.js
    can hold every drawn card to it. `report` follows the one BET on: settled with
    the real final (ATL 22, WAS 21) and printed by learning_report.py. `logs`, a
    dict, is given each set's recorded rows (test_evidence counts bets in them)."""
    import yaml
    import bet_board
    import boost_log
    import decision_log
    import learning_report
    import nfl_winprob
    import prediction_cards
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "prediction_cards_fixture.json"), encoding="utf-8") as fh:
        fx = json.load(fh)
    with open(os.path.join(REPO, "config.yaml")) as fh:
        config = yaml.safe_load(fh)
    live, out, promos = nfl_winprob.current_model, {}, boost_log.REFERENCE_PROMOS
    nfl_winprob.current_model = lambda path=None: fx["model"]
    boost_log.REFERENCE_PROMOS = promos + [("b5-3leg-300", {"boost_pct": 5, "min_legs": 3, "min_total_american": 300}),
                                           ("b50-5leg-300", {"boost_pct": 50, "min_legs": 5, "min_total_american": 300})]
    try:
        with open(os.path.join(here, "christmas_eve_fixture.json"), encoding="utf-8") as fh:
            eve = json.load(fh)
        for name in ("morning", "late", "bet", "afternoon", "eve"):
            part = eve if name == "eve" else json.loads(json.dumps(fx["late" if name == "late" else "morning"]))
            for g in part["games"] if name != "eve" else ():       # its reasons are the page's own
                g["factors"] = prediction_cards.factors(dict(part["entities"][str(g["id"])], caution_notes=g.get("caution_notes")), config)
                if name == "bet" and g["home"]["abbr"] == "WAS":
                    g["odds"]["home_ml"] = -185
            if name == "bet":
                next(s for s in part["snapshots"] if s["prices"]["draftkings"]["home"] == -249)["prices"]["draftkings"]["home"] = -185
                next(l for l in part["legs"] if l["side"] == "WAS")["shop"]["draftkings"] = -185
            if name == "afternoon":
                part["now"] = "2026-12-20T19:00:00+00:00"
            data = {"generated_at": part["now"], "insights": {"games": part["games"], "bets": {"legs": part["legs"]}}}
            now = datetime.datetime.fromisoformat(part["now"])
            data["insights"]["picks"] = prediction_cards.build(data, part["snapshots"], fx["ledger"], config, now)
            rows, _ = decision_log.capture(data, [], now, decision_log._iso(now + datetime.timedelta(minutes=1)))
            # The same games as bet_board lists them, so the two tabs can be compared.
            entity = (part.get("entities") or {}).get
            board = bet_board.build({str(g["id"]): dict(entity(str(g["id"]), {}), **dict(g, gamePk=g["id"])) for g in part["games"]}, config, fx["ledger"])
            out[name] = {"now": part["now"], "legs": part["legs"], "rows": {k: board[k] for k in ("straight", "parlay")}, "picks": data["insights"]["picks"],
                         "boosts": [r for r in rows if r["type"] == "boost"],
                         "record": {r["key"].replace("|", ":", 1): {
                             "views": {v: r["sides"][k]["abbr"] if k else None for v, k in r["views"].items()}, "unclear": r["unclear"],
                             "sides": {s["abbr"]: {"status": decision_log.shown(r, k), "american": s["american"]} for k, s in r["sides"].items()}}
                             for r in rows if r["type"] == "decision"}}
            if name == "bet":
                with open(os.path.join(here, "decision_log_fixture.json"), encoding="utf-8") as fh:
                    final = json.load(fh)["results"]
                rows += decision_log.settle(rows, lambda sport, slate, gid: final.get(sport + "|" + gid), now + datetime.timedelta(days=1))
                bet = next(g for g in decision_log.games(rows) if g["status"] == "BET")
                out[name]["graded"] = {k: bet["side"][k] for k in ("side", "american", "outcome", "profit")}
                out[name]["report"] = learning_report.build([], rows, [], [], learning_report.load_register(), config, now + datetime.timedelta(days=2))[0]
            if logs is not None:
                logs[name] = rows
    finally:
        nfl_winprob.current_model, boost_log.REFERENCE_PROMOS = live, promos
    return out


def _leg_minimum(eve):
    """PYTHON'S OWN ANSWERS ABOUT THE SHORTEST PRICE AN OFFER ALLOWS A LEG, for run.js to
    hold bets.js to and test_parlay_boost to hold to the truth (2026-12-26).
      table    every minimum from -101 to -400 and both spellings of even money, with the
               leg a point shorter, the leg at it and the leg a point longer: 1 allowed, 0
               refused. `board` as bet_board stores a leg, `exact` and `rounded` for one with
               no American price, whole and to six places
      offers   decision_log's answer on the page of 2026-12-24 (`eve`, _picks' set) to 50%
               on two legs at +100, at the minimums around UNLV's -155"""
    import boost_log
    import decision_log
    import parlay_boost
    table = []
    for floor in list(range(-400, -99)) + [100]:
        legs = [-101, -100, 100] if abs(floor) == 100 else [floor - 1, floor, floor + 1]

        def allowed(leg):
            return "".join(str(len(parlay_boost.eligible_legs([dict(leg(a, parlay_boost.american_to_decimal(a)), fair=0.5)],
                                                              {"leg_floor_american": floor}))) for a in legs)
        table.append({"floor": floor, "legs": legs, "board": allowed(lambda a, d: {"american": a, "decimal": round(d, 6)}),
                      "exact": allowed(lambda a, d: {"decimal": d}), "rounded": allowed(lambda a, d: {"decimal": round(d, 6)})})
    promos, now = boost_log.REFERENCE_PROMOS, datetime.datetime.fromisoformat(eve["now"])
    boost_log.REFERENCE_PROMOS = [(str(f), {"boost_pct": 50, "min_legs": 2, "min_total_american": 100, "leg_floor_american": f}) for f in (-156, -155, -154)]
    try:
        rows = decision_log.boosts({"generated_at": eve["now"], "insights": {"picks": eve["picks"], "bets": {"legs": eve["legs"]}}}, [], now,
                                   decision_log._iso(now + datetime.timedelta(minutes=1)))
    finally:
        boost_log.REFERENCE_PROMOS = promos
    return {"table": table, "offers": [{"floor": int(r["promo_id"]), "status": r["status"], "code": r["code"],
                                        "legs": ["{} {:+d}".format(l["side"], l["american"]) for l in r["legs"]], "value": r.get("value")} for r in rows]}


def _total_minimum():
    """EVERY TICKET SO NEAR A MINIMUM TOTAL THAT ROUNDING COULD DECIDE IT (2026-12-26), with
    the truth and Python's answer, for run.js to hold bets.js to and test_parlay_boost to
    hold parlay_boost to. Two and three legs from -101 to -400 at seven totals, and one leg at
    each price. Six places move a leg by 5 in ten million at most, so three legs by 1.5 in a
    million: those within 5 in a million of the line are all that can matter. Whole numbers
    only, so the truth is not a float's.
      [total, legs, 1 when it pays the total or more, Python's answer, 0 when exactly on it]"""
    import parlay_boost
    near = set()

    def look(total, legs):
        pays, stake = 1, 1
        for p in legs:
            pays, stake = pays * (p + 100), stake * p
        gap = pays * 100 - stake * (total + 100)
        if abs(gap) * 200000 <= stake * (total + 100):
            near.add((total, tuple(-p for p in legs), int(gap >= 0), (gap > 0) - (gap < 0)))

    for total in (100, 150, 200, 250, 300, 400, 500):
        for a in range(101, 401):
            for b in range(a, 401):
                pays, stake = (a + 100) * (b + 100), a * b
                look(total, (a, b))
                # The third leg that lands on the line lies between these two whole prices.
                short = stake * (total + 100) - pays * 100
                c = pays * 10000 // short if short > 0 else 0
                for last in (c, c + 1):
                    if b <= last <= 400:
                        look(total, (a, b, last))
    # One leg, held to its own price and to the prices a point either side.
    near |= {(-t, (-p,), int(p <= t), (p < t) - (p > t)) for t in range(101, 401) for p in (t - 1, t, t + 1) if p > 100}
    rows = []
    for total, legs, truth, side in sorted(near):
        board = [{"game": str(i), "label": str(i), "american": a, "decimal": round(parlay_boost.american_to_decimal(a), 6), "fair": 0.5}
                 for i, a in enumerate(legs)]
        promo = {"boost_pct": 50, "min_legs": len(legs), "max_legs": len(legs), "min_total_american": total}
        said = {int(parlay_boost.check(board, promo) == []), parlay_boost.suggest(board, promo)["qualifying"]}
        rows.append([total, list(legs), truth, said.pop() if len(said) == 1 else "check and suggest differ", side])
    return rows


def _boost_proofs():
    """WHEN "NO BET" ON A BOOST IS TRUE (2026-12-30): made-up NBA games on a made-up day, put
    through the REAL bet_board, line_shop.attach, prediction_cards and decision_log, for
    test_decision_log to hold to what each case must say and run.js to hold the page to.
      boards  one page each, as JSON text. Every book has the same price, so a leg at -150 is worth
              0.94 a dollar before a boost: five of them at +800 and 50% are worth it
              (+8.2%), and no fewer reach +800
      cases   [name, board, sports the offer names, terms, status, code, legs on the ticket]
              with Python's answer. Its reference promos name no sport, so the page alone is
              asked about those that do (`page` says what it must answer)
      now     when the page went up, which is when both are asked"""
    import copy
    import yaml
    import bet_board
    import boost_log
    import decision_log
    import line_shop
    import prediction_cards
    with open(os.path.join(REPO, "config.yaml")) as fh:
        config = yaml.safe_load(fh)
    now = datetime.datetime(2030, 7, 10, 16, 0, tzinfo=datetime.timezone.utc)
    up, iso = now + datetime.timedelta(minutes=1), decision_log._iso

    def page(prices, minutes=1, failed=()):
        read, entities, games, rows = iso(now - datetime.timedelta(minutes=minutes)), {}, [], []
        for i, (h, a) in enumerate(prices):
            gid, start = str(1000 + i), iso(now + datetime.timedelta(hours=6, minutes=i))
            g = {"sport": "nba", "start": "6 PM", "start_utc": start, "odds": {"home_ml": h, "away_ml": a, "provider": "DraftKings", "captured_at": read},
                 "home": {"abbr": "H%02d" % i, "name": "Home %02d" % i, "color": "#123456"}, "away": {"abbr": "A%02d" % i, "name": "Away %02d" % i, "color": "#654321"}}
            games.append(dict(g, id=gid))
            entities[gid] = dict(g, gamePk=gid)
            rows.append({"type": "snapshot", "sport": "nba", "reference": "pinnacle", "captured_at": read, "capture_date": "2030-07-10",
                         "game": {"id": gid, "home": "H%02d" % i, "away": "A%02d" % i, "start_utc": start, "game_date": "2030-07-10"}, "event": {"commence_time": start},
                         "prices": {b: {"home": h, "away": a, "last_update": read, "title": t} for b, t in
                                    (("draftkings", "DraftKings"), ("pinnacle", "Pinnacle"), ("fanduel", "FanDuel"), ("betmgm", "BetMGM"))}})
        board = bet_board.build(entities, config, [])
        line_shop.attach(board, rows, config, now)
        data = {"generated_at": iso(now), "insights": {"games": games, "bets": {"legs": board["legs"]}, "games_failed": list(failed), "ui": {}}}
        data["insights"]["picks"] = prediction_cards.build(data, rows, [], config, now)
        return data

    def reference(at):
        """EDIT, the owner's reviewer's board: DraftKings' price 13 minutes old, the books' average
        58% on the favorite, Pinnacle's 54%, and its comparison good until `at` (None: taken away)."""
        data = page([(-150, 135)], minutes=12)
        side = next(x for x in data["insights"]["picks"]["cards"][0]["sides"].values() if x["american"] == -150)
        leg = next(l for l in data["insights"]["bets"]["legs"] if l["american"] == -150)
        side["market"] = .58
        leg["shop"] = dict(leg["shop"], fair=.54, expires_at=iso(at)) if at else None
        data["insights"]["bets"]["legs"] = [leg]
        return data

    def unshopped(data, keep=0):
        for l in data["insights"]["bets"]["legs"]:
            if int(l["id"]) >= 1000 + keep:
                l["shop"] = None
        return data

    def dark(data):
        data["insights"]["bets"]["legs"] = [l for l in data["insights"]["bets"]["legs"] if l["id"] != "1000"]
        return data

    one, five = (-150, 135), [(-150, 135)] * 5
    boards = {"five": page(five), "46": page([one] * 46), "47": page([one] * 47), "none": page([]), "three": page([one] * 3), "short": page([(-240, 200)] * 3),
              "five, no NFL": page(five, failed=["nfl"]), "none, no NFL": page([], failed=["nfl"]), "three, no NFL": page([one] * 3, failed=["nfl"]),
              "five, one checked": unshopped(page(five), 1), "short, one dark": dark(page([(-240, 200)] * 3)),
              "current": reference(up + datetime.timedelta(seconds=70)), "lapsed": reference(up - datetime.timedelta(seconds=5)), "gone": reference(None)}
    big, one_leg = {"boost_pct": 50, "min_total_american": 800}, {"boost_pct": 25, "min_legs": 1, "max_legs": 1}
    small = {"boost_pct": 5, "min_legs": 2}
    cases = []
    for name, board, sports, promo, answer in (
            ("2 to 5 legs", "five", [], dict(big, min_legs=2, max_legs=5), None),
            ("3 to 5 legs", "five", [], dict(big, min_legs=3, max_legs=5), None),
            ("2 to 4 legs", "five", [], dict(big, min_legs=2, max_legs=4), None),
            ("2 legs, no most", "five", [], dict(big, min_legs=2), None),
            ("46 games", "46", [], dict(big, min_legs=3, max_legs=5), None),
            ("47 games", "47", [], dict(big, min_legs=3, max_legs=5), None),
            ("47 games, a boost nothing is worth", "47", [], dict(small, max_legs=5), None),
            ("a league missing, the games here worth it", "five, no NFL", [], dict(big, min_legs=3, max_legs=5), None),
            ("a league missing, nothing here", "none, no NFL", [], dict(big, min_legs=3), None),
            ("a league missing, too few here", "three, no NFL", [], dict(big, min_legs=5), None),
            ("a league missing, nothing here worth it", "three, no NFL", [], small, None),
            ("too few", "three", [], dict(big, min_legs=5), None),
            ("no games", "none", [], dict(big, min_legs=3), None),
            ("one leg of five checked", "five, one checked", [], dict(big, min_legs=5, max_legs=5), None),
            ("nothing worth it", "short", [], small, None),
            ("nothing worth it, one game with no price", "short, one dark", [], small, None),
            ("the comparison current", "current", [], one_leg, None),
            ("the comparison out five seconds", "lapsed", [], one_leg, None),
            ("no comparison", "gone", [], one_leg, None),
            ("NBA offer, the NFL missing: worth it", "five, no NFL", ["nba"], dict(big, min_legs=3, max_legs=5), ("BET", "bet")),
            ("NBA offer, the NFL missing: not worth it", "three, no NFL", ["nba"], small, ("NO BET", "no_ticket_worth_it")),
            ("NFL offer, the NFL missing", "five, no NFL", ["nfl"], dict(big, min_legs=3), ("UNAVAILABLE", "league_failed")),
            ("NBA and NFL offer, the NFL missing: worth it", "five, no NFL", ["nba", "nfl"], dict(big, min_legs=3, max_legs=5), ("BET", "bet")),
            ("NBA and NFL offer, the NFL missing: not", "three, no NFL", ["nba", "nfl"], small, ("UNAVAILABLE", "league_failed")),
            ("NFL offer, the NFL in and off that day", "five", ["nfl"], dict(big, min_legs=3), ("NO BET", "too_few_games")),
            ("hockey offer", "five", ["nhl"], dict(big, min_legs=3), ("UNAVAILABLE", "sport_not_covered")),
            ("NBA and hockey offer: worth it", "five", ["nba", "nhl"], dict(big, min_legs=3, max_legs=5), ("BET", "bet")),
            ("NBA and hockey offer: not", "short", ["nba", "nhl"], small, ("UNAVAILABLE", "sport_not_covered"))):
        case = {"name": name, "board": board, "sports": sports, "promo": promo}
        if answer:
            case["page"] = answer
        else:
            promos, boost_log.REFERENCE_PROMOS = boost_log.REFERENCE_PROMOS, [("made-up", promo)]
            try:
                row = decision_log.boosts(copy.deepcopy(boards[board]), [], now, iso(up))[0]
            finally:
                boost_log.REFERENCE_PROMOS = promos
            case.update(python=[row["status"], row["code"]], legs=len(row["legs"]), value=row.get("value"))
        cases.append(case)
    # Each page as one string: 47 games are long, and every other group loads this file too.
    return {"now": iso(up), "day": "2030-07-10", "boards": {k: json.dumps(b, separators=(",", ":")) for k, b in boards.items()}, "cases": cases}


def _possible():
    """300 made-up boards small enough to try every ticket on, for parlay_boost.possible:
      [[game, price, chance] ..., terms, [Python's answer, its size]]
    test_parlay_boost tries every ticket of each, and run.js asks bets.js the same."""
    import random
    import parlay_boost
    rnd, rows = random.Random(20261230), []

    def american(p):
        return -max(100, round(100 * p / (1 - p))) if p >= .5 else max(100, round(100 * (1 - p) / p))
    for _ in range(300):
        low, high = rnd.choice(((.5, .85), (.58, .88), (.7, .92)))
        legs = []
        for game in range(rnd.randint(2, 7)):
            q = rnd.uniform(low, high)
            pair = american(min(.97, q * 1.045)), american((1 - q) * 1.045)
            for price, fair in zip(pair, parlay_boost.no_vig(*pair)):
                legs.append([str(game), price, round(fair - .02 - rnd.choice((0, .02)) * rnd.random(), 9)])
        promo = {"boost_pct": rnd.choice((20, 30, 50, 100)), "min_legs": rnd.choice((1, 2, 3)), "max_legs": rnd.choice((None, 4, 5)),
                 "min_total_american": rnd.choice((None, 100, 300, 400, 800)), "leg_floor_american": rnd.choice((None, None, -200, -300))}
        rows.append([legs, promo, list(parlay_boost.possible([{"game": g, "american": a, "decimal": parlay_boost.american_to_decimal(a), "fair": f} for g, a, f in legs], promo))])
    return rows


def player_logs():
    """web/nba_player_logs.json: the REAL nba_player_logs.py over the 117 captured games of
    nba_boxscores_fixture.json. run.js counts the same games again from the raw capture."""
    import nba_player_logs
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "nba_boxscores_fixture.json"), encoding="utf-8") as fh:
        raw = json.load(fh)

    class Reply:
        def __init__(self, body):
            self.json = lambda: body

        def raise_for_status(self):
            pass

    class Feed:
        def get(self, url, params=None, timeout=None):
            if "event" in params:
                return Reply(raw["summaries"][params["event"]])
            month = str(params["dates"])[:6]
            return Reply({"events": [e for e in raw["events"] if e["date"].replace("-", "").startswith(month)]})

    data, _ = nba_player_logs.update({}, Feed(), datetime.date(2026, 11, 11), sleep=lambda s: None)
    out = os.path.join(REPO, "web", "nba_player_logs.json")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(nba_player_logs.dump(data))
    return out


def build():
    with open(MOCK) as fh:
        mock = json.load(fh)

    now = (datetime.datetime.now(datetime.timezone.utc)
           .replace(microsecond=0).isoformat().replace("+00:00", "Z"))
    picks = _picks()

    data = {
        "generated_at": now,
        "sports": {
            "mlb": {"label": "MLB", "categories": [_board(b) for b in BOARDS]}
        },
        # insights.js reads players/games/teams from here; only the components
        # gallery still comes from the committed mock.
        "insights": {
            "players": [_with_story(p) for p in mock["players"]],
            # The committed mock predates signal scores, so its games render no
            # market chips at all -- which meant the suite could never see the
            # chip strip that only appears with real pipeline data. Synthesised
            # here so the games view under test matches what actually ships.
            "games": [_with_signals(g, i) for i, g in enumerate(mock["games"])],
            "teams": [_as_team_profile(t) for t in mock["teams"]],
            "bets": _bets(),
            "ui": {},
        },
        # Read by run.js alone; the app ignores keys it does not know.
        "verify_nfl_cards": _nfl_cards(),
        "verify_picks": picks,
        "verify_leg_minimum": _leg_minimum(picks["eve"]),
        "verify_total_minimum": _total_minimum(),
        "verify_boost_proofs": _boost_proofs(),
        "verify_possible": json.dumps(_possible(), separators=(",", ":")),
    }

    with open(OUT, "w") as fh:
        json.dump(data, fh, indent=1)
    return OUT


if __name__ == "__main__":
    print("wrote %s" % build())
    print("wrote %s" % player_logs())
