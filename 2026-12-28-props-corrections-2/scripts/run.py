"""Second correction: results on the two examined seasons, what changed, and the registration's own readings rehearsed on them."""
import json,importlib.util,numpy as np,pandas as pd,core as C
from core import *
sp=importlib.util.spec_from_file_location('old','../../2026-12-28-props-corrections/scripts/core.py'); OLD=importlib.util.module_from_spec(sp); sp.loader.exec_module(OLD)
BOOT=10000; b=box(); OP,LA={},{}
for y in EXAMINED: R=raw(y); OP[y]=select(R,y,'open'); LA[y]=select(R,y,'current')
bk={2024:'DraftKings',2025:'ESPN BET'}; pick=lambda S:pd.concat([S[y][S[y].book==bk[y]] for y in EXAMINED]); O0=eligible(pick(OP),b,clean=False); o=settle(O0[~broken(O0)],b); l=settle(eligible(pick(LA),b),b); T=lambda m,y:m[m.season==y]
print('1. WHO PLAYED, joined after selection'); print('  eligible opening player-markets by status',{f'{y-1}-{y%100}':T(o,y).status.value_counts().to_dict() for y in EXAMINED}); g=games(b)
print('\n2. COVERAGE, by the proposed definitions')
B_=b.merge(g[['game']],on='game'); 
for y in EXAMINED:
    q=pd.read_parquet(f'/tmp/d/pb{y}.parquet'); q=q[(q.season_type==2)&q.team_id.astype(int).between(1,30)&q.opponent_team_id.astype(int).between(1,30)]; tg=q[['game_id','game_date','team_id']].drop_duplicates().sort_values(['team_id','game_date','game_id']); tg['k']=tg.groupby('team_id').cumcount(); later=tg.groupby('game_id').k.min(); den=set(later[later>=1].index.astype(str)); e=T(O0,y); cnt=e[~broken(e)].groupby('game').size(); num=len(den&set(cnt[cnt>=10].index)); br=broken(e); nm=e.groupby([e.date,e.mk]).ngroups; bn=e[br].groupby([e[br].date,e[br].mk]).ngroups
    print(f'  {y-1}-{y%100} {bk[y]}: games {num} of {len(den)} ({num/len(den):.0%}); market-nights dropped as broken {bn} of {nm} ({bn/nm:.1%})')
def bets(m,a,z,e=.02):
    t=bet(T(m,z),fit(played(T(m,a)))); t['bet']=t.ev>e; return t
print('\n3. OPENING AGAINST LATEST. Range: the widest of two-way clustering, resampled nights, resampled players (%d each)'%BOOT); W={}
for n,a,z in(('fit 2023-24 DraftKings, bet 2024-25 ESPN BET',2024,2025),('REVERSE: fit 2024-25, bet 2023-24 DraftKings',2025,2024)):
    print(' ',n)
    for nm,m in(('opening',o),('latest ',l)):
        out=[]
        for e in TH: t=bets(m,a,z,e); p=played(t[t.bet]); p=p.assign(r=grade(p)); out.append(f'>{e}: '+shw(ret(p.r,p.date,p.ath,BOOT))); W[nm.strip(),z,e]=(t,p)
        print('   ',nm,' | '.join(out))
print('\n4. THE PROPOSED TESTS, rehearsed at the opening price above 2%'); cal={y:fit(played(T(l,y)),False) for y in EXAMINED}; A={c:0. for c in K}; h=b[b.season.isin(EXAMINED)]; hh=history(h); ph=project(b,hh); hh=hh.merge(ph,on=['ath','date','season']); hh=hh[(hh.n>=10)]
for c in K: mu=np.maximum(hh['P_'+c],.15); A[c]=float((((hh[c]-mu)**2-mu).sum()/(mu**2).sum()))
for a,z in((2024,2025),(2025,2024)):
    t,p=W['opening',z,.02]; f=lambda r,k=slice(None):shw(ret(np.asarray(r)[k],p.date[k],p.ath[k],BOOT)); print(f'  --- bet on {z-1}-{z%100}; voids {int((t[t.bet].status=="void").sum())}, unresolved {int((t[t.bet].status=="unresolved").sum())}')
    F=fit(played(T(o,a))); g=played(T(o,z)); g=g[g.act!=g.L]; sd=g.mk.map({c:F[c][1] for c in K}); X=pd.get_dummies(g.mk).values.astype(float); w,se=weight(np.c_[X,X*lo(g.q.values)[:,None],(g.proj-g.L)/sd],(g.act>g.L).astype(float).values,g.date,g.ath); print(f'  A weight {w[-1]:+.3f} [{w[-1]-1.96*se[-1]:+.3f}, {w[-1]+1.96*se[-1]:+.3f}]')
    v=versus(played(t),BOOT); print('  B against the same side of the same market',shw(v),f"; standard error {100*v['se']:.2f} points, {100*v['se_fixed']:.2f} if the baseline were exact"); print('  C return',f(p.r)); print('  D winnings 4% smaller',f(np.where(p.r>0,p.r*.96,p.r))); k=(p.prev!=1).values; print('  E without players who played the night before',f(p.r,k)); print('  half a point worse',f(np.where(np.where(p.over,p.act>p.L+.5,p.act<p.L-.5),p.odds-1,np.where(np.where(p.over,p.act==p.L+.5,p.act==p.L-.5),0,-1)))); print('  unders %.0f%%'%(100*(1-p.over).mean()))
    j=p.merge(T(l,z)[KEY+['L','q']].rename(columns=dict(L='L1',q='q1')),on=KEY); 
    for nm in('as listed','corrected'):
        x=np.zeros(len(j))
        for c in K: k=(j.mk==c).values; q1=j.q1[k].values; x[k]=shift(q1 if nm=='as listed' else ex(cal[a][c][0][0]+cal[a][c][0][1]*lo(q1)),j.L1[k].values,j.L[k].values,A[c])
        u=np.where(j.over,x,1-x)*j.odds-1; o1=ret(u,j.date,j.ath,BOOT); lo_,hi_=widest(o1); print(f'  last price, {nm}:',shw(o1),'->','AGREES' if lo_>0 else 'DISAGREES' if hi_<0 else 'UNRESOLVED','| return minus that value',shw(ret(j.r-u,j.date,j.ath,BOOT)))
    print(f'  bets without an eligible last price: {len(p)-len(j)}')
print('\n5. HOW MUCH EACH FIX CHANGED (above 2%, 2024-25, fitted on 2023-24)'); ob=b[(~b.dnp)&(b.minutes>0)]; o1=OLD.eligible(pick(OP),OLD.project(OLD.box())); F1=OLD.fit(T(o1,2024)); t1=OLD.bet(T(o1,2025),F1); t1['r']=OLD.grade(t1); s1=t1[t1.ev>.02]; t,p=W['opening',2025,.02]
S=lambda n,m,F:(lambda x:print(f'  {n}: {sh(mean(grade(x),x.date,x.ath))}'))(played((lambda t:t[t.ev>.02])(bet(m,F)))); print('  first correction (b2d29d2):',sh(mean(s1.r,s1.date,s1.ath)))
late=settle(O0,b); late=late[late.status=='played']; late=late[late.minutes>0]; late=late[~broken(late)]; S('+ strictly earlier dates and real clubs only, selection still after participation',T(late,2025),fit(T(late,2024))); print('  + selection first, participation last:',sh(mean(p.r,p.date,p.ath))); a_,b_=[set(map(tuple,s[['game','ath','mk']].values)) for s in(s1,p)]; print(f'  settled bets: before {len(a_)}, now {len(b_)}, in both {len(a_&b_)}; side changed on {(s1.merge(p,on=["game","ath","mk"]).eval("over_x!=over_y")).sum()}')
br=O0[broken(O0)]; print('  market-nights dropped, participation unread:',br.groupby(['book','date','mk']).size().to_dict())
F=fit(played(o)); cl=fit(played(l),False); json.dump(dict(status='PROPOSED, NOT REGISTERED',settings=SETTINGS,fit={c:dict(constant=F[c][0][0],novig=F[c][0][1],projection=F[c][0][2],scale=F[c][1]) for c in K},latest_calibration={c:dict(constant=cl[c][0][0],novig=cl[c][0][1]) for c in K},extra_spread=A),open('../evidence/proposed_fit.json','w'),indent=1,default=float); o.to_pickle('/tmp/d/o2.pkl'); print('\n6. proposed weights',{c:[round(float(v),3) for v in F[c][0]]+[round(float(F[c][1]),3)] for c in K})
