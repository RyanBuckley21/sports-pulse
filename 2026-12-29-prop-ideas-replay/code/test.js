// Hand-made cases, and the two that matter most: nothing later can reach a pick, and no name can.
"use strict";
const assert = require("assert"), fs = require("fs"), R = require("./rule.js"), P = require("./pick.js"), [, , file, logs] = process.argv, M = R.explorer(file);
let n = 0; const ok = (what, f) => { f(); n++; console.log("ok  " + what); };
const F = ["id","started","min","pts","reb","ast","fg3","stl","blk"], day = i => new Date(Date.UTC(2023, 9, 24) + i * 864e5).toISOString().slice(0, 10);
const line = (id, o) => { o = Object.assign({ st: 1, min: 30, pts: 21, reb: 5, ast: 3, fg3: 1, stl: 0, blk: 0 }, o); return [id, o.st, o.min, o.pts, o.reb, o.ast, o.fg3, o.stl, o.blk]; };
// `rows(i)` is the home club A's lines in game i. B is the visitor.
const make = (k, rows, extra) => Object.assign({ season: 2024, fields: F, teams: {}, missing: [], players: { 1: ["Same Name", ""], 2: ["Same Name", ""], 9: ["Other", ""] }, games: [...Array(k)].map((_, i) => ({ id: "g" + i, d: day(i), h: "A", a: "B", rows: { h: rows(i), a: [line("9", { min: 5 })] } })) }, extra);
const run = (d, level, view) => R.cards(M, M.build(d), { A: "x" }, level || "most", view || "pts");
const real = JSON.parse(fs.readFileSync(logs)), days = P.days(real), D = days[Math.floor(days.length * .7)];
ok("two players with one name stay two", () => { const r = run(make(20, i => [line("1", { pts: i % 5 ? 21 : 9 }), line("2", { pts: i % 5 ? 31 : 9 })])); assert.deepEqual(r.cards.map(c => [c.id, c.n, c.season]), [["1", 20, [16, 20]], ["2", 30, [16, 20]]]); });
ok("nights off never fill a window, and the latest ones are named", () => { const r = run(make(24, i => [i > 21 ? ["1"] : line("1", { pts: i % 5 ? 21 : 9 })])); assert.deepEqual([r.cards[0].l10, r.cards[0].season, r.cards[0].why], [[8, 10], [17, 22], ["missed"]]); });
ok("not in the box score counts as missed too", () => { const r = run(make(24, i => (i > 22 ? [] : [line("1", { pts: i % 5 ? 21 : 9 })]))); assert.deepEqual(r.cards[0].why, ["missed"]); });
ok("a missing number leaves the sample, and is not a miss", () => { const r = run(make(20, i => [line("1", { pts: i === 19 ? null : i % 5 ? 21 : 9 })])); assert.deepEqual([r.cards[0].l10, r.cards[0].season], [[7, 9], [15, 19]]); });
ok("PRA needs all three numbers", () => { const r = run(make(20, i => [line("1", { pts: 21, reb: 5, ast: i === 19 ? null : i % 5 ? 5 : 0 })]), "most", "pra"); assert.deepEqual([r.cards[0].n, r.cards[0].season], [30, [15, 19]]); });
ok("fewer than 15 numbers for a statistic is no card", () => assert.equal(run(make(18, i => [line("1", { pts: i < 4 ? null : i % 5 ? 21 : 9 })])).cards.length, 0));
ok("a recent game nobody can read puts him under Check first; one 20 games old does not", () => {
  const at = i => ({ missing: [{ id: "m", d: day(i) + "x", h: "A", a: "C" }] }), rows = i => [line("1", { pts: i % 5 ? 21 : 9 })];
  assert.deepEqual(run(make(25, rows, at(20))).cards[0].why, ["unread"]); assert.deepEqual(run(make(25, rows, at(2))).cards[0].why, []);
});
ok("a trade: 14 games for the new club is out, 15 is in, and counts carry over as on his page", () => {
  const d = (k) => { const x = make(30, i => (i < 30 - k ? [] : [line("1", { pts: i % 5 ? 21 : 9 })])); for (let i = 0; i < 30 - k; i++) x.games.push({ id: "c" + i, d: day(i), h: "C", a: "D", rows: { h: [line("1", { pts: i % 5 ? 21 : 9 })], a: [] } }); x.games.sort((p, q) => (p.d < q.d ? -1 : 1)); return x; };
  assert.equal(run(d(14)).left["under 15 games for his club"], 1); assert.deepEqual(run(d(15)).cards[0].season, [24, 30]);
});
ok("bench minutes: 6 of 10 with 20+ is out, 7 is in; unknown minutes are not 20", () => { const r = (k, v) => run(make(20, i => [line("1", { pts: i % 5 ? 21 : 9, min: i >= 10 && i < 10 + k ? v : 30 })])); assert.equal(r(4, 19).cards.length, 0); assert.equal(r(4, null).cards.length, 0); assert.equal(r(3, 19).cards.length, 1); });
ok("role and falling minutes are named", () => { assert.deepEqual(run(make(20, i => [line("1", { pts: i % 5 ? 21 : 9, st: i < 15 ? 1 : 0 })])).cards[0].why, ["role"]); assert.deepEqual(run(make(20, i => [line("1", { pts: i % 5 ? 21 : 9, min: [16, 18].includes(i) ? 10 : 30 })])).cards[0].why, ["minutes"]); });
ok("levels: 85% in, above it out; 70% is Most games and not Over half; the highest number wins", () => {
  const hit = k => make(20, i => [line("1", { pts: i % 20 < k ? 11 : 0 })]), flat = k => make(20, i => [line("1", { pts: (i * 7) % 20 < k ? 11 : 0 })]);
  assert.equal(run(flat(18)).cards.length, 0); assert.equal(run(flat(17)).cards.length, 1); assert.equal(run(flat(14), "over").cards.length, 0); assert.equal(run(hit(14)).cards.length, 0, "last 10 at 40% fails the level");
});
ok("each ladder's smallest number is left out of All, and is in its own list", () => { const d = make(20, i => [line("1", { pts: 0, reb: i % 4 ? 5 : 1, ast: 0, fg3: 0 })]); assert.equal(run(d, "most", "all").cards.length, 0); assert.equal(run(d, "most", "reb").cards[0].n, 4); });
ok("ties end at the ESPN id, then the statistic", () => { const b = { l10: [7, 10], l20: [14, 20], season: [14, 20], why: [] }, c = (id, stat) => Object.assign({ id, stat }, b); for (const how of ["lowest", "season"]) for (const l of [[c("10", "reb"), c("9", "ast"), c("9", "pts")], [c("9", "pts"), c("10", "reb"), c("9", "ast")]]) assert.deepEqual(R.screen(l, how).map(x => x.id + x.stat), ["9pts", "10reb"]); });
ok("one card a player, clean before Check first", () => { const v = P.night(M, real, D).find(x => x.level === "over" && x.view === "all"), why = id => v.cards.find(c => c.id === id).why.length > 0; for (const how of ["lowest", "season"]) { const ids = v[how].map(x => x[0]); assert.equal(new Set(ids).size, ids.length); assert.equal(ids.length, new Set(v.cards.map(c => c.id)).size); assert(ids.map(why).join().replace(/false,?/g, "").indexOf("false") < 0); const f = ids.map(why); assert(f.indexOf(true) < 0 || f.slice(f.indexOf(true)).every(Boolean)); } });
ok("NOTHING FROM THE NIGHT OR LATER REACHES A PICK: every line from then on emptied, scrambled or removed", () => {
  const want = JSON.stringify(P.night(M, real, D)); assert(want.length > 5000);
  const alter = f => Object.assign({}, real, { games: real.games.map(g => (g.d < D ? g : Object.assign({}, g, { rows: { h: f(g.rows.h), a: f(g.rows.a) } }))) });
  for (const f of [() => [], r => r.map(x => [x[0]]), r => r.map(x => (x.length > 1 ? [x[0], 1 - x[1], 40, 60, 20, 20, 9, 5, 5] : line(x[0], {}))), r => r.slice().reverse()]) assert.equal(JSON.stringify(P.night(M, alter(f), D)), want);
  assert.equal(JSON.stringify(P.night(M, Object.assign({}, real, { games: real.games.filter(g => g.d <= D) }), D)), want);
});
ok("and an earlier line does", () => { const x = JSON.parse(JSON.stringify(real)); x.games.filter(g => g.d < D).slice(-8).forEach(g => ["h", "a"].forEach(k => g.rows[k].forEach(r => { if (r.length > 1) r[3] = 0; }))); assert.notEqual(JSON.stringify(P.night(M, x, D)), JSON.stringify(P.night(M, real, D))); });
ok("every name replaced by one name: the same picks", () => { const x = Object.assign({}, real, { players: Object.fromEntries(Object.keys(real.players).map(k => [k, ["Jaylen Williams", "F"]])) }); assert.equal(JSON.stringify(P.night(M, x, D)), JSON.stringify(P.night(M, real, D))); });
ok("the order of lines in the file changes nothing on the screen", () => { const x = Object.assign({}, real, { games: real.games.map(g => Object.assign({}, g, { rows: { h: g.rows.h.slice().reverse(), a: g.rows.a.slice().reverse() } })) }), s = v => JSON.stringify(v.map(y => [y.lowest, y.season])); assert.equal(s(P.night(M, x, D)), s(P.night(M, real, D))); });
console.log(n + " checks passed");
