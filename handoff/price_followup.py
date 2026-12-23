"""Run outside the repository with its root as the working directory.
Uses the project's fixtures and in-memory changes only. Never invokes a job.
"""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
from copy import deepcopy
import datetime as dt
import json
from unittest.mock import patch

def offline(event, args):
    if event in ("socket.connect", "socket.getaddrinfo"):
        raise RuntimeError("Offline review")

sys.addaudithook(offline)
sys.path.insert(0, str(Path.cwd()))
from tools.verify.price_day import Day, Feed, board, begun, at, stamp, ON, OFF, GAME, OKC, LAG, CAUGHT
import price_checks as pc
import price_study as ps
import line_shop as ls
import decision_log as dl
import learning_report as lr
import closing_prices as cp

study = ps.load() + [begun()[1]]
THREE = {**LAG, "2026_15_CIN_CAR": {"others": (190, -230)},
         "2026_15_CLE_NYG": {"others": (-200, 165)}}
bad = []
def test(label, ok, detail):
    print(("PASS  " if ok else "FAIL  ") + label + " | " + str(detail))
    if not ok:
        bad.append(label)

def figures(d):
    return ps.figures(d.decisions, d.morning, d.extra, [], {("nba", OKC): (.42, .58)},
                      study, "2026-12-20", at(19))

def game(f):
    return next(x for x in f["games"] if x["key"] == GAME)

def morning_only(d):
    return next(x["status"] for x in dl.games(lr.one_look(d.decisions)) if x["key"] == GAME)

def bought(d):
    return [(x["sport"], x["credits_used"]) for x in d if x["type"] == "run"]

def controls():
    d = Day(study)
    d.check(at(5, 5))
    d.check(at(12, 3), LAG)
    g = game(figures(d))
    test("Clean control", g["new"]["window"] == "noon" and not g["old"] and
         g["same"] and morning_only(d) == "NO BET", (g["said"], g["new"]["window"]))
    test("Off blocks a tap, a scheduled purchase and following", not any(
        [pc.due(t, at(12, 3), OFF, [], study)[0] for t in ("manual", "schedule")]
        + [pc.following(OFF, study, at(12, 3))]), pc.settings(OFF))

def malformed():
    # First sport succeeds. The second returns HTTP-success data with a bad timestamp.
    class BadEvent(Feed):
        def odds(self, key, books):
            events, used, left = super().odds(key, books)
            if key == ls.SPORT_KEYS["nfl"]:
                events[0]["commence_time"] = "invalid"
            return events, used, left
    now = at(5, 5)
    feed, failed = BadEvent(now), []
    try:
        rows, notes = ls.capture(board(now), [], feed, OFF, now, failed=failed)
        test("Morning keeps NBA and flags malformed NFL", any(s == "nba" and cost == 1
             for s, cost in bought(rows)) and "nfl" in failed, (bought(rows), failed))
    except Exception as exc:
        test("Morning keeps NBA and flags malformed NFL", False,
             (feed.asked, type(exc).__name__, str(exc)))

    # A structurally incomplete event precedes an otherwise valid, finished NBA game.
    fx = json.loads(Path("tools/verify/closing_prices_fixture.json").read_text())
    want = [{"sport": "nba", "id": OKC, "day": "2026-12-20", "home": "ATL"}]
    class Local:
        def get(self, url, **kw):
            assert "/events/" + OKC in url
            return self
        def raise_for_status(self):
            pass
        def json(self):
            return fx["odds"][OKC]
    for broken in (False, True):
        events = ([{"id": "unrelated", "competitions": []}] if broken else []) + fx["boards"]["nba"]
        with patch.object(cp.espn_odds, "_fetch_events", return_value=events):
            try:
                rows, notes = cp.reread(Local(), want, at(9, day=21))
                result = [(r["id"], r["home_close"], r["away_close"]) for r in rows]
            except Exception as exc:
                result = (type(exc).__name__, str(exc))
        test("Closing read with " + ("bad neighbor" if broken else "clean board"),
             result == [(OKC, -111, -107)], result)

def attribution():
    d = Day(study)
    d.check(at(5, 5))
    d.check(at(12, 3), LAG, record=False)
    clean = deepcopy(d.data)
    # The branch's unpriced_card mutation, limited to one of three NBA games.
    for leg in d.data["insights"]["bets"]["legs"]:
        if str(leg["id"]) == OKC and leg.get("shop"):
            leg["shop"]["captured_at"] = stamp(at(5, 5))
    d.read(at(12, 6), at(12, 5))
    missing = pc.unrecorded(d.extra, d.decisions, at(12, 7))
    f = figures(d)
    kept = f["windows"]["nba", "noon"]["recorded"]
    paired = any(i["id"] == OKC for i in f["better"])
    test("Job notices the wrong check", any(OKC in x for x in missing), missing)
    test("Study excludes that bad reading", not kept and not paired,
         {"recorded": kept, "verified_pair": paired})
    d.data = clean
    d.read(at(12, 9), at(12, 8))
    still = pc.unrecorded(d.extra, d.decisions, at(12, 10))
    test("Clean republication repairs the reading", not still, still)
    g = game(figures(d))
    old = (g["old"] or {}).get("window")
    new = (g["new"] or {}).get("window")
    test("Recovered bet belongs only to noon", not old and new == "noon"
         and morning_only(d) == "NO BET", (old, new, morning_only(d)))

    for trigger, hour in (("schedule", 12), ("manual", 14)):
        d = Day(study)
        d.check(at(5, 5))
        d.check(at(hour, 3), LAG, trigger=trigger, record=False)
        d.data["insights"].pop("price_checks")
        d.read(at(hour, 6), at(hour, 5))
        status = morning_only(d)
        test("Missing check list cannot change morning input for " + trigger,
             status == "NO BET", (status, pc.unrecorded(d.extra, d.decisions, at(hour, 7))))

def matched():
    for why, kw in (("unrecorded", {"record": False}), ("UNAVAILABLE", {"espn": CAUGHT})):
        d = Day(study)
        d.check(at(5, 5), **kw)
        d.check(at(12, 3), THREE)
        f = figures(d)
        g = game(f)
        test("Keep opportunity separate from a matched pair for " + why,
             g["said"] == why and not g["same"] and bool(g["new"]),
             (g["said"], g["same"], (g["new"] or {}).get("window")))
        if why == "unrecorded":
            print("INFO  Three later opportunities with no morning reading",
                  [(x["key"], x["said"], x["same"]) for x in f["games"] if x["new"]], f["state"])
    d = Day(study)
    d.check(at(5, 5), empty=("nba",))
    d.check(at(12, 3), LAG)
    w = figures(d)["windows"]["nba", "morning"]
    test("No NBA prices on a known game day is a gap", w["recorded"] == 0,
         (w["why"], w["usable"]))

def charged():
    class LostResponse(Feed):
        def odds(self, key, books):
            if key == ls.SPORT_KEYS["nfl"]:
                self.asked.append(key)
                self.left -= 1
                raise IOError("Response lost after the charge")
            return super().odds(key, books)
    d = Day(study)
    d.check(at(5, 5))
    one, two = at(12, 3), at(12, 8)
    first = LostResponse(one)
    rows, notes, errors = pc.check(board(one), "schedule", "noon", first, ON, one, d.morning, [], study)
    test("Charge was recognized", any(r.get("failed") and r["sport"] == "nfl" and
         r.get("credits_used") == 1 for r in rows), bought(rows))
    retry = Feed(two, left=first.left)
    window, why = pc.due("schedule", two, ON, rows, study, d.morning)
    if window:
        pc.check(board(two), "schedule", window, retry, ON, two, d.morning, rows, study)
    test("Second run does not rebuy an already charged league",
         ls.SPORT_KEYS["nfl"] not in retry.asked, retry.asked)
    day31 = at(15) + dt.timedelta(days=30)
    print("INFO  Day 31 manual eligibility and button state",
          pc.due("manual", day31, ON, [], study)[0], pc.page_block(ON, day31, [], [], study)["active"])

for group in (controls, malformed, attribution, matched, charged):
    try:
        group()
    except Exception as exc:
        test("Incomplete group " + group.__name__, False, (type(exc).__name__, str(exc)))
print(len(bad), "failed or incomplete")
raise SystemExit(int(bool(bad)))
