# Runs the frozen research recipe's three members only (cfb_m.py at 5b61cd9), without its market parts.
from wfu import *; import lightgbm as lgb
S='work/'; D=pd.read_pickle(S+'data/cfb_FF.pkl'); D=D[D.fbs&(D.season>=2015)].reset_index(drop=True); D['id']=D.gid.astype(str); SE=range(2018,2027)
core=['elo','pts_net','nh','epa_net','rest']; wide=core+['qbd','qbchg','qbret','conf']+[m+s for m in('epa_noto','succ','pepa','repa','expl','fin','td3','sackr','stuff','torate') for s in('_off','_def')]
P={}; P['core']=wf_margin(D,core,SE,cap=35)[0]; P['wide']=wf_logit(D,wide,SE,C=.003)[0]
p=pd.Series(np.nan,D.index)
for s in SE:
    tr=D[D.season<s]; te=D[D.season==s]; a=pd.concat([tr[wide],-tr[wide]]); t=np.r_[tr.y,1-tr.y]
    m=lgb.LGBMClassifier(n_estimators=150,learning_rate=.03,num_leaves=7,min_child_samples=100,subsample=.7,subsample_freq=1,colsample_bytree=.5,reg_lambda=20,random_state=17,verbose=-1,n_jobs=4).fit(a,t); p[te.index]=(m.predict_proba(te[wide])[:,1]+1-m.predict_proba(-te[wide])[:,1])/2
P['gbm']=p; lo=lambda p:np.log(p/(1-p)); D['p_ens']=1/(1+np.exp(-(lo(P['core'])+lo(P['wide'])+lo(P['gbm']))/3))
o=D[D.p_ens.notna()][['gid','season','t','p_ens']]; o.to_csv('ens_2018_2026.csv',index=False)
e=pd.read_csv('/tmp/ens/exp.csv'); m=e.merge(o,left_on='id',right_on='gid'); d=(m.p_ens-m.cfb_ensemble).abs(); print(len(e),len(m),'mean abs diff %.5f max %.4f corr %.5f'%(d.mean(),d.max(),m.p_ens.corr(m.cfb_ensemble)))
