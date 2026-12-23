"""Regression tests for the later price checks (price_checks.py) and the recorder's
reading of them.

Run: python3 -m tools.verify.test_price_checks   (from the repo root)

WHY THIS IS PINNED. A mistake here spends the owner's credits, or loses a bet nobody can
get back, while every run stays green:

  1. OFF MEANS OFF, and on means only at noon and 6 PM Eastern, summer and winter, and
     only while the registered study runs.
  2. A CREDIT IS SPENT ONLY WHERE A BET COULD COME OF IT.
  3. THE RESERVE, THEN THE MORNINGS, THEN THE SCHEDULE, THEN THE OWNER'S BUTTON.
  4. NOBODY BUYS THE SAME PRICES TWICE, and what one sport's failure cost is not lost.
  5. THE MORNING'S FILE IS NOT TOUCHED: the forward test reads it from `main`.
  6. THE KEY NEVER REACHES THE PAGE, and only the owner can press the button.
  7. EVERY CHECK THAT REACHES THE PAGE IS READ BY THE RECORDER, a BET between two
     NO BETs is kept and counted once, and a check whose page was lost is said to be.
  8. HOW LONG A PRICE LASTED is measured free, and ends when it is worse: an unchanged one
     is not, at any whole price from -250 to +100, and one nobody could read is unknown.
  9. A CHECK IS ON RECORD WHOLE OR NOT AT ALL: every game it paid for, both sides, on the
     page that went up after it.
 10. NOTHING THAT DID NOT ARRIVE IS READ AS AN ANSWER: a league that failed to load, a
     provider that refused, a feed that left games out.

The day is the real Sunday of 2026-12-20 (tools/verify/price_day.py, which says what is
recorded and what is changed). No request is made and nothing under data/ is read.

SABOTAGE: see tools/verify/README.md, "The later price checks".
"""

import contextlib
import copy
import datetime
import glob
import io
import json
import os
import re
import tempfile

import yaml

import decision_log as dl
import line_shop
import parlay_boost
import price_checks as pc
import workflow_clock
from tools.verify.price_day import CAUGHT, GAME, LAG, OFF, OKC, ON, SHIPPED, UTC, Day, Feed, at, begun, board, page, stamp

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
_passed, _failed = 0, []


def ok(name, cond, detail=""):
    global _passed
    if cond:
        _passed += 1
        print("ok   " + name)
    else:
        _failed.append(name)
        print("FAIL " + name + (" -- {}".format(detail) if detail != "" else ""))


def text(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as fh:
        return fh.read()


def workflow(name):
    return yaml.safe_load(text(".github", "workflows", name))


STUDY = begun()
Y2027 = begun("2027-06-01", "2027-06-30")
DAY = datetime.timedelta(days=1)

# ------------------------------------------------------------ 1. when one is due
# Whatever the file says today: which way it is set is the owner's, and is no failure.
ok("the file that would be deployed has the two windows and a switch that is on or off", pc.settings(SHIPPED)["windows"] == {"noon": 12, "evening": 18}
   and SHIPPED["line_shop"]["extra_checks"]["active"] in (True, False) and pc.settings(SHIPPED) in (pc.settings(ON), pc.settings(OFF)))
ok("  the switch changes nothing else in it", {k: v for k, v in ON["line_shop"].items() if k != "extra_checks"} == {k: v for k, v in OFF["line_shop"].items() if k != "extra_checks"}
   and (pc.settings(ON)["active"], pc.settings(OFF)["active"]) == (True, False))
ok("  off, neither a scheduled check nor the owner's is due", all("switched off" in pc.due(t, at(12, 3), OFF, [], STUDY)[1] for t in ("schedule", "manual")))
ok("  only the word true switches them on", not pc.settings({"line_shop": {"extra_checks": {"active": "yes"}}})["active"] and not pc.settings({})["active"])
ok("on, and with no registered study, nothing is bought", "not registered" in pc.due("schedule", at(12, 3), ON, [], [])[1])
ok("  nor before its first day", "begins on 2026-12-20" in pc.due("schedule", at(12, 3, day=19), ON, [], STUDY)[1])
# THE OWNER'S BUTTON ENDS WITH IT (his decision, 2026-12-23). It went on buying until the
# switch was turned off.
ok("  EVERY CHECK STOPS BY ITSELF AFTER ITS LAST DAY, the owner's too", all(pc.due(t, when, ON, [], STUDY)[0] is None and "ended on 2027-01-18" in pc.due(t, when, ON, [], STUDY)[1]
   for t, when in (("schedule", at(12, 3) + 30 * DAY), ("manual", at(15) + 30 * DAY), ("manual", at(0, 1) + 30 * DAY), ("manual", at(15) + 400 * DAY))))
ok("    and works on the last of them, to midnight Eastern", pc.due("manual", at(23, 59) + 29 * DAY, ON, [], STUDY) == ("manual", None) and pc.due("schedule", at(12, 3) + 29 * DAY, ON, [], STUDY) == ("noon", None))
ok("a window opens on the hour and closes an hour later",
   [pc.window_now(at(*t), ON) for t in ((11, 59), (12, 0), (12, 59), (13, 0), (17, 59), (18, 0), (18, 59), (19, 0), (5, 0))]
   == [None, "noon", "noon", None, None, "evening", "evening", None, None])

CRONS = [e["cron"] for e in workflow("check-prices.yml")[True]["schedule"]]


def opened(day, config=ON):
    """What each cron line finds open on that UTC date, run three minutes late."""
    found = []
    for line in CRONS:
        cron = workflow_clock.Cron(line)
        for minute in range(1440):
            t = day + datetime.timedelta(minutes=minute)
            if cron.matches(t):
                found.append(pc.window_now(t + datetime.timedelta(minutes=3), config))
    return sorted(f for f in found if f)


ok("the cron lines open each window once a day, in winter and in summer",
   all(opened(datetime.datetime(*d, tzinfo=UTC)) == ["evening", "noon"] for d in ((2026, 12, 23), (2027, 6, 15), (2027, 3, 13), (2027, 3, 14), (2027, 11, 7), (2027, 11, 8))), CRONS)
ok("the clock drives the scheduled file, and never the owner's button, the shared job or the follower",
   "check-prices.yml" in workflow_clock.driven_workflows() and not {"check-prices-now.yml", "price-check.yml", "follow-bets.yml"} & set(workflow_clock.driven_workflows()))
slot = datetime.datetime(2026, 12, 23, 17, tzinfo=UTC)
ran = {"created_at": "2026-12-23T17:01:00Z", "conclusion": "skipped"}
ok("a run that skipped itself (a person started the scheduled file) does not stand for the noon check",
   workflow_clock.owed([workflow_clock.Cron("0 17 * * *")], [ran], slot + datetime.timedelta(minutes=5)) == slot
   and workflow_clock.owed([workflow_clock.Cron("0 17 * * *")], [dict(ran, conclusion="success")], slot + datetime.timedelta(minutes=5)) is None)

# ---------------------------------------------- 2. only where a bet could come of it
noon, evening = at(12, 3), at(18, 3)
D = board(noon)
ok("a sport with a game still to start today is bought", pc.eligible(D, "nba", noon, "schedule")[0] and pc.eligible(D, "nfl", noon, "schedule")[0])
ok("  one whose next game is another day is not", pc.eligible(D, "cfb", noon, "schedule") == ({}, ("no_game", "no game left today")))



def bare(sport, *ids, failed=(), when=noon):
    """A noon board without a league, or without these of its games."""
    data = board(when)
    i = data["insights"]
    i["games"], i["bets"]["legs"], i["games_failed"] = [[r for r in rows if r["sport"] != sport or ids and str(r["id"]) not in ids] for rows in (i["games"], i["bets"]["legs"])] + [list(failed)]
    return data


day = Day(STUDY)
day.check(at(5, 5))
ok("A LEAGUE THAT DID NOT LOAD IS NOT A LEAGUE WITH NO GAME: the build says so", pc.eligible(bare("nba", failed=["nba"]), "nba", noon, "schedule")[1][0] == "not_loaded" and pc.eligible(bare("nba", failed=["nba"]), "nfl", noon, "schedule")[0])
ok("  ...or the 5 AM check does: it priced a game for tonight that the list no longer has", pc.eligible(bare("nba"), "nba", noon, "schedule", day.morning)[1][0] == "not_loaded" and OKC in pc.eligible(bare("nba"), "nba", noon, "schedule", day.morning)[1][1]
   and pc.eligible(bare("nba"), "nba", noon, "schedule", day.morning)[0] == {})
ok("  a day off that nothing contradicts is a day off", pc.eligible(bare("nba"), "nba", noon, "schedule")[1][0] == "no_game" and pc.eligible(bare("cfb"), "cfb", noon, "schedule", day.morning)[1][0] == "no_game"
   and pc.eligible(bare("nba", when=at(20)), "nba", at(20), "schedule", day.morning)[1][0] == "no_game")
ok("  one game gone from a league that is there is asked for with the rest, so the check is short by it", set(pc.eligible(bare("nfl", "2026_15_CIN_CAR"), "nfl", noon, "schedule", day.morning)[0]) == {"2026_15_ATL_WAS", "2026_15_CIN_CAR", "2026_15_CLE_NYG"})
day.data = bare("nba", failed=["nba"])
rows, notes, errors = pc.check(day.data, "schedule", "noon", Feed(noon), ON, noon, day.morning, day.extra, STUDY)
ok("  the check buys the league that is there, is red for the other, and still owes it", {r["sport"] for r in rows if r.get("credits_used")} == {"nfl"} and errors == ["NBA: its games did not load, so nobody knows what there was to check"]
   and [r["code"] for r in rows if r["type"] == "run" and r["sport"] == "nba"] == ["not_loaded"] and ("noon", "nba") not in pc._done(rows, noon.date()) and ("noon", "nfl") in pc._done(rows, noon.date()), (errors, notes))


def bowl(when):
    """College's next game is Monday 2:30 PM at -500. Its price is put in range here."""
    data = board(when)
    for leg in data["insights"]["bets"]["legs"]:
        if leg["sport"] == "cfb":
            leg["american"] = -180 if leg["at_home"] else 150
    return pc.eligible(data, "cfb", when, "manual")


ok("  asked for by the owner, any time in the next 24 hours will do, and no later",
   bowl(at(20)) == ({"401874408": "2026-12-21T19:30:00Z"}, None) and bowl(at(14)) == ({}, ("no_game", "no game left in the next 24 hours")))
near = board(at(18, 51))
ok("  a game about to start is too late to act on: ten minutes", OKC in pc.eligible(board(at(18, 49)), "nba", at(18, 49), "schedule")[0] and pc.eligible(near, "nba", at(18, 51), "schedule")[0] == {})
ok("  every game a bet could come of is named with its start, for the recorder to look for", pc.eligible(D, "nba", noon, "schedule")[0] == {OKC: "2026-12-21T00:00:00Z"} and sorted(pc.eligible(D, "nfl", noon, "schedule")[0])
   == ["2026_15_ATL_WAS", "2026_15_CIN_CAR", "2026_15_CLE_NYG"], pc.eligible(D, "nba", noon, "schedule"))


def changed(edit):
    data = board(noon)
    for leg in data["insights"]["bets"]["legs"]:
        if leg["sport"] == "nba":
            edit(leg)
    return pc.eligible(data, "nba", noon, "schedule")


ok("  with every price outside -250 to +100 there is no bet to find", changed(lambda l: l.update(american=-400 if l["at_home"] else 320))[1] == ("out_of_range", "no price from -250 to +100, so no bet could come of it"))
ok("  AND WITH NO CURRENT DRAFTKINGS PRICE WE DO NOT KNOW, which is another answer", changed(lambda l: l.update(price_captured_at=stamp(noon - datetime.timedelta(minutes=16))))[1] == ("no_price", "no current DraftKings price on its games")
   and changed(lambda l: l.update(american=-400, price_captured_at=stamp(noon - datetime.timedelta(minutes=16))))[1][0] == "no_price")
day = Day(STUDY)
day.check(at(5, 5))
got = day.check(noon)
ok("noon buys the two leagues with a game left and passes over college, soonest game first", got.asked == ["americanfootball_nfl", "basketball_nba"], got.asked)
ok("  and says why on the record", [(r["sport"], r["code"], r["skipped"], r["credits_used"]) for r in day.extra if r.get("skipped")] == [("cfb", "no_game", "no game left today", 0)])
empty = Day(STUDY)
none = empty.check(at(18, 3, day=22))
ok("with nothing left to buy even the balance is not asked for", none.asked == [] and none.balances == 0, none.balances)

# --------------------------------------------------------------------- 3. the credits
first = datetime.datetime(2027, 1, 1, 10, 30, tzinfo=UTC)      # 5:30 AM, nothing bought yet
JAN = begun("2027-01-01", "2027-01-30")
money = pc.budget(500, first, ON, [], [], JAN)
ok("on the 1st: 31 mornings and 30 days of two later checks, three sports each, are set aside before the owner's",
   money == {"left": 500, "reserve": 150, "mornings": 93, "scheduled": 93 + 180, "through": "2027-01-31", "spare": 500 - 150 - 273}, money)
ok("  switched off, only the mornings are", pc.budget(500, first, OFF, [], [], JAN)["scheduled"] == 93)
half = pc.budget(300, datetime.datetime(2027, 1, 16, 20, tzinfo=UTC), ON, [{"type": "run", "sport": s, "capture_date": "2027-01-16"} for s in ("nba", "nfl", "cfb")], [], JAN)
ok("  it is worked out again each time: at 3 PM on the 16th this morning and noon are gone and 6 PM is not",
   half["mornings"] == 45 and half["scheduled"] == 45 + 3 + 14 * 6, half)
late = pc.budget(300, datetime.datetime(2027, 1, 30, 20, tzinfo=UTC), ON, [], [], begun("2027-01-10", "2027-02-08"))
last_day = pc.budget(500, datetime.datetime(2027, 1, 31, 20, tzinfo=UTC), ON, [], [], begun("2027-01-10", "2027-02-08"))
ok("  the credits come back on the 1st (the provider's FAQ), at an hour it does not give. Until the 30th nothing past the 31st is counted",
   (late["through"], late["mornings"], late["scheduled"]) == ("2027-01-31", 6, 6 + 3 + 6), late)
ok("  ON THE 31st THEY MAY BE BACK ALREADY, so a tap then leaves all of the next month's checks",
   (last_day["through"], last_day["mornings"], last_day["scheduled"]) == ("2027-02-28", 3, 3 + 84 + 3 + 8 * 6), last_day)
ok("  an evening already recorded is not counted twice", pc.budget(300, at(18, 30), ON, [], [], STUDY)["scheduled"] - pc.budget(300, at(18, 30), ON, [], [
    {"type": "run", "trigger": "schedule", "window": "evening", "sport": s, "capture_date": "2026-12-20"} for s in ("nba", "nfl", "cfb")], STUDY)["scheduled"] == 3)
cost = pc.budget(0, at(11), ON, [], [], STUDY)["scheduled"]


def ask(left, when=None, **feed):
    client = Feed(when or at(11), left=left, **feed)
    return client, pc.check(board(when or at(11)), "manual", "manual", client, ON, when or at(11), [], [], STUDY)


client, (rows, notes, errors) = ask(150 + cost + 1)
ok("the owner's check is refused whole when it would eat into a scheduled one, and says the numbers",
   client.asked == [] and rows == [] and "{} promised to scheduled checks".format(cost) in notes[-1] and "leave 1, and this check needs 2" in notes[-1] and not errors, notes)
client, (rows, notes, errors) = ask(150 + cost + 2)
ok("  and made when exactly enough is spare", len(client.asked) == 2 and sum(r.get("credits_used") or 0 for r in rows) == 2, notes)
mornings = pc.budget(0, noon, ON, [], [], STUDY)["mornings"]


def scheduled(left, **feed):
    client = Feed(noon, left=left, **feed)
    return client, pc.check(board(noon), "schedule", "noon", client, ON, noon, [], [], STUDY)


client, (rows, notes, _) = scheduled(150 + mornings + 1)
ok("a scheduled check gives way to the mornings still to come: one credit free buys one sport, the soonest",
   client.asked == ["americanfootball_nfl"] and "promised to the mornings" in next(r["skipped"] for r in rows if r["sport"] == "nba"), notes)
client, (rows, notes, _) = scheduled(150)
ok("  at the reserve nothing is bought", client.asked == [])
client, (rows, notes, errors) = scheduled(None)
ok("  a balance that cannot be read buys nothing, is an error, and is written down as the provider's failure",
   client.asked == [] and errors and {(r["sport"], r["code"], bool(r.get("failed"))) for r in rows} == {("nba", "provider", True), ("nfl", "provider", True), ("cfb", "no_game", False)}, rows)


class Down(Feed):
    def credits_left(self):
        raise IOError("502 from the provider")


client = Down(noon)
rows, notes, errors = pc.check(board(noon), "schedule", "noon", client, ON, noon, [], [], STUDY)
ok("  nor does a provider that does not answer, and why college was passed over is still kept",
   client.asked == [] and errors == ["the balance could not be read"] and [r["sport"] for r in rows if r.get("skipped")] == ["cfb"] and any("502" in n for n in notes), (rows, notes, errors))
ok("  which leaves the window owed to those two leagues, and to them alone", pc._done(rows, "2026-12-20") == {("noon", "cfb")})
low = copy.deepcopy(ON)
low["line_shop"]["reserve_credits"] = 429
client = Feed(noon, left=430)
pc.check(board(noon), "schedule", "noon", client, low, noon, [{"type": "run", "sport": s, "capture_date": str(pc._day(noon) + n * DAY)} for s in ("nba", "nfl", "cfb") for n in range(40)], [], STUDY)
ok("  and one that reaches the reserve halfway stops there", client.asked == ["americanfootball_nfl"], client.asked)


class Shared(Feed):
    """The same key used elsewhere at the same minute: the balance falls to 150 by itself."""

    def odds(self, sport_key, books):
        events, used, _ = super().odds(sport_key, books)
        return events, used, 150


client = Shared(noon)
pc.check(board(noon), "schedule", "noon", client, ON, noon, [], [], STUDY)
ok("  by the provider's own count, not by ours", client.asked == ["americanfootball_nfl"], client.asked)
ok("the balance is read before every purchase, never assumed", Feed(noon).balances == 0 and ask(430)[0].balances == 1)


# THE MONTH, PLAYED THROUGH, by arithmetic of its own. The worst case on every line: all
# three leagues have a game at every check of every day, and the owner taps whenever told.
class Account:
    """The provider's side: 500 on the 1st, one off for each call."""

    def __init__(self, left):
        self.left, self.calls = left, 0

    def credits_left(self):
        return self.left

    def odds(self, sport_key, books):
        self.left, self.calls = self.left - 1, self.calls + 1
        return [], 1, self.left


def busy(when):
    """A game of each league at 11:45 tonight, DraftKings' price just read."""
    start = stamp(pc._at(pc._day(when), 23) + datetime.timedelta(minutes=45))
    return {"insights": {"games": [{"sport": s, "id": s, "start_utc": start, "home": {"abbr": "H"}, "away": {"abbr": "A"}} for s in ("nba", "nfl", "cfb")],
                         "bets": {"legs": [{"sport": s, "id": s, "side": "H", "at_home": True, "american": -120, "start_utc": start, "price_captured_at": stamp(when)} for s in ("nba", "nfl", "cfb")]}}}


def played(first, last, left, minutes, study, reset=0):
    """Every day from `first` to `last` in New York, a tap every `minutes`, the credits back
    at `reset` UTC on the 1st: {lowest balance; mornings and scheduled checks not bought in
    full; later prices bought; what taps took from each month's credits}."""
    account, morning, extra, months = Account(left), [], [], [0]
    out = {"low": left, "mornings short": 0, "later short": 0, "later": 0, "taps": months}
    when, end, fresh = pc._at(first, 0).astimezone(UTC), pc._at(last + DAY, 0), {first.replace(day=1)}
    while when < end:
        if when.hour >= reset and when.date().replace(day=1) not in fresh:
            fresh.add(when.date().replace(day=1))
            account.left = 500
            months.append(0)
        local, had = when.astimezone(pc.EASTERN), account.calls
        if (when.hour, when.minute) == (10, 5):
            morning += line_shop.capture(busy(when), morning, account, ON, when)[0]
            out["mornings short"] += account.calls - had != 3
        for trigger in (["schedule"] if local.minute == 5 else []) + (["manual"] if minutes and (local.hour * 60 + local.minute) % minutes == 0 else []):
            window, had = pc.due(trigger, when, ON, extra, study, morning)[0], account.calls
            if window:
                extra += pc.check(busy(when), trigger, window, account, ON, when, morning, extra, study)[0]
            if window and trigger == "manual":
                months[-1] += account.calls - had
            elif window:
                out["later short"] += account.calls - had != 3
                out["later"] += account.calls - had
        out["low"], when = min(out["low"], account.left), when + datetime.timedelta(minutes=5)
    return out


JANUARY = (datetime.date(2027, 1, 1), datetime.date(2027, 1, 30))
got = played(*JANUARY, 500, 45, JAN)
ok("A TAP EVERY 45 MINUTES FOR A MONTH gets the 77 that are spare and no more: every morning and all 180 later prices are bought, and the balance never goes under 150",
   got == {"low": 155, "mornings short": 0, "later short": 0, "later": 180, "taps": [75]}, got)
got = played(*JANUARY, 330, 45, JAN)
ok("  too little to go round: the reserve holds, every morning is bought, and it is the later checks and the taps that go without",
   got["low"] >= 150 and got["mornings short"] == 0 and got["later short"] > 0 and got["taps"] == [0], got)
NEW_YEAR = (datetime.date(2026, 12, 23), datetime.date(2027, 1, 23), 432, 45, begun("2026-12-24", "2027-01-22"))
got = played(*NEW_YEAR)
ok("  begun on December 24 with 432 left and tapped all the way, the credits back at midnight UTC: nothing scheduled is missed in either month",
   got["low"] >= 150 and (got["mornings short"], got["later short"], got["later"]) == (0, 0, 180) and sum(got["taps"]) > 100, got)
got = played(*NEW_YEAR, 17)
ok("  back only at noon on the 1st, with every spare credit gone: that one morning goes without, the reserve is untouched, and no later check is missed",
   got["low"] == 150 and (got["mornings short"], got["later short"], got["later"]) == (1, 0, 180), got)

# ----------------------------------------------------------- 4. never twice, never lost
again = day.check(at(12, 40))
ok("noon again, forty minutes later: nothing is asked for", again.asked == [] and again.balances == 0 and "has been made" in day.notes[0], day.notes)
tap = Day(STUDY)
tap.check(at(10, 0), trigger="manual")
two = tap.check(at(10, 4), trigger="manual")
ok("a second tap within a quarter of an hour buys nothing", two.asked == [] and "4 minutes ago and are still good" in " ".join(tap.notes), tap.notes)
ok("  and leaves no row, so taps alone never fill the record", len([r for r in tap.extra if r["type"] == "run"]) == 2)
ok("  after it, one does", tap.check(at(10, 16), trigger="manual").asked != [])
MORN = [{"type": "run", "sport": s, "capture_date": "2026-12-20"} for s in ("nba", "nfl", "cfb")]
NOON = [{"type": "run", "trigger": "schedule", "window": "noon", "sport": s, "capture_date": "2026-12-20"} for s in ("nba", "nfl", "cfb")]


def taps(*times, rows=(), morning=MORN, config=ON, study=STUDY):
    return [bool(pc.due("manual", at(*t), config, list(rows), study, morning)[0]) for t in times]


ok("THE SCHEDULED CHECK COMES FIRST: from 20 minutes before it a tap buys nothing, until it is in or its hour is over",
   taps((11, 39), (11, 40), (11, 54), (12, 3), (12, 59), (13, 0), (17, 39), (17, 40), (18, 59), (19, 0)) == [True, False, False, False, False, True, True, False, False, True])
ok("  once every league has its answer for noon, a tap is a tap again", taps((12, 6), rows=NOON) == [True] and taps((12, 6), rows=NOON[:2]) == [False])
ok("  a league whose call failed has not had its answer", taps((12, 6), rows=NOON[:2] + [dict(NOON[2], failed="503")]) == [False])
ok("  the same before 5 AM, by the hour the morning job runs at", taps((4, 39), (4, 40), (5, 30), (5, 59), (6, 0), morning=[]) == [True, False, False, False, True] and taps((5, 30), morning=MORN[:1]) == [True])
ok("    which is 6 AM in summer", [bool(pc.due("manual", datetime.datetime(2027, 6, 15, *t, tzinfo=UTC), ON, [], Y2027, [])[0]) for t in ((9, 39), (9, 41), (10, 30), (11, 0))] == [True, False, False, True])
why = pc.due("manual", at(11, 54), ON, [], STUDY, MORN)[1]
ok("  and the owner is told which check, and when to try again", "the noon check comes first" in why and "after 1 PM Eastern" in why, why)
for name, before, after in (("morning", at(4, 54, day=21), at(5, 1, day=21)), ("noon", at(11, 54), at(12, 1)), ("evening", at(17, 54), at(18, 1))):
    twice = Day(STUDY)
    twice.check(at(5, 5))
    if name == "evening":
        twice.check(noon)
    one, two = twice.check(before, trigger="manual"), twice.check(after)
    ok("  {}: seven minutes apart, the leagues are bought once, by the schedule".format(name), one.asked == [] and one.balances == 0 and len(two.asked) == len(set(two.asked)) >= 1, (one.asked, two.asked))
part = Day(STUDY)
part.check(at(5, 5))
client = Feed(noon, fail=("nfl",))
rows0, notes, errors = pc.check(board(noon), "schedule", "noon", client, ON, noon, part.morning, [], STUDY)
ok("one league's failure keeps the other's prices and is an error", errors == ["NFL: OSError: 503 from the provider"] and {r["sport"] for r in rows0 if r["type"] == "snapshot"} == {"nba"}, errors)
ok("  it was tried four times, and the balance read after each: nothing had been charged", client.asked.count("americanfootball_nfl") == 4 and [(r["code"], r["credits_used"]) for r in rows0 if r.get("failed")] == [("provider", 0)], client.asked)


class Flaky(Feed):
    """Fails as many times as it is told, then answers. `charge`: the failed call was
    charged for. `status`: the provider refused it with that code."""

    def __init__(self, when, times, charge=False, status=None, **kw):
        super().__init__(when, **kw)
        self.times, self.charge, self.status = times, charge, status

    def odds(self, sport_key, books):
        if self.times:
            self.times -= 1
            self.asked.append(sport_key)
            self.left -= self.charge
            exc = IOError("no answer")
            if self.status:
                exc.response = type("R", (), {"status_code": self.status})()
            raise exc
        return super().odds(sport_key, books)


def flaky(times, **kw):
    waits, client = [], Flaky(noon, times, **kw)
    rows, _, errors = pc.check(board(noon), "schedule", "noon", client, ON, noon, [], [], STUDY, sleep=waits.append)
    return client, rows, errors, waits


client, rows, errors, waits = flaky(2)
ok("A CALL THAT FAILS IS MADE AGAIN, and one that then answers is no failure", errors == [] and waits == [15, 60] and sum(r.get("credits_used") or 0 for r in rows) == 2 and not any(r.get("failed") for r in rows), (errors, waits))
client, rows, errors, waits = flaky(1, charge=True)
ok("  one that was charged for is not: a credit is never spent twice on one check", client.asked == ["americanfootball_nfl", "basketball_nba"] and waits == [] and [(r["sport"], r["credits_used"]) for r in rows if r.get("failed")] == [("nfl", 1)], (client.asked, waits))
client, rows, errors, waits = flaky(1, status=401)
ok("  nor one the provider refused", client.asked == ["americanfootball_nfl", "basketball_nba"] and waits == [], (client.asked, waits))
ok("    but too many at once, or its own fault, is", flaky(1, status=429)[2] == [] and flaky(1, status=502)[2] == [])
ok("  and that league is still owed: a second run in the window buys it alone",
   pc.due("schedule", at(12, 20), ON, rows0, STUDY)[0] == "noon" and (lambda c: (pc.check(board(at(12, 20)), "schedule", "noon", c, ON, at(12, 20), part.morning, rows0, STUDY), c.asked)[1])(Feed(at(12, 20))) == ["americanfootball_nfl"])


# THE NEXT JOB, FIVE MINUTES LATER, WITH ONLY WHAT THIS ONE SAVED (the second outside
# review, 2026-12-23). A charged failure at 12:03 was bought again at 12:08.
class Lost(Feed):
    """One league's calls break off. Each costs `costs`, and after the first the balance
    cannot be read either while `silent`. `answer`: what comes instead of a failure."""

    def __init__(self, when, sport="nfl", costs=0, silent=False, answer="none", **kw):
        super().__init__(when, **kw)
        self.key, self.costs, self.silent, self.answer, self.broke = line_shop.SPORT_KEYS[sport], costs, silent, answer, False

    def credits_left(self):
        if self.broke and self.silent:
            raise IOError("the balance is down too")
        return super().credits_left()

    def odds(self, sport_key, books):
        if sport_key != self.key:
            return super().odds(sport_key, books)
        if self.answer != "none":
            real = super().odds(sport_key, books)
            return (self.answer(real[0]) if callable(self.answer) else self.answer,) + real[1:]
        self.asked.append(sport_key)
        self.broke, self.left = True, self.left - self.costs
        raise IOError("503 from the provider")


def run_at(when, client, rows_, trigger="schedule", window="noon"):
    new_, notes_, errors_ = pc.check(board(when), trigger, window, client, ON, when, part.morning, rows_, STUDY)
    return json.loads(json.dumps(new_)), notes_, errors_


def again_at(when, left, rows_, trigger="schedule", window="noon"):
    """What a second job asks for and says. `due` decides whether there is one at all."""
    client = Feed(when, left=left)
    if not pc.due(trigger, when, ON, rows_, STUDY, part.morning)[0]:
        return [], []
    return client.asked, run_at(when, client, rows_, trigger, window)[1]


def nfl_run(rows_):
    return [(r.get("charge"), r["credits_used"]) for r in rows_ if r["type"] == "run" and r["sport"] == "nfl"]


NFL = line_shop.SPORT_KEYS["nfl"]
rows_, _, errors = run_at(noon, Lost(noon, costs=1), [])
ok("CHARGED FOR A FAILED CALL AT 12:03, THE 12:08 JOB DOES NOT BUY THAT LEAGUE AGAIN, and what the first bought is kept", nfl_run(rows_) == [("charged", 1)] and again_at(at(12, 8), 428, rows_)[0] == [] and {r["sport"] for r in rows_ if r["type"] == "snapshot"} == {"nba"} and len(errors) == 1, (nfl_run(rows_), errors))
ok("  its window is over and the next one's is not: 6 PM asks as usual", NFL not in again_at(at(12, 50), 428, rows_)[0] and ("noon", "nfl") in pc._done(rows_, "2026-12-20") and ("evening", "nfl") not in pc._done(rows_, "2026-12-20"))
rows_, _, _ = run_at(noon, Lost(noon), [])
ok("  one that cost nothing is still owed, and is bought by the next job alone", nfl_run(rows_) == [("free", 0)] and again_at(at(12, 8), 429, rows_)[0] == [NFL], again_at(at(12, 8), 429, rows_))
rows_, _, _ = run_at(noon, Lost(noon, costs=1, silent=True), [])
ok("  ONE NOBODY COULD TELL OF COUNTS AS A CREDIT, and the next balance says which it was: charged", nfl_run(rows_) == [("unknown", 1)] and again_at(at(12, 8), 428 - 1, rows_)[0] == [] and "NFL: not bought again" in " ".join(again_at(at(12, 8), 427, rows_)[1]), again_at(at(12, 8), 427, rows_))
rows_, _, _ = run_at(noon, Lost(noon, silent=True), [])
ok("    or free; and when the credits have come back since, nobody can say and it is not bought", again_at(at(12, 8), next(r["balance"] for r in rows_ if r.get("failed")) - 1, rows_)[0] == [NFL] and again_at(at(12, 8), 500, rows_)[0] == [], [r for r in rows_ if r.get("failed")])
taps_ = {}
for name, kw in (("charged", {"costs": 1}), ("unknown", {"costs": 1, "silent": True})):
    rows_, _, _ = run_at(at(10), Lost(at(10), **kw), [], "manual", "manual")
    taps_[name] = [again_at(at(10, m), 428, rows_, "manual", "manual")[0] for m in (5, 16)]
ok("  THE OWNER'S BUTTON is held for the same quarter of an hour after a charged failure as after prices, and no longer", all(NFL not in soon and NFL in later_ for soon, later_ in taps_.values()), taps_)


# TWO CALLS LOST IN ONE JOB (the third outside review, 2026-12-23): the first for nothing,
# with the balance down after it; the second charged. The 429 allowed for after the first
# was the 429 the provider gave after the second, so the second was free, and was bought
# again twice over: by its own retries, and by the next job.
class TwoLost(Feed):
    def __init__(self, when):
        super().__init__(when)
        self.order = []

    def credits_left(self):
        if len(self.order) == 1:
            raise IOError("the balance is down")
        return super().credits_left()

    def odds(self, sport_key, books):
        self.asked.append(sport_key)
        self.order += [sport_key] * (sport_key not in self.order)
        self.left -= self.order.index(sport_key)
        raise IOError("503 from the provider")


for trigger, window, when in (("schedule", "noon", noon), ("manual", "manual", at(10))):
    client = TwoLost(when)
    rows_, _, _ = run_at(when, client, [], trigger, window)
    second_ = again_at(when + datetime.timedelta(minutes=5), client.left, rows_, trigger, window)[0]
    ok("A CHARGED CALL AFTER ONE NOBODY COULD TELL OF IS PAID FOR ONCE ({})".format(trigger), client.asked.count(client.order[1]) == 1 and client.left == 429 and len(client.order) == 2 and client.order[1] not in second_, (client.asked, client.left, second_, rows_))


class Unsaid(Feed):
    """The provider leaves out what each answer cost, and gives the balance as always."""

    def odds(self, sport_key, books):
        events, _, left = super().odds(sport_key, books)
        return events, None, left


# THE CLOCK IS ASKED BEFORE EVERY PAID REQUEST (the owner's reviewer, 2026-12-23). It was
# asked once. A tap at 11:59:55 PM on day 30 whose first call broke off bought two leagues
# on day 31.
def ticking(start, trigger, window, study, slow=0, **kw):
    """One check with a clock that runs through its waits: (the feed, when it asked for each
    league, rows, notes, errors). `slow`: seconds each answer takes to come."""
    clock_, asked_ = [start], []

    class Timed(Flaky):
        def odds(self, sport_key, books):
            asked_.append((sport_key, clock_[0]))
            clock_[0] += datetime.timedelta(seconds=slow)
            return super().odds(sport_key, books)

    feed, real_ = Timed(start, **kw), pc._now
    pc._now = lambda: clock_[0]
    try:
        out_ = pc.check(board(start), trigger, window, feed, ON, start, [], [], study, live=True, sleep=lambda s: clock_.__setitem__(0, clock_[0] + datetime.timedelta(seconds=s)))
    finally:
        pc._now = real_
    return (feed, asked_) + out_


SHORT, LONG = begun("2026-11-20", "2026-12-19"), begun("2026-11-20", "2027-01-18")
MIDNIGHT = at(0, 0)
EVE = MIDNIGHT - datetime.timedelta(seconds=5)
feed, asked_, rows_, notes, errors = ticking(EVE, "manual", "manual", SHORT, times=1)
ok("A CALL THAT FAILS IN THE LAST SECONDS OF DAY 30 IS NOT MADE AGAIN ON DAY 31, nor is the next league asked for", feed.left == 430 and [when for _, when in asked_] == [EVE], (feed.left, asked_))
ok("  the failure is on file at no cost, and both say why", [(r["sport"], r.get("charge"), r["credits_used"]) for r in rows_] == [("nfl", "free", 0)] and "not asked again, the study ended on 2026-12-19" in " ".join(errors) and any(n.startswith("NBA: not bought, the study ended on 2026-12-19") for n in notes), (rows_, notes, errors))
feed, asked_, rows_, notes, errors = ticking(EVE, "manual", "manual", SHORT, times=0, slow=6)
ok("  WHAT WAS BOUGHT BEFORE MIDNIGHT IS KEPT, and nothing after it", feed.left == 429 and len(asked_) == 1 and [r["credits_used"] for r in rows_ if r["type"] == "run"] == [1] and len([r for r in rows_ if r["type"] == "snapshot"]) == 6 and {r["sport"] for r in rows_} == {"nfl"} and errors == [], (feed.left, asked_, notes))
feed, asked_, rows_, _, errors = ticking(EVE, "manual", "manual", LONG, times=1)
ok("  a midnight inside the study stops nobody", feed.left == 428 and len(asked_) == 3 and asked_[-1][1] > MIDNIGHT and errors == [], (feed.left, asked_))
_, _, rows_, _, _ = ticking(EVE, "manual", "manual", LONG, times=1, charge=True)
soon_ = Feed(MIDNIGHT + datetime.timedelta(minutes=5), left=428)
pc.check(board(soon_.when), "manual", "manual", soon_, ON, soon_.when, [], rows_, LONG)
ok("  the 15 minutes after a charged failure do not end at midnight either", [r.get("charge") for r in rows_ if r["type"] == "run" and r["sport"] == "nfl"] == ["charged"] and NFL not in soon_.asked, soon_.asked)
feed, asked_, _, notes, errors = ticking(at(11, 40) - datetime.timedelta(seconds=10), "manual", "manual", STUDY, times=1)
ok("  nor does a tap run on into the 20 minutes kept for noon", feed.left == 430 and len(asked_) == 1 and any("the noon check comes first" in n for n in notes), (feed.left, asked_, notes))
feed, asked_, rows_, _, errors = ticking(at(13) - datetime.timedelta(seconds=5), "schedule", "noon", STUDY, times=1)
ok("  nor noon's check past its hour", feed.left == 430 and len(asked_) == 1 and "not a check time" in " ".join(errors), (feed.left, asked_, errors))

client = Unsaid(at(10))
rows_, notes, _ = run_at(at(10), client, [], "manual", "manual")
ok("A COST THE ANSWER LEAVES OUT IS COUNTED ALL THE SAME, from the balances", client.left == 428 and [(r["credits_used"], r["cost_from"]) for r in rows_ if r["type"] == "run"] == [(1, "balance")] * 2 and sum(", 1 credit, " in n for n in notes) == 2, (rows_[-1], notes))
ok("  so those prices are known to be good, and a second tap does not buy them again", again_at(at(10, 5), client.left, rows_, "manual", "manual")[0] == [], again_at(at(10, 5), client.left, rows_, "manual", "manual"))


def spoilt(events):
    return [dict(e, commence_time="not-a-time") if e["home_team"] == "Washington Commanders" else e for e in events]


sound = run_at(noon, Feed(noon), [])[0]
for name, answer, lost in (("one bad start time", spoilt, 1), ("no list of games", {"message": "x"}, None)):
    rows_, notes, errors = run_at(noon, Lost(noon, answer=answer), [])
    ok("AN ANSWER THAT CANNOT BE READ ({}): the job is red, the other league is whole, the good games are kept, and the 12:08 job buys nothing".format(name),
       len(errors) == 1 and errors[0].startswith("NFL: ") and "could not be read" in errors[0] and [r for r in rows_ if r["sport"] == "nba"] == [r for r in sound if r["sport"] == "nba"]
       and nfl_run(rows_) == [(None if lost else "charged", 1)] and again_at(at(12, 8), 428, rows_)[0] == []
       and len([r for r in rows_ if r["type"] == "snapshot" and r["sport"] == "nfl"]) == (len([r for r in sound if r["type"] == "snapshot" and r["sport"] == "nfl"]) - 1 if lost else 0), (errors, nfl_run(rows_)))
    ok("  and the game it lost is said to have no price", not lost or len(next(c for c in pc.checks([], rows_) if c["sport"] == "nfl")["short"]) == 1 and any("NFL" in n and "PARTIAL" in n for n in notes), notes)
free = Feed(at(11), empty=("nba", "nfl"))
rows1, _, _ = pc.check(board(at(11)), "manual", "manual", free, ON, at(11), [], [], STUDY)
ok("an answer with no games costs nothing, and does not count as prices still good", [r["credits_used"] for r in rows1] == [0, 0] and pc._still_good("nba", at(11, 1), rows1) is None)
job = workflow("price-check.yml")["jobs"]["check"]
ok("runs queue, whoever started them, and each reads what the last one committed",
   job["concurrency"] == {"group": "price-check", "cancel-in-progress": False} and job["steps"][0]["with"] == {"ref": "main"}, job["concurrency"])

# --------------------------------------------------------- 5. the morning's file, alone
ok("the later checks have a file of their own", pc.LOG_PATH.endswith("data/price_checks.jsonl") and pc.LOG_PATH != line_shop.LOG_PATH)
readers = {os.path.relpath(p, REPO) for p in glob.glob(os.path.join(REPO, "**", "*.py"), recursive=True)
           if re.search(r"price_checks\.(for_page|receipts|load|page)\(|price_checks\.jsonl", open(p, encoding="utf-8").read())}
ok("  read by the page's build, by the study, and by the recorder for the receipts; by no model or experiment",
   readers <= {"decision_log.py", "price_checks.py", "generate_insights.py", "line_shop.py", "price_study.py", "tools/verify/test_price_checks.py", "tools/verify/test_price_study.py", "tools/verify/test_price_switch.py", "tools/verify/price_day.py"}, readers)
src = text("line_shop.py")
ok("  line_shop reads it only to publish", src.count("price_checks.for_page(") == src[src.index("    if args.publish:"):src.index("    if args.settle:")].count("price_checks.for_page(") == 1
   and set(re.findall(r"price_checks\.(\w+)\(", src)) == {"for_page", "page", "wanted_this_morning", "unpriced"})
alone, both = Day(STUDY), Day(STUDY)
alone.check(at(5, 5)), alone.check(at(5, 5, day=21))
both.check(at(5, 5)), both.check(noon, LAG), both.check(evening, CAUGHT), both.check(at(5, 5, day=21))
ok("the morning's rows are the same whether or not a later check was made", [{k: v for k, v in r.items() if k != "credits_left"} for r in alone.morning]
   == [{k: v for k, v in r.items() if k != "credits_left"} for r in both.morning] and len(both.morning) > 12)
ok("nothing but the two files of its own is committed by the check's job",
   re.findall(r"data/\w+\.\w+", next(s for s in job["steps"] if s.get("id") == "commit")["run"]) == ["data/price_checks.jsonl", "data/price_study.jsonl"]
   and "git checkout -- data" in next(s for s in job["steps"] if s.get("name") == "Read the board")["run"])

# ------------------------------------------------------- 6. the key, and whose button
files = {os.path.basename(p): text(".github", "workflows", os.path.basename(p)) for p in glob.glob(os.path.join(REPO, ".github", "workflows", "*.yml"))}
bare = {n: "\n".join(l for l in t.splitlines() if not l.lstrip().startswith("#")) for n, t in files.items()}
ok("the key is named in the morning's job and in the three that make a later check, and nowhere else",
   {n for n, t in bare.items() if "ODDS_API_KEY" in t} == {"daily-stats-and-grade.yml", "price-check.yml", "check-prices.yml", "check-prices-now.yml"})
ok("  and given to one step of that job", bare["price-check.yml"].count("secrets.ODDS_API_KEY") == 1 and [s.get("name") for s in job["steps"] if "ODDS_API_KEY" in json.dumps(s)] == ["Check prices"])
owner = workflow("check-prices-now.yml")
ok("the button's job starts for the repository's owner alone, and not for somebody re-running the owner's",
   [j["if"] for j in owner["jobs"].values()] == ["github.actor == github.repository_owner && github.triggering_actor == github.repository_owner"]
   and list(owner[True]) == ["workflow_dispatch"])
ok("the scheduled job starts for the scheduler and the clock alone", workflow("check-prices.yml")["jobs"]["scheduled"]["if"]
   == "github.event_name == 'schedule' || (github.event_name == 'workflow_dispatch' && github.actor == 'github-actions[bot]' && github.triggering_actor == 'github-actions[bot]')")
ok("  each says which it is, and nothing else can start the shared job",
   workflow("check-prices.yml")["jobs"]["scheduled"]["with"] == {"trigger": "schedule"} and owner["jobs"]["owner"]["with"] == {"trigger": "manual"}
   and list(workflow("price-check.yml")[True]) == ["workflow_call"] and {n for n, t in bare.items() if "workflows/price-check.yml" in t} == {"check-prices.yml", "check-prices-now.yml"})
site = "".join(open(p, encoding="utf-8", errors="ignore").read() for p in glob.glob(os.path.join(REPO, "web", "**", "*.*"), recursive=True) if p.endswith((".js", ".html", ".css")))
ok("no script on the page names the key, the provider's address, or a way to start a job",
   not re.search(r"ODDS_API_KEY|the-odds-api\.com|api\.github\.com|x-api-key|/dispatches|gh[pousr]_[A-Za-z0-9]", site))
block = both.data["insights"]["price_checks"]
ok("the page is told when, what and how much is left, and no more", set(block) == {"active", "url", "next", "hold", "spare", "most", "review", "checks"}
   and all(set(c) == {"id", "sport", "window", "trigger", "captured_at", "day", "credits", "expect"} for c in block["checks"]) and block["url"].startswith("https://github.com/") and block["hold"] == 20)
off = pc.page_block(OFF, noon, both.morning, both.extra, STUDY)
ok("  switched off there is no button to draw", (off["active"], off["url"], off["spare"]) == (False, None, None) and off["next"] == "2026-12-21T10:00:00Z", off)
with tempfile.TemporaryDirectory() as tmp_:
    root_, pc.ROOT = pc.ROOT, tmp_
    before_ = pc.page_block(ON, noon, [], [], STUDY)["review"]
    os.makedirs(os.path.join(tmp_, "reports", "price-checks"))
    open(os.path.join(tmp_, "reports", "price-checks", "review.md"), "w").close()
    ok("  the owner's review is linked while there is one to do: not before the list, with the checks off, or once the study is closed",
       (before_, pc.page_block(ON, noon, [], [], STUDY)["review"], pc.page_block(OFF, noon, [], [], STUDY)["review"], pc.review_asked(STUDY + [{"type": "verdict"}])) == (None, pc.REVIEW_URL, None, None))
    last_, after_ = [pc.page_block(ON, at(15) + n * DAY, [], [], STUDY) for n in (29, 30)]
    ok("  THE DAY AFTER THE LAST THERE IS NO BUTTON, AND THE REVIEW IS STILL LINKED until the last report is written", (last_["active"], last_["url"], last_["review"]) == (True, pc.NOW_URL, pc.REVIEW_URL)
       and (after_["active"], after_["url"], after_["spare"], after_["review"]) == (True, None, None, pc.REVIEW_URL), (last_, after_))
    shut_ = pc.page_block(ON, at(15) + 40 * DAY, [], [], STUDY + [{"type": "verdict"}])
    ok("    then nothing is, and the next check is a morning's", (shut_["active"], shut_["url"], shut_["review"], shut_["next"]) == (False, None, None, "2027-01-30T10:00:00Z"), shut_)
    pc.ROOT = root_
after_ = pc.page_block(ON, at(15) + 30 * DAY, [], [], STUDY)
ok("    with no review to do there is nothing to draw at all", (after_["active"], after_["url"]) == (False, None), after_)
ok("  the next check it names is the next one that will run", [pc.page_block(ON, t, [], [], STUDY)["next"] for t in (at(6), at(12, 30), at(19))]
   == ["2026-12-20T17:00:00Z", "2026-12-20T23:00:00Z", "2026-12-21T10:00:00Z"])

# ------------------------------------------------------------------- 7. the recorder
sun = Day(STUDY)
sun.check(at(5, 5)), sun.check(noon, LAG), sun.check(evening, CAUGHT)
sun.settle()
g = sun.game()
said = [(r["seen_at"][11:16], dl.reading(r, "away")[0], r["sides"]["away"]["american"]) for r in g["pages"]]
ok("NO BET at 5 AM, BET at noon, NO BET at 6 PM: all three are on record, each with its price and time",
   said == [("10:08", "NO BET", -112), ("17:06", "BET", -112), ("23:06", "NO BET", -150)], said)
ok("  it is one bet, at noon's price, and won at it", (g["status"], g["side"]["side"], g["side"]["american"], g["side"]["outcome"], round(g["side"]["profit"], 3)) == ("BET", "OKC", -112, "won", 0.893))
ok("  and is counted as neither of the two passes", dl.tally([x["side"] for x in dl.games(sun.decisions) if x["status"] == "BET"])["n"] == 1
   and GAME not in {x["key"] for x in dl.games(sun.decisions) if x["status"] == "NO BET"})
ok("  the day's own decision is still the 5 AM page's", g["primary"]["seen_at"] == "2026-12-20T10:08:00Z" and sum(r["primary"] for r in g["pages"]) == 1)
looks = [r for r in sun.decisions if r["type"] == "look"]
ok("every check that bought prices has one row saying what the page then said of every game",
   sorted(r["check"] for r in looks) == sorted(c["id"] for c in pc.checks(sun.morning, sun.extra)) and [r["answers"][OKC]["away"][0] for r in looks if r["sport"] == "nba"] == ["NO BET", "BET", "NO BET"])
blind = Day(STUDY)
blind.check(at(5, 5)), blind.check(noon, LAG, record=False), blind.check(evening, CAUGHT)
lost = [r for r in blind.decisions if r["type"] == "look" and r["missed"]]
ok("IF THE NOON PAGE IS NEVER READ THE BET IS GONE, and the record says a check was lost", blind.game()["status"] == "NO BET" and [r["window"] for r in lost] == ["noon"]
   and any(code == "check_lost" for code, _ in dl.audit(blind.decisions, [], at(9, day=21))), lost)
early = pc.unrecorded([r for r in blind.extra if r["captured_at"] < "2026-12-20T20"], [r for r in blind.decisions if r["seen_at"] < "2026-12-20T20"], at(12, 10))
ok("  which the check's own job would have failed on", early == ["{}|2026-12-20T17:03:00Z: no page that carries it has been read".format(s) for s in ("nba", "nfl")] and pc.unrecorded(sun.extra, sun.decisions, at(18, 10)) == [], early)
ok("  a lost check still fails it afterwards", any(m.startswith("nba|2026-12-20T17:03:00Z: a later check replaced it") for m in pc.unrecorded(blind.extra, blind.decisions, at(18, 10))))
ok("nothing from before the first reading is called lost", not any(r["missed"] for r in dl.capture(sun.data, [], at(18, 6), stamp(at(18, 5)))[0] if r["type"] == "look"))
rep = Day(STUDY)
rep.check(at(5, 5)), rep.check(noon, LAG), rep.check(at(14, 30), LAG, trigger="manual"), rep.check(evening, LAG)
rep.settle()
r = rep.game()
ok("THE SAME BET AT THREE CHECKS IS ONE BET, and each check that showed it is on record with its time",
   len(r["pages"]) == 4 and [p["sides"]["away"]["shop"]["captured_at"][11:16] for p in r["pages"]] == ["10:05", "17:03", "19:30", "23:03"]
   and dl.tally([x["side"] for x in dl.games(rep.decisions) if x["status"] == "BET"])["n"] == 1 and r["side"]["at"] == "2026-12-20T17:06:00Z")
n = len(rep.decisions)
rep.read(at(18, 9), at(18, 5))
ok("  the same page read again adds nothing", len(rep.decisions) == n)
MOVED = {OKC: {"others": (126, -150), "draftkings": (102, -122)}}
mv = Day(STUDY)
mv.check(at(5, 5)), mv.check(noon, LAG), mv.check(evening, MOVED)
ok("a price that moved between checks is another row, and the bet keeps the first price", [p["sides"]["away"]["american"] for p in mv.game()["pages"]] == [-112, -112, -122]
   and mv.game()["side"]["american"] == -112)
MIA, OTHER = "nba|401910153", {"401910153": {"draftkings": (-600, 440)}}
mix = Day(STUDY)
mix.check(at(5, 5), OTHER, espn={}), mix.check(noon, dict(LAG, **OTHER), espn=LAG)
mix.settle()
kinds = {x["key"]: (x["status"], (x["side"] or {}).get("outcome")) for x in dl.games(mix.decisions)}
ok("the kinds stay apart: a bet, a pass whose result is hypothetical, and no answer, which is never graded",
   (kinds[GAME], kinds["nfl|2026_15_ATL_WAS"], kinds[MIA]) == (("BET", "won"), ("NO BET", "lost"), ("UNAVAILABLE", None)), kinds)

# WHAT THE PAGE LEFT OUT (the owner's reviewer took three NBA cards away, and the first
# version said "recorded"). Each case is a noon page with something wrong with it.
IDS = ["401910150", "401910153", OKC]


def published_as(change=None, published=at(12, 5), when=noon, also=()):
    """(what the job says is missing, the recorder's faults, the day): a noon page changed
    by `change`, read, and then each page of `also` read a few minutes after."""
    d, faults = Day(STUDY), []
    d.check(at(5, 5))
    d.check(when, LAG, record=False)
    good = copy.deepcopy(d.data)
    for n, edit in enumerate((change,) + tuple(also)):
        d.data = copy.deepcopy(good)
        if edit:
            edit(d.data["insights"])
        faults.append([])
        d.decisions += dl.capture(d.data, d.decisions, at(12, 6 + n), published and stamp(published), faults[-1], d.morning + d.extra)[0]
    return pc.unrecorded(d.extra, d.decisions, at(12, 20)), faults, d


def without(*ids, sport=None):
    def edit(i):
        i["picks"]["cards"] = [c for c in i["picks"]["cards"] if c["id"] not in ids and c["sport"] != sport]
    return edit


def look(d):
    return [r for r in d.decisions if r["type"] == "look" and r["sport"] == "nba"][-1]


whole, faults, d = published_as()
ok("A PAGE WITH EVERY GAME ON IT IS ON RECORD WHOLE", whole == [] and faults == [[]] and look(d)["complete"] and look(d)["expected"] == IDS and look(d)["absent"] == {}, (whole, faults))
gone, faults, d = published_as(without(*IDS))
ok("ALL OF A LEAGUE'S CARDS GONE: the job fails, and names each game", len(gone) == 1 and gone[0].startswith("nba|2026-12-20T17:03:00Z: 3 of 3 games not on record whole") and all(i in gone[0] for i in IDS), gone)
ok("  the recorder says so too, in red, and writes down what was missing", any("401910153" in f for f in faults[0]) and not look(d)["complete"] and set(look(d)["absent"]) == set(IDS)
   and any(code == "check_incomplete" for code, _ in dl.audit(d.decisions, [], at(9, day=21))), faults)
gone, faults, _ = published_as(without(OKC))
ok("  one game gone is said as one", len(gone) == 1 and "1 of 3 games" in gone[0] and OKC in gone[0] and len([f for f in faults[0] if "price check" in f]) == 1, gone)
gone, _, _ = published_as(without(sport="nfl"))
ok("  a whole other league gone, with this one untouched, is that league's", len(gone) == 1 and gone[0].startswith("nfl|"), gone)
gone, _, d = published_as(lambda i: i["picks"].update(cards=[]))
ok("  no cards at all is every league's", sorted(g.split("|")[0] for g in gone) == ["nba", "nfl"], gone)


def one_side(i):
    del next(c for c in i["picks"]["cards"] if c["id"] == OKC)["sides"]["home"]


def bare_(i):
    del next(c for c in i["picks"]["cards"] if c["id"] == OKC)["sides"]["home"]["bet"]


for name, edit in (("a card with one side", one_side), ("a card with no answer for one side", bare_)):
    gone, faults, d = published_as(edit)
    ok("  {} costs that game and no other: the rest are recorded, and the job fails".format(name), len(gone) == 1 and "1 of 3" in gone[0] and any(OKC in f for f in faults[0])
       and set(look(d)["answers"]) == set(IDS) - {OKC}, (gone, faults))


def unpriced_card(i):
    """The page went up without this check's prices: the cards stand on 5 AM's."""
    for leg in i["bets"]["legs"]:
        if (leg.get("shop") or {}).get("captured_at", "")[11:16] == "17:03":
            leg["shop"]["captured_at"] = "2026-12-20T10:05:00Z"


gone, _, _ = published_as(unpriced_card)
ok("  cards that stand on an earlier check are not this one's", len(gone) == 2 and all("does not rest on this check" in g for g in gone), gone)
gone, _, d = published_as(published=None)
ok("  a page nobody can date is not on record, by the job or by the study", look(d)["complete"] is False and len(gone) == 2 and all("nothing shows when its page went up" in g for g in gone), gone)
gone, _, d = published_as(published=at(12, 1))
ok("  nor is one that went up before the check was made", look(d)["complete"] is False and len(gone) == 2, gone)
_, _, d = published_as()
cut = look(copy.deepcopy(d))
del cut["answers"][OKC]["home"]
cut_ = next(c for c in pc.checks([], d.extra) if c["sport"] == "nba")
ok("  nor is a row that kept one side of a game, nor any row without the receipts to hold it against", pc.holes(cut_, look(d), [r for r in d.extra if r["type"] == "snapshot"]) == {}
   and set(pc.holes(cut_, look(d), [])) == set(cut_["expect"]) and set(pc.holes(cut_, look(d), []).values()) == {"what was paid for it is not on file"}
   and pc.holes(cut_, cut, [r for r in d.extra if r["type"] == "snapshot"]) == {OKC: "no card, or one side of it missing"}, cut["answers"])
gone, _, _ = published_as(lambda i: i.pop("price_checks"))
ok("  a page that does not say which checks it carries leaves both unread", gone == ["{}|2026-12-20T17:03:00Z: no page that carries it has been read".format(s) for s in ("nba", "nfl")], gone)
gone, faults, d = published_as(without(*IDS), also=(None,))
ok("READ AGAIN WHEN THE PAGE IS PUT RIGHT, it is whole, and both readings stay", gone == [] and faults[1] == [] and [r["complete"] for r in d.decisions if r["type"] == "look" and r["sport"] == "nba" and r["window"] == "noon"] == [False, True], (gone, faults))
gone, faults, d = published_as(without(*IDS), also=(without(*IDS), without(OKC)))
ok("  the same hole read again adds no row, and a smaller one does", len([r for r in d.decisions if r["type"] == "look" and r["sport"] == "nba" and r["window"] == "noon"]) == 2 and "1 of 3" in gone[0], gone)
gone, faults, d = published_as(None, also=(without(*IDS),))
ok("  once whole, a later bad page takes nothing away", gone == [] and [r["complete"] for r in d.decisions if r["type"] == "look" and r["sport"] == "nba" and r["window"] == "noon"] == [True] and any("no card" in f for f in faults[1]), (gone, faults))
slow = Day(STUDY)
slow.check(at(5, 5)), slow.check(at(18, 3), LAG, record=False)
slow.read(at(19, 1), at(18, 5))
ok("  a game that began before anybody read its page is not on record, and that is the reason given", pc.unrecorded(slow.extra, slow.decisions, at(19, 2))[0].endswith("{}, began before its page was read)".format(OKC)), pc.unrecorded(slow.extra, slow.decisions, at(19, 2)))
STALE = {OKC: {"others": (126, -150), "draftkings": (102, -122)}}
drift = Day(STUDY)
drift.check(at(5, 5)), drift.check(noon, STALE, espn=LAG)
ok("  DraftKings moving between the paid answer and the page is not a hole: the page was right to say it could not confirm", pc.unrecorded(drift.extra, drift.decisions, at(12, 10)) == []
   and dl.reading(drift.game()["pages"][-1], "away")[0] == "UNAVAILABLE" and look(drift)["complete"], pc.unrecorded(drift.extra, drift.decisions, at(12, 10)))
tardy = Day(STUDY)
tardy.check(at(5, 5)), tardy.check(noon, LAG, record=False)
quiet_, words_ = [], dl.capture(tardy.data, tardy.decisions, at(12, 30), stamp(at(12, 29)), [], tardy.morning + tardy.extra)[1]
dl.capture(tardy.data, tardy.decisions, at(12, 30), stamp(at(12, 29)), quiet_, tardy.morning + tardy.extra)
tardy.read(at(12, 30), at(12, 29))
late_ = look(tardy)
ok("A PAGE THAT WENT UP WHEN THE PRICES HAD RUN OUT SAYS NOTHING OF THE CHECK, and is not on record as if it did", late_["complete"] is False and set(late_["absent"].values()) == {pc.LATE} and len(pc.unrecorded(tardy.extra, tardy.decisions, at(12, 31))) == 2, late_)
ok("  the recorder did its own work, so its run is not red: it says so in its log and in the check of the record, and the job that paid is the one that fails", quiet_ == [] and any("INCOMPLETE" in w and pc.LATE in w for w in words_)
   and any(code == "check_incomplete" and pc.LATE in m for code, m in dl.audit(tardy.decisions, [], at(9, day=21))), (quiet_, words_))
on_time = Day(STUDY)
on_time.check(at(5, 5)), on_time.check(noon, LAG, record=False)
on_time.read(at(12, 40), at(12, 16))
ok("  READ late and up in time is on record: it is the page's hour that counts", look(on_time)["complete"] and pc.unrecorded(on_time.extra, on_time.decisions, at(12, 41)) == [], look(on_time))
half_feed = Day(STUDY)
half_feed.check(at(5, 5))
rows, notes, _ = pc.check(board(noon), "schedule", "noon", type("Half", (Feed,), {"odds": lambda self, k, b: (lambda got: ([e for e in got[0] if e["home_team"] != "Atlanta Hawks"],) + got[1:])(Feed.odds(self, k, b))})(noon), ON, noon, half_feed.morning, [], STUDY)
got = next(c for c in pc.checks([], rows) if c["sport"] == "nba")
ok("A PAID ANSWER THAT LEAVES A GAME OUT IS SAID TO BE PARTIAL, and the game is named", (got["asked"], got["short"]) == (1, [OKC]) and any("NBA" in n and "PARTIAL: no full price for 1 of the 1" in n for n in notes), notes)
two = copy.deepcopy([r for r in rows if r["type"] == "snapshot" and r["sport"] == "nfl"][0])
ok("  a price with only Pinnacle beside it is not a full one: nothing can be a bet on one reference", pc.unpriced([str(two["game"]["id"])], [two]) == []
   and pc.unpriced([str(two["game"]["id"])], [dict(two, prices={b: two["prices"][b] for b in ("draftkings", "pinnacle")})]) == [str(two["game"]["id"])])


def cardless(i):
    i.pop("price_checks", None)
    one_side(i)


told = lambda edit: dl.capture((lambda p: edit(p["insights"]) or p)(copy.deepcopy(sun.data)), [], at(18, 6), stamp(at(18, 5)))[1][-1]  # noqa: E731
ok("  AND A WHOLE LEAGUE THAT DID NOT LOAD, whose cards nobody could miss from the list", "NBA: its games did not load when this page was built" in told(lambda i: i.update(games_failed=["nba"]))
   and told(lambda i: i.update(games_failed=["mlb"])) == told(lambda i: None) and "did not load" not in told(lambda i: None), told(lambda i: i.update(games_failed=["nba"])))
ok("  a card that cannot be read is said to be one, check or no check", "nba|{}: its card is not whole".format(OKC) in told(cardless), told(cardless))
ok("  and a game on the page's own list with no card of its own is a fault with no check to blame", "nba|{}: a game on the page with no card".format(OKC) in told(without(OKC)), told(without(OKC)))

steps = [s.get("name") for s in job["steps"]]
ok("the job publishes, sees every game on record, BUILDS THE PAGE AGAIN if one is not, and then fails", steps[-1] == "Put them on the page, and see them recorded"
   and [w for w in re.findall(r"for attempt in 1 2|--deploy|--record\b(?!ed)|--recorded|exit [01]|done", job["steps"][-1]["run"])] == ["for attempt in 1 2", "--deploy", "--record", "--recorded", "exit 0", "done", "exit 1"]
   and "continue-on-error" not in job["steps"][-1], job["steps"][-1]["run"])


class GitHub:
    """Runs of one workflow, as the API would list them at each look."""

    def __init__(self, looks):
        self.looks, self.sent = list(looks), []

    def dispatch(self, name):
        self.sent.append(name)

    def runs(self, name):
        return self.looks.pop(0) if len(self.looks) > 1 else self.looks[0]


def waited(looks):
    clock = [noon]
    hub = GitHub(looks)
    return pc.start(hub, "deploy-pages.yml", lambda: clock[0], lambda s: clock.__setitem__(0, clock[0] + datetime.timedelta(seconds=s))), hub.sent, clock[0] - noon


def run_(created, status, conclusion=None):
    return {"created_at": stamp(created), "status": status, "conclusion": conclusion}


SOON = noon + datetime.timedelta(seconds=2)
ok("it waits for its own deploy and no earlier one", waited([[run_(noon - DAY, "completed", "success")], [run_(SOON, "in_progress")], [run_(SOON, "completed", "success")]])[0] is True
   and waited([[run_(noon - DAY, "completed", "success")]])[0] is False)
ok("  a newer deploy that replaced it carries the same prices", waited([[run_(SOON, "completed", "cancelled"), run_(SOON, "in_progress")], [run_(SOON, "completed", "cancelled"), run_(SOON, "completed", "success")]])[0] is True)
ok("  also before the newer one is listed", waited([[run_(SOON, "completed", "cancelled")], [run_(SOON, "completed", "cancelled"), run_(SOON, "completed", "success")]])[0] is True)
ok("  a failed one is said at once, and a silent one after six minutes", waited([[run_(SOON, "completed", "failure")]])[::2] == (False, datetime.timedelta(0)) and waited([[]])[2] == datetime.timedelta(minutes=6))

# ----------------------------------------------------------- 8. how long it lasted
bets = pc.to_follow(sun.decisions, [], at(12, 7))
ok("a new BET is followed once, from the minute its page went up", [(b["bet"], b["american"], b["since"]) for b in bets] == [(GAME + "|2026-12-20|OKC", -112, "2026-12-20T17:05:00Z")]
   and pc.to_follow(sun.decisions, [{"bet": bets[0]["bet"]}], at(12, 7)) == [] and pc.to_follow(sun.decisions, [], at(13, 6)) == [])


def followed(prices, start=at(12, 7), bet=bets[0]):
    clock, left = [start], list(prices)
    return pc.follow([bet], lambda b: left.pop(0) if len(left) > 1 else left[0], lambda: clock[0], lambda s: clock.__setitem__(0, clock[0] + datetime.timedelta(seconds=s)))


gone = followed([-112, -112, -110, -112, -118])
ok("it ends when the price is worse than the one recommended: last seen good, first seen gone",
   [(r["american"], r["held"], r["minutes"], r["ended"]) for r in gone] == [(-110, 6.0, 6.0, None), (-112, 8.0, 8.0, None), (-118, 8.0, 10.0, "worse")], gone)
ok("  a price already gone at the first look was never seen good", [(r["held"], r["ended"]) for r in followed([-130])] == [(None, "worse")])
ok("  an hour is as long as anybody watches", [(r["minutes"], r["ended"]) for r in followed([-112])] == [(60.0, "hour_up")])


def paid(american, **kw):
    """The bet as a page would carry it, its decimal kept to six places as every card's is."""
    return dict(bets[0], american=american, decimal=round(parlay_boost.american_to_decimal(american), 6), **kw)


BAND = list(range(-250, -99)) + [100]
wrong = [a for a in BAND if [(r["minutes"], r["held"], r["ended"]) for r in followed([a], bet=paid(a))] != [(60.0, 60.0, "hour_up")]]
ok("AN UNCHANGED PRICE IS NOT A WORSE ONE, at every whole-number price from -250 to +100 ({} of them)".format(len(BAND)), wrong == [] and len(BAND) == 152, wrong)
ORDER = sorted(BAND, key=parlay_boost.american_to_decimal)
ok("  one step worse ends it at the first look, and one step better never does, at every one of them",
   all(followed([ORDER[n - 1]], bet=paid(ORDER[n]))[0]["ended"] == "worse" for n in range(1, len(ORDER)) if parlay_boost.american_to_decimal(ORDER[n - 1]) < parlay_boost.american_to_decimal(ORDER[n]))
   and all(followed([ORDER[n + 1]], bet=paid(ORDER[n]))[-1]["ended"] == "hour_up" for n in range(len(ORDER) - 1)))
ok("  -100 and +100 are one price", followed([100], bet=paid(-100))[-1]["ended"] == followed([-100], bet=paid(100))[-1]["ended"] == "hour_up")
ends = lambda rows: (rows[-1]["held"], rows[-1]["minutes"], rows[-1]["ended"], rows[-1]["reads"], rows[-1]["unread"])  # noqa: E731
ok("A PRICE NOBODY COULD READ IS NOT A PRICE THAT HELD: never read, it ends as not known", ends(followed([None])) == (None, 60.0, "unread", 0, 30), ends(followed([None])))
ok("  lost sight of after ten minutes: good until then, and not known after", ends(followed([-112] * 5 + [None])) == (10.0, 60.0, "unread", 5, 25), ends(followed([-112] * 5 + [None])))
ok("  a gap that ends is no matter, and a price that comes back worse is worse", ends(followed([-112, None, None, None, -112]))[2] == "hour_up" and ends(followed([-112, None, None, None, -130])) == (2.0, 10.0, "worse", 2, 3), ends(followed([-112, None, None, None, -130])))
ok("  one missed look at the very end is not lost sight of", ends(followed([-112] * 29 + [None]))[2] == "hour_up", ends(followed([-112] * 29 + [None])))
ok("  the start ends it: still good if it was seen good just before, not known if it was not",
   followed([-112], bet=dict(bets[0], start=stamp(at(12, 15))))[-1]["ended"] == "started" and followed([None], bet=dict(bets[0], start=stamp(at(12, 15))))[-1]["ended"] == "unread")


def breaks(bet):
    raise IOError("ESPN did not answer")


clock = [at(12, 7)]
with contextlib.redirect_stdout(io.StringIO()):
    out = pc.follow([bets[0]], breaks, lambda: clock[0], lambda s: clock.__setitem__(0, clock[0] + datetime.timedelta(seconds=s)))
ok("  a feed that fails outright, for the whole hour, is the same as one with nothing in it", ends(out)[2] == "unread", out)
ok("  a number that is no American price is no price", ends(followed([0]))[2] == ends(followed([-50]))[2] == "unread")
ok("A BET IS FOLLOWED ONLY FOR THE STUDY: not with the later checks off, not before its first day, not after its last",
   [pc.following(c, s, t) for c, s, t in ((ON, STUDY, at(12, 7)), (OFF, STUDY, at(12, 7)), (ON, STUDY, at(12, 7, day=19)), (ON, STUDY, at(12, 7) + 30 * DAY), (ON, STUDY[:1], at(12, 7)))] == [True, False, False, False, False])
nfl = {"bet": "x", "sport": "nfl", "id": "2026_15_ATL_WAS", "key": "home", "slate": "2026-12-20"}


class Scoreboard:
    def get(self, url, params=None, timeout=None):
        self.params = params
        teams = [{"homeAway": "home", "team": {"displayName": "Washington Commanders"}}, {"homeAway": "away", "team": {"displayName": "Atlanta Falcons"}}]
        odds = [{"provider": {"name": "DraftKings"}, "moneyline": {"home": {"close": {"odds": "-245"}}, "away": {"close": {"odds": "+200"}}}}]
        body = {"events": [{"id": "401772900", "date": "2026-12-20T18:00Z", "competitions": [{"competitors": teams, "odds": odds}]}]}
        return type("R", (), {"raise_for_status": lambda s: None, "json": lambda s: body})()


snaps = [r for r in sun.morning if r["type"] == "snapshot"]
ok("an NFL game is found on ESPN by its clubs' names, and another game is not taken for it",
   pc.espn_reader(Scoreboard(), snaps)(nfl) == -245 and pc.espn_reader(Scoreboard(), snaps)(dict(nfl, id="2026_15_MIA_GB")) is None)

# ----------------------------------------------------------- the page is built from both
build = text("generate_insights.py")
ok("the page's build prices the Bets rows and the cards from the morning's file and this one, and writes the block",
   all(s in build for s in ('line_shop.attach(data["insights"]["bets"], price_checks.for_page(), config)', "prediction_cards.build(data, price_checks.for_page(),", "= price_checks.page()"))
   and "line_shop.load()" not in build)


def published(page_block):
    """line_shop.py --publish on the noon board, with both files' rows given to it."""
    kept, asked = (pc.for_page, pc.page), []
    pc.for_page, pc.page = lambda: asked.append(1) or sun.morning + sun.extra, page_block
    try:
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            old, new = os.path.join(folder, "in.json"), os.path.join(folder, "out.json")
            with open(old, "w", encoding="utf-8") as fh:
                json.dump(board(noon), fh)
            code = line_shop.main(["--publish", new, "--data", old])
            with open(new, encoding="utf-8") as fh:
                return code, asked, json.load(fh)["insights"]
    finally:
        pc.for_page, pc.page = kept


code, asked, out = published(lambda: {"active": True, "checks": []})
ok("  and so does the deploy's repricing of a stored page", (code, asked) == (0, [1]) and out["price_checks"]["active"] and len(out["picks"]["cards"]) == 12, out.keys())
code, asked, out = published(lambda: 1 / 0)
ok("  a fault in the block costs the button, never the cards", code == 0 and "price_checks" not in out and len(out["picks"]["cards"]) == 12, out.keys())

# ------------------------------------------------------------------ the command line


def ran(when, moves=None, study=STUDY, had=(), **feed):
    """main(["--check"]) as the job runs it, with the provider, the clock and the files
    replaced: (exit code, rows added, what it told the next steps)."""
    kept, added, told = {n: getattr(pc, n) for n in ("load", "append", "_now", "_output", "settings", "AGAIN_AFTER")}, [], {}
    client, active = Feed(when, moves, **feed), pc.settings(ON)
    saved, real = os.environ.get("ODDS_API_KEY"), (line_shop.OddsClient, line_shop.load, pc.price_study.load, pc.price_study.broken, pc.price_study.append)
    pc.load, pc.append, pc._now, pc.settings = lambda *a: list(had), lambda rows, *a: added.extend(rows), lambda: when, lambda config: active
    pc.AGAIN_AFTER = (0, 0, 0)      # the pauses are real in a real run
    pc._output = lambda name, value: told.__setitem__(name, value)
    line_shop.OddsClient, line_shop.load = lambda session, key: client, lambda *a: []
    pc.price_study.load, pc.price_study.broken, pc.price_study.append = lambda *a: study, lambda filed: None, lambda rows: added.extend(rows)
    os.environ["ODDS_API_KEY"] = "a-test-has-no-key"
    try:
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            path = os.path.join(folder, "data.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(board(when, moves), fh)
            code = pc.main(["--check", "--data", path])
    finally:
        for n, f in kept.items():
            setattr(pc, n, f)
        line_shop.OddsClient, line_shop.load, pc.price_study.load, pc.price_study.broken, pc.price_study.append = real
        os.environ.pop("ODDS_API_KEY")
        if saved is not None:
            os.environ["ODDS_API_KEY"] = saved
    return code, added, told


code, added, told = ran(noon)
ok("the job's own command buys, keeps the rows and tells the next step to publish", code == 0 and told["bought"] == "true" and {r["type"] for r in added} == {"run", "snapshot"}, (code, told, [(r["type"], r["sport"], r.get("skipped")) for r in added]))
code, added, told = ran(noon, fail=("nfl",))
ok("  one league failing is an error, and the other is still saved and published", code == 1 and told["bought"] == "true" and "nba" in {r["sport"] for r in added})
code, added, told = ran(noon, empty=("nba", "nfl"))
ok("  an answer with no games is a check too: published, so that the recorder is not asked for a page that never was", code == 0 and told["bought"] == "true" and len(pc.checks([], added)) == 2, told)
code, added, told = ran(at(12, 3, day=22))
ok("  nothing bought is nothing published, and why is kept", told["bought"] == "false" and len(added) == 3 and all(r["skipped"] for r in added), told)
code, added, told = ran(noon, study=[{"type": "registration", "id": "price-checks", "plan": {"days": 30}}])
ok("  the day it is switched on it writes down the first day, and buys nothing", code == 0 and [r["type"] for r in added] == ["begin"] and added[0]["from"] == "2026-12-21" and "bought" not in told, added)

saved = {k: os.environ.pop(k, None) for k in ("ODDS_API_KEY", "GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY")}
buf, kept, off = io.StringIO(), pc.settings, pc.settings(OFF)
pc.settings = lambda config: off
with contextlib.redirect_stdout(buf):
    codes = [pc.main(["--due", "--trigger", t]) for t in ("schedule", "manual")] + [pc.main(["--check"])]
pc.settings = kept
os.environ.update({k: v for k, v in saved.items() if v is not None})
ok("switched off it ends quietly, having bought nothing", codes == [0, 0, 0] and buf.getvalue().count("switched off") == 3, buf.getvalue())

print()
if _failed:
    print("{} FAILED: {}".format(len(_failed), "; ".join(_failed)))
    raise SystemExit(1)
print("later price checks: {} checks pass".format(_passed))
