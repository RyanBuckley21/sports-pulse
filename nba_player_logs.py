"""Every NBA player's regular-season game log, for the player pages (Players tab).

    python3 nba_player_logs.py            # yesterday (Eastern) and anything still owed

Writes data/nba_player_logs.json: one line per finished game, one short row per
player. The page (web/insights/player-logs.js) reads that file as it is, and
works out every count, average and streak itself.

WHAT THIS IS NOT. A record of what happened, from public box scores. Nothing here
is a projection or an expected-minutes figure, nothing is scored, and nothing in
the pipeline reads it. ESPN's summary answer also carries betting lines: only
`boxscore.players` is read, and no price reaches the file.

WHY ITS OWN FILE and not Who's Hot's fetch. The boards read 16 days on every
build and keep nothing. A season is 1,230 summaries, so finished games are kept
and only new ones are asked for: about 15 requests a night, and RECHECK_DAYS of
re-reading, because the league corrects a box score in the days after a game.

THE ROW. [player id, started, min, pts, reb, ast, threes, stl, blk]

    [id]                      listed and did not play. NOT a game of zeros
    [id, 0, 12, 0, 0, ...]    played, and a zero is a zero
    [id, 0, 12, 5, null, ...] played, and ESPN gave no number for that one. The
                              page leaves it out of that market's count
    ["", 0, 28, 9, ...]       a line ESPN attached to nobody. Kept so the points add
                              up, shown to nobody, and asked for again every run: the
                              one seen in November (401909890) had its name by December

ONE MAN, TWO CLUBS, ONE NIGHT. ESPN sometimes leaves a player on another club's list
as a DNP on a night he played elsewhere: Walter Clayton Jr. for Memphis on 2026-10-23
while he played for Dallas, Nique Clifford for Sacramento on 11-25 while he played for
Oklahoma City. Read as they stand, each is a trade there and back. `drop_ghosts` takes
the DNP out (2 in the first 481 games).

A game whose box score cannot be read, or does not add up to the final score, is
named in `missing` and asked for again on every run. It is never dropped quietly:
"14 of the last 20" is wrong without looking wrong if one of the 20 is absent.

IDENTITY is ESPN's athlete id. Two players can share a name and one player can
change it, so a name is only for showing. The club is the box score's, game by
game, which is what makes a trade come out right.

COUNTED GAMES are fetchers.nba's rule: regular season, standard game, finished.
The Cup final, preseason, All-Star weekend, play-in and playoffs are not in it.
"""

import argparse
import datetime
import json
import os
import sys
import time

import generate_stats
import slate_clock
import team_meta
from fetchers import nba

OUT = os.path.join("data", "nba_player_logs.json")

#: Box-score key for each column after [id, started], in file order.
FIELDS = [
    ("min", "minutes"), ("pts", "points"), ("reb", "rebounds"), ("ast", "assists"),
    ("fg3", "threePointFieldGoalsMade"), ("stl", "steals"), ("blk", "blocks"),
]
#: A finished game is read again while it is this recent. Convention, not a
#: measurement: the league's corrections usually come within a day or two.
RECHECK_DAYS = 3
PAUSE = 0.1        # seconds between summaries, so a first full run is not a burst
TRIES = 2


class BadBox(ValueError):
    """A box score that cannot be used. Its game goes in `missing`."""


def read_box(summary, game):
    """({"h": rows, "a": rows}, {id: (name, position)}, {abbr: club name}) for one
    game, or BadBox. `game` is fetchers.nba.parse_game's row."""
    blocks = ((summary or {}).get("boxscore") or {}).get("players") or []
    by_club = {(b.get("team") or {}).get("abbreviation"): b for b in blocks}
    if len(blocks) != 2 or set(by_club) != {game["home"], game["away"]}:
        raise BadBox("box score clubs are {}".format(sorted(str(k) for k in by_club) or "absent"))
    sides, people, clubs, seen = {}, {}, {}, set()
    for side, abbr, final in (("h", game["home"], game["home_score"]),
                              ("a", game["away"], game["away_score"])):
        block, rows, total = by_club[abbr], [], 0
        clubs[abbr] = (block.get("team") or {}).get("displayName") or abbr
        for group in block.get("statistics") or []:
            keys = group.get("keys") or []
            for a in group.get("athletes") or []:
                who = a.get("athlete") or {}
                pid = str(who.get("id") or "")
                if pid:
                    if pid in seen:
                        raise BadBox("player {} is listed twice".format(pid))
                    seen.add(pid)
                    people[pid] = (who.get("displayName") or "Unknown player",
                                   (who.get("position") or {}).get("abbreviation") or "")
                stats = a.get("stats") or []
                # The same three shapes fetchers.nba.extract_player_rows sets aside:
                # ruled a DNP, no stats at all, and a blank-minutes line of zeros.
                try:
                    out = a.get("didNotPlay") or not stats or nba.is_blank_line(keys, stats)
                    line = {} if out else nba.parse_stat_line(keys, stats)
                except ValueError as exc:
                    raise BadBox(str(exc))
                if out:
                    if pid:
                        rows.append([pid])
                    continue
                row = [pid, 1 if a.get("starter") else 0] + [line.get(k) for _, k in FIELDS]
                if line.get("points") is None:
                    raise BadBox("no points for {}".format(who.get("displayName") or "an unnamed line"))
                total += line["points"]
                rows.append(row)
        if total != final:
            raise BadBox("{} players add up to {}, the final score is {}".format(abbr, total, final))
        sides[side] = rows
    return sides, people, clubs


def fetch_box(session, game, sleep=time.sleep):
    error = None
    for attempt in range(TRIES):
        sleep(PAUSE if not attempt else 2)
        try:
            r = session.get(nba.SUMMARY_URL, params={"event": game["id"]}, timeout=nba.REQUEST_TIMEOUT)
            r.raise_for_status()
            return read_box(r.json(), game)
        except BadBox:
            raise
        except Exception as exc:  # noqa: BLE001 -- an outage on one game must not cost the others
            error = exc
    raise BadBox("{}: {}".format(type(error).__name__, str(error)[:120]))


def drop_ghosts(games):
    """Take out a DNP row on a date the same player played for another club. Returns
    how many. Two PLAYED rows on one date raise: neither can be believed."""
    played, dropped = {}, 0
    for g in games:
        for side in ("h", "a"):
            for r in g["rows"][side]:
                if len(r) > 1 and r[0]:
                    if (r[0], g["d"]) in played:
                        raise RuntimeError("player {} played twice on {}".format(r[0], g["d"]))
                    played[(r[0], g["d"])] = g["id"]
    for g in games:
        for side in ("h", "a"):
            keep = [r for r in g["rows"][side] if len(r) > 1 or (r[0], g["d"]) not in played]
            dropped += len(g["rows"][side]) - len(keep)
            g["rows"][side] = keep
    return dropped


def unsettled(game):
    """A game on file with a line nobody owns, or a number ESPN had not given."""
    return any(not r[0] or None in r for side in game["rows"].values() for r in side)


def load(path):
    """The file on disk, or {} when there is none. A damaged file raises: starting
    over from an empty one would look like a season with no games."""
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return json.load(f)


def update(saved, session, today, sleep=time.sleep):
    """The new contents of the file. Raises, so the old one stays, when the
    schedule cannot be read whole."""
    through = today - datetime.timedelta(days=1)
    season = nba.season_year_for_date(through)
    if through.month in (7, 8, 9):
        return None                                   # no regular season to read
    # One day past `through`: fetch_window filters on the UTC date, and a late game carries the next one.
    events = nba.fetch_events_through(session, season, through + datetime.timedelta(days=1))
    games = [nba.parse_game(e) for day, e in nba.decided_events(events) if day <= through.isoformat()]
    if saved.get("season") != season:
        saved = {}                                    # a new season starts its own file
    old = {g["id"]: g for g in saved.get("games", [])}
    if not games:
        if old:
            raise RuntimeError("the schedule came back with no finished games")
        return None                                   # before opening night: keep last season's on the page
    gone = set(old) - {g["id"] for g in games}
    if gone:
        raise RuntimeError("the schedule lacks {} game(s) already on file: {}".format(
            len(gone), ", ".join(sorted(gone)[:5])))

    recheck = (through - datetime.timedelta(days=RECHECK_DAYS - 1)).isoformat()
    people = dict(saved.get("players") or {})
    clubs = {k: v["name"] for k, v in (saved.get("teams") or {}).items()}
    out, missing, asked = [], [], 0
    for g in games:
        have = old.get(g["id"])
        head = {"id": g["id"], "d": g["slate_date"], "h": g["home"], "a": g["away"],
                "s": [g["home_score"], g["away_score"]]}
        if g["neutral_site"]:
            head["n"] = 1
        same = have and all(have.get(k) == v for k, v in head.items())
        if same and g["slate_date"] < recheck and not unsettled(have):
            out.append(have)
            continue
        asked += 1
        try:
            sides, names, club_names = fetch_box(session, g, sleep)
        except BadBox as exc:
            if same:
                out.append(have)                      # a failed second look keeps the first
            else:
                missing.append({"id": g["id"], "d": g["slate_date"], "h": g["home"],
                                "a": g["away"], "why": str(exc)})
            continue
        # Oldest first, so the newest name and position are the ones left standing.
        people.update({pid: list(v) for pid, v in names.items()})
        clubs.update(club_names)
        out.append(dict(head, rows=sides))
    drop_ghosts(out)
    listed = {r[0] for g in out for side in g["rows"].values() for r in side if r[0]}
    return {
        "season": season, "through": through.isoformat(), "source": nba.SUMMARY_URL,
        "fields": ["id", "started"] + [f for f, _ in FIELDS],
        "teams": {k: {"name": clubs[k], "color": (team_meta.get_team_meta("nba", k) or {}).get("color"),
                      "logo": generate_stats.team_logo_path("nba", k)} for k in sorted(clubs)},
        "players": {k: people[k] for k in sorted(listed, key=int)},
        "missing": missing, "games": out,
    }, asked


def dump(data):
    """JSON with one game, and one player, to a line: a night adds lines instead of
    rewriting the whole file in git."""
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


def main(argv=None, session=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--output", default=OUT)
    args = parser.parse_args(argv)
    # Not between midnight and 4 AM Eastern (slate_clock.grading_hold): `through` would
    # name a night whose West Coast games are still being played.
    if slate_clock.grading_hold():
        print("nba player logs: held until 4 AM Eastern")
        return 0
    if session is None:
        import requests
        session = requests.Session()
    result = update(load(args.output), session, datetime.date.fromisoformat(slate_clock.eastern_date()))
    if result is None:
        print("nba player logs: no regular-season game to read; file left as it is")
        return 0
    data, asked = result
    tmp = args.output + ".tmp"
    with open(tmp, "w") as f:
        f.write(dump(data))
    os.replace(tmp, args.output)
    print("nba player logs: {} games through {}, {} players, {} box scores asked for, {} missing".format(
        len(data["games"]), data["through"], len(data["players"]), asked, len(data["missing"])))
    for m in data["missing"]:
        print("::warning title=NBA box score missing::{d} {a} at {h} ({id}): {why}".format(**m))
    return 0


if __name__ == "__main__":
    sys.exit(main())
