"""Is a player-market missing from the feed BECAUSE of how he did? That would flatter one side. Examined seasons only."""
import numpy as np,pandas as pd,core as C
from core import *
b=project(box()); S={}
for y in EXAMINED: R=raw(y); s=join(select(R,y,'open'),b); S[y]=s[s.ns>=1]
f=lambda g:sh(mean(np.where(g.act>g.L,1.,0.)-g.q,g.date,g.ath)); bk=['DraftKings','MGM','ESPN BET','Caesars Sportsbook (New Jersey)','SugarHouse']
s=S[2024]; s=s[s.ok&s.book.isin(bk)&~broken(s)]; s=s[s.act!=s.L]; W=s.groupby(['game','ath','mk']).book.agg(set).rename('has').reset_index(); s=s.merge(W,on=['game','ath','mk']); g_=s.groupby('book').game.agg(set)
print('2023-24: over rate minus the no-vig chance at OTHER books, by whether this book has the player-market (only games this book covers)')
for B in bk[:3]:
    r=s[(s.book!=B)&s.game.isin(g_[B])].sort_values('book').drop_duplicates(['game','ath','mk']); h=r.has.map(lambda z:B in z)
    for c in K: k=r.mk==c; print(f'  {B} {c[:8]}: present {f(r[k&h])} | missing {f(r[k&~h])}')
print('\nsame player-markets, each book: over rate minus its own no-vig chance (all five books present)'); a=s[s.has.map(len)==5]
for c in K: print('  ',c[:8],{B[:10]:f(a[(a.book==B)&(a.mk==c)]) for B in bk})
print('\nshare of player-games with any prop pair that lack this market, by result against the projection')
for y,B in((2024,'DraftKings'),(2025,'ESPN BET')):
    q=S[y]; q=q[q.book==B]; pl=q[['game','ath']].drop_duplicates().merge(b[['game','ath']+K+['P_'+c for c in K]],on=['game','ath'])
    for c in K:
        has=set(map(tuple,q[q.mk==c][['game','ath']].values)); m=np.array([t not in has for t in map(tuple,pl[['game','ath']].values)]); d=(pl[c]-pl['P_'+c]); t=pd.cut(d,[-99,-1.5,-.5,.5,1.5,99]); print(f'  {y-1}-{y%100} {B} {c[:8]}: missing by result:',' '.join(f'{100*m[(t==i).values].mean():.0f}%' for i in t.cat.categories),'| by projection quarter:',' '.join(f'{100*v:.0f}%' for v in pd.Series(m).groupby(pd.qcut(pl["P_"+c],4,labels=False)).mean()))
