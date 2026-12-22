import io,contextlib,sys
src=open('experiment/research/selhist.py').read(); pre=src.split("print('sc notna'")[0]; fn='sg=lambda'+src.split('sg=lambda')[1].split('R=[]')[0]
exec(pre.replace("n=mk('nfl'","n=mk('nfl'")); exec(fn); F=pd.read_pickle(S+'p3/sel.pkl'); R=pd.read_pickle(S+'p3/selR.pkl')
print('cells',len(R),'ROI interval above 0:',(R.rlo>0).sum(),'below 0:',(R.rhi<0).sum(),'| accuracy above price, interval clear:',(R.glo>0).sum(),'below:',(R.ghi<0).sum())
print(R[R.glo>0][['sp','cap','st','c','n','acc','exp','gap','glo','roi','rlo','rhi']].round(1).to_string(index=False))
u=R[(R.cap=='None')&(R.c.isin([.1,.2,.3,.4,.5]))]; print('accuracy vs average price across strategies and coverages, correlation',{s:round(np.corrcoef(g.acc,g.exp)[0,1],3) for s,g in u.groupby('sp')}, 'gap range',{s:(round(g.gap.min(),1),round(g.gap.max(),1)) for s,g in u.groupby('sp')})
# opening prices: decided and paid at the first line
q=np.asarray(C.season>=2018)&C.y.notna().values&C.fair.notna().values; M=pd.read_pickle(S+'data/cfb_M.pkl').drop_duplicates('id').set_index('id'); cid=C.id
l_ok=np.isfinite(np.c_[tuple(lo(PC[m]).values for m in mem['cfb'])].mean(1)); cc=C[q&l_ok].reset_index(drop=True); assert len(cc)==len(c_)
c_['ho'],c_['ao']=cc.id.map(M.ho).values.astype(float),cc.id.map(M.ao).values.astype(float); c_['fopen']=cc.id.map(M.fopen).values.astype(float)
for sp,src_ in(('nba',a),('cfb',c_)):
    f=F[F.sp==sp].drop(columns=['ho','ao','fopen'],errors='ignore').reset_index(drop=True); k=['s','slate','y','mk','l']; f=f.merge(src_[k+['ho','ao','fopen']].drop_duplicates(k),on=k,how='left'); f=f[f.ho.notna()&f.ao.notna()&f.fopen.notna()]; 
    if sp=='cfb': f=f[f.sc.notna()]
    dec=lambda v:np.where(v>20,v,v) 
    H=f.ho.values.astype(float); Aw=f.ao.values.astype(float); am=lambda v:np.where(np.abs(v)>=100,np.where(v>0,1+v/100,1+100/np.abs(v)),v); f['ch_']=f.mk; close=f.mk.copy(); f['dh'],f['da']=am(H),am(Aw); f['mk']=f.da/(f.dh+f.da); f['lm']=lo(f.mk); f=f.sort_values(['day','slate']).reset_index(drop=True); print('\n',sp,'decided and paid at the opening line, seasons',sorted(f.s.unique()),'games',len(f),'overround %.3f'%(1/f.dh+1/f.da).mean())
    # model+market refit at the open is not possible without earlier opens: use the close-fitted weights
    for c in(.1,.3,.5):
        for nm in('market consensus','independent (ensemble)','Elo','Signal Score','lower bound'):
            side,rank=ST[nm]; z=side(f); r=rank(f); ok=z.notna()&r.notna(); t=quota(f,r.where(ok,-np.inf),c); t=t[ok[t.index]]; h=z[t.index].values; d=stat(t,h); mv=np.where(h>0,t.ch_-t.mk,t.mk-t.ch_); B=Boot(t.slate.values,B=2000)(mv); print(f'  {c:.0%} {nm:24s} n {d["n"]} right {d["acc"]:.1f} price expects {d["exp"]:.1f} odds {d["odds"]} ROI {d["roi"]:+.1f} [{d["rlo"]:+.1f},{d["rhi"]:+.1f}] line then moved our way {100*B[0]:+.2f} [{100*B[1]:+.2f},{100*B[2]:+.2f}]')
