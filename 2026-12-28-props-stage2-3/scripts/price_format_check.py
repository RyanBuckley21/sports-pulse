"""Structure only, one 2023-24 DraftKings game already examined: field names, how pages and ids look, which markets name a player.
Prints no line, price, player or result, and saves nothing. python price_format_check.py GAME_ID [ABSENT_ID]
DraftKings was book 40 in 2023-24. It is book 100 this season, and stage 2 asks for 100.
ABSENT_ID: a game whose DraftKings page answered 404, for its list of books only."""
import sys,re,json,collections,requests
g=sys.argv[1]; assert re.fullmatch(r'4015\d{5}',g),'a 2023-24 regular-season id'; C=collections.Counter; O=f'https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{g}/competitions/{g}/odds'; P=O+'/40/propBets'
def get(u,**p): r=requests.get(u,params=p,timeout=40); return r.status_code,(r.json() if r.ok else None)
mask=lambda s:re.sub(r'\?.*','?..',re.sub(r'\d{3,}','N',str(s).replace(g,'GAME'))); key=lambda r:json.dumps(r,sort_keys=True); head=lambda a:{k:a.get(k) for k in('count','pageIndex','pageSize','pageCount')}
def shape(v): return {k:shape(x) for k,x in v.items()} if isinstance(v,dict) else type(v).__name__
c,a=get(P,limit=1000,page=1); I=a['items']; print('one page: status',c,'keys',sorted(a),head(a),'rows',len(I)); print('row keys',C(tuple(sorted(r)) for r in I)); print('a row by type of value',json.dumps({k:shape(v) for k,v in I[0].items() if k not in('open','current','odds','close')}))
for f in('competition','provider','athlete','team'): print(f,C(mask((r.get(f) or {}).get('$ref')) if f in r else 'absent' for r in I),'keys',C(tuple(sorted(r[f])) for r in I if f in r))
print('provider is 40 on',sum('/providers/40' in str((r.get('provider') or {}).get('$ref')) or (r.get('provider') or {}).get('id')=='40' for r in I),'| game matches on',sum(f'/competitions/{g}' in str((r.get('competition') or {}).get('$ref')) for r in I),'of',len(I))
print('markets (id, name, rows, rows naming a player)'); T=collections.defaultdict(list); [T[(r['type'].get('id'),r['type'].get('name'))].append('athlete' in r) for r in I]; [print('  ',k,len(v),sum(v)) for k,v in sorted(T.items(),key=str)]
print('identical whole rows',sum(n-1 for n in C(map(key,I)).values()))
S=max(2,-(-len(I)//4)); pg=[get(P,limit=S,page=p) for p in range(1,7)]; print(f'asked again {S} a page:'); [print('  page',i+1,'status',c,head(b) if b else None,'rows',len(b['items']) if b else None) for i,(c,b) in enumerate(pg)]
L=[b['items'] for c,b in pg if b and b['items']]; n=head(pg[0][1])['pageCount']; L=L[:n]; print('  together equal to the one page, as a set of rows with repeats:',C(key(r) for q in L for r in q)==C(map(key,I)),'| same order',[key(r) for q in L for r in q]==[key(r) for r in I],'| rows shared by two pages',sum(len(set(map(key,L[i]))&set(map(key,L[j]))) for i in range(len(L)) for j in range(i)))
c,b=get(O,limit=1000,page=1); print('list of books: status',c,'keys',sorted(b),head(b),'rows',len(b['items'])); [print('  ',mask(i.get('$ref')),'| provider keys',sorted(i['provider']),'id',i['provider'].get('id'),i['provider'].get('name'),'| player lines listed','propBets' in i) for i in b['items']]
if len(sys.argv)>2:
    h=sys.argv[2]; assert re.fullmatch(r'4015\d{5}',h); Q=O.replace(g,h); mask=lambda s:re.sub(r'\?.*','?..',re.sub(r'\d{3,}','N',str(s).replace(h,'ABSENT'))); print('a game without DraftKings lines: its page',get(Q+'/40/propBets',limit=1000,page=1)[0]); c,b=get(Q,limit=1000,page=1); print('  its list of books: status',c,head(b),'rows',len(b['items'])); [print('  ',mask(i.get('$ref')),'| id',i['provider'].get('id'),i['provider'].get('name'),'| player lines listed','propBets' in i) for i in b['items']]
