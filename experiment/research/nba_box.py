import json,requests,sys; sys.dont_write_bytecode=True; sys.path.insert(0,'./')
from fetchers import nba; from concurrent.futures import ThreadPoolExecutor
S='work/data/'; G=json.load(open(S+'nba_2027.json')); s=requests.Session()
def f(g):
    for _ in range(3):
        try:
            d=s.get(nba.SUMMARY_URL,params={'event':g['id']},timeout=30).json(); out=[]
            for t in d['boxscore']['players']:
                ab=t['team']['abbreviation']
                for st in t['statistics']:
                    k=st['keys'].index('minutes')
                    for a in st['athletes']:
                        m=a['stats'][k] if a.get('stats') and not a.get('didNotPlay') else None
                        out.append((ab,(a.get('athlete') or {}).get('id'),(a.get('athlete') or {}).get('displayName'),None if m in(None,'--') else float(m),a.get('reason') if a.get('didNotPlay') else None))
            return g['id'],out
        except Exception as e: err=repr(e)
    return g['id'],err
with ThreadPoolExecutor(8) as ex: R=dict(ex.map(f,G))
print(len(R),'failed',sum(isinstance(v,str) for v in R.values())); json.dump(R,open(S+'nba_box.json','w'))
