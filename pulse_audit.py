"""Run with python3 pulse_audit.py /path/to/sports-pulse. Snapshot caps from 8320a67."""
import json, random, sys
from pathlib import Path
from statistics import mean
from collections import defaultdict

root = Path(sys.argv[1]) / 'data'
def read(name):
    return [json.loads(s) for s in (root / (name+'.jsonl')).read_text().splitlines() if s]

def decimal(a):
    return 1 + (a/100 if a>0 else -100/a)

def summary(rows):
    # Resample entire sport slates (dates pooled for the combined row).
    dates = defaultdict(list)
    for date, profit in rows:
        dates[date].append(profit)
    groups = [(sum(v),len(v)) for v in dates.values()]
    rng = random.Random(17)
    sims = []
    for _ in range(4000):
        profits, counts = zip(*rng.choices(groups,k=len(groups)))
        sims.append(sum(profits)/sum(counts))
    sims.sort()
    pnl = sum(p for _,p in rows)
    print(len(rows), 'wins',sum(p>0 for _,p in rows), 'dates',len(groups),
          f'{pnl:+.2f}u ROI {pnl/len(rows):+.2%} [{sims[100]:+.2%}, {sims[3899]:+.2%}]')

caps = dict(nfl=.9091,cfb=.9091,nba=.8391)
runs = defaultdict(list)
for r in read('signal_report_history'):
    if r.get('sport') in caps and r.get('status')=='recorded' and r.get('bet_type'):
        runs[r['sport'],r['date']].append(r)
current = []
for group in runs.values():
    last = max(r['run_id'] for r in group)
    current.extend(r for r in group if r['run_id']==last and r.get('price') and r['verdict'] in ('HIT','MISS','PUSH'))

for sport in [*caps,'combined']:
    rows = [r for r in current if sport in ('combined',r['sport'])]
    for capped in (False,True):
        if capped:
            rows = [r for r in rows if r['break_even'] <= caps[r['sport']]]
        print(sport,'within cap' if capped else 'all',end=' ')
        summary([(r['date'],dict(HIT=decimal(r['price'])-1,MISS=-1,PUSH=0)[r['verdict']]) for r in rows])
    paired = []
    for r in rows:
        o = r.get('odds') or {}
        other = o.get('away_ml' if r['side']==r['home'] else 'home_ml')
        if not other or r['verdict']=='PUSH': continue
        d,opp = decimal(r['price']), decimal(other)
        fair = opp/(d+opp)
        win = r['verdict']=='HIT'
        paired.append((win,fair,fair*d-1,d<opp,d==opp))
    print('paired n, wins, market expected wins, market implied ROI, favorites, equal prices',
          len(paired),sum(x[0] for x in paired),round(sum(x[1] for x in paired),2),
          round(mean(x[2] for x in paired),4),sum(x[3] for x in paired),sum(x[4] for x in paired))

boost = read('boost_tickets')
results = {tuple(r['key']):r for r in boost if r['type']=='result'}
for rule in ('lean','market'):
    seen, settled = set(), []
    for t in boost:
        if t['type']!='ticket' or t.get('pool','lean')!=rule: continue
        day = t['slate_date']
        key = day,tuple(sorted((l['sport'],str(l['id']),l['side']) for l in t['legs']))
        if key in seen: continue
        seen.add(key)
        res = results.get((day,t['promo_id'],t['kind']))
        if res and res['outcome'] in ('won','lost'):
            settled.append((day,res['return_per_dollar']))
    print(rule,end=' ')
    summary(settled)
    daily = defaultdict(float)
    for day,p in settled: daily[day]+=p
    print('best two days',sorted(daily.items(),key=lambda x:-x[1])[:2])

# One opening snapshot per game with a survey and DK. Compare both sides,
# weighting each by its Pinnacle no-vig chance. No outcomes or future prices used.
games = {}
for r in read('line_prices'):
    if r['type']!='snapshot': continue
    p = r['prices']
    if len(p)>2 and {'draftkings','pinnacle'}<=p.keys():
        games.setdefault((r['sport'],r['game']['id']),p)
for book in ['fanduel','betmgm','betrivers','all surveyed']:
    changes = []
    for p in games.values():
        if book!='all surveyed' and book not in p: continue
        for side in ['home','away']:
            ref = p['pinnacle']
            if not -250<=ref[side]<=100: continue
            prob = (1/decimal(ref[side]))/sum(1/decimal(ref[s]) for s in ['home','away'])
            dk = decimal(p['draftkings'][side])
            best = max(decimal(v[side]) for b,v in p.items() if b in ('draftkings',book) or (book=='all surveyed' and b!='pinnacle'))
            changes.append((prob*dk-1,prob*best-1))
    print(book,len(changes),'sides improved',sum(b>a for a,b in changes),
          'DK vs best reference EV', [round(mean(v),5) for v in zip(*changes)])

# Approximation using final ledger prices and prior dates, not archived card states.
def flat(rows):
    summary([(r['date'],decimal(r['price'])-1 if r['verdict']=='HIT' else -1) for r in rows])

regular = [r for r in current if (r.get('season_phase') or 'regular')=='regular' and r['verdict']!='PUSH']
for label,test in [('singles >= -150',lambda r:r['price']>=-150),
                   ('score >=90',lambda r:r['score']>=90),
                   ('straight',lambda r:r['price']>-200),
                   ('pieces',lambda r:r['price']<=-200)]:
    print(label,end=' ')
    flat([r for r in regular if test(r)])
gaps = []
for r in regular:
    lo = int(r['break_even']*10)/10
    prior = [s for s in regular if s['sport']==r['sport'] and s['date']<r['date']
             and lo<=s['break_even']<lo+0.1]
    if len(prior)>=30:
        gap = round(round(mean(s['verdict']=='HIT' for s in prior),4)-1/decimal(r['price']),4)
        gaps.append((r,gap))
for positive in (True,False):
    print('positive gap?',positive,end=' ')
    flat([r for r,g in gaps if (g>0)==positive])
for sport in caps:
    for favorite in (True,False):
        group = [r for r in regular if r['sport']==sport and r['price']>=-150 and (r['price']<0)==favorite]
        if group:
            print(sport,'singles negative odds?',favorite,end=' ')
            flat(group)
print('positive gap sports', {s:sum(g>0 and r['sport']==s for r,g in gaps) for s in caps})
