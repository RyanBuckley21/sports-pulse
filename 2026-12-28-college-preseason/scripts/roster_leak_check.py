import pandas as pd,numpy as np
# who is on the season-S roster file but never appears, and who appears but is missing
for s in(2016,2018,2019,2021,2023,2024,2025,2026):
    r=pd.read_parquet('rel/cfb_rosters_%d.parquet'%s,columns=['team_id','athlete_id','games_rostered','division','position_abbreviation']); f=r[r.division=='fbs']
    a=pd.read_parquet('ps/ev_%d.parquet'%s); p=pd.read_parquet('ps/ev_%d.parquet'%(s-1)); own={'completion','incompletion','rush','reception','target','interception_thrown'}
    # last-season quarterbacks/rushers/receivers with volume who are on some roster this season, by whether they ever played this season
    q=p[p.kind.isin(own)].groupby('pid').size(); big=q[q>=60].index
    on=pd.Index(big).isin(r.athlete_id); pl=pd.Index(big).isin(a.pid); early=set(a[a.week<=3].pid); late=set(a[a.week>=9].pid)
    ev=a[a.kind.isin(own)]; e=ev[ev.week<=3].groupby('pid').size(); e=e[e>=15].index; gone=[x for x in e if x not in late]; stay=[x for x in e if x in late]
    ids=set(r.athlete_id)
    print(s,'heavy S-1 users',len(big),'on S file %.3f'%on.mean(),'| on file but no S play %.3f'%((on&~pl).sum()/on.sum()),'| S play but not on file %.3f'%((~on&pl).sum()/max(1,pl.sum())),'| early users missing: vanished later %.3f (%d) vs stayed %.3f (%d)'%(np.mean([x not in ids for x in gone]),len(gone),np.mean([x not in ids for x in stay]),len(stay)))
