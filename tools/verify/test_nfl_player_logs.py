"""The NFL game logs behind Ideas: nfl_player_logs.py.

Run: python3 -m tools.verify.test_nfl_player_logs   (from the repo root)

Every failure here is silent: a page still says "9 of 14" when one of the 14 is a game nobody
could read, or when a tight end's games with no pass thrown to him were never counted.

THE FIXTURE IS INVENTED: four made-up clubs, two games a week, five weeks, eleven men a side who
play every snap plus the ones each check is about. No line of it is anybody's real game.
"""

import contextlib
import copy
import csv
import datetime
import io
import json
import os
import re
import tempfile

import nfl_player_logs as logs

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SEASON = 2026
NOW = datetime.datetime(2026, 10, 14, 7, 0)
STAMP = "Wed, 14 Oct 2026 10:03:10 GMT"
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
        return str(exc) or "raised"
    return None


ZERO = {c: 0 for c in logs.COUNTS}
CLUBS = {"HBR": 1, "RVL": 2, "CAP": 3, "SUM": 4}


def pid(club, n):
    return "00-{:03d}{:04d}".format(CLUBS[club], n)


def make():
    """A clean league. Man 1 throws, 2 runs, 3 catches; 4 is a tight end on the field for 20 snaps
    who is never thrown to, so he has no statistics row; 5 plays special teams only."""
    rows = {k: [] for k in logs.FILES}
    for week in range(1, 6):
        for away, home in (("HBR", "RVL"), ("CAP", "SUM")):
            gid = "2026_{:02d}_{}_{}".format(week, away, home)
            for club, other in ((away, home), (home, away)):
                def snap(n, pos, off, dfn, st):
                    rows["snaps"].append({"season": SEASON, "game_id": gid, "game_type": "REG", "week": week, "player": "{} Man {}".format(club, n),
                                          "gsis_id": pid(club, n), "position": pos, "team": club, "opponent": other, "offense_snaps": off,
                                          "offense_pct": off / 60, "defense_snaps": dfn, "st_snaps": st})
                snap(1, "QB", 60, 0, 0)
                snap(2, "HB", 60, 0, 0)
                snap(3, "WR", 60, 0, 0)
                snap(4, "TE", 20, 0, 5)
                snap(5, "WR", 0, 0, 25)
                snap(6, "TE", 40, 0, 0)
                for n in range(10, 17):
                    snap(n, "OL", 60, 0, 0)
                for n in range(20, 31):
                    snap(n, "CB", 0, 60, 20)
                mine = [dict(ZERO, completions=20, attempts=30, passing_yards=200 + week, player=1),
                        dict(ZERO, carries=15, rushing_yards=70, player=2),
                        dict(ZERO, targets=30, receptions=20, receiving_yards=200 + week, player=3)]
                for r in mine:
                    n = r.pop("player")
                    rows["stats"].append(dict(r, season=SEASON, player_id=pid(club, n), season_type="REG", week=week, game_id=gid,
                                              team=club, opponent_team=other, headshot_url="x", player_name="secret"))
                rows["clubs"].append(dict({c: sum(r[c] for r in mine) for c in logs.COUNTS}, season=SEASON, season_type="REG",
                                          week=week, game_id=gid, team=club, opponent_team=other))
    for club in CLUBS:
        for n, pos in ((1, "QB"), (2, "RB"), (3, "WR"), (4, "TE"), (5, "WR"), (6, "TE"), (10, "OL"), (99, "WR")):
            rows["roster"].append({"season": SEASON, "gsis_id": pid(club, n), "team": club, "position": pos, "status": "ACT",
                                   "full_name": "{} Full {}".format(club, n), "week": 5, "birth_date": "2000-01-01", "college": "Nowhere"})
    rows["injuries"].append({"season": SEASON, "position": "WR", "gsis_id": pid("HBR", 3), "team": "HBR", "week": 5, "report_status": "Out",
                             "practice_status": "Full Participation in Practice", "report_primary_injury": "Knee"})
    rows["injuries"].append({"season": SEASON, "position": "WR", "gsis_id": pid("HBR", 3), "team": "HBR", "week": 6, "report_status": "Questionable",
                             "practice_status": "Limited Participation in Practice", "report_primary_injury": "Knee"})
    return rows


class Reply:
    def __init__(self, status, body=b""):
        self.status_code, self.content, self.headers = status, body, {"Last-Modified": STAMP, "Content-Length": str(len(body))}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise OSError("{} from the test".format(self.status_code))


class Feed:
    """The five files. `down` fails a file that many times; `cut` ends it early, as a lost connection does."""
    def __init__(self, rows, down=None, status=503, cut=None):
        self.rows, self.down, self.status, self.cut, self.asked = rows, dict(down or {}), status, cut, []

    def get(self, url, timeout=None, headers=None):
        name = [n for n, (p, _) in logs.FILES.items() if url == logs.BASE + p.format(SEASON)][0]
        self.asked.append(name)
        if self.down.get(name):
            self.down[name] -= 1
            return Reply(self.status)
        out, rows = io.StringIO(), self.rows[name]
        if rows:
            w = csv.DictWriter(out, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        body = out.getvalue().encode()
        return Reply(200, body[:-30] if name == self.cut else body)


logs.time.sleep = lambda s: None
no_sleep = lambda s: None  # noqa: E731


def built(rows=None, edit=None):
    rows = rows or make()
    if edit:
        edit(rows)
    return logs.update({}, Feed(rows), NOW)


def row_of(data, club, n, week):
    return [g for g in data["players"][pid(club, n)]["g"] if g[0] == week][0]


# --- the switch
page = open(os.path.join(ROOT, "web", "insights", "nfl-ideas.js")).read()
on = re.search(r"^  var ON = (true|false);", page, re.M)
ok("the page's switch and the daily download's say the same", on and (on.group(1) == "true") == logs.LIVE, on and on.group(0))
with tempfile.TemporaryDirectory() as tmp:
    path, feed, said = os.path.join(tmp, "x.json"), Feed(make()), io.StringIO()
    was, logs.LIVE = logs.LIVE, False
    with contextlib.redirect_stdout(said):
        logs.main(["--output", path], feed, NOW)
    ok("switched off, it asks for nothing and writes nothing", not feed.asked and not os.path.exists(path))
    logs.LIVE = True
    with contextlib.redirect_stdout(said):
        for hour in (0, 5, 12, 23):
            logs.main(["--output", path], feed, NOW.replace(hour=hour))
        ok("switched on, it still asks for nothing before 6 AM or from noon", not feed.asked)
        logs.main(["--output", path], feed, NOW.replace(hour=6))
        ok("at 6 AM it reads each of the five files once", feed.asked == list(logs.FILES), feed.asked)
        first = open(path).read()
        logs.main(["--output", path], feed, NOW.replace(hour=10))
        ok("one good set a day: the later runs that morning ask for nothing", len(feed.asked) == 5 and open(path).read() == first)
        bad = Feed(make(), down={"snaps": 9})
        ok("a file that will not come refuses the whole set", "snaps" in (raises(logs.BadSet, lambda: logs.main(["--output", path], bad, NOW + datetime.timedelta(days=1))) or ""))
        ok("after two tries at it and no more", bad.asked.count("snaps") == 2, bad.asked)
        ok("and the file on record is untouched, with nothing left beside it", open(path).read() == first and os.listdir(tmp) == ["x.json"])
        again = Feed(make())
        logs.main(["--output", path], again, NOW + datetime.timedelta(days=1, hours=2))
        ok("so a later run that morning reads the set again", len(again.asked) == 5 and json.load(open(path))["read"] == "2026-10-15")
    logs.LIVE = was

# --- a clean set
data, out, short, lost = built()
ok("a clean league: ten games, nothing held out", len(data["games"]) == 10 and not out and not short, (out, short))
ok("on the field with nothing thrown to him: a game, with no counts of its own", row_of(data, "HBR", 4, 1) == [1, "HBR", 33, 20, 0, 5], row_of(data, "HBR", 4, 1))
ok("special teams only: a game", row_of(data, "HBR", 5, 1) == [1, "HBR", 0, 0, 0, 25])
ok("the eight counts in the file's order", row_of(data, "HBR", 1, 2) == [2, "HBR", 100, 60, 0, 0, 20, 30, 202, 0, 0, 0, 0, 0])
ok("a halfback is a running back", data["players"][pid("HBR", 2)]["p"] == "RB")
ok("linemen, defenders and men who have not played are not in it", len(data["players"]) == 24)
ok("the roster's name", data["players"][pid("HBR", 1)]["n"] == "HBR Full 1")
him = data["players"][pid("HBR", 3)]
ok("the latest report's status, not last week's Out", (him["s"], him["w"]) == ("Questionable", "Limited"))
ok("a man on no report has no status at all", "s" not in data["players"][pid("HBR", 1)])
ok("each club's latest report, and none for a club with none", (data["teams"]["HBR"]["report"], data["teams"]["RVL"]["report"]) == (6, 0))
text = logs.dump(data)
ok("the file reads back the same", json.loads(text) == data)
ok("no injury, birth date, college, picture or price reaches it", not re.search(r"Knee|2000-01-01|Nowhere|headshot|secret|odds|spread|moneyline", text))
ok("only the five approved files are named, and never the schedule", sorted(logs.FILES) == ["clubs", "injuries", "roster", "snaps", "stats"]
   and not re.search(r"get_schedule|games\.csv\"|SCHEDULE", open(logs.__file__).read()))
ok("the credit names the source, the license and that we changed it", "CC BY 4.0" in data["credit"]["text"] and "reduced" in data["credit"]["text"])


# --- the frozen rule, one part at a time and at its edges
def at(rows, name, club, week, n=None, key="gsis_id"):
    return [r for r in rows[name] if r["team"] == club and r["week"] == week and (n is None or r[key] == pid(club, n))]


def off(by, club="HBR", n=10):
    def edit(rows):
        at(rows, "snaps", club, 1, n)[0]["offense_snaps"] += by
    return edit


def why(edit):
    got = built(edit=edit)[1]
    return [(g[5:], c, w) for g, c, w in got]


ok("2 snaps short is within the rule", not why(off(-2)))
ok("3 snaps short holds that club's game out, and only that club's", [x[:2] for x in why(off(-3))] == [("01_HBR_RVL", "HBR")], why(off(-3)))
ok("6 snaps over is inside 1% of 660, 7 is not", not why(off(6)) and len(why(off(7))) == 1)
held = built(edit=off(-3))[0]
ok("a held game keeps its place for every man on the club, with no numbers", all(row_of(held, "HBR", n, 1) == [1, "HBR"] for n in range(1, 7)))
ok("and the other club's men keep theirs", len(row_of(held, "RVL", 1, 1)) == 14)
ok("the game carries the mark", held["games"][1]["as"][1] == 0 and held["games"][1]["hs"][1] == 1, held["games"][1])


def drop_snap(rows):
    rows["snaps"].remove(at(rows, "snaps", "HBR", 1, 3)[0])
    at(rows, "snaps", "HBR", 1, 5)[0]["offense_snaps"] = 60


ok("statistics and no snap holds the game out", "statistics but no snap" in why(drop_snap)[0][2])
ok("statistics and three zeros is no snap", "statistics but no snap" in why(lambda r: (at(r, "snaps", "HBR", 1, 3)[0].update(offense_snaps=0), at(r, "snaps", "HBR", 1, 5)[0].update(offense_snaps=60)))[0][2])
ok("a statistics line with no id holds it out", "no id" in why(lambda r: at(r, "stats", "HBR", 1, 3, "player_id")[0].update(player_id=""))[0][2])
for c in logs.COUNTS:
    ok("one {} apart holds it out".format(c), c in why(lambda r: at(r, "clubs", "HBR", 1)[0].update({c: at(r, "clubs", "HBR", 1)[0][c] + 1}))[0][2])
ok("the wrong opponent holds it out", "another opponent" in why(lambda r: at(r, "snaps", "HBR", 1, 10)[0].update(opponent="CAP"))[0][2])
ok("no club statistics holds it out", why(lambda r: r["clubs"].remove(at(r, "clubs", "HBR", 1)[0])) == [("01_HBR_RVL", "HBR", "no club statistics")])
gone = why(lambda r: r["snaps"].__setitem__(slice(None), [x for x in r["snaps"] if not (x["team"] == "HBR" and x["week"] == 1)]))
ok("a club missing from the snap file holds out both sides of the game", sorted(x[1] for x in gone) == ["HBR", "RVL"], gone)

# --- special teams
def st(by):
    return lambda rows: at(rows, "snaps", "HBR", 2, 20)[0].update(st_snaps=20 + by)


ok("2 special-teams snaps short is within the rule", not built(edit=st(-2))[2])
d, o, s, _ = built(edit=st(-3))
g = [x for x in d["games"] if x["id"] == "2026_02_HBR_RVL"][0]
ok("3 short: nobody listed loses the game, but the list is marked", not o and s[0][:2] == ("2026_02_HBR_RVL", "HBR") and g["as"][1:] == [1, 0] and len(row_of(d, "HBR", 3, 2)) == 14, (s, g))
d, o, s, _ = built(edit=lambda r: at(r, "snaps", "HBR", 2, 4)[0].update(gsis_id=""))
ok("a tight end listed with no id is nobody's game, and marks the list", s and "no id" in s[0][2] and len(d["players"][pid("HBR", 4)]["g"]) == 4)

# --- what refuses the whole set
def refused(edit=None, **feed):
    rows = make()
    if edit:
        edit(rows)
    return raises(logs.BadSet, lambda: logs.update({}, Feed(rows, **feed), NOW)) or ""


ok("a man twice in one game's snaps", "listed twice" in refused(lambda r: r["snaps"].append(dict(r["snaps"][0]))))
ok("a man twice in one game's statistics", "two statistics rows" in refused(lambda r: r["stats"].append(dict(r["stats"][0]))))
ok("a missing column", "no column st_snaps" in refused(lambda r: [x.pop("st_snaps") for x in r["snaps"]]))
ok("an empty file", "came back empty" in refused(lambda r: r["injuries"].clear()))
ok("a file cut short", "cut short" in refused(cut="stats"))
ok("a blank count is not a zero", "''" in refused(lambda r: r["stats"][0].update(attempts="")))
ok("a week that is not its game's", "week" in refused(lambda r: r["stats"][0].update(week=3)))
ok("another season's games", refused(lambda r: r["snaps"][0].update(game_id="2025_01_HBR_RVL")))
ok("a game both regular season and playoffs", "both" in refused(lambda r: r["clubs"][0].update(season_type="POST")))
ok("a game status nobody has seen before", "is new" in refused(lambda r: r["injuries"][0].update(report_status="Maybe")))
ok("a set that has lost a game already on file", "already on file" in (raises(logs.BadSet, lambda: logs.update(
    dict(copy.deepcopy(data), read="x", games=data["games"] + [dict(data["games"][0], id="2026_06_HBR_CAP", w=6, a="HBR", h="CAP")]), Feed(make()), NOW)) or ""))
slow = iter(range(0, 1000, 40))
ok("90 seconds for all five", "out of time" in (raises(logs.BadSet, lambda: logs.fetch(Feed(make()), SEASON, clock=lambda: next(slow), sleep=no_sleep)) or ""))

# --- who he plays for now
ok("not active: his history stays, with no club to play for", built(edit=lambda r: [x.update(status="RES") for x in r["roster"] if x["gsis_id"] == pid("HBR", 3)])[0]["players"][pid("HBR", 3)]["a"] == 0)
moved = built(edit=lambda r: [x.update(team="CAP") for x in r["roster"] if x["gsis_id"] == pid("HBR", 3)])[0]["players"][pid("HBR", 3)]
ok("traded: his new club, his old games, and the week of the report he was last on", moved["c"] == "CAP" and moved["g"][0][1] == "HBR" and (moved["s"], moved["i"]) == ("Questionable", 6))
two = built(edit=lambda r: r["roster"].append(dict(r["roster"][2], team="CAP")))[0]["players"][pid("HBR", 3)]
ok("on two rosters: no current club", (two["c"], two["a"]) == ("", 0))
ok("two lines on one report: the worse one", built(edit=lambda r: r["injuries"].append(dict(r["injuries"][1], report_status="Out")))[0]["players"][pid("HBR", 3)]["s"] == "Out")


# --- THE REVIEW OF PR 119 (2026-12-30): a file cut at the end of a line, and what it must not cost
SOURCES = ("stats", "clubs", "snaps", "roster", "injuries")
TOMORROW = NOW + datetime.timedelta(days=1)


def later(rows, saved=data, when=TOMORROW, **feed):
    """(result, refusal) of a set read after `saved`."""
    try:
        return logs.update(copy.deepcopy(saved), Feed(rows, **feed), when), ""
    except logs.BadSet as exc:
        return None, str(exc)


def listed(rows):
    """Six men on Week 6 reports, so that a report can lose part of itself."""
    for club in ("RVL", "CAP", "SUM"):
        for n in (2, 3):
            rows["injuries"].append({"season": SEASON, "position": "WR", "gsis_id": pid(club, n), "team": club, "week": 6, "report_status": "Out",
                                     "practice_status": "Did Not Participate In Practice", "report_primary_injury": "Knee"})
    return rows


full = logs.update({}, Feed(listed(make())), NOW)[0]
for name in SOURCES:
    rows = listed(make())
    rows[name] = rows[name][:len(rows[name]) // 2]
    got, no = later(rows, full)
    ok("half of {} and every line of it whole: refused, against the set on record".format(name), got is None and no, no)
for name in ("stats", "clubs", "snaps", "roster"):
    rows = make()
    rows[name] = rows[name][:len(rows[name]) // 2]
    ok("  and refused with nothing on record", later(rows, {})[1], later(rows, {}))
rows = make()
size = Feed(rows)
size.get = (lambda real: lambda url, **k: (lambda r: (r.headers.update({"Content-Length": str(len(r.content) + 1)}), r)[1])(real(url, **k)))(size.get)
ok("fewer bytes than the server says it sent: refused after two tries", "bytes of" in (raises(logs.BadSet, lambda: logs.update({}, size, NOW)) or "") and size.asked == ["stats", "stats"], size.asked)
summed = Feed(make())
summed.get = (lambda real: lambda url, **k: (lambda r: (r.headers.update({"Content-MD5": "AAAAAAAAAAAAAAAAAAAAAA=="}), r)[1])(real(url, **k)))(summed.get)
ok("bytes that do not match the server's checksum: refused", "checksum" in (raises(logs.BadSet, lambda: logs.update({}, summed, NOW)) or ""))
with tempfile.TemporaryDirectory() as tmp:
    path, was, logs.LIVE = os.path.join(tmp, "x.json"), logs.LIVE, True
    with contextlib.redirect_stdout(io.StringIO()):
        logs.main(["--output", path], Feed(listed(make())), NOW)
        good = open(path).read()
        for name in SOURCES:
            rows = listed(make())
            rows[name] = rows[name][:len(rows[name]) // 2]
            ok("{} cut at 7 AM: the file on record is untouched".format(name), raises(logs.BadSet, lambda: logs.main(["--output", path], Feed(rows), TOMORROW)) and open(path).read() == good)
        clean = Feed(listed(make()))
        logs.main(["--output", path], clean, TOMORROW.replace(hour=9))
        ok("  and a clean set at 9 AM the same day is read and used", len(clean.asked) == 5 and json.load(open(path))["read"] == "2026-10-15")
    logs.LIVE = was

old = copy.deepcopy(full)
[old.pop(k, None) for k in ("rows", "again")]
[x.pop(k, None) for x in list(old["players"].values()) + list(old["teams"].values()) for k in ("i", "d", "lost")]
ok("a file written before any of this is still one to be held to, and to be followed", later(listed(make()), old)[0] is not None)
rows = listed(make())
rows["snaps"] = rows["snaps"][:len(rows["snaps"]) // 2]
ok("  and half a file is refused against it", later(rows, old)[1])

# A few things lost is what a correction looks like. It is used, named, and read once more.
rows = make()
off(-3)(rows)
(d, o, s, gone), no = later(rows)
ok("one game corrected into not adding up: used, held out and named, and the good weeks kept", gone == [("club games no longer usable", "2026_01_HBR_RVL HBR")] and d["again"] == 1 and row_of(d, "HBR", 1, 2)[2] == 100, (gone, no))
twice = Feed(rows)
second = logs.update(copy.deepcopy(d), twice, TOMORROW.replace(hour=9))
ok("  the next run that morning reads once more, and finding nothing newly missing is the last", len(twice.asked) == 5 and "again" not in second[0]
   and logs.update(copy.deepcopy(second[0]), Feed(rows), TOMORROW.replace(hour=11)) is None)
rows = make()
for n, game in enumerate(sorted({r["game_id"] for r in rows["snaps"]})[:4]):
    [r for r in rows["snaps"] if r["game_id"] == game and r["offense_snaps"]][0]["offense_snaps"] -= 3
ok("four games at once is a source failing", "no longer usable" in later(rows)[1], later(rows)[1])
fresh = make()
fresh["snaps"] = [r for r in fresh["snaps"] if r["week"] < 5]
early = logs.update({}, Feed({k: [r for r in v if k in ("roster", "injuries") or r["week"] < 5] for k, v in make().items()}), NOW)[0]
(d, o, s, gone), no = later(fresh, early)
ok("a new week whose snaps are not in yet: used, held out, nothing lost, and read again that morning", not gone and len(o) == 4 and d["again"] == 1 and row_of(d, "HBR", 1, 4)[2] == 100, (gone, o))
stale = copy.deepcopy(data)
stale["files"]["injuries"] = "2026-10-15T00:00:00Z"
ok("a file older than the one on record is refused", "older" in later(make(), stale)[1])
rows = make()
rows["snaps"] = [r for r in rows["snaps"] if not (r["gsis_id"] in (pid("HBR", 5), pid("RVL", 5), pid("CAP", 5)) and r["week"] == 2)]
(refusal := later(rows)[1])
ok("men who lose games their clubs still have, three at once", "no longer" in refusal, refusal)
rows = make()
rows["roster"] = [r for r in rows["roster"] if r["gsis_id"] != pid("HBR", 99) and r["gsis_id"] != pid("HBR", 3)]
ok("one man of six gone from a club's roster is more than a tenth of its last game", "not on the roster" in later(rows)[1])

# Injuries: nobody who was listed becomes "not listed" because a line went missing.
rows = listed(make())
rows["injuries"] = [r for r in rows["injuries"] if r["gsis_id"] != pid("CAP", 3)]
(d, o, s, gone), no = later(rows, full)
him = d["players"][pid("CAP", 3)]
ok("a man listed Out and now not there keeps it, marked, and the set is read again", (him["s"], him["i"], him.get("d")) == ("Out", 6, 1) and d["again"] == 1 and gone[0][0] == "men no longer on a report", (him, gone))
(d2, _, _, gone), no = later(rows, d, TOMORROW + datetime.timedelta(days=1))
ok("  the next day too, without being called new", d2["players"][pid("CAP", 3)].get("d") == 1 and not gone and "again" not in d2)
rows["injuries"].append(dict(rows["injuries"][-1], gsis_id=pid("CAP", 2), team="CAP", week=7))
(d3, _, _, gone), no = later(rows, d2, TOMORROW + datetime.timedelta(days=7))
ok("  until his club reports on a new week", "d" not in d3["players"][pid("CAP", 3)] and d3["teams"]["CAP"]["report"] == 7, d3["players"][pid("CAP", 3)])
rows = make()
rows["injuries"].pop()
ok("a club whose latest report has gone is a failure", "report is gone" in later(rows)[1], later(rows)[1])
rows = make()
rows["injuries"] += [dict(rows["injuries"][1], gsis_id=x, position=y) for x, y in (("", "WR"), ("00-9999999", ""), ("", "OL"), (pid("HBR", 99), "WR"))]
ok("two entries for our positions that belong to nobody are counted; a lineman and a man on the roster are not", logs.update({}, Feed(rows), NOW)[0]["teams"]["HBR"].get("lost") == 2)

# --- the review's other integrity points
def share_for(value):
    return row_of(built(edit=lambda r: at(r, "snaps", "HBR", 1, 3)[0].update(offense_pct=value))[0], "HBR", 3, 1)[2:4]


ok("a share that is blank, no number, over 1, under 0 or not his snaps' is not known, and never 0", all(share_for(v) == [None, 60] for v in ("", "x", "nan", "inf", 7.5, -0.2, 0, 0.5)), [share_for(v) for v in ("", "x", "nan", 7.5, -0.2, 0, 0.5)])
ok("a few points either way is the club's own rounding", share_for(0.97) == [97, 60])
ok("the whole column blank is the file, not a slip", "shares cannot be read" in refused(lambda r: [x.update(offense_pct="") for x in r["snaps"]]))
ok("snaps under zero are refused", "offense_snaps" in refused(lambda r: at(r, "snaps", "HBR", 1, 3)[0].update(offense_snaps=-1)))
for name, key in (("stats", "opponent_team"), ("clubs", "opponent_team"), ("snaps", "opponent")):
    for wrong in ("CAP", "HBR", ""):
        ok("{} naming {!r} as the opponent holds the game out".format(name, wrong), "another opponent" in why(lambda r: at(r, name, "HBR", 1)[0].update({key: wrong}))[0][2])


def two_games(rows):
    for r in rows["snaps"]:
        if r["gsis_id"] == pid("CAP", 5) and r["week"] == 3:
            r["gsis_id"] = pid("HBR", 5)


g = [x for x in built(edit=two_games)[0]["players"][pid("HBR", 5)]["g"] if x[0] == 3]
ok("one man in two games of a week: one place, no numbers, neither game chosen", len(g) == 1 and len(g[0]) == 2, g)
ok("a club with two games in a week", "two games in week" in refused(lambda r: [x.update(game_id="2026_01_HBR_SUM", team="SUM" if x["team"] == "RVL" else x["team"]) for x in r["clubs"][:2]]))
for name in SOURCES:
    ok("{} with a row of another season".format(name), "season" in refused(lambda r: r[name][0].update(season=2025)))


# --- playoffs and the edges of a season
def january(rows):
    for name in ("snaps", "stats", "clubs"):
        for r in rows[name]:
            if r["week"] == 5:
                r.update(week=19, game_id=r["game_id"].replace("_05_", "_19_"))
                r["game_type" if name == "snaps" else "season_type"] = "WC" if name == "snaps" else "POST"


late = logs.update({}, Feed(make(), {}), NOW.replace(year=2027, month=1, day=13))
ok("in January it is still last year's season", late[0]["season"] == 2026)
d = built(edit=january)[0]
ok("playoff games are marked", [g.get("p") for g in d["games"]] == [None] * 8 + [1, 1] and d["through"] == 19)
quiet = Feed(make())
ok("from March to August it asks for nothing", logs.update({}, quiet, NOW.replace(month=7)) is None and not quiet.asked)
old = Feed(make(), down={"stats": 9}, status=404)
ok("before the first game, last season's file stays, after one request", logs.update({"season": 2025, "games": []}, old, NOW) is None and old.asked == ["stats"])
ok("the same answer in mid-season is a failure", raises(logs.BadSet, lambda: logs.update({"season": 2026, "games": []}, Feed(make(), down={"stats": 9}, status=404), NOW)))

# --- the workflows
daily = open(os.path.join(ROOT, ".github/workflows/daily-stats-and-grade.yml")).read()
step = daily[daily.index("run: python3 nba_player_logs.py"):daily.index("- name: Regenerate stats and signals")]
ok("the daily step comes after the NBA logs and before the regenerate, held, allowed to fail and limited to 2 minutes",
   "run: python3 nfl_player_logs.py" in step and "continue-on-error: true" in step and "timeout-minutes: 2" in step and "steps.hold.outputs.hold != 'true'" in step)
ok("and its file is committed with the stats", re.search(r"for log in [^\n]*data/nfl_player_logs\.json", daily))
deploy = open(os.path.join(ROOT, ".github/workflows/deploy-pages.yml")).read()
ok("the deploy copies the file, reads no nflverse address itself, and refreshes the new script and styles",
   "cp data/nfl_player_logs.json site/" in deploy and "nfl_player_logs.py" not in re.sub(r"#[^\n]*", "", deploy) and " nfl-ideas.js nfl-ideas.css " in deploy)
print("\n{} checks passed".format(checks))
