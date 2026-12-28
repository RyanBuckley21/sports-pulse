"""Added: is 2016-17, which carries the replication, a price problem?"""
from lib import *
X=pd.read_pickle('/tmp/k/X3s.pkl'); X['spr']=-X.sp; R=close(); R=R[R.ok&(R.season==2017)]
for s in range(2017,2021):
    q=X[X.season==s]; e=(q.margin-q.spr); g=close(); g=g[g.ok&(g.season==s)&g.game_id.isin(q.game_id)].groupby('game_id').p.agg(lambda v:v.max()-v.min()); print(s,'games',len(q),'price log loss %.4f'%ll(q.c.values,q.y.values).mean(),'spread rms miss %.2f'%e.std(),'books apart, median %.3f, over 0.10: %d games'%(g.median(),(g>.1).sum()),'| margin',show(fit([q.spr.values,q.x.values],q.margin.values,q.date.values,ols=True)))
q=X[X.season==2017]
for p,d in R.groupby('prov'):
    pp=q.game_id.map(d.set_index('game_id').p).values; k=np.isfinite(pp); sp=-q.game_id.map(d.set_index('game_id').spread).values.astype(float); print(f'  2016-17 {p:22s}',show(fit([lo(pp[k]),q.x.values[k]],q.y.values[k],q.date.values[k])),'log loss %.4f'%ll(pp[k],q.y.values[k]).mean(),'| margin',show(fit([sp[k],q.x.values[k]],q.margin.values[k],q.date.values[k],ols=True)))
