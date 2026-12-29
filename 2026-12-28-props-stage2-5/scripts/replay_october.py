"""The corrected schedule() on the approved October days only. Every score and record is removed from an answer before the code sees it.
Prints counts, ids and dates. python replay_october.py"""
import datetime as dt,requests,collect2 as C
from preseason_dates import OK
C.days=lambda y:[(a+dt.timedelta(days=i)).isoformat() for a,b in OK if a.year==y-1 for i in range((b-a).days+1)]
def get(u,dates,limit):
    r=requests.get(u,params=dict(dates=dates,limit=limit),timeout=40); r.raise_for_status(); a=r.json()
    return dict(leagues=a['leagues'],events=[dict(id=e['id'],date=e['date'],season=e['season'],status=e['status'],competitions=[dict(type=c.get('type'),competitors=[dict(homeAway=x['homeAway'],team=dict(id=x['team']['id'])) for x in c['competitors']]) for c in e['competitions'][:1]]) for e in a['events']])
for y in(2026,2027): S=C.schedule(y,get); print(y,'days',len(S['days']),'| events kept',len(S['games']),'| kept apart',S['preseason_next_day'])
