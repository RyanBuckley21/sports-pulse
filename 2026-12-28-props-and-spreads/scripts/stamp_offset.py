"""ESPN's prop stamps say Z (UTC) but run three hours ahead. Compare the newest stamp on tonight's games with the server's own clock."""
import requests,datetime as dt
S=requests.Session(); B='https://sports.core.api.espn.com/v2/sports/'
for p,ids in(('basketball/leagues/nba',['401910207','401910208','401910209','401910210']),('football/leagues/nfl',['401873155'])):
    for e in ids:
        u=[];n=1
        while True:
            r=S.get(f'{B}{p}/events/{e}/competitions/{e}/odds/100/propBets',params=dict(limit=1000,page=n)); d=r.json(); u+=[i['lastUpdated'] for i in d['items']]
            if n>=d['pageCount']: break
            n+=1
        print(e,'rows',len(u),'newest stamp',max(u),'| server clock',r.headers['Date'],'| rows stamped after the server clock',sum(dt.datetime.strptime(x,'%Y-%m-%dT%H:%MZ')>dt.datetime.utcnow() for x in u))
