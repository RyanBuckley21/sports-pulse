"""Also added after step 2: outcome distributions, the opening price, how much minutes matter, and sample sizes."""
import numpy as np,pandas as pd
from scipy.stats import nbinom,poisson,norm
from step2 import cl,logit,roi,SET
from step1 import box
from proj import build,b2,C
ex=lambda z:1/(1+np.exp(-z)); K=['points','rebounds','assists','three_point_field_goals_made']; S=(4,25,50)
h=build(box((2023,))); P,_=b2(h,*S); ok=(h.n>=10).values
def disp(mu,y): return max(1e-3,((y-mu)**2-mu).sum()/(mu**2).sum())   # variance = mu + a mu^2
A={}; R={}
for c in K:
    mu=np.maximum(P[c][ok],.15); y=h[c].values[ok]; sc=y.sum()/mu.sum(); A[c]=(sc,disp(mu*sc,y),np.polyfit(np.sqrt(mu*sc),np.abs(y-mu*sc)*1.2533,1)); R[c]=np.sort(y/(mu*sc))
print('fitted on 2022-23 box scores: scale, extra spread',{c:(round(a[0],3),round(a[1],3)) for c,a in A.items()})
m=pd.read_pickle('/tmp/d/m.pkl'); m=m[(m.act!=m.line)&(((m.season==2024)&(m.book=='DraftKings'))|((m.season==2025)&(m.book=='ESPN BET')))]
print('\nlog loss of the over at the listed line (lower is better); no price used by the first five')
for c in K:
    g=m[m.mk==c]; y=(g.act>g.line).values; mu=np.maximum(g.B2.values,.15)*A[c][0]; a=A[c][1]; f=np.floor(g.line.values); D={'coin':np.full(len(g),.5),'Poisson':poisson.sf(f,mu),'normal':norm.sf((g.line-mu)/np.maximum(np.polyval(A[c][2],np.sqrt(mu)),.3)),'negative binomial':nbinom.sf(f,1/a,1/(1+a*mu)),'past ratios':1-np.searchsorted(R[c],g.line.values/mu,side='right')/len(R[c]),'price':g.q.values}
    ll={k:-np.where(y,np.log(np.clip(p,.01,.99)),np.log(1-np.clip(p,.01,.99))).mean() for k,p in D.items()}; q=D['negative binomial']; b=pd.cut(q,[0,.3,.4,.5,.6,.7,1])
    print(c,len(g),{k:round(v,4) for k,v in ll.items()},'\n   negative binomial said/got:',' '.join(f'{q[b==i].mean():.2f}/{y[b==i].mean():.2f}' for i in b.categories if (b==i).sum()>50))
print('\nminutes: average miss with minutes foreseen (B2), known afterwards (HINDSIGHT), and the line')
b=build(box((2023,2024,2025))); P,em=b2(b,*S)
for c in K: b['h_'+c]=P[c]/np.maximum(em,1e-9)*b.minutes
g=m.merge(b[['game','ath']+['h_'+c for c in K]],on=['game','ath'])
for c in K: z=g[g.mk==c]; print(c,f"B2 {abs(z.act-z.B2).mean():.3f} hindsight minutes {abs(z.act-z['h_'+c]).mean():.3f} line {abs(z.act-z.line).mean():.3f}")
u=g.drop_duplicates(['game','ath']); print('minutes miss of the simple rule',round(abs(u.minutes-u.em).mean(),2))
print('\nopening price instead of the last one (time of opening unknown; only pairs that look like a main line)')
L=pd.read_pickle('/tmp/d/m.pkl'); L=L[((L.season==2024)&(L.book=='DraftKings'))|((L.season==2025)&(L.book=='ESPN BET'))].copy(); oo,uu=1/L.op,1/L.op_u; L['oq']=oo/(oo+uu); L=L[(oo+uu-1).between(0,.15)&L.oq.between(.35,.65)&(L.act!=L.oline)&((L.line-L.oline).abs()<=np.maximum(2,.35*L.line))]; al=[]
for c in K:
    fit=None
    for s in(2024,2025):
        g=L[(L.season==s)&(L.mk==c)]; y=(g.act>g.oline).astype(float).values; sd=(g.act-g.oline).std(); Z=np.c_[np.ones(len(g)),np.log(g.oq/(1-g.oq)),(g.B2-g.oline)/sd]; w,se=cl(Z,y,g.date.values); t=f'{c} {s}: n {len(g)} weight {w[2]:+.3f} z {w[2]/se[2]:+.1f}'
        if fit is not None:
            p=ex(Z@fit); eo,eu=p*g.op-1,(1-p)*g.op_u-1; r=np.where(eo>eu,np.where(y==1,g.op-1,-1),np.where(y==0,g.op_u-1,-1)); v=(np.maximum(eo,eu)>.02).values; al.append((r[v],g.date.values[v])); t+=' | blind return above 2%: '+(roi(r[v],g.date.values[v]) if v.sum()>50 else f'n {v.sum()}')
        print(t); fit=w
print('all four',roi(np.concatenate([a[0] for a in al]),np.concatenate([a[1] for a in al])))
print('\nbets needed, 80% power, 5% two-sided, at about -115:',{f'{e:.0%} true return':int(2.8**2*.93/e**2) for e in(.01,.02,.03,.05)})
z=m[m.season==2025]; print('priced props a game, four markets, 2024-25:',round(len(z)/z.game.nunique(),1))
