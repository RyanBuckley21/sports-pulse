"""Structure only, same game: where are the over and the under, and their prices? Prints field names, value types, market names and counts of
equal or different fields. Never a player, a line value, a price or a time. python fields.py"""
import re
from repeats import *
def leaves(v,p=''):
    if isinstance(v,dict): return [x for k,y in v.items() for x in leaves(y,f'{p}.{k}' if p else k)] or [(p,'{}')]
    if isinstance(v,list): return [x for y in v for x in leaves(y,p+'[]')]
    return [(p,v)]
def kind(v):
    s=str(v); return 'link' if s.startswith('http') else 'time' if re.match(r'\d{4}-\d\d-\d\dT',s) else 'whole number' if re.fullmatch(r'[+-]?\d+',s) else 'decimal number' if re.fullmatch(r'[+-]?\d*\.\d+',s) else 'fraction' if re.fullmatch(r'\d+/\d+','%s'%s) else 'word' if isinstance(v,str) else type(v).__name__
def main():
    I,_=fetch(100,1000); q=defaultdict(list); [q[pm(r)].append(r) for r in I]
    for g,f in(('three target markets',lambda t:t in TARGET),('all other markets',lambda t:t not in TARGET)):
        R=[r for r in I if f(typ(r))]; c=Counter((p,kind(v)) for r in R for p,v in leaves(cut(r,0,1)) ); print(f'{g}, {len(R)} rows: field, kind of value, rows'); [print('  ',p,'|',k,'|',n) for (p,k),n in sorted(c.items())]
    side=re.compile(r'\b(over|under|yes|no)\b',re.I); print('rows with the word over or under (or yes, no) in any field name or value:',sum(bool(side.search(p.replace('.',' ')) or (isinstance(v,str) and not v.startswith('http') and side.search(v))) for r in I for p,v in [(' '.join(x for x,_ in leaves(r)),' '.join(str(y) for _,y in leaves(r) if not str(y).startswith('http')))]),'of',len(I)); print('link options or paths naming a side:',sum(any(isinstance(v,str) and v.startswith('http') and side.search(re.sub('[^a-zA-Z]',' ',v)) for _,v in leaves(r)) for r in I))
    print('\nwhat differs between the two rows of a target player-market'); d=Counter()
    for (t,_),R in q.items():
        if t in TARGET and len(R)==2:
            a,b=[dict(leaves(cut(r,0,1))) for r in R]; d[tuple(sorted(k for k in a.keys()|b.keys() if a.get(k)!=b.get(k)))]+=1
    [print('  ',k,'| player-markets',n) for k,n in d.items()]
    print('rows with a price anywhere (field name with decimal, american, price or value outside target):',{g:sum(any(re.search('decimal|american|fraction|price|odds',p) and v not in('{}',None) and 'ref' not in p for p,v in leaves(r)) for r in I if grp(typ(r))==g) for g in('target','other')})
    n=Counter(sub(r) for r in I); print('the repeated rows: their fields',[(typ(r),[(p,kind(v)) for p,v in leaves(cut(r,1,1))]) for r in {sub(r):r for r in I if n[sub(r)]>1}.values()])
if __name__=='__main__':
    try: main()
    except Exception as e: import traceback; print('FAILED',type(e).__name__,'at line',traceback.extract_tb(e.__traceback__)[-1].lineno)
