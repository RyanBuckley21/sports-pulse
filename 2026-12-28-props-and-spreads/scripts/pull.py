"""Prop rows for finished regular-season games from ESPN's free core feed, kept only in /tmp/d/raw (never published).
python pull.py nba 2024 [one game in N]   season is ESPN's: 2024 = 2023-24 for the NBA, 2024 for the NFL"""
import sys,json,time,gzip,os,requests,pandas as pd
from concurrent.futures import ThreadPoolExecutor
S=requests.Session(); S.mount('https://',requests.adapters.HTTPAdapter(pool_maxsize=8))
B='https://sports.core.api.espn.com/v2/sports/'
def get(u,**p):
    for k in range(5):
        try:
            r=S.get(u,params=p,timeout=40)
            if r.status_code==404: return None
            r.raise_for_status(); return r.json()
        except Exception as e: err=e; time.sleep(1+2*k)
    raise err
def game(a):
    lg,ev=a; path={'nba':'basketball/leagues/nba','nfl':'football/leagues/nfl'}[lg]
    try:
        o=get(f'{B}{path}/events/{ev}/competitions/{ev}/odds',limit=100); out={}
        for i in (o or {}).get('items',[]):
            pid=i['provider']['id']; 
            if 'Live' in i['provider']['name'] or (pid not in('58','100') and 'propBets' not in i): continue
            rows,p=[],1
            while True:
                d=get(f'{B}{path}/events/{ev}/competitions/{ev}/odds/{pid}/propBets',limit=1000,page=p)
                if d is None: break
                for r in d['items']:
                    if 'athlete' not in r or 'Milestone' in r['type']['name']: continue
                    r['athlete']=r['athlete']['$ref'].split('/')[-1].split('?')[0]; r['type']=r['type']['name']; r.pop('competition'); r.pop('provider'); rows.append(r)
                if p>=d['pageCount']: break
                p+=1
            out[i['provider']['name']]=rows
        return ev,out
    except Exception as e: return ev,repr(e)[:200]
if __name__=='__main__':
    lg,y=sys.argv[1],int(sys.argv[2]); step=int(sys.argv[3]) if len(sys.argv)>3 else 1
    if lg=='nba': t=pd.read_parquet(f'/tmp/d/pb{y}.parquet'); ids=sorted(t[t.season_type==2].game_id.astype(str).unique())
    else: t=pd.read_csv('/tmp/d/games.csv'); ids=sorted(t[(t.season==y)&(t.game_type=='REG')].espn.dropna().astype(int).astype(str))
    ids=ids[::step]; os.makedirs('/tmp/d/raw',exist_ok=True); t0=time.time()
    with ThreadPoolExecutor(8) as ex: R=dict(ex.map(game,[(lg,i) for i in ids]))
    gzip.open(f'/tmp/d/raw/{lg}_{y}.json.gz','wt').write(json.dumps(R))
    print(lg,y,'games',len(ids),'failed',sum(isinstance(v,str) for v in R.values()),'with props',sum(isinstance(v,dict) and any(v.values()) for v in R.values()),f'{time.time()-t0:.0f}s')
