"""Replication table: 2016-17 to 2019-20 inputs. No price and no result is read here beyond earlier games."""
import os,sys; os.chdir('/tmp/w0/nba'); sys.path.insert(0,'src'); import lineup as LU; sys.path.insert(0,'/tmp/k'); from lib import *
R0,E=LU.pass1(); R0=R0[R0.season<=2020]; R=R0.copy(); R['b']=LU.bk(R.miss); M=pd.read_pickle('/tmp/w0/nba2/out/minutes.pkl'); M=M[M.game_id.isin(R.game_id)|M.game_id.isin(X0.game_id[X0.season<=2020])]
# no-report shares: 2017-18 on from earlier seasons (the study's `dev`); 2016-17 has none before it, so it borrows 2017-18's three shares
tb=LU.table(R[R.season==2018],None); print('borrowed shares',{k[1]:round(v,3) for k,v in tb.items()},'| own 2016-17',{k[1]:round(v,3) for k,v in LU.table(R[R.season==2017],None).items()}); q=R[R.season==2017]; out=[]
for (g,t),z in q.groupby(['game_id','team'],sort=False): out.append(pd.DataFrame(dict(game_id=g,team=t,id=z.id.values,d17=LU.expected(np.array([tb[('x',b)] for b in z.b])*z.mpg.values))))
M=M.merge(pd.concat(out),on=['game_id','team','id'],how='left'); M['dev']=M.dev.fillna(M.d17)
V=pd.concat([pd.read_pickle('/tmp/w0/nba2/out/v1718.pkl'),pd.read_pickle('/tmp/w0/nba2/out/values.pkl')]); V=V[V.week<'2020-09-01']
f=attach(V,M,('dev','rep','emb'))
J=M.merge(R0[['game_id','team','id','v']],on=['game_id','team','id']); J['x']=J.dev*J.v; a=J.groupby(['game_id','team']).x.sum(min_count=1); e=E.set_index(['game_id','team']).emb; ad=(a-e.reindex(a.index))
X=X0[(X0.season<=2020)&(X0.ng>=5)].merge(f,left_on='game_id',right_index=True,how='left'); hh=lambda c:np.nan_to_num(ad.reindex(pd.MultiIndex.from_arrays([X.game_id,X[c]])).values.astype(float)); X['gs_dev']=hh('home')-hh('away')
D=pd.read_pickle('out/D.pkl').set_index('game_id').rep; X['rep']=X.game_id.map(D); X['era']=X.date>='2018-12-20'
X['va_dev']=X.v_dev-X.v_emb; X['va_rep']=X.v_rep-X.v_emb; X=X.drop(columns=['F','tip']); X.to_pickle('/tmp/k/X3.pkl'); print(X.groupby(['season','era']).size(),X[['gs_dev','v_dev','va_dev','elo','pts_net']].isna().sum().to_dict())
# check against the study's own no-report column where both exist (2019-20 uses the same earlier-season shares only roughly)
n=pd.read_pickle('out/D.pkl').set_index('game_id').non; z=X[X.season==2020]; print('2019-20: corr of dev and the study\'s own no-report value',round(np.corrcoef(z.gs_dev,z.game_id.map(n))[0,1],4))
