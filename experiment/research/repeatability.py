import sys; sys.path.insert(0,'.'); S='work/'
import pandas as pd,numpy as np,pyarrow.parquet as pq
from experiment import nfl,cfb,nba
from concurrent.futures import ProcessPoolExecutor
def one(a):
    sp,y=a
    if sp=='nfl':
        p=pd.read_parquet(S+f'src/nfl/pbp_{y}.parquet',columns=list(nfl._PLAY)); pl=[tuple('' if (v is None or v!=v) else (str(int(v)) if isinstance(v,float) and v==int(v) and c!='epa' else str(v)) for c,v in zip(nfl._PLAY,r)) for r in p.itertuples(index=False,name=None)]; tg,_=nfl.team_games(pl); R=[(k[1],k[0],r) for k,r in tg.items()]; M=[m for m in nfl.METRICS if m!='pts']
    elif sp=='cfb':
        d=pq.read_table(S+f'src/cfb/pbp_{y}.parquet',columns=list(cfb.PLAY)).to_pydict(); tg,_=cfb.team_games(zip(*[d[c] for c in cfb.PLAY])); R=[(k[1],int(k[0]),r) for k,r in tg.items()]; M=[m for m in cfb.METRICS if m!='pts']
    else:
        t=pd.read_parquet(S+f'src/nba/team_{y}.parquet').query('season_type==2').to_dict('records'); R=[(k[1],int(k[0]),r) for k,r in nba.box_rates(t).items()]; M=[m for m in nba.METRICS if m!='pts']
    D=pd.DataFrame([dict(r,_t=t,_g=g) for t,g,r in R]).sort_values(['_t','_g']); D['h']=D.groupby('_t').cumcount()%2; D=D[D.groupby('_t')._g.transform('size')>=8]; Z=D.groupby(['_t','h'])[M].mean(numeric_only=True).unstack(); return sp,y,{m:Z[m][0].astype(float).corr(Z[m][1].astype(float)) for m in M}
if __name__=='__main__':
    J=[('nfl',y) for y in(2021,2022,2023,2024,2025)]+[('cfb',y) for y in(2022,2023,2024,2025)]+[('nba',y) for y in(2022,2023,2024,2025,2026)]
    with ProcessPoolExecutor(4) as e: O=list(e.map(one,J))
    for sp in('nfl','cfb','nba'): Q=pd.DataFrame([r for s,_,r in O if s==sp]); print(sp,Q.mean().sort_values().round(2).to_dict())
