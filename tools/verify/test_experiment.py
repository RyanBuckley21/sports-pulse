"""The forward test (experiment/): frozen models, what is written before a
game, and what may never leak into it.

    python3 -m tools.verify.test_experiment

Fixture: experiment_fixture.json, real files captured 2026-12-22 (its
_provenance says which). The probabilities it expects came from the pandas
research, not from the code under test. Scoreboard events are built here from
the captured rows' ids and start times. Nothing touches the network.

SABOTAGE-CHECKED: see the table in tools/verify/README.md ("forward test").
"""

import copy
import datetime
import json
import math
import os
import re
import sys
import tempfile
from unittest import mock

from collect import store
from experiment import capture, cfb, feeds, model, nba, nfl, report, seasons, settle

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "experiment_fixture.json"), encoding="utf-8") as fh:
    FX = json.load(fh)
THIS_SEASON = {"nfl": 2026, "nba": 2027, "cfb": 2026}
LATER = datetime.datetime(2027, 3, 1, tzinfo=datetime.timezone.utc)      # long after every made-up game below
APPROVED = {"versions": [{"id": "nba-v1", "sport": "nba", "season": 2027, "from": "2026-12-01", "config": "c",
                          "files": {"frozen": {"name": "nba_v1.json", "fingerprint": "a"}}}],
            "code_before_method": {}, "set_aside": [],
            "approved": {"method": [{"fingerprint": "m"}], "evaluation": [{"fingerprint": seasons.evaluation()}], "refresh": [], "review": []}}
passed = failed = 0


def frozen(sport):
    return feeds.frozen(sport, THIS_SEASON[sport])


def ok(name, cond, got=""):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
        print("FAIL  {}   {}".format(name, got))


def near(a, b, by=2e-6):
    return a is not None and b is not None and abs(a - b) <= by


def section(fn):
    """A crash is one named failure, so it cannot hide the checks after it."""
    try:
        fn()
    except Exception as exc:  # noqa: BLE001
        ok("{} ran to the end".format(fn.__name__), False, "{}: {}".format(type(exc).__name__, exc))


# ------------------------------------------------------ 1. the frozen models

def test_frozen_models():
    for sport, module in (("nfl", nfl), ("nba", nba), ("cfb", cfb)):
        fz = frozen(sport)
        for c in FX[sport]["cases"]:
            got = module.predict(fz, c["features"])
            for name, want in c["expected"].items():
                if name != "id":
                    # .0001: the fixture's features are rounded to six places
                    ok("{} {} {}: the research's number".format(sport, c["id"], name),
                       near(got[name]["prob"], float(want), 1e-4), (got[name]["prob"], want))
        flat = module.predict(fz, dict.fromkeys(FX[sport]["cases"][0]["features"]))
        ok(sport + ": every input missing still gives a chance, not a crash",
           all(0 < v["prob"] < 1 for v in flat.values()), flat)
    p, spread = model.ensemble([.6, .6, .6])
    ok("an ensemble that agrees with itself has no spread, and is not surer for it", near(p, .6) and near(spread, 0), (p, spread))
    p, spread = model.ensemble([.5, .7, .8])
    ok("spread is the sd of the log odds", near(spread, 0.570598, 1e-5), spread)
    ok("a missing value takes the tree's own branch, either way",
       (model.tree([0, 1.0, True, -1.0, 1.0], [None]), model.tree([0, 1.0, False, -1.0, 1.0], [None])) == (-1.0, 1.0))


# ------------------------------------------------- 2. nothing from the future

def test_no_look_ahead():
    fz = frozen("nfl")
    rows = []
    for g in FX["nfl"]["schedule"]:
        m = float(g["home_score"]) - float(g["away_score"])
        for off, dfn, s in ((g["home_team"], g["away_team"], 1), (g["away_team"], g["home_team"], -1)):
            rows.append({"t": int(g["week"]), "off": off, "dfn": dfn, "h": float(s), "pts": s * m / 2})
    state = {"pts": fz["ratings"]["pts"]}
    before = model.ratings([r for r in rows if r["t"] < 3], state, 3)
    ok("week 3's own results do not reach a week-3 rating", model.ratings(rows, state, 3) == before)
    ok("  and do reach week 4's", model.ratings(rows, state, 4) != before)
    solo = model.ratings([], state, 1)["pts"]
    ok("no games yet: last season's rating, carried at its frozen share",
       near(solo["O"]["DET"], state["pts"]["rho"] * state["pts"]["prior"]["O|DET"]))

    known, _ = nfl.elo_table(FX["nfl"]["schedule"], fz["elo"], 2026)
    changed = copy.deepcopy(FX["nfl"]["schedule"])
    for g in changed:
        if g["week"] == "3":
            g["home_score"], g["away_score"] = g["away_score"], g["home_score"]
    other, _ = nfl.elo_table(changed, fz["elo"], 2026)
    ok("a game's Elo gap ignores its own score",
       all(known[g["game_id"]] == other[g["game_id"]] for g in changed if g["week"] == "3"))

    games = FX["nba"]["games"]
    fz = frozen("nba")
    day = games[-1]["slate_date"]
    today = [g for g in games if g["slate_date"] == day]
    honest = nba.features([g for g in games if g["slate_date"] < day], FX["nba"]["teams"], FX["nba"]["players"],
                          fz, today, 2027, day)
    ok("NBA: tonight's finals, handed over by mistake, change nothing",
       nba.features(games, FX["nba"]["teams"], FX["nba"]["players"], fz, today, 2027, day) == honest)

    start = cfb.datetime.datetime(2026, 9, 5, 16, tzinfo=datetime.timezone.utc)

    def game(i, days, home, away, margin):
        when = start + datetime.timedelta(days=days)
        return {"id": str(i), "season": 2026, "start": when, "day": when.date(), "t": 35 + days, "home": home,
                "away": away, "home_team": home, "away_team": away, "home_conference": "Big Ten",
                "away_conference": "SEC", "nh": 1.0, "margin": margin}
    one = [game(1, 0, "Ohio State", "Texas", 7.0), game(2, 7, "Texas", "Ohio State", -3.0)]
    two = [one[0], dict(one[1], margin=30.0)]
    tg = {(str(i), t): {"dropbacks": 30, "epa": .1} for i in (1, 2) for t in ("Ohio State", "Texas")}
    fz = frozen("cfb")
    ok("college: a game's own score does not reach its features",
       cfb.features(one, tg, [], fz, one[1]["day"]) == cfb.features(two, tg, [], fz, one[1]["day"]))

    # The feed stopped naming passers in 2026 (cfb.NAMED_FLOOR).
    few = [("1", "Ohio State", "J. Sayin", 1, .5), ("1", "Texas", "A. Manning", 1, .5)]
    many = [(g, t, q, 30, 3.0) for g, t, q, _, _ in few]
    f = cfb.features(one, tg, few, fz, one[1]["day"])["2"]
    ok("one named dropback in sixty is no knowledge of the quarterback",
       (f["qbd"], f["qbchg"], f["qbret"]) == (None, 0.0, None), f)
    ok("  a feed that names them is used", cfb.features(
        one, {("1", t): {"dropbacks": 30} for t in ("Ohio State", "Texas")}, many, fz, one[1]["day"])["2"]["qbd"] is not None)


# ------------------------------------------------------------- 3. the inputs

def test_inputs():
    tg, passes = nfl.team_games([tuple(p) for p in FX["nfl"]["plays"]])
    ok("NFL plays: the same team rows as captured", all(
        near(tg[tuple(k.split("|"))][m], v) if isinstance(v, float) else tg[tuple(k.split("|"))][m] == v
        for k, row in FX["nfl"]["team_games"].items() for m, v in row.items()))
    jax = [(q, n) for _, club, _, q, n, _ in passes if club == "JAX"]
    ok("NFL passers: one man took every Jacksonville dropback in week 15, and he is not Lawrence",
       len(jax) == 1 and jax[0][0] != "00-0036971", jax)
    who = nfl.Passers(frozen("nfl")["qb"], 2026, passes)
    healthy = who.side("JAX", 16, {"id": "00-0036971", "out": False, "last_id": jax[0][0]}, False)[0]
    out = who.side("JAX", 16, {"id": "00-0036971", "out": True, "last_id": jax[0][0]}, False)[0]
    ok("NFL: a starter ruled out is not the man who is rated",
       near(healthy, who.rating("00-0036971", 16)) and near(out, who.rating(jax[0][0], 16)) and healthy != out)

    gone = nba.last_game_absence(FX["nba"]["players"], FX["nba"]["games"], frozen("nba"))
    played = [g for g in FX["nba"]["games"] if "BOS" in (g["home"], g["away"])]
    ok("NBA: the fixture holds Boston's first four games", len(played) == 4, len(played))
    two = sorted(played, key=lambda g: g["slate_date"])[:2]
    ok("NBA: absences need three games to know who is a regular",
       "BOS" in gone and "BOS" not in nba.last_game_absence(FX["nba"]["players"], two, frozen("nba")), gone)
    ids = [str(g["id"]) for g in sorted(played, key=lambda g: (g["slate_date"], g["id"]))]
    star = max((r for r in FX["nba"]["players"] if str(r["game_id"]) == ids[-1]), key=lambda r: float(r["minutes"] or 0))
    rest = [r for r in FX["nba"]["players"] if (str(r["game_id"]), r["athlete_id"]) != (ids[-1], star["athlete_id"])]
    less = nba.last_game_absence(rest, FX["nba"]["games"], frozen("nba"))
    squad = nba.regulars(FX["nba"]["players"], FX["nba"]["games"], frozen("nba"))["BOS"]
    ok("NBA: the regulars are listed by worth, and add up to the club's absence",
       near(sum(r["worth"] * (r["last"] - r["share"]) for r in squad), gone["BOS"], 1e-9)
       and [r["worth"] for r in squad] == sorted((r["worth"] for r in squad), reverse=True) and len(squad) >= 5, squad[:2])
    him = [r for r in nba.regulars(rest, FX["nba"]["games"], frozen("nba"))["BOS"] if r["id"] == str(star["athlete_id"])][0]
    ok("NBA: a regular who missed the last of four games: share three quarters, not there last time",
       (him["share"], him["last"]) == (.75, False), him)
    ok("NBA: the man with most minutes missing the last game lowers his club", less["BOS"] < gone["BOS"], (less, gone))
    broken = [dict(r, field_goals_attempted=None) if r["team_abbreviation"] == "BOS" else r for r in FX["nba"]["teams"]]
    ok("NBA: an unreadable box is no box, never a zero",
       not any(k[1] == "BOS" for k in nba.box_rates(broken)) and any(k[1] == "BOS" for k in nba.box_rates(FX["nba"]["teams"])))

    status, build = feeds.site_nfl.qb_status, feeds.nfl.features
    feeds.site_nfl.qb_status = lambda known, inj, qbs, club, week: {
        "id": "x", "last_id": None, "out": False, "doubt": "conflict" if club == "JAX" else None}
    feeds.nfl.features = lambda *a: {}
    try:
        _, doubt, sits = feeds.nfl_features({"known": [], "injuries": [], "quarterbacks": []}, {}, [
            {"game_id": "g", "home_team": "DAL", "away_team": "JAX"}, {"game_id": "h", "home_team": "SEA", "away_team": "LA"}], 2026, 16)
        _, _, turned = feeds.nfl_features({"known": [], "injuries": [], "quarterbacks": []}, {}, [
            {"game_id": "g", "home_team": "DAL", "away_team": "JAX"}], 2026, 16, turn="away")
    finally:
        feeds.site_nfl.qb_status, feeds.nfl.features = status, build
    ok("NFL: a game whose starter the evidence cannot settle is held out by name",
       doubt == {"g": "JAX starting quarterback unverified"}, doubt)
    ok("NFL: the what-if turns one side's starter round and leaves the other",
       (sits["g", "home"], sits["g", "away"], turned["g", "home"], turned["g", "away"]) == (False, False, False, True), turned)

    config = {"betting_signals": {"cfb": {"min_threshold": 40}}}
    ok("naming every side leaves the site's own settings alone",
       feeds.naming_every_side(config, "cfb")["betting_signals"]["cfb"]["min_threshold"] == 0
       and config["betting_signals"]["cfb"]["min_threshold"] == 40)
    lean = {"betting_signals": {"moneyline": {"side": "UL", "score": 39}}}
    ok("a lean under the site's threshold is marked as one it did not show",
       feeds.signal(lean, config, "cfb")["published"] is False
       and feeds.signal({"betting_signals": {"moneyline": {"side": "UL", "score": 40}}}, config, "cfb")["published"] is True)
    os.environ[feeds.site_cfb.CFBD_ALLOW_ENV] = "1"
    try:
        real, feeds.cfb_tables = feeds.cfb_tables, lambda s, y: (
            [{"day": datetime.date(2026, 12, 23), "home": "A", "away": "B", "id": "1", "t": 1, "season": 2026}], {}, {}, [])
        feats, feeds.cfb.features = feeds.cfb.features, lambda *a, **k: {}
        try:
            feeds.cfb_games(None, config, "2026-12-23")
            ok("college: refuses to run where a paid call could be made", False, "it ran")
        except RuntimeError as exc:
            ok("college: refuses to run where a paid call could be made", "CFBD" in str(exc), exc)
        finally:
            feeds.cfb_tables, feeds.cfb.features = real, feats
    finally:
        del os.environ[feeds.site_cfb.CFBD_ALLOW_ENV]


# --------------------------------------------------- 4. writing it down, once

ROWS = {r["sport"]: r for r in FX["rows"]}
NOW = datetime.datetime(2026, 12, 22, 14, 0, tzinfo=datetime.timezone.utc)


def event(gid, start, state="pre", home=(-150, 130), scores=(0, 0), name=None):
    name = name or {"pre": "STATUS_SCHEDULED", "in": "STATUS_IN_PROGRESS", "post": "STATUS_FINAL"}[state]
    comp = {"neutralSite": False, "competitors": [
        {"homeAway": "home", "score": str(scores[0]), "team": {"abbreviation": "LAL"}},
        {"homeAway": "away", "score": str(scores[1]), "team": {"abbreviation": "IND"}}]}
    if home:
        comp["odds"] = [{"provider": {"name": "DraftKings"}, "moneyline": {
            "home": {"close": {"odds": str(home[0])}, "open": {"odds": str(home[0])}},
            "away": {"close": {"odds": "+{}".format(home[1])}, "open": {"odds": "+{}".format(home[1])}}}}]
    return {"id": gid, "date": start, "competitions": [comp],
            "status": {"type": {"state": state, "completed": state == "post", "name": name}}}


class Answer:
    def __init__(self, payload):
        self.payload, self.status_code = payload, 200

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


class Session:
    def __init__(self, events):
        self.events = events

    def get(self, url, params=None, timeout=None, **kw):
        for sport, league in capture.collector.LEAGUES.items():
            if league + "/scoreboard" in url:
                if self.events.get(sport) is None:
                    raise IOError("no answer")
                return Answer({"events": self.events[sport]})
        raise AssertionError("unexpected request " + url)


class Feed:
    """experiment.feeds, serving the fixture."""
    def __init__(self, events, build=None, snaps=(), live=None):
        self.events, self.snaps, self.live = events, snaps, live
        self.SPORTS = {"nba": build or (lambda s, c, day: {"1": FACT, "2": FACT, "3": FACT})}

    def session(self):
        return Session(self.events)

    frozen = staticmethod(feeds.frozen)

    def line_prices(self, session):
        return list(self.snaps)

    def live_site(self, session):
        if self.live is None:
            raise ValueError("the page is down")
        return self.live


FACT = {"version": seasons.load("nba", 2027)[1], "features": ROWS["nba"]["inputs"], "games": 28, "missing": [], "home": "LAL", "away": "IND", "phase": "REG",
        "models": {k: v for k, v in ROWS["nba"]["models"].items() if k.startswith("nba")},
        "production": {"prob": None, "signal": {"side": "LAL", "score": 74, "published": True}}}


def run(folder, events, slot="morning", now=NOW, **kw):
    pilot = kw.pop("pilot", False)
    runs = capture.capture(folder, slot, pilot, {}, clock=lambda: now, feed=Feed({"nba": events}, **kw))
    return runs[0], store.read(os.path.join(folder, capture.FILE))


def quiet(fn, *a, **k):
    held, sys.stdout = sys.stdout, open(os.devnull, "w", encoding="utf-8")
    try:
        return fn(*a, **k)
    finally:
        sys.stdout.close()
        sys.stdout = held


def test_capture():
    with tempfile.TemporaryDirectory() as d:
        soon, later = "2026-12-23T00:00Z", "2026-12-23T03:30Z"
        events = [event("1", soon), event("2", later, home=None), event("3", "2026-12-22T13:50Z", "in"),
                  event("4", later), event("9", "2026-12-24T00:00Z")]
        r, rows = quiet(run, d, events)
        by = {x["id"]: x for x in rows}
        ok("every unstarted game today is written, priced or not", sorted(by) == ["1", "2"], sorted(by))
        ok("a started game is not predicted, and is counted", r["started"] == ["3"], r)
        ok("a game the models could not build is named, not dropped", r["unknown"] == ["4"], r)
        ok("another day's game is not today's", "9" not in by)
        one = by["1"]
        ok("the price is the one on offer, with its time",
           (one["market"]["decision"]["home"], one["market"]["decision"]["seen_at"]) == (-150, "2026-12-22T14:00:00Z"), one["market"])
        ok("no-vig chance and break-even are different numbers",
           near(one["market"]["decision"]["fair_home"], .57983, 1e-5) and near(one["market"]["decision"]["break_even_home"], .6))
        ok("no price: predicted, but not selectable, and says why",
           by["2"]["models"]["nba_ensemble"] and not by["2"]["eligible"]
           and by["2"]["why_not"] == ["no two-sided moneyline"]
           and all(not v["coverages"] and v["reason"].startswith(("held out", "no side")) for v in by["2"]["rules"].values()), by["2"]["rules"])
        ok("nobody asked about injuries: unknown, not healthy", one["availability"] is None, one["availability"])
        ok("the row names the code and the frozen numbers", set(one["version"]) >= {"code", "frozen", "config"}, one["version"])
        text = json.dumps(one)
        ok("nothing about a result or a closing price is in a prediction",
           not re.search(r"clos|result|winner|_score\"|final", text.replace("production_score", "").replace("signal_score", "")), text[:200])
        _, again = quiet(run, d, [event("1", soon, home=(-400, 320))], now=NOW + datetime.timedelta(hours=1))
        ok("a second morning run changes nothing", again == rows, len(again))
        _, both = quiet(run, d, [event("1", soon, home=(-400, 320))], slot="late", now=NOW + datetime.timedelta(hours=8))
        ok("the late slot is its own row, at its own price", [x["market"]["decision"]["home"] for x in both if x["id"] == "1"] == [-150, -400])
        ok("  and the first row is byte for byte what it was", both[:2] == rows)

        # A game that tips while the models are being built.
        clock = iter([NOW, NOW, NOW] + [NOW + datetime.timedelta(minutes=20)] * 9)
        with tempfile.TemporaryDirectory() as e:
            quiet(capture.capture, e, "morning", False, {}, clock=lambda: next(clock),
                  feed=Feed({"nba": [event("1", "2026-12-22T14:10Z"), event("2", soon)]}))
            ok("a game that began while we were working is not predicted",
               [x["id"] for x in store.read(os.path.join(e, capture.FILE))] == ["2"])

    with tempfile.TemporaryDirectory() as d:
        def broken(s, c, day):
            raise ValueError("feed is down")
        r, rows = quiet(run, d, [event("1", "2026-12-23T00:00Z")], build=broken)
        ok("a broken feed writes a run row that says so, and no prediction",
           r["ok"] is False and "feed is down" in r["error"] and not rows
           and store.read(os.path.join(d, capture.RUNS))[0]["ok"] is False, r)
        r, _ = quiet(run, d, None)
        ok("so does a scoreboard that does not answer", r["ok"] is False)


def test_slots():
    at = lambda h, m: capture.slot_at(datetime.datetime(2026, 12, 22, h, m, tzinfo=datetime.timezone.utc))  # noqa: E731
    ok("a run asks the clock which slot it is, late or not",
       [at(13, 5), at(16, 29), at(16, 30), at(20, 10), at(21, 35), at(23, 30), at(0, 10), at(12, 0)]
       == ["morning", "morning", None, None, "late", None, None, None])


def snapshot(at):
    return {"type": "snapshot", "sport": "nba", "captured_at": at, "game": {"id": "1"},
            "prices": {"a": {"home": -150, "away": 130}, "b": {"home": -170, "away": 145}, "c": {"home": -170, "away": None}}}


def test_what_was_known():
    fresh = capture.consensus(snapshot("2026-12-22T10:00:00Z"), NOW)
    ok("consensus: the mean of the books that priced both sides, with its own time",
       fresh["books"] == 2 and near(fresh["fair_home"], (.579832 + .606695) / 2, 1e-5) and fresh["seen_at"] == "2026-12-22T10:00:00Z", fresh)
    ok("consensus: yesterday morning's is not used", capture.consensus(snapshot("2026-12-21T07:00:00Z"), NOW) is None)
    ok("consensus: one taken after the prediction is not used", capture.consensus(snapshot("2026-12-22T15:00:00Z"), NOW) is None)
    ok("a pulled line is no price", capture.decision_price({"home_ml": -150, "away_ml": 130, "moneyline_off": True}, "") is None)
    ok("half a price is no price", capture.decision_price({"home_ml": -150, "away_ml": None}, "") is None)
    with tempfile.TemporaryDirectory() as d:
        fact = {"team": "LAR", "player": "A. Man", "position": "QB", "status": "Out", "source_time": "x"}
        store.append(os.path.join(d, "injuries.jsonl"), [
            {"key": "LAR|1", "source": "espn_injuries", "scope": "nfl", "seen_at": "2026-12-22T13:00:00Z", "event": "new", "fact": fact},
            {"key": "SEA|2", "source": "espn_injuries", "scope": "nfl", "seen_at": "2026-12-22T15:00:00Z", "event": "new",
             "fact": dict(fact, team="SEA")}])
        store.append(os.path.join(d, store.RUNS), [store.run_row("2026-12-22T13:00:00Z", "espn_injuries", "nfl", True, 1, 1)])
        got = capture.availability(d, "nfl", "LA", "SEA", NOW)
        ok("injuries: joined across the two spellings of a club, and only what was seen by then",
           got == {"home": [["A. Man", "QB", "Out", "x", "1"]], "away": []}, got)
        ok("injuries: a source quiet for two days is unknown",
           capture.availability(d, "nfl", "LA", "SEA", NOW + datetime.timedelta(days=2)) is None)
        ok("injuries: college is always unknown", capture.availability(d, "cfb", "LA", "SEA", NOW) is None)


# ------------------------------------------------------------- 5. the rules

def test_rules():
    sel = feeds.frozen("nba")["selection"]
    models = {"nba_ensemble": {"prob": .30, "spread": .2}}
    price = {"fair_home": .60}
    r = capture.convictions("nba", models, 30, {"side": "IND", "score": 60}, "LAL", price, sel)
    z = model.logit(.30)
    ok("each rule names its own side", {k: v[0] for k, v in r.items()} == {
        "market": "home", "independent": "away", "calibrated": "away", "signal_score": "away", "lower_bound": "away",
        "least_spread": "away", "combined": "home"}, r)
    ok("the lower bound is the conviction less the members' spread", near(r["lower_bound"][1], abs(z) - .2))
    ok("calibration uses the frozen factor", near(r["calibrated"][1], abs(z) * sel["calibration"]["all"]))
    early = capture.convictions("nba", models, 3, None, "LAL", price, sel)
    ok("  and is gentler early in a season", early["calibrated"][1] < r["calibrated"][1])
    ok("the independent rules do not see the price",
       all(capture.convictions("nba", models, 30, None, "LAL", p, sel)[k] == r[k]
           for p in (None, {"fair_home": .9}) for k in ("independent", "calibrated", "lower_bound", "least_spread")))
    none = capture.convictions("nba", models, 30, {"side": "No clear lean", "score": 40}, "LAL", None, sel)
    ok("no price, no market rule; no lean, no score rule",
       [none[k][0] for k in ("market", "combined", "signal_score")] == [None] * 3, none)
    cut = sel["thresholds"]["independent"]
    s = capture.select({"independent": ("home", cut["0.3"])}, sel["thresholds"], [])["independent"]
    ok("a game on the cut makes it, and every looser one", s["coverages"] == ["0.3", "0.4", "0.5", "0.75"], s)
    ok("the reason says which cut and by how much", "makes the 30% cut" in s["reason"], s["reason"])
    s = capture.select({"independent": ("home", 9.0)}, sel["thresholds"], ["JAX starting quarterback unverified"])["independent"]
    ok("a game held out is chosen by nothing, however strong", s["coverages"] == [] and "unverified" in s["reason"], s)
    ok("the site's score turned into a chance is on the home side's scale",
       capture.production_probability({"side": "LAL", "score": 74}, "LAL", sel) > .5
       > capture.production_probability({"side": "IND", "score": 74}, "LAL", sel))


# --------------------------------------------------------- 6. how it ended

def test_settling():
    day = "2026-12-22"
    end = settle.outcome(event("1", "2026-12-23T00:00Z", "post", scores=(101, 99)), day)
    ok("a final is settled by its score", (end["winner"], end["home_score"]) == ("home", 101), end)
    ok("a tie is a tie", settle.outcome(event("1", "2026-12-23T00:00Z", "post", scores=(20, 20)), day)["winner"] == "tie")
    ok("a game still going is not settled", settle.outcome(event("1", "2026-12-23T00:00Z", "in", scores=(50, 20)), day) is None)
    off = settle.outcome(event("1", "2026-12-23T00:00Z", "post", name="STATUS_POSTPONED"), day)
    ok("a postponed game is void, not 0-0", off["status"] == "void" and "winner" not in off, off)
    ok("a game moved to another day is void", settle.outcome(event("1", "2026-12-26T00:00Z", "post", scores=(9, 1)), day)["status"] == "void")
    with tempfile.TemporaryDirectory() as d:
        quiet(run, d, [event("1", "2026-12-23T00:00Z"), event("2", "2026-12-23T03:30Z")])
        before = open(os.path.join(d, capture.FILE), "rb").read()
        night = NOW + datetime.timedelta(hours=16)
        done = Session({"nba": [event("1", "2026-12-23T00:00Z", "post", scores=(90, 99)), event("2", "2026-12-23T03:30Z", "in")]})
        rows, bad = quiet(settle.settle, d, night, done)
        ok("only the finished game gets a result", [(r["key"], r["winner"]) for r in rows] == [("nba|1", "away")] and not bad, rows)
        ok("a second pass adds nothing", quiet(settle.settle, d, night, done)[0] == [])
        ok("settling never touches a prediction", open(os.path.join(d, capture.FILE), "rb").read() == before)
        rows, bad = quiet(settle.settle, d, night, Session({"nba": None}))
        ok("an outage settles nothing and says so", rows == [] and len(bad) == 1, bad)


def test_the_live_site():
    """The site's NFL weights are refitted every week, so its own page is a
    benchmark that moves. It is written beside the frozen one, never over it."""
    soon = "2026-12-23T00:00Z"
    game = {"sport": "nba", "start_utc": "2026-12-23T00:00:00Z", "away": {"abbr": "IND"}, "home": {"abbr": "LAL"},
            "betting_signals": {"moneyline": {"side": "LAL", "score": 74}}, "best_angle": {"side": "LAL", "score": 74}}
    other = dict(game, start_utc="2026-12-24T00:00:00Z")

    class Page:
        def get(self, url, **_):
            body = {feeds.SITE: json.dumps({"generated_at": "2026-12-22T10:11:00Z", "insights": {"games": [
                        other, game, {"sport": "epl", "start_utc": None}]}}),
                    feeds.MAIN_CONFIG: "a: 1", feeds.MAIN + "nfl_winprob.json": "{}"}[url]
            return type("Answer", (), {"content": body.encode(), "raise_for_status": lambda s: None})()
    page = feeds.live_site(Page())
    ok("live site: games are keyed by their Eastern day", ("nba", "2026-12-22", "IND", "LAL") in page["games"]
       and ("nba", "2026-12-23", "IND", "LAL") in page["games"] and len(page["games"]) == 2, list(page["games"]))
    ok("  with when it was built and which settings and weights made it",
       page["built_at"] == "2026-12-22T10:11:00Z" and len(page["config"]) == len(page["nfl_winprob"]) == 16
       and page["config"] != page["nfl_winprob"], page)
    with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as e, tempfile.TemporaryDirectory() as f:
        r, rows = quiet(run, d, [event("1", soon)], live=page)
        down, without = quiet(run, e, [event("1", soon)])
        _, empty = quiet(run, f, [event("1", soon)], live=dict(page, games={}))
    one, sel = rows[0], feeds.frozen("nba")["selection"]
    ok("what the page said is written, with its version",
       one["live"] == {"built_at": "2026-12-22T10:11:00Z", "config": page["config"], "fitted_at": None,
                       "prob": round(capture.production_probability(game["betting_signals"]["moneyline"], "LAL", sel), 6),
                       "basis": "Signal Score, read through a fitted curve", "signal": {"side": "LAL", "score": 74},
                       "pick": "LAL", "held": None, "reduced": None}, one["live"])
    same = {k: v for k, v in one.items() if k != "live"} == {k: v for k, v in without[0].items() if k != "live"}
    ok("  and changes nothing else in the row: no model, no rule, not whether it counts", same)
    ok("the page is down: predicted all the same, and the row says so",
       down["ok"] and down["live"] == "ValueError: the page is down" and without[0]["live"] == {"missing": down["live"]}, down)
    ok("not on the page is said, with the page's own time", empty[0]["live"]["missing"] == "not on the page"
       and empty[0]["live"]["built_at"] == "2026-12-22T10:11:00Z", empty[0]["live"])
    nfl_page = dict(page, games={("nfl", "2026-12-27", "JAX", "DAL"): {
        "win_prob": {"home": .5299, "fitted_at": "2026-12-15"}, "no_bet": {"reason": "unverified_starter"},
        "reliability": {"why": ["JAX starting quarterback unverified"]}}})
    got = capture.published(nfl_page, "nfl", "2026-12-27", {"home": "DAL", "away": "JAX"}, sel, NOW)
    ok("NFL: the site's own win model, the day it was fitted, and that the site held it back",
       (got["prob"], got["fitted_at"], got["nfl_winprob"], got["held"], got["reduced"], got["pick"])
       == (.5299, "2026-12-15", page["nfl_winprob"], "unverified_starter", ["JAX starting quarterback unverified"], None), got)

    # In the report: beside the frozen comparison, and no part of the verdict.
    def seen(i, live, fitted):
        r = fake(i, .55, .75, "home" if i % 4 else "away")
        return dict(r, live={"prob": live, "fitted_at": fitted, "config": "c" * 16})
    rows = [seen(i, .9 if i % 4 else .1, "2026-12-15" if i < 40 else "2026-12-22") for i in range(60)]
    plain = [dict(r, live=None) for r in rows]
    with mock.patch.object(seasons, "registry", lambda: APPROVED):
        text = "\n".join(report.sport_section("nba", rows, now=LATER))
        ok("the report compares both with the live site, and lists its versions",
           "nba_ensemble against live site" in text and "production_score against live site" in text
           and "| 2026-12-15 | 40 | 40 |" in text and "| 2026-12-22 | 20 | 20 |" in text, text[-900:])
        ok("  a perfect live site moves neither the verdict nor the conditions",
           report.verdict("nba", rows, now=LATER) == report.verdict("nba", plain, now=LATER)
           and report.conditions(rows, "nba_ensemble", "production_score")
           == report.conditions(plain, "nba_ensemble", "production_score"))
        ok("  rows written before it was logged still read", "Against the site" not in "\n".join(report.sport_section("nba", plain, now=LATER)))


def test_a_game_the_site_holds_is_held_here():
    """The site's builder knows a report that stopped updating from a quiet one
    (fetchers.nfl._believable). Whatever it says is wrong goes on the row."""
    game = {"game_id": "g", "espn": "1", "week": "16", "gameday": "2026-12-27", "home_team": "DAL", "away_team": "JAX",
            "home_score": "", "game_type": "REG"}
    held = {}
    for label, reliability in (("held", {"level": "reduced", "why": ["Team statistics unavailable"]}), ("clear", None)):
        with mock.patch.object(feeds, "nfl_tables", lambda *a: {"schedule": [game], "team_games": {}}), \
             mock.patch.object(feeds, "nfl_features", lambda *a, **k: ({"g": {}}, {}, {("g", "home"): False, ("g", "away"): False})), \
             mock.patch.object(feeds.nfl, "predict", lambda *a: {"nfl_ensemble": {"prob": .5}}), \
             mock.patch.object(feeds.site_nfl, "build_game_entities", lambda *a: ({"g": {"reliability": reliability}}, {}, [])):
            held[label] = feeds.nfl_games(None, {"betting_signals": {"nfl": {}}}, "2026-12-27")["1"]["missing"]
    ok("a game the site holds back is held out here, for the site's reason",
       held == {"held": ["Team statistics unavailable"], "clear": []}, held)


# ------------------------------------------------------------ 7. the report

def fake(i, prod, chal, won, ml=(-150, 130), day=None, pilot=False, slot="morning", closing=None, status="final", frozen="a"):
    price = capture.decision_price({"home_ml": ml[0], "away_ml": ml[1]}, "t") if ml else None
    side = "home" if chal > .5 else "away"
    return {"type": "prediction", "sport": "nba", "id": str(i), "slot": slot, "pilot": pilot, "start": "2026-12-{:02d}T00:00:00Z".format(1 + i % 28),
            "slate_date": day or "2026-12-{:02d}".format(1 + i % 28), "eligible": bool(price), "why_not": [] if price else ["no two-sided moneyline"],
            "models": {"production_score": {"prob": prod}, "nba_ensemble": {"prob": chal}}, "version": {"code": str(i), "method": "m", "config": "c", "id": "nba-v1", "season": 2027, "frozen": frozen},
            "market": {"decision": price, "consensus": None}, "closing": closing,
            "rules": {"independent": {"side": side, "coverages": ["0.3"]}},
            "result": {"status": "void"} if status == "void" else {"status": "final", "winner": won} if won else None}


@mock.patch.object(seasons, "registry", lambda: APPROVED)
def test_report():
    rows = [fake(0, .6, .7, "home"), fake(1, .6, .7, "away"), fake(2, .4, .3, "away"), fake(3, .5001, .8, "home")]
    s = report.scores(rows, "nba_ensemble")
    ok("accuracy, log loss and Brier, by hand",
       near(s["accuracy"], .75) and near(s["log_loss"], -(math.log(.7) + math.log(.3) + math.log(.7) + math.log(.8)) / 4)
       and near(s["brier"], (.09 + .49 + .09 + .04) / 4), s)
    r = report.record(rows, "independent", "0.3")
    ok("return: -150 pays two thirds, +130 pays 1.3, a loss costs one",
       near(r["roi"], (2 / 3 - 1 + 1.3 + 2 / 3) / 4, 1e-9), r)
    ok("the price and the market's own chance are printed for the same picks",
       near(r["priced_at"], (3 * .579832 + (1 - .579832)) / 4, 1e-5) and r["price"] == report.american((3 * .6 + 1 / 2.3) / 4), r)
    tie = report.record([fake(0, .6, .7, "home"), fake(1, .6, .7, "tie")], "independent", "0.3")
    ok("a tie is a push: stake back, not in the share right", near(tie["roi"], (2 / 3) / 2, 1e-9) and tie["accuracy"] == 1.0, tie)
    ok("a voided game is no bet", report.record([fake(0, .6, .7, "home"), fake(1, .6, .7, None, status="void")], "independent", "0.3")["n"] == 1)
    ok("a price cap drops shorter favourites and keeps underdogs",
       report.record([fake(0, .6, .7, "home", (-400, 320)), fake(1, .6, .7, "home", (-300, 250)), fake(2, .4, .3, "away", (-400, 320))],
                     "independent", "0.3", -300)["n"] == 2)
    moved = report.record([fake(0, .6, .7, "home", closing=.62), fake(1, .4, .3, "home", closing=.62)], "independent", "0.3")
    ok("the closing move is toward the side picked", near(moved["moved"], 0.0, 1e-9), moved)
    r = report.record([fake(0, .6, .7, "home", closing=.62)], "independent", "0.3")
    ok("  and is the closing chance less the chance at the time", near(r["moved"], .62 - .579832, 1e-5), r)

    with tempfile.TemporaryDirectory() as d:
        store.append(os.path.join(d, capture.FILE), [{k: v for k, v in x.items() if k not in ("result", "closing")} for x in (
            fake(0, .6, .7, None), fake(1, .6, .7, None, pilot=True), fake(2, .6, .7, None, slot="late"))])
        book = {"provider": "DraftKings", "home_open": -110, "away_open": -110, "home_close": -200, "away_close": 170, "basis": "close"}
        store.append(os.path.join(d, "closing.jsonl"), [{"key": "nba|0", "fact": {"books": [dict(book, provider="Other"), book]}}])
        store.append(os.path.join(d, settle.FILE), [{"key": "nba|0", "status": "final", "winner": "home"}])
        got = report.load(d)
        ok("only the morning record, and never a pilot row", [x["id"] for x in got] == ["0"], got)
        ok("the close is DraftKings' closing price, not its opening one", near(got[0]["closing"], .642857, 1e-5), got[0]["closing"])
        ok("a close known only as the last quote is not called a close",
           report.closing_fair([{"key": "k", "fact": {"books": [dict(book, basis="last")]}}]) == {})
        text = report.report(d)
        ok("the page says how far along it is and gives no verdict", "1 of 1535 planned games. No verdict before then." in text, text[:900])
        ok("the page says pilots are not counted", "1 pilot rows are on file and are not counted" in text)

    plan = report.PLAN["nba"]

    def won(i):                 # three in four on every one of the 28 days
        return "home" if (i // 28) % 4 else "away"
    many = [fake(i, .55, .75, won(i), frozen="a") for i in range(plan["games"])]
    ok("one game short: still no verdict", "No verdict" in report.verdict("nba", many[:-1], now=LATER))
    ok("the planned number, and better throughout: it may be PROPOSED",
       "only the owner can approve" in report.verdict("nba", many, now=LATER), report.verdict("nba", many, now=LATER))
    worse = [fake(i, .75, .55, won(i)) for i in range(plan["games"])]
    ok("the planned number, and worse: production stays", "Production stays" in report.verdict("nba", worse, now=LATER))
    mixed = [dict(r, version=dict(r["version"], frozen="b")) if i % 2 else r for i, r in enumerate(many)]
    ok("numbers nobody approved cannot pass as one record", "The verdict is suspended" in report.verdict("nba", mixed, now=LATER), report.verdict("nba", mixed, now=LATER))
    sure = [fake(i, .55, .92, won(i)) for i in range(plan["games"])]
    ok("overconfidence is caught by its own condition", "far off" in report.verdict("nba", sure, now=LATER), report.verdict("nba", sure, now=LATER))
    turned = [fake(i, .55, .75 if i % 28 < 14 else .45, won(i)) for i in range(plan["games"])]
    ok("a gain from one half of the season only is caught", "both halves" in report.verdict("nba", turned, now=LATER), report.verdict("nba", turned, now=LATER))


# ------------------------------------------------- 8. the plan and the record

def test_the_plan_is_the_code():
    with open(os.path.join(feeds.HERE, "PROTOCOL.md"), encoding="utf-8") as fh:
        plan = fh.read()
    for sport, label in (("nfl", "NFL"), ("nba", "NBA"), ("cfb", "College")):
        ok("{}: the planned number of games is the published one".format(sport),
           "| {} | {:,} |".format(label, report.PLAN[sport]["games"]) in plan)
        ok("{}: every logged challenger is in the plan".format(sport),
           all("`{}`".format(m) in plan for m in report.PLAN[sport]["also"] + [report.PLAN[sport]["challenger"]]))
    folder = os.path.join(feeds.HERE, "frozen")
    for name in sorted(os.listdir(folder)):
        ok("{} is still the file that was frozen".format(name),
           "| `{}` | `{}` |".format(name, capture.digest(os.path.join(folder, name))) in plan)
    ok("the primary cut, the least bets and the draws are the published ones",
       "The 30% cut is primary" in plan and capture.PRIMARY == "0.3" and "At least {} settled bets".format(report.MIN_BETS) in plan
       and "{:,} resamples, seed {}".format(report.RESAMPLES, report.SEED) in plan)
    ok("21 pairs a sport is still true", len(capture.STRATEGIES) * 3 == 21)
    with open(os.path.join(os.path.dirname(HERE), "..", "requirements.txt"), encoding="utf-8") as fh:
        ok("the site itself still needs no parquet reader", "pyarrow" not in fh.read())
    for sport in ("nfl", "nba", "cfb"):
        spec = json.dumps(feeds.frozen(sport)["models"])
        ok(sport + ": no frozen model has a price among its inputs", not re.search(r"\"(ml|mk|odds|spread|total|close|market)", spec))


if __name__ == "__main__":
    for t in (test_frozen_models, test_no_look_ahead, test_inputs, test_capture, test_slots, test_what_was_known, test_rules,
              test_settling, test_the_live_site, test_a_game_the_site_holds_is_held_here, test_report, test_the_plan_is_the_code):
        section(t)
    print("{} checks pass, {} failed".format(passed, failed))
    sys.exit(1 if failed else 0)
