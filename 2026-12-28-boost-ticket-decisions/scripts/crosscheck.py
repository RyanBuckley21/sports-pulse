"""The engine here against the site's own two searches, on every same-day board and every offer.
Prints counts only. offer-math.js is run as shipped, under node, with bets.js's rules."""
import json, os, subprocess, sys, tempfile
import core
sys.path.insert(0, core.REPO)
import parlay_boost

JS = r"""
const fs=require('fs'),path=require('path'),repo=process.argv[2],jobs=JSON.parse(fs.readFileSync(process.argv[3]));
const el=()=>new Proxy(function(){},{get:(t,k)=>k===Symbol.toPrimitive?()=>'':el(),apply:()=>el(),set:()=>true});
global.window={SP:{views:{}},addEventListener(){},localStorage:{getItem(){return null},setItem(){}}};
global.document=el();global.localStorage=window.localStorage;global.SP=window.SP;
for(const f of ['bets.js','offer-math.js'])(0,eval)(fs.readFileSync(path.join(repo,'web/insights',f),'utf8'));
const M=window.SP.offerMath;
console.log(JSON.stringify(jobs.map(j=>{const t=M.terms(j.terms);if(t.errors.length)throw t.errors;const r=M.search(j.legs,t);return r.best?r.best.ev:null})));
"""


def main():
    days, jobs, mine, py = core.same_day(), [], [], [0, 0]
    for games in days.values():
        b = core.Board(games)
        for src in ("DK", "PIN"):
            p = b.chance(src)
            legs = [dict(key=str(k), game=str(i), side=str(s), dec=float(b.dec[k]), decimal=float(b.dec[k]), p=float(p[k]), fair=float(p[k]),
                         american=games[i]["american"][s], label=str(k)) for k, (i, s) in enumerate(b.legs)]
            for o in core.REFERENCE + core.GRID:
                t = dict(boost=str(100 * o["boost"]), stake="25", min=str(o["min"]))
                if o.get("max"): t["max"] = str(o["max"])
                if o.get("total"): t["total"] = "+%d" % o["total"]
                if o.get("floor"): t["floor"] = str(o["floor"])
                if o.get("limit"): t["maxExtra"] = str(o["limit"])
                jobs.append(dict(legs=legs, terms=t))
                top = b.rank(o, src)
                mine.append(25 * (top[0][0] + 1) if top else None)
                if not o.get("limit"):
                    r = parlay_boost.suggest(legs, dict(boost_pct=100 * o["boost"], min_legs=o["min"], max_legs=o.get("max"),
                                                        min_total_american=o.get("total"), leg_floor_american=o.get("floor")))["value"]
                    py[0] += 1
                    # suggest never goes past min+2 legs; the calculator and this engine do when nothing fits
                    same = (r is None) == (not top) and (r is None or abs(r["ev_boosted"] - top[0][0]) < 1e-9)
                    py[1] += same or (r is None and len(top[0][1]) > o["min"] + 2)
    with tempfile.TemporaryDirectory() as d:
        open(d + "/x.js", "w").write(JS); json.dump(jobs, open(d + "/j.json", "w"))
        js = json.loads(subprocess.check_output(["node", d + "/x.js", core.REPO, d + "/j.json"]))
    same = sum((a is None) == (b is None) and (a is None or abs(a - b) < 1e-6) for a, b in zip(js, mine))
    print("offer-math.js search: {} of {} the same best value".format(same, len(js)))
    print("parlay_boost.suggest: {} of {} the same best value".format(py[1], py[0]))
    for i, (a, b) in enumerate(zip(js, mine)):
        if (a is None) != (b is None) or (a is not None and abs(a - b) >= 1e-6):
            print("first difference", jobs[i]["terms"], a, b, len(jobs[i]["legs"])); break


if __name__ == "__main__":
    main()
