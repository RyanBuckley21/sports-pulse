// Usage: node porter.js <repo> [old player-logs.js]. The reviewer's case on the committed data, and
// the unchanged data for every player, old page arithmetic against new.
const fs=require("fs"),vm=require("vm"),path=require("path");
const [repo,old]=process.argv.slice(2);
const load=(f)=>{const w={SP:{}};vm.runInNewContext(fs.readFileSync(f,"utf8"),{window:w,document:{getElementById:()=>null,currentScript:null},location:{href:""},URL,Intl,Date});return w.SP.playerLogs.math;};
const N=load(path.join(repo,"web/insights/player-logs.js")),O=old&&load(old);
const read=()=>JSON.parse(fs.readFileSync(path.join(repo,"data/nba_player_logs.json"),"utf8"));
const ast=N.MARKETS[2];
const line=(M,d,id)=>{const p=M.build(d).players[id],t=M.tally(M.last(p.played,5),ast,1.5,"over"),s=M.streaks(M===N?p.rows:p.played,ast,1.5,"over");
 return `last 5 ${t.hit}/${t.games}${M===N&&N.unsure(p.rows,5)?" on file":""}, now ${s.more?"at least ":""}${s.now}, longest ${s.most>s.longest?"at least ":""}${s.longest}`;};
const id=Object.keys(read().players).find(k=>read().players[k][0]==="Michael Porter Jr.");
const G="401910182";
const cases={committed:d=>d,"game in missing":d=>{const g=d.games.find(x=>x.id===G);d.games=d.games.filter(x=>x!==g);d.missing=[{id:g.id,d:g.d,h:g.h,a:g.a,why:"t"}];return d;},
 "identity removed":d=>{const g=d.games.find(x=>x.id===G);for(const s of "ha")for(const r of g.rows[s])if(r[0]===id)r[0]="";return d;}};
for(const [k,f] of Object.entries(cases)){if(O)console.log("old",k+":",line(O,f(read()),id));console.log("new",k+":",line(N,f(read()),id));}
const base=N.build(read());
for(const k of Object.keys(cases).slice(1)){const m=N.build(cases[k](read()));const hit=Object.values(m.players).filter(p=>p.unknown.length);
 const clubs={};hit.forEach(p=>p.unknown.forEach(r=>clubs[r.club]=(clubs[r.club]||0)+1));
 console.log(k+": players qualified",hit.length,"of",m.list.length,JSON.stringify(clubs));}
if(O){const o=O.build(read());let n=0,bad=0;for(const x of Object.keys(base.players)){const a=o.players[x],b=base.players[x];
 const strip=r=>r.map(q=>[q.id,q.kind,q.club].join());n++;if(JSON.stringify(strip(a.rows))!==JSON.stringify(strip(b.rows))||a.since!==b.since||b.unknown.length){bad++;console.log("differs",a.name,a.since,b.since);continue;}
 for(const M of N.MARKETS)for(const s of ["over","under"])for(let l=.5;l<60;l+=2.5){const p=O.streaks(a.played,O.MARKETS.find(q=>q.key===M.key),l,s),q=N.streaks(b.rows,M,l,s);n++;if(p.way!==q.way||p.now!==q.now||p.longest!==q.longest||q.more||q.most!==q.longest)bad++;}}
 console.log("unchanged data, old against new:",n,"comparisons,",bad,"different");}
