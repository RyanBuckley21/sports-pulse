"""Rows from the production code itself: nfl_winprob.collect, one season at a time, plus what fetchers.nfl knew about each quarterback.
usage: python3 collect.py REPO OUT_DIR   (REPO: a checkout of main; every download is kept in OUT_DIR/raw)"""
import sys,os,hashlib,pickle
REPO,OUT=sys.argv[1:3]; sys.path.insert(0,REPO); os.chdir(REPO)
from multiprocessing import Pool
import requests
class Keep(requests.Session):
    def get(self,url,**kw):
        r=super().get(url,**kw); open(f'{OUT}/raw/{os.path.basename(url)}','wb').write(r.content) if r.ok else print('MISSING',r.status_code,url,file=sys.stderr); return r
def one(season):
    import nfl_winprob as n; from fetchers import nfl
    qb={}; status=nfl.qb_status; expected=nfl.qb_expected
    def spy(sched,inj,res,team,week,overdue=False):
        s=status(sched,inj,res,team,week,overdue); e=expected(inj,res,s,team,week); s2=dict(s,projected=(s['last_id'] if s['out'] else s['id']) if e['name'] else None,state=e['status']); qb[(season,week,team)]=s2; return s
    nfl.qb_status=spy; rows=n.collect([season],session=Keep()) if season>=2010 else []
    ses=Keep(); ts=nfl.get_team_stats(ses,season); pl=nfl.get_player_stats(ses,season)
    g=[(season,int(r['week']),r['season_type'],r['team'],r['player_id'],r['player_display_name'],nfl._num(r.get('attempts')) or 0,nfl._num(r.get('sacks_suffered')) or 0,nfl._num(r.get('passing_epa')) or 0) for r in pl if r.get('position')=='QB' and ((nfl._num(r.get('attempts')) or 0)+(nfl._num(r.get('sacks_suffered')) or 0))>0]
    return season,rows,qb,g
if __name__=='__main__':
    with Pool(4) as p: R=p.map(one,range(2006,2027),chunksize=1)
    rows=[r for x in R for r in x[1]]; qb={k:v for x in R for k,v in x[2].items()}; g=[y for x in R for y in x[3]]
    pickle.dump((rows,qb,g),open(f'{OUT}/rows.pkl','wb')); print('games',len(rows),{x[0]:len(x[1]) for x in R},'qb games',len(g))
