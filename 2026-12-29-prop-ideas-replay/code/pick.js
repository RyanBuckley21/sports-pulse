// Every eligible card of every night, from games of EARLIER days only. No result is read or written.
//   node pick.js PLAYER-LOGS.js LOGS.json OUT.jsonl
"use strict";
const fs = require("fs"), R = require("./rule.js");
const VIEWS = [["most", "all"], ["over", "all"], ["under", "all"]].concat(R.STATS.map(s => ["over", s]));
function night(M, data, day) {
  // The slate: which clubs meet. From the schedule, which is public before the day.
  const clubs = {}, before = g => g.d < day;
  data.games.concat(data.missing).filter(g => g.d === day).forEach(g => { clubs[g.h] = g.id; clubs[g.a] = g.id; });
  const past = Object.assign({}, data, { games: data.games.filter(before), missing: data.missing.filter(before) });
  if (!past.games.length) return VIEWS.map(([level, view]) => ({ day, level, view, slate: Object.keys(clubs).length / 2, cards: [], left: {}, lowest: [], season: [] }));
  const model = M.build(past);
  return VIEWS.map(([level, view]) => {
    const r = R.cards(M, model, clubs, level, view);
    return { day, level, view, slate: Object.keys(clubs).length / 2, left: r.left, cards: r.cards, lowest: R.screen(r.cards, "lowest").map(c => [c.id, c.stat]), season: R.screen(r.cards, "season").map(c => [c.id, c.stat]) };
  });
}
const days = data => [...new Set(data.games.concat(data.missing).map(g => g.d))].sort();
module.exports = { night, days, VIEWS };
if (require.main === module) {
  const [file, logs, out] = process.argv.slice(2), M = R.explorer(file, process.env.EXPLORER_SHA), data = JSON.parse(fs.readFileSync(logs));
  const fd = fs.openSync(out, "w"); let n = 0, cards = 0;
  days(data).forEach(d => night(M, data, d).forEach(v => { fs.writeSync(fd, JSON.stringify(Object.assign({ yr: data.season }, v)) + "\n"); n++; cards += v.cards.length; }));
  fs.closeSync(fd); console.log(JSON.stringify({ season: data.season, nights: days(data).length, views: n, cards }));
}
