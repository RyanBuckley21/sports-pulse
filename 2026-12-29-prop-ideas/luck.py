"""Made-up players only. How much does picking a rung, then ranking, flatter the count shown?
No real player, line or game. Run: python3 luck.py"""
import numpy as np
RUNGS=np.array([10,15,20,25,30,35,40])
LEVEL=[("Most games",.70,.85),("Over half",.50,.70),("Under half",.30,.50)]
WAYS=["last 5","last 10","season","lowest of three"]
def counts(rng,mean,n):                       # one shape for all: spread about 40% of the mean
    k=1/(.40**2-1/18); return rng.poisson(rng.gamma(k,mean/k,size=n))
def truth(rng,mean): return (counts(rng,mean,20000)[:,None]>=RUNGS).mean(0)
def run(shift,seed=20261229,nights=400,players=150,games=32,top=10):
    rng=np.random.default_rng(seed); grid=np.arange(6,36,.25)
    table=np.array([truth(rng,m) for m in grid]); out={}
    for _ in range(nights):
        cards={l[0]:[] for l in LEVEL}
        for _ in range(players):
            m=rng.uniform(8,28); now=m
            if rng.random()<shift: now=float(np.clip(m*rng.choice([.7,1.3]),6,35.5))
            x=np.r_[counts(rng,m,games-8),counts(rng,now,8)]
            hit=x[:,None]>=RUNGS; s=hit.mean(0); l10=hit[-10:].mean(0); l20=hit[-20:].mean(0); l5=hit[-5:].mean(0)
            t=table[np.abs(grid-now).argmin()]
            for name,lo,hi in LEVEL:
                ok=np.flatnonzero((s>=lo)&(s<hi if hi<.85 else s<=hi))
                if len(ok):
                    j=ok[-1]                  # the highest rung in the band
                    if min(l10[j],l20[j])<lo: continue      # the level must hold in all three windows
                    cards[name].append((l5[j],l10[j],s[j],min(l10[j],l20[j],s[j]),t[j],rng.random()))
        for name,c in cards.items():
            c=np.array(c); out.setdefault((name,"any order"),[]).append((c[:,2].mean(),c[:,2].mean(),c[:,4].mean(),len(c)))
            for i,w in enumerate(WAYS):
                o=c[np.lexsort((c[:,5],-c[:,i]))[:top]]
                out.setdefault((name,w),[]).append((o[:,i].mean(),o[:,2].mean(),o[:,4].mean(),len(c)))
    print(f"\n{shift:.0%} of players changed role 8 games ago (mean down or up 30%)")
    print(f"{'level':11s} {'ordered by':16s} {'shown':>6s} {'season':>7s} {'true now':>9s}  cards")
    for (n,w),v in out.items():
        a=np.mean(v,0); print(f"{n:11s} {w:16s} {a[0]:6.1%} {a[1]:7.1%} {a[2]:9.1%}  {a[3]:.0f}")
print("Perfect runs by luck, 150 players x 7 statistics = 1,050 counts")
for p in (.5,.6,.7,.8): print(f"true {p:.0%}: 5 of 5 -> {1050*p**5:4.0f}   10 of 10 -> {1050*p**10:4.0f}")
run(0); run(.2)
