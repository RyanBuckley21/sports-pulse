import json,numpy as np,pandas as pd,warnings; warnings.filterwarnings('ignore')
from sklearn.linear_model import LogisticRegression
S='work/data/'; rng=np.random.default_rng(17)
old=json.load(open(S+'nba_old.json')); fx=json.load(open('./tools/verify/nba_seasons_2024_2026.json')); cur=json.load(open(S+'nba_2027.json'))
R=[(int(y),g['slate_date'],g['away'],g['home'],g['away_score'],g['home_score'],int(g['neutral_site']),g['id']) for y,v in old.items() for g in v]
for y in('2024','2025','2026'): R+=[(int(y),*r,f'{y}-{i}') for i,r in enumerate(fx[y])]
R+=[(2027,g['slate_date'],g['away'],g['home'],g['away_score'],g['home_score'],int(g['neutral_site']),g['id']) for g in cur]
G=pd.DataFrame(R,columns='season date away home as_ hs neutral id'.split()).sort_values(['season','date','id']).reset_index(drop=True)
G=G[~G.home.isin(['USA','WORLD'])].reset_index(drop=True)
G.loc[(G.season==2020)&(G.date>'2020-07-01'),'neutral']=1
G['m']=G.hs-G.as_; G['dt']=pd.to_datetime(G.date)
pr={}; rows=[]; elo={}
for s,g in G.groupby('season'):
    H={}; 
    for t in list(elo): elo[t]=elo[t]*.75+1505*.25
    for d,day in g.groupby('date'):
        new=[]
        for r in day.itertuples():
            e=dict(i=r.Index)
            for sd,t in(('h',r.home),('a',r.away)):
                h=H.get(t,[]); ms=[x[1] for x in h]
                e.update({sd+'n':len(h),sd+'mar':np.mean(ms) if h else np.nan,sd+'r10':np.mean(ms[-10:]) if len(h)>=10 else np.nan,sd+'pri':pr.get((s-1,t),np.nan),
                    sd+'rest':(r.dt-h[-1][0]).days if h else 9, sd+'sos':np.mean([x[2] for x in h]) if h else 0.,sd+'n7':sum((r.dt-x[0]).days<=6 for x in h),sd+'wp':np.mean([x>0 for x in ms]) if h else np.nan,sd+'trav':(h[-1][3]!=('H' if sd=='h' else 'A')) if h else False})
            E=lambda t:elo.setdefault(t,1505.)
            e['elo']=E(r.home)-E(r.away); new.append((r,e)); rows.append(e)
        for r,e in new:
            dl=e['elo']+(0 if r.neutral else 80); p=1/(1+10**(-dl/400)); w=r.m>0
            k=20*((abs(r.m)+3)**.8)/(7.5+.006*(dl if w else -dl)); elo[r.home]+=k*(w-p); elo[r.away]-=k*(w-p)
            # opponent strength as shrunk prior margin at the time
            q=lambda t:(sum(x[1] for x in H.get(t,[]))+10*.6*(0 if pr.get((s-1,t)) is None else pr[(s-1,t)]))/(len(H.get(t,[]))+10)
            qa,qh=q(r.away),q(r.home); hf=0 if r.neutral else 2
            H.setdefault(r.home,[]).append((r.dt,r.m,qa-hf,'H')); H.setdefault(r.away,[]).append((r.dt,-r.m,qh+hf,'A'))
    for t,h in H.items(): pr[(s,t)]=np.mean([x[1] for x in h])
X=G.join(pd.DataFrame(rows).set_index('i')); X=X[X.season>=2014].copy(); X['y']=(X.m>0).astype(float); X['nh']=1.-X.neutral
warm=(X.hn>=5)&(X.an>=5)
gap=np.where(warm,(X.hmar+2.502*X.nh-X.amar)/8.5151,(X.hpri+2.784*X.nh-X.apri)/7.8801); X['L']=np.tanh(gap); X['raw']=gap; X['sc']=np.floor(100*np.abs(X.L)+.5); X['warm']=warm
def shr(k,b,adj=False):
    v=lambda s:(X[s+'n']*(X[s+'mar'].fillna(0)+(X[s+'sos'] if adj else 0))+k*b*X[s+'pri'].fillna(0))/(X[s+'n']+k); return v('h')-v('a')
X['b2b']=(X.arest==1).astype(float)-(X.hrest==1).astype(float); X['dn7']=X.an7-X.hn7
for k in(5,10,15,20): X[f's{k}']=shr(k,.7)
X['s15a']=shr(15,.7,True); X['rawmar']=(X.hmar-X.amar).fillna(0); X['dprior']=(X.hpri-X.apri).fillna(0); X['mix_early']=np.where(X[['hn','an']].min(axis=1)<20,X.rawmar,0)
X['r10d']=(X.hr10-X.ar10).fillna(X.rawmar)
M={'prod score (L, refit slope)':['L'],'prod gap (no tanh) + home':['raw'],'shrunk k=5 +home':['s5','nh'],'shrunk k=10 +home':['s10','nh'],'shrunk k=15 +home':['s15','nh'],'shrunk k=20 +home':['s20','nh'],
 'shrunk15 opp-adj +home':['s15a','nh'],'... + back-to-back':['s15a','nh','b2b'],'... + b2b + last10':['s15a','nh','b2b','r10d'],'... + b2b + games in 7d':['s15a','nh','b2b','dn7'],'Elo (538) refit':['elo','nh'],'Elo + b2b':['elo','nh','b2b'],'home rate':['nh']}
ll=lambda p,y:-(y*np.log(p)+(1-y)*np.log(1-p)); P={}
for nm,c in M.items():
    p=pd.Series(np.nan,X.index)
    for s in range(2017,2028):
        tr,te=X[(X.season<s)&(X.season>=s-6)],X[X.season==s]; sd=tr[c].std(); m=LogisticRegression(C=1e4,fit_intercept=False).fit(tr[c]/sd,tr.y); p[te.index]=m.predict_proba(te[c]/sd)[:,1]
        if s==2027: M[nm]=(c,dict(zip(c,np.round(m.coef_[0]/sd.values,4))))
    P[nm]=p
T=X.season>=2017; y=X.y[T].values; dk=pd.factorize(X.date[T])[0]; n=dk.max()+1; cnt=np.bincount(dk,minlength=n); idx=rng.integers(0,n,(2000,n))
def ci(d): s=np.bincount(dk,weights=d,minlength=n); b=s[idx].sum(1)/cnt[idx].sum(1); return d.mean(),*np.percentile(b,[2.5,97.5])
b=ll(P['prod score (L, refit slope)'][T].values,y); print('NBA walk-forward 2016-17..2026-27, games',T.sum())
for k,p in P.items():
    q=p[T].values; d=ci(ll(q,y)-b); f27=(X.season[T]==2027).values; print(f'{k:30s} acc {((q>.5)==(y==1)).mean():.4f} brier {((q-y)**2).mean():.4f} ll {ll(q,y).mean():.4f} vs prod {d[0]:+.5f} [{d[1]:+.5f},{d[2]:+.5f}]  2027 ll {ll(q,y)[f27].mean():.4f}',M[k][1])
a=ci(ll(P['... + back-to-back'][T].values,y)-ll(P['shrunk15 opp-adj +home'][T].values,y)); print('b2b increment %+.5f [%+.5f,%+.5f]'%a)
print('\nPicks (score>=70) by min games played, all seasons 2014-2023 (never used by the repo) and 2024-27')
X['mn']=X[['hn','an']].min(axis=1); X['hit']=np.where(X.L>=0,X.y,1-X.y)
for lab,z in(('2014-23',X[X.season<=2023]),('2024-27',X[X.season>=2024])):
    for a_,b_ in((0,4),(5,9),(10,19),(20,39),(40,90)):
        q=z[z.mn.between(a_,b_)]; k=q[q.sc>=70]; k9=q[q.sc>=90]; print(lab,f'g{a_}-{b_}: games {len(q)} pick share {len(k)/max(1,len(q)):.2f} hit>=70 {k.hit.mean():.3f} | >=90: {len(k9)} hit {k9.hit.mean():.3f}')
print('band hit by season group'); 
for lab,z in(('2014-23',X[X.season<=2023]),('2024-25 fit',X[X.season.isin([2024,2025])]),('2026 test',X[X.season==2026]),('2027 live season',X[X.season==2027])):
    print(lab,' '.join(f'{a_}-{b_}: {z[z.sc.between(a_,b_)].hit.mean():.3f}({z.sc.between(a_,b_).sum()})' for a_,b_ in((70,79),(80,89),(90,100))),'home %.3f'%z[z.neutral==0].y.mean())
z=X[(X.season>=2014)]; print('b2b: away on b2b, home not: home win',z[(z.b2b==1)].y.mean(),'neither',z[z.b2b==0].y.mean(),'home b2b only',z[z.b2b==-1].y.mean(),(z.b2b!=0).mean())
X['p_best']=P['... + back-to-back']; X['p_prod']=P['prod score (L, refit slope)']; X['p_elo']=P['Elo + b2b']; X.to_pickle(S+'nba_X.pkl')
