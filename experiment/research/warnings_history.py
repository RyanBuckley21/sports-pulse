import sys; sys.path.insert(0,'experiment/research')
from wfu import *
S='work/'; src=open('experiment/research/selhist.py').read(); exec(src.split("print('sc notna'")[0])
ex=lambda x:1/(1+np.exp(-x)); rng=np.random.default_rng(17)
def ci(d,clu):
    g=pd.DataFrame(dict(d=d,c=clu)).groupby('c').d.agg(['sum','size']); k=rng.integers(0,len(g),(2000,len(g))); b=g['sum'].values[k].sum(1)/g['size'].values[k].sum(1); return np.quantile(b,[.025,.975])
for sp,f in dict(nfl=n,nba=a,cfb=c_).items():
    f=f[f.mk.notna()].copy(); f['p']=ex(f.l); f['pk']=np.where(f.l>0,f.p,1-f.p); f['won']=np.where(f.l>0,f.y,1-f.y); f['mkp']=np.where(f.l>0,f.mk,1-f.mk); f['gap']=f.pk-f.mkp
    clu=f['d'] if 'd' in f else f.index
    if sp=='nfl': print(list(f.columns)[:40])
    q=f.groupby('s').sd.transform(lambda z:z.quantile(.9)); e=(f.ng<(5 if sp=='nba' else 4))
    W={'all':f.pk>0,'market 5+ lower':f.gap>=.05,'market 3-5 lower':(f.gap>=.03)&(f.gap<.05),'market other side':f.mkp<.5,'market 5+ higher':f.gap<=-.05,'early':e,'spread top 10%':f.sd>=q,'spread bottom 10%':f.sd<=f.groupby('s').sd.transform(lambda z:z.quantile(.1))}
    if 'sc' in f: W['production other side']=(f.sc.notna())&(f.side!=np.where(f.l>0,1,0))&(f.sc>0) if set(pd.unique(f.side.dropna()))<= {0,1} else (np.sign(f.side)!=np.sign(f.l))&f.sc.notna(); W['production same side']=~W['production other side']&f.sc.notna()
    for k,m in W.items():
        z=f[m]; 
        if len(z)>20: c=clu[m]; lo1,hi1=ci((z.won-z.pk).values,c.values); lo2,hi2=ci((z.won-z.mkp).values,c.values); print(f'{sp:4s}{k:24s} n {len(z):5d} said {100*z.pk.mean():.1f} won {100*z.won.mean():.1f} gap {100*(z.won-z.pk).mean():+.1f} [{100*lo1:+.1f},{100*hi1:+.1f}] market {100*z.mkp.mean():.1f} won-mkt {100*(z.won-z.mkp).mean():+.1f} [{100*lo2:+.1f},{100*hi2:+.1f}]')
