"""One pass over the two examined seasons: does the new library select and settle exactly what revision 2 did? No setting may change from it.
Revision 2 counted the two cup finals; the independent schedule leaves them out. "cup" puts them back, to show nothing else differs. It also gives Test E with the night before counted correctly. Uses revision 2's stored selections; opens no other line."""
import sys,json,importlib.util,numpy as np,pandas as pd
from lib import *
sp=importlib.util.spec_from_file_location('old','../../2026-12-28-props-corrections-2/scripts/core.py'); OLD=importlib.util.module_from_spec(sp); sp.loader.exec_module(OLD)
Y=(2024,2025); BK={2024:'DraftKings',2025:'ESPN BET'}; s=schedule({y:json.load(open(f'/tmp/d/sched_{y}.json')) for y in Y})
if 'cup' in sys.argv: x=pd.DataFrame([e for y in Y for e in json.load(open(f'/tmp/d/sched_{y}.json')) if e['game'] in('401607495','401734908')]); x['season']=[2024,2025]; x['date']=pd.to_datetime(x.date); s=pd.concat([s,x[list(s.columns)]],ignore_index=True)
raw=pd.concat([pd.read_parquet(f'/tmp/d/pb{y}.parquet') for y in(2023,*Y)])
h=raw[(raw.season==2023)&(raw.season_type==2)&raw.team_id.between(1,30)&raw.opponent_team_id.between(1,30)]   # history only: no independent schedule for it yet, so taken as it is, as before
b,why=box(raw,s); old=OLD.box(); keep=old[old.season==2023].copy(); keep['valid']=True; keep['club']=0; b=pd.concat([b,keep]); print('games in 2023-24 and 2024-25:',len(s),'| box scores not valid:',len(why),pd.Series(why,dtype=object).value_counts().to_dict())
sel=pd.concat([(lambda S:S[S.book==BK[y]])(select(OLD.raw(y),y,'open')) for y in Y]); m=settle(eligible(sel,b,s),b,why).sort_values(KEY).reset_index(drop=True); o=pd.read_pickle('/tmp/d/o2.pkl').sort_values(KEY).reset_index(drop=True)
only=[o.merge(m[KEY],on=KEY,how='left',indicator='z').query("z=='left_only'"),m.merge(o[KEY],on=KEY,how='left',indicator='z').query("z=='left_only'")]; print('player-markets: before',len(o),'now',len(m),'| only before, by game:',only[0].game.value_counts().to_dict(),'| only now, by game:',only[1].game.value_counts().to_dict())
c=m.merge(o[KEY+['proj','status','act']],on=KEY,suffixes=('','_o'),validate='one_to_one'); d=(c.proj-c.proj_o).abs(); print('  shared:',len(c),'| projection differs on',int((d>1e-9).sum()),f'(largest {d.max():.2f}, players {c.ath[d>1e-9].nunique()})','| status differs on',int((c.status.str[:4]!=c.status_o.str[:4]).sum()),'| statistic differs on',int((c.act.fillna(-1)!=c.act_o.fillna(-1)).sum()))
m['before']=night_before(m,b,s,why); T=lambda y:m[m.season==y]
for a,z in((2024,2025),(2025,2024)):
    t=bet(T(z),OLD.fit(played(T(a)))); p=played(t[t.ev>.02]); p=p.assign(r=grade(p)); f=lambda k:shw(ret(p.r[k],p.date[k],p.ath[k],10000)); print(f'bet on {z-1}-{z%100}: all {f(p.r.notna())} | E before {f(p.prev!=1)} | E now {f(p.before=="no")} | wrongly kept {int(((p.prev!=1)&(p.before=="yes")).sum())}, unknown {int((p.before=="unknown").sum())}')
