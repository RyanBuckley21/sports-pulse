"""3C part 1: the 468-pick window again, decided slate by slate. Decision instant = 10:30 UTC on the game's Eastern date (daily update has run); price, side and score are the store's own at that instant."""
import sys; sys.path.insert(0,'experiment/research')
from wfu import *; import re,io,contextlib
S='work/'
src=open('experiment/research/p468.py').read().split("D=pd.read_pickle(S+'data/D.pkl')")[0]
exec(src.replace('from wfu import *',''))   # X: model probabilities, point in time
D=pd.read_pickle(S+'data/D468.pkl'); st=pd.read_pickle(S+'data/store.pkl'); st['id']=st.id.astype(str)
am=lambda a:1+a/100 if a>0 else 1+100/abs(a)
rows=[]
for r in st.itertuples():
    day=r.start.tz_convert('America/New_York').strftime('%Y-%m-%d'); cut=min(pd.Timestamp(day+' 10:30',tz='UTC')+pd.Timedelta(hours=8),r.start)   # GitHub ran the daily job up to 8h late: accept the first store of the day
    h=[x for x in r.hist if x[0]<r.start]; d0=pd.Timestamp(day+' 05:00',tz='America/New_York').tz_convert('UTC')
    today=[x for x in h if x[0]>=d0]; use=today[0] if today else (h[-1] if h else None)
    if use is None: continue
    ct,side,sc,hm,aw,off=use
    if not hm or not aw or off: # price at decision time or the last one before it
        p=[x for x in h if x[0]<=ct and x[3] and x[4] and not x[5]]
        if not p: continue
        _,_,_,hm,aw,_=p[-1]
    rows.append(dict(sport=r.sport,id=r.id,day=day,at=ct,start=r.start,hside=side==r.home,sc=sc,dh=am(hm),da=am(aw),lead=(r.start-ct).total_seconds()/3600))
Q=pd.DataFrame(rows); Q['mk']=Q.da/(Q.dh+Q.da); Q=Q.merge(X,on=['sport','id']); Q=Q[Q.yy.notna()&Q.ch.notna()]
lim=D.groupby('sport').date.agg(['min','max']); Q=Q[[lim.loc[s,'min']<=d<=lim.loc[s,'max'] for s,d in zip(Q.sport,Q.day)]].copy(); Q['prodpick']=[(s,i) in set(zip(D.sport,D.id)) for s,i in zip(Q.sport,Q.id)]
wk=pd.to_datetime(Q.day).dt; Q['slate']=np.where(Q.sport=='nba',Q.day,Q.sport+wk.isocalendar().year.astype(str)+'w'+((pd.to_datetime(Q.day)-pd.Timestamp('2026-09-01')).dt.days//7).astype(str))
print('games with a price at the decision instant',Q.groupby('sport').size().to_dict(),'production picks among them',Q[Q.prodpick].groupby('sport').size().to_dict(),'median hours before start %.1f'%Q.lead.median(),'slates',Q.groupby('sport').slate.nunique().to_dict())
def rep(nm,t,h):
    w=np.where(h,t.yy,1-t.yy); q=np.where(h,t.mk,1-t.mk); d=np.where(h,t.dh,t.da); pn=np.where(w==1,d-1,-1); B=Boot(t.slate.values); r=B(pn); a=B(w); g=B(w-q); m=q.mean(); print(f'  {nm:34s} n {len(t):3d} right {100*a[0]:.1f}% [{100*a[1]:.1f},{100*a[2]:.1f}] price expects {100*m:.1f}% avg odds {(-100*(1/(d.mean()-1)) if 1/np.mean(1/d)<2 else 100*(1/np.mean(1/d)-1)) if False else round(-100*np.mean(1/d)/(1-np.mean(1/d))):+d} ROI {100*r[0]:+.1f}% [{100*r[1]:+.1f},{100*r[2]:+.1f}]')
Q['hp']=Q.hside
for nm,q in [('ALL',Q),*[(s,Q[Q.sport==s]) for s in('nfl','cfb','nba')]]:
    n=q[q.prodpick]; print(nm,'games',len(q)); rep('production picks (as made)',n,n.hp)
    for lab,c in(('market favourite','mk'),('Elo','elo'),('challenger ensemble','ch')):
        a=(q[c]-.5).abs()
        t=pd.concat([g.assign(a=a[g.index]).nlargest(int(g.prodpick.sum()),'a') for _,g in q.groupby('sport')]); rep(lab+', season-wide top N',t,t[c]>.5)
        t=pd.concat([g.assign(a=a[g.index]).nlargest(int(g.prodpick.sum()),'a') for _,g in q.groupby('slate')]); rep(lab+', same quota each slate',t,t[c]>.5)
