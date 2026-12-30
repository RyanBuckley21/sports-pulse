// Bets he says he placed from his own ticket (2026-12-29): one tap to log, one to settle, what came
// back, and what is still open. In THIS BROWSER ONLY: nothing here is sent anywhere, and nothing in this
// file could send it. It is apart from the boost calculator's journal and never opens it.
//
// EVERY STEP OF A BET HAS ITS OWN KEY, WRITTEN ONCE: sp.bet.<bet>.<hash of the text>. A browser gives two
// tabs no lock on what they store, so nothing here reads a record, changes it and writes it back. There
// is no record to lose: logging, settling, a correction, an undo and a removal are each one new key.
//   * a bet is filed under its ticket's own name (ticket.js `id`), so one ticket logged from two tabs, or
//     by a double tap, is one bet
//   * each step names every step it was made after (`after`). Two made without knowing of each other
//     are two ends, and when they say different things the bet is in no total until he picks one
//   * the name is the hash of the text, so a damaged record shows, and a restored file only adds
//   * what cannot be read is counted, never deleted, and goes in every backup as it is
//
// WHAT HE LOGGED AND WHAT CAME BACK ARE TWO THINGS. The first step keeps the ticket, its odds, the
// offer's terms and the payout expected then, and no later step touches it. Profit is what came back less
// the stake, and only for a bet he has settled. No part of it is ever called the boost's: after a void or
// a new price nobody here could say.
//
// It does not record that a selection came from Ideas. Results by Ideas level would be a grade of Ideas.
(function () {
  "use strict";
  var SP = window.SP || (window.SP = {});
  var PRE = "sp.bet.", SAVED = "sp.bets.saved", BUSY = "sp.bets.restoring", FORMAT = "sports-pulse-tickets", NAME = /^sp\.bet\.([a-z0-9]{4,24})\.([a-z0-9]{2,14})$/;
  var DO = ["placed", "fixed", "settled", "reopened", "removed", "back", "chosen"], AS = ["won", "lost", "refunded", "cashed", "repriced"];
  var AS_WORDS = { won: "Won", lost: "Lost", refunded: "Refunded", cashed: "Cashed out", repriced: "Void or repriced" };
  var host = null, hooks = null, painted = {}, ui = fresh();
  function fresh() { return { open: "", how: "", said: "", bad: "", vals: {}, asked: {}, sure: {} }; }
  function T() { return SP.ticket; }
  function X() { return SP.ticket.math; }
  function M() { return SP.offerMath; }
  function esc(s) { return SP.ticket.esc(s); }
  function iso(ms) { return new Date(ms).toISOString(); }
  function cents(x) { return Math.round(100 * x); }
  function usd(c) { return (c < 0 ? "−" : "") + "$" + (Math.abs(c) / 100).toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ","); }
  function gain(c) { return (c > 0 ? "+" : "") + usd(c); }
  function plural(n, one) { return n + " " + one + (n === 1 ? "" : "s"); }
  function am(n) { return (n < 0 ? "−" : "+") + Math.abs(n); }
  // Eastern, with its date once that is not today, and its year once that is not this one: a bet stays here.
  function when(at) {
    var F = SP.picks.frame, year = F.day(Date.parse(at)).slice(0, 4), out = F.clock(iso(Date.parse(at))).replace(/ ET$/, "");
    return year === F.day(Date.now()).slice(0, 4) ? out : out.replace(/^(\w+ \d+), /, "$1, " + year + ", ");
  }

  // ---------------------------------------------------------------- reading it back
  function whole(v, least) { return typeof v === "number" && isFinite(v) && v % 1 === 0 && v >= least; }
  function time(v) { return typeof v === "string" && !isNaN(Date.parse(v)); }
  function goodNow(n) {
    if (!n || typeof n !== "object" || !whole(n.stake, 1) || typeof n.american !== "number" || M().odds(n.american) == null || !whole(n.pays, n.stake + 1) || typeof n.gone !== "boolean") return false;
    return n.as === null ? n.back === null : AS.indexOf(n.as) >= 0 && whole(n.back, 0) && (n.as !== "lost" || n.back === 0) && (n.as !== "won" || n.back > n.stake) && (n.as !== "refunded" || n.back === n.stake);
  }
  function step(raw, bet, id) {
    var e = null;
    if (typeof raw !== "string" || T().hash(raw) !== id) return null;
    try { e = JSON.parse(raw); } catch (err) { return null; }
    if (!e || e.v !== 1 || e.bet !== bet || !time(e.at) || DO.indexOf(e.do) < 0 || !Array.isArray(e.after) || !goodNow(e.now)) return null;
    if (e.do === "placed") {
      var t = e.ticket;
      if (!t || !Array.isArray(t.sels) || !t.sels.length || !t.sels.every(T().selection) || !whole(t.pays, 1) || e.after.length) return null;
    }
    e.id = id;
    return e;
  }
  var shut = "";
  function records() {
    var out = {};
    shut = "";
    try { Object.keys(window.localStorage).forEach(function (k) { if (k.indexOf(PRE) === 0) out[k] = window.localStorage.getItem(k); }); }
    catch (err) { shut = "This browser would not open your saved bets, so none are shown."; }
    return out;
  }
  function amounts(n) { return JSON.stringify([n.stake, n.american, n.pays, n.as, n.back, n.gone]); }
  function read() {
    var all = records(), by = {}, out = { bets: [], unread: 0, count: 0 };
    Object.keys(all).forEach(function (k) {
      var n = NAME.exec(k);
      out.count++;
      if (!n) { out.unread++; return; }
      var b = by[n[1]] || (by[n[1]] = { id: n[1], steps: [], broken: [] }), e = step(all[k], n[1], n[2]);
      if (e) b.steps.push(e); else b.broken.push(n[2]);
    });
    Object.keys(by).forEach(function (id) {
      var b = made(by[id]);
      if (b) out.bets.push(b); else out.unread += by[id].steps.length + by[id].broken.length;
    });
    // One boost on two open bets. The page never offers that, but two tabs have no lock, and a removed bet can be
    // put back. Until one is corrected or removed, neither has a payout to settle by.
    var on = {};
    out.bets.forEach(function (b) { var t = b.placed.ticket; if (!b.review && !b.now.gone && t.token && withBoost(b.placed) && b.now.pays === t.pays) (on[t.token] = on[t.token] || []).push(b); });
    Object.keys(on).forEach(function (k) { on[k].forEach(function (b) { b.shared = on[k].length > 1 && b.now.as === null; }); });
    out.bets.sort(function (a, b) { return a.placed.at < b.placed.at ? 1 : a.placed.at > b.placed.at ? -1 : a.id < b.id ? 1 : -1; });
    return out;
  }
  // The first step a later one stands on. Two tabs can each have written one.
  function origin(b, e) { return e.do === "placed" ? e : b.steps.filter(function (x) { return x.do === "placed" && x.id === e.of; })[0] || null; }
  function lateAt(e) { return Date.parse(e.at) >= Math.min.apply(null, e.ticket.sels.map(function (s) { return Date.parse(s.start); })); }
  // Where a bet stands: the steps no other step came after. A step that cannot be read and that nothing
  // came after is an end too: it may have been the result.
  function made(b) {
    var known = {}, first;
    b.steps.sort(function (x, y) { return x.at < y.at ? -1 : x.at > y.at ? 1 : x.after.length - y.after.length || (x.id < y.id ? -1 : 1); });
    b.steps.forEach(function (e) { e.after.forEach(function (a) { known[a] = true; }); });
    first = b.steps.filter(function (e) { return e.do === "placed"; });
    b.ends = b.steps.filter(function (e) { return !known[e.id]; });
    b.lost = b.broken.filter(function (id) { return !known[id]; });
    if (!first.length || !b.ends.length) return null;
    // TWO VERSIONS AGREE WHEN THEIR AMOUNTS, THEIR TICKETS AND BEFORE OR AFTER TIPOFF DO. Amounts alone were
    // compared at first, so another ticket for the same money went unseen, and a version he chose was shown
    // with the other one's original (review of PR 116, 2026-12-29). The same ticket saved by two tabs in one
    // moment is one bet, logged at the first of the two times.
    var ways = {}, firm;
    b.steps.forEach(function (e) { Object.defineProperty(e, "from", { value: origin(b, e) }); });
    firm = b.ends.filter(function (e) { return e.from; });
    b.adrift = firm.length < b.ends.length;                             // its own original cannot be read, and another's is not shown for it
    if (!firm.length) firm = first;
    firm.forEach(function (e) {
      var k = amounts(e.now) + JSON.stringify(e.from.ticket) + lateAt(e.from), was = ways[k];
      if (!was || e.from.at < was.from.at) ways[k] = e;
    });
    b.ways = Object.keys(ways).map(function (k) { return ways[k]; });
    b.review = b.ways.length > 1 || b.lost.length > 0 || b.adrift;
    b.placed = b.ways[b.ways.length - 1].from;
    b.now = b.ways[b.ways.length - 1].now;
    b.apart = b.ways.some(function (e) { return e.from !== b.placed; });
    var starts = b.placed.ticket.sels.map(function (s) { return Date.parse(s.start); });
    b.starts = Math.min.apply(null, starts); b.lastStart = Math.max.apply(null, starts);
    // From the time it was logged and the tipoffs it was logged with. Neither can be changed later.
    b.late = lateAt(b.placed);
    b.sig = b.steps.map(function (e) { return e.id; }).concat(b.broken).sort().join(" ");
    return b;
  }
  function get(id) { return read().bets.filter(function (b) { return b.id === id; })[0] || null; }
  function named(id) {
    try { return !!id && Object.keys(window.localStorage).some(function (k) { return k.indexOf(PRE + id + ".") === 0; }); } catch (err) { return false; }
  }
  function withBoost(e) { return e.from.ticket.boost === "on" || e.from.ticket.boost === "unclear"; }
  // Is this ticket filed already? Asked at every look at the draft, so the names are looked at first.
  // ONLY A BET THAT CAN BE READ PUTS A TICKET AWAY. A key under its name was enough at first, and a result
  // whose bet had not been restored yet, or a damaged one, erased the draft (review of PR 116, 2026-12-29).
  function logged(id) {
    var b = named(id) ? get(id) : null;
    return b && { boosted: b.ways.some(withBoost) };
  }
  // The terms of a boost that went with a bet on file, or null. The text is searched before anything is read.
  function spent(token) {
    var found = false;
    if (!token) return null;
    try { found = Object.keys(window.localStorage).some(function (k) { return k.indexOf(PRE) === 0 && window.localStorage.getItem(k).indexOf('"' + token + '"') >= 0; }); } catch (err) { /* said on Bets */ }
    var e = found && read().bets.map(function (b) { return b.ways.filter(function (x) { return !x.now.gone && x.from.ticket.token === token && withBoost(x); })[0]; }).filter(Boolean)[0];
    return e ? { raw: (e.from.ticket.offer || {}).raw || {} } : null;
  }

  // ---------------------------------------------------------------- writing one step
  // Whole or not at all: one key, one write, and read back before anybody is told it was saved.
  function write(bet, e) {
    var raw = JSON.stringify(Object.assign({ v: 1, bet: bet }, e)), key = PRE + bet + "." + T().hash(raw);
    if (!step(raw, bet, T().hash(raw))) return false;                   // what could not be read back is not written
    try { window.localStorage.setItem(key, raw); return window.localStorage.getItem(key) === raw; } catch (err) { return false; }
  }
  var NOT_SAVED = "This browser would not save that, so nothing has changed. Its storage may be full or switched off.";
  var MOVED = "This bet was changed somewhere else. This is how it stands now, and what you did here was not used.";
  // `way`: the version he chose of two. It keeps the first step it stands on, and with it its own original.
  function act(id, sig, what, change, now, way) {
    var b = get(id);
    if (!b || b.sig !== sig) return MOVED;
    if (b.review && !way) return "This bet needs a look first. Pick the version that is right.";
    var next = Object.assign({}, (way || b).now, change);
    if (!goodNow(next)) return "Those amounts do not go together, so nothing was saved.";
    return write(id, { do: what, at: iso(now), of: way ? way.from.id : b.placed.id, after: b.steps.map(function (e) { return e.id; }).concat(b.broken), now: next }) ? "" : NOT_SAVED;
  }
  function settle(id, sig, as, back, now) {
    var b = get(id);
    if (b && as === "won" && now < b.lastStart) return "Its last game has not started, so it cannot have won yet. If you cashed out, use Another amount.";
    if (b && as === "lost" && now < b.starts) return "None of its games has started, so it cannot have lost yet.";
    if (b && as === "won" && !(back > b.now.stake)) return "A win pays back more than your stake. For anything else, use Cash out or Void or repriced.";
    return act(id, sig, "settled", { as: as, back: back }, now);
  }

  // ---------------------------------------------------------------- logging
  // `d` is the draft, or a ticket kept from before a tipoff made to look like one. The sums are
  // ticket.js's own, AS OF WHEN THE TOTAL WAS TYPED: this records a bet already made, so fifteen
  // minutes do not matter to it, and what it works out is shown nowhere but on this button.
  // THE OFFER'S SHORTEST ODDS ARE HELD TO ALL THAT WAS READ AROUND THEN: from fifteen minutes before the total
  // to now. Looking only from that minute, it missed -600 typed 90 seconds later and offered a boost the
  // calculator had just refused (review of PR 116, 2026-12-29). With the total copied off the bet afterwards
  // nobody knows when it was read, so whatever is on file counts. His slip's payout can still say otherwise.
  function options(d, typedAt) {
    var q = d.quotes.filter(function (x) { return x.key === X().keyOf(d.sels); })[0];
    if (!q) return { why: "total", list: [] };
    var k = T().look(d, q.at, function (at) { return at > 0 && (!!typedAt || at > q.at - 9e5); }), s = k.slip, one = null, list;
    if (k.stop) return { why: k.stop, list: [] };
    var plain = cents(k.plain.payout), has = d.offer.on, gone = has && !!spent(d.token), boosted = k.boosted && !gone ? cents(k.boosted.payout) : null;
    if (s && s.bad) return { why: "paid", list: [] };
    // THE BOOST IS ON ANOTHER BET, and the payout typed here has it in. Both cannot be so. That payout was taken
    // as what this ticket pays, and a win was $15.75 too much (second review of PR 116, 2026-12-29). So he says
    // which, plain first. What the slip said is on file either way. A slip that shows the plain payout agrees.
    var twice = gone && s && s.says !== "plain" && s.says !== "either";
    if (twice) list = [{ boost: "off", by: "you", pays: plain }, { boost: "on", by: "other", pays: cents(s.paid) }];
    else if (s) one = gone ? { boost: "off", by: "slip", pays: cents(s.paid) } : { boost: s.says === "boosted" ? "on" : s.says === "plain" ? (has ? "off" : "none") : "unclear", by: "slip", pays: cents(s.paid) };
    list = twice ? list : one ? [one] : boosted != null ? [{ boost: "on", by: "you", pays: boosted }, { boost: "off", by: "you", pays: plain }] : [{ boost: has ? "off" : "none", by: has ? "terms" : null, pays: plain }];
    // In whole cents a small stake at short odds pays back only itself. Such a bet was once said to be logged
    // and could not be read again (review of PR 116, 2026-12-29).
    list = list.filter(function (o) { return cents(k.stake) >= 1 && o.pays > cents(k.stake); });
    if (!list.length) return { why: "cents", list: [] };
    var twins = read().bets.filter(function (b) { return !(b.now.gone && !b.review) && b.ways.some(function (e) { return X().keyOf(e.from.ticket.sels) === X().keyOf(d.sels); }); });
    return { twins: twins, twice: twice ? cents(s.paid) : 0, bare: has && !s && boosted == null, list: list.map(function (o) {
      var t = {
        sels: d.sels.map(function (x) {
          // Room for one selection's own price, whoever read it. Today only he can.
          var out = Object.assign({}, x, { odds: M().odds(x.price) == null ? null : { american: M().odds(x.price), at: x.priced ? iso(x.priced) : null, from: "typed" } });
          ["price", "priced", "check", "since"].forEach(function (key) { delete out[key]; });
          return out;
        }),
        stake: cents(k.stake), american: q.american, typed_at: iso(typedAt || q.at), boost: o.boost, boost_by: o.by, pays: o.pays, pays_from: s && !(twice && o.boost === "off") ? "slip" : "worked out", slip: s ? cents(s.paid) : null,
        plain: cents(T().math.sums(q.american, k.stake).payout), boosted: k.boosted && !(s && s.says === "boosted") ? boosted : k.boosted && k.t ? cents(T().math.sums(q.american, k.stake, k.t).payout) : null, offer: has ? JSON.parse(JSON.stringify(d.offer)) : null, token: has && o.by !== "other" ? d.token || "" : ""
      };
      return { ticket: t, key: T().hash(JSON.stringify([d.id, t, twins.map(function (b) { return b.id; })])) };
    }) };
  }
  // "" when it is saved. Otherwise why not, and nothing is.
  function log(d, key, o, extra) {
    o = o || options(d);
    var x = o.list.filter(function (y) { return y.key === key; })[0], now = Date.now(), t;
    if (logged(d.id)) return "That ticket is already in Bets. Nothing was logged twice.";
    if (!x || !d.id) return "Your ticket changed as you tapped. Nothing was logged.";
    t = Object.assign({}, x.ticket, extra);
    var start = { stake: t.stake, american: t.american, pays: t.pays, as: null, back: null, gone: false };
    if (!goodNow(start)) return "Those amounts do not go together, so nothing was logged.";
    if (!write(d.id, { do: "placed", at: iso(now), after: [], ticket: t, now: start })) return "Not logged. This browser would not save it: its storage may be full or switched off. Your ticket is still here.";
    T().finished(d.id, t.boost === "on" || t.boost === "unclear");
    ui = fresh(); ui.open = d.id; ui.said = "Logged. If it is not right, fix or remove it below.";
    return "";
  }

  // ---------------------------------------------------------------- the ticket's own parts
  function tap(act, words, cls, arg, more) { return '<button type="button" class="' + (cls || "tk-btn") + '" data-tb="' + act + '"' + (arg == null ? "" : ' data-arg="' + esc(arg) + '"') + (more || "") + ">" + words + "</button>"; }
  function placedButtons(o, attr, id) {
    var again = o.twins.length ? " again" : "";
    return o.list.map(function (x, i) {
      var t = x.ticket, words = t.boost_by === "other" ? ", another boost" : t.boost_by === "you" ? (t.boost === "on" ? ", boost on" : ", no boost") : "";
      return '<button type="button" class="tk-b-log' + (i ? " is-other" : "") + '" ' + attr + '="log" data-arg="' + esc(x.key) + '"' + (id ? ' data-id="' + esc(id) + '"' : "") + "><b>Placed" + again + words + "</b><span>pays " + usd(t.pays) + "</span></button>";
    }).join("");
  }
  function twinNote(o) {
    if (!o.twins.length) return "";
    var b = o.twins[0];
    return '<p class="tk-note is-warn">You already logged this same ticket' + (o.twins.length > 1 ? " " + o.twins.length + " times, last" : "") + ", " + esc(when(b.placed.at)) + ", for " + usd(b.placed.ticket.stake) + ". Tap only if you placed another.</p>";
  }
  var CENTS = "In whole cents this pays back no more than the stake, so it is too small to log.";
  function halfNote(id) { return named(id) && !logged(id) ? '<p class="tk-note is-warn">Part of a saved record for this ticket cannot be read, so it may be in Bets already. If a restore was cut off, finish it first.</p>' : ""; }
  function bareNote(o) { return o.bare ? '<p class="tk-note">As you typed it, the boost does not fit this ticket or is already on a bet you logged, so this logs it without. If DraftKings pays it anyway, correct the payout after.</p>' : ""; }
  function twiceNote(o) { return o.twice ? '<p class="tk-note is-warn">You typed a payout of ' + usd(o.twice) + ", but its boost is already on a bet you logged. It can be on one bet only. Which is this?</p>" : ""; }
  function logPart(d) {
    if (!d.sels.length) return "";
    var o = options(d);
    if (o.why === "cents") return '<p class="tk-note">' + CENTS + "</p>";
    if (!o.list.length) return o.why === "total" || o.why === "stake" ? '<p class="tk-note">Placed it? Type its total and stake above, then log it here.</p>' : "";
    var t = o.list[0].ticket;
    return '<section class="tk-b-placed"><h2>Placed it on DraftKings?</h2><p>' + usd(t.stake) + " at " + am(t.american) + ", typed " + esc(when(t.typed_at)) + ".</p>" + halfNote(d.id) + twinNote(o) + twiceNote(o) + placedButtons(o, "data-tk") + bareNote(o) +
      '<p class="tk-note">' + (t.pays_from === "slip" ? "The payout is the one you typed off your slip. " : "The payout is worked out. ") + "Cash stakes only: bonus money would count as your own.</p></section>";
  }

  function legs(sels) {
    return X().groups(sels).map(function (g) {
      return '<div class="tk-b-game"><p class="tk-note">' + esc(g.away + " at " + g.home + " · " + when(g.start)) + "</p>" + g.sels.map(function (s) { return "<p><b>" + esc(s.name) + "</b> " + esc(X().words(s)) + "</p>"; }).join("") + "</div>";
    }).join("");
  }
  // A ticket kept from before its game started, as a draft for `options`. Its own things only.
  function kept(r) {
    var sure = ui.sure[r.id], d = { id: r.id, token: r.token, sels: r.sels.map(function (s) { return sure ? Object.assign({}, s, { check: false }) : s; }), quotes: (r.quotes || []).slice(), stake: r.stake, paid: r.paid || "", offer: r.offer, cmp: { id: "", typed: "" }, typed: "" };
    var late = ui.asked[r.id], a = late ? late.american : r.american, at = late ? Math.min.apply(null, r.sels.map(function (s) { return Date.parse(s.start); })) - 6e4 : r.typed_at;
    if (late) { d.stake = late.stake; d.paid = ""; }
    if (a != null) { d.typed = T().signed(a); d.quotes.push({ key: X().keyOf(d.sels), american: a, at: at }); }
    return { d: d, o: options(d, late && late.at) };
  }
  function leftPart() {
    return T().left().map(function (r) {
      if (r.bad) return '<section class="tk-check"><p>A ticket whose game started could not be read. If you placed it, it is not logged.</p>' + tap("drop", "Put it away", "tk-btn", r.id) + "</section>";
      var k = kept(r), o = k.o, ours = k.d.sels.filter(function (s) { return s.check; }), names = X().groups(r.sels).filter(function (g) { return Date.parse(g.start) <= r.at; }).map(function (g) { return g.away + " at " + g.home; });
      var out = '<section class="tk-check tk-b-left" data-left="' + esc(r.id) + '"><p><b>' + esc(names.join(" and ")) + (names.length > 1 ? " have" : " has") + " started.</b> This was your ticket. Did you place it?</p>" + legs(r.sels) + halfNote(r.id);
      if (ours.length) out += '<p class="tk-note">We chose ' + (ours.length === 1 ? "this number" : "these numbers") + ": " + esc(ours.map(function (s) { return s.name + " " + X().words(s).toLowerCase(); }).join(", ")) + ". If one was different on your slip, do not log this.</p>" + tap("sure", ours.length === 1 ? "It was on my slip" : "They were on my slip", "tk-btn is-sure", r.id);
      else if (o.list.length) out += '<p class="tk-note">' + usd(o.list[0].ticket.stake) + " at " + am(o.list[0].ticket.american) + ", typed " + esc(when(o.list[0].ticket.typed_at)) + ".</p>" + twinNote(o) + twiceNote(o) + placedButtons(o, "data-tb", r.id) + bareNote(o);
      else out += '<p class="tk-note">' + (o.why === "cents" ? CENTS : o.why === "paid" ? "The payout you typed is not more than the stake." : "Its total or stake was never typed.") + " If you placed it, copy them off the bet.</p>" + oddsBox("left:" + r.id + ":american", "Total before any boost") + moneyBox("left:" + r.id + ":stake", "Stake", r.stake) + tap("ask", "Show what it pays", "tk-btn", r.id);
      return out + tap("drop", "I did not place it", "tk-link", r.id) + (ui.bad && ui.at === r.id ? '<p class="tk-note is-warn" role="alert">' + esc(ui.bad) + "</p>" : "") + "</section>";
    }).join("");
  }

  // ---------------------------------------------------------------- what is open
  // A TICKET'S STAKE COUNTS ONCE for a player and once for a game, however many of its selections are his or
  // there. One stake can stand under several names, so these are never added up. A bet that needs a look is in
  // none of them, as it is in no total: its stake, or even who it is on, is what is not settled.
  function exposure(bets) {
    var games = {}, players = {};
    bets.forEach(function (b) {
      var seen = {}, stake = b.now.stake;
      if (b.review || b.now.gone || b.now.as !== null) return;
      function put(map, id, name) {
        var k = (map === games ? "g" : "p") + id, x = map[id] || (map[id] = { id: id, name: name, n: 0, stake: 0 });
        if (seen[k]) return;
        seen[k] = true; x.n++; x.stake += stake;
      }
      b.placed.ticket.sels.forEach(function (s) { put(games, s.game, s.away + " at " + s.home); if (s.kind === "prop") put(players, s.player, s.name); });
    });
    return { games: games, players: players };
  }
  function row(x) { return "<li><span>" + esc(x.name) + "</span><b>" + plural(x.n, "bet") + ", " + usd(x.stake) + "</b></li>"; }
  function ridingPart(sels) {
    if (!sels.length) return "";
    var bets = read().bets, e = exposure(bets), on = {}, out = "", ask = bets.filter(function (b) { return b.review; }).length;
    ask = ask ? '<p class="tk-note is-warn">' + plural(ask, "bet") + (ask === 1 ? " needs" : " need") + " a look in Bets and " + (ask === 1 ? "is" : "are") + " not counted here.</p>" : "";
    sels.forEach(function (s) { if (s.kind === "prop" && e.players[s.player]) on["p" + s.player] = row(e.players[s.player]); });
    sels.forEach(function (s) { if (e.games[s.game]) on["g" + s.game] = row(e.games[s.game]); });
    out = Object.keys(on).map(function (k) { return on[k]; }).join("");
    return !out ? ask : '<section class="tk-b-riding"><b>Already on your open bets</b><ul>' + out + "</ul>" + ask + '<p class="tk-note">Only bets logged here. The same stake can be in more than one line.</p></section>';
  }

  function sum(list) {
    return list.reduce(function (s, b) { s.n++; s.stake += b.now.stake; s.back += b.now.back; s.profit = s.back - s.stake; return s; }, { n: 0, stake: 0, back: 0, profit: 0 });
  }
  function totals(all, now) {
    var there = all.bets.filter(function (b) { return !b.review && !b.now.gone; }), done = there.filter(function (b) { return b.now.as !== null; }), open = there.filter(function (b) { return b.now.as === null; });
    return { done: sum(done), early: sum(done.filter(function (b) { return !b.late; })), late: sum(done.filter(function (b) { return b.late; })),
             open: { n: open.length, stake: open.reduce(function (s, b) { return s + b.now.stake; }, 0), started: open.filter(function (b) { return b.starts <= now; }).length },
             shared: open.filter(function (b) { return b.shared; }).length, review: all.bets.filter(function (b) { return b.review; }).length, removed: all.bets.filter(function (b) { return !b.review && b.now.gone; }).length, unread: all.unread };
  }
  function openCount() { var n = read().bets.filter(function (b) { return b.review || !b.now.gone && b.now.as === null; }).length; return n ? " " + n : ""; }

  // ---------------------------------------------------------------- the Bets view
  function kind(sels) { return { single: "Single", sgp: "SGP", sgpx: "SGPx", parlay: "Parlay" }[X().counts(sels).type]; }
  function item(b, now) {
    var t = b.placed.ticket, n = b.now, right = b.review ? "Needs a look" : n.as === null ? usd(n.stake) + " to get " + usd(n.pays) : gain(n.back - n.stake);
    var state = b.review ? "Two versions, or a step that cannot be read" : n.as !== null ? AS_WORDS[n.as] + ", " + usd(n.back) + " back on " + usd(n.stake) : b.starts <= now ? "Started" : when(iso(b.starts));
    return '<li><button type="button" class="tk-b-bet" data-tb="open" data-arg="' + esc(b.id) + '"><span><b>' + kind(t.sels) + (t.sels.length > 1 ? ", " + t.sels.length + " selections" : "") + "</b><small>" + esc(t.sels.map(function (s) { return s.name + " " + X().words(s).replace(/^[A-Z]/, function (c) { return c.toLowerCase(); }); }).join(" · ")) + "</small><small>" + esc(state) + (b.late ? " · logged after tipoff" : "") + "</small></span><b" + (b.review ? ' class="is-warn"' : "") + ">" + right + "</b></button></li>";
  }
  function section(title, list, now, note) { return list.length ? "<h3>" + title + "</h3>" + (note || "") + '<ul class="tk-b-list">' + list.map(function (b) { return item(b, now); }).join("") + "</ul>" : ""; }
  function line(label, value) { return '<tr><th scope="row">' + label + "</th><td>" + value + "</td></tr>"; }
  function listHtml(all, now) {
    var t = totals(all, now), there = all.bets.filter(function (b) { return !b.review && !b.now.gone; }), e = exposure(all.bets), out = "";
    function names(map) { return Object.keys(map).map(function (k) { return map[k]; }).sort(function (a, b) { return b.stake - a.stake || (a.name < b.name ? -1 : 1); }).map(row).join(""); }
    if (!all.bets.length && !all.unread) out += '<div class="tk-empty"><h2>No bets logged</h2><p>Build a ticket, type its DraftKings total, and tap Placed.</p></div>';
    if (all.bets.length) {
      out += '<section class="tk-b-sum"><p><span>' + plural(t.done.n, "settled bet") + "</span><b>" + (t.done.n ? gain(t.done.profit) : "$0.00") + "</b></p>" + (t.done.n ? "<small>Staked " + usd(t.done.stake) + ", got back " + usd(t.done.back) + "</small>" : "");
      if (t.late.n) out += "<ul>" + [["Logged before tipoff", t.early], ["Logged after tipoff", t.late]].map(function (x) { return "<li><span>" + x[0] + ", " + x[1].n + "</span><b>" + (x[1].n ? gain(x[1].profit) : "none") + "</b></li>"; }).join("") + '</ul><small>A bet logged late was logged when its result may have been known.</small>';
      out += "<p><span>" + plural(t.open.n, "open bet") + "</span><b>" + usd(t.open.stake) + " staked</b></p></section>";
    }
    if (t.review) out += '<p class="tk-note is-warn">' + plural(t.review, "bet") + (t.review === 1 ? " needs" : " need") + " a look and " + (t.review === 1 ? "is" : "are") + " in no total above.</p>";
    if (t.open.started) out += '<p class="tk-note is-warn">' + plural(t.open.started, "open bet") + (t.open.started === 1 ? " has" : " have") + " started and " + (t.open.started === 1 ? "is" : "are") + " not settled.</p>";
    if (t.shared) out += '<p class="tk-note is-warn">' + plural(t.shared, "open bet") + (t.shared === 1 ? " has the same boost as another bet" : " have the same boost") + ". It can be on one only. Open " + (t.shared === 1 ? "it" : "them") + " to put that right.</p>";
    if (t.unread) out += '<p class="tk-note is-warn">' + plural(t.unread, "saved record") + " could not be read. " + (t.unread === 1 ? "It is" : "They are") + " kept as " + (t.unread === 1 ? "it is, goes" : "they are, go") + " in every backup, and " + (t.unread === 1 ? "is" : "are") + " in no total.</p>";
    out += section("Needs a look", all.bets.filter(function (b) { return b.review; }), now) + section("Open", there.filter(function (b) { return b.now.as === null; }), now) + section("Settled", there.filter(function (b) { return b.now.as !== null; }), now);
    if (Object.keys(e.games).length) out += '<details class="tk-more" data-tb-more="where"' + (ui.where ? " open" : "") + '><summary>Open bets by game and player</summary><ul class="tk-b-where">' + names(e.games) + '</ul><ul class="tk-b-where">' + names(e.players) + '</ul><p class="tk-note">Each ticket’s stake counts once in a line. The lines overlap, so do not add them up.</p></details>';
    if (t.removed) out += '<details class="tk-more" data-tb-more="gone"' + (ui.gone ? " open" : "") + "><summary>" + t.removed + ' removed</summary><ul class="tk-b-list">' + all.bets.filter(function (b) { return !b.review && b.now.gone; }).map(function (b) { return item(b, now); }).join("") + "</ul></details>";
    return out + backupHtml(all) + '<p class="tk-note">Only bets you log here. Nothing is sent anywhere. The boost calculator keeps its own journal, and these totals leave it out.</p>';
  }

  // Fields keep what is typed apart from the drawing (`ui.vals`), so a repaint never empties one.
  function oddsBox(name, label) { return '<div class="tk-ask"><label><b>' + label + '</b></label><span class="tk-odds"><button type="button" data-tb="sign" aria-label="Plus or minus">+</button><input type="text" inputmode="numeric" autocomplete="off" data-tb-in="' + esc(name) + '" data-signed aria-label="' + esc(label) + '"></span></div>'; }
  function moneyBox(name, label, value) { if (ui.vals[name] == null && value != null) ui.vals[name] = value; return '<div class="tk-ask"><label><b>' + label + '</b></label><span class="tk-odds"><i>$</i><input type="text" inputmode="decimal" autocomplete="off" data-tb-in="' + esc(name) + '" aria-label="' + esc(label) + '"></span></div>'; }
  function boostWords(t) {
    var pct = t.offer && t.offer.raw && t.offer.raw.boost ? String(t.offer.raw.boost).replace(/[^\d.]/g, "") + "% " : "";
    return t.boost === "none" ? "None" : pct + ({ on: "on", off: "off", unclear: "not clear" }[t.boost] || "not clear") + (t.boost_by === "slip" ? ", by your slip’s payout" : t.boost_by === "you" ? ", you said" : t.boost_by === "other" ? ", another one, you said" : "");
  }
  function wayWords(e) { var n = e.now; return (n.gone ? "Removed" : n.as === null ? "Open" : AS_WORDS[n.as] + ", " + usd(n.back) + " back") + ". " + usd(n.stake) + " at " + am(n.american) + ", expected " + usd(n.pays) + "."; }
  var DID = { placed: "Logged", fixed: "Corrected", settled: "Settled", reopened: "Settlement undone", removed: "Removed", back: "Put back", chosen: "Chosen from two versions" };
  function asLogged(e) {
    var t = e.ticket;
    return '<table class="tk-b-as">' + line("Logged", esc(when(e.at)) + (lateAt(e) ? ", after tipoff" : ", before tipoff")) + line("Stake", usd(t.stake)) + line("DraftKings total", am(t.american) + "<small>typed " + esc(when(t.typed_at)) + "</small>") + line("Boost", esc(boostWords(t))) +
      line("Expected payout", usd(t.pays) + "<small>" + (t.pays_from === "slip" ? "off your slip" : "worked out") + "</small>") + "</table>";
  }
  function betHtml(b, now) {
    var t = b.placed.ticket, n = b.now, has = ' data-sig="' + esc(b.sig) + '" data-id="' + esc(b.id) + '"', out = tap("home", "‹ Bets", "tk-link");
    function a(act, words, cls, arg) { return tap(act, words, cls, arg, has); }
    out += b.apart ? "<h2>" + b.ways.length + " versions of one bet</h2>" : "<h2>" + usd(n.stake) + " at " + am(n.american) + "</h2>" + legs(t.sels);
    if (b.review) {
      out += '<section class="tk-check"><p><b>Needs a look.</b> ' + (b.ways.length > 1 ? "This bet has " + b.ways.length + " versions that do not agree, saved in two places." : b.adrift ? "What was first logged for the latest step could not be read." : "A later step of this bet could not be read.") + " It is in no total until you pick what is right. Nothing is deleted.</p>" +
        b.ways.map(function (e) { return '<div class="tk-b-way">' + (b.apart ? legs(e.from.ticket.sels) : "") + "<p>" + esc(wayWords(e)) + ' <small class="tk-note">Saved ' + esc(when(e.at)) + "</small></p>" + (b.apart ? asLogged(e.from) : "") + a("choose", "Use this one", "tk-btn", e.id) + "</div>"; }).join("") + "</section>";
    } else if (n.gone) out += '<p class="tk-note">Removed, so it is in no total. Its history is kept.</p>' + a("putback", "Put it back");
    else if (n.as !== null) {
      out += '<section class="tk-b-sum"><p><span>' + AS_WORDS[n.as] + "</span><b>" + gain(n.back - n.stake) + "</b></p><small>" + usd(n.back) + " came back on " + usd(n.stake) + ". Expected if it won: " + usd(n.pays) + ".</small></section>" + a("undo", "Undo this result");
    } else if (ui.how === "other") {
      out += "<h3>What came back?</h3><p>The whole amount DraftKings paid, your stake included.</p>" + moneyBox("back", "Came back") + '<div class="tk-row">' + a("other", "It won", "tk-btn", "won") + a("other", "Cash out", "tk-btn", "cashed") + a("other", "Void or repriced", "tk-btn", "repriced") + "</div>" + a("how", "Cancel", "tk-link", "");
    } else if (ui.how === "fix") {
      out += "<h3>Correct the amounts</h3><p>As accepted by DraftKings. What you logged first stays on file.</p>" + moneyBox("fix.stake", "Stake", (n.stake / 100).toFixed(2)) + oddsBox("fix.american", "Total before any boost") + moneyBox("fix.pays", "Pays back if it wins", (n.pays / 100).toFixed(2)) + '<div class="tk-row">' + a("fix", "Save", "tk-btn is-main") + a("how", "Cancel", "tk-btn", "") + "</div>";
    } else {
      out += "<h3>What did DraftKings pay?</h3>" + [["won", "Won", usd(n.pays)], ["lost", "Lost", "$0.00"], ["refunded", "Refunded", usd(n.stake)]].slice(b.shared ? 1 : 0).map(function (x) { return a("settle", "<b>" + x[1] + "</b><span>" + x[2] + "</span>", "tk-b-log is-other", x[0]); }).join("") + a("how", "<b>Another amount</b><span>cash out, void</span>", "tk-b-log is-other", "other") +
        (b.shared ? '<p class="tk-note is-warn">The same boost is on another of your open or settled bets, and it can be on one only. Correct the amounts of the one without it, or type what came back.</p>' : '<p class="tk-note">Won uses ' + usd(n.pays) + ", which is " + (n.pays === t.pays ? (t.pays_from === "slip" ? "the payout you typed off your slip" : "worked out, not read off DraftKings") : "your corrected amount") + ". If DraftKings paid anything else, use Another amount.</p>");
    }
    if (ui.bad) out += '<p class="tk-note is-warn" role="alert">' + esc(ui.bad) + "</p>";
    if (!b.apart) out += "<h3>As you logged it</h3>" + asLogged(b.placed);
    if (!b.review && !n.gone) out += '<div class="tk-row">' + (n.as === null && !ui.how ? a("how", "Correct the amounts", "tk-link", "fix") : "") + a("remove", "Remove this bet", "tk-link") + "</div>";
    return out + '<details class="tk-more" data-tb-more="steps"' + (ui.steps ? " open" : "") + '><summary>History</summary><ol class="tk-b-steps">' + b.steps.map(function (e) { return "<li>" + esc(when(e.at)) + ": " + DID[e.do] + ". " + esc(wayWords(e)) + "</li>"; }).join("") + (b.broken.length ? "<li>" + plural(b.broken.length, "step") + " could not be read.</li>" : "") + "</ol></details>";
  }

  // ---------------------------------------------------------------- a copy to keep
  // Safari can clear what a site has stored, so a copy off the phone is part of this and not an extra.
  function savedInfo() { try { var x = JSON.parse(window.localStorage.getItem(SAVED)); return x && time(x.at) && whole(x.n, 0) ? x : null; } catch (err) { return null; } }
  function busy() { try { return !!window.localStorage.getItem(BUSY); } catch (err) { return false; } }
  function backupHtml(all) {
    var s = savedInfo(), fresh = all.count - (s ? s.n : 0);
    return '<section class="tk-b-back"><h3>Backup</h3>' + (busy() ? '<p class="tk-note is-warn">A restore did not finish, so bets may be missing or out of date. Restore the same file again.</p>' : "") + "<p>" + (!all.count ? "Nothing to back up yet." : !s ? "<b>Never backed up.</b> Safari can erase this after about a week without a visit." : fresh > 0 ? plural(fresh, "change") + " since the last backup, " + esc(when(s.at)) + "." : "Backed up " + esc(when(s.at)) + ".") + '</p><div class="tk-row">' +
      '<button type="button" class="tk-btn" data-tb="backup"' + (all.count ? "" : " disabled") + '>Back up</button><label class="tk-btn tk-b-file">Restore<input type="file" accept="application/json,.json" data-tb-file></label></div><p class="tk-note">Bets here only. The boost calculator’s journal has its own export.</p></section>';
  }
  function file(now) {
    var all = records(), keys = Object.keys(all).sort();
    return shut || !keys.length ? null : { n: keys.length, body: JSON.stringify({ format: FORMAT, version: 1, exported_at: iso(now), records: keys.map(function (k) { return [k, all[k]]; }) }, null, 1) };
  }
  function backedUp(n, now) { try { window.localStorage.setItem(SAVED, JSON.stringify({ at: iso(now), n: n })); } catch (err) { /* the count stays high, which is the safe way to be wrong */ } }
  // A RESTORE ONLY ADDS KEYS, so a file read twice, an older one and a newer one need no rules of their own:
  // steps that are here stay, and those that are not come in. What disagrees shows as two versions.
  function restore(raw, now) {
    var data = null, here = records(), out = { added: 0, same: 0, mended: 0, kept: 0, odd: 0, unread: 0 }, todo = [], seen = {};
    if (shut) return { error: "Nothing was restored. " + shut };
    try { data = JSON.parse(raw); } catch (err) { /* below */ }
    if (data && data.format === "sports-pulse-offers") return { error: "That is the boost calculator’s journal. Restore it there. Nothing was changed." };
    if (!data || data.format !== FORMAT || !Array.isArray(data.records)) return { error: "That file is not a backup of these bets. Nothing was changed." };
    if (data.version !== 1) return { error: "That backup is from another version of this page. Nothing was changed." };
    data.records.forEach(function (x) {
      var k = Array.isArray(x) && x[0], v = Array.isArray(x) && x[1], n = typeof k === "string" && k.indexOf(PRE) === 0 && k.length < 60;
      if (!n || typeof v !== "string" || seen[k]) { out.odd++; return; }
      seen[k] = true;
      var id = NAME.exec(k), good = !!id && T().hash(v) === id[2], step1 = good && step(v, id[1], id[2]);
      if (here[k] === v) { out.same++; return; }
      if (here[k] != null && !good) { out.kept++; return; }              // the damaged copy is the file's
      if (!step1) out.unread++;
      todo.push({ k: k, v: v, mend: here[k] != null, deep: step1 ? step1.after.length : 0 });
    });
    if (!todo.length) return out;
    // The latest steps first and the bet itself last. Cut off half way, a bet is one that cannot be read
    // yet, and never one that looks open when the file has its result.
    todo.sort(function (a, b) { return b.deep - a.deep; });
    try {
      window.localStorage.setItem(BUSY, iso(now));
      todo.forEach(function (x) { window.localStorage.setItem(x.k, x.v); if (window.localStorage.getItem(x.k) !== x.v) throw new Error("not kept"); if (x.mend) out.mended++; else out.added++; });
      window.localStorage.removeItem(BUSY);
    } catch (err) { out.short = todo.length - out.added - out.mended; }
    var s = savedInfo();
    if (!out.short) backedUp((s ? s.n : out.same) + out.added, s ? Date.parse(s.at) : now);
    return out;
  }
  function restored(r) {
    if (r.error) return r.error;
    var out = [];
    if (r.short) out.push("The restore stopped: this browser would not save " + plural(r.short, "record") + ". Make room, then restore the same file again");
    if (r.added) out.push(plural(r.added, "record") + " added");
    if (r.mended) out.push(plural(r.mended, "damaged record") + " put right");
    if (!r.added && !r.mended && !r.short) out.push("Nothing new in that file");
    if (r.unread) out.push(plural(r.unread, "record") + " in it cannot be read, and " + (r.unread === 1 ? "was" : "were") + " kept as " + (r.unread === 1 ? "it is" : "they are"));
    if (r.kept) out.push(plural(r.kept, "damaged record") + " in it " + (r.kept === 1 ? "was" : "were") + " not used, because yours differs");
    if (r.odd) out.push(plural(r.odd, "entry").replace("entrys", "entries") + " in it " + (r.odd === 1 ? "is" : "are") + " not a bet and " + (r.odd === 1 ? "was" : "were") + " left out");
    return out.join(". ") + ".";
  }
  function send(now) {
    var f = file(now), name = "sports-pulse-bets-" + SP.picks.frame.day(now) + ".json", it = null;
    if (!f) { ui.said = shut || "Nothing to back up yet."; return; }
    try { it = new File([f.body], name, { type: "application/json" }); } catch (err) { /* an old browser */ }
    if (it && navigator.canShare && navigator.canShare({ files: [it] })) {                // the iPhone's Save to Files
      navigator.share({ files: [it] }).then(function () { backedUp(f.n, now); ui.said = "Backed up as " + name + ". Keep it somewhere private."; }, function () { ui.said = "Not backed up: the share sheet was closed."; }).then(function () { hooks.redraw(); });
      return;
    }
    var a = document.createElement("a"), url = URL.createObjectURL(new Blob([f.body], { type: "application/json" }));
    a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 10000);
    backedUp(f.n, now);
    ui.said = "Saved as " + name + ". Keep it somewhere private.";
  }

  // ---------------------------------------------------------------- drawing and taps
  function shown() { return !!(host && host.isConnected); }
  function fill() {
    [].forEach.call(document.querySelectorAll(".tk [data-tb-in]"), function (f) {
      var v = ui.vals[f.getAttribute("data-tb-in")] || "";
      if (f.hasAttribute("data-signed")) { f.parentNode.querySelector("button").textContent = /^-/.test(v) ? "−" : "+"; v = v.replace(/^[-+]/, ""); }
      if (f !== document.activeElement && f.value !== v) f.value = v;
    });
  }
  function draw() {
    if (!shown()) return;
    var now = Date.now(), all = read(), b = ui.open && all.bets.filter(function (x) { return x.id === ui.open; })[0], html;
    if (ui.open && !b) ui.open = "";
    // A FORM IS FOR THE BET AS IT STOOD WHEN IT WAS OPENED. Drawn again after another tab's change, it kept his
    // old figures under the new version's name and saved them over it (review of PR 116, 2026-12-29).
    if (ui.how && (!b || b.sig !== ui.sig)) { ui.how = ""; ui.vals = {}; ui.bad = MOVED; }
    html = (ui.said ? '<p class="tk-b-said" role="status">' + esc(ui.said) + "</p>" : "") + (shut ? '<p class="tk-note is-warn">' + esc(shut) + "</p>" : b ? betHtml(b, now) : listHtml(all, now));
    if (painted.html !== html || painted.host !== host) { painted = { html: html, host: host }; host.innerHTML = html; }
    fill();
  }
  function home() { ui = Object.assign(fresh(), { asked: ui.asked, sure: ui.sure }); }
  function typed(name) { return ui.vals[name] || ""; }
  var ACT = {
    open: function (id) { home(); ui.open = id; },
    home: home,
    how: function (h) { var b = get(ui.open); ui.how = h; ui.vals = {}; ui.sig = b ? b.sig : ""; if (h === "fix") ui.vals["fix.american"] = b ? T().signed(b.now.american) : ""; },
    sign: function (a, b) { var f = b.parentNode.querySelector("input"); b.textContent = b.textContent === "+" ? "−" : "+"; keep(f); },
    settle: function (as, b) {
      var x = get(b.getAttribute("data-id")), n = x && x.now;
      did(n && x.shared && as === "won" ? "The same boost is on another bet, so there is no payout to use. Type what came back." : n ? settle(x.id, b.getAttribute("data-sig"), as, as === "won" ? n.pays : as === "lost" ? 0 : n.stake, Date.now()) : "That bet is not here any more.", "Settled.");
    },
    other: function (as, b) {
      var v = M().money(typed("back"));
      did(v == null ? "Type what came back, in dollars. It can be 0." : settle(b.getAttribute("data-id"), ui.sig, as, cents(v), Date.now()), "Settled.");
    },
    fix: function (x, b) {
      var stake = M().money(typed("fix.stake")), pays = M().money(typed("fix.pays")), odds = M().odds(typed("fix.american"));
      did(!(stake > 0) ? "Type the stake in dollars." : odds == null ? "Type the total as DraftKings shows it, such as +410." : !(pays > stake) ? "What it pays back has to be more than the stake. It includes the stake." :
        act(b.getAttribute("data-id"), ui.sig, "fixed", { stake: cents(stake), american: odds, pays: cents(pays) }, Date.now()), "Corrected. What you logged first is still below.");
    },
    undo: function (x, b) { did(act(b.getAttribute("data-id"), b.getAttribute("data-sig"), "reopened", { as: null, back: null }, Date.now()), "Undone. This bet is open again."); },
    remove: function (x, b) { did(act(b.getAttribute("data-id"), b.getAttribute("data-sig"), "removed", { gone: true }, Date.now()), "Removed from every total. You can put it back."); },
    putback: function (x, b) { did(act(b.getAttribute("data-id"), b.getAttribute("data-sig"), "back", { gone: false }, Date.now()), "Put back."); },
    choose: function (id, b) {
      var x = get(b.getAttribute("data-id")), way = x && x.steps.filter(function (e) { return e.id === id; })[0];
      did(way ? act(x.id, b.getAttribute("data-sig"), "chosen", {}, Date.now(), way) : "That version is not here any more.", "Done. The other version stays in this bet’s history.");
    },
    // The four answers to a ticket whose game started.
    sure: function (id) { ui.sure[id] = true; },
    ask: function (id) {
      var odds = M().odds(typed("left:" + id + ":american")), stake = M().money(typed("left:" + id + ":stake"));
      ui.at = id;
      ui.bad = odds == null ? "Type the total as DraftKings shows it, such as +410." : !(stake > 0) ? "Type the stake in dollars." : "";
      if (!ui.bad) ui.asked[id] = { american: odds, stake: String(stake), at: Date.now() };
    },
    drop: function (id) { T().drop(id); },
    log: function (key, b) {
      var id = b.getAttribute("data-id"), r = T().left(id)[0], k = r && !r.bad && kept(r), why = k ? log(k.d, key, k.o, { rescued: true }) : "That ticket has been answered already. Nothing was logged.";
      if (why) { ui.at = id; ui.bad = why; return; }
      T().drop(id); hooks.view("bets");
    },
    backup: function () { send(Date.now()); }
  };
  function did(why, done) { if (why) { ui.bad = why; return; } ui.how = ""; ui.vals = {}; ui.said = done; }
  function keep(f) {
    var v = f.value;
    if (f.hasAttribute("data-signed")) {
      var b = f.parentNode.querySelector("button");
      if (/^\s*[-−+]/.test(v)) { b.textContent = /^\s*[-−]/.test(v) ? "−" : "+"; f.value = v = v.replace(/[^\d]/g, ""); }
      v = v ? (b.textContent === "−" ? "-" : "+") + v : "";
    }
    ui.vals[f.getAttribute("data-tb-in")] = v;
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-tb]"), act = b && b.getAttribute("data-tb");
    if (!b || b.disabled || !shown() || !b.closest(".tk")) return;
    if (act === "sign") { ACT.sign("", b); return; }
    ui.bad = ui.said = ""; ui.at = "";
    ACT[act](b.getAttribute("data-arg"), b);
    hooks.redraw();
    if (/^(open|home)$/.test(act)) window.scrollTo(0, 0);
    if (!b.isConnected) { var to = host.querySelector('[role="alert"], .tk-b-said, h2'); if (to && !host.hidden) { to.tabIndex = -1; to.focus({ preventScroll: true }); } }
  });
  document.addEventListener("input", function (e) { if (shown() && e.target.hasAttribute && e.target.hasAttribute("data-tb-in")) keep(e.target); });
  document.addEventListener("change", function (e) {
    var f = e.target.hasAttribute && e.target.hasAttribute("data-tb-file") && e.target.files && e.target.files[0], input = e.target;
    if (!f || !shown()) return;
    var r = new FileReader();
    r.onload = function () { home(); ui.said = restored(restore(String(r.result), Date.now())); hooks.redraw(); };
    r.onerror = function () { ui.said = "That file could not be opened. Nothing was changed."; hooks.redraw(); };
    r.readAsText(f); input.value = "";
  });
  document.addEventListener("toggle", function (e) { var k = e.target.getAttribute && e.target.getAttribute("data-tb-more"); if (k && shown() && host.contains(e.target)) ui[k] = e.target.open; }, true);

  SP.tickets = {
    attach: function (el, h) { host = el; hooks = h; painted = {}; ui = fresh(); }, draw: draw, home: home, logged: logged, spent: spent, log: log, options: options, logPart: logPart, leftPart: leftPart, ridingPart: ridingPart, openCount: openCount,
    read: read, get: get, act: act, settle: settle, totals: totals, exposure: exposure, file: file, restore: restore
  };
})();
