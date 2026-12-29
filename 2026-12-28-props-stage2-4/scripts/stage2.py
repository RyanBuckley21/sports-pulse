"""Stage 2 and the final reading, one time. NOT TO BE RUN ON REAL DATA before Ryan approves a stage 2 registration; guard2.py refuses.
  python stage2.py --check DATA    selections written and hashed first, then stop checks and a dry run on coin flips. Opens no result.
  python stage2.py --read  DATA    results, once.
DATA holds what collect2.py froze, and stage1/: stage 1's private inputs with its CHECK.json and results.txt, which must be the published ones.
The method is stage 1's own code, imported from its registered folder. This file adds dates, the part-season schedule, pooling and the report."""
import sys,os,json,gzip,hashlib,pathlib,datetime as dt,numpy as np,pandas as pd
from guard2 import *
import lib,stage1 as S1
from lib import *
BOOK,EDGE,DRAWS=S1.BOOK,S1.EDGE,S1.DRAWS; LIMITS={**S1.LIMITS,'bets':1000}
SENTENCE='By itself stage 2 has a range of about 4.6 points either way. It can agree with the pooled result. It can rarely prove it.'
OFF=('STATUS_POSTPONED','STATUS_CANCELED'); LEFT_OUT={'CC':'cup final','ALLSTAR':'All-Star game'}   # seen on ESPN's 2024-25 scoreboard; every other type but STD is unknown and stops
def frame(S,y):
    """the days: every one asked for, none outside, counts matching. Runs before any filter."""
    a,b=[d.isoformat() for d in ASK[y]]; g=pd.DataFrame(S['games']); want=pd.date_range(a,b).strftime('%Y-%m-%d').tolist()
    if list(S['days'])!=want: raise Stop(f'{y}: the days asked for are not exactly {a} to {b}')
    if g.game.duplicated().any(): raise Stop(f'{y}: a game is listed twice')
    if not g.date.between(a,b).all(): raise Stop(f'{y}: a game outside {a} to {b}')
    if g.date.value_counts().reindex(want,fill_value=0).tolist()!=list(S['days'].values()): raise Stop(f'{y}: a day does not hold the games it was answered with')
    x=g[~g.kind.isin((1,2))|((g.kind==2)&~g.type.isin(('STD',*LEFT_OUT)))|(g['std']!=(g.type=='STD'))]
    if len(x): raise Stop(f'{y}: {len(x)} games of an unknown type, first {x.game.iloc[0]}: {x.kind.iloc[0]}, {x.type.iloc[0]}')
    return g
def tidy(g,y): g=g.assign(season=y,date=pd.to_datetime(g.date)); return g[['season','game','date','home','away','hs','as_']].sort_values(['date','game']).reset_index(drop=True)
def whole_season(S):
    """2025-26, history only: stage 1's own rule, 1,230 games and 82 a club"""
    frame(S,PAST)
    try: return tidy(lib.schedule({PAST:S['games']}).assign(date=lambda d:d.date.dt.strftime('%Y-%m-%d')),PAST)
    except AssertionError as e: raise Stop(str(e))
def part_season(S):
    """2026-27 to December 26. There is no 1,230 to count to, so each club's record is the independent count: after its n-th listed game the
    scoreboard's own wins and losses must equal those worked out from the listed scores. One game missing breaks it from then on.
    A single wrong record is excused only when the same club's NEXT listed game is right, which confirms the count through both: on 2024-25's
    scoreboard one of 448 games showed both clubs' final records of the season. Never the last listed game, never two in a row, at most 1%."""
    g=frame(S,STAGE); g=g[(g.kind==2)&g['std']]; g=g[g.done|~g.state.isin(OFF)]
    if not g.done.all(): raise Stop(f'{STAGE}: {int((~g.done).sum())} games are not finished')
    if g[['hs','as_']].isna().any().any() or (g.hs==g.as_).any(): raise Stop(f'{STAGE}: a finished game has no winner')
    if set(g.home)|set(g.away)!=set(range(1,31)): raise Stop(f'{STAGE}: the clubs are not the 30 NBA clubs')
    h=g.assign(club=g.home,win=g.hs>g.as_,rec=g.home_record); a=g.assign(club=g.away,win=g.as_>g.hs,rec=g.away_record); c=pd.concat([h,a]).sort_values(['club','date'])
    if c.duplicated(['club','date']).any(): raise Stop(f'{STAGE}: a club plays twice on one day')
    c['w']=c.groupby('club').win.cumsum().astype(int); c['l']=c.groupby('club').cumcount()+1-c.w; c['bad']=[not isinstance(r,(list,tuple)) or list(r)!=[w,l] for r,w,l in zip(c.rec,c.w,c.l)]; c['next']=c.groupby('club').bad.shift(-1); n=c[c.bad&(c.next==False)]; bad=list(c[c.bad&(c.next!=False)][['club','date']].itertuples(index=False,name=None)) or (list(n[['club','date']].itertuples(index=False,name=None)) if len(n)>.01*len(c) else [])
    if bad: raise Stop(f'{STAGE}: {len(bad)} club records do not match the listed games, first club {bad[0][0]} on {bad[0][1]}')
    s=tidy(g,STAGE); s['window']=s.date.dt.date.between(OPEN,LAST); s.attrs['excused']=len(n); return s
def reconcile(b,S,s):
    """the second source: every box-score game between two NBA clubs must be one of the COUNTED games, or one the scoreboard names as a cup
    final or All-Star game. Listed is not enough: a postponed, preseason or unknown game with a box score stops everything."""
    b=b[b.team_id.astype(int).between(1,30)]; out={e['game'] for e in S['games'] if e['kind']==2 and e['type'] in LEFT_OUT}; x=sorted(set(b.game_id.astype(str))-set(s.game)-out)
    if x: raise Stop(f'{len(x)} box-score games are not among the counted games, first {x[0]}')
def load(D,syn):
    """dates are enforced here, before anything is worked out"""
    S={y:json.loads((D/f'schedule_{y}.json').read_text()) for y in(PAST,STAGE)}; past,now=whole_season(S[PAST]),part_season(S[STAGE]); B=[]
    for y in(PAST,STAGE):
        b=pd.read_parquet(D/f'box_{y}.parquet'); d=pd.to_datetime(b.game_date).dt.date; a,z=ASK[y]
        if not ((d>=a)&(d<=z)).all() or not (b.season_type==2).all(): raise Stop(f'box_{y}: a row outside {a} to {z} or outside the regular season')
        reconcile(b,S[y],past if y==PAST else now); B.append(b)
    R=json.load(gzip.open(D/'openings.json.gz')); w=set(now.game[now.window])
    if set(R)-w: raise Stop('lines for a game outside October 27 to December 26, 2026')
    s=pd.concat([past,now.drop(columns='window')],ignore_index=True); real_or_made_up(list(s.game)+list(R),syn); b,why=box(pd.concat(B),s); return s,b,why,{g:{BOOK:v[BOOK]} for g,v in R.items() if BOOK in v},w
def steps1to5(R,b,s,F):
    """stage 1's steps, for this season"""
    m0=eligible(select(R,STAGE,'open'),b,s,clean=False).sort_values(KEY).reset_index(drop=True); bad=broken(m0); t=bet(m0[~bad],F); t['bet']=t.ev>EDGE; return m0,bad,t
def coverage(t,s,w):
    """denominator from the schedule alone: finished games in the window whose two clubs had both played earlier that season, October 20s included"""
    S=s[s.season==STAGE]; tg=pd.concat([S[['game','date',k]].rename(columns={k:'club'}) for k in('home','away')]).sort_values(['club','date','game']); tg['k']=tg.groupby('club').cumcount(); f=tg.groupby('game').k.min(); den=set(f[f>=1].index)&w; n=t.groupby('game').size(); return den,len(den&set(n[n>=10].index))
def first(D,syn,F):
    """stage 1's rows as they were: same inputs, same selections, same statuses, or stop. Opens no result."""
    d=D/'stage1'; k=json.loads((d/'CHECK.json').read_text())
    if not k['passed'] or {f:sha(d/f) for f in S1.INPUTS}!=k['inputs']: raise Stop('FINGERPRINT: a stage 1 input is not the checked one')
    s,b,why,R=S1.load(d,syn); m0,bad,t=S1.steps1to5(R,b,s,F)
    if hashlib.sha256(S1.text(t).encode()).hexdigest()!=k['selections_sha256']: raise Stop('FINGERPRINT: the stage 1 selections are not the checked ones')
    x=status(t.assign(before=night_before(t,b,s,why)),presence(b))
    if x[x.bet].status.value_counts().to_dict()!=k['counts']['status']: raise Stop('the stage 1 statuses are not the checked ones')
    return x,b,s,R
def lines(T): return [f"  {n} {'holds' if ok else 'MISSES'}  {d}: {v}" for n,d,ok,v,_ in T]
def judge(g,F,draws):
    """the five numbers, from stage 1's own primary(), and the bets behind them"""
    T,_,p=S1.primary(g,F,draws); d=np.where(p.r>0,p.r*.96,p.r); e=p.r[p.before=='no']; low={q[0]:q[4] for q in T}; return dict(text={q[0]:(q[1],q[3]) for q in T},low=low,C=p.r.mean(),D=d.mean(),E=e.mean(),p=p)
def rule(two,both):
    """every line of revision 4's final reading: (where, test, needs, holds)"""
    return [('stage 2 alone','C','above zero',two['C']>0),('stage 2 alone','D','above zero',two['D']>0)]+[('pooled',k,'range above zero',both['low'][k]>0) for k in 'ABC']+[('pooled',k,'above zero',both[k]>0) for k in 'DE']
def pool(x1,x2): return pd.concat([x1,x2],ignore_index=True)   # one player keeps one id in both seasons, so he is one cluster; nights never repeat
def check(D):
    reg,syn=registered(D); D=pathlib.Path(D)
    if not (D/'INPUTS.json').exists(): raise Stop('no frozen inputs')
    inp=exact(json.loads((D/'INPUTS.json').read_text()).get('sha256'))
    if inp!={f:sha(D/f) for f in NAMES}: raise Stop('FINGERPRINT: an input is not the frozen one')
    if reg['stage1']!={f:sha(D/'stage1'/f) for f in STAGE1}: raise Stop('FINGERPRINT: the stage 1 record is not the registered one')
    if (D/'CHECK_STARTED').exists() or (D/'READ_STARTED').exists(): raise Stop('already checked: the check is made once')
    os.close(os.open(D/'CHECK_STARTED',os.O_CREAT|os.O_EXCL|os.O_WRONLY))
    F=S1.frozen()[0]; s,b,why,R,w=load(D,syn); m0,bad,t=steps1to5(R,b,s,F); (D/'selections.csv').write_text(S1.text(t)); h=sha(D/'selections.csv')   # fixed here, before who played is joined
    den,num=coverage(t,s,w); nights=m0.groupby([m0.date,m0.mk]).ngroups; dropped=m0[bad].groupby([m0[bad].date,m0[bad].mk]).ngroups; x=status(t.assign(before=night_before(t,b,s,why)),presence(b)); c=x[x.bet]; pc=played(c); st=c.status.value_counts().to_dict(); nb=max(len(c),1); v=lambda p:sum(k for q,k in st.items() if q.startswith(p))
    MG={q:len(den&set(t.game[t.mk==q]))/len(den) for q in K}; MB={q:int((pc.mk==q).sum()) for q in K}; N=dict(coverage=num/len(den),broken=dropped/max(nights,1),bets=len(c),unresolved=v('unresolved')/nb,void=v('void')/nb,bad_boxes=len(why)/len(s),market_games=min(MG.values()),market_bets=min(MB.values()),rested_bets=int((pc.before=='no').sum())); fail=[k for k in LIMITS if (N[k]<LIMITS[k] if k in S1.LEAST_OF else N[k]>LIMITS[k])]
    dry='not run'
    if not fail:   # both the stage 2 and the pooled reading, coin flips for BOTH stages' results
        try:
            x1=first(D,syn,F)[0]; rg=np.random.default_rng(1); coin=lambda q:q.assign(act=q.L+rg.choice([-1.,1.],len(q))); g1,g2=coin(played(x1)),coin(played(x)); J=[judge(g,F,200) for g in(g2,pool(g1,g2))]; assert all(np.isfinite([*j['low'].values(),j['C'],j['D'],j['E']]).all() for j in J),'a test has no number'; rule(*J); dry='completed'
        except (Exception,Stop) as e: dry=f'{type(e).__name__}: {e}'; fail.append('dry run')
    n1=S1.safe(lambda:len(c.merge(eligible(select(R,STAGE,'current'),b,s)[KEY],on=KEY)))
    o=dict(stage=2,synthetic=syn,passed=not fail,failed=fail,values=N,limits=LIMITS,counts=dict(covered_games=num,covered_out_of=len(den),window_games=len(w),market_nights_dropped=dropped,market_nights=nights,eligible=len(t),bets=len(c),status=st,market_games=MG,market_bets_played=MB,dry_run=dry,bets_with_a_last_price_not_a_stop=n1,bad_boxes=pd.Series(why,dtype=object).value_counts().to_dict()),inputs=inp,stage1=reg['stage1'],selections_sha256=h)
    (D/'CHECK.json').write_text(json.dumps(o,indent=1,default=float)); print(('SYNTHETIC DATA. ' if syn else '')+('CHECK PASSED' if not fail else 'VOID: '+', '.join(fail))); print(json.dumps({k:o[k] for k in('values','counts','selections_sha256')},indent=1,default=float)); return o
def last_values(R,b,s,p,y,CAL,A):
    """each bet's value at the last price, by stage 1's method, kept a row a bet so that two stages can be pooled"""
    l=eligible(select(R,y,'current'),b,s); j=p.merge(l[KEY+['L','q']].rename(columns=dict(L='L1',q='q1')),on=KEY,validate='one_to_one')
    for nm in('listed','corrected'):
        u=np.zeros(len(j))
        for q in K: i=(j.mk==q).values; q1=j.q1[i].values; u[i]=shift(q1 if nm=='listed' else ex(CAL[q][0][0]+CAL[q][0][1]*lo(q1)),j.L1[i].values,j.L[i].values,A[q])
        j[nm]=np.where(j.over,u,1-u)*j.odds-1
    return j
def word(j,n):
    if len(j)<50: raise ValueError('too few')
    f=lambda r:ret(r,j.date,j.ath,DRAWS); a,c,d=f(j.listed),f(j.corrected),f(j.r-j.corrected); l,h=widest(c); dl,dh=widest(d); assert np.isfinite([l,h,dl,dh]).all(); w='agrees' if l>0 else 'disagrees' if h<0 else 'does not settle it'
    return f"the last price {w}{', a meaningful disagreement' if w=='disagrees' or dl>0 or dh<0 else ''}",f'as listed {shw(a)}; corrected {shw(c)}; return minus the corrected value {shw(d)}; {n-len(j)} of {n} bets have no eligible last price'
def last_word(f):
    q=S1.safe(f); return q if isinstance(q,tuple) else ('the last price is NOT AVAILABLE',q)
def report(syn,two,both,L):
    V=rule(two,both); ok=all(v[3] for v in V); t2,tp=two['text'],both['text']; show={k:f"{t2[k][0].split(', needs')[0]}: {t2[k][1]}" for k in t2}; mk=lambda w,k:next(('holds ' if v[3] else 'MISSES')+f' ({v[2]})' for v in V if v[:2]==(w,k))
    out=['SYNTHETIC DATA. MEANS NOTHING ABOUT ANY BET.'] if syn else []
    out+=[f"Stage 2 alone: return {t2['C'][1]} bets; {L['two'][0]}.",SENTENCE,f"  C {mk('stage 2 alone','C')}  return: {t2['C'][1]}",f"  D {mk('stage 2 alone','D')}  winnings 4% smaller: {t2['D'][1]}"]+[f'  {k} shown  {show[k]}' for k in 'ABE']
    out+=['',f"FINAL: {"every test holds. This authorizes only a proposal to collect prices with their times, subject to Ryan's separate approval" if ok else 'a required test misses. Prop modeling closes'}; both stages pooled, {L['both'][0]}."]+[f"  {k} {mk('pooled',k)}  {tp[k][0].split(', needs')[0]}: {tp[k][1]}" for k in 'ABCDE']
    return out+['','Last price',f"  stage 2: {L['two'][1]}",f"  pooled: {L['both'][1]}"],ok
def read(D):
    reg,syn=registered(D); D=pathlib.Path(D)
    if not (D/'CHECK.json').exists(): raise Stop('no check on file')
    k=json.loads((D/'CHECK.json').read_text())
    if not k['passed']: raise Stop('VOID: '+', '.join(k['failed']))
    if (D/'READ_STARTED').exists(): raise Stop('already read: stage 2 is read once')
    if exact(k['inputs'])!={f:sha(D/f) for f in NAMES} or exact(json.loads((D/'INPUTS.json').read_text()).get('sha256'))!=k['inputs'] or k['stage1']!=reg['stage1'] or reg['stage1']!={f:sha(D/'stage1'/f) for f in STAGE1}: raise Stop('FINGERPRINT: an input changed after the check')
    F,PO,CAL,A=S1.frozen(); s,b,why,R,w=load(D,syn); m0,bad,t=steps1to5(R,b,s,F)
    if hashlib.sha256(S1.text(t).encode()).hexdigest()!=k['selections_sha256']: raise Stop('FINGERPRINT: the selections are not the checked ones')
    x=status(t.assign(before=night_before(t,b,s,why)),presence(b))
    if x[x.bet].status.value_counts().to_dict()!=k['counts']['status']: raise Stop('the statuses are not the checked ones')
    # stage 1 was read already. It must come back to its published lines, character for character, or stage 2 stays unopened.
    x1,b1,s1,R1=first(D,syn,F); g1=played(lib.results(x1,b1)); T1,_,p1=S1.primary(g1,F,DRAWS); old=(D/'stage1'/'results.txt').read_text().split('\n'); mine=lines(T1)
    if [q for q in old if q[:4] in('  A ','  B ','  C ','  D ','  E ')]!=mine: raise Stop('stage 1 does not come back to its published result')
    os.close(os.open(D/'READ_STARTED',os.O_CREAT|os.O_EXCL|os.O_WRONLY))   # from here on this is the one reading
    x=lib.results(x,b); c=x[x.bet]; g=played(x); two,both=judge(g,F,DRAWS),judge(pool(g1,g),F,DRAWS); none=dict(two=('the last price has not been worked out yet','-'),both=('the last price has not been worked out yet','-')); put=lambda L:(D/'results.txt').write_text('\n'.join(L)+'\n'); out,ok=report(syn,two,both,none); put(out)   # on disk before anything optional
    p=two['p']; j2=S1.safe(lambda:last_values(R,b,s,p,STAGE,CAL,A)); j1=S1.safe(lambda:last_values(R1,b1,s1,p1,S1.STAGE,CAL,A)); L=dict(two=last_word(lambda:word(j2,len(p))),both=last_word(lambda:word(pool(j1,j2),len(p)+len(p1)))); out,ok=report(syn,two,both,L)
    out+=['',f"Stage 2 bets {len(c)}: {c.status.value_counts().to_dict()}; night before {p.before.value_counts().to_dict()}",'Stage 1, already published and unchanged:']+mine+['','Shown beside stage 2, decides nothing']; put(out)
    B=S1.safe(lambda:S1.beside(g,p,c,PO)); out+=[f'  {n}: {S1.safe(f)}' for n,f in B] if isinstance(B,list) else [f'  {B}']; put(out); print('\n'.join(out)); return ok
if __name__=='__main__':
    try:
        if len(sys.argv)!=3 or sys.argv[1] not in('--check','--read'): raise Stop(__doc__)
        dict([('--check',check),('--read',read)])[sys.argv[1]](sys.argv[2])
    except Stop as e: print('STOPPED.',e); sys.exit(2)
