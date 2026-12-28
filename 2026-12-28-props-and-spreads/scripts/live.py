"""What DraftKings props ESPN shows for 2026-27: coverage, margin, stamps. Never joined to a result, a projection or minutes."""
import sys,collections,datetime as dt,numpy as np,pandas as pd,requests
from concurrent.futures import ThreadPoolExecutor as T
from pull import get,B
SB='https://site.api.espn.com/apis/site/v2/sports/'
def one(a):
    lg,ev,start,d=a; path={'nba':'basketball/leagues/nba','nfl':'football/leagues/nfl'}[lg]; it=[]; p=1
    while True:
        r=get(f'{B}{path}/events/{ev}/competitions/{ev}/odds/100/propBets',limit=1000,page=p)
        if not r: break
        it+=r['items']
        if p>=r['pageCount']: break
        p+=1
    m=[i for i in it if 'athlete' in i and i['type']['name'].startswith('Total ')]; h=collections.defaultdict(list)
    for i in m:
        try: h[i['type']['name'],i['athlete']['$ref'].split('?')[0]].append((float(i['odds']['decimal']['value']),i['current']['target']['value']))
        except (KeyError,ValueError,TypeError): pass
    v=[(k[0],1/x[0][0]+1/x[1][0]-1) for k,x in h.items() if len(x)==2 and x[0][1]==x[1][1]]
    st=[(pd.Timestamp(i['lastUpdated'])-pd.Timedelta(hours=3)-pd.Timestamp(start)).total_seconds()/60 for i in m]
    return dict(lg=lg,date=d,ev=ev,rows=len(it),main=len(m),players=len({i['athlete']['$ref'] for i in m}),priced=sum('odds' in i for i in m),last_stamp_after_start=max(st,default=np.nan)),v
J=[]
for lg,ds in(('nba',sys.argv[1].split(',')),('nfl',sys.argv[2].split(','))):
    for d in ds:
        for e in get(SB+{'nba':'basketball/nba','nfl':'football/nfl'}[lg]+'/scoreboard',dates=d)['events']: J.append((lg,e['id'],e['date'],d))
with T(8) as ex: R=list(ex.map(one,J))
t=pd.DataFrame([r[0] for r in R]); print(t.groupby(['lg','date']).agg(games=('ev','size'),with_props=('main',lambda x:(x>0).sum()),rows=('rows','median'),main=('main','median'),players=('players','median'),priced=('priced','median'),last_stamp=('last_stamp_after_start','median')).to_string())
v=pd.DataFrame([x for r in R for x in r[1]],columns=['mk','hold']); print(v.groupby('mk').hold.agg(['size','median']).round(3).query('size>=20').to_string())
