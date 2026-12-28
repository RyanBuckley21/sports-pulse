import sys; sys.path.insert(0,'/tmp/k'); from book import *
R=rows(); R.to_pickle('/tmp/k/R.pkl'); r=R[R.real]
print(R.groupby(['season','prov']).agg(n=('ok','size'),ok=('ok','sum'),explicit=('explicit','sum'),op=('ok_o','sum'),vig=('vig','median'),sp=('spread','count')).to_string())
c=r[r.ok].groupby('game_id').p.median(); F=pd.read_csv('/tmp/orig/nba-player-strength-research.d/nba-player-strength-report/forecasts-2.csv',dtype={'game_id':str}); F=F[F.season<=2026]; e=(F.close-F.game_id.map(c)).abs(); print('filed close vs refetched: n',e.notna().sum(),'max',e.max(),'over 1e-4',(e>1e-4).sum())
print(r[r.ok].groupby(['season','game_id']).p.agg(['size',lambda x:x.max()-x.min()]).groupby('season').describe().round(3).to_string())
