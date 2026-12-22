"""What each free source says, parsed. Fetching is separate so a test can serve
captured answers. Nothing here costs money or needs a key."""

import csv
import email.utils
import io

import espn_odds
from collect import store

SITE = "https://site.api.espn.com/apis/site/v2/sports/{}/"
CORE = "https://sports.core.api.espn.com/v2/sports/{}/leagues/{}/events/{}/competitions/{}/"
NFLVERSE = "https://github.com/nflverse/nflverse-data/releases/download/"
SCHEDULE = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"
TIMEOUT = 40
RESERVE = ("RES", "PUP", "NON", "SUS")


def get_json(session, url, **params):
    answer = session.get(url, params=params or None, timeout=TIMEOUT)
    answer.raise_for_status()
    return answer.json()


def get_csv(session, url, times=None):
    """The table at `url`. `times`, a dict, gets the file's own Last-Modified
    under "updated" where the host sends one (GitHub releases do; the schedule's
    raw host does not)."""
    answer = session.get(url, timeout=TIMEOUT)
    answer.raise_for_status()
    if times is not None:
        times["updated"] = updated(answer)
    text = answer.content.decode("utf-8-sig")
    # GitHub has answered 200 with a stub before (843 bytes, 2026-12-22). A
    # table with no rows is a failed answer, not an empty league.
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows:
        raise ValueError("no rows in {}".format(url))
    return rows


def updated(answer):
    try:
        return store.stamp(email.utils.parsedate_to_datetime(answer.headers.get("Last-Modified")))
    except (TypeError, ValueError, AttributeError):
        return None


def nfl_statistics(schedule, players, teams, season):
    """{"game|club": fact} for this season's finished games: is that game's
    player file complete, half written or missing? Complete means the players'
    attempts add up to the club's. The starter of a finished game cannot be
    checked until it is (fetchers.nfl.correct_starters), and nobody has measured
    how long that takes. This does."""
    thrown, whole = {}, {}
    for r in players:
        key = r["week"], r["team"]
        thrown[key] = thrown.get(key, 0) + float(r["attempts"] or 0)
    for r in teams:
        whole[r["week"], r["team"]] = float(r["attempts"] or 0)
    out = {}
    for g in schedule:
        if g["season"] != str(season) or not g["home_score"]:
            continue
        for team in (g["away_team"], g["home_team"]):
            key = g["week"], team
            state = ("missing" if key not in thrown else
                     "complete" if whole.get(key) == thrown[key] else "partial")
            out["{}|{}".format(g["game_id"], team)] = {
                "game": g["game_id"], "team": team, "week": int(g["week"]), "statistics": state}
    return out


def _athlete_id(athlete):
    for link in athlete.get("links") or ():
        parts = str(link.get("href") or "").split("/id/")
        if len(parts) == 2:
            return parts[1].split("/")[0]
    return None


def espn_injuries(payload):
    """{key: fact} from <league>/injuries. "Active" rows are return news, not
    injuries (585 of 800 NFL rows on 2026-12-22), and are left out.

    ESPN's NBA feed knows only Out and Day-To-Day. The league's own report says
    Probable, Questionable or Doubtful; `fantasy` sometimes separates them.
    The written comment is not stored: it is ESPN's prose, and this repository
    is public. The facts in it that matter have their own fields."""
    out = {}
    for team in payload.get("injuries") or ():
        for row in team.get("injuries") or ():
            if row.get("status") == "Active":
                continue
            who = row.get("athlete") or {}
            details = row.get("details") or {}
            club = (who.get("team") or {}).get("abbreviation")
            key = "{}|{}".format(club, _athlete_id(who) or who.get("displayName"))
            out[key] = {
                "team": club, "player": who.get("displayName"),
                "position": (who.get("position") or {}).get("abbreviation"),
                "status": row.get("status"),
                "fantasy": (details.get("fantasyStatus") or {}).get("abbreviation"),
                "injury": details.get("type"), "return_date": details.get("returnDate"),
                "source_time": row.get("date")}
    return out


def depth(payload, positions=None):
    """{position: [names in order]} from a club's depth chart."""
    out = {}
    for chart in payload.get("depthchart") or ():
        for spot, block in (chart.get("positions") or {}).items():
            if positions and spot not in positions:
                continue
            names = [a.get("displayName") for a in block.get("athletes") or ()]
            if names:
                out[spot] = names
    return out


def nfl_designations(rows, week):
    """The league's official report for `week`, as nflverse republishes it."""
    return {"{}|{}".format(r["team"], r["gsis_id"] or r["full_name"]): {
        "team": r["team"], "player": r["full_name"], "position": r["position"], "week": week,
        "status": r["report_status"] or None, "injury": r["report_primary_injury"] or None,
        "practice": r["practice_status"] or None, "source_time": r.get("date_modified") or None}
        for r in rows if r["week"] == str(week)}


def nfl_reserve(rows, week):
    return {"{}|{}".format(r["team"], r["gsis_id"] or r["full_name"]): {
        "team": r["team"], "player": r["full_name"], "position": r["position"], "week": week,
        "status": r["status"]} for r in rows if r["week"] == str(week) and r["status"] in RESERVE}


def nfl_named_starters(rows, season, week):
    """The starters nflverse's schedule names for games NOT YET PLAYED. Its past
    rows are filled in afterwards, and 3% of this season's are wrong
    (fetchers.nfl.correct_starters), so only rows seen here before kickoff can
    ever say how good this is as a forecast."""
    out = {}
    for r in rows:
        if r["season"] == str(season) and r["week"] == str(week) and not r["home_score"]:
            for side in ("away", "home"):
                if r[side + "_qb_id"]:
                    out["{}|{}".format(r["game_id"], r[side + "_team"])] = {
                        "game": r["game_id"], "team": r[side + "_team"], "week": week,
                        "player": r[side + "_qb_name"], "player_id": r[side + "_qb_id"]}
    return out


def nfl_inactives(payload):
    """Players ESPN's game roster marks not valid. Checked against nflverse on
    12 club-games of 2026-12-20: it held every one of the 74 league-listed
    inactives, plus 41 practice-squad, reserve and other names."""
    return sorted(str(e.get("playerId")) for e in payload.get("entries") or () if not e.get("valid"))


def odds(events):
    """{event id: price block} for games not started, at the quoting book."""
    out = {}
    for event in events:
        if ((event.get("status") or {}).get("type") or {}).get("state") != "pre":
            continue
        priced = espn_odds.parse_event(event)
        if priced:
            priced.pop("captured_at", None)       # `seen_at` is the capture time
            out[str(event["id"])] = dict(priced, start=event.get("date"),
                                         name=event.get("shortName"))
    return out


def _american(node, phase):
    value = ((node.get(phase) or {}).get("moneyLine") or {}).get("american")
    if value in (None, "OFF"):
        return None
    if str(value).upper() == "EVEN":
        return 100
    try:
        number = int(float(str(value).replace("+", "")))
    except ValueError:
        return None
    return number if abs(number) >= 100 else None


def closing(payload):
    """[{provider, home_open, away_open, home_close, away_close, basis}] for a
    finished game. Live (in-play) books are left out: their "close" is the final
    whistle. A half-priced book is left out too.

    basis "close" is ESPN's own closing number. Its older rows (college before
    2025) carry only the last price quoted; those say "last quoted"."""
    out = []
    for item in payload.get("items") or ():
        name = (item.get("provider") or {}).get("name") or ""
        if "live" in name.lower():
            continue
        home, away = item.get("homeTeamOdds") or {}, item.get("awayTeamOdds") or {}
        row = {"provider": name}
        for phase in ("open", "close"):
            h, a = _american(home, phase), _american(away, phase)
            row["home_" + phase], row["away_" + phase] = (h, a) if h and a else (None, None)
        row["basis"] = "close"
        if not row["home_close"]:
            h, a = _american(home, "current"), _american(away, "current")
            if h and a:
                row.update(home_close=h, away_close=a, basis="last quoted")
        if row["home_close"]:
            out.append(row)
    return out
