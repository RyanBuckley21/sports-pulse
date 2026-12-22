from wfu import *
S='work/'; lo=lambda p:np.log(p/(1-p)); ex=lambda x:1/(1+np.exp(-x))
N,PN,_=pd.read_pickle(S+'data/nfl_P.pkl'); PN['challenger']=ex((lo(PN['core, margin regression'])+lo(PN['everything, logistic L2'])+lo(PN['gradient boosting, everything']))/3)
C,PC,_=pd.read_pickle(S+'data/cfb_P.pkl'); PC['challenger']=PC['ensemble: core, everything, boosting']; B_,PB,_=pd.read_pickle(S+'data/nba_P.pkl'); PB['challenger']=PB['ensemble: core, everything, boosting']
fr=[pd.DataFrame(dict(sport='nfl',id=N.gid,ch=PN['challenger'],core=PN['core, margin regression'],elo=PN['Elo + QB out'],elo0=PN['Elo + home'],pfix=N.p_fix,pserv=N.p_served,yy=N.y,pick_new=N.pick_new,h=N.home,a=N.away,s=N.season)),pd.DataFrame(dict(sport='cfb',id=C.id,ch=PC['challenger'],core=PC['core, margin regression'],elo=PC['Elo + home'],elo0=PC['Elo + home'],yy=C.y,s=C.season)),pd.DataFrame(dict(sport='nba',id=B_.game_id.astype('Int64').astype(str),ch=PB['challenger'],core=PB['core + last-game absences'],elo=PB['Elo + home'],elo0=PB['Elo + home'],yy=B_.y,s=B_.season,prod=B_.L))]
X=pd.concat(fr); X=X[X.s>=2026].drop_duplicates(['sport','id'])
D=pd.read_pickle(S+'data/D.pkl'); D=D.merge(X,on=['sport','id'],how='left'); print('468 joined',len(D),'missing',D.yy.isna().groupby(D.sport).sum().to_dict(), D[D.yy.isna()].id.tolist()[:12]); 
D['hw']=np.where(D.home,D.won,1-D.won); print('result agreement',(D.hw==D.yy)[D.yy.notna()].mean())
D['mkh']=np.where(D.home,D.fair,1-D.fair); dh=np.where(D.home,D.dec,np.nan)
# both sides' decimals: recover other side from fair and vig
oth=1/((1+D.vig)-1/D.dec); D['dh']=np.where(D.home,D.dec,oth); D['da']=np.where(D.home,oth,D.dec)
D['prod_h']=D.home.astype(bool); D['mk_h']=D.mkh>.5
D.to_pickle(S+'data/D468.pkl')
def row(nm,side,z):
    ok=side.notna(); s=side[ok].astype(bool); q=z[ok]; w=np.where(s,q.hw,1-q.hw); pr=np.where(s,q.mkh,1-q.mkh); d=np.where(s,q.dh,q.da); pn=np.where(w==1,d-1,-1); B=Boot(q.clu+q.sport); r=B(pn); g=B(w-pr); dg=np.nan
    print(f'  {nm:26s} n {len(q):3d} right {int(w.sum()):3d} = {100*w.mean():.1f}% market says {100*pr.mean():.1f}% gap {100*g[0]:+.1f} [{100*g[1]:+.1f},{100*g[2]:+.1f}] ROI {100*r[0]:+.1f}% [{100*r[1]:+.1f},{100*r[2]:+.1f}]'); return w
for nm,z in [('ALL',D),*[(s,D[D.sport==s]) for s in('nfl','cfb','nba')]]:
    print(nm); w=row('production',z.prod_h,z); f=row('market favourite',z.mk_h,z); e=z.elo.where(z.elo.isna(),(z.elo>.5)).astype(object); row('Elo',e.where(z.elo.notna()),z); c=z.ch.where(z.ch.isna(),(z.ch>.5)).astype(object); row('challenger ensemble',c.where(z.ch.notna()),z)
    df=(z.prod_h!=z.mk_h); print('   production on underdogs',df.sum(),'won',int(w[df.values].sum()),'| favourite there won',int(f[df.values].sum()),'expected dog wins at market %.1f'%(np.where(z.prod_h,z.mkh,1-z.mkh)[df.values].sum()))
    b=Boot(z.clu+z.sport)(w-f); print('   production minus favourite, accuracy %+.2fpp [%+.2f,%+.2f]'%(100*b[0],100*b[1],100*b[2]))
z=D[D.sport=='nfl']; same=(z.pick_new==np.where(z.prod_h,z.h,z.a)); print('NFL corrected production on its 81: still picked',z.pick_new.notna().sum(),'same side',same.sum(),'dropped',z.pick_new.isna().sum(),'flipped',(z.pick_new.notna()&~same).sum()); k=z.pick_new.notna()&same; print(' kept won',int(z.won[k].sum()),k.sum(),'dropped won',int(z.won[z.pick_new.isna()].sum()),z.pick_new.isna().sum()); row('corrected win model side',(z.pfix>.5),z); row('win model as served',(z.pserv>.5),z)
# comparable coverage from the same pool
st=pd.read_pickle(S+'data/store.pkl'); st=st[st.hml.notna()&st.aml.notna()&(st.off!=True)].copy(); am=lambda a:np.where(a>0,1+a/100,1+100/np.abs(a)); st['dh'],st['da']=am(st.hml.astype(float)),am(st.aml.astype(float)); st['mkh']=st.da/(st.dh+st.da); st['id']=st.id.astype(str); st=st.merge(X,on=['sport','id']); st['date']=pd.to_datetime(st.start,utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d'); st=st[st.yy.notna()&st.ch.notna()]
lim=D.groupby('sport').date.agg(['min','max']); st=st[[lim.loc[s,'min']<=d<=lim.loc[s,'max'] for s,d in zip(st.sport,st.date)]]; print('\npool of priced decided games in the same dates',st.groupby('sport').size().to_dict(),'of the 468 in it',D.merge(st[['sport','id']],on=['sport','id']).groupby('sport').size().to_dict())
rows=[]
for s in('nfl','cfb','nba'):
    p=st[st.sport==s]; d=D[(D.sport==s)&D.id.isin(p.id)]; n=len(d); print(s,'same count',n,'of',len(p)); w=d.won; pr=np.where(d.home,d.mkh,1-d.mkh); print(f'   production          right {int(w.sum())} {100*w.mean():.1f}% ROI {100*d.pnl.mean():+.1f}%'); rows.append(('production',s,w.sum(),n,d.pnl.sum(),pr.sum()))
    for nm,c in(('market','mkh'),('Elo','elo'),('challenger','ch')):
        t=p.assign(a=(p[c]-.5).abs()).nlargest(n,'a'); h=t[c]>.5; w=np.where(h,t.yy,1-t.yy); q=np.where(h,t.mkh,1-t.mkh); dd=np.where(h,t.dh,t.da); pn=np.where(w==1,dd-1,-1); print(f'   {nm:19s} right {int(w.sum())} {100*w.mean():.1f}% ROI {100*pn.mean():+.1f}% market says {100*q.mean():.1f}% overlap with production {t.id.isin(d.id).sum()}'); rows.append((nm,s,w.sum(),n,pn.sum(),q.sum()))
R=pd.DataFrame(rows,columns='m s w n u q'.split()).groupby('m')[['w','n','u','q']].sum(); R['acc']=R.w/R.n; R['roi']=R.u/R.n; R['mk']=R.q/R.n; print(R.round(3))
