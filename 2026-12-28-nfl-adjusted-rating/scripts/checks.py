"""After scoring. Second calculation from the saved forecasts, how firm the main range is, and a leak test.
python3 checks.py REPO DATA_DIR FORECASTS.csv"""
import sys,os,subprocess,shutil,numpy as np,pandas as pd
REPO,W,FC=sys.argv[1:4]; D=pd.read_csv(FC); y=D.home_won; f=lambda c:-np.log(np.where(y==1,D[c],1-D[c])); d=f('R rating added')-f('production'); print('columns with prices:',[c for c in D if 'market' in c or 'close' in c])
print('recalculated: games',len(D),'production %.4f R %.4f difference %+.4f'%(f('production').mean(),f('R rating added').mean(),d.mean()),'better in',int((pd.Series(d).groupby(D.season).mean()<0).sum()),'of 12'); O=(D.qb_out==1).values
print('quarterback-out games',O.sum(),{c:round(float(f(c)[O].mean()),4) for c in D if c in('production','R rating added') or c[:2] in('Q1','Q2','HI')})
u,i=np.unique(D.season*100+D.week,return_inverse=True); cl=pd.factorize(np.r_[D.season.astype(str)+D.home,D.season.astype(str)+D.away])[0]; h,a=cl[:len(D)],cl[len(D):]
for s in range(1,6):
    g=np.random.default_rng(s); w=g.multinomial(len(u),np.ones(len(u))/len(u),4000)[:,i]; q=np.quantile((w@d)/w.sum(1),[.025,.975]); z=g.multinomial(cl.max()+1,np.ones(cl.max()+1)/(cl.max()+1),4000); w=z[:,h]*z[:,a]; k=np.quantile((w@d)/w.sum(1),[.025,.975]); print('seed',s,'by season-week [%+.4f, %+.4f]'%tuple(q),'by club-season [%+.4f, %+.4f]'%tuple(k))
b=pd.Series(d).groupby(D.season).mean(); print('seasons as 12 single numbers: mean %+.4f, standard error %.4f'%(b.mean(),b.std()/12**.5))
G=pd.read_csv(f'{W}/raw/games.csv',low_memory=False); m=D.merge(G[['season','week','home_team','away_team','home_moneyline','away_moneyline']],left_on=['season','week','home','away'],right_on=['season','week','home_team','away_team'],how='left'); im=lambda o:np.where(o>0,100/(o+100),-o/(-o+100)); x,v=im(m.home_moneyline),im(m.away_moneyline); c=x/(x+v); ok=~np.isnan(c); lc=-np.log(np.where(y==1,c,1-c))
print('not in the plan, log loss by part of season (production, R, close, share of gap recovered):')
for n,k in {'weeks 1-4':D.week<=4,'week 5 on':D.week>4,'QB out':D.qb_out==1,'QB in':D.qb_out==0}.items():
    k=k.values&ok; p,r,z=f('production')[k].mean(),f('R rating added')[k].mean(),lc[k].mean(); print(f'  {n:10s} n {k.sum()} {p:.4f} {r:.4f} {z:.4f} {100*(p-r)/(p-z):.0f}% | part of the total gain {100*d[k].sum()/d.sum():.0f}% | part of the gap still left {100*(f("R rating added")-lc)[k].sum()/(f("R rating added")-lc)[ok].sum():.0f}%')
# leak test: swap every score from 2022 week 10 on for noise. Nothing said before that week's games may move
T=W+'/leak'; shutil.rmtree(T,ignore_errors=True); os.makedirs(T+'/raw')
for n in os.listdir(W+'/raw'): os.symlink(f'{W}/raw/{n}',f'{T}/raw/{n}') if n!='games.csv' else None
os.symlink(W+'/rows.pkl',T+'/rows.pkl'); g=np.random.default_rng(1); k=((G.season>2022)|((G.season==2022)&(G.week>=10)))&G.home_score.notna(); G.loc[k,'home_score']=g.integers(0,60,k.sum()); G.loc[k,'away_score']=g.integers(0,60,k.sum()); G.to_csv(T+'/raw/games.csv',index=False)
subprocess.run([sys.executable,os.path.join(os.path.dirname(os.path.abspath(__file__)),'study.py'),REPO,T,'stage1',T+'/f.csv'],check=True,capture_output=True); L=pd.read_csv(T+'/f.csv'); e=((D.season<2022)|((D.season==2022)&(D.week<=10))).values; dd=(L['R rating added']-D['R rating added']).abs(); print('leak test: largest change before and in that week %.6f (%d games), after it %.4f'%(dd[e].max(),e.sum(),dd[~e].max()))
