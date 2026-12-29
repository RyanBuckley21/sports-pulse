"""Saved files only, 2022-23 and 2023-24. In the labeled format, does the field the new format uses (odds.decimal.open / .value) hold the same price
as the labeled one (open.over.decimal / current.over.decimal), and does odds.total.open hold the same line? Counts only. python fieldsame.py FOLDER"""
import sys,json,gzip
from collections import Counter,defaultdict
T={'Total Rebounds','Total Assists','Total 3-Point Field Goals'}
def num(v):
    try: return round(float(v),3)
    except (TypeError,ValueError): return None
for f in('nba_2023','nba_2024'):
    R=json.load(gzip.open(f'{sys.argv[1]}/{f}.json.gz')); c=defaultdict(Counter)
    for g,bk in R.items():
        if not isinstance(bk,dict): continue
        for r in bk.get('DraftKings',[]):
            if r['type'] not in T: continue
            for w,k in(('open','open'),('current','value')):
                b=r.get(w) or {}; s=[x for x in('over','under') if x in b]; c['sides named in one row',w][len(s)]+=1; d=(r.get('odds') or {}).get('decimal'); d=num(d.get(k)) if isinstance(d,dict) else None; o=(r.get('odds') or {}).get('total'); o=num(o.get(k)) if isinstance(o,dict) else None
                if len(s)==1: x=num((b[s[0]] or {}).get('decimal')); c['price',w]['missing' if None in(x,d) else 'same' if x==d else 'different']+=1
                t=num((b.get('target') or {}).get('value')); c['line',w]['missing' if None in(t,o) else 'same' if t==o else 'different']+=1
    print(f); [print('   ',*k,dict(v)) for k,v in c.items()]
