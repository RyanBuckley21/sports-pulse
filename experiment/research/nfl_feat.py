import numpy as np,pandas as pd,warnings; warnings.filterwarnings('ignore'); from rate import *
S='work/'; al={'OAK':'LV','SD':'LAC','STL':'LA'}
G=pd.read_csv(S+'rost/games.csv',low_memory=False); G=G[(G.season>=2009)&G.home_score.notna()].copy(); G['home']=G.home_team.replace(al); G['away']=G.away_team.replace(al); G['t']=G.week; G['gid']=G.game_id; G['nh']=(G.location=='Home').astype(float); G['margin']=G.home_score-G.away_score; G=G.sort_values(['season','t','gid']).reset_index(drop=True)
A=pd.read_pickle(S+'data/nfl_tg.pkl').rename(columns={'game_id':'gid'}); A=A.merge(G[['gid','t','home','away','nh','margin']],on='gid'); A['off']=A.posteam; A['dfn']=A.defteam; A['h_is']=A.posteam==A.home; A['h']=np.where(A.h_is,1.,-1.)*A.nh
A['pts']=np.where(A.h_is,A.margin,-A.margin)/2.   # half margin: offence row and defence row share it
A['pressA']=-A.press; A['torA']=-A.torate; A['sackA']=-A.sackr
M=['pts','epa','epa_noto','epa_ng','early','succ','pepa','repa','psucc','rsucc','press','expl','td3','rz','torate','st','cpoe']
best=tune(A,G,M,(1.5,3,6,12,24,48),(.3,.5,.7),2010,2014)
for m,b in best.items(): print(m,'1-R2 next game %.4f lam %s rho %s slope %.2f'%b)
lam={m:best[m][1] for m in M}; rho={m:best[m][2] for m in M}; R,ns=rate(A,G,M,lam,rho)
F=G[['gid','season','week','game_type','home','away','nh','margin','home_rest','away_rest','home_moneyline','away_moneyline','spread_line','div_game','roof','surface','temp','wind','gameday','weekday']].copy(); F['ng']=ns.min(1)
for m in M:
    a=R[m]; F[m+'_off']=a[:,0]-a[:,2]; F[m+'_def']=a[:,1]-a[:,3]; F[m+'_net']=F[m+'_off']+F[m+'_def']; F[m+'_hO'],F[m+'_hD'],F[m+'_aO'],F[m+'_aD']=a.T
# elo as points (own earlier version)
D=pd.read_pickle(S+'data/nfl_D.pkl')
E={};El={};last={}
for r in pd.read_csv(S+'rost/games.csv',low_memory=False).query('season>=2002 and home_score==home_score').sort_values(['season','week','gameday']).itertuples():
    h,a=al.get(r.home_team,r.home_team),al.get(r.away_team,r.away_team)
    for t in(h,a):
        if t not in El: El[t]=1505.
        if last.get(t)!=r.season:
            if t in last: El[t]=El[t]*2/3+1505/3
            last[t]=r.season
    d=El[h]-El[a]+(0 if r.location!='Home' else 55); E[r.game_id]=(El[h]-El[a])/25; p=1/(1+10**(-d/400)); mv=r.home_score-r.away_score; s=1. if mv>0 else .5 if mv==0 else 0.; k=20*np.log(abs(mv)+1)*2.2/((d if mv>0 else -d)*.001+2.2); El[h]+=k*(s-p); El[a]-=k*(s-p)
F['elo']=F.gid.map(E); F['rest']=(F.home_rest-F.away_rest).clip(-7,7); F['bye']=(F.home_rest>=11).astype(float)-(F.away_rest>=11).astype(float); F['short']=(F.away_rest<=5).astype(float)-(F.home_rest<=5).astype(float)
# ---- quarterbacks: shrunk EPA per dropback, decayed over dropbacks, point in time
Q=pd.read_pickle(S+'data/nfl_qbg.pkl'); Q['k']=Q.season*100+Q.week; Q=Q.sort_values('k'); lg=Q.groupby('season').apply(lambda d:d.e.sum()/d.n.sum())
H={q:(d.k.values,d.n.values.astype(float),(d.e.values-d.n.values*lg.reindex(d.season-1).fillna(.05).values)) for q,d in Q.groupby('passer_player_id')}
def qr(q,k,K0,half,repl):
    if q not in H: return repl
    kk,n,e=H[q]; m=kk<k; n=n[m]; e=e[m]
    if not len(n): return repl
    c=np.cumsum(n[::-1])[::-1]-n; w=.5**(c/half); return ((w*e).sum()+K0*repl)/((w*n).sum()+K0)
P=pd.read_pickle(S+'data/prodq2.pkl')
# dev-season choice of K0,half,repl on next-game QB EPA/db among starters
def score(K0,half,repl):
    z=P[(P.s.between(2010,2014))&P.act.notna()]; q=Q.set_index(['game_id','passer_player_id'])[['n','e']]; e=[];w=[];f=[]
    for r in z.itertuples():
        if (r.id,r.act) in q.index: n,ev=q.loc[(r.id,r.act)]; f.append(qr(r.act,r.s*100+r.w,K0,half,repl)); e.append(ev/n-lg.get(r.s-1,.05)); w.append(n)
    f,e,w=map(np.array,(f,e,w)); return (w*(e-f-np.average(e-f,weights=w))**2).sum()/w.sum()
g=[(score(a,b,c),a,b,c) for a in(100,200,400) for b in(500,1000,2000) for c in(-.15,-.08)]; g.sort(); print('QB rating choice (dev 2010-14)',g[:3]); _,K0,half,repl=g[0]
Q['tk']=Q.posteam; base={}
for (s,t),d in Q.groupby(['season','posteam']): base[(s,t)]=(d.week.values,d.passer_player_id.values,d.n.values.astype(float))
def qrow(r):
    k=r.s*100+r.w; t=al.get(r.team,r.team); who=r.st if not r.out else None
    b=base.get((r.s,t)); m=b[0]<r.w if b else np.array([],bool)
    if r.out:   # who plays instead: last starter if someone else, else the other man with most dropbacks this season, else replacement
        if isinstance(r.last,str) and r.last!=r.st and not r.lastout: who=r.last
        elif b is not None and m.any():
            c=pd.Series(b[2][m]).groupby(b[1][m]).sum().drop(r.st,errors='ignore'); who=c.idxmax() if len(c) and c.max()>=20 else None
    v=qr(who,k,K0,half,repl); va=qr(r.act,k,K0,half,repl)
    if b is not None and m.any(): bk=sum(n*qr(q,k,K0,half,repl) for q,n in zip(b[1][m],b[2][m]))/b[2][m].sum(); g=len(set(b[0][m]))
    else: bk,g=np.nan,0
    pv=base.get((r.s-1,t)); pb=sum(n*qr(q,k,K0,half,repl) for q,n in zip(pv[1],pv[2]))/pv[2].sum() if pv is not None else 0.
    bk=pb if g==0 else (g*bk+3*pb)/(g+3)   # rating engine leans on last season early: so does the baked-in QB
    return v,va,bk
P[['qv','qa','qb']]=[qrow(r) for r in P.itertuples()]
for sd in('home','away'):
    z=P[P.sd==sd].set_index('id'); 
    for c in('qv','qa','qb','out'): F[c+sd[0]]=F.gid.map(z[c].astype(float))
F['qbq']=F.qvh-F.qva; F['qbd']=(F.qvh-F.qbh)-(F.qva-F.qba); F['qbd_act']=(F.qah-F.qbh)-(F.qaa-F.qba); F['qbout']=F.outa-F.outh
# ---- absences by unit: season snap share of players ruled Out/Doubtful, or on reserve
pl=pd.read_csv(S+'src/nfl/players.csv',usecols=['gsis_id','pfr_id'],low_memory=False).dropna(); pm=dict(zip(pl.pfr_id,pl.gsis_id)); unit=lambda p:{'T':'OL','G':'OL','C':'OL','OL':'OL','OT':'OL','OG':'OL','WR':'SK','TE':'SK','RB':'SK','FB':'SK','HB':'SK','DE':'DF','DT':'DF','NT':'DF','DL':'DF','LB':'BK','OLB':'BK','ILB':'BK','MLB':'BK','CB':'DB','S':'DB','FS':'DB','SS':'DB','DB':'DB','SAF':'DB'}.get(p)
rows={}
for s in range(2013,2027):
    sn=pd.read_csv(S+f'src/nfl/snap_{s}.csv'); sn['pid']=sn.pfr_player_id.map(pm); sn['u']=sn.position.map(unit); sn['team']=sn.team.replace(al); sn=sn[sn.u.notna()&sn.pid.notna()]; sn['sh']=np.where(sn.u.isin(['OL','SK']),sn.offense_pct,sn.defense_pct); sn['sh']=np.where(sn.sh>1.5,sn.sh/100,sn.sh)
    inj=pd.read_csv(S+f'cache/injuries_{s}.csv',low_memory=False); inj['team']=inj.team.replace(al); O=inj[inj.report_status.isin(['Out','Doubtful'])]; out=O.groupby(['team','week']).gsis_id.apply(set).to_dict()
    res={}
    if s>=2016:
        ro=pd.read_csv(S+f'cache/roster_weekly_{s}.csv',usecols=['team','week','status','gsis_id'],low_memory=False); ro['team']=ro.team.replace(al); res=ro[ro.status.isin(['RES','PUP','NON','SUS'])].groupby(['team','week']).gsis_id.apply(set).to_dict()
    for (t,),d in sn.groupby(['team']):
        wk=np.sort(d.week.unique()); 
        for w in range(2,wk.max()+2):
            z=d[d.week<w]; n=(wk<w).sum()
            if n==0: continue
            a=set(out.get((t,w),()))|set(res.get((t,w),())); sh=z.groupby(['pid','u']).sh.sum()/n; q=sh[sh.index.get_level_values(0).isin(a)].groupby(level=1).sum(); rows[(s,w,t)]=q.to_dict()
for u in('OL','SK','DF','BK','DB'):
    f=lambda sd:np.array([rows.get((s,w,t),{}).get(u,0.) if s>=2013 else np.nan for s,w,t in zip(F.season,F.week,F[sd])]); F['ab_'+u+'_h'],F['ab_'+u+'_a']=f('home'),f('away'); F['ab_'+u]=F['ab_'+u+'_a']-F['ab_'+u+'_h']
# market, production outputs
am=lambda a:np.where(a>0,1+a/100,1+100/np.abs(a)); F['dh'],F['da']=am(F.home_moneyline.astype(float)),am(F.away_moneyline.astype(float)); F['mk']=F.da/(F.dh+F.da); F['y']=np.where(F.margin>0,1.,np.where(F.margin<0,0.,np.nan))
N=pd.read_pickle(S+'data/nfl_final.pkl').set_index('id'); 
for c in('p_served','p_prior','p_fix','pick_old','pick_new','sc_old','sc_new'): F[c]=F.gid.map(N[c])
import json; L=pd.concat([pd.DataFrame(json.load(open(S+f'data/dump_bt_{y}.json'))) for y in(2010,2015,2019,2023)]).set_index('id'); F['wpf']=F.gid.map(L.f)
F.to_pickle(S+'data/nfl_F.pkl'); print(F.shape); print(F.groupby('season')[['qbq','qbd','qbd_act','ab_OL_h','ab_DB_h','ng']].agg(['mean','std']).round(3).to_string())
