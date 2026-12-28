"""Trying to break step 4's one good number: the opening price. Settings fitted on 2023-24 DraftKings, bet blind on 2024-25 ESPN BET."""
import numpy as np,pandas as pd
from step2 import cl,logit,roi
ex=lambda z:1/(1+np.exp(-z)); K=['points','rebounds','assists','three_point_field_goals_made']
L=pd.read_pickle('/tmp/d/m.pkl'); L=L[(L.season==2024)|((L.season==2025)&(L.book=='ESPN BET'))].copy(); oo,uu=1/L.op,1/L.op_u; L['oq']=oo/(oo+uu); L['oh']=oo+uu-1; L['same']=L.oline==L.oline_u; e=L[(L.season==2025)|(L.book=='DraftKings')]
print('share of rows whose over and under opened at the same line',e.groupby('season').same.mean().round(3).to_dict(),'; same line and a sane pair',e.groupby('season').apply(lambda g:(g.same&g.oh.between(.02,.12)&g.oq.between(.35,.65)).mean(),include_groups=False).round(3).to_dict())
def run(nm,F,fitbook='DraftKings',prt=True,q='oq',a='op',b='op_u',ln='oline',ths=(0,.02,.04),miss=0.):
    out={t:[] for t in ths}; W=[]
    for c in K:
        T=F[(F.mk==c)&(F.act!=F[ln])]; tr,te=T[(T.season==2024)&(T.book==fitbook)],T[T.season==2025]; sd=(tr.act-tr[ln]).std(); Z=lambda g:np.c_[np.ones(len(g)),np.log(g[q]/(1-g[q])),(g.B2-g[ln])/sd]
        f=logit(Z(tr),(tr.act>tr[ln]).astype(float).values); y=(te.act>te[ln]).astype(float).values; w,se=cl(Z(te),y,te.date.values); W.append(f'{c[:8]} {w[2]:+.2f} z {w[2]/se[2]:+.1f}'); p=ex(Z(te)@f); A,B=te[a].values,te[b].values; eo,eu=p*A-1,(1-p)*B-1; o=eo>eu; r=np.where(o,np.where(y==1,A-1,-1),np.where(y==0,B-1,-1))
        mv=(te.line-te.oline).values; 
        for t in ths: v=np.maximum(eo,eu)>t; out[t].append(pd.DataFrame(dict(r=r[v],d=te.date.values[v],o=o[v],mk=c,toward=np.where(o,mv,-mv)[v],ath=te.ath.values[v],game=te.game.values[v],nb=np.where(o,A/te.p.values,B/te.p_u.values)[v],cq=np.where(o,te.q.values,1-te.q.values)[v],od=np.where(o,A,B)[v])))
    out={t:pd.concat(x) for t,x in out.items()}
    if prt: print(f'\n{nm}\n   weights 2024-25: '+'; '.join(W)); [print(f'   above {t}:',roi(x.r.values,x.d.values),f'unders {1-x.o.mean():.0%}') for t,x in out.items() if len(x)>50]
    return out
S=L.same&L.oh.between(.02,.12)&L.oq.between(.35,.65); near=(L.line-L.oline).abs()<=np.maximum(2,.35*L.line)
step4=run('step 4 as it was (opening lines not required to match)',L[L.oh.between(0,.15)&L.oq.between(.35,.65)&near])
o=run('A. same opening line, sane pair, no filter on later moves',L[S]); o2=run('B. A, and no big later move',L[S&near])
for b in('MGM','ESPN BET'): run(f'C. A, fitted on {b} instead',L[S],fitbook=b)
x=o[.02]; print('\nA in detail, above 2%'); print('  by market',{k:roi(g.r.values,g.d.values) for k,g in x.groupby('mk') if len(g)>50}); x['mon']=pd.to_datetime(x.d).dt.to_period('M').astype(str); print('  by month',{k:f'{100*g.r.mean():+.0f}% ({len(g)})' for k,g in x.groupby('mon')})
print('  line later moved toward the bet %.0f%%, away %.0f%%, unchanged %.0f%%'%tuple(100*np.array([(x.toward>0).mean(),(x.toward<0).mean(),(x.toward==0).mean()])))
z=x[x.toward==0]; print('  unchanged line: value of the bet by the last no-vig price',f'{100*(z.cq*z.od-1).mean():+.1f}%',len(z),'actual',roi(z.r.values,z.d.values)); z=x[x.toward!=0]; print('  changed line: actual',roi(z.r.values,z.d.values))
T=L[S&(L.season==2025)]; T=T[T.act!=T.oline]; w=T.act<T.oline; print('\nevery under at the opening price, 2024-25:',roi(np.where(w,T.op_u-1,-1),T.date.values),'; every over',roi(np.where(~w,T.op-1,-1),T.date.values))
print('the same bets with every winning payout 2% and 4% smaller:',[f'{100*np.where(x.r>0,(x.r+1)*(1-h)-1,-1).mean():+.1f}%' for h in(.02,.04)])
