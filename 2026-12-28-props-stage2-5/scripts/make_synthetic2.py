"""A made-up stage 1, already checked and read, and a made-up scoreboard, line feed and box-score files for stage 2, collected by the real
collect2.py. python make_synthetic2.py DIR edge|noedge|mixed      mixed: an edge in stage 1 that is gone in stage 2.
A third argument reuses a made-up stage 1 folder instead of making one.
The made-up scoreboard also holds later games, a cup final, a postponed game and preseason. It fails loudly if asked for a day after December 26,
2026 or for lines outside the window, and the box-score files hold later and postseason rows that must never get through."""
import sys,json,io,shutil,contextlib,pathlib,datetime as dt,numpy as np,pandas as pd
from guard2 import *
import stage1 as S1,make_synthetic as MS,collect2 as C
class Asked(Exception): pass
def quiet(f,*a):
    with contextlib.redirect_stdout(io.StringIO()): return f(*a)
class Server:
    def __init__(s,err,seed=8):
        rg=np.random.default_rng(seed); s.games,s.lines,s.box,s.asked={},{},{},[]
        for y in(PAST,STAGE):
            G,B,R=MS.season(y,rg,err); B['season_type']=2; B['game_id']=B.game_id.astype(int); rec={}; s.lines.update(R)
            for g in G:   # basketball has no ties
                if g['hs']==g['as_']: g['hs']+=1; B.loc[B.index[(B.game_id==int(g['game']))&(B.team_id==g['home'])&~B.did_not_play][0],'points']+=1
            for g in sorted(G,key=lambda g:g['date']):
                for k,win in(('home',g['hs']>g['as_']),('away',g['as_']>g['hs'])): r=rec.setdefault(g[k],[0,0]); r[0 if win else 1]+=1; g[k+'_record']=list(r)
            f=G[600]; extra=[dict(f,game=f'9{y}cup'.replace('cup','99901'),std=False,type='CC',date=f'{y-1}-12-16'),dict(f,game=f'9{y}99902',kind=1,date=f'{y-1}-10-08'),dict(f,game=f'9{y}99903',done=False,state='STATUS_POSTPONED',hs=0,as_=0,date=f'{y-1}-11-20'),dict(f,game=f'9{y}99904',kind=3,date=f'{y}-04-20')]
            cup=B[B.game_id==int(f['game'])]; B=pd.concat([B,cup.assign(game_id=int(extra[0]['game']),game_date=extra[0]['date']),cup.assign(game_id=int(extra[3]['game']),game_date=extra[3]['date'],season_type=3)],ignore_index=True); B['secret']='never read'
            if y==STAGE: g=sorted(G,key=lambda g:g['date'])[200]; g['home_record'],g['away_record']=[52,30],[36,46]   # as seen once in 2024-25: final records on a November game
            if y==STAGE: B['game_date']=pd.to_datetime(B.game_date).dt.date   # one file with text dates, one with real dates
            s.games[y]=G+extra; s.box[y]=B
    def grab(s,y,to): s.temp=getattr(s,'temp',[])+[to]; s.box[y].to_parquet(to)
    def event(s,g):
        side=lambda k,sc:dict(homeAway=k,team=dict(id=str(g[k])),score=str(g[sc]),records=[dict(type='total',summary='-'.join(map(str,g[k+'_record'])))])
        return dict(id=g['game'],date=(pd.Timestamp(g['date'])+pd.Timedelta(hours=27.5)).strftime('%Y-%m-%dT%H:%MZ'),season=dict(type=g['kind'],year=int(g['date'][:4])+(g['date'][5:7]>='10'),slug={1:'preseason',2:'regular-season',3:'post-season'}[g['kind']]),status=dict(type=dict(completed=g['done'],name=g.get('state','STATUS_FINAL'))),competitions=[dict(type=dict(abbreviation=g.get('type','STD')) if g.get('type','STD') else {},competitors=[side('home','hs'),side('away','as_')])])
    def get(s,u,**p):
        s.asked.append((u,p)); 
        if u==C.BOARD:
            d=f"{p['dates'][:4]}-{p['dates'][4:6]}-{p['dates'][6:]}"
            if d>'2026-12-26' or '2026-04-12'<d<'2026-10-01': raise Asked(f'asked for {d}')
            return dict(leagues=[dict(slug='nba')],events=[s.event(g) for y in s.games for g in s.games[y] if g['date']==d])
        i=u.split('/events/')[1].split('/')[0]; g=next(g for g in s.games[STAGE] if g['game']==i)
        if not '2026-10-27'<=g['date']<='2026-12-26': raise Asked(f'asked for lines of {i}')
        its=s.lines[i]['DraftKings']; n=42; k=p['page']; ref=f'http://x/v2/events/{i}/competitions/{i}'
        if u==C.BOOKS.format(i): return dict(count=2,pageIndex=1,pageCount=1,items=[{'$ref':f'{ref}/odds/{q}?lang=en','provider':{'id':q,'name':nm,'$ref':f'http://x/v2/providers/{q}?lang=en'},'propBets':{'$ref':f'{ref}/odds/{q}/propBets'}} for q,nm in(('58','ESPN BET'),('100','DraftKings'))])
        return dict(count=len(its),pageIndex=k,pageCount=-(-len(its)//n),items=[dict(competition={'$ref':ref+'?lang=en'},provider={'$ref':'http://x/v2/casinos/100?lang=en'},type=dict(name=v['type']),athlete={'$ref':f"http://x/athletes/{v['athlete']}?lang=en"},open=v['open'],current=v['current']) for v in its[(k-1)*n:k*n]])
def register(D):
    D=pathlib.Path(D); (D/'REGISTRATION.json').write_text(json.dumps(dict(status='REGISTERED',stage=2,note='SYNTHETIC REHEARSAL ONLY',files={p:sha(ROOT/p) for p in FILES},stage1={f:sha(D/'stage1'/f) for f in STAGE1}),indent=1))
def write(D,kind,collect=True,first=None):
    D=pathlib.Path(D); D.mkdir(parents=True,exist_ok=True); (D/'SYNTHETIC').write_text('made-up data\n'); 
    if first: shutil.copytree(first,D/'stage1')
    else: MS.write(D/'stage1','noedge' if kind=='noedge' else 'edge'); quiet(S1.check,D/'stage1'); quiet(S1.read,D/'stage1')
    register(D); srv=Server(.2 if kind=='edge' else 0.)
    if collect: C.collect(D,srv.get,srv.grab)
    return srv
if __name__=='__main__': write(sys.argv[1],sys.argv[2],first=sys.argv[3] if len(sys.argv)>3 else None); print('SYNTHETIC. collected:',{k:v for k,v in json.loads((pathlib.Path(sys.argv[1])/'INPUTS.json').read_text()).items() if k!='sha256'})
