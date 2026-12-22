/* The web app and the offline report read the same frozen experiments. */
window.renderROI = function (root, data) {
  const esc = s => String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
  const pct = n => n == null ? "—" : (100*n).toFixed(2)+"%";
  const mark = (n, text) => '<span class="'+(n>0?"pos":n<0?"neg":"")+'">'+text+'</span>';
  const opts = items => items.map(s=>'<option>'+esc(s)+'</option>').join("");
  function table(head, rows) {
    return '<div class="scroll"><table><thead><tr>'+head.map(v=>'<th>'+v+'</th>').join("")+
      '</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map((v,i)=>'<td data-label="'+esc(head[i])+'">'+v+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>';
  }
  const names = {park:"Park filter",workload:"Relief workload",f5_agree:"First five agree",context:"News filter",lineup:"Lineup update",avoid_drift:"Skip adverse moves",away:"Moved against",toward:"Moved toward",archived:"Archived pick",schedule:"Schedule strength",agree:"Both agree",current:"Current model",
    personnel:"Line & defense",backup_proxy:"Backup QB proxy",skip_qb:"Skip QB flags",schedule_epa:"Adjusted EPA",
    blend:"Gradual blend",rest_travel:"Rest & travel",net:"Net rating",garbage:"Late leads adjusted",
    paint:"Paint matchups",complete:"Complete inputs",no_starter:"Remove starter",no_bullpen:"Remove bullpen",
    market:"Market value",lean:"Model leans",growth:"Growth",reference:"Pinnacle reference",
    configured:"DraftKings",survey:"All surveyed",matched:"Matched leans",paper:"Paper rule"};
  const reports = data.reports, f=data.paper, evidence = window.SP.evidence;
  root.classList.add("roi-lab");
  // EVERYTHING HERE IS A SIMULATION (evidence.py, 2026-12-22), and the columns say
  // it too: they read "Units" and "ROI", and a phone shows one number and its
  // column name at a time, far from the sentence at the top.
  root.dataset.evidence = evidence.known(data.evidence);
  root.innerHTML = '<h2>Model comparison</h2><p>'+evidence.tag(data.evidence)+' Not a reason to bet. One unit on every pick at the last price seen, which nobody confirmed could be had. '+
    'Under 100 picks, luck decides the sign. Forward results update after grading. Historical tests end Dec 19, 2026.</p>'+
    '<label>Replay &nbsp;<select class="which">'+opts(Object.keys(reports))+'</select></label><div class="model"></div>'+
    '<h3>Moneyline ledger</h3><label>League &nbsp;<select class="league">'+opts(["All","CFB","NFL","NBA"])+'</select></label>'+
    '<label>Compare with &nbsp;<select class="strategy">'+opts(["Price model","−150 or better","Signal Score 90+","Skip QB flags"])+'</select></label>'+
    '<div class="curve"></div><h3>Forward paper record</h3><p>'+f.observations+' observations · '+f.n+' settled · '+f.pending+
    ' pending · would have returned '+pct(f.roi)+' · value at the last quote '+pct(f.last_quote_clv)+' ('+f.clv_n+' pairs). Requires fresh matching prices and one reference book. Nobody was told to make these bets.</p>';
  const find = s=>root.querySelector(s);
  function model() {
    const key=find(".which").value, group=reports[key], boosts=key.startsWith("Boost");
    const note = key.startsWith("Forward")?"First fresh DraftKings pair on game day. Only games with known results count. Feature coverage varies by model. No other book confirmed these prices, so nothing here shows a return anyone could have had.":
      key.startsWith("CFB")?"580 games with game-day quotes. The agreement rule passes unless both models choose the same side.":
      key.startsWith("NBA")?"Last same-day price change observed from 8 am Eastern up to the cutoff. Rows add features progressively. Intervals compare the return with the current model’s.":
      key.endsWith("movement")?"2026 game-day quotes at least 30 minutes before kickoff. Movement of two percentage points in fair probability since the first snapshot.":
      key.startsWith("NFL")?"2021–25 regular seasons. Closing moneylines and the current score threshold. Historical injury reports may reflect later revisions.":
      key==="Boosts · forward"?"Typical promotions nobody was offered, matched on the same day since launch. Only settled tickets count. Offers can share games.":
      boosts?"75 made-up promotions across 15 dates. Tickets overlap. The last column shows the same tickets without a boost.":
      key.startsWith("MLB")?"Only 84 games had archived quotes. Standalone moneyline research. MLB remains paused.":
      key==="Line shopping"?"First positive reference comparison per game. The survey includes books outside the configured account. Only settled entries count.":
      "Only fresh matched quotes. One reference book backed each price. Zero picks means nothing to return.";
    const rows=Object.entries(group).filter(([k,v])=>names[k]&&typeof v==="object").map(([k,v])=>{
      const n=v.n??v.picks??v.settled, roi=v.roi, u=v.units??(roi==null?0:roi*n);
      const ci=v.paired_delta_ci;
      return [names[k],n,(v.wins??v.won)+(v.needed==null||!n?"":" (needed "+(v.needed*n).toFixed(1)+")"),mark(u,u.toFixed(2)),mark(roi,pct(roi)),boosts?pct(v.unboosted_roi):
        ci?ci.map(x=>(100*x).toFixed(1)).join(" to "):"—"];
    });
    const head=["Rule","Picks","Wins","Units, if bet","Return, if bet",boosts?"No boost, if bet":"95% Δ, pp"];
    const extra=rows.some(r=>r[5]!=="—");
    const pending=key.startsWith("Forward") && rows.every(r=>!r[1]);
    const result=pending
      ? '<p class="pending">No graded picks yet. Simulated returns will appear after settlement.</p>' +
        '<p><strong>Tracking</strong> · '+rows.map(r=>r[0]).join(" · ")+'</p>'
      : extra ? table(head,rows) : table(head.slice(0,5),rows.map(r=>r.slice(0,5)));
    find(".model").innerHTML=result +
      '<p>'+note+' '+(rows.some(r=>String(r[5]).includes(" to "))?"Intervals resample matched dates or football weeks.":"")+'</p>';
  }
  function ledger() {
    const sport=find(".league").value, index=find(".strategy").selectedIndex;
    const rows=data.rows.filter(r=>r.baseline&&(sport==="All"||r.sport===sport.toLowerCase()));
    const keep=r=>[r.selected,r.price>=-150,r.score>=90,!r.qb][index];
    const days=[...new Set(rows.map(r=>r.date))], totals=[];
    function stats(set,label){
      let u=0, peak=0, dd=0;
      const series=[0];
      for (const d of days) {
        for (const r of set) if(r.date===d) u+=r.net;
        peak=Math.max(peak,u);dd=Math.max(dd,peak-u);series.push(u);
      }
      totals.push(series);
      // What these prices needed to break even: wins mean nothing without it.
      const need=set.length?set.reduce((t,r)=>t+(r.price>0?100/(r.price+100):-r.price/(100-r.price)),0)/set.length:null;
      return [label,set.length,set.filter(r=>r.won===1).length+(need==null?"":" (needed "+(need*set.length).toFixed(1)+")"),mark(u,u.toFixed(2)),mark(u,pct(set.length?u/set.length:null)),dd.toFixed(2)];
    }
    const picked=rows.filter(keep);
    const statsTable=table(["Selection","Picks","Wins","Units, if bet","Return, if bet","Drawdown"],[
      stats(rows,'<span class="neg">Current caps</span>'),stats(picked,'<span class="rule">Comparison</span>')]);
    const hi=Math.max(...totals.flat(),1), lo=Math.min(...totals.flat(),-1), y=n=>16+155*(hi-n)/(hi-lo);
    const line=(arr,color)=>'<polyline fill="none" stroke="'+color+'" stroke-width="2.5" points="'+arr.map((n,i)=>(50+640*i/Math.max(days.length,1))+","+y(n)).join(" ")+'"/>';
    const chart='<svg viewBox="0 0 704 202" role="img" aria-label="Simulated cumulative units by slate date">'+
      [hi,0,lo].filter(n=>!n||Math.abs(y(n)-y(0))>17).map(n=>'<path d="M50 '+y(n)+'h640" stroke="#41505d"/><text x="0" y="'+(y(n)+5)+'" fill="#bdc7ce">'+n.toFixed(1)+'</text>').join("")+
      line(totals[0],"#ff9381")+line(totals[1],"#ffc75b")+'<text x="50" y="198" fill="#bdc7ce">'+esc(days[0]||"")+'</text><text x="690" text-anchor="end" y="198" fill="#bdc7ce">'+esc(days.at(-1)||"")+'</text></svg>';
    const details=rows.slice().reverse().map(r=>[esc(r.date),esc(r.matchup),esc(r.side),r.price,r.score,pct(r.fair),pct(r.p),
      keep(r)?"Keep":index===0?esc(r.reason):"Pass",mark(r.net,r.net.toFixed(2))]);
    find(".curve").innerHTML=chart+statsTable+'<p>'+esc(days[0]||"")+' to '+esc(days.at(-1)||"")+
      ' · Simulated cumulative units by slate. The filter is applied to results already known, so a better line is a place to look and not evidence. '+
      'Drawdown is the largest drop from a prior high. The price model requires 40 earlier grades and 3% estimated return. This ledger replay omits the live reference check.</p>'+
      '<details><summary>Inspect '+rows.length+' picks · '+(rows.length-picked.length)+' passed</summary><div class="picks">'+
      table(["Date","Game","Side","Odds","Score","Market","Model","Decision","Units, if bet"],details)+'</div></details>';
  }
  find(".which").onchange=model;
  find(".league").onchange=find(".strategy").onchange=ledger;
  model();ledger();
};
