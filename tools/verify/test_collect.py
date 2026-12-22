"""The data collectors (collect/): what each free source says, and what was
known when.

    python3 -m tools.verify.test_collect

Fixture: collect_fixture.json, captured live 2026-12-22 by
tools/capture_collect_fixture.py and trimmed to the fields read. The books
block that is marked live is the real one renamed; the feed served none that
day. Fake sessions serve the fixture, so nothing here touches the network.

SABOTAGE-CHECKED: see the table in tools/verify/README.md ("collect").
"""

import copy
import datetime
import json
import os
import sys
import tempfile

from collect import promos, run, sources, store

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "collect_fixture.json"), encoding="utf-8") as fh:
    FX = json.load(fh)
passed = failed = 0


def ok(name, cond, got=""):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
        print("FAIL  {}   {}".format(name, got))


def raises(name, kind, fn):
    try:
        fn()
    except kind:
        return ok(name, True)
    ok(name, False, "nothing raised")


at = store.instant
T0, T1, T2 = "2026-12-20T13:00:00Z", "2026-12-20T21:30:00Z", "2026-12-21T13:00:00Z"

# 1. Parsing.
nba, nfl = sources.espn_injuries(FX["nba_injuries"]), sources.espn_injuries(FX["nfl_injuries"])
ok("NBA: every listed player is kept", len(nba) == 6, len(nba))
queta = [v for v in nba.values() if v["player"] == "Neemias Queta"][0]
ok("NBA: a game-time decision keeps both words", (queta["status"], queta["fantasy"]) == ("Day-To-Day", "GTD"), queta)
ok("NFL: return news ('Active') is not an injury", all(v["status"] != "Active" for v in nfl.values()))
maye = [v for v in nfl.values() if v["player"] == "Drake Maye"][0]
ok("NFL: Maye is Out, with the source's own time beside it", maye["status"] == "Out" and maye["source_time"], maye)
ok("the written comment is never stored", all("note" not in v and "shortComment" not in v for v in nfl.values()))
ok("a player's key carries his club and ESPN id", "NE|4431452" in nfl, sorted(nfl))
ok("depth: New England's quarterbacks in order",
   sources.depth(FX["nfl_depth"], ("qb",)) == {"qb": ["Tommy DeVito", "Behren Morton", "Drake Maye"]})
ok("depth: positions asked for, and no others", set(sources.depth(FX["nfl_depth"], ("qb",))) == {"qb"})
des = sources.nfl_designations(FX["designations"], 15)
ok("designations: Lawrence is officially Out in week 15", des["JAX|00-0036971"]["status"] == "Out")
ok("designations: a practice line with no status says None, not healthy",
   any(v["status"] is None and v["practice"] for v in des.values()))
ok("designations: one week only", {v["week"] for v in des.values()} == {15})
ok("designations: DeVito is Questionable in week 15, not last week's blank",
   des["NE|00-0038476"]["status"] == "Questionable")
res = sources.nfl_reserve(FX["rosters"], 15)
ok("reserve: Penix is on it; the inactive and practice-squad men are not",
   {v["player"] for v in res.values()} == {"Michael Penix Jr.", "Julian Hill"}, res)
named = sources.nfl_named_starters(FX["schedule"], 2026, 15)
ok("named starters: only games with no score yet", {v["game"] for v in named.values()} == {"2026_15_NE_KC"}, named)
ok("named starters: DeVito for New England", named["2026_15_NE_KC|NE"]["player"] == "Tommy DeVito")
games = [dict(FX["schedule"][0], season="2026", week="15", game_id="g", away_team="JAX", home_team="HOU",
              away_score="20", home_score="17")]
passes = [{"week": "15", "team": "JAX", "attempts": "36"}, {"week": "15", "team": "JAX", "attempts": ""}]
club = [{"week": "15", "team": "JAX", "attempts": "36"}]
state = lambda p, t: {k: v["statistics"] for k, v in sources.nfl_statistics(games, p, t, 2026).items()}  # noqa: E731
ok("statistics: complete when the players' attempts add up to the club's, missing when it has none",
   state(passes, club) == {"g|JAX": "complete", "g|HOU": "missing"}, state(passes, club))
ok("statistics: short of the club's total is partial", state(passes, [dict(club[0], attempts="40")])["g|JAX"] == "partial")
ok("statistics: no club row to check against is partial, never complete", state(passes, [])["g|JAX"] == "partial")
ok("statistics: a game not yet played is not listed",
   sources.nfl_statistics([dict(games[0], home_score="")], passes, club, 2026) == {})
aged = type("A", (), {"headers": {"Last-Modified": "Mon, 21 Dec 2026 10:02:36 GMT"}})
ok("a file's own age is kept, and a host that gives none says None",
   (sources.updated(aged), sources.updated(type("A", (), {"headers": {}}))) == ("2026-12-21T10:02:36Z", None))
ina = sources.nfl_inactives(FX["roster"])
ok("game roster: the 6 marked not valid are the inactives, of 53", len(ina) == 6 and len(FX["roster"]["entries"]) == 53, len(ina))

# 2. Closing prices.
one = sources.closing(FX["nba_books"])
ok("closing: open and close, as integers", one == [{"provider": "DraftKings", "home_open": -175, "away_open": 145,
   "home_close": -148, "away_close": 124, "basis": "close"}], one)
live = copy.deepcopy(FX["nba_books"])
live["items"][0]["provider"]["name"] = "DraftKings - Live Odds"
ok("closing: an in-play book is not a close", sources.closing(live) == [])
half = copy.deepcopy(FX["nba_books"])
half["items"][0]["awayTeamOdds"]["close"]["moneyLine"]["american"] = "OFF"
half["items"][0]["awayTeamOdds"]["current"]["moneyLine"]["american"] = "OFF"
ok("closing: half a price is no price", sources.closing(half) == [], sources.closing(half))
old = sources.closing(FX["cfb_books"])
ok("closing: an older row says it is only the last price quoted",
   next(b for b in old if b["provider"] == "Caesars Sportsbook (Colorado)") ==
   {"provider": "Caesars Sportsbook (Colorado)", "home_open": None, "away_open": None, "home_close": -1700,
    "away_close": 950, "basis": "last quoted"}, old[:1])
ok("closing: a book with no moneyline is left out", "Caesars Sportsbook" not in {b["provider"] for b in old})
ok("EVEN is +100", sources._american({"close": {"moneyLine": {"american": "EVEN"}}}, "close") == 100)

# 3. Append only, change only.
first = store.changes([], nba, T0, "espn_injuries", "nba")
ok("first sighting: a row each, all new", len(first) == 6 and {r["event"] for r in first} == {"new"})
ok("nothing changed: nothing written", store.changes(first, nba, T1, "espn_injuries", "nba") == [])
later = copy.deepcopy(nba)
key = [k for k, v in later.items() if v["player"] == "Neemias Queta"][0]
later[key]["status"] = "Out"
gone = [k for k, v in later.items() if v["player"] == "Trevon Brazile"][0]
del later[gone]
second = store.changes(first, later, T1, "espn_injuries", "nba")
ok("a downgrade and a clearance are one row each",
   sorted(r["event"] for r in second) == ["changed", "cleared"], second)
ok("another sport's answer clears nothing here", store.changes(first, {}, T1, "espn_injuries", "nfl") == [])
clash = [dict(first[0], scope="nfl", fact={"player": "someone else"})]
ok("the same key in another sport is another player",
   store.changes(first + clash, nba, T1, "espn_injuries", "nba") == [])

# 4. What was known when.
rows = first + second
runs = [store.run_row(T0, "espn_injuries", "nba", True), store.run_row(T1, "espn_injuries", "nba", True)]
know = lambda when, **k: store.known_at(rows, runs, "espn_injuries", "nba", at(when), k.get("hours", 24))  # noqa: E731
ok("before the first capture: unknown", know("2026-12-20T12:59:59Z") is None)
ok("at noon Eastern he is still a game-time decision", know("2026-12-20T17:00:00Z")[key]["status"] == "Day-To-Day")
ok("after the evening capture he is out", know(T1)[key]["status"] == "Out")
ok("and the cleared man is gone from then, not before", gone in know("2026-12-20T17:00:00Z") and gone not in know(T1))
ok("each fact says when it was seen", know(T1)[key]["seen_at"] == T1)
ok("a source silent for a day is unknown, not healthy", know("2026-12-22T00:00:00Z") is None)
ok("a source that answered with nobody listed is empty, not unknown",
   store.known_at([], runs, "espn_injuries", "nba", at(T1), 24) == {})
bad = [store.run_row(T1, "espn_injuries", "nba", False, error="ConnectionError")]
ok("a failed answer does not make anything known",
   store.known_at(rows, bad, "espn_injuries", "nba", at(T1), 24) is None)
ok("one sport's answer does not vouch for another's",
   store.known_at(rows, runs, "espn_injuries", "nfl", at(T1), 24) is None)
raises("a time with no zone is refused", ValueError, lambda: store.instant("2026-12-20T13:00:00"))


# 5. A whole collection against a fake feed.
class Answer:
    def __init__(self, body, code=200):
        self.body, self.status_code = body, code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise IOError("HTTP {}".format(self.status_code))

    def json(self):
        return self.body


def event(eid, state, start, ml=None):
    team = lambda side, a, s: {"homeAway": side, "id": a, "team": {"abbreviation": a}, "score": s}  # noqa: E731
    e = {"id": eid, "date": start, "shortName": "NE @ KC",
         "status": {"type": {"state": state, "completed": state == "post"}},
         "competitions": [{"competitors": [team("home", "KC", "20"), team("away", "NE", "17")]}]}
    if ml:
        e["competitions"][0]["odds"] = [{"provider": {"name": "DraftKings"}, "moneyline": {
            "home": {"open": {"odds": str(ml[0])}, "close": {"odds": str(ml[0])}},
            "away": {"open": {"odds": str(ml[1])}, "close": {"odds": str(ml[1])}}}}]
    return e


class Feed:
    def __init__(self, board, broken=()):
        self.board, self.broken = board, broken

    def get(self, url, params=None, timeout=None):
        if any(b in url for b in self.broken):
            return Answer({}, 503)
        if "scoreboard" in url:
            return Answer({"events": self.board if "football/nfl" in url else []})
        if url.endswith("/injuries"):
            return Answer(FX["nba_injuries"] if "nba" in url else FX["nfl_injuries"])
        if url.endswith("/roster"):
            return Answer(FX["roster"])
        if url.endswith("/odds"):
            return Answer(FX["nba_books"])
        raise AssertionError("unexpected request: " + url)


escaped = []


def collect(folder, when, board, only, broken=()):
    """One collection. An exception that gets out is a failed check below, not a
    crash that hides the rest."""
    try:
        return run.Collector(folder, at(when), Feed(board, broken)).run(only)
    except Exception as exc:  # noqa: BLE001
        escaped.append("{}: {}".format(type(exc).__name__, exc))
        return []


sys.stdout = open(os.devnull, "w")
with tempfile.TemporaryDirectory() as d:
    path = lambda n: os.path.join(d, n)  # noqa: E731
    kick = "2026-12-22T01:15Z"
    pre = [event("401873133", "pre", kick, (-320, 260))]
    collect(d, "2026-12-21T13:05:00Z", pre, ["odds", "injuries"])
    before = open(path("odds.jsonl")).read()
    r = collect(d, "2026-12-21T21:35:00Z", pre, ["odds", "injuries"], broken=("scoreboard",))
    after = open(path("odds.jsonl")).read()
    down = [x for x in r if x["source"] == "espn_odds"]
    good = [x for x in r if x["source"] == "espn_injuries"]
    r2 = collect(d, "2026-12-22T00:10:00Z", pre, ["inactives"])
    lists = store.read(path("nfl_inactives.jsonl"))
    collect(d, "2026-12-22T01:30:00Z", [event("401873133", "in", kick)], ["odds", "inactives"])
    kept = store.read(path("odds.jsonl"))
    lists2 = store.read(path("nfl_inactives.jsonl"))
    done = [event("401873133", "post", kick)]
    collect(d, "2026-12-22T13:05:00Z", done, ["closing"])
    collect(d, "2026-12-22T21:35:00Z", done, ["closing"])
    closes = store.read(path("closing.jsonl"))
    allruns = store.read(path("runs.jsonl"))
    allbad = collect(d, "2026-12-22T22:00:00Z", [], ["injuries"], broken=("espn",))
with tempfile.TemporaryDirectory() as d:
    # The first look of the day comes after kickoff: nothing on file to compare.
    collect(d, "2026-12-22T01:30:00Z", [event("401873133", "in", kick)], ["inactives"])
    late = store.read(os.path.join(d, "nfl_inactives.jsonl"))
sys.stdout = sys.__stdout__
ok("NO OUTAGE ESCAPES THE COLLECTOR", not escaped, escaped)
ok("a first look after kickoff records no inactives", late == [], late)
ok("a scoreboard outage is recorded as a failure", down and not any(x["ok"] for x in down), down)
ok("... and withdraws no price", before == after)
ok("... and costs the other sources nothing", all(x["ok"] for x in good) and len(good) == 2)
ok("inactives are read inside the last 100 minutes",
   len(lists) == 2 and all(x["fact"]["before_kickoff"] for x in lists), lists)
ok("... and never after kickoff", lists2 == lists)
ok("a price is not 'cleared' because the game began", [x["event"] for x in kept] == ["new"], kept)
ok("a finished game's close is written once", len(closes) == 1 and closes[0]["fact"]["home_score"] == 20, closes)
ok("every collection leaves a run row per source", len(allruns) >= 9)
ok("everything down: every row says so", allbad and not any(x["ok"] for x in allbad))

# 6. Promo terms.
import argparse  # noqa: E402
args = argparse.Namespace(book="DraftKings", boost=50.0, min_legs=3, max_legs=None, min_odds=300, leg_floor=None,
                          max_stake=None, sports=None, expires="2026-12-24T04:59:00Z", note=None, replaces=None)
rec = promos.row(args, at(T0))
ok("a term he did not give stays unknown", rec["leg_floor"] is None and rec["max_stake"] is None, rec)
raises("a boost of 0 is refused", ValueError, lambda: promos.row(argparse.Namespace(**dict(vars(args), boost=0))))
raises("an expiry with no zone is refused", ValueError,
       lambda: promos.row(argparse.Namespace(**dict(vars(args), expires="2026-12-24T04:59:00"))))

print("\n{} checks pass, {} failed".format(passed, failed))
sys.exit(1 if failed else 0)
