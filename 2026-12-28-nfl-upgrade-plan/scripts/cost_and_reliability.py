"""Scratch measurement, not production code. Both ratings in plain Python (no numpy), as the site would need: time, agreement with the study, and what one bad score does.
python3 cost_and_reliability.py REPO DATA_DIR FORECASTS.csv"""
import sys,csv,time,math; REPO,W,FC=sys.argv[1:4]; sys.path.insert(0,REPO); import nfl_winprob as nw
HL,CARRY,LAM,HF=6.,.7,3.,2.5; AL={'OAK':'LV','SD':'LAC','STL':'LA'}
def games(cut='2026-12-22'):
    out=[]
    for r in csv.DictReader(open(W+'/raw/games.csv')):
        if 2006<=int(r['season'])<=2026 and r['home_score'] not in('','NA') and r['gameday']<cut: out.append((int(r['season']),int(r['week']),AL.get(r['home_team'],r['home_team']),AL.get(r['away_team'],r['away_team']),float(r['home_score'])-float(r['away_score']),r['location']=='Home',r['game_type'],r['home_team'],r['away_team']))
    return sorted(out)
TEAMS=sorted({g[2] for g in games()})
def solve(gs,now,start,adjust):
    ix={t:i for i,t in enumerate(TEAMS)}; n=len(TEAMS); D=[LAM]*n; b=[0.]*n; A=[[0.]*n for _ in range(n)] if adjust else None
    for s,w,h,a,m,home,*_ in gs:
        k=.5**((now-w)/HL); i,j=ix[h],ix[a]; r=m-HF*home-(start[h]-start[a] if adjust else 0); D[i]+=k; D[j]+=k; b[i]+=k*r; b[j]-=k*r
        if adjust: A[i][j]-=k; A[j][i]-=k
    if not adjust: return {t:(b[i]+LAM*start[t])/D[i] for t,i in ix.items()}
    for i in range(n): A[i][i]=D[i]
    x=nw._solve(A,b); return {t:start[t]+x[i] for t,i in ix.items()}
def ratings(gs,adjust,only=None):
    prev={t:0. for t in TEAMS}; out={}
    for s in range(2006,2027):
        G=[g for g in gs if g[0]==s]; start={t:CARRY*v for t,v in prev.items()}
        for w in sorted({g[1] for g in G}):
            if only is None or s in only: out[s,w]=solve([g for g in G if g[1]<w],w,start,adjust) if any(g[1]<w for g in G) else start
        prev=solve(G,max(g[1] for g in G)+1,start,adjust); m=sum(prev.values())/len(prev); prev={t:v-m for t,v in prev.items()}
    return out
if __name__=='__main__':
    import pickle; gs=games(); R={}
    for name,adj in(('R, adjusted',True),('unadjusted',False)):
        t=time.time(); R[name]=ratings(gs,adj); a=time.time()-t; t=time.time(); ratings(gs,adj,only=(2026,)); print(f'{name}: every week since 2006 {a:.1f}s; what a page build needs (final ratings of each season, then this season) {time.time()-t:.1f}s')
    # does the plain version reproduce the study's forecasts?
    rows=[r for r in pickle.load(open(W+'/rows.pkl','rb'))[0]]; ok={(g[0],g[1],g[7],g[8]) for g in gs}; rows=[r for r in rows if (r['season'],r['week'],r['home'],r['away']) in ok]
    F={(int(r['season']),int(r['week']),r['home']):r for r in csv.DictReader(open(FC))}
    for name,col in(('R, adjusted','R rating added'),('unadjusted','no opponent adjustment')):
        nw.GAPS=('off','deff','to','margin','prior','rest','form'); nw.COLUMNS=('home',)+nw.GAPS+('qb','no_epa','no_margin'); q=[]
        for r in rows: v=R[name][r['season'],r['week']]; q.append(dict(r,features=dict(r['features'],form=v[AL.get(r['home'],r['home'])]-v[AL.get(r['away'],r['away'])])))
        t=time.time(); T=nw.walk_forward(q); d=[abs(x['p_model']-float(F[x['season'],x['week'],x['home']][col])) for x in T]; print(f'{name}: production fit code with one more input, {len(T)} games, largest difference from the study {max(d):.6f}; log loss {sum(nw.log_loss(x["p_model"],x["home_won"]) for x in T)/len(T):.4f}; walk-forward refit {time.time()-t:.0f}s')
    # one wrong or missing score, 2026 week 3, seen from week 4 and week 12
    big=next(g for g in gs if g[0]==2026 and g[1]==3)
    for what,change in(('one game missing',lambda g:None),('one score sign flipped, a 30-point win read as a loss',lambda g:g[:4]+(-30.,)+g[5:])):
        base=[g if g!=big else g[:4]+(30.,)+g[5:] for g in gs]; bad=[x for x in (g if g!=big else change(big) for g in gs) if x]
        for name,adj in(('R, adjusted',True),('unadjusted',False)):
            A,B=ratings(base,adj,(2026,)),ratings(bad,adj,(2026,)); print(what,'|',name,{w:'two clubs up to %.1f points, the other 30 up to %.1f'%(max(abs(A[2026,w][t]-B[2026,w][t]) for t in big[2:4]),max(abs(A[2026,w][t]-B[2026,w][t]) for t in TEAMS if t not in big[2:4])) for w in(4,12)})
