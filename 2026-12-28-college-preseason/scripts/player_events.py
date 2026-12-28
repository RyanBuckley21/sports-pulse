import pandas as pd,numpy as np
from multiprocessing import Pool
def prod(s):
    try: d=pd.read_csv('ps/ps_%d.csv'%s,low_memory=False)
    except Exception: d=pd.read_parquet('ps/ps_%d.parquet'%s)
    out=[]
    for k in('completion','incompletion','rush','reception','target','interception_thrown','sack_taken','sack','interception','pass_breakup','fumble_forced'):
        c=k+'_player_id'; 
        if c not in d: continue
        x=d[d[c].notna()]; out.append(pd.DataFrame(dict(season=s,week=x.week.astype(int),game_id=x.game_id,team=x.team,opp=x.opponent,kind=k,pid=pd.to_numeric(x[c],errors='coerce'),play=x.play_id)))
    return pd.concat(out).dropna(subset=['pid'])
def one(s):
    a=prod(s); a['pid']=a.pid.astype('int64'); a.to_parquet('ps/ev_%d.parquet'%s)
    r=pd.read_parquet('rel/cfb_rosters_%d.parquet'%s,columns=['team_id','athlete_id','games_rostered','division']); f=r[r.division=='fbs']; mx=f.groupby('team_id').games_rostered.transform('max')
    g=pd.read_parquet('rel/game_rosters_%d.parquet'%s); 
    return s,len(f)/f.team_id.nunique(),(f.games_rostered==mx).mean(),(f.games_rostered<=mx/2).mean(),a[(a.week<=2)].pid.drop_duplicates().isin(r.athlete_id).mean(),a[a.week>=10].pid.drop_duplicates().isin(r.athlete_id).mean(),len(a),[c for c in g.columns if any(k in c for k in('week','date','played','did','starter','valid','active','reason'))]
if __name__=='__main__':
    with Pool(4) as p:
        for r in p.imap(one,range(2014,2027)): print(r[0],*['%.3f'%x for x in r[1:6]],r[6],r[7] if r[0] in(2016,2025) else '')
