"""Numbers for the proposed registration. Examined seasons only; nothing is registered by running this."""
import itertools,json,numpy as np,pandas as pd,core as C
from core import *
b=project(box()); OP,LA=[],[]
for y in EXAMINED: R=raw(y); OP.append(select(R,y,'open')); LA.append(select(R,y,'current'))
o,l=eligible(pd.concat(OP),b),eligible(pd.concat(LA),b); dev=lambda m:m[((m.season==2024)&(m.book=='DraftKings'))|((m.season==2025)&(m.book=='ESPN BET'))]
print('1. settings picked on 2023-24 box scores instead of 2022-23'); h=box((2023,2024)); res={}
for S in itertools.product((4,8,16),(10,25,60),(50,150,400)): p=project(h,S); p=p[(p.season==2024)&(p.n>=5)]; res[S]={c:((p[c]-p['P_'+c])**2).mean() for c in K}
r=pd.DataFrame(res).T; z=(r/r.min()).mean(axis=1); print('  best:',tuple(map(int,z.idxmin())),f'; 4/25/50 is {100*(z.loc[SETTINGS]/z.min()-1):.2f}% above it')
f=lambda g:sh(mean(g.r,g.date,g.ath)); D=dev(o); F=fit(D); cal=fit(dev(l),False)
print('\n2. proposed frozen fit, both examined seasons together:',{c:[round(float(v),4) for v in F[c][0]]+[round(float(F[c][1]),4)] for c in K})
json.dump(dict(status='PROPOSED, NOT REGISTERED',settings=SETTINGS,fit={c:dict(constant=F[c][0][0],novig=F[c][0][1],projection=F[c][0][2],scale=F[c][1]) for c in K},latest_calibration={c:dict(constant=cal[c][0][0],novig=cal[c][0][1]) for c in K}),open('../evidence/proposed_fit.json','w'),indent=1,default=float)
print('\n3. how often it bets on DraftKings (2023-24)'); dk=o[(o.season==2024)&(o.book=='DraftKings')]; e25=o[o.season==2025]
t=bet(dk,fit(e25)); t['r']=grade(t); x=t[t.ev>.02]; print(f'  REVERSE check, fitted on 2024-25 ESPN BET, bet on 2023-24 DraftKings: {f(x)}, unders {100*(1-x.over).mean():.0f}%, games {dk.game.nunique()}, bets a game {len(x)/dk.game.nunique():.2f}; >0: {f(t[t.ev>0])}; >4%: {f(t[t.ev>.04])}'); print('   by market',{c:f(x[x.mk==c]) for c in K})
u=bet(dk,F); u['r']=grade(u); u=u[u.ev>.02]; n=len(u)/dk.game.nunique(); print(f'  with the frozen fit (these games are in the fit, so only the COUNT means anything): {len(u)} bets, {n:.2f} a game'); one=x.r.std()
j=x.merge(l[KEY+['L','q']].rename(columns=dict(L='L1',q='q1')),on=KEY); A=dict(zip(K,(.095,.081,.148))); c25=fit(l[l.season==2025],False); v=np.zeros(len(j)); w=np.zeros(len(j))
for c in K: k=(j.mk==c).values; q1=j.q1[k].values; v[k]=shift(q1,j.L1[k].values,j.L[k].values,A[c]); w[k]=shift(ex(c25[c][0][0]+c25[c][0][1]*lo(q1)),j.L1[k].values,j.L[k].values,A[c])
vv=[mean(np.where(j.over,a,1-a)*j.odds-1,j.date,j.ath) for a in(v,w)]; print('  reverse check, value at the latest price: as listed',sh(vv[0]),'| corrected with 2024-25',sh(vv[1])); mv=np.where(j.over,j.L1-j.L,j.L-j.L1); print(f'  line moved toward {100*(mv>0).mean():.0f}%, away {100*(mv<0).mean():.0f}%')
print('\n4. what the proposed two stages can show (normal approximation, spread per bet %.2f)'%one); rg=np.random.default_rng(5); G1,G2=1100,420; n1,n2=n*G1,n*G2; print(f'  planning counts: stage 1 about {n1:.0f} bets ({G1} games), stage 2 about {n2:.0f} ({G2} games)')
for tr in(0,.01,.02,.03,.04,.05):
    a=rg.normal(tr,one/n1**.5,400000); s=rg.normal(tr,one/n2**.5,400000); p=(n1*a+n2*s)/(n1+n2); go=a>=.02; win=go&(s>0)&(p/(one/(n1+n2)**.5)>1.96); print(f'  true return {tr:.0%}: goes to stage 2 {go.mean():.0%}, final pass {win.mean():.1%}, stage 1 alone clear of zero {(a/(one/n1**.5)>1.96).mean():.0%}')
