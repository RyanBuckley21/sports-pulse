exec(open('/tmp/w/q.py').read().split("if sys.argv[1]=='nfl'")[0])
F=pd.read_csv('/tmp/arch/s/forecasts-2.csv'); F=F[(F.season<=2026)&F.close.notna()&F.N1.notna()&F.D.notna()].reset_index(drop=True); y=F.home_won.values*1.; lo=lambda p:np.log(p/(1-p)); c=lo(F.close.values); cl=F.date.values; L={k:lo(F[k].values) for k in('B','D','N1','N2','N3','N4','N5','N6','N7','NX')}
def fit(X): return logit(np.c_[np.ones(len(y)),X],y,1e-6)
u,i=np.unique(cl,return_inverse=True); byday=[np.where(i==k)[0] for k in range(len(u))]
def ci(cols,j,n=600):
    X=np.c_[(np.ones(len(y)),)+tuple(cols)]; w=logit(X,y,1e-6)[j]; b=[]
    for _ in range(n):
        ix=np.concatenate([byday[k] for k in rng.integers(0,len(u),len(u))]); b.append(logit(X[ix],y[ix],1e-6)[j])
    return '%+.2f [%+.2f, %+.2f] z %.1f'%(w,*np.quantile(b,[.025,.975]),w/np.std(b))
for a,b in(('D','B'),('N1','D'),('N2','D'),('N3','D'),('N4','D'),('N5','D'),('N6','D'),('N7','D'),('N1','B'),('N1','N7'),('NX','N1')): print('close +',a,'-',b,ci([c,L[a]-L[b]],2))
print('close + N1 + D: N1',ci([c,L['N1'],L['D']],2),' D',ci([c,L['N1'],L['D']],3))
for s in range(2021,2027):
    m=(F.season==s).values; X=np.c_[np.ones(m.sum()),c[m],(L['N1']-L['D'])[m]]; w=logit(X,y[m],1e-6); H=(X.T*(lambda p:p*(1-p))(1/(1+np.exp(-X@w))))@X; print(s,'N1-D weight %+.2f se %.2f'%(w[2],np.linalg.inv(H)[2,2]**.5))
d=np.full(len(y),np.nan)
for s in range(2022,2027):
    tr=(F.season<s).values; te=(F.season==s).values; f=lambda X:1/(1+np.exp(-np.c_[np.ones(te.sum()),X[te]]@logit(np.c_[np.ones(tr.sum()),X[tr]],y[tr],1e-6)))
    d[te]=ll(f(np.c_[c,L['N1']-L['D']]),y[te])-ll(f(np.c_[c]),y[te]); print(s,'walk-fwd close+(N1-D) minus close %+.4f'%d[te].mean())
m=~np.isnan(d); print('pooled',boot(d[m],cl[m])); print('sd of N1-D in log odds',(L['N1']-L['D']).std())
