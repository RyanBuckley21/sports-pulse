"""The frozen method. Same rules as revision 2; new: an independent schedule, box-score checks, and prior-night participation kept apart from
projection history. Nothing here is fitted: the weights come from proposed_fit.json."""
import json,gzip,numpy as np,pandas as pd
from scipy.stats import nbinom
MK={'Total Rebounds':'rebounds','Total Assists':'assists','Total 3-Point Field Goals':'three_point_field_goals_made'}; K=list(MK.values())
HOLD=(.02,.12); NOVIG=(.35,.65); TH=(0,.02,.04); SETTINGS=(4,25,50); MIN_GAMES=5; MINUTES_OFF=5; TYPICAL=dict(rebounds=2.6,assists=2.1,three_point_field_goals_made=1.4); FAR,SHARE,LEAST=2.,.10,3
ex=lambda z:1/(1+np.exp(-z)); lo=lambda p:np.log(p/(1-p)); KEY=['season','game','book','ath','mk']
def rows(R,y,which):
    """one row a side from ONE block of the feed: which='open' never touches 'current', 'odds' or 'lastUpdated'"""
    out=[]
    for g,bk in R.items():
        for b,its in bk.items():
            for i in its:
                if i['type'] not in MK: continue
                o=i.get(which) or {}; L=(o.get('target') or {}).get('value')
                for s in('over','under'):
                    d=(o.get(s) or {}).get('decimal')
                    if d is not None and L is not None and d>1: out.append((y,g,b,i['athlete'],MK[i['type']],s,float(L),float(d)))
    return pd.DataFrame(out,columns=KEY+['side','L','d']).drop_duplicates()
def select(R,y,which):
    """main pair. Opening: exactly one distinct pair or the player-market is dropped, so there is no choice to make.
    Latest: the pair closest to even (ESPN repeats a row for each line it moved through)."""
    r=rows(R,y,which); o,u=[r[r.side==s].drop(columns='side') for s in('over','under')]; m=o.merge(u,on=KEY+['L'],suffixes=('o','u')).rename(columns={'do':'po','du':'pu'})
    n=m.groupby(KEY).L.transform('size'); m['pairs']=n
    if which=='open': m=m[n==1].copy()
    else: m['gap']=(1/m.po-1/m.pu).abs(); m=m.sort_values(['gap','L','po']).drop_duplicates(KEY).drop(columns='gap')
    a,b=1/m.po,1/m.pu; m['hold']=a+b-1; m['q']=a/(a+b); m['ok']=m.hold.between(*HOLD)&m.q.between(*NOVIG); return m.sort_values(KEY).reset_index(drop=True)
def schedule(rowsets):
    """rowsets: one season's rows from schedule.py each. Only finished regular-season games between two NBA clubs; must be whole."""
    out=[]
    for y,R in rowsets.items():
        s=pd.DataFrame(R); assert not s.game.duplicated().any(),f'{y}: a game is listed twice'; s=s[(s.kind==2)&s['std']&s.done&s.home.between(1,30)&s.away.between(1,30)&s.date.between(f'{y-1}-10-01',f'{y}-04-30')].copy()
        n=pd.concat([s.home,s.away]).value_counts(); assert len(s)==1230 and len(n)==30 and (n==82).all(),f'{y}: schedule not whole: {len(s)} games, {sorted(set(n))} a club'
        assert s[['hs','as_']].notna().all().all(),f'{y}: a finished game has no score'; s['season']=y; out.append(s)
    s=pd.concat(out); s['date']=pd.to_datetime(s.date); return s[['season','game','date','home','away','hs','as_']].reset_index(drop=True)
def box(b,sched):
    """box-score rows for games on the schedule, on the schedule's day, with 'valid' for the whole game and 'why' when it is not"""
    b=b.copy(); b['game']=b.game_id.astype(str); b['ath']=b.athlete_id.astype(int).astype(str); b['club']=b.team_id.astype(int); b['bday']=pd.to_datetime(b.game_date).dt.normalize()
    for c in ['minutes','points']+K: b[c]=pd.to_numeric(b[c],errors='coerce'); b.loc[b[c]<0,c]=np.nan
    b=b[['game','ath','club','bday','minutes','points','did_not_play']+K].merge(sched,on='game'); b['unknown']=b.did_not_play.isna(); b['dnp']=b.did_not_play.astype('boolean').fillna(True).astype(bool); why={}
    for g,x in b.groupby('game'):
        w=[]; h,a=x.home.iloc[0],x.away.iloc[0]
        if x.ath.duplicated().any(): w.append('a player listed twice')
        if (x.bday!=x.date).any(): w.append('another day')
        if set(x.club)!={h,a}: w.append('clubs differ')
        if x.unknown.any(): w.append('played or not is unknown')
        extra={}
        for t,sc in((h,x['hs'].iloc[0]),(a,x['as_'].iloc[0])):
            p=x[(x.club==t)&~x.dnp]
            if p.points.isna().any() or p.points.sum()!=sc: w.append('points do not add up to the score')
            if p.minutes.notna().all():
                e=p.minutes.sum()-240; extra[t]=max(0,round(e/25)); e-=25*extra[t]
                if abs(e)>MINUTES_OFF: w.append('minutes do not add up')
        if len(set(extra.values()))>1: w.append('overtimes differ between the clubs')
        if w: why[g]=', '.join(sorted(set(w)))
    for g in set(sched.game)-set(b.game): why[g]='no box score'
    two=b.drop_duplicates(['game','ath']); two=two[two.duplicated(['ath','date'],keep=False)]
    for g in two.game: why[g]=', '.join(filter(None,[why.get(g),'a player in two games on one day']))
    b['valid']=~b.game.isin(why); return b,why
def history(b):
    """for PROJECTIONS: valid box, minutes above zero, every statistic there"""
    return b[b.valid&(~b.dnp)&(b.minutes>0)&b[K].notna().all(axis=1)]
def night_before(m,b,sched,why):
    """for TEST E: took part the night before, whatever his minutes or statistics say. 'unknown' when HIS club (from tonight's box score)
    played the night before in a game whose box score is not valid, or he is listed in such a game. The other club's box score does not
    matter. With no club for him tonight, either club counts. E leaves out 'yes' and 'unknown'."""
    y=set(zip(b.ath[~b.dnp],b.date[~b.dnp])); q=sched[sched.game.isin(why)]; u=set(zip(q.home,q.date))|set(zip(q.away,q.date)); w=b[~b.valid]; w=set(zip(w.ath,w.date)); d=pd.Timedelta(days=1)
    own=b[b.valid].set_index(['game','ath']).club.to_dict(); z=m[['game','ath','date']].merge(sched[['game','home','away']],on='game',how='left',validate='many_to_one'); out=[]
    for g,a,t,h,v in zip(z.game,z.ath,z.date,z.home,z.away): c=[own[g,a]] if (g,a) in own else [h,v]; out.append('yes' if (a,t-d) in y else 'unknown' if (a,t-d) in w or any((k,t-d) in u for k in c) else 'no')
    return np.array(out)
def project(b,Q,S=SETTINGS):
    """for each (ath, date, season) in Q: the projection from games on STRICTLY EARLIER dates, whether or not he goes on to play"""
    hm,hr,k=S; h=history(b).sort_values(['ath','date','game']).reset_index(drop=True); Q=Q[['ath','date','season']].drop_duplicates().reset_index(drop=True)
    d=h.groupby('date')[K+['minutes']].sum(); d=d.reindex(pd.date_range(min(h.date.min(),Q.date.min()),max(h.date.max(),Q.date.max())),fill_value=0.); r=d.rolling(365,min_periods=1).sum().shift(1); lg={c:(r[c]/r.minutes.where(r.minutes>0)).reindex(Q.date).values for c in K}
    X=h[['minutes']+K].values.astype(float); am,ar=.5**(1/hm),.5**(1/hr); st=np.zeros((len(h)+1,3+len(K))); at={}; ids=h.ath.values
    for i in range(len(h)):   # state AFTER game i sits in row i+1
        p=st[i] if i and ids[i]==ids[i-1] else 0*st[0]; st[i+1]=np.r_[am*p[0]+X[i,0],am*p[1]+1,ar*p[2]+X[i,0],ar*p[3:]+X[i,1:]]
    G={a:(ix[0],h.date.values[ix],h.season.values[ix]) for a,ix in h.groupby('ath',sort=False).indices.items()}
    n,ns,pv,row=[np.zeros(len(Q),int) for _ in range(4)]
    for i,(a,dt,se) in enumerate(zip(Q.ath.values,Q.date.values,Q.season.values)):
        if a not in G: continue
        f,ds,ss=G[a]; c=int(np.searchsorted(ds,dt,'left')); n[i]=c; ns[i]=int((ss[:c]==se).sum()); pv[i]=int((dt-ds[c-1])/np.timedelta64(1,'D')) if c else 0; row[i]=f+c if c else 0
    s=st[row]; Q['n'],Q['ns'],Q['prev']=n,ns,pv; Q['em']=np.where(n>0,s[:,0]/np.maximum(s[:,1],1e-9),np.nan)
    for j,c in enumerate(K): Q['P_'+c]=Q.em*(s[:,3+j]+k*lg[c])/(s[:,2]+k)
    return Q
def universe(sel,b,sched):
    """opening pairs with their game's date and projection. Reads no participation, minutes or result of that date or later."""
    m=sel.merge(sched[['game','date']],on='game',validate='many_to_one'); m=m.merge(project(b,m),on=['ath','date','season']); m['proj']=m[['P_'+c for c in K]].to_numpy()[np.arange(len(m)),[K.index(x) for x in m.mk]]
    return m[(m.n>=MIN_GAMES)&m.proj.notna()].drop(columns=['P_'+c for c in K])
def broken(m):
    """a book's market on one night is dropped whole when over 10% of its lines (3 or more) sit over 2 typical misses from the projection.
    Found in 2023-24: on 2023-10-24/25 (DraftKings) and 2024-02-27/28 (MGM) the feed's opening 'rebounds' and 'assists' are other markets' lines.
    Reads the listed line and the projection, never a later price or a result."""
    far=((m.proj-m.L).abs()>FAR*m.mk.map(TYPICAL)); g=far.groupby([m.season,m.book,m.date,m.mk]); return (g.transform('sum')>=LEAST)&(g.transform('mean')>SHARE)
def eligible(sel,b,sched,clean=True):
    """fixed before anybody knows who played: pair, price, history, then broken nights"""
    m=universe(sel,b,sched); m=m[m.ok&(m.ns>=1)]; return m[~broken(m)] if clean else m
def presence(b):
    """all the check may know about a chosen bet's game: listed, sat out, and whether each statistic EXISTS. No statistic is in it."""
    v=b[b.valid]; return pd.DataFrame(dict(game=v.game,ath=v.ath,dnp=v.dnp,**{'has_'+c:v[c].notna() for c in K}))
def status(m,here):
    """one row in, one row out. No valid box = unresolved for everybody. In a valid box: listed out or not listed = void;
    took part with the statistic missing = unresolved. Takes presence(), so it cannot see a statistic."""
    assert not set(K+['act'])&set(here.columns),'a statistic reached the status step'; assert not m.duplicated(KEY).any(),'a bet is listed twice'; x=m.merge(here,on=['game','ath'],how='left',indicator='_in',validate='many_to_one'); assert len(x)==len(m),'rows changed in the join'
    H=['has_'+c for c in K]; has=x[H].astype('boolean').fillna(False).to_numpy(dtype=bool)[np.arange(len(x)),[K.index(c) for c in x.mk]]; ok=x.game.isin(here.game); inn=x._in=='both'; dnp=x.dnp.astype('boolean').fillna(True).astype(bool)
    x['status']=np.where(~ok,'unresolved',np.where(~inn,'void: not listed',np.where(dnp,'void: listed out',np.where(has,'played','unresolved')))); return x.drop(columns=H+['_in','dnp'])
def results(x,b):
    """THE step that opens results: the statistic of every bet whose status is 'played', and of no other"""
    y=x.merge(b[b.valid][['game','ath']+K],on=['game','ath'],how='left',validate='many_to_one'); assert len(y)==len(x),'rows changed in the join'; a=y[K].to_numpy(dtype=float)[np.arange(len(y)),[K.index(c) for c in y.mk]]; y['act']=np.where(y.status=='played',a,np.nan); assert y.act[y.status=='played'].notna().all(),'a played bet has no result'; return y.drop(columns=K)
def settle(m,b): return results(status(m,presence(b)),b)
played=lambda m:m[m.status=='played']
def logit(Z,y):
    b=np.zeros(Z.shape[1])
    for _ in range(25): p=ex(Z@b); b+=np.linalg.solve((Z.T*(p*(1-p)))@Z,Z.T@(y-p))
    return b
def meat(g,*cl):
    """two-way: night (which holds the game) plus player, minus both"""
    f=lambda k:(lambda s:s.T@s)(pd.DataFrame(g).groupby(np.asarray(k)).sum().values)
    a,b=[pd.factorize(c)[0] for c in cl]; return f(a)+f(b)-f(a*10**6+b)
def weight(Z,y,date,ath):
    b=logit(Z,y); p=ex(Z@b); H=np.linalg.inv((Z.T*(p*(1-p)))@Z); V=H@meat(Z*(y-p)[:,None],date,ath)@H; return b,np.sqrt(np.diag(V))
def mean(r,date,ath):
    r=np.asarray(r,float); n=len(r)
    if n<50: return dict(n=n,m=np.nan,se=np.nan)
    e=(r-r.mean())[:,None]; return dict(n=n,m=r.mean(),se=max(meat(e,date,ath)[0,0],(e**2).sum())**.5/n)
sh=lambda o:f"{100*o['m']:+.1f}% [{100*(o['m']-1.96*o['se']):+.1f}, {100*(o['m']+1.96*o['se']):+.1f}] n {o['n']}" if o['n']>=50 else f"n {o['n']}"
Z=lambda g,sd,x=True:np.c_[(np.ones(len(g)),lo(g.q.values))+(((g.proj-g.L).values/sd,) if x else ())]
def bet(te,F,x=True):
    """side and expected return from the listed pair, the projection and the fit. Results are not read here."""
    p=np.full(len(te),np.nan)
    for c in K: k=(te.mk==c).values; p[k]=ex(Z(te[k],F[c][1],x)@F[c][0])
    eo,eu=p*te.po.values-1,(1-p)*te.pu.values-1; o=eo>eu; return te.assign(p=p,over=o,ev=np.maximum(eo,eu),odds=np.where(o,te.po,te.pu))
def grade(t):
    """no result without a statistic: a missing one stops the run, it is never a win or a loss"""
    assert t.act.notna().all(),'missing result reached grading'
    return np.where(t.act==t.L,0.,np.where((t.act>t.L)==t.over,t.odds-1,-1.))
def sf(L,mu,a):
    """chance of over with a push left out, negative binomial with variance mu + a mu^2"""
    n=1/a; q=n/(n+mu); up=nbinom.sf(np.floor(L),n,q); push=np.where(L==np.floor(L),nbinom.pmf(np.floor(L),n,q),0); return up/np.maximum(1-push,1e-9)
def shift(q1,L1,L0,a):
    """the latest price's chance at another line: find the average that explains it, then read off the other line"""
    a_,b_=np.full(len(q1),.01),np.full(len(q1),40.)
    for _ in range(45): m=(a_+b_)/2; hi=sf(L1,m,a)>q1; b_=np.where(hi,m,b_); a_=np.where(hi,a_,m)
    return sf(L0,(a_+b_)/2,a)

def side_rows(t):
    """every eligible player-market twice, once a side, with its result; 'chosen' marks the bet"""
    y=np.sign(t.act-t.L).values; f=lambda o,p:pd.DataFrame(dict(date=t.date.values,ath=t.ath.values,s=t.mk.values+('/over' if o else '/under'),r=np.where(y==0,0.,np.where((y>0)==o,p-1,-1.)),chosen=(t.over.values==o)&t.bet.values))
    return pd.concat([f(True,t.po.values),f(False,t.pu.values)],ignore_index=True)
def versus(t,B=0,seed=20261228):
    """Test B: chosen bets minus every eligible bet on the same side of the same market, weighted as the chosen ones are.
    The baseline's own error is in the range: each average is estimated, clustered with the bets, and in a resample recomputed."""
    x=side_rows(t); c=x.chosen.values; n=c.sum(); g=x.groupby('s').r; mu=x.s.map(g.mean()).values; N=x.s.map(g.size()).values; w=x.s.map(x[c].groupby('s').size()/n).fillna(0).values; D=(x.r.values-mu)[c].mean()
    inf=c*(x.r.values-mu-D)/n-w*(x.r.values-mu)/N; fixed=(c*(x.r.values-mu-D)/n)[:,None]; o=dict(n=int(n),m=D,se=meat(inf[:,None],x.date,x.ath)[0,0]**.5,se_fixed=meat(fixed,x.date,x.ath)[0,0]**.5)
    if B: o.update(boot(lambda W,k:(lambda a,b,e,f:np.where(b>0,a-b*e/np.maximum(f,1e-9),0).sum(1)/b.sum(1))(*[W@pd.crosstab(k,x.s,values=v,aggfunc='sum').fillna(0).values for v in(x.r*c,c.astype(float),x.r,np.ones(len(x)))]),x.date,x.ath,B,seed))
    return o
def boot(stat,date,ath,B,seed):
    """whole nights, then whole players: draw as many as there are, with replacement; percentile range"""
    rg=np.random.default_rng(seed); o={}
    for nm,k in(('night',date),('player',ath)):
        k=pd.factorize(np.asarray(k),sort=True)[0]; m=k.max()+1; v=np.concatenate([stat(rg.multinomial(m,np.full(m,1/m),size=min(1000,B-i)).astype(float),k) for i in range(0,B,1000)]); o[nm]=np.quantile(v,[.025,.975])
    return o
def ret(r,date,ath,B=0,seed=20261228):
    o=mean(r,date,ath)
    if B: r=np.asarray(r,float); o.update(boot(lambda W,k:(W@np.bincount(k,r))/(W@np.bincount(k)),date,ath,B,seed))
    return o
def widest(o):
    a=[o['m']-1.96*o['se']]+[o[k][0] for k in('night','player') if k in o]; b=[o['m']+1.96*o['se']]+[o[k][1] for k in('night','player') if k in o]; return min(a),max(b)
shw=lambda o:(lambda l,h:f"{100*o['m']:+.1f}% [{100*l:+.1f}, {100*h:+.1f}] n {o['n']}")(*widest(o))
