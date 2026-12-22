import sys,json,requests; sys.dont_write_bytecode=True; sys.path.insert(0,'./')
from fetchers import nba
from concurrent.futures import ThreadPoolExecutor
def f(y):
    try:
        r=nba.fetch_season_games(requests.Session(),y); d=[x for x in r if nba._decided(x)]; return y,d
    except Exception as e: return y,repr(e)
out={}
with ThreadPoolExecutor(4) as ex:
    for y,d in ex.map(f,range(2013,2024)):
        print(y,len(d) if isinstance(d,list) else d[:150], sorted({x['home'] for x in d})[:40] if isinstance(d,list) and y in(2013,) else ''); out[y]=d
json.dump({k:v for k,v in out.items() if isinstance(v,list)},open('work/data/nba_old.json','w'))
import datetime
ev=nba.fetch_events_through(requests.Session(),2027,datetime.date(2026,12,22)); rows=[nba.parse_game(e) for e in ev if nba.is_counted_game(e)]; json.dump([r for r in rows if r and nba._decided(r)],open('work/data/nba_2027.json','w')); print(2027,sum(1 for r in rows if r and nba._decided(r)))
