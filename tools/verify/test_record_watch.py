"""tools/record_watch.py: what a missing, doubled, swapped or late record looks like.

    python3 -m tools.verify.test_record_watch

MADE-UP GAMES ON PURPOSE. Real rows of the forward test must not be looked at here, and the
answer has to be known. The shapes are the real ones: ESPN's scoreboard and summary, nflverse's
and cfbfastR's rows, and the three records, trimmed to what is read. Each case starts from a day
with nothing wrong (`World`), changes one thing, and says what must be told.

Offline: a stand-in session answers every address, and a question it does not know fails."""

import copy
import datetime
import io
import json
import os
import sys
import tempfile
from contextlib import redirect_stdout

import yaml

import workflow_clock
from tools import record_watch as rw

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
passed = failed = 0


def ok(what, good, got=""):
    global passed, failed
    passed, failed = passed + bool(good), failed + (not good)
    if not good:
        print("FAIL  {}   {}".format(what, got))


DAY, NEXT = "2027-01-10", "2027-01-11"
PAID, UP = "2027-01-10T10:03:00Z", "2027-01-10T10:04:00Z"
LEAKS = ("0.61803", "-31415", "SECRETPICK", "27182")     # what a row holds and nobody may print
ESPN_NAME = {"WAS": "WSH", "LA": "LAR"}


def game(sport, gid, away, home, hour=18, day=DAY, status="STATUS_FINAL", kind="1", phase=2, abbr="STD"):
    return {"sport": sport, "id": gid, "away": away, "home": home, "start": "{}T{:02d}:00:00Z".format(day, hour), "day": day,
            "status": status, "kind": kind, "phase": phase, "abbr": abbr}


def nameless():
    """New Orleans against Melbourne, October 2025: ESPN gives the visitor no abbreviation."""
    e = raw(game("nba", "7300", "MEL", "NO", phase=1))
    e["competitions"][0]["competitors"][1]["team"].pop("abbreviation")
    return e


def raw(g):
    club = lambda k: {"homeAway": k, "team": {"abbreviation": ESPN_NAME.get(g[k], g[k]) if g["sport"] == "nfl" else g[k]}, "score": "27182"}  # noqa: E731
    return {"id": g["id"], "date": g["start"], "season": {"type": g["phase"], "year": 2027}, "status": {"type": {"name": g["status"]}},
            "competitions": [{"type": {"id": g["kind"], "abbreviation": g["abbr"]}, "competitors": [club("home"), club("away")], "date": g["start"],
                              "status": {"type": {"name": g["status"]}}}]}


def key(g):
    """The id the site's own records use."""
    return "2026_18_{}_{}".format(g["away"], g["home"]) if g["sport"] == "nfl" else g["id"]


class Answer:
    def __init__(self, body, code=200):
        self.body, self.status_code = body, code

    def json(self):
        if isinstance(self.body, str):
            raise ValueError("not JSON")
        return copy.deepcopy(self.body)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError("HTTP {}".format(self.status_code))


class World:
    """A day on which everything was written down: three NFL, two NBA and two college games."""

    def __init__(self):
        self.games = [game("nfl", "9001", "NE", "NYJ"), game("nfl", "9002", "WAS", "MIN"), game("nfl", "9003", "LA", "SEA", 21),
                      game("nba", "7001", "BOS", "NY"), game("nba", "7002", "DEN", "UTAH", 23),
                      game("cfb", "8001", "UNC", "TCU"), game("cfb", "8002", "ARMY", "VT", 20)]
        self.second = {"nfl": [self.nfl(g) for g in self.games if g["sport"] == "nfl"], "cfb": [self.cfb(g) for g in self.games if g["sport"] == "cfb"]}
        self.predictions = [self.prediction(g) for g in self.games]
        self.decisions = [self.decision(g) for g in self.games]
        self.prices = []
        for s in rw.LEAGUES:
            mine = [g for g in self.games if g["sport"] == s]
            self.prices += [self.snapshot(g) for g in mine] + [self.run(s)]
            self.decisions.append(self.look(s))
        self.hidden, self.answers, self.asked = set(), {}, []     # ids left out of scoreboards; {address part: Answer}

    nfl = staticmethod(lambda g: {"game_id": key(g), "gameday": g["day"], "espn": g["id"], "home_team": g["home"], "away_team": g["away"]})
    cfb = staticmethod(lambda g, home="fbs", away="fbs": {"game_id": g["id"], "start_date": g["start"], "home_team": g["home"], "away_team": g["away"],
                                                          "home_division": home, "away_division": away})

    @staticmethod
    def prediction(g, **more):
        return dict({"type": "prediction", "key": "{}|{}|morning".format(g["sport"], g["id"]), "sport": g["sport"], "id": g["id"], "slot": "morning", "pilot": False,
                     "slate_date": g["day"], "start": g["start"], "predicted_at": g["day"] + "T13:09:00Z", "home": g["home"], "away": g["away"],
                     "models": {"nba_ensemble": {"prob": 0.61803}}, "market": {"decision": {"home": -31415}}}, **more)

    @staticmethod
    def decision(g, **more):
        return dict({"type": "decision", "key": "{}|{}".format(g["sport"], key(g)), "sport": g["sport"], "id": key(g), "slate": g["day"], "start": g["start"], "primary": True,
                     "home": g["home"], "away": g["away"], "built_at": UP, "published_at": UP, "seen_at": g["day"] + "T10:28:00Z",
                     "sides": {k: {"american": -31415, "status": "SECRETPICK", "shop": {"captured_at": PAID, "best": 27182}} for k in ("home", "away")}}, **more)

    @staticmethod
    def snapshot(g, **more):
        price = {"home": -31415, "away": 27182}
        return dict({"type": "snapshot", "sport": g["sport"], "capture_date": DAY, "captured_at": PAID, "reference": "pinnacle",
                     "game": {"id": key(g), "home": g["home"], "away": g["away"], "start_utc": g["start"], "game_date": g["day"]},
                     "event": {"id": "feed" + g["id"]}, "prices": {"draftkings": price, "pinnacle": price}}, **more)

    @staticmethod
    def run(sport, **more):
        return dict({"type": "run", "sport": sport, "capture_date": DAY, "captured_at": PAID, "joined": 3, "credits_used": 1}, **more)

    def look(self, sport, **more):
        return dict({"type": "look", "sport": sport, "check": "{}|{}".format(sport, PAID), "seen_at": DAY + "T10:28:00Z", "published_at": UP, "missed": False,
                     "complete": True, "absent": {}, "answers": {key(g): {"home": ["SECRETPICK", "x", PAID, -31415]} for g in self.games if g["sport"] == sport}}, **more)

    def one(self, gid):
        return next(g for g in self.games if g["id"] == gid)

    def drop(self, rows, gid):
        """Take a game's row out of a record."""
        rows[:] = [r for r in rows if (r.get("game") or r).get("id") not in (gid, key(self.one(gid)))]

    # The session: get() for the four addresses the check asks.
    def get(self, url, params=None, timeout=None):
        self.asked.append((url, params))
        sport = next(s for s, path in rw.LEAGUES.items() if path in url)
        what = "summary" if url.endswith("summary") else "month" if len(params["dates"]) == 6 else "day"
        if (sport, what) in self.answers:
            return self.answers[sport, what]
        if what == "summary":
            g = next((g for g in self.games if g["id"] == params["event"] and g["sport"] == sport), None)
            return Answer({"header": {"id": g["id"], "competitions": raw(g)["competitions"]}}) if g else Answer({}, 404)
        day = lambda g: rw.slate_clock.eastern_date(rw.instant(g["start"])).replace("-", "")  # noqa: E731
        return Answer({"leagues": [{}], "events": [raw(g) for g in self.games if g["sport"] == sport and g["id"] not in self.hidden and day(g).startswith(params["dates"])]})

    def ask(self, days=(DAY,), config=None):
        """(everything printed, how many faults), through the files, as the job does it."""
        keep = rw.nfl.get_schedule, rw.cfb.get_schedule
        def table(sport):  # noqa: E306
            def get(session, season):
                if isinstance(self.second[sport], Exception):
                    raise self.second[sport]
                return self.second[sport]
            return get
        rw.nfl.get_schedule, rw.cfb.get_schedule = table("nfl"), table("cfb")
        try:
            with tempfile.TemporaryDirectory() as tmp:
                paths = {}
                for name in ("predictions", "decisions", "prices"):
                    rows, paths[name] = getattr(self, name), os.path.join(tmp, name + ".jsonl")
                    if rows is not None:
                        with open(paths[name], "w", encoding="utf-8") as fh:
                            fh.write("".join((r if isinstance(r, str) else json.dumps(r)) + "\n" for r in rows))
                said = io.StringIO()
                with redirect_stdout(said):
                    n = rw.watch(days, rw.Feeds(self, sleep=lambda s: None), rw.load([paths["predictions"]], "prediction"), rw.load([paths["decisions"]], "decision"), rw.load([paths["prices"]], "run"),
                                 config or {"active_game_sports": ["nfl", "nba", "cfb"], "line_shop": {"sports": ["nfl", "nba", "cfb"]}})
                return said.getvalue(), n
        finally:
            rw.nfl.get_schedule, rw.cfb.get_schedule = keep


def case(what, change, *want, faults=None, days=(DAY,), config=None):
    """After `change`, every one of `want` is told as a fault, and `faults` of them in all."""
    w = World()
    change(w)
    said, n = w.ask(days, config)
    errors = "\n".join(line for line in said.splitlines() if line.startswith("::error"))
    ok(what, all(x in errors for x in want) and n == (len(want) if faults is None else faults), "{} faults\n{}".format(n, said))
    ok(what + ": and it prints no chance, pick, price or score", not any(x in said for x in LEAKS), said)
    return said


def edit(rows, gid, **more):
    """Change fields of one game's row."""
    for r in rows:
        if (r.get("game") or r).get("id") == gid:
            r.update(more)


# ------------------------------------------------------------------ nothing wrong
said = case("a whole day is told as whole", lambda w: None)
ok("  every league and record is named, so a silent one would show", said.count(": ok") == 12, said)
ok("  the NFL's ids are matched through nflverse, clubs and all", "WAS" not in said and "LA @" not in said, said)

# ------------------------------------------------------- a game has no row, or two
case("one missing prediction is told", lambda w: w.drop(w.predictions, "7002"), "1 of 2 games have no morning prediction: 7002")
case("a late-slot row is no morning row", lambda w: edit(w.predictions, "7002", slot="late", key="nba|7002|late"), "no morning prediction: 7002")
case("a trial row is no counted row", lambda w: edit(w.predictions, "7002", pilot=True), "no morning prediction: 7002")
case("a whole league missing is one fault, not one a game", lambda w: [w.drop(w.predictions, i) for i in ("9001", "9002", "9003")], "3 of 3 games have no morning prediction")


def doubled(w):
    w.drop(w.predictions, "7002")
    w.predictions.append(copy.deepcopy(next(r for r in w.predictions if r["id"] == "7001")))


case("THE RIGHT COUNT WITH ONE GAME TWICE", doubled, "7001 has 2 morning rows", "no morning prediction: 7002")
case("a second primary decision", lambda w: w.decisions.append(w.decision(w.one("8001"))), "8001 has more than one primary decision")
case("a missing primary decision, by nflverse's id", lambda w: w.drop(w.decisions, "9002"), "1 of 3 games have no primary decision: 2026_18_WAS_MIN")
case("a decision that is not primary is not one", lambda w: edit(w.decisions, "8002", primary=False), "no primary decision: 8002")


# ------------------------------------------------------------------- a wrong game
def swapped(w):
    """The same number of rows, one of them for a game of another day."""
    w.games.append(game("nba", "7999", "LAL", "GS", day="2027-01-14"))
    w.drop(w.predictions, "7002")
    w.predictions.append(w.prediction(w.games[-1], slate_date=DAY))


case("THE RIGHT COUNT WITH ANOTHER DAY'S GAME", swapped, "was never on that day", "no morning prediction: 7002")
case("  one more row than games, for another day's game", lambda w: (w.games.append(game("nba", "7999", "LAL", "GS", day="2027-01-14")),
     w.decisions.append(w.decision(w.games[-1], slate=DAY))), "the row nba|7999 is for a game that was never on that day")
case("  and a price filed under the wrong day", lambda w: [r["game"].update(start_utc=NEXT + "T18:00:00Z") for r in w.prices if r["type"] == "snapshot" and r["game"]["id"] == "7001"], "never on that day")
case("a row for a game nobody knows", lambda w: edit(w.predictions, "7002", id="7777", key="nba|7777|morning"),
     "the row nba|7777|morning is for a game ESPN does not know", "no morning prediction: 7002")
case("the right id with other clubs", lambda w: edit(w.predictions, "7002", home="CHI"), "names DEN @ CHI, and that game is DEN @ UTAH")
case("  in the Picks record too", lambda w: edit(w.decisions, "2026_18_LA_SEA", away="NYG"), "names NYG @ SEA, and that game is LA @ SEA")
case("an NFL id no schedule has", lambda w: edit(w.decisions, "2026_18_LA_SEA", id="2026_18_XX_SEA"), "is for a game ESPN does not know", "no primary decision: 2026_18_LA_SEA")
case("a prediction written after the start", lambda w: edit(w.predictions, "7001", predicted_at=DAY + "T18:00:00Z"), "7001 was written at or after its start")

case("a decision written after the start", lambda w: edit(w.decisions, "7001", seen_at=DAY + "T18:00:00Z"), "7001 was written at or after its start")

# -------------------------------------------------------------------- the prices
case("no purchase was tried", lambda w: w.prices.__setitem__(slice(None), [r for r in w.prices if r["sport"] != "nba"]), "no purchase was tried")
case("  or none worked", lambda w: w.prices.__setitem__(slice(None), [r for r in w.prices if r["sport"] != "nba"] + [w.run("nba", failed="HTTP 500")]), "no purchase worked (1 tried)")
case("  one that failed and then one that worked is a purchase", lambda w: w.prices.insert(0, w.run("nba", failed="HTTP 500", captured_at=DAY + "T10:01:00Z")))


def tomorrow(w):
    """A run that worked and joined games, every one of them another day's."""
    for r in w.prices:
        if r["type"] == "snapshot" and r["sport"] == "cfb":
            r["game"].update(id="8{}".format(r["game"]["id"]), game_date=NEXT, start_utc=NEXT + "T18:00:00Z")


case("A PURCHASE THAT MATCHED ONLY ANOTHER DAY'S GAMES", tomorrow, "priced none of the day's 2 games (2 of other days)")
said = case("one of the day's games is enough, and the other is named", lambda w: w.drop(w.prices, "8001"))
ok("  (named)", "1 of 2 games were not priced in full: 8001" in said, said)
case("a match with no reference price is no comparison", lambda w: [r["prices"].pop("pinnacle") for r in w.prices if r["type"] == "snapshot" and r["sport"] == "nba"], "priced none of the day's 2 games")
case("a purchase after every game began prices none", lambda w: [r.update(captured_at=DAY + "T23:30:00Z") for r in w.prices if r["sport"] == "nba"],
     "priced none of the day's 2 games", "no page with the morning's prices was ever read")
case("a price for the right id and other clubs", lambda w: [r["game"].update(home="GB") for r in w.prices if r["type"] == "snapshot" and r["game"]["id"] == "2026_18_NE_NYJ"], "names NE @ GB")
case("one game priced twice in one answer", lambda w: w.prices.append(w.snapshot(w.one("7001"), event={"id": "feedX"})), "game 7001 is priced twice")
case("one listing given to two games", lambda w: [r.update(event={"id": "same"}) for r in w.prices if r["type"] == "snapshot" and r["sport"] == "nba"], "sportsbook listing same is priced twice")
case("a morning bought twice", lambda w: w.prices.append(w.run("nba", captured_at=DAY + "T12:03:00Z")), "bought 2 times")
case("prices no purchase accounts for", lambda w: w.prices.append(w.snapshot(w.one("7001"), captured_at=DAY + "T12:03:00Z")), "no purchase accounts for")


# ----------------------------------------------- the morning's page, against any page
def seven_am(w):
    """Every decision is there and primary. The 5 AM page was never read."""
    for r in w.decisions:
        if r["type"] == "decision" and r["sport"] == "nba":
            r.update(built_at=DAY + "T12:04:00Z", published_at=DAY + "T12:05:00Z", seen_at=DAY + "T12:28:00Z")


case("A PRIMARY DECISION FROM A LATER PAGE: nothing is missing, and the morning's page is", seven_am, "the first page on record is not the morning's for 2 of 2 games")
case("a page with no publish time proves nothing", lambda w: edit(w.decisions, "7001", published_at=None), "for 1 of 2 games: it went up at an unknown time")
case("  exactly 15 minutes is in time", lambda w: [r.update(published_at=DAY + "T10:18:00Z") for r in w.decisions if r["sport"] == "nba"])
case("  a second more is not", lambda w: [r.update(published_at=DAY + "T10:18:01Z") for r in w.decisions if r["sport"] == "nba" and r["type"] == "decision"], "is not the morning's for 2 of 2")


def looks(change):
    def do(w):
        w.decisions[:] = [r for r in w.decisions if not (r["type"] == "look" and r["sport"] == "nba")]
        if change is not None:
            w.decisions.append(w.look("nba", **change))
    return do


case("no look at the purchase at all", looks(None), "no page with the morning's prices was ever read")
case("a look that says the page was missed", looks({"missed": True, "complete": False}), "replaced before anybody read it")
case("a look short of one of the day's games", looks({"complete": False, "absent": {"7002": "no card, or one side of it missing"}}), "for 1 of 2 games: 7002 (no card")
said = case("  short only of another day's game is no fault of this day", looks({"complete": False, "absent": {"7555": "no card, or one side of it missing"}}))
ok("    and it is mentioned", "short only of games on other days" in said, said)
said = case("  a look at a later page, beside a first page that is on record (December 23)",
            looks({"complete": False, "published_at": DAY + "T16:04:00Z", "absent": {"7001": "its page was read when its prices had run out", "7002": "its page was read when its prices had run out"}}))
ok("    and it is mentioned", "look was at a later page" in said, said)
case("the last look is the one that counts", lambda w: (looks({"missed": True, "complete": False, "absent": {"7001": "x"}})(w), w.decisions.append(w.look("nba"))))
said = case("with no purchase the second question has no answer, and says so", lambda w: w.prices.__setitem__(slice(None), [r for r in w.prices if r["sport"] != "nba"]), "no purchase was tried")
ok("    (it says so)", "cannot be told: no purchase" in said, said)


# ------------------------------------------------------------- schedules nobody can read
def off(w):
    """July: no game anywhere, and every schedule says so."""
    w.games, w.predictions, w.decisions, w.prices = [], w.predictions, w.decisions, w.prices
    w.second = {"nfl": [], "cfb": []}


def answer(sport, what, body, code=200):
    return lambda w: w.answers.__setitem__((sport, what), Answer(body, code))


for name, body, code in (("an error page", "<html>", 200), ("an empty object", {}, 200), ("no list of events", {"leagues": [{}], "events": None}, 200),
                         ("a list and no league", {"events": []}, 200), ("a list where an object belongs", [], 200), ("HTTP 503", {}, 503),
                         ("a game without clubs", {"leagues": [{}], "events": [{"id": "7001", "date": DAY + "T18:00Z", "competitions": [{}]}]}, 200),
                         ("a game without a time", {"leagues": [{}], "events": [dict(raw(game("nba", "7001", "BOS", "NY")), date="soon")]}, 200),
                         ("a full page", {"leagues": [{}], "events": [raw(game("nba", str(i), "BOS", "NY")) for i in range(500)]}, 200)):
    case("NOT A DAY OFF: " + name, answer("nba", "day", body, code), "COULD NOT TELL", faults=1)
case("AN EMPTY ANSWER ON A DAY WITH GAMES: the NBA, by its month", answer("nba", "day", {"leagues": [{}], "events": []}), "7001 is on the second schedule and not in ESPN's answer", faults=1)
case("  the NFL, by nflverse", answer("nfl", "day", {"leagues": [{}], "events": []}), "9001 is on the second schedule", faults=1)
case("  college, by cfbfastR", answer("cfb", "day", {"leagues": [{}], "events": []}), "8001 is on the second schedule", faults=1)
case("A SHORT ANSWER is told by the game it lacks", lambda w: w.hidden.add("8002"), "8002 is on the second schedule and not in ESPN's answer: a short answer")
for name, body in (("no league", {"events": []}), ("an error object", {"code": 404, "message": "x"})):
    # Both of ESPN's answers, on a day with nothing on file: the only thing left to notice.
    case("BOTH ANSWERS EMPTY AND NEITHER A SCOREBOARD: " + name, lambda w: (off(w), answer("nba", "day", body)(w), answer("nba", "month", body)(w)), "the answer is not a scoreboard", faults=1, days=("2027-07-06",))
case("a full page is refused though every game of the day is on it", lambda w: w.games.extend(game("nba", str(i), "BOS", "NY") for i in range(500)), "COULD NOT TELL", faults=1)
case("a month that cannot be read", answer("nba", "month", {}), "COULD NOT TELL", faults=1)
case("a second schedule that cannot be read", lambda w: w.second.__setitem__("nfl", OSError("down")), "COULD NOT TELL: nflverse schedule 2026", faults=1)
case("a game ESPN has and nflverse does not", lambda w: w.second["nfl"].pop(), "9003 is in ESPN's answer and the second schedule cannot say whether it counts", faults=1)
case("nflverse's game has no ESPN id", lambda w: w.second["nfl"][0].update(espn=""), "COULD NOT TELL", faults=1)
case("college with no published schedule: nobody can say who is FBS", lambda w: w.second.__setitem__("cfb", []), "cannot say whether it counts", faults=1)
feeds, seasons, keep = rw.Feeds(World()), [], rw.nfl.get_schedule
rw.nfl.get_schedule = lambda session, season: seasons.append(season) or [World.nfl(game("nfl", "9001", "NE", "NYJ"))]
for day in ("2026-02-08", "2026-09-10", "2026-09-13"):
    feeds.second("nfl", day)
rw.nfl.get_schedule = keep
ok("days of two seasons are asked of two schedules, each once", seasons == [2025, 2026], seasons)
w = World()
w.answers["nba", "day"] = Answer({}, 503)
w.ask()
ok("a dead feed is asked four times and not once", sum(p.get("dates") == "20270110" and "nba" in u for u, p in w.asked) == 4)


case("a day off is a day off", off, days=("2027-07-06",))


# ------------------------------------------------------- moved, called off, not counted
def move(gid, to, sport_rows=True):
    """A game is played on another day than the one the morning knew."""
    def do(w):
        g = w.one(gid)
        g.update(start=to + "T18:00:00Z", day=to)
        for r in w.second.get(g["sport"], []):
            if r["game_id"] == key(g):
                r.update({"gameday": to} if g["sport"] == "nfl" else {"start_date": g["start"]})
    return do


said = case("A GAME MOVED AFTER THE MORNING is no fault on its old day", move("9001", NEXT))
ok("  and is said, in all three records", said.count("9001 has a row and has moved to 2027-01-11") == 3, said)


def new_day(w):
    move("9001", NEXT)(w)
    w.games = [g for g in w.games if g["sport"] == "nfl" and g["id"] == "9001"]
    w.second = {"nfl": w.second["nfl"][:1], "cfb": []}
    w.config = {}


NFL = {"active_game_sports": ["nfl"], "line_shop": {"sports": ["epl"]}}
said = case("ON ITS NEW DAY THE TWO RECORDS DIFFER: the forward test wrote it once, the Picks record owes a new decision", new_day, "no primary decision: 2026_18_NE_NYJ", days=(NEXT,), config=NFL)
ok("  and the forward test's part is said", "9001 was predicted for 2027-01-10 and has moved: a game is written once" in said, said)
case("  a game with no earlier row is missed on its new day", lambda w: (new_day(w), w.drop(w.predictions, "9001")), "no morning prediction: 9001", "no primary decision", days=(NEXT,), config=NFL)
case("a move nflverse has not heard of yet: ESPN's day wins", lambda w: w.one("9001").update(start=NEXT + "T18:00:00Z", day=NEXT))
case("a game called off with its rows written", lambda w: w.one("7001").update(status="STATUS_POSTPONED"))
said = case("  and one with none: not judged, and said", lambda w: (w.one("7001").update(status="STATUS_POSTPONED"), w.drop(w.predictions, "7001"), w.drop(w.decisions, "7001")))
ok("    (said)", said.count("7001 was called off") == 2, said)
case("a game called off and gone from the day's answer", lambda w: (w.one("7001").update(status="STATUS_CANCELED"), w.hidden.add("7001")))
case("a game still being played is due all the same", lambda w: (w.one("7002").update(status="STATUS_IN_PROGRESS"), w.drop(w.predictions, "7002")), "no morning prediction: 7002")
case("a day whose only games were called off needs no price", lambda w: ([g.update(status="STATUS_POSTPONED") for g in w.games if g["sport"] == "nba"],
     w.prices.__setitem__(slice(None), [r for r in w.prices if r["sport"] != "nba"])))

for name, extra in (("the Cup final", game("nba", "7100", "BOS", "LAL", kind="39", abbr="CC")), ("the All-Star game", game("nba", "7100", "STARS", "WORLD", kind="4", abbr="ALLSTAR")),
                    ("an NBA playoff game", game("nba", "7100", "BOS", "LAL", kind="14", phase=3, abbr="QTR"))):
    said = case("not counted: " + name, lambda w: w.games.append(extra))
    ok("  and named, so it is never dropped in silence", "7100 is not a game these records count" in said, said)
case("  a row for one is a wrong game", lambda w: (w.games.append(extra), w.predictions.append(w.prediction(extra))), "is for a game this record does not count")
case("not counted: an FBS club against an FCS one", lambda w: (w.games.append(game("cfb", "8100", "ELON", "DUKE")), w.second["cfb"].append(w.cfb(w.games[-1], away="fcs"))))
case("not counted: the NFL's preseason and Pro Bowl", lambda w: w.games.extend([game("nfl", "9100", "NE", "NYJ", phase=1), game("nfl", "9101", "AFC", "NFC", phase=3, abbr="ALLSTAR")]))
postseason = game("nfl", "9200", "BUF", "KC", phase=3, abbr="QTR")
case("an NFL playoff game is counted", lambda w: (w.games.append(postseason), w.second["nfl"].append(w.nfl(postseason))), "no morning prediction: 9200", "no primary decision: 2026_18_BUF_KC")

# ------------------------------------------- a game whose kind nobody gave (review of 2026-12-28)
def untold(gid, change, days_only=True):
    """ESPN's day lacks a field that says what kind of game it is; its month has it. EVERY record
    of the game is gone too: the first version called the game uncounted and found nothing."""
    def do(w):
        listed = [raw(g) for g in w.games if g["sport"] == "nba"]
        change(next(e for e in listed if e["id"] == gid))
        w.answers["nba", "day"] = Answer({"leagues": [{}], "events": listed})
        if not days_only:
            w.answers["nba", "month"] = w.answers["nba", "day"]
        erase(w, gid)
    return do


def erase(w, gid):
    for rows in (w.predictions, w.decisions, w.prices):
        w.drop(rows, gid)


for name, change in (("no season type", lambda e: e["season"].pop("type")), ("no season", lambda e: e.pop("season")), ("no competition type", lambda e: e["competitions"][0].pop("type")),
                     ("a competition type without its id", lambda e: e["competitions"][0]["type"].pop("id")), ("a season type nobody knows", lambda e: e["season"].update(type=9)),
                     ("a competition type nobody knows", lambda e: e["competitions"][0]["type"].update(id="77"))):
    case("NOT EXCLUDED, UNKNOWN: an NBA game with " + name, untold("7002", change), "COULD NOT TELL: ESPN does not say what kind of game 7002 is", faults=1)
    case("  in both of ESPN's answers", untold("7002", change, days_only=False), "COULD NOT TELL", faults=1)
case("the day calls it a Cup final and the month does not", untold("7002", lambda e: e["competitions"][0]["type"].update(id="39")), "ESPN's day and month differ on what kind of game 7002 is", faults=1)
for side in ("home_division", "away_division"):
    for name, change in (("no " + side, lambda r: r.pop(side)), (side + " empty", lambda r: r.update({side: ""})), (side + " NA", lambda r: r.update({side: "NA"}))):
        case("NOT EXCLUDED, UNKNOWN: a college game with " + name, lambda w: (change(w.second["cfb"][1]), erase(w, "8002")), "8002 is in ESPN's answer and the second schedule cannot say whether it counts", faults=1)
case("  one club known to be outside the FBS settles it, whatever the other is", lambda w: (w.games.append(game("cfb", "8100", "ELON", "X")), w.second["cfb"].append(w.cfb(w.games[-1], home="NA", away="fcs"))))
case("still not counted: the NBA's preseason, a club without an abbreviation and all", lambda w: w.answers.update({("nba", what): Answer({"leagues": [{}], "events": [raw(g) for g in w.games if g["sport"] == "nba"] + [nameless()]}) for what in ("day", "month")}))
case("  and its play-in", lambda w: w.games.append(game("nba", "7100", "BOS", "LAL", phase=5)))

# --------------------------------------------- a page from before the purchase (the same review)
BEFORE, SEVEN, PM = DAY + "T10:02:00Z", DAY + "T12:02:00Z", "its page was read when its prices had run out"


def before(w, sport="nba", **more):
    """The first page on record went up a minute before the purchase, and the only look is at 7 AM."""
    for r in w.decisions:
        if r["type"] == "decision" and r["sport"] == sport:
            r.update(built_at=BEFORE, published_at=BEFORE, sides={})
    gone = {key(g): PM for g in w.games if g["sport"] == sport}
    w.decisions[:] = [r for r in w.decisions if not (r["type"] == "look" and r["sport"] == sport)] + [w.look(sport, **dict({"published_at": SEVEN, "complete": False, "absent": gone}, **more))]


UNPROVED = "nothing on record shows the page with the morning's prices for "
case("A PAGE FROM BEFORE THE PURCHASE PROVES NOTHING OF IT", before, UNPROVED + "2 of 2 games")
case("  the NFL's too, under nflverse's ids", lambda w: before(w, "nfl"), UNPROVED + "3 of 3 games")
case("  nor does a page built before it and put up after", lambda w: (before(w), [r.update(published_at=UP) for r in w.decisions if r["type"] == "decision" and r["sport"] == "nba"]), UNPROVED + "2 of 2")
case("  nor one put up in time that rests on another purchase", lambda w: (before(w), [r.update(built_at=UP, published_at=UP, sides={"home": {"shop": {"captured_at": BEFORE}}}) for r in w.decisions if r["type"] == "decision" and r["sport"] == "nba"]), UNPROVED + "2 of 2")
case("  nor one put up in time that names no purchase", lambda w: (before(w), [r.update(built_at=UP, published_at=UP) for r in w.decisions if r["type"] == "decision" and r["sport"] == "nba"]), UNPROVED + "2 of 2")
said = case("  a whole look at the purchase's own page does", lambda w: before(w, published_at=UP, complete=True, absent={}))
ok("    and the earlier page is mentioned", "the first page on record went up before the purchase" in said, said)
case("  a look whole but for one game leaves that one open", lambda w: before(w, published_at=UP, absent={"7002": "no card, or one side of it missing"}), UNPROVED + "1 of 2 games: 7002")
case("  a look that says whole, at a page from before the purchase, does not", lambda w: before(w, published_at=BEFORE, complete=True, absent={}), UNPROVED + "2 of 2")
case("  nor a look with no publish time", lambda w: before(w, published_at=None, absent={}), UNPROVED + "2 of 2")
case("  nor a look that never names the game", lambda w: before(w, published_at=UP, complete=True, absent={}, answers={"7001": {}}), UNPROVED + "1 of 2 games: 7002")
said = case("  a later row of the same morning, from the purchase's page, does", lambda w: (before(w), w.decisions.extend(w.decision(g, primary=False) for g in w.games if g["sport"] == "nba")))
ok("    and the later look is mentioned", "the recorder's look was at a later page" in said, said)
case("  for its own game only", lambda w: (before(w), w.decisions.append(w.decision(w.one("7001"), primary=False))), UNPROVED + "1 of 2 games: 7002")
case("  a card that names no purchase, on a page where another card does (December 23)", lambda w: (looks({"published_at": SEVEN, "complete": False, "absent": {"7001": PM, "7002": PM}})(w), edit(w.decisions, "7002", sides={"home": {"shop": None}, "away": {}})))

# -------------------------------------------------------------------- the record itself
only = lambda name, kind: lambda w: setattr(w, name, [r for r in getattr(w, name) if r["type"] == kind])  # noqa: E731
case("A DECISION FILE WITH NOTHING BUT RESULTS IS NOT A RECORD SWITCHED OFF", lambda w: w.decisions.__setitem__(slice(None), [{"type": "result", "sport": "nba", "id": "7001"}]), *["COULD NOT TELL: no decision row in decisions.jsonl"] * 3)
case("  or with nothing but looks", only("decisions", "look"), *["COULD NOT TELL: no decision row"] * 3)
case("a price file of rows nobody knows", lambda w: w.prices.__setitem__(slice(None), [{"type": "snapshot2", "sport": "nba"}]), "COULD NOT TELL: no run row in prices.jsonl", faults=6)
case("  or of prices and no purchase", only("prices", "snapshot"), "COULD NOT TELL: no run row", faults=6)
case("a prediction file of results", lambda w: w.predictions.__setitem__(slice(None), [{"type": "result", "id": "7001"}]), *["COULD NOT TELL: no prediction row in predictions.jsonl"] * 3)
case("one league with no row at all, in a file that has the others", lambda w: w.decisions.__setitem__(slice(None), [r for r in w.decisions if r["sport"] != "nba"]), "2 of 2 games have no primary decision", "no `look` row")
w = World()
got = dict((r, f) for r, f, _ in rw.look("nba", DAY, rw.Feeds(w, sleep=lambda s: None), [], [], []))
ok("an empty list is asked about and finds everything missing: only None is an off switch", got["Picks record"] and got["morning prices"] and got["forward test"], got)
said = case("a record that is switched off says so", lambda w: None, config={"active_game_sports": [], "line_shop": {"sports": ["nba"]}})
ok("  for each league it is off for", said.count("Picks record: ok (not asked") == 3 and said.count("morning prices: ok (not asked") == 2, said)
case("no setting is not an off switch: it means every league, as it does to the site", lambda w: [w.drop(w.decisions, i) for i in ("7001", "8001", "9001")], *["no primary decision"] * 3, config={"other": 1})
case("a prediction file that is not there", lambda w: setattr(w, "predictions", None), *["COULD NOT TELL: predictions.jsonl cannot be read"] * 3)
case("  or is empty", lambda w: setattr(w, "predictions", []), *["COULD NOT TELL: predictions.jsonl is empty"] * 3)
case("  or has a line nobody can read", lambda w: w.predictions.append('{"type": "prediction", "id"'), *["line 8 cannot be read"] * 3)
case("  or a row without its start", lambda w: w.predictions[3].pop("start"), *["line 4: a prediction row has no start"] * 3)
said = case("a price file nobody can read costs the questions that need it, and no other", lambda w: w.prices.append("{"), *["COULD NOT TELL: prices.jsonl"] * 6)
ok("  the forward test is still answered", said.count("forward test: ok") == 3, said)
case("a league the site has stood down is asked of the forward test alone", lambda w: (setattr(w, "decisions", [r for r in w.decisions if r["sport"] != "cfb"]), setattr(w, "prices", [r for r in w.prices if r["sport"] != "cfb"])),
     config={"active_game_sports": ["nfl", "nba"], "line_shop": {"sports": ["nfl", "nba"]}})

row = rw.project(World.prediction(game("nba", "1", "BOS", "NY")))
ok("a row is cut to the named fields as it is read", set(row) == set(rw.KEEP["prediction"]) and not any(x in json.dumps(row) for x in LEAKS), row)
row = rw.project(World.snapshot(game("nba", "1", "BOS", "NY")))
ok("  of a price, the books' names and none of their numbers", row["prices"] == ["draftkings", "pinnacle"] and not any(x in json.dumps(row) for x in LEAKS), row)
row = rw.project(World.decision(game("nba", "1", "BOS", "NY")))
ok("  of a decision, when its prices were bought and none of them", row["rests_on"] == [PAID] and not any(x in json.dumps(row) for x in LEAKS), row)
row = rw.project(World().look("nba"))
ok("  of a look, which games were on the page and nothing said of them", row["cards"] == ["7001", "7002"] and not any(x in json.dumps(row) for x in LEAKS), row)
ok("  results, boosts and grades are not read at all", all(rw.project({"type": t}) is None for t in ("result", "correction", "boost", None)))

at = lambda s: datetime.datetime.fromisoformat(s)  # noqa: E731
ok("the days asked about are the last two Eastern days that are over", rw.finished(at("2027-01-12T11:20:00+00:00")) == ["2027-01-10", "2027-01-11"])
ok("  and still at 10:30 PM Eastern, which is the next day in UTC", rw.finished(at("2027-01-13T03:30:00+00:00")) == ["2027-01-10", "2027-01-11"])

# -------------------------------------------------------------------- the workflow
path = os.path.join(REPO, ".github", "workflows", "record-watch.yml")
text = open(path, encoding="utf-8").read()
flow = yaml.safe_load(text)
on = flow.get("on", flow.get(True))
ok("it has a schedule and no other way to start", set(on) == {"schedule"} and len(on["schedule"]) == 1, on)
ok("  so the clock does not drive it", "record-watch.yml" not in workflow_clock.driven_workflows())
ok("it may read and nothing else", flow["permissions"] == {"contents": "read"} and all("permissions" not in j for j in flow["jobs"].values()))
steps = flow["jobs"]["watch"]["steps"]
ok("no secret, no way to push, and no step that may fail quietly", "secrets." not in text and "continue-on-error" not in text and not any("git " in s.get("run", "") for s in steps)
   and all(s["with"].get("persist-credentials") is False for s in steps if "checkout" in s.get("uses", "")))
ok("it runs the command, on the forward test's branch", steps[-1]["run"] == "python3 -m tools.record_watch --forward forward-data" and any((s.get("with") or {}).get("ref") == "claude/forward-test-data" for s in steps))

print("{} checks, {} failed".format(passed + failed, failed))
sys.exit(1 if failed else 0)
