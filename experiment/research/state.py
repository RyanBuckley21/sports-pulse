import sys,re,json,numpy as np; sys.path.insert(0,'experiment/research')
sp=sys.argv[1]; P='experiment/research'
r=open(P+'rate.py').read(); a="    for s in sorted(G.season.unique()):\n"; assert r.count(a)==1
r=r.replace(a,a+"        SNAP[-1][int(s)]={m:dict(lam=lam[m],rho=rho[m],mu=(None if mu[m] is None else float(mu[m])),hf=float(hf[m]),prior={k[0]+'|'+k[1]:float(v) for k,v in prior[m].items()}) for m in metrics}\n").replace("def rate(","SNAP=[]\ndef rate(",1).replace("    out={m:np.full","    SNAP.append({}); out={m:np.full",1)
src=open(P+sp+'_feat.py').read().replace('from rate import *','')
end={'nfl':"F=G[['gid','season','week'",'cfb':"R,ns=rate(T,G,M",'nba':"c=['elo','hrest'"}[sp]; body=src.split(end)[0]
if sp=='cfb': body+="R,ns=rate(T,G,M,{m:best[m][1] for m in M},{m:best[m][2] for m in M})\n"
exec(r); exec(body)
S_={'nfl':2026,'cfb':2026,'nba':2027}[sp]; out={'main':SNAP[-2 if sp=='nba' else -1][S_]}
if sp=='nba': out['recent']=SNAP[-1][S_]
json.dump(out,open(f'work/p3/state/{sp}.json','w')); print(sp,{m:(v['lam'],v['rho'],round(v['mu'],4),round(v['hf'],4),len(v['prior'])) for m,v in out['main'].items()})
