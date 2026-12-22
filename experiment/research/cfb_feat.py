import numpy as np,pandas as pd,warnings; warnings.filterwarnings('ignore'); from rate import *
S='work/'; tr=lambda s:s.astype(str).str.upper()=='TRUE'
C=pd.concat([pd.read_csv(S+f'data/cfb_{y}.csv',low_memory=False) for y in range(2014,2027)]); C=C[C.home_points.notna()&C.away_points.notna()&((C.home_division=='fbs')|(C.away_division=='fbs'))].copy()
C['dt']=pd.to_datetime(C.start_date,utc=True).dt.tz_convert('America/New_York'); C['day']=C.dt.dt.normalize().dt.tz_localize(None); C['neu']=tr(C.neutral_site)
C['home']=np.where(C.home_division=='fbs',C.home_team,'FCS'); C['away']=np.where(C.away_division=='fbs',C.away_team,'FCS'); C['nh']=1.-C.neu; C['margin']=(C.home_points-C.away_points).astype(float); C['gid']=C.game_id.astype(int); C['t']=(C.day-pd.to_datetime(C.season.astype(str)+'-08-01')).dt.days
G=C.sort_values(['season','t','gid']).drop_duplicates('gid').reset_index(drop=True); G=G[['gid','season','week','season_type','t','day','home','away','home_team','away_team','home_conference','away_conference','nh','margin','home_points','away_points','conference_game']]
A=pd.read_pickle(S+'data/cfb_tg.pkl').drop(columns=['home','away','season','week','season_type','start_date']); A['gid']=A.game_id.astype(int); A=A.merge(G[['gid','season','t','home','away','home_team','away_team','nh','margin']],on='gid')
A=A[(A.pos_team==A.home_team)|(A.pos_team==A.away_team)]; A['h_is']=A.pos_team==A.home_team; A['off']=np.where(A.h_is,A.home,A.away); A['dfn']=np.where(A.h_is,A.away,A.home); A['h']=np.where(A.h_is,1.,-1.)*A.nh
# points margin rows come from the schedule so games without play data still count
B1=G.assign(off=G.home,dfn=G.away,h=G.nh,h_is=True,pts=G.margin.clip(-35,35)/2); B2=G.assign(off=G.away,dfn=G.home,h=-G.nh,h_is=False,pts=-G.margin.clip(-35,35)/2); T=pd.concat([B1,B2])[['gid','season','t','off','dfn','h','h_is','pts']]
for c in('fin','td3','succ'): A[c]=A[c].astype(float)
MM=['epa','epa_noto','epa_ng','succ','pepa','repa','psucc','rsucc','expl','fin','td3','sackr','stuff','torate']; T=T.merge(A[['gid','off']+MM].drop_duplicates(['gid','off']),on=['gid','off'],how='left').sort_values(['season','t','gid']).reset_index(drop=True); M=['pts']+MM
best=tune(T,G,M,(1.5,3,6,12),(.4,.6,.8),2015,2017)
for m,b in best.items(): print(m,'1-R2 next game %.4f lam %s rho %s slope %.2f'%b)
R,ns=rate(T,G,M,{m:best[m][1] for m in M},{m:best[m][2] for m in M}); F=G.copy(); F['ng']=ns.min(1)
for m in M:
    a=R[m]; F[m+'_off']=a[:,0]-a[:,2]; F[m+'_def']=a[:,1]-a[:,3]; F[m+'_net']=F[m+'_off']+F[m+'_def']; F[m+'_hO'],F[m+'_hD'],F[m+'_aO'],F[m+'_aD']=a.T
E=pd.read_pickle(S+'data/cfb_F.pkl').set_index('game_id'); F['elo65']=F.gid.map(E.elo); F['elo']=(F.elo65-65*F.nh)/25.; F['cfbd']=F.gid.map(E.home_pregame_elo-E.away_pregame_elo)/25.
# rest, conference strength (mean pre-game points rating of the conference's teams), records
last={}; hr=[];ar=[]
for r in F.itertuples():
    f=lambda t:min(21,r.t-last[(r.season,t)]) if (r.season,t) in last else 14
    hr.append(f(r.home));ar.append(f(r.away)); last[(r.season,r.home)]=r.t; last[(r.season,r.away)]=r.t
F['rest']=np.clip(np.array(hr)-np.array(ar),-7,7)
h=pd.DataFrame(dict(s=F.season,w=F.week,c=F.home_conference,r=F.pts_hO+F.pts_hD)); a=pd.DataFrame(dict(s=F.season,w=F.week,c=F.away_conference,r=F.aO if 'aO' in F else F.pts_aO+F.pts_aD)); cs=pd.concat([h,a]).groupby(['s','w','c']).r.mean().to_dict()
F['conf']=[cs.get((s,w,x),np.nan)-cs.get((s,w,z),np.nan) for s,w,x,z in zip(F.season,F.week,F.home_conference,F.away_conference)]
# quarterbacks from play data: rating, change of passer, returning passer
Q=pd.read_pickle(S+'data/cfb_qbg.pkl'); Q['gid']=Q.game_id.astype(int); Q=Q.merge(G[['gid','t']],on='gid'); Q['k']=Q.season*1000+Q.t; Q=Q[Q.passer_player_name.astype(str).str.upper()!='TEAM'].sort_values('k')
H={q:(d.k.values,d.n.values.astype(float),d.e.values,d.pos_team.values) for q,d in Q.groupby('passer_player_name')}
TQ={(s,t):d for (s,t),d in Q.groupby(['season','pos_team'])}
def qr(q,k,team,K0=150,half=400,repl=-.12):
    kk,n,e,tm=H[q]; m=(kk<k)&((tm==team)|(kk>k-1400)); n,e=n[m],e[m]
    if not len(n): return repl
    c=np.cumsum(n[::-1])[::-1]-n; w=.5**(c/half); return ((w*e).sum()+K0*repl)/((w*n).sum()+K0)
def one(s,t,team):
    d=TQ.get((s,team)); k=s*1000+t; z=d[d.t<t] if d is not None else None; pv=TQ.get((s-1,team)); lastyr=pv.groupby('passer_player_name').n.sum() if pv is not None else pd.Series(dtype=float); act=np.nan
    if d is not None:
        g=d[d.t==t]
        if len(g): act=qr(g.loc[g.n.idxmax(),'passer_player_name'],k,team)
    if z is None or not len(z): return np.nan,np.nan,0.,np.nan,act,np.nan
    tot=z.groupby('passer_player_name').n.sum(); lead=tot.idxmax(); lg=z[z.t==z.t.max()]; lastq=lg.loc[lg.n.idxmax(),'passer_player_name']; bk=sum(n*qr(q,k,team) for q,n in tot.items())/tot.sum()
    v=qr(lastq,k,team); ret=float(lastyr.get(lead,0)>=100); return v,bk,float(lastq!=lead),ret,act,qr(lead,k,team)
q=[one(r.season,r.t,r.home_team)+one(r.season,r.t,r.away_team) for r in F.itertuples()]; q=np.array(q,float)
F['qbd']=(q[:,0]-q[:,1])-(q[:,6]-q[:,7]); F['qbchg']=q[:,8]-q[:,2]; F['qbret']=q[:,3]-q[:,9]; F['qbd_act']=(q[:,4]-q[:,1])-(q[:,10]-q[:,7]); F['actchg_h']=q[:,4]-q[:,5]
F['fbs']=(F.home!='FCS')&(F.away!='FCS'); F['y']=(F.margin>0).astype(float); F.to_pickle(S+'data/cfb_FF.pkl'); print(F.fbs.sum(),F[['qbd','qbchg','qbret','qbd_act','conf','rest']].describe().round(3).to_string())
