import numpy as np, pandas as pd, sys, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,'experiment/research'); from nfl_prod import *
from sklearn.linear_model import LogisticRegression
X=pd.read_pickle(S+'nfl.pkl'); X=X.sort_values(['season','week','id']).reset_index(drop=True)
X['y']=np.where(X.margin>0,1.,np.where(X.margin<0,0.,np.nan))
am=lambda a:np.where(a>0,1+a/100,1+100/np.abs(a))
X['dh'],X['da']=am(X.hml.astype(float)),am(X.aml.astype(float)); X['mkt']=X.da/(X.dh+X.da)
X['L'],X['sc'],X['ok']=score(X)
# Elo, 538's published NFL parameters (K=20, HFA=65->48 modern avg? use 55, revert 1/3, MOV multiplier); no tuning. warm from 2005
G=pd.read_csv(S+'games.csv',low_memory=False); G=G[(G.season>=2002)&G.home_score.notna()].sort_values(['season','week','gameday'])
al={'OAK':'LV','SD':'LAC','STL':'LA'}; R={}; E={}; last={}
for r in G.itertuples():
    h,a=al.get(r.home_team,r.home_team),al.get(r.away_team,r.away_team)
    for t in(h,a):
        if t not in R: R[t]=1505.
        if last.get(t)!=r.season:
            if t in last: R[t]=R[t]*2/3+1505/3
            last[t]=r.season
    d=R[h]-R[a]+(0 if r.location!='Home' else 55); E[r.game_id]=d/25.  # points
    p=1/(1+10**(-d/400)); mv=r.home_score-r.away_score; s=1. if mv>0 else .5 if mv==0 else 0.
    k=20*np.log(abs(mv)+1)*2.2/((d if mv>0 else -d)*.001+2.2); R[h]+=k*(s-p); R[a]-=k*(s-p)
X['elo']=X.id.map(E); X['elo_p']=1/(1+10**(-X.elo*25/400))
nh=(~X.neutral).astype(float); X['nh']=nh; X['qb']=X.a_qbout.astype(float)-X.h_qbout.astype(float)
f=lambda k:(X['h_'+k]-X['a_'+k]).astype(float)
for k in('off','deff','to','mar','prior','wp'): X['g_'+k]=f(k).fillna(0)
# shrunk margin with prior: (n*mar+k*0.5*prior)/(n+k)
def shr(k,b):
    v={}
    for s in('h_','a_'):
        n=X[s+'ng'].fillna(0).astype(float); v[s]=(n*X[s+'mar'].fillna(0)+k*b*X[s+'prior'].fillna(0))/(n+k)
    return v['h_']-v['a_']
X['shr6']=shr(6,.5)
X['noepa']=X.h_off.isna()|X.a_off.isna(); X['noepa']=X.noepa.astype(float)
D=X[X.y.notna()&X.mkt.notna()&(X.type=='REG')].copy()
models={'prod L, no home term (as shipped)':['L!'],'prod L + home term':['L','nh'],
 'repo win-prob features':['nh','g_off','g_deff','g_to','g_mar','g_prior','rest','qb','noepa'],
 'shrunk margin + home':['shr6','nh'],'shrunk margin + home + QB':['shr6','nh','qb'],
 'Elo (538 params, refit slope)':['elo'],'Elo + QB':['elo','qb'],'Elo + QB + EPA':['elo','qb','g_off','g_deff'],'market only':['lm'],'market + prod L':['lm','L'],'market + Elo + QB':['lm','elo','qb']}
D['lm']=np.log(D.mkt/(1-D.mkt)); D['L']=D.L.fillna(0)
P={}
for nm,c in models.items():
    p=pd.Series(np.nan,D.index); noint=c==['L!']; c=[z.strip('!') for z in c]
    for s in range(2015,2027):
        tr,te=D[D.season<s],D[D.season==s]; mu,sd=tr[c].mean(),tr[c].std().replace(0,1)
        if noint: mu=0
        ic = not (noint or 'nh' in c or 'elo' in c or 'lm' in c)
        m=LogisticRegression(C=1e3 if len(c)<3 else 1.,fit_intercept=False)
        if 'nh' in c: mu=mu.copy(); mu['nh']=0; sd['nh']=1
        for q in('elo','lm','L','qb','shr6'):
            if q in c and noint is False: mu[q]=0
        m.fit((tr[c]-mu)/sd,tr.y); p[te.index]=m.predict_proba((te[c]-mu)/sd)[:,1]
    P[nm]=p
P['Elo raw (no fitting at all)']=D.elo_p; P['closing market (no-vig)']=D.mkt; hr=D.season.map(lambda s:D[D.season<s].y.mean() if s>2010 else np.nan); P['home rate']=hr
T=D.season>=2015; y=D.y[T].values; ll=lambda p:-(y*np.log(p)+(1-y)*np.log(1-p))
base=ll(P['repo win-prob features'][T].values); wk=pd.factorize(D[T].season*100+D[T].week)[0]; nw=wk.max()+1; rng=np.random.default_rng(17); idx=rng.integers(0,nw,(3000,nw)); cnt=np.bincount(wk,minlength=nw)
def ci(d): s=np.bincount(wk,weights=d,minlength=nw); b=s[idx].sum(1)/cnt[idx].sum(1); return d.mean(),*np.percentile(b,[2.5,97.5])
print('test games',T.sum()); 
for k,p in sorted(P.items(),key=lambda t:-ll(t[1][T].values).mean()):
    q=p[T].values; d=ci(ll(q)-base); print(f'{k:36s} acc {((q>.5)==(y==1)).mean():.4f} brier {((q-y)**2).mean():.4f} logloss {ll(q).mean():.4f}  vs repo-WP {d[0]:+.4f} [{d[1]:+.4f},{d[2]:+.4f}]')
mm=ll(P['market only'][T].values)
for k in('market + prod L','market + Elo + QB'): d=ci(ll(P[k][T].values)-mm); print(k,'minus market only %+.5f [%+.5f,%+.5f]'%d)
D['p_elo']=P['Elo + QB']; D['p_wp']=P['repo win-prob features']; D['p_L']=P['prod L + home term']; D.to_pickle(S+'nfl_D.pkl')
for a,z in((2010,2020),(2021,2025),(2026,2026)):
    q=D[D.season.between(a,z)&(D.sc>=50)&D.ok]; hl=q.L>=0; won=np.where(hl,q.y==1,q.y==0); mk=np.where(hl,q.mkt,1-q.mkt); dd=np.where(hl,q.dh,q.da); pn=np.where(won,dd-1,-1)
    print(a,z,'picks',len(q),'hit %.3f mkt %.3f ROI %.1f%%'%(won.mean(),mk.mean(),100*pn.mean()),'| home leans',hl.sum(),'hit %.3f mkt %.3f'%(won[hl].mean(),mk[hl].mean()),'| road leans',(~hl).sum(),'hit %.3f mkt %.3f'%(won[~hl].mean(),mk[~hl].mean()))
