"""Usage: python -I matchup.py player_box_2024.parquet player_box_2025.parquet"""
import sys, numpy as np, pandas as pd
STATS={"points":"points","rebounds":"rebounds","assists":"assists","threes":"three_point_field_goals_made","steals":"steals","blocks":"blocks"}
rng=np.random.default_rng(17); cols=["game_id","season","season_type","game_date","athlete_id","team_id","opponent_team_id","minutes","did_not_play","athlete_position_abbreviation","field_goals_attempted","free_throws_attempted","offensive_rebounds","turnovers"]+list(STATS.values())
parts=[]
for f in sys.argv[1:]:
    d=pd.read_parquet(f,columns=cols,filters=[("season_type","==",2)])
    d=d[d.team_id.astype(int).between(1,30)&d.opponent_team_id.astype(int).between(1,30)]
    d=d[~d.did_not_play.fillna(False).astype(bool)&(d.minutes.astype(float)>0)].copy()
    print(f.split("/")[-1],"season",d.season.unique(),"games",d.game_id.nunique(),"player-games",len(d),"positions",dict(d.athlete_position_abbreviation.value_counts()))
    parts.append(d)
d=pd.concat(parts); d["min"]=d.minutes.astype(float)
d["pos"]=d.athlete_position_abbreviation.map(lambda p:{"PG":"G","SG":"G","G":"G","SF":"F","PF":"F","F":"F","GF":"F","C":"C","FC":"C"}.get(p))
print("no position group:",int(d.pos.isna().sum())); d=d[d.pos.notna()].copy()
tp=d.groupby(["season","game_id","team_id"])[["field_goals_attempted","free_throws_attempted","offensive_rebounds","turnovers"]].sum().astype(float)
poss=(tp.field_goals_attempted+.44*tp.free_throws_attempted-tp.offensive_rebounds+tp.turnovers).rename("poss")
d=d.merge(poss.reset_index(),on=["season","game_id","team_id"])
g=d[["season","opponent_team_id","game_id","game_date"]].drop_duplicates(["season","opponent_team_id","game_id"]).sort_values(["game_date","game_id"])
g["n"]=g.groupby(["season","opponent_team_id"]).cumcount(); d=d.merge(g[["season","opponent_team_id","game_id","n"]],on=["season","opponent_team_id","game_id"])
d["def"]=d.season.astype(str)+"-"+d.opponent_team_id.astype(str); k=[d.season,d.athlete_id]; d["early"]=d.n<30
M=d.groupby(k)["min"].transform("sum")-d["min"]
print("\n%-9s %s | raw: r, still top5 | adjusted: r, still top5 | later lift for a 20+ min player vs the 5 most generous (adjusted ranking): amount [95%%], %% of his own rate | same, raw ranking"%("stat","pos"))
for s,c in STATS.items():
    v=d[c].astype(float); S=v.groupby(k).transform("sum")-v
    e=np.where(M>=100,S/M.clip(lower=1)*d["min"],np.nan); d["v"]=v; d["e"]=e; d["diff"]=v-e
    for p in "GFC":
        x=d[d.pos==p]; ga=x.groupby(["season","def","early","game_id"]).agg(raw=("v","sum"),diff=("diff","sum"),poss=("poss","first")).reset_index()
        a=ga.groupby(["season","def","early"]).agg(raw=("raw","mean"),diff=("diff","sum"),poss=("poss","sum")); a["adj"]=100*a["diff"]/a.poss
        out=[]; top={}
        for m in("raw","adj"):
            w=a[m].unstack("early"); rs=[];st=0;T=[]
            for y,q in w.groupby(level=0):
                rs.append(q[True].corr(q[False])); t=set(q[True].nlargest(5).index); st+=len(t&set(q[False].nlargest(5).index)); T+=[i[1] for i in t]
            top[m]=T; out.append("%.2f  %2d/10"%(np.mean(rs),st))
        r=[]
        for m in("adj","raw"):
            z=x[(~x.early)&(x["min"]>=20)&x["diff"].notna()&x["def"].isin(top[m])]
            q=z.groupby("def").agg(d=("diff","sum"),n=("diff","size"),e=("e","sum")).values
            b=q[rng.integers(0,len(q),(2000,len(q)))].sum(1); bb=b[:,0]/b[:,1]; L,H=np.percentile(bb,[2.5,97.5]); t=q.sum(0)
            r.append("%+.2f [%+.2f, %+.2f] %+.1f%% n=%d"%(t[0]/t[1],L,H,100*t[0]/t[2],t[1]))
        print("%-9s %s | %s | %s | %s | %s"%(s,p,*out,*r))
