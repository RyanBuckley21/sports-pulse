"""Structure only, one game: why do rows repeat in ESPN's DraftKings lines for 401909310? Everything is compared in memory. It prints counts, field
names and market names. It never prints or keeps a player, a line value, a price or a time, and asks for no box score. python repeats.py"""
import sys,re,json,requests
from collections import Counter,defaultdict
G='401909310'; B=f'https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{G}/competitions/{G}/odds'; TARGET={'Total Rebounds','Total Assists','Total 3-Point Field Goals'}
def get(u,**p): r=requests.get(u,params=p,timeout=40); return None if r.status_code==404 else (r.raise_for_status(),r.json())[1]
def fetch(book,size):
    I,p,meta=[],1,[]
    while True:
        a=get(f'{B}/{book}/propBets',limit=size,page=p)
        if a is None: return I,meta or None
        meta.append((a['count'],a['pageIndex'],a['pageSize'],a['pageCount'],len(a['items']))); I+=a['items']
        if p>=a['pageCount']: return I,meta
        p+=1
STAMP=re.compile('updated|modified|timestamp',re.I); J=lambda v:json.dumps(v,sort_keys=True)
def cut(v,stamp,link):
    if isinstance(v,dict): return {k:cut(x,stamp,link) for k,x in v.items() if not(stamp and STAMP.search(k))}
    if isinstance(v,list): return [cut(x,stamp,link) for x in v]
    return v.split('?')[0] if link and isinstance(v,str) and v.startswith('http') else v
sub=lambda r:J(cut(r,1,1)); typ=lambda r:(r.get('type') or {}).get('name'); ath=lambda r:((r.get('athlete') or {}).get('$ref') or '').split('?')[0].split('/')[-1]; pm=lambda r:(typ(r),ath(r)); grp=lambda t:'target' if t in TARGET else 'other'
def sides(r,w): o=r.get(w) or {}; return ''.join(s[0].upper() for s in('over','under') if (o.get(s) or {}).get('decimal') is not None) or '-'
def shape(v): return {k:shape(x) for k,x in sorted(v.items())} if isinstance(v,dict) else type(v).__name__
def dup(keys): n=Counter(keys); return dict(rows=len(keys),distinct=len(n),extra=len(keys)-len(n),multiplicity=dict(sorted(Counter(n.values()).items())))
def main():
    I,m=fetch(100,1000); print('ONE PAGE OF 1,000 (count, page, page size, pages, rows):',m); K=[sub(r) for r in I]; n=Counter(K); T=[typ(r) for r in I]
    print('row fields',dict(Counter(tuple(sorted(r)) for r in I))); print('open/current fields',Counter((w,J(shape(r.get(w)))) for r in I for w in('open','current')).most_common(8)); print('sides priced in a row (open, current)',dict(Counter((sides(r,'open'),sides(r,'current')) for r in I)))
    print('\n1-2. REPEATS BY MARKET. exact = whole row; no stamp = update stamps removed; substance = stamps and link options removed')
    for t in sorted(set(T),key=lambda t:(grp(t),str(t))):
        R=[r for r in I if typ(r)==t]; d=dup([sub(r) for r in R]); P={pm(r) for r in R if n[sub(r)]>1}; print(f'  {grp(t):6} {t}: rows {len(R)}, player-markets {len({pm(r) for r in R})}, extra rows: exact {dup([J(r) for r in R])["extra"]}, no stamp {dup([J(cut(r,1,0)) for r in R])["extra"]}, substance {d["extra"]} in {len(P)} player-markets; times each appears {d["multiplicity"]}')
    for g in('target','other'):
        R=[r for r in I if grp(typ(r))==g]; print(f'  {g} together: rows {len(R)}, exact {dup([J(r) for r in R])["extra"]}, no stamp {dup([J(cut(r,1,0)) for r in R])["extra"]}, link options only {dup([J(cut(r,0,1)) for r in R])["extra"]}, substance {dup([sub(r) for r in R])["extra"]}')
    print('\n3. WHAT REPEATS'); q=defaultdict(list); [q[pm(r)].append(r) for r in I]; kind=Counter()
    for (t,_),R in q.items():
        c=Counter(sub(r) for r in R)
        if max(c.values())<2: continue
        s=defaultdict(set); full=all(v>1 for v in c.values())
        for r in R:
            if c[sub(r)]>1: s[sides(r,'open') if sides(r,'open')!='-' else sides(r,'current')].add(c[sub(r)])
        kind[(grp(t),t,'every row of the player-market' if full else 'some of its rows','sides repeated: '+'+'.join(sorted(s)),'times '+'/'.join(str(sorted(v)) for _,v in sorted(s.items())),f'{len(R)} rows, {len(c)} distinct')]+=1
    [print('  ',*k,'| player-markets:',v) for k,v in sorted(kind.items())]
    first={}; gap=[]
    for i,k in enumerate(K): gap+=[(i,i-first[k])] if k in first else []; first.setdefault(k,i)
    run=0; runs=[]
    for a,b in zip(gap,gap[1:]+[(-9,0)]):
        run+=1
        if b!=(a[0]+1,a[1]): runs.append(run); run=0
    print('   distance from a repeat back to the first copy, in rows',dict(sorted(Counter(d for _,d in gap).items()))); print('   repeats that follow each other at the same distance, run lengths',dict(sorted(Counter(runs).items()))); print('   same player-market, everything the same but the update stamp and ...: rows that share the opening block but differ in the latest one',{g:sum(len({J(cut(r.get("current"),1,1)) for r in v})-1 for (t,a,_),v in [(k,[r for r in I if (*pm(r),J(cut(r.get("open"),1,1)))==k]) for k in {(*pm(r),J(cut(r.get("open"),1,1))) for r in I}] if grp(t)==g) for g in('target','other')})
    print('\n4. OTHER PAGE SIZES, order ignored'); base=Counter(K); be=Counter(J(r) for r in I)
    for z in(1000,500,100,43,17,7):
        R,mm=fetch(100,z); c=Counter(sub(r) for r in R); e=Counter(J(r) for r in R); page=[]; k=0
        for x in mm: page.append({sub(r) for r in R[k:k+x[4]]}); k+=x[4]
        sh=sum(len(page[i]&set().union(*page[:i])) for i in range(1,len(page))); print(f'  size {z}: pages {len(mm)}, stated size {mm[0][2]}, count {sorted({x[0] for x in mm})}, rows {len(R)}, distinct {len(c)}, extra {len(R)-len(c)} | same distinct rows {set(c)==set(base)}, same multiplicities {c==base}, same whole rows, stamps included {e==be}, same order {[sub(r) for r in R]==K} | distinct rows also on an earlier page {sh}')
    print('\n5. TARGET PLAYER-MARKETS'); every={ath(r) for r in I if ath(r)}
    for t in sorted(TARGET):
        P={a:R for (x,a),R in q.items() if x==t}; both=lambda R,w:len({s for r in R for s in sides(r,w) if s in 'OU'}); print(f'  {t}: player-markets {len(P)}; both sides in the opening block {sum(both(R,"open")==2 for R in P.values())}, one {sum(both(R,"open")==1 for R in P.values())}, none {sum(both(R,"open")==0 for R in P.values())}; in the latest block {sum(both(R,"current")==2 for R in P.values())}, {sum(both(R,"current")==1 for R in P.values())}, {sum(both(R,"current")==0 for R in P.values())}; distinct rows each {dict(sorted(Counter(len({sub(r) for r in R}) for R in P.values()).items()))}')
    has={t:{a for x,a in q if x==t} for t in set(T)}; print('   players with any line:',len(every),'| in all three target markets:',len(set.intersection(*[has.get(t,set()) for t in TARGET])),'| by number of the three:',dict(sorted(Counter(sum(a in has.get(t,set()) for t in TARGET) for a in every).items())))
    print('   sources outside this answer'); L=get(B,limit=1000,page=1); print('   list of books:',[(i['provider'].get('name'),'propBets' in i) for i in L['items']])
    for i in L['items']:
        b=str(i['provider'].get('id'))
        if 'propBets' not in i or b=='100': continue
        R,mm=fetch(b,1000); o={t:{ath(r) for r in R if typ(r)==t} for t in TARGET}; print(f"   {i['provider'].get('name')}: rows {len(R)}, target player-markets {sum(map(len,o.values()))}, not in the DraftKings answer {sum(len(o[t]-has.get(t,set())) for t in TARGET)}, DraftKings ones it lacks {sum(len(has.get(t,set())-o[t]) for t in TARGET)}")
if __name__=='__main__':
    try: main()
    except Exception as e: import traceback; print('FAILED',type(e).__name__,'at line',traceback.extract_tb(e.__traceback__)[-1].lineno)
