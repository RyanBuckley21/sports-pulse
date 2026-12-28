"""Questions 2 to 4: projections against the line, what they add beside the price, and plain bias. One book a season: DraftKings 2023-24, ESPN BET 2024-25."""
import sys,numpy as np,pandas as pd
from step1 import graded,box
from proj import build,b2,C
SET=tuple(map(int,sys.argv[1:4]))
def logit(Z,y):
    b=np.zeros(Z.shape[1])
    for _ in range(25): p=1/(1+np.exp(-Z@b)); b+=np.linalg.solve((Z.T*(p*(1-p)))@Z,Z.T@(y-p))
    return b
def cl(Z,y,d):
    b=logit(Z,y); p=1/(1+np.exp(-Z@b)); H=np.linalg.inv((Z.T*(p*(1-p)))@Z); k=pd.factorize(d)[0]; g=np.zeros((k.max()+1,Z.shape[1])); np.add.at(g,k,Z*(y-p)[:,None]); return b,np.sqrt(np.diag(H@(g.T@g)@H))
def roi(r,d):
    k=pd.factorize(d)[0]; s,n=np.bincount(k,r),np.bincount(k); rng=np.random.default_rng(1); i=rng.integers(0,len(s),(2000,len(s))); q=np.quantile(s[i].sum(1)/n[i].sum(1),[.025,.975]); return f'{100*r.mean():+.1f}% [{100*q[0]:+.1f}, {100*q[1]:+.1f}] n {len(r)}'
def data():
    b=build(box((2023,2024,2025))); P,em=b2(b,*SET); 
    for c in C: b['B2_'+c]=P[c]
    b['em']=em; m=graded(); m['mk']=m.mk; m=m.merge(b[['game','ath','n','em']+[f'{x}_{c}' for x in('B0','B1','B2') for c in C]],on=['game','ath'])
    for x in('B0','B1','B2'): m[x]=m[[f'{x}_{c}' for c in C]].to_numpy()[np.arange(len(m)),[C.index(c) for c in m.mk]]
    o,u=1/m.p,1/m.p_u; m['q']=o/(o+u); m['hold']=o+u-1
    return m[(m.n>=5)&m.B0.notna()&m.hold.between(0,.15)&m.q.between(.2,.8)&m.line.notna()].copy()
if __name__=='__main__':
    m=data(); m.to_pickle('/tmp/d/m.pkl'); M=m[((m.season==2024)&(m.book=='DraftKings'))|((m.season==2025)&(m.book=='ESPN BET'))]
    print('settings',SET,'\nmean absolute miss, same player-games'); print(M.groupby(['season','mk']).apply(lambda g:pd.Series({'n':len(g),'games':g.game.nunique(),**{x:(g.act-g[x]).abs().mean() for x in('B0','B1','B2')},'line':(g.act-g.line).abs().mean(),'sd B2-line':(g.B2-g.line).std(),'corr act B2':g.act.corr(g.B2),'corr act line':g.act.corr(g.line)}),include_groups=False).round(3).to_string())
    for s,g0 in list(M.groupby('season'))+[('both',M)]:
        print('\n#####',s)
        for c in C:
            g=g0[(g0.mk==c)&(g0.act!=g0.line)]
            if len(g)<500: continue
            y=(g.act>g.line).astype(float).values; d=g.date.values; lq=np.log(g.q/(1-g.q)).values; x=((g.B2-g.line)/(g.act-g.line).std()).values
            b,se=cl(np.c_[np.ones(len(g)),lq,x],y,d); p=1/(1+np.exp(-np.c_[np.ones(len(g)),lq,x]@b)); b0,_=cl(np.c_[np.ones(len(g)),lq],y,d); p0=1/(1+np.exp(-np.c_[np.ones(len(g)),lq]@b0)); ll=lambda p:-(y*np.log(p)+(1-y)*np.log(1-p)).mean()
            ro=np.where(y==1,g.p-1,-1.); ru=np.where(y==0,g.p_u-1,-1.); gap=(g.B2-g.line).values
            print(f'\n{c}: n {len(g)}, over hit {y.mean():.3f}, price said {g.q.mean():.3f}; weight of B2 {b[2]:+.3f} z {b[2]/se[2]:+.1f}; in-sample log-loss gain {ll(p0)-ll(p):.5f}')
            print('   every over ',roi(ro,d),'| every under',roi(ru,d))
            for t in(.5,1,2):
                k=abs(gap)>t
                if k.sum()>200: print(f'   B2 side, gap>{t}:',roi(np.where(gap>0,ro,ru)[k],d[k]),'| overs',roi(ro[gap>t],d[gap>t]),'| unders',roi(ru[gap<-t],d[gap<-t]))
