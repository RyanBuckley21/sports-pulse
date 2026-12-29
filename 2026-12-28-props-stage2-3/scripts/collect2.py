"""Collects stage 2's inputs once and freezes them. python collect2.py DATA
Every request names one day or one game, and no day after December 26, 2026 (or after April 12, 2026 for the season before) is ever asked for.
Player lines are asked for only in the window, only from DraftKings. The two box-score files also hold later games: each is downloaded to a
temporary folder, only the wanted days, regular-season rows and columns are read from it, and it is deleted at once, also after an error.
Made-up data can never reach the network, and real data can never come from anywhere else. Nothing is worked out here.
Any gap means nothing is frozen, and collecting may be tried again. Once INPUTS.json exists it cannot be."""
import sys,re,json,gzip,time,shutil,tempfile,pathlib,datetime as dt,pandas as pd,pyarrow as pa,pyarrow.parquet as pq,pyarrow.compute as pc
from collections import Counter
from zoneinfo import ZoneInfo
from guard2 import *
from lib import MK
ET=ZoneInfo('America/New_York'); BOARD='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard'; PROPS='https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{0}/competitions/{0}/odds/100/propBets'; BOOKS=PROPS.rsplit('/',2)[0]; REPEATS=3; BOXES='https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_player_boxscores/player_box_{}.parquet'
COLS=['game_id','athlete_id','team_id','game_date','season_type','did_not_play','minutes','points','rebounds','assists','three_point_field_goals_made']
def live():
    """a real registration, not a made-up one, is required at every request"""
    if registered()[1]: raise Stop('made-up data may not use the network')
def web(u,**p):
    live(); import requests; err=None
    for k in range(5):
        try:
            r=requests.get(u,params=p,timeout=40)
            if r.status_code==404: return None
            r.raise_for_status(); return r.json()
        except Exception as e: err=e; time.sleep(1+2*k)
    raise err
def download(y,to):
    live(); import requests
    with requests.get(BOXES.format(y),timeout=120,stream=True) as r:
        r.raise_for_status()
        with open(to,'wb') as f: [f.write(k) for k in r.iter_content(1<<20)]
def parse(e):
    c=e['competitions'][0]; t={x['homeAway']:x for x in c['competitors']}; n=lambda v:int(v) if str(v).isdigit() else None
    def record(s): r=[x.get('summary','') for x in t[s].get('records') or [] if x.get('type')=='total']; w=r[0].split('-') if r else []; return [int(v) for v in w] if len(w)==2 and all(v.isdigit() for v in w) else None
    return dict(game=str(e['id']),date=dt.datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(ET).date().isoformat(),kind=int(e['season']['type']),type=(c.get('type') or {}).get('abbreviation'),std=(c.get('type') or {}).get('abbreviation')=='STD',done=bool(e['status']['type']['completed']),state=e['status']['type'].get('name',''),home=int(t['home']['team']['id']),away=int(t['away']['team']['id']),hs=n(t['home'].get('score')),as_=n(t['away'].get('score')),home_record=record('home'),away_record=record('away'))
def days(y):
    a,b=ASK[y]; return [(a+dt.timedelta(days=i)).isoformat() for i in range((b-a).days+1)]
def schedule(y,get):
    """one request a day. An answer holding another day's game is refused: the scoreboard is known to ignore a date sometimes."""
    out=dict(days={},games=[])
    for d in days(y):
        a=get(BOARD,dates=d.replace('-',''),limit=500)
        if not a or not isinstance(a.get('events'),list) or [l.get('slug') for l in a.get('leagues') or []]!=['nba']: raise Stop(f'{d}: no answer, or not the NBA scoreboard')
        if len(a['events'])>=500: raise Stop(f'{d}: a cut answer')
        g=[parse(e) for e in a['events']]
        if any(x['date']!=d for x in g): raise Stop(f'{d}: the answer holds another day')
        out['days'][d]=len(g); out['games']+=g
    return out
def cut_box(src,y):
    """regular-season rows of the days asked for, nine facts a row. The filter runs inside the file reader."""
    a,b=ASK[y]; f=pq.ParquetFile(src); t=f.schema_arrow.field('game_date').type; w=(lambda d:d.isoformat()) if pa.types.is_string(t) or pa.types.is_large_string(t) else (lambda d:pa.scalar(d).cast(t)); q=(pc.field('season_type')==2)&(pc.field('game_date')>=w(a))&(pc.field('game_date')<=w(b)); return pq.read_table(src,columns=COLS,filters=q).to_pandas()
def named(x,what):
    """the id inside a reference such as .../competitions/401?lang=en, or an id given directly"""
    x=x if isinstance(x,dict) else {}; m=re.search(rf'/{what}/(\d+)(?=[/?]|$)',str(x.get('$ref',''))); a=[v for v in(m and m.group(1),x.get('id')) if v]; return str(a[0]) if a and len({str(v) for v in a})==1 else None
def book(x):
    """a sportsbook's id. ESPN calls it .../casinos/40 on a line and gives an id in the list of books (seen on a 2023-24 game)"""
    a={v for v in(named({**(x if isinstance(x,dict) else {})},w) for w in('casinos','providers')) if v}; return a.pop() if len(a)==1 else None
def pages(u,get,what):
    """(every row of a paged answer, rows seen again on a later page), or stop. (None,0) only when the FIRST page does not exist: what that
    means is for the caller to find out. Over 3 rows of one page already seen on earlier pages, or most of a short page, is a page sent again,
    whatever number it carries. Up to 3 are allowed and counted. Rows are compared whole, stamp included; a real 2023-24 game had none."""
    rows,p,head,seen,again=[],1,None,Counter(),0
    while True:
        a=get(u,limit=1000,page=p)
        if a is None:
            if p==1: return None,0
            raise Stop(f'{what}: page {p} of {head[0]} is missing')
        if not isinstance(a.get('items'),list) or not all(isinstance(a.get(k),int) for k in('count','pageIndex','pageCount')): raise Stop(f'{what}: page {p} is not a whole answer')
        head=head or (a['pageCount'],a['count'])
        if (a['pageCount'],a['count'])!=head or a['pageIndex']!=(p if head[1] else a['pageIndex']): raise Stop(f'{what}: page {p} does not belong to the same answer')
        now=Counter(json.dumps(r,sort_keys=True) for r in a['items']); old=sum((now&seen).values())
        if old>REPEATS or (old>1 and 2*old>len(a['items'])): raise Stop(f'{what}: page {p} repeats rows already sent, {old} of {len(a["items"])}')
        again+=old; seen+=now; rows+=a['items']
        if p>=head[0]: break
        p+=1
    if len(rows)!=head[1]: raise Stop(f'{what}: {len(rows)} rows arrived of {head[1]} promised')
    return rows,again
def props(g,get):
    """(rows, why there are none, rows seen on two pages). The game's list of books comes first: book 100 must be the one named DraftKings,
    since that number has changed before (40 in 2023-24). No lines is accepted only on evidence: a whole answer with nothing in it, or no such
    page AND a list of books that shows no DraftKings player lines. Anything else is a broken download and stops everything."""
    B,_=pages(BOOKS.format(g),get,f'{g} books')
    if B is None: raise Stop(f'{g}: no list of books; cannot tell none from a broken download')
    for i in B:
        if named({'$ref':i.get('$ref')},'competitions')!=g or not book(i.get('provider')) or not i['provider'].get('name'): raise Stop(f'{g}: the list of books is for another game, or names no game or no book')
    is_dk=lambda i:'draftkings' in re.sub('[^a-z]','',i['provider']['name'].lower()) and 'live' not in i['provider']['name'].lower(); dk=[i for i in B if book(i['provider'])=='100']
    if any(is_dk(i)!=(book(i['provider'])=='100') for i in B if is_dk(i) or i in dk): raise Stop(f'{g}: book 100 and the name DraftKings do not go together')
    R,again=pages(PROPS.format(g),get,f'{g} lines')
    if R is None:
        if any('propBets' in i for i in dk): raise Stop(f'{g}: DraftKings lists player lines but they did not arrive')
        return [],'DraftKings not listed' if not dk else 'DraftKings listed without player lines',0
    if R and not dk: raise Stop(f'{g}: lines arrived from a book the list does not hold')
    out=[]
    for r in R:
        if named(r.get('competition'),'competitions')!=g: raise Stop(f"{g}: a line belongs to game {named(r.get('competition'),'competitions')}")
        if book(r.get('provider'))!='100': raise Stop(f"{g}: a line belongs to book {book(r.get('provider'))}, not DraftKings")
        t=(r.get('type') or {}).get('name'); a=named(r.get('athlete'),'athletes')
        if not t: raise Stop(f'{g}: a line without a market')
        if a is None and (t in MK or 'athlete' in r): raise Stop(f'{g}: a {t} line without a valid player')   # a market that is not a player's may name nobody
        if a and 'Milestone' not in t: out.append(dict(type=t,athlete=a,open=r.get('open'),current=r.get('current')))
    return out,None if R else 'a whole answer with no lines',again
def trimmed(y,grab):
    """the full-season file lives only inside this call"""
    t=pathlib.Path(tempfile.mkdtemp(prefix='box_')); f=t/f'full_{y}.parquet'
    try: grab(y,f); return cut_box(f,y)
    finally:
        shutil.rmtree(t)
        if t.exists(): raise Stop('a full-season download could not be removed')
def collect(D,get=None,grab=None,workers=8):
    from concurrent.futures import ThreadPoolExecutor
    from stage2 import part_season,whole_season,reconcile
    reg,syn=registered(D); D=pathlib.Path(D)
    if syn and (get in(None,web) or grab in(None,download)): raise Stop('made-up data may not use the network')
    if not syn and (get,grab)!=(None,None): raise Stop('real data comes only from the network')
    get,grab=get or web,grab or download
    if (D/'INPUTS.json').exists(): raise Stop('already frozen: inputs are collected once')
    D.mkdir(parents=True,exist_ok=True); S={y:schedule(y,get) for y in(PAST,STAGE)}; past=whole_season(S[PAST]); now=part_season(S[STAGE]); B={y:trimmed(y,grab) for y in S}; gaps={}
    for y,s in((PAST,past),(STAGE,now)):
        reconcile(B[y],S[y],s); gaps[y]=len(set(s.game)-set(B[y].game_id.astype(str)))
        if gaps[y]>.01*len(s): raise Stop(f'{y}: {gaps[y]} of {len(s)} games have no box score yet; nothing is frozen')
    ids=sorted(now.game[now.window]); real_or_made_up(ids+list(past.game),syn)
    with ThreadPoolExecutor(workers) as ex: R=dict(zip(ids,ex.map(lambda g:props(g,get),ids)))
    for y in S: (D/f'schedule_{y}.json').write_text(json.dumps(S[y])); B[y].to_parquet(D/f'box_{y}.parquet')
    with gzip.GzipFile(D/'openings.json.gz','wb',mtime=0) as f: f.write(json.dumps({g:{'DraftKings':r} for g,(r,*_) in R.items()}).encode())
    none=[w for _,w,_ in R.values() if w]; o=dict(synthetic=syn,sha256={n:sha(D/n) for n in NAMES},games_2025_26=len(past),games_2026_27=len(now),window_games=len(ids),window_games_without_lines={w:none.count(w) for w in sorted(set(none))},games_without_a_box_score=gaps,records_confirmed_by_the_next_game=now.attrs['excused'],rows_seen_on_two_pages=sum(n for *_,n in R.values()),full_season_downloads_removed=True); (D/'INPUTS.json').write_text(json.dumps(o,indent=1)); return o
if __name__=='__main__':
    try:
        if len(sys.argv)!=2: raise Stop(__doc__)
        print(json.dumps(collect(sys.argv[1]),indent=1))
    except Stop as e: print('STOPPED.',e); sys.exit(2)
