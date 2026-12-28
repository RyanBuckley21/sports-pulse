"""Stage 1, one time. NOT TO BE RUN ON REAL DATA before Ryan approves the registration; guard.py refuses.
  python stage1.py --check DATA    steps 1 to 6: selections written and hashed first, then stop checks. Reads no statistic of a chosen bet.
  python stage1.py --read  DATA    step 7: results, once. Needs a passing --check with the same inputs and the same selections.
DATA holds openings.json.gz, box_2022.parquet, box_2023.parquet, schedule_2022.json, schedule_2023.json (2023 = 2022-23, 2022 = history only).
selections.csv holds sportsbook prices: it stays in DATA and is never published. results.txt holds totals only."""
import sys,os,json,gzip,hashlib,pathlib,numpy as np,pandas as pd
from scipy.stats import norm
from guard import registered,real_or_made_up,sha,Stop,ROOT
from lib import *
STAGE,PAST,BOOK=2023,2022,'DraftKings'; EDGE=.02; DRAWS=10000
INPUTS=['openings.json.gz']+[f'{n}_{y}.{e}' for y in(PAST,STAGE) for n,e in(('box','parquet'),('schedule','json'))]
LIMITS=dict(coverage=.85,broken=.05,bets=3000,unresolved=.01,void=.10,bad_boxes=.02)
def frozen():
    j=json.loads((ROOT/'evidence/frozen_fit.json').read_text()); g=lambda k:{c:(np.array([v['constant'],v['novig']]+([v['projection']] if 'projection' in v else [])),v.get('scale',1.)) for c,v in j[k].items()}; assert tuple(j['settings'])==SETTINGS
    return g('fit'),g('price_only'),g('latest_calibration'),j['extra_spread']
def load(D,syn):
    s=schedule({y:json.loads((D/f'schedule_{y}.json').read_text()) for y in(PAST,STAGE)}); b,why=box(pd.concat([pd.read_parquet(D/f'box_{y}.parquet') for y in(PAST,STAGE)]),s); R=json.load(gzip.open(D/'openings.json.gz')); real_or_made_up(list(s.game)+list(R),syn); return s,b,why,{g:{BOOK:v[BOOK]} for g,v in R.items() if BOOK in v}
def steps1to5(R,b,s,F):
    """no participation or result of a chosen bet can enter here: project() reads strictly earlier dates only"""
    m0=eligible(select(R,STAGE,'open'),b,s,clean=False); m0=m0.sort_values(KEY).reset_index(drop=True); bad=broken(m0); t=bet(m0[~bad],F); t['bet']=t.ev>EDGE; return m0,bad,t
def text(t): return t[KEY+['date','L','po','pu','proj','p','over','ev','bet']].to_csv(index=False,float_format='%.10g')
def check(D):
    reg,syn=registered(D); D=pathlib.Path(D); inp={f:sha(D/f) for f in INPUTS}
    if inp['openings.json.gz']!=reg['openings_sha256']: raise Stop('FINGERPRINT: the openings file is not the registered one')
    if (D/'CHECK.json').exists() or (D/'READ_STARTED').exists(): raise Stop('already checked: the check is made once')
    F=frozen()[0]; s,b,why,R=load(D,syn); m0,bad,t=steps1to5(R,b,s,F); (D/'selections.csv').write_text(text(t)); h=sha(D/'selections.csv')   # fixed here, before who played is joined
    S=s[s.season==STAGE]; tg=pd.concat([S[['game','date',k]].rename(columns={k:'club'}) for k in('home','away')]).sort_values(['club','date','game']); tg['k']=tg.groupby('club').cumcount(); f=tg.groupby('game').k.min(); den=set(f[f>=1].index); n=t.groupby('game').size(); num=len(den&set(n[n>=10].index))
    nights=m0.groupby([m0.date,m0.mk]).ngroups; dropped=m0[bad].groupby([m0[bad].date,m0[bad].mk]).ngroups; c=t[t.bet]; st=settle(c,b,why).status.value_counts().to_dict(); nb=max(len(c),1); v=lambda p:sum(k for q,k in st.items() if q.startswith(p))
    B=pd.Series({g:w for g,w in why.items()},dtype=object); N=dict(coverage=num/len(den),broken=dropped/max(nights,1),bets=len(c),unresolved=v('unresolved')/nb,void=v('void')/nb,bad_boxes=len(why)/len(s)); fail=[k for k in LIMITS if (N[k]<LIMITS[k] if k in('coverage','bets') else N[k]>LIMITS[k])]
    o=dict(synthetic=syn,passed=not fail,failed=fail,values=N,limits=LIMITS,counts=dict(covered_games=num,covered_out_of=len(den),market_nights_dropped=dropped,market_nights=nights,eligible=len(t),bets=len(c),status=st,openings_off_schedule=len(set(R)-set(S.game)),bad_boxes=B.value_counts().to_dict()),inputs=inp,selections_sha256=h)
    (D/'CHECK.json').write_text(json.dumps(o,indent=1,default=float)); print(('SYNTHETIC DATA. ' if syn else '')+('CHECK PASSED' if not fail else 'VOID: '+', '.join(fail))); print(json.dumps({k:o[k] for k in('values','counts','selections_sha256')},indent=1,default=float)); return o
def read(D):
    reg,syn=registered(D); D=pathlib.Path(D)
    if not (D/'CHECK.json').exists(): raise Stop('no check on file')
    k=json.loads((D/'CHECK.json').read_text())
    if not k['passed']: raise Stop('VOID: '+', '.join(k['failed']))
    if (D/'READ_STARTED').exists(): raise Stop('already read: stage 1 is read once')
    if k['inputs']!={f:sha(D/f) for f in INPUTS}: raise Stop('FINGERPRINT: an input changed after the check')
    F,PO,CAL,A=frozen(); s,b,why,R=load(D,syn); m0,bad,t=steps1to5(R,b,s,F)
    if hashlib.sha256(text(t).encode()).hexdigest()!=k['selections_sha256']: raise Stop('FINGERPRINT: the selections are not the checked ones')
    os.close(os.open(D/'READ_STARTED',os.O_CREAT|os.O_EXCL|os.O_WRONLY))   # from here on this is the one reading
    t=t.assign(before=night_before(t,b,s,why)); x=settle(t,b,why); c=x[x.bet]; assert len(c)==k['counts']['bets'] and c.status.value_counts().to_dict()==k['counts']['status']
    out,P=[],lambda *a:out.append(' '.join(map(str,a))); g=played(x); p=played(c); p=p.assign(r=grade(p)); f=lambda q,r=None:ret(q.r if r is None else r,q.date,q.ath,DRAWS); low=lambda o:widest(o)[0]
    w=g[g.act!=g.L]; Xk=pd.get_dummies(w.mk)[K].values.astype(float); wt,se=weight(np.c_[Xk,Xk*lo(w.q.values)[:,None],(w.proj-w.L)/w.mk.map({q:F[q][1] for q in K})],(w.act>w.L).astype(float).values,w.date,w.ath); a,sa=wt[-1],se[-1]
    B=versus(g,DRAWS); C=f(p); Dd=f(p,np.where(p.r>0,p.r*.96,p.r)); pe=p[p.before=='no']; E=f(pe)
    T=[('A','weight of the projection beside the opening price',a-1.96*sa>0,f'{a:+.3f} [{a-1.96*sa:+.3f}, {a+1.96*sa:+.3f}]'),('B','chosen minus the same side of the same market',low(B)>0,shw(B)),('C','return, needs +2.0%',C['m']>=.02,shw(C)),('D','winnings 4% smaller, needs above zero',Dd['m']>0,shw(Dd)),('E','without players who took part the night before, needs above zero',E['m']>0,shw(E))]
    goes=all(q[2] for q in T); l=eligible(select(R,STAGE,'current'),b,s); j=p.merge(l[KEY+['L','q']].rename(columns=dict(L='L1',q='q1')),on=KEY,validate='one_to_one'); V={}
    for nm in('as listed','corrected'):
        u=np.zeros(len(j))
        for q in K: i=(j.mk==q).values; q1=j.q1[i].values; u[i]=shift(q1 if nm=='as listed' else ex(CAL[q][0][0]+CAL[q][0][1]*lo(q1)),j.L1[i].values,j.L[i].values,A[q])
        u=np.where(j.over,u,1-u)*j.odds-1; V[nm]=(f(j,u),f(j,j.r-u))
    lo_,hi_=widest(V['corrected'][0]); word='agrees' if lo_>0 else 'disagrees' if hi_<0 else 'does not settle it'; dl,dh=widest(V['corrected'][1]); clash=word=='disagrees' or dl>0 or dh<0
    if syn: P('SYNTHETIC DATA. MEANS NOTHING ABOUT ANY BET.')
    P(f"Stage 1 {'GOES ON to Ryan for a decision on stage 2' if goes else 'STOPS: prop modeling closes'}; the last price {word}{', a meaningful disagreement' if clash else ''}. Stage 1 can never pass the study.\n")
    for n,d,ok,v in T: P(f"  {n} {'holds' if ok else 'MISSES'}  {d}: {v}")
    P(f"\nLast price: as listed {shw(V['as listed'][0])}; corrected {shw(V['corrected'][0])}; return minus the corrected value {shw(V['corrected'][1])}; bets with no eligible last price {len(p)-len(j)}")
    P(f"Bets {len(c)}: {c.status.value_counts().to_dict()}; night before {p.before.value_counts().to_dict()}")
    if (c.status=='unresolved').any(): q=c[c.status.isin(['played','unresolved'])]; P('  every unresolved bet counted as lost:',shw(f(q,np.where(q.status=='played',p.r.reindex(q.index),-1.))))
    P('\nShown beside it, decides nothing'); Y=side_rows(g); [P(f'  every {n}:',shw(ret(q.r,q.date,q.ath,DRAWS))) for n in('over','under') for q in[Y[Y.s.str.endswith(n)]]]
    z=bet(g,PO,False); q=z[z.ev>EDGE]; P('  price-only recipe above 2%:',shw(ret(grade(q),q.date,q.ath,DRAWS)) if len(q) else 'no bets'); n=int((~p.over).sum()); pu=z.assign(over=False,odds=z.pu,ev=(1-z.p)*z.pu-1).sort_values(['ev']+KEY,ascending=[False]+[True]*5).head(n); P(f'  the {n} unders the price-only recipe likes best:',shw(ret(grade(pu),pu.date,pu.ath,DRAWS)))
    h=np.where(p.over,p.L+.5,p.L-.5); P('  half a point worse:',shw(f(p,np.where(p.act==h,0.,np.where((p.act>h)==p.over,p.odds-1,-1.))))); [P(f'  above {100*e:.0f}%:',shw(ret(grade(q),q.date,q.ath,DRAWS))) for e in(0,.04) for q in[g[g.ev>e]]]
    M=[(q,mean(p.r[p.mk==q],p.date[p.mk==q],p.ath[p.mk==q])) for q in K]; pv=[2*norm.sf(abs(o['m']/o['se'])) if o['n']>=50 else 1. for _,o in M]; r=np.argsort(pv); adj=np.zeros(3); m_=0.
    for i,q in enumerate(r): m_=max(m_,min(1,(3-i)*pv[q])); adj[q]=m_
    [P(f'  {q}: {sh(o)}, p {e:.3f} after Holm') for (q,o),e in zip(M,adj)]; [P(f'  {n}: {100*q.r.mean():+.1f}% n {len(q)}') for n,q in p.groupby(p.date.dt.strftime('%Y-%m'))]
    (D/'results.txt').write_text('\n'.join(out)+'\n'); print('\n'.join(out)); return goes
if __name__=='__main__':
    try:
        if len(sys.argv)!=3 or sys.argv[1] not in('--check','--read'): raise Stop(__doc__)
        dict([('--check',check),('--read',read)])[sys.argv[1]](sys.argv[2])
    except Stop as e: print('STOPPED.',e); sys.exit(2)
