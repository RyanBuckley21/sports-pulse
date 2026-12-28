"""Build the preseason inputs. One row per FBS team and season. Everything here was fixed before that season's first kickoff.
usage: python3 inputs.py DATA_DIR OUT.csv     DATA_DIR holds cfb_YEAR.csv, rel/*.parquet, draft.csv"""
import sys,os,re,numpy as np,pandas as pd
W,OUT=sys.argv[1:3]; YS=range(2015,2027)
S=pd.concat([pd.read_csv(f'{W}/cfb_{y}.csv',low_memory=False) for y in range(2012,2027)])
T=pd.concat([S[S.home_division=='fbs'][['season','home_team','home_id']].set_axis(['season','team','id'],axis=1),S[S.away_division=='fbs'][['season','away_team','away_id']].set_axis(['season','team','id'],axis=1)]).drop_duplicates(['season','team'])
T['id']=T.id.astype(int)
# recruiting: classes S-4..S-1 only, so the newest rating used was fixed a year before the season
R=pd.concat([pd.read_parquet(f'{W}/rel/cfb_recruits_{y}.parquet') for y in range(2011,2026)]); R.loc[R.team.astype(str).str.startswith('Hawai'),'team_id']=62  # the file leaves Hawai'i without an id
R=R[R.team_id.notna()].copy(); R['team_id']=R.team_id.astype(int); R['v']=(R.grade-75).clip(lower=0).fillna(0)
C=R.sort_values('v',ascending=False).groupby(['season','team_id']).v.apply(lambda v:v.head(20).sum()/20)
T['talent']=[np.mean([C.get((s-k,i),0.) for k in(1,2,3,4)]) for s,i in zip(T.season,T.id)]
# NFL draft of April in year S: value of the club's players taken
D=pd.read_csv(f'{W}/draft.csv',low_memory=False); D=D[D.season.between(2012,2026)&D.college.notna()]
fix={'Ala-Birmingham':'UAB','Appalachian St.':'App State','Boston Col.':'Boston College','Central Florida':'UCF','Connecticut':'UConn','Hawaii':"Hawai'i",'La-Monroe':'UL Monroe','Miami (FL)':'Miami','Middle Tenn. St.':'Middle Tennessee','Mississippi':'Ole Miss','North Carolina St.':'NC State','Sam Houston St.':'Sam Houston','San Jose St.':'San José State','Texas-El Paso':'UTEP','Texas-San Antonio':'UTSA'}
names=set(T.team); m=lambda c:fix.get(c) or (c if c in names else re.sub(r' St\.$',' State',c)); D['t']=D.college.map(m); D['v']=np.exp(-(D.pick-1)/100.)
L=D.groupby(['season','t']).v.sum(); T['drafted']=[L.get((s,t),0.) for s,t in zip(T.season,T.team)]
# August polls: average share of the maximum points, AP and coaches; unranked = 0
P=pd.concat([pd.read_parquet(f'{W}/rel/cfb_poll_analytics_{y}.parquet') for y in YS]); P=P[(P.season_type==2)&(P.week==1)&P.poll.isin(['ap','coaches'])].copy(); P['v']=P.points/(25*P.groupby(['season','poll']).first_place_votes.transform('sum'))
V=P.groupby(['season','team_id']).v.sum()/2; T['poll']=[V.get((s,i),0.) for s,i in zip(T.season,T.id)]
T=T[T.season.isin(YS)]; T.to_csv(OUT,index=False)
print(T.groupby('season').agg(n=('team','size'),talent=('talent','mean'),zero_talent=('talent',lambda v:(v==0).sum()),drafted=('drafted','sum'),polled=('poll',lambda v:(v>0).sum())).round(2)); print('drafted value matched to an FBS team',round(sum(L.get((s,t),0) for s,t in zip(T.season,T.team))/D[D.season>=2015].v.sum(),3)); print('top talent 2024',T[T.season==2024].nlargest(8,'talent').team.tolist())
b=R[R.season==2015]; print('Joe Burrow, overall rank in the 2015 file:',int((b.grade>b[b.player_name=='Joe Burrow'].grade.iloc[0]).sum()+1))
