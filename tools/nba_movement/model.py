"""The player model's forecasts, rebuilt after the season from public files, for docs/nba-movement-plan.md.

    pip install -r tools/nba_movement/requirements.txt        (and `pdftotext`, from poppler-utils)
    python3 -m tools.nba_movement.model --decisions d.json --out f.json --work FOLDER

A RECONSTRUCTION, NOT A RECORD MADE AT THE TIME. Weights, settings and last season's closing ratings are in
frozen.json and are not fitted here. For a game on day D it uses:
  club ratings, schedule, minutes and names: games before D
  player values: games before the Monday of D's week
  injuries: the newest report readable ten minutes before the price was seen (reports.py)

It must first reproduce reference.json, 356 forecasts of games to 2026-12-21 made when the plan was written.
If a public file has been revised, or a package behaves differently, this is where it shows.

It refuses any game after 2026-12-21 until the plan's reading date. It never opens a price except to copy the
time one was seen. A game's own result is never an input to its forecast.

The recipe is the one the December 2026 research packages scored. Nothing in the pipeline imports this.
"""

import argparse
import collections
import concurrent.futures
import datetime
import hashlib
import json
import math
import os
import sys

import numpy as np
import pandas as pd
import requests
import scipy.linalg
import scipy.sparse

from tools.nba_movement import reports, study

HERE = os.path.dirname(os.path.abspath(__file__))
SEASON, FIRST_SEASON, NAMES_FROM = 2027, 2015, 2018
SOURCE = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/"
FILES = {"player_box": "espn_nba_player_boxscores/player_box_{}.parquet",
         "team_box": "espn_nba_team_boxscores/team_box_{}.parquet",
         "schedule": "espn_nba_schedules/nba_schedule_{}.parquet",
         "plays": "espn_nba_pbp/play_by_play_{}.parquet"}
REFERENCE_MEAN, REFERENCE_MAX = .002, .02      # chances: how far a rebuilt reference forecast may move

HALF_LIFE, SHRINK, SHRINK_BOX = 400.0, 3000.0, 100.0
BOX = ["points", "field_goals_attempted", "free_throws_attempted", "three_point_field_goals_attempted",
       "three_point_field_goals_made", "assists", "turnovers", "offensive_rebounds", "defensive_rebounds",
       "steals", "blocks", "fouls"]


def load(work, kind, season, until, columns=None):
    path = os.path.join(work, os.path.basename(FILES[kind].format(season)))
    if not os.path.exists(path):
        answer = requests.get(SOURCE + FILES[kind].format(season), timeout=600)
        answer.raise_for_status()
        with open(path, "wb") as handle:
            handle.write(answer.content)
    frame = pd.read_parquet(path, columns=columns)
    if "season_type" in frame:
        frame = frame[frame.season_type == 2]
    if "game_date" in frame:
        frame = frame[frame.game_date.astype(str) <= until]
    return frame


def number(series, missing=0.0):
    return pd.to_numeric(series, errors="coerce").fillna(missing)


# ------------------------------------------------------- the season's games

def season_games(work, until):
    """Counted games in order: no All-Star game, no NBA Cup final."""
    box = load(work, "team_box", SEASON, until).assign(game_id=lambda t: t.game_id.astype(str))
    notes = load(work, "schedule", SEASON, "9999").assign(game_id=lambda t: t.game_id.astype(str))
    notes = notes.drop_duplicates("game_id").set_index("game_id")
    home, away = (box[box.team_home_away == side].drop_duplicates("game_id").set_index("game_id") for side in ("home", "away"))
    g = pd.DataFrame({"home": home.team_abbreviation, "away": away.team_abbreviation, "date": home.game_date.astype(str),
                      "margin": number(home.team_score, np.nan) - number(away.team_score, np.nan)})
    g["neutral"] = notes.neutral_site.reindex(g.index).fillna(False).astype(int)
    note = notes.notes_headline.reindex(g.index).fillna("") if "notes_headline" in notes else pd.Series("", g.index)
    clubs = set(reports.CLUBS.values())
    keep = g.margin.notna() & (g.margin != 0) & g.home.isin(clubs) & g.away.isin(clubs) \
        & ~note.str.contains("Championship", case=False)
    return g[keep].reset_index().sort_values(["date", "game_id"]).reset_index(drop=True)


def club_features(games, frozen):
    """Elo, points rating and schedule for every game, each from earlier days only."""
    elo = {t: v * .75 + 1505 * .25 for t, v in frozen["elo_end_2026"].items()}
    history, rows = collections.defaultdict(list), {}
    for day, today in games.groupby("date"):
        now = pd.Timestamp(day)
        for g in today.itertuples():
            rest, week = {}, {}
            for side, club in (("h", g.home), ("a", g.away)):
                past = history[club]
                rest[side] = (now - past[-1]).days if past else 9
                week[side] = sum((now - x).days <= 6 for x in past)
            rows[g.game_id] = {"elo": (elo[g.home] - elo[g.away]) / 28, "nh": 1.0 - g.neutral,
                               "b2b": float(rest["a"] == 1) - float(rest["h"] == 1),
                               "rest": float(min(rest["h"], 4) - min(rest["a"], 4)), "dn7": float(week["a"] - week["h"]),
                               "played": min(len(history[g.home]), len(history[g.away]))}
        before = dict(elo)
        for g in today.itertuples():
            edge = before[g.home] - before[g.away] + (0 if g.neutral else 80)
            won = g.margin > 0
            step = 20 * (abs(g.margin) + 3) ** .8 / (7.5 + .006 * (edge if won else -edge)) * (won - 1 / (1 + 10 ** (-edge / 400)))
            elo[g.home] += step
            elo[g.away] -= step
            history[g.home].append(now)
            history[g.away].append(now)
    out = pd.DataFrame.from_dict(rows, orient="index")
    out["pts_net"] = points_rating(games, frozen["points_prior_2026"])
    return out


def points_rating(games, prior):
    """Opponent-adjusted points, ridge toward last season's rating."""
    clubs = sorted(prior["offence"])
    at, k = {t: i for i, t in enumerate(clubs)}, len(clubs)
    h, a, n = games.home.map(at).values, games.away.map(at).values, len(games)
    x = np.zeros((2 * n, 2 * k + 1))
    x[np.arange(2 * n), np.r_[h, a]] = 1
    x[np.arange(2 * n), k + np.r_[a, h]] = -1
    x[:, -1] = 1
    where = 1.0 - games.neutral.values
    start = np.r_[[.8 * prior["offence"][t] for t in clubs], [.8 * prior["defence"][t] for t in clubs], 0.0]
    left = np.r_[games.margin.values / 2, -games.margin.values / 2] - np.r_[where, -where] * prior["home"] - x @ start
    penalty, day, out = np.diag(np.r_[np.full(2 * k, 12.0), 8.0]), np.tile(games.date.values, 2), {}
    for d in sorted(set(games.date)):
        past, now = day < d, games.date.values == d
        b = np.linalg.solve(x[past].T @ x[past] + penalty, x[past].T @ left[past]) + start
        net = b[:k] + b[k:2 * k]
        out.update(zip(games.game_id[now], net[h[now]] - net[a[now]]))
    return pd.Series(out)


# ------------------------------------------- who was on court (play-by-play)

PLAYS = ["game_id", "season_type", "game_play_number", "period_number", "type_text", "away_score", "home_score",
         "athlete_id_1", "athlete_id_2", "sub_in_player_id", "sub_out_player_id", "is_technical", "is_substitution",
         "is_timeout", "is_ref_review", "clock_minutes", "clock_seconds", "home_team_id", "away_team_id",
         "possession_number", "offense_team_id", "game_date"]


def stretches(work, season, until):
    """Every stretch with the same ten men: points and possessions for each side."""
    plays = load(work, "plays", season, until, PLAYS).sort_values(["game_id", "game_play_number"])
    box = load(work, "player_box", season, until)
    box = box[box.athlete_id.notna()].assign(id=lambda t: t.athlete_id.astype(int), mn=lambda t: number(t.minutes))
    boxes, out = dict(tuple(box.groupby("game_id"))), []
    whole = lambda s: number(s, -1).astype(int).values
    for game, d in plays.groupby("game_id", sort=False):
        sheet = boxes.get(game)
        if sheet is None:
            continue
        home_id = int(d.home_team_id.iloc[0])
        side = {i: 0 if t == home_id else 1 for i, t, m in zip(sheet.id, sheet.team_id.astype(int), sheet.mn) if m > 0}
        starters = sheet.id[sheet.starter == True]                                             # noqa: E712
        court = [{i for i in starters if side.get(i) == s} for s in (0, 1)]
        period, one, two, came, went = (whole(d[c]) for c in ("period_number", "athlete_id_1", "athlete_id_2",
                                                              "sub_in_player_id", "sub_out_player_id"))
        swap = (d.is_substitution == True).values                                              # noqa: E712
        idle = ((d.is_technical == True) | (d.is_timeout == True) | (d.is_ref_review == True)  # noqa: E712
                | d.type_text.astype(str).str.contains("Technical|Ejection|Challenge")).values
        hs, as_, turn, ball = (whole(d[c]) for c in ("home_score", "away_score", "possession_number", "offense_team_id"))
        mm, ss = (number(d[c], np.nan).values for c in ("clock_minutes", "clock_seconds"))
        h_now = a_now = 0
        seconds, counted = collections.defaultdict(float), set()
        for p in sorted(set(period)):
            rows, first = np.flatnonzero(period == p), {}
            for k in rows:                       # who began the period: he acts, or goes off, before coming on
                if swap[k]:
                    if went[k] > 0:
                        first.setdefault(went[k], 1)
                    if came[k] > 0:
                        first.setdefault(came[k], 0)
                elif not idle[k]:
                    for man in (one[k], two[k]):
                        if man > 0:
                            first.setdefault(man, 1)
            if p > 1:
                began = [set(), set()]
                for man, on in first.items():
                    if on and man in side:
                        began[side[man]].add(man)
                for s in (0, 1):
                    for man in sorted(court[s], key=lambda m: -seconds.get(m, 0)):
                        if len(began[s]) < 5 and first.get(man) != 0:
                            began[s].add(man)
                court = began
            clock, h0, a0, trips = 720.0 if p <= 4 else 300.0, h_now, a_now, [0, 0]

            def close(t):
                spent = max(0.0, clock - t)
                for s in (0, 1):
                    for man in court[s]:
                        seconds[man] += spent
                if len(court[0]) == 5 and len(court[1]) == 5 and (spent or h_now != h0 or a_now != a0 or any(trips)):
                    out.append((game, h_now - h0, a_now - a0, trips[0], trips[1], sorted(court[0]), sorted(court[1])))

            for k in rows:
                t = mm[k] * 60 + ss[k] if mm[k] == mm[k] and ss[k] == ss[k] else clock
                if swap[k]:
                    close(t)
                    clock, h0, a0, trips = min(clock, t), h_now, a_now, [0, 0]
                    s = side.get(came[k], side.get(went[k]))
                    if s is not None:
                        court = [set(court[0]), set(court[1])]
                        court[s].discard(went[k])
                        if came[k] in side:
                            court[s].add(came[k])
                else:
                    h_now, a_now = max(h_now, hs[k]), max(a_now, as_[k])
                    key = (p, turn[k], ball[k])
                    if turn[k] >= 0 and ball[k] > 0 and key not in counted:
                        counted.add(key)
                        trips[0 if ball[k] == home_id else 1] += 1
            close(0.0)
    return pd.DataFrame(out, columns=["game_id", "hp", "ap", "hpos", "apos", "home", "away"])


def season_inputs(work, season, until):
    """(stretches, box rows) of a season, clubs only."""
    kept = os.path.join(work, "stretches_{}.pkl".format(season))
    if season < SEASON and os.path.exists(kept):
        s = pd.read_pickle(kept)
    else:
        s = stretches(work, season, until)
        if season < SEASON:
            s.to_pickle(kept)
    d = load(work, "player_box", season, until)
    d = d[d.athlete_id.notna() & d.team_abbreviation.isin(set(reports.CLUBS.values()))]
    b = pd.DataFrame({c: number(d[c]) for c in BOX}).assign(mn=number(d.minutes), id=d.athlete_id.astype(int),
                                                            date=pd.to_datetime(d.game_date.astype(str)), game_id=d.game_id)
    return s[s.game_id.isin(b.game_id)], b[b.mn > 0]


def contents(s, b):
    """A fingerprint of what the model reads from a season, so a revised public file is seen."""
    text = s.sort_values("game_id", kind="stable").to_csv(index=False) \
        + b.sort_values(["game_id", "id"]).drop(columns="date").to_csv(index=False)
    return {"games": int(b.game_id.nunique()), "stretches": len(s), "sha256": hashlib.sha256(text.encode()).hexdigest()}


# ------------------------------------------------- what each man is worth

def player_values(inputs, mondays):
    """{monday: {player: points per 100 possessions}}, None for a man with no record. Each uses only
    games before that Monday; older ones count for less (half after 400 days)."""
    s = pd.concat([x for x, _ in inputs], ignore_index=True)
    b = pd.concat([x for _, x in inputs], ignore_index=True)
    monday = lambda d: d - pd.to_timedelta(d.dt.day_of_week, unit="D")
    b["week"] = monday(b.date)
    s["week"] = s.game_id.map(b.drop_duplicates("game_id").set_index("game_id").week)
    ids = np.array(sorted(set(b.id)))
    at, n, fade = {p: i for i, p in enumerate(ids)}, len(ids), .5 ** (7 / HALF_LIFE)
    size = 2 * n + 2
    home, away = (np.array([[at[p] for p in five] for five in s[c]]) for c in ("home", "away"))
    hp, ap, hpos, apos = (s[c].values.astype(float) for c in ("hp", "ap", "hpos", "apos"))

    def equations(m, attack, defend, sign):
        k = int(m.sum())
        cols = np.c_[attack[m], n + defend[m], np.full(k, 2 * n), np.full(k, 2 * n + 1)].ravel()
        vals = np.tile(np.r_[np.ones(5), -np.ones(5), sign, 1.0], k)
        return scipy.sparse.csr_matrix((vals, (np.repeat(np.arange(k), 12), cols)), shape=(k, size))

    g, y, totals, out = np.zeros((size, size)), np.zeros(size), np.zeros((n, len(BOX) + 2)), {}
    weekly, week = dict(tuple(b.assign(g=1.0).groupby("week"))), s.week.values
    for w in pd.date_range(s.week.min(), max(mondays), freq="7D"):
        if w in mondays:
            out[w] = _solve_week(g, y, totals, ids, n)
        m = week == np.datetime64(w)
        if m.any():
            for x, trips, points in ((equations(m, home, away, 1.0), hpos[m], hp[m]), (equations(m, away, home, -1.0), apos[m], ap[m])):
                t = (x.T @ x.multiply(trips[:, None]).tocsr()).tocoo()
                g[t.row, t.col] += t.data
                y += x.T @ (100 * points)
        if w in weekly:
            e = weekly[w].groupby("id")[BOX + ["mn", "g"]].sum()
            totals[[at[p] for p in e.index]] += e.values
        g *= fade
        y *= fade
        totals *= fade
    return out


def _solve_week(g, y, totals, ids, n):
    seen = np.flatnonzero(np.diag(g)[:n] >= 1)
    mn, gm = totals[seen, -2], totals[seen, -1]
    league = totals[seen, :-2].sum(0) / mn.sum()
    box = np.c_[(totals[seen, :-2] + 300 * league) / (mn + 300)[:, None] * 36, (mn + 50) / (gm + 5)]
    mean = (box * mn[:, None]).sum(0) / mn.sum()
    spread = np.sqrt(((box - mean) ** 2 * mn[:, None]).sum(0) / mn.sum())
    box, newcomer = (box - mean) / spread, (np.r_[league * 36, 10.0] - mean) / spread
    k, c = len(seen), box.shape[1]
    q = np.r_[seen, n + seen, 2 * n, 2 * n + 1]
    a = g[np.ix_(q, q)]
    t = np.zeros((2 * k + 2, 2 * c))
    t[:k, :c] = t[k:2 * k, c:] = box
    at = a @ t
    left = np.block([[a, at], [at.T, t.T @ at]]) + np.diag(np.r_[np.full(2 * k, SHRINK), 1e-3, 1e-3, np.full(2 * c, SHRINK_BOX)])
    x = scipy.linalg.solve(left, np.r_[y[q], t.T @ y[q]], assume_a="pos")
    part = x[2 * k + 2:2 * k + 2 + c], x[2 * k + 2 + c:]
    worth = x[:k] + box @ part[0] + x[k:2 * k] + box @ part[1]
    return dict(zip(ids[seen].tolist(), worth)), float(newcomer @ part[0] + newcomer @ part[1])


# ------------------------------------------------------------- the line-ups

def expected(minutes):
    """Usual minutes to 240: spare ones go to men with room under 40."""
    total = minutes.sum()
    if total <= 0:
        return minutes
    if total < 240:
        room = minutes * np.maximum(40 - minutes, 0)
        if room.sum() > 0:
            minutes = minutes + (240 - total) * room / room.sum()
    return minutes * 240 / minutes.sum()


def lineups(games, box):
    """{(game, club): (minutes already in its ratings, [(player, usual minutes, games missed)])}."""
    sheets = {k: dict(zip(d.id, d.mn)) for k, d in box.groupby(["game_id", "club"])}
    club, minutes, last_club, last_game, out = (collections.defaultdict(list), collections.defaultdict(list), {}, {}, {})
    for _, today in games.groupby("date"):
        for g in today.itertuples():
            for t in (g.home, g.away):
                past = club[t]
                if len(past) < 3:
                    continue
                weight = .5 ** (np.arange(len(past))[::-1] / 20)
                weight, rated = weight / weight.sum(), collections.defaultdict(float)
                for w, sheet in zip(weight, past):
                    for man, m in sheet.items():
                        rated[man] += 240 * w * m / sum(sheet.values())
                pool = [(man, float(np.mean(minutes[(man, t)][-10:])), len(past) - 1 - last_game[(man, t)])
                        for man, c in sorted(last_club.items()) if c == t]
                out[(g.game_id, t)] = dict(rated), pool
        for g in today.itertuples():
            for t in (g.home, g.away):
                sheet = {man: m for man, m in sheets.get((g.game_id, t), {}).items() if m > 0}
                if not sheet:
                    continue
                club[t].append(sheet)
                for man, m in sheet.items():
                    minutes[(man, t)].append(m)
                    last_club[man], last_game[(man, t)] = t, len(club[t]) - 1
    return out


def strength(pair, statuses, values, share):
    """(tonight's expected line-up, the line-ups already in the ratings), points per 100 possessions."""
    (rated, pool), (worth, newcomer) = pair, values
    bucket = lambda missed: 0 if missed == 0 else 1 if missed <= 4 else 2
    portion = []
    for man, _, missed in pool:
        usual = share["no_report"]["x|{}".format(bucket(missed))]
        said = None if statuses is None else statuses.get(man, "Unlisted")
        portion.append(usual if said is None else share["report"].get("{}|{}".format(said, bucket(missed)), usual))
    tonight = expected(np.array(portion) * np.array([m for _, m, _ in pool]))
    value = lambda man: worth.get(man, newcomer)
    return (sum(m * value(man) for m, (man, _, _) in zip(tonight, pool)) / 48,
            sum(m * value(man) for man, m in rated.items()) / 48)


# ------------------------------------------------------------------ the run

class Rebuild:
    def __init__(self, work, until, workers=4):
        self.frozen = json.load(open(os.path.join(HERE, "frozen.json"), encoding="utf-8"))
        self.games = season_games(work, until)
        self.features = club_features(self.games, self.frozen)
        self.day = dict(zip(self.games.game_id, self.games.date))
        seasons = range(FIRST_SEASON, SEASON + 1)
        with concurrent.futures.ProcessPoolExecutor(workers) as pool:
            inputs = list(pool.map(season_inputs, *zip(*((work, s, until) for s in seasons))))
        self.contents = {str(s): contents(*x) for s, x in zip(seasons, inputs) if s < SEASON}
        sheets = []
        for s in range(NAMES_FROM, SEASON + 1):
            d = load(work, "player_box", s, until)
            sheets.append(d[d.athlete_id.notna()].assign(season=s))
        sheets = pd.concat(sheets)
        self.names = reports.Names(zip(sheets.game_date.astype(str), sheets.season, sheets.team_abbreviation,
                                       sheets.athlete_id.astype(int), sheets.athlete_display_name.astype(str)))
        now = sheets[(sheets.season == SEASON) & sheets.game_id.astype(str).isin(self.day)]
        self.lineups = lineups(self.games, pd.DataFrame({"game_id": now.game_id.astype(str), "club": now.team_abbreviation,
                                                         "id": now.athlete_id.astype(int), "mn": number(now.minutes)}))
        week = lambda d: pd.Timestamp(d) - pd.Timedelta(days=pd.Timestamp(d).day_of_week)
        self.week = {g: week(d) for g, d in self.day.items()}
        self.values = player_values(inputs, sorted(set(self.week.values())))

    def forecast(self, game, report):
        """One game's chance from one parsed report, with what could not be read said out loud."""
        g = self.games[self.games.game_id == game].iloc[0]
        listed = datetime.date.fromisoformat(g.date).strftime("%m/%d/%Y")
        unknown, silent, side = [], [], {}
        for club in (g.home, g.away):
            rows = [r for r in report["rows"] if r[0] == listed and r[1] == club]
            statuses = {} if rows else None          # a club that has sent nothing in is unknown, not healthy
            for _, _, name, status in rows:
                man = self.names.find(SEASON, club, name, g.date)
                if man is None:
                    unknown.append("{} ({}, {})".format(name, club, status))
                else:
                    statuses[man] = status
            if statuses is None:
                silent.append(club)
            side[club] = strength(self.lineups[(game, club)], statuses, self.values[self.week[game]], self.frozen["share_by_status"])
        x = dict(self.features.loc[game])
        x["v_rep"] = side[g.home][0] - side[g.away][0]
        x["va_rep"] = x["v_rep"] - (side[g.home][1] - side[g.away][1])
        points = sum(w * x[k] for k, w in self.frozen["weights"].items())
        return {"chance": 1 / (1 + math.exp(-self.frozen["link"] * points)), "names_not_matched": unknown,
                "clubs_with_no_report": silent}

    def reference(self, archive):
        """(passed, mean difference, largest) against the forecasts made when the plan was written."""
        with open(os.path.join(HERE, "reference.json"), encoding="utf-8") as handle:
            kept = json.load(handle)["games"]
        gaps = [abs(self.forecast(g, archive.get(r["report"]))["chance"] - r["chance"]) if g in self.day else 1.0
                for g, r in kept.items()]                # a game the files have lost is not reproduced
        mean, most = sum(gaps) / len(gaps), max(gaps)
        return mean <= REFERENCE_MEAN and most <= REFERENCE_MAX, mean, most


def main(argv=None, today=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--decisions", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--work", required=True, help="a folder outside the repository, about 400 MB")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(argv)
    with open(args.decisions, encoding="utf-8") as handle:
        asked = json.load(handle)
    no = study.why_not_yet(today or study.eastern_day(datetime.datetime.now(datetime.timezone.utc)))
    if no and max([asked["last"]] + [r["day"] for r in asked["rows"]]) > study.OPEN_DATA_ENDS:
        print("not yet: " + no)
        return 3
    os.makedirs(args.work, exist_ok=True)
    built = Rebuild(args.work, asked["last"], args.workers)
    changed = [s for s, c in built.contents.items() if c != built.frozen["closed_seasons"].get(s)]
    print("earlier seasons whose public files now read differently:", changed or "none")
    archive = reports.Archive(os.path.join(args.work, "reports"), requests.Session())
    passed, mean, most = built.reference(archive)
    print("reference forecasts: mean difference {:.6f}, largest {:.6f}: {}".format(mean, most, "pass" if passed else "FAIL"))
    rows = []
    for r in asked["rows"]:
        if r["why_not"]:
            continue
        game, row = r["event_id"], {"event_id": r["event_id"], "day": r["day"], "at": r["at"]}
        rows.append(row)
        # A game these files lack is SAID here and still counted: study.py takes the games played from
        # ESPN's schedule, because a file short of games would otherwise shorten the count as well.
        if game not in built.day:
            row["why_not"] = "not in the box-score files"
            continue
        if built.day[game] != r["day"]:
            row["why_not"] = "the box-score files have it on another day"
            continue
        if built.features.played[game] < study.MIN_PRIOR_GAMES:
            row["why_not"] = "a club has under five earlier games in the box-score files"
            continue
        name, report = reports.choose(study.instant(r["at"]), archive.get)
        row["report"] = name
        if report is None:
            row["why_not"] = "no injury report readable ten minutes before the price"
        else:
            row.update(built.forecast(game, report), uploaded=report["uploaded"].isoformat())
    with open(args.out, "w", encoding="utf-8") as out:
        json.dump({"first": asked["first"], "last": asked["last"], "frozen": study.fingerprints(), "reference_ok": passed,
                   "reference": [mean, most], "changed_seasons": changed, "box_days": built.day, "rows": rows}, out, indent=1)
    print("forecasts file sha256 " + study.digest(open(args.out, "rb").read()))
    print("{} forecasts for {} priced games; names not matched {}; club reports missing {}".format(
        sum("chance" in r for r in rows), len(rows), sum(len(r.get("names_not_matched", ())) for r in rows),
        sum(len(r.get("clubs_with_no_report", ())) for r in rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
