"""NFL opponent-adjusted rating against the production win model. Rules are in ../PLAN.md.
python3 study.py REPO DATA_DIR MODE [OUT.csv]
MODE baseline: production only, checked against the production code. scramble: code test on shuffled inputs. stage1, stage2: the real runs."""
import sys,pickle,numpy as np,pandas as pd
REPO,W,MODE=sys.argv[1:4]; sys.path.insert(0,REPO); import nfl_winprob as prod
CUT='2026-12-22'; TEST=range(2015,2027); AL={'OAK':'LV','SD':'LAC','STL':'LA'}; HF=2.5; g17=lambda:np.random.default_rng(17)
ll=lambda p,y:-(y*np.log(np.clip(p,1e-9,1-1e-9))+(1-y)*np.log(np.clip(1-p,1e-9,1-1e-9))); ex=lambda x:1/(1+np.exp(-x)); lo=lambda p:np.log(p/(1-p))
def logit(X,y,l2=1.):
    w=np.zeros(X.shape[1]); R=np.eye(len(w))*l2
    for _ in range(14): p=ex(X@w); w-=np.linalg.solve((X.T*(p*(1-p)))@X+R,X.T@(p-y)+l2*w)
    return w
# ---- every finished game since 2006, priced or not, playoffs included: what the rating learns from
G=pd.read_csv(f'{W}/raw/games.csv',low_memory=False); G=G[G.season.between(2006,2026)&G.home_score.notna()&(G.gameday<CUT)].copy()
G['h0'],G['a0']=G.home_team,G.away_team; G['h']=G.home_team.replace(AL); G['a']=G.away_team.replace(AL); G['nh']=(G.location=='Home')*1.; G['m']=(G.home_score-G.away_score).astype(float); G=G.sort_values(['season','week','game_id']).reset_index(drop=True)
TM={t:i for i,t in enumerate(sorted(set(G.h)|set(G.a)))}; N=len(TM); H,A=G.h.map(TM).values,G.a.map(TM).values; S,K=G.season.values,G.week.values; M=G.m.values-HF*G.nh.values
def rate(hl,carry,lam,adjust=True):
    """home-minus-away rating before each game, from games of strictly earlier weeks. Also the gap in the average opponent faced so far."""
    out=np.full(len(G),np.nan); sch=np.zeros(len(G)); prev=np.zeros(N)
    for s in np.unique(S):
        ix=np.where(S==s)[0]; pri=carry*prev
        def solve(m,now):
            if not len(m): return pri
            w=.5**((now-K[m])/hl); h,a=H[m],A[m]; r=M[m]-(pri[h]-pri[a] if adjust else 0); D=np.eye(N)*lam; b=np.zeros(N)
            np.add.at(D,(h,h),w); np.add.at(D,(a,a),w)
            if adjust: np.add.at(D,(h,a),-w); np.add.at(D,(a,h),-w); np.add.at(b,h,w*r); np.add.at(b,a,-w*r); return pri+np.linalg.solve(D,b)
            np.add.at(b,h,w*r); np.add.at(b,a,-w*r); return (b+lam*pri)/np.diag(D)
        for t in np.unique(K[ix]):
            m=ix[K[ix]<t]; r=solve(m,t); q=ix[K[ix]==t]; out[q]=r[H[q]]-r[A[q]]
            o=np.zeros(N); c=np.zeros(N); np.add.at(o,H[m],r[A[m]]); np.add.at(o,A[m],r[H[m]]); np.add.at(c,H[m],1); np.add.at(c,A[m],1); o/=np.maximum(c,1); sch[q]=o[H[q]]-o[A[q]]
        prev=solve(ix,K[ix].max()+1); prev=prev-prev.mean()
    return out,sch
dev=(S>=2010)&(S<=2014)&(G.game_type=='REG').values
def choose(): return min((np.mean((M[dev]-rate(h,c,l)[0][dev])**2),h,c,l) for h in(3,6,12,40) for c in(.5,.7,.9) for l in(.3,1,3))[1:]
# ---- production's own rows
rows,QB,QG=pickle.load(open(f'{W}/rows.pkl','rb')); gi={(s,w,h,a):i for i,(s,w,h,a) in enumerate(zip(S,K,G.h0,G.a0))}
rows=[r for r in rows if (r['season'],r['week'],r['home'],r['away']) in gi]; D=pd.DataFrame([{k:r[k] for k in('season','week','home','away','home_won','p_market')} for r in rows]); D['i']=[gi[k] for k in zip(D.season,D.week,D.home,D.away)]; y=D.home_won.values.astype(float); se=D.season.values
F=pd.DataFrame([{k:(np.nan if v is None else float(v)) for k,v in r['features'].items()} for r in rows]); GP=list(prod.GAPS)
raw=dict({c:F[c].values for c in GP}); fixed=np.c_[1-F.neutral.values,F.qb.values,F.off.isna().values*1.,F.margin.isna().values*1.]
def predict(extra=(),drop=(),when=None,scale='train'):
    """production's model plus extra columns. Means and spreads come from the training rows only. when: None = refit each season, 'week' = refit before every week"""
    cols=[raw[c] for c in GP if c not in drop]+list(extra); Z=np.array(cols).T; p=np.full(len(D),np.nan); co={}
    key=se*100+(D.week.values if when else 0)
    for k in np.unique(key[np.isin(se,TEST)]):
        tr=key<k; te=key==k; a=Z if scale=='all' else Z[tr]; X=np.c_[fixed,np.nan_to_num((Z-np.nanmean(a,0))/np.nanstd(a,0))]; w=logit(X[tr],y[tr]); p[te]=ex(X[te]@w); co[k]=w[4:].round(3)
    return p,co
P={}; P['production'],_=predict(); T=np.isin(se,TEST); mk=D.p_market.values.astype(float); cw=pd.factorize(se*100+D.week)[0]; cl=pd.factorize(np.r_[D.season.astype(str)+D.home,D.season.astype(str)+D.away])[0]; ch,ca=cl[:len(D)],cl[len(D):]
chk=np.array([r['p_model'] for r in prod.walk_forward(rows)]); print('production code against this copy: games',T.sum(),'largest difference %.1e'%np.abs(chk-P['production'][T]).max(),'| log loss %.7f accuracy %.7f'%(ll(chk,y[T]).mean(),((chk>.5)==(y[T]==1)).mean()),'| training rows without a price',int(np.isnan(mk).sum()))
def ci(d,m,q=95.,B=4000):
    """wider of two bootstraps: by season-week, and by club-season"""
    n=d[m]; best=None; g=g17()
    for kind in('week','club'):
        if kind=='week': u,i=np.unique(cw[m],return_inverse=True); w=g.multinomial(len(u),np.ones(len(u))/len(u),B)[:,i]
        else: u,i=np.unique(np.r_[ch[m],ca[m]],return_inverse=True); z=g.multinomial(len(u),np.ones(len(u))/len(u),B); w=z[:,i[:m.sum()]]*z[:,i[m.sum():]]
        r=(w@n)/w.sum(1); c=np.quantile(r,[(100-q)/200,1-(100-q)/200]); best=c if best is None or c[1]-c[0]>best[1]-best[0] else best
    return best
def line(name,a,b,m,q=95.): d=ll(P[a],y)-ll(P[b],y); c=ci(d,m,q); print(f'  {name:52s} n {m.sum():4d}  {d[m].mean():+.4f} [{c[0]:+.4f}, {c[1]:+.4f}]')
def table(names,m):
    for c in names:
        p=mk if c=='close' else P[c]; k=m&~np.isnan(p); b=logit(np.c_[np.ones(k.sum()),lo(p[k])],y[k],1e-6); print(f'  {c:42s} n {k.sum()} log loss {ll(p[k],y[k]).mean():.4f} accuracy {((p[k]>.5)==(y[k]==1)).mean():.4f} Brier {((p[k]-y[k])**2).mean():.4f} calibration intercept {b[0]:+.3f} slope {b[1]:.2f}')
table(['production','close'],T)
if MODE=='baseline': sys.exit()
sel=choose(); r,sch=rate(*sel); r=r[D.i.values]; sch=sch[D.i.values]; g=np.random.default_rng(3)
if MODE=='scramble': r=pd.Series(r).groupby(se).transform(lambda v:g.permutation(v.values)).values
print('rating settings chosen on 2010-2014: half-life',sel[0],'weeks, carry',sel[1],'ridge',sel[2]); P['R rating added'],co=predict([r]); print('weight of the rating (last column) and of the other inputs',GP,{k//100:list(v) for k,v in co.items() if k//100 in(2015,2020,2026)})
out=(F.qb.values!=0)|np.array([bool(QB[(s,w,h)]['out'] or QB[(s,w,a)]['out']) for s,w,h,a in zip(se,D.week,D.home,D.away)]); wk=D.week.values; priced=T&~np.isnan(mk)
if MODE in('stage1','scramble'):
    print('\nSTAGE 1: R against production'); table(['production','R rating added','close'],T); d=ll(P['R rating added'],y)-ll(P['production'],y); line('PRIMARY all games 2015-2026','R rating added','production',T)
    b={s:round(d[se==s].mean(),4) for s in TEST}; print('  by season',{k:float(v) for k,v in b.items()},'better in',sum(v<0 for v in b.values()),'of',len(b))
    gap=(ll(P['production'],y)-ll(mk,y))[priced]; print(f'  share of the gap to the closing price recovered {100*-d[priced].sum()/gap.sum():.1f}% (gap {gap.mean():+.4f}, {priced.sum()} games)')
    line('2026 only (not in my first look)','R rating added','production',T&(se==2026)); line('2015-2025','R rating added','production',T&(se<2026))
    xs=lambda p:-(mk*np.log(p)+(1-mk)*np.log(1-p)); dx=xs(P['R rating added'])-xs(P['production']); c=ci(dx,priced); print(f'  DIAGNOSTIC scored against the close {dx[priced].mean():+.4f} [{c[0]:+.4f}, {c[1]:+.4f}]')
    acc=((P['R rating added']>.5)==(y==1))*1.-((P['production']>.5)==(y==1))*1.; c=ci(acc,T); print(f'  winners right {100*acc[T].mean():+.2f} points [{100*c[0]:+.2f}, {100*c[1]:+.2f}], picks changed {int(((P["R rating added"]>.5)!=(P["production"]>.5))[T].sum())}')
    P['production, weekly refit'],_=predict(when='week'); P['R, weekly refit'],_=predict([r],when='week'); line('SENSITIVITY both refitted before every week','R, weekly refit','production, weekly refit',T)
    P['x'],_=predict([r],scale='all'); line('what the scaling fault was worth (faulty minus corrected)','x','R rating added',T)
if MODE=='stage2':
    print('\nSTAGE 2A: where R helps (R minus production, 99.5% ranges)'); mp=np.maximum(P['production'],1-P['production']); hard=np.abs(sch); th=np.nanquantile(hard[T&(wk>4)],2/3)
    for n,m in {'weeks 1-4':wk<=4,'weeks 5-9':(wk>4)&(wk<=9),'weeks 10+':wk>=10,'a starting quarterback is out':out,'nobody out at quarterback':~out,'production says under 60%':mp<.6,'production says 60-70%':(mp>=.6)&(mp<.7),'production says 70%+':mp>=.7,'most unequal schedules (top third, week 5+)':(wk>4)&(hard>=th),'other games, week 5+':(wk>4)&(hard<th)}.items(): line(n,'R rating added','production',T&m,99.5)
    print('\nSTAGE 2B: what in the rating does the work (diagnostic)')
    P['no opponent adjustment'],_=predict([rate(*sel,adjust=False)[0][D.i.values]]); P['no carry from last season'],_=predict([rate(sel[0],0.,sel[2])[0][D.i.values]]); P['R replaces margin and last season'],_=predict([r],drop=('margin','prior'))
    for n in('no opponent adjustment','no carry from last season','R replaces margin and last season'): line(n+' vs production',n,'production',T); line('   R vs '+n,'R rating added',n,T)
# ---- quarterbacks
if MODE in('stage2','scramble'):
    q=pd.DataFrame(QG,columns='season week type team id name att sk epa'.split()); q=q[(q.season<2026)|(q.week<=G[G.season==2026].week.max())]; q['n']=q.att+q.sk; lg=q.groupby('season').epa.sum()/q.groupby('season').n.sum(); q['e']=q.epa-q.n*q.season.map(lambda s:lg.get(s-1,.05)); q['k']=q.season*100+q.week; q=q.sort_values('k')
    B={i:(d.k.values,d.n.values.astype(float),d.e.values) for i,d in q.groupby('id')}
    def qr(i,k,K0,half,rep):
        if i not in B: return rep
        kk,n,e=B[i]; m=kk<k; n,e=n[m],e[m]
        if not len(n): return rep
        c=np.cumsum(n[::-1])[::-1]-n; w=.5**(c/half); return ((w*e).sum()+K0*rep)/((w*n).sum()+K0)
    z=q[q.season.between(2010,2014)&(q.type=='REG')&(q.n>=10)]
    def err(*a): f=np.array([qr(i,k,*a) for i,k in zip(z.id,z.k)]); return np.average((z.e/z.n-f)**2,weights=z.n)
    a=min((err(*a),a) for a in [(x,h,c) for x in(100,200,400) for h in(500,1000,2000) for c in(-.15,-.08)])[1]; print('\nquarterback rating settings chosen on 2010-2014: shrink',a[0],'dropbacks, half-life',a[1],'dropbacks, unknown man',a[2],'EPA per dropback against the league')
    ros={}
    for s in range(2016,2027):
        x=pd.read_csv(f'{W}/raw/roster_weekly_{s}.csv',usecols=['team','week','position','status','gsis_id'],low_memory=False); x=x[(x.position=='QB')&x.status.isin(['ACT','INA'])&x.gsis_id.notna()]
        for k,v in x.groupby(['week','team']).gsis_id.apply(list).items(): ros[(s,int(k[0]),k[1])]=v
    act=q.sort_values('n').groupby(['season','week','team']).id.last().to_dict(); src={}; ev=[]
    def side(s,w,t):
        """(starter's rating, expected backup's rating, actual man's rating) before the game, for a club whose starter is out"""
        v=QB[(s,w,t)]; k=s*100+w
        if not v['out']: return None
        man=v['projected']; how='named by production'
        if not man:
            c=[i for i in ros.get((s,w,t),[]) if i!=v['id']]; here=lambda i:q[(q.id==i)&(q.season==s)&(q.week<w)&(q.team==t)].n.sum(); car=lambda i:q[(q.id==i)&(q.k<k)].n.sum(); man=max(c,key=lambda i:(here(i),car(i))) if c else None; how='from the roster' if man else 'nobody'
        real=act.get((s,w,t)); ev.append((s,how,man==real if man else np.nan,real==v['id'])); return qr(v['id'],k,*a),qr(man,k,*a),qr(real,k,*a)
    X=[(side(s,w,h),side(s,w,x)) for s,w,h,x in zip(se,D.week,D.home,D.away)]; E=pd.DataFrame(ev,columns=['season','how','right','starter played']); print('clubs with the starter out, and whether the expected backup was the man who played (hindsight check)'); print(E[E.season>=2015].groupby('how').agg(n=('season','size'),right=('right','mean'),starter_played=('starter played','mean')).round(3).to_string())
    def col(j):
        """home minus away: the rating lost with the starter counts against his club, the backup's counts for it. Measured from the level of an unknown man;
        the shift from there to an average case is taken up by production's own quarterback flag, which stays in the fit."""
        s=-1. if j==0 else 1.; return np.array([s*((h[j]-a[2]) if h else 0.)-s*((v[j]-a[2]) if v else 0.) for h,v in X])
    lost,back,real=col(0),col(1),col(2)
    if MODE=='scramble': k=np.where(out)[0]; lost[k],back[k],real[k]=(g.permutation(v[k]) for v in(lost,back,real))
    P['Q1 = R + quality of the starter lost'],_=predict([r,lost]); P['Q2 = Q1 + quality of the backup'],cq=predict([r,lost,back]); P['HINDSIGHT Q1 + the man who really played'],_=predict([r,lost,real]); P['D = R + backup only'],_=predict([r,back])
    print('weights: rating, starter lost, backup',{k//100:list(v[-3:]) for k,v in cq.items() if k//100 in(2015,2020,2026)}); O=T&out; print('\nSTAGE 2C: games with a starting quarterback out'); names=['production','R rating added','Q1 = R + quality of the starter lost','Q2 = Q1 + quality of the backup','D = R + backup only','HINDSIGHT Q1 + the man who really played','close']; table(names,O)
    for x,b in(('Q1 = R + quality of the starter lost','R rating added'),('Q2 = Q1 + quality of the backup','Q1 = R + quality of the starter lost'),('Q2 = Q1 + quality of the backup','R rating added'),('D = R + backup only','R rating added'),('HINDSIGHT Q1 + the man who really played','Q1 = R + quality of the starter lost')):
        print(' ',x,'MINUS',b); line('PRIMARY quarterback-out games, 97.5% range',x,b,O,97.5); line('  2015-2020',x,b,O&(se<=2020)); line('  2021-2026',x,b,O&(se>2020)); line('  all games',x,b,T)
if len(sys.argv)>4: D.assign(**{k:np.round(v,5) for k,v in P.items() if k!='x'},qb_out=out*1).loc[T].drop(columns=['p_market','i']).to_csv(sys.argv[4],index=False)
