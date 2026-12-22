import pandas as pd,numpy as np
S='work/data/'; O='./experiment/research/'
lo=lambda p:np.log(p/(1-p)); ex=lambda x:1/(1+np.exp(-x)); m=lambda P,c:ex(sum(lo(P[k].values) for k in c)/3)
N,P,_=pd.read_pickle(S+'nfl_P.pkl'); k=(N.season==2026).values if 'season' in N else N.gid.str.startswith('2026').values
pd.DataFrame(dict(id=N.gid.values[k],nfl_elo_qb=P['Elo + QB out'].values[k],nfl_ensemble=m(P,('core, margin regression','everything, logistic L2','gradient boosting, everything'))[k])).round(6).to_csv(O+'expected_nfl.csv',index=False)
A,P,_=pd.read_pickle(S+'nba_P.pkl'); k=(A.season==2027).values
pd.DataFrame(dict(id=A.game_id.astype('Int64').astype(str).values[k],nba_elo=P['Elo + home'].values[k],nba_strength_absence=P['core + last-game absences'].values[k],nba_ensemble=m(P,('core + last-game absences','everything, logistic L2','gradient boosting, everything'))[k])).round(6).to_csv(O+'expected_nba.csv',index=False)
C,P,_=pd.read_pickle(S+'cfb_P.pkl'); k=(C.season==2026).values
pd.DataFrame(dict(id=C.id.values[k],cfb_elo=P['Elo + home'].values[k],cfb_adj_points=P['adj points margin + home'].values[k],cfb_ensemble=m(P,('core, margin regression','everything, logistic L2','gradient boosting, everything'))[k])).round(6).to_csv(O+'expected_cfb.csv',index=False)
