// The reader's own ticket (2026-12-29): NBA player props and teams to win, the total he reads
// off his DraftKings slip, and what follows from the two. build.js draws it.
//
// IT IS APART FROM THE MONEYLINE PARLAY ON PURPOSE. parlay.js, picks.js, offers.js and the
// journal multiply independent games and record what they said. Results inside one game are
// linked, so none of that arithmetic is true here. This file reads none of their state and
// writes nothing but its own draft, and a copy of a ticket whose game started (`rescue`). It does not
// even ask that journal what is riding:
// offerJournal.load() can move an unreadable journal aside, which is a write.
//
// NO CHANCE, NO VALUE, NO BET. Odds are never multiplied and a count of past games is never
// read here. The one total that counts is the one DraftKings shows for the whole ticket.
//
// A FIGURE BELONGS TO WHAT IT WAS TYPED FOR. A total is kept against the exact selections it
// was read beside, for 15 minutes. Change one and it is gone from the screen; put the ticket
// back and it returns, which is what makes a comparison need one number and not two.
(function () {
  "use strict";
  var SP = window.SP || (window.SP = {});
  var KEY = "sp.ticket.draft.v1", FORMS = ["over", "under", "atleast"], BASE = ["pts", "reb", "ast", "fg3", "stl", "blk"];
  var STATS = { pts: "points", reb: "rebounds", ast: "assists", pra: "points + rebounds + assists", fg3: "threes", stl: "steals", blk: "blocks" };
  var TERMS = ["boost", "min", "max", "floor", "total", "maxStake", "maxExtra", "maxWin", "expires"];
  var TYPES = ["sgp", "sgpx", "parlay", "single"], EPS = 1e-9, KEEP = 24;

  function M() { return SP.offerMath; }
  function D(american) { return SP.bets.rules.toDecimal(american); }
  function QUOTE_MS() { return SP.bets.rules.QUOTE_MS; }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; });
  }

  // ---------------------------------------------------------------- one selection
  // "Over 20", "Over 19.5" and "20+" stay three things. The last two win on the same games but
  // are different markets; the first gives the stake back on exactly 20.
  function idOf(s) { return s.kind === "win" ? "win|" + s.game + "|" + s.club : ["prop", s.game, s.player, s.stat, s.form, s.line].join("|"); }
  function words(s) {
    if (s.kind === "win") return "To win";
    return s.form === "atleast" ? s.line + "+ " + STATS[s.stat] : (s.form === "over" ? "Over " : "Under ") + s.line + " " + STATS[s.stat];
  }
  function goodLine(form, line) {
    return typeof line === "number" && line <= 199.5 && (form === "atleast" ? line >= 1 && line % 1 === 0 : line >= 0.5 && (line * 2) % 1 === 0);
  }
  // WHAT IS TYPED, OR NOTHING. 21.5 under N+ was rounded to 22 here and counted as a number he had
  // chosen, so our 20+ went unconfirmed and the payouts came on (review of PR 115, 2026-12-29).
  function readLine(form, typed) {
    var s = String(typed).trim().replace(",", ".");
    if (!/^\d{1,3}(\.\d+)?$/.test(s)) return null;
    return goodLine(form, Number(s)) ? Number(s) : null;
  }
  function lineWants(form) { return form === "atleast" ? "N+ takes a whole number, 1 to 199." : "Use a whole or half number, 0.5 to 199.5."; }
  // Going between over and N+ keeps the games it wins on: over 19.5 is 20+, over 20 is 21+.
  function reform(s, form) {
    var line = s.line;
    if (form === "atleast" && s.form !== "atleast") line = Math.floor(line) + 1;
    if (form !== "atleast" && s.form === "atleast") line = line - 0.5;
    return Object.assign({}, s, { form: form, line: line });
  }
  function canPush(s) { return s.kind === "prop" && s.form !== "atleast" && s.line % 1 === 0; }
  // The whole numbers it wins on, both ends in.
  function wins(s) {
    return s.form === "under" ? [0, Math.ceil(s.line) - 1] : [s.form === "atleast" ? s.line : Math.floor(s.line) + 1, Infinity];
  }

  // ---------------------------------------------------------------- the draft, in this browser
  function text(v, most) { return typeof v === "string" && v.length <= most ? v : ""; }
  function time(v) { return typeof v === "string" && !isNaN(Date.parse(v)) ? v : null; }
  // One name for one text, the same in every tab: 53 bits, not a secret (cyrb53).
  function hash(str) {
    var a = 0xdeadbeef, b = 0x41c6ce57, i, c;
    for (i = 0; i < str.length; i++) { c = str.charCodeAt(i); a = Math.imul(a ^ c, 2654435761); b = Math.imul(b ^ c, 1597334677); }
    a = Math.imul(a ^ (a >>> 16), 2246822507) ^ Math.imul(b ^ (b >>> 13), 3266489909);
    b = Math.imul(b ^ (b >>> 16), 2246822507) ^ Math.imul(a ^ (a >>> 13), 3266489909);
    return (4294967296 * (2097151 & b) + (a >>> 0)).toString(36);
  }
  function newId() { var r = window.crypto.getRandomValues(new Uint32Array(2)); return "t" + r[0].toString(36) + r[1].toString(36); }
  function goodId(v) { return typeof v === "string" && /^[a-z0-9]{4,24}$/.test(v) ? v : ""; }
  // `id` names THIS ticket until it is logged, cleared or cut short by a tipoff. The journal files a bet
  // under it, so the same ticket logged from two tabs, or twice by one thumb, is one bet.
  // `token` names the boost that is on it, so that one used on a logged bet comes off everywhere.
  // `rest` is what a tipoff left behind, so that the leftovers are not asked about a second time.
  function blank() {
    return { id: "", rest: "", token: "", sels: [], quotes: [], typed: "", stake: "10", paid: "", offer: { on: false, unit: "", types: [], raw: {} }, cmp: { id: "", typed: "" }, note: "" };
  }
  function selection(s) {
    if (!s || typeof s !== "object" || !text(s.game, 40) || !time(s.start) || !text(s.club, 8)) return null;
    var out = { kind: s.kind, game: s.game, start: s.start, home: text(s.home, 8), away: text(s.away, 8), club: s.club, name: text(s.name, 80) || s.club, price: text(s.price, 8), priced: s.priced > 0 ? +s.priced : 0 };
    if (s.kind === "win") return out;
    if (s.kind !== "prop" || !text(s.player, 20) || !STATS[s.stat] || FORMS.indexOf(s.form) < 0 || !goodLine(s.form, s.line)) return null;
    return Object.assign(out, { player: s.player, stat: s.stat, form: s.form, line: s.line, check: s.check === true, since: s.since > 0 ? Math.floor(s.since) : 0 });
  }
  function goodQuotes(list) {
    return (Array.isArray(list) ? list : []).filter(function (q) { return q && typeof q.key === "string" && M().odds(q.american) != null && q.at > 0; })
      .map(function (q) { return { key: q.key, american: +q.american, at: +q.at }; });
  }
  // Rebuilt field by field, like the journal: what storage holds is not trusted to be ours.
  function read(raw) {
    var d = blank(), r = JSON.parse(raw), seen = {};
    if (!r || typeof r !== "object" || !Array.isArray(r.sels)) throw new Error("not a ticket");
    r.sels.forEach(function (x) { var s = selection(x); if (s && !seen[idOf(s)]) { seen[idOf(s)] = true; d.sels.push(s); } });
    if (d.sels.length < r.sels.length) d.note = "Part of your saved ticket could not be read. Check it against your slip.";
    d.quotes = goodQuotes(r.quotes);
    ["typed", "stake", "paid"].forEach(function (k) { if (typeof r[k] === "string") d[k] = text(r[k], 14); });
    var o = r.offer || {};
    d.offer.on = o.on === true;
    d.offer.unit = o.unit === "sel" || o.unit === "picks" ? o.unit : "";
    d.offer.types = TYPES.filter(function (t) { return Array.isArray(o.types) && o.types.indexOf(t) >= 0; });
    TERMS.forEach(function (k) { if (o.raw && text(o.raw[k], 24)) d.offer.raw[k] = o.raw[k]; });
    if (r.cmp) d.cmp = { id: text(r.cmp.id, 120), typed: text(r.cmp.typed, 14) };
    d.note = d.note || text(r.note, 300);
    d.rest = text(r.rest, 4000);
    // One saved before tickets had names is named by what it says: two tabs give it the same one.
    if (d.sels.length) d.id = goodId(r.id) || "t" + hash(raw);
    if (d.offer.on) d.token = goodId(r.token) || "t" + hash("boost" + raw);
    return d;
  }
  // Storage is read again before every change, so a second tab's change is built on and not
  // written over. `memory` holds the ticket only while the browser refuses to.
  var memory = null, trouble = "";
  function load() {
    if (memory) return memory;
    var raw = null;
    try { raw = window.localStorage.getItem(KEY); } catch (err) { trouble = "This browser will not keep your ticket. It is on this page only."; return (memory = blank()); }
    if (!raw) return blank();
    try { return read(raw); } catch (err) {
      trouble = "Your saved ticket could not be read, so this one is empty.";
      try { window.localStorage.setItem(KEY + ".unread", raw); window.localStorage.removeItem(KEY); } catch (e) { memory = blank(); }
      return blank();
    }
  }
  function save(d) {
    if (!d.sels.length) d.id = ""; else if (!d.id) d.id = newId();
    // The copy of a started ticket goes in first. Until it has, what is stored is not cut down.
    if (!keepLeft()) { memory = d; trouble = "This browser would not keep the ticket whose game started. Answer below before you leave this page."; return; }
    try { window.localStorage.setItem(KEY, JSON.stringify(d)); memory = null; trouble = ""; }
    catch (err) { memory = d; trouble = "This browser did not save your last change. It is on this page only."; }
  }
  function keyOf(sels) { return sels.map(idOf).sort().join(" & "); }
  function quote(d, key) { return d.quotes.filter(function (q) { return q.key === key; })[0] || null; }
  // Each one's own odds go old like the total does, and by their own clock: five hours on, one tap
  // on "Still +410" left them saying an offer fitted (second review of PR 114, 2026-12-29).
  function priceFresh(s, now) { return fresh({ at: s.priced || 0 }, now); }
  function fresh(q, now) { return !!q && now >= q.at - 6e4 && now - q.at < QUOTE_MS(); }
  function signed(a) { return (a > 0 ? "+" : "-") + Math.abs(a); }

  // Everything the payout read off the slip was read beside: it goes when any one of them does.
  // The way of counting legs, the types and each one's own odds were left out at first, so a slip
  // stayed "boosted" on a ticket the terms had come to refuse; and `at` was, so odds said to
  // stand again brought back a payout nobody had looked at again (review of PR 114, 2026-12-29).
  function basis(d) {
    var q = quote(d, keyOf(d.sels));
    return JSON.stringify([d.sels.map(function (s) { return [idOf(s), s.price, s.priced, s.check]; }).sort(), d.typed, q && q.at, d.stake, d.offer]);
  }
  // The ticket as a screen shows it. build.js holds what is typed or tapped to it.
  function state(d) { return JSON.stringify([basis(d), d.paid, d.cmp]); }
  function change(fn, now) {
    var d = tidy(load(), now || Date.now()), sels = keyOf(d.sels), was = basis(d), pct = d.offer.on && d.offer.raw.boost;
    fn(d);
    // Taken off and added again, or another percentage: another boost. A limit put right is the same one.
    if (!d.offer.on) d.token = ""; else if (!d.token || pct === false || d.offer.raw.boost !== pct) d.token = newId();
    settle(d, sels, was, now || Date.now());
    save(d);
    return d;
  }
  function settle(d, sels, was, now) {
    var key = keyOf(d.sels), q;
    if (key !== sels) {
      q = quote(d, key);
      d.typed = fresh(q, now) ? signed(q.american) : "";
      if (!d.sels.some(function (s) { return idOf(s) === d.cmp.id; })) d.cmp.id = "";
      d.cmp.typed = cmpTyped(d, now);
    }
    if (basis(d) !== was) d.paid = "";
    d.quotes = d.quotes.sort(function (a, b) { return b.at - a.at; }).slice(0, KEEP);
  }
  function rest(d) { return d.sels.filter(function (s) { return idOf(s) !== d.cmp.id; }); }
  function cmpTyped(d, now) { var q = d.cmp.id && quote(d, keyOf(rest(d))); return fresh(q, now) ? signed(q.american) : ""; }

  // ---------------------------------------------------------------- a ticket whose game has started
  // THE WHOLE TICKET IS KEPT BEFORE A TIPOFF CUTS IT (2026-12-29). Bet at 6:58 and back at 7:05, he found
  // one selection of three and no total: nothing left to log. Every read of the draft goes through `tidy`,
  // so the copy is made there, whoever is reading: a reload, another tab, the bar on another page.
  // It is a question and nothing else. It never goes back on the ticket, its odds are never used for a
  // payout to bet on, and only his tap logs it. Each has its own key, made once, so two tabs that see the
  // same tipoff write the same thing.
  var LEFT = "sp.left.", pending = [];
  function keepLeft() {
    pending = pending.filter(function (r) {
      try { if (window.localStorage.getItem(LEFT + r.id) == null) window.localStorage.setItem(LEFT + r.id, JSON.stringify(r)); return window.localStorage.getItem(LEFT + r.id) == null; }
      catch (err) { return true; }
    });
    return !pending.length;
  }
  function within(key, sels) { var ids = sels.map(idOf); return key.split(" & ").every(function (k) { return ids.indexOf(k) >= 0; }); }
  function rescue(d, now) {
    var key = keyOf(d.sels), q = quote(d, key);
    if (!d.id || issues(d.sels).some(function (x) { return x.stop; }) || (d.rest === key && !q)) return;
    if (pending.some(function (r) { return r.id === d.id; })) return;
    pending.push(JSON.parse(JSON.stringify({ id: d.id, at: now, sels: d.sels, american: q ? q.american : null, typed_at: q ? q.at : null, stake: d.stake, paid: d.paid, offer: d.offer, token: d.token,
      quotes: d.quotes.filter(function (x) { return x.key !== key && within(x.key, d.sels); }) })));     // what the offer's shortest odds were checked against
  }
  function left(id) {
    var out = pending.slice(), keys = [];
    try { keys = Object.keys(window.localStorage); } catch (err) { /* `load` says so */ }
    keys.forEach(function (k) {
      if (k.indexOf(LEFT) !== 0 || out.some(function (r) { return LEFT + r.id === k; })) return;
      var r = null;
      try { r = JSON.parse(window.localStorage.getItem(k)); } catch (err) { /* said below */ }
      var sels = r && Array.isArray(r.sels) ? r.sels.map(selection) : [];
      out.push(sels.length && sels.every(Boolean) && goodId(r.id) && r.offer && r.offer.raw ? Object.assign({}, r, { sels: sels, token: goodId(r.token), quotes: goodQuotes(r.quotes) }) : { id: k.slice(LEFT.length), bad: true, at: 0 });
    });
    return out.filter(function (r) { return !id || r.id === id; }).filter(function (r) {
      if (!SP.tickets || !SP.tickets.logged(r.id)) return true;
      drop(r.id);                                                       // logged, and the page closed before this was put away
      return false;
    }).sort(function (a, b) { return a.at - b.at; });
  }
  function drop(id) {
    pending = pending.filter(function (r) { return r.id !== id; });
    try { window.localStorage.removeItem(LEFT + id); } catch (err) { /* nothing was stored */ }
  }
  // Logged: the ticket is finished, and so is the boost that went with it. The stake stays.
  function finish(d, boosted) {
    d.sels = []; d.quotes = []; d.typed = ""; d.paid = ""; d.cmp = { id: "", typed: "" }; d.note = ""; d.id = ""; d.rest = "";
    if (boosted) { d.offer = blank().offer; d.token = ""; }
  }
  function finished(id, boosted) { change(function (d) { if (d.id === id) finish(d, boosted); }); }

  // A GAME THAT HAS BEGUN TAKES ITS SELECTIONS OFF, and every total they were part of. Its
  // start is the board's when the board has the game, because tips move.
  function tidy(d, now) {
    // Logged, and the page closed before the ticket was put away.
    var done = d.sels.length && SP.tickets && SP.tickets.logged(d.id);
    if (done) finish(d, done.boosted);
    // ONE BOOST, ONE BET (review of PR 116, 2026-12-29). A ticket kept from before a tipoff was logged with
    // its boost, and what was left on the draft still had it: +210 on $25 said 93.25, and pays 77.50. Known by
    // its name, so a boost added since is not touched. Limits he has changed since are switched off, not wiped.
    // THE PAYOUT TYPED BESIDE IT GOES TOO (second review, the same day): it was read with the boost on, and left
    // behind it was logged as what this ticket pays. He can type what the slip says now.
    var spent = d.offer.on && SP.tickets && SP.tickets.spent(d.token);
    if (spent) {
      var same = JSON.stringify(spent.raw) === JSON.stringify(d.offer.raw);
      if (d.sels.length) d.note = "That boost went with the bet you logged, so it is off this ticket" + (d.paid ? ", and so is the payout you typed with it" : "") + ". If this is another one, add it again" + (same ? "." : ": its terms are kept.");
      if (same) d.offer = blank().offer; else d.offer.on = false;
      d.token = d.paid = "";
    }
    var sels = keyOf(d.sels), was = basis(d), gone = [], games = {};
    d.sels.forEach(function (s) { var g = game(s.game); if (g) s.start = g.start; });
    if (d.sels.some(function (s) { return Date.parse(s.start) <= now; })) rescue(d, now);
    d.sels = d.sels.filter(function (s) {
      if (Date.parse(s.start) > now) return true;
      gone.push(s.kind === "win" ? s.name + " to win" : s.name + " " + words(s).toLowerCase()); games[s.game] = true;
      return false;
    });
    d.quotes = d.quotes.filter(function (q) { return (now - q.at < 6 * 36e5 || q.key === sels) && !Object.keys(games).some(function (g) { return q.key.indexOf("|" + g + "|") >= 0; }); });
    if (gone.length) { d.rest = keyOf(d.sels); d.id = d.rest && "t" + hash(d.id + d.rest); }       // the same new name in every tab
    if (gone.length) d.note = M().listed(gone) + " came" + " off your ticket: the game has started.";
    settle(d, sels, was, now);
    return d;
  }
  function current(now) {
    var d = load(), had = JSON.stringify(d), out = tidy(d, now || Date.now());
    if (out.sels.length !== JSON.parse(had).sels.length) save(out);
    return out;
  }

  // ---------------------------------------------------------------- tonight's games
  // From the page's own data: the Games list, with the clubs' names off the Winners cards.
  var board = { games: [], failed: true };
  function setBoard(data) {
    var ins = (data && data.insights) || {}, by = {};
    function add(id, start, home, away) {
      if (id == null || !time(start) || !home || !away) return;
      var g = by[id] || (by[id] = { id: String(id), start: start, home: home, away: away, names: {} });
      return g;
    }
    (ins.games || []).forEach(function (g) { if (g && g.sport === "nba" && g.home && g.away) add(g.id, g.start_utc, g.home.abbr, g.away.abbr); });
    ((ins.picks && ins.picks.cards) || []).forEach(function (c) {
      if (!c || c.sport !== "nba" || !c.sides) return;
      var g = add(c.id, c.start_utc, c.sides.home.abbr, c.sides.away.abbr);
      if (g) ["home", "away"].forEach(function (k) { g.names[c.sides[k].abbr] = c.sides[k].name; });
    });
    board = { games: Object.keys(by).map(function (k) { return by[k]; }).sort(function (a, b) { return Date.parse(a.start) - Date.parse(b.start) || (a.id < b.id ? -1 : 1); }),
              failed: (ins.games_failed || []).indexOf("nba") >= 0 };
    bar();
  }
  function game(id) { return board.games.filter(function (g) { return g.id === id; })[0] || null; }
  function upcoming(now) { return board.games.filter(function (g) { return Date.parse(g.start) > now; }); }
  function gameFor(club, now) { return upcoming(now).filter(function (g) { return g.home === club || g.away === club; })[0] || null; }
  function clubName(g, club) { return (g && g.names[club]) || club; }

  // ---------------------------------------------------------------- what can be proved about it
  function groups(sels) {
    var by = {}, out = [];
    sels.forEach(function (s) { if (!by[s.game]) { by[s.game] = { game: s.game, start: s.start, home: s.home, away: s.away, sels: [] }; out.push(by[s.game]); } by[s.game].sels.push(s); });
    return out.sort(function (a, b) { return Date.parse(a.start) - Date.parse(b.start) || (a.game < b.game ? -1 : 1); });
  }
  // Selections, same-game groups and outer picks are three numbers. A group is one outer pick.
  function counts(sels) {
    var g = groups(sels), same = g.filter(function (x) { return x.sels.length > 1; }).length;
    return { sel: sels.length, groups: same, picks: g.length,
             type: sels.length < 2 ? "single" : g.length === 1 ? "sgp" : same ? "sgpx" : "parlay" };
  }
  // CAN ONE PLAYER DO ALL OF THIS IN ONE GAME? Exact: a three is three points, PRA is the sum of
  // its three parts, and nothing else ties the numbers together.
  function possible(ranges) {
    var at = {}, sum = [0, Infinity], bad = false;
    BASE.forEach(function (k) { at[k] = [0, Infinity]; });
    ranges.forEach(function (r) { var x = r.stat === "pra" ? sum : at[r.stat]; x[0] = Math.max(x[0], r.at[0]); x[1] = Math.min(x[1], r.at[1]); });
    at.pts[0] = Math.max(at.pts[0], 3 * at.fg3[0]);
    BASE.forEach(function (k) { if (at[k][0] > at[k][1]) bad = true; });
    if (bad || sum[0] > sum[1]) return false;
    return at.pts[0] + at.reb[0] + at.ast[0] <= sum[1] && at.pts[1] + at.reb[1] + at.ast[1] >= sum[0];
  }
  function ranges(list) { return list.map(function (s) { return { stat: s.stat, at: wins(s) }; }); }
  // `s` can still lose with every one of `others` won.
  function matters(s, others) {
    var w = wins(s);
    return possible(ranges(others).concat({ stat: s.stat, at: w[1] === Infinity ? [0, w[0] - 1] : [w[1] + 1, Infinity] }));
  }
  function own(s) { return s.name + " " + words(s).toLowerCase(); }

  // Only what follows from the rules of the game is claimed. Two selections in one game are
  // otherwise "linked", with no word on which way or how much: nobody here has measured it.
  function issues(sels) {
    var out = [], by = {}, teams = {};
    sels.forEach(function (s) {
      if (s.kind === "win") { (teams[s.game] = teams[s.game] || []).push(s); return; }
      var k = s.game + "|" + s.player; (by[k] = by[k] || []).push(s);
    });
    Object.keys(teams).forEach(function (g) {
      if (teams[g].length > 1) out.push({ stop: true, title: "Cannot win", text: M().listed(teams[g].map(function (s) { return s.name; })) + " play each other. Only one can win.", ids: teams[g].map(idOf) });
    });
    Object.keys(by).forEach(function (k) {
      var list = by[k];
      if (list.length < 2) return;
      if (!possible(ranges(list))) { out.push({ stop: true, title: "Cannot win", text: list[0].name + " cannot do all of these in one game: " + M().listed(list.map(function (s) { return words(s).toLowerCase(); })) + ".", ids: list.map(idOf) }); return; }
      var left = list.slice();
      // The easiest first, so the one named as adding nothing is the one the others cover.
      list.slice().sort(function (a, b) { return wins(a)[0] - wins(b)[0]; }).forEach(function (s) {
        var others = left.filter(function (x) { return x !== s; });
        if (!others.length || matters(s, others)) return;
        left = others;
        out.push({ stop: false, title: "Adds nothing", text: s.name + " " + words(s).toLowerCase() + " is already covered by " + M().listed(others.map(function (x) { return words(x).toLowerCase(); })) + ". DraftKings may not take both.", ids: [idOf(s)] });
      });
    });
    sels.forEach(function (s) {
      if (s.kind === "prop" && s.since) out.push({ stop: false, title: "Not known", text: s.name + " was not in " + s.club + "’s last " + (s.since === 1 ? "box score" : s.since + " box scores") + ". Check that he is playing.", ids: [] });
      if (!board.failed && board.games.length && !game(s.game)) out.push({ stop: false, title: "Not known", text: s.name + "’s game is not on the current board. Check that it is still on.", ids: [] });
    });
    return out;
  }

  // ---------------------------------------------------------------- the offer's own terms
  // Three answers: "yes" fits what was typed, "no" does not, "check" is for DraftKings to say.
  // An offer that says "3 legs" and not what a leg is has two readings. ALL ITS TERMS ARE HELD TO
  // ONE READING AT A TIME, and only then are the two put together: 4 selections in 2 outer picks
  // are "maybe" at least 3 and "maybe" at most 3, and exactly 3 either way of counting never
  // (review of PR 114, 2026-12-29). `unit` settles it when the terms do.
  var TYPE_WORDS = { single: "a single", sgp: "an SGP", sgpx: "an SGPx", parlay: "a standard parlay" };
  function worst(list) { return list.indexOf("no") >= 0 ? "no" : list.indexOf("check") >= 0 ? "check" : "yes"; }
  function agreed(list) { return list.every(function (x) { return x === list[0]; }) ? list[0] : "check"; }
  // "Each at -500 or longer", for one meaning of each. ONLY ODDS SOMEBODY READ OFF DRAFTKINGS
  // COUNT, while they are current. They come from the field for them, and from a total typed for
  // exactly that one alone or that same-game group alone, which is the same number under another
  // name: one left at -600 was boosted because its own field was blank (second review, 2026-12-29).
  // A group's odds are never worked out from what is in it. When the two sources disagree nothing
  // here says which is right, so that is an answer of its own.
  function floorAt(sels, floor, unit, book) {
    var out = { bad: [], blank: [], old: [], group: [], clash: [], ask: [] };
    function short(am) { return D(am) < D(floor) - EPS; }
    groups(sels).forEach(function (g) {
      if (unit === "picks" && g.sels.length > 1) {
        var key = keyOf(g.sels), whole = book.known(key), called = "the " + g.away + " at " + g.home + " group";
        if (whole == null) { out.group.push(called); out.ask.push(key); } else if (short(whole)) out.bad.push(called);
        return;
      }
      g.sels.forEach(function (s) {
        var typed = M().odds(s.price), ticket = book.known(idOf(s)), old = typed != null && !book.seen(s.priced || 0);
        if (old) typed = null;
        var got = [typed, ticket].filter(function (x) { return x != null; });
        if (!got.length) { (old ? out.old : out.blank).push(s.name); out.ask.push(idOf(s)); }
        else if (got.every(short)) out.bad.push(s.name);
        else if (got.length > 1 && Math.abs(D(typed) - D(ticket)) > EPS) out.clash.push(s.name + " is " + SP.bets.rules.signed(typed).replace("-", "−") + " in its own field and " + SP.bets.rules.signed(ticket).replace("-", "−") + " as a ticket alone. Look at DraftKings and correct one");
      });
    });
    out.state = out.bad.length ? "no" : out.ask.length || out.clash.length ? "check" : "yes";
    return out;
  }
  // `seen(at)`: do odds read at that time count? Fifteen minutes, unless the journal asks (see `look`).
  function fit(sels, american, t, offer, unit, quotes, now, seen) {
    var c = counts(sels), rows = [], units = unit ? [unit] : ["sel", "picks"], least = !!String(offer.raw.min || "").trim();
    function row(label, state, why) { rows.push({ label: label, state: state, why: why || "" }); return state; }
    // The ticket's own total, and any other typed for exactly some of it and still current.
    var all = keyOf(sels), book = { seen: seen || function (at) { return fresh({ at: at }, now); }, known: function (key) { var q = key === all ? null : quote({ quotes: quotes }, key); return key === all ? american : q && book.seen(q.at) ? q.american : null; } };
    function are(names) { return M().listed(names) + (names.length > 1 ? " are" : " is"); }
    var legs = units.map(function (u) { var n = u === "sel" ? c.sel : c.picks; return (!least || n >= t.min) && (t.max == null || n <= t.max) ? "yes" : "no"; });
    if (least || t.max != null) {
      var l = agreed(legs), both = c.sel + " selection" + (c.sel === 1 ? "" : "s") + ", " + c.picks + " outer pick" + (c.picks === 1 ? "" : "s");
      row(!least ? "At most " + t.max + " legs" : t.max == null ? t.min + " or more legs" : t.min === t.max ? "Exactly " + t.min + " legs" : t.min + " to " + t.max + " legs", l,
        l === "yes" ? "" : both + (l === "check" ? ". The offer does not say which it counts" : ""));
    }
    var type = offer.types.length ? row("Takes this type of ticket", offer.types.indexOf(c.type) >= 0 ? "yes" : "no", "This is " + TYPE_WORDS[c.type])
      : row("Takes this type of ticket", "check", "This is " + TYPE_WORDS[c.type] + ". You have not said which types it takes");
    var total = t.total == null ? "yes" : row("Total " + SP.bets.rules.signed(t.total) + " or longer", american == null ? "check" : D(american) >= D(t.total) - EPS ? "yes" : "no");
    var floors = units.map(function (u) { return t.floor == null ? { state: "yes", bad: [], ask: [], clash: [] } : floorAt(sels, t.floor, u, book); });
    if (t.floor != null) {
      var f = agreed(floors.map(function (x) { return x.state; })), one = floors[0], last = floors[floors.length - 1], say = [];
      if (f === "no") say.push(are(one.bad) + " shorter");
      else if (f === "check") {
        if (one.bad.length) say.push(are(one.bad) + " shorter");
        say = say.concat(one.clash);
        if (one.old.length) say.push("The odds of " + M().listed(one.old) + " are over 15 minutes old. Look again below");
        if (one.blank.length) say.push("Type the odds of " + M().listed(one.blank) + " below");
        if (last.group.length) say.push((unit ? "" : "If a group counts as one pick, it needs its own odds. ") + "DraftKings’ total for " + M().listed(last.group) + " alone is not known here");
      }
      row("Each at " + SP.bets.rules.signed(t.floor) + " or longer", f, say.join(". "));
    }
    var ways = units.map(function (u, i) { return worst([legs[i], type, total, floors[i].state]); }), whole = agreed(ways);
    if (whole === "no" && !rows.some(function (r) { return r.state === "no"; })) {
      row("All of these at once", "no", "No way of counting legs meets every term. " + units.map(function (u, i) {
        return (u === "sel" ? "Each selection a leg: " : "Each outer pick a leg: ") + (legs[i] === "no" ? "that is " + (u === "sel" ? c.sel : c.picks) : are(floors[i].bad) + " too short");
      }).join(". "));
    }
    return { rows: rows, state: whole, ask: floors[0].ask, clash: whole !== "no" && ways.some(function (w, i) { return w !== "no" && floors[i].clash.length > 0; }) };
  }

  // ---------------------------------------------------------------- the sums
  // offer-math.js's `price` lowers a stake to the offer's limit without a word, and with no legs
  // its `split` and `clash` ask about nothing but the payout. So the stake is refused HERE when
  // it is over, and whether the ticket fits is `fit`'s to say, never theirs.
  function sums(american, stake, t) { return M().price(D(american), t || { boost: 0, stake: stake }, { stake: stake }); }

  // `seen`: which other odds count, for the journal, which looks back at when the total was typed.
  function look(d, now, seen) {
    var out = { d: d, now: now, sels: d.sels, counts: counts(d.sels), issues: issues(d.sels), key: keyOf(d.sels), stop: "", errors: [] };
    out.quote = quote(d, out.key);
    out.stake = M().money(d.stake);
    var o = d.offer, t = null;
    if (o.on) {
      t = M().terms(Object.assign({}, o.raw, { stake: d.stake }));
      out.errors = t.errors.filter(function (e) { return e.indexOf("Your stake") !== 0; });
      if (!out.errors.length) {
        out.over = t.expires != null && t.expires <= now;
        if (!out.over) out.t = t;
      }
    }
    out.push = d.sels.filter(canPush);
    out.american = fresh(out.quote, now) ? out.quote.american : null;
    if (!d.sels.length) out.stop = "empty";
    else if (out.issues.some(function (x) { return x.stop; })) out.stop = "impossible";
    else if (d.sels.some(function (s) { return s.check; })) out.stop = "lines";
    else if (!out.quote || d.typed === "") out.stop = "total";
    else if (out.american == null) out.stop = "old";
    else if (!(out.stake > 0)) out.stop = "stake";
    if (out.stop) return out;
    out.plain = sums(out.american, out.stake);
    if (out.t && t.maxStake != null && out.stake > t.maxStake + EPS) out.tooMuch = t.maxStake;
    else if (out.t) {
      out.fit = fit(d.sels, out.american, t, o, o.unit, d.quotes, now, seen);
      if (out.fit.state !== "no" && !out.fit.clash) out.boosted = sums(out.american, out.stake, t);
    }
    if (!out.over) out.slip = slip(d, out);          // a payout read off a boost that has ended says nothing
    // What the slip pays IS what the ticket pays. Within rounding it can be a few cents from
    // the sum done here, and then the slip's is the one every figure is made of.
    var s = out.slip;
    if (s && s.says === "boosted") out.boosted = Object.assign({}, out.boosted, paidFor(s, out), { extra: M().share(out.stake, D(out.american), s.paid, t).extra });
    if (s && s.says === "plain") out.plain = Object.assign({}, out.plain, paidFor(s, out));
    return out;
  }
  function paidFor(s, k) { return { payout: s.paid, profit: s.paid - k.stake, boosted: s.paid / k.stake, need: k.stake / s.paid }; }
  // WHAT THE SLIP'S OWN PAYOUT SAYS ABOUT THE BOOST. It is held to the payout with the boost and
  // the payout without, each with what whole-number odds can hide (offer-math.js `share`). It
  // is the one thing here that can show a boost is on. "conflict": it pays the boosted amount and
  // the typed terms refuse the ticket. One of the two is wrong, and this page cannot say which.
  function slip(d, k) {
    if (!String(d.paid).trim()) return null;
    var paid = M().money(d.paid);
    if (!(paid > k.stake)) return { bad: true };
    function matches(t) { var s = M().share(k.stake, D(k.american), paid, t); return !s.clash && !s.short; }
    var plain = matches({ boost: 0, stake: k.stake }), boosted = !!k.t && !k.tooMuch && matches(k.t), no = !!k.fit && k.fit.state === "no", refused = no || !!k.fit && k.fit.clash;
    return { paid: paid, need: k.stake / paid, says: plain && boosted && !no ? "either" : plain ? "plain" : boosted ? (refused ? "conflict" : "boosted") : "neither" };
  }

  // THE SAME TICKET WITH ONE SELECTION FEWER. For one stake on each, the one more has to win at
  // least (payout without / payout with) of the times ALL THE OTHERS DO for the longer ticket
  // to be the better one. That is what it needs, from two payouts, and not how likely it is.
  // It holds only where every selection either wins or loses. One that can be handed back
  // (exactly 20 on "over 20") leaves a ticket at odds nobody has quoted, so no rate is given.
  function on(k) { return !!k.t && !k.tooMuch; }
  function compare(d, now) {
    var k = look(d, now), added = d.sels.filter(function (s) { return idOf(s) === d.cmp.id; })[0];
    if (k.stop || !added || d.sels.length < 2) return null;
    var less = rest(d), q = quote(d, keyOf(less)), out = { k: k, added: added, less: less, quote: q, rows: [] };
    if (!q || d.cmp.typed === "") return Object.assign(out, { stop: "total" });
    if (!fresh(q, now)) return Object.assign(out, { stop: "old" });
    // A slip that these figures do not explain: whatever was compared would not be his ticket.
    var says = k.slip ? (k.slip.bad ? "bad" : k.slip.says) : "";
    if (on(k) && (k.fit.clash || fit(less, q.american, k.t, d.offer, d.offer.unit, d.quotes, now).clash)) return Object.assign(out, { stop: "clash" });
    if (says === "bad" || says === "neither" || says === "conflict") return Object.assign(out, { stop: "slip" });
    out.says = says;
    var a = { plain: sums(q.american, k.stake) }, b = { plain: k.plain }, offer = d.offer, live = on(k);
    out.american = q.american; out.without = a; out.with = b;
    if (live) {
      a.fit = fit(less, q.american, k.t, offer, offer.unit, d.quotes, now); b.fit = k.fit;
      if (a.fit.state !== "no") a.boosted = sums(q.american, k.stake, k.t);
      if (b.fit.state !== "no") b.boosted = k.boosted;
    }
    out.push = k.push;
    if (out.push.length) return out;
    // Which of the two could carry the boost, each reading of the terms taken through BOTH. Where
    // odds are missing, one ticket passes and the other fails only if it is asked for some that
    // the other is not. A slip that shows the boost, or none, leaves only the pairs it allows.
    var pairs = {}, seen = says === "boosted" ? 1 : says === "plain" ? 0 : null;
    function pair(i, j) { if (seen == null || j === seen) pairs["" + i + j] = true; }
    function more(x, y) { return x.ask.some(function (id) { return y.ask.indexOf(id) < 0; }); }
    pair(0, 0);
    // A type the terms do not mention is taken or not for both tickets alike.
    var tx = counts(less).type, ty = k.counts.type, takes = offer.types.length ? [offer.types] : [["none"], ["none", tx], ["none", ty], ["none", tx, ty]];
    if (live) (offer.unit ? [offer.unit] : ["sel", "picks"]).forEach(function (unit) { takes.forEach(function (types) {
      var said = Object.assign({}, offer, { types: types }), x = fit(less, q.american, k.t, said, unit, d.quotes, now), y = fit(d.sels, k.american, k.t, said, unit, d.quotes, now);
      if (x.state !== "no" && y.state !== "no") pair(1, 1);
      if (x.state !== "no" && (y.state === "no" || more(y, x))) pair(1, 0);
      if (y.state !== "no" && (x.state === "no" || more(x, y))) pair(0, 1);
    }); });
    ["00", "11", "01", "10"].forEach(function (p) {
      if (!pairs[p]) return;
      var x = (p[0] === "1" ? a.boosted : a.plain).payout, y = says ? k.slip.paid : (p[1] === "1" ? b.boosted : b.plain).payout;
      out.rows.push({ boost: p, without: x, with: y, need: x / y, never: x >= y - EPS });
    });
    return out;
  }

  // When something on screen stops being true, so the page can be drawn again at that moment.
  function nextChange(d, now) {
    var at = d.sels.map(function (s) { return Date.parse(s.start); }).concat(d.quotes.map(function (q) { return q.at + QUOTE_MS(); }), d.sels.map(function (s) { return (s.priced || 0) + QUOTE_MS(); }));
    var end = d.offer.on && d.offer.raw.expires ? new Date(d.offer.raw.expires).getTime() : NaN;
    return Math.min.apply(null, at.concat(end).filter(function (x) { return x > now; }));
  }

  // ---------------------------------------------------------------- changes
  function has(id) { return load().sels.some(function (s) { return idOf(s) === id; }); }
  function add(s) {
    var clean = selection(s);
    if (!clean) return false;
    change(function (d) {
      if (d.sels.some(function (x) { return idOf(x) === idOf(clean); })) return;
      // One team a game: the other takes its place, as on the suggested parlay.
      if (clean.kind === "win") d.sels = d.sels.filter(function (x) { return !(x.kind === "win" && x.game === clean.game); });
      d.sels.push(clean); d.note = "";
    });
    return true;
  }
  // One selection in another's place, in one change. False, and nothing touched, when the old one has
  // gone or the new one is already there.
  function swap(id, s) {
    var clean = selection(s), done = false;
    if (clean) change(function (d) {
      if (d.sels.some(function (x) { return idOf(x) === idOf(clean); })) return;
      d.sels = d.sels.map(function (x) { if (idOf(x) !== id) return x; done = true; return clean; });
      if (done) d.note = "";
    });
    return done;
  }
  // HE SAYS THESE ARE ON HIS SLIP: exactly the ones the button named, which must still be every one of
  // ours on the ticket. `key` is keyOf them. Anything else confirms nothing.
  function ours(d) { return d.sels.filter(function (s) { return s.check; }); }
  function confirm(key) {
    var done = false;
    change(function (d) {
      var list = ours(d);
      if (!list.length || keyOf(list) !== key) return;
      list.forEach(function (s) { s.check = false; }); done = true;
    });
    return done;
  }
  function remove(id) { change(function (d) { d.sels = d.sels.filter(function (s) { return idOf(s) !== id; }); d.note = ""; }); }
  // CLEAR IS MEANT. Taking one off and putting it back returns its total, which is what a
  // comparison leans on; a ticket he cleared must not come back with figures in it.
  function clear() { change(function (d) { d.id = d.rest = ""; d.sels = []; d.quotes = []; d.typed = ""; d.paid = ""; d.cmp = { id: "", typed: "" }; d.note = ""; }); }
  // A line he has changed is his, and no longer our starting number.
  // `typed`: the number is for the new kind as well, and is not carried over from the old one.
  function edit(id, form, line, typed) {
    var out = id;
    change(function (d) {
      d.sels = d.sels.map(function (s) {
        if (idOf(s) !== id) return s;
        var n = form !== s.form && !typed ? reform(s, form) : Object.assign({}, s, { form: form, line: line });
        if (!goodLine(n.form, n.line)) return s;
        if (idOf(n) !== id) { n.price = ""; n.priced = 0; } n.check = s.check && !typed && n.form !== s.form || idOf(n) === id && s.check;   // over 5.5 made 6+ is still our number
        if (d.sels.some(function (x) { return x !== s && idOf(x) === idOf(n); })) return s;
        out = idOf(n);
        return n;
      });
    });
    return out;
  }
  // Each one's own odds, typed or looked at again. For that one alone.
  function price(id, typed, now) { change(function (d) { d.sels.forEach(function (s) { if (idOf(s) === id) { s.price = typed; s.priced = typed ? now : 0; } }); }, now); }
  function total(typed, now) {
    change(function (d) { d.typed = typed; put(d, keyOf(d.sels), typed, now); }, now);
  }
  function other(typed, now) {
    change(function (d) { d.cmp.typed = typed; if (d.cmp.id) put(d, keyOf(rest(d)), typed, now); }, now);
  }
  function put(d, key, typed, now) {
    var v = M().odds(typed);
    d.quotes = d.quotes.filter(function (q) { return q.key !== key; });
    if (v != null) d.quotes.push({ key: key, american: v, at: now });
  }
  function choose(id, now) { change(function (d) { d.cmp = { id: id, typed: "" }; d.cmp.typed = cmpTyped(d, now); }, now); }

  // ---------------------------------------------------------------- the button on a player's page
  // The page it sits on counts past games and names no price, so neither does this. `chosen` is
  // whether he set the threshold: until then it is the page's own starting number, near a
  // season average, and the ticket will not work anything out from it.
  var boxed = null;
  function playerBox(p, stat, line, side, chosen) {
    // The same page drawn again keeps the game it was naming. A page newly opened has named none.
    var was = boxed && boxed.p.id === p.id && document.querySelector("[data-tk-box]") ? boxed : {};
    boxed = { p: p, stat: stat, line: line, side: side, chosen: chosen, game: was.game || null, moved: was.moved || "" };
    return '<div class="tk-box" data-tk-box>' + boxHtml() + "</div>";
  }
  function madeOf(b, form, g) {
    var s = { kind: "prop", game: g.id, start: g.start, home: g.home, away: g.away, club: b.p.club, player: b.p.id, name: b.p.name, stat: b.stat, form: b.side, line: b.line, check: !b.chosen, since: b.p.since };
    return form === "atleast" ? reform(s, "atleast") : s;
  }
  function boxHtml() {
    var b = boxed, now = Date.now(), g = gameFor(b.p.club, now), old = b.game;
    // THE GAME THIS PAGE NAMED HAS GONE. His next one is another game with other odds, so it is
    // never put in its place: he has to ask for it (review of PR 114, 2026-12-29). `game` stays the
    // one that went until he does, however often the page is drawn meanwhile.
    if (old && g && g.id === old.id) b.moved = "";                      // a board that failed to load came back
    else if (old) b.moved = old.away + " at " + old.home + (Date.parse((game(old.id) || old).start) <= now ? " has started. " : " is no longer on the board. ");
    if (b.moved) return '<p class="tk-box-note is-moved" role="status">' + esc(b.moved) + (g ? "" : board.failed ? "Tonight’s games did not load." : "No other " + esc(b.p.club) + " game on the current board.") + "</p>" +
      (g ? '<div class="tk-box-acts"><button type="button" data-tk-next="' + esc(g.id) + '">Use his next game: ' + esc((g.home === b.p.club ? "vs " + g.away : "at " + g.home) + ", " + when(g.start)) + "</button></div>" : "");
    b.game = g;
    if (!g) return '<p class="tk-box-note">' + (board.failed ? "Tonight’s games did not load, so he cannot go on a ticket." : "No " + esc(b.p.club) + " game still to come on the current board.") + "</p>";
    var forms = b.side === "over" ? ["over", "atleast"] : ["under"];
    return '<div class="tk-box-acts">' + forms.map(function (f) {
      var s = madeOf(b, f, g), on = has(idOf(s));
      return '<button type="button" data-tk-add="' + f + '" aria-pressed="' + on + '">' + (on ? "✓ " : "+ ") + esc(f === "atleast" ? s.line + "+" : words(s).split(" ").slice(0, 2).join(" ")) + "</button>";
    }).join("") + '</div><p class="tk-box-note">Add to your ticket: ' + (g.home === b.p.club ? "vs " + esc(g.away) : "at " + esc(g.home)) + ", " + esc(when(g.start)) +
      (b.chosen ? "" : ". " + b.line + " is only our starting number. Set the one on your slip") + ".</p>";
  }
  function when(iso) {
    var F = SP.picks.frame, day = F.day(Date.parse(iso));
    return (day === F.day(Date.now()) ? "" : F.dayLabel(day) + " ") + F.startTime({ start_utc: iso });
  }

  // ---------------------------------------------------------------- the bar over the tabs
  // The app opens on Winners whatever its address was, so a ticket nobody can see is forgotten.
  // Nothing is drawn while there is none.
  var onIdeas = false;                       // the builder's Ideas view covers the ticket, so the bar stays
  function bar() {
    var el = document.getElementById("ticketBar"), n = SP.offerMath ? current().sels.length : 0, ask = left().length, show = (n > 0 || ask > 0) && (onIdeas || document.body.getAttribute("data-route") !== "build"), check = show ? ours(current()).length : 0;
    document.body.classList.toggle("has-ticket", show);
    if (!show) { if (el) el.remove(); return; }
    if (!el) { el = document.createElement("a"); el.id = "ticketBar"; el.href = "#/build"; document.body.insertBefore(el, document.getElementById("tabbar")); }
    var html = "<b>Your ticket</b><span>" + (ask ? "Game started. Did you place it?" : n + " selection" + (n === 1 ? "" : "s")) + (check && !ask ? " · " + check + " to check" : "") + ' <i aria-hidden="true">›</i></span>';
    if (el.innerHTML !== html) el.innerHTML = html;
  }
  function told(elsewhere) {
    bar();
    var box = document.querySelector("[data-tk-box]");
    if (box && boxed) box.innerHTML = boxHtml();
    if (elsewhere) document.dispatchEvent(new Event("ticket:change"));        // another tab changed it
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-tk-add], [data-tk-next]");
    if (!b || !boxed) return;
    if (b.hasAttribute("data-tk-next")) { boxed.moved = ""; boxed.game = game(b.getAttribute("data-tk-next")); told(); return; }
    var g = gameFor(boxed.p.club, Date.now()), form = b.getAttribute("data-tk-add"), s = g && madeOf(boxed, form, g);
    // Only for the game the button named when he tapped it. Otherwise it is drawn again, and says so.
    if (s && !boxed.moved && boxed.game && g.id === boxed.game.id) { if (has(idOf(s))) remove(idOf(s)); else add(s); }
    told();
    var again = document.querySelector('[data-tk-add="' + form + '"]');
    if (again) again.focus({ preventScroll: true });
  });
  window.addEventListener("storage", function (e) { if (e.key === null || e.key === KEY || /^sp\.(left|bets?)\./.test(e.key)) told(true); });
  // shell.js marks the page with its route, on a move between tabs as on the first draw.
  new MutationObserver(bar).observe(document.body, { attributes: true, attributeFilter: ["data-route"] });

  SP.ticket = {
    left: left, drop: drop, finished: finished, hash: hash, selection: selection, signed: signed,
    KEY: KEY, STATS: STATS, current: current, change: change, look: look, compare: compare, state: state, clear: clear, nextChange: nextChange, add: add, swap: swap, confirm: confirm, remove: remove, edit: edit, total: total, other: other, price: price, priceFresh: priceFresh, choose: choose,
    setBoard: setBoard, upcoming: upcoming, clubName: clubName, game: game, boardFailed: function () { return board.failed; }, playerBox: playerBox, told: told, onIdeas: function (v) { onIdeas = v; bar(); }, when: when, esc: esc, trouble: function () { return trouble; },
    math: { idOf: idOf, words: words, goodLine: goodLine, readLine: readLine, lineWants: lineWants, reform: reform, wins: wins, canPush: canPush, possible: possible, issues: issues, counts: counts, groups: groups, fit: fit, keyOf: keyOf, sums: sums }
  };
})();
