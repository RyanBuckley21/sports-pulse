"""The independent schedule: ESPN's scoreboard, a different answer from the box-score files. python schedule.py YEAR OUT.json   (YEAR = 2023 for 2022-23)
Keeps id, Eastern day, clubs, kind, finished, and the two scores (used only to check that a box score is complete)."""
import sys,json,time,datetime as dt
from zoneinfo import ZoneInfo
ET=ZoneInfo('America/New_York')
def parse(events):
    out=[]
    for e in events:
        c=e['competitions'][0]; t={x['homeAway']:x for x in c['competitors']}; f=lambda s:int(t[s]['team']['id']); p=lambda s:int(t[s]['score']) if str(t[s].get('score','')).isdigit() else None
        out.append(dict(game=str(e['id']),date=dt.datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(ET).date().isoformat(),kind=int(e['season']['type']),std=(c.get('type') or {}).get('abbreviation')=='STD',done=bool(e['status']['type']['completed']),home=f('home'),away=f('away'),hs=p('home'),as_=p('away')))
    return out
def fetch(y):
    import requests; out=[]
    for m in [f'{y-1}{i:02d}' for i in(10,11,12)]+[f'{y}{i:02d}' for i in(1,2,3,4)]:
        for k in range(4):
            try: r=requests.get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard',params=dict(dates=m,limit=500),timeout=40); r.raise_for_status(); ev=r.json()['events']; break
            except Exception as err: last=err; time.sleep(2+3*k)
        else: raise last
        assert 0<len(ev)<500,f'{m}: {len(ev)} events, a cut or empty answer'; out+=parse(ev)
    return out
if __name__=='__main__':
    from guard import registered; registered()   # no real schedule before a registration
    json.dump(fetch(int(sys.argv[1])),open(sys.argv[2],'w'))
