"""Box-score file -> the live site's nba_player_logs.json layout, one season.

    python3 -I convert.py player_box_2024.parquet 2024 OUT.json

Reads regular-season rows only (the filter runs inside the file reader), and stops
unless the season is whole: 1,230 games, 82 a club. Prints counts, never a statistic."""
import collections, json, math, sys
import pyarrow.compute as pc, pyarrow.parquet as pq
COLS = ["game_id", "season", "season_type", "game_date", "athlete_id", "team_id", "opponent_team_id", "home_away", "team_score", "opponent_team_score",
        "starter", "did_not_play", "minutes", "points", "rebounds", "assists", "three_point_field_goals_made", "steals", "blocks"]
STATS = COLS[12:]
#: The Cup final is filed as a regular-season game and counts for nothing.
CUP = {2024: "2023-12-09", 2025: "2024-12-17"}

class Stop(SystemExit): pass
def null(v): return v is None or isinstance(v, float) and math.isnan(v)
def num(v):
    if null(v) or str(v).strip() in ("", "--"): return None
    f = float(v); return int(f) if f == int(f) else f
def side(rows):
    """[id] listed and did not play, else [id, started, min, pts, reb, ast, fg3, stl, blk]. Raises ValueError on a box nobody can use."""
    out, total, seen = [], 0, set()
    for r in rows:
        pid = "" if null(r["athlete_id"]) else str(int(r["athlete_id"]))
        if pid and pid in seen: raise ValueError("a player is listed twice")
        seen.add(pid)
        if null(r["did_not_play"]): raise ValueError("played or not is unknown")
        s = [num(r[c]) for c in STATS]
        if r["did_not_play"] or s[0] is None and not any(s):          # a DNP, or a blank line of zeros
            if pid: out.append([pid])
            continue
        if s[1] is None: raise ValueError("a player who played has no points")
        total += s[1]; out.append([pid, 1 if r["starter"] else 0] + s)
    if total != num(rows[0]["team_score"]): raise ValueError("points do not add up to the score")
    return out
def convert(path, season):
    q = (pc.field("season_type") == 2)
    rows = pq.read_table(path, columns=COLS, filters=q).to_pylist()
    if {int(r["season"]) for r in rows} != {season}: raise Stop("another season is in the file")
    by = collections.OrderedDict()
    for r in rows: by.setdefault(str(int(r["game_id"])), []).append(r)
    games, missing, clubs, left = [], [], collections.Counter(), collections.Counter()
    for gid, rs in by.items():
        ids = {int(r["team_id"]) for r in rs} | {int(r["opponent_team_id"]) for r in rs}
        day = {str(r["game_date"])[:10] for r in rs}
        if not all(1 <= t <= 30 for t in ids): left["not two NBA clubs"] += 1; continue
        if len(day) != 1 or len(ids) != 2: raise Stop(f"game {gid}: {sorted(day)}, clubs {sorted(ids)}")
        day = day.pop()
        if day == CUP[season]: left["Cup final"] += 1; continue
        home = {int(r["team_id"]) if r["home_away"] == "home" else int(r["opponent_team_id"]) for r in rs}
        if len(home) != 1: raise Stop(f"game {gid}: home club unclear")
        h = home.pop(); a = (ids - {h}).pop(); clubs[h] += 1; clubs[a] += 1
        head = {"id": gid, "d": day, "h": str(h), "a": str(a)}
        try:
            two = {k: [r for r in rs if int(r["team_id"]) == t] for k, t in (("h", h), ("a", a))}
            if not two["h"] or not two["a"]: raise ValueError("one club is not in the box score")
            out = {k: side(v) for k, v in two.items()}
            if any(r[0] and r[0] in {x[0] for x in out["a"]} for r in out["h"]): raise ValueError("a player is listed for both clubs")
            games.append(dict(head, rows=out))
        except ValueError as e: missing.append(dict(head, why=str(e)))
    if left["Cup final"] > 1: raise Stop("more than one game on the Cup final's day")
    if len(games) + len(missing) != 1230 or len(clubs) != 30 or set(clubs.values()) != {82}:
        raise Stop(f"the season is not whole: {len(games)} + {len(missing)} games, clubs {len(clubs)}, games a club {sorted(set(clubs.values()))}")
    # nba_player_logs.drop_ghosts: a DNP on a day he played for another club comes out.
    played, ghosts = {}, 0
    for g in games:
        for k in "ha":
            for r in g["rows"][k]:
                if r[0] and len(r) > 1:
                    if (r[0], g["d"]) in played: raise Stop(f"player {r[0]} played twice on {g['d']}")
                    played[r[0], g["d"]] = 1
    for g in games:
        for k in "ha":
            keep = [r for r in g["rows"][k] if len(r) > 1 or (r[0], g["d"]) not in played]
            ghosts += len(g["rows"][k]) - len(keep); g["rows"][k] = keep
    games.sort(key=lambda g: (g["d"], int(g["id"]))); missing.sort(key=lambda g: (g["d"], int(g["id"])))
    lines = [r for g in games for k in "ha" for r in g["rows"][k]]; ids = sorted({r[0] for r in lines if r[0]}, key=int)
    info = dict(season=season, games=len(games), unusable=collections.Counter(m["why"] for m in missing), left_out=left, first=games[0]["d"], last=games[-1]["d"], players=len(ids),
                played=sum(len(r) > 1 for r in lines), listed_dnp=sum(len(r) == 1 for r in lines), without_a_name=sum(not r[0] for r in lines), with_a_missing_number=sum(None in r for r in lines), ghosts=ghosts)
    # Names are left as ids on purpose: nothing may lean on one.
    return dict(season=season, fields=["id", "started", "min", "pts", "reb", "ast", "fg3", "stl", "blk"], teams={}, players={i: [i, ""] for i in ids}, missing=missing, games=games), info
if __name__ == "__main__":
    data, info = convert(sys.argv[1], int(sys.argv[2]))
    json.dump(data, open(sys.argv[3], "w"), separators=(",", ":")); print(json.dumps(info))
