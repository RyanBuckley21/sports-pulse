"""every regular-season team-game 2016-2026 on corrected starters: does the card contradict itself, how often is it right"""
import sys,csv,collections; S='work/'; sys.path.insert(0,S+'wt/release'); from fetchers import nfl
rd=lambda p:list(csv.DictReader(open(p,encoding='utf-8-sig'))); G=rd(S+'rost/games.csv'); T=collections.Counter(); ex=[]
nfl.get_player_stats=lambda s,yy:rd(S+f'src/nfl/pw/{yy}.csv')
for y in map(int,sys.argv[1:]):
    sc0=[r for r in G if r['season']==str(y)]; sc=nfl.correct_starters(sc0,nfl.get_qb_games(None,y)); inj=collections.defaultdict(list); ro=collections.defaultdict(list)
    for r in rd(S+f'cache/injuries_{y}.csv'): inj[r['team']].append(r)
    for r in rd(S+f'cache/roster_weekly_{y}.csv'):
        if r['position']=='QB': ro[r['team']].append(r)
    for r in sc:
        if r['game_type']!='REG': continue
        for sd in('home','away'):
            t,w=r[sd+'_team'],int(r['week']); st=nfl.qb_status(sc,inj[t],ro[t],t,w)
            if not st['id']: continue
            e=nfl.qb_expected(inj[t],ro[t],st,t,w); T['n']+=1; T[e['status']]+=1; act=r[sd+'_qb_name'] if r['home_score'] else None
            T['flag']+=st['out']; T['flag_started']+=bool(act and st['out'] and act==st['name'])
            if e['name'] and act: T['named']+=1; T['right']+=e['name']==act
            if e['status']=='unknown':
                first=st['last_id']==st['id']; T['first missed']+=first; T['tbd listed man started']+=act==st['name']
                rep=nfl._qb_rows(inj[t],st['last_id'],t); onr=nfl._on_reserve(rep,nfl._qb_rows(ro[t],st['last_id'],t),w); lst=nfl.qb_out(rep.values(),st['last_id'],w)
                if not first and onr and not lst and y>=2020: ex.append(('backup on reserve',y,w,t,sd,st['name'],st['last_name'],act))
                if first and sd=='home' and y==2026: ex.append(('first missed home',y,w,t,sd,st['name'],act))
print(dict(T)); [print(e) for e in ex]
