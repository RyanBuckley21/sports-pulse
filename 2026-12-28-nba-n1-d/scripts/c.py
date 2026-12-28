from lib import *
W=pd.read_pickle('/tmp/k/W1b.pkl'); L=pd.read_pickle('/tmp/k/L.pkl'); y=W.y.values; day=W.date.values; c=lo(W.c.values); d=L['N1']-L['D']; one=np.ones(len(y))
# ---- C1
p=ex(np.c_[one,c]@logit(np.c_[one,c],y)); v=p*(1-p); A=np.c_[one,c]; AH=np.linalg.inv((A.T*v)@A)
def prep(x): r=x-A@(AH@((A.T*v)@x)); return r/np.sqrt((r*r*v).sum())
D_=lambda a,b:prep(L[a]-L[b]); twelve=[D_(*q) for q in(('D','B'),('N1','D'),('N2','D'),('N3','D'),('N4','D'),('N5','D'),('N6','D'),('N7','D'),('N1','B'),('N1','N7'),('NX','N1'))]+[prep(L['N1'])]
nl=['B','C','D','N1','N2','N3','N4','N5','N6','N7']; wide=[D_(a,b) for i,a in enumerate(nl) for b in nl[i+1:]]+[prep(L[a]) for a in nl]
rg=np.random.default_rng(17); Y=(rg.random((20000,len(y)))<p).astype(np.float32); Y=Y-p.astype(np.float32); obs=abs((y-p)@D_('N1','D'))
for nm,f in(('the 12 looks',twelve),(f'all {len(wide)} non-leaking contrasts and single forecasts',wide)):
    F_=np.column_stack(f); o=abs((y-p)@F_); mx=abs(Y@F_.astype(np.float32)).max(1); print(f'C1 {nm}: score z of N1-D {obs:.2f}, largest in family {o.max():.2f}; 20,000 fair-price worlds reach N1-D\'s in {(mx>=obs).mean():.4f} | 95% bar {np.quantile(mx,.95):.2f}')
one1=abs(Y@D_('N1','D').astype(np.float32)); print('   N1-D alone',(one1>=obs).mean()); gap=(ll(ex(L['N1']),y)-ll(ex(L['D']),y)).mean()+((p-0*p)*0).mean()
ident=-((y-W.c.values)*d).mean(); xe=lambda q,m:-(m*np.log(q)+(1-m)*np.log(1-q)); print('   identity: (N1-D on results) - (N1-D market-scored) = %+.5f ; -mean((y-close)(N1-D)) = %+.5f'%(gap-(xe(ex(L['N1']),W.c.values)-xe(ex(L['D']),W.c.values)).mean(),ident))
# ---- C2
def within(yy,mm,cc,dd,cl):
    Z=np.zeros((len(yy),8)); 
    for i,k in enumerate((0,1)): q=yy==k; Z[q,4*i:4*i+4]=np.c_[np.ones(q.sum()),cc[q],cc[q]**2,cc[q]**3]
    return fit(list(Z[:,1:].T),mm,cl,j=8,ols=True) if False else ols8(Z,dd,mm,cl)
def ols8(Z,dd,mm,cl):
    Z=np.c_[Z,dd]; b=np.linalg.lstsq(Z,mm,rcond=None)[0]; r=mm-Z@b; Hi=np.linalg.inv(Z.T@Z); k=pd.factorize(cl)[0]; g=np.zeros((k.max()+1,9)); np.add.at(g,k,Z*r[:,None]); se=(Hi@(g.T@g)@Hi)[8,8]**.5; return dict(w=b[8],se=se,z=b[8]/se,lo=b[8]-1.96*se,hi=b[8]+1.96*se,n=len(mm))
def expect(yy,cc,dd,cl,w,n=300,sig=12.5):
    # worlds where the lead is true at weight w: mean z of the within-winner test and of the plain margin test
    rg=np.random.default_rng(5); q=norm.ppf(ex(cc+w*(dd-dd.mean())))*sig; a=[];b=[]
    for _ in range(n): m=q+rg.normal(0,sig,len(q)); a.append(within((m>0).astype(float),m,cc,dd,cl)['z']); b.append(fit([cc,cc**2,cc**3,dd],m,cl,j=4,ols=True)['z'])
    return np.mean(a),np.mean(b)
m=W.margin.values; r=within(y,m,c,d,day); a=fit([c,c**2,c**3,d],m,day,j=4,ols=True); print('C2 margin given the winner, points per unit of N1-D:',show(r),'one-sided p %.3f'%norm.sf(r['z'])); print('   whole margin',show(a),'| with the spread as the price',show(fit([W.sp.fillna(6*W.c.map(lo)).values,d],m,day,j=2,ols=True)))
print('   expected z if the lead is true: full size (within winner, whole margin) %.2f %.2f | half size %.2f %.2f'%(expect(y,c,d,day,.33)+expect(y,c,d,day,.165)))
# ---- C3
X=pd.read_pickle('/tmp/k/X3.pkl'); T=load(); T=T[T.season>=2021]; R=close(); R=R[R.ok&(R.season<=2020)]; X['c']=X.game_id.map(R.groupby('game_id').p.median()); X=X.merge(R[R.spread.notna()&(R.spread.abs()<30)].groupby('game_id').spread.median().rename('sp'),left_on='game_id',right_index=True,how='left')
def cross(cols,ap):
    sd=T[cols].std(); mm=Ridge(alpha=20.,fit_intercept=False).fit(T[cols].fillna(0)/sd,T.margin); g=LogisticRegression(C=1e4,fit_intercept=False).fit(mm.predict(T[cols].fillna(0)/sd)[:,None]/10,T.y); return (mm.predict(ap.fillna(0).values/sd.values)[:,None]/10@g.coef_.T)[:,0]
N1=cross(ARMS['N1'],X[ARMS['N1']]); D=cross(ARMS['D'],X[ARMS['D']]); N6=cross(ARMS['N6'],X[TM+['va_dev','v_dev']]); C=cross(ARMS['C'],X[TM+['gs_dev']]); e=X.era.values; X['n']=np.where(e,N1,N6); X['d']=np.where(e,D,C); X['x']=X.n-X.d; X['x_nr']=N6-C
print('replication games',len(X),'without a price',X.c.isna().sum(),X[X.c.isna()].groupby('season').size().to_dict()); X=X[X.c.notna()].reset_index(drop=True); X.to_pickle('/tmp/k/X3s.pkl'); yy=X.y.values; cc=lo(X.c.values); x=X.x.values; dd=X.date.values
print('   log loss: price %.4f N %.4f D %.4f | sd of the contrast %.3f (lead seasons %.3f)'%(ll(X.c.values,yy).mean(),ll(ex(X.n.values),yy).mean(),ll(ex(X.d.values),yy).mean(),x.std(),d.std()))
r=fit([cc,x],yy,dd,B=2000); print('C3 PRIMARY pooled weight',show(r),'one-sided p %.3f'%norm.sf(r['z']))
for lab,q in [('with reports, N1-D',e[X.index] if len(e)==len(X) else X.era.values),('before reports, N6-C',~X.era.values)]+[(f'{s-1}-{s%100}',(X.season==s).values) for s in range(2017,2021)]+[('without the bubble',(X.date<'2020-07-01').values)]: print('   ',lab,show(fit([cc[q],x[q]],yy[q],dd[q])))
print('    N6-C on all replication games',show(fit([cc,X.x_nr.values],yy,dd))); mm=X.margin.values
a=fit([cc,cc**2,cc**3,x],mm,dd,j=4,ols=True); w=within(yy,mm,cc,x,dd); print('   margin version',show(a),'one-sided p %.3f'%norm.sf(a['z']),'| margin given the winner',show(w)); print('   expected z at full size (within winner, margin) %.2f %.2f, half %.2f %.2f'%(expect(yy,cc,x,dd,.33)+expect(yy,cc,x,dd,.165)))
print('   difference from the lead: z %.2f'%((fit([c,d],y,day)['w']-r['w'])/np.hypot(fit([c,d],y,day)['se'],r['se'])))
al=fit([np.r_[c,cc],np.r_[d,x]],np.r_[y,yy],np.r_[day,dd]); print('   all ten seasons pooled (includes the seasons that suggested it)',show(al))
