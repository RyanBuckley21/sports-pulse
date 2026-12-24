// The private offer journal (2026-12-24). Every offer the calculator was asked about,
// what it said before the games, and what the owner did, kept in THIS BROWSER ONLY.
// This repository and its site are public: nothing here is sent anywhere, and there is
// no code in this file that could send it. tools/wager_log.py stays what it was.
//
// SIX RULES, each because the record would otherwise flatter somebody:
//   * AN OFFER IS SAVED WHEN IT IS WORKED OUT, not when it turned out well. One with no
//     ticket that fits is saved too. What was never typed in cannot be counted, and the
//     page says so.
//   * THE FIRST TICKET NAMED FOR AN OFFER IS THE ONE THAT COUNTS, with whose prices it
//     came from. A later answer is kept beside it (`latest`) and is in no total: until
//     2026-12-24 a DraftKings-only one at noon took the place of the morning's
//     independent one, and nothing said so.
//   * NOTHING IS SAVED ONCE A GAME IN IT HAS STARTED (`lock`). One that carries a later
//     time than its own first game is dropped, on a restore as well.
//   * WHAT WAS SUGGESTED AND WHAT WAS BET ARE SETTLED APART, by separate taps. The one
//     is never filled in from the other.
//   * A BET IS IN DOLLARS ONLY WHEN ITS STAKE, ODDS AND PAYOUT WERE ALL TYPED OFF THE SLIP
//     (`confirmed`). Figures worked out here are an estimate of a bet, cannot be settled
//     and are in no total.
//   * THE SAME TICKET IS COUNTED ONCE, and tickets that share a game are one set, not
//     several pieces of evidence.
(function () {
  "use strict";
  var SP = (window.SP = window.SP || {});
  var KEY = "sp.offers.v1", FORMAT = "sports-pulse-offers", VERSION = 1, MOST = 2000;
  var STATUS = ["open", "used", "declined", "expired"], RESULT = ["won", "lost", "refunded", "other"], LEG = ["won", "lost", "void"];
  var memory = null;              // what is held when the browser will not store anything

  function iso(ms) { return new Date(ms).toISOString(); }
  function text(v, most) { return typeof v === "string" && v.length <= (most || 60) ? v : null; }
  function number(v) { return typeof v === "number" && isFinite(v) ? v : null; }
  function time(v) { return typeof v === "string" && !isNaN(Date.parse(v)) ? v : null; }
  function oneOf(v, list) { return list.indexOf(v) >= 0 ? v : null; }

  // EVERYTHING READ BACK IS REBUILT FIELD BY FIELD. A restored file is typed by nobody
  // and can hold anything; what is not listed here does not get in.
  function leg(l) {
    if (!l || typeof l !== "object") return null;
    var out = { key: text(l.key, 90), game: text(l.game, 70), sport: text(l.sport, 12), side: text(l.side, 12), opponent: text(l.opponent, 12), at_home: !!l.at_home,
                start: time(l.start), american: number(l.american), other: number(l.other), p: number(l.p) };
    return out.key && out.game && out.side && out.american != null ? out : null;
  }
  function legs(list) { return Array.isArray(list) ? list.slice(0, 20).map(leg).filter(Boolean) : []; }
  function ticket(t) {
    if (!t || typeof t !== "object") return null;
    var out = { legs: legs(t.legs), reading: text(t.reading, 12), limit: text(t.limit, 8) };
    ["dec", "stake", "base", "extra", "payout", "p", "ev", "under", "added", "evOff", "room"].forEach(function (k) { out[k] = number(t[k]); });
    return out.legs.length && out.dec && out.stake && out.payout != null ? out : null;
  }
  function terms(t) {
    var out = { sports: (Array.isArray(t && t.sports) ? t.sports : []).map(function (s) { return text(s, 12); }).filter(Boolean), day: text(t && t.day, 10) };
    ["boost", "stake", "min", "max", "floor", "total", "maxStake", "maxExtra", "maxWin", "expires"].forEach(function (k) { out[k] = number(t && t[k]); });
    return out.boost > 0 && out.stake > 0 && out.min >= 1 ? out : null;
  }
  function suggestion(s, t) {
    if (!s || typeof s !== "object" || !time(s.at) || ["ticket", "none", "old", "uncovered"].indexOf(s.kind) < 0) return null;
    var out = { at: s.at, kind: s.kind, why: text(s.why, 200), source: text(s.source, 12), allowance: number(s.allowance), best: ticket(s.best), simpler: ticket(s.simpler) };
    if (out.kind !== "ticket") { out.best = out.simpler = null; return out; }
    if (!out.best) return null;
    out.lock = iso(lockOf(out, t));
    return Date.parse(out.at) < Date.parse(out.lock) ? out : null;       // made after the fact: not kept
  }
  // The first moment the suggestion could be looking backwards: the offer's end or the
  // first game in it, whichever is sooner.
  function lockOf(s, t) {
    var at = [s.best, s.simpler].reduce(function (all, k) { return all.concat(k ? k.legs.map(function (l) { return Date.parse(l.start || ""); }) : []); }, []);
    if (at.some(isNaN)) return 0;                                       // a game with no start time cannot be shown to be ahead
    return Math.min.apply(null, at.concat(t.expires == null ? [] : [t.expires]));
  }
  function actual(a) {
    if (!a || typeof a !== "object" || !time(a.at)) return null;
    var out = { at: a.at, legs: legs(a.legs), dec: number(a.dec), stake: number(a.stake), payout: number(a.payout), confirmed: a.confirmed === true,
                result: oneOf(a.result, RESULT), returned: number(a.returned), settled_at: time(a.settled_at) };
    if (!out.confirmed) out.result = out.returned = out.settled_at = null;       // from a file too: an estimate has no result
    return out.stake > 0 && out.dec > 1 && out.payout > out.stake ? out : null;
  }
  function entry(e) {
    var t = e && terms(e.terms);
    if (!t || !text(e.id, 40) || !/^[a-z0-9-]+$/i.test(e.id) || !time(e.saved_at)) return null;
    var out = { id: e.id, saved_at: e.saved_at, updated_at: time(e.updated_at) || e.saved_at, terms: t, status: oneOf(e.status, STATUS) || "open",
                decided_at: time(e.decided_at), suggestion: suggestion(e.suggestion, t), latest: null, results: {}, actual: actual(e.actual), log: [] };
    if (out.status === "used" && !out.actual) out.status = "open";
    var first = out.suggestion, last = first && first.kind === "ticket" ? suggestion(e.latest, t) : null;
    if (last && last.kind === "ticket" && last.at >= first.at && Date.parse(last.at) < Date.parse(first.lock)) out.latest = last;
    var r = e.results && typeof e.results === "object" ? e.results : {};
    Object.keys(r).slice(0, 40).forEach(function (k) { if (text(k, 90) && oneOf(r[k], LEG)) out.results[k] = r[k]; });
    (Array.isArray(e.log) ? e.log.slice(-60) : []).forEach(function (x) { if (x && time(x.at) && text(x.what, 200)) out.log.push({ at: x.at, what: x.what }); });
    return out;
  }
  function book(raw) {
    var out = { entries: [], removed: number(raw.removed) || 0, exported_at: time(raw.exported_at) }, seen = {};
    (Array.isArray(raw.entries) ? raw.entries : []).slice(0, MOST).forEach(function (e) {
      var c = entry(e);
      if (c && !seen[c.id]) { seen[c.id] = true; out.entries.push(c); }
    });
    return out;
  }

  // Storage can throw, be full or hold something unreadable. A journal that cannot be
  // read is put aside, never written over, and the page says it.
  var trouble = null;
  function load() {
    if (memory) return memory;
    var raw = null;
    try {
      raw = window.localStorage.getItem(KEY);
      return book(raw ? JSON.parse(raw) : {});
    } catch (err) {
      if (raw) {
        try { window.localStorage.setItem(KEY + ".unread." + Date.now(), raw); window.localStorage.removeItem(KEY); } catch (e) { /* nothing more to try */ }
        trouble = "The saved journal could not be read. It was put aside, not deleted. Restore from an exported file.";
      }
      return book({});
    }
  }
  function save(b) {
    try { window.localStorage.setItem(KEY, JSON.stringify(b)); memory = null; return true; }
    catch (err) { memory = b; trouble = "This browser would not save the journal. Export it before you leave the page."; return false; }
  }
  // Read, change, write: another tab may have written since this one last looked.
  function change(id, fn, now) {
    var b = load(), e = b.entries.filter(function (x) { return x.id === id; })[0];
    if (!e || fn(e, b) === false) return null;
    e.updated_at = iso(now || Date.now());
    save(b);
    return e;
  }
  function note(e, now, what) { e.log.push({ at: iso(now), what: what }); }
  function get(id) { return load().entries.filter(function (e) { return e.id === id; })[0] || null; }

  // "Expired" is read off the clock when nobody chose anything first.
  function status(e, now) { return e.status === "open" && e.terms.expires != null && e.terms.expires <= now ? "expired" : e.status; }
  function locked(e, now) { return status(e, now) !== "open" || !!(e.suggestion && e.suggestion.kind === "ticket" && Date.parse(e.suggestion.lock) <= now); }

  function add(t, now) {
    var b = load(), id = now.toString(36) + "-" + Math.random().toString(36).slice(2, 8), clean = terms(t);
    if (!clean) return null;
    b.entries.push({ id: id, saved_at: iso(now), updated_at: iso(now), terms: clean, status: "open", decided_at: null, suggestion: null, latest: null, results: {}, actual: null, log: [] });
    save(b);
    return id;
  }
  // Correcting a typo before anything is decided. The old suggestion was for other terms.
  function correct(id, t, now, was) {
    var clean = terms(t);
    return !!clean && !!change(id, function (e) {
      if (locked(e, now)) return false;
      if (JSON.stringify(e.terms) === JSON.stringify(clean)) return;
      note(e, now, "Terms changed. Before: " + String(was || "").slice(0, 170));
      e.terms = clean; e.suggestion = e.latest = null;
    }, now);
  }

  // WHAT THE CALCULATOR SAID. The first ticket stays as it was, whoever's prices it came
  // from. While the offer is open and none of its games has begun, the newest different
  // one is kept as `latest`, for looking back and for no total: an offer asked about ten
  // times is one piece of evidence. "Prices too old" replaces neither.
  function same(a, b) {
    function k(s) { return JSON.stringify([s.kind, s.source, [s.best, s.simpler].map(function (t) { return t && [t.legs.map(function (l) { return [l.key, l.american, l.p]; }), t.stake, t.payout]; })]); }
    return k(a) === k(b);
  }
  function freeze(id, s, now) {
    var had = get(id);
    if (!had || locked(had, now)) return false;
    var next = suggestion(Object.assign({}, s, { at: iso(now) }), had.terms);
    var first = had.suggestion;
    if (!next || (first && same(had.latest || first, next))) return false;
    if (!first || first.kind !== "ticket") return !!change(id, function (e) { e.suggestion = next; }, now);
    return next.kind === "ticket" && !!change(id, function (e) { e.latest = same(first, next) ? null : next; }, now);
  }

  function decide(id, what, bet, now) {
    return !!change(id, function (e) {
      if (what === "used") {
        if (e.actual) return false;                                      // one offer, one bet: the first is never written over
        var a = actual(Object.assign({}, bet, { at: iso(now) }));
        if (!a) return false;
        e.actual = a;
      } else if (e.actual) return false;                                 // a bet that was placed stays on record
      e.status = what; e.decided_at = iso(now);
      note(e, now, what);
    }, now);
  }
  // The accepted stake, odds and payout of a bet saved without them, typed in later. Once.
  function confirm(id, got, now) {
    return !!change(id, function (e) {
      if (!e.actual || e.actual.confirmed) return false;
      var a = actual(Object.assign({}, e.actual, { dec: got.dec, stake: got.stake, payout: got.payout, confirmed: true }));
      if (!a) return false;
      note(e, now, "bet amounts confirmed. Before, worked out here: $" + e.actual.stake + " at " + e.actual.dec.toFixed(4) + " to get back $" + e.actual.payout.toFixed(2));
      e.actual = a;
    }, now);
  }
  function reopen(id, now) { return !!change(id, function (e) { if (e.actual) return false; e.status = "open"; e.decided_at = null; note(e, now, "reopened"); }, now); }
  // What the book paid. `returned` is needed only where the amount is neither a win nor a loss.
  function settle(id, result, returned, now) {
    return !!change(id, function (e) {
      if (!e.actual || !e.actual.confirmed || (result && RESULT.indexOf(result) < 0) || (result === "other" && !(returned >= 0))) return false;
      e.actual.result = result || null;
      e.actual.returned = result === "other" ? returned : null;
      e.actual.settled_at = result ? iso(now) : null;
      note(e, now, result ? "bet " + result : "bet result cleared");
    }, now);
  }
  // A suggested leg's result, only once its game has started.
  function mark(id, key, result, now) {
    return !!change(id, function (e) {
      var l = all(e).filter(function (x) { return x.key === key; })[0];
      if (!l || !(Date.parse(l.start) <= now)) return false;
      if (e.results[key] === result || LEG.indexOf(result) < 0) delete e.results[key]; else e.results[key] = result;
      note(e, now, key + " " + (e.results[key] || "cleared"));
    }, now);
  }
  function all(e) {
    var seen = {}, out = [], s = e.suggestion;
    (s && s.kind === "ticket" ? s.best.legs.concat(s.simpler ? s.simpler.legs : []) : []).forEach(function (l) { if (!seen[l.key]) { seen[l.key] = true; out.push(l); } });
    return out;
  }
  function remove(id, now) {
    var b = load(), n = b.entries.length;
    b.entries = b.entries.filter(function (e) { return e.id !== id; });
    if (b.entries.length < n) { b.removed += 1; save(b); }                // counted, so a tidy record shows it was tidied
  }

  // PROFIT, SPLIT, in whole cents. A loss is the ticket's own: without the boost the stake
  // was gone too.
  function money(paid, result, returned) {
    var won = SP.offerMath.split(paid.stake, paid.dec, paid.payout);
    if (result === "won") return { stake: paid.stake, profit: won.profit, own: won.own, promo: won.promo };
    if (result === "lost") return { stake: paid.stake, profit: -paid.stake, own: -paid.stake, promo: 0 };
    if (result === "refunded") return { stake: paid.stake, profit: 0, own: 0, promo: 0 };
    if (result === "other") return { stake: paid.stake, profit: SP.offerMath.cents(returned - paid.stake), own: null, promo: null };
    return null;
  }
  function bet(e) { return e.actual && e.actual.confirmed ? money(e.actual, e.actual.result, e.actual.returned) : null; }
  // A GAME CALLED OFF TAKES THE TICKET OUT, WIN OR LOSE: what was left is another ticket at
  // another price. And one lost leg does not settle it alone: every leg has to be marked
  // first, as a winning ticket's must be. Until 2026-12-24 a void beside a loser counted
  // as a loss and a void beside winners was left out, which can only make tickets look
  // worse than they were. (boost_log.settle still does that: docs/backlog.md.)
  function outcome(e, t) {
    var r = t.legs.map(function (l) { return e.results[l.key]; });
    return r.indexOf("void") >= 0 ? "reduced" : r.some(function (x) { return !x; }) ? null : r.indexOf("lost") >= 0 ? "lost" : "won";
  }
  function paper(e, t) { return money(t, outcome(e, t)); }

  function total(list) {
    return list.reduce(function (s, m) {
      s.n++; s.stake += m.stake; s.profit += m.profit;
      if (m.own == null) s.unsplit++; else { s.own += m.own; s.promo += m.promo; }
      return s;
    }, { n: 0, stake: 0, profit: 0, own: 0, promo: 0, unsplit: 0 });
  }
  // How many separate sets of games a list of tickets rests on: two that share a game are one.
  function sets(tickets) {
    var root = {};
    function find(x) { while (root[x] !== x) x = root[x]; return x; }
    tickets.forEach(function (t) {
      t.legs.forEach(function (l) { if (!root[l.game]) root[l.game] = l.game; root[find(l.game)] = find(t.legs[0].game); });
    });
    return Object.keys(root).filter(function (x) { return root[x] === x; }).length;
  }
  function summary(now) {
    var b = load(), count = { open: 0, used: 0, declined: 0, expired: 0 }, none = 0, old = 0, uncovered = 0, tickets = [], seen = {}, repeats = 0, reduced = 0, unsettled = 0, due = 0;
    b.entries.slice().sort(function (x, y) { return x.saved_at < y.saved_at ? -1 : 1; }).forEach(function (e) {
      count[status(e, now)]++;
      var s = e.suggestion;
      if (!s || s.kind === "old") old++;
      else if (s.kind === "none") none++;
      else if (s.kind === "uncovered") uncovered++;
      else {
        var k = s.best.legs.map(function (l) { return l.key; }).sort().join("|");
        if (seen[k]) { repeats++; return; }                                // the first time it was named is the one counted
        seen[k] = true;
        if (outcome(e, s.best) === "reduced") reduced++;
        else if (paper(e, s.best)) tickets.push({ legs: s.best.legs, money: paper(e, s.best) });
        else {
          // Not settled is said, not dropped: results marked only where they were good
          // would otherwise look like a record.
          unsettled++;
          if (s.best.legs.some(function (l) { return !e.results[l.key] && Date.parse(l.start) <= now; })) due++;
        }
      }
    });
    var bets = b.entries.filter(bet), listed = bets.filter(function (e) { return e.actual.legs.length; });
    return { offers: b.entries.length, count: count, none: none, old: old, uncovered: uncovered, removed: b.removed, exported_at: b.exported_at,
             bets: total(bets.map(bet)), betSets: sets(listed.map(function (e) { return e.actual; })) + bets.length - listed.length,
             waiting: b.entries.filter(function (e) { return e.actual && e.actual.confirmed && !e.actual.result; }).length,
             unconfirmed: b.entries.filter(function (e) { return e.actual && !e.actual.confirmed; }).length, unsettled: unsettled, due: due,
             paper: total(tickets.map(function (t) { return t.money; })), paperSets: sets(tickets), repeats: repeats, reduced: reduced };
  }

  // Legs on bets that are placed and not settled, for the repeated-exposure warning.
  function riding(except) {
    return load().entries.filter(function (e) { return e.id !== except && e.actual && !e.actual.result; })
      .reduce(function (out, e) { return out.concat(e.actual.legs); }, []);
  }

  function exported(now) {
    var b = load();
    return JSON.stringify({ format: FORMAT, version: VERSION, exported_at: iso(now), removed: b.removed, entries: b.entries }, null, 1);
  }
  // Told apart from making the file: an iPhone's share sheet can be closed without saving.
  function kept(now) { var b = load(); b.exported_at = iso(now); save(b); }
  // A RESTORE ADDS. It never empties what is here: the copy changed last wins, offer by
  // offer, and a file that is not one of ours changes nothing.
  function restore(raw, now) {
    var data;
    try { data = JSON.parse(raw); } catch (err) { return { error: "That file is not a journal export." }; }
    if (!data || data.format !== FORMAT || !Array.isArray(data.entries)) return { error: "That file is not a journal export." };
    if (data.version !== VERSION) return { error: "That file is from another version of this page." };
    var came = book(data), b = load(), by = {}, out = { added: 0, updated: 0, same: 0, unread: data.entries.length - came.entries.length };
    b.entries.forEach(function (e, i) { by[e.id] = i; });
    came.entries.forEach(function (e) {
      if (by[e.id] == null) { b.entries.push(e); out.added++; }
      else if (Date.parse(e.updated_at) > Date.parse(b.entries[by[e.id]].updated_at)) {
        // The newer copy of the offer, with the older of the two first answers.
        var mine = b.entries[by[e.id]].suggestion, its = e.suggestion;
        if (mine && its && mine.kind === "ticket" && its.kind === "ticket" && mine.at < its.at && JSON.stringify(b.entries[by[e.id]].terms) === JSON.stringify(e.terms)) { e.latest = its; e.suggestion = mine; }
        b.entries[by[e.id]] = e; out.updated++;
      }
      else out.same++;
    });
    b.removed = Math.max(b.removed, came.removed);
    if (!save(b)) out.error = trouble;
    return out;
  }

  SP.offerJournal = {
    KEY: KEY, load: load, get: get, add: add, correct: correct, freeze: freeze, same: same, decide: decide, confirm: confirm, reopen: reopen, settle: settle, mark: mark, remove: remove,
    status: status, locked: locked, legs: all, bet: bet, outcome: outcome, paper: paper, summary: summary, riding: riding, exported: exported, kept: kept, restore: restore,
    trouble: function () { return trouble; }
  };
})();
