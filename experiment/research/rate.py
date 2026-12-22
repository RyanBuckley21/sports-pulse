"""Opponent-adjusted offence/defence ratings by ridge with last season's rating as the prior. Point in time: a game at time t uses rows with time < t only."""
import numpy as np,pandas as pd
def rate(T,G,metrics,lam,rho,hl=None):
    """T: rows season,t,off,dfn,h(+1 off home,-1 away,0),metrics. G: games season,t,home,away,nh. lam,rho: dict metric->value. returns G-aligned dict metric->array[n,4] Oh,Dh,Oa,Da (all: higher = better for that unit's own metric direction; D = amount it reduces opponent metric) """
    out={m:np.full((len(G),4),np.nan) for m in metrics}; prior={m:{} for m in metrics}; mu={m:None for m in metrics}; hf={m:0. for m in metrics}; ns=np.zeros((len(G),2))
    groups={}
    for m in metrics: groups.setdefault((lam[m]),[]).append(m)
    Gs=G.reset_index(drop=True)
    hist=[]
    for s in sorted(G.season.unique()):
        R=T[T.season==s]; g=Gs[Gs.season==s]; teams=sorted(set(R.off)|set(R.dfn)|set(g.home)|set(g.away)); ix={t:i for i,t in enumerate(teams)}; K=len(teams)
        o=R.off.map(ix).values; d=R.dfn.map(ix).values; t=R.t.values; h=R.h.values; Y=R[metrics].values.astype(float); n=len(R)
        X=np.zeros((n,2*K+1)); X[np.arange(n),o]=1; X[np.arange(n),K+d]=-1; X[:,-1]=1
        P=np.array([[prior[m].get(('O',x),0.) for x in teams]+[prior[m].get(('D',x),0.) for x in teams]+[0.] for m in metrics])  # M x 2K+1
        M0=np.array([mu[m] if mu[m] is not None else np.nanmean(Y[:,j]) for j,m in enumerate(metrics)]); H0=np.array([hf[m] for m in metrics])
        Z=Y-M0-h[:,None]*H0
        gi=g.index.values; gh=g.home.map(ix).values; ga=g.away.map(ix).values; gt=g.t.values
        def solve(mask,tt):
            sol=np.zeros((len(metrics),2*K+1)); x=X[mask]; z=Z[mask]; w=np.ones(len(x)) if hl is None else .5**((tt-t[mask])/hl)
            for l,ms in groups.items():
                jj=[metrics.index(m) for m in ms]; pen=np.full(2*K+1,float(l)); pen[-1]=8.
                zz=z[:,jj]; bad=np.isnan(zz); 
                pr=P[jj].T*np.r_[[rho[ms[0]]]*(2*K),0][:,None] if len({rho[m] for m in ms})==1 else np.stack([P[j]*rho[metrics[j]] for j in jj],1)
                r=np.where(bad,0,zz-x@pr); A=(x*w[:,None]).T@x+np.diag(pen); sol[jj]=(np.linalg.solve(A,(x*w[:,None]).T@r)+pr).T
            return sol
        for tt in np.unique(gt):
            mask=t<tt; b=solve(mask,tt); q=gt==tt
            for j,m in enumerate(metrics): out[m][gi[q]]=np.c_[b[j][gh[q]],b[j][K+gh[q]],b[j][ga[q]],b[j][K+ga[q]]]
            cnt=np.bincount(o[mask],minlength=K); ns[gi[q]]=np.c_[cnt[gh[q]],cnt[ga[q]]]
        b=solve(np.ones(n,bool),t.max()+1)
        for j,m in enumerate(metrics):
            v=b[j]; prior[m]={**{('O',x):v[i]-v[:K].mean() for x,i in ix.items()},**{('D',x):v[K+i]-v[K:2*K].mean() for x,i in ix.items()}}
            hist.append((s,m,np.nanmean(Y[:,j]),np.nanmean((Y[:,j]*h)[h!=0]) if (h!=0).any() else 0))
            mu[m]=np.nanmean(Y[:,j]); hh=[x[3] for x in hist if x[1]==m][-5:]; hf[m]=np.mean(hh)
    return out,ns
def tune(T,G,metrics,lams,rhos,lo,hi,hl=None):
    """choose lam,rho per metric by squared error of the NEXT game's own metric (never the winner), seasons lo..hi"""
    T2=T.merge(G.reset_index()[['gid','index']],on='gid'); best={}
    for l in lams:
        for r in rhos:
            o,_=rate(T,G,metrics,dict.fromkeys(metrics,l),dict.fromkeys(metrics,r),hl); q=T2[T2.season.between(lo,hi)]; ih=q.h_is.values
            for m in metrics:
                a=o[m][q['index'].values]; f=np.where(ih,a[:,0]-a[:,3],a[:,2]-a[:,1]); y=q[m].values; ok=~np.isnan(y)&~np.isnan(f); f=f[ok];y=y[ok]; h=q.h.values[ok]
                Xd=np.c_[np.ones(len(f)),h,f]; e=((y-Xd@np.linalg.lstsq(Xd,y,rcond=None)[0])**2).mean()/y.var(); c=np.linalg.lstsq(Xd,y,rcond=None)[0][2]
                if m not in best or e<best[m][0]: best[m]=(e,l,r,c)
    return best
