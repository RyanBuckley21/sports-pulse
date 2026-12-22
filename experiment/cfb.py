"""College football inputs for the frozen challengers: cfbfastR's schedule and
play files (free, no key, no CollegeFootballData call -- invariant 9).

Ported from experiment/research/cfb_*.py. `python3 -m experiment.parity cfb`
compares the two. The play file is parquet only, so reading it needs pyarrow
(experiment/requirements.txt); everything after that is the standard library."""

import datetime
import math

from experiment import model

METRICS = ("pts", "epa", "epa_noto", "succ", "pepa", "repa", "expl", "fin", "td3", "sackr",
           "stuff", "torate")
PLAY = ("game_id pos_team def_pos_team EPA success rush pass yards_gained down distance "
        "yards_to_goal sack int turnover_vec drive_id drive_pts stuffed_run "
        "passer_player_name").split()
MARGIN_CAP = 35          # a 63-point win says no more than a 35-point one
FCS = "FCS"              # every lower-division opponent is one club
# THE FEED STOPPED NAMING PASSERS (found 2026-12-22). It named the man on 98 to
# 100% of pass plays in every season 2014-2025 and on 1.3% in 2026, so Ohio
# State's quarterback had 3 dropbacks for the year and "the starter changed" was
# noise. Nothing failed: a season with a few names still gives an answer. Below
# this share the three passer inputs are UNKNOWN, which the models were trained
# to meet (every club before its first game). The gap between 1.3% and 98% is
# why the exact floor does not matter.
NAMED_FLOOR = .5


def _num(value):
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return None if v != v else v


def parse_schedule(rows):
    """cfbfastR's schedule rows -> the games this model reads, oldest first."""
    out, seen = [], set()
    for r in rows:
        if "fbs" not in (r["home_division"], r["away_division"]) or r["game_id"] in seen:
            continue
        seen.add(r["game_id"])
        start = datetime.datetime.fromisoformat(r["start_date"].replace("Z", "+00:00"))
        day = _eastern(start)
        hp, ap = _num(r["home_points"]), _num(r["away_points"])
        out.append({"id": str(int(r["game_id"])), "season": int(r["season"]), "start": start,
                    "day": day, "t": (day - datetime.date(int(r["season"]), 8, 1)).days,
                    "home_team": r["home_team"], "away_team": r["away_team"],
                    "home": r["home_team"] if r["home_division"] == "fbs" else FCS,
                    "away": r["away_team"] if r["away_division"] == "fbs" else FCS,
                    "home_conference": r["home_conference"], "away_conference": r["away_conference"],
                    "nh": 0.0 if str(r["neutral_site"]).upper() == "TRUE" else 1.0,
                    "margin": None if hp is None or ap is None else hp - ap})
    return sorted(out, key=lambda g: (g["start"], int(g["id"])))


def _eastern(when):
    import slate_clock
    return datetime.date.fromisoformat(slate_clock.eastern_date(when))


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
    """({(game, club): {metric: value}}, [(game, club, passer, dropbacks, epa)])
    from an iterable of PLAY tuples."""
    acc, drives, passers = {}, {}, {}
    for p in plays:
        r = dict(zip(PLAY, p))
        epa = _num(r["EPA"])
        is_pass, is_rush = _num(r["pass"]) == 1, _num(r["rush"]) == 1
        if not r["pos_team"] or epa is None or not (is_pass or is_rush):
            continue
        epa = max(-7.0, min(7.0, epa))
        key = (str(int(r["game_id"])), r["pos_team"])
        g = acc.setdefault(key, {m: _Mean() for m in METRICS})
        yards = _num(r["yards_gained"])
        to = _num(r["int"]) == 1 or _num(r["turnover_vec"]) == 1
        g["epa"].add(epa)
        g["succ"].add(_num(r["success"]))
        g["expl"].add(1.0 if yards is not None and yards >= (20 if is_pass else 12) else 0.0)
        g["torate"].add(1.0 if to else 0.0)
        if not to:
            g["epa_noto"].add(epa)
        if is_pass:
            g["pepa"].add(epa)
            g["sackr"].add(_num(r["sack"]))
            name = r["passer_player_name"]
            if name and str(name).upper() != "TEAM":
                q = passers.setdefault(key + (name,), [0, 0.0])
                q[0] += 1
                q[1] += epa
        if is_rush:
            g["repa"].add(epa)
            g["stuff"].add(_num(r["stuffed_run"]))
        if _num(r["down"]) == 3:
            need = _num(r["distance"])
            g["td3"].add(1.0 if None not in (yards, need) and yards >= need else 0.0)
        spot, pts = _num(r["yards_to_goal"]), _num(r["drive_pts"])
        if spot is not None and spot <= 40 and pts is not None and r["drive_id"] is not None:
            drives.setdefault(key, {}).setdefault(r["drive_id"], max(0.0, min(7.0, pts)))
    out = {}
    for key, g in acc.items():
        out[key] = {m: g[m].value for m in METRICS if m not in ("pts", "fin")}
        d = drives.get(key)
        out[key]["fin"] = sum(d.values()) / len(d) if d else None
        out[key]["dropbacks"] = g["pepa"].n
    return out, [k + tuple(v) for k, v in passers.items()]


def rating_rows(games, tg):
    rows = []
    for g in games:
        if g["margin"] is None:
            continue
        m = max(-MARGIN_CAP, min(MARGIN_CAP, g["margin"]))
        for off, dfn, name, sign in ((g["home"], g["away"], g["home_team"], 1.0),
                                     (g["away"], g["home"], g["away_team"], -1.0)):
            row = dict(t=g["t"], off=off, dfn=dfn, h=sign * g["nh"], pts=sign * m / 2.0)
            row.update(tg.get((g["id"], name)) or {})
            rows.append(row)
    return rows


def elo_before(games, start):
    return elo_after(games, start)[0]


def elo_after(games, start):
    """({game id: home minus away, before the game, no home term}, {club: now})."""
    elo, seen, out = dict(start), set(), {}
    elo.setdefault(FCS, 1150.0)
    for g in games:
        h, a = g["home"], g["away"]
        for t in (h, a):
            if t not in seen:
                seen.add(t)
                if t != FCS:
                    elo[t] = elo[t] * .67 + 1500 * .33 if t in elo else 1500.0
        out[g["id"]] = elo[h] - elo[a]
        if g["margin"] is None:
            continue
        d = elo[h] - elo[a] + 65 * g["nh"]
        p, won = 1 / (1 + 10 ** (-d / 400)), g["margin"] > 0
        k = 30 * math.log(abs(g["margin"]) + 1) * 2.2 / ((d if won else -d) * .001 + 2.2)
        elo[h] += k * (won - p)
        elo[a] -= k * (won - p)
        elo[FCS] = 1150.0
    return out, elo


def conference_strength(games, rows, state, day):
    """{conference: mean points rating its clubs carried into their last game
    before `day`}. Each club's rating is the one it had going INTO that game,
    as the research had it, so this never reads the game itself."""
    last, conf = {}, {}
    for g in games:
        if g["margin"] is not None and g["day"] < day:
            for club, c in ((g["home"], g["home_conference"]), (g["away"], g["away_conference"])):
                if club != FCS:
                    last[club], conf[club] = g["t"], c
    out = {}
    cache = {t: model.ratings(rows, {"pts": state}, t)["pts"] for t in sorted(set(last.values()))}
    for club, t in last.items():
        r = cache[t]
        out.setdefault(conf[club], []).append(r["O"].get(club, 0.0) + r["D"].get(club, 0.0))
    return {c: sum(v) / len(v) for c, v in out.items()}


class Passers:
    def __init__(self, frozen, season, games, passes):
        self.season = season
        when = {g["id"]: g["t"] for g in games}
        self.hist = {q: [tuple(x) for x in v] for q, v in frozen.items()}
        self.team, self.last_year = {}, {}
        for q, v in frozen.items():
            for k, n, _, club in v:
                if k // 1000 == season - 1:
                    d = self.last_year.setdefault(club, {})
                    d[q] = d.get(q, 0) + n
        for gid, club, q, n, e in sorted(passes, key=lambda p: when.get(p[0], -1)):
            if gid in when:
                self.hist.setdefault(q, []).append((season * 1000 + when[gid], n, e, club))
                self.team.setdefault(club, []).append((when[gid], q, n))

    def rating(self, q, now, club):
        past = [x for x in self.hist.get(q, ()) if x[0] < now and (x[3] == club or x[0] > now - 1400)]
        if not past:
            return -.12
        num = den = later = 0.0
        for _, n, e, _ in reversed(past):
            w = .5 ** (later / 400)
            num += w * e
            den += w * n
            later += n
        return (num + 150 * -.12) / (den + 150)

    def side(self, club, t):
        """(last passer's rating minus what the season has baked in, whether he
        is not the season's leader, whether the leader also threw 100 last
        year). None before the club's first game."""
        past = [x for x in self.team.get(club, ()) if x[0] < t]
        if not past:
            return None, 0.0, None
        now, total = self.season * 1000 + t, {}
        for _, q, n in past:
            total[q] = total.get(q, 0) + n
        lead = min(total, key=lambda q: (-total[q], q))
        latest = max(x[0] for x in past)
        last = max((x for x in past if x[0] == latest), key=lambda x: x[2])[1]
        baked = sum(n * self.rating(q, now, club) for q, n in total.items()) / sum(total.values())
        return (self.rating(last, now, club) - baked, float(last != lead),
                float((self.last_year.get(club) or {}).get(lead, 0) >= 100))


def named_share(tg, passes):
    """The share of pass plays whose passer the feed names, or None."""
    total = sum(r["dropbacks"] for r in tg.values())
    return sum(p[3] for p in passes) / total if total else None


def features(games, tg, passes, frozen, day, named_floor=NAMED_FLOOR):
    """{game id: features} for the games of `games` played on `day`."""
    todays = [g for g in games if g["day"] == day and FCS not in (g["home"], g["away"])]
    if not todays:
        return {}
    season, t = todays[0]["season"], todays[0]["t"]
    rows = rating_rows(games, tg)
    rated = model.ratings(rows, {m: frozen["ratings"][m] for m in METRICS}, t)
    before = elo_before([g for g in games if g["day"] <= day], frozen["elo"])
    conf = conference_strength(games, rows, frozen["ratings"]["pts"], day)
    passers = Passers(frozen["passers"], season, games, passes)
    known = (named_share(tg, passes) or 0.0) >= named_floor

    def rest(club):
        past = [g["t"] for g in games if club in (g["home"], g["away"]) and g["t"] < t]
        return min(21, t - max(past)) if past else 14

    def minus(x, y):
        return None if x is None or y is None else x - y
    out = {}
    for g in todays:
        f = model.gaps(rated, g["home"], g["away"])
        hq, aq = (passers.side(g[s + "_team"], t) if known else (None, 0.0, None) for s in ("home", "away"))
        f.update(elo=before[g["id"]] / 25.0, nh=g["nh"],
                 rest=float(max(-7, min(7, rest(g["home"]) - rest(g["away"])))),
                 conf=minus(conf.get(g["home_conference"]), conf.get(g["away_conference"])),
                 qbd=minus(hq[0], aq[0]), qbchg=aq[1] - hq[1], qbret=minus(hq[2], aq[2]))
        f["games"] = min(sum(1 for x in games if c in (x["home"], x["away"]) and x["t"] < t)
                         for c in (g["home"], g["away"]))
        out[g["id"]] = f
    return out


def predict(frozen, feats):
    m = frozen["models"]
    members = [model.probability(m[k], feats) for k in ("core", "everything", "boosted")]
    p, spread = model.ensemble(members)
    return {"cfb_elo": {"prob": model.probability(m["elo"], feats)},
            "cfb_adj_points": {"prob": model.probability(m["adj_points"], feats)},
            "cfb_ensemble": {"prob": p, "spread": spread, "members": members}}
