from lib import *
W=pd.read_pickle('/tmp/k/W1b.pkl'); L=pd.read_pickle('/tmp/k/L.pkl'); y=W.y.values; day=W.date.values; s=W.season.values; c=lo(W.c.values); d=L['N1']-L['D']; m=W.margin.values; sp=W.sp.fillna(6*W.c.map(lo)).values
P=lambda lab,q:print(f'  {lab:30s} winners',show(fit([c[q],d[q]],y[q],day[q])),'| margin beside spread',show(fit([sp[q],d[q]],m[q],day[q],ols=True)))
print('BY SEASON / PART')
for k in range(2021,2027): P(f'{k-1}-{k%100}',s==k)
ng=W.ng.values
for a,b in((5,20),(21,40),(41,61),(62,82)): P(f'{a}-{b} games played',(ng>=a)&(ng<=b))
P('home won',y==1); P('away won',y==0); P('home favorite',c>0); P('away favorite',c<=0)
bn=W.date.str[5:7].isin(['04','05'])|((s==2021)&(W.date>='2021-05-01')).values; P('without last 15 games',ng<67); P('close games in price',abs(c)<.6); P('not close in price',abs(c)>=.6)
print('CLUSTERING'); hk=W.home+W.season.astype(str); ak=W.away+W.season.astype(str); mk=np.minimum(hk,ak)+np.maximum(hk,ak)
for nm,yy,pr,o in(('winners',y,c,False),('margin',m,sp,True)):
    a=[fit([pr,d],yy,k,ols=o) for k in(hk,ak,hk+ak)]; se=np.sqrt(max(a[0]['se']**2+a[1]['se']**2-a[2]['se']**2,0)); print(f'  {nm}: weight {a[0]["w"]:+.3f}, range by both team-seasons [{a[0]["w"]-1.96*se:+.3f}, {a[0]["w"]+1.96*se:+.3f}] z {a[0]["w"]/se:.1f}')
    ts=sorted(set(hk)|set(ak)); dr={t:fit([pr[q],d[q]],yy[q],day[q],ols=o)['w'] for t in ts for q in[((hk!=t)&(ak!=t)).values]}; z=sorted(dr.items(),key=lambda x:x[1]); print('    leave one team-season out: lowest',z[0],'highest',z[-1]); 
    # drop the ten that help most
    top=[t for t,_ in z[:10]]; q=(~hk.isin(top)&~ak.isin(top)).values; print('    without the ten that help most:',show(fit([pr[q],d[q]],yy[q],day[q],ols=o)))
print('WHAT CARRIES IT (beside the price; each alone, then together; per 1 sd)')
f={'player level v_rep':W.v_rep,'absence va_rep':W.va_rep,'old absence rep':W.rep,'elo':W.elo,'pts_net':W.pts_net,'last season lvl':None}; Z={k:(v-v.mean())/v.std() for k,v in f.items() if v is not None}
for k,v in Z.items(): print(f'  {k:20s} winners',show(fit([c,v.values],y,day),3),'| margin',show(fit([sp,v.values],m,day,ols=True)))
al=[v.values for v in Z.values()]
for j,k in enumerate(Z): print(f'  together {k:20s} winners',show(fit([c]+al,y,day,j=2+j),3),'| margin',show(fit([sp]+al,m,day,j=2+j,ols=True)))
print('  corr of d with',{k:round(float(np.corrcoef(d,v)[0,1]),2) for k,v in Z.items()},'price',round(np.corrcoef(d,c)[0,1],2))
