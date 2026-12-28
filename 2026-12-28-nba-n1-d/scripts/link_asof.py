"""link.py with one change: a listed name is matched with box scores of EARLIER DAYS only (the registered study's Names class, read only). Run in WORK/nba."""
import sys,collections,json,pickle,pandas as pd; sys.path.insert(0,'src'); sys.path.insert(0,sys.argv[1]+'/tools/nba_movement')
from reports import Names
G=pd.read_pickle('out/G.pkl'); LAST=str(G.season.max()); A=[]
import os
for y in range(2018,2028):
    f=f'raw/player_box_{y}.parquet'
    if not os.path.exists(f): continue
    p=pd.read_parquet(f); p=p[p.athlete_id.notna()]; A+=list(zip(p.game_date.astype(str).str[:10],[y]*len(p),p.team_abbreviation,p.athlete_id.astype(int).astype(str),p.athlete_display_name))
N=Names([a for a in A if a[4]])
idx=pd.read_pickle('out/pdfidx.pkl'); idx=idx[idx.file.notna()]; rep={r['file']:r for r in sum((json.load(open(f'out/rep_{k}.json')) for k in range(4)),[])}
fF={f.isoformat():n for f,n in zip(idx.F[idx.kind=='F'],idx.file[idx.kind=='F'])}; out={}; c=collections.Counter()
for g in G[(G.date>='2018-12-20')&(G.season<=2026)].itertuples():
    ds=pd.Timestamp(g.date).strftime('%m/%d/%Y'); r=rep.get(fF.get(g.F.isoformat()))
    for t in(g.home,g.away):
        out[(g.date,t,'M')]=None; rows=[z for z in r['rows'] if z[0]==ds and z[1]==t] if r else []
        if not rows: out[(g.date,t,'F')]=None; continue
        d={}
        for z in rows:
            i=N.find(g.season,t,z[2],g.date); c['matched' if i else 'unmatched']+=1
            if i: d[str(i)]=z[3]
        out[(g.date,t,'F')]=d
pickle.dump(out,open('out/status.pkl','wb')); print(dict(c))
if len(sys.argv)>2:
    o=pickle.load(open(sys.argv[2],'rb')); k=[q for q in out if q[2]=='F' and q in o]; print('club-games with a report',sum(out[q] is not None for q in k),'any difference',sum((out[q] or {})!=(o[q] or {}) for q in k)); x=collections.Counter()
    for q in k:
        a,b=out[q] or {},o[q] or {}; x['only original']+=len(set(b)-set(a)); x['only earlier-games']+=len(set(a)-set(b)); x['both']+=len(set(a)&set(b))
    print(dict(x))
