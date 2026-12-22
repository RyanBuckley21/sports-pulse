import sys; sys.path.insert(0,'experiment/research')
from wfu import *
S='work/'; src=open('experiment/research/selhist.py').read(); exec(src.split("print('sc notna'")[0]); ex=lambda x:1/(1+np.exp(-x)); rng=np.random.default_rng(17)
def ci(d,c):
    g=pd.DataFrame(dict(d=d,c=c)).groupby('c').d.agg(['sum','size']); k=rng.integers(0,len(g),(2000,len(g))); return np.quantile(g['sum'].values[k].sum(1)/g['size'].values[k].sum(1),[.025,.975])
for sp,f in dict(nfl=n,nba=a,cfb=c_).items():
    f=f[f.mk.notna()&f.sc.notna()].copy(); print(sp,'side values',f.side.value_counts(dropna=False).to_dict()); f['pk']=np.where(f.l>0,ex(f.l),1-ex(f.l)); f['won']=np.where(f.l>0,f.y,1-f.y); f['mkp']=np.where(f.l>0,f.mk,1-f.mk)
    f=f[f.side.notna()]; o=(f.side==1)!=(f.l>0); d=f['slate']
    for k,m in(('other',o),('same',~o)): z=f[m]; c=ci((z.won-z.pk).values,d[m].values); print('  ',sp,k,len(z),'said %.1f won %.1f [%.1f,%.1f] market %.1f'%(100*z.pk.mean(),100*z.won.mean(),100*c[0],100*c[1],100*z.mkp.mean()))
