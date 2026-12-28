// What a phone-sized browser on the live site's own origin gets from each free source. Read-only.
const {chromium,devices}=require('playwright');
const ESPN='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261228';
const FILE='https://raw.githubusercontent.com/RyanBuckley21/sports-pulse/main/data/nba_prices.jsonl';
(async()=>{const b=await chromium.launch(),c=await b.newContext({...devices['iPhone 14']}),p=await c.newPage();
p.on('console',m=>/CORS/.test(m.text())&&console.log('  browser says:',m.text().split('blocked by ')[1]));
await p.goto('https://ryanbuckley21.github.io/sports-pulse/',{waitUntil:'domcontentloaded'});
for(const [n,u] of [['ESPN scoreboard',ESPN],['repository price file',FILE]])console.log(n,await p.evaluate(async u=>{const t=performance.now();try{const r=await fetch(u),x=await r.text();return r.status+', '+x.length+' bytes unpacked, '+Math.round(performance.now()-t)+' ms'}catch(e){return e.message}},u));
const r=await (await b.newContext()).newPage().then(q=>q.goto(ESPN));console.log('ESPN opened directly, plain Chromium:',r.status(),(await r.allHeaders()).server);
await b.close()})();
