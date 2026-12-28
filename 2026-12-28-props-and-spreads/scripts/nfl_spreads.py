"""Question 5: NFL 2024 lines against a simple projection. Question 6: spreads and teasers."""
import numpy as np,pandas as pd
from step2 import cl,roi
from proj import ew
p=pd.read_csv('/tmp/d/players.csv',low_memory=False).dropna(subset=['espn_id','gsis_id']); e2g=dict(zip(p.espn_id.astype(int).astype(str),p.gsis_id))
S=pd.concat([pd.read_csv(f'/tmp/d/sp{y}.csv',low_memory=False) for y in(2022,2023,2024)]); S=S[S.season_type=='REG']
G=pd.read_csv('/tmp/d/games.csv'); G['game']=G.espn.astype('Int64').astype(str); L=pd.read_pickle('/tmp/d/lines.pkl'); L=L[(L.lg=='nfl')&(L.season==2024)&(L.book=='ESPN BET')].copy(); assert set(L.season)=={2024}
MK={'Total Receiving Yards (incl. overtime)':('receiving_yards','targets'),'Total Receptions (incl. overtime)':('receptions','targets'),'Total Rushing Yards (incl. overtime)':('rushing_yards','carries'),'Total Passing Yards (incl. overtime)':('passing_yards','attempts')}
L['pid']=L.ath.map(e2g); gm=G[G.season==2024].set_index('game'); L['week']=L.game.map(gm.week); L['date']=L.game.map(gm.gameday); L['late']=(pd.to_datetime(L.stamp,utc=True)-pd.Timedelta(hours=3)-pd.to_datetime(L.game.map(gm.gameday+' '+gm.gametime)).dt.tz_localize('America/New_York').dt.tz_convert('UTC')).dt.total_seconds()/60
print('NFL 2024 matched players',round(L.pid.notna().mean(),3),'stamp minus kickoff, minutes:',L.late.quantile([.05,.5,.95]).round().tolist())
for t,(c,v) in MK.items():
    s=S[S[v]>0].sort_values(['player_id','season','week']).copy(); s['ath']=s.player_id; s['n']=s.groupby('ath').cumcount(); s['s0']=s.groupby(['ath','season'])[c].transform(lambda x:x.shift().expanding().mean()); one=np.ones(len(s))
    vol=ew(s,s[v].astype(float).values,4)/np.maximum(ew(s,one,4),1e-9); w=ew(s,s[v].astype(float).values,12); q=s[s.season==2022]; lg=q[c].sum()/q[v].sum(); k=25; s['B2']=vol*(ew(s,s[c].astype(float).values,12)+k*lg)/(w+k)
    s['s0']=s.s0.fillna(s.B2); m=L[(L.type==t)&L.line.notna()].merge(s[['player_id','season','week','n','B2','s0',c]],left_on=['pid','season','week'],right_on=['player_id','season','week']); m=m[(m.n>=4)]; o,u=1/m.p,1/m.p_u; m['q']=o/(o+u); m=m[(o+u-1).between(0,.15)&m.q.between(.2,.8)]; m=m[m[c]!=m.line]
    y=(m[c]>m.line).astype(float).values; x=((m.B2-m.line)/(m[c]-m.line).std()).values; b,se=cl(np.c_[np.ones(len(m)),np.log(m.q/(1-m.q)),x],y,m.date.values); ro,ru=np.where(y==1,m.p-1,-1.),np.where(y==0,m.p_u-1,-1.); mv=m.line-m.oline; z=mv!=0
    print(f'{c}: n {len(m)}, games {m.game.nunique()}, miss season avg {abs(m[c]-m.s0).mean():.2f} B2 {abs(m[c]-m.B2).mean():.2f} line {abs(m[c]-m.line).mean():.2f}; line-move slope {np.dot(mv[z],(m[c]-m.oline)[z])/np.dot(mv[z],mv[z]):.2f}; over hit {y.mean():.3f} said {m.q.mean():.3f}; weight of B2 {b[2]:+.3f} z {b[2]/se[2]:+.1f}\n    every over {roi(ro,m.date.values)} | every under {roi(ru,m.date.values)}')
print('\nSPREADS: accepted NFL rating R, filed walk-forward chances, against margin beside the closing spread')
F=pd.read_csv('/tmp/rr/2026-12-28-nfl-adjusted-rating/evidence/forecasts.csv'); 
F=F.merge(G[['season','week','home_team','away_team','result','spread_line','home_spread_odds','away_spread_odds','gameday']],left_on=['season','week','home','away'],right_on=['season','week','home_team','away_team']).dropna(subset=['result','spread_line']); print('games',len(F),F.season.min(),F.season.max())
def ols(Z,y,d):
    b=np.linalg.lstsq(Z,y,rcond=None)[0]; r=y-Z@b; H=np.linalg.inv(Z.T@Z); k=pd.factorize(d)[0]; g=np.zeros((k.max()+1,Z.shape[1])); np.add.at(g,k,Z*r[:,None]); return b,np.sqrt(np.diag(H@(g.T@g)@H))
F['wk']=F.season*100+F.week
for c in('production','R rating added'):
    z=np.log(F[c]/(1-F[c])); b,se=ols(np.c_[np.ones(len(F)),F.spread_line,z],F.result.values.astype(float),F.wk); print(f'{c}: margin on spread {b[1]:+.2f} and model log odds {b[2]:+.2f} (se {se[2]:.2f}, z {b[2]/se[2]:+.1f})')
    w=[]
    for y in range(2018,F.season.max()+1):
        T,V=F[F.season<y],F[F.season==y]; f=np.linalg.lstsq(np.c_[np.ones(len(T)),np.log(T[c]/(1-T[c]))],T.result,rcond=None)[0]; e=f[0]+f[1]*np.log(V[c]/(1-V[c]))-V.spread_line; w.append(pd.DataFrame(dict(e=e,r=V.result-V.spread_line,wk=V.wk)))
    w=pd.concat(w); w=w[w.r!=0]
    for t in(0,2,4): k=abs(w.e)>t; h=(np.sign(w.e)==np.sign(w.r))[k]; print(f'   side of the spread, model margin differs by >{t}: {100*h.mean():.1f}% of {k.sum()} (+-{196*(.25/k.sum())**.5:.1f}); 52.4% breaks even at -110')
print('\nTEASERS: 6 points through 3 and 7, closing spreads, regular season'); g=G[(G.game_type=='REG')&G.result.notna()&G.spread_line.notna()]
r=[]
for s,mg,ln in((1,g.result,g.spread_line),(-1,-g.result,-g.spread_line)):
    k=ln.between(-2.5,-1.5)|ln.between(7.5,8.5); r.append(pd.DataFrame(dict(season=g.season[k],a=(mg-ln+6)[k],fav=(ln>0)[k])))
r=pd.concat(r); r=r[r.a!=0]; r['w']=r.a>0
for a,b in((2006,2014),(2015,2020),(2021,2026)): z=r[r.season.between(a,b)]; print(a,b,f'{100*z.w.mean():.1f}% of {len(z)} (+-{196*(.25*.75/len(z)*1.0)**.5:.1f})', 'underdogs %.1f%% favorites %.1f%%'%(100*z.w[~z.fav].mean(),100*z.w[z.fav].mean()))
print('a leg must win %.1f%% at -120, %.1f%% at -130, %.1f%% at -110 for a two-team ticket'%tuple(100*(x/(x+100))**.5 for x in(120,130,110)))
