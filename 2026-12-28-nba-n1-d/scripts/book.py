import json,numpy as np,pandas as pd,collections
MODEL={'accuscore','numberfire','teamrankings','consensus'}; dec=lambda a:1+(a/100 if a>0 else -100/a); ok=lambda h,a:bool(h and a and abs(h)>=100 and abs(a)>=100 and 1<1/dec(h)+1/dec(a)<1.15)
def rows(ys=range(2017,2027)):
    R=[]
    for y in ys:
        for g,v in json.load(open(f'/tmp/k/odds/odds_{y}.json')).items():
            for b in v:
                h,a=(b['hc'],b['ac']) if b['hc'] and b['ac'] else (b['h'],b['a'])
                R.append(dict(season=y,game_id=g,prov=b['prov'],real=not(b['prov'] in MODEL or 'Live' in b['prov']),explicit=bool(b['hc'] and b['ac']),h=h,a=a,ok=ok(h,a),ho=b['ho'],ao=b['ao'],ok_o=ok(b['ho'],b['ao']),spread=b['spread'],spc=b['spc'],hso=b['hso'],aso=b['aso']))
    R=pd.DataFrame(R); f=lambda h,a:dec(a)/(dec(h)+dec(a)); R['p']=[f(h,a) if o else np.nan for h,a,o in zip(R.h,R.a,R.ok)]; R['po']=[f(h,a) if o else np.nan for h,a,o in zip(R.ho,R.ao,R.ok_o)]; R['vig']=[1/dec(h)+1/dec(a)-1 if o else np.nan for h,a,o in zip(R.h,R.a,R.ok)]
    return R
