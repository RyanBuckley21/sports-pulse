"""Added after step 2 was seen (not in the filed plan): is the added weight real, does it carry over, and do other books' prices do better?"""
import numpy as np,pandas as pd
from step2 import cl,logit,roi
from step1 import MK
ex=lambda z:1/(1+np.exp(-z)); lo=lambda p:np.log(p/(1-p))
m=pd.read_pickle('/tmp/d/m.pkl'); m=m[m.act!=m.line].copy(); m['y']=(m.act>m.line).astype(float); m['lq']=lo(m.q); K=['rebounds','assists','three_point_field_goals_made','points']
sd=(m.act-m.line).groupby(m.mk).std(); m['x']=(m.B2-m.line)/m.mk.map(sd); m['sl']=m.line/m.mk.map(sd)
A=m[(m.season==2024)&(m.book=='DraftKings')]; B=m[(m.season==2025)&(m.book=='ESPN BET')]
Z=lambda g,*c:np.c_[(np.ones(len(g)),)+tuple(g[k].values if isinstance(k,str) else k for k in c)]
sh=lambda b,se,j:f'{b[j]:+.3f} z {b[j]/se[j]:+.1f}'
print('A. weight of B2 beside the price, with extra controls'); 
for n,S in(('2023-24 DraftKings',A),('2024-25 ESPN BET',B)):
    for k in K:
        g=S[S.mk==k]; y=g.y.values; d=g.date.values; half=g.date<g.date.median()
        r=[sh(*cl(Z(g,'lq','x'),y,d),2),sh(*cl(Z(g,'lq','x','sl',g.sl.values**2,g.lq.values**2),y,d),2),sh(*cl(np.c_[Z(g,'lq','x'),pd.get_dummies(g.line).values[:,1:].astype(float)][:, :],y,d),2) if g.line.nunique()<25 else '-']
        r+=[sh(*cl(Z(g[h],'lq','x'),y[h],d[h]),2) for h in(half.values,~half.values)]
        w=g[g.minutes>=.6*g.em]; r+=[sh(*cl(Z(w,'lq','x'),w.y.values,w.date.values),2)]
        print(f'{n} {k}: plain {r[0]} | line level, curves {r[1]} | a constant a line {r[2]} | first half {r[3]} | second half {r[4]} | hindsight, dropping short nights {r[5]}')
print('\nB. every book of 2023-24: B2 beside that book, and beside the average of all books at the same line')
Y=m[m.season==2024].copy(); Y['cq']=Y.groupby(['game','ath','mk','line']).q.transform('mean'); Y['nb']=Y.groupby(['game','ath','mk','line']).q.transform('size'); Y['lc']=lo(Y.cq)
for k in K:
    print(k,'; '.join(f"{b} {sh(*cl(Z(g,'lq','x'),g.y.values,g.date.values),2)}" for b,g in Y[Y.mk==k].groupby('book') if len(g)>4000)); g=Y[(Y.mk==k)&(Y.book=='DraftKings')&(Y.nb>=4)]; print('    average of 4+ books:',sh(*cl(Z(g,'lc','x'),g.y.values,g.date.values),2),'n',len(g))
print('\nC. fitted on 2023-24 DraftKings, bet blind on 2024-25 ESPN BET when expected return at the stored price is above 0 / 2% / 4%')
def bets(T,b,cols,e):
    p=ex(Z(T,*cols)@b); eo,eu=p*T.p-1,(1-p)*T.p_u-1; s=np.where(eo>eu,1,0); v=np.maximum(eo,eu)>e; r=np.where(s==1,np.where(T.y==1,T.p-1,-1),np.where(T.y==0,T.p_u-1,-1)); return r[v],T.date.values[v],s[v]
al={e:[] for e in(0,.02,.04)}
for k in K:
    a,t=A[A.mk==k],B[B.mk==k]
    for nm,c in(('price only',('lq',)),('price + B2',('lq','x'))):
        b=logit(Z(a,*c),a.y.values)
        out=[]
        for e in al:
            r,d,s=bets(t,b,c,e); out.append(f'>{e}: '+(roi(r,d)+f' unders {1-s.mean():.0%}' if len(r)>50 else f'n {len(r)}'))
            if nm!='price only': al[e].append((r,d))
        p=ex(Z(t,*c)@b); ll=-(t.y*np.log(p)+(1-t.y)*np.log(1-p)).mean(); l0=-(t.y*np.log(t.q)+(1-t.y)*np.log(1-t.q)).mean(); print(k,nm,f'log loss against the raw no-vig price {ll-l0:+.5f} |',' | '.join(out))
for e in al: print('all four, price + B2, above',e,roi(np.concatenate([x[0] for x in al[e]]),np.concatenate([x[1] for x in al[e]])))
print('\nD. 2023-24, no model: back DraftKings when the other books (3+, same line, vig removed) make it better than fair')
Y['s']=Y.groupby(['game','ath','mk','line']).q.transform('sum'); g=Y[(Y.book=='DraftKings')&(Y.nb>=4)].copy(); g['f']=(g.s-g.q)/(g.nb-1)
for e in(0,.02,.04):
    eo,eu=g.f*g.p-1,(1-g.f)*g.p_u-1; v=(np.maximum(eo,eu)>e).values; r=np.where(eo>eu,np.where(g.y==1,g.p-1,-1),np.where(g.y==0,g.p_u-1,-1))[v]; print(f'expected above {e}: {v.sum()} of {len(g)}',roi(r,g.date.values[v]) if v.sum()>50 else '', 'expected by the others %.1f%%'%(100*np.maximum(eo,eu)[v].mean()))
