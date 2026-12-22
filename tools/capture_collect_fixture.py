"""Capture tools/verify/collect_fixture.json from the live free feeds, trimmed
to the fields collect/ reads. Run by hand; never by CI."""

import json

import requests

from collect import sources

S = requests.Session()


def injuries(sport, clubs, per_club=4):
    payload = sources.get_json(S, sources.SITE.format(sport) + "injuries")
    out = []
    for team in payload["injuries"]:
        rows = []
        for r in team["injuries"]:
            a = r["athlete"]
            if (a.get("team") or {}).get("abbreviation") not in clubs or len(rows) >= per_club:
                continue
            d = r.get("details") or {}
            rows.append({"status": r["status"], "date": r["date"], "shortComment": r.get("shortComment"),
                         "details": {k: d[k] for k in ("fantasyStatus", "type", "returnDate") if k in d},
                         "athlete": {"displayName": a["displayName"], "links": [{"href": a["links"][0]["href"]}],
                                     "position": {"abbreviation": a["position"]["abbreviation"]},
                                     "team": {"abbreviation": a["team"]["abbreviation"]}}})
        if rows:
            out.append({"injuries": rows})
    return {"injuries": out}


def chart(sport, team):
    c = sources.get_json(S, sources.SITE.format(sport) + "teams/{}/depthcharts".format(team))
    return {"team": {"abbreviation": c["team"]["abbreviation"]}, "depthchart": [
        {"positions": {k: {"athletes": [{"displayName": a["displayName"]} for a in v["athletes"]]}
                       for k, v in d["positions"].items() if k in ("qb", "pg", "sg", "c", "rb")}}
        for d in c["depthchart"]]}


def books(sport, league, event):
    j = sources.get_json(S, sources.CORE.format(sport, league, event, event) + "odds", limit=50)
    keep = lambda t: {p: {"moneyLine": {"american": ((t.get(p) or {}).get("moneyLine") or {}).get("american")}}  # noqa: E731
                      for p in ("open", "close", "current") if p in t}
    return {"items": [{"provider": {"name": i["provider"]["name"]}, "homeTeamOdds": keep(i["homeTeamOdds"]),
                       "awayTeamOdds": keep(i["awayTeamOdds"])} for i in j["items"]]}


def table(url, want, fields):
    return [{k: r[k] for k in fields} for r in sources.get_csv(S, url) if want(r)]


if __name__ == "__main__":
    rel = sources.NFLVERSE
    roster = sources.get_json(S, sources.CORE.format("football", "nfl", 401873133, 401873133)
                              + "competitors/15/roster")
    fixture = {
        "nba_injuries": injuries("basketball/nba", ("ATL", "BOS", "DEN")),
        "nfl_injuries": injuries("football/nfl", ("NE", "JAX"), 12),
        "nba_depth": chart("basketball/nba", 13), "nfl_depth": chart("football/nfl", 17),
        "nba_books": books("basketball", "nba", 401810278),
        "cfb_books": books("football", "college-football", 401525434),
        "roster": {"entries": [{"playerId": e["playerId"], "valid": e["valid"]} for e in roster["entries"]]},
        "designations": table(rel + "injuries/injuries_2026.csv",
                              lambda r: r["team"] in ("JAX", "NE") and r["week"] in ("14", "15"),
                              ("team", "gsis_id", "full_name", "position", "week", "report_status",
                               "report_primary_injury", "practice_status")),
        "rosters": table(rel + "weekly_rosters/roster_weekly_2026.csv",
                         lambda r: r["team"] in ("NE", "ATL") and r["week"] == "15"
                         and r["position"] in ("QB", "TE"),
                         ("team", "gsis_id", "full_name", "position", "week", "status")),
        "schedule": table(sources.SCHEDULE, lambda r: r["season"] == "2026" and r["week"] in ("15", "16")
                          and r["home_team"] in ("KC", "NE", "HOU", "PHI"),
                          ("game_id", "season", "week", "gameday", "home_team", "away_team", "home_score",
                           "home_qb_id", "home_qb_name", "away_qb_id", "away_qb_name"))}
    with open("tools/verify/collect_fixture.json", "w", encoding="utf-8") as fh:
        json.dump(fixture, fh, indent=1, sort_keys=True)
    print({k: len(json.dumps(v)) for k, v in fixture.items()})
