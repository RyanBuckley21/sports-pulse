"""Turn the raw rows into one main line a player, market and book. python lines.py  -> /tmp/d/lines.pkl, prints coverage (no results used)"""
import json,gzip,pandas as pd,numpy as np,collections
def dec(o):
    try: v=float(o)
    except (TypeError,ValueError): return np.nan
    return v if v>1 else np.nan
def rows(lg,y):
    R=json.load(gzip.open(f'/tmp/d/raw/{lg}_{y}.json.gz')); out=[]
    for g,bk in R.items():
        for b,its in bk.items():
            for k,i in enumerate(its):
                c,o=i.get('current') or {},i.get('open') or {}; d=(i.get('odds') or {}).get('decimal') or {}
                side='O' if 'over' in c or 'over' in o else 'U' if 'under' in c or 'under' in o else ''
                f=lambda z:((z.get('over') or z.get('under') or {}).get('decimal'))
                out.append((lg,y,g,b,i['athlete'],i['type'],side,k,(c.get('target') or {}).get('value'),(o.get('target') or {}).get('value'),dec(d.get('value') or f(c)),dec(d.get('open') or f(o)),i['lastUpdated']))
    return pd.DataFrame(out,columns='lg season game book ath type side k line oline p op stamp'.split())
def pairs(D):
    """over and under at one line. Labelled rows: by label. Unlabelled: two rows in a row at the same line, over first (checked in step1.py)."""
    key=['lg','season','game','book','ath','type']; D=D.copy()
    D['n']=D.groupby(key).k.transform('size'); D['i']=D.sort_values('k').groupby(key).cumcount(); lab=D.side!=''
    has=lab.groupby([D[c] for c in key]).transform('any')
    A=D[lab].copy(); B=D[~has&(D.n==2)].copy(); B['side']=np.where(B.i==0,'O','U'); Z=pd.concat([A.assign(how='label'),B.assign(how='order')])
    Z=Z.drop_duplicates(key+['side','line','oline','how'])
    o,u=[Z[Z.side==s].drop(columns=['side','k','n','i']) for s in 'OU']
    M=o.merge(u[key+['line','oline','p','op','stamp']],on=key,suffixes=('','_u'))
    M=M[(M.line==M.line_u)|(M.line.isna()&(M.oline==M.oline_u))]
    M['gap']=(1/M.p-1/M.p_u).abs().fillna(9); return M.sort_values('gap').drop_duplicates(key)
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor as P
    J=[('nba',2023),('nba',2024),('nba',2025),('nba',2026),('nfl',2023),('nfl',2024),('nfl',2025)]
    with P(4) as ex: Rs=list(ex.map(rows,*zip(*J)))
    L=[]
    for (lg,y),r in zip(J,Rs):
        r['ath']=r.ath.astype(str); m=pairs(r); L.append(m); print(f'\n== {lg} {y}: rows {len(r)}, games {r.game.nunique()}')
        t=m[m.type.isin(['Total Points','Total Rebounds','Total Assists','Total 3-Point Field Goals','Total Points, Rebounds, and Assists'])|m.type.str.contains(r'^Total (?:Receiving Yards|Rushing Yards|Receptions|Passing Yards) \(')]
        print(t.groupby(['type','book','how']).agg(n=('p','size'),games=('game','nunique'),line=('line','count'),oline=('oline','count'),price=('p','count'),oprice=('op','count'),moved=('line',lambda x:round(float((x!=t.loc[x.index,'oline']).mean()),2)),vig=('p',lambda x:round(float((1/x+1/t.loc[x.index,'p_u']-1).median()),3)) ).to_string())
    pd.concat(L).to_pickle('/tmp/d/lines.pkl')
