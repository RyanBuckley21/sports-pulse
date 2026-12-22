import sys,csv,math,random; sys.path.insert(0,'.')
from experiment import feeds,cfb,report
from concurrent.futures import ProcessPoolExecutor
s=feeds.session(); fz=feeds.frozen('cfb'); sc,ph,tg,ps=feeds.cfb_tables(s,2026)
days=sorted({g['day'] for g in sc if g['margin'] is not None})
def f(d):
    a=cfb.features(sc,tg,ps,fz,d,named_floor=0.0); b=cfb.features(sc,tg,ps,fz,d); return [(d,k,cfb.predict(fz,a[k])['cfb_ensemble']['prob'],cfb.predict(fz,b[k])['cfb_ensemble']['prob']) for k in a]
if __name__=='__main__':
    print('named share',cfb.named_share(tg,ps)); m={g['id']:g['margin'] for g in sc}
    with ProcessPoolExecutor(4) as e: R=[x for y in e.map(f,days) for x in y if m[x[1]]]
    ll=lambda p,w:-math.log(p if w else 1-p); w=lambda k:m[k]>0
    print(len(R),'noise acc %.4f ll %.4f'%(sum((a>.5)==w(k) for _,k,a,b in R)/len(R),sum(ll(a,w(k)) for _,k,a,b in R)/len(R)),'unknown acc %.4f ll %.4f'%(sum((b>.5)==w(k) for _,k,a,b in R)/len(R),sum(ll(b,w(k)) for _,k,a,b in R)/len(R)))
    G={}
    for d,k,a,b in R: G.setdefault(d,[]).append(ll(b,w(k))-ll(a,w(k)))
    print('gap',report.interval(G,report.mean),'moved over .02:',sum(abs(a-b)>.02 for _,_,a,b in R),'flipped',sum((a>.5)!=(b>.5) for _,_,a,b in R),'max',max(abs(a-b) for _,_,a,b in R))
