// The proposed Ideas rule, corrected: players are ESPN ids, and every count comes from the live
// player pages' own code (web/insights/player-logs.js), so nights off, missing statistics,
// unreadable games and trades are handled as they are there. A design prototype, not site code.
"use strict";
const fs = require("fs"), crypto = require("crypto");
const LADDER = { pts: [10,15,20,25,30,35,40], reb: [4,6,8,10,12,14], ast: [2,4,6,8,10,12], fg3: [1,2,3,4,5,6], pra: [15,20,25,30,35,40,45,50], stl: [1,2,3], blk: [1,2,3] };
const STATS = Object.keys(LADDER);
// Percent, floor included. `top` says whether the ceiling is too.
const LEVELS = { most: { lo: 70, hi: 85, top: true }, over: { lo: 50, hi: 70 }, under: { lo: 30, hi: 50 } };
const MIN_GAMES = 15, REAL_MIN = 20, REAL_OF_10 = 7;

// player-logs.js is a browser file. With no #insightsRoot it only publishes its arithmetic.
function explorer(file, sha) {
  const src = fs.readFileSync(file, "utf8"), got = crypto.createHash("sha256").update(src).digest("hex");
  if (sha && got !== sha) throw new Error("player-logs.js is not the frozen one: " + got);
  const window = {}, document = { getElementById: () => null, currentScript: { src: "file:///x" } };
  new Function("window", "document", "location", src)(window, document, { href: "file:///x" });
  return window.SP.playerLogs.math;
}
// Shares are compared as whole numbers, never as rounded decimals.
const cmp = (a, b) => a[0] * b[1] - b[0] * a[1];
const low = c => [c.l10, c.l20, c.season].reduce((m, w) => (cmp(w, m) < 0 ? w : m));
const floor = (w, lo) => w[0] * 100 >= lo * w[1];
const inLevel = (w, L) => floor(w, L.lo) && (L.top ? w[0] * 100 <= L.hi * w[1] : w[0] * 100 < L.hi * w[1]);

// { out } when he is not listed at all, else { why: [...] }: the reasons he is under Check first.
function standing(M, p) {
  const here = p.played.filter(r => r.club === p.club).length;
  if (here < MIN_GAMES) return { out: "under 15 games for his club" };
  const real = l => l.filter(r => r.min != null && r.min >= REAL_MIN).length, ten = M.last(p.played, 10);
  if (real(ten) < REAL_OF_10) return { out: "20+ minutes in fewer than 7 of his last 10" };
  const why = [], five = M.last(p.played, 5), before = p.played.slice(-15, -5), st = l => l.filter(r => r.started).length;
  let missed = 0;                                       // his club's latest games he did not play, listed or not
  for (let i = p.rows.length - 1; i >= 0 && p.rows[i].kind !== "played"; i--) missed += p.rows[i].kind === "dnp" || p.rows[i].kind === "absent" ? 1 : 0;
  if (missed) why.push("missed");
  if (st(five) <= 1 && st(before) >= 8 || st(five) >= 4 && st(before) <= 2) why.push("role");
  if (real(five) <= 3) why.push("minutes");
  if (M.unsure(p.rows, 20)) why.push("unread");
  return { why };
}
// Every number inside the level for the players of `clubs`. `view` is "all" or one statistic.
function cards(M, model, clubs, level, view) {
  const L = LEVELS[level], out = [], left = {};
  model.list.forEach(p => {
    if (!clubs[p.club] || !p.played.length) return;
    const st = standing(M, p);
    if (st.out) { left[st.out] = (left[st.out] || 0) + 1; return; }
    (view === "all" ? STATS : [view]).forEach(stat => {
      const m = M.MARKETS.find(x => x.key === stat);
      const w = (k, n) => { const t = M.tally(M.last(p.played, k), m, n - .5, "over"); return [t.hit, t.games]; };
      const n = LADDER[stat].slice(view === "all" ? 1 : 0).filter(r => { const s = w(0, r); return s[1] >= MIN_GAMES && inLevel(s, L); }).pop();
      if (n == null) return;
      const c = { id: p.id, club: p.club, game: clubs[p.club], stat, n, l10: w(10, n), l20: w(20, n), season: w(0, n), why: st.why };
      if (!c.l10[1] || !c.l20[1] || !floor(c.l10, L.lo) || !floor(c.l20, L.lo)) return;
      out.push(c);
    });
  });
  return { cards: out, left };
}
// Two orders. Every tie ends at the ESPN id and then the statistic's place in the list, so the
// same games always give the same screen.
const end = (a, b) => b.season[1] - a.season[1] || Number(a.id) - Number(b.id) || STATS.indexOf(a.stat) - STATS.indexOf(b.stat);
const ORDER = {
  lowest: (a, b) => cmp(low(b), low(a)) || cmp(b.season, a.season) || end(a, b),
  season: (a, b) => cmp(b.season, a.season) || end(a, b),
};
function featured(list, how) {                          // {player id: his one visible card}
  const best = {};
  list.forEach(c => { if (!best[c.id] || ORDER[how](c, best[c.id]) < 0) best[c.id] = c; });
  return best;
}
// The screen: clean players in order, then Check first in the same order.
function screen(list, how) {
  const all = Object.values(featured(list, how)).sort(ORDER[how]);
  return all.filter(c => !c.why.length).concat(all.filter(c => c.why.length));
}
module.exports = { LADDER, STATS, LEVELS, ORDER, explorer, standing, cards, featured, screen, low, cmp };
