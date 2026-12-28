"""Stage 1, one time. NOT TO BE RUN ON REAL DATA before Ryan approves the registration; guard.py refuses.
  python stage1.py --check DATA    steps 1 to 6: selections written and hashed first, then stop checks. Bets are joined to who played and to whether
                                   a statistic exists, never to its value. Ends with a dry run of the whole reading on coin-flip results.
  python stage1.py --read  DATA    step 7: results, once. Needs a passing --check with the same inputs and the same selections.
DATA holds openings.json.gz, box_2022.parquet, box_2023.parquet, schedule_2022.json, schedule_2023.json (2023 = 2022-23, 2022 = history only).
selections.csv holds sportsbook prices: it stays in DATA and is never published. results.txt holds totals only."""
import sys,os,json,gzip,hashlib,pathlib,numpy as np,pandas as pd
from scipy.stats import norm
from guard import registered,real_or_made_up,sha,Stop,ROOT
from lib import *
STAGE,PAST,BOOK=2023,2022,'DraftKings'; EDGE=.02; DRAWS=10000
INPUTS=['openings.json.gz']+[f'{n}_{y}.{e}' for y in(PAST,STAGE) for n,e in(('box','parquet'),('schedule','json'))]
LIMITS=dict(coverage=.85,broken=.05,bets=3000,unresolved=.01,void=.10,bad_boxes=.02,market_games=.50,market_bets=50,rested_bets=50); LEAST_OF=('coverage','bets','market_games','market_bets','rested_bets')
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
    nights=m0.groupby([m0.date,m0.mk]).ngroups; dropped=m0[bad].groupby([m0[bad].date,m0[bad].mk]).ngroups; c=t[t.bet]; here=presence(b); x=status(t.assign(before=night_before(t,b,s,why)),here); xc=x[x.bet]; pc=played(xc); st=xc.status.value_counts().to_dict(); nb=max(len(c),1); v=lambda p:sum(k for q,k in st.items() if q.startswith(p))
    B=pd.Series({g:w for g,w in why.items()},dtype=object); N=dict(coverage=num/len(den),broken=dropped/max(nights,1),bets=len(c),unresolved=v('unresolved')/nb,void=v('void')/nb,bad_boxes=len(why)/len(s))
    MG={q:len(den&set(t.game[t.mk==q]))/len(den) for q in K}; MB={q:int((pc.mk==q).sum()) for q in K}; N.update(market_games=min(MG.values()),market_bets=min(MB.values()),rested_bets=int((pc.before=='no').sum())); fail=[k for k in LIMITS if (N[k]<LIMITS[k] if k in LEAST_OF else N[k]>LIMITS[k])]
    dry='not run'
    if not fail:   # everything the reading will do, on this very data, with coin flips in place of results
        try: z=played(x).copy(); z['act']=z.L+np.random.default_rng(1).choice([-1.,1.],len(z)); T,_,p=primary(z,frozen()[0],200); assert all(np.isfinite(q[4]) for q in T),'a test has no number'; dry='completed'
        except Exception as e: dry=f'{type(e).__name__}: {e}'; fail.append('dry run')
    n1=safe(lambda:len(c.merge(eligible(select(R,STAGE,'current'),b,s)[KEY],on=KEY)))
    o=dict(synthetic=syn,passed=not fail,failed=fail,values=N,limits=LIMITS,counts=dict(covered_games=num,covered_out_of=len(den),market_nights_dropped=dropped,market_nights=nights,eligible=len(t),bets=len(c),status=st,market_games=MG,market_bets_played=MB,dry_run=dry,bets_with_a_last_price_not_a_stop=n1,openings_off_schedule=len(set(R)-set(S.game)),bad_boxes=B.value_counts().to_dict()),inputs=inp,selections_sha256=h)
    (D/'CHECK.json').write_text(json.dumps(o,indent=1,default=float)); print(('SYNTHETIC DATA. ' if syn else '')+('CHECK PASSED' if not fail else 'VOID: '+', '.join(fail))); print(json.dumps({k:o[k] for k in('values','counts','selections_sha256')},indent=1,default=float)); return o
def safe(f):
    """for everything that is only shown: an error becomes a line of text and never touches the primary result"""
    try: return f()
    except Exception as e: return f'NOT AVAILABLE ({type(e).__name__})'
def primary(g,F,draws):
    """tests A to E from the played player-markets. Nothing here reads a last price."""
    p=g[g.bet]; p=p.assign(r=grade(p)); f=lambda q,r=None:ret(q.r if r is None else r,q.date,q.ath,draws); low=lambda o:widest(o)[0]
    w=g[g.act!=g.L]; Xk=pd.get_dummies(w.mk)[K].values.astype(float); wt,se=weight(np.c_[Xk,Xk*lo(w.q.values)[:,None],(w.proj-w.L)/w.mk.map({q:F[q][1] for q in K})],(w.act>w.L).astype(float).values,w.date,w.ath); a,sa=wt[-1],se[-1]
    B=versus(g,draws); C=f(p); Dd=f(p,np.where(p.r>0,p.r*.96,p.r)); E=f(p[p.before=='no'])
    T=[('A','weight of the projection beside the opening price',a-1.96*sa>0,f'{a:+.3f} [{a-1.96*sa:+.3f}, {a+1.96*sa:+.3f}]',a-1.96*sa),('B','chosen minus the same side of the same market',low(B)>0,shw(B),low(B)),('C','return, needs +2.0%',C['m']>=.02,shw(C),low(C)),('D','winnings 4% smaller, needs above zero',Dd['m']>0,shw(Dd),low(Dd)),('E','without players who took part the night before, needs above zero',E['m']>0,shw(E),low(E))]
    return T,all(q[2] for q in T),p
def last_price(R,b,s,p,CAL,A):
    """returns the word for the first sentence, and the line under the tests"""
    l=eligible(select(R,STAGE,'current'),b,s); j=p.merge(l[KEY+['L','q']].rename(columns=dict(L='L1',q='q1')),on=KEY,validate='one_to_one'); V={}; miss=f'{len(p)-len(j)} of {len(p)} bets have no eligible last price'
    if len(j)<50: return 'the last price is NOT AVAILABLE',f'Last price: too few to judge; {miss}'
    for nm in('as listed','corrected'):
        u=np.zeros(len(j))
        for q in K: i=(j.mk==q).values; q1=j.q1[i].values; u[i]=shift(q1 if nm=='as listed' else ex(CAL[q][0][0]+CAL[q][0][1]*lo(q1)),j.L1[i].values,j.L[i].values,A[q])
        u=np.where(j.over,u,1-u)*j.odds-1; f=lambda r:ret(r,j.date,j.ath,DRAWS); V[nm]=(f(u),f(j.r-u))
    lo_,hi_=widest(V['corrected'][0]); assert np.isfinite([lo_,hi_]).all(); word='agrees' if lo_>0 else 'disagrees' if hi_<0 else 'does not settle it'; dl,dh=widest(V['corrected'][1]); clash=word=='disagrees' or dl>0 or dh<0
    return f"the last price {word}{', a meaningful disagreement' if clash else ''}",f"Last price: as listed {shw(V['as listed'][0])}; corrected {shw(V['corrected'][0])}; return minus the corrected value {shw(V['corrected'][1])}; {miss}"
def beside(g,p,c,PO):
    """(name, function) pairs. Each is run on its own, so one failure leaves the others"""
    f=lambda q,r=None:shw(ret(q.r if r is None else r,q.date,q.ath,DRAWS)); gr=lambda q:shw(ret(grade(q),q.date,q.ath,DRAWS)) if len(q) else 'no bets'; side=lambda n:(lambda Y:f(Y[Y.s.str.endswith(n)]))(side_rows(g)); z=lambda:bet(g,PO,False); n=int((~p.over).sum())
    def lost(): q=c[c.status.isin(['played','unresolved'])]; return f(q,p.r.reindex(q.index).where(q.status=='played',-1.).to_numpy())
    def half(): h=np.where(p.over,p.L+.5,p.L-.5); return f(p,np.where(p.act==h,0.,np.where((p.act>h)==p.over,p.odds-1,-1.)))
    def markets():
        M=[(q,mean(p.r[p.mk==q],p.date[p.mk==q],p.ath[p.mk==q])) for q in K]; pv=[2*norm.sf(abs(o['m']/o['se'])) if o['n']>=50 else 1. for _,o in M]; adj=np.zeros(3); m_=0.
        for i,q in enumerate(np.argsort(pv)): m_=max(m_,min(1,(3-i)*pv[q])); adj[q]=m_
        return '; '.join(f'{q} {sh(o)}, p {e:.3f} after Holm' for (q,o),e in zip(M,adj))
    O=[('every unresolved bet counted as lost',lost)] if (c.status=='unresolved').any() else []
    return O+[('every over',lambda:side('over')),('every under',lambda:side('under')),('price-only recipe above 2%',lambda:gr((lambda q:q[q.ev>EDGE])(z()))),(f'the {n} unders the price-only recipe likes best',lambda:gr((lambda q:q.assign(over=False,odds=q.pu,ev=(1-q.p)*q.pu-1).sort_values(['ev']+KEY,ascending=[False]+[True]*5).head(n))(z()))),
        ('half a point worse',half),('above 0%',lambda:gr(g[g.ev>0])),('above 4%',lambda:gr(g[g.ev>.04])),('markets',markets),('months',lambda:'; '.join(f'{m} {100*q.r.mean():+.1f}% n {len(q)}' for m,q in p.groupby(p.date.dt.strftime('%Y-%m'))))]
def read(D):
    reg,syn=registered(D); D=pathlib.Path(D)
    if not (D/'CHECK.json').exists(): raise Stop('no check on file')
    k=json.loads((D/'CHECK.json').read_text())
    if not k['passed']: raise Stop('VOID: '+', '.join(k['failed']))
    if (D/'READ_STARTED').exists(): raise Stop('already read: stage 1 is read once')
    if k['inputs']!={f:sha(D/f) for f in INPUTS}: raise Stop('FINGERPRINT: an input changed after the check')
    F,PO,CAL,A=frozen(); s,b,why,R=load(D,syn); m0,bad,t=steps1to5(R,b,s,F)
    if hashlib.sha256(text(t).encode()).hexdigest()!=k['selections_sha256']: raise Stop('FINGERPRINT: the selections are not the checked ones')
    x=status(t.assign(before=night_before(t,b,s,why)),presence(b)); c=x[x.bet]
    if len(c)!=k['counts']['bets'] or c.status.value_counts().to_dict()!=k['counts']['status']: raise Stop('the statuses are not the checked ones')
    os.close(os.open(D/'READ_STARTED',os.O_CREAT|os.O_EXCL|os.O_WRONLY))   # from here on this is the one reading
    x=results(x,b); c=x[x.bet]; g=played(x); T,goes,p=primary(g,F,DRAWS); verdict=f"Stage 1 {'GOES ON to Ryan for a decision on stage 2' if goes else 'STOPS: prop modeling closes'}"; mark=['SYNTHETIC DATA. MEANS NOTHING ABOUT ANY BET.'] if syn else []
    tests=[f"  {n} {'holds' if ok else 'MISSES'}  {d}: {v}" for n,d,ok,v,_ in T]; put=lambda L:(D/'results.txt').write_text('\n'.join(L)+'\n'); put(mark+[f'{verdict}; the last price has not been worked out yet. Stage 1 can never pass the study.','']+tests)   # on disk before anything optional runs
    q=safe(lambda:last_price(R,b,s,p,CAL,A)); word,line=q if isinstance(q,tuple) else ('the last price is NOT AVAILABLE',f'Last price: {q}')
    out=mark+[f'{verdict}; {word}. Stage 1 can never pass the study.','']+tests+['',line,f"Bets {len(c)}: {c.status.value_counts().to_dict()}; night before {p.before.value_counts().to_dict()}",'','Shown beside it, decides nothing']; put(out)
    B=safe(lambda:beside(g,p,c,PO)); out+=[f'  {n}: {safe(f)}' for n,f in B] if isinstance(B,list) else [f'  {B}']; put(out); print('\n'.join(out)); return goes
if __name__=='__main__':
    try:
        if len(sys.argv)!=3 or sys.argv[1] not in('--check','--read'): raise Stop(__doc__)
        dict([('--check',check),('--read',read)])[sys.argv[1]](sys.argv[2])
    except Stop as e: print('STOPPED.',e); sys.exit(2)
