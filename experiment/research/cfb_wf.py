import json,numpy as np,pandas as pd,warnings; warnings.filterwarnings('ignore')
from sklearn.linear_model import LogisticRegression
S='work/data/'; rng=np.random.default_rng(17)
C=pd.concat([pd.read_csv(S+f'cfb_{y}.csv') for y in range(2013,2027)]); tr=lambda s:s.astype(str).str.upper()=='TRUE'
C['neu']=tr(C.neutral_site); C['date']=pd.to_datetime(C.start_date,utc=True); C=C[C.home_points.notna()&C.away_points.notna()].sort_values('date')
C['fbs']=(C.home_division=='fbs')&(C.away_division=='fbs'); C['m']=C.home_points-C.away_points
C=C[(C.home_division=='fbs')|(C.away_division=='fbs')]
# own Elo: K=20 w/ MOV mult (538 football form), HFA 65, 1/3 regression, FCS pooled at 1200 (conventional values, not tuned)
R={};last={};E={}; n={}
key=lambda t,d:t if d=='fbs' else 'FCS'
for r in C.itertuples():
    h,a=key(r.home_team,r.home_division),key(r.away_team,r.away_division)
    for t in(h,a):
        if t not in R:R[t]=1500. if t!='FCS' else 1150.
        if last.get(t)!=r.season:
            if t in last and t!='FCS':R[t]=R[t]*.67+1500*.33
            last[t]=r.season;n[t]=0
    d=R[h]-R[a]+(0 if r.neu else 65);p=1/(1+10**(-d/400));E[r.game_id]=(d,min(n[h],n[a]))
    w=1. if r.m>0 else 0.;k=30*np.log(abs(r.m)+1)*2.2/((d if r.m>0 else -d)*.001+2.2)
    R[h]+=k*(w-p); R[a]-=k*(w-p) if a!='FCS' else 0; n[h]+=1;n[a]+=1
    if h=='FCS':R[h]=1150.
F=C[C.fbs].copy(); F['elo']=[E[i][0] for i in F.game_id]; F['ng']=[E[i][1] for i in F.game_id]; F['y']=(F.m>0).astype(float); F['nh']=1.-F.neu; F['id']=F.game_id.astype(str)
F['cfbd']=F.home_pregame_elo-F.away_pregame_elo; print('cfbd elo coverage by season',F.groupby('season').cfbd.apply(lambda s:round(s.notna().mean(),2)).to_dict())
F['p_elo']=1/(1+10**(-F.elo/400)); ll=lambda p,y:-(y*np.log(p)+(1-y)*np.log(1-p))
F.to_pickle(S+'cfb_F.pkl')
B=pd.DataFrame([json.loads(l) for l in open('./data/cfb_backtest_2023_2025.jsonl')]); B['id']=B.game_id.astype(str)
J=B.merge(F[['id','elo','p_elo','cfbd','y','nh','neu','ng','home_team','away_team']],on='id'); print('joined',len(J),len(B))
print(B['pick'].dropna().head(3).tolist())
K=J[J['pick'].notna()].copy(); K['ph']=K['pick']==K.home; K['won']=np.where(K.ph,K.y,1-K.y); N=len(K)
print('prod CFB picks',N,'hit %.3f'%K.won.mean(),'home lean %.3f (%d) road lean %.3f (%d)'%(K[K.ph&~K.neu].won.mean(),(K.ph&~K.neu).sum(),K[~K.ph&~K.neu].won.mean(),(~K.ph&~K.neu).sum()))
s=np.where(K.ph,1,-1); K['el_side']=s*K.elo; ag=K.el_side>0; print('Elo agrees',ag.sum(),'hit %.3f'%K[ag].won.mean(),'| Elo disagrees',(~ag).sum(),'prod side hit %.3f'%K[~ag].won.mean())
t=J.assign(a=(J.p_elo-.5).abs()).nlargest(N,'a'); print('Elo top',N,'same games pool hit %.3f'%np.where(t.p_elo>.5,t.y,1-t.y).mean())
z=J.dropna(subset=['cfbd']); z=z.assign(cx=z.cfbd+65*z.nh); t=z.assign(a=z.cx.abs()).nlargest(N,'a'); print('CFBD pregame elo top',N,'n pool',len(z),'hit %.3f'%np.where(t.cx>0,t.y,1-t.y).mean())
for a,b in((1,3),(4,6),(7,10),(11,20)):
    q=K[(K.week.between(a,b))&~K.postseason.astype(bool)]; pool=J[J.week.between(a,b)&~J.postseason.astype(bool)]; t=pool.assign(a=(pool.p_elo-.5).abs()).nlargest(len(q),'a'); print(f'wk {a}-{b}: prod {len(q)} hit {q.won.mean():.3f} | Elo same count hit {np.where(t.p_elo>.5,t.y,1-t.y).mean():.3f}')
# does Elo add to prod score, among picks
b=lambda c,X:LogisticRegression(C=1e4).fit(X[c],X.won)
import statsmodels.api as sm
K['sz']=(K.score-60)/20; K['ez']=K.el_side/200; K['hm']=np.where(K.neu,0,np.where(K.ph,1,-1)); print(sm.Logit(K.won,sm.add_constant(K[['sz','ez','hm']])).fit(disp=0).summary2().tables[1].round(3))
# Overall elo walkforward
for lab,q in(('2015-22',F[F.season.between(2015,2022)]),('2023-25',F[F.season.between(2023,2025)]),('2026',F[F.season==2026])): print('Elo raw',lab,len(q),'acc %.3f ll %.4f home %.3f'%(((q.p_elo>.5)==(q.y==1)).mean(),ll(q.p_elo,q.y).mean(),q[~q.neu].y.mean()))
# 2026 vs market
D=pd.read_pickle(S+'store.pkl'); D=D[(D.sport=='cfb')&D.hml.notna()&(D.off!=True)]; dec=lambda a:np.where(a>0,1+a/100,1+100/np.abs(a))
for c in('hml','aml','f_h','f_a'):D[c]=dec(D[c].astype(float))
D['mkt']=D.aml/(D.hml+D.aml); Q=D.merge(F[['id','y','p_elo','elo','nh','neu','week','season_type','ng']],on='id'); y=Q.y.values
Q['sgn']=np.where(Q.side==Q.home,1,np.where(Q.side==Q.away,-1,0)); print('2026 priced decided',len(Q),'market acc %.3f ll %.4f brier %.4f | Elo acc %.3f ll %.4f brier %.4f'%(((Q.mkt>.5)==(y==1)).mean(),ll(Q.mkt,y).mean(),((Q.mkt-y)**2).mean(),((Q.p_elo>.5)==(y==1)).mean(),ll(Q.p_elo,y).mean(),((Q.p_elo-y)**2).mean()))
pk=Q[Q.sgn!=0]; w=np.where(pk.sgn>0,pk.y,1-pk.y); mk=np.where(pk.sgn>0,pk.mkt,1-pk.mkt); eg=np.where(pk.sgn>0,pk.p_elo>.5,pk.p_elo<.5); dd=np.where(pk.sgn>0,pk.hml,pk.aml); pn=np.where(w==1,dd-1,-1); mf=mk>.5
print('2026 leans',len(pk),'hit %.3f mkt %.3f ROI %.1f%%'%(w.mean(),mk.mean(),100*pn.mean()),'| Elo agrees',eg.sum(),'hit %.3f mkt %.3f ROI %.1f%%'%(w[eg].mean(),mk[eg].mean(),100*pn[eg].mean()),'| disagrees',(~eg).sum(),'hit %.3f mkt %.3f ROI %.1f%%'%(w[~eg].mean(),mk[~eg].mean(),100*pn[~eg].mean()))
print('market favorite same as model side',mf.mean(),'when not: hit %.3f mkt %.3f n %d'%(w[~mf].mean(),mk[~mf].mean(),(~mf).sum()))
Q.to_pickle(S+'cfb_Q.pkl')
