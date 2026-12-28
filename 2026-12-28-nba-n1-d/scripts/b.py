from lib import *; from scipy.optimize import brentq
W=pd.read_pickle('/tmp/k/W1.pkl'); L=pd.read_pickle('/tmp/k/L.pkl'); R=close(); y=W.y.values; day=W.date.values; d=L['N1']-L['D']; s=W.season.values; c=lo(W.c.values); dec=lambda a:np.where(a>0,1+a/100.,1+100/np.abs(a).clip(1))
def test(name,cc,q=None,extra=()):
    q=np.isfinite(np.column_stack([cc]+list(extra))).all(1) if q is None else q; b=fit([c[q],d[q]],y[q],day[q]); r=fit([cc[q]]+[e[q] for e in extra]+[d[q]],y[q],day[q],j=2+len(extra)); l=ll(ex(np.c_[np.ones(q.sum()),cc[q]]@logit(np.c_[np.ones(q.sum()),cc[q]],y[q])),y[q]).mean()
    print(f'{name:44s} {show(r)} | same games, filed close {b["w"]:+.2f} | log loss of this price {l:.4f}')
K=R[R.ok].copy(); h,a=1/dec(K.h.values.astype(float)),1/dec(K.a.values.astype(float)); f=lambda x,z:brentq(lambda k:x**k+z**k-1,.5,3); K['pw']=[x**f(x,z) for x,z in zip(h,a)]; tot=h+a; K['add']=h-(tot-1)/2
g=K.groupby('game_id'); m=lambda col:W.game_id.map(g[col].median()).values.astype(float)
print('B1 alternative closes, 2020-21 to 2025-26'); test('filed close (median, proportional)',c); test('margin removed by the power method',lo(m('pw'))); test('margin removed equally from both sides',lo(m('add').clip(.005,.995)))
gm=W.game_id.map(K.assign(l=lo(K.p)).groupby('game_id').l.mean()).values; test('mean of books in log odds',gm)
S=R[R.spread.notna()&(R.spread.abs()<30)].groupby('game_id').spread.median(); sp=-W.game_id.map(S).values.astype(float); W['sp']=sp; test('spread only',sp)
z=np.sign(c)!=np.sign(sp); print('   games where price and spread name different favorites (both off zero):',int((z&(abs(sp)>1)&(abs(c)>.1)).sum()))
test('price + spread together',c,extra=[sp]); test('price, squared and cubed',c,extra=[c**2*np.sign(c),c**3])
sc=np.column_stack([(s==k)*1. for k in range(2022,2027)]+[(s==k)*c for k in range(2022,2027)]); test('own level and slope each season',c,extra=list(sc.T))
for p in('DraftKings','Caesars Sportsbook (New Jersey)','Unibet','SugarHouse','ESPN BET','MGM','Westgate','Titanbets'): test('only '+p,lo(W.game_id.map(K[K.prov==p].groupby('game_id').p.median()).values.astype(float)))
# every group of books at once, one season at a time: the most the recorded prices can say
PV=K.assign(l=lo(K.p)).pivot_table(index='game_id',columns='prov',values='l'); best=np.full(len(W),np.nan)
for k in range(2021,2027):
    q=s==k; Z=PV.reindex(W.game_id[q]); Z=Z.loc[:,Z.notna().mean()>.8]; Z=Z.sub(c[q],axis=0).fillna(0).values; Z=np.c_[np.ones(q.sum()),c[q],Z,sp[q]-c[q]*6]; Z=np.nan_to_num(Z); H=np.eye(Z.shape[1])*30; H[0,0]=H[1,1]=1e-6; b=np.zeros(Z.shape[1]); b[1]=1
    for _ in range(20): p=ex(Z@b); t=b.copy(); t[:2]=0; b+=np.linalg.solve((Z.T*(p*(1-p)))@Z+H,Z.T@(y[q]-p)-H@t)
    best[q]=Z@b
test('all books + spread, fitted IN sample per season',best)
print('B2 staleness'); sd=W.game_id.map(K.assign(l=lo(K.p)).groupby('game_id').l.agg(lambda x:x.max()-x.min())).values; w=np.polyfit(sp[np.isfinite(sp)],c[np.isfinite(sp)],3); off=abs(c-np.polyval(w,sp))
for nm,v,q0 in(('books apart (2020-21 to 2023-24)',sd,s<=2024),('price unlike spread',off,np.isfinite(off))):
    med=np.nanmedian(v[q0]); 
    for lab,q in(('least half',q0&(v<=med)),('most half',q0&(v>med))): print(f'  {nm:34s} {lab:10s}',show(fit([c[q],d[q]],y[q],day[q])))
for lab,q in(('2020-21 to 2023-24, about ten books',s<=2024),('2024-25 and 2025-26, one book',s>=2025)): print(f'  {lab:45s}',show(fit([c[q],d[q]],y[q],day[q])))
W.to_pickle('/tmp/k/W1b.pkl')
# opening
o=lo(W.game_id.map(R[R.ok_o].groupby('game_id').po.median()).values.astype(float)); q=np.isfinite(o)&(s>=2024); print('OPENING, 2023-24 on: beside the opening',show(fit([o[q],d[q]],y[q],day[q])),'| beside the close, same games',show(fit([c[q],d[q]],y[q],day[q])),'| move toward N1-D (least squares on close-open, with opening)',show(fit([o[q],d[q]],(c-o)[q],day[q],ols=True),3))
