import numpy as np,pandas as pd,warnings; warnings.filterwarnings('ignore'); from rate import *
S='work/'
X=pd.read_pickle(S+'data/nba_M.pkl').reset_index(drop=True); X['gid']=np.arange(len(X)); X['day']=pd.to_datetime(X.date); X['key']=X.home+'|'+X.away
t=pd.concat([pd.read_parquet(S+f'src/nba/team_{y}.parquet') for y in range(2013,2028)]); t=t[t.season_type==2].copy(); t['day']=pd.to_datetime(t.game_date)
hm=t[t.team_home_away=='home']; k=hm.team_abbreviation+'|'+hm.opponent_team_abbreviation; idx={}
for a,d,g in zip(k,hm.day,hm.game_id): idx[(a,d)]=g
def look(a,d):
    for o in(0,1,-1):
        g=idx.get((a,d+pd.Timedelta(days=o)))
        if g is not None: return g
    return np.nan
X['game_id']=[look(a,d) for a,d in zip(X.key,X.day)]; print('joined to box scores by season',X.groupby('season').game_id.apply(lambda s:round(s.notna().mean(),3)).to_dict())
o=t[['game_id','team_abbreviation','offensive_rebounds','defensive_rebounds']].rename(columns={'team_abbreviation':'opponent_team_abbreviation','offensive_rebounds':'oorb','defensive_rebounds':'odrb'}); t=t.merge(o,on=['game_id','opponent_team_abbreviation']); f=lambda c:pd.to_numeric(t[c],errors='coerce')
pos=f('field_goals_attempted')+.44*f('free_throws_attempted')-f('offensive_rebounds')+f('turnovers'); t['pos']=pos; op=t[['game_id','team_abbreviation','pos']].rename(columns={'team_abbreviation':'opponent_team_abbreviation','pos':'opos'}); t=t.merge(op,on=['game_id','opponent_team_abbreviation']); f=lambda c:pd.to_numeric(t[c],errors='coerce'); pace=(t.pos+t.opos)/2
t['ortg']=100*f('team_score')/pace; t['efg']=100*(f('field_goals_made')+.5*f('three_point_field_goals_made'))/f('field_goals_attempted'); t['tov']=100*f('turnovers')/pace; t['orb']=100*f('offensive_rebounds')/(f('offensive_rebounds')+t.odrb); t['ftr']=100*f('free_throws_made')/f('field_goals_attempted'); t['p3']=100*f('three_point_field_goals_made')/f('three_point_field_goals_attempted').replace(0,np.nan); t['a3']=100*f('three_point_field_goals_attempted')/f('field_goals_attempted'); t['pace']=pace; two=f('field_goals_attempted')-f('three_point_field_goals_attempted'); t['p2']=100*(f('field_goals_made')-f('three_point_field_goals_made'))/two; t['paint']=f('points_in_paint') if 'points_in_paint' in t else np.nan
G=X[['gid','season','day','home','away','nh','m','game_id']].copy(); G['t']=(G.day-pd.to_datetime((G.season-1).astype(str)+'-08-01')).dt.days; G=G.sort_values(['season','t','gid']).reset_index(drop=True)
B1=G.assign(off=G.home,dfn=G.away,h=G.nh,h_is=True,pts=G.m/2); B2=G.assign(off=G.away,dfn=G.home,h=-G.nh,h_is=False,pts=-G.m/2); T=pd.concat([B1,B2])[['gid','season','t','off','dfn','h','h_is','pts','game_id']]
MM=['ortg','efg','tov','orb','ftr','p3','a3','pace','p2']; T=T.merge(t[['game_id','team_abbreviation']+MM].rename(columns={'team_abbreviation':'off'}).drop_duplicates(['game_id','off']),on=['game_id','off'],how='left').sort_values(['season','t','gid']).reset_index(drop=True); M=['pts']+MM
best=tune(T,G,M,(3,6,12,24,48),(.4,.6,.8),2015,2017)
for m,b in best.items(): print(m,'1-R2 next game %.4f lam %s rho %s slope %.2f'%b)
R,ns=rate(T,G,M,{m:best[m][1] for m in M},{m:best[m][2] for m in M}); F=G.copy(); F['ng']=ns.min(1)
for m in M:
    a=R[m]; F[m+'_off']=a[:,0]-a[:,2]; F[m+'_def']=a[:,1]-a[:,3]; F[m+'_net']=F[m+'_off']+F[m+'_def']; F[m+'_hO'],F[m+'_hD'],F[m+'_aO'],F[m+'_aD']=a.T
# recency weighted points margin
R2,_=rate(T,G,['pts'],{'pts':best['pts'][1]},{'pts':best['pts'][2]},hl=45); a=R2['pts']; F['ptsr_net']=a[:,0]+a[:,1]-a[:,2]-a[:,3]
c=['elo','hrest','arest','hn7','an7','htrav','atrav','b2b','dn7','y','dh','da','fair','fopen','fo','ho','ao','prov','date','sc','L','raw','warm','p_prod','p_best']; F=F.merge(X[['gid']+[q for q in c if q in X]],on='gid'); F['elo']=F.elo/28.; F['rest']=F.hrest.clip(upper=4)-F.arest.clip(upper=4); F['trav']=F.atrav.astype(float)-F.htrav.astype(float)
# ---- players: value = shrunk game score per minute above replacement; who was out
p=pd.concat([pd.read_parquet(S+f'src/nba/player_{y}.parquet') for y in range(2013,2028)]); p=p[p.season_type==2]; n=lambda c:pd.to_numeric(p[c],errors='coerce').fillna(0)
p['mn']=n('minutes'); p['gs']=n('points')+.4*n('field_goals_made')-.7*n('field_goals_attempted')-.4*(n('free_throws_attempted')-n('free_throws_made'))+.7*n('offensive_rebounds')+.3*n('defensive_rebounds')+n('steals')+.7*n('assists')+.7*n('blocks')-.4*n('fouls')-n('turnovers'); p=p.drop_duplicates(['game_id','athlete_id'])
gm=G[G.game_id.notna()].set_index('game_id'); p=p[p.game_id.isin(gm.index)]; p['season']=p.game_id.map(gm.season); p['t']=p.game_id.map(gm.t); p=p.sort_values(['season','t'])
lgm=p.groupby('season').apply(lambda d:d.gs.sum()/d.mn.sum()); carry={}; out={}
for s,ds in p.groupby('season'):
    st={}  # athlete -> [min, gs, games, last team]
    recent={}
    games=[(g,d) for g,d in ds.groupby('game_id',sort=False)]
    for g,d in games:
        for team,q in d.groupby('team_abbreviation'):
            played=dict(zip(q.athlete_id[q.mn>0],q.mn[q.mn>0])); gs=dict(zip(q.athlete_id,q.gs)); rec=recent.setdefault(team,[])  # last 10 games: dict athlete->min
            act=lastm=wkd=0.; load=0.
            if len(rec)>=3:
                ids=set().union(*rec); 
                for a in ids:
                    gp=[r[a] for r in rec if a in r]; mpg=np.mean(gp); share=sum(gp)/len(rec)   # minutes he would play; minutes already in the average
                    if mpg<12: continue
                    m0,g0=carry.get(a,(0.,0.)); x=st.get(a,(0.,0.)); v=(x[1]+.5*g0+400*(lgm.get(s-1,.36)-.08))/(x[0]+.5*m0+400)-(lgm.get(s-1,.36)-.08)
                    act+=v*((mpg if a in played else 0)-share); lastm+=v*((mpg if a in rec[-1] else 0)-share)
                    if a not in played: load+=mpg
            out[(g,team)]=(act,lastm,load)
            rec.append(played); 
            if len(rec)>10: rec.pop(0)
            for a,mn in played.items(): x=st.get(a,(0.,0.)); st[a]=(x[0]+mn,x[1]+gs[a])
    carry=st
for sd in('home','away'): z=np.array([out.get((g,tm),(np.nan,)*3) for g,tm in zip(F.game_id,F[sd])]); F['act_'+sd[0]],F['lst_'+sd[0]],F['load_'+sd[0]]=z.T
F['act']=F.act_h-F.act_a; F['lst']=F.lst_h-F.lst_a; F['load']=F.load_a-F.load_h; F.to_pickle(S+'data/nba_FF.pkl'); print(F.shape,F[['act','lst','load']].describe().round(2).to_string()); print(np.corrcoef(F.act.fillna(0),F.lst.fillna(0))[0,1])
