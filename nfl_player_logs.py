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

THE ROW. [week, club, share of offense %, offense, defense, special teams snaps] and, when he has a
statistics row, the eight counts in the order of FIELDS. Only games he played in are rows.

IDENTITY is the league's own id (gsis), in all four files. Never a name. The club of a past game is
that game's. The club he is on now is the roster's, and only while the roster calls him active.
"""

import argparse
import csv
import datetime
import email.utils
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
              ["player_id", "season_type", "week", "game_id", "team", "opponent_team"] + COUNTS),
    "clubs": ("stats_team/stats_team_week_{}.csv",
              ["season_type", "week", "game_id", "team", "opponent_team"] + COUNTS),
    "snaps": ("snap_counts/snap_counts_new_{}.csv",
              ["game_id", "game_type", "week", "player", "gsis_id", "position", "team", "opponent",
               "offense_snaps", "offense_pct", "defense_snaps", "st_snaps"]),
    "roster": ("rosters/roster_{}.csv", ["gsis_id", "team", "position", "status", "full_name", "week"]),
    "injuries": ("injuries/injuries_{}.csv",
                 ["gsis_id", "team", "week", "report_status", "practice_status"]),
}
FIELDS = ["week", "club", "share", "off", "def", "st"] + COUNTS
GROUP = {"QB": "QB", "RB": "RB", "HB": "RB", "FB": "RB", "WR": "WR", "TE": "TE"}
CREDIT = {"text": "Data: nflverse, CC BY 4.0, reduced and combined by Sports Pulse",
          "source": "https://github.com/nflverse/nflverse-data",
          "license": "https://creativecommons.org/licenses/by/4.0/"}
SHORT = 2                  # snaps, in both checks
WITHIN = 0.01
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
                r = session.get(BASE + path.format(season), timeout=min(30, left))
                if r.status_code == 404 and name == "stats":
                    raise NoSeason("nflverse has no {} player statistics".format(season))
                r.raise_for_status()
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


def number(row, key):
    try:
        value = float(row[key])
    except ValueError:
        raise BadSet("{} is {!r} in {}".format(key, row[key], row.get("game_id")))
    if value != int(value):
        raise BadSet("{} is {!r} in {}".format(key, row[key], row.get("game_id")))
    return int(value)


def held(key, opponent, snaps, stats, clubs):
    """Why this club's game cannot be used, or None. The frozen rule, in the order above."""
    game, club = key
    mine, theirs = snaps.get(key), snaps.get((game, opponent))
    if not mine or not theirs:
        return "no snaps for {}".format(club if not mine else opponent)
    if any(r["opponent"] != opponent for r in mine.values()):
        return "the snap file names another opponent"
    offense, defense = sum(r["off"] for r in mine.values()), sum(r["def"] for r in theirs.values())
    if offense < defense - SHORT or abs(offense - defense) > WITHIN * defense:
        return "{} offensive snaps against {} defensive".format(offense, defense)
    lines = stats.get(key, [])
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
        stats.setdefault(key, []).append(dict({c: number(r, c) for c in COUNTS}, player_id=r["player_id"]))
    for r in rows["clubs"]:
        key = sides(r, r["season_type"] != "REG")
        if key in clubs:
            raise BadSet("{} has two club rows in {}".format(key[1], key[0]))
        clubs[key] = {c: number(r, c) for c in COUNTS}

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
        "credit": CREDIT, "fields": FIELDS, "teams": teams(games, rows["injuries"]),
        "players": people(rows, snaps, stats, {(g["id"], c): g[s][1] for g in games for s, c in (("as", g["a"]), ("hs", g["h"]))}),
        "games": games,
    }, out, short


def teams(games, injuries):
    """Each club's color, mark and the last week it has an injury report for. A week with no report
    at all is not the same as a report that leaves a man off."""
    report = {}
    for r in injuries:
        report[r["team"]] = max(report.get(r["team"], 0), number(r, "week"))
    return {k: {"color": (team_meta.get_team_meta("nfl", k) or {}).get("color"),
                "logo": generate_stats.team_logo_path("nfl", k), "report": report.get(k, 0)}
            for k in sorted({c for g in games for c in (g["a"], g["h"])})}


def people(rows, snaps, stats, usable):
    """{id: {n: name, p: position, c: club now, a: 1 when active, s/w: status and practice, g: rows}}"""
    roster, doubled = {}, set()
    for r in rows["roster"]:
        pid = r["gsis_id"]
        if pid and pid in roster and (roster[pid]["team"], roster[pid]["status"]) != (r["team"], r["status"]):
            doubled.add(pid)                              # two answers: no current club
        roster[pid] = r
    line = {(key, r["player_id"]): r for key, all_ in stats.items() for r in all_}
    hurt, last = {}, {}
    for r in rows["injuries"]:
        if r["report_status"] not in WORST:
            raise BadSet("injury status {!r} is new".format(r["report_status"]))
        last[r["team"]] = max(last.get(r["team"], 0), number(r, "week"))
    for r in rows["injuries"]:
        if r["gsis_id"] and number(r, "week") == last[r["team"]]:
            key = (r["gsis_id"], r["team"])
            if key not in hurt or WORST[r["report_status"]] > WORST[hurt[key]["report_status"]]:
                hurt[key] = r                             # two lines on one report: the worse one
    played = {}
    for (gid, club), listed in snaps.items():
        for pid, s in listed.items():
            if not pid.startswith("?") and (s["off"] or s["def"] or s["st"]):
                played.setdefault(pid, []).append((int(gid.split("_")[1]), gid, club, s))
    out = {}
    for pid in sorted(played):
        his, now = sorted(played[pid], key=lambda x: x[:2]), roster.get(pid)
        position = GROUP.get(now["position"] if now else "") or GROUP.get(his[-1][3]["position"])
        if not position:
            continue
        man = {"n": (now and now["full_name"]) or his[-1][3]["name"], "p": position,
               "c": now["team"] if now and pid not in doubled else "",
               "a": 1 if now and pid not in doubled and now["status"] == "ACT" else 0}
        report = hurt.get((pid, man["c"]))
        if report:
            man["s"] = report["report_status"]
            man["w"] = PRACTICE.get(report["practice_status"], "")
        man["g"] = []
        for week, gid, club, s in his:
            r = line.get(((gid, club), pid))
            share = round(100 * float(s["pct"] or 0))
            # A held game keeps its place with no numbers: the page says it is held out.
            man["g"].append([week, club] if not usable[(gid, club)] else
                            [week, club, share, s["off"], s["def"], s["st"]] + ([r[c] for c in COUNTS] if r else []))
        out[pid] = man
    return out


def update(saved, session, now):
    """(new contents, held, short) or None when there is nothing to do. `now` is Eastern."""
    season, read = nfl.season_for_date(now.date()), now.date().isoformat()
    if 3 <= now.month <= 8:
        return None                                       # no games: last season's stays
    if saved.get("read") == read:
        return None                                       # today's set is in
    try:
        rows, times = fetch(session, season)
    except NoSeason:
        if saved.get("season") == season:
            raise BadSet("the {} player statistics are gone".format(season))
        return None                                       # before the first game: keep last season's
    data, out, short = build(rows, times, season, read)
    if saved.get("season") == season:
        gone = {g["id"] for g in saved["games"]} - {g["id"] for g in data["games"]}
        if gone:
            raise BadSet("{} game(s) already on file are not in this set: {}".format(
                len(gone), ", ".join(sorted(gone)[:5])))
    return data, out, short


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
    data, out, short = result
    tmp = args.output + ".tmp"
    with open(tmp, "w") as f:
        f.write(dump(data))
    os.replace(tmp, args.output)
    print("nfl player logs: {} games through Week {}, {} players, {} club games held out, {} short on special teams".format(
        len(data["games"]), data["through"], len(data["players"]), len(out), len(short)))
    for title, found in (("NFL club game held out", out), ("NFL special teams list short", short)):
        for gid, club, why in found:
            print("::warning title={}::{} {}: {}".format(title, gid, club, why))
    return 0


if __name__ == "__main__":
    sys.exit(main())
