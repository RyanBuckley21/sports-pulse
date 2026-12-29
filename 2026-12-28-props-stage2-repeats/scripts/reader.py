"""Structure only, same game. 1) Do the repeated rows fit two unlabeled sides priced alike? 2) How many of this game's rows can the frozen reader
use? Counts only; nothing is selected, projected or graded. python reader.py"""
import pathlib; from repeats import *
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]/'2026-12-28-props-stage1-2/scripts')); import lib
def main():
    I,_=fetch(100,1000); q=defaultdict(list); [q[(typ(r),ath(r),((r.get('team') or {}).get('$ref') or '').split('?')[0])].append(r) for r in I]; n=Counter(sub(r) for r in I); one={'Milestones'}
    size=defaultdict(Counter)
    for (t,*_),R in q.items(): size['target' if t in TARGET else 'market with a repeat' if any(typ(r)==t and n[sub(r)]>1 for r in I) else 'other'][len(R)]+=1
    print('rows for each market and player or team:',{k:dict(sorted(v.items())) for k,v in size.items()})
    rep=[R for R in q.values() if any(n[sub(r)]>1 for r in R)]; print('groups holding a repeat:',len(rep),'| rows in each',[len(R) for R in rep],'| the two rows next to each other',[abs(I.index(R[0])-[i for i,r in enumerate(I) if r is R[-1]][0])==1 for R in rep])
    P=[R for (t,*_),R in q.items() if t in TARGET]; e=lambda R,f:f(R[0])==f(R[1]); o=lambda r:(r['odds']['decimal']['open'],r['open']['target']['value']); c=lambda r:(r['odds']['decimal']['value'],r['current']['target']['value']); print('target pairs:',len(P),'| two rows, next to each other',sum(len(R)==2 and [i for i,r in enumerate(I) if r is R[1]][0]-[i for i,r in enumerate(I) if r is R[0]][0]==1 for R in P),'| same line in both rows, opening and latest',sum(e(R,lambda r:(r['open']['target']['value'],r['current']['target']['value'])) for R in P),'| both sides alike at the opening',sum(e(R,o) for R in P),', at the latest',sum(e(R,c) for R in P),', at both',sum(e(R,o) and e(R,c) for R in P))
    X=[dict(type=typ(r),athlete=ath(r),open=r.get('open'),current=r.get('current')) for r in I if ath(r)]
    for w in('open','current'): print(f'the frozen reader (lib.rows) on this game, {w}: {len(lib.rows({G:{"DraftKings":X}},2027,w))} usable prices from {sum(typ(r) in TARGET for r in I)} target rows')
if __name__=='__main__':
    try: main()
    except Exception as e: import traceback; print('FAILED',type(e).__name__,'at line',traceback.extract_tb(e.__traceback__)[-1].lineno)
