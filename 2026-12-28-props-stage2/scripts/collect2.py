"""Collects stage 2's inputs once and freezes them. python collect2.py DATA BOX_2026.parquet BOX_2027.parquet
Every request names one day or one game, and no day after December 26, 2026 (or after April 12, 2026 for the season before) is ever asked for.
Player lines are asked for only in the window, only from DraftKings. The two downloaded box-score files also hold later games: only the wanted
days, regular-season rows and columns are read, a cut copy is saved, and nothing else from them is used. Nothing is worked out here.
Any gap means nothing is frozen, and collecting may be tried again. Once INPUTS.json exists it cannot be."""
import sys,json,gzip,time,pathlib,datetime as dt,pandas as pd,pyarrow as pa,pyarrow.parquet as pq,pyarrow.compute as pc
from zoneinfo import ZoneInfo
from guard2 import *
ET=ZoneInfo('America/New_York'); BOARD='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard'; PROPS='https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{0}/competitions/{0}/odds/100/propBets'
COLS=['game_id','athlete_id','team_id','game_date','season_type','did_not_play','minutes','points','rebounds','assists','three_point_field_goals_made']; NAMES=['schedule_2026.json','schedule_2027.json','box_2026.parquet','box_2027.parquet','openings.json.gz']
def web(u,**p):
    import requests; err=None
    for k in range(5):
        try:
            r=requests.get(u,params=p,timeout=40)
            if r.status_code==404: return None
            r.raise_for_status(); return r.json()
        except Exception as e: err=e; time.sleep(1+2*k)
    raise err
def parse(e):
    c=e['competitions'][0]; t={x['homeAway']:x for x in c['competitors']}; n=lambda v:int(v) if str(v).isdigit() else None
    def record(s): r=[x.get('summary','') for x in t[s].get('records') or [] if x.get('type')=='total']; w=r[0].split('-') if r else []; return [int(v) for v in w] if len(w)==2 and all(v.isdigit() for v in w) else None
    return dict(game=str(e['id']),date=dt.datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(ET).date().isoformat(),kind=int(e['season']['type']),std=(c.get('type') or {}).get('abbreviation')=='STD',done=bool(e['status']['type']['completed']),state=e['status']['type'].get('name',''),home=int(t['home']['team']['id']),away=int(t['away']['team']['id']),hs=n(t['home'].get('score')),as_=n(t['away'].get('score')),home_record=record('home'),away_record=record('away'))
def days(y):
    a,b=ASK[y]; return [(a+dt.timedelta(days=i)).isoformat() for i in range((b-a).days+1)]
def schedule(y,get):
    """one request a day. An answer holding another day's game is refused: the scoreboard is known to ignore a date sometimes."""
    out=dict(days={},games=[])
    for d in days(y):
        a=get(BOARD,dates=d.replace('-',''),limit=500)
        if not a or 'events' not in a: raise Stop(f'{d}: no answer')
        if len(a['events'])>=500: raise Stop(f'{d}: a cut answer')
        g=[parse(e) for e in a['events']]
        if any(x['date']!=d for x in g): raise Stop(f'{d}: the answer holds another day')
        out['days'][d]=len(g); out['games']+=g
    return out
def cut_box(src,y):
    """regular-season rows of the days asked for, nine facts a row. The filter runs inside the file reader."""
    a,b=ASK[y]; f=pq.ParquetFile(src); t=f.schema_arrow.field('game_date').type; w=(lambda d:d.isoformat()) if pa.types.is_string(t) or pa.types.is_large_string(t) else (lambda d:pa.scalar(d).cast(t)); q=(pc.field('season_type')==2)&(pc.field('game_date')>=w(a))&(pc.field('game_date')<=w(b)); return pq.read_table(src,columns=COLS,filters=q).to_pandas()
def props(g,get):
    rows,p=[],1
    while True:
        a=get(PROPS.format(g),limit=1000,page=p)
        if a is None: break
        rows+=[dict(type=r['type']['name'],athlete=r['athlete']['$ref'].split('/')[-1].split('?')[0],open=r.get('open'),current=r.get('current')) for r in a['items'] if 'athlete' in r and 'Milestone' not in r['type']['name']]
        if p>=a['pageCount']: break
        p+=1
    return {'DraftKings':rows}
def collect(D,boxes,get=web,workers=8):
    from concurrent.futures import ThreadPoolExecutor
    from stage2 import part_season,whole_season,strays
    reg,syn=registered(D); D=pathlib.Path(D); D.mkdir(parents=True,exist_ok=True)
    if (D/'INPUTS.json').exists(): raise Stop('already frozen: inputs are collected once')
    S={y:schedule(y,get) for y in(PAST,STAGE)}; past=whole_season(S[PAST]); now=part_season(S[STAGE]); B={y:cut_box(boxes[y],y) for y in S}; gaps={}
    for y,s in((PAST,past),(STAGE,now)):
        have=set(B[y].game_id.astype(str)); strays(B[y],S[y]); gaps[y]=len(set(s.game)-have)
        if gaps[y]>.01*len(s): raise Stop(f'{y}: {gaps[y]} of {len(s)} games have no box score yet; nothing is frozen')
    ids=sorted(now.game[now.window])
    with ThreadPoolExecutor(workers) as ex: R=dict(zip(ids,ex.map(lambda g:props(g,get),ids)))
    real_or_made_up(ids+list(past.game),syn)
    for y in S: (D/f'schedule_{y}.json').write_text(json.dumps(S[y])); B[y].to_parquet(D/f'box_{y}.parquet')
    with gzip.GzipFile(D/'openings.json.gz','wb',mtime=0) as f: f.write(json.dumps(R).encode())
    o=dict(synthetic=syn,sha256={n:sha(D/n) for n in NAMES},games_2025_26=len(past),games_2026_27=len(now),window_games=len(ids),window_games_without_lines=sum(not v['DraftKings'] for v in R.values()),games_without_a_box_score=gaps); (D/'INPUTS.json').write_text(json.dumps(o,indent=1)); return o
if __name__=='__main__':
    try:
        if len(sys.argv)!=4: raise Stop(__doc__)
        registered(sys.argv[1]); print(json.dumps(collect(sys.argv[1],{PAST:sys.argv[2],STAGE:sys.argv[3]}),indent=1))
    except Stop as e: print('STOPPED.',e); sys.exit(2)
