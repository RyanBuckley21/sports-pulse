"""Offline replay, paper and journal invariants. python3 -m tools.verify.test_roi_lab

Sabotage check: extending QUOTE_TTL to a day must fail test_capture, and so must
counting a game the site held back.
"""

import json
import sqlite3
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

import boost_log
import cfb_challenger
import context_signals
import nba_challenger
import nfl_challenger
import nfl_signals
import roi_lab as lab
from tools import wager_log

NOW = lab.instant("2026-12-01T15:00:00Z")
START = "2026-12-01T21:00:00Z"
CONFIG = lab.signal_report.load_config()


class Replay(unittest.TestCase):
    def test_no_future(self):
        r = lab.sample(
            "nfl", "1", "2026-11-30", "A", 75, -130, 110, phase="regular", won=1, run=NOW.isoformat()
        )
        self.assertEqual(lab.train([r] * 40, "nfl", NOW)[0], 0)
        self.assertEqual(lab.train([r] * 40, "nba", NOW + timedelta(hours=1))[0], 0)
        n, beta = lab.train([r] * 40, "nfl", NOW + timedelta(hours=1))
        self.assertTrue(lab.decide(r, (n, beta), 0.91)["selected"])
        self.assertFalse(lab.decide(r, (n, beta), 0.5)["selected"])
        self.assertFalse(lab.decide(dict(r, phase="postseason"), (n, beta), 0.91)["selected"])
        self.assertFalse(lab.decide(dict(r, flags=["home_qb_out"]), (n, beta), 0.91)["selected"])
        self.assertIsNone(lab.metrics([])["roi"])
        self.assertEqual(lab.net(dict(r, won=None)), 0)

    def test_forward_tracking(self):
        from tools import paper_tracking as tracking

        with tempfile.TemporaryDirectory() as tmp:
            results = Path(tmp) / "results"
            promos = Path(tmp) / "promos"
            games = [dict(sport="nba", id=str(i), start=START) for i in range(3)]

            def resolve(leg):
                return "won"

            self.assertEqual(len(tracking.settle(games * 2, "2026-12-02", resolve, results)), 3)
            self.assertEqual(tracking.settle(games, "2026-12-02", resolve, results), [])
            legs = [
                dict(
                    g,
                    side="H",
                    at_home=True,
                    decimal=1.9,
                    fair=0.52,
                    shop=dict(fair=0.53),
                    start_utc=START,
                )
                for g in games
            ]
            board = dict(straight=legs, parlay=[], legs=legs)
            tracking.freeze_promos(board, NOW, promos)
            once = promos.read_text()
            tracking.freeze_promos(board, NOW, promos)
            self.assertEqual(once, promos.read_text())
            report = tracking.promo_report({("nba", g["id"]): "won" for g in games}, promos)
            self.assertGreater(report["reference"]["n"], 0)
            self.assertEqual(report["reference"]["n"], report["market"]["n"])

    def test_capture(self):
        odds = dict(home_ml=-120, away_ml=105, captured_at=NOW.isoformat(), provider="DraftKings")
        game = dict(
            sport="nfl",
            id="g",
            start_utc=START,
            home=dict(abbr="H"),
            away=dict(abbr="A"),
            season_phase="regular",
            odds=odds,
            betting_signals={"moneyline": dict(side="H", score=85)},
        )
        import bet_board

        board = bet_board.build({"g": dict(game, gamePk="g")}, CONFIG, [])
        snap = dict(
            type="snapshot",
            event=dict(commence_time=START),
            game=dict(id="g", home="H", away="A", start_utc=START),
            sport="nfl",
            captured_at=NOW.isoformat(),
            reference="pinnacle",
            prices=dict(
                draftkings=dict(home=-120, away=105, title="DraftKings", last_update=NOW.isoformat()),
                pinnacle=dict(home=-165, away=150, title="Pinnacle", last_update=NOW.isoformat()),
            ),
        )
        prior = lab.sample(
            "nfl",
            "x",
            "2026-11-01",
            "H",
            85,
            -120,
            105,
            phase="regular",
            won=1,
            run="2026-11-02T10:00:00Z",
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "paper"
            data = dict(insights=dict(bets=board, games=[game]))
            for minute in (0, 1):
                lab.capture(data, CONFIG, [prior] * 45, [snap], NOW + timedelta(minutes=minute), path)
            pick = json.loads(path.read_text())
            self.assertTrue(pick["selected"])
            self.assertEqual(pick["quote"]["draftkings"], pick["price"])
            self.assertEqual(lab.forward([], [], path)["pending"], 1)
            close = dict(prior, id="g", side="A", won=0, captured="2026-12-01T20:45:00Z")
            result = lab.forward([close], [], path)
            self.assertAlmostEqual(result["roi"], 100 / 120, places=5)
            self.assertEqual(result["clv_n"], 1)
            self.assertEqual(result["variants"]["nfl"]["current"]["wins"], 1)
            # A game the site held back was offered to nobody: no return on it, for any arm.
            held = Path(tmp) / "held"
            held.write_text(json.dumps(dict(pick, reason="Held back: his starter is unverified")) + "\n")
            self.assertEqual(lab.forward([close], [], held)["variants"], {})
            expired = Path(tmp) / "expired"
            lab.capture(data, CONFIG, [prior] * 45, [snap], NOW + timedelta(minutes=16), expired)
            self.assertTrue(board["price_snapshots"])
            skipped = json.loads(expired.read_text())
            self.assertIsNone(skipped["quote"])
            self.assertFalse(skipped["selected"])
        self.assertFalse(
            next(lab.paper(board, [game], [prior] * 45, CONFIG, NOW + timedelta(minutes=20)))["selected"]
        )

    def test_reasons_name_the_gate(self):
        q = dict(in_band=True, expires_at=(NOW + timedelta(minutes=5)).isoformat(), draftkings=-120)
        lean, odds = dict(american=-120), dict(moneyline_off=False)
        gap = lab.quote_gap
        self.assertIsNone(gap(q, lean, odds, NOW))
        self.assertEqual(gap(dict(q, in_band=False), lean, odds, NOW), "Outside reference range")
        self.assertEqual(gap(q, lean, dict(moneyline_off=True), NOW), "Line pulled")
        for stale in (None, dict(q, expires_at=NOW.isoformat()), dict(q, draftkings=-125)):
            self.assertEqual(gap(stale, lean, odds, NOW), "No fresh pair")

    def test_one_observation_a_day(self):
        """A usable observation is logged once per Eastern day; an unusable one does not count."""
        import bet_board

        def data(at, **changed):
            odds = dict(home_ml=-120, away_ml=105, captured_at=at.isoformat(), provider="Draft Kings")
            game = dict(sport="nba", id="g", start_utc="2026-12-03T21:00:00Z", home=dict(abbr="H"),
                        away=dict(abbr="A"), season_phase="regular", odds=dict(odds, **changed))
            return dict(insights=dict(bets=bet_board.build({"g": dict(game, gamePk="g")}, CONFIG, []), games=[game]))

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "paper"

            def run(hours, **changed):
                at = NOW + timedelta(hours=hours)
                lab.capture(data(at, **changed), CONFIG, [], [], at, path)
                return len(path.read_text().splitlines())

            self.assertEqual(run(0, moneyline_off=True), 1)
            self.assertEqual(run(1), 2)  # the first usable one is still wanted
            self.assertEqual(run(2), 2)
            self.assertEqual(run(3), 2)
            self.assertEqual(run(24), 3)  # a new Eastern day
            self.assertEqual(run(25), 3)

    def test_one_feed_down_keeps_the_other_sports(self):
        """Through the real resolver: a college outage must not lose the NBA result."""
        import contextlib
        import io

        from tools import paper_tracking as tracking

        adapters = lab.signal_report.SPORT_ADAPTERS
        asked = []

        def down(session, config, date):
            asked.append(date)
            raise OSError("feed down")

        nba = dict(fetch_slate=lambda s, c, d: {"1": {}}, observed_facts=lambda e: {"result": "H"},
                   is_called_off=lambda e: False)
        games = [dict(sport=s, id=i, start=START) for s, i in (("cfb", "7"), ("cfb", "8"), ("nba", "1"))]
        log = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, patch.dict(
            adapters, nba=nba, cfb=dict(nba, fetch_slate=down)
        ), contextlib.redirect_stdout(log):
            path = Path(tmp) / "results"
            tracking.settle(games, "2026-12-02", boost_log.adapter_resolver(None, {}), path)
            self.assertEqual([(r["sport"], r["home_result"]) for r in tracking.read(path)], [("nba", "won")])
            self.assertEqual(len(asked), 1)  # not re-asked per game
            self.assertIn("cfb results for 2026-12-01 unreadable (OSError: feed down)", log.getvalue())
            # Left open, so the next run settles them once the feed is back.
            with patch.dict(adapters, cfb=dict(nba, fetch_slate=lambda s, c, d: {"7": {}, "8": {}})):
                tracking.settle(games, "2026-12-02", boost_log.adapter_resolver(None, {}), path)
            self.assertEqual(len(tracking.read(path)), 3)

    def test_nba_summaries_ready_before_the_daily_run(self):
        """The archive has a slot after the 4 AM Eastern hold and before the daily run, summer and winter."""
        import slate_clock
        import workflow_clock as wc

        driven = wc.driven_workflows()
        for day in ("2026-12-22", "2027-04-05"):
            daily = lab.instant(day + "T10:00:00+00:00")
            slot = wc.latest_due(driven["capture-nba-prices.yml"], daily)
            self.assertEqual(wc.latest_due(driven["daily-stats-and-grade.yml"], daily), daily)
            self.assertFalse(slate_clock.grading_hold(slot), slot)
            self.assertEqual(slate_clock.eastern_date(slot), day)
            self.assertGreaterEqual(daily - slot, timedelta(minutes=20))

    def test_nba_summaries_wait_for_late_games(self):
        import contextlib
        import io

        import slate_clock
        from tools import capture_nba_replay as replay

        out = io.StringIO()
        with patch.object(sys, "argv", ["x"]), patch.object(slate_clock, "grading_hold", lambda: True), \
                patch.object(replay.nba, "fetch_events_through", side_effect=AssertionError("fetched")), \
                contextlib.redirect_stdout(out):
            replay.main()
        self.assertIn("held until 4 AM Eastern", out.getvalue())

    def test_missing_summary_is_announced(self):
        import contextlib
        import io

        game = dict(id="1", home="A", away="B", slate_date="2026-12-20", completed=True, home_score=90,
                    away_score=100, neutral_site=False, season_year=2027)
        box = dict(possessions=99.0, adjusted=-10, paint_home=40, paint_away=50)
        for saved, warned in ((dict(game, **box), False), (dict(game), True)):
            out = io.StringIO()
            with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(out), \
                    patch.object(nba_challenger, "DATA", Path(tmp)):
                (Path(tmp) / "nba_replay_2027.json").write_text(json.dumps(dict(games=[saved], prior={})))
                nba_challenger.attach(CONFIG, "2026-12-21", [game], {})
            self.assertEqual("no box-score summary (1)" in out.getvalue(), warned)

    def test_qb_rule_backtest_scores_production(self):
        """tools/nfl_qb_rule's lean IS the shipped score with a QB out, and its veto drops only own-QB picks."""
        from tools import nfl_qb_rule as rule

        weights = set(CONFIG["betting_signals"]["nfl"]["bet_types"]["moneyline"])
        for i in range(-6, 7):
            inp = nfl_signals.build_inputs("A", "H", -0.1, 0.02 * i, 0.03, 0.01 * i, 0.3, -0.2 * i, 1, 2, 7, 7)
            for home, away in ((True, False), (False, True), (True, True)):
                live = nfl_signals.score_game(CONFIG, "nfl", inp, dict(home_qb_out=home, away_qb_out=away))
                mine = rule.lean(CONFIG, inp, weights - {"off_epa"}, 0.3 * (away - home))
                self.assertEqual(rule.signal_core.round_half_up(100 * abs(mine)), live["moneyline"]["score"])
        row = dict(lean=dict(current=0.7), dec=dict(home=1.8, away=2.1), out=dict(home=True, away=False),
                   won=1, fair=0.54, home="H", away="A")
        rows = [row, dict(row, out=dict(home=False, away=True))]
        self.assertEqual([p["own_out"] for p in rule.bets(rows, "current", CONFIG)], [True, False])
        self.assertEqual([p["own_out"] for p in rule.bets(rows, "current", CONFIG, veto=True)], [False])

    def test_future_reports(self):
        report = dict(sport="nfl", id="1", home="H", away="A", source="test", captured_at=START)
        self.assertIsNone(
            context_signals.snapshot([report], "nfl", "1", "H", "A", NOW, lab.instant(START))
        )
        self.assertIsNone(nba_challenger._lineup_change(dict(report, start_utc=START), [report], NOW))
        self.assertIn(
            "Wind and passing exposure",
            context_signals.warnings(dict(report, wind_mph=25, outdoors=True, home_pass_rate=0.65), "H"),
        )

    def test_nba_current_score_hidden(self):
        game = dict(
            id="1",
            home="A",
            away="B",
            slate_date="2026-11-10",
            completed=True,
            home_score=90,
            away_score=100,
            neutral_site=False,
        )

        def forecast(score):
            return nba_challenger.forecast(
                CONFIG, game["slate_date"], [dict(game, home_score=score)], {}
            )

        self.assertEqual(forecast(10), forecast(150))

    def test_cfb_weeks(self):
        g = dict(
            game_id="1",
            season_type="regular",
            home_division="fbs",
            away_division="fbs",
            completed="TRUE",
            week=1,
            home_team="H",
            away_team="A",
            neutral_site="FALSE",
            start_date="2026-09-03",
            home_points=42,
            away_points=3,
        )
        rows = [dict(g, game_id=str(i), week=i) for i in range(1, 5)]
        self.assertEqual(cfb_challenger.ratings(rows, 3, "2026-09-20"), {})
        a = cfb_challenger.ratings(rows, 4, "2026-09-20")
        rows[-1]["away_points"] = 90
        self.assertEqual(a, cfb_challenger.ratings(rows, 4, "2026-09-20"))
        self.assertGreater(a["H"], 0)
        self.assertIsNone(cfb_challenger.pick(CONFIG, dict(g, season_type="postseason"), a, "A", "H"))

    def test_qb_no_inferred_future_starter(self):
        inputs = nfl_signals.build_inputs("A", "H", -0.2, 0.2, 0.1, -0.1, 0, 1, -7, 7, 6, 7)
        game = dict(
            week=4,
            game_type="REG",
            home_qb_id="new",
            home_team="H",
            away_team="A",
            home_score=50,
            away_score=0,
        )
        v = nfl_challenger.forecast(CONFIG, inputs, dict(home_qb_out=True), {}, [game], [], 4)
        self.assertIsNone(v["skip_qb"])
        self.assertIsNone(v["backup_proxy"])

    def test_opposite_legs(self):
        rows = []
        for side, outcome in (("A", "won"), ("B", "lost")):
            rows += [
                dict(
                    type="ticket",
                    slate_date="2026-12-01",
                    promo_id="promo",
                    kind=side,
                    captured_at=NOW.isoformat(),
                    decimal=2,
                    promo=dict(boost_pct=25),
                    legs=[dict(sport="nba", id="1", side=side, fair=0.6, game_date="2026-12-01")],
                ),
                dict(
                    type="result",
                    key=["2026-12-01", "promo", side],
                    outcome=outcome,
                    legs=[dict(result=outcome)],
                    return_per_dollar=1.25 if outcome == "won" else -1,
                ),
            ]
        worlds = []
        boost_log.ticket_null(rows, iters=200, _worlds=worlds)
        self.assertEqual(set(worlds), {0.5})

    def test_private_journal(self):
        db = sqlite3.connect(":memory:")

        def run(cmd):
            return wager_log.run(db, vars(wager_log.options().parse_args(cmd.split())))

        run("offer p --book DK --pct 50 --cap 5")
        run("accept a --offer p --book DK --leg game:A:100 --odds 150 --base 100 --stake 5")
        with self.assertRaises(ValueError):
            run("pass p --reason duplicate")
        self.assertIn("game", run("report")["open_exposure"])
        result = run("settle a --result won --payout 12.50 --close 100:100 --source test")
        self.assertEqual(result["settled"]["total"]["roi"], 1.5)
        self.assertEqual(result["settled"]["total"]["clv"], 0.25)
        with self.assertRaises(ValueError):
            run("settle a --result lost --payout 0")
        db.close()


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    if result.wasSuccessful():
        print(f"roi lab: {result.testsRun} tests pass")
    sys.exit(0 if result.wasSuccessful() else 1)
