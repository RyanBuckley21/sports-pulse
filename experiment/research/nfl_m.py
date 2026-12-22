from wfu import *
S='work/'; F=pd.read_pickle(S+'data/nfl_F.pkl'); D=F[(F.season>=2010)&F.y.notna()&(F.game_type=='REG')].copy().reset_index(drop=True); SE=range(2015,2027)
D['lm']=np.log(D.mk/(1-D.mk)); T=(D.season>=2015)&D.mk.notna()&D.p_fix.notna(); y=D.y[T].values; mk=D.mk[T].values; B=Boot(D.season[T]*100+D.week[T]); print('test games',T.sum())
P={'production as served':D.p_served,'production corrected':D.p_fix,'market closing price':D.mk,'market favourite':None}
f=lambda c,**k:wf_logit(D,c,SE,**k)[0]; g=lambda c,**k:wf_margin(D,c,SE,**k)[0]
P['Elo + home']=f(['elo','nh']); P['Elo + QB out']=f(['elo','nh','qbout']); P['adj points margin']=f(['pts_net','nh']); P['adj EPA']=f(['epa_net','nh']); P['adj EPA off/def split']=f(['epa_off','epa_def','nh'])
P['adj EPA pass/rush off/def']=f(['pepa_off','pepa_def','repa_off','repa_def','nh']); P['adj success rate']=f(['succ_net','nh'])
core=['elo','pts_net','epa_net','nh','qbd','rest']; P['strength core (Elo+pts+EPA+QB quality)']=f(core); P['core, margin regression']=g(core)
P['core + pass/rush split, margin']=g(['elo','pts_net','pepa_off','pepa_def','repa_off','repa_def','nh','qbd','rest'])
P['core with actual starter (upper bound)']=g([c if c!='qbd' else 'qbd_act' for c in core])
wide=['elo','pts_net','nh','qbd','rest','bye','short']+[m+s for m in('epa_noto','pepa','repa','succ','press','expl','td3','rz','torate','st','cpoe') for s in('_off','_def')]+['ab_OL','ab_SK','ab_DF','ab_BK','ab_DB']
P['everything, strong ridge (margin)']=g(wide,alpha=1500.); P['everything, logistic L2']=f(wide,C=.003)
import lightgbm as lgb
def gbm(c):
    p=pd.Series(np.nan,D.index)
    for s in SE:
        tr=D[D.season<s]; te=D[D.season==s]; a=pd.concat([tr[c],-tr[c]]); t=np.r_[tr.y,1-tr.y]   # mirrored so home/away is symmetric
        m=lgb.LGBMClassifier(n_estimators=150,learning_rate=.03,num_leaves=7,min_child_samples=100,subsample=.7,subsample_freq=1,colsample_bytree=.5,reg_lambda=20,random_state=17,verbose=-1,n_jobs=4).fit(a,t); p[te.index]=(m.predict_proba(te[c])[:,1]+1-m.predict_proba(-te[c])[:,1])/2
    return p
P['gradient boosting, core']=gbm(core); P['gradient boosting, everything']=gbm(wide)
lo=lambda p:np.log(p/(1-p)); ex=lambda x:1/(1+np.exp(-x)); P['ensemble: mean of production, core, Elo+QB']=ex((lo(P['production corrected'])+lo(P['core, margin regression'])+lo(P['Elo + QB out']))/3)
P['ensemble: mean of production, core']=ex((lo(P['production corrected'])+lo(P['core, margin regression']))/2)
P['market + core (does core add?)']=wf_logit(D.assign(cl=lo(P['core, margin regression']).fillna(0)),['lm','cl'],range(2017,2027),C=1e3)[0]
base=ll(P['production corrected'][T].values,y); ab=((P['production corrected'][T].values>.5)==(y==1)).astype(float); res=[]
for k,p in P.items():
    if p is None: q=np.where(mk>.5,.999,.001); print(f'{k:44s} acc {((mk>.5)==(y==1)).mean():.4f}'); continue
    q=p[T].values
    if np.isnan(q).any(): m=~np.isnan(q); d=ll(q[m],y[m])-ll(mk[m],y[m]); bb=Boot((D.season[T]*100+D.week[T]).values[m]); print(f'{k:44s} n {m.sum()} vs closing price %+.5f [%+.5f,%+.5f] p %.2f'%bb(d)); continue
    a=((q>.5)==(y==1)).astype(float); r=B(ll(q,y)-base); ra=B(a-ab); mm=B(ll(q,y)-ll(mk,y)); print(f'{k:44s} acc {a.mean():.4f} brier {((q-y)**2).mean():.4f} ll {ll(q,y).mean():.4f} ece {ece(q,y):.3f} slope {slope(q,y):.2f} | vs corrected ll {r[0]:+.4f} [{r[1]:+.4f},{r[2]:+.4f}] acc {100*ra[0]:+.1f} [{100*ra[1]:+.1f},{100*ra[2]:+.1f}] | vs price {mm[0]:+.4f} [{mm[1]:+.4f},{mm[2]:+.4f}]')
pd.to_pickle((D,P,T),S+'data/nfl_P.pkl')
