"""Regression tests for line_shop.py: every book's moneyline for the board's
games, the best price among the reader's books, and the edge of that price
against the sharp reference's no-vig chance.

Run: python3 -m tools.verify.test_line_shop   (from the repo root)

WHY THIS IS PINNED. The owner's goal is a positive ROI, and the model has none
to give (CLAUDE.md, "Line shopping"). The best price and the sharp-price edge
are the two returns that need no model, and each fails silently:

  1. THE BUDGET. Free plan, 500 credits a month, the owner's own key. A paid
     call happens at most once per sport per Eastern day, never for a sport
     with no game still to start, and never at or below the reserve, which a
     FREE call reads first. No key, no call.
  2. THE JOIN. A feed event is our game on the same Eastern date with BOTH
     clubs matching; ESPN's 7:30 tip against the feed's 7:40 must still join,
     tomorrow's games must not, and CFB's "Texas" must not name "Texas Tech
     Red Raiders" nor "Miami" name "Miami (OH) RedHawks".
  3. THE PRICES. Best price among the configured books only (the reference is
     not a place to bet), the no-vig chance from the reference's two prices,
     and NO edge outside -250..+100, where proportional de-vig is measured to
     over-rate long underdogs (WSH +370, the capture's only raw "edge").
  4. THE BOARD. Each row gets its best price; `edges` holds only sides with a
     positive edge, largest first, for games still to start.
  5. APPEND-ONLY, WRITE-ONCE, SETTLED BY THE GRADERS' RULE; the report says
     nothing until a side with an edge has settled.

The fixture is REAL: line_shop_fixture.json holds the paid NBA /odds response
of 2026-12-03 (every book, trimmed to the fields read), the three free /events
responses of the same day, and the nba partition of data/insights.games.json
at dc41c06. Two derived or edited inputs, each documented at its use:
  * our games' `start_utc` is computed from the store's own `start` and
    `slate_date` by slate_clock.eastern_to_utc_iso (the store never kept it);
  * the capture has no in-band edge, so ONE price is edited to make one:
    BetRivers' CLE -180 -> -150 (Pinnacle CLE -169, inside the band).
Nothing reads data/, and no request is made: the client is a stub that counts.

Sabotage-checked when written (2026-12-03, PYTHONDONTWRITEBYTECODE=1), counts
measured, of 32 (section 6, the owner's DraftKings-only config, added five
the same day), sources byte-identical after:
  * B1 the reserve check removed: 1 fails (a call at 120 credits).
  * B2 the write-once key ignored: 1 fails (a second paid call the same day).
  * B3 no "game still to start" requirement: 1 fails.
  * J1 the exact start instant instead of the Eastern date: 4 fail and the
    suite stops (ESPN's 7:30, 8:00 and 10:00 tips are the feed's 7:40, 8:10
    and 10:10: nothing joins).
  * J2 the CFB longer-school check removed: 3 fail (four capture names
    match two schools each).
  * P1 the reference allowed as the best price: 2 fail.
  * P2 the -250..+100 band removed: 4 fail (WSH +370 becomes the real
    capture's one edge, and tops the edited board).
  * P3 the raw (vig-included) price used as the chance: 3 fail.
Re-checked 2026-12-07 (of 38): attach() skipping the board's market `legs`
fails 1 (each leg gets the same line as a lean on that game and side).

THE SURVEY (section 7, 2026-12-07, of 47). Eight more books priced on the
same call and logged, never offered (the owner bets at DraftKings), so the
report can say whether a second account would find edges DraftKings did not.
Sabotaged six ways, PYTHONDONTWRITEBYTECODE=1, source byte-identical after:
  * V1 the survey left off the call: 1 fails (ten names, one credit).
  * V2 the survey not kept in the snapshot: 4 fail (the logged books, the
    report's count, its settled line, the DraftKings-also case).
  * V3 the page offered a surveyed book: 3 fail (BetMGM's -175 as the row's
    best, BetRivers' edge on the page).
  * V4 the eleven-name cap removed: 1 fails.
  * V5 the survey not de-duplicated against the book and reference: 1 fails.
  * V6 "only another book had it" not checking DraftKings: 1 fails.

SNAPSHOTS (2026-12-21). In-memory sabotage: leaking an edge, keeping a
game past kickoff, allowing a future capture, skipping the time or venue
match, and skipping the offline join each fail one check. Using unfiltered
prices fails three (stale, future and undated input).

THE MARKET'S OWN STAMP (2026-12-27, backlog 76). Kept beside the bookmaker's and
read by nothing. Every game, price and stamp in that section is made up.
"""

import copy
import datetime
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _ROOT)

import yaml  # noqa: E402

import line_shop as ls  # noqa: E402
import slate_clock  # noqa: E402

checks = {"pass": 0, "fail": 0}
failures = []


def ok(name, cond, detail=""):
    if cond:
        checks["pass"] += 1
    else:
        checks["fail"] += 1
        failures.append(name + (": " + str(detail) if detail else ""))


FX = json.load(open(os.path.join(_ROOT, "tools", "verify", "line_shop_fixture.json")))
CONFIG = yaml.safe_load(open(os.path.join(_ROOT, "config.yaml")))
CONFIG["line_shop"]["sports"] = ["nba"]
# The owner's real config names DraftKings only (section 6 tests it). The
# sections before it pin the multi-book logic on a nine-book list -- the
# default this shipped with -- so best-price selection is tested at all.
OWNER = copy.deepcopy(CONFIG)
CONFIG["line_shop"]["books"] = ["draftkings", "fanduel", "betmgm", "betrivers", "espnbet",
                                "hardrockbet", "ballybet", "betparx", "fliff"]
CONFIG["line_shop"]["survey"] = []     # sections 1-5: nine books, nothing surveyed
NOW = datetime.datetime(2026, 12, 3, 20, 30, tzinfo=datetime.timezone.utc)


def game(pk, v):
    hhmm = datetime.datetime.strptime(v["start"].replace(" ET", ""), "%I:%M %p").strftime("%H:%M")
    return {"id": pk, "sport": "nba", "home": v["home"], "away": v["away"],
            "start_utc": slate_clock.eastern_to_utc_iso(v["slate_date"], hhmm)}


DATA = {"insights": {"games": [game(k, v) for k, v in FX["store_nba"].items()]}}


class Stub:
    """OddsClient's two calls, counting the paid one."""

    def __init__(self, left=498, events=None):
        self.left, self.paid, self.free = left, 0, 0
        self.events = FX["odds_nba"] if events is None else events

    def credits_left(self):
        self.free += 1
        return self.left

    def odds(self, sport_key, books):
        self.paid += 1
        self.books = books
        self.left -= 1
        return self.events, 1, self.left


# 1. The budget.
stub = Stub()
rows, notes = ls.capture(DATA, [], stub, CONFIG, NOW)
ok("one paid call for the one sport with games, after one free balance check",
   stub.paid == 1 and stub.free == 1, (stub.paid, stub.free))
ok("the call names the reference plus nine books: ten, so one credit",
   len(stub.books) == 10 and stub.books[0] == "pinnacle", stub.books)
ok("the run row records the cost and the balance after it",
   any(r["type"] == "run" and r["credits_used"] == 1 and r["credits_left"] == 497 for r in rows), rows[-1:])
again = Stub()
ls.capture(DATA, rows, again, CONFIG, NOW + datetime.timedelta(hours=3))
ok("a second run the same Eastern day buys nothing (write-once per sport per day)",
   again.paid == 0, again.paid)
low = Stub(left=120)
r_low, n_low = ls.capture(DATA, [], low, CONFIG, NOW)
ok("at or below the reserve (150) nothing is bought, and the log says why",
   low.paid == 0 and r_low == [] and "reserve 150" in " ".join(n_low), n_low)



class Refusing(Stub):
    """Every sport in `refuses` answers 503 to the paid call."""
    refuses, asked = (), ()

    def odds(self, sport_key, books):
        self.asked += (sport_key,)
        if sport_key in self.refuses:
            raise IOError("503")
        return super().odds(sport_key, books)


# WHAT WAS PAID FOR IS KEPT (2026-12-22). One sport's refusal used to end the run, and the
# rows bought a moment earlier were never saved: the next run bought them again. EDIT: the
# NBA's real games and answer, listed a second time as the NFL's, which is asked second.
TWO = {"insights": {"games": DATA["insights"]["games"] + [dict(g, sport="nfl") for g in DATA["insights"]["games"]]}}
BOTH = copy.deepcopy(CONFIG)
BOTH["line_shop"]["sports"] = ["nba", "nfl"]
cut, owed = Refusing(), []
cut.refuses = (ls.SPORT_KEYS["nfl"],)
r_cut, n_cut = ls.capture(TWO, [], cut, BOTH, NOW, failed=owed)
ok("ONE SPORT REFUSED DOES NOT LOSE ANOTHER'S ROWS, which are paid for", {r["sport"] for r in r_cut if not r.get("failed")} == {"nba"} and any(r["type"] == "run" and r["credits_used"] == 1 for r in r_cut) and owed == ["nfl"] and "nfl: FAILED" in " ".join(n_cut), (n_cut, owed))
then = Refusing()
r_then, _ = ls.capture(TWO, r_cut, then, BOTH, NOW + datetime.timedelta(hours=2), failed=owed)
ok("...and the next run asks for that one and no other", then.asked == (ls.SPORT_KEYS["nfl"],), then.asked)
first_ = Refusing()
first_.refuses = (ls.SPORT_KEYS["nba"],)
r_first, _ = ls.capture(TWO, [], first_, BOTH, NOW)
ok("...a refusal of the first does not stop the second", first_.asked == (ls.SPORT_KEYS["nba"], ls.SPORT_KEYS["nfl"]) and {r["sport"] for r in r_first if not r.get("failed")} == {"nfl"}, first_.asked)


# AN ANSWER THAT ARRIVED AND CANNOT BE READ (the second outside review, 2026-12-23). The
# guard above stood around the request alone. One bad start time in the second league's
# answer raised later, and the first league's paid prices went with it. EDIT: the real
# answer with one start time spoilt, or something else in its place.
class Spoilt(Stub):
    """The second league's paid answer is `answer`; the first one's is the real one."""

    def __init__(self, answer, **kw):
        super().__init__(**kw)
        self.answer, self.asked = answer, ()

    def odds(self, sport_key, books):
        self.asked += (sport_key,)
        real = super().odds(sport_key, books)
        return (self.answer,) + real[1:] if sport_key == ls.SPORT_KEYS["nfl"] else real


def bad_event(**kw):
    events = copy.deepcopy(FX["odds_nba"])
    events[0].update(kw)
    return events


def runs_of(rows_):
    return {r["sport"]: r for r in rows_ if r["type"] == "run"}


LATER = NOW + datetime.timedelta(minutes=5)
whole_ = ls.capture(TWO, [], Spoilt(copy.deepcopy(FX["odds_nba"])), BOTH, NOW)[0]
for what, answer, kept in (("a start time that is no time", bad_event(commence_time="not-a-time"), 6), ("no start time", [{k: v for k, v in e.items() if n or k != "commence_time"} for n, e in enumerate(copy.deepcopy(FX["odds_nba"]))], 6),
                           ("a club with no name", bad_event(home_team=None), 6), ("bookmakers that are no list of them", bad_event(bookmakers=["x"]), 6), ("a game that is no game", bad_event()[1:] + [None], 6),
                           ("an error in place of the games", {"message": "x"}, 0), ("nothing", None, 0)):
    owed, shop_ = [], Spoilt(answer)
    got_, said_ = ls.capture(TWO, [], shop_, BOTH, NOW, failed=owed)
    run_ = runs_of(got_)
    ok("ONE LEAGUE'S ANSWER CANNOT BE READ ({}): the other's paid prices are kept, and this one's cost".format(what),
       [r for r in got_ if r["sport"] == "nba"] == [r for r in whole_ if r["sport"] == "nba"] and owed == ["nfl"] and run_["nfl"]["credits_used"] == 1 and run_["nfl"]["credits_left"] == 496
       and run_["nfl"].get("charge") == (None if kept else ls.CHARGED) and any(n.startswith("nfl: FAILED") and "could not be read" in n for n in said_), (said_, run_.get("nfl")))
    good_ = {r["game"]["id"] for r in got_ if r["type"] == "snapshot" and r["sport"] == "nfl"}
    ok("  its other games are kept with it, and the bad one is named on the row", (len(run_["nfl"].get("unreadable") or ()), run_["nfl"]["events"]) == ((1, len(answer)) if kept else (0, 0))
       and good_ == ({r["game"]["id"] for r in whole_ if r["type"] == "snapshot" and r["sport"] == "nfl" and r["event"]["id"] != FX["odds_nba"][0]["id"]} if kept else set()), (run_["nfl"], good_))
    next_ = Spoilt(answer)
    ls.capture(TWO, json.loads(json.dumps(got_)), next_, BOTH, LATER)
    ok("  AND THE NEXT JOB BUYS NEITHER AGAIN", next_.asked == () and next_.paid == 0, next_.asked)


# WHAT A FAILED CALL COST, read from the free balance, and what the next job does about it.
class Down(Stub):
    """The second league's call breaks off; it `costs` that much, and the balance cannot be
    read for the first `silent` questions after it."""

    def __init__(self, costs=0, silent=0, left=498):
        super().__init__(left=left)
        self.costs, self.silent, self.asked, self.broke = costs, silent, (), False

    def credits_left(self):
        if self.broke and self.silent:
            self.silent -= 1
            raise IOError("the balance is down too")
        return super().credits_left()

    def odds(self, sport_key, books):
        self.asked += (sport_key,)
        if sport_key == ls.SPORT_KEYS["nfl"]:
            self.broke, self.left = True, self.left - self.costs
            raise IOError("503")
        return super().odds(sport_key, books)


def two_jobs(first, balance):
    """(the failed row, what the job five minutes later asked for and said), the second one
    with only what the first one saved."""
    rows_ = json.loads(json.dumps(ls.capture(TWO, [], first, BOTH, NOW)[0]))
    second = Refusing(left=balance)
    owed_ = []
    more, said_ = ls.capture(TWO, rows_, second, BOTH, LATER, failed=owed_)
    return runs_of(rows_)["nfl"], second.asked, said_, runs_of(more), owed_


NFL_KEY = (ls.SPORT_KEYS["nfl"],)
row_, asked_, _, _, _ = two_jobs(Down(costs=1), 496)
ok("A FAILED CALL THAT WAS CHARGED is on file as that, and is not bought again by the next job", (row_["charge"], row_["credits_used"], row_["balance"], row_["credits_left"]) == ("charged", 1, 497, 496) and row_["failed"].startswith("OSError: 503") and asked_ == (), (row_, asked_))
row_, asked_, _, more_, owed_ = two_jobs(Down(), 497)
ok("  one that was free is on file at no cost, and is bought by the next", (row_["charge"], row_["credits_used"]) == ("free", 0) and asked_ == NFL_KEY and more_["nfl"]["credits_used"] == 1 and "failed" not in more_["nfl"] and owed_ == [], (row_, asked_))
row_, asked_, said_, _, owed_ = two_jobs(Down(costs=1, silent=1), 496)
ok("  ONE NOBODY COULD TELL OF COUNTS AS ONE CREDIT UNTIL THE NEXT BALANCE SAYS: it was charged, and is not bought again", (row_["charge"], row_["credits_used"], row_["credits_left"]) == ("unknown", 1, None) and asked_ == () and "nfl: not bought again" in " ".join(said_), (row_, asked_, said_))
row_, asked_, _, _, _ = two_jobs(Down(silent=1), 497)
ok("  it was free, and is", row_["charge"] == "unknown" and asked_ == NFL_KEY, (row_, asked_))
ok("  the month has begun again since, so the balance cannot say: not bought again", two_jobs(Down(silent=1), 500)[1] == ())
bought_since = [{"type": "run", "captured_at": "2026-12-03T10:00:00Z", "credits_used": 1, "credits_left": left_} for left_ in (400, 399)]      # one just before it and one just after, in the same second
lost_ = {"captured_at": "2026-12-03T10:00:00Z", "balance": 400, "charge": "unknown"}
ok("  what was bought in between is not taken for its price, and a second call nobody could tell of leaves both charged",
   [ls.turned_out_charged(lost_, rows_, left_) for rows_, left_ in ((bought_since, 399), (bought_since, 398), ([], 400), ([], 399), (bought_since + [dict(lost_, type="run", captured_at="2026-12-03T10:40:00Z", credits_used=1, credits_left=398)], 398))] == [False, True, False, True, True]
   and ls.turned_out_charged(dict(lost_, balance=None), [], 400) and ls.turned_out_charged(lost_, [], None))
ok("  a failure of the last call leaves the balance the next league is judged by", ls.capture(TWO, [], type("First", (Down,), {"odds": lambda self, key, books: Down.odds(self, ls.SPORT_KEYS["nfl"], books)})(costs=1, left=151), BOTH, NOW)[1][-1].startswith("nfl: skipped, 150 credits left"))


# WHAT WE ALLOW FOR IS NOT WHAT THE PROVIDER SAID (the third outside review, 2026-12-23).
# From 430: the first league fails for nothing and the balance cannot be read, so 429 is
# allowed for. The second fails, is charged, and the provider says 429. It was called free.
class TwoLost(Stub):
    """Both leagues' calls break off, at these costs. The balance cannot be read after the
    first until the second is asked for."""

    def __init__(self, *costs):
        super().__init__(left=430)
        self.costs, self.asked = costs, ()

    def credits_left(self):
        if len(self.asked) == 1:
            raise IOError("the balance is down too")
        return super().credits_left()

    def odds(self, sport_key, books):
        self.asked += (sport_key,)
        self.left -= self.costs[len(self.asked) - 1]
        raise IOError("503")


def after_two(*costs):
    """What each failed call went on file as, and what the next job buys."""
    client_ = TwoLost(*costs)
    rows_, next_ = json.loads(json.dumps(ls.capture(TWO, [], client_, BOTH, NOW)[0])), Refusing(left=client_.left)
    ls.capture(TWO, rows_, next_, BOTH, LATER)
    return [(runs_of(rows_)[s]["charge"], runs_of(rows_)[s]["credits_used"], runs_of(rows_)[s]["balance"]) for s in ("nba", "nfl")], next_.asked


ok("A CHARGED CALL IS NOT FREE BECAUSE AN EARLIER ONE'S COST IS UNKNOWN: neither is bought again", after_two(0, 1) == ([("unknown", 1, 430), ("unknown", 1, 430)], ()), after_two(0, 1))
ok("  both charged is both charged, and both free is both bought", after_two(1, 1) == ([("unknown", 1, 430), ("charged", 1, 430)], ())
   and after_two(0, 0) == ([("unknown", 1, 430), ("free", 0, 430)], (ls.SPORT_KEYS["nba"], ls.SPORT_KEYS["nfl"])), (after_two(1, 1), after_two(0, 0)))
ok("  one that was answered at a cost nobody could read does not explain the balance", ls.turned_out_charged(lost_, [dict(bought_since[1], cost_from="assumed")], 399) and not ls.turned_out_charged(lost_, [dict(bought_since[1], cost_from="balance")], 399))


class Unsaid(Stub):
    """The answer leaves out what it cost, and with `silent` what is left too."""

    def __init__(self, silent=False, **kw):
        super().__init__(**kw)
        self.silent = silent

    def odds(self, sport_key, books):
        events_, _, left_ = super().odds(sport_key, books)
        return events_, None, None if self.silent else left_


def unsaid(**kw):
    rows_, said_ = ls.capture(TWO, [], Unsaid(**kw), BOTH, NOW)
    return [(r["credits_used"], r.get("cost_from"), r["credits_left"]) for r in runs_of(rows_).values()], said_


ok("A COST THE ANSWER LEAVES OUT IS READ FROM THE BALANCES, and the row says so", unsaid()[0] == [(1, "balance", 497), (1, "balance", 496)], unsaid())
ok("  with neither it is one credit, assumed, and no balance of ours is written down as the provider's", unsaid(silent=True)[0] == [(1, "assumed", None)] * 2 and unsaid(silent=True)[1][-1].split(".")[0].endswith("1 credit used, 496 left"), unsaid(silent=True))
ok("  one that says is on file as before", "cost_from" not in runs_of(ls.capture(TWO, [], Stub(), BOTH, NOW)[0])["nba"])


# WHAT THE ANSWER WAS FOR. An empty one on a day of games read as a day off.
def wanted_of(data, events=None):
    rows_, said_ = ls.capture(data, [], Stub(events=events), CONFIG, NOW)
    return runs_of(rows_)["nba"], said_[0]


full_, said_ = wanted_of(DATA)
bare_, short_ = wanted_of(DATA, [])
tonight = {g["id"]: g["start_utc"] for g in DATA["insights"]["games"]}
ok("THE RUN ROW KEEPS WHICH OF TODAY'S GAMES IT WAS FOR, so that an empty answer says what it lacks", full_["wanted"] == bare_["wanted"] == tonight and "code" not in full_ and "PARTIAL" not in said_ and "PARTIAL: no full price for 3 of today's 3" in short_, (full_, bare_, short_))
tomorrow = {"insights": {"games": [dict(g, start_utc="2026-12-05T01:00:00Z") for g in DATA["insights"]["games"]]}}
ok("  games of another day are bought, and none of today's was to be had", (wanted_of(tomorrow)[0]["wanted"], wanted_of(tomorrow)[0]["code"]) == ({}, "no_game"), wanted_of(tomorrow))
odd_ = {"insights": {"games": TWO["insights"]["games"], "bets": {"legs": [{"sport": "nfl", "id": DATA["insights"]["games"][0]["id"], "price_captured_at": "2026-12-03T09:59:00Z", "american": "x", "start_utc": None}]}}}
odd_["insights"]["bets"]["legs"][0]["price_captured_at"] = NOW.strftime("%Y-%m-%dT%H:%M:%SZ")
owed, shop_ = [], Refusing()
got_, said_ = ls.capture(odd_, [], shop_, BOTH, NOW, failed=owed)
ok("  a league whose OWN list cannot be read is found out before anything is bought: it is owed, and the other is bought", owed == ["nfl"] and shop_.asked == (ls.SPORT_KEYS["nba"],) and "its own list of games could not be read" in " ".join(said_) and set(runs_of(got_)) == {"nba"}, (said_, shop_.asked))


class Answer:
    """What requests hands back for a paid call whose body is no JSON."""
    headers = {"x-requests-last": "1", "x-requests-remaining": "333"}

    def raise_for_status(self):
        pass

    def json(self):
        raise ValueError("Expecting value")


client_ = ls.OddsClient(type("S", (), {"get": lambda self, *a, **k: Answer()})(), "test-key")
ok("  an answer that is no JSON at all was paid for, and its headers say what", client_.odds("basketball_nba", ["pinnacle"]) == (None, 1, 333) and client_.spent == 1)
dark, owed = {"insights": {"games": DATA["insights"]["games"], "games_failed": ["nfl"]}}, []
r_dark, n_dark = ls.capture(dark, [], Stub(), BOTH, NOW, failed=owed)
ok("A SPORT WHOSE GAMES DID NOT LOAD IS OWED, not taken for a day off; the other is bought", owed == ["nfl"] and "nfl: FAILED, its games did not load" in n_dark and {r["sport"] for r in r_dark} == {"nba"}, (n_dark, owed))
late = Stub()
ls.capture(DATA, [], late, CONFIG, datetime.datetime(2026, 12, 4, 5, 0, tzinfo=datetime.timezone.utc))
ok("no game still to start: no call at all, not even the free one", late.paid == 0 and late.free == 0)
saved = os.environ.pop("ODDS_API_KEY", None)
import io, contextlib  # noqa: E401,E402
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    ls.main(["--capture", "--data", os.devnull])
if saved is not None:
    os.environ["ODDS_API_KEY"] = saved
ok("no key: --capture says so and exits without reading the payload or spending",
   "ODDS_API_KEY is not set" in buf.getvalue(), buf.getvalue())

# THE COMMAND SAVES WHAT IT BOUGHT AND IS RED: the job's next steps commit the file whatever
# this one's exit code (daily-stats-and-grade.yml, continue-on-error).
with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as heard, patch.dict(os.environ, {"ODDS_API_KEY": "test-key"}), \
        patch.object(ls, "load", lambda real=ls.load: real(os.path.join(tmp, "prices.jsonl"))), patch.object(ls, "append", lambda rows, real=ls.append: real(rows, os.path.join(tmp, "prices.jsonl"))):
    board_ = os.path.join(tmp, "data.json")
    with open(board_, "w", encoding="utf-8") as fh:     # the real games, on a day that is still to come
        json.dump({"insights": {"games": [dict(g, start_utc=(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ")) for g in TWO["insights"]["games"]]}}, fh)
    asked_ = []
    for _ in range(2):
        shop_ = Spoilt(bad_event(commence_time="not-a-time"))
        shop_.spent = 0
        with patch.object(ls, "OddsClient", lambda *a: shop_):
            asked_.append((ls.main(["--capture", "--data", board_]), shop_.asked))
    saved_ = ls.load()
ok("THE COMMAND SAVES WHAT IT BOUGHT, IS RED, AND BUYS NOTHING THE SECOND TIME", asked_ == [(1, tuple(ls.SPORT_KEYS[s] for s in ("nba", "nfl"))), (0, ())] and set(runs_of(saved_)) == {"nba", "nfl"}
   and "::error title=Line shop::NFL was not priced in full this run" in heard.getvalue() and "NBA was not priced" not in heard.getvalue(), (asked_, heard.getvalue()[-400:]))

# 2. The join.
snaps = [r for r in rows if r["type"] == "snapshot"]
ok("all three of the store's games join", sorted(s["game"]["id"] for s in snaps) ==
   sorted(FX["store_nba"]), [s["game"]["id"] for s in snaps])
ok("ESPN's 7:30 PM tip joins the feed's 7:40 (WSH @ MIA)",
   any(s["game"]["home"] == "MIA" and s["event"]["commence_time"] == "2026-12-04T00:40:00Z" for s in snaps))
run = next(r for r in rows if r["type"] == "run")
ok("the other four events are tomorrow's and later: 7 events, 3 joined", run["events"] == 7 and run["joined"] == 3, run)
nfl_names = {e[k] for e in FX["events"]["americanfootball_nfl"] for k in ("home_team", "away_team")}
ok("every one of the feed's 32 NFL names is in NFL_NAMES, one club each",
   nfl_names == set(ls.NFL_NAMES.values()) and len(set(ls.NFL_NAMES.values())) == 32, nfl_names ^ set(ls.NFL_NAMES.values()))
nba_seen = {e[k] for e in FX["events"]["basketball_nba"] for k in ("home_team", "away_team")}
ok("the 13 NBA names the feed showed are all in NBA_NAMES (17 unseen, from team_meta)",
   len(nba_seen) == 13 and nba_seen <= set(ls.NBA_NAMES.values()), nba_seen - set(ls.NBA_NAMES.values()))
cfb = lambda school, feed: ls._club_matches("cfb", {"name": school}, feed)
ok("CFB: 'Texas' names Texas Longhorns", cfb("Texas", "Texas Longhorns"))
ok("  but not Texas Tech Red Raiders (Texas Tech is its own school)", not cfb("Texas", "Texas Tech Red Raiders"))
ok("  'Miami' names Miami Hurricanes and not Miami (OH) RedHawks",
   cfb("Miami", "Miami Hurricanes") and not cfb("Miami", "Miami (OH) RedHawks"))
cfb_feed = sorted({e[k] for e in FX["events"]["americanfootball_ncaaf"] for k in ("home_team", "away_team")})
import team_meta  # noqa: E402
multi = [n for n in cfb_feed if sum(cfb(s, n) for s in team_meta.CFB_TEAMS) > 1]
ok("no CFB name in the capture matches more than one school", multi == [], multi)
twice = [dict(e, id=e["id"] + "-dup") for e in FX["odds_nba"]] + FX["odds_nba"]
pairs, _ = ls.join("nba", twice, DATA["insights"]["games"])
ok("two candidate events for one game join neither (no guess)", pairs == [], len(pairs))

# 3. The prices.
cle = next((s for s in snaps if s["game"]["home"] == "CHI"), None)
if cle is None:     # the join failed; report it, and stop before reading what is not there
    ok("CLE @ CHI joined, so its prices can be read", False)
    print("line shop: {} PASS, {} FAIL".format(checks["pass"], checks["fail"]))
    for f in failures:
        print("  FAIL " + f)
    sys.exit(1)
books = ls.settings(CONFIG)["books"]
chi = ls.side_view(cle["prices"], True, books, "pinnacle")
ok("CHI: Pinnacle's no-vig chance 39.0% from +149 / -169",
   abs(chi["fair"] - 0.38996) < 1e-4, chi)
ok("  best among the reader's books is +150 at DraftKings, not +158 at an exchange", chi["best"]["american"] == 150
   and chi["best"]["book"] == "draftkings", chi["best"])
ok("  but +149 is past +100 at Pinnacle, so no edge is claimed", chi["edge"] is None and not chi["in_band"], chi)
cle_side = ls.side_view(cle["prices"], False, books, "pinnacle")
ok("CLE (-169 at Pinnacle, in the band): best -175 at BetMGM, edge -4.1% (0.610 x 1.571 - 1)",
   cle_side["best"]["american"] == -175 and abs(cle_side["edge"] - (-0.04137)) < 1e-4, cle_side)
wsh = ls.side_view(next(s for s in snaps if s["game"]["home"] == "MIA")["prices"], False, books, "pinnacle")
ok("WSH +370: outside -250..+100 at Pinnacle (+348), so NO edge, though the best price is shown",
   wsh["edge"] is None and wsh["best"]["american"] == 370 and not wsh["in_band"], wsh)
only_ref = ls.side_view({"pinnacle": {"home": -169, "away": 149}}, True, books, "pinnacle")
ok("the reference alone is not a price to take", only_ref["best"] is None and only_ref["edge"] is None)

# 4. The board. Edited input: BetRivers CLE -180 -> -150 (one field).
edited = copy.deepcopy(rows)
for s in edited:
    if s["type"] == "snapshot" and s["game"]["home"] == "CHI":
        s["prices"]["betrivers"]["away"] = -150
# Price verification uses both live legs, not only the model's pick.
def current_board(cle_price=-179):
    legs = [{"sport": "nba", "id": "401910087", "side": side, "american": price,
             "provider": "Draft Kings", "price_captured_at": "2026-12-03T20:29:10Z",
             "start_utc": cle["game"]["start_utc"]}
            for side, price in (("CLE", cle_price), ("CHI", 150))]
    return {"straight": [], "parlay": [dict(legs[0])], "legs": legs}


board = current_board()
board["parlay"].append({"sport": "nba", "id": "999", "side": "XXX"})
ls.attach(board, edited, CONFIG, NOW)
ok("a row gets its best price, book and DraftKings' beside it (CLE -150 BetRivers, DK -179)",
   board["parlay"][0]["shop"]["best_american"] == -150 and board["parlay"][0]["shop"]["best_book"] == "BetRivers"
   and board["parlay"][0]["shop"]["draftkings"] == -179, board["parlay"][0].get("shop"))
ok("a row with no snapshot gets nothing", "shop" not in board["parlay"][1])
ok("edges: exactly CLE -150 at BetRivers, +1.7%", [(e["side"], e["best_american"], e["best_book"]) for e in board["edges"]]
   == [("CLE", -150, "BetRivers")] and abs(board["edges"][0]["edge"] - (0.61004 * (1 + 100 / 150) - 1)) < 1e-4,
   board["edges"])
ok("on the real capture there is no edge at all", ls.attach(current_board(), rows, CONFIG, NOW)["edges"] == [])
ok("a game that has started leaves the edges",
   ls.attach(current_board(), edited, CONFIG,
             datetime.datetime(2026, 12, 4, 2, 0, tzinfo=datetime.timezone.utc))["edges"] == [])

# 5. Settle and report.
res = ls.settle(edited, lambda leg: "lost" if leg["id"] == "401910087" else None, today="2026-12-04")
ok("settles the decided game once, by the HOME side's result", len(res) == 1 and res[0]["home_result"] == "lost", res)
ok("and never twice", ls.settle(edited + res, lambda leg: "won", today="2026-12-04") ==
   [r for r in ls.settle(edited + res, lambda leg: "won", today="2026-12-04") if r["key"][2] != "401910087"])
rep = ls.report(edited + res, CONFIG)
ok("the report counts the CLE edge (CHI lost) as a win at -150: +66.7% returned",
   "1 settled side" in rep and "won 1" in rep and "returned +66.7%" in rep, rep)
ok("with no settled edge the report says so, no 0.0%", "no settled side with an edge yet" in ls.report(rows, CONFIG))


# 6. The owner's config: DraftKings only (2026-12-03, "I use DraftKings
# almost exclusively"). Edited input for the edge: DraftKings' CLE -179 ->
# -150 (one field).
ok("the owner's config names DraftKings as the only book", ls.settings(OWNER)["books"] == ["draftkings"],
   ls.settings(OWNER)["books"])
dk = Stub()
dk_rows, _ = ls.capture(DATA, [], dk, OWNER, NOW)
ok("  and surveys eight more on the same call: Pinnacle, DraftKings, then the eight, ten names, one credit",
   dk.books[:2] == ["pinnacle", "draftkings"] and len(dk.books) == 10 and len(set(dk.books)) == 10
   and dk.books[2:] == ls.settings(OWNER)["survey"], dk.books)
dk_board = ls.attach(current_board(),
                     dk_rows, OWNER, NOW)
s6 = dk_board["parlay"][0]["shop"]
ok("  a row's best price is DraftKings' own (-179), with the sharp chance 61.0% and edge -4.4%",
   s6["best_american"] == -179 and s6["best_book"] == "DraftKings" and abs(s6["fair"] - 0.61004) < 1e-4
   and abs(s6["edge"] - (0.61004 * (1 + 100 / 179) - 1)) < 1e-4, s6)
ok("  the page's sentence names DraftKings", dk_board["shop_books"] == "DraftKings", dk_board.get("shop_books"))
leg_board = ls.attach(current_board(), dk_rows, OWNER, NOW)
ok("  the market legs (2026-12-07) get the same line as the leans: CLE -179 at DraftKings, and CHI its own side",
   all("shop" in l for l in leg_board["legs"])
   and leg_board["legs"][0]["shop"]["draftkings"] == -179 and leg_board["legs"][0]["shop"] == s6
   and leg_board["legs"][1]["shop"]["draftkings"] != -179 and abs(leg_board["legs"][1]["shop"]["fair"] - (1 - 0.61004)) < 1e-4,
   leg_board["legs"])
dk_edit = copy.deepcopy(dk_rows)
for s in dk_edit:
    if s["type"] == "snapshot" and s["game"]["home"] == "CHI":
        s["prices"]["draftkings"]["away"] = -150
e6 = ls.attach(current_board(-150), dk_edit, OWNER, NOW)["edges"]
ok("  DraftKings CLE -150 against Pinnacle's 61.0% is the one edge, +1.7%",
   [(e["side"], e["best_american"], e["best_book"]) for e in e6] == [("CLE", -150, "DraftKings")], e6)


# 7. The survey (2026-12-07): eight more books logged on the same call, never
# offered. The capture holds FanDuel, BetMGM and BetRivers among them.
# Edited input, as in section 4: BetRivers' CLE -180 -> -150 (one field).
snap7 = next(s for s in dk_rows if s["type"] == "snapshot" and s["game"]["home"] == "CHI")
ok("the snapshot logs the surveyed books the feed priced (FanDuel, BetMGM, BetRivers) beside DraftKings and Pinnacle",
   set(snap7["prices"]) == {"pinnacle", "draftkings", "fanduel", "betmgm", "betrivers"}, sorted(snap7["prices"]))
cle_dk = ls.attach(current_board(),
                   dk_rows, OWNER, NOW)["parlay"][0]["shop"]
ok("  but a row's best price is still DraftKings' -179, not BetMGM's -175: a surveyed book is not offered",
   cle_dk["best_american"] == -179 and cle_dk["best_book"] == "DraftKings", cle_dk)
sv_edit = copy.deepcopy(dk_rows)
for s in sv_edit:
    if s["type"] == "snapshot" and s["game"]["home"] == "CHI" and "betrivers" in s["prices"]:
        s["prices"]["betrivers"]["away"] = -150
ok("  and a surveyed book's edge (BetRivers CLE -150) is not on the page's edges",
   ls.attach(current_board(), sv_edit, OWNER, NOW)["edges"] == [])
sv_res = ls.settle(sv_edit, lambda leg: "lost" if leg["id"] == "401910087" else None, today="2026-12-04")
rep7 = ls.report(sv_edit + sv_res, OWNER)
ok("the report's survey line counts it: 0 sides with an edge at draftkings against 1 at any priced book",
   "0 sides with an edge at draftkings against 1 at any priced book" in rep7, rep7)
ok("  and settles it apart: 1 side only another book had, won at -150, +66.7%",
   "Settled sides only another book had: 1 side, won 1" in rep7 and "returned +66.7%" in rep7, rep7)
ok("  while the reader's own record stays empty (no settled DraftKings edge)",
   "no settled side with an edge yet" in rep7, rep7)
both = copy.deepcopy(sv_edit)
for s in both:
    if s["type"] == "snapshot" and s["game"]["home"] == "CHI":
        s["prices"]["draftkings"]["away"] = -150
rep7b = ls.report(both + sv_res, OWNER)
ok("  when DraftKings pays -150 too, the side is DraftKings' edge, not one only another book had",
   "1 settled side priced above" in rep7b and "only another book had" not in rep7b
   and "1 side with an edge at draftkings against 1" in rep7b, rep7b)
eleven = copy.deepcopy(OWNER)
eleven["line_shop"]["survey"] = eleven["line_shop"]["survey"] + ["lowvig"]
try:
    ls.settings(eleven)
    refused = False
except ValueError as exc:
    refused = "two credits" in str(exc)
ok("an eleventh bookmaker is refused, not truncated: it would double every call's cost", refused)
dup = copy.deepcopy(OWNER)
dup["line_shop"]["survey"] = ["draftkings", "pinnacle"] + dup["line_shop"]["survey"]
ok("  a survey naming the reader's book or the reference again is de-duplicated, not counted twice",
   ls.settings(dup)["survey"] == ls.settings(OWNER)["survey"])


# 8. A changed or stale price never inherits an old edge.
ok("comparison includes both timestamps and the strict whole-price minimum",
   e6[0]["book_updated_at"] == "2026-12-03T20:21:15Z" and
   e6[0]["reference_updated_at"] == "2026-12-03T20:21:48Z" and
   e6[0]["minimum_american"] == -156 and
   e6[0]["expires_at"] == "2026-12-03T20:36:15+00:00")
ok("exact fair prices need one further tick",
   [ls.minimum_american(f) for f in (0.6, 0.5, 0.4, 0.501)] == [-149, 101, 151, 100])
verified = ls.attach(current_board(-150), dk_edit, OWNER, NOW)
saved = verified["price_snapshots"][0]
ls.attach(verified, dk_edit, OWNER, NOW + datetime.timedelta(minutes=7))
ok("expiry clears the edges and removes stale comparisons even on a reused board",
   not verified["edges"] and "shop" not in verified["parlay"][0])
ok("history retains both captured prices without actionable fields or survey books",
   verified["price_snapshots"] == [saved] and saved["away"]["american"] == -150 and saved["home"]["side"] == "CHI"
   and all(set(saved[k]) == {"side", "book", "american", "fair"} and
           saved[k]["book"] == "DraftKings" for k in ("away", "home")))
ls.attach(verified, dk_edit, OWNER, ls._instant(saved["until"]))
ok("history is removed at the earlier scheduled kickoff", not verified["price_snapshots"])
for change, value in (("start_utc", "2026-12-05T00:00:00Z"), ("at_home", True), ("side", "OTHER")):
    changed = current_board()
    changed["legs"][0][change] = value
    ok("history rejects an unmatched " + change, not ls.attach(changed, dk_edit, OWNER, NOW)["price_snapshots"])
ok("history rejects future captures",
   not ls.attach(current_board(), dk_edit, OWNER, NOW - datetime.timedelta(seconds=1))["price_snapshots"])
with tempfile.TemporaryDirectory() as tmp:
    source, site = Path(tmp) / "cached.json", Path(tmp) / "site.json"
    original = dict(generated_at="unchanged", insights=dict(bets=current_board(-170)))
    source.write_text(json.dumps(original))
    with patch.object(ls, "load", return_value=dk_edit), patch.object(ls, "datetime", wraps=datetime) as clock:
        clock.datetime.now.return_value = NOW + datetime.timedelta(minutes=30)
        clock.datetime.fromisoformat.side_effect = datetime.datetime.fromisoformat
        ls.main(["--data", str(source), "--publish", str(site)])
    published = json.loads(site.read_text())
    joined = published["insights"]["bets"]
    ok("publishing rejoins a newer capture without changing cached stats, current prices or timestamps",
       json.loads(source.read_text()) == original and published["generated_at"] == "unchanged" and
       joined.get("price_snapshots") == [saved] and joined["parlay"][0]["american"] == -170 and
       not joined["edges"] and "shop" not in joined["parlay"][0])
for cause in ("moved", "off", "feed", "provider", "stale", "future", "early", "missing"):
    subject = current_board(-150)
    snap = copy.deepcopy(next(r for r in dk_edit if r["type"] == "snapshot" and r["game"]["home"] == "CHI"))
    if cause == "moved":
        subject["legs"][0]["american"] = -170
    if cause == "off":
        subject["legs"].clear()
    if cause == "feed":
        subject["legs"][1]["price_captured_at"] = "2026-12-03T18:00:00Z"
    if cause == "provider":
        subject["legs"][0]["provider"] = "OtherBook"
    if cause == "stale":
        snap["prices"]["pinnacle"]["last_update"] = "2026-12-03T20:14:59Z"
    if cause == "future":
        snap["prices"]["pinnacle"]["last_update"] = "2026-12-03T20:31:00Z"
    if cause == "early":
        snap["event"]["commence_time"] = "2026-12-03T20:29:58Z"
    if cause == "missing":
        snap["prices"]["draftkings"]["last_update"] = None
    ls.attach(subject, [snap], OWNER, NOW)
    ok("no verified price for " + cause, not subject["edges"] and "shop" not in subject["parlay"][0])
    if cause in ("off", "stale", "future", "early", "missing"):
        ok("no historical price for " + cause, not subject["price_snapshots"])
duplicate = copy.deepcopy(next(r for r in dk_edit if r["type"] == "snapshot" and r["game"]["home"] == "CHI"))
duplicate["captured_at"] = "2026-12-03T20:31:00Z"
duplicate["prices"]["draftkings"]["away"] = -130
replay = ls.price_replay([duplicate] + dk_edit + res, OWNER)
ok("repeated game settled only once at the first positive price, even out of order",
   replay["configured"]["settled"] == 1 and abs(replay["configured"]["roi"] - 2/3) < 1e-9)
paired = ls.price_replay(sv_edit + sv_res, OWNER)["survey"]
ok("shopping comparison evaluates the identical side at both books",
   paired["matched"] == 1 and abs(paired["matched_configured_roi"] - 100/179) < 1e-9
   and abs(paired["matched_best_roi"] - 2/3) < 1e-9)

# ---------------------------------------- the market's own stamp, kept and not used
import prediction_cards  # noqa: E402
import price_checks  # noqa: E402

AT = datetime.datetime(2031, 1, 15, 10, 3, tzinfo=datetime.timezone.utc)
TIP, BOOKMAKER, MARKET = "2031-01-16T00:00:00Z", "2031-01-15T10:02:40Z", "2031-01-15T09:51:07Z"
ALL_TEN = ls.settings(OWNER)["books"] + ls.settings(OWNER)["survey"]
NONE = object()                 # the feed left the field out


def quote(home, away, stamp, key="h2h"):
    market = {"key": key, "outcomes": [{"name": "Boston Celtics", "price": home}, {"name": "Utah Jazz", "price": away}]}
    return market if stamp is NONE else dict(market, last_update=stamp)


def answer(stamp, markets=None):
    """One made-up game priced by all ten books. DraftKings' price is good enough to be a bet."""
    price = {"draftkings": (-110, -110)}
    return [{"id": "made-up", "commence_time": TIP, "home_team": "Boston Celtics", "away_team": "Utah Jazz",
             "bookmakers": [{"key": b, "title": b.title(), "last_update": BOOKMAKER, "markets": markets or [quote(*price.get(b, (-140, 118)), stamp)]}
                            for b in ALL_TEN + ["pinnacle"]]}]


def made_up():
    legs = [{"sport": "nba", "id": "1", "side": s, "opponent": o, "at_home": s == "BOS", "american": -110, "provider": "DraftKings",
             "start_utc": TIP, "price_captured_at": "2031-01-15T10:03:30Z"} for s, o in (("BOS", "UTAH"), ("UTAH", "BOS"))]
    return {"insights": {"bets": {"legs": legs}, "games": [
        {"id": "1", "sport": "nba", "start_utc": TIP, "home": {"abbr": "BOS", "name": "Celtics"}, "away": {"abbr": "UTAH", "name": "Jazz"},
         "odds": {"home_ml": -110, "away_ml": -110, "provider": "DraftKings", "captured_at": "2031-01-15T10:03:30Z"}}]}}


def purchase(stamp):
    """(the rows, what went wrong, paid calls) of one league bought through the real code."""
    client = Stub(events=answer(stamp))
    rows, why = ls.bought(client, made_up(), "nba", ls.Purse(400), "2031-01-15", ls.settings(OWNER), lambda: AT)
    return rows, why, client.paid


def shown(rows, minutes):
    """The board and the card a page built that long after the purchase would carry."""
    data, now = made_up(), AT + datetime.timedelta(minutes=minutes)
    for leg in data["insights"]["bets"]["legs"]:
        leg["price_captured_at"] = now.isoformat()
    board = ls.attach(data["insights"]["bets"], rows, OWNER, now)
    shops = {("nba", "1", leg["side"]): leg.get("shop") for leg in board["legs"]}
    return board, prediction_cards.card_for(data["insights"]["games"][0], ls.latest_snapshots(rows)[("nba", "1")], shops, {}, OWNER, now)


def without(rows):
    """The same rows as they were written before the field existed."""
    rows = copy.deepcopy(rows)
    for row in rows:
        for price in (row.get("prices") or {}).values():
            price.pop("market_last_update", None)
    return rows


def kept(rows):
    return {b: p.get("market_last_update", NONE) for b, p in rows[0]["prices"].items()}


own, why, paid = purchase(MARKET)
before, _, _ = purchase(NONE)
ok("the market's stamp is kept beside the bookmaker's, each as it came, for all ten books",
   {b: (p["last_update"], p["market_last_update"]) for b, p in own[0]["prices"].items()} == dict.fromkeys(ALL_TEN + ["pinnacle"], (BOOKMAKER, MARKET)), own[0]["prices"])
ok("a feed that gives none leaves the row exactly as it always was",
   before[0]["prices"]["pinnacle"] == {"home": -140, "away": 118, "title": "Pinnacle", "last_update": BOOKMAKER} and before == without(own))
ok("...and the field costs nothing: one paid call, one credit, nothing wrong", (paid, why, own[-1]["credits_used"]) == (1, None, before[-1]["credits_used"]))
WRONG = {"nothing": None, "a number": 1926151360, "a number a price could be": -110, "true": True, "a list": [MARKET], "an object": {"at": MARKET}}
for what, stamp in WRONG.items():
    rows, why, paid = purchase(stamp)
    ok("a market stamp that is {} is left out, and the quote, the purchase and its cost stand".format(what), rows == before and why is None and paid == 1, (why, rows[0]["prices"]["pinnacle"]))
TEXT = {"no date": "yesterday", "empty": "", "without a zone": "2031-01-15T10:02:40", "hours old": "2031-01-15T06:00:00Z", "from the future": "2031-01-15T11:00:00Z"}
for what, stamp in TEXT.items():
    rows, why, paid = purchase(stamp)
    ok("one that is text, {}, is kept as it came and never corrected".format(what), set(kept(rows).values()) == {stamp} and without(rows) == before and why is None and paid == 1, (why, kept(rows)))
SPREADS, TOTALS = quote(-300, 240, "2031-01-15T01:01:01Z", "spreads"), quote(-300, 240, "2031-01-15T02:02:02Z", "totals")
ok("the prices and the stamp are both the h2h market's, wherever it stands among the others", all(
    ls.book_prices(answer(NONE, markets)[0], ["draftkings"], "pinnacle")["draftkings"] ==
    {"home": -120, "away": 102, "title": "Draftkings", "last_update": BOOKMAKER, "market_last_update": MARKET}
    for h in [quote(-120, 102, MARKET)] for markets in ([h, SPREADS, TOTALS], [SPREADS, h, TOTALS], [SPREADS, TOTALS, h])))
ok("...an h2h market with no stamp does not borrow another's",
   "market_last_update" not in ls.book_prices(answer(NONE, [SPREADS, quote(-120, 102, NONE)])[0], ["draftkings"], "pinnacle")["draftkings"])
ok("...and a book with no h2h market is still left out", ls.book_prices(answer(NONE, [SPREADS, TOTALS])[0], ["draftkings"], "pinnacle") == {})

# NOTHING READS IT. The page of a row with any stamp is the page of the same row without.
edge_, card_ = shown(before, 1)
ok("the made-up card is a bet with an end, so there is an answer to move",
   card_["sides"]["home"]["bet"]["status"] == "BET" and card_["sides"]["home"]["bet"]["expires_at"] == "2031-01-15T10:17:40+00:00" and edge_["edges"], card_["sides"]["home"]["bet"])
ok("no board, average, answer or expiry moves with it, while the prices are good and after", all(
    shown(purchase(stamp)[0], minutes) == shown(before, minutes) for stamp in [MARKET, *TEXT.values(), *WRONG.values()] for minutes in (1, 14, 15, 240)))
ok("...nor which quotes count as fresh", all(
    {b: p["home"] for b, p in ls.fresh_prices(own[0], AT + datetime.timedelta(minutes=m)).items()} ==
    {b: p["home"] for b, p in ls.fresh_prices(before[0], AT + datetime.timedelta(minutes=m)).items()} for m in (0, 14, 15)))
mixed = copy.deepcopy(before)   # yesterday's row, from before the field, beside today's
for row in mixed:
    row["captured_at"] = "2031-01-14T10:03:00Z"
ok("old rows and new ones are read together, and the newest speaks for the game",
   ls.latest_snapshots(mixed + own)[("nba", "1")] is own[0] and shown(mixed + own, 1)[1] == shown(own, 1)[1] and shown(mixed, 1)[1]["market"]["books"] == 9)
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "line_prices.jsonl")
    ls.append(mixed, path)
    first = Path(path).read_bytes()
    ls.append(own, path)
    ok("a new row goes after the old ones, which stay as they were", Path(path).read_bytes().startswith(first) and ls.load(path) == mixed + own)
# A game gone from the page is asked for again if DraftKings had a price in range on it, and
# any NUMBER in its entry counts as one. So a number in the stamp must never be kept.
gone = made_up()
gone["insights"]["games"] = []


def asked_for(stamp):
    rows = ls.priced_rows(made_up(), "nba", [dict(e, bookmakers=[dict(b, markets=[quote(-900, 600, stamp)]) for b in e["bookmakers"]]) for e in answer(NONE)], 1, 400, AT, "2031-01-15", ls.settings(OWNER))
    return price_checks.eligible(gone, "nba", AT, "schedule", rows)


ok("a number in the stamp is not taken for a price", asked_for(-110) == asked_for(NONE) == asked_for(MARKET) and asked_for(NONE)[1][0] == "no_game", asked_for(-110))

print("line shop: {} checks pass".format(checks["pass"]) if not checks["fail"]
      else "line shop: {} PASS, {} FAIL".format(checks["pass"], checks["fail"]))
for f in failures:
    print("  FAIL " + f)
sys.exit(1 if checks["fail"] else 0)
