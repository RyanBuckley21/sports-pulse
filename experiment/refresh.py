"""A new season's numbers, from the finished season before it. Nothing is fitted.

    python3 -m experiment.refresh nba --write experiment/frozen/nba_v2.json

Reads last season's free files and the approved version it was played on, and
carries forward what those games say about the clubs and players: ratings, Elo,
passers, player values, the league's average and its home edge. The models, their
weights, the penalties, the carry shares, the cut-offs and the calibration are
copied unchanged (seasons.REFRESH and KEPT say which is which, and seasons.check
refuses a file that moved any of them).

THE SAME RECIPE AS v1. The first files came from experiment/research/ (pandas),
which ran every season from 2009 on to get here. This does the last step of that
alone, on the standard library. PROVED on 2026-12-22 by giving it the numbers the
research had a season EARLIER and the season that followed, and comparing what it
made with the v1 files: experiment/README.md has the result.

IT REFUSES a season that is not over, and one with finished games whose plays or
box scores are missing: carrying half a season forward would look like any other
file. Making a file approves nothing. The owner does that, in versions.json."""

import argparse
import datetime
import json
import sys

from experiment import cfb, model, nba, nfl, seasons
from fetchers import nba as site_nba

EDGE_SEASONS = 5              # the home edge is the mean of the last five seasons'
KEEP_PASSERS = 5              # seasons of a college passer's games kept, as v1 did
MISSING = .01                 # share of finished games that may lack plays or a box score: the research had 0.1%


def rounded(x):
    """Ten figures, as the v1 files were written."""
    if isinstance(x, float):
        return float("%.10g" % x)
    if isinstance(x, (list, tuple)):
        return [rounded(v) for v in x]
    if isinstance(x, dict):
        return {k: rounded(v) for k, v in x.items()}
    return x


def carried(rows, state, edges, half_life=None):
    """({metric: next season's state}, {metric: the five edges}): the season's
    last ratings, centred on the league, its mean and its home edge."""
    now = max(r["t"] for r in rows) + 1
    rated = model.ratings(rows, state, now, half_life)
    played = {r["off"] for r in rows} | {r["dfn"] for r in rows}
    out, home = {}, {}
    for m, s in state.items():
        prior = {}
        for unit in ("O", "D"):
            mine = {t: rated[m][unit][t] for t in played}
            middle = sum(mine.values()) / len(mine)
            prior.update({"{}|{}".format(unit, t): v - middle for t, v in mine.items()})
        values = [(r[m], r["h"]) for r in rows if not model.missing(r.get(m))]
        away = [v * h for v, h in values if h]
        home[m] = (edges[m] + [sum(away) / len(away) if away else 0.0])[-EDGE_SEASONS:]
        out[m] = {"lam": s["lam"], "rho": s["rho"], "mu": sum(v for v, _ in values) / len(values),
                  "hf": sum(home[m]) / len(home[m]), "prior": prior}
    return out, home


def nfl_season(old, edges, season, tables):
    schedule = [g for g in tables["schedule"] if g["season"] == str(season)]
    rows = nfl.rating_rows(tables["team_games"], schedule)
    ratings, home = carried(rows, old["ratings"], edges)
    qb, total, league = old["qb"], {}, [0, 0.0]
    # Nobody is dropped. v1 kept only men who had thrown since 2021, so one who
    # comes back from longer away starts with less than the research gave him
    # (2 of 254 in the proof: 1 and 2 games).
    history = {q: [list(x) for x in v] for q, v in qb["history"].items()}
    for _, club, week, q, n, e in sorted(tables["passes"], key=lambda p: p[2]):
        history.setdefault(q, []).append([season * 100 + week, n, round(e - n * qb["league_mean"], 4)])
        mine = total.setdefault(nfl._club(club), {})
        mine[q] = mine.get(q, 0) + n
        league[0] += n
        league[1] += e
    return {"ratings": ratings, "elo": nfl.elo_table(schedule, old["elo"], season)[1],
            "qb": dict(qb, history=history, last_season=total, league_mean=league[1] / league[0])}, home


def nba_season(old, edges, season, tables):
    decided = tables["decided"]
    rows = nba.rating_rows(decided, nba.box_rates(tables["teams"]), season)
    ratings, home = carried(rows, old["ratings"], edges)
    recent, _ = carried([{k: r[k] for k in ("t", "off", "dfn", "h", "pts")} for r in rows], old["ratings_recent"],
                        {"pts": edges["pts"]}, half_life=45)
    players, league = {}, [0.0, 0.0]
    for (_, _), box in nba.scored(tables["players"])[0].items():
        for a, (minutes, score) in box.items():
            league[0] += minutes
            league[1] += score
            if minutes > 0:
                m, s = players.get(a, (0.0, 0.0))
                players[a] = (m + minutes, s + score)
    return {"ratings": ratings, "ratings_recent": recent, "elo": nba.elo_table(decided, old["elo"]),
            "players": {a: [round(m, 2), round(s, 3)] for a, (m, s) in players.items()},
            "league_gs_per_min": league[1] / league[0]}, home


def cfb_season(old, edges, season, tables):
    games = tables["games"]
    ratings, home = carried(cfb.rating_rows(games, tables["team_games"]), old["ratings"], edges)
    when, passers = {g["id"]: g["t"] for g in games}, {}
    first = (season + 1 - KEEP_PASSERS) * 1000
    for q, v in old["passers"].items():
        passers[q] = [list(x) for x in v if x[0] >= first]
    # The feed named almost no passer in 2026. A season under the floor adds
    # nobody, as in season it moves nothing (cfb.NAMED_FLOOR).
    if (cfb.named_share(tables["team_games"], tables["passes"]) or 0.0) >= cfb.NAMED_FLOOR:
        for gid, club, q, n, e in sorted(tables["passes"], key=lambda p: when.get(p[0], -1)):
            if gid in when:
                passers.setdefault(q, []).append([season * 1000 + when[gid], n, round(e, 4), club])
    return {"ratings": ratings, "elo": cfb.elo_after(games, old["elo"])[1], "passers": {q: v for q, v in passers.items() if v}}, home


SEASON = {"nfl": nfl_season, "nba": nba_season, "cfb": cfb_season}


def played(sport, season, tables):
    """([day of every finished game], [finished games with no plays or box], what
    says the season is not over, or None)."""
    if sport == "nfl":
        games = [g for g in tables["schedule"] if g["season"] == str(season)]
        done = [g for g in games if g["home_score"]]
        bare = [g["game_id"] for g in done for t in ("home_team", "away_team") if (g["game_id"], g[t]) not in tables["team_games"]]
        over = None if any(g["game_type"] == "SB" for g in done) else "the Super Bowl has no score"
        return [g["gameday"] for g in done], bare, over
    if sport == "nba":
        done = tables["decided"]
        boxes = {(str(r["game_id"]), r["team_abbreviation"]) for r in tables["teams"]} & {
            (str(r["game_id"]), r["team_abbreviation"]) for r in tables["players"]}
        count = {}
        for g in done:
            for t in (g["home"], g["away"]):
                count[t] = count.get(t, 0) + 1
        short = sorted(t for t, n in count.items() if n != 82)
        return [g["slate_date"] for g in done], [str(g["id"]) for g in done for t in (g["home"], g["away"]) if (str(g["id"]), t) not in boxes], (
            None if len(count) == 30 and not short else "{} clubs, and not all have 82 games: {}".format(len(count), ", ".join(short[:5])))
    games = [g for g in tables["games"] if g["season"] == season]
    done = [g for g in games if g["margin"] is not None]
    fbs = [g for g in done if cfb.FCS not in (g["home"], g["away"])]
    last = max((g["day"] for g in done), default=None)
    # The title game is in the second half of January.
    ended = last and last >= datetime.date(season + 1, 1, 10) and not any(g["day"] > last for g in games)
    return [g["day"].isoformat() for g in done], [g["id"] for g in fbs for t in ("home_team", "away_team") if (g["id"], g[t]) not in tables["team_games"]], (
        None if ended else "no title game yet (last result {})".format(last))


def build(sport, old, edges, tables, today):
    """The file for the season after `old`. Raises rather than carry a season that
    is not whole."""
    season = old["season"]
    days, bare, unfinished = played(sport, season, tables)
    if unfinished:
        raise ValueError("season {} is not over: {}".format(season, unfinished))
    if max(days) >= today:
        raise ValueError("a result dated {} is not in the past on {}".format(max(days), today))
    if len(bare) > MISSING * 2 * len(days):
        raise ValueError("{} club-games of {} have no plays or box score: {}".format(len(bare), 2 * len(days), bare[:5]))
    fresh, home = SEASON[sport](old, edges, season, tables)
    number = int(old["version"].rsplit("v", 1)[1]) + 1
    keep = {k: v for k, v in old.items() if k not in seasons.LABELS and k not in fresh}
    return dict(keep, **rounded(fresh), sport=sport, season=season + 1, version="{}-v{}".format(sport, number), frozen_on=today,
                home_edges=rounded(home), refreshed_from={"version": old["version"], "season": season, "refresh": seasons.refresher(),
                                                          "games": len(days), "through": max(days)})


def write(new):
    return json.dumps(new, separators=(",", ":"), sort_keys=True).encode()


def fetch(sport, season):
    """Last season's files, as the live job reads them."""
    from experiment import feeds
    session = feeds.session()
    if sport == "nfl":
        return feeds.nfl_tables(session, season)
    if sport == "nba":
        decided = [g for g in site_nba.fetch_season_games(session, season) if site_nba._decided(g)]
        teams, players = feeds.nba_tables(session, season, decided)
        return {"decided": decided, "teams": teams, "players": players}
    games, _, team_games, passes = feeds.cfb_tables(session, season)
    return {"games": games, "team_games": team_games, "passes": passes}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("sport", choices=sorted(SEASON))
    p.add_argument("--write", metavar="FILE", help="without it, only says what it would make")
    args = p.parse_args(argv)
    last = max((v for v in seasons.registry()["versions"] if v["sport"] == args.sport), key=lambda v: v["season"])
    old = seasons.load(args.sport, last["season"])[0]
    try:
        new = build(args.sport, old, old.get("home_edges") or last["home_edges"], fetch(args.sport, last["season"]),
                    datetime.date.today().isoformat())
    except ValueError as exc:
        print("NOT MADE: {}".format(exc))
        return 1
    blob, wrong = write(new), seasons.check(new)
    print("{} for season {}, from {refreshed_from[games]} games through {refreshed_from[through]}. Fingerprint {}".format(
        new["version"], new["season"], seasons.digest(blob), **new))
    print("\n".join("NO: " + w for w in wrong) or "It may be proposed. The owner approves it by adding it to experiment/versions.json.")
    if args.write and not wrong:
        with open(args.write, "xb") as fh:              # x: never over a file that is there
            fh.write(blob)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
