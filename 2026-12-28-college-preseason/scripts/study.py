"""College preseason ratings study. Rules are in ../PLAN.md.
python3 study.py DATA_DIR PRE.csv ENS.csv CLOSE.jsonl MODE [OUT.csv]
MODE baseline: baselines only. scramble: candidates on inputs shuffled between clubs (a code test, says nothing about them). score: the real run."""
import sys,json,numpy as np,pandas as pd
W,PRE,ENS,CLOSE,MODE=sys.argv[1:6]; TEST=range(2023,2027); LAMS=(2,4,6,8,12)
ll=lambda p,y:-(y*np.log(np.clip(p,1e-6,1-1e-6))+(1-y)*np.log(np.clip(1-p,1e-6,1-1e-6)))
lo=lambda p:np.log(p/(1-p)); ex=lambda x:1/(1+np.exp(-x))
def logit(X,y,l2=1.):
    w=np.zeros(X.shape[1]); R=np.eye(len(w))*l2
    for _ in range(25): p=ex(X@w); w+=np.linalg.solve((X.T*(p*(1-p)))@X+R,X.T@(y-p)-l2*w)
    return w
# ---- games
C=pd.concat([pd.read_csv(f'{W}/cfb_{s}.csv',low_memory=False) for s in range(2012,2027)]); C=C[C.home_points.notna()&C.away_points.notna()&((C.home_division=='fbs')|(C.away_division=='fbs'))].drop_duplicates('game_id').reset_index(drop=True)
C['day']=pd.to_datetime(C.start_date,utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None).dt.normalize(); C=C[C.day<'2026-12-22'].copy()
C['nh']=1.-(C.neutral_site.astype(str).str.upper()=='TRUE'); C['m']=(C.home_points-C.away_points).clip(-35,35); C['fbs']=(C.home_division=='fbs')&(C.away_division=='fbs'); C['y']=(C.home_points>C.away_points)*1.
C['home']=np.where(C.home_division=='fbs',C.home_team,'FCS');C['away']=np.where(C.away_division=='fbs',C.away_team,'FCS'); C['t']=((C.day-pd.to_datetime(C.season.astype(str)+'-08-01')).dt.days+4)//7
G=C.sort_values(['season','t','game_id']).reset_index(drop=True); TM={t:i for i,t in enumerate(sorted(set(G.home)|set(G.away)))}; N=len(TM); H=G.home.map(TM).values;A=G.away.map(TM).values; HF=2.5
def fit(ix,now,pri,lam):
    if not len(ix): return pri
    w=.5**((now-G.t.values[ix])/40.); h,a=H[ix],A[ix]; r=G.m.values[ix]-HF*G.nh.values[ix]-(pri[h]-pri[a]); M=np.eye(N)*lam; b=np.zeros(N)
    np.add.at(M,(h,h),w);np.add.at(M,(a,a),w);np.add.at(M,(h,a),-w);np.add.at(M,(a,h),-w);np.add.at(b,h,w*r);np.add.at(b,a,-w*r)
    return pri+np.linalg.solve(M,b)
def season(s,pri,lam):
    """rating difference before each game of season s, from games in strictly earlier weeks"""
    ix=np.where(G.season==s)[0]; t=G.t.values[ix]; out=np.zeros(len(ix))
    for q in np.unique(t): r=fit(ix[t<q],q,pri,lam); k=t==q; out[k]=r[H[ix[k]]]-r[A[ix[k]]]
    f=fit(ix,t.max()+1,pri,lam); return ix,out,f-f[np.unique(np.r_[H[ix],A[ix]])].mean()
def chain(first):
    prev=np.zeros(N); out=np.full(len(G),np.nan); fin={}
    for s in range(first,2027): ix,o,prev=season(s,.85*prev,2.); out[ix]=o; fin[s]=prev
    return out,fin
F=G.fbs.values; Y=G.y.values
def walk(r,first=2016,seasons=TEST,extra=None):
    """chance from [home, rating/14], fitted on all FBS games of earlier seasons, priced or not"""
    X=np.c_[G.nh,r/14]; p=np.full(len(G),np.nan)
    for s in seasons: tr=F&(G.season.values>=first)&(G.season.values<s); te=F&(G.season.values==s); p[te]=ex(X[te]@logit(X[tr],Y[tr]))
    return p
P={}; b1,_=chain(2015); P['B1 results-only']=walk(b1,seasons=range(2019,2027))
e=pd.read_csv(ENS).set_index('gid').p_ens; P['B2 ensemble']=G.game_id.map(e).values
# ---- candidates
if MODE!='baseline':
    _,fin=chain(2012); pre=pd.read_csv(PRE)
    if MODE=='scramble': g=np.random.default_rng(5); pre=pd.concat([d.assign(**{c:g.permutation(d[c].values) for c in('talent','drafted','poll')}) for _,d in pre.groupby('season')]); fin={s:np.random.default_rng(s).permutation(v) for s,v in fin.items()}
    pre['i']=pre.team.map(TM)
    def feats(s,cols):
        X=np.zeros((N,len(cols))); q=pre[pre.season==s].dropna(subset=['i']); i=q.i.values.astype(int)
        for j,c in enumerate(cols):
            if c[0]=='r': X[:,j]=fin[s-int(c[1])]
            else: X[i,j]=q[c].values-q[c].mean()
        return X
    def candidate(cols):
        """prior = ridge regression of game margins on differences in the inputs, earlier seasons only; then the same weekly rating with that prior.
        The prior's weight is picked on earlier seasons only, by squared error of the margin."""
        X={s:feats(s,cols) for s in range(2015,2027)}; pri={}; co={}
        for s in range(2017,2027):
            k=np.where(F&(G.season.values>=2015)&(G.season.values<s))[0]; Z=np.array([X[a][h]-X[a][w] for a,h,w in zip(G.season.values[k],H[k],A[k])]); sd=Z.std(0)
            M=np.c_[G.nh.values[k],Z/sd]; c=np.linalg.solve(M.T@M+np.diag([0.]+[20.]*len(cols)),M.T@G.m.values[k])[1:]/sd; pri[s]=X[s]@c; co[s]=dict(zip(cols,c.round(3)))
            f=TM['FCS']; pri[s][f]=.85*fin[s-1][f]
        R={(s,l):season(s,pri[s],l)[:2] for s in range(2017,2027) for l in LAMS}; r=np.full(len(G),np.nan); pick={}
        for s in range(2017,2027):
            err={l:np.mean(np.concatenate([(G.m.values[R[u,l][0]]-HF*G.nh.values[R[u,l][0]]-R[u,l][1])[F[R[u,l][0]]]**2 for u in range(2017,s)])) for l in LAMS} if s>2017 else {4:0}
            pick[s]=min(err,key=err.get); ix,o=R[s,pick[s]]; r[ix]=o
        return r,co,pick
    CF={'K control: last season only, same machinery':['r1'],'C1 history, recruiting, draft losses':['r1','r2','r3','talent','drafted'],'C2 = C1 plus August polls':['r1','r2','r3','talent','drafted','poll']}
    if MODE=='score': CF.update({'D diagnostic: C2 without recruiting':['r1','r2','r3','drafted','poll'],'D diagnostic: last season plus polls':['r1','poll'],'D diagnostic: last season plus recruiting':['r1','talent']})
    for k,c in CF.items():
        r,co,pick=candidate(c); P[k]=walk(r,first=2017,seasons=range(2019,2027))
        if MODE=='score': print(k,'| prior weight',pick,'| coefficients 2023',co[2023],'2026',co[2026])
    # C3: the ensemble and C2 blended in log odds, C2 counting more in the first five weeks; fitted on earlier seasons' own walk-forward chances
    a,b=lo(P['B2 ensemble']),lo(P['C2 = C1 plus August polls']); early=np.clip((6-np.where(G.season_type=='postseason',99,G.week.values))/5.,0,1); X=np.c_[a,b,early*a,early*b]; p=np.full(len(G),np.nan); S=G.season.values
    for s in range(2021,2027):
        tr=F&(S>=2019)&(S<s)&~np.isnan(X).any(1); te=F&(S==s); c=logit(X[tr],Y[tr]); p[te]=ex(X[te]@c)
        if MODE=='score' and s in TEST: print('C3 weights',s,c.round(3))
    P['C3 = ensemble blended with C2']=p
# ---- closing prices, for the gap only
pref=['DraftKings','ESPN BET','consensus','Caesars Sportsbook (New Jersey)','FanDuel']; mk={}
for l in open(CLOSE):
    f=json.loads(l)['fact']
    if f['sport']!='cfb': continue
    for x in sorted([x for x in f['books'] if x['home_close'] and x['away_close']],key=lambda x:pref.index(x['provider']) if x['provider'] in pref else 9):
        h,a=(100/(o+100) if o>0 else -o/(-o+100) for o in(x['home_close'],x['away_close']))
        if 1<h+a<1.2: mk[int(f['id'])]=h/(h+a); break
P['close']=G.game_id.map(mk).values.astype(float); D=G[['game_id','season','week','season_type','t','home','away','y']].copy()
for k,v in P.items(): D[k]=v
base=F&G.season.isin(TEST).values&~np.isnan(P['close'])&~np.isnan(P['B2 ensemble']); T=D[base].reset_index(drop=True); y=T.y.values; bowl=(T.season_type=='postseason').values; wk=T.week.values; se=T.season.values
Q={c:ll(T[c].values,y) for c in P}; mkp=T.close.values; X={c:-(mkp*np.log(T[c].values)+(1-mkp)*np.log(1-T[c].values)) for c in P}; cw=pd.factorize(T.season*100+T.t)[0]; ch=pd.factorize(T.season.astype(str)+T.home)[0]; ca=pd.factorize(T.season.astype(str)+T.away)[0]
allc=pd.factorize(np.r_[T.season.astype(str)+T.home,T.season.astype(str)+T.away])[0]; ch,ca=allc[:len(T)],allc[len(T):]
def ci(num,den,m,q=95.,B=4000):
    """wider of two bootstraps: by season-week, and by club-season (a game's weight is the product of its two clubs' draws)"""
    g=np.random.default_rng(17); n,d=num[m],den[m]; best=None
    for kind in('week','club'):
        if kind=='week': u,i=np.unique(cw[m],return_inverse=True); w=g.multinomial(len(u),np.ones(len(u))/len(u),B)[:,i]
        else: u,i=np.unique(np.r_[ch[m],ca[m]],return_inverse=True); z=g.multinomial(len(u),np.ones(len(u))/len(u),B); w=z[:,i[:m.sum()]]*z[:,i[m.sum():]]
        r=(w@n)/(w@d); c=np.quantile(r,[(100-q)/200,1-(100-q)/200]); best=c if best is None or c[1]-c[0]>best[1]-best[0] else best
    return best
one=np.ones(len(T)); E=~bowl&(wk<=4); L=~E; seg={'weeks 1-4':E,'weeks 5-9':~bowl&(wk>4)&(wk<=9),'weeks 10+':~bowl&(wk>=10),'bowls':bowl,'all after week 4':L,'all':one>0}
print('\ngames',{k:int(v.sum()) for k,v in seg.items()},'| weeks 1-4 by season',T[E].season.value_counts().sort_index().to_dict())
print('\nLOG LOSS ON RESULTS'); print(pd.DataFrame({k:{c:Q[c][v].mean() for c in P} for k,v in seg.items()}).round(4).to_string())
print('\nWINNER ACCURACY'); print(pd.DataFrame({k:{c:((T[c].values[v]>.5)==(y[v]==1)).mean() for c in P} for k,v in seg.items()}).round(4).to_string())
cal=lambda p,v:logit(np.c_[lo(p[v])],y[v],1e-6)[0]
print('\nCALIBRATION SLOPE and BRIER, weeks 1-4'); print({c:(round(cal(T[c].values,E),2),round(((T[c].values[E]-y[E])**2).mean(),4)) for c in P})
cand=[c for c in P if c[0] in'KCD']
for ref in('B1 results-only','B2 ensemble'):
    print('\nAGAINST',ref)
    for c in cand:
        d=Q[c]-Q[ref]; gap=Q[ref]-Q['close']; by={s:d[E&(se==s)].mean() for s in TEST}; x=E&(se!=2026); rec=lambda m:-d[m].sum()/gap[m].sum()
        print(f"{c}\n   weeks 1-4 change {d[E].mean():+.4f} 95% [{ci(d,one,E)[0]:+.4f}, {ci(d,one,E)[1]:+.4f}] 98.3% [{ci(d,one,E,98.333)[0]:+.4f}, {ci(d,one,E,98.333)[1]:+.4f}] | share of gap recovered {100*rec(E):.1f}% | by season {({s:round(float(v),4) for s,v in by.items()})} better in {sum(v<0 for v in by.values())} of 4")
        print(f"   without 2026: change {d[x].mean():+.4f} [{ci(d,one,x)[0]:+.4f}, {ci(d,one,x)[1]:+.4f}] recovered {100*rec(x):.1f}% | later weeks {d[L].mean():+.4f} [{ci(d,one,L)[0]:+.4f}, {ci(d,one,L)[1]:+.4f}] | 5-9 {d[seg['weeks 5-9']].mean():+.4f} 10+ {d[seg['weeks 10+']].mean():+.4f} bowls {d[bowl].mean():+.4f} | all games {d.mean():+.4f} [{ci(d,one,one>0)[0]:+.4f}, {ci(d,one,one>0)[1]:+.4f}]")
        dx=X[c]-X[ref]; gx=X[ref]-X['close']; print(f"   DIAGNOSTIC scored against the close: weeks 1-4 {dx[E].mean():+.4f} [{ci(dx,one,E)[0]:+.4f}, {ci(dx,one,E)[1]:+.4f}] recovered {100*-dx[E].sum()/gx[E].sum():.1f}% later {dx[L].mean():+.4f}")
if cand:
    print('\nSUPPORT ONLY, not in the verdict: weeks 1-4 of 2019-2022, all FBS games, no prices used')
    U=D[F&D.season.between(2019,2022).values&(D.season_type!='postseason').values&(D.week<=4).values]
    for c in cand:
        for ref in('B1 results-only','B2 ensemble'):
            q=U[U[c].notna()&U[ref].notna()]; d=ll(q[c].values,q.y.values)-ll(q[ref].values,q.y.values); print(f'  {c:45s} vs {ref:16s} n {len(q)} {d.mean():+.4f} (se {d.std()/len(d)**.5:.4f})',pd.Series(d).groupby(q.season.values).mean().round(4).to_dict())
if len(sys.argv)>6: T.drop(columns=['close','t']).round(5).to_csv(sys.argv[6],index=False)
