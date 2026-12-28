"""The corrected development analysis and how much it changed. NBA 2023-24 and 2024-25 only."""
import sys,itertools,numpy as np,pandas as pd,core as C
from scipy.stats import norm
from core import *
b=project(box()); OP,LA={},{}
for y in EXAMINED: R=raw(y); OP[y]=select(R,y,'open'); LA[y]=select(R,y,'current')
OA,LL=pd.concat(OP.values()),pd.concat(LA.values()); o,l=eligible(OA,b),eligible(LL,b); T=lambda m,y,bk:m[(m.season==y)&(m.book==bk)]
print('player-markets with both sides, before and after eligibility'); 
for n,S in(('opening',OP),('latest',LA)): print(' ',n,{(y,k):f'{len(g)} -> {int(g.ok.sum())}' for y in EXAMINED for k,g in S[y].groupby('book') if (y,k) in((2024,'DraftKings'),(2024,'MGM'),(2024,'ESPN BET'),(2025,'ESPN BET'))})
print('  whole-number lines, opening: %.2f%%'%(100*(o.L%1==0).mean()),'| players whose latest pair had to be chosen among several: %.1f%% in 2024-25'%(100*(T(l,2025,'ESPN BET').pairs>1).mean()))
raw_=eligible(OA,b,clean=False); z=raw_[broken(raw_)]; print('  nights dropped as another market\'s lines:',{f'{k[0]} {k[1]:%Y-%m-%d} {k[2]}':len(g) for k,g in z.groupby(['book','date','mk'])})
print('\n1. SETTINGS picked again on 2022-23 with earlier games only (from day 31)'); h=box((2023,)); first=h.date.min()+pd.Timedelta(days=30); res={}
for S in itertools.product((4,8,16),(10,25,60),(50,150,400)):
    p=project(h,S); p=p[(p.date>=first)&(p.n>=5)]; res[S]={c:((p[c]-p['P_'+c])**2).mean() for c in K}
r=pd.DataFrame(res).T; print('  best for all three:',(r/r.min()).mean(axis=1).idxmin(),'; each:',{c:r[c].idxmin() for c in K},'; settings in use 4/25/50 are %.2f%% above the best'%(100*((r/r.min()).mean(axis=1).loc[SETTINGS]/(r/r.min()).mean(axis=1).min()-1)))
print('\n2. WEIGHT of the projection beside the no-vig price; range by night and by player')
def weights(m,n,sds=None):
    for y,bk in((2024,'DraftKings'),(2025,'ESPN BET')):
        out=[]
        for c in K: g=T(m,y,bk); g=g[(g.mk==c)&(g.act!=g.L)]; tr=T(m,2024,'DraftKings'); tr=tr[(tr.mk==c)&(tr.act!=tr.L)]; sd=(tr.act-tr.L).std(); w,se=weight(Z(g,sd),(g.act>g.L).astype(float).values,g.date,g.ath); out.append(f'{c[:8]} {w[2]:+.2f} z {w[2]/se[2]:+.1f}')
        print(f'  {n} {y-1}-{y%100} {bk}:','; '.join(out))
    g=pd.concat([T(m,2024,'DraftKings'),T(m,2025,'ESPN BET')]); g=g[g.act!=g.L]; f=fit(T(m,2024,'DraftKings')); sd=g.mk.map({c:f[c][1] for c in K}); D=pd.get_dummies(g.mk+g.season.astype(str)).values.astype(float); X=np.c_[D,D*lo(g.q.values)[:,None],(g.proj-g.L)/sd]; w,se=weight(X,(g.act>g.L).astype(float).values,g.date,g.ath); print(f'  {n} both seasons, one weight: {w[-1]:+.3f} [{w[-1]-1.96*se[-1]:+.3f}, {w[-1]+1.96*se[-1]:+.3f}] z {w[-1]/se[-1]:+.1f}')
weights(o,'opening'); weights(l,'latest ')
print('\n3. BLIND BETS: fitted on 2023-24, bet on 2024-25 ESPN BET. Three markets, same thresholds, same eligibility rule. Range by night and by player'); B={}
common=o[KEY].merge(l[KEY]); co,cl_=[m.merge(common) for m in(o,l)]
for n,m in(('opening',o),('latest',l),('opening, player-markets eligible at both',co),('latest, player-markets eligible at both',cl_)):
    for bk in('DraftKings','MGM','ESPN BET') if ',' not in n else('DraftKings',):
        t=bet(T(m,2025,'ESPN BET'),fit(T(m,2024,bk))); t['r']=grade(t); B[n,bk]=t; print(f'  {n}, fitted on {bk}:',' | '.join(f'>{e}: '+sh(mean(*[t[t.ev>e][k] for k in('r','date','ath')])) for e in TH))
t=B['opening','DraftKings']; x=t[t.ev>.02].copy(); x.to_pickle('/tmp/d/x.pkl')
print('\n4. WHAT THE OPENING BETS LOOK LIKE, above 2%'); f=lambda g:sh(mean(g.r,g.date,g.ath)); print('  market',{c:f(x[x.mk==c]) for c in K}); print('  unders %.0f%%'%(100*(1-x.over).mean()),'| unders',f(x[~x.over]),'| overs',f(x[x.over])); print('  by month',{k:f'{100*g.r.mean():+.0f}% ({len(g)})' for k,g in x.groupby(x.date.dt.strftime('%Y-%m'))})
print('  players',x.ath.nunique(),'nights',x.date.nunique(),'| bets a player: median %d, most %d; ten most-bet players %.0f%% of bets'%(x.ath.value_counts().median(),x.ath.value_counts().max(),100*x.ath.value_counts().head(10).sum()/len(x))); e=x.r-x.r.mean(); n=len(x); print('  standard error, points: as if independent %.2f, by night %.2f, by player %.2f, both %.2f'%tuple(100*v for v in(x.r.std()/n**.5,e.groupby(x.date).sum().pow(2).sum()**.5/n,e.groupby(x.ath).sum().pow(2).sum()**.5/n,mean(x.r,x.date,x.ath)['se'])))
print('\n5. BASELINES at the opening price, 2024-25'); a=t.copy(); a['ru']=np.where(a.act==a.L,0,np.where(a.act<a.L,a.pu-1,-1)); a['ro']=np.where(a.act==a.L,0,np.where(a.act>a.L,a.po-1,-1)); print('  every under',sh(mean(a.ru,a.date,a.ath)),'| every over',sh(mean(a.ro,a.date,a.ath)))
F0=fit(T(o,2024,'DraftKings'),False); p0=bet(T(o,2025,'ESPN BET'),F0,False); p0['r']=grade(p0); print('  price only, same recipe:',' | '.join(f'>{e}: '+sh(mean(p0[p0.ev>e].r,p0[p0.ev>e].date,p0[p0.ev>e].ath)) for e in TH))
u=a.groupby('mk').ru.mean(),a.groupby('mk').ro.mean(); d=x.r-np.where(x.over,x.mk.map(u[1]),x.mk.map(u[0])); print('  chosen bets against every bet on the same side of the same market',sh(mean(d,x.date,x.ath)))
p0=p0.assign(evu=(1-p0.p)*p0.pu-1); q=x[~x.over]; z=p0.sort_values('evu',ascending=False); z=pd.concat([z[z.mk==c].head(int((q.mk==c).sum())) for c in K]); z=z.assign(r=np.where(z.act==z.L,0,np.where(z.act<z.L,z.pu-1,-1))); print('  the same NUMBER of unders a market, picked by price alone',f(z),'| the chosen unders',f(q))
w=x[x.prev!=1]; print('  leaving out players who also played the night before',f(w))
print('\n6. THE LATEST PRICE ON THOSE BETS (2024-25)'); hb=project(box((2023,)));hb=hb[(hb.n>=10)&hb.P_rebounds.notna()]; A={}
for c in K: mu=np.maximum(hb['P_'+c],.15); A[c]=max(1e-3,(((hb[c]-mu)**2-mu).sum()/(mu**2).sum()))
print('  extra spread from 2022-23 box scores',{c:round(v,3) for c,v in A.items()}); j=x.merge(l[KEY+['L','q']].rename(columns={'L':'L1','q':'q1'}),on=KEY,how='left'); print(f'  bets with no eligible latest pair: {j.L1.isna().sum()} of {len(j)}'); j=j[j.L1.notna()].copy(); cal=fit(T(l,2024,'DraftKings'),False)
for n in('as listed','corrected for the 2023-24 lean against overs'):
    v=np.zeros(len(j))
    for c in K:
        k=(j.mk==c).values; q1=j.q1[k].values; q1=q1 if n=='as listed' else ex(cal[c][0][0]+cal[c][0][1]*lo(q1)); v[k]=shift(q1,j.L1[k].values,j.L[k].values,A[c])
    val=np.where(j.over,v,1-v)*j.odds-1; j['val_'+n[:2]]=val; mv=np.where(j.over,j.L1-j.L,j.L-j.L1); g=lambda k:sh(mean(val[k],j.date[k],j.ath[k])); print(f'  {n}: value at the latest price {g(np.full(len(j),True))} | line unchanged {g(mv==0)} | moved toward {g(mv>0)} | moved away {g(mv<0)}')
print('  line moved toward the bet %.0f%%, away %.0f%%, same %.0f%%'%(100*(mv>0).mean(),100*(mv<0).mean(),100*(mv==0).mean())); al=t[t.ev<=.02].merge(l[KEY+['L']].rename(columns={'L':'L1'}),on=KEY); al=np.where(al.over,al.L1-al.L,al.L-al.L1); print('  the same for player-markets not bet: toward %.0f%%, away %.0f%%'%(100*(al>0).mean(),100*(al<0).mean()))
print('  same bets at a worse price (winnings cut):',{h:sh(mean(np.where(x.r>0,x.r*(1-h),x.r),x.date,x.ath)) for h in(.04,.08)},'| half a point worse',(lambda y:sh(mean(y,x.date,x.ath)))(np.where(np.where(x.over,x.act>x.L+.5,x.act<x.L-.5),x.odds-1,np.where(np.where(x.over,x.act==x.L+.5,x.act==x.L-.5),0,-1))))
print('\n7. HOW MUCH CHANGED against the published version (163d23f)'); m=pd.read_pickle('/tmp/d/m.pkl'); m=m[m.mk.isin(K)]; oo,uu=1/m.op,1/m.op_u; m['oq']=oo/(oo+uu); m['oh']=oo+uu-1; pub=m[(m.oline==m.oline_u)&m.oh.between(*HOLD)&m.oq.between(*NOVIG)].copy()
for y,bk in((2024,'DraftKings'),(2025,'ESPN BET')):
    j=T(o,y,bk).merge(T(pub,y,bk)[KEY+['oline','op','op_u','B2']],on=KEY,how='outer',indicator=True); k=j[j._merge=='both']; print(f'  {y-1}-{y%100} {bk}: rows new {len(T(o,y,bk))}, published {len(T(pub,y,bk))}; added {(j._merge=="left_only").sum()}, dropped {(j._merge=="right_only").sum()}; different opening line {(k.L!=k.oline).sum()}, different opening price {((k.po!=k.op)|(k.pu!=k.op_u)).sum()}; projection moved by {abs(k.proj-k.B2).mean():.4f} on average, {abs(k.proj-k.B2).max():.3f} at most')
def stage(n,m):
    t=bet(T(m,2025,'ESPN BET'),fit(T(m,2024,'DraftKings'))); t['r']=grade(t); print(f'  {n}:',' | '.join(f'>{e}: '+f(t[t.ev>e]) for e in TH)); return t[t.ev>.02]
sys.path.insert(0,'../../2026-12-28-props-and-spreads/scripts'); import proj as OLD,step1
ob=step1.box((2023,2024,2025)); ob=OLD.build(ob); PP,_=OLD.b2(ob,*SETTINGS); ob=pd.concat([ob[['game','ath']].assign(mk=c,B2=PP[c]) for c in K]).drop_duplicates(['game','ath','mk'])
P=pub.rename(columns={'q':'q9'}).rename(columns={'oline':'L','op':'po','op_u':'pu','oq':'q'}); P=P.loc[:,~P.columns.duplicated()].assign(proj=lambda d:d.B2)[KEY+['L','po','pu','q','proj','act','date']]
P=P.loc[:,~P.columns.duplicated()]; old=lambda m:m.merge(ob,on=['game','ath','mk']).assign(proj=lambda d:d.B2); s0=stage('published method, three markets',P)
stage('+ opening-only selection and eligibility',old(eligible(OA,b,clean=False))); stage('+ earlier games only in the projection',eligible(OA,b,clean=False)); s2=stage('+ broken nights dropped (the corrected result)',o)
stage('   the same, season openers let in',eligible(OA,b,openers=True)); stage('   season openers let in AND broken nights kept',eligible(OA,b,openers=True,clean=False))
a_,b_=[set(map(tuple,s[['game','ath','mk']].values)) for s in(s0,s2)]; print(f'  bets above 2%: published {len(a_)}, corrected {len(b_)}, in both {len(a_&b_)}')
l2=eligible(LL.assign(ok=LL.hold.between(0,.15)&LL.q.between(.2,.8)),b); stage('latest price, published wider eligibility (0-15% margin, 20-80%)',l2)
