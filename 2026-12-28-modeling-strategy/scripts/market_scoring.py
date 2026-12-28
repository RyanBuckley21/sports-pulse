exec(open('/tmp/w/q.py').read().split("if sys.argv[1]=='nfl'")[0])
F=pd.read_csv('/tmp/arch/s/forecasts-2.csv'); F=F[(F.season<=2026)&F.close.notna()&F.N1.notna()&F.D.notna()]; y=F.home_won.values; mk=F.close.values; cl=F.date.values; print(len(F),F.date.max())
for a,b in(('D','B'),('N1','D'),('N1','N7'),('N4','N1'),('N5','N1'),('NX','N1')):
    r=ll(F[a].values,y)-ll(F[b].values,y); m=xe(F[a].values,mk)-xe(F[b].values,mk)
    print(a,'minus',b,'results',boot(r,cl),'| market',boot(m,cl),'| noise ratio (variance)',round(r.var()/m.var(),1))
print('gap to close: results',{k:round((ll(F[k].values,y)-ll(mk,y)).mean(),4) for k in('B','D','N1','NX')},'market',{k:round((xe(F[k].values,mk)-xe(mk,mk)).mean(),4) for k in('B','D','N1','NX')})
