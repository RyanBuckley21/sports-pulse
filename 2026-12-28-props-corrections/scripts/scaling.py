"""Step 4 divided the 2024-25 gap by 2024-25's own typical miss; step 5 by the training season's. Same bets, both ways. Also adds the frozen extra spread, from examined seasons, to the proposed fit."""
import json,numpy as np,pandas as pd,core as C
from core import *
B=box(); b=project(B); o=eligible(pd.concat([select(raw(y),y,'open') for y in EXAMINED]),b); tr,te=o[(o.season==2024)&(o.book=='DraftKings')],o[o.season==2025]; F=fit(tr)
sd={c:(lambda t:(t.act-t.L).std())(te[(te.mk==c)&(te.act!=te.L)]) for c in K}; print('typical miss: training season',{c:round(F[c][1],3) for c in K},'; evaluation season',{c:round(sd[c],3) for c in K})
for n,G in(('training scale (step 5, correct)',F),('evaluation scale (step 4, a leak)',{c:(F[c][0],sd[c]) for c in K})):
    t=bet(te,G); t['r']=grade(t); print(' ',n,' | '.join(f'>{e}: '+sh(mean(t[t.ev>e].r,t[t.ev>e].date,t[t.ev>e].ath)) for e in TH))
h=b[b.season.isin(EXAMINED)&(b.n>=10)]; A={}
for c in K: mu=np.maximum(h['P_'+c],.15); A[c]=float((((h[c]-mu)**2-mu).sum()/(mu**2).sum()))
p='../evidence/proposed_fit.json'; j=json.load(open(p)); j['extra_spread']=A; json.dump(j,open(p,'w'),indent=1); print('extra spread, examined seasons',{c:round(v,3) for c,v in A.items()})
