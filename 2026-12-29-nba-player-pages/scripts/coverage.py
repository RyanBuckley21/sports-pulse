import json,collections
d=json.load(open('data/nba_player_logs.json'))
F=d['fields'];P=d['players'];G=d['games']
pl=dnp=0;nul=[];un=[];z=0;teamg=collections.Counter();clubs=collections.defaultdict(list);st5=0;mins=collections.Counter();n0=0
for g in G:
  for s in 'ha':
    t=g[s];teamg[t]+=1;m=0;st=0
    for r in g['rows'][s]:
      if len(r)==1: dnp+=1
      else:
        pl+=1;st+=r[1];m+=r[2] or 0
        if None in r: nul.append((g['id'],r))
        if r[0]=='': un.append((g['id'],g['d'],t,r))
        if r[2]==0:n0+=1
      if r[0] and (not clubs[r[0]] or clubs[r[0]][-1][0]!=t): clubs[r[0]].append((t,g['d']))
    st5+= st!=5
    mins[abs(m-240)<=6 or (m-240)%25<=6 or (m-240)%25>=19]+=1
print(len(G),'played',pl,'dnp',dnp,'null',nul[:9],'unnamed',un,'0min',n0,'not5starters',st5,'mins',mins)
print('team games',min(teamg.values()),max(teamg.values()),len(teamg))
print('movers',[(P[k][0],v) for k,v in clubs.items() if len(v)>1])
c=collections.Counter(v[0] for v in P.values());print('dup names',[n for n in c if c[n]>1]);print('neutral',[(g['d'],g['h'],g['a']) for g in G if g.get('n')])
print('pos',collections.Counter(v[1] for v in P.values()));print('nonascii',[v[0] for v in P.values() if not v[0].isascii()])
never=[k for k in P if not any(len(r)>1 and r[0]==k for g in G for s in 'ha' for r in g['rows'][s])];print('never played',len(never))
