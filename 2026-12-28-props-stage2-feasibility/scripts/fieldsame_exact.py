"""Saved files only: the opening price in the old labeled field against the field the new format uses, UNROUNDED. Counts only. python fieldsame_exact.py FOLDER"""
import sys,json,gzip
from collections import Counter
from sides import number,TARGET
for f in('nba_2023','nba_2024'):
    R=json.load(gzip.open(f'{sys.argv[1]}/{f}.json.gz')); c=Counter(); a=Counter(); big=0; dig=Counter()
    for g,bk in R.items():
        for r in (bk.get('DraftKings',[]) if isinstance(bk,dict) else []):
            if r['type'] not in TARGET: continue
            b=r.get('open') or {}; s=[x for x in('over','under') if x in b]
            if len(s)!=1: c['not one side']+=1; continue
            o=r.get('odds') or {}; get=lambda k:number(o[k].get('open')) if isinstance(o.get(k),dict) else None; x,y=number(b[s[0]].get('decimal')),get('decimal'); p,q=number(b[s[0]].get('american')),get('american')
            c['missing' if None in(x,y) else 'exactly equal' if x==y else 'different']+=1; a['missing' if None in(p,q) else 'exactly equal' if p==q else 'different']+=1
            if None not in(x,y): big=max(big,abs(x-y)); dig[-x.as_tuple().exponent,-y.as_tuple().exponent]+=1
    print(f,'decimal',dict(c),'| largest difference',big,'| decimals stored (old field, new field)',dict(dig.most_common(6)),'| American',dict(a))
