"""freeze: calibration, model+market weights and selection thresholds from seasons before this one"""
import sys; sys.path.insert(0,'experiment/research')
from wfu import *; import json
S='work/'; lo=lambda p:np.log(p/(1-p)); ex=lambda x:1/(1+np.exp(-x)); src=open('experiment/research/selhist.py').read()
exec(src.split("print('sc notna'")[0]); 
for s,(f,cur) in dict(nfl=(n,2026),cfb=(c_,2026),nba=(a,2027)).items():
    f['lm']=lo(f.mk); f['early']=(f.ng<10 if s=='nba' else f.ng<4).astype(float); f['le']=f.l*f.early; f['ssc']=np.where(f.side==1,f.sc,-f.sc); tr=f[(f.s<cur)&(f.s>=cur-5)]
    c1=LogisticRegression(C=100,fit_intercept=False).fit(tr[['l','le']],tr.y).coef_[0]; c2=LogisticRegression(C=100,fit_intercept=False).fit(tr[['lm','l']],tr.y).coef_[0]; t2=tr[tr.ssc.notna()]; m3=LogisticRegression(C=100).fit(t2[['ssc']]/50,t2.y)
    q=f[(f.s<cur)&(f.s>=cur-3)]; ab=lambda c,X:np.abs(X@c); sc=dict(market=q.lm.abs(),independent=q.l.abs(),signal_score=q.sc.dropna(),calibrated=np.abs(q[['l','le']].values@c1),lower_bound=q.l.abs()-q.sd,least_spread=-q.sd,combined=np.abs(q[['lm','l']].values@c2))
    th={k:{str(c):float(np.quantile(v,1-c)) for c in(.1,.2,.3,.4,.5,.75)} for k,v in sc.items()}
    e=dict(calibration=dict(all=float(c1[0]),early=float(c1[1]),early_games=10 if s=='nba' else 4,n=len(tr)),combined=dict(market=float(c2[0]),ensemble=float(c2[1]),n=len(tr)),production_calibration=dict(per_point=float(m3.coef_[0][0]/50),home=float(m3.intercept_[0]),n=len(t2),seasons=[int(t2.s.min()),int(t2.s.max())]),thresholds=th,threshold_games=len(q))
    print(s,{k:v for k,v in e.items() if k!='thresholds'}); print('   ',{k:{c:round(x,3) for c,x in v.items()} for k,v in th.items()})
    p=f'./experiment/frozen/{s}_v1.json'; d=json.load(open(p)); d['selection']=e; json.dump(d,open(p,'w'),separators=(',',':'),sort_keys=True)
