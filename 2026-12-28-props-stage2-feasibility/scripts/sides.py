"""PROTOTYPE for review, not part of any registered file. Which row of an unlabeled pair is the over at the OPENING? Only the feed's own named bet
decides: "22+" points is the over at 21.5. A pair is confirmed when that bet's opening price equals exactly one of its two rows, unrounded, in decimal
AND American form. Row order, the latest price and the size of a price are never used. Anything short of that is left unconfirmed and counted."""
import re
from collections import defaultdict
from decimal import Decimal,InvalidOperation
TARGET={'Total Rebounds':'Rebounds Milestones','Total Assists':'Assists Milestones','Total 3-Point Field Goals':'3-Point Field Goals Milestones'}
FIRST,SECOND='confirmed: the first row is the over','confirmed: the second row is the over'
WHY=['not exactly two rows','a row without a complete opening price or line','two opening lines','two rows priced alike','no milestone for this player and market','no milestone at this threshold','a milestone at this threshold has no complete opening price','conflicting milestones at this threshold','the milestone equals neither row']
def number(v):
    if v is None or isinstance(v,(bool,dict,list)): return None
    try: d=Decimal(str(v))
    except InvalidOperation: return None
    return d if d.is_finite() else None
def price(r):
    """the opening price as (decimal, American), both complete and possible, or None"""
    o=r.get('odds') if isinstance(r.get('odds'),dict) else {}; get=lambda k:number(o[k].get('open')) if isinstance(o.get(k),dict) else None; d,a=get('decimal'),get('american')
    return (d,a) if d is not None and a is not None and d>1 and abs(a)>=100 else None
def target(r,k):
    t=(r.get('open') or {}).get('target') if isinstance(r.get('open'),dict) else None; return t.get(k) if isinstance(t,dict) else None
def threshold(m):
    z=re.fullmatch(r'\s*(\d+)\+\s*',str(target(m,'displayValue') or '')); return Decimal(z[1])-Decimal('0.5') if z else None
def side(P,M):
    """P: every row of one player and target market. M: every milestone row of the same player and statistic. Returns one status."""
    if len(P)!=2: return WHY[0]
    q=[price(r) for r in P]; L=[number(target(r,'value')) for r in P]
    if None in q or None in L: return WHY[1]
    if L[0]!=L[1]: return WHY[2]
    if q[0][0]==q[1][0] or q[0][1]==q[1][1]: return WHY[3]
    if not M: return WHY[4]
    H=[price(m) for m in M if threshold(m)==L[0]]
    if not H: return WHY[5]
    if None in H: return WHY[6]
    if len(set(H))>1: return WHY[7]
    return FIRST if H[0]==q[0] else SECOND if H[0]==q[1] else WHY[8]
def game(rows):
    """{(market, player): (status, its rows)} for EVERY player with a row in a target market, milestone or not"""
    q=defaultdict(list)
    for r in rows:
        a=(r.get('athlete') or {}).get('$ref'); t=(r.get('type') or {}).get('name')
        if a: q[t,a.split('?')[0]].append(r)
    return {(t,a):(side(P,q.get((TARGET[t],a),[])),P) for (t,a),P in q.items() if t in TARGET}
