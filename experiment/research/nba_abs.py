import json,numpy as np,pandas as pd,warnings,statsmodels.api as sm; warnings.filterwarnings('ignore')
S='work/data/'; rng=np.random.default_rng(17)
G=pd.DataFrame(json.load(open(S+'nba_2027.json'))).sort_values(['slate_date','id']); B=json.load(open(S+'nba_box.json')); X=pd.read_pickle(S+'nba_X.pkl'); X=X[X.season==2027].copy(); X['id']=X.id.astype(str); X=X.set_index('id')
hist={}; rows=[]; pm={}
for g in G.itertuples():
    e=dict(id=g.id,date=g.slate_date); bx={}
    for ab,pid,nm,m,why in B[g.id]:
        if pid: bx.setdefault(ab,{})[pid]=(nm,m)
    for sd,t in(('h',g.home),('a',g.away)):
        past=hist.setdefault(t,{}); miss=0;w=0; stars=[]
        for pid,ms in past.items():
            if len(ms['m'])>=5 and np.mean(ms['m'][-10:])>=20 and ms['lastgame']>=pd.Timestamp(g.slate_date)-pd.Timedelta(days=45):
                played=bx.get(t,{}).get(pid,(None,None))[1]
                if not played:
                    miss+=np.mean(ms['m'][-10:]); 
                    if np.mean(ms['m'][-10:])>=32: stars.append(ms['n'])
        e[sd+'miss']=miss; e[sd+'star']=len(stars)
        e[sd+'names']=stars
    rows.append(e)
    mar=g.home_score-g.away_score
    for t,sg in((g.home,1),(g.away,-1)):
        for pid,(nm,m) in bx.get(t,{}).items():
            if m: h=hist[t].setdefault(pid,dict(n=nm,m=[],lastgame=None)); h['m'].append(m); h['lastgame']=pd.Timestamp(g.slate_date)
        pm.setdefault(t,[]).append((g.slate_date,g.id,sg*mar,{pid for pid,(nm,m) in bx.get(t,{}).items() if m}))
A=pd.DataFrame(rows).set_index('id'); J=X.join(A,rsuffix='_b'); J=J[(J.hn>=5)&(J.an>=5)].copy(); J['dm']=J.amiss-J.hmiss; y=J.y.values
P=[json.loads(l) for l in open('./data/nba_prices.jsonl')]; dec=lambda a:1+(a/100 if a>0 else -100/a); fp={}
for p in P:
    if p['type']=='price' and p.get('home_ml') and p.get('away_ml') and p['captured_at']<p['start'].replace('Z',':00Z'): fp[str(p['event_id'])]=dec(p['away_ml'])/(dec(p['home_ml'])+dec(p['away_ml']))
J['mkt']=J.index.map(fp); lg=lambda p:np.log(p/(1-p))
print('games',len(J),'with a 20+ mpg regular missing on either side %.2f'%((J.hmiss>0)|(J.amiss>0)).mean(),' 32+ mpg star missing %.2f'%((J.hstar>0)|(J.astar>0)).mean())
r=sm.OLS(J.m,sm.add_constant(pd.DataFrame(dict(s=J.s15a,b2b=J.b2b,dm=J.dm/48)))).fit(cov_type='cluster',cov_kwds={'groups':pd.factorize(J.date)[0]}); print('margin points per 48 min of missing regulars (net opp minus own): %.2f  se %.2f p %.4f'%(r.params['dm'],r.bse['dm'],r.pvalues['dm']))
for lab,off in(('prod model',J.p_prod),('market',J.mkt)):
    q=off.notna(); r=sm.GLM(J.y[q],sm.add_constant(pd.DataFrame(dict(dm=J.dm[q]/48))),family=sm.families.Binomial(),offset=lg(off[q])).fit(cov_type='cluster',cov_kwds={'groups':pd.factorize(J.date[q])[0]}); print(lab,'offset: logit per 48 missing min %.3f p %.3f n %d'%(r.params['dm'],r.pvalues['dm'],q.sum()))
k=J[J.sc>=70].copy(); s=np.where(k.L>=0,1,-1); k['won']=np.where(s>0,k.y,1-k.y); k['mm']=np.where(s>0,k.mkt,1-k.mkt); k['net']=s*k.dm
for lab,q in(('pick side is the shorter-handed by 24+ min',k.net<=-24),('roughly even',k.net.abs()<24),('opponent shorter-handed by 24+',k.net>=24)): z=k[q]; zz=z[z.mm.notna()]; print(f'{lab:44s} picks {len(z)} hit {z.won.mean():.3f} | priced {len(zz)} hit {zz.won.mean():.3f} market {zz.mm.mean():.3f}')
json.dump({t:[(a,b,c,list(d)) for a,b,c,d in v] for t,v in pm.items()},open(S+'pm.json','w'))
import pickle; pickle.dump(hist,open(S+'hist.pkl','wb'))
