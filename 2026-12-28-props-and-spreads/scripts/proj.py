"""Projections from a player's earlier games only. Settings for B2 chosen on 2022-23 box scores, no price in sight."""
import numpy as np,pandas as pd,itertools
from step1 import box
C=['points','rebounds','assists','three_point_field_goals_made','pra']
def build(b):
    b=b.sort_values(['ath','t']).reset_index(drop=True); g=b.groupby('ath',sort=False)
    b['n']=g.cumcount(); gs=b.groupby(['ath','season'],sort=False)
    for c in C: b['B0_'+c]=gs[c].transform(lambda x:x.shift().expanding().mean()); b['B1_'+c]=g[c].transform(lambda x:x.shift().rolling(10,min_periods=1).mean())
    return b
def ew(b,x,hl):
    """decayed sum of earlier games"""
    a=.5**(1/hl); st=b.ath.values!=np.r_[[''],b.ath.values[:-1]]; o=np.zeros(len(b)); s=0.
    v=x if isinstance(x,np.ndarray) else x.values
    for i in range(len(b)):
        if st[i]: s=0.
        o[i]=s; s=a*s+v[i]
    return o
def b2(b,hm,hr,k,cs=C):
    one=np.ones(len(b)); m=b.minutes.values.astype(float); em=ew(b,m,hm)/np.maximum(ew(b,one,hm),1e-9); wm=ew(b,m,hr); P={}
    for c in cs:
        lg=b.groupby('season')[c].sum()/b.groupby('season').minutes.sum(); lg=b.season.map(lambda s:lg.get(s-1,lg.iloc[0])).values if b.season.nunique()>1 else lg.iloc[0]
        P[c]=em*(ew(b,b[c].values.astype(float),hr)+k*lg)/(wm+k)
    return P,em
if __name__=='__main__':
    b=build(box((2023,))); ok=(b.n>=5).values; best={}
    for hm,hr,k in itertools.product((4,8,16),(10,25,60),(50,150,400)):
        P,_=b2(b,hm,hr,k); e={c:np.mean((b[c].values[ok]-P[c][ok])**2) for c in C}; best[hm,hr,k]=e
    T=pd.DataFrame(best).T; print('2022-23, squared miss, best settings (minutes half-life, rate half-life, pull in minutes)');
    for c in C: print(c,T[c].idxmin(),round(T[c].min(),3),'B1',round(np.mean((b[c]-b['B1_'+c])[ok]**2),3),'B0',round(np.mean((b[c]-b['B0_'+c])[ok]**2),3))
    z=(T/T.min()).mean(axis=1); print('one setting for all:',z.idxmin())
