// The offer calculator (2026-12-24): what one DraftKings profit boost is worth, in
// dollars, and the private journal of the offers it was asked about. The arithmetic is
// offer-math.js, the record offer-journal.js. This file reads the prices, draws the
// page and listens. Since 2026-12-24 it is drawn inside the Parlay section (parlay.js),
// which reads the offer in hand from here (`active`) and never asks for terms itself:
// there is one form for a boost on the whole site.
//
// IT DESCRIBES AND NEVER RECOMMENDS. The Picks tab is the only place a bet is
// recommended; its answer for each leg is printed beside the leg, in its own words.
//
// A CHANCE NEEDS TWO CURRENT PRICES FOR THE GAME, one a side, read within 15 minutes
// (line_shop's own limit). The page's are read a few times a day, so most visits start
// with none that count. Then it names games to look up, shows what they pay and need,
// says "Not enough information", and asks for the prices on the slip. It never fills
// the gap with a chance from old prices. Those are used for one thing: choosing which
// games to ask about.
//
// WHOSE CHANCE. Pinnacle's where the page has one that is current and DraftKings still
// shows the price it was compared at; DraftKings' own otherwise. Never a mixture on one
// page: a search over both would pick whichever source flattered each leg.
(function () {
  "use strict";
  var SP = (window.SP = window.SP || {});
  var EASTERN = "America/New_York", DRAFT = "sp.offers.draft.v1", BETS_PROMO = "sp.bets.promo.v1";
  var M = SP.offerMath, J = SP.offerJournal;
  var SPORTS = [["nba", "NBA"], ["nfl", "NFL"], ["cfb", "College football"]];
  var BLANK = { boost: "", stake: "", min: "", max: "", floor: "", total: "", maxStake: "", maxExtra: "", maxWin: "", expires: "", sports: [], day: "soonest" };

  var data = null, root = null, form = Object.assign({}, BLANK), active = null, errors = [], said = "", saidTop = "";
  var typed = {};                 // game -> side -> {american, at}: read off the slip, for this visit only
  var signs = {};                 // game|side -> "+" or "−", for a side with no digits yet
  var checking = [];              // games being looked up. Only ever added to, so a field never vanishes under a thumb
  var loaded = false;             // the Parlay section sent its ticket here, so its games are the ones to price first
  var slip = blankSlip();
  function blankSlip() { return { keys: [], stake: "", odds: "", payout: "", from: {}, note: "" }; }
  var open = {}, painted = {}, logos = function () { return ""; };

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; });
  }
  function R() { return SP.bets.rules; }
  function usd(x) { return (x < -0.004 ? "−" : "") + "$" + Math.abs(x).toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ","); }
  function gain(x) { return (x > 0.004 ? "+" : "") + usd(x); }
  function pct(p) { return (100 * p).toFixed(1) + "%"; }
  function gainPct(p) { return (p > 0 ? "+" : p < 0 ? "−" : "") + Math.abs(100 * p).toFixed(1) + "%"; }
  function points(p) { return (100 * p).toFixed(1).replace(/\.0$/, ""); }
  function cents(x) { return M.cents(x); }
  function american(dec) { return R().toAmerican(dec); }
  function color(x) { return x > 0.004 ? "is-pos" : x < -0.004 ? "is-neg" : ""; }
  function day(ms) { return new Date(ms).toLocaleDateString("en-CA", { timeZone: EASTERN }); }
  function clock(ms) {
    var at = new Date(ms).toLocaleTimeString("en-US", { timeZone: EASTERN, hour: "numeric", minute: "2-digit" }) + " ET";
    return day(ms) === day(Date.now()) ? at : new Date(ms).toLocaleDateString("en-US", { timeZone: EASTERN, month: "short", day: "numeric" }) + ", " + at;
  }
  function dayName(d) {
    var today = day(Date.now());
    if (d === today) return "Today";
    if (d === day(Date.parse(today + "T12:00:00Z") + 864e5)) return "Tomorrow";
    return new Date(d + "T12:00:00Z").toLocaleDateString("en-US", { timeZone: "UTC", weekday: "short", month: "short", day: "numeric" });
  }

  // ---------------------------------------------------------------- the offer being worked on
  // Its terms come back after a reload, and so does its place in the journal, so Safari
  // dropping the page does not enter one offer twice. `entered` is the day he last typed or
  // confirmed them: Picks' verified answer to a boost takes today's terms only.
  var entered = null;
  function remember() { try { window.localStorage.setItem(DRAFT, JSON.stringify({ form: form, active: active, entered: entered })); } catch (err) { /* fine */ } }
  (function recall() {
    var had = null;
    try {
      had = JSON.parse(window.localStorage.getItem(DRAFT) || "null");
      var promo = !had && JSON.parse(window.localStorage.getItem(BETS_PROMO) || "null");
      if (promo && typeof promo === "object") {               // the terms once typed on the Bets tab, once
        [["boost", "boost"], ["legs", "min"], ["maxlegs", "max"], ["total", "total"], ["floor", "floor"]].forEach(function (k) {
          if (typeof promo[k[0]] === "string" && promo[k[0]].length <= 12) form[k[1]] = promo[k[0]];
        });
      }
    } catch (err) { /* nothing saved: a blank form */ }
    if (!had || !had.form) return;
    Object.keys(BLANK).forEach(function (k) {
      if (k === "sports") form.sports = (Array.isArray(had.form.sports) ? had.form.sports : []).filter(function (s) { return typeof s === "string" && s.length < 12; });
      else if (typeof had.form[k] === "string" && had.form[k].length <= 20) form[k] = had.form[k];
    });
    var e = typeof had.active === "string" ? J.get(had.active) : null;
    if (e && J.status(e, Date.now()) === "open") {
      active = e.id;
      // A draft from before `entered` was kept: the day the offer was first saved.
      entered = typeof had.entered === "string" && had.entered.length === 10 ? had.entered : day(Date.parse(e.saved_at));
    }
  })();
  function offer() { return active ? J.get(active) : null; }
  function fill(t) {              // the form, from an offer picked up again out of the journal
    var put = function (v) { return v == null ? "" : String(v); };
    form = Object.assign({}, BLANK, { boost: put(+(100 * t.boost).toFixed(4)), stake: put(t.stake), min: t.min > 1 ? put(t.min) : "", max: put(t.max), floor: put(t.floor), total: put(t.total),
      maxStake: put(t.maxStake), maxExtra: put(t.maxExtra), maxWin: put(t.maxWin), sports: t.sports.slice(), day: t.day ? "soonest" : "any",
      expires: t.expires == null ? "" : new Date(t.expires - new Date(t.expires).getTimezoneOffset() * 6e4).toISOString().slice(0, 16) });
  }

  function board() { return (data && data.insights && data.insights.bets) || {}; }
  function allowance() { var p = data && data.insights && data.insights.picks; return p && p.allowance > 0 ? p.allowance : 0.02; }
  function reference() { return board().shop_reference || "Pinnacle"; }

  // Every game on the page that can still be bet: both prices, a start time, not started.
  function games(now) {
    var by = {}, out = [];
    (board().legs || []).forEach(function (l) { var g = l.sport + ":" + l.id; (by[g] = by[g] || []).push(l); });
    Object.keys(by).forEach(function (g) {
      var two = by[g], start = Date.parse(two[0].start_utc || "");
      if (two.length !== 2 || !(start > now)) return;
      two = two.slice().sort(function (a, b) { return (a.at_home ? 1 : 0) - (b.at_home ? 1 : 0); });
      out.push({ key: g, sport: two[0].sport, label: two[0].sport_label, start: start, day: day(start), sides: two });
    });
    return out.sort(function (a, b) { return a.start - b.start || (a.key < b.key ? -1 : 1); });
  }
  function inOffer(g, t) { return (!t.sports.length || t.sports.indexOf(g.sport) >= 0) && (!t.day || g.day === t.day); }

  // ONE SIDE AS IT STANDS NOW: its price, who read it and when, and the chances that can
  // be taken from it. `dk` and `market` are null unless every price behind them is current.
  function legsOf(g, now) {
    var q = typed[g.key] || {}, read = Date.parse(g.sides[0].price_captured_at || ""), a = q[g.sides[0].side], b = q[g.sides[1].side];
    var hand = [a, b].filter(function (x) { return x && !(read > x.at); });        // a newer page read beats an older typed one
    var at = hand.length === 2 ? Math.min(a.at, b.at) : read, fresh = hand.length !== 1 && at <= now + 6e4 && now - at < R().QUOTE_MS;
    return g.sides.map(function (l, i) {
      var other = g.sides[1 - i], mine = q[l.side], theirs = q[other.side];
      var own = hand.indexOf(mine) >= 0 ? mine.american : l.american, opp = hand.indexOf(theirs) >= 0 ? theirs.american : other.american;
      var s = l.shop || {}, kept = fresh && s.draftkings === own && (other.shop || {}).draftkings === opp && typeof s.fair === "number" && Date.parse(s.captured_at) <= now && now < Date.parse(s.expires_at);
      var fair = M.fair(own, opp);
      return { key: g.key + ":" + l.side, game: g.key, sport: l.sport, id: l.id, side: l.side, opponent: l.opponent, at_home: !!l.at_home, start: l.start_utc,
               american: own, other: opp, dec: R().toDecimal(own), read: at, byHand: hand.length === 2, half: hand.length === 1, fresh: fresh, odd: fair == null,
               dk: fresh ? fair : null, market: kept ? s.fair : null, last: fair };
    });
  }

  // THE ANSWER FOR ONE OFFER at one moment. `source` is whose chances were used:
  //   market  an independent book's     dk  DraftKings' own     old  nobody's: prices too
  //   old to use, and the ticket named is only one to look up
  function work(t, now) {
    var all = games(now), mine = all.filter(function (g) { return inOffer(g, t); }), legs = [], dk = null, out = { t: t, games: mine, all: all, at: now };
    mine.forEach(function (g) { legs = legs.concat(legsOf(g, now)); });
    function by(k) { return M.search(legs.map(function (l) { return Object.assign({ p: l[k] }, l); }), t); }
    [["market", "market"], ["dk", "dk"], ["old", "last"]].some(function (s) {
      var r = by(s[1]);
      out.source = s[0]; out.search = r;
      if (s[0] === "dk") dk = r;
      return !!r.best;
    });
    // WHO MADE THE BOARD. `hand` is the games whose prices were typed, `wait` those of them
    // that are not in the comparison: one side missing, a pair that cannot be, or over 15
    // minutes old. `from` is how many games the answer was chosen from.
    var s = out.search, pick = out.source === "market" ? "market" : "dk", first = function (g) { return legsOf(g, now)[0]; };
    out.from = mine.filter(function (g) { return first(g)[pick] != null; }).length;
    out.left = mine.length - out.from;
    out.hand = mine.filter(function (g) { var l = first(g); return l.byHand || l.half; });
    out.wait = out.hand.filter(function (g) { return first(g).dk == null; });
    if (s.best) {
      out.best = ticket(s.best.legs, t, out.source);
      out.simpler = s.simpler ? ticket(s.simpler.legs, t, out.source) : null;
      out.kind = out.source === "old" ? "old" : "ticket";
      out.why = out.kind === "old" ? "No current prices for both sides of these games." : "";
      out.partial = out.kind === "old" ? cut(dk) : "";
      return out;
    }
    // WHY A SEARCH DID NOT TRY EVERY TICKET, or "" when it did.
    function cut(s) {
      return s.skipped.length ? "Too many games to try every ticket. Choose one day or fewer sports."
        : s.more ? "No ticket of up to " + s.tried[s.tried.length - 1] + " legs pays " + R().signed(t.total) + " or more. The offer allows more legs, and those were not checked." : "";
    }
    // A league that did not load may have games, so nothing here says it has none (2026-12-30).
    var names = (data.insights.ui && data.insights.ui.sport_labels) || {}, lost = (data.insights.games_failed || []).filter(function (x) { return t.sports.length ? t.sports.indexOf(x) >= 0 : SPORTS.some(function (y) { return y[0] === x; }); });
    var missing = M.listed(lost.map(function (x) { return names[x] || x.toUpperCase(); })) + " games did not load in this update";
    var known = all.map(function (g) { return g.sport; });
    out.kind = t.sports.length && !t.sports.some(function (x) { return known.indexOf(x) >= 0; }) && t.sports.indexOf("other") >= 0 ? "uncovered" : "none";
    // NOT EVERY TICKET WAS TRIED, so "no ticket fits" is more than this knows (2026-12-30):
    // over "Too many games to try every ticket" it contradicted itself. Nor were they where the
    // offer covers another sport beside these.
    out.partial = out.kind === "uncovered" ? "" : t.sports.indexOf("other") >= 0 ? "The offer also covers a sport this page has no prices for. No ticket was found in the games that are here."
      : lost.length ? missing + ", and the offer covers them."
      : mine.length ? cut(s) : "";
    out.why = out.partial ? out.partial
      : out.kind === "uncovered" ? (t.sports.length < 2 ? "This page has no prices for that sport." : (lost.length ? missing : "No game that fits is left to start here") + ", and this page has no prices for the other sport.")
      : !mine.length ? "No game that fits is left to start."
      : s.eligible < t.min ? "The offer needs " + t.min + (t.min === 1 ? " leg" : " legs") + " and " + (s.eligible ? "only " + s.eligible : "no") + " side" + (s.eligible === 1 ? "" : "s") + " up to +100 " + (s.eligible === 1 ? "fits" : "fit") + "."
      : "No combination of these games pays " + (t.total == null ? "enough" : R().signed(t.total) + " or more") + " with no leg longer than +100.";
    return out;
  }
  function ticket(legs, t, source, told) {
    var dec = legs.reduce(function (d, l) { return d * l.dec; }, 1);
    if (told && told.dec) dec = told.dec;
    var paid = M.price(dec, t, told), pick = source === "market" ? "market" : "dk";
    if (!paid) return null;
    var chances = source === "old" ? [] : legs.map(function (l) { return l[pick]; });
    var out = { legs: legs, paid: paid, source: source, worth: source === "old" ? null : M.worth(paid, chances, allowance()) };
    if (source === "market" && legs.every(function (l) { return l.dk != null; })) out.alt = M.worth(paid, legs.map(function (l) { return l.dk; }), allowance());
    return out;
  }
  function stored(k) {
    if (!k || !k.worth) return null;
    var w = k.worth, round = function (x, n) { return x == null ? null : +x.toFixed(n); };
    return { legs: k.legs.map(function (l) { return { key: l.key, game: l.game, sport: l.sport, side: l.side, opponent: l.opponent, at_home: l.at_home, start: l.start, american: l.american, other: l.other, p: round(k.source === "market" ? l.market : l.dk, 6) }; }),
             reading: w.reading, limit: k.paid.limit, dec: round(k.paid.dec, 6), stake: k.paid.stake, base: round(k.paid.base, 4), extra: round(k.paid.extra, 4), payout: round(k.paid.payout, 4),
             p: round(w.p, 6), ev: round(w.ev, 4), under: round(w.under, 4), added: round(w.added, 4), evOff: round(w.evOff, 4), room: round(w.room, 5) };
  }

  // What the journal is told. `by` says whether the comparison is finished: the page's own
  // prices, all read at once, are; typed ones are a preview until he taps Done. Then "the
  // ticket to look up", which rests on old prices, is "nothing fits" of what he priced.
  function answer(r, tapped) {
    var ticket = r.kind === "ticket", none = tapped && !ticket;
    return { kind: none ? "none" : r.kind, why: none ? r.partial || "None of the " + plural(r.from, "game") + " you priced makes a ticket that fits." : r.why || null, source: none ? "dk" : r.source, by: tapped ? "done" : r.hand.length ? "preview" : "page",
             from: r.from, of: r.games.length, allowance: allowance(), best: ticket ? stored(r.best) : null, simpler: ticket ? stored(r.simpler) : null };
  }

  // ---------------------------------------------------------------- words
  function mark(l) { return logos(l.sport, l.side) + "<b>" + esc(l.side) + "</b>"; }
  function plural(n, one, many) { return n + " " + (n === 1 ? one : many || one + "s"); }
  // `kept` is for the entry's own log, which is read on another day.
  function said_terms(t, kept) {
    var out = [points(t.boost) + "% boost"], legs = t.max === t.min ? plural(t.min, "leg") : t.max != null ? t.min + "–" + t.max + " legs" : t.min > 1 ? t.min + "+ legs" : "any number of legs";
    out.push(legs);
    if (t.sports.length) out.push(t.sports.map(function (s) { return (SPORTS.filter(function (x) { return x[0] === s; })[0] || [0, s === "other" ? "another sport" : s.toUpperCase()])[1]; }).join(", "));
    out.push(t.day ? (kept ? M.date(t.day) : dayName(t.day).replace(/^To/, "to")) + "’s games" : "any day");
    if (t.total != null) out.push("pays " + R().signed(t.total) + " or more");
    if (t.floor != null) out.push("no leg shorter than " + R().signed(t.floor));
    out.push(usd(t.stake) + " stake");
    if (t.maxStake != null) out.push("max stake " + usd(t.maxStake));
    if (t.maxExtra != null) out.push("boost adds at most " + usd(t.maxExtra));
    if (t.maxWin != null) out.push("wins at most " + usd(t.maxWin) + " in all");
    if (t.expires != null) out.push("ends " + clock(t.expires));
    return out.join(" · ");
  }
  function sourceWords(k) {
    if (k.source === "market") {
      return "<b>Independent market estimate.</b> " + esc(reference()) + "’s two prices with the margin taken out." +
        (k.alt ? " DraftKings’ own prices would say " + pct(k.alt.p) + ", worth " + gain(k.alt.ev) + "." : "");
    }
    return "<b>DraftKings-only estimate.</b> DraftKings’ two prices with the margin taken out. No other book has checked it.";
  }
  // Legs already on a bet that has not settled. One warning, no arithmetic.
  function exposure(legs) {
    var out = [];
    J.riding(active).forEach(function (r) {
      legs.forEach(function (l) {
        var say = r.key === l.key ? "You already have " + l.side + " in this game on a bet that has not settled. If it loses, both lose."
          : r.game === l.game ? "You already have " + r.side + " on a bet that has not settled. That is the other side of this game."
          : r.sport === l.sport && r.side === l.side ? "You already have " + l.side + " in another game on a bet that has not settled." : null;
        if (say && out.indexOf(say) < 0) out.push(say);
      });
    });
    return out.map(function (s) { return '<p class="of-warn">' + esc(s) + "</p>"; }).join("");
  }

  function row(name, value, sub, cls) {
    return "<div><dt>" + name + "</dt><dd" + (cls ? ' class="' + cls + '"' : "") + ">" + value + (sub ? "<small>" + sub + "</small>" : "") + "</dd></div>";
  }
  function limits(paid, t) {
    var out = [];
    if (paid.wanted > paid.stake + 0.004) out.push("The offer takes at most " + usd(t.maxStake) + ", so this uses " + usd(paid.stake) + " of your " + usd(paid.wanted) + ".");
    if (paid.fromSlip) {
      if (paid.short) out.push("The slip pays " + usd(paid.worked - paid.payout) + " less than these terms work out to (" + usd(paid.worked) + "). Check the odds, the stake and the offer’s limits.");
    } else if (paid.limit === "extra") out.push("The limit on what the boost can add cuts it from " + usd(paid.full) + " to " + usd(paid.extra) + ".");
    else if (paid.limit === "win") {
      out.push(paid.extra < 0 ? "The limit on total winnings is below what this ticket wins on its own. Using the offer would cost you " + usd(-paid.extra) + "."
        : "The limit on total winnings cuts what the boost adds from " + usd(paid.full) + " to " + usd(paid.extra) + ".");
    }
    return out.map(function (s) { return '<p class="of-limit">' + esc(s) + "</p>"; }).join("");
  }
  // THE FULL ANSWER FOR ONE TICKET. With no chance it still says what the ticket pays and
  // needs, and leaves every line out that would need one.
  function facts(k, t) {
    var paid = k.paid, w = k.worth, out = "", won = M.split(paid.stake, paid.dec, paid.payout, t);
    if (w) {
      out += '<div class="of-main"><div><span>Expected profit</span><strong class="' + color(w.ev) + '">' + gain(w.ev) + "</strong><small>" + gainPct(w.per) + " of the stake</small></div>" +
        "<div><span>With " + points(w.allowance) + " points off each leg</span><strong class=\"" + color(w.evOff) + '">' + gain(w.evOff) + "</strong><small>a test, not a range</small></div></div>";
    }
    out += '<dl class="of-facts">';
    if (w) out += row("Chance it wins", pct(w.p), "breaks even at " + pct(paid.need));
    else out += row("Needs to win", pct(paid.need), "to break even");
    out += row("Odds", american(paid.dec) + " → " + american(paid.boosted), "before and with the boost");
    out += row("If it wins", gain(won.profit), usd(paid.payout) + " back with your stake: " + usd(won.own) + " from the ticket, " + usd(won.promo) + " from the boost");
    out += row("If it loses", "−" + usd(paid.stake), w ? pct(w.lose) + " of the time" : "");
    if (w) {
      out += row("Without the boost", gain(w.under), "what the ticket alone is worth", color(w.under));
      out += row("The boost adds", gain(cents(w.ev) - cents(w.under)), "", color(w.added));
      if (w.room != null) out += row("Room for error", points(w.room) + " points", "worth nothing if every leg’s chance is this much too high");
    }
    return out + "</dl>" + limits(paid, t);
  }
  // A TICKET THE OFFER WILL NOT TAKE has no boosted value, so none is worked out (the owner's
  // reviewer, 2026-12-24: two legs on a three-leg offer read "Does not fit" above +$5.97).
  // What it is without the boost is still true.
  function plainFacts(k) {
    var paid = k.paid, w = k.worth;
    return '<p class="of-source">The figures below are for this ticket without the boost.</p><dl class="of-facts">' +
      (w ? row("Chance it wins", pct(w.p), "breaks even at " + pct(paid.need)) : row("Needs to win", pct(paid.need), "to break even")) +
      row("Odds", american(paid.dec), "no boost") + row("If it wins", gain(paid.base), usd(paid.payout) + " back with your stake") + row("If it loses", "−" + usd(paid.stake), w ? pct(w.lose) + " of the time" : "") +
      (w ? row("Without the boost", gain(w.ev), "what the ticket alone is worth", color(w.ev)) : "") + "</dl>";
  }
  function legList(k) {
    return '<ul class="of-legs">' + k.legs.map(function (l) {
      var p = k.source === "market" ? l.market : k.source === "dk" ? l.dk : null;
      return "<li><span>" + mark(l) + " " + R().signed(l.american) + '</span><span class="of-leg-p">' + (p == null ? "" : pct(p)) + "</span>" +
        (SP.picks ? SP.picks.tag(data, l.sport, l.id, l.side, l.american) : "") + "</li>";
    }).join("") + "</ul>";
  }
  function reading(w, instead) {
    if (instead) return '<span class="of-read" data-reading="' + instead + '">' + esc(M.READINGS[instead]) + "</span>";
    var words = w ? M.READINGS[w.reading] : M.READINGS.none;
    if (w && w.reading === "fragile") words = "Positive, but gone with " + points(w.allowance) + " points off each leg";
    return '<span class="of-read" data-reading="' + (w ? w.reading : "none") + '">' + esc(words) + "</span>";
  }
  function card(id, title, k, t, action) {
    return '<article class="of-card" data-ticket="' + id + '" data-evidence="estimate"><header><h3>' + esc(title) + "</h3>" + SP.evidence.tag("estimate") + "</header>" + legList(k) + reading(k.worth) +
      (k.worth ? '<p class="of-source">' + sourceWords(k) + "</p>" : "") + facts(k, t) + exposure(k.legs) +
      (action ? '<button type="button" class="of-btn" data-of="use" data-ticket-id="' + id + '">Check this on my slip</button>' : "") + "</article>";
  }

  // THE TWO TICKETS SIDE BY SIDE: dollars, how often it wins, and how much each leans on
  // the chances being right.
  function compare(a, b) {
    // The gaps are taken from the rounded figures in the table, so they add up on screen.
    var x = a.worth, y = b.worth, name = function (k) { return k.legs.length + "-leg"; };
    var more = cents(x.ev) - cents(y.ev), off = cents(y.evOff) - cents(x.evOff), rarer = Math.round(1000 * y.p) - Math.round(1000 * x.p);
    var line = "The " + name(a) + " ticket is worth " + (more < 0.005 ? "no more" : usd(more) + " more") + " on average and wins " + points(rarer / 1000) + " points less often.";
    if (off > 0.004) line += " With " + points(x.allowance) + " points off each leg the simpler one is worth more, by " + usd(off) + ".";
    function tr(label, f, cls) { return "<tr><th scope=\"row\">" + label + "</th>" + [a, b].map(function (k) { var v = f(k); return "<td" + (cls ? ' class="' + color(v[1]) + '"' : "") + ">" + v[0] + "</td>"; }).join("") + "</tr>"; }
    return '<section class="of-compare" data-evidence="estimate"><h3>Against a simpler ticket</h3><table><thead><tr><td></td><th scope="col">' + plural(a.legs.length, "leg") + '</th><th scope="col">' + plural(b.legs.length, "leg") + "</th></tr></thead><tbody>" +
      tr("Expected profit", function (k) { return [gain(k.worth.ev), k.worth.ev]; }, true) +
      tr("With " + points(x.allowance) + " points off", function (k) { return [gain(k.worth.evOff), k.worth.evOff]; }, true) +
      tr("Wins", function (k) { return [pct(k.worth.p)]; }) +
      tr("If it wins", function (k) { return [gain(k.paid.profit)]; }) +
      tr("Room for error", function (k) { return [k.worth.room == null ? "none" : points(k.worth.room) + " pts"]; }) +
      "</tbody></table><p>" + esc(line) + "</p></section>";
  }

  // ---------------------------------------------------------------- the parts of the page
  function field(key, label, hint, mode, wide) {
    return '<label class="of-field' + (wide ? " is-wide" : "") + '"><span>' + esc(label) + "</span>" +
      '<input id="of-' + key + '" data-of-term="' + key + '" value="' + esc(form[key]) + '" placeholder="' + esc(hint) + '" autocomplete="off" ' +
      (mode === "when" ? 'type="datetime-local"' : 'type="text" inputmode="' + mode + '"') + "></label>";
  }
  // An odds field carries its sign as a button: the iPhone's number pad has no minus.
  function signed(id, attrs, sign, digits, hint, label) {
    return '<span class="of-odds"><button type="button" class="of-sign" data-of="sign" aria-label="Plus or minus">' + sign + "</button>" +
      '<input id="' + id + '" ' + attrs + ' type="text" inputmode="numeric" autocomplete="off" value="' + esc(digits) + '" placeholder="' + esc(hint) + '" aria-label="' + esc(label) + '"></span>';
  }
  function split(s, normal) { var t = String(s || "").replace(/−/g, "-"); return [/^\s*-/.test(t) ? "−" : /^\s*\+/.test(t) ? "+" : normal, t.replace(/[^\d.]/g, "")]; }
  function oddsField(key, label, normal, hint) {
    var v = split(form[key], normal);
    return '<label class="of-field"><span>' + esc(label) + "</span>" + signed("of-" + key, 'data-of-term="' + key + '" data-signed', v[0], v[1], hint, label) + "</label>";
  }
  function chips(name, list, on) {
    return '<div class="of-chips" role="group" aria-label="' + esc(name) + '"><span>' + esc(name) + "</span>" + list.map(function (c) {
      return '<button type="button" data-of="' + c[2] + '" data-value="' + esc(c[0]) + '" aria-pressed="' + on(c[0]) + '">' + esc(c[1]) + "</button>";
    }).join("") + "</div>";
  }
  function termsPart(now) {
    var e = offer(), chosen = dayOf(now), picked = e ? dayFor(now) || "any" : form.day;
    var days = (e ? [e.terms.day, chosen].filter(function (d, i, all) { return d && all.indexOf(d) === i; }).map(function (d) { return [d, dayName(d), "day"]; }) : [["soonest", chosen ? dayName(chosen) : "Next day", "day"]]).concat([["any", "Any day", "day"]]);
    var head = e && !open.edit ? '<p class="of-terms-line">' + esc(said_terms(e.terms)) + '</p><div class="of-row">' + (J.locked(e, now) ? "" : '<button type="button" class="of-btn is-quiet" data-of="edit">Correct it</button>') +
      '<button type="button" class="of-btn is-quiet" data-of="new">Enter another offer</button></div>' : "";
    if (head) return "<h2>The offer</h2>" + head;
    return "<h2>" + (e ? "Correct the offer" : "The offer") + '</h2><p class="of-note">Copy it from DraftKings. Leave blank what it does not mention.</p>' +
      '<div class="of-grid">' + field("boost", "Boost %", "50", "decimal") + field("stake", "Your stake $", "25", "decimal") +
        field("min", "Fewest legs", "1", "numeric") + oddsField("total", "Lowest total odds", "+", "300") +
        oddsField("floor", "Shortest leg allowed", "−", "200") + field("maxStake", "Most you can stake $", "none", "decimal") + "</div>" +
      chips("Sports", [["any", "Any", "sport"]].concat(SPORTS.map(function (s) { return [s[0], s[0] === "cfb" ? "CFB" : s[1], "sport"]; }), [["other", "Other", "sport"]]),
        function (k) { return k === "any" ? !form.sports.length : form.sports.indexOf(k) >= 0; }) +
      chips("Games", days, function (k) { return k === picked; }) +
      '<details class="of-fold of-limits" data-fold="limits"' + (limitsOpen() ? " open" : "") + '><summary>More limits <span class="bet-count">' + esc(limitsSay()) + '</span></summary><div class="of-grid">' +
        field("max", "Most legs", "any", "numeric") + field("maxExtra", "Most the boost adds $", "none", "decimal") +
        field("maxWin", "Most you can win in all $", "none", "decimal") + field("expires", "Offer ends (your phone’s time)", "", "when", true) + "</div>" +
        '<p class="of-note">“Most the boost adds” is on the extra money from the boost. “Most you can win in all” is on everything you win, the ticket’s own winnings included, not counting your stake.</p></details>' +
      '<div class="of-errors" role="alert">' + errors.map(function (x) { return "<p>" + esc(x) + ".</p>"; }).join("") + "</div>" +
      '<button type="button" class="of-btn is-main" data-of="work">' + (e ? "Save the correction" : "Use this boost") + "</button>" +
      '<p class="of-note">' + (e ? "" : "It is saved in your private journal, in this browser only, and sent nowhere.") + "</p>";
  }

  // The four that are not on every offer. Folded, and never silent: the line says which are
  // set, and one that is set opens it.
  var MORE = [["max", "most legs"], ["maxExtra", "most the boost adds"], ["maxWin", "most you can win"], ["expires", "end time"]];
  function limitsSet() { return MORE.filter(function (m) { return String(form[m[0]]).trim() !== ""; }); }
  function limitsOpen() { return open.limits == null ? limitsSet().length > 0 : open.limits; }
  function limitsSay() { var on = limitsSet(); return on.length ? "set: " + on.map(function (m) { return m[1]; }).join(", ") : "most legs, most it adds, most you win, end time"; }
  // The day on screen above, while it still has a game here. A NEW offer is for that day.
  // ONE ALREADY ENTERED KEEPS ITS OWN (2026-12-24, the owner's reviewer): correcting the stake
  // with Christmas Day on screen moved an offer for December 24 to the 25th, and neither the
  // form nor its log said so. Its day changes when another is tapped, and "soonest", the
  // form's word for a new offer's day, means the offer's own once there is one.
  function dayFor(now) {
    var e = offer();
    return form.day === "any" ? null : form.day !== "soonest" ? form.day : e ? e.terms.day : dayOf(now) || day(now);
  }
  function dayOf(now) {
    var all = games(now), want = SP.parlay && SP.parlay.day();
    return want && all.some(function (g) { return g.day === want; }) ? want : all.length ? all[0].day : null;
  }

  function gameState(g, now) {
    var l = legsOf(g, now)[0], read = isNaN(l.read) ? "at an unknown time" : clock(l.read);
    if (l.half) return ["wait", "Type the other side too. One price alone gives no chance."];
    if (l.odd) return ["wait", "These two do not belong to one game. Check the + and −."];
    if (l.byHand) return l.fresh ? ["ok", "Your prices, " + read + ". Good for 15 minutes."] : ["wait", "Your prices are from " + read + ". Check them again."];
    return l.fresh ? ["ok", "Read by this page " + read + "."] : ["wait", "Last read " + read + ", too old to use."];
  }
  function gameRow(g, now) {
    var q = typed[g.key] || {}, state = gameState(g, now);
    return '<li class="of-game" data-game="' + esc(g.key) + '"><div class="of-game-top"><span>' + esc(g.label) + " · " + esc(dayName(g.day) + " " + clock(g.start).replace(/^.*, /, "")) + "</span>" +
      '<button type="button" class="of-same" data-of="same">Still the same</button></div><div class="of-sides">' + g.sides.map(function (l) {
        var id = g.key + "|" + l.side, had = q[l.side], v = had ? split(R().signed(had.american), "+") : [signs[id] || (l.american > 0 ? "+" : "−"), ""], on = slip.keys.indexOf(g.key + ":" + l.side) >= 0;
        return '<div class="of-side" data-side="' + esc(l.side) + '"><span class="of-side-name">' + logos(l.sport, l.side) + "<b>" + esc(l.side) + "</b></span>" +
          signed("of-p-" + esc(id).replace(/[^\w-]/g, "_"), "data-of-price", v[0], v[1], String(Math.abs(l.american)), l.side + " odds now") +
          '<button type="button" class="of-add" data-of="leg" aria-pressed="' + on + '" aria-label="' + esc(l.side) + ' on my slip">' + (on ? "✓" : "+") + "</button></div>";
      }).join("") + '</div><p class="of-game-state" data-state="' + state[0] + '">' + esc(state[1]) + "</p></li>";
  }

  function resultsPart(r) {
    if (r.kind === "none" || r.kind === "uncovered") {
      return '<h2>Most value for this boost</h2><article class="of-card" data-ticket="none">' + reading(null) + "<p><b>" + (r.partial ? "Not every ticket was tried." : r.kind === "none" ? "No ticket fits this offer." : "Not covered.") + "</b> " + esc(r.why) +
        '</p><p class="of-note">The offer is in your journal' + (r.partial ? " as one where no ticket was found" : r.kind === "none" ? " as one with no ticket that fits" : "") + ". You can still work out a payout from the slip above.</p></article>";
    }
    // NOT THE SUGGESTED PARLAY'S QUESTION: that names the likeliest ticket, this the one worth
    // most per dollar, which is nearly always a longer shot. It says so, because both are on
    // one page now, and it comes after the slip he is filling in.
    var out = '<h2>Most value for this boost</h2><p class="of-note">Another question than the parlay above, which is the likeliest to win. More value usually means a longer shot.</p>';
    if (r.kind === "old") {
      return (loaded ? '<details class="of-fold" data-fold="worth"' + (open.worth ? " open" : "") + "><summary>A ticket that may be worth more</summary>" : out) + card("best", "A ticket to look up", r.best, r.t, true).replace('<dl class="of-facts">',
        '<p class="of-source"><b>No chance and no value yet.</b> These games, and the figures below, come from prices that are too old to judge by. Type what DraftKings shows now for both sides of each game.</p><dl class="of-facts">') + (loaded ? "</details>" : "");
    }
    // "Highest" of the games that could be judged, so say how many could not.
    if (r.left) out += '<p class="of-note">From ' + (r.games.length - r.left) + " of " + plural(r.games.length, "game") + ". The rest have no current " + (r.source === "market" ? "independent price" : "prices") + ".</p>";
    // The parlay he brought here is on the slip already: not drawn twice.
    var same = loaded && slip.keys.length === r.best.legs.length && r.best.legs.every(function (l) { return slip.keys.indexOf(l.key) >= 0; });
    var best = card("best", "Highest estimated value among tickets checked", r.best, r.t, true);
    out += (same ? '<details class="of-fold" data-fold="same"' + (open.same ? " open" : "") + "><summary>It is the ticket on your slip</summary>" + best + "</details>" : best) + '<p class="of-note">' + esc(checkedWords(r.search)) + "</p>";
    if (r.simpler) {
      out += compare(r.best, r.simpler) + '<details class="of-fold" data-fold="simpler"' + (open.simpler ? " open" : "") + "><summary>The simpler ticket in full</summary>" + card("simpler", plural(r.simpler.legs.length, "leg"), r.simpler, r.t, true) + "</details>";
    } else if (r.t.min === r.best.legs.length) out += '<p class="of-note">This is already the fewest legs the offer allows.</p>';
    return out;
  }
  // WHAT WAS SEARCHED, said wherever a "highest" is claimed: the search stops at two legs more
  // than the fewest allowed, and skips a size with too many combinations.
  function checkedWords(s) {
    var n = s.tried, sizes = n.length > 1 ? n.slice(0, -1).join(", ") + " and " + n[n.length - 1] : String(n[0]);
    return "Checked: tickets of " + sizes + (n.length === 1 && n[0] === 1 ? " leg" : " legs") + " from these games that fit the offer, with no leg longer than +100." +
      (s.more || s.skipped.length ? " " + (s.skipped.length ? "Tickets of " + s.skipped.join(" and ") + " legs were too many to try. " : "") + (s.more ? "The offer allows more legs. Those were not checked, and one could be worth more." : "") : "");
  }

  // ---- the owner's own slip
  // Legs stop at +100 here too (owner, 2026-12-23): a price typed longer than that is shown
  // and can be recorded, and gets no chance.
  function tooLong(l) { return l.dec > R().LEG_MAX_DEC + 1e-9; }
  // EVERY FIGURE TYPED OFF A SLIP IS FOR ONE TICKET AT ONE MOMENT, and is kept only while
  // that is still the ticket (2026-12-24, the owner's reviewer: +375 and $165.45 left over
  // from three legs made two legs worth $27.54, where they were worth $5.97, and saved).
  // What each was typed for is kept with it and compared at every redraw and before a bet is
  // saved, so it does not matter what moved: a leg tapped or swapped, a price typed or read
  // again, a game that began by itself, the offer corrected, the stake.
  //   stake    the offer's stake and its limit
  //   odds     the legs and their prices
  //   payout   the legs, their prices, the total odds typed, the stake and every term. With no
  //            legs the total is all there is: a $100 payout at +200 stayed at +400, and gave
  //            the ticket $100 and the boost -$25 (the owner's reviewer, 2026-12-24)
  var TYPED = { stake: "stake", odds: "total odds", payout: "payout" };
  function basis(t, now) {
    var by = {}, typedStake = M.money(slip.stake);
    games(now).forEach(function (g) { legsOf(g, now).forEach(function (l) { by[l.key] = l.american; }); });
    var legs = slip.keys.map(function (k) { return k + "@" + (by[k] == null ? "gone" : by[k]); }).sort().join("|");
    return { stake: JSON.stringify([t.stake, t.maxStake]), odds: legs, payout: JSON.stringify([legs, M.odds(slip.odds), typedStake > 0 ? typedStake : t.maxStake != null ? Math.min(t.stake, t.maxStake) : t.stake, t]) };
  }
  function putSlip(field, value, now) {
    var e = offer();
    slip[field] = value; slip.note = "";
    if (e) slip.from[field] = basis(e.terms, now)[field];
  }
  // Clears what no longer belongs, on the page as well. True when anything went.
  function settleSlip(t, now, by) {
    var gone = slip.keys.filter(function (k) { return !by[k]; }), cleared = [];
    slip.keys = slip.keys.filter(function (k) { return by[k]; });
    Object.keys(TYPED).forEach(function (f) {                   // the stake first: the payout rests on it
      if (!slip[f] || slip.from[f] === basis(t, now)[f]) return;
      slip[f] = ""; cleared.push(TYPED[f]);
      var el = root.querySelector('[data-of-slip="' + f + '"]');
      if (el) el.value = "";
    });
    if (!gone.length && !cleared.length) return false;
    slip.note = (gone.length ? gone.map(function (k) { return k.split(":").pop(); }).join(" and ") + (gone.length === 1 ? " has" : " have") + " started or left the board, so " + (gone.length === 1 ? "it is" : "they are") + " off your slip. " : "") +
      (cleared.length ? "Cleared because the slip changed: " + cleared.join(" and ") + ". Type what DraftKings shows now." : "");
    return true;
  }
  function mySlip(t, now) {
    var by = {};
    games(now).forEach(function (g) { legsOf(g, now).forEach(function (l) { by[l.key] = l; }); });
    var changed = settleSlip(t, now, by), legs = slip.keys.map(function (k) { return by[k]; }), stop = [];
    var o = M.odds(slip.odds), told = { stake: M.money(slip.stake), dec: o == null ? null : R().toDecimal(o), payout: M.money(slip.payout) };
    if (!legs.length && !slip.odds) return changed ? { changed: true } : null;
    // UNREADABLE, OR NOT AN AMOUNT: nothing is worked out in its place. Our own figure beside
    // someone's typing reads as an answer to it.
    var bad = Object.keys(TYPED).filter(function (f) { return slip[f] && !(told[f === "odds" ? "dec" : f] > 0); });
    var two = legs.some(function (l, i) { return legs.some(function (m, j) { return j < i && m.game === l.game; }); });
    var made = legs.reduce(function (d, l) { return d * l.dec; }, 1), dec = told.dec || made;
    if (bad.length) stop.push("The " + bad.map(function (f) { return TYPED[f]; }).join(" and ") + (bad.indexOf("odds") < 0 ? " has to be an amount above $0." : " could not be read yet."));
    // Two sides of one game cannot both win, so multiplying them would invent a chance.
    if (two) stop.push("No chance: two of these are one game, and cannot both win.");
    var no = bad.length && !legs.length ? [] : M.misfit(legs, dec, t);
    if (t.maxStake != null && told.stake > t.maxStake + 0.004) no.push("is over the " + usd(t.maxStake) + " you can stake");
    var typedTerms = told.stake != null ? Object.assign({}, t, { maxStake: null }) : t;       // what was staked is what was staked
    var sure = M.price(dec, typedTerms, { stake: told.stake });
    if (!stop.length && told.payout != null && told.payout <= sure.stake) stop.push("The payout is not more than the stake. Put in the whole amount you get back, stake included.");
    var clash = stop.length ? null : M.clash(legs, sure, told, t);
    if (clash === "odds") stop.push("The slip’s total is " + american(dec) + ", and these legs make " + american(made) + ". Check the legs and their prices.");
    else if (clash && !no.length) stop.push(cannot(clash, sure.stake, dec, told.payout, t) + " Check the payout, the odds, the stake and the offer.");
    var why = legs.some(tooLong) ? "No chance: " + legs.filter(tooLong).map(function (l) { return l.side; }).join(" and ") + " is longer than +100, which this page does not judge." : null;
    var source = why ? "old" : legs.length && legs.every(function (l) { return l.market != null; }) ? "market" : legs.length && legs.every(function (l) { return l.dk != null; }) ? "dk" : "old";
    var k = stop.length ? { legs: legs, source: "old", worth: null }
      : no.length ? ticket(legs, Object.assign({}, typedTerms, { boost: 0, maxStake: null, maxExtra: null, maxWin: null }), source, { dec: told.dec, stake: told.stake })
      : ticket(legs, typedTerms, source, told);
    k.t = typedTerms; k.stop = stop; k.no = no; k.why = why; k.changed = changed;
    k.confirmed = !stop.length && !no.length && told.dec != null && told.payout != null && told.stake != null;
    return k;
  }
  // Why the offer as typed cannot have paid that, for the slip and for a bet written down later.
  function cannot(clash, stake, dec, payout, t) {
    var s = M.share(stake, dec, payout, t), most = " can pay on this ticket, " + usd(s.worked) + ".";
    return clash === "under" ? "The payout, " + usd(payout) + ", is less than this ticket pays with no boost, " + usd(stake * dec) + "."
      : "The slip’s payout, " + usd(payout) + ", is more than this offer" + most + (clash === "extra" ? " The boost adds at most " + usd(t.maxExtra) + ", and this would need " + usd(s.extra) + "."
        : clash === "win" ? " It wins at most " + usd(t.maxWin) + " in all, and this would be " + usd(payout - stake) + "." : "");
  }
  function slipIn() {
    var v = split(slip.odds, "+");
    return "<h2>Your slip</h2>" + '<p class="of-note">Put in what DraftKings shows before you place it. Tap + on a side above to change the legs.</p>' +
      '<div class="of-slip-legs"></div><div class="of-grid is-three"><label class="of-field"><span>Stake $</span><input id="of-slip-stake" data-of-slip="stake" type="text" inputmode="decimal" autocomplete="off" value="' + esc(slip.stake) + '"></label>' +
      '<label class="of-field"><span>Total odds before boost</span>' + signed("of-slip-odds", 'data-of-slip="odds" data-signed', v[0], v[1], "", "Total odds before the boost") + "</label>" +
      '<label class="of-field"><span>Payout with boost $</span><input id="of-slip-payout" data-of-slip="payout" type="text" inputmode="decimal" autocomplete="off" value="' + esc(slip.payout) + '"></label></div>' +
      '<p class="of-note">The payout is the whole amount you get back, stake included.</p><div class="of-slip-out"></div>';
  }
  function slipOut(k, undone) {
    var note = (slip.note ? '<p class="of-warn" role="status">' + esc(slip.note) + "</p>" : "") + (undone ? '<p class="of-note" data-undone>You have not tapped Done entering prices. If you save this offer now, your journal has no counted comparison for it.</p>' : ""), passed = '<button type="button" class="of-btn is-quiet" data-of="declined">I passed on this offer</button>';
    if (!k || !k.legs) return note + '<div class="of-row">' + passed + "</div>";
    var warn = function (x) { return '<p class="of-warn">' + esc(x) + "</p>"; }, blocked = k.stop.length || k.no.length;
    return note + '<article class="of-card" data-ticket="slip" data-evidence="estimate">' + (k.legs.length ? legList(k) : "") + reading(k.worth, k.no.length ? "unfit" : null) +
      k.stop.map(warn).join("") + (k.no.length ? warn("Does not fit the offer: " + k.no.join("; ") + ".") : "") +
      (k.stop.length ? "" : (k.worth ? '<p class="of-source">' + sourceWords(k) + "</p>" : '<p class="of-source">' + (k.why ? esc(k.why) : k.legs.length ? "No chance: both sides of every game need a current price." : "No legs chosen, so there is no chance to give. This is what the slip pays and needs.") + "</p>") +
        (k.no.length ? plainFacts(k) : facts(k, k.t))) + exposure(k.legs) + "</article>" +
      '<div class="of-row"><button type="button" class="of-btn is-main" data-of="used"' + (blocked ? " disabled" : "") + ">I placed this bet</button>" + passed + "</div>" +
      '<p class="of-note">' + (blocked ? "It cannot be saved like this. Correct the slip or the offer above. If you did place it, “I used it” in the journal below takes the slip’s own numbers."
        : k.confirmed ? "Saves the stake, odds and payout you typed." : "Without the stake, total odds and payout off your slip it is saved as used with its amounts not confirmed, and is in no dollar total until you type them.") + "</p>";
  }

  // ---- the journal
  function results3(attrs, list, on) {
    return '<span class="of-three">' + list.map(function (r) { return '<button type="button" ' + attrs + ' data-result="' + r[0] + '" aria-pressed="' + (on === r[0]) + '">' + r[1] + "</button>"; }).join("") + "</span>";
  }
  function split2(m) { return m.own == null ? "" : " (" + gain(m.own) + " from the ticket, " + gain(m.promo) + " from the boost)"; }
  function savedTicket(e, name, k) {
    var r = J.outcome(e, k), m = J.paper(e, k);
    return "<p><b>" + name + ":</b> " + esc(k.legs.map(function (l) { return l.side + " " + R().signed(l.american); }).join(" + ")) + ". " + usd(k.stake) + " to get back " + usd(k.payout) + ", " + pct(k.p) + " to win, expected " + gain(k.ev) + " (" + gain(k.evOff) + " with the allowance). " +
      (r === "reduced" ? "A game was called off, so it is not counted, win or lose." : m ? "Would have made " + gain(m.profit) + split2(m) + "." : "Not settled: every game has to be marked.") + "</p>";
  }
  function whose(s) { return s.source === "market" ? "independent prices" : "DraftKings’ prices only"; }
  // The three numbers off the slip, for a bet written down afterwards or saved without them.
  // THE TEAMS ON THE SLIP GO WITH IT when they make the odds typed (2026-12-24). A slip the
  // offer does not take cannot be saved above, and was sent here, where the bet was kept with
  // no teams: nothing then knew that its games were on another day, and the boost was
  // credited all the same.
  function slipLegs(e, dec) {
    if (e.actual || e.id !== active || !slip.keys.length) return [];
    var by = {}, now = Date.now();
    games(now).forEach(function (g) { legsOf(g, now).forEach(function (l) { by[l.key] = l; }); });
    var legs = slip.keys.map(function (k) { return by[k]; });
    return legs.every(Boolean) && (dec == null || !M.clash(legs, null, { dec: dec })) ? legs : [];
  }
  function amounts(e) {
    var on = slipLegs(e);
    var had = open.lateBad && open.lateBad.id === e.id ? open.lateBad : { sign: "+", odds: "", payout: "", stake: "" };       // what was typed, after a save that was refused
    return '<div class="of-grid is-three" data-late><label class="of-field"><span>Stake $</span><input data-late-stake type="text" inputmode="decimal" autocomplete="off" value="' + esc(had.stake) + '"></label><label class="of-field"><span>Total odds before boost</span>' + signed("of-late-odds", "data-late-odds", had.sign, had.odds, "", "Total odds before the boost") + "</label>" +
      '<label class="of-field"><span>Payout with boost $</span><input data-late-payout type="text" inputmode="decimal" autocomplete="off" value="' + esc(had.payout) + '"></label></div>' +
      '<p class="of-note">Off the bet in DraftKings. The payout is the whole amount, stake included.' + (on.length ? " If these odds are " + esc(M.listed(on.map(function (l) { return l.side + " " + R().signed(l.american); }))) + ", the teams on your slip are kept with it." : "") + "</p>" + (had.why ? '<p class="of-warn">' + esc(had.why) + "</p>" : "") + '<button type="button" class="of-btn" data-of="wrote">Save these amounts</button>';
  }
  // Amounts that do not fit the offer are asked about once, never entered without a word. The
  // slip can still be right and the offer mistyped, so the second tap takes them.
  function doubt(e, bet) {
    var t = e.terms, out = [], open = Object.assign({}, t, { maxStake: null }), legs = e.actual ? e.actual.legs : bet.legs, paid = M.share(bet.stake, bet.dec, bet.payout, open);
    if (M.clash(legs.map(function (l) { return { dec: R().toDecimal(l.american) }; }), null, { dec: bet.dec })) out.push("the legs saved with this bet do not make " + american(bet.dec));
    if (paid.clash) out.push(cannot(paid.clash, bet.stake, bet.dec, bet.payout, open).replace(/\.$/, "").replace(/^The/, "the"));
    else if (paid.short) out.push("these terms work out to " + usd(paid.worked) + " back, not " + usd(bet.payout));
    // What the offer says of the teams themselves: their day, sport, number and odds.
    out = out.concat(M.misfit(legs.map(function (l) { return Object.assign({ dec: R().toDecimal(l.american) }, l); }), bet.dec, Object.assign({}, t, { total: null })).map(function (x) { return (/^(needs|takes) /.test(x) ? "the offer " : "") + x; }));
    if (t.maxStake != null && bet.stake > t.maxStake + 0.004) out.push("the offer takes at most " + usd(t.maxStake));
    if (t.total != null && bet.dec < R().toDecimal(t.total) - 1e-9) out.push("the offer needs " + R().signed(t.total) + " or more");
    return out.length ? "Check this first: " + out.join("; ") + ". If the slip really says it, tap Save again" + (M.split(bet.stake, bet.dec, bet.payout, t, legs).clash ? ": the bet is kept as it was paid, with nothing said about how much of it the boost was." : ".") : null;
  }
  function entryBody(e, now) {
    var s = e.suggestion, a = e.actual, out = '<p class="of-entry-terms">' + esc(said_terms(e.terms)) + "</p>", status = J.status(e, now);
    out += '<section data-evidence="hypothetical"><h4>What the calculator said ' + SP.evidence.tag("hypothetical") + "</h4>";
    var seen = e.latest, last = !seen ? "" : esc(clock(Date.parse(seen.at))) + ", from " + whose(seen) + ": " + esc(seen.best.legs.map(function (x) { return x.side + " " + R().signed(x.american); }).join(" + ")) + ", expected " + gain(seen.best.ev);
    if (!J.final(s) && e.began) {
      out += '<p data-unfinished><b>Not finished, so nothing is counted.</b> Prices were typed, the first at ' + esc(clock(Date.parse(e.began))) + ", and Done entering prices was " + (status === "open" ? "not tapped yet." : "never tapped.") + (seen ? " The last preview, " + last + ". It is not settled and is in no total." : "") + "</p>";
    } else if (!s) out += "<p>Nothing before the offer ended.</p>";
    else if (s.kind !== "ticket") out += "<p>" + (s.kind === "old" ? "No estimate: no current prices were typed in." : esc((s.kind === "none" ? "No ticket found. " : "") + s.why)) + " (" + esc(clock(Date.parse(s.at))) + ")" + (s.by === "done" ? " This is the answer that counts." : "") + "</p>" + (seen ? '<p class="of-note" data-latest>Its last answer, from ' + last + ". Kept to look back at. It is not settled and is in no total.</p>" : "");
    else {
      out += '<p class="of-note">' + (s.by === "done" ? "Its answer when you tapped Done entering prices, at " : "Its first answer, from ") + esc(clock(Date.parse(s.at))) + ", before " + (e.terms.expires != null && Date.parse(s.lock) === e.terms.expires ? "the offer ended" : "its first game") + ", from " + whose(s) + (s.from ? " in " + s.from + " of " + plural(s.of, "game") : "") + ". This is the one that counts.</p>" +
        savedTicket(e, "Highest value among those checked", s.best) + (s.simpler ? savedTicket(e, "Simpler", s.simpler) : "");
      out += '<ul class="of-settle">' + J.legs(e).map(function (l) {
        return "<li><span><b>" + esc(l.side) + "</b> " + (l.at_home ? "vs " : "@ ") + esc(l.opponent) + "</span>" + (Date.parse(l.start) <= now ? results3('data-of="mark" data-key="' + esc(l.key) + '"', [["won", "Won"], ["lost", "Lost"], ["void", "Off"]], e.results[l.key])
          : '<span class="of-note">starts ' + esc(clock(Date.parse(l.start))) + "</span>") + "</li>";
      }).join("") + "</ul>";
      if (seen) out += '<p class="of-note" data-latest>Its last answer before then, from ' + last + ". Kept to look back at. It is not settled and is in no total.</p>";
    }
    out += J.conflicts(e).map(function (c) { return '<p class="of-warn" data-conflict>When you restored a file, ' + esc(c) + ".</p>"; }).join("") + "</section>";
    if (a && !a.confirmed) {
      out += '<section data-evidence="estimate" data-unconfirmed><h4>What you bet ' + SP.evidence.tag("estimate") + "</h4><p><b>Amounts not confirmed.</b> " + (a.legs.length ? esc(a.legs.map(function (l) { return l.side + " " + R().signed(l.american); }).join(" + ")) + ". " : "") +
        "This page worked out " + usd(a.stake) + " at " + american(a.dec) + " to get back " + usd(a.payout) + ". That was not read off your slip, so it is in no total and cannot be settled. Type what DraftKings accepted.</p>" + amounts(e) + "</section>";
    } else if (a) {
      var m = J.bet(e);
      out += '<section data-evidence="yours"><h4>What you bet <span class="ev" data-kind="yours">Your bet</span></h4><p>' + (a.legs.length ? esc(a.legs.map(function (l) { return l.side + " " + R().signed(l.american); }).join(" + ")) + ". " : "") +
        usd(a.stake) + " at " + american(a.dec) + " before the boost, to get back " + usd(a.payout) + ", as your slip showed. Entered " + esc(clock(Date.parse(a.at))) + ".</p>" +
        results3('data-of="settle"', [["won", "Won"], ["lost", "Lost"], ["refunded", "Refunded"], ["other", "Other"]], open["other:" + e.id] ? "other" : a.result) +
        (open["other:" + e.id] ? '<div class="of-other"><label class="of-field"><span>Amount you got back $</span><input id="of-back-' + e.id + '" type="text" inputmode="decimal" autocomplete="off" value="' + (a.returned == null ? "" : a.returned) + '"></label><button type="button" class="of-btn" data-of="other">Save</button></div>' : "") +
        (m ? "<p>" + gain(m.profit) + split2(m) + ", " + gain(m.profit / m.stake) + " per $1." + (m.own == null ? " What came from the boost cannot be told apart" + (a.result !== "won" ? "." : m.clash === "odds" ? ": the legs saved with this bet do not make its odds." : ": the offer as you entered it " + (m.clash === "terms" || m.clash === "stake" ? "does not take this bet." : "cannot have paid this.")) : "") + "</p>" : '<p class="of-note">Not settled yet.</p>') + "</section>";
    }
    // A bet placed in the app and written down afterwards, perhaps after the offer ended.
    // Without this the only word left for it would be "expired".
    if (!a && open["late:" + e.id]) out += '<section data-evidence="yours"><h4>What you bet <span class="ev" data-kind="yours">Your bet</span></h4>' + amounts(e) + "</section>";
    var acts = [];
    if (status === "open" && e.id !== active) acts.push(["resume", "Work on it again"]);
    if (status === "open" || (status === "expired" && e.status === "open")) acts.push(["pass", "I passed on it"]);
    if (e.status === "open") acts.unshift(["late", "I used it"]);
    if (e.status === "open" && status === "open" && e.terms.expires == null) acts.push(["lapse", "It expired"]);
    if (!a && e.status !== "open") acts.push(["reopen", "Undo " + e.status]);
    acts.push(["remove", open["remove:" + e.id] ? "Tap again to remove" : "Remove"]);
    return out + '<div class="of-row">' + acts.map(function (x) { return '<button type="button" class="of-btn is-quiet" data-of="' + x[0] + '">' + x[1] + "</button>"; }).join("") + "</div>";
  }
  function money(label, kind, tag, x, extra) {
    var lead = '<div data-evidence="' + kind + '">' + tag + (label ? " <b>" + label + ":</b> " : " ");
    if (!x.n) return lead + "none settled yet." + extra + "</div>";
    return lead + x.n + " settled, " + usd(x.stake) + " staked, <b>" + gain(x.profit) + "</b>, " + gain(x.profit / x.stake) + " per $1." +
      (x.unsplit === x.n ? "" : " From the tickets " + gain(x.own) + ", from the boosts " + gain(x.promo) + "." + (x.unsplit ? " " + x.unsplit + " could not be split." : "")) + extra + "</div>";
  }
  function journalPart(now) {
    var s = J.summary(now), b = J.load(), shown = b.entries.slice().sort(function (x, y) { return x.saved_at < y.saved_at ? 1 : -1; });
    var most = open.all ? shown.length : 20, c = s.count;
    var out = '<details class="of-fold of-journal" data-fold="journal"' + (open.journal ? " open" : "") + '><summary>Your offer journal <span class="bet-count">' + plural(s.offers, "offer") + (J.complete() ? " entered" : " on this page") + "</span></summary>";
    if (J.trouble()) out += '<p class="of-warn">' + esc(J.trouble()) + "</p>";
    if (s.unread) out += '<p class="of-warn" data-unread>' + plural(s.unread, "saved offer") + " could not be read by this version of the page. " + (s.unread === 1 ? "It is kept as it is, goes" : "They are kept as they are, go") + " into every export, and " + (s.unread === 1 ? "is" : "are") + " in no number here.</p>";
    out += '<p class="of-note">Private. It is kept in this browser and sent nowhere. Safari can delete a site’s saved data, after about a week without a visit for example, so export it. ' +
      (s.exported_at ? "Last export: " + esc(clock(Date.parse(s.exported_at))) + "." : s.offers ? "<b>Never exported.</b>" : "") + "</p>";
    if (s.offers) {
      out += '<div class="of-sum"><p>' + plural(s.offers, "offer") + " you entered: " + c.used + " used, " + c.declined + " declined, " + c.expired + " expired, " + c.open + " open." +
        (s.none ? " " + s.none + " ended with no ticket found." : "") + (s.old ? " " + s.old + " had no current prices." : "") + (s.unfinished ? " <b>" + s.unfinished + " with prices typed and Done never tapped</b>, so nothing is counted for " + (s.unfinished === 1 ? "it" : "them") + "." : "") + (s.uncovered ? " " + s.uncovered + " in a sport not covered here." : "") + (s.removed ? " " + s.removed + " removed." : "") +
        " Offers you got and did not enter are not in any number here.</p>" +
        money("", "yours", '<span class="ev" data-kind="yours">Your bets</span>', s.bets, (s.waiting ? " " + s.waiting + " waiting." : "") + (s.unconfirmed ? " " + s.unconfirmed + " used with amounts not confirmed, in no dollar figure here." : "") + (s.betSets && s.betSets < s.bets.n ? " They rest on " + plural(s.betSets, "separate set") + " of games." : "")) +
        money("First finished comparison of each offer","hypothetical", SP.evidence.tag("hypothetical"), s.paper, (s.unsettled ? " <b>" + s.unsettled + " not settled</b> and in no figure here" + (s.due ? ", " + s.due + " of them with a game that has started or passed and no result marked" : ", none of whose games has started") + "." : "") + (s.paperSets && s.paperSets < s.paper.n ? " They rest on " + plural(s.paperSets, "separate set") + " of games, because tickets that share a game win and lose together." : "") +
          (s.repeats ? " " + plural(s.repeats, "repeat") + " of a ticket already counted left out." : "") + (s.reduced ? " " + s.reduced + " left out for a game called off, win or lose." : "")) +
        (s.bets.n + s.paper.n ? '<p class="of-note">A few tickets say nothing about whether this works. Most lose even when the numbers are right.</p>' : "") + "</div>";
    }
    out += '<div class="of-row"><button type="button" class="of-btn" data-of="export"' + (s.offers || s.unread ? "" : " disabled") + '>Export</button><label class="of-btn">Restore<input type="file" accept=".json,application/json" data-of-file hidden></label></div><p class="of-said" role="status">' + esc(said) + "</p>";
    out += shown.slice(0, most).map(function (e) {
      var st = J.status(e, now);
      return '<details class="of-entry" data-entry="' + esc(e.id) + '" data-fold="e:' + esc(e.id) + '"' + (open["e:" + e.id] ? " open" : "") + '><summary><span class="of-status" data-status="' + st + '">' + st + "</span> " + esc(clock(Date.parse(e.saved_at))) + " · " + points(e.terms.boost) + "% boost, " + usd(e.terms.stake) + "</summary>" + (open["e:" + e.id] ? entryBody(e, now) : "") + "</details>";
    }).join("");
    if (shown.length > most) out += '<button type="button" class="of-btn is-quiet" data-of="all">Show all ' + shown.length + "</button>";
    return out + "</details>";
  }

  function helpPart() {
    return '<details class="of-fold" data-fold="help"' + (open.help ? " open" : "") + '><summary>How this works</summary><dl class="bet-help-list">' + [
      ["Estimated chance", "a book’s two prices for a game with its margin taken out. For a parlay the legs’ chances are multiplied, which is right only when the games have nothing to do with each other. That is why it never puts two sides of one game on a ticket."],
      ["Independent or DraftKings only", reference() + "’s chance is a second opinion on DraftKings’ price. A chance from DraftKings’ own prices is not: it can only say how the boost compares with DraftKings’ margin."],
      ["Highest among tickets checked", "it tries every ticket with the fewest legs allowed, one more and two more, and says which. A ticket with more legs could be worth more and is not looked at."],
      ["Expected profit", "the average over many tickets like this one, if the chances are right. Any one ticket wins its full amount or loses the stake."],
      ["Points off each leg", "the same sum with " + points(allowance()) + " points taken off every leg’s chance. It shows how much the answer leans on them. It is not a likely range and does not show the offer makes money."],
      ["Lowest total odds", "read as the ticket’s odds before the boost."],
      ["Legs", "up to +100. The stake is the smaller of yours and the offer’s limit, and every limit you typed is in the choice of ticket."],
      ["What the journal counts", "the first finished comparison of each offer. When this page’s own prices are current it is finished by itself. When you type them it is a preview until you tap Done entering prices, so it does not matter which game you typed first. A ticket is settled once every game in it is marked. A game called off takes the ticket out, win or lose. Your own bets count only with the stake, odds and payout off your slip."],
      ["Picks", "the Winners list, the only place a bet is recommended. Its answer on a leg is about that leg as a single bet, not about this offer."],
      ["Not here", "bonus bets, same-game parlays, legs longer than +100, and boosts that change a bet’s odds themselves."]
    ].map(function (x) { return "<dt>" + esc(x[0]) + "</dt><dd>" + esc(x[1]) + "</dd>"; }).join("") + "</dl></details>";
  }

  // ---------------------------------------------------------------- drawing
  // A part is redrawn only when its words change, and never while a finger is down: a
  // button replaced between the press and the tap loses the tap (found on Bets,
  // 2026-11-10). The fields someone types in are never redrawn by typing.
  var held = false, owed = false, timer = null;
  function paint(name, html) {
    var el = root.querySelector('[data-part="' + name + '"]');
    if (!el || painted[name] === html) return;
    painted[name] = html;
    el.innerHTML = html;
  }
  function gamesList(r, now) {
    var box = root.querySelector('[data-part="games"]'), list = box.querySelector(".of-games");
    if (!checking.length) loaded = false;
    if (!loaded) [r.best, r.simpler].forEach(function (k) { if (k) k.legs.forEach(function (l) { if (checking.indexOf(l.game) < 0) checking.push(l.game); }); });
    var by = {}; r.all.forEach(function (g) { by[g.key] = g; });
    checking = checking.filter(function (k) { return by[k]; });
    if (!r.games.length && !checking.length) { box.innerHTML = ""; return; }
    if (!list) {
      box.innerHTML = '<h2>Prices now</h2><p class="of-note">A chance needs both sides of a game, read in the last 15 minutes. Type what DraftKings shows, or tap Still the same.</p><ul class="of-games"></ul><div class="of-more"></div><div class="of-done"></div>';
      list = box.querySelector(".of-games");
      painted.more = painted.done = null;
    }
    // A copy of the list, because `children` closes up as rows leave it: with two games that
    // began at the same minute the second was stepped over, and its row, with no game behind
    // it, stopped the whole refresh. The page then kept an answer from before kickoff until
    // the next tap (found 2026-12-24, five games at 1 PM).
    [].slice.call(list.children).forEach(function (li) { if (checking.indexOf(li.dataset.game) < 0) li.remove(); });
    checking.forEach(function (k) { if (![].some.call(list.children, function (li) { return li.dataset.game === k; })) list.insertAdjacentHTML("beforeend", gameRow(by[k], now)); });
    [].forEach.call(list.children, function (li) {
      var g = by[li.dataset.game], s = gameState(g, now), p = li.querySelector(".of-game-state");
      if (p.textContent !== s[1]) p.textContent = s[1];
      p.dataset.state = s[0];
      [].forEach.call(li.querySelectorAll(".of-add"), function (b) {
        var key = g.key + ":" + b.closest("[data-side]").dataset.side, on = slip.keys.indexOf(key) >= 0;
        b.hidden = !on && legsOf(g, now).some(function (l) { return l.key === key && tooLong(l); });
        b.setAttribute("aria-pressed", on); b.textContent = on ? "✓" : "+";
      });
    });
    var rest = r.games.filter(function (g) { return checking.indexOf(g.key) < 0; }), more = box.querySelector(".of-more");
    var html = !rest.length ? "" : '<details class="of-fold" data-fold="more"' + (open.more ? " open" : "") + "><summary>Add another game <span class=\"bet-count\">" + rest.length + '</span></summary><div class="of-pick">' + rest.map(function (g) {
      return '<button type="button" data-of="game" data-game="' + esc(g.key) + '"><b>' + esc(g.sides[0].side + " @ " + g.sides[1].side) + "</b> " + esc(R().signed(g.sides[0].american) + " / " + R().signed(g.sides[1].american)) + "<small>" + esc(g.label + " · " + clock(g.start)) + "</small></button>";
    }).join("") + "</div></details>";
    if (painted.more !== html) { painted.more = html; more.innerHTML = html; }
  }
  // DONE ENTERING PRICES. Until it is tapped the answer below is a preview and the journal
  // counts nothing (2026-12-24, the owner's reviewer: four games typed in another order
  // counted another ticket). It waits for every game that was started, because one left at
  // one price, or read 16 minutes ago, is silently not in the comparison.
  function doneBox(e, r) {
    var s = e.suggestion;
    if (J.final(s)) return s.by !== "done" ? "" : '<p class="of-note" data-finished>Done at ' + esc(clock(Date.parse(s.at))) + ", from " + plural(s.from || 0, "game") + ". That comparison is the one your journal counts. Prices typed now change the answer below and not that one.</p>";
    // Typed before, and gone: old prices are never put back, but that he began is not forgotten.
    if (!r.hand.length) return e.began ? '<p class="of-note" data-began>You typed prices for this offer, the first at ' + esc(clock(Date.parse(e.began))) + ", and did not finish. They are not kept: type what DraftKings shows now.</p>" : "";
    var names = r.wait.map(function (g) { return g.sides[0].side + " @ " + g.sides[1].side; });
    return '<button type="button" class="of-btn is-main" data-of="finish"' + (names.length ? " disabled" : "") + '>Done entering prices</button><p class="of-note">' + (names.length ? "First finish " + esc(names.join(", ")) + ": both sides, read in the last 15 minutes. " : "") +
      "The answer below is a preview" + (r.from ? " from " + plural(r.from, "game") : "") + ". Your journal counts nothing for this offer until you tap this, and then keeps the first answer, even if no ticket is found.</p>";
  }
  function refresh() {
    clearTimeout(timer); timer = null;
    if (!root || !root.querySelector(".offer")) return;
    if (held) { owed = true; return; }
    owed = false;
    var now = Date.now(), e = offer();
    if (e && J.status(e, now) !== "open") { active = null; e = null; ownDay(); saidTop = "That offer has ended. It is in your journal."; remember(); }
    paint("terms", termsPart(now));
    if (!e) { ["games", "results", "slip"].forEach(function (p) { root.querySelector('[data-part="' + p + '"]').innerHTML = ""; painted[p] = painted.more = painted.done = painted.slipOut = null; }); }
    else {
      var r = work(e.terms, now), k = null;
      last = r;
      J.freeze(e.id, answer(r), now);
      e = J.get(e.id);
      gamesList(r, now);
      var tap = root.querySelector(".of-done"), words = doneBox(e, r);
      if (tap && painted.done !== words) { painted.done = words; tap.innerHTML = words; }
      paint("results", resultsPart(r) + keptWords(e, r, now));
      if (!root.querySelector(".of-slip-out")) root.querySelector('[data-part="slip"]').innerHTML = slipIn();
      k = drawn = mySlip(e.terms, now);
      var html = slipOut(k, !!e.began && !J.final(e.suggestion)), box = root.querySelector(".of-slip-out");
      if (painted.slipOut !== html) { painted.slipOut = html; box.innerHTML = html; }
    }
    paint("journal", journalPart(now));
    paint("help", helpPart());
    // Last: giving the journal the answer and reading it for the list are where trouble is found.
    paint("said", (saidTop && '<p class="of-said" role="status">' + esc(saidTop) + "</p>") + (J.trouble() ? '<p class="of-warn" role="status">' + esc(J.trouble()) + "</p>" : ""));
    announce();
  }
  // Tells the Parlay section when the offer in hand is another one, or has other terms.
  // Or when a price or a slip figure was typed, which can take a verified answer away.
  function announce() {
    var e = offer(), key = JSON.stringify([active, entered, e && e.terms, typed, slip.keys, slip.stake, slip.odds, slip.payout]);
    if (key !== told) { told = key; document.dispatchEvent(new Event("offers:terms")); }
    // An offer that was not saved does not put the calculator away: that is where it is said.
    if (worked) { worked = false; if (!J.unsaved()) document.dispatchEvent(new Event("offers:worked")); }
  }
  // The journal counts the first finished comparison. When the one on screen is another, say so.
  function keptWords(e, r, now) {
    var s = e && e.suggestion;
    if (!J.final(s)) return "";
    if (s.kind !== "ticket") return r.kind === "ticket" ? '<p class="of-note" data-first>Your journal counts your comparison at ' + esc(clock(Date.parse(s.at))) + ", when no ticket was found. This newer answer is kept beside it and not counted.</p>" : "";
    if (J.locked(e, now)) return '<p class="of-warn">A game in the first ticket named for this offer has begun, so your journal has stopped. This newer answer is not saved.</p>';
    return r.kind === "ticket" && !J.same(s, { kind: "ticket", source: r.source, best: stored(r.best), simpler: stored(r.simpler) })
      ? '<p class="of-note" data-first>Your journal counts the first finished comparison for this offer, at ' + esc(clock(Date.parse(s.at))) + " from " + whose(s) + ": " + esc(s.best.legs.map(function (l) { return l.side; }).join(" + ")) + ". This newer one is kept beside it and not counted.</p>" : "";
  }
  var last = null;
  function soon() { clearTimeout(timer); timer = setTimeout(refresh, 250); }

  function render(d, el) {
    data = d; root = el;
    logos = SP.sport ? SP.sport.teamMarks(d || {}) : logos;
    painted = {};
    root.innerHTML = '<div class="offer"><p class="of-note">Works out one DraftKings profit boost in dollars. An estimate, never a recommendation.</p>' +
      ["said", "terms", "games", "slip", "results", "journal", "help"].map(function (p) { return '<section class="of-part" data-part="' + p + '"></section>'; }).join("") + "</div>";
    refresh();
  }

  // ---------------------------------------------------------------- taps and typing
  var worked = false, told = "", drawn = null;
  function ownDay() { if (form.day !== "any") form.day = "soonest"; }       // a date tapped is for one correction
  function reset() { ownDay(); drawn = null; typed = {}; signs = {}; checking = []; loaded = false; slip = blankSlip(); open.edit = false; painted.slipOut = painted.done = null; var s = root.querySelector('[data-part="slip"]'); if (s) s.innerHTML = ""; }
  function toTop(sel) { var el = root.querySelector(sel); if (el) el.scrollIntoView({ block: "start" }); }
  function setPrice(row, input, now) {
    var side = input.closest("[data-side]").dataset.side, g = row.dataset.game, sign = input.parentNode.querySelector(".of-sign").textContent;
    var bare = split(input.value, null), v = M.odds((bare[0] || sign) + bare[1]);
    if (bare[0] && bare[0] !== sign) input.parentNode.querySelector(".of-sign").textContent = bare[0];     // someone typed the sign itself
    if (/[^\d]/.test(input.value) && bare[1]) input.value = bare[1];
    signs[g + "|" + side] = bare[0] || sign;
    typed[g] = typed[g] || {};
    if (v == null) delete typed[g][side]; else typed[g][side] = { american: v, at: now };
  }
  function readSigned(input) {
    var bare = split(input.value, null), sign = input.parentNode.querySelector(".of-sign");
    if (bare[0]) { sign.textContent = bare[0]; input.value = bare[1]; }
    return bare[1] ? sign.textContent + bare[1] : "";
  }

  function submit(now) {
    var t = M.terms(Object.assign({}, form, { day: dayFor(now) })), e = offer();
    errors = t.errors.slice();
    if (!errors.length && t.expires != null && t.expires <= now) errors.push("That offer has already ended, so there is nothing to work out");
    if (errors.length) return;
    if (e && !J.locked(e, now)) { J.correct(e.id, t, now, said_terms(e.terms, true)); checking = []; loaded = false; open.edit = false; }   // the prices already typed still count
    else { active = J.add(t, now); reset(); }
    ownDay();
    saidTop = "";
    entered = day(now);
    remember();
  }
  function download(now) {
    // A file of what is on this page alone is not a backup of the journal, and is not named as one.
    var body = J.exported(now), all = J.complete(), name = "sports-pulse-offers-" + (all ? "" : "this-page-only-") + day(now) + ".json", file = null;
    var words = "Exported " + name + (all ? ". Keep it somewhere private." : ". It has what is on this page, which may not be all that is saved, so it is not counted as an export of your journal.");
    if (!body) { said = "Not exported: this browser would not open the saved journal, so there was nothing to put in a file. Try again."; return; }
    try { file = new File([body], name, { type: "application/json" }); } catch (err) { /* an old browser */ }
    if (file && navigator.canShare && navigator.canShare({ files: [file] })) {      // the iPhone's Save to Files
      said = "";
      navigator.share({ files: [file] }).then(function () { J.kept(now); said = words; }, function () { said = "Not exported: the share sheet was closed."; }).then(refresh);
      return;
    } else {
      var a = document.createElement("a"), url = URL.createObjectURL(new Blob([body], { type: "application/json" }));
      a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
      setTimeout(function () { URL.revokeObjectURL(url); }, 10000);
    }
    J.kept(now);
    said = words;
  }

  var ACT = {
    // The Parlay section takes it from here: it shows the ticket with the boost on it.
    work: function (b, now) { submit(now); if (!errors.length) worked = true; },
    // The form starts from the offer as it is, not from what was typed and left last time.
    edit: function () {
      var e = offer();
      if (e && !open.edit) fill(e.terms);
      open.edit = true; errors = [];
    },
    new: function () { active = null; errors = []; saidTop = ""; form.expires = ""; reset(); remember(); },
    sport: function (b) {
      var v = b.dataset.value, at = form.sports.indexOf(v);
      if (v === "any") form.sports = []; else if (at >= 0) form.sports.splice(at, 1); else form.sports.push(v);
      remember();
    },
    day: function (b) { form.day = b.dataset.value; remember(); },
    sign: function (b, now) {
      var input = b.parentNode.querySelector("input"), row = b.closest("[data-game]");
      b.textContent = b.textContent === "+" ? "−" : "+";
      if (row) setPrice(row, input, now);
      else if ("lateOdds" in input.dataset) return;
      else if (input.dataset.ofTerm) { form[input.dataset.ofTerm] = readSigned(input); remember(); }
      else putSlip("odds", readSigned(input), now);
    },
    // Both sides as this page last read them, seen again by the owner now.
    same: function (b, now) {
      var li = b.closest("[data-game]"), g = games(now).filter(function (x) { return x.key === li.dataset.game; })[0];
      if (!g) return;
      var all = legsOf(g, now);
      typed[g.key] = {};
      all.forEach(function (l) { typed[g.key][l.side] = { american: l.american, at: now }; });
      li.outerHTML = gameRow(g, now);
    },
    leg: function (b) {
      var key = b.closest("[data-game]").dataset.game + ":" + b.closest("[data-side]").dataset.side, at = slip.keys.indexOf(key);
      if (at >= 0) slip.keys.splice(at, 1); else slip.keys.push(key);
      slip.note = "";
    },
    game: function (b) { checking.push(b.dataset.game); },
    // Worked out again on the tap, and counted only if it is what was on screen: a price typed
    // a moment ago, or a game that has just begun, can change it. Then the tap only shows it.
    finish: function (b, now) {
      var e = offer(), r = e && work(e.terms, now), was = last;
      if (!r || !r.hand.length || r.wait.length || !was || !J.same(answer(was, true), answer(r, true)) || was.from !== r.from) return;
      if (J.freeze(e.id, answer(r, true), now)) open.more = false;
    },
    use: function (b) {
      var k = last && last[b.dataset.ticketId];
      if (!k) return;
      slip.keys = k.legs.map(function (l) { return l.key; }); slip.note = "";
      setTimeout(function () { toTop('[data-part="slip"]'); }, 0);
    },
    used: function (b, now) {
      var e = offer(), k = e && mySlip(e.terms, now);
      // Looked at again here: a game can begin between the last redraw and the tap, and then
      // what would be saved is not what was on screen.
      if (!k || k.changed || !k.paid || k.stop.length || k.no.length) return;
      var ok = J.decide(e.id, "used", { legs: k.legs, dec: k.paid.dec, stake: k.paid.stake, payout: k.paid.payout, confirmed: k.confirmed }, now);
      done(ok, e.id, k.confirmed ? "Saved as used." : "Saved as used. Its amounts are not confirmed yet.");
    },
    declined: function (b, now) { var e = offer(); if (e) done(J.decide(e.id, "declined", null, now), e.id, "Saved as declined."); },
    export: function (b, now) { download(now); },
    all: function () { open.all = true; },
    resume: function (b) { active = b.entry.id; entered = day(Date.parse(b.entry.saved_at)); fill(b.entry.terms); saidTop = ""; reset(); remember(); setTimeout(function () { toTop('[data-part="terms"]'); }, 0); },
    pass: function (b, now) { J.decide(b.entry.id, "declined", null, now); if (active === b.entry.id) { active = null; reset(); remember(); } },
    lapse: function (b, now) { J.decide(b.entry.id, "expired", null, now); if (active === b.entry.id) { active = null; reset(); remember(); } },
    late: function (b) { open["late:" + b.entry.id] = !open["late:" + b.entry.id]; open.lateBad = null; },
    wrote: function (b, now) {
      var box = b.parentNode.querySelector("[data-late]"), o = box.querySelector("[data-late-odds]"), v = split(o.value, o.parentNode.querySelector(".of-sign").textContent);
      var wrote = { sign: v[0], odds: v[1], payout: box.querySelector("[data-late-payout]").value, stake: box.querySelector("[data-late-stake]").value };
      var dec = R().toDecimal(M.odds(v.join(""))), bet = { legs: dec ? slipLegs(b.entry, dec) : [], dec: dec, stake: M.money(wrote.stake), payout: M.money(wrote.payout), confirmed: true };
      var id = b.entry.id, whole = bet.dec && bet.stake > 0 && bet.payout > bet.stake, typedNow = JSON.stringify([bet.dec, bet.stake, bet.payout, bet.legs.map(function (l) { return l.key; })]), before = open.lateBad;
      wrote.id = id; wrote.asked = whole ? typedNow : null;
      wrote.why = !whole ? "All three are needed, and the payout must be more than the stake." : before && before.id === id && before.asked === typedNow ? null : doubt(b.entry, bet);
      open.lateBad = wrote.why ? wrote : null;
      if (wrote.why || !(b.entry.actual ? J.confirm(id, bet, now) : J.decide(id, "used", bet, now))) return;
      open["late:" + id] = false;
      if (active === id) { active = null; reset(); remember(); }
    },
    reopen: function (b, now) { J.reopen(b.entry.id, now); },
    remove: function (b, now) {
      var k = "remove:" + b.entry.id;
      if (!open[k]) { open[k] = true; return; }
      J.remove(b.entry.id, now);
      if (active === b.entry.id) { active = null; reset(); remember(); }
    },
    mark: function (b, now) { J.mark(b.entry.id, b.dataset.key, b.dataset.result, now); },
    settle: function (b, now) {
      var k = "other:" + b.entry.id, was = b.entry.actual.result, r = b.dataset.result;
      if (r === "other") { open[k] = !open[k]; return; }
      open[k] = false;
      J.settle(b.entry.id, was === r ? null : r, null, now);
    },
    other: function (b, now) {
      var v = M.money(b.closest(".of-other").querySelector("input").value);
      if (v == null) return;
      if (J.settle(b.entry.id, "other", v, now)) open["other:" + b.entry.id] = false;
    }
  };
  function done(ok, id, words) {
    said = !ok ? "That could not be saved." : J.unsaved() ? "Not saved: it is on this page only. Export it before you leave." : words;
    if (!ok) return;
    active = null; reset(); remember();
    open.journal = open["e:" + id] = true;
    setTimeout(function () { toTop('[data-part="journal"]'); }, 0);
  }

  document.addEventListener("pointerdown", function (e) { if (root && root.contains(e.target)) held = true; }, true);
  function release() { held = false; if (owed) refresh(); }
  document.addEventListener("pointerup", function () { if (held) setTimeout(release, 350); }, true);
  document.addEventListener("pointercancel", release, true);
  document.addEventListener("click", function (e) {
    if (!root || !root.querySelector(".offer") || !root.contains(e.target)) return;
    var b = e.target.closest("[data-of]");
    if (!b || b.disabled) return;
    if (b.closest("label")) e.preventDefault();             // a sign button sits in its field's label
    var box = b.closest("[data-entry]");
    b.entry = box ? J.get(box.dataset.entry) : null;
    if (box && !b.entry) return;
    ACT[b.dataset.of](b, Date.now());
    held = false;
    refresh();
  });
  document.addEventListener("input", function (e) {
    if (!root || !root.contains(e.target)) return;
    var x = e.target, d = x.dataset;
    // The fields already show what was typed, so what they would be redrawn as is noted
    // and not drawn: a redraw would take the keyboard away.
    if (d.ofTerm) { form[d.ofTerm] = "signed" in d ? readSigned(x) : x.value; painted.terms = termsPart(Date.now()); remember(); }
    else if ("ofPrice" in d) { setPrice(x.closest("[data-game]"), x, Date.now()); soon(); }
    else if (d.ofSlip) { putSlip(d.ofSlip, "signed" in d ? readSigned(x) : x.value, Date.now()); soon(); }
  });
  document.addEventListener("change", function (e) {
    if (!root || !root.contains(e.target) || !("ofFile" in e.target.dataset) || !e.target.files[0]) return;
    var reader = new FileReader();
    reader.onload = function () {
      var r = J.restore(String(reader.result), Date.now());
      said = r.error || (r.unsaved ? "Not saved, on this page only: " : "Restored: ") + r.added + " added, " + r.updated + " updated, " + r.same + " already here." + (r.conflicts ? " " + plural(r.conflicts, "offer") + " did not agree with the file: what was here is kept, and the offer says how." : "") + (r.unread ? " " + r.unread + " could not be read." : "");
      refresh();
    };
    reader.readAsText(e.target.files[0]);
  });
  document.addEventListener("toggle", function (e) {
    var f = e.target.dataset && e.target.dataset.fold;
    if (!f || !root || !root.contains(e.target) || !!open[f] === e.target.open) return;
    open[f] = e.target.open;
    refresh();
  }, true);
  // Prices run out and games start on a page left open.
  setInterval(function () { if (!document.hidden) refresh(); }, 30000);
  document.addEventListener("visibilitychange", function () { if (!document.hidden) refresh(); });

  // ---------------------------------------------------------------- for the Parlay section
  // The offer in hand, or null. `promo` is its terms the way the boost search reads them
  // (parlay_boost.suggest): the odds and the counts as typed, no dollar figure.
  function current() {
    var e = offer();
    if (!e || J.status(e, Date.now()) !== "open") return null;
    var t = e.terms, put = function (v) { return v == null ? "" : String(v); };
    return { id: e.id, t: t, day: entered, sports: t.sports, name: points(t.boost) + "% boost", words: said_terms(t).split(" · ").slice(1).join(" · "),
             promo: { boost: put(+(100 * t.boost).toFixed(4)), legs: put(t.min), maxlegs: put(t.max), total: put(t.total), floor: put(t.floor) } };
  }
  SP.offers = {
    render: render, active: current,
    edit: function () { var e = offer(); if (e && !J.locked(e, Date.now())) { ACT.edit(); refresh(); } },
    // Off the ticket. The offer stays in the journal, open, to be picked up or passed on there.
    drop: function () { ACT.new(); refresh(); },
    today: function () { entered = day(Date.now()); remember(); refresh(); },
    look: refresh,              // another day was chosen above
    // FOR THE VERIFIED ANSWER (parlay.js, `withdrawn`). The sides of these games whose price,
    // as typed off DraftKings, is not the one this page read and Picks judged. A price the
    // page has read again since is not typed any more (`legsOf`).
    typed: function (keys) {
      var now = Date.now(), out = [];
      if (offer()) games(now).forEach(function (g) {
        if (keys.indexOf(g.key) < 0) return;
        legsOf(g, now).forEach(function (l, i) { if (l.american !== g.sides[i].american) out.push({ key: l.key, was: g.sides[i].american, now: l.american }); });
      });
      return out;
    },
    // What the slip says of an answer for this very ticket, or null. `p` is the chance that
    // answer was given on. `why` is what it has against it, two different things:
    //   clash   figures that cannot go together, do not fit the offer, or pay less than its
    //           odds make. The calculator above refuses these or warns of them, and is the
    //           one judge of it
    //   low     figures it accepts, at a payout not worth the stake at `p`
    // THE PAYOUT IS THE ONE ON THE SLIP (2026-12-24, the owner's reviewer). This compared what
    // the TYPED ODDS work out to with what the exact ones do, to a millionth, and a total is a
    // whole number: +226 for +225.81 made $65.42 and hid a slip paying $65.28, a loss, under
    // BET; +330 for +330.44 made less than the page's own $59.53 and took a good BET away.
    // With no payout typed, the worked-out one is all there is (`typed`). Other teams say
    // nothing. The figures judged come back whatever the answer, so that it can be described
    // by the same ones.
    against: function (keys, p) {
      var k = offer() && drawn;
      if (!k || !k.legs || k.legs.length !== keys.length || !k.legs.every(function (l) { return keys.indexOf(l.key) >= 0; })) return null;
      if (k.stop.length || k.no.length || !k.paid || k.paid.short) return { why: "clash" };
      return { why: M.beats(p, k.paid.payout, k.paid.stake) ? null : "low", payout: k.paid.payout, stake: k.paid.stake, typed: !!k.paid.fromSlip };
    },
    // The parlay on screen, on the slip, with its games listed to be priced again.
    load: function (legs) {
      slip.keys = legs.map(function (l) { return l.key; }); slip.note = "";
      // Any game he has begun to type stays; the parlay's own come first.
      var mine = legs.map(function (l) { return l.game; });
      checking = mine.concat(checking.filter(function (k) { return mine.indexOf(k) < 0 && typed[k]; }));
      loaded = true;
      var list = root && root.querySelector(".of-games");
      if (list) list.innerHTML = "";
      refresh();
    }
  };
})();
