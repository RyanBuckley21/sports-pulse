import numpy as np,pandas as pd,warnings; warnings.filterwarnings('ignore')
from sklearn.linear_model import LogisticRegression,Ridge
from scipy.stats import norm
ll=lambda p,y:-(y*np.log(np.clip(p,1e-6,1-1e-6))+(1-y)*np.log(np.clip(1-p,1e-6,1-1e-6)))
def wf_logit(D,c,seasons,C=1.,offset=None,win=99):
    """symmetric (no intercept): nh carries home. scaled on training data only"""
    p=pd.Series(np.nan,D.index); co={}
    for s in seasons:
        tr=D[(D.season<s)&(D.season>=s-win)&D.y.notna()]; te=D[D.season==s]; 
        if not len(te): continue
        sd=tr[c].std().replace(0,1); a=tr[c].fillna(0)/sd; b=te[c].fillna(0)/sd
        m=LogisticRegression(C=C,fit_intercept=False).fit(a,tr.y); p[te.index]=m.predict_proba(b)[:,1]; co=dict(zip(c,m.coef_[0]/sd))
    return p,co
def wf_margin(D,c,seasons,alpha=20.,win=99,cap=None):
    """ridge on the score margin, then a one-parameter normal link fitted on training residuals"""
    p=pd.Series(np.nan,D.index); mu=p.copy()
    for s in seasons:
        tr=D[(D.season<s)&(D.season>=s-win)&D.y.notna()]; te=D[D.season==s]
        if not len(te): continue
        sd=tr[c].std().replace(0,1); a=tr[c].fillna(0)/sd; b=te[c].fillna(0)/sd; t=tr.margin if cap is None else tr.margin.clip(-cap,cap)
        m=Ridge(alpha=alpha,fit_intercept=False).fit(a,t); f=m.predict(a); g=LogisticRegression(C=1e4,fit_intercept=False).fit(f[:,None]/10,tr.y); mu[te.index]=m.predict(b); p[te.index]=g.predict_proba(m.predict(b)[:,None]/10)[:,1]
    return p,mu
class Boot:
    def __init__(s,keys,B=4000,seed=17):
        s.k=pd.factorize(keys)[0]; s.N=s.k.max()+1; r=np.random.default_rng(seed); s.i=r.integers(0,s.N,(B,s.N)); s.c=np.bincount(s.k,minlength=s.N)
    def __call__(s,d):
        a=np.bincount(s.k,weights=d,minlength=s.N); b=a[s.i].sum(1)/s.c[s.i].sum(1); m=np.mean(d); se=b.std(); return m,*np.percentile(b,[2.5,97.5]),2*(1-norm.cdf(abs(m)/se)) if se>0 else 1.
def ece(p,y,k=10):
    q=np.maximum(p,1-p); h=np.where(p>.5,y,1-y); b=pd.qcut(q,k,labels=False,duplicates='drop'); return sum(abs(q[b==j].mean()-h[b==j].mean())*(b==j).mean() for j in np.unique(b))
def slope(p,y):
    x=np.log(p/(1-p)); m=LogisticRegression(C=1e6,fit_intercept=False).fit(x[:,None],y); return m.coef_[0][0]
def holm(ps):
    o=np.argsort(ps); n=len(ps); a=np.empty(n); run=0
    for r,i in enumerate(o): run=max(run,min(1,(n-r)*ps[i])); a[i]=run
    return a
