"""The prototype on the same 16 non-reserved games of 2025-26, opening information only, compared in memory. Prints counts and summary figures: no player,
single line, single price, time or result. python feasibility.py FOLDER_OF_SAVED_FILES"""
import sys,json,gzip,requests,statistics as st
from collections import Counter,defaultdict
from sides import *
R=json.load(gzip.open(f'{sys.argv[1]}/nba_2026.json.gz')); ids=sorted(g for g,b in R.items() if isinstance(b,dict) and b.get('DraftKings')); assert len(ids)==16
allg={}
for g in ids:
    I,p=[],1
    while True:
        r=requests.get(f'https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{g}/competitions/{g}/odds/100/propBets',params=dict(limit=1000,page=p),timeout=40); r.raise_for_status(); a=r.json(); I+=a['items']
        if p>=a['pageCount']: break
        p+=1
    assert len(I)==a['count'] and all('2025-10'<=x['lastUpdated'][:7]<='2026-04' for x in I),'not a 2025-26 game'; allg[g]=(I,game(I))
S=[(g,t,s,P) for g,(I,G) in allg.items() for (t,_),(s,P) in G.items()]; short={t:t.replace('Total ','').replace('3-Point Field Goals','Threes') for t in TARGET}; order=[FIRST,SECOND]+WHY
print('games',len(ids),'| with any target player-market',len({g for g,*_ in S}),'| target player-markets',len(S)); print(f'\n{"opening evidence":62}'+''.join(f'{short[t]:>10}' for t in TARGET)+'       all')
for w in order: c=Counter(t for _,t,s,_ in S if s==w); print(f'{w:62}'+''.join(f'{c[t]:>10}' for t in TARGET)+f'{sum(c.values()):>10}')
tot=Counter(t for _,t,_,_ in S); ok=Counter(t for _,t,s,_ in S if s in(FIRST,SECOND)); print(f'{"every target player-market":62}'+''.join(f'{tot[t]:>10}' for t in TARGET)+f'{len(S):>10}'); print(f'{"confirmed share":62}'+''.join(f'{ok[t]/tot[t]:>10.0%}' for t in TARGET)+f'{sum(ok.values())/len(S):>10.0%}')
print('\nby game (rows sent, target player-markets: rebounds/assists/threes, confirmed: the same, all confirmed of all)')
per=[]
for i,g in enumerate(ids):
    a=[sum(1 for h,t,_,_ in S if h==g and t==q) for q in TARGET]; b=[sum(1 for h,t,s,_ in S if h==g and t==q and s in(FIRST,SECOND)) for q in TARGET]; per.append((sum(a),sum(b))); print(f'  game {i+1:2}  rows {len(allg[g][0]):4}  {"/".join(map(str,a)):>9}  {"/".join(map(str,b)):>9}  {sum(b)} of {sum(a)}')
n=sum(a>0 for a,_ in per); print('games with at least 10 target player-markets',sum(a>=10 for a,_ in per),'| with at least 10 CONFIRMED, before any player-history or price filter',sum(b>=10 for _,b in per),'of',len(ids),'| of the',n,'with any target line'); print('confirmed in each game with lines, sorted',sorted(b for a,b in per if a)); print('games by number of confirmed at least k:',{k:sum(b>=k for _,b in per) for k in(5,8,10,12,15,18,20)})
print('\nmilestones: rows for a target statistic',sum((r.get('type') or {}).get('name') in TARGET.values() for I,_ in allg.values() for r in I)); mm=Counter(); 
for g,(I,G) in allg.items():
    for r in I:
        t=(r.get('type') or {}).get('name')
        if t in TARGET.values() and (next(k for k,v in TARGET.items() if v==t),r['athlete']['$ref'].split('?')[0]) not in G: mm[t]+=1
print('  of them, players without a total in that market',dict(mm)); print('\nARE THE CONFIRMED ONES THE SAME KIND OF BET? openings only; medians [middle half]')
num=lambda P:[price(r) for r in P]
for t in TARGET:
    for name,f in(('confirmed',lambda s:s in(FIRST,SECOND)),('not confirmed',lambda s:s not in(FIRST,SECOND))):
        Z=[P for _,q,s,P in S if q==t and f(s) and len(P)==2 and None not in num(P) and None not in [number(target(r,'value')) for r in P]]
        if len(Z)<8: print(f'  {short[t]:9}{name:14} {len(Z)} complete pairs, too few'); continue
        L=[float(number(target(P[0],'value'))) for P in Z]; h=[float(sum(1/x[0] for x in num(P))-1) for P in Z]; e=[abs(float(1/num(P)[0][0]-1/num(P)[1][0])) for P in Z]; f3=lambda x,k:'{:.{k}f} [{:.{k}f}, {:.{k}f}]'.format(st.median(x),*[st.quantiles(x,n=4)[i] for i in(0,2)],k=k); print(f'  {short[t]:9}{name:14} {len(Z):3} pairs | line {f3(L,1)} | sportsbook margin {f3([100*x for x in h],1)}% | gap between the two sides {f3([100*x for x in e],1)} points')
