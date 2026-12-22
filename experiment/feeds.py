"""Everything a prediction reads, fetched now: free files only.

Each function returns ({ESPN game id: facts}, note) for the games of one
Eastern day. A fact missing from a feed is listed in `missing`, never filled in.
No Odds API call, no CollegeFootballData call (invariants 9 and 14)."""

import copy
import csv
import datetime
import hashlib
import io
import json
import os

import requests

import nfl_winprob
import slate_clock
from collect import sources
from experiment import cfb, nba, nfl, seasons
from fetchers import cfb as site_cfb
from fetchers import nba as site_nba
from fetchers import nfl as site_nfl

HERE = os.path.dirname(os.path.abspath(__file__))
NFLVERSE = "https://github.com/nflverse/nflverse-data/releases/download/"
SDV = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/"
CFB_SCHEDULE = "https://raw.githubusercontent.com/sportsdataverse/cfbfastR-data/main/schedules/csv/cfb_schedules_{}.csv"
MAIN = "https://raw.githubusercontent.com/RyanBuckley21/sports-pulse/main/data/"
# What a reader sees right now, and the settings on main that made it.
SITE = "https://ryanbuckley21.github.io/sports-pulse/data.json"
MAIN_CONFIG = "https://raw.githubusercontent.com/RyanBuckley21/sports-pulse/main/config.yaml"
TIMEOUT = 90


def frozen(sport, season=None):
    """That season's approved numbers (seasons.py). Without a season, only what
    every season shares: the models and the cut-offs, no rating."""
    return seasons.load(sport, season)[0] if season else seasons.shared(sport)


def blob(session, url):
    answer = session.get(url, timeout=TIMEOUT)
    answer.raise_for_status()
    return answer.content


def parquet(session, url, columns):
    """Rows as dicts. pyarrow is needed here and nowhere else in this
    repository, so it is imported here (experiment/requirements.txt)."""
    import pyarrow.parquet as pq
    table = pq.read_table(io.BytesIO(blob(session, url)), columns=columns)
    return table.to_pylist()


def facts(stamp, feats, models, played, production=None, missing=(), **extra):
    """`stamp` is what seasons.load read these numbers from, so the version a row
    names is the one that made it and not one looked up beside it."""
    return dict({"version": stamp, "features": feats, "models": models, "games": played, "production": production or {},
                 "missing": sorted(set(missing))}, **extra)


def naming_every_side(config, sport):
    """The site's settings with the threshold for NAMING a side set to 0. The
    score is unchanged. The site prints "No clear lean" under its threshold and
    drops which way it leaned, and comparing models on the same games needs
    that side for every one of them."""
    config = copy.deepcopy(config)
    config["betting_signals"][sport]["min_threshold"] = 0
    return config


def signal(entity, config, sport):
    """The site's score, its side, and whether the site itself would show it."""
    m = (entity.get("betting_signals") or {}).get("moneyline")
    if not m:
        return None
    shown = m["side"] != "No clear lean" and m["score"] >= config["betting_signals"][sport].get("min_threshold", 0)
    return dict(m, published=shown)


# --------------------------------------------------------------------- NFL

def nfl_tables(session, season):
    """Every free nflverse file the NFL challengers read, plus who really
    started (`known`: fetchers.nfl.correct_starters)."""
    def table(path):
        return sources.get_csv(session, NFLVERSE + path.format(season))
    schedule = [r for r in sources.get_csv(session, sources.SCHEDULE) if r["season"] == str(season)]
    injuries, rosters = table("injuries/injuries_{}.csv"), table("weekly_rosters/roster_weekly_{}.csv")
    quarterbacks = [r for r in rosters if r["position"] == "QB"]
    known = site_nfl.correct_starters(schedule, site_nfl.get_qb_games(
        session, season, site_nfl.get_team_stats(session, season)), injuries, quarterbacks)
    games, passes = nfl.team_games(nfl.read_plays(blob(
        session, NFLVERSE + "pbp/play_by_play_{}.csv.gz".format(season))))
    ids = {r["pfr_id"]: r["gsis_id"] for r in sources.get_csv(session, NFLVERSE + "players/players.csv")
           if r["pfr_id"] and r["gsis_id"]}
    return {"schedule": schedule, "team_games": games, "passes": passes, "injuries": injuries,
            "snaps": table("snap_counts/snap_counts_{}.csv"), "rosters": rosters, "pfr_to_gsis": ids,
            "quarterbacks": quarterbacks, "known": known}


def nfl_features(tables, fz, games, season, week, starters="known", turn=None):
    """({game_id: features}, {game_id: why a starter is unverified},
    {(game_id, side): is that side's starter taken as out}).

    turn  "home" or "away": answer as if that side's starter were the other way
          round, out if he is in and in if he is out."""
    statuses, doubt = {}, {}
    for g in games:
        for side in ("home", "away"):
            s = site_nfl.qb_status(tables[starters], tables["injuries"], tables["quarterbacks"], g[side + "_team"], week)
            if side == turn:
                s = dict(s, out=not s["out"])
            statuses[g["game_id"], side] = (
                s, bool(s["last_id"]) and site_nfl.qb_out(tables["injuries"], s["last_id"], week))
            if s["doubt"]:
                doubt[g["game_id"]] = "{} starting quarterback unverified".format(g[side + "_team"])
    return nfl.features(tables, fz, games, season, week, statuses), doubt, {
        k: bool(s["out"]) for k, (s, _) in statuses.items()}


def nfl_games(session, config, day):
    season = site_nfl.season_for_date(day)
    fz, stamp = seasons.load("nfl", season)
    tables = nfl_tables(session, season)
    schedule, games = tables["schedule"], tables["team_games"]
    today = [g for g in schedule if g["gameday"] == day]
    if not today:
        return {}
    week = int(today[0]["week"])
    feats, doubt, sits = nfl_features(tables, fz, today, season, week)
    turned = {side: nfl_features(tables, fz, today, season, week, turn=side)[0] for side in ("home", "away")}
    # The site's own builder, on the weights frozen with this experiment: main
    # refits data/nfl_winprob.json every week, and a benchmark that moves is
    # not one.
    nfl_winprob._CACHE[nfl_winprob.MODEL_PATH] = nfl_winprob.load_model(
        os.path.join(HERE, "frozen", "nfl_winprob.json"))
    site, _, _ = site_nfl.build_game_entities(naming_every_side(config, "nfl"), day, {})
    out = {}
    for g in today:
        behind = [t for t in (g["home_team"], g["away_team"]) for x in schedule
                  if t in (x["home_team"], x["away_team"]) and x["home_score"]
                  and (x["game_id"], t) not in games]
        entity = site.get(g["game_id"]) or {}
        prob = (entity.get("win_prob") or {}).get("home")
        played = min(sum(1 for x in schedule if t in (x["home_team"], x["away_team"]) and x["home_score"])
                     for t in (g["home_team"], g["away_team"]))
        out[g["espn"]] = facts(
            stamp, feats[g["game_id"]], nfl.predict(fz, feats[g["game_id"]]), played,
            production={"prob": prob, "signal": signal(entity, config, "nfl"),
                        "starters": entity.get("probables"), "notes": entity.get("caution_notes")},
            missing=["plays of a finished {} game".format(t) for t in behind]
            + ([doubt[g["game_id"]]] if g["game_id"] in doubt else [])
            # What the site itself would hold back: a file that stops short, or
            # a report that is due and not there (fetchers.nfl._believable). A
            # 404 or an empty file never gets this far, sources.get_csv raises.
            + ((entity.get("reliability") or {}).get("why") or [])
            + ([] if entity else ["the site's own prediction"]),
            home=g["home_team"], away=g["away_team"], phase=g["game_type"],
            what_if={side: {"starter_now": "out" if sits[g["game_id"], side] else "in",
                            "prob_if_not": round(nfl.predict(fz, f[g["game_id"]])["nfl_ensemble"]["prob"], 6)}
                     for side, f in turned.items()})
    return out


# --------------------------------------------------------------------- NBA

NBA_TEAM = ("game_id season_type team_abbreviation opponent_team_abbreviation team_score field_goals_made "
            "field_goals_attempted three_point_field_goals_made three_point_field_goals_attempted "
            "free_throws_made free_throws_attempted offensive_rebounds defensive_rebounds turnovers").split()
NBA_PLAYER = ("game_id season_type team_abbreviation athlete_id athlete_display_name minutes points field_goals_made "
              "field_goals_attempted free_throws_made free_throws_attempted offensive_rebounds "
              "defensive_rebounds steals assists blocks fouls turnovers").split()


def nba_tables(session, season, decided):
    ids = {str(g["id"]) for g in decided}

    def boxes(kind, columns):
        url = SDV + "espn_nba_{0}_boxscores/{0}_box_{1}.parquet".format(kind, season)
        return [r for r in parquet(session, url, columns) if r["season_type"] == 2 and str(r["game_id"]) in ids]
    return boxes("team", NBA_TEAM), boxes("player", NBA_PLAYER)


def nba_games(session, config, day):
    season = site_nba.season_year_for_date(datetime.date.fromisoformat(day))
    every = site_nba.fetch_season_games(session, season)
    today = [g for g in every if g["slate_date"] == day]
    if not today:
        return {}
    decided = [g for g in every if site_nba._decided(g) and g["slate_date"] < day]
    teams, players = nba_tables(session, season, decided)
    have = {(str(r["game_id"]), r["team_abbreviation"]) for r in teams} & {
        (str(r["game_id"]), r["team_abbreviation"]) for r in players}
    fz, stamp = seasons.load("nba", season)
    feats = nba.features(decided, teams, players, fz, today, season, day)
    squad = nba.regulars(players, decided, fz)
    site, _, _ = site_nba.build_game_entities(naming_every_side(config, "nba"), day, {}, session=session)
    out = {}
    for g in today:
        gid = str(g["id"])
        behind = [t for t in (g["home"], g["away"]) for x in decided
                  if t in (x["home"], x["away"]) and (str(x["id"]), t) not in have]
        entity = site.get(gid) or site.get(g["id"]) or {}
        out[gid] = facts(
            stamp, feats[gid], nba.predict(fz, feats[gid]), feats[gid]["games"],
            production={"prob": None, "signal": signal(entity, config, "nba")},
            missing=["the box score of a finished {} game".format(t) for t in behind]
            + ([] if entity else ["the site's own prediction"]),
            home=g["home"], away=g["away"], phase="REG",
            what_if={side: [dict(r, worth=round(r["worth"], 3), share=round(r["share"], 2))
                            for r in squad.get(g[side], [])] for side in ("home", "away")})
    return out


# --------------------------------------------------------------------- CFB

def cfb_tables(session, season):
    """(parsed schedule, {game id: season type}, team games, passers)."""
    text = blob(session, CFB_SCHEDULE.format(season)).decode("utf-8-sig")
    rows = [{k: ("" if v == "NA" else v) for k, v in r.items()} for r in csv.DictReader(io.StringIO(text))]
    if not rows:
        raise ValueError("empty college schedule")
    plays = parquet(session, SDV + "cfbfastR_cfb_pbp/play_by_play_{}.parquet".format(season), list(cfb.PLAY))
    games, passes = cfb.team_games(tuple(p[c] for c in cfb.PLAY) for p in plays)
    return cfb.parse_schedule(rows), {str(int(r["game_id"])): r["season_type"] for r in rows}, games, passes


def cfb_games(session, config, day):
    season = site_cfb.season_for_date(day)
    schedule, phase, games, passes = cfb_tables(session, season)
    when = datetime.date.fromisoformat(day)
    today = [g for g in schedule if g["day"] == when and cfb.FCS not in (g["home"], g["away"])]
    if not today:
        return {}
    fz, stamp = seasons.load("cfb", season)
    feats = cfb.features(schedule, games, passes, fz, when)
    # The site's own builder, on the team form main's daily job already bought
    # and committed. This job must never spend a CollegeFootballData call
    # (invariant 9), so it refuses to run where the switch for that is on.
    if site_cfb.cfbd_spending_allowed():
        raise RuntimeError("{} is set; the forward test spends no CFBD calls".format(site_cfb.CFBD_ALLOW_ENV))
    cache = json.loads(blob(session, MAIN + "boxscores.json")).get("cfb") or {}
    site, _, _ = site_cfb.build_game_entities(naming_every_side(config, "cfb"), day, cache)
    out = {}
    for g in today:
        behind = [g[s + "_team"] for s in ("home", "away") for x in schedule
                  if g[s + "_team"] in (x["home_team"], x["away_team"]) and x["margin"] is not None
                  and cfb.FCS not in (x["home"], x["away"]) and (x["id"], g[s + "_team"]) not in games]
        entity = site.get(g["id"]) or {}
        f = feats[g["id"]]
        out[g["id"]] = facts(
            stamp, f, cfb.predict(fz, f), f["games"],
            production={"prob": None, "signal": signal(entity, config, "cfb")},
            missing=["plays of a finished {} game".format(t) for t in behind]
            + ([] if entity else ["the site's own prediction"]),
            home=(entity.get("home") or {}).get("abbr") or g["home_team"],
            away=(entity.get("away") or {}).get("abbr") or g["away_team"], phase=phase.get(g["id"]))
    return out


def line_prices(session):
    text = blob(session, MAIN + "line_prices.jsonl").decode("utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def live_site(session):
    """What the site is publishing now: {"built_at", "games": {(sport, Eastern
    date, away, home): entry}, "config", "nfl_winprob"}, the last two being the
    fingerprints of main's settings and of the weights its weekly refit wrote.

    This is the EVOLVING production model. The frozen one ("production") is
    rebuilt here from pinned code and weights, so the two can be compared on the
    same games: a challenger that beats the frozen copy and not this one has
    beaten a model nobody uses any more."""
    page = json.loads(blob(session, SITE))
    games = {}
    for g in (page.get("insights") or {}).get("games") or ():
        if g.get("start_utc"):
            day = slate_clock.eastern_date(datetime.datetime.fromisoformat(g["start_utc"].replace("Z", "+00:00")))
            games[g["sport"], day, (g.get("away") or {}).get("abbr"), (g.get("home") or {}).get("abbr")] = g
    return {"built_at": page["generated_at"], "games": games,
            "config": hashlib.sha256(blob(session, MAIN_CONFIG)).hexdigest()[:16],
            "nfl_winprob": hashlib.sha256(blob(session, MAIN + "nfl_winprob.json")).hexdigest()[:16]}


SPORTS = {"nfl": nfl_games, "nba": nba_games, "cfb": cfb_games}


def session():
    return requests.Session()
