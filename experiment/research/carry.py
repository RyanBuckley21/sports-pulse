"""freeze: elo, passer history and player values as they stood when last season ended"""
import sys; sys.path.insert(0,'experiment/research')
import json,re,numpy as np,pandas as pd,warnings; warnings.filterwarnings('ignore')
S='work/'; al={'OAK':'LV','SD':'LAC','STL':'LA'}; out={}
# ---- NFL
El={};last={}
for r in pd.read_csv(S+'rost/games.csv',low_memory=False).query('season>=2002 and season<2026 and home_score==home_score').sort_values(['season','week','gameday']).itertuples():
    h,a=al.get(r.home_team,r.home_team),al.get(r.away_team,r.away_team)
    for t in(h,a):
        if t not in El: El[t]=1505.
        if last.get(t)!=r.season:
            if t in last: El[t]=El[t]*2/3+1505/3
            last[t]=r.season
    d=El[h]-El[a]+(0 if r.location!='Home' else 55); p=1/(1+10**(-d/400)); mv=r.home_score-r.away_score; s=1. if mv>0 else .5 if mv==0 else 0.; k=20*np.log(abs(mv)+1)*2.2/((d if mv>0 else -d)*.001+2.2); El[h]+=k*(s-p); El[a]-=k*(s-p)
Q=pd.read_pickle(S+'data/nfl_qbg.pkl'); Q['k']=Q.season*100+Q.week; Q=Q.sort_values('k'); lg=Q.groupby('season').apply(lambda d:d.e.sum()/d.n.sum())
src=open('experiment/research/nfl_feat.py').read(); 
# the QB rating constants the research chose on 2010-14
P=pd.read_pickle(S+'data/prodq2.pkl')
H={q:(d.k.values,d.n.values.astype(float),(d.e.values-d.n.values*lg.reindex(d.season-1).fillna(.05).values)) for q,d in Q.groupby('passer_player_id')}
body='def qr('+src.split('def qr(')[1].split("P=pd.read_pickle")[0]+'def score('+src.split('def score(')[1].split("Q['tk']=")[0]; exec(body); print('qb constants',K0,half,repl)
act=set(Q[(Q.season>=2021)&(Q.season<2026)].passer_player_id); hist={q:[[int(k),int(n),round(float(e),4)] for k,n,e in zip(*H[q]) if k<202600] for q in act}
base={}
for t,d in Q[Q.season==2025].groupby('posteam'): base[t]={q:int(n) for q,n in d.groupby('passer_player_id').n.sum().items()}
out['nfl']=dict(elo={k:float(v) for k,v in El.items()},qb=dict(K0=float(K0),half=float(half),repl=float(repl),league_mean=float(lg[2025]),history=hist,last_season=base))
# ---- NBA
X=pd.read_pickle(S+'data/nba_X.pkl'); w=open('experiment/research/nba_wf.py').read().split('X=G.join')[0]; w=w.replace("for s,g in G.groupby('season'):\n","for s,g in G.groupby('season'):\n    if s==2027: SNAP=dict(elo)\n",1); ns={}; exec(w,ns); out['nba']=dict(elo={k:float(v) for k,v in ns['SNAP'].items()})
f=open('experiment/research/nba_feat.py').read(); a=f.index("G=X[['gid'"); hd=f[:f.index("MM=['ortg'")]; pl=f[f.index("p=pd.concat([pd.read_parquet(S+f'src/nba/player_"):f.index("for sd in('home','away'): z=np.array([out.get")]
pl=pl.replace("carry={}; out={}","carry={}; out={}; CARRY={}").replace("for s,ds in p.groupby('season'):\n","for s,ds in p.groupby('season'):\n    CARRY[s]=(dict(carry),float(lgm.get(s-1,.36)))\n",1)
g={}; exec(hd.replace('from rate import *','from rate import *')+pl,g); c,lm=g['CARRY'][2027]; out['nba'].update(players={str(int(k)):[round(float(v[0]),2),round(float(v[1]),3)] for k,v in c.items()},league_gs_per_min=lm); print('nba carry',len(c),'league',lm)
# ---- CFB
w=open('experiment/research/cfb_wf.py').read().split("F=C[C.fbs]")[0].replace("for r in C.itertuples():\n","for r in C.itertuples():\n    if r.season==2026 and SNAP is None: SNAP=dict(R)\n",1); ns={'SNAP':None}; exec(w,ns); out['cfb']=dict(elo={k:float(v) for k,v in ns['SNAP'].items()})
Q=pd.read_pickle(S+'data/cfb_qbg.pkl'); Q['gid']=Q.game_id.astype(int); f=open('experiment/research/cfb_feat.py').read(); ns={}; exec(f.split("A=pd.read_pickle")[0],ns); G=ns['G']; Q=Q.merge(G[['gid','t']],on='gid'); Q['k']=Q.season*1000+Q.t; Q=Q[(Q.passer_player_name.astype(str).str.upper()!='TEAM')].sort_values('k'); q=Q[(Q.season>=2021)&(Q.season<2026)]
out['cfb']['passers']={n:[[int(k),int(m),round(float(e),4),t] for k,m,e,t in zip(d.k,d.n,d.e,d.pos_team)] for n,d in q.groupby('passer_player_name')}
json.dump(out,open(S+'p3/state/carry.json','w')); print({s:{k:len(v) for k,v in o.items() if hasattr(v,'__len__')} for s,o in out.items()})
