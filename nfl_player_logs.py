"""NFL game logs for quarterbacks, running backs, receivers and tight ends: the NFL half of Ideas.

    python3 nfl_player_logs.py            # reads five public files, once an Eastern day

Writes data/nfl_player_logs.json. The page (web/insights/nfl-ideas.js) reads it as it is and
works out every count itself.

WHAT THIS IS NOT. A record of games already played. Nothing here is a projection, nothing is
scored, and nothing in the pipeline, the models or any study reads it. It never opens nflverse's
schedule (games.csv), because that file carries moneylines, spreads and totals: a player's next
game comes from our own board, on the page.

THE FIVE FILES (nflverse, CC BY 4.0): weekly player statistics, weekly club statistics, the
league game book's snap counts, the roster and the injury report. About 12 MB. All five or
nothing: any that cannot be read leaves the file on record as it was.

WHY SNAPS. The statistics file has a row only for a man credited in a play. In 2026 a tight end
who was on the field for the offense had none 24% of the time, a receiver 9%, a running back 8%.
Counting rows alone drops those games, and every one of them is a zero. So a player's games come
from the snap file, and a game with no statistics row is a real zero.

A CLUB'S GAME IS HELD OUT FOR EVERYBODY ON IT unless all four are true (`held`; frozen by Ryan,
2026-12-30, and changed only with his approval):

    1. the snap file has it, with the right club and opponent;
    2. the club's offensive snaps are at most 2 below the opponent's defensive snaps, and the two
       are within 1%;
    3. every man with a statistics row for the club has a snap;
    4. the players add up to the club on all eight counts.

It held for 570 of 570 club games of 2024 and 480 of 480 of 2026 to Week 16. It is a CONSISTENCY
CHECK, not an independent one: both lists come from the same game book. Taking one man out of
the file was noticed in 99.7% of cases with 3 or more offensive snaps, and in about 1% with 1 or
2, so a man left off after a snap or two would go unseen.

SPECIAL TEAMS. Where a club's special-teams snaps are more than 2 below the opponent's, somebody
may be missing from its list. Everybody who IS listed still counts. Nobody else can be said not
to have played (the second mark on the club's game; 4 club games of 2026 to Week 16).

COMPLETE, OR NOT USED (review of PR 119, 2026-12-30). A file cut off at the end of a line is still a good
CSV. Cut one source and the rule above holds its games out, honestly, and the season's history is gone all
the same; cut the injury report and a man listed Out reads as "not listed". So:

    * the bytes are held to the length and checksum the server names, where it names them;
    * the snapshot is held to the one on record (`against`). More than a few (`narrow`) of anything lost that
      was there before is a source failing, and the whole set is refused. The file on record stays, and the
      next of the morning's runs asks again;
    * a few is what a correction looks like. It is taken, named, and read once more that morning;
    * with nothing on record to compare, the season's older weeks and each club's roster are held to
      themselves (`alone`).

What that cannot see: a report cut short the first time it is ever read, if the server names no length.

THE ROW. [week, club, share of offense %, offense, defense, special teams snaps] and, when he has a
statistics row, the eight counts in the order of FIELDS. Only games he played in are rows.

IDENTITY is the league's own id (gsis), in all four files. Never a name. The club of a past game is
that game's. The club he is on now is the roster's, and only while the roster calls him active.
"""

import argparse
import base64
import csv
import datetime
import email.utils
import hashlib
import io
import json
import os
import sys
import time

import generate_stats
import slate_clock
import team_meta
from fetchers import nfl

#: THE SWITCH for the daily download. The page has its own (`ON` in web/insights/nfl-ideas.js), and
#: test_nfl_player_logs holds the two together. Not in config.yaml: the forward test fingerprints it.
#: Off until Ryan approves the release: the daily step then asks for nothing and writes nothing.
LIVE = False

OUT = os.path.join("data", "nfl_player_logs.json")
BASE = "https://github.com/nflverse/nflverse-data/releases/download/"
COUNTS = ["completions", "attempts", "passing_yards", "carries", "rushing_yards",
          "targets", "receptions", "receiving_yards"]
#: name: (address, the columns it must have)
FILES = {
    "stats": ("stats_player/stats_player_week_{}.csv",
              ["season", "player_id", "season_type", "week", "game_id", "team", "opponent_team"] + COUNTS),
    "clubs": ("stats_team/stats_team_week_{}.csv",
              ["season", "season_type", "week", "game_id", "team", "opponent_team"] + COUNTS),
    "snaps": ("snap_counts/snap_counts_new_{}.csv",
              ["season", "game_id", "game_type", "week", "player", "gsis_id", "position", "team", "opponent",
               "offense_snaps", "offense_pct", "defense_snaps", "st_snaps"]),
    "roster": ("rosters/roster_{}.csv", ["season", "gsis_id", "team", "position", "status", "full_name", "week"]),
    "injuries": ("injuries/injuries_{}.csv",
                 ["season", "gsis_id", "team", "week", "position", "report_status", "practice_status"]),
}
FIELDS = ["week", "club", "share", "off", "def", "st"] + COUNTS
GROUP = {"QB": "QB", "RB": "RB", "HB": "RB", "FB": "RB", "WR": "WR", "TE": "TE"}
CREDIT = {"text": "Data: nflverse, CC BY 4.0, reduced and combined by Sports Pulse",
          "source": "https://github.com/nflverse/nflverse-data",
          "license": "https://creativecommons.org/licenses/by/4.0/"}
SHORT = 2                  # snaps, in both checks
WITHIN = 0.01
#: The most of any one kind (club games, a man's games, men on the roster) a later set may lose and still be a
#: correction: 2, or 1% where there are more, and never over 6. One game is two club games. A judgment, not a
#: measurement: no two readings have been compared yet.
NARROW, NARROW_SHARE, NARROW_MOST = 2, 0.01, 6
#: Of the men on a week's report, how many may leave it before the report is called cut short. Loose, because
#: each keeps the status he had (`d`) whichever it was.
LEFT_REPORT = 0.25
#: Points a man's share may differ from his own snaps over the club's. It was 2 at most in 6,309 rows of 2026.
SHARE_OFF = 5
BAD_SHARES = 10            # more shares than this that cannot be read is the file, not a slip
ROSTER_GAP = 0.10          # of the men in a club's last game who may be missing from the roster
#: Upstream finishes its morning build about 5 AM Eastern. One good set a day, asked for in the
#: morning only, so the most a bad day can cost is TRIES a file in each of the morning's runs.
FIRST_HOUR, LAST_HOUR = 6, 12
TRIES = 2
BUDGET = 90                # seconds for the whole set
WORST = {"": 0, "Questionable": 1, "Doubtful": 2, "Out": 3}
PRACTICE = {"Full Participation in Practice": "Full", "Limited Participation in Practice": "Limited",
            "Did Not Participate In Practice": "None"}


class BadSet(RuntimeError):
    """A set of files that cannot be used. The one on record stays."""


class NoSeason(RuntimeError):
    """This season has no statistics file yet."""


def fetch(session, season, clock=time.monotonic, sleep=time.sleep):
    """({name: rows}, {name: the file's own time, UTC}). Raises unless all five arrive."""
    rows, times, end = {}, {}, clock() + BUDGET
    for name, (path, need) in FILES.items():
        error = None
        for attempt in range(TRIES):
            left = end - clock()
            if left <= 1:
                raise BadSet("{}: out of time ({})".format(name, error or "not asked for"))
            try:
                # Uncompressed, so that the length the server names is the length that arrives.
                r = session.get(BASE + path.format(season), timeout=min(30, left), headers={"Accept-Encoding": "identity"})
                if r.status_code == 404 and name == "stats":
                    raise NoSeason("nflverse has no {} player statistics".format(season))
                r.raise_for_status()
                whole(r)
                got = list(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig"))))
                break
            except NoSeason:
                raise
            except Exception as exc:  # noqa: BLE001 -- one retry, then the set is refused whole
                error = "{}: {}".format(type(exc).__name__, str(exc)[:120])
                if attempt + 1 < TRIES:
                    sleep(2)
        else:
            raise BadSet("{}: {}".format(name, error))
        if not got:
            raise BadSet("{} came back empty".format(name))
        gone = [c for c in need if c not in got[0]]
        if gone:
            raise BadSet("{} has no column {}".format(name, ", ".join(gone)))
        if any(None in row or None in row.values() for row in got):
            raise BadSet("{} has a broken line, so it may be cut short".format(name))
        rows[name] = got
        try:
            stamp = email.utils.parsedate_to_datetime(r.headers.get("Last-Modified"))
            times[name] = stamp.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except (TypeError, ValueError):
            times[name] = None                       # the page says the time is not known
    return rows, times


def whole(reply):
    """Raises when fewer (or other) bytes arrived than the server says it sent."""
    size, digest = reply.headers.get("Content-Length"), reply.headers.get("Content-MD5")
    if size and not reply.headers.get("Content-Encoding") and int(size) != len(reply.content):
        raise IOError("{} bytes of {} arrived".format(len(reply.content), size))
    if digest and base64.b64encode(hashlib.md5(reply.content).digest()).decode() != digest:
        raise IOError("the bytes do not match the server's checksum")


def number(row, key):
    try:
        value = float(row[key])
        if value == int(value) and (value >= 0 or "yards" in key):
            return int(value)
    except (ValueError, OverflowError):
        pass
    raise BadSet("{} is {!r} in {}".format(key, row[key], row.get("game_id") or row.get("team")))


def share_of(line, club_snaps):
    """His percentage of the club's offensive snaps, or None: blank, not a share, or not the one his own
    snaps give. A blank one read as 0 made a regular a man who hardly played."""
    try:
        pct = 100 * float(line["pct"])
    except (TypeError, ValueError):
        return None
    if not 0 <= pct <= 100 or not club_snaps or abs(pct - 100 * line["off"] / club_snaps) > SHARE_OFF:
        return None
    return round(pct)


def held(key, opponent, snaps, stats, clubs):
    """Why this club's game cannot be used, or None. The frozen rule, in the order above."""
    game, club = key
    mine, theirs = snaps.get(key), snaps.get((game, opponent))
    if not mine or not theirs:
        return "no snaps for {}".format(club if not mine else opponent)
    if any(r["opponent"] != opponent for r in mine.values()) or any(r["opponent"] != club for r in theirs.values()):
        return "the snap file names another opponent"
    offense, defense = sum(r["off"] for r in mine.values()), sum(r["def"] for r in theirs.values())
    if offense < defense - SHORT or abs(offense - defense) > WITHIN * defense:
        return "{} offensive snaps against {} defensive".format(offense, defense)
    lines = stats.get(key, [])
    if any(r["opponent"] != opponent for r in lines + ([clubs[key]] if key in clubs else [])):
        return "the statistics name another opponent"
    absent = [r["player_id"] or "a line with no id" for r in lines
              if not r["player_id"] or not any(mine.get(r["player_id"], {}).get(k) for k in ("off", "def", "st"))]
    if absent:
        return "statistics but no snap for {}".format(", ".join(absent[:3]))
    if key not in clubs:
        return "no club statistics"
    for c in COUNTS:
        total = sum(r[c] for r in lines)
        if total != clubs[key][c]:
            return "{} {} by player, {} by club".format(total, c, clubs[key][c])
    return None


def build(rows, times, season, read):
    """The file's contents, and [(game, club, why)] for what was held out. Raises BadSet."""
    snaps, stats, clubs, kind, twice = {}, {}, {}, {}, set()
    for name, got in rows.items():
        other = next((r["season"] for r in got if r["season"] != str(season)), None)
        if other is not None:
            raise BadSet("{} has a row of season {!r}".format(name, other))

    def sides(row, playoff):
        """Every game id names its own week and clubs: 2026_16_AWY_HOM. A row that disagrees with
        its id, or a week that is regular season in one file and playoffs in another, is refused."""
        part = row["game_id"].split("_")
        week = number(row, "week")
        if len(part) != 4 or part[0] != str(season) or not part[1].isdigit() or int(part[1]) != week:
            raise BadSet("game {!r} in week {} of {}".format(row["game_id"], week, season))
        if row["team"] not in part[2:]:
            raise BadSet("{} is not in {}".format(row["team"], row["game_id"]))
        if kind.setdefault(row["game_id"], playoff) != playoff:
            raise BadSet("{} is both regular season and playoffs".format(row["game_id"]))
        return row["game_id"], row["team"]

    for r in rows["snaps"]:
        key = sides(r, r["game_type"] != "REG")
        line = {"off": number(r, "offense_snaps"), "def": number(r, "defense_snaps"),
                "st": number(r, "st_snaps"), "opponent": r["opponent"], "position": r["position"],
                "name": r["player"], "pct": r["offense_pct"]}
        who = r["gsis_id"] or "?" + r["player"]          # a man with no id counts in the sums, and is nobody
        if (key[0], who) in twice:
            raise BadSet("{} is listed twice in {}".format(r["player"], key[0]))
        twice.add((key[0], who))
        snaps.setdefault(key, {})[who] = line
    seen = set()
    for r in rows["stats"]:
        key = sides(r, r["season_type"] != "REG")
        if r["player_id"] and (key[0], r["player_id"]) in seen:
            raise BadSet("{} has two statistics rows in {}".format(r["player_id"], key[0]))
        seen.add((key[0], r["player_id"]))
        stats.setdefault(key, []).append(dict({c: number(r, c) for c in COUNTS}, player_id=r["player_id"], opponent=r["opponent_team"]))
    for r in rows["clubs"]:
        key = sides(r, r["season_type"] != "REG")
        if key in clubs:
            raise BadSet("{} has two club rows in {}".format(key[1], key[0]))
        clubs[key] = dict({c: number(r, c) for c in COUNTS}, opponent=r["opponent_team"])

    weeks = {}
    for gid in kind:
        _, week, away, home = gid.split("_")
        for club in (away, home):
            if weeks.setdefault((club, int(week)), gid) != gid:
                raise BadSet("{} has two games in week {}".format(club, int(week)))
    out, games, short = [], [], []
    for gid in sorted(kind, key=lambda g: (int(g.split("_")[1]), g)):
        _, week, away, home = gid.split("_")
        game = {"id": gid, "w": int(week), "a": away, "h": home}
        if kind[gid]:
            game["p"] = 1
        for side, club, other in (("as", away, home), ("hs", home, away)):
            key, mine, theirs = (gid, club), snaps.get((gid, club), {}), snaps.get((gid, other), {})
            why = held(key, other, snaps, stats, clubs)
            if why:
                out.append((gid, club, why))
            # A skill man listed with no id was there, and we cannot say who: nobody unlisted is "did not play".
            lost = sum(r["st"] for r in mine.values()) < sum(r["st"] for r in theirs.values()) - SHORT
            unnamed = any(w.startswith("?") and r["position"] in GROUP for w, r in mine.items())
            if not why and (lost or unnamed):
                short.append((gid, club, "special teams snaps short" if lost else "a player listed with no id"))
            game[side] = [round(sum(r["off"] for r in mine.values()) / 11), 0 if why else 1,
                          0 if why or lost or unnamed else 1]
        games.append(game)

    return {
        "season": season, "through": max(g["w"] for g in games), "read": read, "files": times,
        "rows": {name: len(got) for name, got in rows.items()},
        "credit": CREDIT, "fields": FIELDS, "teams": teams(games, rows),
        "players": people(rows, snaps, stats, {(g["id"], c): g[s][1] for g in games for s, c in (("as", g["a"]), ("hs", g["h"]))}),
        "games": games,
    }, out, short


def teams(games, rows):
    """Each club's color, mark, the last week it has an injury report for, and `lost`: how many of our
    positions on that report belong to nobody we can name. A week with no report at all is not the same as a
    report that leaves a man off."""
    report, lost, known = {}, {}, {r["gsis_id"] for name in ("roster", "snaps") for r in rows[name] if r["gsis_id"]}
    for r in rows["injuries"]:
        report[r["team"]] = max(report.get(r["team"], 0), number(r, "week"))
    for r in rows["injuries"]:
        if number(r, "week") == report[r["team"]] and r["gsis_id"] not in known and (r["position"] in GROUP or not r["position"]):
            lost[r["team"]] = lost.get(r["team"], 0) + 1
    out = {}
    for k in sorted({c for g in games for c in (g["a"], g["h"])}):
        out[k] = {"color": (team_meta.get_team_meta("nfl", k) or {}).get("color"),
                  "logo": generate_stats.team_logo_path("nfl", k), "report": report.get(k, 0)}
        if lost.get(k):
            out[k]["lost"] = lost[k]
    return out


def people(rows, snaps, stats, usable):
    """{id: {n: name, p: position, c: club now ("" when not known), a: 1 when active, s/w: status and
    practice, i: the week they are for, g: rows}}"""
    roster, doubled = {}, set()
    for r in rows["roster"]:
        pid = r["gsis_id"]
        if pid and pid in roster and (roster[pid]["team"], roster[pid]["status"]) != (r["team"], r["status"]):
            doubled.add(pid)                              # two answers: no current club
        roster[pid] = r
    line = {(key, r["player_id"]): r for key, all_ in stats.items() for r in all_}
    hurt = {}
    for r in rows["injuries"]:
        if r["report_status"] not in WORST:
            raise BadSet("injury status {!r} is new".format(r["report_status"]))
        # His latest week, whichever club listed him: a man traded on a Tuesday can be on his old club's
        # report. Two lines for one week: the worse one.
        rank = (number(r, "week"), WORST[r["report_status"]])
        if r["gsis_id"] and (r["gsis_id"] not in hurt or rank > hurt[r["gsis_id"]][0]):
            hurt[r["gsis_id"]] = (rank, r)
    total, played = {}, {}
    for (gid, club), listed in snaps.items():
        total[(gid, club)] = round(sum(x["off"] for x in listed.values()) / 11)
        for pid, s in listed.items():
            if not pid.startswith("?") and (s["off"] or s["def"] or s["st"]):
                played.setdefault(pid, []).append((int(gid.split("_")[1]), gid, club, s))
    out, bad = {}, 0
    for pid in sorted(played):
        his, now = sorted(played[pid], key=lambda x: x[:2]), roster.get(pid)
        position = GROUP.get(now["position"] if now else "") or GROUP.get(his[-1][3]["position"])
        if not position:
            continue
        man = {"n": (now and now["full_name"]) or his[-1][3]["name"], "p": position,
               "c": now["team"] if now and pid not in doubled else "",
               "a": 1 if now and pid not in doubled and now["status"] == "ACT" else 0}
        report = hurt.get(pid)
        if report:
            man["s"], man["w"] = report[1]["report_status"], PRACTICE.get(report[1]["practice_status"], "")
            man["i"] = report[0][0]
        man["g"], weeks = [], [x[0] for x in his]
        for week, gid, club, s in his:
            r = line.get(((gid, club), pid))
            # A held game keeps its place with no numbers: the page says it is held out. So does a week in
            # which two games list him: nobody can say which was his, and one must not replace the other.
            if not usable[(gid, club)] or weeks.count(week) > 1:
                if not man["g"] or man["g"][-1][0] != week:
                    man["g"].append([week, club])
                continue
            share = share_of(s, total[(gid, club)])
            bad += share is None
            man["g"].append([week, club, share, s["off"], s["def"], s["st"]] + ([r[c] for c in COUNTS] if r else []))
        out[pid] = man
    if bad > BAD_SHARES:
        raise BadSet("{} offensive shares cannot be read".format(bad))
    return out


def marks(data):
    """{(game, club): [can be used, list is whole]}"""
    return {(g["id"], g[c]): g[s][1:] for g in data["games"] for s, c in (("as", "a"), ("hs", "h"))}


def narrow(of):
    return min(max(NARROW, int(NARROW_SHARE * of)), NARROW_MOST)


def alone(data):
    """A set with nothing on record to hold it to: the first of a season."""
    newest = data["through"]
    old = sorted(k for k, m in marks(data).items() if not m[0] and int(k[0].split("_")[1]) < newest)
    if len(old) > NARROW:
        raise BadSet("{} club games before Week {} cannot be used, {} first".format(len(old), newest, " ".join(old[0])))


def rostered(rows):
    """The roster keeps a row for everybody who has been on a club this season, so a club whose last game's
    backs, receivers and passers are not there has lost part of it. It needs nothing on record."""
    known, last = {r["gsis_id"] for r in rows["roster"]}, {}
    for r in rows["snaps"]:
        last[r["team"]] = max(last.get(r["team"], ""), r["game_id"])
    for club in sorted(last):
        men = [r["gsis_id"] for r in rows["snaps"] if r["team"] == club and r["game_id"] == last[club] and r["gsis_id"] and r["position"] in GROUP]
        gone = [m for m in men if m not in known]
        if len(gone) > ROSTER_GAP * len(men):
            raise BadSet("{} of {}'s last {} men are not on the roster file".format(len(gone), club, len(men)))


def against(saved, data, rows):
    """Holds a set to the one on record, same season. Returns what a correction took away, to be named and
    read again; raises when it is more than that."""
    for name, stamp in (saved.get("files") or {}).items():
        if stamp and data["files"].get(name) and data["files"][name] < stamp:
            raise BadSet("{} is older than the one on record".format(name))
    was, now = marks(saved), marks(data)
    gone = {k[0] for k in was} - {k[0] for k in now}
    if gone:
        raise BadSet("{} game(s) already on file are not in this set: {}".format(len(gone), ", ".join(sorted(gone)[:5])))
    lost = {
        "club games no longer usable": [" ".join(k) for k in sorted(was) if was[k][0] and not now[k][0]],
        "club lists no longer whole": [" ".join(k) for k in sorted(was) if was[k][0] and was[k][1] and now[k][0] and not now[k][1]],
        "men no longer on the roster": [], "games no longer a man's": [], "men no longer on a report": [],
    }
    listed = 0
    roster, names, gids = {r["gsis_id"] for r in rows["roster"]}, data["players"], {}
    for g in data["games"]:
        gids[(g["w"], g["a"])] = gids[(g["w"], g["h"])] = g["id"]
    for pid, man in saved["players"].items():
        new = names.get(pid)
        if man["c"] and pid not in roster:
            lost["men no longer on the roster"].append(man["n"])
        have = {(r[0], r[1]): len(r) > 2 for r in new["g"]} if new else {}
        for r in man["g"]:
            if len(r) > 2 and not have.get((r[0], r[1])) and now[(gids[(r[0], r[1])], r[1])][0]:
                lost["games no longer a man's"].append("{} Week {}".format(man["n"], r[0]))
        # Listed for this week and now not: his last status stays, marked, because no report ever says why.
        # A later report of his own club's that leaves him off is a new week, and settles it.
        week = man.get("i", (saved["teams"].get(man["c"]) or {}).get("report") if "s" in man else None)
        listed += bool(week)
        if new and week and new.get("i", 0) < week and (data["teams"].get(new["c"]) or {}).get("report", 0) <= week:
            new.update({k: man[k] for k in ("s", "w") if k in man}, i=week, d=1)
            if not man.get("d"):
                lost["men no longer on a report"].append(man["n"])
    for club, t in saved["teams"].items():
        if (data["teams"].get(club) or {}).get("report", 0) < t["report"]:
            raise BadSet("{}'s Week {} injury report is gone".format(club, t["report"]))
    for name, had in (saved.get("rows") or {}).items():
        if len(rows[name]) < had - max(NARROW, NARROW_SHARE * had):
            raise BadSet("{} has {} rows, and had {}".format(name, len(rows[name]), had))
    most = {"club games no longer usable": narrow(len(was)), "club lists no longer whole": narrow(len(was)),
            "men no longer on the roster": narrow(len(saved["players"])),
            "games no longer a man's": narrow(sum(len(m["g"]) for m in saved["players"].values())),
            "men no longer on a report": max(NARROW, LEFT_REPORT * listed)}
    for what, found in lost.items():
        if len(found) > most[what]:
            raise BadSet("{} {}: {}".format(len(found), what, ", ".join(found[:5])))
    return [(what, x) for what, found in lost.items() for x in found]


def update(saved, session, now):
    """(new contents, held, short, lost) or None when there is nothing to do. `now` is Eastern."""
    season, read = nfl.season_for_date(now.date()), now.date().isoformat()
    if 3 <= now.month <= 8:
        return None                                       # no games: last season's stays
    if saved.get("read") == read and not saved.get("again"):
        return None                                       # today's set is in, with nothing newly missing
    try:
        rows, times = fetch(session, season)
    except NoSeason:
        if saved.get("season") == season:
            raise BadSet("the {} player statistics are gone".format(season))
        return None                                       # before the first game: keep last season's
    data, out, short = build(rows, times, season, read)
    rostered(rows)
    same = saved.get("season") == season
    if not same:
        alone(data)
    lost = against(saved, data, rows) if same else []
    # A game newly held out, or anything lost, may be put right within the hour: snaps can arrive after the
    # statistics. The set is used, and the morning's next run reads once more. The run after that finds
    # nothing NEW missing, so it ends there.
    was = {k for k, m in marks(saved).items() if not m[0]} if same else set()
    if lost or any((g, c) not in was for g, c, _ in out):
        data["again"] = 1
    return data, out, short, lost


def load(path):
    """The file on record, or {}. A damaged one raises."""
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return json.load(f)


def dump(data):
    """JSON with one game, club and player to a line, so git shows what a day changed."""
    pack = lambda v: json.dumps(v, separators=(",", ":"), ensure_ascii=False)  # noqa: E731
    parts = []
    for key, value in data.items():
        if key == "games":
            body = "[\n" + ",\n".join(pack(g) for g in value) + "\n]"
        elif key in ("players", "teams"):
            body = "{\n" + ",\n".join(pack(k) + ":" + pack(v) for k, v in value.items()) + "\n}"
        else:
            body = pack(value)
        parts.append(pack(key) + ":" + body)
    return "{" + ",\n".join(parts) + "}\n"


def main(argv=None, session=None, now=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--output", default=OUT)
    parser.add_argument("--by-hand", action="store_true",
                        help="read now, whatever the switch and the hour (it downloads about 12 MB)")
    args = parser.parse_args(argv)
    now = now or slate_clock.eastern_now()
    if not args.by_hand:
        if not LIVE:
            print("nfl player logs: switched off, nothing asked for")
            return 0
        if not FIRST_HOUR <= now.hour < LAST_HOUR:
            print("nfl player logs: read between 6 AM and noon Eastern only")
            return 0
    if session is None:
        import requests
        session = requests.Session()
    result = update(load(args.output), session, now)
    if result is None:
        print("nfl player logs: nothing to read; file left as it is")
        return 0
    data, out, short, lost = result
    tmp = args.output + ".tmp"
    with open(tmp, "w") as f:
        f.write(dump(data))
    os.replace(tmp, args.output)
    print("nfl player logs: {} games through Week {}, {} players, {} club games held out, {} short on special teams".format(
        len(data["games"]), data["through"], len(data["players"]), len(out), len(short)))
    for title, found in (("NFL club game held out", out), ("NFL special teams list short", short)):
        for gid, club, why in found:
            print("::warning title={}::{} {}: {}".format(title, gid, club, why))
    for what, who in lost:
        print("::warning title=NFL set lost something it had::{}: {}".format(what, who))
    return 0


if __name__ == "__main__":
    sys.exit(main())
