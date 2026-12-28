"""Question 1: is the stored line a pre-game line? NBA 2023-24 and 2024-25 only."""
import pandas as pd,numpy as np
MK={'Total Points':'points','Total Rebounds':'rebounds','Total Assists':'assists','Total 3-Point Field Goals':'three_point_field_goals_made','Total Points, Rebounds, and Assists':'pra'}
def box(ys):
    b=pd.concat([pd.read_parquet(f'/tmp/d/pb{y}.parquet') for y in ys]); b=b[b.season_type==2].copy()
    for c in ['minutes','points','rebounds','assists','three_point_field_goals_made','three_point_field_goals_attempted','field_goals_attempted','free_throws_attempted']: b[c]=pd.to_numeric(b[c],errors='coerce')
    b['pra']=b.points+b.rebounds+b.assists; b['game']=b.game_id.astype(str); b['ath']=b.athlete_id.astype(int).astype(str); b['t']=pd.to_datetime(b.game_date_time,utc=True); b['date']=pd.to_datetime(b.game_date)
    n=b[b.minutes>0].groupby('game').ath.size(); return b[b.game.isin(n[n>=14].index)&(b.minutes>0)].drop_duplicates(['game','ath'])
def graded(ys=(2024,2025),L=None):
    L=pd.read_pickle('/tmp/d/lines.pkl') if L is None else L; L=L[(L.lg=='nba')&L.season.isin(ys)&L.type.isin(MK)]; assert max(ys)<=2025
    b=box(ys); C=['points','rebounds','assists','three_point_field_goals_made','pra']
    m=L.merge(b[['game','ath','t','date','minutes','home_away','team_abbreviation','opponent_team_abbreviation']+C],on=['game','ath']); m['mk']=m.type.map(MK)
    m['act']=m[C].to_numpy()[np.arange(len(m)),[C.index(x) for x in m.mk]]; m['real']=pd.to_datetime(m.stamp,utc=True)-pd.Timedelta(hours=3); m['late']=(m.real-m.t).dt.total_seconds()/60
    return m
if __name__=='__main__':
    m=graded(); print('graded rows',len(m),'\nminutes from scheduled start to the stamp (3h label error removed):'); print(m.groupby(['season','book']).late.describe(percentiles=[.05,.25,.5,.75,.95]).round(0).to_string())
    m['mv']=m.line-m.oline; m['when']=pd.cut(m.late,[-1e9,0,20,60,1e9],labels=['before start','0-20 min','20-60','later'])
    def f(g):
        z=g[(g.mv!=0)&g.mv.notna()]; r=z.act-z.oline; s=np.dot(z.mv,r)/np.dot(z.mv,z.mv) if len(z) else np.nan
        return pd.Series(dict(n=len(g),moved=len(z),mean_abs_move=z.mv.abs().mean(),slope=s,mae_open=(z.act-z.oline).abs().mean(),mae_cur=(z.act-z.line).abs().mean(),all_open=(g.act-g.oline).abs().mean(),all_cur=(g.act-g.line).abs().mean()))
    pd.set_option('display.width',200)
    print('\nslope of (actual-open) on (current-open): 1 = an honest later line, far above 1 = it saw the game'); print(m[m.mk.isin(['points','rebounds','assists'])].groupby(['mk','season','book']).apply(f,include_groups=False).round(2).to_string()); print(m[m.mk=='points'].groupby(['season','book','when'],observed=True).apply(f,include_groups=False).round(2).to_string())
    for a,b in(('p','p_u'),('op','op_u')):
        o,u=1/m[a],1/m[b]; q=o/(o+u); w=m[(q>.05)&(q<.95)]; q=q[w.index]; y=(w.act>w.line if a=='p' else w.act>w.oline); k=(w.act!=(w.line if a=='p' else w.oline)); w,q,y=w[k],q[k],y[k]
        print('\nover: said against happened,',a); print(pd.DataFrame(dict(b=pd.cut(q,[0,.35,.45,.48,.5,.52,.55,.65,1]),q=q,y=y,s=w.season)).groupby(['s','b'],observed=True).agg(n=('y','size'),said=('q','mean'),got=('y','mean')).round(3).to_string())
