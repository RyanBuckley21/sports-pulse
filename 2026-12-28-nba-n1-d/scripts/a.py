from lib import *; import time
W=load(); P=forecasts(W); R=close(); W['c']=W.game_id.map(R[R.ok].groupby('game_id').p.median()); T=(W.season>=2021).values; W=W[T].reset_index(drop=True); L={k:lo(v[T]) for k,v in P.items()}
F=pd.read_csv('/tmp/orig/nba-player-strength-research.d/nba-player-strength-report/forecasts-2.csv',dtype={'game_id':str}).set_index('game_id'); L['N7']=lo(F.N7.reindex(W.game_id).values.astype(float)); y=W.y.values; c=lo(W.c.values); day=W.date.values
W.to_pickle('/tmp/k/W1.pkl'); pd.to_pickle(L,'/tmp/k/L.pkl')
print('games',len(W),'priced',np.isfinite(c).sum()); d=L['N1']-L['D']; print('LEAD close + (N1-D), day bootstrap',show(fit([c,d],y,day,B=1000)))
print('A3 no report: N6-C',show(fit([c,L['N6']-L['C']],y,day,B=1000)),'| N7(8:30AM)-D',show(fit([c,L['N7']-L['D']],y,day)),'| N6-D',show(fit([c,L['N6']-L['D']],y,day)))
print('   both: N6-C, and the rest (N1-D)-(N6-C):',show(fit([c,L['N6']-L['C'],d-(L['N6']-L['C'])],y,day,j=2)),'|',show(fit([c,L['N6']-L['C'],d-(L['N6']-L['C'])],y,day,j=3)))
# how much of the actual line-up news does N1-D carry
print('corr of N1-D with NX-N1 (leaked line-ups)',round(np.corrcoef(d,L['NX']-L['N1'])[0,1],3)); print('N1-D with NX-N1 also in:',show(fit([c,d,L['NX']-L['N1']],y,day)))
# A4
V=pd.concat([pd.read_pickle('/tmp/w0/nba2/out/v1718.pkl'),pd.read_pickle('/tmp/w0/nba2/out/values.pkl')]); V=V[V.week<'2026-06-01']; M=pd.read_pickle('/tmp/w0/nba2/out/minutes.pkl')
W0=load(); wk=np.array(sorted(V.week.unique())); G=dict(tuple(V.groupby('week'))); sea=lambda w:w.year+(w.month>=9)
def shifted(k):
    out=[]
    for w in pd.to_datetime(wk):
        if w<pd.Timestamp('2018-10-01'): continue
        if k=='season':
            s=sea(w); s=2020 if pd.Timestamp('2020-07-01')<w<pd.Timestamp('2020-09-01') else s; q=[u for u in pd.to_datetime(wk) if pd.Timestamp(s-1,9,1)<=u<=w and not(s==2021 and u<pd.Timestamp('2020-12-01'))]; u=q[0]
        else:
            t=w-pd.Timedelta(days=7*k); q=[u for u in wk if u<=t] if k>=0 else [u for u in wk if u>=t]; u=(q[-1] if k>=0 else q[0]) if q else w
        out.append(G[pd.Timestamp(u)].assign(week=w))
    return pd.concat(out)
base=None
for k in(0,-1,1,2,4,8,'season'):
    f=attach(shifted(k),M,('rep','emb')); w=W0.drop(columns=['v_rep','v_emb','va_rep']).merge(f,left_on='game_id',right_index=True,how='left'); w['va_rep']=w.v_rep-w.v_emb; p=wf_margin(w,ARMS['N1'],list(SE))[0].values[T]; l=lo(p); base=l if k==0 else base
    r=fit([c,l-L['D']],y,day); print(f'A4 values {k!s:>6} weeks old: N1 log loss {ll(p,y).mean():.4f} | weight',show(r),'| only the change against fresh values, beside close + (N1-D):',show(fit([c,d,l-base],y,day,j=3)) if k!=0 else '')

# added after writing the report's first draft: both at once, no injury report AND last season's player values
f=attach(shifted('season'),M,('non','emb')); w=W0.drop(columns=['v_non','v_emb','va_non']).merge(f,left_on='game_id',right_index=True,how='left'); w['va_non']=w.v_non-w.v_emb; print('A3+A4 no report and last season\'s values, minus C:',show(fit([c,lo(wf_margin(w,ARMS['N6'],list(SE))[0].values[T])-L['C']],y,day)))
