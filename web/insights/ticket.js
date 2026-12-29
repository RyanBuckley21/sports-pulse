// The reader's own ticket (2026-12-29): NBA player props and teams to win, the total he reads
// off his DraftKings slip, and what follows from the two. build.js draws it.
//
// IT IS APART FROM THE MONEYLINE PARLAY ON PURPOSE. parlay.js, picks.js, offers.js and the
// journal multiply independent games and record what they said. Results inside one game are
// linked, so none of that arithmetic is true here. This file reads none of their state and
// writes nothing but its own draft. It does not even ask the journal what is riding:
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
  function blank() {
    return { sels: [], quotes: [], typed: "", stake: "10", paid: "", offer: { on: false, unit: "", types: [], raw: {} }, cmp: { id: "", typed: "" }, note: "" };
  }
  function selection(s) {
    if (!s || typeof s !== "object" || !text(s.game, 40) || !time(s.start) || !text(s.club, 8)) return null;
    var out = { kind: s.kind, game: s.game, start: s.start, home: text(s.home, 8), away: text(s.away, 8), club: s.club, name: text(s.name, 80) || s.club, price: text(s.price, 8) };
    if (s.kind === "win") return out;
    if (s.kind !== "prop" || !text(s.player, 20) || !STATS[s.stat] || FORMS.indexOf(s.form) < 0 || !goodLine(s.form, s.line)) return null;
    return Object.assign(out, { player: s.player, stat: s.stat, form: s.form, line: s.line, check: s.check === true, since: s.since > 0 ? Math.floor(s.since) : 0 });
  }
  // Rebuilt field by field, like the journal: what storage holds is not trusted to be ours.
  function read(raw) {
    var d = blank(), r = JSON.parse(raw), seen = {};
    if (!r || typeof r !== "object" || !Array.isArray(r.sels)) throw new Error("not a ticket");
    r.sels.forEach(function (x) { var s = selection(x); if (s && !seen[idOf(s)]) { seen[idOf(s)] = true; d.sels.push(s); } });
    if (d.sels.length < r.sels.length) d.note = "Part of your saved ticket could not be read. Check it against your slip.";
    (Array.isArray(r.quotes) ? r.quotes : []).forEach(function (q) {
      if (q && typeof q.key === "string" && M().odds(q.american) != null && q.at > 0) d.quotes.push({ key: q.key, american: +q.american, at: +q.at });
    });
    ["typed", "stake", "paid"].forEach(function (k) { if (typeof r[k] === "string") d[k] = text(r[k], 14); });
    var o = r.offer || {};
    d.offer.on = o.on === true;
    d.offer.unit = o.unit === "sel" || o.unit === "picks" ? o.unit : "";
    d.offer.types = TYPES.filter(function (t) { return Array.isArray(o.types) && o.types.indexOf(t) >= 0; });
    TERMS.forEach(function (k) { if (o.raw && text(o.raw[k], 24)) d.offer.raw[k] = o.raw[k]; });
    if (r.cmp) d.cmp = { id: text(r.cmp.id, 120), typed: text(r.cmp.typed, 14) };
    d.note = d.note || text(r.note, 300);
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
    try { window.localStorage.setItem(KEY, JSON.stringify(d)); memory = null; trouble = ""; }
    catch (err) { memory = d; trouble = "This browser did not save your last change. It is on this page only."; }
  }
  function keyOf(sels) { return sels.map(idOf).sort().join(" & "); }
  function quote(d, key) { return d.quotes.filter(function (q) { return q.key === key; })[0] || null; }
  function fresh(q, now) { return !!q && now >= q.at - 6e4 && now - q.at < QUOTE_MS(); }
  function signed(a) { return (a > 0 ? "+" : "-") + Math.abs(a); }

  // What the selections, the total, the stake and the offer were: the payout read off the slip
  // is for all of them at once, so it goes when any one does.
  function basis(d) { return JSON.stringify([keyOf(d.sels), d.typed, d.stake, d.offer.on, d.offer.raw]); }
  function change(fn, now) {
    var d = tidy(load(), now || Date.now()), sels = keyOf(d.sels), was = basis(d);
    fn(d);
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

  // A GAME THAT HAS BEGUN TAKES ITS SELECTIONS OFF, and every total they were part of. Its
  // start is the board's when the board has the game, because tips move.
  function tidy(d, now) {
    var sels = keyOf(d.sels), was = basis(d), gone = [], games = {};
    d.sels.forEach(function (s) { var g = game(s.game); if (g) s.start = g.start; });
    d.sels = d.sels.filter(function (s) {
      if (Date.parse(s.start) > now) return true;
      gone.push(s.kind === "win" ? s.name + " to win" : s.name + " " + words(s).toLowerCase()); games[s.game] = true;
      return false;
    });
    d.quotes = d.quotes.filter(function (q) { return now - q.at < 6 * 36e5 && !Object.keys(games).some(function (g) { return q.key.indexOf("|" + g + "|") >= 0; }); });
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
  // An offer that says "3 legs" and not what a leg is fits when both ways of counting do, fails
  // when neither does, and is a question in between. `unit` settles it when the terms do.
  function counted(c, unit, test) {
    var got = (unit === "sel" ? [c.sel] : unit === "picks" ? [c.picks] : [c.sel, c.picks]).map(test);
    return got.every(Boolean) ? "yes" : got.some(Boolean) ? "check" : "no";
  }
  var TYPE_WORDS = { single: "a single", sgp: "an SGP", sgpx: "an SGPx", parlay: "a standard parlay" };
  function fit(sels, american, t, offer, unit) {
    var c = counts(sels), rows = [], both = c.sel + " selection" + (c.sel === 1 ? "" : "s") + ", " + c.picks + " outer pick" + (c.picks === 1 ? "" : "s");
    function row(label, state, why) { rows.push({ label: label, state: state, why: why || "" }); }
    var typed = String(offer.raw.min || "").trim();
    if (typed) { var a = counted(c, unit, function (n) { return n >= t.min; }); row(t.min + " or more legs", a, a === "yes" ? "" : both + (a === "check" ? ". The offer does not say which it counts" : "")); }
    if (t.max != null) { var b = counted(c, unit, function (n) { return n <= t.max; }); row("At most " + t.max + " legs", b, b === "yes" ? "" : both + (b === "check" ? ". The offer does not say which it counts" : "")); }
    if (offer.types.length) row("Takes this type of ticket", offer.types.indexOf(c.type) >= 0 ? "yes" : "no", "This is " + TYPE_WORDS[c.type]);
    else row("Takes this type of ticket", "check", "This is " + TYPE_WORDS[c.type] + ". You have not said which types it takes.");
    if (t.total != null) row("Total " + SP.bets.rules.signed(t.total) + " or longer", american == null ? "check" : D(american) >= D(t.total) - EPS ? "yes" : "no", "");
    if (t.floor != null) {
      var many = {}, bad = [], ask = [], blankOnes = [];
      groups(sels).forEach(function (g) { many[g.game] = g.sels.length > 1; });
      sels.forEach(function (s) {
        var p = M().odds(s.price);
        if (p == null) blankOnes.push(s.name);
        else if (D(p) < D(t.floor) - EPS) (many[s.game] ? ask : bad).push(s.name);
      });
      row("Each at " + SP.bets.rules.signed(t.floor) + " or longer", bad.length ? "no" : blankOnes.length || ask.length ? "check" : "yes",
        bad.length ? M().listed(bad) + " is shorter" : blankOnes.length ? "Type the odds of " + M().listed(blankOnes) + " below" : ask.length ? M().listed(ask) + " is shorter, inside a same-game group. The offer may count it another way" : "");
    }
    return { rows: rows, state: rows.some(function (r) { return r.state === "no"; }) ? "no" : rows.some(function (r) { return r.state === "check"; }) ? "check" : "yes" };
  }

  // ---------------------------------------------------------------- the sums
  // offer-math.js's `price` lowers a stake to the offer's limit without a word, and with no legs
  // its `split` and `clash` ask about nothing but the payout. So the stake is refused HERE when
  // it is over, and whether the ticket fits is `fit`'s to say, never theirs.
  function sums(american, stake, t) { return M().price(D(american), t || { boost: 0, stake: stake }, { stake: stake }); }

  function look(d, now) {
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
      out.fit = fit(d.sels, out.american, t, o, o.unit);
      if (out.fit.state !== "no") out.boosted = sums(out.american, out.stake, t);
    }
    if (!out.over) out.slip = slip(d, out);          // a payout read off a boost that has ended says nothing
    return out;
  }
  // WHAT THE SLIP'S OWN PAYOUT SAYS ABOUT THE BOOST. It is held to the payout with the boost and
  // the payout without, each with what whole-number odds can hide (offer-math.js `share`). It
  // is the one thing here that can show a boost is on.
  function slip(d, k) {
    if (!String(d.paid).trim()) return null;
    var paid = M().money(d.paid);
    if (!(paid > k.stake)) return { bad: true };
    function matches(t) { var s = M().share(k.stake, D(k.american), paid, t); return !s.clash && !s.short; }
    var plain = matches({ boost: 0, stake: k.stake }), boosted = !!k.t && !k.tooMuch && matches(k.t);
    return { paid: paid, need: k.stake / paid, says: plain && boosted ? "either" : boosted ? "boosted" : plain ? "plain" : "neither" };
  }

  // THE SAME TICKET WITH ONE SELECTION FEWER. For one stake on each, the one more has to win at
  // least (payout without / payout with) of the times ALL THE OTHERS DO for the longer ticket
  // to be the better one. That is what it needs, from two payouts, and not how likely it is.
  // It holds only where every selection either wins or loses. One that can be handed back
  // (exactly 20 on "over 20") leaves a ticket at odds nobody has quoted, so no rate is given.
  function compare(d, now) {
    var k = look(d, now), added = d.sels.filter(function (s) { return idOf(s) === d.cmp.id; })[0];
    if (k.stop || !added || d.sels.length < 2) return null;
    var less = rest(d), q = quote(d, keyOf(less)), out = { k: k, added: added, less: less, quote: q, rows: [] };
    if (!q || d.cmp.typed === "") return Object.assign(out, { stop: "total" });
    if (!fresh(q, now)) return Object.assign(out, { stop: "old" });
    var a = { plain: sums(q.american, k.stake) }, b = { plain: k.plain }, offer = d.offer, on = k.t && !k.tooMuch;
    out.american = q.american; out.without = a; out.with = b;
    if (on) {
      a.fit = fit(less, q.american, k.t, offer, offer.unit); b.fit = k.fit;
      if (a.fit.state !== "no") a.boosted = sums(q.american, k.stake, k.t);
      if (b.fit.state !== "no") b.boosted = k.boosted;
    }
    out.push = k.push;
    if (out.push.length) return out;
    // Which of the two could carry the boost, each way of counting legs taken through BOTH.
    var pairs = { "00": true };
    // A type the terms do not mention is taken or not for both tickets alike.
    var tx = counts(less).type, ty = k.counts.type, takes = offer.types.length ? [offer.types] : [["none"], ["none", tx], ["none", ty], ["none", tx, ty]];
    if (on) (offer.unit ? [offer.unit] : ["sel", "picks"]).forEach(function (unit) { takes.forEach(function (types) {
      var said = Object.assign({}, offer, { types: types }), x = fit(less, q.american, k.t, said, unit).state, y = fit(d.sels, k.american, k.t, said, unit).state;
      (x === "yes" ? [1] : x === "no" ? [0] : [0, 1]).forEach(function (i) { (y === "yes" ? [1] : y === "no" ? [0] : [0, 1]).forEach(function (j) { pairs["" + i + j] = true; }); });
    }); });
    ["00", "11", "01", "10"].forEach(function (p) {
      if (!pairs[p]) return;
      var x = (p[0] === "1" ? a.boosted : a.plain).payout, y = (p[1] === "1" ? b.boosted : b.plain).payout;
      out.rows.push({ boost: p, without: x, with: y, need: x / y, never: x >= y - EPS });
    });
    return out;
  }

  // When something on screen stops being true, so the page can be drawn again at that moment.
  function nextChange(d, now) {
    var at = d.sels.map(function (s) { return Date.parse(s.start); }).concat(d.quotes.map(function (q) { return q.at + QUOTE_MS(); }));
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
  function remove(id) { change(function (d) { d.sels = d.sels.filter(function (s) { return idOf(s) !== id; }); d.note = ""; }); }
  // A line he has changed is his, and no longer our starting number.
  function edit(id, form, line) {
    var out = id;
    change(function (d) {
      d.sels = d.sels.map(function (s) {
        if (idOf(s) !== id) return s;
        var n = form !== s.form ? reform(s, form) : Object.assign({}, s, { line: line });
        if (!goodLine(n.form, n.line)) return s;
        n.price = idOf(n) === id ? s.price : ""; n.check = s.check && n.form !== s.form || idOf(n) === id && s.check;   // over 5.5 made 6+ is still our number
        if (d.sels.some(function (x) { return x !== s && idOf(x) === idOf(n); })) return s;
        out = idOf(n);
        return n;
      });
    });
    return out;
  }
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
    boxed = { p: p, stat: stat, line: line, side: side, chosen: chosen };
    return '<div class="tk-box" data-tk-box>' + boxHtml() + "</div>";
  }
  function madeOf(b, form, g) {
    var s = { kind: "prop", game: g.id, start: g.start, home: g.home, away: g.away, club: b.p.club, player: b.p.id, name: b.p.name, stat: b.stat, form: b.side, line: b.line, check: !b.chosen, since: b.p.since };
    return form === "atleast" ? reform(s, "atleast") : s;
  }
  function boxHtml() {
    var b = boxed, g = gameFor(b.p.club, Date.now());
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
  function bar() {
    var el = document.getElementById("ticketBar"), n = SP.offerMath ? current().sels.length : 0, show = n > 0 && document.body.getAttribute("data-route") !== "build";
    document.body.classList.toggle("has-ticket", show);
    if (!show) { if (el) el.remove(); return; }
    if (!el) { el = document.createElement("a"); el.id = "ticketBar"; el.href = "#/build"; document.body.insertBefore(el, document.getElementById("tabbar")); }
    var html = "<b>Your ticket</b><span>" + n + " selection" + (n === 1 ? "" : "s") + ' <i aria-hidden="true">›</i></span>';
    if (el.innerHTML !== html) el.innerHTML = html;
  }
  function told(elsewhere) {
    bar();
    var box = document.querySelector("[data-tk-box]");
    if (box && boxed) box.innerHTML = boxHtml();
    if (elsewhere) document.dispatchEvent(new Event("ticket:change"));        // another tab changed it
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-tk-add]");
    if (!b || !boxed) return;
    var g = gameFor(boxed.p.club, Date.now()), form = b.getAttribute("data-tk-add"), s = g && madeOf(boxed, form, g);
    if (s) { if (has(idOf(s))) remove(idOf(s)); else add(s); }
    told();
    var again = document.querySelector('[data-tk-add="' + form + '"]');
    if (again) again.focus({ preventScroll: true });
  });
  window.addEventListener("storage", function (e) { if (e.key === KEY || e.key === null) told(true); });
  // shell.js marks the page with its route, on a move between tabs as on the first draw.
  new MutationObserver(bar).observe(document.body, { attributes: true, attributeFilter: ["data-route"] });

  SP.ticket = {
    KEY: KEY, STATS: STATS, current: current, change: change, look: look, compare: compare, nextChange: nextChange, add: add, remove: remove, edit: edit, total: total, other: other, choose: choose,
    setBoard: setBoard, upcoming: upcoming, clubName: clubName, game: game, boardFailed: function () { return board.failed; }, playerBox: playerBox, told: told, when: when, esc: esc, trouble: function () { return trouble; },
    math: { idOf: idOf, words: words, reform: reform, wins: wins, canPush: canPush, possible: possible, issues: issues, counts: counts, groups: groups, fit: fit, keyOf: keyOf, sums: sums }
  };
})();
