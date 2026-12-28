exec(open('/tmp/w/q.py').read().split("if sys.argv[1]=='nfl'")[0])
nv=lambda h,a:(lambda x,y:x/(x+y) if 1<x+y<1.2 else np.nan)(*(100/(o+100) if o>0 else -o/(-o+100) for o in(h,a)))
rows=[]
for l in open('/tmp/w/close.jsonl'):
    f=json.loads(l)['fact']
    if f['sport']=='nba' or f['start']>='2026-12-22T05': continue
    for b in f['books']:
        if b['home_close'] and b['away_close']: rows.append((f['sport'],f['id'],f['start'][:10],b['provider'],b['basis'],nv(b['home_close'],b['away_close']),nv(b['home_open'],b['away_open']) if b['home_open'] and b['away_open'] else np.nan,f['home_score'],f['away_score']))
R=pd.DataFrame(rows,columns='sport id day prov basis c o hs as_'.split()); R['yr']=R.day.str[:4]
print(R.groupby(['sport','yr','prov','basis']).agg(n=('c','size'),open=('o','count')).query('n>40').to_string())
C=pd.concat([pd.read_csv('/tmp/w/cfb_%d.csv'%s,low_memory=False) for s in range(2023,2027)]).drop_duplicates('game_id'); C['id']=C.game_id.astype(int).astype(str); C=C[(C.home_division=='fbs')&(C.away_division=='fbs')&C.home_points.notna()]
K=R[(R.sport=='cfb')&(R.basis=='close')&R.prov.isin(['DraftKings','ESPN BET'])].drop_duplicates('id').merge(C[['id','season','week','season_type','home_points','away_points']],on='id'); K['y']=(K.home_points>K.away_points)*1.; K=K[K.c.notna()]
def s(n,z):
    print('%-26s n %d acc %.3f expected %.3f | ll %.4f own-expected %.4f'%(n,len(z),((z.c>.5)==z.y).mean(),np.maximum(z.c,1-z.c).mean(),ll(z.c,z.y).mean(),(-(z.c*np.log(z.c)+(1-z.c)*np.log(1-z.c))).mean()))
    q=z[z.o.notna()]
    if len(q)>50:
        lo=lambda p:np.log(p/(1-p)); d=q.c-q.o; cl=(q.season*100+q.week).values; print('    with open n %d open minus close ll %s | mean abs move %.3f sd %.3f'%(len(q),boot((ll(q.o,q.y)-ll(q.c,q.y)).values,cl),d.abs().mean(),d.std()))
reg=K.season_type=='regular'
s('CFB close-basis all',K)
for y in range(2023,2027): s('%d wk1-4'%y,K[reg&(K.season==y)&(K.week<=4)]); s('%d wk5+'%y,K[reg&(K.season==y)&(K.week>4)])
s('wk1-4 all',K[reg&(K.week<=4)]); s('wk5-9 all',K[reg&K.week.between(5,9)]); s('wk10+ all',K[reg&(K.week>=10)])
N=R[(R.sport=='nfl')&(R.basis=='close')&(R.day>='2026-09-08')&R.c.notna()].copy(); N['y']=(N.hs>N.as_)*1.; N['season']=2026; N['week']=pd.to_datetime(N.day).dt.isocalendar().week.values; s('NFL 2026',N)
