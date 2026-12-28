"""Every scheduled game per league and Eastern day, from ESPN's public scoreboard. Ids, starts and
states only: scores are never read or kept."""
import json,sys,datetime,urllib.request,concurrent.futures as cf
from zoneinfo import ZoneInfo
ET=ZoneInfo("America/New_York")
L={"nfl":"football/nfl","cfb":"football/college-football","nba":"basketball/nba"}
def get(s,d):
    u="https://site.api.espn.com/apis/site/v2/sports/%s/scoreboard?limit=500&dates=%s%s"%(L[s],d.replace("-",""),"&groups=80" if s=="cfb" else "")
    for i in range(3):
        try: return s,d,json.load(urllib.request.urlopen(u,timeout=30))
        except Exception as e: err=e
    raise err
first,last=map(datetime.date.fromisoformat,sys.argv[1:3])
days=[(first+datetime.timedelta(i)).isoformat() for i in range((last-first).days+1)]
out={}
with cf.ThreadPoolExecutor(6) as p:
    for s,d,j in p.map(lambda a:get(*a),[(s,d) for s in L for d in days]):
        assert len(j.get("events") or [])<500
        for e in j.get("events") or []:
            t=datetime.datetime.fromisoformat(e["date"].replace("Z","+00:00"))
            if t.astimezone(ET).date().isoformat()!=d: continue
            c=e["competitions"][0]; ty=e["status"]["type"]
            out["%s|%s"%(s,e["id"])]={"sport":s,"id":e["id"],"day":d,"start":t.isoformat(),"state":ty["name"],"done":ty.get("completed"),"comp":(c.get("type") or {}).get("abbreviation"),"season_type":(e.get("season") or {}).get("type")}
json.dump(out,open(sys.argv[3],"w"),indent=0,sort_keys=True)
print(len(out),"games")
