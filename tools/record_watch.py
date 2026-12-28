"""Did yesterday's evidence get written down? Asked from outside the jobs that write it.

    python3 -m tools.record_watch --forward DIR                    # the scheduled run
    python3 -m tools.record_watch --forward DIR --days 2026-12-27  # any day, by hand

WHY (2026-12-28, backlog 3, 35 and 75). Three records are gone for good if a day is
missed: the forward test's morning predictions, the first Picks page of the day, and
the morning's paid prices. The jobs that write them do notice a failure, but they say
so on a green run, or on a red one the clock started as github-actions[bot], and
whether anybody is mailed about one of those has never been verified. A failure of a
run GitHub's own schedule started does reach the owner (seen 2026-12-24), so this has
a workflow of its own with no `workflow_dispatch`, which also keeps clock.yml from
driving it.

WHAT IT READS. Which games there were, and which rows exist. `KEEP` names every field
taken from a record, and the rest of a row is dropped as it is read: no chance, pick,
price, score or result is held, compared or printed. It writes nothing.

GAME BY GAME, NEVER BY COUNT. Ten rows for ten games can be nine games and one twice.
Every row is matched to a game by id and by its two clubs. A row for a game that was
not on that day has to be explained by the feed (it moved), or it is a wrong game.

A SCHEDULE NOBODY CAN READ IS NOT A DAY OFF. ESPN's day is set beside a second source:
nflverse for the NFL, cfbfastR for college, and for the NBA, which has no other free
one, ESPN's month. A difference the feed cannot explain is "could not tell", and that
is red too.

WHICH GAMES COUNT is each record's own rule, and today it is one rule per league,
because all three start from the same builders: the NBA's regular season
(fetchers.nba.is_counted_game: no Cup final, All-Star or playoff game), every game
nflverse lists, and college games between two FBS clubs. THEY DIFFER WHEN A GAME MOVES:
the forward test writes a game once and never again (experiment/capture.py, `have`), so
its row for the old day is the only one there will be. The Picks record makes a new
entry for the new day (decision_log.py, "A GAME MOVED TO ANOTHER DAY").

WHAT IT CANNOT SEE is in docs/history/operations.md, "The missing-records check".
"""

import argparse
import collections
import datetime
import glob
import json
import os
import sys
import time

import requests
import yaml

import decision_log
import espn_dates
import line_shop
import nfl_grading
import signal_report
import slate_clock
import team_meta
from fetchers import cfb, nba, nfl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://site.api.espn.com/apis/site/v2/sports/{}/{}"
LEAGUES = {"nfl": "football/nfl", "nba": "basketball/nba", "cfb": "football/college-football"}
CALLED_OFF = nfl_grading.CALLED_OFF_STATES | {"STATUS_FORFEIT"}
# Two finished days, so that a day GitHub drops this run is looked at the next. A gap is
# therefore told twice at most.
DAYS_BACK = 2
WAITS = (5, 20, 60)
# The first day each record was kept, so that an older day can be asked about by hand.
SINCE = {"forward test": "2026-12-22", "Picks record": "2026-12-22", "morning prices": "2026-12-03"}

# EVERY FIELD THAT IS READ FROM A RECORD. Nothing else of a row survives `project`.
KEEP = {
    "prediction": ("type", "key", "sport", "id", "slot", "pilot", "slate_date", "start", "predicted_at", "home", "away"),
    "decision": ("type", "key", "sport", "id", "slate", "start", "primary", "home", "away", "seen_at", "built_at", "published_at"),
    "look": ("type", "sport", "check", "seen_at", "published_at", "missed", "complete", "absent"),
    "run": ("type", "sport", "capture_date", "captured_at", "failed"),
    "snapshot": ("type", "sport", "capture_date", "captured_at", "game", "reference", "prices"),
}
MUST = {
    "prediction": ("key", "sport", "id", "slot", "slate_date", "start", "predicted_at", "home", "away"),
    "decision": ("key", "sport", "id", "slate", "start", "home", "away", "seen_at", "built_at"),
    "look": ("sport", "check", "seen_at"),
    "run": ("sport", "capture_date", "captured_at"),
    "snapshot": ("sport", "capture_date", "captured_at", "game", "prices"),
}


class Unclear(Exception):
    """Nobody can say. Never the same as "nothing was missing"."""


# ---------------------------------------------------------------- the records

def project(row):
    """One row cut down to KEEP, or None for a kind that is not read. A snapshot keeps
    the names of its books and none of their numbers."""
    kind = row.get("type")
    if kind not in KEEP:
        return None
    lacks = [k for k in MUST[kind] if row.get(k) in (None, "")]
    if lacks:
        raise Unclear("a {} row has no {}".format(kind, ", ".join(lacks)))
    out = {k: row.get(k) for k in KEEP[kind]}
    if kind == "snapshot":
        out["game"] = {k: row["game"].get(k) for k in ("id", "home", "away", "start_utc", "game_date")}
        out["event"] = (row.get("event") or {}).get("id")
        out["prices"] = sorted(row["prices"])
    elif kind == "decision":     # which purchase its card rested on: the time, and not the price
        out["rests_on"] = sorted({((side or {}).get("shop") or {}).get("captured_at") or "" for side in (row.get("sides") or {}).values()} - {""})
    elif kind == "look":         # the games on the page it read, and not what it said of them
        out["cards"] = sorted(row.get("answers") or {})
    return out


def read(paths, must):
    """Every row that is read of these files, in order. A file that is missing, empty or
    has a line nobody can read is an answer to nothing. So is one without a single `must`
    row: a file of results alone came back as an empty list, the same as a record that is
    switched off, and nothing was asked of it (the owner's reviewer, 2026-12-28)."""
    if not paths:
        raise Unclear("the record is not there")
    out = []
    for path in paths:
        try:
            with open(path, encoding="utf-8") as fh:
                lines = [(n, line) for n, line in enumerate(fh, 1) if line.strip()]
        except OSError as exc:
            raise Unclear("{} cannot be read ({})".format(os.path.basename(path), type(exc).__name__))
        if not lines:
            raise Unclear("{} is empty".format(os.path.basename(path)))
        for n, line in lines:
            try:
                row = project(json.loads(line))
            except (ValueError, AttributeError, TypeError) as exc:
                raise Unclear("{} line {} cannot be read ({})".format(os.path.basename(path), n, type(exc).__name__))
            except Unclear as exc:
                raise Unclear("{} line {}: {}".format(os.path.basename(path), n, exc))
            if row:
                out.append(row)
    if not any(r["type"] == must for r in out):
        raise Unclear("no {} row in {}".format(must, ", ".join(map(os.path.basename, paths))))
    return out


# --------------------------------------------------------------- the schedule

def instant(stamp):
    try:
        when = datetime.datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        when = None
    if when is None or when.tzinfo is None:
        raise Unclear("{!r} is not a time".format(stamp))
    return when


def event(raw):
    """One ESPN event as {id, day, start, names, off, raw}. One that cannot be read makes
    the answer it came in unusable: leaving it out would make it a game nobody missed."""
    try:
        comp = raw["competitions"][0]
        # ESPN gives a foreign club in the NBA's preseason no abbreviation (Melbourne, October
        # 2025). Refusing that game would refuse the whole month, every day of it.
        preseason = (raw.get("season") or {}).get("type") == 1
        clubs = {c["homeAway"]: {c["team"].get("abbreviation", "?") if preseason else c["team"]["abbreviation"]} for c in comp["competitors"]}
        start, state = instant(raw["date"]), (raw.get("status") or comp["status"])["type"]["name"]
        if set(clubs) != {"home", "away"} or not raw["id"] or not state:
            raise KeyError("a club, id or status")
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise Unclear("ESPN sent a game nobody can read ({}: {})".format(type(exc).__name__, exc))
    return {"id": str(raw["id"]), "day": slate_clock.eastern_date(start), "start": start, "names": clubs,
            "off": state in CALLED_OFF, "raw": raw}


def events(payload, what):
    """{id: event} of a scoreboard answer. An answer that is not a scoreboard raises: an
    error page with HTTP 200 must not read as an empty day."""
    if not isinstance(payload, dict) or not isinstance(payload.get("events"), list) or not payload.get("leagues"):
        raise Unclear(what + ": the answer is not a scoreboard")
    try:
        return {e["id"]: e for e in map(event, espn_dates.checked_events(payload, what=what))}
    except RuntimeError as exc:
        raise Unclear(str(exc))


# UNKNOWN IS NOT EXCLUDED. fetchers.nba.is_counted_game and cfb._is_fbs_matchup answer False to
# a game whose kind the feed left out, which is right for a builder: it takes no game it is
# not sure of. Here it hid a game and every record of it (the owner's reviewer, 2026-12-28).
# These are the kinds ESPN gave 1,974 NBA games of October 2025 to December 2026.
NBA_NOT_COUNTED = {1, 3, 5}             # season.type: preseason, playoffs, play-in
NBA_SPECIAL = {"4", "39"}               # competition type in the regular season: All-Star, Cup final
OUTSIDE_FBS = {"fcs", "ii", "iii"}      # cfbfastR also writes NA


def counts_nba(raw):
    """True, False, or None when ESPN does not say what kind of game it is."""
    if nba.is_counted_game(raw):
        return True
    season, kind = (raw.get("season") or {}).get("type"), str((raw["competitions"][0].get("type") or {}).get("id"))
    return False if season in NBA_NOT_COUNTED or (season == nba.REGULAR_SEASON_TYPE and kind in NBA_SPECIAL) else None


def counts_cfb(row):
    """The same for a cfbfastR row. One club known to be outside the FBS settles it."""
    if cfb._is_fbs_matchup(row):
        return True
    return False if {row.get("home_division"), row.get("away_division")} & OUTSIDE_FBS else None


def second(sport, rows):
    """{ESPN id: {day, key, names, counted}} from nflverse's or cfbfastR's season. `key` is
    the id the site's own records use: nflverse's for the NFL (nfl_grading's mapping)."""
    out = {}
    if sport == "nfl":
        espn = {game: eid for eid, game in nfl_grading._by_espn_id(rows).items()}
        for r in rows:
            out[espn.get(r.get("game_id")) or "nflverse " + str(r.get("game_id"))] = {
                "day": r.get("gameday"), "key": r.get("game_id"), "counted": True,
                "names": {"home": {r.get("home_team")}, "away": {r.get("away_team")}}}
        return out
    for r in rows:
        names = {k: {r.get(k + "_team"), (team_meta.get_team_meta("cfb", r.get(k + "_team")) or {}).get("abbr")} - {None} for k in ("home", "away")}
        out[str(r.get("game_id"))] = {"day": cfb.et_date(r.get("start_date")), "key": str(r.get("game_id")), "names": names, "counted": counts_cfb(r)}
    return out


def outside(sport, e):
    """Whether a game the second source does not know is one no record is about."""
    kind = ((e["raw"]["competitions"][0].get("type") or {}).get("abbreviation") or "").upper()
    return (e["raw"].get("season") or {}).get("type") == 1 or kind == "ALLSTAR"


def slate(sport, day, listed, other, locate):
    """({id: game}, [note]): every game of `day`, each with `counted`, `off`, `key` and
    `names`. `listed` is ESPN's answer for the day, `other` the second source, `locate(id)`
    ESPN's own word on one game. Raises Unclear when the two differ and that word does not
    explain it. ESPN's day wins, as it does for every grader here."""
    today, notes, out = {i: e for i, e in listed.items() if e["day"] == day}, [], {}
    for gid in sorted(i for i, g in other.items() if g["day"] == day and g["counted"] is not False and i not in today):
        found = None if gid.startswith("nflverse ") else locate(gid)
        if found is None or (found["day"] == day and not found["off"]):
            raise Unclear("{} is on the second schedule and not in ESPN's answer: a short answer".format(gid))
        notes.append("{} {}".format(gid, "was called off" if found["off"] else "moved to " + found["day"]))
    for gid, e in today.items():
        g = other.get(gid)
        if sport == "nba":
            counted = counts_nba(e["raw"])
            if g is None:
                raise Unclear("{} is in ESPN's day and not in its month".format(gid))
            if counted is None:
                raise Unclear("ESPN does not say what kind of game {} is, so nor whether it counts".format(gid))
            if g["counted"] is not None and g["counted"] != counted:
                raise Unclear("ESPN's day and month differ on what kind of game {} is".format(gid))
        elif g is None and outside(sport, e):
            counted = False
        elif g is None or g["counted"] is None:
            raise Unclear("{} is in ESPN's answer and the second schedule cannot say whether it counts".format(gid))
        else:
            counted = g["counted"]
        # nflverse names NFL clubs its own way (WAS, LA), and so do all three records.
        names = g["names"] if sport == "nfl" and g else {k: e["names"][k] | (g["names"][k] if g else set()) for k in ("home", "away")}
        out[gid] = {"id": gid, "key": (g or {}).get("key") or gid, "day": day, "start": e["start"], "names": names, "off": e["off"], "counted": counted}
        if not counted:
            notes.append("{} is not a game these records count".format(gid))
    return out, notes


# -------------------------------------------------------------- the questions

def same_clubs(row, names):
    return row["home"] in names["home"] and row["away"] in names["away"]


def stranger(row, start, day, games, locate, names, notes):
    """What is wrong with a row written for `day`, or None. Its game has to be one of that
    day's that counts, between those two clubs, or one ESPN says has moved or is off since.
    `start` is what the row itself says: a game that moved LATER was on `day` when its row
    was written, and another day's game put in its place was not."""
    if slate_clock.eastern_date(instant(start)) != day:
        return "is for a game that was never on that day: its own start is {}".format(start)
    g = games.get(row["id"])
    if g:
        if not same_clubs(row, g["names"]):
            return "names {} @ {}, and that game is {} @ {}".format(row["away"], row["home"], *("/".join(sorted(g["names"][k])) for k in ("away", "home")))
        if not g["counted"]:
            return "is for a game this record does not count"
        return None
    found = locate(row["id"])
    if found is None:
        return "is for a game ESPN does not know"
    known = names(row["id"], found)
    if not same_clubs(row, known):
        return "is for another game than the one its id names"
    if found["day"] == day and not found["off"]:
        raise Unclear("{} is a game of {} and is not in ESPN's answer for it: a short answer".format(row["id"], day))
    notes.append("{} has a row and {}".format(row["id"], "was called off" if found["off"] else "has moved to " + found["day"]))
    return None


def written_twice(rows):
    return sorted(i for i, n in collections.Counter(r["id"] for r in rows).items() if n > 1)


def none(missing, games, what):
    """One fault for all the games that lack a row: GitHub shows ten a step."""
    return ["{} of {} games have no {}: {}".format(len(missing), sum(g["counted"] and not g["off"] for g in games.values()), what, ", ".join(missing))] if missing else []


def check_forward(sport, day, games, rows, locate, names):
    """(faults, notes) for the forward test's morning record."""
    mine = [r for r in rows if r["type"] == "prediction" and r["sport"] == sport and r["slot"] == "morning" and not r["pilot"]]
    today, faults, notes, missing = [r for r in mine if r["slate_date"] == day], [], [], []
    ever = collections.defaultdict(list)
    for r in mine:
        ever[r["id"]].append(r)
    for gid in sorted({r["id"] for r in today if len(ever[r["id"]]) > 1}):
        faults.append("{} has {} morning rows, and a game has one".format(gid, len(ever[gid])))
    for r in today:
        wrong = stranger(r, r["start"], day, games, locate, names, notes)
        if wrong:
            faults.append("the row {} {}".format(r["key"], wrong))
        elif instant(r["predicted_at"]) >= instant(r["start"]):
            faults.append("{} was written at or after its start".format(r["id"]))
    for gid, g in sorted(games.items()):
        if not g["counted"] or any(r["slate_date"] == day for r in ever[gid]):
            continue
        if g["off"]:
            notes.append("{} was called off and has no row: not judged".format(gid))
            continue
        before = [r for r in ever[gid] if r["slate_date"] < day and same_clubs(r, g["names"])]
        if before:
            notes.append("{} was predicted for {} and has moved: a game is written once".format(gid, before[-1]["slate_date"]))
        else:
            missing.append(gid)
    return faults + none(missing, games, "morning prediction"), notes


def bought_at(sport, day, rows):
    """The purchases of that morning that worked, and how many were tried."""
    runs = [r for r in rows if r["type"] == "run" and r["sport"] == sport and r["capture_date"] == day]
    return [r for r in runs if not r["failed"]], len(runs)


def check_decisions(sport, day, games, rows, prices, locate, names):
    """(faults, notes) for the Picks record. TWO QUESTIONS, and a yes to the first is not one
    to the second:

      1. Is there a primary decision for every game?
      2. Does it come from the page that went up with the morning's prices? The recorder marks
         the first page IT read as primary. If the 5 AM page was never read, the 7 AM one is
         marked instead and nothing is missing by the first question. And a page put up just
         before the purchase is no evidence of the one after it. What is on file: when
         each page was built and went up, which purchase its cards rest on, and the
         recorder's own `look` at that purchase (decision_log.looks)."""
    mine = [r for r in rows if r["type"] == "decision" and r["sport"] == sport and r["primary"] and r["slate"] == day]
    faults, notes = ["{} has more than one primary decision".format(i) for i in written_twice(mine)], []
    for r in mine:
        wrong = stranger(r, r["start"], day, games, locate, names, notes)
        if wrong:
            faults.append("the row {} {}".format(r["key"], wrong))
        elif instant(r["seen_at"]) >= instant(r["start"]):
            faults.append("{} was written at or after its start".format(r["id"]))
    have = {r["id"]: r for r in mine}
    due = [g for g in games.values() if g["counted"] and not g["off"]]
    notes += ["{} was called off and has no decision: not judged".format(g["key"]) for g in games.values() if g["counted"] and g["off"] and g["id"] not in have]
    faults += none(sorted(g["key"] for g in due if g["id"] not in have), games, "primary decision")
    if not due:
        return faults, notes
    bought, _ = bought_at(sport, day, prices)
    if not bought:
        return faults, notes + ["whether the morning's page was read cannot be told: no purchase to set it beside"]
    stamp = bought[0]["captured_at"]
    paid = instant(stamp)

    def in_time(up):
        return bool(up) and paid <= instant(up) <= paid + line_shop.QUOTE_TTL
    late = [r for i, r in have.items() if i in games and not (r["published_at"] and instant(r["published_at"]) <= paid + line_shop.QUOTE_TTL)]
    if late:
        when = sorted({r["published_at"] or "an unknown time" for r in late})
        faults.append("the first page on record is not the morning's for {} of {} games: it went up at {}, and the prices were bought at {} and good for 15 minutes".format(
            len(late), len(due), ", ".join(when), stamp))
    early = [i for i, r in have.items() if i in games and r["published_at"] and instant(r["published_at"]) < paid]
    if early:
        notes.append("the first page on record went up before the purchase for {} of {} games".format(len(early), len(due)))
    looks = [r for r in rows if r["type"] == "look" and r["check"] == "{}|{}".format(sport, stamp)]
    if not looks:
        faults.append("no page with the morning's prices was ever read (no `look` row)")
    elif looks[-1]["missed"]:
        faults.append("the page with the morning's prices was replaced before anybody read it")
    else:
        # WHAT PROVES THAT THE PURCHASE'S PAGE WAS READ, for each game. The look, when it was
        # at that page and does not list the game as absent. Or a decision row from that
        # page: up in time and carrying the purchase, which one card resting
        # on it shows for all of them (a card DraftKings has moved past
        # rests on none). NOT that a primary exists: one from a page put up a minute
        # before the purchase passed for proof (the owner's reviewer, 2026-12-28).
        look, absent = looks[-1], looks[-1]["absent"] or {}
        its_page = in_time(look["published_at"]) and bool(look["complete"] or absent)
        fresh = [r for r in rows if r["type"] == "decision" and r["sport"] == sport and in_time(r["published_at"])
                 and set(r["rests_on"]) <= {stamp}]
        pages = {r["published_at"] for r in fresh if r["rests_on"]}
        by_row = {r["id"]: r["published_at"] for r in fresh if r["slate"] == day and r["published_at"] in pages}
        left, elsewhere = [], 0
        for g in sorted((g for g in due if g["id"] in have), key=lambda g: g["key"]):
            if its_page and g["key"] in look["cards"] and g["key"] not in absent:
                continue
            if g["id"] in by_row and by_row[g["id"]] != look["published_at"]:
                elsewhere += 1
            else:
                left.append("{} ({})".format(g["key"], absent.get(g["key"], "not on the page the look was at" if its_page else "the look was at another page")))
        if left:
            faults.append("nothing on record shows the page with the morning's prices for {} of {} games: {}".format(len(left), len(due), ", ".join(left)))
        if elsewhere:
            # The look can be at a LATER page than the primary's (2026-12-23, the day looks began).
            notes.append("the recorder's look was at a later page than the one with the morning's prices, which is on record ({} games)".format(elsewhere))
        elif not left and not look["complete"]:
            notes.append("the morning's page is short only of games on other days")
    return faults, notes


def check_prices(sport, day, games, rows, locate, names):
    """(faults, notes) for the morning's paid prices. A run that worked is not enough, and
    neither is a match on tomorrow's game: the same answer prices a week of football."""
    due = {i: g for i, g in games.items() if g["counted"] and not g["off"]}
    bought, tried = bought_at(sport, day, rows)
    faults, notes = [], []
    if not due and not bought:
        return faults, notes
    if not bought:
        return ["no purchase worked ({} tried)".format(tried) if tried else "no purchase was tried"], notes
    if len(bought) > 1:
        faults.append("prices were bought {} times, and a morning buys once".format(len(bought)))
    snaps = [r for r in rows if r["type"] == "snapshot" and r["sport"] == sport and r["capture_date"] == day]
    stamps = {r["captured_at"] for r in bought}
    if any(s["captured_at"] not in stamps for s in snaps):
        faults.append("prices are on file that no purchase accounts for")
    for stamp in sorted(stamps):
        now = [s for s in snaps if s["captured_at"] == stamp]
        for what, ids in (("game", [s["game"]["id"] for s in now]), ("sportsbook listing", [s["event"] for s in now])):
            faults += ["{} {} is priced twice in one answer".format(what, i) for i, n in sorted(collections.Counter(ids).items(), key=str) if i and n > 1]
    matched = set()
    for s in snaps:
        game = s["game"]
        if game["game_date"] != day:
            continue                    # another day's game: no evidence for this one
        wrong = stranger(game, game["start_utc"], day, games, locate, names, notes)
        if wrong:
            faults.append("the prices for {} {}".format(game["id"], wrong))
        elif s["captured_at"] in stamps and {"draftkings", s["reference"]} <= set(s["prices"]) and game["id"] in due and instant(s["captured_at"]) < due[game["id"]]["start"]:
            matched.add(game["id"])
    short = sorted(due[i]["key"] for i in set(due) - matched)
    if due and not matched:
        faults.append("the purchase priced none of the day's {} games ({} of other days)".format(len(due), sum(s["game"]["game_date"] != day for s in snaps)))
    elif short:
        notes.append("{} of {} games were not priced in full: {}".format(len(short), len(due), ", ".join(short)))
    return faults, notes


# --------------------------------------------------------------------- the run

class Feeds:
    """The free schedules. Everything is asked for again before it is given up."""

    def __init__(self, session=None, sleep=time.sleep):
        self.session, self.sleep, self.kept = session or requests.Session(), sleep, {}

    def again(self, name, call):
        """`call()`, tried again after each of WAITS. What failed is remembered too, so
        the same question is waited for once."""
        if name not in self.kept:
            for wait in WAITS + (None,):
                try:
                    self.kept[name] = call()
                    break
                except Exception as exc:  # noqa: BLE001 -- turned into Unclear, which is red
                    self.kept[name] = Unclear("{}: {}: {}".format(name, type(exc).__name__, str(exc)[:200]))
                    if wait is not None:
                        self.sleep(wait)
        if isinstance(self.kept[name], Unclear):
            raise self.kept[name]
        return self.kept[name]

    def scoreboard(self, sport, dates):
        def call():
            params = {"dates": dates, "limit": espn_dates.SCOREBOARD_LIMIT, **({"groups": 80} if sport == "cfb" else {})}
            got = self.session.get(SITE.format(LEAGUES[sport], "scoreboard"), params=params, timeout=20)
            got.raise_for_status()
            return events(got.json(), "{} scoreboard {}".format(sport, dates))
        return self.again("{} scoreboard {}".format(sport, dates), call)

    def second(self, sport, day):
        rows = []
        if sport == "nfl":
            season = nfl.season_for_date(day)
            rows = self.again("nflverse schedule {}".format(season), lambda: nfl.get_schedule(self.session, season))
        elif sport == "cfb":
            season = cfb.season_for_date(day)
            rows = self.again("cfbfastR schedule {}".format(season), lambda: cfb.get_schedule(self.session, season))
        if rows:
            return second(sport, rows)
        # The NBA has no second source, and a football season not yet published has none
        # either. ESPN's month is another question to the same host: better than nothing, and
        # it cannot say which college games count, so those are left as unknown.
        first = datetime.date.fromisoformat(day)
        months = espn_dates.month_keys(first, first + datetime.timedelta(days=1))
        return {i: {"day": e["day"], "key": i, "names": e["names"], "counted": counts_nba(e["raw"]) if sport == "nba" else None}
                for m in months for i, e in self.scoreboard(sport, m).items()}

    def locate(self, sport, gid):
        """ESPN's own word on one game, or None when it knows no such game."""
        if not str(gid).isdigit():
            return None

        def call():
            got = self.session.get(SITE.format(LEAGUES[sport], "summary"), params={"event": gid}, timeout=20)
            if got.status_code in (400, 404):
                return None
            got.raise_for_status()
            head = got.json()["header"]
            comp = head["competitions"][0]
            if str(head["id"]) != str(gid):
                raise Unclear("asked about {} and told about {}".format(gid, head["id"]))
            return event({"id": head["id"], "date": comp["date"], "competitions": [comp]})
        return self.again("{} game {}".format(sport, gid), call)


def look(sport, day, feeds, forward, decisions, prices):
    """[(record, faults, notes)] for one league and day. Any part can be an Unclear, given in
    place of the rows or raised here, and costs only the questions that need it. ONLY None
    means switched off, and it is said."""
    try:
        other = feeds.second(sport, day)
        games, said = slate(sport, day, feeds.scoreboard(sport, day.replace("-", "")), other, lambda g: feeds.locate(sport, g))
    except Unclear as exc:
        return [("schedule", ["COULD NOT TELL: {}".format(exc)], [])]
    ids = {g["key"]: i for i, g in other.items() if g["key"]}

    def names(gid, found):
        g = other.get(gid)
        return g["names"] if sport == "nfl" and g else {k: found["names"][k] | (g["names"][k] if g else set()) for k in ("home", "away")}

    def own(rows):
        """The same rows under ESPN's ids. The NFL's Picks and price rows carry nflverse's."""
        if isinstance(rows, Unclear):
            raise rows
        out = []
        for r in rows or []:     # None: a league whose prices the site does not buy
            if r["sport"] == sport and r["type"] == "decision":
                r = dict(r, id=ids.get(r["id"], r["id"]))
            elif r["sport"] == sport and r["type"] == "snapshot":
                r = dict(r, game=dict(r["game"], id=ids.get(str(r["game"]["id"]), str(r["game"]["id"]))))
            out.append(r)
        return out
    where, out = (lambda g: feeds.locate(sport, g)), [("schedule", [], ["{} games, {} that count".format(len(games), sum(g["counted"] for g in games.values()))] + said)]
    for record, ask in (("forward test", lambda: check_forward(sport, day, games, own(forward), where, names)),
                        ("Picks record", lambda: check_decisions(sport, day, games, own(decisions), own(prices), where, names)),
                        ("morning prices", lambda: check_prices(sport, day, games, own(prices), where, names))):
        if day < SINCE[record]:
            continue
        if (record == "Picks record" and decisions is None) or (record == "morning prices" and prices is None):
            out.append((record, [], ["not asked: the site has this league switched off for it"]))
            continue
        try:
            got = ask()
        except Unclear as exc:
            got = ["COULD NOT TELL: {}".format(exc)], []
        out.append((record,) + tuple(got))
    return out


def load(paths, must):
    try:
        return read(paths, must)
    except Unclear as exc:
        return exc


def watch(days, feeds, forward, decisions, prices, config, out=print):
    """Prints every answer. How many faults there were."""
    faults = 0
    # Asked the way the site asks: a setting that is absent means every league, and not none.
    active, buying = signal_report.configured_game_sports(config), line_shop.settings(config)["sports"]
    for day in days:
        for sport in LEAGUES:
            for record, wrong, notes in look(sport, day, feeds, forward, decisions if active is None or sport in active else None, prices if sport in buying else None):
                out("{} {} {}: {}{}".format(day, sport.upper(), record, "FAULT" if wrong else "ok", " ({})".format("; ".join(notes)) if notes else ""))
                for w in wrong:
                    out("::error title={} {} {}::{}".format(day, sport.upper(), record, w))
                faults += len(wrong)
    return faults


def finished(now, back=DAYS_BACK):
    """The last `back` Eastern days that are over, oldest first."""
    today = datetime.date.fromisoformat(slate_clock.eastern_date(now))
    return [(today - datetime.timedelta(days=i)).isoformat() for i in range(back, 0, -1)]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--forward", required=True, help="a checkout of claude/forward-test-data")
    p.add_argument("--root", default=ROOT, help="a checkout of main")
    p.add_argument("--days", nargs="*", help="Eastern days, instead of the last two that are over")
    args = p.parse_args(argv)
    with open(os.path.join(args.root, "config.yaml"), encoding="utf-8") as fh:
        config = yaml.safe_load(fh)
    days = args.days or finished(datetime.datetime.now(datetime.timezone.utc))
    faults = watch(days, Feeds(), load([os.path.join(args.forward, "live", "predictions.jsonl")], "prediction"),
                   load(sorted(glob.glob(os.path.join(args.root, "data", "decisions", "*.jsonl"))), "decision"),
                   load([os.path.join(args.root, "data", "line_prices.jsonl")], "run"), config)
    print("record watch: {} for {}".format("{} fault{}".format(faults, "" if faults == 1 else "s") if faults else "nothing missing", ", ".join(days)))
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
