import json,urllib.request,concurrent.futures as cf,collections,time
d=json.load(open('data/nba_player_logs.json'))
T=collections.defaultdict(lambda:[0]*9)
for g in d['games']:
  for s in 'ha':
    for r in g['rows'][s]:
      if len(r)>1:
        t=T[r[0]];t[0]+=1
        for i in range(1,9): t[i]+=r[i]
names=['gamesPlayed','gamesStarted','minutes','points','rebounds','assists','threePointFieldGoalsMade','steals','blocks']
def get(k):
  for _ in range(3):
    try:
      j=json.load(urllib.request.urlopen(f"https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/seasons/2027/types/2/athletes/{k}/statistics",timeout=20))
      v={x['name']:x['value'] for c in j['splits']['categories'] for x in c['stats']}
      return k,[v.get(n) for n in names]
    except Exception as e: err=str(e);time.sleep(1)
  return k,err
ok=0;bad=[];un=[]
with cf.ThreadPoolExecutor(6) as ex:
  for k,v in ex.map(get,list(T)):
    if isinstance(v,str): un.append((d['players'][k][0],T[k][0],v));continue
    diff={n:(a,b) for n,a,b in zip(names,T[k],v) if n!='minutes' and b is not None and a!=b}
    if diff: bad.append((d['players'][k][0],diff))
    else: ok+=1
print('agree',ok,'differ',len(bad),'no answer',len(un));print(*bad[:40],sep='\n');print(un[:10]); print(v)
