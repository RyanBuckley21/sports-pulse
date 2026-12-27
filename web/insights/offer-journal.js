// The private offer journal (2026-12-24). Every offer the calculator was asked about,
// what it said before the games, and what the owner did, kept in THIS BROWSER ONLY.
// This repository and its site are public: nothing here is sent anywhere, and there is
// no code in this file that could send it. tools/wager_log.py stays what it was.
//
// SEVEN RULES, each because the record would otherwise flatter somebody:
//   * AN OFFER IS SAVED WHEN IT IS WORKED OUT, not when it turned out well. One with no
//     ticket that fits is saved too. What was never typed in cannot be counted, and the
//     page says so.
//   * THE FIRST FINISHED COMPARISON IS THE ONE THAT COUNTS, with whose prices it came
//     from, and "nothing fits" is one too. A later answer is kept beside it (`latest`) and
//     is in no total: until 2026-12-24 a DraftKings-only one at noon took the place of the
//     morning's independent one, and nothing said so.
//   * FINISHED MEANS ONE OF TWO THINGS (`by`). "page": the page's own prices made the
//     answer and nobody typed one, so every game was there at once. "done": he typed prices
//     and tapped Done entering prices. Before that tap it is a "preview" and counts for
//     nothing. Prices are typed a game at a time, and the first two games to be typed used
//     to be the answer: HOU + LAL ($4.25) or STAN + LIB ($5.73) on one and the same board.
//     An offer never marked done is counted out loud as that, not dropped: when the first
//     price was typed is kept (`began`), whether or not a ticket fitted. The prices are not.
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
  var KEY = "sp.offers.v1", FORMAT = "sports-pulse-offers", VERSION = 1;
  var STATUS = ["open", "used", "declined", "expired"], BY = ["page", "done", "preview"], RESULT = ["won", "lost", "refunded", "other"], LEG = ["won", "lost", "void"];
  var HERE = " What you enter is on this page only. Export it before you leave the page.";
  var UNSAVED = "This browser would not save the journal. Export it before you leave the page.";
  var SHUT = "This browser would not open the saved journal. It was left as it is." + HERE;
  var NO_ROOM = "The saved journal could not be read, and there was no room to put it aside. It was left as it is." + HERE;
  var CLASH = "This page and another tab both changed the same offer. The other tab’s change is the one saved, and nothing from this page has been saved since. Export this page’s copy, reload, then restore that file.";
  var memory = null;              // what is held when the browser will not store it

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
  function legs(list) { return Array.isArray(list) ? list.map(leg).filter(Boolean) : []; }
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
    var out = { at: s.at, kind: s.kind, why: text(s.why, 200), source: text(s.source, 12), by: oneOf(s.by, BY), from: number(s.from), of: number(s.of),
                allowance: number(s.allowance), best: ticket(s.best), simpler: ticket(s.simpler) };
    if (out.kind !== "ticket") { out.best = out.simpler = null; return out; }
    if (!out.best) return null;
    out.lock = iso(lockOf(out, t));
    return Date.parse(out.at) < Date.parse(out.lock) ? out : null;       // made after the fact: not kept
  }
  // A finished comparison: a ticket, or "nothing fits" after Done. The page's own "nothing
  // fits" is not one: it can rest on prices too old to use.
  function final(s) { return !!s && s.by !== "preview" && (s.kind === "ticket" || (s.kind === "none" && s.by === "done")); }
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
                decided_at: time(e.decided_at), suggestion: suggestion(e.suggestion, t), latest: null, began: time(e.began), results: {}, actual: actual(e.actual), log: [] };
    if (out.status === "used" && !out.actual) out.status = "open";
    if (out.suggestion && out.suggestion.kind === "ticket" && !final(out.suggestion)) out.suggestion = null;       // a preview is never the one that counts
    var first = out.suggestion, last = suggestion(e.latest, t);
    if (last && last.kind === "ticket" && (!final(first) || (last.at >= first.at && !(Date.parse(first.lock) <= Date.parse(last.at))))) out.latest = last;
    var r = e.results && typeof e.results === "object" ? e.results : {};
    Object.keys(r).forEach(function (k) { if (text(k, 90) && oneOf(r[k], LEG)) out.results[k] = r[k]; });
    (Array.isArray(e.log) ? e.log : []).forEach(function (x) { if (x && time(x.at) && text(x.what, 200)) out.log.push({ at: x.at, what: x.what }); });
    return out;
  }
  // NOTHING IS LEFT OUT FOR BEING ONE TOO MANY (2026-12-27, the independent review). What is
  // read here is what the next save writes back, so whatever is dropped on the way in is
  // deleted for good. Only the first 2,000 offers were read: number 2,001 was stored, said to
  // be saved, gone at the next look and deleted by the next save, and an export makes one. An
  // offer's log (60 lines), legs (20) and marks (40) were cut the same way. The only limit now
  // is the browser's storage, which refuses out loud (`save`).
  // A stored offer this version cannot read is another matter: it is in no number, the page
  // says so, and `unread` carries it as it was into the next save and any export.
  function book(raw) {
    var out = { entries: [], unread: [], removed: number(raw.removed) || 0, exported_at: time(raw.exported_at) }, seen = Object.create(null);
    (Array.isArray(raw.entries) ? raw.entries : []).forEach(function (e) {
      var c = entry(e);
      if (c && !seen[c.id]) { seen[c.id] = true; out.entries.push(c); } else out.unread.push(e);
    });
    return out;
  }
  function whole(b) { return b.entries.concat(b.unread); }

  // A BOOK KNOWS WHAT IT WAS READ FROM (`from`: the stored text, null when nothing was stored,
  // undefined when the browser would not open it), and is written only over that. A copy that
  // could not be saved grows old: another tab settled a bet as lost, and the copy, saved for an
  // offer that had nothing to do with it, put it back to won (2026-12-27, the second review).
  function stored(raw) {
    var kept = { entries: [] }, b;
    if (raw) try { kept = JSON.parse(raw); } catch (err) { kept = null; }
    if (!kept || !Array.isArray(kept.entries)) throw new Error(NO_ROOM);
    b = book(kept);
    b.from = raw;
    return b;
  }
  // THIS PAGE'S OWN CHANGES, PUT ON WHAT IS STORED NOW. An offer nobody touched here is taken
  // as it is stored. One changed here and in another tab as well is not settled by guessing:
  // it throws, nothing is written, and the page says so. Throws too where storage does.
  function upon(b) {
    var raw = window.localStorage.getItem(KEY);
    if (raw === b.from) return b;
    if (!raw) { b.from = raw; return b; }                                 // wiped, which no tab does: this copy is all there is
    function by(list) { return list.reduce(function (o, e) { o[e.id] = JSON.stringify(e); return o; }, Object.create(null)); }
    var now = stored(raw), was = by(b.from ? stored(b.from).entries : []), is = by(b.entries), there = by(now.entries), mine = Object.create(null), gone = 0;
    Object.keys(Object.assign({}, was, is)).forEach(function (id) {
      if (is[id] === was[id] || is[id] === there[id]) return;
      if (there[id] !== was[id]) throw new Error(CLASH);
      mine[id] = true;
      if (!is[id]) gone++;
    });
    now.entries = now.entries.filter(function (e) { return !mine[e.id]; }).concat(b.entries.filter(function (e) { return mine[e.id]; }));
    now.removed = Math.max(now.removed + gone, b.removed);
    now.exported_at = [now.exported_at, b.exported_at].filter(Boolean).sort().pop() || null;
    return now;
  }

  // Storage can throw, be full or hold something unreadable. A journal that cannot be
  // read is put aside, never written over, and the page says it. `stuck` says why what is on
  // this page may not be all that is stored: it would not open, could not be put aside for want
  // of room, or has another tab's change to the same offer. It is asked again at every look.
  var trouble = null, stuck = null;
  function why(err) { return err.message === CLASH || err.message === NO_ROOM ? err.message : SHUT; }
  function load() {
    var b;
    try {
      b = memory ? upon(memory) : stored(window.localStorage.getItem(KEY));
      if (memory) memory = b;
      stuck = null;
    } catch (err) {
      stuck = why(err);
      b = memory || book({});
      if (stuck === NO_ROOM) {                                           // unless there is
        try {
          window.localStorage.setItem(KEY + ".unread." + Date.now(), window.localStorage.getItem(KEY)); window.localStorage.removeItem(KEY);
          stuck = b.from = null; trouble = "The saved journal could not be read. It was put aside, not deleted. Restore from an exported file.";
        } catch (e) { /* it stays where it is, and nothing is saved over it */ }
      }
    }
    return b;
  }
  // False when it was not stored. What was there before still is, and this page goes on with `memory`.
  function save(b) {
    try { b = upon(b); stuck = null; } catch (err) { memory = b; stuck = why(err); return false; }
    try { window.localStorage.setItem(KEY, JSON.stringify({ entries: whole(b), removed: b.removed, exported_at: b.exported_at })); memory = null; return true; }
    catch (err) { memory = b; return false; }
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
    b.entries.push({ id: id, saved_at: iso(now), updated_at: iso(now), terms: clean, status: "open", decided_at: null, suggestion: null, latest: null, began: null, results: {}, actual: null, log: [] });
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

  // WHAT THE CALCULATOR SAID. The first finished comparison stays as it was, whoever's
  // prices it came from. While the offer is open and none of its games has begun, the
  // newest different ticket is kept as `latest`, for looking back and for no total: an
  // offer asked about ten times is one piece of evidence. "Prices too old" replaces neither.
  function same(a, b) {
    function k(s) { return JSON.stringify([s.kind, s.source, [s.best, s.simpler].map(function (t) { return t && [t.legs.map(function (l) { return [l.key, l.american, l.p]; }), t.stake, t.payout]; })]); }
    return k(a) === k(b);
  }
  function freeze(id, s, now) {
    var had = get(id);
    if (!had || locked(had, now)) return false;
    // THAT PRICES WERE TYPED IS KEPT APART FROM THE ANSWER THEY GAVE (2026-12-24, the owner's
    // reviewer). It was read off the preview, and with no ticket that fitted there was none to
    // read: leave the offer, come back, pass on it, and it said "no current prices were typed".
    if (s.by === "preview" && !had.began) had = change(id, function (e) { e.began = iso(now); }, now);
    var next = suggestion(Object.assign({}, s, { at: iso(now) }), had.terms);
    var first = had.suggestion, preview = !!next && next.kind === "ticket" && !final(next);
    if (!next) return false;
    if (final(first)) return next.kind === "ticket" && !same(had.latest || first, next) && !!change(id, function (e) { e.latest = same(first, next) ? null : next; }, now);
    if (preview) return !(had.latest && same(had.latest, next)) && !!change(id, function (e) { e.latest = next; }, now);
    if (first && !final(next) && first.by === next.by && same(first, next)) return false;
    return !!change(id, function (e) { e.suggestion = next; if (final(next)) e.latest = null; }, now);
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
  // was gone too. A win the offer as typed does not explain is counted and not split: the
  // boost was credited -$25 that way, from a payout left over from other odds, and +$25 on a
  // receipt at +200 for an offer that needs +300 (2026-12-24). Judged again at every read
  // from the bet and the terms as kept, so nothing is stored that a restore could lose.
  function money(paid, result, returned, t, legs) {
    var won = SP.offerMath.split(paid.stake, paid.dec, paid.payout, t, legs);
    if (result === "won") return { stake: paid.stake, profit: won.profit, own: won.own, promo: won.promo, clash: won.clash };
    if (result === "lost") return { stake: paid.stake, profit: -paid.stake, own: -paid.stake, promo: 0 };
    if (result === "refunded") return { stake: paid.stake, profit: 0, own: 0, promo: 0 };
    if (result === "other") return { stake: paid.stake, profit: SP.offerMath.cents(returned - paid.stake), own: null, promo: null };
    return null;
  }
  function bet(e) { return e.actual && e.actual.confirmed ? money(e.actual, e.actual.result, e.actual.returned, e.terms, e.actual.legs) : null; }
  // A GAME CALLED OFF TAKES THE TICKET OUT, WIN OR LOSE: what was left is another ticket at
  // another price. And one lost leg does not settle it alone: every leg has to be marked
  // first, as a winning ticket's must be. Until 2026-12-24 a void beside a loser counted
  // as a loss and a void beside winners was left out, which can only make tickets look
  // worse than they were. (boost_log.settle still does that: docs/backlog.md.)
  function outcome(e, t) {
    var r = t.legs.map(function (l) { return e.results[l.key]; });
    return r.indexOf("void") >= 0 ? "reduced" : r.some(function (x) { return !x; }) ? null : r.indexOf("lost") >= 0 ? "lost" : "won";
  }
  function paper(e, t) { return money(t, outcome(e, t), null, e.terms); }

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
    var b = load(), count = { open: 0, used: 0, declined: 0, expired: 0 }, none = 0, old = 0, uncovered = 0, unfinished = 0, tickets = [], seen = {}, repeats = 0, reduced = 0, unsettled = 0, due = 0;
    b.entries.slice().sort(function (x, y) { return x.saved_at < y.saved_at ? -1 : 1; }).forEach(function (e) {
      count[status(e, now)]++;
      var s = e.suggestion;
      if (!final(s) && e.began) unfinished++;   // prices typed, never marked done
      else if (!s || s.kind === "old") old++;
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
    return { offers: b.entries.length, count: count, none: none, old: old, uncovered: uncovered, unfinished: unfinished, removed: b.removed, unread: b.unread.length, exported_at: b.exported_at,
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

  // Null when the journal would not open and this page has nothing of its own: an empty file
  // would look like a backup (2026-12-27, the second review). `complete` is whether what is on
  // this page includes everything stored, and only a complete file counts as an export.
  var backup = false;
  function complete() { return !stuck; }
  function exported(now) {
    var b = load();
    backup = complete();
    if (!backup && !b.entries.length) return null;
    return JSON.stringify({ format: FORMAT, version: VERSION, exported_at: iso(now), removed: b.removed, entries: whole(b) }, null, 1);
  }
  // Told apart from making the file: an iPhone's share sheet can be closed without saving.
  function kept(now) { if (!backup) return; var b = load(); b.exported_at = iso(now); save(b); }
  // TWO COPIES OF ONE OFFER, MADE ONE (2026-12-24, the owner's reviewer). The copy changed
  // last used to replace the other whole. A phone where the suggestion was marked a day later
  // knew nothing of the bet settled on this one, and restoring it deleted the bet and its
  // $140.45. The other way round, a bet in the file was "already here" and never came in.
  // So the rule is one: WHAT IS HERE STAYS, WHAT IS MISSING IS ADDED, AND WHERE THE TWO
  // DISAGREE THIS ONE IS KEPT AND IT IS SAID. That is all of it: nothing is synchronised.
  //   the bet       the copy with one (with confirmed amounts before one without) is the
  //                 base. A result fills a blank and never replaces a result
  //   the marks     the same, leg by leg. One cleared on purpose can come back from a file
  //   the ticket    the earliest finished comparison counts, wherever it was made
  //   typing        the first price typed on either
  //   the terms     corrected on one device only: the copy changed last, unless this one
  //                 already has a bet or marks
  function held(e) { return !e.actual ? 0 : e.actual.confirmed ? 2 : 1; }
  function betWords(a) { return "$" + a.stake.toFixed(2) + " at " + a.dec.toFixed(2) + " to get back $" + a.payout.toFixed(2) + (a.result ? ", " + a.result : ""); }
  function meet(mine, its) {
    var a = held(mine), b = held(its), newer = Date.parse(its.updated_at) > Date.parse(mine.updated_at), alike = JSON.stringify(mine.terms) === JSON.stringify(its.terms);
    var marked = Object.keys(mine.results).length > 0, base = a !== b ? (a > b ? mine : its) : a === 2 || (!alike && marked) ? mine : newer || (!alike && Object.keys(its.results).length) ? its : mine;
    var other = base === mine ? its : mine, out = JSON.parse(JSON.stringify(base)), odds = [];
    if (a === 2 && b === 2) {
      var x = mine.actual, y = its.actual, legsOf = function (z) { return z.legs.map(function (l) { return l.key; }).sort().join("|"); };
      if (Math.abs(x.stake - y.stake) > 0.004 || Math.abs(x.payout - y.payout) > 0.004 || Math.abs(x.dec - y.dec) > 0.004 || (x.legs.length && y.legs.length && legsOf(x) !== legsOf(y))) odds.push("the file has another bet on it, " + betWords(y));
      else {
        if (x.result && y.result && (x.result !== y.result || x.returned !== y.returned)) odds.push("the file has the bet as " + y.result + (y.returned == null ? "" : " with $" + y.returned.toFixed(2) + " back") + ", not " + x.result);
        if (!x.result && y.result) { out.actual.result = y.result; out.actual.returned = y.returned; out.actual.settled_at = y.settled_at; }
        if (!x.legs.length) out.actual.legs = y.legs;
      }
    } else if (base.actual && (other.status === "declined" || other.status === "expired") && other.decided_at > base.actual.at) odds.push((other === its ? "the file" : "this copy") + " had it as " + other.status + ", and the bet is kept");
    if (!alike) {
      if (held(other) || Object.keys(other.results).length || Date.parse(other.updated_at) > Date.parse(base.updated_at) && (held(base) || Object.keys(base.results).length)) odds.push("the terms differ, so " + (base === mine ? "the file’s copy was left out" : "the file’s copy, which has " + (b ? "the bet" : "the results") + ", took this one’s place"));
    } else {
      Object.keys(its.results).forEach(function (k) { if (mine.results[k] && mine.results[k] !== its.results[k]) odds.push("the file has " + k.split(":").pop() + " as " + its.results[k] + ", not " + mine.results[k]); });
      out.results = Object.assign({}, its.results, mine.results);
      var both = [mine.suggestion, its.suggestion, mine.latest, its.latest].filter(Boolean).sort(function (p, q) { return p.at < q.at ? -1 : p.at > q.at ? 1 : 0; });
      var first = both.filter(final)[0], last = both.filter(function (s) { return s.kind === "ticket" && s !== first && !(first && same(first, s)); }).pop();
      if (first) out.suggestion = first;
      out.latest = last || null;
      if (first && marked && final(mine.suggestion) && !same(first, mine.suggestion)) odds.push("the file has an earlier finished comparison, and that is now the one counted");
    }
    var have = {}; mine.log.forEach(function (l) { have[l.at + l.what] = true; });
    var more = its.log.filter(function (l) { return !have[l.at + l.what]; });
    out.log = more.length ? mine.log.concat(more).sort(function (p, q) { return p.at < q.at ? -1 : p.at > q.at ? 1 : 0; }) : mine.log;
    out.began = [mine.began, its.began].filter(Boolean).sort()[0] || null;
    out.updated_at = newer ? its.updated_at : mine.updated_at;
    return { entry: out, conflicts: odds, changed: ["terms", "status", "suggestion", "latest", "began", "results", "actual"].some(function (k) { return JSON.stringify(sorted(out[k])) !== JSON.stringify(sorted(mine[k])); }) };
  }
  var CONFLICT = "Restore: ";
  function conflicts(e) { return e.log.filter(function (l) { return l.what.indexOf(CONFLICT) === 0; }).map(function (l) { return l.what.slice(CONFLICT.length); }); }
  function sorted(v) { return v && typeof v === "object" && !Array.isArray(v) ? Object.keys(v).sort().map(function (k) { return [k, v[k]]; }) : v; }

  // A RESTORE ADDS. It never empties what is here, and a file that is not one of ours
  // changes nothing.
  function restore(raw, now) {
    var data;
    try { data = JSON.parse(raw); } catch (err) { return { error: "That file is not a journal export." }; }
    if (!data || data.format !== FORMAT || !Array.isArray(data.entries)) return { error: "That file is not a journal export." };
    if (data.version !== VERSION) return { error: "That file is from another version of this page." };
    var b = load(), by = Object.create(null), came = data.entries.map(entry).filter(Boolean);
    // Without what is stored there is nothing to compare the file with, and a result in it
    // would come in as new and later stand against the one kept here.
    if (stuck) return { error: "Nothing was restored. " + stuck };
    var out = { added: 0, updated: 0, same: 0, conflicts: 0, unread: data.entries.length - came.length };       // unread: not whole offers. Never "too many"
    b.entries.forEach(function (e, i) { by[e.id] = i; });
    came.forEach(function (e) {
      if (by[e.id] == null) { by[e.id] = b.entries.push(e) - 1; out.added++; return; }
      var m = meet(b.entries[by[e.id]], e);
      // Kept with the entry too: the line on the page is gone after a reload.
      m.conflicts.forEach(function (c) { var what = CONFLICT + c; if (!m.entry.log.some(function (l) { return l.what === what; })) note(m.entry, now, what); });
      if (m.conflicts.length) out.conflicts++;
      if (m.changed) out.updated++; else out.same++;
      b.entries[by[e.id]] = m.entry;
    });
    b.removed = Math.max(b.removed, number(data.removed) || 0);
    out.unsaved = !save(b);
    return out;
  }

  SP.offerJournal = {
    KEY: KEY, load: load, get: get, add: add, correct: correct, freeze: freeze, same: same, decide: decide, confirm: confirm, reopen: reopen, settle: settle, mark: mark, remove: remove,
    status: status, locked: locked, final: final, conflicts: conflicts, legs: all, bet: bet, outcome: outcome, paper: paper, summary: summary, riding: riding, exported: exported, kept: kept, restore: restore,
    trouble: function () { return stuck || (memory ? UNSAVED : trouble); }, unsaved: function () { return !!memory; }, complete: complete
  };
})();
