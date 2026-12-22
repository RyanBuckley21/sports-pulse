import json,requests,concurrent.futures as cf,sys; sys.dont_write_bytecode=True; sys.path.insert(0,'./')
from fetchers import nba
import inspect; S='work/'
ms=[(y,f'{y-1 if m>=10 else y}{m:02d}') for y in(2024,2025,2026) for m in(10,11,12,1,2,3,4)]
def g(k): return k[0],requests.get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard',params=dict(dates=k[1],limit=500),timeout=40).json()['events']
from zoneinfo import ZoneInfo; from datetime import datetime
R={}
with cf.ThreadPoolExecutor(6) as ex:
    for y,ev in ex.map(g,ms):
        for e in ev:
            c=e['competitions'][0]
            if e['season']['type']!=2 or str(c['type']['id'])!='1' or not e['status']['type']['completed']: continue
            t={x['homeAway']:x for x in c['competitors']}; d=datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/New_York')).date().isoformat()
            R[e['id']]=dict(id=e['id'],season=y,date=d,home=t['home']['team']['abbreviation'],away=t['away']['team']['abbreviation'],hs=int(t['home']['score']),as_=int(t['away']['score']))
from collections import Counter; print(Counter(r['season'] for r in R.values())); json.dump(list(R.values()),open(S+'data/nba_ids.json','w')); json.dump(list(R),open(S+'odds/nba_ids.json','w'))
