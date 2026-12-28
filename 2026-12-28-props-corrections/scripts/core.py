"""Corrected props analysis. Opening selection reads opening fields only; projections read earlier dates only.
Reads raw rows for the two examined seasons and nothing else: NBA 2023-24 (ESPN's 2024) and 2024-25 (2025)."""
import json,gzip,numpy as np,pandas as pd
from scipy.stats import nbinom
MK={'Total Rebounds':'rebounds','Total Assists':'assists','Total 3-Point Field Goals':'three_point_field_goals_made'}; K=list(MK.values())
EXAMINED=(2024,2025); HOLD=(.02,.12); NOVIG=(.35,.65); TH=(0,.02,.04); SETTINGS=(4,25,50); MIN_GAMES=5; TYPICAL=dict(rebounds=2.6,assists=2.1,three_point_field_goals_made=1.4); FAR,SHARE,LEAST=2.,.10,3
ex=lambda z:1/(1+np.exp(-z)); lo=lambda p:np.log(p/(1-p)); KEY=['season','game','book','ath','mk']
def raw(y):
    assert y in EXAMINED,'ungraded season'
    return json.load(gzip.open(f'/tmp/d/raw/nba_{y}.json.gz'))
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
def box(ys=(2023,)+EXAMINED):
    assert max(ys)<=2025
    b=pd.concat([pd.read_parquet(f'/tmp/d/pb{y}.parquet') for y in ys]); b=b[b.season_type==2].copy()
    for c in ['minutes']+K: b[c]=pd.to_numeric(b[c],errors='coerce')
    b['game']=b.game_id.astype(str); b['ath']=b.athlete_id.astype(int).astype(str); b['date']=pd.to_datetime(b.game_date); b=b[b.minutes>0]
    n=b.groupby('game').ath.size(); return b[b.game.isin(n[n>=14].index)].drop_duplicates(['game','ath'])[['season','game','ath','date','minutes']+K].reset_index(drop=True)
def ew(st,v,hl):
    a=.5**(1/hl); o=np.zeros(len(v)); s=0.
    for i in range(len(v)):
        if st[i]: s=0.
        o[i]=s; s=a*s+v[i]
    return o
def project(b,S=SETTINGS):
    """each row from games on EARLIER DATES. The league rate is the last 365 days before that date; none yet = no projection."""
    hm,hr,k=S; b=b.sort_values(['ath','date','game']).reset_index(drop=True); st=(b.ath!=b.ath.shift()).values; m=b.minutes.values.astype(float); one=np.ones(len(b))
    d=b.groupby('date')[K+['minutes']].sum().asfreq('D',fill_value=0.); r=d.rolling(365,min_periods=1).sum().shift(1); b['n']=b.groupby('ath').cumcount(); b['ns']=b.groupby(['ath','season']).cumcount(); b['prev']=(b.date-b.groupby('ath').date.shift()).dt.days
    b['em']=ew(st,m,hm)/np.maximum(ew(st,one,hm),1e-9); w=ew(st,m,hr)
    for c in K: lg=(r[c]/r.minutes.where(r.minutes>0)).reindex(b.date).values; b['P_'+c]=b.em*(ew(st,b[c].values.astype(float),hr)+k*lg)/(w+k)
    return b
def join(sel,b):
    m=sel.merge(b[['game','ath','date','n','ns','prev','minutes','em']+K+['P_'+c for c in K]],on=['game','ath']); j=[K.index(x) for x in m.mk]; i=np.arange(len(m)); m['act']=m[K].to_numpy()[i,j]; m['proj']=m[['P_'+c for c in K]].to_numpy()[i,j]
    return m[(m.n>=MIN_GAMES)&m.proj.notna()].drop(columns=K+['P_'+c for c in K])
def broken(m):
    """a book's market on one night is dropped whole when over 10% of its lines (3 or more) sit over 2 typical misses from the projection.
    Found in 2023-24: on 2023-10-24/25 (DraftKings) and 2024-02-27/28 (MGM) the feed's opening 'rebounds' and 'assists' are other markets' lines.
    Reads the listed line and the projection, never a later price or a result."""
    far=((m.proj-m.L).abs()>FAR*m.mk.map(TYPICAL)); g=far.groupby([m.season,m.book,m.date,m.mk]); return (g.transform('sum')>=LEAST)&(g.transform('mean')>SHARE)
def eligible(sel,b,openers=False,clean=True):
    m=join(sel,b); m=m[m.ok&((m.ns>=1)|openers)]; return m[~broken(m)] if clean else m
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
def fit(tr,x=True):
    """per market, on the training season only, error scale included. A push is left out of the fit."""
    F={}
    for c in K: t=tr[(tr.mk==c)&(tr.act!=tr.L)]; sd=(t.act-t.L).std(); F[c]=(logit(Z(t,sd,x),(t.act>t.L).astype(float).values),sd)
    return F
def bet(te,F,x=True):
    """side and expected return from the listed pair, the projection and the fit. Results are not read here."""
    p=np.full(len(te),np.nan)
    for c in K: k=(te.mk==c).values; p[k]=ex(Z(te[k],F[c][1],x)@F[c][0])
    eo,eu=p*te.po.values-1,(1-p)*te.pu.values-1; o=eo>eu; return te.assign(p=p,over=o,ev=np.maximum(eo,eu),odds=np.where(o,te.po,te.pu))
def grade(t): return np.where(t.act==t.L,0.,np.where((t.act>t.L)==t.over,t.odds-1,-1.))
def sf(L,mu,a):
    """chance of over with a push left out, negative binomial with variance mu + a mu^2"""
    n=1/a; q=n/(n+mu); up=nbinom.sf(np.floor(L),n,q); push=np.where(L==np.floor(L),nbinom.pmf(np.floor(L),n,q),0); return up/np.maximum(1-push,1e-9)
def shift(q1,L1,L0,a):
    """the latest price's chance at another line: find the average that explains it, then read off the other line"""
    a_,b_=np.full(len(q1),.01),np.full(len(q1),40.)
    for _ in range(45): m=(a_+b_)/2; hi=sf(L1,m,a)>q1; b_=np.where(hi,m,b_); a_=np.where(hi,a_,m)
    return sf(L0,(a_+b_)/2,a)
