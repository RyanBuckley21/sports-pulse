"""NFL inputs for the frozen challengers, from nflverse's free files.

Ported from experiment/research/nfl_*.py, which is where every definition below
was measured. `python3 -m experiment.parity nfl` compares the two."""

import csv
import gzip
import io

from experiment import model

ALIAS = {"OAK": "LV", "SD": "LAC", "STL": "LA"}
METRICS = ("pts", "epa", "epa_noto", "pepa", "repa", "succ", "press", "expl", "td3", "rz",
           "torate", "st", "cpoe")
UNIT = {"T": "OL", "G": "OL", "C": "OL", "OL": "OL", "OT": "OL", "OG": "OL",
        "WR": "SK", "TE": "SK", "RB": "SK", "FB": "SK", "HB": "SK",
        "DE": "DF", "DT": "DF", "NT": "DF", "DL": "DF",
        "LB": "BK", "OLB": "BK", "ILB": "BK", "MLB": "BK",
        "CB": "DB", "S": "DB", "FS": "DB", "SS": "DB", "DB": "DB", "SAF": "DB"}
UNITS = ("OL", "SK", "DF", "BK", "DB")
RESERVE = {"RES", "PUP", "NON", "SUS"}


def _num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _club(value):
    return ALIAS.get(value, value)


# ------------------------------------------------------- plays -> team games

_PLAY = ("game_id week posteam defteam home_team epa pass rush success qb_hit sack yards_gained "
         "interception fumble_lost third_down_converted third_down_failed yardline_100 cpoe "
         "fixed_drive_result fixed_drive passer_player_id special_teams_play "
         "two_point_attempt").split()


def read_plays(blob):
    """nflverse's play_by_play_<season>.csv.gz -> tuples of _PLAY, one per play."""
    text = io.TextIOWrapper(gzip.GzipFile(fileobj=io.BytesIO(blob)), encoding="utf-8", newline="")
    reader = csv.reader(text)
    head = next(reader)
    ix = [head.index(c) for c in _PLAY]
    return [tuple(row[i] for i in ix) for row in reader]


class _Mean:
    __slots__ = ("s", "n")

    def __init__(self):
        self.s, self.n = 0.0, 0

    def add(self, v):
        if v is not None:
            self.s += v
            self.n += 1

    @property
    def value(self):
        return self.s / self.n if self.n else None


def team_games(plays):
    """({(game, club): {metric: value, ...}}, [(game, club, week, passer, dropbacks, epa)])."""
    acc, drives, special, passers = {}, {}, {}, {}
    for p in plays:
        r = dict(zip(_PLAY, p))
        if not r["posteam"]:
            continue
        key = (r["game_id"], r["posteam"])
        epa = _num(r["epa"])
        if r["special_teams_play"] == "1" and epa is not None:
            special[key] = special.get(key, 0.0) + epa
        is_pass, is_rush = _num(r["pass"]) == 1, _num(r["rush"]) == 1
        if not (is_pass or is_rush) or epa is None or _num(r["two_point_attempt"]) == 1:
            continue
        g = acc.setdefault(key, {m: _Mean() for m in METRICS})
        g["week"], g["dfn"], g["home"] = int(r["week"]), r["defteam"], r["home_team"]
        success, yards = _num(r["success"]), _num(r["yards_gained"])
        to = min(1.0, (_num(r["interception"]) or 0) + (_num(r["fumble_lost"]) or 0))
        g["epa"].add(epa)
        g["succ"].add(success)
        g["expl"].add(1.0 if yards is not None and yards >= (20 if is_pass else 12) else 0.0)
        g["torate"].add(to)
        if to == 0:
            g["epa_noto"].add(epa)
        if is_pass:
            g["pepa"].add(epa)
            g["press"].add(1.0 if _num(r["qb_hit"]) == 1 or _num(r["sack"]) == 1 else 0.0)
            g["cpoe"].add(_num(r["cpoe"]))
            if r["passer_player_id"]:
                q = passers.setdefault(key + (r["passer_player_id"],), [0, 0.0])
                q[0] += 1
                q[1] += epa
        if is_rush:
            g["repa"].add(epa)
        won3 = _num(r["third_down_converted"]) == 1
        if won3 or _num(r["third_down_failed"]) == 1:
            g["td3"].add(1.0 if won3 else 0.0)
        spot = _num(r["yardline_100"])
        if spot is not None and spot <= 20 and r["fixed_drive"]:
            drives.setdefault(key, {}).setdefault(r["fixed_drive"], r["fixed_drive_result"])
    out = {}
    for key, g in acc.items():
        row = {m: g[m].value for m in METRICS if m not in ("pts", "rz", "st")}
        d = drives.get(key)
        row["rz"] = sum(v == "Touchdown" for v in d.values()) / len(d) if d else None
        row["st"] = special.get(key)
        row.update(week=g["week"], dfn=g["dfn"], home=g["home"])
        out[key] = row
    passes = [(k[0], k[1], out[k[:2]]["week"], k[2], n, e) for k, (n, e) in passers.items()]
    return out, passes


def rating_rows(tg, schedule):
    """The rating engine's rows: metrics plus half the margin, for games that
    have both a final score and plays. "Allowed" metrics keep their own sign;
    the defence's rating is how far it moves them."""
    games = {g["game_id"]: g for g in schedule if _num(g.get("home_score")) is not None}
    rows = []
    for (gid, club), r in tg.items():
        g = games.get(gid)
        if g is None:
            continue
        home = club == r["home"]
        margin = _num(g["home_score"]) - _num(g["away_score"])
        neutral = g.get("location") != "Home"
        rows.append(dict(r, t=int(g["week"]), off=_club(club), dfn=_club(r["dfn"]),
                         h=0.0 if neutral else (1.0 if home else -1.0),
                         pts=(margin if home else -margin) / 2.0))
    return rows


# --------------------------------------------------------------------- Elo

def elo_table(schedule, start, season):
    """({game_id: home minus away, before the game}, {club: now})."""
    import math
    elo, seen, before = dict(start), set(), {}
    for g in sorted((g for g in schedule if g["season"] == str(season)),
                    key=lambda g: (int(g["week"]), g["gameday"])):
        h, a = _club(g["home_team"]), _club(g["away_team"])
        for t in (h, a):
            if t not in seen:            # carried two thirds of the way over the summer
                seen.add(t)
                elo[t] = elo[t] * 2 / 3 + 1505 / 3
        gap = elo[h] - elo[a]
        before[g["game_id"]] = gap
        hs, as_ = _num(g.get("home_score")), _num(g.get("away_score"))
        if hs is None or as_ is None:
            continue
        d = gap + (55 if g.get("location") == "Home" else 0)
        p = 1 / (1 + 10 ** (-d / 400))
        mv = hs - as_
        won = 1.0 if mv > 0 else (0.5 if mv == 0 else 0.0)
        k = 20 * math.log(abs(mv) + 1) * 2.2 / ((d if mv > 0 else -d) * 0.001 + 2.2)
        elo[h] += k * (won - p)
        elo[a] -= k * (won - p)
    return before, elo


# -------------------------------------------------------------- quarterbacks

class Passers:
    """Shrunk EPA per dropback, older dropbacks counting less, never reading a
    game on or after the one being predicted."""

    def __init__(self, frozen, season, passes):
        self.f, self.season = frozen, season
        self.hist = {q: [tuple(x) for x in v] for q, v in frozen["history"].items()}
        self.team = {}
        for gid, club, week, q, n, e in sorted(passes, key=lambda p: p[2]):
            self.hist.setdefault(q, []).append((season * 100 + week, n, e - n * frozen["league_mean"]))
            self.team.setdefault(_club(club), []).append((week, q, n))

    def rating(self, q, week):
        f, now = self.f, self.season * 100 + week
        past = [x for x in self.hist.get(q, ()) if x[0] < now]
        if not past:
            return f["repl"]
        num = den = later = 0.0
        for _, n, e in reversed(past):
            w = 0.5 ** (later / f["half"])
            num += w * e
            den += w * n
            later += n
        return (num + f["K0"] * f["repl"]) / (den + f["K0"])

    def side(self, club, week, status, last_out):
        """(expected starter's rating, what the club's ratings already have
        baked in). `status` is fetchers.nfl.qb_status's answer."""
        club = _club(club)
        past = [x for x in self.team.get(club, ()) if x[0] < week]
        who = status.get("id") if not status.get("out") else None
        if status.get("out"):
            last = status.get("last_id")
            if last and last != status.get("id") and not last_out:
                who = last
            elif past:
                count = {}
                for _, q, n in past:
                    if q != status.get("id"):
                        count[q] = count.get(q, 0) + n
                if count and max(count.values()) >= 20:
                    who = max(count, key=count.get)
        value = self.rating(who, week)
        prior = self.f["last_season"].get(club) or {}
        baked_prior = (sum(n * self.rating(q, week) for q, n in prior.items()) /
                       sum(prior.values())) if prior else 0.0
        games = len({w for w, _, _ in past})
        if not games:
            return value, baked_prior
        baked = sum(n * self.rating(q, week) for _, q, n in past) / sum(n for _, _, n in past)
        return value, (games * baked + 3 * baked_prior) / (games + 3)


# ---------------------------------------------------------------- absences

def absence_share(snaps, injuries, rosters, pfr_to_gsis, club, week):
    """{unit: season snap share of the men ruled out for this week}. Returns
    None when no snap counts exist yet: unknown, not healthy."""
    mine = [r for r in snaps if _club(r["team"]) == club and int(r["week"]) < week]
    weeks = {int(r["week"]) for r in mine}
    if not weeks:
        return {}
    out = {r["gsis_id"] for r in injuries if _club(r["team"]) == club and r["week"] == str(week)
           and r["report_status"] in ("Out", "Doubtful")}
    out |= {r["gsis_id"] for r in rosters if _club(r["team"]) == club and r["week"] == str(week)
            and r["status"] in RESERVE}
    share = {}
    for r in mine:
        pid, unit = pfr_to_gsis.get(r["pfr_player_id"]), UNIT.get(r["position"])
        if pid in out and pid and unit:
            pct = _num(r["offense_pct"] if unit in ("OL", "SK") else r["defense_pct"]) or 0.0
            share[unit] = share.get(unit, 0.0) + (pct / 100 if pct > 1.5 else pct) / len(weeks)
    return share


# ---------------------------------------------------------------- features

def features(tables, frozen, games, season, week, statuses):
    """{game_id: feature dict} for `games` (schedule rows of one `week`).

    tables    schedule, team_games, passes, snaps, injuries, rosters, pfr_to_gsis
    statuses  {(game_id, "home"|"away"): (qb_status dict, last man also out)}"""
    rated = model.ratings(rating_rows(tables["team_games"], tables["schedule"]),
                          {m: frozen["ratings"][m] for m in METRICS}, week)
    before, _ = elo_table(tables["schedule"], frozen["elo"], season)
    passers = Passers(frozen["qb"], season, tables["passes"])
    out = {}
    for g in games:
        gid, h, a = g["game_id"], _club(g["home_team"]), _club(g["away_team"])
        f = model.gaps(rated, h, a)
        hr, ar = _num(g.get("home_rest")) or 7.0, _num(g.get("away_rest")) or 7.0
        qb = {}
        for side, club in (("home", h), ("away", a)):
            status, last_out = statuses[(gid, side)]
            value, baked = passers.side(club, week, status, last_out)
            qb[side] = (value - baked, bool(status.get("out")))
        lost = {s: absence_share(tables["snaps"], tables["injuries"], tables["rosters"],
                                 tables["pfr_to_gsis"], c, week) for s, c in (("h", h), ("a", a))}
        f.update(elo=before[gid] / 25.0, nh=1.0 if g.get("location") == "Home" else 0.0,
                 rest=max(-7.0, min(7.0, hr - ar)),
                 bye=(hr >= 11) * 1.0 - (ar >= 11) * 1.0, short=(ar <= 5) * 1.0 - (hr <= 5) * 1.0,
                 qbd=qb["home"][0] - qb["away"][0],
                 qbout=float(qb["away"][1]) - float(qb["home"][1]))
        for u in UNITS:
            f["ab_" + u] = lost["a"].get(u, 0.0) - lost["h"].get(u, 0.0)
        out[gid] = f
    return out


def predict(frozen, feats):
    """{model: {prob, spread?, members?}} for one game."""
    m = frozen["models"]
    members = [model.probability(m[k], feats) for k in ("core", "everything", "boosted")]
    p, spread = model.ensemble(members)
    return {"nfl_elo_qb": {"prob": model.probability(m["elo_qb"], feats)},
            "nfl_ensemble": {"prob": p, "spread": spread, "members": members}}
