"""Made-up data only. The three faults are reproduced on the first correction's code, then shown gone."""
import copy,random,sys,importlib.util,numpy as np,pandas as pd,core as C
sp=importlib.util.spec_from_file_location('old','../../2026-12-28-props-corrections/scripts/core.py'); OLD=importlib.util.module_from_spec(sp); sp.loader.exec_module(OLD)
rng=np.random.default_rng(3); random.seed(3); days=pd.date_range('2023-10-24',periods=60); RT=dict(zip(C.K,(.18,.12,.06)))
def world():
    b=[];R={}
    for d,day in enumerate(days):
        for g in range(3):
            gid=f'{d:03d}{g}'; R[gid]={'X':[]}
            for a in range(g*16,g*16+16):
                mi=float(rng.integers(12,38)); out=rng.random()<.1; v=[int(rng.poisson(mi*r)) for r in RT.values()]; b.append((2024 if d<30 else 2025,gid,str(a),day,np.nan if out else mi,out,*([np.nan]*3 if out else map(float,v))))
                for t,c in C.MK.items():
                    L=max(0,round(mi*RT[c]+float(rng.normal(0,.8))))+.5; po=round(float(rng.uniform(1.75,2.05)),2); pu=round(1/(1.07-1/po),2)
                    for z in range(1+(a%3==0)):
                        for s,p in(('over',po),('under',pu)): R[gid]['X'].append(dict(type=t,athlete=str(a),lastUpdated='x',odds={},open={'target':{'value':L},s:{'decimal':p}},current={'target':{'value':L+z},s:{'decimal':p}}))
    return R,pd.DataFrame(b,columns=['season','game','ath','date','minutes','dnp']+C.K)
R,b=world(); half={y:{g:v for g,v in R.items() if (int(g[:3])<30)==(y==2024)} for y in C.EXAMINED}
F0=C.fit(C.played(C.settle(C.eligible(C.select(half[2024],2024,'open'),b),b)))
def flow(R2,b2,F=F0):
    t=C.bet(C.eligible(pd.concat([C.select(R2[y],y,'open') for y in C.EXAMINED]),b2),F); return t[C.KEY+['date','L','po','pu','proj','p','over','ev']].reset_index(drop=True)
base=flow(half,b); assert (base.ev>.02).sum()>200; bad=cnt=0
def check(n,ok):
    global bad,cnt; cnt+=1; bad+=not ok; print('PASS' if ok else 'FAIL',n)
print('FAULT 1: who plays tonight must not touch anybody\'s selection')
D=days[45]; ok=True
for f in(.05,.3,.7,1.):
    w=b.copy(); k=(w.date==D)&(rng.random(len(w))<f); w.loc[k,'dnp']=True; w.loc[k,['minutes']+C.K]=np.nan; x=flow(half,w); ok&=x[x.date<=D].equals(base[base.date<=D])
check('5%, 30%, 70% and all of one night\'s players sit out: every selection that night unchanged, theirs too',ok); w=b.copy(); w=w[w.date!=D]; g=b[b.date==D].drop_duplicates('game').assign(ath='zz',dnp=True); x=flow(half,pd.concat([w,g])); check('that night\'s box scores removed, only the schedule left: unchanged',x[x.date<=D].equals(base[base.date<=D]))
w=b.copy(); k=w.date==D; w.loc[k,C.K]=rng.integers(0,30,(k.sum(),3)); x=flow(half,w); check('that night\'s statistics changed: that night unchanged, later nights change',x[x.date<=D].equals(base[base.date<=D]) and not x[x.date>D].equals(base[base.date>D]))
def cg(n=30,far=3,out=()):
    """ChatGPT's case: 30 players, 3 far lines"""
    P=[str(i) for i in range(n)]; dd=pd.date_range('2023-11-01',periods=8); bb=pd.DataFrame([(2024,f'g{i}',p,d,30.,False,6.,4.,2.) for i,d in enumerate(dd) for p in P],columns=b.columns); bb.loc[(bb.date==dd[-1])&bb.ath.isin(out),['minutes']+C.K]=np.nan; bb.loc[(bb.date==dd[-1])&bb.ath.isin(out),'dnp']=True
    return pd.DataFrame([(2024,'g7','X',p,'rebounds',20.5 if i<far else 5.5,1.9,1.9,1,.05,.5,True) for i,p in enumerate(P)],columns=C.KEY+['L','po','pu','pairs','hold','q','ok']),bb
s,b0=cg(); s,b1=cg(out=['29']); o0,o1=[len(OLD.eligible(s,OLD.project(z[(~z.dnp)].drop(columns='dnp')))) for z in(b0,b1)]; n0,n1=[len(C.eligible(s,z)) for z in(b0,b1)]; print(f'   eligible with everybody in / one unrelated player out: first correction {o0} / {o1}, now {n0} / {n1}')
check('first correction: one absence removes everybody (fault reproduced)',o0==30 and o1==0); check('now: 30 stay eligible either way, and the absent one is void',n0==n1==30 and (C.settle(C.eligible(s,b1),b1).status=='void').sum()==1)
print('FAULT 2: a missing statistic is not a zero'); t=pd.DataFrame(dict(act=[np.nan,np.nan],L=[5.5,5.5],over=[True,False],odds=[1.9,1.9])); check('first correction: missing grades as a losing over and a winning under (fault reproduced)',list(np.round(OLD.grade(t),2))==[-1.,.9])
def stops(f):
    try: f(); return False
    except AssertionError: return True
check('now: grading stops',stops(lambda:C.grade(t))); m=C.eligible(s,b0); z=b0.copy(); last=z.date==z.date.max(); z.loc[last&(z.ath=='3'),'rebounds']=np.nan; z.loc[last&(z.ath=='4'),['minutes']]=np.nan; z=z[~(last&(z.ath=='5'))]; q=C.settle(m,z).set_index('ath').status; check('played with no statistic = unresolved; minutes missing but statistic there = played; not listed = void',(q['3'],q['4'],q['5'],q['6'])==('unresolved','played','void','played'))
check('no box score for the game: all unresolved, none void',(C.settle(m,z.loc[~last.reindex(z.index)]).status=='unresolved').all()); check('fit stops on a missing result',stops(lambda:C.fit(C.settle(m,z)))); z=b.copy(); k=z.index[(z.date==days[3])&~z.dnp][0]; z.loc[k,'rebounds']=np.nan; a=z.loc[k,'ath']; Q=pd.DataFrame(dict(ath=[a],date=[days[20]],season=[2024])); check('a missing statistic in his history drops that game and never spreads',C.project(z,Q).P_rebounds.notna().all() and C.project(z,Q).n[0]==C.project(b,Q).n[0]-1)
print('FAULT 3: strictly earlier dates'); a='0'; d=days[20]; z=pd.concat([b,b[(b.ath==a)&(b.date==days[19])].assign(game='zzz',date=d,minutes=48.,dnp=False,rebounds=40.,assists=40.,three_point_field_goals_made=20.)]); z=pd.concat([z[z.game!='zzz'],z[z.game=='zzz'].assign(game='0000')]); z.loc[(z.ath==a)&(z.date==d)&(z.game!='0000'),['minutes','dnp']+C.K]=[30.,False,5.,4.,2.]; Q=pd.DataFrame(dict(ath=[a],date=[d],season=[2024])); f=lambda z:C.project(z,Q)[['n','ns','prev','em']+['P_'+c for c in C.K]]
clean=b.copy(); clean.loc[(clean.ath==a)&(clean.date==d),['minutes','dnp']+C.K]=[30.,False,5.,4.,2.]; oo=[OLD.project(v[(~v.dnp)&v.minutes.notna()].drop(columns='dnp')) for v in(clean,z)]; oo=[v[(v.ath==a)&(v.date==d)].iloc[-1].P_rebounds for v in oo]; print(f'   an extra game the same day: first correction {oo[0]:.2f} -> {oo[1]:.2f}, now {f(clean).P_rebounds[0]:.2f} -> {f(z).P_rebounds[0]:.2f}')
check('first correction: a same-day row moves the projection (fault reproduced)',abs(oo[0]-oo[1])>.1); check('now: it does not, nor the counts nor the rest days',f(clean).equals(f(z)))
print('EARLIER CHECKS, on the new code')
def spoil(f):
    q=copy.deepcopy(half); [f(i) for y in q for g in q[y] for i in q[y][g]['X']]; return q
def later(i): i['current']={'target':{'value':random.randint(0,30)+.5},random.choice(['over','under']):{'decimal':round(random.uniform(1.05,9),2)}}; i['odds']={}; i['lastUpdated']=str(random.random())
check('later prices changed at random: unchanged',base.equals(flow(spoil(later),b))); check('later block removed: unchanged',base.equals(flow(spoil(lambda i:(i.pop('current'),i.pop('odds'),i.pop('lastUpdated'))),b))); q=copy.deepcopy(half); [random.shuffle(v['X']) for y in q for v in q[y].values()]; check('row order shuffled: unchanged',base.equals(flow(q,b)))
check('control: a changed OPENING price does change bets',not base.equals(flow(spoil(lambda i:[i['open'][s].update(decimal=round(i['open'][s]['decimal']+.02,2)) for s in('over',) if s in i['open']]),b)))
ok=True
for cut in(6,20,30,45):
    w=b.copy(); k=w.date>=days[cut]; w.loc[k,C.K]=rng.integers(0,30,(k.sum(),3)); w.loc[k,'minutes']=rng.integers(1,48,k.sum()).astype(float); w.loc[k,'dnp']=rng.random(k.sum())<.3; x=flow(half,w); ok&=x[x.date<=days[cut]].equals(base[base.date<=days[cut]])
check('everything from day D on changed: every selection up to and including day D unchanged (4 cut days)',ok); check('refuses seasons that are not the examined two',all(stops(lambda y=y:C.raw(y)) for y in(2023,2026,2027)) and stops(lambda:C.box((2026,))))
print('TEST B: does the range carry the baseline\'s own error?'); N,rs,cov=300,[],{'full':0,'fixed':0}; r2=np.random.default_rng(9)
for _ in range(N):   # small baseline on purpose; true difference zero
    n=400; nd=r2.integers(0,60,n); fx=r2.normal(0,.25,60)[nd]; t=pd.DataFrame(dict(date=nd,ath=r2.integers(0,80,n),mk='rebounds',L=.5,po=2.,pu=2.,over=r2.random(n)<.5)); t['act']=(r2.random(n)<np.clip(.5+fx,.02,.98)).astype(float); t['bet']=r2.random(n)<.5; o=C.versus(t); rs.append(o['m']); cov['full']+=abs(o['m'])<1.96*o['se']; cov['fixed']+=abs(o['m'])<1.96*o['se_fixed']
print(f"   true difference 0, 300 made-up samples: range holds it {cov['full']/N:.0%} of the time (baseline treated as exact: {cov['fixed']/N:.0%})"); check('between 91% and 98%',.91<=cov['full']/N<=.98); o=C.versus(t,B=2000); check('resampled ranges agree with the formula within 25%',all(abs((o[k][1]-o[k][0])/(3.92*o['se'])-1)<.25 for k in('night','player')))
print(f'\n{cnt-bad} of {cnt} passed'); sys.exit(bad>0)
