"""The NBA game logs behind the player pages: nba_player_logs.py.

Run: python3 -m tools.verify.test_nba_player_logs   (from the repo root)

Every failure here is silent. A page still shows "14/20" when one of the 20 is a
night off counted as a zero, a game nobody could read, or another man's line.

THE FIXTURE is nba_boxscores_fixture.json: 117 real games, 2026-10-26 to 11-10, as
ESPN sent them, with 457 did-not-plays, a player who changed clubs and one line that
names nobody. Edges it lacks are made by editing one field of a real row, in a copy:
a blank number, a wrong total, a DNP for a club the man was not with that night (seen
live on 10-23 and 11-25), and betting lines beside the box score.
"""

import contextlib
import copy
import datetime
import io
import json
import os
import tempfile

import nba_player_logs as logs
import slate_clock

HERE = os.path.dirname(os.path.abspath(__file__))
DAY = datetime.date(2026, 11, 11)      # the run's Eastern day, so logs go through 11-10
checks = 0


def ok(name, cond, detail=""):
    global checks
    checks += 1
    if not cond:
        raise SystemExit("FAIL {} {}".format(name, detail))
    print("  ok  " + name)


def raises(kind, fn):
    try:
        fn()
    except kind as exc:
        return str(exc)
    return None


class Reply:
    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        if self.body is None:
            raise OSError("503 from the test")

    def json(self):
        return copy.deepcopy(self.body)


class Feed:
    """ESPN as captured. `down` names games whose summary fails, `hide` ones the schedule lacks."""

    def __init__(self):
        with open(os.path.join(HERE, "nba_boxscores_fixture.json"), encoding="utf-8") as f:
            raw = json.load(f)
        self.events, self.boxes = raw["events"], raw["summaries"]
        self.down, self.hide, self.asked, self.no_schedule = set(), set(), [], False

    def get(self, url, params=None, timeout=None):
        if "event" in params:
            self.asked.append(params["event"])
            return Reply(None if params["event"] in self.down else self.boxes[params["event"]])
        if self.no_schedule:
            return Reply(None)
        month = str(params["dates"])[:6]
        return Reply({"events": [e for e in self.events if str(e["id"]) not in self.hide
                                 and e["date"].replace("-", "").startswith(month)]})


def run(feed, saved=None, day=DAY):
    feed.asked = []
    with contextlib.redirect_stdout(io.StringIO()):
        result = logs.update(copy.deepcopy(saved or {}), feed, day, sleep=lambda s: None)
    return json.loads(logs.dump(result[0])) if result else None


def rows(data, pid):
    return [(g["d"], g[s], r) for g in data["games"] for s in "ha" for r in g["rows"][s] if r[0] == pid]


def athletes(feed, gid):
    return [(b["team"]["abbreviation"], g["keys"], a) for b in feed.boxes[gid]["boxscore"]["players"]
            for g in b["statistics"] for a in g["athletes"]]


def player(data, name):
    return [k for k, v in data["players"].items() if v[0] == name][0]


feed = Feed()
full = run(feed)
ok("every finished game is on file, none missing", len(full["games"]) == 117 and not full["missing"], len(full["games"]))
ok("the file names its season, its last day and its columns",
   (full["season"], full["through"], full["fields"]) == (2027, "2026-11-10", ["id", "started", "min", "pts", "reb", "ast", "fg3", "stl", "blk"]))

# Read again without the module: by key, straight off the captured rows.
WANT = ["minutes", "points", "rebounds", "assists", "threePointFieldGoalsMade-threePointFieldGoalsAttempted", "steals", "blocks"]
played = dnp = unnamed = 0
for g in full["games"]:
    got = {(g[s], r[0]): r for s in "ha" for r in g["rows"][s]}
    for club, keys, a in athletes(feed, g["id"]):
        pid = str(a["athlete"].get("id") or "")
        row = got.pop((club, pid))
        if a["didNotPlay"]:
            dnp += 1
            assert row == [pid], (row, a)
            continue
        by = dict(zip(keys, a["stats"]))
        assert row == [pid, int(bool(a["starter"]))] + [int(by[k].split("-")[0]) for k in WANT], (row, a)
        played += 1
        unnamed += not pid
    assert not got, got
ok("every row equals ESPN's own, column by column", played == 2651 and dnp == 457, (played, dnp))
ok("a night off carries no numbers, and a scoreless night carries zeros",
   any(len(r) == 1 for g in full["games"] for r in g["rows"]["h"]) and any(len(r) > 1 and r[3] == 0 for g in full["games"] for r in g["rows"]["h"]))
ok("the line that names nobody is kept without an owner, and is no player", unnamed == 1 and "" not in full["players"])
clifford = rows(full, player(full, "Nique Clifford"))
ok("a traded player is one player, with each game under the club he played it for",
   [c for _, c, _ in clifford] == ["SAC"] * 6 + ["OKC"] and clifford[-1][0] == "2026-11-10", clifford)
ok("the day is Eastern", max(g["d"] for g in full["games"]) == "2026-11-10" and
   sum(e["date"][:10] != g["d"] for g in full["games"] for e in feed.events if str(e["id"]) == g["id"]) > 90)

# A second run: only what can still change.
again = run(feed, full)
late = {g["id"] for g in full["games"] if g["d"] >= "2026-11-08"}
ok("the next run asks for the last three days and the unnamed line's game, and nothing else",
   set(feed.asked) == late | {"401909890"} and len(feed.asked) == len(set(feed.asked)), len(feed.asked))
ok("and changes nothing when ESPN has not", again == full)

fixed = Feed()
gid = sorted(late)[0]
_, keys, man = next(x for x in athletes(fixed, gid) if not x[2]["didNotPlay"])
man["stats"][keys.index("assists")] = "77"
row = next(r for d, c, r in rows(run(fixed, full), man["athlete"]["id"]) if r[1:] and r[5] == 77)
ok("a corrected box score replaces the old one", row[5] == 77)

# What cannot be read is named, asked for again, and never costs another game.
broken = Feed()
broken.down = {"401909890", gid}
part = run(broken)
ok("two failed box scores are two named gaps", len(part["games"]) == 115 and {m["id"] for m in part["missing"]} == broken.down, part["missing"])
ok("and the next run fills them", run(Feed(), part) == full)
ok("a failed second look keeps the first", run(broken, full) == full)
short = Feed()
_, keys, man = next(x for x in athletes(short, gid) if not x[2]["didNotPlay"] and x[2]["stats"][1] != "0")
man["stats"][keys.index("points")] = "0"
gap = run(short)["missing"]
ok("points that do not add up to the final score are not believed", [m["id"] for m in gap] == [gid] and "add up" in gap[0]["why"], gap)
twice = Feed()
group = twice.boxes[gid]["boxscore"]["players"][0]["statistics"][0]["athletes"]
group.append(copy.deepcopy(group[0]))
ok("nor a player listed twice", [m["id"] for m in run(twice)["missing"]] == [gid])
blank = Feed()
_, keys, man = next(x for x in athletes(blank, gid) if not x[2]["didNotPlay"] and x[2]["stats"][1] != "0")
man["stats"][keys.index("steals")] = "--"
row = next(r for g in run(blank)["games"] if g["id"] == gid for s in "ha" for r in g["rows"][s] if r[0] == man["athlete"]["id"])
ok("a number ESPN left out stays unknown, never zero", row[7] is None and row[3] > 0, row)
none = Feed()
_, keys, man = next(x for x in athletes(none, gid) if x[2]["didNotPlay"])
man.update(didNotPlay=False, stats=["--", "0", "0-0", "0-0", "0-0"] + ["0"] * 9)
row = next(r for g in run(none)["games"] if g["id"] == gid for s in "ha" for r in g["rows"][s] if r[0] == man["athlete"]["id"])
ok("a blank-minutes line of zeros is a night off", row == [man["athlete"]["id"]], row)

# One man, two clubs, one night.
ghost = copy.deepcopy(full["games"])
d, club, line = next(x for x in rows(full, player(full, "Luka Doncic")) if len(x[2]) > 1)
other = next(g for g in ghost if g["d"] == d and club not in (g["h"], g["a"]))
other["rows"]["h"].append([line[0]])
ok("a DNP for a club he was not with that night is taken out", logs.drop_ghosts(ghost) == 1 and ghost == full["games"])
other["rows"]["h"].append(list(line))
ok("two games played on one night stop the run", "played twice" in (raises(RuntimeError, lambda: logs.drop_ghosts(ghost)) or ""))

# The schedule decides what exists, so a bad one changes nothing.
bad = Feed()
bad.no_schedule = True
ok("a schedule that cannot be read raises", raises(Exception, lambda: run(bad, full)) is not None)
hole = Feed()
hole.hide = {gid}
ok("so does one that has lost a game already on file", gid in (raises(RuntimeError, lambda: run(hole, full)) or ""))
hole.hide = {str(e["id"]) for e in hole.events}
ok("an empty one keeps the file", raises(RuntimeError, lambda: run(hole, full)) is not None and run(hole) is None)
ok("nothing is asked for in summer", run(feed, full, datetime.date(2027, 8, 2)) is None and not feed.asked)

# No price reaches the file: ESPN sends lines in the same answer.
priced = Feed()
for body in priced.boxes.values():
    body.update(pickcenter=[{"details": "LAL -7.5", "overUnder": 224.5}], odds=[{"moneyLine": -277}])
ok("betting lines in the same answer never reach the file", run(priced) == full)

# The command itself: whole file or none, and not while games are on.
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "logs.json")
    hold, today = slate_clock.grading_hold, slate_clock.eastern_date
    pause, logs.PAUSE = logs.PAUSE, 0
    try:
        slate_clock.eastern_date = lambda when=None: today(when) if when else "2026-11-11"
        with contextlib.redirect_stdout(io.StringIO()):
            slate_clock.grading_hold = lambda when=None: True
            logs.main(["--output", path], session=Feed())
            held = os.path.exists(path)
            slate_clock.grading_hold = lambda when=None: False
            logs.main(["--output", path], session=Feed())
            wrote = open(path, encoding="utf-8").read()
            failed = raises(Exception, lambda: logs.main(["--output", path], session=bad))
    finally:
        slate_clock.grading_hold, slate_clock.eastern_date, logs.PAUSE = hold, today, pause
    ok("nothing is written before 4 AM Eastern", not held)
    ok("the command writes the same file, a game to a line", json.loads(wrote) == full and wrote.count("\n") > 117)
    ok("and a failed run leaves it as it was", failed and open(path, encoding="utf-8").read() == wrote and os.listdir(tmp) == ["logs.json"])
    with open(path, "w") as f:
        f.write(wrote[:5000])
    ok("a damaged file stops the run instead of starting over", raises(ValueError, lambda: logs.load(path)) is not None)

print("{} checks passed".format(checks))
