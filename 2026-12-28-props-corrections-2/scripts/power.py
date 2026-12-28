"""Power of the FULL rule, by simulation on examined 2023-24 DraftKings openings (real prices, projections, players and nights; results drawn at random).
The truth is the no-vig price plus k times the frozen weight of the projection, level refitted for each k. Results are independent given that truth, as development data
suggest (clustering barely widened a range); every range is widened by 5% to stand for 'the widest of three'."""
import json,numpy as np,pandas as pd,core as C
from core import *
o=pd.read_pickle('/tmp/d/o2.pkl'); J=json.load(open('../evidence/proposed_fit.json')); F={c:(np.array([v['constant'],v['novig'],v['projection']]),v['scale']) for c,v in J['fit'].items()}
a=played(o[o.season==2024]).copy(); a=a[a.act!=a.L].sort_values('date'); t=bet(a,F); t['bet']=t.ev>.02; cum=t.groupby('date').game.nunique().cumsum(); d2=cum[cum>=420].index[0]; S2=t[t.date<=d2]; X=lambda t:np.c_[pd.get_dummies(t.mk).values.astype(float),pd.get_dummies(t.mk).values*lo(t.q.values)[:,None],(t.proj-t.L)/t.mk.map({c:F[c][1] for c in K})]
W=1.96*1.05; R=1500; rg=np.random.default_rng(11); print(f'stage 1 stand-in: {t.game.nunique()} games, {int(t.bet.sum())} bets; stage 2 stand-in: first {S2.game.nunique()} games, {int(S2.bet.sum())} bets')
def truth(t,k):
    Z=X(t); off=k*np.array([F[c][0][2] for c in t.mk])*Z[:,-1]; y=(t.act>t.L).values.astype(float); Q=Z[:,:-1]; b=np.zeros(Q.shape[1])
    for _ in range(25): p=ex(Q@b+off); b+=np.linalg.solve((Q.T*(p*(1-p)))@Q,Q.T@(y-p))
    return ex(Q@b+off)
def draw(t,p):
    y=(rg.random((R,len(t)))<p).astype(np.float32); Z=X(t); H=(Z.T*(p*(1-p)))@Z; b0=np.linalg.lstsq(Z,lo(p),rcond=None)[0]; g=ex(Z@b0); H=(Z.T*(g*(1-g)))@Z; sc=(y-g.astype(np.float32))@Z
    c=t.bet.values; ov=t.over.values[c]; od=t.odds.values[c]; yy=y[:,c]; win=np.where(ov,yy,1-yy); r=win*od-1; pv=(t.prev!=1).values[c]
    s=(t.mk+np.where(t.over,'/over','/under')).values[c]; base=np.zeros((R,)); var=np.zeros(R); n=c.sum()
    for q in np.unique(s): m,sd_=q.split('/'); k=(t.mk==m).values; oo=t.po.values[k] if sd_=='over' else t.pu.values[k]; rr=(y[:,k] if sd_=='over' else 1-y[:,k])*oo-1; w=(s==q).mean(); base+=w*rr.mean(1); var+=w*w*rr.var(1)/k.sum()
    return dict(H=H,sc=sc,b=b0,n=n,r=r.sum(1),r2=(r**2).sum(1),d=(np.where(r>0,r*.96,r)).sum(1),e=r[:,pv].sum(1),ne=pv.sum(),base=base)
def stats(P):
    H=sum(p['H'] for p in P); b0=P[0]['b']; w=b0[-1]+np.linalg.solve(H,sum(p['sc'].T+(p['H']@(p['b']-b0))[:,None] for p in P))[-1]; sw=np.linalg.inv(H)[-1,-1]**.5; n=sum(p['n'] for p in P); m=sum(p['r'] for p in P)/n; se=(sum(p['r2'] for p in P)/n-m*m)**.5/n**.5; B=m-sum(p['n']*p['base'] for p in P)/n
    return dict(A=w-W*sw>0,B=B-W*se>0,m=m,se=se,C=m-W*se>0,D=sum(p['d'] for p in P)/n>0,E=sum(p['e'] for p in P)/sum(p['ne'] for p in P)>0)
print('k = share of the frozen projection weight that is true. All figures: share of 1,500 made-up studies\n k   true return | stage 1 goes on | FULL RULE passes | test C alone (pooled, after stage 1) | final fails only on stage 2 alone after 4% cut | stage 2 alone clear of zero')
for k in(0,.25,.5,.75,1,1.25,1.5):
    p=truth(t,k); tr=np.where(t.over,p,1-p)[t.bet]@t.odds[t.bet]/t.bet.sum()-1; a1=draw(t,p); a2=draw(S2,p[(t.date<=d2).values]); s1,s2,f=stats([a1]),stats([a2]),stats([a1,a2]); go=s1['A']&s1['B']&(s1['m']>=.02)&s1['D']&s1['E']; f0=go&f['A']&f['B']&f['C']&f['D']&f['E']&(s2['m']>0); full=f0&s2['D']
    print(f"{k:4.2f}  {tr:+6.1%}   | {go.mean():6.1%} | {full.mean():6.1%} | {(go&f['C']).mean():6.1%} | {(f0&~full).mean():6.1%} | {s2['C'].mean():6.1%}"+(f"   (stage 2 range: about +-{100*W*s2['se'].mean():.1f} points, stage 1 +-{100*W*s1['se'].mean():.1f}, pooled +-{100*W*f['se'].mean():.1f})" if k==0 else ''),flush=True)
