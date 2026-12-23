"""A real Sunday, checked as often as a test asks (test_price_checks, test_price_study).

The games, both sides' DraftKings prices and all ten books' answers are the real ones of
2026-12-20 (prediction_cards_fixture.json, the morning check). Final scores are the real
ones (decision_log_fixture.json). NOBODY EVER CHECKED PRICES AT NOON OR 6 PM, so a later
check has no recording: it is that morning's answer, stamped with the later time, and with
the prices a test names in `moves` changed. Everything else runs through the real code:
the paid answer is joined, stored, put on the board, judged and written down by the
modules that do it in production.

No request is made. `Feed` stands in for the provider and counts what it was asked."""

import copy
import datetime
import json
import os

import yaml

import decision_log
import line_shop
import nfl_winprob
import parlay_boost
import prediction_cards
import price_checks

HERE = os.path.dirname(os.path.abspath(__file__))
UTC = datetime.timezone.utc
with open(os.path.join(HERE, "prediction_cards_fixture.json"), encoding="utf-8") as fh:
    FX = json.load(fh)
with open(os.path.join(HERE, "decision_log_fixture.json"), encoding="utf-8") as fh:
    FINAL = json.load(fh)["results"]
# WHAT WOULD BE DEPLOYED, and beside it both positions of the switch, each SET HERE. The
# first version took the file as it was for OFF, so both suites failed the day the owner
# switched the checks on, and nothing had ever been tested with the file that way round.
with open(os.path.join(os.path.dirname(os.path.dirname(HERE)), "config.yaml"), encoding="utf-8") as fh:
    SHIPPED = yaml.safe_load(fh)
OFF, ON = copy.deepcopy(SHIPPED), copy.deepcopy(SHIPPED)
OFF["line_shop"]["extra_checks"]["active"], ON["line_shop"]["extra_checks"]["active"] = False, True
nfl_winprob.current_model = lambda path=None: FX["model"]
# OKC at ATL, 7 PM: DraftKings had OKC -112 and ATL -106 that morning, and nobody a bet.
GAME, OKC = "nba|401910154", "401910154"
# THE OTHER BOOKS MOVE FIRST: nine of them to OKC -150, DraftKings still at -112. Then it follows.
LAG = {OKC: {"others": (126, -150)}}
CAUGHT = {OKC: {"others": (126, -150), "draftkings": (126, -150)}}


def at(hour, minute=0, day=20):
    """That time in New York, December 2026."""
    return datetime.datetime(2026, 12, day, hour, minute, tzinfo=price_checks.EASTERN).astimezone(UTC)


def stamp(when):
    return when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _prices(snap, moves, when):
    out = copy.deepcopy(snap["prices"])
    for book, price in out.items():
        price["last_update"] = stamp(when - datetime.timedelta(seconds=40))
        move = moves.get(str(snap["game"]["id"])) or {}
        new = move.get(book) or (move.get("others") if book != "draftkings" else None)
        if new:
            price["home"], price["away"] = new
    return out


class Feed:
    """The provider: a balance, and the day's answer to a paid call."""

    def __init__(self, when, moves=None, left=430, fail=(), empty=()):
        self.when, self.moves, self.left, self.fail, self.empty = when, moves or {}, left, fail, empty
        self.asked, self.balances = [], 0

    def credits_left(self):
        self.balances += 1
        return self.left

    def odds(self, sport_key, books):
        self.asked.append(sport_key)
        sport = next(s for s, k in line_shop.SPORT_KEYS.items() if k == sport_key)
        if sport in self.fail:
            raise IOError("503 from the provider")
        if sport in self.empty:
            return [], 0, self.left
        self.left -= 1
        events = []
        for snap in FX["morning"]["snapshots"]:
            if snap["sport"] == sport:
                e = snap["event"]
                events.append(dict(e, bookmakers=[{"key": b, "title": p["title"], "last_update": p["last_update"], "markets": [{"key": "h2h", "outcomes": [
                    {"name": e["home_team"], "price": p["home"]}, {"name": e["away_team"], "price": p["away"]}]}]} for b, p in _prices(snap, self.moves, self.when).items()]))
        return events, 1, self.left


def board(when, moves=None):
    """output/data.json as a build at `when` would write it, before any paid price."""
    src, moves = copy.deepcopy(FX["morning"]), moves or {}
    for game in src["games"]:
        game["factors"] = prediction_cards.factors(dict(src["entities"][str(game["id"])], caution_notes=game.get("caution_notes")), ON)
        game["odds"]["captured_at"] = stamp(when - datetime.timedelta(seconds=20))
        new = (moves.get(str(game["id"])) or {}).get("draftkings")
        if new:
            game["odds"]["home_ml"], game["odds"]["away_ml"] = new
    legs = [l for l in src["legs"] if line_shop._instant(l["start_utc"]) > when]
    for leg in legs:
        leg.pop("shop", None)
        leg["price_captured_at"] = stamp(when - datetime.timedelta(seconds=20))
        new = (moves.get(str(leg["id"])) or {}).get("draftkings")
        if new:
            leg["american"] = new[0 if leg["at_home"] else 1]
            leg["decimal"] = parlay_boost.american_to_decimal(leg["american"])
    return {"generated_at": stamp(when), "insights": {"games": src["games"], "games_failed": [], "bets": {"legs": legs}}}


def page(when, morning, extra, study, config=ON, moves=None):
    """The published page of a build at `when`."""
    data, rows = board(when, moves), morning + extra
    line_shop.attach(data["insights"]["bets"], rows, config, when)
    data["insights"]["price_checks"] = price_checks.page_block(config, when, morning, extra, study)
    data["insights"]["picks"] = prediction_cards.build(data, rows, FX["ledger"], config, when)
    return data


class Day:
    """Checks made and pages read, one after another."""

    def __init__(self, study, config=ON):
        self.study, self.config = study, config
        self.morning, self.extra, self.decisions, self.notes = [], [], [], []

    def check(self, when, moves=None, trigger="schedule", record=True, espn=None, **feed):
        """One check, its page up two minutes later, read by the recorder a minute after.
        `espn`: the moves ESPN's copy of DraftKings shows, when it is not the same."""
        shown = moves if espn is None else espn
        client, data = Feed(when, moves, **feed), board(when, shown)
        if when.astimezone(price_checks.EASTERN).hour < 12 and trigger == "schedule":
            new, notes = line_shop.capture(data, self.morning, client, self.config, when)
            self.morning += new
        else:
            window, why = price_checks.due(trigger, when, self.config, self.extra, self.study, self.morning)
            if not window:
                self.notes = [why]
                return client
            new, notes, errors = price_checks.check(data, trigger, window, client, self.config, when, self.morning, self.extra, self.study)
            self.extra += new
        self.notes = notes
        self.data = page(when + datetime.timedelta(minutes=1), self.morning, self.extra, self.study, self.config, shown)
        if record:
            self.read(when + datetime.timedelta(minutes=3), when + datetime.timedelta(minutes=2))
        return client

    def read(self, seen, published):
        self.decisions += decision_log.capture(self.data, self.decisions, seen, stamp(published), paid=self.morning + self.extra)[0]

    def settle(self, day=21):
        table = {k: tuple(v) for k, v in FINAL.items() if v}
        self.decisions += decision_log.settle(self.decisions, lambda sport, slate, gid: table.get("{}|{}".format(sport, gid)), at(9, day=day))

    def game(self, key=GAME):
        return next(g for g in decision_log.games(self.decisions) if g["key"] == key)


def begun(first="2026-12-20", last="2027-01-18"):
    """A study under way, without the registration's own checks (test_price_study has those)."""
    return [{"type": "registration", "id": "price-checks"}, {"type": "begin", "from": first, "to": last}]
