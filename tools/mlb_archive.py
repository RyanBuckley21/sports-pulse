"""Acquire only scores and team relief pitch counts from MLB's public archive."""

import collections
import datetime
import json
import time
from pathlib import Path

import requests


def fetch():
    url = "https://statsapi.mlb.com/api/v1/"
    s = requests.Session()

    def get(endpoint, **params):
        response = s.get(url + endpoint, params=params, timeout=40)
        response.raise_for_status()
        return response.json()

    data = get(
        "schedule",
        sportId=1,
        startDate="2026-07-20",
        endDate="2026-10-31",
        hydrate="linescore",
        fields="dates,games,gameType,gamePk,officialDate,linescore,innings,num,home,away,runs,teams,team,id,venue",
    )
    games = {}
    pitched = collections.Counter()
    for day in data["dates"]:
        for g in day["games"]:
            innings = g.get("linescore", {}).get("innings", [])
            if len(innings) < 5 or any(
                "runs" not in i[k] for i in innings[:5] for k in ["home", "away"]
            ):
                continue
            date = g["officialDate"]
            entry = dict(date=date, venue=g["venue"]["id"])
            for k in ("home", "away"):
                team = g["teams"][k]["team"]["id"]
                entry[k] = team
                entry[k + "_f5"] = sum(i[k]["runs"] for i in innings[:5])
                pitched[date, team, g["gameType"]] += 1
            games[str(g["gamePk"])] = entry
    # The only archived price window starts Sep 25. Skip needless earlier requests.
    work = collections.defaultdict(dict)
    for date, kind in sorted({(d, k) for d, t, k in pitched if d >= "2026-09-22"}):
        time.sleep(0.25)
        d = datetime.date.fromisoformat(date).strftime("%m/%d/%Y")
        stats = get(
            "stats",
            stats="byDateRange",
            group="pitching",
            season=2026,
            startDate=d,
            endDate=d,
            sportIds=1,
            gameType=kind,
            limit=1000,
            playerPool="ALL",
            fields="stats,totalSplits,splits,stat,gamesPlayed,gamesStarted,numberOfPitches,team,id",
        )
        rows = stats.get("stats") or []
        if not rows:
            continue
        rows = rows[0]["splits"]
        counts = collections.Counter()
        starts = collections.Counter()
        for r in rows:
            team = r.get("team", {}).get("id")
            stat = r["stat"]
            starts[team] += stat["gamesStarted"]
            if not stat["gamesStarted"]:
                counts[team] += stat["numberOfPitches"]
        for day, t, k in pitched:
            if (day, k) == (date, kind) and starts[t] == pitched[day, t, k]:
                work[day][t] = counts[t]
    for entry in games.values():
        d = datetime.date.fromisoformat(entry["date"])
        if entry["date"] < "2026-09-25":
            continue
        for side in ("home", "away"):
            team = entry[side]
            days = [(d - datetime.timedelta(days=i)).isoformat() for i in (1, 2, 3)]
            values = [
                work[day].get(team)
                if any((day, team, k) in pitched for k in ("R", "F", "D", "L", "W"))
                else 0
                for day in days
            ]
            if None not in values:
                entry[side + "_relief"] = sum(values)
    return games


if __name__ == "__main__":
    data = fetch()
    print(len(data), sum("home_relief" in g and "away_relief" in g for g in data.values()))
    Path("data/mlb_replay_2026.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")
