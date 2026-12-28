"""Shared: the games, N1's and its relatives' walk-forward forecasts, closing prices, and a logistic fit with a range by game day. Finished seasons only."""
import sys,warnings; warnings.filterwarnings('ignore'); sys.path.insert(0,'/tmp/w0/nba/src')
import numpy as np,pandas as pd
from wfu import wf_margin,ll
from sklearn.linear_model import Ridge,LogisticRegression
from scipy.stats import norm
ex=lambda z:1/(1+np.exp(-z)); lo=lambda p:np.log(p/(1-p)); S4=['nh','b2b','rest','dn7']; TM=['elo','pts_net']+S4; SE=range(2021,2027)
ARMS={'B':TM+['lst'],'C':TM+['non'],'D':TM+['rep'],'N1':TM+['va_rep','v_rep'],'N2':S4+['v_rep'],'N3':TM+['va_rep'],'N4':TM+['ba_rep','b_rep'],'N5':TM+['oa_rep','da_rep','o_rep','d_rep'],'N6':TM+['va_non','v_non'],'NX':TM+['va_act','v_act']}
X0=pd.read_pickle('/tmp/w0/nba/out/X.pkl'); X0=X0[X0.season<=2026]
def attach(V,M,cols,vals=dict(v=('O','D'))):
    """the study's strength.attach, with the values and minutes passed in"""
    d=X0.set_index('game_id'); m=M[M.game_id.isin(X0.game_id)].copy(); dt=pd.to_datetime(m.game_id.map(d.date)); m['week']=dt-pd.to_timedelta(dt.dt.day_of_week,unit='D'); m['id']=m.id.astype(int); m=m[m.week.isin(set(V.week))]
    new=V[V.id==-1].set_index('week'); j=m.merge(V[V.id!=-1],on=['week','id'],how='left'); miss=j.O.isna()
    for c in('O','D','Ob','Db'): j.loc[miss,c]=j.week[miss].map(new[c])
    sg=np.where(j.team.values==j.game_id.map(d.home).values,1.,-1.); out={}
    for k,cs in vals.items():
        v=j[list(cs)].sum(axis=1).values
        for c in cols: out[f'{k}_{c}']=pd.Series(np.nan_to_num(j[c].values)*v*sg/48).groupby(j.game_id.values).sum()
    return pd.DataFrame(out)
def load():
    W=pd.read_pickle('/tmp/w0/W.pkl'); W=W[W.season<=2026].copy(); assert W.date.max()<'2026-04-20' and (W.ng>=5).all(); return W.reset_index(drop=True)
def forecasts(W,names=ARMS): return {k:wf_margin(W,ARMS[k],list(SE))[0].values for k in names}
def close():
    R=pd.read_pickle('/tmp/k/R.pkl'); return R[R.real&(R.prov!='Opening')]
def logit(Z,y,w=None,b=None):
    w=np.ones(len(y)) if w is None else w; b=np.zeros(Z.shape[1]) if b is None else b.copy()
    for _ in range(30):
        p=ex(Z@b); s=np.linalg.solve((Z.T*(w*p*(1-p)))@Z+1e-9*np.eye(len(b)),Z.T@(w*(y-p))); b+=s
        if abs(s).max()<1e-9: break
    return b
def fit(cols,y,cl,j=2,B=0,ols=False,cl2=None):
    """weight j of y on [1,cols]; robust range by cluster. B>0 adds a percentile range from B resamples of whole clusters"""
    Z=np.c_[(np.ones(len(y)),)+tuple(cols)]
    if ols: b=np.linalg.lstsq(Z,y,rcond=None)[0]; r=y-Z@b; H=Z.T@Z
    else: b=logit(Z,y); p=ex(Z@b); r=y-p; H=(Z.T*(p*(1-p)))@Z
    Hi=np.linalg.inv(H); k=pd.factorize(np.asarray(cl))[0]; g=np.zeros((k.max()+1,Z.shape[1])); np.add.at(g,k,Z*r[:,None]); V=Hi@(g.T@g)@Hi
    se=V[j,j]**.5; o=dict(w=b[j],se=se,z=b[j]/se,lo=b[j]-1.96*se,hi=b[j]+1.96*se,n=len(y))
    if B:
        rg=np.random.default_rng(17); n=k.max()+1; bs=[]
        for _ in range(B):
            c=np.bincount(rg.integers(0,n,n),minlength=n)[k].astype(float); bs.append(np.linalg.lstsq(Z*c[:,None]**.5,y*c**.5,rcond=None)[0][j] if ols else logit(Z,y,c,b)[j])
        o['lo'],o['hi']=np.quantile(bs,[.025,.975])
    return o
show=lambda o,d=2:f"{o['w']:+.{d}f} [{o['lo']:+.{d}f}, {o['hi']:+.{d}f}] z {o['z']:+.1f} n {o['n']}"
