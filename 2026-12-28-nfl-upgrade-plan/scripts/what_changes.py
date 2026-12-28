"""What the reader would see, from the saved forecasts. python3 what_changes.py DATA_DIR FORECASTS.csv"""
import sys,numpy as np,pandas as pd
W,FC=sys.argv[1:3]; D=pd.read_csv(FC); G=pd.read_csv(W+'/raw/games.csv',low_memory=False); D=D.merge(G[['season','week','home_team','away_team','home_moneyline','away_moneyline','home_score','away_score']],left_on=['season','week','home','away'],right_on=['season','week','home_team','away_team']); im=lambda o:np.where(o>0,100/(o+100),-o/(-o+100)); a,b=im(D.home_moneyline),im(D.away_moneyline); D['mk']=a/(a+b); D=D[D.mk.notna()]; y=D.home_won==1; P,R='production','R rating added'
A,B=(D[P]>.5),(D[R]>.5); mv=(D[P]-D[R]).abs()*100; e=D.week<=4
for n,m in(('weeks 1-4',e),('week 5 on',~e)): print(n,f'games a season {m.sum()/11.8:.0f} | chance moves by a median {mv[m].median():.1f} points, 5 or more in {100*(mv[m]>=5).mean():.0f}% of games, 10 or more in {100*(mv[m]>=10).mean():.0f}% | our pick changes in {100*(A!=B)[m].mean():.0f}% of games; of those the new pick won {100*(B==y)[m&(A!=B)].mean():.0f}% ({(m&(A!=B)).sum()})')
for c in(P,R):
    p=np.where(D[c]>.5,D[c],1-D[c]); q=np.where(D[c]>.5,D.mk,1-D.mk); w=(D[c]>.5)==y
    print('\n'+c); print('  history shown on cards:',[(lo,int(k.sum()),round(p[k].mean(),3),round(w[k].mean(),3)) for lo,hi in((.5,.6),(.6,.7),(.7,.8),(.8,1.01)) for k in[(p>=lo)&(p<hi)]])
    k=p-q>=.05-1e-9; print(f'  own pick 5+ points above the market: {k.sum()} games ({100*k.mean():.0f}%), said {p[k].mean():.3f} won {w[k].mean():.3f} market said {q[k].mean():.3f}'); k=q<.5; print(f'  picks the market underdog: {k.sum()} games ({100*k.mean():.0f}%), right {w[k].mean():.3f}')
print('\n2026 week 2 and 3, largest changes'); z=D[(D.season==2026)&D.week.isin([2,3])].assign(mv=mv).nlargest(5,'mv'); print(z[['week','away','home',P,R,'away_score','home_score']].to_string(index=False))
