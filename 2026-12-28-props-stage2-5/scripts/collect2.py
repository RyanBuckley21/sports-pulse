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
ET=ZoneInfo('America/New_York'); BOARD='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard'; PROPS='https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{0}/competitions/{0}/odds/100/propBets'; BOOKS=PROPS.rsplit('/',2)[0]; BOXES='https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_player_boxscores/player_box_{}.parquet'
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
def apart(e,x,d,y):
    """is this a preseason event that ESPN files one day early? Seen once in 138 October events: 401812481, at 5:30 AM Eastern on October 3, 2025,
    is given only under October 2. It must say preseason twice, in the right season, be of the standard type, and be dated the very next day."""
    q=e['season']; return x['kind']==1 and q.get('slug')=='preseason' and q.get('year')==y and x['std'] and x['date']==(day(d)+dt.timedelta(days=1)).isoformat()
def schedule(y,get):
    """one request a day. An answer holding another day's game is refused: the scoreboard is known to ignore a date sometimes. The one exception
    is apart(), above. Such an event is never used: it is left out of the games and listed by itself. It does not excuse an answer with nothing
    of its own day in it, which could be another day's scoreboard, nor an event given under two days."""
    out=dict(days={},games=[],preseason_next_day=[])
    for d in days(y):
        a=get(BOARD,dates=d.replace('-',''),limit=500)
        if not a or not isinstance(a.get('events'),list) or [l.get('slug') for l in a.get('leagues') or []]!=['nba']: raise Stop(f'{d}: no answer, or not the NBA scoreboard')
        if len(a['events'])>=500: raise Stop(f'{d}: a cut answer')
        g=[parse(e) for e in a['events']]; own=[x for x in g if x['date']==d]; off=[(e,x) for e,x in zip(a['events'],g) if x['date']!=d]
        if off and (not own or not all(apart(e,x,d,y) for e,x in off)): raise Stop(f'{d}: the answer holds another day')
        out['days'][d]=len(own); out['games']+=own; out['preseason_next_day']+=[dict(asked=d,game=x['game'],date=x['date']) for _,x in off]
    ids=[x['game'] for x in out['games']+out['preseason_next_day']]
    if len(set(ids))!=len(ids): raise Stop(f'{y}: an event is given twice')
    return out
def cut_box(src,y):
    """regular-season rows of the days asked for, nine facts a row. The filter runs inside the file reader."""
    a,b=ASK[y]; f=pq.ParquetFile(src); t=f.schema_arrow.field('game_date').type; w=(lambda d:d.isoformat()) if pa.types.is_string(t) or pa.types.is_large_string(t) else (lambda d:pa.scalar(d).cast(t)); q=(pc.field('season_type')==2)&(pc.field('game_date')>=w(a))&(pc.field('game_date')<=w(b)); return pq.read_table(src,columns=COLS,filters=q).to_pandas()
def named(x,*what):
    """the one id a reference names, or None. The id in a link such as .../competitions/401?lang=en and an id given directly must agree, and be
    whole positive numbers. A link of another kind counts only beside a direct id, and only if it ends in the same number."""
    if not isinstance(x,dict): return None
    ref,ids=x.get('$ref'),[]
    if 'id' in x:
        if isinstance(x['id'],bool) or not isinstance(x['id'],(str,int)): return None
        ids.append(str(x['id']))
    if ref is not None:
        path=str(ref).split('?')[0]; hit=re.findall(rf'/(?:{"|".join(what)})/([^/]*)',path) or (path.rstrip('/').split('/')[-1:] if ids else [])
        if not hit: return None
        ids+=hit
    return ids[0] if ids and len(set(ids))==1 and re.fullmatch('[1-9][0-9]*',ids[0]) else None
def book(x):
    """a sportsbook's id. ESPN's link calls it .../casinos/40 on a line (seen on a 2023-24 game); .../providers/40 is read too"""
    return named(x,'casinos','providers')
def game_of(ref):
    """the game a link belongs to: .../events/401/competitions/401, both the same"""
    e,c=[named({'$ref':ref},w) for w in('events','competitions')]; return c if '/events/' not in str(ref) or e==c else None
def bare(v):
    """a row's substance: everything but update stamps and link options"""
    if isinstance(v,dict): return {k:bare(x) for k,x in v.items() if not re.search('updated|modified|timestamp',k,re.I)}
    if isinstance(v,list): return [bare(x) for x in v]
    return v.split('?')[0] if isinstance(v,str) and v.startswith('http') else v
def copied(I):
    """(each row's substance, is part of this answer a copy?). Honest is one observation listed again: repeats within ONE player-market. Repeats in
    two or more, in any order, or an answer where every row is there twice, may be a copy that hides the rows it replaced: ambiguous, so it stops."""
    k=[json.dumps(bare(r),sort_keys=True) for r in I]; n=Counter(k); m={json.dumps(bare([r.get('athlete'),r.get('type'),r.get('provider')]),sort_keys=True) for r,q in zip(I,k) if n[q]>1}
    return k,len(m)>1 or (len(k)>1 and min(n.values())>1)
def pages(u,get,what):
    """(every row of a paged answer, single rows listed twice), or stop. (None,0) only when the FIRST page does not exist: what that means is
    for the caller to find out. Rows are compared without their update stamps. Any row already sent on an earlier page stops everything:
    nothing tells an honest repeat there from a page sent again, which hides the rows it replaced."""
    rows,p,head,seen,again=[],1,None,set(),0
    while True:
        a=get(u,limit=1000,page=p)
        if a is None:
            if p==1: return None,0
            raise Stop(f'{what}: page {p} of {head[0]} is missing')
        if not isinstance(a.get('items'),list) or not all(isinstance(r,dict) for r in a['items']) or not all(isinstance(a.get(k),int) for k in('count','pageIndex','pageCount')): raise Stop(f'{what}: page {p} is not a whole answer')
        head=head or (a['pageCount'],a['count'])
        if (a['pageCount'],a['count'])!=head or a['pageIndex']!=(p if head[1] else a['pageIndex']): raise Stop(f'{what}: page {p} does not belong to the same answer')
        k,twice=copied(a['items']); old=sum(q in seen for q in k)
        if old: raise Stop(f'{what}: page {p} repeats rows already sent, {old} of {len(k)}')
        if twice: raise Stop(f'{what}: page {p} repeats its own rows in more than one player-market')
        again+=len(k)-len(set(k)); seen|=set(k); rows+=a['items']
        if p>=head[0]: break
        p+=1
    if len(rows)!=head[1]: raise Stop(f'{what}: {len(rows)} rows arrived of {head[1]} promised')
    return rows,again
def props(g,get):
    """(rows, why there are none, single rows listed twice). The game's list of books comes first: book 100 must be the one named DraftKings,
    since that number has changed before (40 in 2023-24). No lines is accepted only on evidence: a whole answer with nothing in it, or no such
    page AND a list of books that shows no DraftKings player lines. Anything else is a broken download and stops everything."""
    B,_=pages(BOOKS.format(g),get,f'{g} books')
    if B is None: raise Stop(f'{g}: no list of books; cannot tell none from a broken download')
    tail=lambda u:str(u or '').split('?')[0].rstrip('/').split('/')[-1]; dk=[]
    for i in B:
        v=i.get('provider')
        if game_of(i.get('$ref'))!=g or not isinstance(v,dict) or not v.get('name') or not (v.get('id') or v.get('$ref')): raise Stop(f'{g}: the list of books is for another game, or names no game or no book')
        nm=re.sub('[^a-z]','',v['name'].lower()); is_dk='draftkings' in nm and 'live' not in nm
        if is_dk or '100' in (str(v.get('id')),tail(v.get('$ref')),tail(i['$ref'])):   # other books' ids are never used, so a quirk there stops nothing
            if not (is_dk and book(v)=='100' and named({'$ref':i['$ref']},'odds')=='100'): raise Stop(f'{g}: book 100 and the name DraftKings do not go together, or its ids disagree')
            dk.append(i)
    if len(dk)>1: raise Stop(f'{g}: DraftKings is listed twice')
    R,again=pages(PROPS.format(g),get,f'{g} lines')
    if R is None:
        if any('propBets' in i for i in dk): raise Stop(f'{g}: DraftKings lists player lines but they did not arrive')
        return [],'DraftKings not listed' if not dk else 'DraftKings listed without player lines',0
    if R and not dk: raise Stop(f'{g}: lines arrived from a book the list does not hold')
    out=[]
    for r in R:
        c=r.get('competition'); q=named(c,'competitions')
        if q!=g or ('$ref' in c and game_of(c['$ref'])!=g): raise Stop(f'{g}: a line belongs to game {q}')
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
    none=[w for _,w,_ in R.values() if w]; o=dict(synthetic=syn,sha256={n:sha(D/n) for n in NAMES},games_2025_26=len(past),games_2026_27=len(now),window_games=len(ids),window_games_without_lines={w:none.count(w) for w in sorted(set(none))},games_without_a_box_score=gaps,records_confirmed_by_the_next_game=now.attrs['excused'],preseason_events_dated_the_next_day={y:S[y]['preseason_next_day'] for y in S},single_rows_listed_twice=sum(n for *_,n in R.values()),full_season_downloads_removed=True); (D/'INPUTS.json').write_text(json.dumps(o,indent=1)); return o
if __name__=='__main__':
    try:
        if len(sys.argv)!=2: raise Stop(__doc__)
        print(json.dumps(collect(sys.argv[1]),indent=1))
    except Stop as e: print('STOPPED.',e); sys.exit(2)
