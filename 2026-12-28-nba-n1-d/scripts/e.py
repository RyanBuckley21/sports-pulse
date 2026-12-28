"""Added after seeing A to D (marked as such in the report): is the margin result blowouts, is it the contrast, what would settle it."""
from lib import *
W=pd.read_pickle('/tmp/k/W1b.pkl'); L=pd.read_pickle('/tmp/k/L.pkl'); W['x']=L['N1']-L['D']; W['n']=L['N1']; W['spr']=W.sp; X=pd.read_pickle('/tmp/k/X3s.pkl'); X['v_rep']=np.where(X.era,X.v_rep,X.v_dev); X['spr']=-X.sp
for nm,Q in(('LEAD SEASONS',W),('REPLICATION',X)):
    Q=Q[Q.spr.notna()]; c=lo(Q.c.values); e=(Q.margin-Q.spr).values; da=Q.date.values; x=Q.x.values; print(nm)
    for k in(5,10,15,99): print(f'  miss of the spread capped at {k:2d} points',show(fit([Q.spr.values,x],np.clip(e,-k,k),da,ols=True)))
    q=e!=0; print('  covers the spread (logistic)',show(fit([Q.spr.values[q],x[q]],(e[q]>0)*1.,da[q])))
    print('  N1 alone: winners',show(fit([c,Q.n.values],Q.y.values,da)),'| margin',show(fit([Q.spr.values,Q.n.values],Q.margin.values,da,ols=True)))
    v=(Q.v_rep/Q.v_rep.std()).values; print('  player level alone, per sd: winners',show(fit([c,v],Q.y.values,da),3),'| margin',show(fit([Q.spr.values,v],Q.margin.values,da,ols=True)))
a=X[X.season>2017]; print('REPLICATION without 2016-17 (borrowed shares):',show(fit([lo(a.c.values),a.x.values],a.y.values,a.date.values)),'| margin',show(fit([a.spr.values,a.x.values],a.margin.values,a.date.values,ols=True))); a=X[X.season==2017]; print('2016-17 only (settings never tuned on it): margin',show(fit([a.spr.values,a.x.values],a.margin.values,a.date.values,ols=True)))
w1=fit([lo(X.c.values),X.x.values],X.y.values,X.date.values); q=X[X.sp.notna()]; m1=fit([q.spr.values,q.x.values],q.margin.values,q.date.values,ols=True); z=norm.ppf(.975)+norm.ppf(.8)
for nm,r in(('winners',w1),('margin beside the spread',m1)): print(f'GAMES FOR 80% POWER if the replication size is true, {nm}: {int((z*r["se"]*r["n"]**.5/r["w"])**2)}')
