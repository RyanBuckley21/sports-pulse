"""A MADE-UP season in the box-score file's layout, with every awkward case. No real game or player.
    python3 -I synth.py OUT.parquet 2024 SEED [flat]      flat: nobody differs from the pool in a way that recent form could show"""
import datetime as dt, sys
import numpy as np, pandas as pd
def season(year, seed):
    g = np.random.default_rng(seed); rows = []; gid = 900000000 + year * 10000; day = dt.date(year - 1, 10, 24); cup = {2024: "2023-12-09", 2025: "2024-12-17"}[year]
    roster = {t: [t * 100 + k for k in range(12)] for t in range(1, 31)}; pid = lambda i: 7000000 + i
    skill = {i: dict(mn=max(8, 35 - 2.4 * (i % 100) + g.normal(0, 1)), pts=g.uniform(.3, .8), reb=g.uniform(.08, .35), ast=g.uniform(.04, .28), fg3=g.uniform(.01, .09), stl=g.uniform(.01, .05), blk=g.uniform(.005, .05)) for t in roster for i in roster[t]}
    def box(h, a, d, kind=2, clubs=None):
        nonlocal gid; gid += 1; two = []
        for t in (h, a):
            r = []
            for i in roster.get(t, roster[1]):
                s = skill[i]; out = g.random() < .07 or i % 100 >= 10 and g.random() < .5
                if out and g.random() < .3: continue                                   # not in the box score at all
                m = 0 if out else int(np.clip(g.normal(s["mn"], 5), 1, 46)); q = {k: int(g.poisson(s[k] * m * g.gamma(12, 1 / 12))) for k in ("pts", "reb", "ast", "fg3", "stl", "blk")}
                r.append(dict(athlete_id=float(pid(i)), team_id=t, starter=i % 100 < 5, did_not_play=out, minutes=np.nan if out else float(m), points=np.nan if out else 3. * q["fg3"] + q["pts"], rebounds=q["reb"], assists=q["ast"], three_point_field_goals_made=q["fg3"], steals=q["stl"], blocks=q["blk"]))
            for x in r:
                if x["did_not_play"]: x.update({k: np.nan for k in ("rebounds", "assists", "three_point_field_goals_made", "steals", "blocks")})
            two.append(r)
        sc = [int(np.nansum([x["points"] for x in r])) for r in two]
        for j, r in enumerate(two):
            for x in r: rows.append(dict(x, game_id=gid, season=year, season_type=kind, game_date=d.isoformat(), opponent_team_id=(a, h)[j], home_away=("home", "away")[j], team_score=sc[j], opponent_team_score=sc[1 - j]))
        return gid
    for rnd in range(82):                                    # 82 rounds of 15 games, each round over one, two or three days
        o = g.permutation(range(1, 31)); parts = [[15], [8, 7], [11, 3, 1]][rnd % 3]; j = 0
        for n in parts:
            if day.isoformat() == cup: day += dt.timedelta(days=1)
            for _ in range(n): box(int(o[2 * j]), int(o[2 * j + 1]), day); j += 1
            day += dt.timedelta(days=1)
        if rnd == 40:                                        # a trade, and a ghost: the old club still lists him that night
            x, y = roster[1][1], roster[2][1]; roster[1][1], roster[2][1] = y, x
    end = day
    box(3, 4, dt.date.fromisoformat(cup)); box(31, 32, end - dt.timedelta(days=40)); box(5, 6, end + dt.timedelta(days=3), 3); box(7, 8, end + dt.timedelta(days=2), 5)
    d = pd.DataFrame(rows); real = d[(d.season_type == 2) & (d.team_id < 31) & (d.game_date != cup)]
    games = list(real.game_id.drop_duplicates()); at = lambda n: d.game_id == games[n]
    d.loc[d[at(700)].index[0], "points"] += 1                                             # points do not add up: unreadable
    k = d[at(650) & (d.did_not_play == False)].index; d.loc[k[0], "athlete_id"] = np.nan  # noqa: E712  a line with no name
    k = d[at(660) & (d.did_not_play == False)].index; d.loc[k[0], "assists"] = np.nan; d.loc[k[1], "minutes"] = np.nan   # noqa: E712
    k = d[at(670) & d.did_not_play].index
    if len(k): d.loc[k[0], ["did_not_play"]] = False; d.loc[k[0], ["points", "rebounds", "assists", "three_point_field_goals_made", "steals", "blocks"]] = 0.   # a blank line
    return d
if __name__ == "__main__": season(int(sys.argv[2]), int(sys.argv[3])).to_parquet(sys.argv[1], index=False)
