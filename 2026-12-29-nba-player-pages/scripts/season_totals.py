# Corrected 2026-12-29 (review of PR 113). The first version, at efcf7d9, dropped any figure ESPN did
# not send (`b is not None`) and still counted the player as agreeing. Now a player agrees only when
# every compared figure came back and matches; one with a figure absent is "incomplete" and is named.
# evidence/season_totals.txt was made by the FIRST version and has not been made again.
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
def judge(ours,theirs):
  """(differences, names of figures ESPN did not send). Minutes are rounded per game, so not compared."""
  rows=[(n,a,b) for n,a,b in zip(names,ours,theirs) if n!='minutes']
  return {n:(a,b) for n,a,b in rows if b is not None and a!=b},[n for n,a,b in rows if b is None]
def main():
  ok=0;bad=[];un=[];part=[]
  with cf.ThreadPoolExecutor(6) as ex:
    for k,v in ex.map(get,list(T)):
      who=d['players'][k][0]
      if isinstance(v,str): un.append((who,T[k][0],v));continue
      diff,absent=judge(T[k],v)
      if absent: part.append((who,absent))
      if diff: bad.append((who,diff))
      if not diff and not absent: ok+=1
  print('agree on all eight',ok,'differ',len(bad),'incomplete',len(part),'no answer',len(un))
  for title,rows in (('differ',bad),('incomplete',part),('no answer',un)):
    for r in rows: print(title,*r)
if __name__=='__main__': main()
