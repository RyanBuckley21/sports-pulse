"""How ESPN's scoreboard files October days. Dates and types only: no score, record, price, box score or result is printed or kept.
python preseason_dates.py [first day] [last day] ...   only October 1-20, 2025 and October 1-19, 2026 can be asked for."""
import sys,requests,datetime as dt
from collections import defaultdict
from zoneinfo import ZoneInfo
ET=ZoneInfo('America/New_York'); D=dt.date.fromisoformat; OK=[(D('2025-10-01'),D('2025-10-20')),(D('2026-10-01'),D('2026-10-19'))]
def ask(d):
    assert any(a<=d<=b for a,b in OK),'not an approved day'
    r=requests.get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard',params=dict(dates=d.strftime('%Y%m%d'),limit=500),timeout=40); r.raise_for_status(); a=r.json(); out=[]
    for e in a['events']:
        t=dt.datetime.fromisoformat(e['date'].replace('Z','+00:00')); c=e['competitions'][0]; out.append(dict(asked=d,id=e['id'],stamp=e['date'],utc=t.date(),et=t.astimezone(ET).date(),year=e['season'].get('year'),kind=e['season'].get('type'),slug=e['season'].get('slug'),type=(c.get('type') or {}).get('abbreviation'),clubs='both NBA' if all(1<=int(x['team']['id'])<=30 for x in c['competitors']) else 'one not NBA'))
    return dict(events=len(out),leagues=[l.get('slug') for l in a.get('leagues') or []],day=(a.get('day') or {}).get('date')),out
def main(a):
    E=[]
    for lo,hi in zip(a[::2],a[1::2]):
        for i in range((hi-lo).days+1):
            h,o=ask(lo+dt.timedelta(days=i)); E+=o; print(lo+dt.timedelta(days=i),h,'other day:',sum(x['et']!=x['asked'] for x in o))
    print('\nevents whose Eastern date is not the day asked for')
    for x in E:
        if x['et']!=x['asked']: print({k:str(v) for k,v in x.items()})
    by=defaultdict(list); [by[x['id']].append(str(x['asked'])) for x in E]
    print('\nevents given on more than one day:',{k:v for k,v in by.items() if len(v)>1})
    print('events whose own Eastern day was asked for but did not hold them:',[(x['id'],str(x['et'])) for x in E if x['et']!=x['asked'] and x['et'] in {y for lo,hi in zip(a[::2],a[1::2]) for y in [lo+dt.timedelta(days=i) for i in range((hi-lo).days+1)]} and str(x['et']) not in by[x['id']]])
    print('season year, kind, slug, type:',{str(k):sum((x['year'],x['kind'],x['slug'],x['type'])==k for x in E) for k in {(x['year'],x['kind'],x['slug'],x['type']) for x in E}})
if __name__=='__main__': main([D(x) for x in sys.argv[1:]])
