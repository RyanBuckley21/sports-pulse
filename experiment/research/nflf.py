import numpy as np,pandas as pd,warnings; warnings.filterwarnings('ignore'); S='work/'
cols='game_id season season_type week posteam defteam home_team epa pass rush success qb_hit sack yards_gained interception fumble_lost third_down_converted third_down_failed yardline_100 touchdown wp cpoe fixed_drive_result fixed_drive passer_player_id play_type special_teams_play fumble qb_kneel qb_spike two_point_attempt penalty_yards penalty_team'.split()
out=[];qb=[]
for y in range(2009,2027):
    p=pd.read_parquet(S+f'src/nfl/pbp_{y}.parquet',columns=cols); p=p[p.posteam.notna()&(p.posteam!='')]
    k=['game_id','posteam']; s=p[((p['pass']==1)|(p.rush==1))&p.epa.notna()&(p.two_point_attempt!=1)].copy()
    s['to']=(s.interception.fillna(0)+s.fumble_lost.fillna(0)).clip(upper=1); s['expl']=np.where(s['pass']==1,s.yards_gained>=20,s.yards_gained>=12).astype(float); s['press']=((s.qb_hit==1)|(s.sack==1)).astype(float)
    P=s[s['pass']==1]; R=s[s.rush==1]; g=s.groupby(k); a=pd.DataFrame(dict(plays=g.size(),epa=g.epa.mean(),succ=g.success.mean(),expl=g.expl.mean(),torate=g.to.mean(),tos=g.to.sum()))
    a['epa_noto']=s[s.to==0].groupby(k).epa.mean(); ng=s[s.wp.between(.05,.95)]; a['epa_ng']=ng.groupby(k).epa.mean()
    h=P.groupby(k); a['pepa'],a['psucc'],a['press'],a['db'],a['cpoe'],a['sackr'],a['intr']=h.epa.mean(),h.success.mean(),h.press.mean(),h.size(),h.cpoe.mean(),h.sack.mean(),h.interception.mean()
    h=R.groupby(k); a['repa'],a['rsucc'],a['ryds']=h.epa.mean(),h.success.mean(),h.yards_gained.mean()
    t=s[(s.third_down_converted==1)|(s.third_down_failed==1)]; h=t.groupby(k); a['td3']=h.third_down_converted.mean(); a['n3']=h.size()
    e=s[~((s.third_down_converted==1)|(s.third_down_failed==1))]; a['early']=e.groupby(k).epa.mean()
    rz=s[s.yardline_100<=20].groupby(k+['fixed_drive']).fixed_drive_result.first(); rz=(rz=='Touchdown').groupby(level=[0,1]); a['rz']=rz.mean(); a['nrz']=rz.size()
    a['fum']=s.groupby(k).fumble.sum(); a['fumlost']=s.groupby(k).fumble_lost.sum()
    st=p[(p.special_teams_play==1)&p.epa.notna()].groupby(k).epa.sum(); a['st']=st
    m=s.groupby(k)[['season','week','season_type','defteam','home_team']].first(); a=a.join(m).reset_index(); out.append(a)
    q=P[P.passer_player_id.notna()].groupby(k+['passer_player_id']).agg(n=('epa','size'),e=('epa','sum'),succ=('success','sum'),cp=('cpoe','mean')).reset_index(); q['season']=y; q=q.merge(m.reset_index()[k+['week','defteam','season_type']],on=k); qb.append(q)
A=pd.concat(out); A.to_pickle(S+'data/nfl_tg.pkl'); Q=pd.concat(qb); Q.to_pickle(S+'data/nfl_qbg.pkl'); print(A.shape,A.isna().mean().round(3).to_dict()); print(A.groupby('season')[['epa','pepa','repa','press','td3','rz','expl','torate','st','cpoe']].mean().round(3))
F=pd.read_pickle(S+'data/nfl_final.pkl'); print('games without pbp',(~F.id.isin(A.game_id)).sum(),F[~F.id.isin(A.game_id)].id.tolist()[:8]); print(sorted(set(A.posteam))==sorted(set(A.defteam)),A.posteam.nunique())
