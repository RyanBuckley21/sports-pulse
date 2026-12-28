"""D2: what it would be worth. Hypothetical: recorded closing prices, nobody was offered them."""
from lib import *
W=pd.read_pickle('/tmp/k/W1b.pkl'); L=pd.read_pickle('/tmp/k/L.pkl'); y=W.y.values; s=W.season.values; day=W.date.values; c=lo(W.c.values); d=L['N1']-L['D']; m=W.margin.values; sp=W.sp.values
from wfu import Boot
bt=lambda x,k:'%+.4f [%+.4f, %+.4f]'%Boot(k,B=4000)(x)[:3]
R=close(); K=R[R.ok].copy(); dec=lambda a:np.where(a>0,1+a/100.,1+100/np.abs(a)); K['dh'],K['da']=dec(K.h.values.astype(float)),dec(K.a.values.astype(float)); g=K.groupby('game_id'); mh,ma,bh,ba=(W.game_id.map(getattr(g[a],f)()).values for a,f in(('dh','median'),('da','median'),('dh','max'),('da','max')))
X=pd.read_pickle('/tmp/k/X3s.pkl')
print('sd of the shift the lead puts on the price, chance points: %.2f; at half weight %.2f'%(100*(ex(c+.33*(d-d.mean()))-ex(c)).std(),50*(ex(c+.33*(d-d.mean()))-ex(c)).std()))
def wf(prior):
    q=np.full(len(y),np.nan); q0=q.copy()
    for k in range(2021 if prior else 2022,2027):
        tr=s<k; te=s==k; C=np.r_[lo(X.c.values),c[tr]] if prior else c[tr]; D=np.r_[X.x.values,d[tr]] if prior else d[tr]; Y=np.r_[X.y.values,y[tr]] if prior else y[tr]
        q[te]=ex(np.c_[np.ones(te.sum()),c[te],d[te]]@logit(np.c_[np.ones(len(Y)),C,D],Y)); q0[te]=ex(np.c_[np.ones(te.sum()),c[te]]@logit(np.c_[np.ones(len(Y)),C],Y))
    return q,q0
for nm,pr in(('fitted on earlier seasons from 2020-21',False),('fitted on every earlier season from 2016-17 (added after seeing C3)',True)):
    q,q0=wf(pr); u=np.isfinite(q); print(nm,'| games',u.sum(),'| log loss minus recalibrated close',bt((ll(q,y)-ll(q0,y))[u],day[u]),'| minus close as it stands',bt((ll(q,y)-ll(W.c.values,y))[u],day[u]))
    for lab,h,a in(('median recorded price',mh,ma),('best of the recorded books',bh,ba)):
        eh,ea=q*h-1,(1-q)*a-1; b=np.where(eh>=ea,1,0); e=np.maximum(eh,ea); r=np.where(b==1,np.where(y==1,h-1,-1),np.where(y==0,a-1,-1))
        for th in(0,.02):
            z=u&(e>th); print(f'   moneyline, {lab}, expected return over {th:.0%}: {z.sum()} bets, return',bt(r[z],day[z]) if z.sum()>30 else '')
print('SPREAD: root mean squared miss %.2f, bias %+.2f'%(np.sqrt(np.nanmean((m-sp)**2)),np.nanmean(m-sp)))
# against the spread, walk-forward: predicted miss of the spread from earlier seasons only
p=np.full(len(y),np.nan)
for k in range(2022,2027): tr=(s<k)&np.isfinite(sp); te=s==k; b=np.linalg.lstsq(np.c_[np.ones(tr.sum()),d[tr]],(m-sp)[tr],rcond=None)[0]; p[te]=np.c_[np.ones(te.sum()),d[te]]@b
u=np.isfinite(p)&np.isfinite(sp)&(m!=sp); w=np.where(p>0,m>sp,m<sp)*1.
for th in(0,.5,1,1.5): z=u&(abs(p)>th); print(f'   predicted miss over {th}: {z.sum()} games, right side {100*w[z].mean():.1f}% of the time, range',bt(w[z],day[z]),'(52.4% breaks even at -110)',{int(k):(round(100*w[z&(s==k)].mean(),1),int((z&(s==k)).sum())) for k in range(2022,2027)})
xs=X[X.sp.notna()]; b=np.linalg.lstsq(np.c_[np.ones(len(d)),d],np.nan_to_num(m-sp),rcond=None)[0]; e=b[0]+b[1]*xs.x.values; mm=(xs.margin+xs.sp).values; w2=np.where(e>0,mm>0,mm<0)*1.
for th in(0,.5,1,1.5): z=(abs(e)>th)&(mm!=0); print(f'   REPLICATION seasons 2016-17 to 2019-20, weights from the lead seasons, over {th}: {z.sum()} games, right side {100*w2[z].mean():.1f}%, range',bt(w2[z],xs.date.values[z]))
r=fit([-xs.sp.values,xs.x.values],xs.margin.values,xs.date.values,ols=True); print('   replication margin beside the spread',show(r))
