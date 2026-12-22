from wfu import *; import lightgbm as lgb
S='work/'; D=pd.read_pickle(S+'data/nba_FF.pkl').reset_index(drop=True); D['margin']=D.m; D=D[D.y.notna()].reset_index(drop=True); SE=range(2018,2028); D['lm']=np.log(D.fair/(1-D.fair)); z=lambda c:D[c].fillna(0)
T=(D.season>=2018)&D.fair.notna()&(D.ng>=0); y=D.y[T].values; mk=D.fair[T].values; B=Boot(D.date[T].values,B=2000); print('test games with a price',T.sum(),D[T].groupby('season').size().to_dict())
f=lambda c,**k:wf_logit(D,c,SE,win=5,**k)[0]; g=lambda c,**k:wf_margin(D,c,SE,win=5,**k)[0]
P={'production':wf_logit(D.assign(L=z('L')),['L'],SE,win=5)[0],'closing price':D.fair}
P['Elo + home']=f(['elo','nh']); P['adj points margin + home']=f(['pts_net','nh']); P['adj net rating (pace-adj) + home']=f(['ortg_net','nh']); P['four factors off/def']=f([m+s for m in('efg','tov','orb','ftr') for s in('_off','_def')]+['nh'])
st=['elo','pts_net','nh']; core=st+['b2b','rest','dn7']; P['core: Elo + points + home + schedule']=f(core); P['core, margin regression']=g(core); P['core + last-game absences']=g(core+['lst']); P['core + actual line-ups (upper bound)']=g(core+['act'])
wide=core+['ptsr_net','trav','lst']+[m+s for m in('ortg','efg','tov','orb','ftr','p3','a3','p2','pace') for s in('_off','_def')]; P['everything, ridge margin']=g(wide,alpha=1500.); P['everything, logistic L2']=f(wide,C=.003)
def gbm(c):
    p=pd.Series(np.nan,D.index)
    for s in SE:
        tr=D[(D.season<s)&(D.season>=s-5)]; te=D[D.season==s]; a=pd.concat([tr[c],-tr[c]]); t=np.r_[tr.y,1-tr.y]; m=lgb.LGBMClassifier(n_estimators=200,learning_rate=.03,num_leaves=7,min_child_samples=100,subsample=.7,subsample_freq=1,colsample_bytree=.5,reg_lambda=20,random_state=17,verbose=-1,n_jobs=4).fit(a,t); p[te.index]=(m.predict_proba(te[c])[:,1]+1-m.predict_proba(-te[c])[:,1])/2
    return p
P['gradient boosting, everything']=gbm(wide); lo=lambda p:np.log(p/(1-p)); ex=lambda x:1/(1+np.exp(-x)); P['ensemble: core, everything, boosting']=ex((lo(P['core + last-game absences'])+lo(P['everything, logistic L2'])+lo(P['gradient boosting, everything']))/3)
base=ll(P['production'][T].values,y); ab=((P['production'][T].values>.5)==(y==1)).astype(float)
for k,p in P.items():
    q=p[T].values; a=((q>.5)==(y==1)).astype(float); r=B(ll(q,y)-base); ra=B(a-ab); mm=B(ll(q,y)-ll(mk,y)); print(f'{k:42s} acc {a.mean():.4f} brier {((q-y)**2).mean():.4f} ll {ll(q,y).mean():.4f} ece {ece(q,y):.3f} slope {slope(q,y):.2f} | vs prod ll {r[0]:+.4f} [{r[1]:+.4f},{r[2]:+.4f}] acc {100*ra[0]:+.1f} [{100*ra[1]:+.1f},{100*ra[2]:+.1f}] | vs price {mm[0]:+.4f} [{mm[1]:+.4f},{mm[2]:+.4f}]')
cl=lo(P['ensemble: core, everything, boosting']).fillna(0)
m1=wf_logit(D.assign(cl=cl),['lm','cl'],range(2020,2028),C=1e3,win=5)[0]; m0=wf_logit(D,['lm'],range(2020,2028),C=1e3,win=5)[0]; t=T&m1.notna(); print('price+ensemble minus price %+.5f [%+.5f,%+.5f] p %.2f'%Boot(D.date[t].values,B=2000)(ll(m1[t].values,D.y[t].values)-ll(m0[t].values,D.y[t].values)))
# factors
cross=lambda a,b:(z(a+'_hO')*-z(b+'_aD'))-(z(a+'_aO')*-z(b+'_hD'))
X={'three-point reliance x three-point defence':cross('a3','p3'),'three-point shooting x three-point defence':cross('p3','p3'),'offensive rebounding x defensive rebounding':cross('orb','orb'),'turnovers forced x turnover-prone':cross('tov','tov'),'inside scoring x inside defence':cross('p2','p2'),'free throws drawn x fouling':cross('ftr','ftr'),'pace gap x strength gap':z('pace_off').abs()*z('pts_net'),'back-to-back x pace':D.b2b*(z('pace_hO')+z('pace_aO'))}
for k,v in X.items(): D['x:'+k]=v
base_=['elo','pts_net','nh']
fac={'Elo':(['pts_net','nh'],['elo']),'Pace-adjusted offence and defence':(base_,['ortg_off','ortg_def']),'Effective field goal %':(base_,['efg_off','efg_def']),'Turnover %':(base_,['tov_off','tov_def']),'Rebounding, both ends':(base_,['orb_off','orb_def']),'Free-throw rate':(base_,['ftr_off','ftr_def']),'Three-point % (sustainability)':(base_,['p3_off','p3_def']),'Three-point volume':(base_,['a3_off','a3_def']),'Recent form (45-day half-life)':(base_,['ptsr_net']),'Back-to-back':(base_,['b2b']),'Rest difference':(base_,['rest']),'Games in 7 days':(base_,['dn7']),'Travel':(base_,['trav']),'Absences known from last game':(base_,['lst']),'Actual line-ups (upper bound)':(base_,['act']),'Home court':(['elo','pts_net'],['nh'])}
for k in X: fac['MATCHUP '+k]=(base_,['x:'+k])
out=[]
for k,(b,a) in fac.items():
    q0=f(b)[T].values; q1=f(b+a)[T].values; r=B(ll(q1,y)-ll(q0,y)); ac=B(((q1>.5)==(y==1)).astype(float)-((q0>.5)==(y==1))); m0=f(['lm'])[T].values; m1=f(['lm']+a)[T].values; rm=B(ll(m1,y)-ll(m0,y)); BB=np.c_[np.ones(T.sum()),D[T][base_ if k!='Elo' and k!='Home court' else b].fillna(0)]; r2=np.mean([1-((v-BB@np.linalg.lstsq(BB,v,rcond=None)[0])**2).sum()/((v-v.mean())**2).sum() for v in (D[T][c].fillna(0).values for c in a)])
    out.append((k,*[1000*v for v in r[:3]],r[3],*[100*v for v in ac[:3]],*[1000*v for v in rm[:3]],rm[3],r2,ece(q1,y)-ece(q0,y)))
O=pd.DataFrame(out,columns='factor dll lo hi p dacc alo ahi dllmk mlo mhi pmk r2 dece'.split()); O['holm']=holm(O.p.values); print(O.round(3).to_string()); O.to_pickle(S+'data/nba_fac.pkl'); pd.to_pickle((D,P,T),S+'data/nba_P.pkl')
