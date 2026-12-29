// The proposed rule, run on INVENTED players only. It reads no file and no network.
//   node ideas.js            prints the ranking examples used in the report
"use strict";
const RUNGS = { pts: [10,15,20,25,30,35,40], reb: [4,6,8,10,12,14], ast: [2,4,6,8,10,12], fg3: [1,2,3,4,5,6], pra: [15,20,25,30,35,40,45,50], stl: [1,2,3], blk: [1,2,3] };
const WORD = { pts: "points", reb: "rebounds", ast: "assists", fg3: "threes", pra: "PRA", stl: "steals", blk: "blocks" };
const LEVELS = { most: ["Most games", .70, .85], over: ["Over half", .50, .70], under: ["Under half", .30, .50] };
const MIN_GAMES = 15, REAL_MIN = 20, REAL_OF_10 = 7;                       // judgment, not measured

const val = (g, s) => s === "pra" ? g.pts + g.reb + g.ast : g[s];
const hits = (gs, s, n) => gs.filter(g => val(g, s) >= n).length;
function windows(gs, s, n) { return [10, 20, 0].map(k => { const w = k ? gs.slice(-k) : gs; return [hits(w, s, n), w.length]; }); }
const share = w => w[0] / w[1], inBand = (x, [, lo, hi]) => x >= lo && (hi === .85 ? x <= hi : x < hi);

// Out of the list altogether, or listed under "Check first", and why. Facts only: nothing here
// turns minutes, an injury or an opponent into a number for tonight.
function standing(p) {
  const last5 = p.games.slice(-5), last10 = p.games.slice(-10), before = p.games.slice(-15, -5), real = l => l.filter(g => g.min >= REAL_MIN).length;
  if (p.status === "Out") return { out: "ruled out" };
  if (p.games.length < MIN_GAMES) return { out: "under 15 games for this club" };
  if (real(last10) < REAL_OF_10) return { out: "20+ minutes in fewer than 7 of his last 10" };
  const why = [];
  if (p.status) why.push(p.status);
  if (p.since) why.push("Not in his club’s last " + (p.since === 1 ? "game" : p.since + " games"));
  const s5 = last5.filter(g => g.started).length, sb = before.filter(g => g.started).length;
  if (s5 <= 1 && sb >= 8) why.push("Started " + s5 + " of his last 5, " + sb + " of the 10 before");
  if (s5 >= 4 && sb <= 2) why.push("Started " + s5 + " of his last 5, " + sb + " of the 10 before");
  if (real(last5) <= 3) why.push("20+ minutes in only " + real(last5) + " of his last 5");
  return { why };
}
function ideas(players, level, stats) {
  const band = LEVELS[level], cards = [], left = {};
  players.forEach(p => {
    const st = standing(p); if (st.out) { left[st.out] = (left[st.out] || 0) + 1; return; }
    (stats || Object.keys(RUNGS)).forEach(s => {
      // With every statistic together, each ladder's smallest number stays out. In the first draft
      // "1+ steals" and "4+ rebounds" filled the top of the list. Its own filter still shows it.
      const n = RUNGS[s].slice(stats ? 0 : 1).filter(r => inBand(share(windows(p.games, s, r)[2]), band)).pop();   // the highest number inside the level
      if (n == null) return;
      const w = windows(p.games, s, n);
      const low = Math.min(...w.map(share));
      if (low < band[1]) return;                                          // the level has to hold in all three windows
      cards.push({ p, s, n, w, low, check: st.why });
    });
  });
  cards.sort((a, b) => (a.check.length > 0) - (b.check.length > 0) || b.low - a.low || share(b.w[2]) - share(a.w[2]) || b.w[2][1] - a.w[2][1] || (a.p.name + a.s < b.p.name + b.s ? -1 : 1));
  const seen = {}, list = [];
  cards.forEach(c => { if (seen[c.p.name]) seen[c.p.name].more++; else { c.more = 0; seen[c.p.name] = c; list.push(c); } });
  return { list, cards, left };
}

// ---------------------------------------------------------------- invented league
function rng(a) { return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
const R = rng(1229), norm = () => Math.sqrt(-2 * Math.log(1 - R())) * Math.cos(2 * Math.PI * R());
function pois(l) { const L = Math.exp(-l); let k = 0, p = 1; do { k++; p *= R(); } while (p > L); return k - 1; }
const FIRST = "Marcus Theo Dre Andre Kofi Luka Owen Jalil Rui Tariq Emeka Caleb Niko Darius Isaac Malik Quinn Bram Joel Silas".split(" ");
const LAST = "Vale Okoro Lindqvist Hartwell Brandt Achebe Moreau Pell Santoro Whitlock Dunmore Reyes Falk Ibarra Crane Mbeki Tolliver Sorge Nakata Wynn".split(" ");
const CLUBS = ["HAR","RIV","MES","PIN","COV","LAK","SUM","BAY"], TIMES = ["7:00 PM","7:30 PM","8:30 PM","10:00 PM"];
const ROLES = [[34,26,5,7,2.8,1.2,.4,"G"],[32,21,6,4,2.4,1,.5,"F"],[31,15,10,2.5,.7,.7,1.5,"C"],[29,14,4,4,2,1.1,.3,"G"],[27,11,5,2,1.8,.8,.5,"F"],[22,10,3,3,1.4,.6,.2,"G"],[16,6,4,1,.6,.4,.6,"C"]];
function league() {
  const out = [];
  CLUBS.forEach((club, ci) => ROLES.forEach((r, ri) => {
    const i = ci * 7 + ri, k = .82 + .36 * R(), n = 24 + Math.floor(R() * 9), games = [];
    for (let j = 0; j < n; j++) {
      const f = Math.max(.45, 1 + .2 * norm()), min = Math.min(42, Math.max(6, Math.round(r[0] * f)));
      const fg3 = pois(r[4] * k * f), reb = pois(r[2] * k * f), ast = pois(r[3] * k * f);
      games.push({ min, started: ri < 5, fg3, pts: 3 * fg3 + Math.max(0, Math.round(r[1] * k * f - 3 * r[4] * k * f + 4 * norm())), reb, ast, stl: pois(r[5] * f), blk: pois(r[6] * f) });
    }
    out.push({ name: FIRST[(i * 7 + 3) % 20] + " " + LAST[(i * 3 + ci) % 20], club, pos: r[7], game: Math.floor(ci / 2), opp: CLUBS[ci ^ 1], home: ci % 2 === 1, games, status: "", since: 0 });
  }));
  // A few awkward cases, set by hand.
  out[4].status = "Questionable"; out[8].status = "Out"; out[23].since = 2;
  out[33].games.forEach((g, j, a) => { g.started = j >= a.length - 5; });
  return out;
}
module.exports = { RUNGS, WORD, LEVELS, TIMES, CLUBS, ideas, league, windows, hits, val };
if (require.main === module) {
  const all = league();
  console.log("INVENTED players and games. " + all.length + " players, " + TIMES.length + " games.");
  for (const lv of Object.keys(LEVELS)) {
    const r = ideas(all, lv);
    console.log("\n" + LEVELS[lv][0] + " (" + LEVELS[lv][1] * 100 + " to " + LEVELS[lv][2] * 100 + "% of the season): " + r.cards.length + " counts from " + r.list.length + " players. Left out: " + JSON.stringify(r.left));
    r.list.slice(0, 8).concat(r.list.filter(c => c.check.length)).forEach((c, i) => console.log(String(i + 1).padStart(2), c.p.name.padEnd(18), c.p.club, (c.n + "+ " + WORD[c.s]).padEnd(13), "L10 " + c.w[0].join("/").padEnd(6), "L20 " + c.w[1].join("/").padEnd(6), "season " + c.w[2].join("/").padEnd(6), "lowest " + Math.round(100 * c.low) + "%", "+" + c.more + " more", c.check.join("; ")));
  }
  // The same players in the order a streak page would use.
  const o = ideas(all, "over").cards.slice().sort((a, b) => b.w[0][0] - a.w[0][0] || (a.p.name < b.p.name ? -1 : 1)).slice(0, 5);
  console.log("\nThe same counts, ordered by last 10 instead (not proposed):");
  o.forEach(c => console.log("  ", c.p.name.padEnd(18), (c.n + "+ " + WORD[c.s]).padEnd(13), "L10 " + c.w[0].join("/"), "season " + c.w[2].join("/")));
}
