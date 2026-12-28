"""How often the existing 'whole day's grading is missing' step has spoken, from GitHub's annotations.
  python3 alarm_history.py RUNS.jsonl   (one JSON run per line, as listed by the Actions API)"""
import json,sys,subprocess,collections,concurrent.futures as cf
def gh(p,q): return subprocess.run(["gh","api",p,"--jq",q],capture_output=True,text=True)
R=[r for r in map(json.loads,open(sys.argv[1])) if r["w"]=="deploy-pages"]
B="repos/ryanbuckley21/sports-pulse/"
def one(r):
    j=gh(B+"actions/runs/%s/jobs"%r["id"],'.jobs[]|select(.name=="build")|.id')
    if j.returncode or not j.stdout.strip(): return r,None
    a=gh(B+"check-runs/%s/annotations"%j.stdout.split()[0],'.[].title|select(test("rading"))')
    return r,(None if a.returncode else a.stdout.splitlines())
with cf.ThreadPoolExecutor(8) as p: out=list(p.map(one,R))
c=collections.Counter(t for _,a in out for t in a or [])
print(len(out),"deploys;",sum(a is None for _,a in out),"could not be read;",sum(bool(a) for _,a in out),"carried a grading warning")
for t,n in sorted(c.items()): print(n,t)
