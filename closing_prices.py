"""Closing prices the forward test's log does not have, read again. FREE: ESPN's own
record of DraftKings' last price before the start, which it keeps after the game.

WHY. Every report that says a bet "beat the close" needs that price. The forward test
collects them once a day and looks back three days, so a longer outage loses them for
good, and an average over the ones that happen to be known is an average of a sample
nobody chose (owner's reviewer, 2026-12-22). So before a report is written, the games it
needs and has no closing price for are asked for once more. What is still missing is
counted beside every average.

SAME SOURCE, SAME RULE as the forward test (collect/sources.py on its branch): only a
number ESPN calls the close, from DraftKings, with both sides.

THE REGISTERED TESTS OF BETTING RULES DO NOT GET THESE. They were filed as reading the
forward test's log, and still do (learning_report.build).

data/closing_prices.jsonl is append-only. The forward test's own number wins where both
have one."""

import datetime
import json
import os

import espn_odds
import parlay_boost
import slate_clock

ROOT = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(ROOT, "data", "closing_prices.jsonl")
CORE = "https://sports.core.api.espn.com/v2/sports/{}/leagues/{}/events/{}/competitions/{}/odds"
MOST = 60           # games asked for in one run; the next run asks for the rest
UTC = datetime.timezone.utc


def load(path=PATH):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def append(rows, path=PATH):
    if rows:
        with open(path, "a", encoding="utf-8") as fh:
            for row in rows:
                fh.write(json.dumps(row, sort_keys=True) + "\n")


def key(sport, gid, day, home):
    """As learning_report.closes names a game: the NFL's by day and home club."""
    return ("nfl", day, home) if sport == "nfl" else (sport, str(gid))


def known(folder, rows=None):
    """{game: (home, away)}, the no-vig chances at the close, from both logs."""
    import learning_report
    mine = {}
    for r in load() if rows is None else rows:
        fair = parlay_boost.no_vig(r["home_close"], r["away_close"])
        if fair:
            mine[key(r["sport"], r["id"], r["day"], r["home"])] = fair
    return {**mine, **learning_report.closes(folder)}


def missing(games, shut):
    """The finished games among `games` (decision_log.games) with no closing price."""
    out = []
    for g in games:
        gid = g["key"].split("|", 1)[1]
        if g["result"] and g["result"]["status"] == "final" and key(g["sport"], gid, g["slate"], g["home"]) not in shut:
            out.append({"sport": g["sport"], "id": gid, "day": g["slate"], "home": g["home"]})
    return out


def _american(node):
    value = str(((node or {}).get("moneyLine") or {}).get("american") or "").strip().upper()
    if value == "EVEN":
        return 100
    try:
        number = int(float(value.replace("+", "")))
    except ValueError:
        return None
    return number if abs(number) >= 100 else None


def closing(payload):
    """(home, away) at DraftKings' close, or None. A live book's "close" is the final
    whistle, and half a price is no price."""
    for item in payload.get("items") or ():
        name = ((item.get("provider") or {}).get("name") or "").lower().replace(" ", "")
        if "draftkings" in name and "live" not in name:
            pair = tuple(_american((item.get(side) or {}).get("close")) for side in ("homeTeamOdds", "awayTeamOdds"))
            if all(pair):
                return pair
    return None


def _event(events, game):
    """(the finished event of one of our games or None, how many of the day's could not be
    read). An NFL id of ours is nflverse's, so that game is found by its day and its home
    club.

    EACH EVENT IS READ BY ITSELF (2026-12-23, found by the owner's reviewer). One with an
    empty `competitions`, of a game nobody had asked about, ended the whole reading, and with
    it every report that was about to be written. It is that event's loss. One of ours that
    cannot be read is not guessed at: the game stays without a closing price, is said to, and
    is asked for again before the next report."""
    import learning_report
    unread = 0
    for e in events:
        try:
            clubs = {c["homeAway"]: c["team"]["abbreviation"] for c in e["competitions"][0]["competitors"]}
            day = str(slate_clock.eastern_date(datetime.datetime.fromisoformat(e["date"].replace("Z", "+00:00"))))
            mine = str(e["id"]) == game["id"] if game["sport"] != "nfl" else (day, learning_report._CLUB.get(clubs["home"], clubs["home"])) == (game["day"], game["home"])
            if mine and e["status"]["type"]["completed"]:
                return e, unread
        except Exception:  # noqa: BLE001 -- counted, and said if ours is not found
            unread += 1
    return None, unread


def reread(session, games, now):
    """(new rows, notes) for up to MOST of these games. Never raises: what could not be
    read is said, and asked for again by the next run."""
    rows, notes, boards = [], [], {}
    for game in games[:MOST]:
        name, at = "{}|{}".format(game["sport"], game["id"]), (game["sport"], game["day"])
        if at not in boards:
            boards[at] = espn_odds._fetch_events(session, *at[:1], [at[1]])
        event, unread = _event(boards[at], game)
        if event is None:
            notes.append(name + ": not among that day's finished games" + (", of which {} could not be read".format(unread) if unread else ""))
            continue
        try:
            family, league = espn_odds.LEAGUE_PATHS[game["sport"]].split("/")
            answer = session.get(CORE.format(family, league, event["id"], event["id"]), params={"limit": 50}, timeout=30)
            answer.raise_for_status()
            pair = closing(answer.json())
        except Exception as exc:  # noqa: BLE001 -- one game's outage is one game's
            notes.append("{}: {}: {}".format(name, type(exc).__name__, str(exc)[:120]))
            continue
        if not pair:
            notes.append(name + ": ESPN has no DraftKings close for it")
            continue
        rows.append({"type": "close", "schema": 1, "sport": game["sport"], "id": game["id"], "day": game["day"], "home": game["home"], "event": str(event["id"]),
                     "home_close": pair[0], "away_close": pair[1], "source": "espn_core_odds", "read_at": now.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")})
    if len(games) > MOST:
        notes.append("{} more next time".format(len(games) - MOST))
    return rows, notes


def fill(games, folder, now, session=None):
    """`known`, after asking once more for what these games lack. Used just before a
    report is written, so nothing is asked for on a day without one."""
    shut = known(folder)
    want = missing(games, shut)
    if not want:
        return shut
    import requests
    rows, notes = reread(session or requests.Session(), want, now)
    append(rows)
    print("closing prices: {} missing, {} read again{}".format(len(want), len(rows), ". " + "; ".join(notes[:8]) if notes else ""))
    if len(rows) < len(want):
        print("::warning title=Closing prices::still not known, and asked for again before the next report: " + ", ".join(sorted("{sport}|{id}".format(**g) for g in want if not any((r["sport"], r["id"]) == (g["sport"], g["id"]) for r in rows))))
    return known(folder)
