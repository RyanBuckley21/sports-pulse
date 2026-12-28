"""Made-up seasons for the rehearsal. No real player, price, game or result. python make_synthetic.py DIR edge|noedge
edge: the made-up book misjudges each line, so a projection helps. noedge: the book knows the true average.
On one night the opening rebounds lines belong to another market, as happened twice in 2023-24."""
import sys,json,gzip,pathlib,hashlib,numpy as np,pandas as pd
from scipy.stats import nbinom
from guard import FILES,ROOT,sha
RT=dict(rebounds=.18,assists=.12,three_point_field_goals_made=.06); TY=dict(zip(RT,('Total Rebounds','Total Assists','Total 3-Point Field Goals')))
def rounds():
    c=list(range(1,31)); out=[]
    for i in range(82): out.append([(c[k],c[29-k]) if (i+k)%2 else (c[29-k],c[k]) for k in range(15)]); c=[c[0],c[-1]]+c[1:-1]
    return out
def season(y,rg,err):
    days=pd.date_range(f'{y-1}-10-19',periods=165); pick=sorted(rg.choice(165,82,replace=False)); S,B,R=[],[],{}; base=np.array([34,32,30,28,26,24,22,18,14,12.]); rate={c:v*rg.uniform(.6,1.5,(31,10)) for c,v in RT.items()}
    for n,(d,G) in enumerate(zip(pick,rounds())):
        for i,(h,a) in enumerate(G):
            g=f'9{y}{d:03d}{i:02d}'; day=days[d].date().isoformat(); sc={}; its=[]
            for t in(h,a):
                sits=rg.random(10)<.03; mi=np.clip(base+rg.normal(0,3,10),4,44); mi[sits]=0; mi=np.round(mi*240/mi.sum(),2); mi[np.argmax(mi)]+=round(240-mi.sum(),2); pts=rg.poisson(mi*.46); sc[t]=int(pts.sum()); st={c:rg.negative_binomial(20,20/(20+mi*rate[c][t])) for c in RT}
                for k in range(12):
                    out=k>=10 or bool(sits[k]); B.append(dict(game_id=int(g),athlete_id=t*100+k,team_id=t,game_date=day,did_not_play=out,minutes=np.nan if out else mi[k],points=np.nan if out else float(pts[k]),**{c:np.nan if out else float(st[c][k]) for c in RT}))
                    if k>=7: continue   # lines for seven a club, prices set from the club's usual minutes, never from tonight's
                    for c in RT:
                        true=base[k]*rate[c][t,k]; now=[]
                        for mu in(true*np.exp(rg.normal(0,err)),true*np.exp(rg.normal(0,err/4))):   # opening, then a last price nearer the truth
                            L=max(0,round(mu-.3))+.5+(12 if n==40 and c=='rebounds' and not now else 0); q=float(np.clip(nbinom.sf(np.floor(L)-(12 if L>mu+10 else 0),20,20/(20+mu)),.2,.8)); now.append((L,round(1/(q*1.06),3),round(1/((1-q)*1.06),3)))
                        for s,w in(('over',1),('under',2)): its.append(dict(type=TY[c],athlete=str(t*100+k),open={'target':{'value':now[0][0]},s:{'decimal':now[0][w]}},current={'target':{'value':now[1][0]},s:{'decimal':now[1][w]}}))
            S.append(dict(game=g,date=day,kind=2,std=True,done=True,home=h,away=a,hs=sc[h],as_=sc[a])); R[g]={'DraftKings':its}
    return S,pd.DataFrame(B),R
def write(D,kind,seed=5):
    D=pathlib.Path(D); D.mkdir(parents=True,exist_ok=True); rg=np.random.default_rng(seed)
    for y in(2022,2023):
        S,B,R=season(y,rg,.2 if kind=='edge' else 0.); (D/f'schedule_{y}.json').write_text(json.dumps(S)); B.to_parquet(D/f'box_{y}.parquet')
    with gzip.GzipFile(D/'openings.json.gz','wb',mtime=0) as f: f.write(json.dumps(R).encode())
    (D/'SYNTHETIC').write_text('made-up data\n'); register(D)
def register(D): D=pathlib.Path(D); (D/'REGISTRATION.json').write_text(json.dumps(dict(status='REGISTERED',stage=1,note='SYNTHETIC REHEARSAL ONLY',files={p:sha(ROOT/p) for p in FILES},openings_sha256=sha(D/'openings.json.gz')),indent=1))
if __name__=='__main__': write(sys.argv[1],sys.argv[2])
