"""Format only, on 2024-25 dates already examined: how ESPN's scoreboard describes a finished day. Prints no score, no line and no result.
Asks for October 1 to December 26, 2024 one day at a time, then a few later days known for postponements, All-Star games and the last day.
Nothing after April 13, 2025, so no play-in. Nothing is saved."""
import sys,json,time,collections,datetime as dt,requests
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
ET=ZoneInfo('America/New_York'); D=[(dt.date(2024,10,1)+dt.timedelta(days=i)).isoformat() for i in range(87)]; X=['2025-01-09','2025-01-11','2025-01-22','2025-02-14','2025-02-15','2025-02-16','2025-04-13']
def ask(d):
    for k in range(4):
        try: r=requests.get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard',params=dict(dates=d.replace('-',''),limit=500),timeout=40); r.raise_for_status(); return d,r.json()
        except Exception as e: err=e; time.sleep(1+k)
    raise err
with ThreadPoolExecutor(6) as ex: A=dict(ex.map(ask,D+X))
C=collections.Counter; east=lambda e:dt.datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(ET).date().isoformat(); T=lambda e:e['competitions'][0].get('type'); S=lambda e:e['status']['type']; tot=lambda c:[r.get('summary') for r in c.get('records') or [] if r.get('type')=='total']
print('answers',len(A),'| top-level keys',C(tuple(sorted(a)) for a in A.values())); print('day echoed',C((a.get('day') or {}).get('date')==d for d,a in A.items()),'on days without games',C((a.get('day') or {}).get('date')==d for d,a in A.items() if not a['events'])); E=[(d,e) for d,a in A.items() for e in a['events']]
print('events',len(E),'| on their Eastern day',C(east(e)==d for d,e in E),'| events per answer max',max(len(a['events']) for a in A.values())); print('UTC day differs from Eastern day on',sum(e['date'][:10]!=d for d,e in E)); print('season type / competition type / counts:'); [print('  ',k,n) for k,n in sorted(C((e['season']['type'],json.dumps(T(e))) for _,e in E).items(),key=str)]
print('states'); [print('  ',k,n) for k,n in C((S(e).get('name'),S(e).get('state'),S(e).get('completed')) for _,e in E).items()]; print('games by day and state, unfinished ones',[(d,e['id'],S(e)['name'],e['season']['type'],[bool(tot(c)) for c in e['competitions'][0]['competitors']]) for d,e in E if not S(e)['completed']])
print('neither a standard regular-season nor a preseason game',[(d,e['id'],e['season']['type'],T(e),sorted(int(c['team']['id']) for c in e['competitions'][0]['competitors'])) for d,e in E if e['season']['type']!=1 and (T(e) or {}).get('abbreviation')!='STD'])
print('record types',C(tuple(r.get('type') for r in c.get('records') or []) for _,e in E for c in e['competitions'][0]['competitors'])); print('competition id equals event id',C(e['competitions'][0]['id']==e['id'] for _,e in E),'| score is digits',C(str(c.get('score','')).isdigit() for _,e in E for c in e['competitions'][0]['competitors'])); print('duplicate ids',[k for k,n in C(e['id'] for _,e in E).items() if n>1])
W=collections.defaultdict(lambda:[0,0]); m=C(); bad=[]; cup=[]
for d,e in sorted((x for x in E if x[0]<='2024-12-26'),key=lambda x:x[0]):
    if e['season']['type']!=2 or not S(e)['completed']: continue
    c=e['competitions'][0]['competitors']; std=(T(e) or {}).get('abbreviation')=='STD'; w=max(c,key=lambda q:int(q['score']))
    for q in c:
        k=q['team']['id']
        if std: W[k][q is not w]+=1
        ok=tot(q)==['%d-%d'%tuple(W[k])]; m[(std,ok)]+=1
        if not ok: bad.append((d,e['id'],k,tot(q),std))
print('record after each finished game equals the record counted from the days before and that day: (standard game, equal)',dict(m),'| clubs',len(W),'| mismatches',bad[:12])
print('league',C((a['leagues'][0].get('id'),a['leagues'][0].get('slug')) for a in A.values()),'| on empty days',C(a['leagues'][0].get('slug') for a in A.values() if not a['events']),'| season year on events',C(e['season'].get('year') for _,e in E))
n=collections.defaultdict(list); [n[k].append(d) for d,i,k,r,s in bad if s]; print('standard games with another record, and whether each club\'s next game is right again',{k:(v,not any(d>v[0] for d in v[1:])) for k,v in n.items()})
