import json,hashlib,shutil,os
S='work/p3/state/'; R='./'; L=lambda f:json.load(open(S+f)); co=L('coefs.json'); ca=L('carry.json')
def rnd(x):
    if isinstance(x,float): return float('%.10g'%x)
    if isinstance(x,list): return [rnd(v) for v in x]
    if isinstance(x,dict): return {k:rnd(v) for k,v in x.items()}
    return x
import sys; sys.path.insert(0,R)
from experiment import nfl,nba,cfb
use={'nfl':nfl.METRICS,'nba':nba.METRICS,'cfb':cfb.METRICS}
for s,season in (('nfl',2026),('nba',2027),('cfb',2026)):
    st=L(s+'.json'); need=set(use[s])|{'epa'}&set(st['main']); d=dict(version=s+'-v1',sport=s,season=season,frozen_on='2026-12-22',ratings={m:st['main'][m] for m in need},models=co[s],elo=ca[s]['elo'])
    if s=='nfl': d['qb']=ca[s]['qb']
    if s=='nba': d.update(ratings_recent={'pts':st['recent']['pts']},players=ca[s]['players'],league_gs_per_min=ca[s]['league_gs_per_min'])
    if s=='cfb': d['passers']=ca[s]['passers']
    p=R+f'experiment/frozen/{s}_v1.json'; json.dump(rnd(d),open(p,'w'),separators=(',',':'),sort_keys=True); print(p,os.path.getsize(p))
