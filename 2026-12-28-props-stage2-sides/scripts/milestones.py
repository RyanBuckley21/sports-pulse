"""Does the feed's own named bet ("22+" points is the over at 21.5) settle which row of an unlabeled pair is the over, at the latest AND the opening
price? Only the saved 2025-26 games with unlabeled DraftKings rows are asked for again: none is a stage 2 game. The test is exact equality with
the named bet at the same threshold, never which price is larger. Counts only: no player, line, price, time or result printed. python milestones.py FOLDER"""
import sys,json,gzip,re,requests
from collections import Counter,defaultdict
NAME={'Points Milestones':'Total Points','Rebounds Milestones':'Total Rebounds','Assists Milestones':'Total Assists','3-Point Field Goals Milestones':'Total 3-Point Field Goals'}
R=json.load(gzip.open(f'{sys.argv[1]}/nba_2026.json.gz')); ids=sorted(g for g,b in R.items() if isinstance(b,dict) and b.get('DraftKings')); print('games',len(ids)); assert all(not i.startswith('4019') for i in ids),'a 2026-27 game'
N=re.compile(r'(\d+)\+'); c={w:Counter() for w in('latest','opening')}; rungs=Counter(); by=defaultdict(Counter); game=defaultdict(Counter); odd=[]; months=Counter(); shapes=Counter(); refs=Counter()
for g in ids:
    I,p=[],1
    while True:
        r=requests.get(f'https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{g}/competitions/{g}/odds/100/propBets',params=dict(limit=1000,page=p),timeout=40)
        if r.status_code==404: break
        r.raise_for_status(); a=r.json(); I+=a['items']
        if p>=a['pageCount']: break
        p+=1
    months[I[0]['lastUpdated'][:7]]+=1 if I else 0
    q=defaultdict(list); refs['games answered']+=bool(I)
    for r in I:
        if 'athlete' in r: q[r['type']['name'],r['athlete']['$ref'].split('?')[0]].append(r)
    for (t,a),M in q.items():
        if t not in NAME: continue
        P=q.get((NAME[t],a),[]); rungs[len(M)]+=1
        if len(P)!=2: c['latest']['no pair beside it']+=1; continue
        got={}
        for w,block,f in(('latest','current','value'),('opening','open','open')):
            L={(r.get(block) or {}).get('target',{}).get('value') for r in P}; Q=[(r.get('odds') or {}).get('decimal',{}).get(f) for r in P]
            if len(L)!=1: c[w]['pair at two lines']+=1; continue
            L=L.pop(); H=[]
            for m in M:
                z=N.search(str((m.get(block) or {}).get('target',{}).get('displayValue') or '')); shapes[w,'names a threshold N+' if z else 'no N+']+=1
                if z and float(z[1])-.5==L: H.append((m.get('odds') or {}).get('decimal',{}).get(f))
            if not H: c[w]['named bet is at another threshold']+=1; continue
            e=tuple(x==H[0] for x in Q); k='two rows priced alike' if Q[0]==Q[1] else {(True,False):'equals the FIRST row',(False,True):'equals the SECOND row',(False,False):'equals neither'}[e]; c[w][k]+=1; by[w,NAME[t]][k]+=1; game[g][w,k]+=1; got[w]=k; (w=='opening' and got.get('latest')=='equals the SECOND row') and odd.append(k)
print('months of the games (stamp of the first row)',dict(sorted(months.items())))
print(dict(refs),'| named bets for each player and market',dict(rungs),'|',dict(shapes)); [print(w,sum(x.values()),dict(x)) for w,x in c.items()]
for k,v in sorted(by.items()): print('  ',*k,dict(v))
F,S='equals the FIRST row','equals the SECOND row'; print('games with at least one exact match: latest',sum(v['latest',F]+v['latest',S]>0 for v in game.values()),', opening',sum(v['opening',F]+v['opening',S]>0 for v in game.values()),'| games where the second row ever matched: latest',sum(v['latest',S]>0 for v in game.values()),', opening',sum(v['opening',S]>0 for v in game.values()),'| fewest first-row matches in a game, opening',min(v['opening',F] for v in game.values())); print('the exceptions: what the same pair says at the other moment',odd)
