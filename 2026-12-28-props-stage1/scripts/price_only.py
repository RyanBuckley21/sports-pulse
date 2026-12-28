"""price-only baseline weights, from the examined seasons already fitted (no choice made)"""
import sys,json; sys.path.insert(0,'../../2026-12-28-props-corrections-2/scripts')
import pandas as pd; from core import *
o=pd.read_pickle('/tmp/d/o2.pkl'); F=fit(played(o),False); G=fit(played(o)); j=json.load(open('../../2026-12-28-props-corrections-2/evidence/proposed_fit.json'))
assert all(abs(G[c][0][2]-j['fit'][c]['projection'])<1e-9 for c in K); j['price_only']={c:dict(constant=float(F[c][0][0]),novig=float(F[c][0][1])) for c in K}; json.dump(j,open('../evidence/frozen_fit.json','w'),indent=1); print(j['price_only'])
