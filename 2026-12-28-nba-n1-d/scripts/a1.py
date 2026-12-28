"""A1: rebuild every input of one date from files cut at that date, with that day's scores and box scores replaced by noise. python a1.py DATE"""
import sys,os,shutil,subprocess,numpy as np,pandas as pd
T=sys.argv[1]; S=int(T[:4])+(int(T[5:7])>=9); W=f'/tmp/a1/{T}'; shutil.rmtree(W,ignore_errors=True); rg=np.random.default_rng(int(T.replace('-','')))
for d in('nba/raw','nba/out','nba/src','nba2/out','nba2/src'): os.makedirs(f'{W}/{d}')
os.symlink('../nba/raw',f'{W}/nba2/raw'); B='/tmp/w0/nba/raw'
for y in range(2015,S+1):
    for k in('player_box','team_box','nba_schedule'):
        p=f'{B}/{k}_{y}.parquet'; q=f'{W}/nba/raw/{k}_{y}.parquet'
        if not os.path.exists(p): continue
        if y<S: os.symlink(p,q); continue
        d=pd.read_parquet(p); c='game_date' if 'game_date' in d else 'date'; day=d[c].astype(str).str[:10]; d=d[day<=T].reset_index(drop=True); on=(d[c].astype(str).str[:10]==T).values
        if k!='nba_schedule':
            keep={'game_id','season','season_type','athlete_id','team_id','opponent_team_id'}
            for col in d.columns:
                if col in keep: continue
                z=pd.to_numeric(d[col],errors='coerce') if d[col].dtype!=bool else None
                if z is not None and z.notna().any() and not str(d[col].dtype).startswith('datetime') and 'date' not in col and 'id' not in col.split('_'):
                    v=z.astype(float).values.copy(); v[on]=rg.permutation(on.sum()) if col in('team_score','opponent_team_score') else rg.integers(0,40,on.sum()); d[col]=v   # scores never tie: a tied game is dropped
        d.to_parquet(q)
for y in range(2017,S+1): pass
for f in os.listdir('/tmp/w2/nba/src'): 
    if f.endswith('.py'): shutil.copy('/tmp/w2/nba/src/'+f,f'{W}/nba/src/')
fix=lambda p,*r:(lambda t:[t:=t.replace(a,b) for a,b in r] and open(p,'w').write(t))(open(p).read())
for f,*r in(('games.py',('range(2017,2028)',f'range(2017,{S+1})')),('base_feats.py',('range(2017,2028)',f'range(2017,{S+1})'))): fix(f'{W}/nba/src/{f}',*r)
t=open('/tmp/w2/nba2/src/impact.py').read(); CL=sorted(pd.read_parquet(f'{B}/team_box_2019.parquet').team_abbreviation.value_counts().loc[lambda x:x>50].index); mon=pd.Timestamp(T)-pd.Timedelta(days=pd.Timestamp(T).dayofweek)
for a,b in(('d=d[n>200]',f'd=d[d.team_abbreviation.isin({CL})]'),('w in played',f'w==pd.Timestamp("{mon.date()}")')): assert a in t; t=t.replace(a,b)
open(f'{W}/nba2/src/impact.py','w').write(t)
for y in range(2015,S+1):
    k=pd.read_pickle(f'/tmp/w0/nba2/out/stints_{y}.pkl')
    if y==S: b=pd.read_parquet(f'{B}/player_box_{y}.parquet',columns=['game_id','game_date']).drop_duplicates('game_id').set_index('game_id').game_date.astype(str).str[:10]; k=k[(k.game_id.map(b)<T).values]
    k.to_pickle(f'{W}/nba2/out/stints_{y}.pkl')
for f in['pdfidx.pkl']+[f'rep_{i}.json' for i in range(4)]: os.symlink('/tmp/w0/nba/out/'+f,f'{W}/nba/out/{f}')
env=dict(os.environ,OPENBLAS_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1'); run=lambda c,d:subprocess.run(['python3']+c,cwd=f'{W}/{d}',env=env,check=True,stdout=subprocess.DEVNULL)
run(['src/games.py'],'nba'); run(['src/base_feats.py'],'nba'); run(['/tmp/k/link_asof.py','/home/user/sports-pulse'],'nba'); run(['src/lineup.py'],'nba'); run(['/tmp/p2b/nba_player_value_phase2b_step0/code/minutes_portable.py'],'nba2'); run(['src/impact.py','400','3000',str(S),str(S),'out/values.pkl'],'nba2')
sys.path.insert(0,'/tmp/k'); import lib
cols=['elo','pts_net','nh','b2b','rest','dn7','rep','non','act']; N=pd.read_pickle(f'{W}/nba/out/D.pkl'); N=N[N.date==T].set_index('game_id'); O=lib.load().set_index('game_id'); O=O[(O.date==T)]; N=N.loc[O.index]
f=lib.attach(pd.read_pickle(f'{W}/nba2/out/values.pkl'),pd.read_pickle(f'{W}/nba2/out/minutes.pkl'),('rep','non','emb','act')).loc[O.index]
g=lambda c:abs((N[c] if c in N else f[c]).astype(float)-O[c].astype(float)).max(); print(T,'games',len(O),{c:float('%.1e'%g(c)) for c in cols+['v_rep','v_non','v_emb','v_act']},'| club ratings moved by noise result?',bool((N.hs!=O.hs).any()),flush=True)
shutil.rmtree(W)
