import numpy as np,pandas as pd,warnings; warnings.filterwarnings('ignore'); S='work/'
cols='game_id season week season_type start_date pos_team def_pos_team home away home_team_division away_team_division EPA success epa_success rush pass yards_gained down distance yards_to_goal sack int turnover_vec fumble_vec drive_id drive_pts scoring_opp stuffed_run half TimeSecsRem pos_score_diff_start wp_before passer_player_name neutral_site home_team_id away_team_id'.split()
import pyarrow.parquet as pq
out=[];qb=[]
for y in range(2014,2027):
    f=S+f'src/cfb/pbp_{y}.parquet'; have=set(pq.read_schema(f).names); c=[x for x in cols if x in have]; 
    if y==2014: print('missing',[x for x in cols if x not in have])
    p=pd.read_parquet(f,columns=c); p=p[p.pos_team.notna()]; k=['game_id','pos_team']
    s=p[((p['pass']==1)|(p.rush==1))&p.EPA.notna()].copy(); s['EPA']=s.EPA.clip(-7,7); s['expl']=np.where(s['pass']==1,s.yards_gained>=20,s.yards_gained>=12).astype(float); s['to']=((s['int']==1)|(s.turnover_vec==1)).astype(float); s['suc']=s.success.astype(float) if 'success' in s else np.nan
    g=s.groupby(k); a=pd.DataFrame(dict(plays=g.size(),epa=g.EPA.mean(),succ=g.suc.mean(),expl=g.expl.mean(),torate=g.to.mean()))
    a['epa_noto']=s[s.to==0].groupby(k).EPA.mean(); a['epa_ng']=s[s.pos_score_diff_start.abs()<=np.where(s.half==1,28,21)].groupby(k).EPA.mean()
    P=s[s['pass']==1];R=s[s.rush==1]; a['pepa'],a['repa']=P.groupby(k).EPA.mean(),R.groupby(k).EPA.mean(); a['sackr']=P.groupby(k).sack.mean(); a['stuff']=R.groupby(k).stuffed_run.mean(); a['rsucc'],a['psucc']=R.groupby(k).suc.mean(),P.groupby(k).suc.mean()
    o=s[(s.yards_to_goal<=40)].groupby(k+['drive_id']).drive_pts.first(); o=pd.to_numeric(o,errors='coerce').clip(0,7).groupby(level=[0,1]); a['fin']=o.mean(); a['nopp']=o.size()
    t=s[s.down==3]; a['td3']=(t.yards_gained>=t.distance).astype(float).groupby([t.game_id,t.pos_team]).mean()
    m=g[['season','week','season_type','start_date','def_pos_team','home','away','home_team_division','away_team_division']].first(); a=a.join(m).reset_index(); out.append(a)
    if 'passer_player_name' in P:
        q=P[P.passer_player_name.notna()].groupby(k+['passer_player_name']).agg(n=('EPA','size'),e=('EPA','sum')).reset_index(); q['season']=y; qb.append(q.merge(m.reset_index()[k+['week','start_date','def_pos_team']],on=k))
    print(y,len(a),a.game_id.nunique(),end=' | ',flush=True)
A=pd.concat(out); A.to_pickle(S+'data/cfb_tg.pkl'); pd.concat(qb).to_pickle(S+'data/cfb_qbg.pkl'); print(); print(A.isna().mean().round(3).to_dict()); print(A.groupby('season')[['epa','succ','pepa','repa','fin','td3','sackr','stuff','expl','torate','plays']].mean().round(3))
F=pd.read_pickle(S+'data/cfb_F.pkl'); F=F[F.season>=2014]; print('fbs games with pbp by season',F.assign(h=F.game_id.isin(A.game_id.astype(int))).groupby('season').h.agg(['size','mean']).round(3).T.to_string())
