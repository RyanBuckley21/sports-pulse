"""Every book's moneyline, spread and prices per finished regular-season game, ESPN's free feed. python odds.py YEAR..."""
import sys,json,time,requests,pandas as pd
from concurrent.futures import ThreadPoolExecutor
s=requests.Session(); s.mount('https://',requests.adapters.HTTPAdapter(pool_maxsize=16))
def am(n,k='moneyLine'):
    v=str(((n or {}).get(k) or {}).get('american') or '').upper().replace('+','')
    try: return 100.0 if v=='EVEN' else float(v)
    except ValueError: return None
def f(g):
    err=''
    for k in range(5):
        try:
            r=s.get(f'https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{g}/competitions/{g}/odds?limit=100',timeout=30)
            if r.status_code==404: return g,[]
            r.raise_for_status(); o=[]
            for i in r.json().get('items',[]):
                h,a=i.get('homeTeamOdds') or {},i.get('awayTeamOdds') or {}
                o.append(dict(prov=i['provider']['name'],pid=i['provider']['id'],spread=i.get('spread'),ou=i.get('overUnder'),h=h.get('moneyLine'),a=a.get('moneyLine'),hso=h.get('spreadOdds'),aso=a.get('spreadOdds'),
                  ho=am(h.get('open')),ao=am(a.get('open')),hc=am(h.get('close')),ac=am(a.get('close')),spo=am(h.get('open'),'pointSpread'),spc=am(h.get('close'),'pointSpread')))
            return g,o
        except Exception as e: err=repr(e)[:200]; time.sleep(1+k)
    return g,err
for y in map(int,sys.argv[1:]):
    assert y<=2026
    t=pd.read_parquet(f'/tmp/w0/nba/raw/team_box_{y}.parquet'); ids=sorted(t[t.season_type==2].game_id.astype(str).unique())
    with ThreadPoolExecutor(10) as ex: R=dict(ex.map(f,ids))
    json.dump(R,open(f'/tmp/k/odds/odds_{y}.json','w')); print(y,len(ids),'failed',sum(isinstance(v,str) for v in R.values()),'empty',sum(v==[] for v in R.values()),flush=True)
