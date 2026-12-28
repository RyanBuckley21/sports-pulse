"""Does the number on Winners beat the market at the same moment? Games to 2026-12-21 only.
    REPO=/path/to/sports-pulse (full history)   NFL_GAMES=/path/to/nflverse games.csv
Each line: first forecast against second, same games. Below zero means the first was better."""
import csv, collections, datetime as dt, json, math, os, subprocess, zoneinfo
from concurrent.futures import ThreadPoolExecutor
import core, numpy as np
from core import *
ET = zoneinfo.ZoneInfo("America/New_York")
ll=lambda p,y:-math.log(min(max(p if y else 1-p,1e-6),1))
def rep(name,rows): # rows: (day, a, b, y) loss a minus b
    c=collections.defaultdict(list)
    for d,a,b,y in rows: c[d].append((ll(a,y)-ll(b,y),(a-y)**2-(b-y)**2))
    A=np.array([[len(v),sum(x[0] for x in v),sum(x[1] for x in v)] for v in c.values()]);r=np.random.default_rng(17)
    m=A[r.integers(0,len(A),(10000,len(A)))].sum(1); q=np.quantile(m[:,1]/m[:,0],[.025,.975])
    sd=np.std([ll(a,y)-ll(b,y) for _,a,b,y in rows]); d=A[:,1].sum()/A[:,0].sum()
    L=lambda k:np.mean([ll(r_[k],r_[3]) for r_ in rows]); H=lambda k:sum((r_[k]>.5)==bool(r_[3]) for r_ in rows)
    print(f"{name}: n {len(rows)} clusters {len(A)} | log loss {L(1):.4f} vs {L(2):.4f} | diff {d:+.4f} [{q[0]:+.4f},{q[1]:+.4f}] | right {H(1)} vs {H(2)} | per-game sd {sd:.4f} | games for 80% power at .001: {(2.8*sd/.001)**2:,.0f}, at .005: {(2.8*sd/.005)**2:,.0f} | mean gap {100*np.mean([abs(r_[1]-r_[2]) for r_ in rows]):.2f} pts")
res=core.results()
later=core.later_prices(); days=core.same_day()
R=[];M=[];D=[]
snap={(r['sport'],str(r['game']['id']),r['capture_date']):r for r in core.snapshots()}
for d,G in days.items():
    for g in G:
        y=res.get((g['sport'],g['day'],g['id']))
        if y not in('won','lost'): continue
        y=y=='won'
        p=snap[(g['sport'],g['id'],d)]['prices']
        f=[novig(q['home'],q['away']) for b,q in p.items() if b!='draftkings' and q.get('home') and q.get('away')]
        if len(f)>=2: R.append((d,sum(f)/len(f),g['DK'],y))
        c=later.get((g['sport'],g['id']))
        if c and (c[1]-when(g['captured'])).total_seconds()>=3600: M.append((d,g['DK'],c[0],y))
rep('1. displayed average vs DraftKings, same capture',R)
k=[(a-b)**2/(2*b*(1-b)) for _,a,b,_ in R]
print('   if the displayed average were exactly right, its log-loss gain over DraftKings would be %.5f a game'%np.mean(k), '| games to see that: {:,.0f}'.format((2.8*np.std([ll(a,y)-ll(b,y) for _,a,b,y in R])/np.mean(k))**2))
rep('3a. DraftKings morning vs its last price, all three leagues',M)
print('   if the last price were exactly right, its log-loss gain over the morning one would be %.4f a game'%np.mean([(a-b)**2/(2*b*(1-b)) for _,a,b,_ in M]))

# --- the NFL Win Model beside DraftKings' price in the same stored build
P="data/insights.games.json"
g=lambda *a:subprocess.check_output(["git","-C",REPO,*a],text=True)
shas=g("log","origin/main","--first-parent","--reverse","--format=%H","--since=2026-11-01T00:00Z","--until=2026-12-22T04:00Z","--",P).split()
def load(s): 
    d=json.loads(g("show",s+":"+P)); return {k:[(i,x.get('slate_date'),x.get('odds'),x.get('win_prob'),x.get('status')) for i,x in d.get(k,{}).items()] for k in('nfl',)}
with ThreadPoolExecutor(4) as ex: S=list(ex.map(load,shas))
G={r['game_id']:r for r in csv.DictReader(open(os.environ['NFL_GAMES'])) if r['season']=='2026' and r['game_type']=='REG' and r['gameday']<='2026-12-21' and r['result'] not in('','NA')}
first={};last={}
for s in S:
    for i,sd,o,w,st in s['nfl']:
        if i not in G or not o or not w or w.get('home') is None or st!='Preview' or o.get('moneyline_off') or not o.get('home_ml') or not o.get('away_ml') or not o.get('captured_at'): continue
        r=G[i]; start=dt.datetime.fromisoformat(r['gameday']+'T'+r['gametime']).replace(tzinfo=ET); at=when(o['captured_at'])
        if at>=start: continue
        x=(r['gameday'],w['home'],novig(o['home_ml'],o['away_ml']),int(float(r['result'])>0),(start-at).total_seconds()/3600,w.get('fitted_at'),int(r['week']))
        if float(r['result'])==0: continue
        if at.astimezone(ET).date().isoformat()==r['gameday']: first.setdefault(i,x)
        last[i]=x
print(len(shas),'builds; finished REG games in Nov1-Dec21:',sum(r['gameday']>='2026-11-01' for r in G.values()))
for n,d in(('2a. NFL Win Model as served vs DraftKings, first build of game day',first),('2b. same, last build before kickoff',last)):
    v=list(d.values()); print('weeks',sorted({x[6] for x in v}),'median h before',sorted(x[4] for x in v)[len(v)//2]); rep(n,[x[:4] for x in v])

# --- how much a price's age costs
A={str(g['id']):g for g in json.load(open(REPO+'/data/nba_replay_2027.json'))['games'] if g['completed']}
Q=collections.defaultdict(list)
for r in core.rows('nba_prices.jsonl'):
    if r['type']!='price' or r['slate_date']>'2026-12-21' or not r.get('counted') or r['moneyline_off'] or not r['home_ml'] or not r['away_ml']: continue
    a,s=when(r['captured_at']),when(r['start'])
    if a<s and r['event_id'] in A: Q[r['event_id']].append((a,s,novig(r['home_ml'],r['away_ml']),r['slate_date'],r['home_ml_open'],r['away_ml_open']))
print('games with any quote',len(Q))
o=[];m=[];late=[]
for i,v in Q.items():
    v.sort(); y=int(A[i]['home_score']>A[i]['away_score']); s=v[0][1]; end=v[-1]
    h=(s-end[0]).total_seconds()/3600
    if h>2: continue
    late.append(h)
    if end[4] and end[5]: o.append((end[3],novig(end[4],end[5]),end[2],y))
    # price standing at 11 AM ET on game day: the last quote at or before it, if one is on file that day after 5 AM
    d=[q for q in v if q[0].astimezone(ET).date().isoformat()==q[3] and 5<=q[0].astimezone(ET).hour<11]
    if d: m.append((end[3],d[-1][2],end[2],y))
print('last quote median h before tip',sorted(late)[len(late)//2])
rep('3b. NBA opening price vs last (within 2 h of tip)',o)
rep('3c. NBA 5-11 AM price vs last (within 2 h of tip)',m)
