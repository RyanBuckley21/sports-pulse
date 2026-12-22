import json; from wfu import *; import lightgbm as lgb
S='work/'; D=pd.read_pickle(S+'data/cfb_FF.pkl'); D=D[D.fbs&(D.season>=2015)].reset_index(drop=True); D['id']=D.gid.astype(str); SE=range(2018,2027); z=lambda c:D[c].fillna(0)
M=pd.read_pickle(S+'data/cfb_M.pkl').drop_duplicates('id').set_index('id'); D['fair']=D.id.map(M.fair); D['dh'],D['da']=D.id.map(M.dh),D.id.map(M.da); D['prov']=D.id.map(M.prov)
# this season's prices: the site's own last pre-game store, where the history file has none
Q=pd.read_pickle(S+'data/cfb_Q.pkl').drop_duplicates('id').set_index('id'); q=D.id.map(Q.mkt); D['store_mk']=q; D['fair']=D.fair.fillna(q); D['dh']=D.dh.fillna(D.id.map(Q.hml)); D['da']=D.da.fillna(D.id.map(Q.aml)); D['lm']=np.log(D.fair/(1-D.fair)); D['bowl']=(D.season_type=='postseason').astype(float); print('priced by season',D.groupby('season').fair.apply(lambda s:f'{s.notna().sum()}/{len(s)}').to_dict())
f=lambda c,**k:wf_logit(D,c,SE,**k)[0]; g=lambda c,**k:wf_margin(D,c,SE,cap=35,**k)[0]
P={'closing price':D.fair}; P['Elo + home']=f(['elo','nh']); P['adj points margin + home']=f(['pts_net','nh']); P['adj EPA off/def']=f(['epa_off','epa_def','nh']); P['adj success rate']=f(['succ_net','nh']); P['adj pass/rush off/def']=f(['pepa_off','pepa_def','repa_off','repa_def','nh'])
st=['elo','pts_net','nh']; core=st+['epa_net','rest']; P['core: Elo + points + EPA + home + rest']=f(core); P['core, margin regression']=g(core); P['core + quarterback']=g(core+['qbd','qbchg','qbret'])
wide=core+['qbd','qbchg','qbret','conf']+[m+s for m in('epa_noto','succ','pepa','repa','expl','fin','td3','sackr','stuff','torate') for s in('_off','_def')]; P['everything, ridge margin']=g(wide,alpha=800.); P['everything, logistic L2']=f(wide,C=.003)
def gbm(c):
    p=pd.Series(np.nan,D.index)
    for s in SE:
        tr=D[D.season<s]; te=D[D.season==s]; a=pd.concat([tr[c],-tr[c]]); t=np.r_[tr.y,1-tr.y]; m=lgb.LGBMClassifier(n_estimators=150,learning_rate=.03,num_leaves=7,min_child_samples=100,subsample=.7,subsample_freq=1,colsample_bytree=.5,reg_lambda=20,random_state=17,verbose=-1,n_jobs=4).fit(a,t); p[te.index]=(m.predict_proba(te[c])[:,1]+1-m.predict_proba(-te[c])[:,1])/2
    return p
P['gradient boosting, everything']=gbm(wide); lo=lambda p:np.log(p/(1-p)); ex=lambda x:1/(1+np.exp(-x)); P['ensemble: core, everything, boosting']=ex((lo(P['core, margin regression'])+lo(P['everything, logistic L2'])+lo(P['gradient boosting, everything']))/3)
wk=D.season*100+D.week+50*D.bowl
def table(T,ref,nm):
    y=D.y[T].values; B=Boot(wk[T].values); base=ll(P[ref][T].values,y); ab=((P[ref][T].values>.5)==(y==1)).astype(float); mk=D.fair[T].values; hp=~np.isnan(mk); print('\n'+nm,'games',T.sum(),'reference',ref)
    for k,p in P.items():
        q=p[T].values
        if np.isnan(q).any(): continue
        a=((q>.5)==(y==1)).astype(float); r=B(ll(q,y)-base); ra=B(a-ab); mm=B(ll(q,y)-ll(mk,y)) if hp.all() else (np.nan,)*4; print(f'{k:42s} acc {a.mean():.4f} brier {((q-y)**2).mean():.4f} ll {ll(q,y).mean():.4f} ece {ece(q,y):.3f} slope {slope(q,y):.2f} | vs ref ll {r[0]:+.4f} [{r[1]:+.4f},{r[2]:+.4f}] acc {100*ra[0]:+.1f} [{100*ra[1]:+.1f},{100*ra[2]:+.1f}] | vs price {mm[0]:+.4f} [{mm[1]:+.4f},{mm[2]:+.4f}]')
T=(D.season>=2018)&D.fair.notna(); table(T,'Elo + home','CFB 2018-2026, priced')
# production score exists for 2023-25 (backtest file) and 2026 (store)
b=pd.DataFrame([json.loads(l) for l in open('./data/cfb_backtest_2023_2025.jsonl')]); b['id']=b.game_id.astype(str); print(b[['score','pick','home','away','verdict']].head(3)); print('null pick w/ score',b[b['pick'].isna()].score.describe()[['count','mean','max']].to_dict())
T0=(D.season>=2018); table(T0&D.fair.notna()&(D.bowl==1),'Elo + home','bowls and playoffs'); table(T&(D.week<=5)&(D.bowl==0),'Elo + home','weeks 1-5')
cl=lo(P['ensemble: core, everything, boosting']).fillna(0); D2=D.assign(cl=cl); D3=D2[D2.lm.notna()].reset_index(drop=True); m1=wf_logit(D3,['lm','cl'],range(2020,2027),C=1e3)[0]; m0=wf_logit(D3,['lm'],range(2020,2027),C=1e3)[0]; t=m1.notna(); print('price+ensemble minus price %+.5f [%+.5f,%+.5f] p %.2f'%Boot((D3.season*100+D3.week)[t].values)(ll(m1[t].values,D3.y[t].values)-ll(m0[t].values,D3.y[t].values)))
cross=lambda a,b:(z(a+'_hO')*-z(b+'_aD'))-(z(a+'_aO')*-z(b+'_hD'))
X={'rush offence x rush defence':cross('repa','repa'),'pass offence x pass defence':cross('pepa','pepa'),'explosive offence x defence':cross('expl','expl'),'pass rush x protection':cross('sackr','sackr'),'finishing drives x defence':cross('fin','fin')}
for k,v in X.items(): D['x:'+k]=v
b_=['elo','pts_net','nh']; fac={'Elo':(['pts_net','nh'],['elo']),'EPA, opponent-adjusted':(b_,['epa_off','epa_def']),'Success rate':(b_,['succ_off','succ_def']),'Pass offence and defence':(b_,['pepa_off','pepa_def']),'Rush offence and defence':(b_,['repa_off','repa_def']),'Explosiveness':(b_,['expl_off','expl_def']),'Finishing drives':(b_,['fin_off','fin_def']),'Third down':(b_,['td3_off','td3_def']),'Sacks and stuffs':(b_,['sackr_off','sackr_def','stuff_off','stuff_def']),'Turnover rate':(b_,['torate_off','torate_def']),'Passer quality vs season average':(b_,['qbd']),'Passer changed last game':(b_,['qbchg']),'Returning passer (continuity)':(b_,['qbret']),'Actual passer (upper bound)':(b_,['qbd_act']),'Conference strength':(b_,['conf']),'Rest difference':(b_,['rest']),'Home field':(['elo','pts_net'],['nh'])}
for k in X: fac['MATCHUP '+k]=(b_,['x:'+k])
D['b_elo']=D.bowl*D.elo; D['b_pts']=D.bowl*D.pts_net; fac['Bowl game (strength counts less)']=(b_,['b_elo','b_pts'])
T1=(D.season>=2018); y=D.y[T1].values; B=Boot(wk[T1].values); out=[]; D3=D[D.lm.notna()].reset_index(drop=True); T3=D3.season>=2018; y3=D3.y[T3].values; B3=Boot((D3.season*100+D3.week)[T3].values); m0=wf_logit(D3,['lm'],SE,C=1.)[0][T3].values
for k,(b,a) in fac.items():
    q0=f(b)[T1].values; q1=f(b+a)[T1].values; r=B(ll(q1,y)-ll(q0,y)); ac=B(((q1>.5)==(y==1)).astype(float)-((q0>.5)==(y==1))); m1=wf_logit(D3,['lm']+a,SE,C=1.)[0][T3].values; rm=B3(ll(m1,y3)-ll(m0,y3)); BB=np.c_[np.ones(T1.sum()),D[T1][b].fillna(0)]; r2=np.mean([1-((v-BB@np.linalg.lstsq(BB,v,rcond=None)[0])**2).sum()/((v-v.mean())**2).sum() for v in (D[T1][c].fillna(0).values for c in a)])
    out.append((k,*[1000*v for v in r[:3]],r[3],*[100*v for v in ac[:3]],*[1000*v for v in rm[:3]],rm[3],r2,ece(q1,y)-ece(q0,y)))
O=pd.DataFrame(out,columns='factor dll lo hi p dacc alo ahi dllmk mlo mhi pmk r2 dece'.split()); O['holm']=holm(O.p.values); print('factor games',T1.sum(),'priced',T3.sum()); print(O.round(3).to_string()); O.to_pickle(S+'data/cfb_fac.pkl'); pd.to_pickle((D,P,T1),S+'data/cfb_P.pkl')
