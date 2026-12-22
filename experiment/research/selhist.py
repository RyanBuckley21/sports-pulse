"""3C part 2: selection strategies over several seasons, slate by slate. Everything fitted uses earlier seasons only."""
import sys; sys.path.insert(0,'experiment/research')
from wfu import *; import json
S='work/'; lo=lambda p:np.log(p/(1-p)); ex=lambda x:1/(1+np.exp(-x))
N,PN,TN=pd.read_pickle(S+'data/nfl_P.pkl'); C,PC,_=pd.read_pickle(S+'data/cfb_P.pkl'); A,PB,TB=pd.read_pickle(S+'data/nba_P.pkl')
mem={'nfl':['core, margin regression','everything, logistic L2','gradient boosting, everything'],'cfb':['core, margin regression','everything, logistic L2','gradient boosting, everything'],'nba':['core + last-game absences','everything, logistic L2','gradient boosting, everything']}
G=pd.read_csv(S+'rost/games.csv',low_memory=False).set_index('game_id').home_team
b=pd.DataFrame([json.loads(l) for l in open('./data/cfb_backtest_2023_2025.jsonl')]); b['id']=b.game_id.astype(str); bk=b.drop_duplicates('id').set_index('id')
def mk(sp,D,P,T,slate,mkt,score,side):
    L=np.c_[tuple(lo(P[m]).values for m in mem[sp])]; f=pd.DataFrame(dict(sp=sp,s=D.season.values,slate=slate,day=pd.to_datetime(D[{'nfl':'gameday','cfb':'day','nba':'day'}[sp]]).values,y=D.y.values,mk=mkt.values,dh=D.dh.values.astype(float),da=D.da.values.astype(float),l=L.mean(1),sd=L.std(1),elo=P[{'nfl':'Elo + QB out','cfb':'Elo + home','nba':'Elo + home'}[sp]].values,sc=score,side=side,ng=D.ng.values)); return f[np.asarray(T)&f.y.notna().values&f.mk.notna().values&np.isfinite(f.l.values)].reset_index(drop=True)
n=mk('nfl',N,PN,TN,'nfl'+(N.season*100+N.week).astype(str),N.mk,N.sc_new.values,np.where(N.pick_new.isna(),np.nan,(N.pick_new==N.gid.map(G)).astype(float)))
idc=C.id; c_=mk('cfb',C,PC,C.season>=2018,'cfb'+(C.season*100+C.week+50*C.bowl.astype(int)).astype(str),C.fair,idc.map(bk.score).values,np.where(idc.map(bk['pick']).isna(),np.nan,(idc.map(bk['pick'])==idc.map(bk.home)).astype(float)))
a=mk('nba',A,PB,TB,'nba'+A.date.astype(str),A.fair,A.sc.values,(A.L>=0).astype(float).values)
for c in('fopen','ho','ao'):
    a[c]=A.loc[np.asarray(TB)&A.y.notna()&A.fair.notna(),c].values if len(a)==(np.asarray(TB)&A.y.notna()&A.fair.notna()).sum() else np.nan
print('sc notna',{f.sp.iloc[0]:(f.sc.notna().groupby(f.s).sum().to_dict()) for f in(n,c_,a)})
out=[]
for f,first in((n,2018),(c_,2023),(a,2021)):
    f['lm']=lo(f.mk); f['early']=(f.ng<10 if f.sp.iloc[0]=='nba' else f.ng<4).astype(float); f['le']=f.l*f.early; f['pcal']=np.nan; f['pcomb']=np.nan; f['pprod']=np.nan; f['ssc']=np.where(f.side==1,f.sc,-f.sc)
    for s in range(first,f.s.max()+1):
        tr,te=f[(f.s<s)&(f.s>=s-5)],f[f.s==s]
        if len(te)==0: continue
        f.loc[te.index,'pcal']=LogisticRegression(C=100,fit_intercept=False).fit(tr[['l','le']],tr.y).predict_proba(te[['l','le']])[:,1]
        f.loc[te.index,'pcomb']=LogisticRegression(C=100,fit_intercept=False).fit(tr[['lm','l']],tr.y).predict_proba(te[['lm','l']])[:,1]
        t2=tr[tr.ssc.notna()]; e2=te[te.ssc.notna()]
        if len(t2)>200 and len(e2): f.loc[e2.index,'pprod']=LogisticRegression(C=100).fit(t2[['ssc']]/50,t2.y).predict_proba(e2[['ssc']]/50)[:,1]
    out.append(f[f.s>=first])
F=pd.concat(out,ignore_index=True); F.to_pickle(S+'p3/sel.pkl')
sg=lambda x:np.where(x>0,1.,-1.)
ST={'market consensus':(lambda f:f.lm,lambda f:f.lm.abs()),'independent (ensemble)':(lambda f:f.l,lambda f:f.l.abs()),'Elo':(lambda f:lo(f.elo),lambda f:lo(f.elo).abs()),'Signal Score':(lambda f:f.side-.5,lambda f:f.sc),'calibrated ensemble':(lambda f:lo(f.pcal),lambda f:lo(f.pcal).abs()),'least model spread':(lambda f:f.l,lambda f:-f.sd),'lower bound':(lambda f:f.l,lambda f:f.l.abs()-f.sd),'model + market':(lambda f:lo(f.pcomb),lambda f:lo(f.pcomb).abs())}
def quota(f,rank,c):
    """picks per slate = share c of the games seen so far, less picks already made: knowable each morning"""
    keep=[]; seen=0; made=0
    for _,g in f.groupby('slate',sort=False):
        seen+=len(g); k=min(len(g),int(np.floor(c*seen+1e-9))-made); made+=k
        if k>0: keep.append(rank[g.index].nlargest(k).index)
    return f.loc[np.concatenate([k.values for k in keep])] if keep else f.iloc[:0]
def stat(t,h):
    w=np.where(h>0,t.y,1-t.y); q=np.where(h>0,t.mk,1-t.mk); d=np.where(h>0,t.dh,t.da); pn=np.where(w==1,d-1,-1.); B=Boot(t.slate.values,B=2000); i=np.mean(1/d); return dict(n=len(t),acc=100*w.mean(),lo=100*B(w)[1],hi=100*B(w)[2],exp=100*q.mean(),odds=round(-100*i/(1-i)),gap=100*(w-q).mean(),glo=100*B(w-q)[1],ghi=100*B(w-q)[2],roi=100*pn.mean(),rlo=100*B(pn)[1],rhi=100*B(pn)[2])
R=[]
for sp in('nfl','nba','cfb'):
    f=F[(F.sp==sp)].sort_values(['day','slate']).reset_index(drop=True)
    if sp!='nba': f=f[f.sc.notna()|(sp!='cfb')].reset_index(drop=True)
    for cap in(None,-1000,-300):
        for nm,(side,rank) in ST.items():
            z=side(f); r=rank(f); ok=z.notna()&r.notna(); 
            pz=np.where(z>0,f.dh,f.da); lim=1 if cap is None else 1+100/abs(cap); ok&=pz>=lim-1e-9
            for c in(.1,.2,.3,.4,.5,.75,1.):
                if c==1.: t=f[ok]
                else: t=quota(f,r.where(ok,-np.inf),c); t=t[ok[t.index]]
                if len(t)<20: continue
                R.append(dict(sp=sp,cap=str(cap),st=nm,c=c,**stat(t,z[t.index].values)))
R=pd.DataFrame(R); R.to_pickle(S+'p3/selR.pkl')
for sp in('nfl','nba','cfb'):
    f=F[F.sp==sp]; print('\n',sp,'seasons',f.s.min(),f.s.max(),'games',len(f))
    for cap in('None','-1000'):
        for c in(.1,.3,.5):
            z=R[(R.sp==sp)&(R.cap==cap)&(R.c==c)]; print(f' cap {cap} coverage {c}'); print(z.drop(columns=['sp','cap','c']).round(1).to_string(index=False,header=c==.1))
