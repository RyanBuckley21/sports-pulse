"""Saved feed files only, no request. Which books and formats do they hold, does any unlabeled DraftKings row carry a side, and does any game hold
the same book labeled too? Counts and field names only; no price, line, player or result printed. python saved.py FOLDER"""
import sys,json,gzip,re
from collections import Counter,defaultdict
def paths(v,p=''):
    if isinstance(v,dict): return [x for k,y in v.items() for x in paths(y,f'{p}.{k}' if p else k)] or [p]
    return [p]
lab=lambda r:any(s in (r.get(w) or {}) for w in('open','current') for s in('over','under'))
for f in('nba_2023','nba_2024','nba_2025','nba_2026','nfl_2023','nfl_2024','nfl_2025'):
    R=json.load(gzip.open(f'{sys.argv[1]}/{f}.json.gz')); n=defaultdict(Counter); both=Counter(); un=defaultdict(list)
    for g,bk in R.items():
        if not isinstance(bk,dict): continue
        has=set()
        for b,its in bk.items():
            T=[r for r in its if r['type'].startswith('Total ')]; k={lab(r) for r in T}
            for x in k: n[b]['labeled' if x else 'unlabeled']+=1
            has|={(b,x) for x in k}
            if False in k: un[b]+=[r for r in T if not lab(r)]
        u={b for b,x in has if not x}; both['games with an unlabeled book']+=bool(u); both['  of them, any labeled book too']+=bool(u) and any(x for _,x in has); both['  of them, the same book labeled too']+=any((b,True) in has for b in u)
    print(f,'games',len(R),'| games by book and format',{b:dict(c) for b,c in n.items()}); print('   ',dict(both))
    for b,I in un.items():
        side=re.compile(r'\b(over|under|side|outcome|selection|label|participant|designation|bet_?slip)\b',re.I); print('    unlabeled',b,'rows',len(I),'fields',dict(Counter(p for r in I for p in paths(r))),'| rows naming a side in any field or value',sum(bool(side.search(re.sub(r'[^A-Za-z]',' ',json.dumps(r)))) for r in I))
