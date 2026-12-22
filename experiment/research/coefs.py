"""freeze: final-season fits as plain numbers"""
import sys; sys.path.insert(0,'experiment/research')
from wfu import *; import json,lightgbm as lgb
S='work/'; lo=lambda p:np.log(p/(1-p)); ex=lambda x:1/(1+np.exp(-x))
def flog(D,c,s,C=1.,win=99):
    tr=D[(D.season<s)&(D.season>=s-win)&D.y.notna()]; sd=tr[c].std().replace(0,1); m=LogisticRegression(C=C,fit_intercept=False).fit(tr[c].fillna(0)/sd,tr.y); return dict(kind='logistic',coef={k:float(v) for k,v in zip(c,m.coef_[0]/sd)},n=len(tr),first=int(tr.season.min()),last=int(tr.season.max()))
def fmar(D,c,s,alpha=20.,win=99,cap=None):
    tr=D[(D.season<s)&(D.season>=s-win)&D.y.notna()]; sd=tr[c].std().replace(0,1); a=tr[c].fillna(0)/sd; t=tr.margin if cap is None else tr.margin.clip(-cap,cap); m=Ridge(alpha=alpha,fit_intercept=False).fit(a,t); f=m.predict(a); g=LogisticRegression(C=1e4,fit_intercept=False).fit(f[:,None]/10,tr.y); return dict(kind='margin',coef={k:float(v) for k,v in zip(c,m.coef_/sd)},link=float(g.coef_[0][0]),n=len(tr),first=int(tr.season.min()),last=int(tr.season.max()))
def fgbm(D,c,s,n,win=99):
    tr=D[(D.season<s)&(D.season>=s-win)]; a=pd.concat([tr[c],-tr[c]]); t=np.r_[tr.y,1-tr.y]; m=lgb.LGBMClassifier(n_estimators=n,learning_rate=.03,num_leaves=7,min_child_samples=100,subsample=.7,subsample_freq=1,colsample_bytree=.5,reg_lambda=20,random_state=17,verbose=-1,n_jobs=4).fit(a,t)
    d=m.booster_.dump_model(); kinds=set()
    def conv(x):
        if 'leaf_value' in x and 'split_feature' not in x: return x['leaf_value']
        kinds.add((x['missing_type'],x['decision_type'])); nl=x['default_left'] if x['missing_type']=='NaN' else (0.<=x['threshold']); return [x['split_feature'],x['threshold'],bool(nl),conv(x['left_child']),conv(x['right_child'])]
    tr_=[conv(t['tree_structure']) for t in d['tree_info']]; print('tree kinds',kinds,len(tr_)); return dict(kind='boosted',columns=c,trees=tr_,n=len(tr),first=int(tr.season.min()),last=int(tr.season.max()))
N,PN,TN=pd.read_pickle(S+'data/nfl_P.pkl'); C,PC,_=pd.read_pickle(S+'data/cfb_P.pkl'); A,PB,TB=pd.read_pickle(S+'data/nba_P.pkl')
core=['elo','pts_net','epa_net','nh','qbd','rest']; wide=['elo','pts_net','nh','qbd','rest','bye','short']+[m+s for m in('epa_noto','pepa','repa','succ','press','expl','td3','rz','torate','st','cpoe') for s in('_off','_def')]+['ab_OL','ab_SK','ab_DF','ab_BK','ab_DB']
out={'nfl':{'elo_qb':flog(N,['elo','nh','qbout'],2026),'core':fmar(N,core,2026),'everything':flog(N,wide,2026,C=.003),'boosted':fgbm(N,wide,2026,150)}}
st=['elo','pts_net','nh']; core=st+['b2b','rest','dn7']; wide=core+['ptsr_net','trav','lst']+[m+s for m in('ortg','efg','tov','orb','ftr','p3','a3','p2','pace') for s in('_off','_def')]
out['nba']={'strength_absence':fmar(A,core+['lst'],2027,win=5),'everything':flog(A,wide,2027,C=.003,win=5),'boosted':fgbm(A,wide,2027,200,win=5),'elo':flog(A,['elo','nh'],2027,win=5)}
core=st+['epa_net','rest']; wide=core+['qbd','qbchg','qbret','conf']+[m+s for m in('epa_noto','succ','pepa','repa','expl','fin','td3','sackr','stuff','torate') for s in('_off','_def')]
out['cfb']={'elo':flog(C,['elo','nh'],2026),'adj_points':flog(C,['pts_net','nh'],2026),'core':fmar(C,core,2026,cap=35),'everything':flog(C,wide,2026,C=.003),'boosted':fgbm(C,wide,2026,150)}
# calibrators and the model+market combination, on seasons before this one (3C)
F=pd.read_pickle(S+'p3/sel.pkl')
json.dump(out,open(S+'p3/state/coefs.json','w'))
for s in out: print(s,{k:(v['n'],v['first'],v['last'],{a:round(b,3) for a,b in list(v.get('coef',{}).items())[:7]}) for k,v in out[s].items()})
