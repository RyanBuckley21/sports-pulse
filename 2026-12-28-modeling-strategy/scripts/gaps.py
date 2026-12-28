import pickle,json,sys,numpy as np,pandas as pd,datetime as dt
def xe(p,m): p=np.clip(p,1e-6,1-1e-6); return -(m*np.log(p)+(1-m)*np.log(1-p))
rng=np.random.default_rng(17)
def ll(p,y): p=np.clip(p,1e-6,1-1e-6); return -(y*np.log(p)+(1-y)*np.log(1-p))
def boot(d,cl,n=4000):
    u,i=np.unique(cl,return_inverse=True); s=np.bincount(i,d); c=np.bincount(i); k=rng.integers(0,len(u),(n,len(u))); m=s[k].sum(1)/c[k].sum(1); return '%+.4f [%+.4f, %+.4f]'%(d.mean(),*np.quantile(m,[.025,.975]))
def logit(X,y,l2=1.):
    w=np.zeros(X.shape[1]); R=np.eye(len(w))*l2; 
    for _ in range(25): p=1/(1+np.exp(-X@w)); w+=np.linalg.solve((X.T*(p*(1-p)))@X+R,X.T@(y-p)-l2*w)
    return w
def rate(G,col,hl,carry,lam):
    """G sorted; season,t(period),home,away,nh. returns predicted home edge excl. home field, using strictly earlier periods; hf estimated jointly"""
    out=np.full(len(G),np.nan); teams={t:i for i,t in enumerate(sorted(set(G.home)|set(G.away)))}; T=len(teams); prev=np.zeros(T)
    H=G.home.map(teams).values;A=G.away.map(teams).values;nh=G.nh.values;Y=G[col].values;S=G.season.values;W=G.t.values; hf=2.5
    for s in np.unique(S):
        ix=np.where(S==s)[0]; pri=carry*prev
        def solve(m,now):
            if len(m)==0: return pri
            w=.5**((now-W[m])/hl); r=Y[m]-hf*nh[m]-(pri[H[m]]-pri[A[m]]); M=np.eye(T)*lam; b=np.zeros(T)
            np.add.at(M,(H[m],H[m]),w);np.add.at(M,(A[m],A[m]),w);np.add.at(M,(H[m],A[m]),-w);np.add.at(M,(A[m],H[m]),-w);np.add.at(b,H[m],w*r);np.add.at(b,A[m],-w*r)
            return pri+np.linalg.solve(M,b)
        ok=ix[~np.isnan(Y[ix])]
        for t in np.unique(W[ix]):
            r=solve(ok[W[ok]<t],t); q=ix[W[ix]==t]; out[q]=r[H[q]]-r[A[q]]
        prev=solve(ok,W[ix].max()+1); prev=prev-prev[np.unique(np.r_[H[ix],A[ix]])].mean()
    return out
if sys.argv[1]=='nfl':
    al={'OAK':'LV','SD':'LAC','STL':'LA'}; G=pd.read_csv('/tmp/w/games.csv',low_memory=False); G=G[G.season.between(2006,2025)&G.home_score.notna()&G.spread_line.notna()].copy()
    G['h0'],G['a0']=G.home_team,G.away_team; G['home']=G.home_team.replace(al);G['away']=G.away_team.replace(al);G['nh']=(G.location=='Home')*1.;G['t']=G.week;G['m']=G.home_score-G.away_score; G=G.sort_values(['season','t','game_id']).reset_index(drop=True)
    dev=G.season.between(2010,2014).values&(G.game_type=='REG').values
    def fit(col,target):
        best=[]
        for hl in(3,6,12,40):
            for c in(.5,.7,.9):
                for lam in(.3,1,3):
                    e=rate(G,col,hl,c,lam)[dev]; y=target[dev]-2.5*G.nh[dev]; best.append((np.mean((y-e)**2),hl,c,lam))
        return min(best)
    b=fit('spread_line',G.spread_line.values); print('market-taught settings',b); G['mr']=rate(G,'spread_line',*b[1:])
    b=fit('m',G.m.values); print('results-taught settings (control, added after first look)',b); G['rr']=rate(G,'m',*b[1:])
    rows,t=pickle.load(open('/tmp/w/nfl.pkl','rb')); P={(r['season'],r['week'],r['home'],r['away']):r for r in t}
    R={(r['season'],r['week'],r['home'],r['away']):r for r in rows}
    G['r']=[R.get(k) for k in zip(G.season,G.week,G.h0,G.a0)]; D=G[G.r.notna()].reset_index(drop=True); D['y']=[r['home_won'] for r in D.r]; D['mk']=[r['p_market'] for r in D.r]; D['pa']=[(P.get(k) or {}).get('p_model') for k in zip(D.season,D.week,D.h0,D.a0)]; D=D[D.mk.notna()].reset_index(drop=True); D['pa']=D.pa.astype(float)
    F=pd.DataFrame([{k:(np.nan if v is None else float(v)) for k,v in r['features'].items()} for r in D.r]); gaps=['off','deff','to','margin','prior','rest']
    base=np.c_[D.nh,(F[gaps]-F[gaps].mean())/F[gaps].std(),F.qb,F.off.isna(),F.margin.isna()].astype(float); base=np.nan_to_num(base)
    X={'B market-taught + home':np.c_[D.nh,D.mr/6],'B2 + QB flag':np.c_[D.nh,D.mr/6,F.qb],'C our inputs + market-taught':np.c_[base,D.mr/6]}
    X['ctl results-taught + QB flag']=np.c_[D.nh,D.rr/6,F.qb]; X['ctl our inputs + results-taught']=np.c_[base,D.rr/6]
    for k,x in X.items():
        p=np.full(len(D),np.nan)
        for s in range(2015,2026): tr=D.season<s; te=D.season==s; p[te]=1/(1+np.exp(-x[te]@logit(x[tr],D.y[tr].values)))
        D[k]=p
    T=D[D.pa.notna()].copy(); cl=T.season*100+T.week; y=T.y.values
    for k in['pa',*X,'mk']:
        q=T[k].values; print('%-30s acc %.4f ll %.4f | vs ours %s | vs close %s'%(k,((q>.5)==y).mean(),ll(q,y).mean(),boot(ll(q,y)-ll(T.pa.values,y),cl),boot(ll(q,y)-ll(T.mk.values,y),cl)))
    print('n',len(T),'market expected accuracy if calibrated',np.maximum(T.mk,1-T.mk).mean())
    for a,z in((1,4),(5,9),(10,18)):
        m=T.week.between(a,z); print('weeks',a,z,m.sum(),*['%s %.4f'%(k[:12],ll(T[k][m].values,T.y[m].values).mean()-ll(T.mk[m].values,T.y[m].values).mean()) for k in['pa',*X]])
    d=ll(T.pa.values,y)-ll(T.mk.values,y); q=(F.qb[T.index]!=0).values; print('gap ours-close, QB-out',boot(d[q],cl.values[q]),'share of games',q.mean(),'share of gap',d[q].sum()/d.sum(),'| other',boot(d[~q],cl.values[~q]))
    for a,z in((1,4),(5,9),(10,18)): m=T.week.between(a,z).values; print('ours-close weeks',a,z,boot(d[m],cl.values[m]))
    print('C minus ctl',boot(ll(T['C our inputs + market-taught'].values,y)-ll(T['ctl our inputs + results-taught'].values,y),cl))
    mk=T.mk.values
    for k in X: print('MARKET-SCORED %-32s vs ours results %s | market %s'%(k,boot(ll(T[k].values,y)-ll(T.pa.values,y),cl),boot(xe(T[k].values,mk)-xe(T.pa.values,mk),cl)))
    kl=xe(T.pa.values,mk)-xe(mk,mk); print('gap market-scored all',boot(kl,cl),'QB-out',boot(kl[q],cl.values[q]),'share',kl[q].sum()/kl.sum())
    for a,z in((1,4),(5,9),(10,18)): m=T.week.between(a,z).values; print('  weeks',a,z,boot(kl[m],cl.values[m]))
    q=F.qb[T.index]!=0; print('QB-out games',q.sum(),*['%s %.4f'%(k[:2],(ll(T[k][q].values,T.y[q].values)-ll(T.mk[q].values,T.y[q].values)).mean()) for k in['pa',*X]])
else:
    C=pd.concat([pd.read_csv('/tmp/w/cfb_%d.csv'%s,low_memory=False) for s in range(2015,2027)]); C=C[C.home_points.notna()&C.away_points.notna()&((C.home_division=='fbs')|(C.away_division=='fbs'))].drop_duplicates('game_id').reset_index(drop=True)
    e=pd.to_datetime(C.start_date,utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None).dt.normalize(); C['day']=e; C=C[C.day<'2026-12-22'].copy()
    C['nh']=1.-(C.neutral_site.astype(str).str.upper()=='TRUE'); C['m']=(C.home_points-C.away_points).clip(-35,35); C['fbs']=(C.home_division=='fbs')&(C.away_division=='fbs')
    C['home']=np.where(C.home_division=='fbs',C.home_team,'FCS');C['away']=np.where(C.away_division=='fbs',C.away_team,'FCS'); C['t']=((C.day-pd.to_datetime(C.season.astype(str)+'-08-01')).dt.days+4)//7
    G=C.sort_values(['season','t','game_id']).reset_index(drop=True)
    imp=lambda o:np.where(o>0,100/(o+100.),-o/(-o+100.))
    M={};pref=['DraftKings','ESPN BET','consensus','Caesars Sportsbook (New Jersey)','FanDuel']
    for l in open('/tmp/w/close.jsonl'):
        f=json.loads(l)['fact']
        if f['sport']!='cfb' : continue
        b=sorted([x for x in f['books'] if x['home_close'] and x['away_close']],key=lambda x:pref.index(x['provider']) if x['provider'] in pref else 9)
        ps=[]
        for x in b:
            h,a=(100/(o+100) if o>0 else -o/(-o+100) for o in(x['home_close'],x['away_close']))
            if 1<h+a<1.2: ps.append(h/(h+a))
        if ps: M[int(f['id'])]=ps[0]
    G['mk']=G.game_id.map(M); G['bowl']=G.season_type=='postseason'
    print('priced',G[G.fbs].groupby('season').mk.apply(lambda s:(s.notna().sum(),len(s))).to_dict())
    dev=(G.season.between(2016,2018)&G.fbs).values; y=G.m-2.5*G.nh; best=[]
    for hl in(6,12,40):
        for c in(.5,.7,.85):
            for lam in(.5,1,2,4): best.append((np.mean((y[dev]-rate(G,'m',hl,c,lam)[dev])**2),hl,c,lam))
    b=min(best); print('settings',b); G['r']=rate(G,'m',*b[1:]); D=G[G.fbs&G.season.ge(2016)].reset_index(drop=True); D['y']=(D.m>0)*1.; x=np.c_[D.nh,D.r/14]; p=np.full(len(D),np.nan)
    for s in range(2023,2027): tr=D.season<s; te=D.season==s; p[te]=1/(1+np.exp(-x[te]@logit(x[tr],D.y[tr].values)))
    D['p']=p; T=D[D.mk.notna()&D.p.notna()]; cl=(T.season*100+T.t).values
    # weeks by cfb 'week' in regular season
    def show(n,m):
        z=T[m]; yy=z.y.values; print('   market-scored gap',boot(xe(z.p.values,z.mk.values)-xe(z.mk.values,z.mk.values),cl[m.values]),end='  '); print('%-12s n %4d acc ours %.3f close %.3f | ll ours %.4f close %.4f gap %s'%(n,len(z),((z.p>.5)==yy).mean(),((z.mk>.5)==yy).mean(),ll(z.p.values,yy).mean(),ll(z.mk.values,yy).mean(),boot(ll(z.p.values,yy)-ll(z.mk.values,yy),cl[m.values])))
    show('all',T.y>-1); r=~T.bowl; show('weeks 1-4',r&(T.week<=4)); show('weeks 5-9',r&T.week.between(5,9)); show('weeks 10+',r&(T.week>=10)); show('bowls/CFP',T.bowl)
    for s in range(2023,2027): show('%d wk1-4'%s,r&(T.week<=4)&(T.season==s)); show('%d later'%s,r&(T.week>4)&(T.season==s))
    E={}
    import csv,subprocess
    for q in csv.DictReader(subprocess.run(['git','-C','/home/user/sports-pulse','show','5b61cd9b48a8c048e99bf44101e25fe5e57d38ad:experiment/research/expected_cfb.csv'],capture_output=True,text=True).stdout.splitlines()): E[int(q['id'])]=float(q['cfb_ensemble'])
    T=T.assign(p=T.game_id.map(E)); T=T[T.p.notna()]; cl=(T.season*100+T.t).values; r=~T.bowl; print('richer ensemble as filed, 2026 only'); show('all',T.y>-1); show('weeks 1-4',r&(T.week<=4)); show('later',r&(T.week>4))
