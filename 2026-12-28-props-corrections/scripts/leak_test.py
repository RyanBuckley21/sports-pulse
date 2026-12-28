"""Made-up data only. Every check must FAIL on the old code's behavior and PASS here."""
import copy,random,sys,numpy as np,pandas as pd,core as C
rng=np.random.default_rng(3); random.seed(3); days=pd.date_range('2023-10-24',periods=60)
def world():
    b=[];R={}
    for d,day in enumerate(days):
        for g in range(3):
            gid=f'{d:03d}{g}'; R[gid]={'X':[]}
            for a in range(g*16,g*16+16):
                mi=float(rng.integers(12,38)); v=[int(rng.poisson(mi*r)) for r in(.18,.12,.06)]; b.append((2024 if d<30 else 2025,gid,str(a),day,mi,*v))
                for t,c in C.MK.items():
                    L=max(0,round(mi*{'rebounds':.18,'assists':.12}.get(c,.06)+float(rng.normal(0,.8))))+.5; po=round(float(rng.uniform(1.75,2.05)),2); pu=round(1/(1.07-1/po),2)
                    for copy_ in range(1+(a%3==0)):
                        for s,p in(('over',po),('under',pu)): R[gid]['X'].append(dict(type=t,athlete=str(a),lastUpdated='x',odds={},open={'target':{'value':L},s:{'decimal':p}},current={'target':{'value':L+copy_},s:{'decimal':p}}))
    return R,pd.DataFrame(b,columns=['season','game','ath','date','minutes']+C.K)
R,b=world(); half={y:{g:v for g,v in R.items() if (int(g[:3])<30)==(y==2024)} for y in C.EXAMINED}
def opening(R2,b2):
    s=pd.concat([C.select(R2[y],y,'open') for y in C.EXAMINED]); m=C.eligible(s,C.project(b2)); t=C.bet(m[m.season==2025],C.fit(m[m.season==2024])); return s.reset_index(drop=True),t[C.KEY+['L','po','pu','proj','p','over','ev']].reset_index(drop=True)
base=opening(half,b); assert len(base[1])>500; bad=0
def check(n,ok):
    global bad; bad+=not ok; print('PASS' if ok else 'FAIL',n)
def spoil(f):
    q=copy.deepcopy(half); [f(i) for y in q for g in q[y] for i in q[y][g]['X']]; return q
def later(i):
    s='over' if 'over' in i['open'] else 'under'; i['current']={'target':{'value':random.randint(0,30)+.5},s:{'decimal':round(random.uniform(1.05,9),2)}}; i['odds']={'decimal':{'value':'9','open':'9'}}; i['lastUpdated']=str(random.random())
same=lambda a,b:all(x.equals(y) for x,y in zip(a,b))
check('later lines, prices, stamps changed at random: openings, projections, chances and sides unchanged',same(base,opening(spoil(later),b)))
check('later block removed',same(base,opening(spoil(lambda i:(i.pop('current'),i.pop('odds'),i.pop('lastUpdated'))),b)))
def some(i):
    if random.random()<.5: i.pop('current',None)
check('later block removed from half the rows',same(base,opening(spoil(some),b)))
q=copy.deepcopy(half); [random.shuffle(v['X']) for y in q for v in q[y].values()]; check('row order shuffled',same(base,opening(q,b)))
q=copy.deepcopy(half); g0=next(iter(q[2025])); i0=[i for i in q[2025][g0]['X'] if i['athlete']==q[2025][g0]['X'][0]['athlete'] and i['type']=='Total Rebounds'][:2]; extra=copy.deepcopy(i0); [e['open']['target'].update(value=e['open']['target']['value']+1) for e in extra]; q[2025][g0]['X']+=extra
s=C.select(q[2025],2025,'open'); check('two different openings: the player-market is dropped, not chosen',not((s.game==g0)&(s.ath==i0[0]['athlete'])&(s.mk=='rebounds')).any() and len(s)==len(C.select(half[2025],2025,'open'))-1)
check('control: a changed OPENING price does change the bets',not same(base,opening(spoil(lambda i:[i['open'][s].update(decimal=round(i['open'][s]['decimal']+.02,2)) for s in('over',) if s in i['open']]),b)))
m0=C.join(pd.concat([C.select(half[y],y,'open') for y in C.EXAMINED]),C.project(b)); m1=m0.copy(); d0=m1.date.iloc[len(m1)//2]; k=(m1.date==d0)&(m1.mk=='rebounds'); m1.loc[m1[k].index[:12],'L']+=20; check('a night with another market\'s lines is dropped whole, and only that market',C.broken(m1)[k].all() and (C.broken(m1)[~k]==C.broken(m0)[~k]).all())
P=C.project(b).set_index(['game','ath']); ok=True; ctrl=False; pc=['em']+['P_'+c for c in C.K]
for cut in(6,20,29,30,45):
    w=b.copy(); k=w.date>=days[cut]; w.loc[k,'minutes']=rng.integers(1,48,k.sum()).astype(float); w.loc[k,C.K]=rng.integers(0,30,(k.sum(),3)); N=C.project(w).set_index(['game','ath']).loc[P.index]; early=(P.date<=days[cut]).values; ok&=N.loc[early,pc].equals(P.loc[early,pc]); ctrl|=not N.loc[~early,pc].equals(P.loc[~early,pc])
check('every result from day D on changed: every projection up to and including day D unchanged (5 cut days)',ok); check('control: projections after day D do change',ctrl)
check('first day of all has no projection',P[P.date==days[0]].P_rebounds.isna().all())
w=b.copy(); w.loc[w.season==2025,C.K]=0; f=lambda w:C.fit((lambda m:m[m.season==2024])(C.eligible(pd.concat([C.select(half[y],y,'open') for y in C.EXAMINED]),C.project(w),clean=False))); x,y=f(b),f(w); check('fit and error scale use the training season only',all(np.array_equal(x[c][0],y[c][0]) and x[c][1]==y[c][1] for c in C.K))
mu=np.array([2.,5.,9.]); L1=np.array([2.5,4.,8.5]); L0=np.array([1.5,5.5,8.5]); check('moving a chance between lines returns the known answer',np.allclose(C.shift(C.sf(L1,mu,.1),L1,L0,.1),C.sf(L0,mu,.1),atol=1e-6))
for y in(2023,2026,2027):
    try: C.raw(y); z=False
    except AssertionError: z=True
    check(f'refuses season {y}',z)
sys.path.insert(0,'../../2026-12-28-props-and-spreads/scripts')
import proj as O
g=b.rename(columns={}).copy(); g['points']=g['pra']=0; g['t']=g.date; h=g[g.date<days[10]]; h2=h.copy(); h2.loc[h2.date>=days[7],C.K]*=9
a,_=O.b2(O.build(h),4,25,50,C.K); c_,_=O.b2(O.build(h2),4,25,50,C.K); e=(O.build(h).date<days[7]).values; check('OLD projection code: changing day 8 changes earlier projections (fault 2 reproduced)',not np.allclose(a['rebounds'][e],c_['rebounds'][e]))
import lines as Q
def old(lines_):
    r=[('nba',2025,'g','b','1','Total Rebounds',s,k,cl,ol,p,op,'x') for k,(s,cl,ol,p,op) in enumerate(lines_)]; return Q.pairs(pd.DataFrame(r,columns='lg season game book ath type side k line oline p op stamp'.split())).iloc[0].oline
A=[('O',5.5,5.5,1.9,1.9),('U',5.5,5.5,1.9,1.9),('O',6.5,6.5,2.4,1.9),('U',6.5,6.5,1.5,1.9)]; B=[(s,c,o,{1.9:2.4 if s=='O' else 1.5}.get(p,1.9),q) for s,c,o,p,q in A]; print('   old code, only latest prices changed: opening line',old(A),'then',old(B)); check('OLD pair choice: latest prices move the opening line (fault 1 reproduced)',old(A)!=old(B))
print('\nall passed' if not bad else f'\n{bad} FAILED'); sys.exit(bad>0)
