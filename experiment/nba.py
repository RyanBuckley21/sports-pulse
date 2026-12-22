"""NBA inputs for the frozen challengers: ESPN's schedule and the free box
scores sportsdataverse republishes from it every morning (about 12:35 UTC).

Ported from experiment/research/nba_*.py. `python3 -m experiment.parity nba`
compares the two."""

import datetime

from experiment import model

METRICS = ("pts", "ortg", "efg", "tov", "orb", "ftr", "p3", "a3", "pace", "p2")


def _num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _day(iso, season):
    return (datetime.date.fromisoformat(iso) - datetime.date(season - 1, 8, 1)).days


def box_rates(team_rows):
    """{(game_id, club): rates} from team box rows (a pair of rows per game)."""
    raw = {}
    for r in team_rows:
        raw[(str(r["game_id"]), r["team_abbreviation"])] = r
    out = {}
    for (gid, club), r in raw.items():
        opp = raw.get((gid, r["opponent_team_abbreviation"]))
        if opp is None:
            continue

        def v(row, name):
            return _num(row.get(name))
        try:
            def poss(row):
                return (v(row, "field_goals_attempted") + .44 * v(row, "free_throws_attempted")
                        - v(row, "offensive_rebounds") + v(row, "turnovers"))
            pace = (poss(r) + poss(opp)) / 2
            fga, tpa = v(r, "field_goals_attempted"), v(r, "three_point_field_goals_attempted")
            fgm, tpm = v(r, "field_goals_made"), v(r, "three_point_field_goals_made")
            orb = v(r, "offensive_rebounds")
            out[(gid, club)] = {
                "ortg": 100 * v(r, "team_score") / pace, "efg": 100 * (fgm + .5 * tpm) / fga,
                "tov": 100 * v(r, "turnovers") / pace,
                "orb": 100 * orb / (orb + v(opp, "defensive_rebounds")),
                "ftr": 100 * v(r, "free_throws_made") / fga,
                "p3": 100 * tpm / tpa if tpa else None, "a3": 100 * tpa / fga, "pace": pace,
                "p2": 100 * (fgm - tpm) / (fga - tpa)}
        except (TypeError, ZeroDivisionError):
            continue                     # an unreadable box is no box, never a zero
    return out


def rating_rows(decided, rates, season):
    rows = []
    for g in decided:
        margin, nh = g["home_score"] - g["away_score"], 0.0 if g["neutral_site"] else 1.0
        for off, dfn, sign in ((g["home"], g["away"], 1.0), (g["away"], g["home"], -1.0)):
            row = dict(t=_day(g["slate_date"], season), off=off, dfn=dfn, h=sign * nh,
                       pts=sign * margin / 2.0)
            row.update(rates.get((str(g["id"]), off)) or {})
            rows.append(row)
    return rows


def elo_table(decided, start):
    elo = {t: v * .75 + 1505 * .25 for t, v in start.items()}
    for g in sorted(decided, key=lambda g: (g["slate_date"], g["id"])):
        h, a = g["home"], g["away"]
        mv = g["home_score"] - g["away_score"]
        d = elo.setdefault(h, 1505.0) - elo.setdefault(a, 1505.0) + (0 if g["neutral_site"] else 80)
        p, won = 1 / (1 + 10 ** (-d / 400)), mv > 0
        k = 20 * ((abs(mv) + 3) ** .8) / (7.5 + .006 * (d if won else -d))
        elo[h] += k * (won - p)
        elo[a] -= k * (won - p)
    return elo


_SCORE = (("points", 1), ("field_goals_made", .4), ("field_goals_attempted", -.7),
          ("offensive_rebounds", .7), ("defensive_rebounds", .3), ("steals", 1), ("assists", .7),
          ("blocks", .7), ("fouls", -.4), ("turnovers", -1))


def last_game_absence(player_rows, decided, frozen):
    """{club: points of game score a night it was missing in its LAST game,
    against its last ten}. A regular (12+ minutes) who sat the last game counts
    as likely to sit the next. It is an inference from box scores: tonight's
    injury report is logged beside the prediction, never read by this model."""
    return {club: sum(r["worth"] * ((1.0 if r["last"] else 0.0) - r["share"]) for r in rows)
            for club, rows in regulars(player_rows, decided, frozen).items()}


def scored(player_rows):
    """({(game id, club): {athlete id: (minutes, game score)}}, {id: name})."""
    by_game, names = {}, {}
    for r in player_rows:
        names[str(r["athlete_id"])] = r.get("athlete_display_name")
        minutes = _num(r.get("minutes")) or 0.0
        ftm, fta = _num(r.get("free_throws_made")) or 0, _num(r.get("free_throws_attempted")) or 0
        score = sum(w * (_num(r.get(c)) or 0.0) for c, w in _SCORE) - .4 * (fta - ftm)
        by_game.setdefault((str(r["game_id"]), r["team_abbreviation"]), {})[
            str(r["athlete_id"])] = (minutes, score)
    return by_game, names


def regulars(player_rows, decided, frozen):
    """{club: [{id, name, worth, share, last}]}: every man who averages 12+
    minutes when he plays. `worth` is what a night of him adds, in game-score
    points over a replacement; `share` the part of the last ten games he was
    there for; `last` whether he played the last one."""
    base = frozen["league_gs_per_min"] - .08
    by_game, names = scored(player_rows)
    total, recent = {}, {}
    for g in sorted(decided, key=lambda g: (g["slate_date"], g["id"])):
        for club in (g["home"], g["away"]):
            box = by_game.get((str(g["id"]), club))
            if box is None:
                continue
            played = {a: v for a, v in box.items() if v[0] > 0}
            recent[club] = (recent.get(club, []) + [{a: v[0] for a, v in played.items()}])[-10:]
            for a, (m, s) in played.items():
                x = total.get(a, (0.0, 0.0))
                total[a] = (x[0] + m, x[1] + s)
    out = {}
    for club, rec in recent.items():
        if len(rec) < 3:                 # too few games to know who is a regular
            continue
        out[club] = []
        for a in set().union(*rec):
            minutes = [r[a] for r in rec if a in r]
            mpg = sum(minutes) / len(minutes)
            if mpg < 12:
                continue
            m0, g0 = frozen["players"].get(a, (0.0, 0.0))
            m1, g1 = total.get(a, (0.0, 0.0))
            v = (g1 + .5 * g0 + 400 * base) / (m1 + .5 * m0 + 400) - base
            out[club].append({"id": a, "name": names.get(a), "worth": v * mpg, "share": len(minutes) / len(rec),
                              "last": a in rec[-1]})
        out[club].sort(key=lambda r: (-r["worth"], r["id"]))
    return out


def schedule_facts(decided, club, day, is_home):
    mine = sorted((g["slate_date"], g["home"] == club) for g in decided
                  if club in (g["home"], g["away"]) and g["slate_date"] < day)
    if not mine:
        return {"rest": 9, "n7": 0, "moved": False, "games": 0}
    today = datetime.date.fromisoformat(day)
    ago = [(today - datetime.date.fromisoformat(d)).days for d, _ in mine]
    return {"rest": ago[-1], "n7": sum(d <= 6 for d in ago), "moved": mine[-1][1] != is_home,
            "games": len(mine)}


def features(decided, team_rows, player_rows, frozen, games, season, day):
    """{game_id: features} for `games` on `day`. Only decided games BEFORE that
    day are read, whatever the caller passes."""
    decided = [g for g in decided if g["slate_date"] < day]
    rows = rating_rows(decided, box_rates(team_rows), season)
    now = _day(day, season)
    rated = model.ratings(rows, {m: frozen["ratings"][m] for m in METRICS}, now)
    recent = model.ratings([{k: r[k] for k in ("t", "off", "dfn", "h", "pts")} for r in rows],
                           {"pts": frozen["ratings_recent"]["pts"]}, now, half_life=45)
    elo = elo_table(decided, frozen["elo"])
    absent = last_game_absence(player_rows, decided, frozen)
    out = {}
    for g in games:
        h, a = g["home"], g["away"]
        f = model.gaps(rated, h, a)
        f["ptsr_net"] = model.gaps(recent, h, a)["pts_net"]
        hs, as_ = schedule_facts(decided, h, day, True), schedule_facts(decided, a, day, False)
        # 0 before a club's third game: "nobody known to be missing", which is
        # what the research fed the model. It is not a claim of full health.
        la, lh = absent.get(a, 0.0), absent.get(h, 0.0)
        f.update(elo=(elo.get(h, 1505.0) - elo.get(a, 1505.0)) / 28.0,
                 nh=0.0 if g["neutral_site"] else 1.0,
                 b2b=(as_["rest"] == 1) * 1.0 - (hs["rest"] == 1) * 1.0,
                 rest=float(min(hs["rest"], 4) - min(as_["rest"], 4)),
                 dn7=float(as_["n7"] - hs["n7"]), trav=float(as_["moved"]) - float(hs["moved"]),
                 lst=lh - la)
        f["games"] = min(hs["games"], as_["games"])
        out[str(g["id"])] = f
    return out


def predict(frozen, feats):
    m = frozen["models"]
    members = [model.probability(m[k], feats) for k in ("strength_absence", "everything", "boosted")]
    p, spread = model.ensemble(members)
    return {"nba_elo": {"prob": model.probability(m["elo"], feats)},
            "nba_strength_absence": {"prob": members[0]},
            "nba_ensemble": {"prob": p, "spread": spread, "members": members}}
