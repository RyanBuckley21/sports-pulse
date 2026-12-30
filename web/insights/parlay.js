/* The Parlay half of the Picks tab (2026-12-24). It answers one question, "what's the
 * suggested parlay?", and holds the one place to change it or put a DraftKings boost on it.
 *
 * THE RULE, the owner's (2026-12-24): of the day's likely winners, one a game, the ticket
 * most likely to win whose whole return is at least 2x the stake (or 3x, or 5x), the stake
 * counted in it. With a boost the same rule, the boost counted in the return and the
 * offer's own terms kept. There is no other knob: not the number of teams, not a model.
 *
 * WHOSE CHANCE. The one on the Winners list, which is the one the decision record grades
 * (prediction_cards.consensus): the average of the other books while DraftKings has not
 * moved, DraftKings' own otherwise. Multiplied, so games are taken as independent.
 *
 * ONLY LIKELY WINNERS ARE SUGGESTED. An underdog can be put on a ticket by hand and is never
 * suggested. A side needs both prices, a start still to come, and nobody unconfirmed.
 *
 * IT IS NOT A BET, and nothing here is green. A parlay pays DraftKings' cut once a leg, so
 * the expected loss is printed in dollars in the same breath as the payout. When too few
 * games are left, or none of their tickets pays enough, it says so and names none. The
 * verified answer to a boost is another question, answered by picks.js under its own
 * heading (`boost`), and the calculator's estimate a third (offers.js), under its own.
 *
 * NO RECORD IS KEPT of what this names. Do not print a result for it: the reference tickets
 * in data/boost_tickets.jsonl are another rule's. */
(function () {
  "use strict";
  var SP = window.SP || (window.SP = {});
  var PAYS = [2, 3, 5], STAKE = 10, SOUND = 2.0;      // past +100 the chances were never checked (tools/devig_calibration.py)
  var pays = 2, own = null, editing = false, panel = false, howOpen = false, note = "", at = null, runsOut = null, host = null, data = null, logos = function () { return ""; };

  function F() { return SP.picks.frame; }
  function M() { return SP.offerMath; }
  function R() { return SP.bets.rules; }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; });
  }
  function pct(p) { return Math.round(100 * p) + "%"; }
  function money(x) { return "$" + x.toFixed(2).replace(/\.00$/, "").replace(/\B(?=(\d{3})+(?!\d))/g, ","); }
  function small(x) { var c = Math.round(100 * Math.abs(x)); return c < 100 ? c + "¢" : money(c / 100); }
  function plural(n, one) { return n + " " + one + (n === 1 ? "" : "s"); }

  // ---------------------------------------------------------------- which sides can be on a ticket
  // Why a side cannot be, in words. "" when it can.
  function barred(c, k) {
    var s = c.sides[k], o = c.sides[F().other(k)];
    if (!c.start_utc || !F().live(c)) return "started";
    if (c.line_off) return "line pulled";
    if (c.unverified) return c.unverified.reason === "missing_statistics" ? "stats missing" : "starter unconfirmed";
    if (typeof s.american !== "number" || typeof o.american !== "number" || !(s.market > 0 && s.market < 1)) return "no odds yet";
    return "";
  }
  function leg(c, k) {
    var s = c.sides[k];
    return { key: c.sport + ":" + c.id + ":" + s.abbr, game: c.sport + ":" + c.id, sport: c.sport, side: s.abbr, name: s.name, start: c.start_utc, c: c, k: k, american: s.american, dec: R().toDecimal(s.american), p: s.market };
  }
  // The day's likely winners, each by the side the Winners list names.
  function winners(cards) {
    return cards.filter(function (c) { return c.views.likely && c.unclear.indexOf("likely") < 0 && !barred(c, c.views.likely); }).map(function (c) { return leg(c, c.views.likely); });
  }

  // ---------------------------------------------------------------- the search
  // THE LIKELIEST TICKET OF THESE LEGS THAT RETURNS `target` TIMES THE STAKE OR MORE, or null.
  // Exact: every ticket is tried or shown to be worse. In logs a ticket's length is the sum
  // of its legs' ln(odds) and its cost the sum of -ln(chance): the least cost at a length of
  // ln(target) or more. A branch is dropped when even the cheapest legs left could not beat
  // the best found, measured at several trade-offs between cost and length (`RATES`), each
  // of which can only understate what is left to pay. run.js holds it to trying every ticket.
  var RATES = [0, 0.5, 0.8, 1, 1.25, 2];
  function likeliest(legs, target, lo, hi) {
    var want = Math.log(target) - 1e-9, n = legs.length, best = null, least = Infinity, chosen = [];
    hi = Math.min(hi == null ? n : hi, n);
    if (lo > hi) return null;
    var list = legs.map(function (l) { return { leg: l, g: Math.log(l.dec), c: -Math.log(l.p) }; })
      .sort(function (a, b) { return b.g - a.g || a.c - b.c || (a.leg.key < b.leg.key ? -1 : 1); });
    // floor[r][i][m]: the least that any m legs from place i on can add at rate r.
    var floor = RATES.map(function (rate) {
      var at = [], sorted = [];
      for (var i = n; i >= 0; i--) {
        if (i < n) { var v = list[i].c - rate * list[i].g, j = 0; while (j < sorted.length && sorted[j] < v) j++; sorted.splice(j, 0, v); sorted.length = Math.min(sorted.length, hi); }
        for (var m = 1, sums = [0]; m <= hi; m++) sums.push(m <= sorted.length ? sums[m - 1] + sorted[m - 1] : Infinity);
        at[i] = sums;
      }
      return at;
    });
    var ahead = [0]; list.forEach(function (x, i) { ahead.push(ahead[i] + x.g); });
    function hopeless(i, m, g, c) {
      for (var r = 0; r < RATES.length; r++) if (c - RATES[r] * g + floor[r][i][m] + RATES[r] * want >= least - 1e-12) return true;
      return false;
    }
    function walk(i, m, g, c) {
      if (!m) { if (g >= want && c < least - 1e-12) { least = c; best = chosen.slice(); } return; }
      for (var j = i; j <= n - m; j++) {
        if (g + ahead[j + m] - ahead[j] < want || hopeless(j, m, g, c)) return;       // both only get worse further down the list
        chosen.push(list[j].leg);
        walk(j + 1, m - 1, g + list[j].g, c + list[j].c);
        chosen.pop();
      }
    }
    for (var k = lo; k <= hi; k++) walk(0, k, 0, 0);          // the fewest legs first, so a tie goes to the shorter ticket
    return best && best.sort(function (a, b) { return b.p - a.p || (a.key < b.key ? -1 : 1); });
  }
  // The shortest odds, before the boost, at which this offer returns `times` the stake.
  // null when its limits stop it getting there at any odds.
  function reach(times, t) {
    if (!t) return times;
    var back = function (dec) { return M().price(dec, t).boosted; }, lo = 1.0001, hi = times;
    if (back(hi) < times - 1e-9) return null;
    for (var i = 0; i < 60; i++) { var mid = (lo + hi) / 2; if (back(mid) >= times) hi = mid; else lo = mid; }
    return hi;
  }
  // The offer in hand, if it is for this day's games.
  function offerFor(day) { var o = SP.offers && SP.offers.active(); return o && (!o.t.day || o.t.day === day) ? o : null; }

  // THE SUGGESTION for one day's cards. {legs} or {why}: a ticket is never forced.
  function suggest(cards, times, o) {
    var t = o && o.t, pool = winners(cards), out = { legs: null, games: pool.length, why: "" }, lo = 2, hi = null, total = null;
    if (t) {
      var floor = t.floor == null ? null : R().toDecimal(t.floor);
      pool = pool.filter(function (l) { return (!t.sports.length || t.sports.indexOf(l.sport) >= 0) && (floor == null || l.dec >= floor - 1e-9); });
      lo = t.max === 1 ? 1 : Math.max(2, t.min); hi = t.max; total = t.total == null ? null : R().toDecimal(t.total);
    }
    if (pool.length < lo) {
      out.why = (t ? (pool.length ? plural(pool.length, "likely winner") + (pool.length === 1 ? " fits" : " fit") : "No likely winner fits") + " this boost, and it needs " + lo
        : (pool.length ? "Only one game here can be on a parlay" : "No game here can be on a parlay") + ", and it takes two") + ".";
      return out;
    }
    var need = reach(times, t);
    if (need == null) { out.why = "This boost’s limits stop it paying back " + times + "× your stake."; return out; }
    out.legs = likeliest(pool, Math.max(need, total || 0), lo, hi);
    if (!out.legs) out.why = "No parlay of these likely winners " + (total && total > need ? "reaches the " + R().signed(t.total) + " this boost needs" : "pays back " + times + "× your stake") + ". One is never forced.";
    return out;
  }

  // WHAT A TICKET PAYS AND COSTS. `t` is null without a boost, and where the ticket does not
  // fit the offer: then what it is without the boost is still true.
  function figures(legs, o) {
    var dec = legs.reduce(function (d, l) { return d * l.dec; }, 1), t = o && o.t, no = t ? M().misfit(legs, dec, t) : [], on = !!t && !no.length;
    var terms = on ? t : { boost: 0, stake: t ? (t.maxStake != null ? Math.min(t.stake, t.maxStake) : t.stake) : STAKE };
    var paid = M().price(dec, terms), pts = (data.insights.picks && data.insights.picks.allowance) || 0.02;
    return { dec: dec, no: no, on: on, paid: paid, pts: pts, w: M().worth(paid, legs.map(function (l) { return l.p; }), pts) };
  }

  // ---------------------------------------------------------------- the reader's own ticket
  function byKey(key) {
    var cards = at ? at.cards : [];
    for (var i = 0; i < cards.length; i++) {
      if (key.indexOf(cards[i].sport + ":" + cards[i].id + ":") !== 0) continue;
      for (var j = 0, ks = ["home", "away"]; j < 2; j++) if (key === cards[i].sport + ":" + cards[i].id + ":" + cards[i].sides[ks[j]].abbr) return leg(cards[i], ks[j]);
    }
    return null;
  }
  // A side by name, from every card in the update: the ones to come no longer hold it.
  function named(key) {
    var out = key.split(":").pop();
    ((data.insights.picks && data.insights.picks.cards) || []).forEach(function (c) { ["home", "away"].forEach(function (k) { if (key === c.sport + ":" + c.id + ":" + c.sides[k].abbr) out = c.sides[k].name || out; }); });
    return out;
  }
  // What is left of it. A game that began, or lost its price, comes off and is named.
  function mine() {
    if (!own) return null;
    var gone = [], legs = [];
    own.forEach(function (k) { var l = byKey(k); if (l && !barred(l.c, l.k)) legs.push(l); else gone.push(l ? l.name : named(k)); });
    if (gone.length) { own = legs.map(function (l) { return l.key; }); note = gone.join(" and ") + (gone.length === 1 ? " is" : " are") + " off your ticket: started, or no odds now."; }
    return legs;
  }
  // One side a game: a second tap takes it off, the other side takes its place.
  function put(key, from) {
    var list = (own || from || []).slice(), game = key.replace(/:[^:]*$/, ""), had = list.indexOf(key) >= 0;
    own = list.filter(function (k) { return k.replace(/:[^:]*$/, "") !== game; });
    if (!had) own.push(key);
    note = "";
  }
  // What is on screen: his ticket, or the suggestion. His own keeps the offer in hand whatever
  // day it is for, so that `misfit` can say why the two do not go together.
  function ticket() {
    var o = offerFor(at.day), legs = mine();
    if (legs) return { own: true, legs: legs, o: SP.offers ? SP.offers.active() : null, why: legs.length ? "" : "No teams on it yet. Tap one below." };
    var s = suggest(at.shown, pays, o);
    return { own: false, legs: s.legs || [], o: o, why: s.why };
  }

  // ---------------------------------------------------------------- words
  function when(l) {
    var d = l.c.start_utc && F().day(Date.parse(l.c.start_utc));
    return (l.k === "home" ? "vs " : "at ") + l.c.sides[F().other(l.k)].name + " · " + (d && d !== at.day ? F().dayLabel(d) + " " : "") + F().startTime(l.c).replace(/ ET$/, "");
  }
  // A LOSS IS DRAFTKINGS' CUT AND STANDS AT ANY HOUR. A gain comes from the boost on these odds,
  // and the odds can be hours old, so a gain never appears without their time.
  function cost(f, legs) {
    var per = small(f.w.ev) + " per " + money(f.paid.stake);
    var read = legs.reduce(function (t, l) { return Math.min(t, Date.parse((l.c.price && l.c.price.seen_at) || "") || 0); }, Infinity);
    return f.w.ev < 0 ? "Loses " + per + " on average" : "Est. gain " + per + (read ? ", at " + F().clock(new Date(read).toISOString()).replace(/ ET$/, "") + " odds" : "");
  }
  function staked(t) { return t.maxStake != null ? Math.min(t.stake, t.maxStake) : t.stake; }
  function backs(times, stake) { return money(times * stake) + " for " + money(stake); }

  function legRow(l) {
    var o = l.c.votes.filter(function (v) { return v.who !== "Market" && v.side !== l.k; }).map(function (v) { return v.who + " picks " + l.c.sides[v.side].name + ", " + v.text; }).join(". ");
    return '<li data-leg="' + esc(l.key) + '">' + logos(l.sport, l.side) + '<span class="win-id"><span class="win-name">' + esc(l.name) + ' <span class="win-odds">' + R().signed(l.american) + '</span></span><span class="win-when">' + esc(when(l)) + "</span>" +
      (o ? '<span class="win-split">' + esc(o) + "</span>" : "") + '</span><span class="win-num"><b class="win-big">' + pct(l.p) + "</b>" + F().label(l.c.sides[l.k]) + "</span></li>";
  }
  // The break-even label is as far along its own width as its point is along the bar: under that
  // point, and never past either end. Centred, a wide font ran it off a 320px screen (PR #97's CI).
  function numbers(f, legs) {
    var paid = f.paid, p = f.w.p, need = paid.need, gap = Math.abs(p - need);
    return '<div class="pl-nums"><div><b data-n="chance">' + pct(p) + "</b><span>to win</span></div><div><b data-n=\"odds\">" + R().toAmerican(paid.boosted) + "</b><span>" + (f.on ? "was " + R().toAmerican(paid.dec) : legs.length > 1 ? "parlay odds" : "odds") + '</span></div><div><b data-n="pays">' + money(+paid.payout.toFixed(2)) + "</b><span>back from " + money(paid.stake) + "</span></div></div>" +
      '<div class="pl-bar" role="img" aria-label="' + pct(p) + " to win, needs " + pct(need) + ' to break even"><i style="width:' + (100 * p).toFixed(1) + '%"></i><em class="' + (p < need ? "is-short" : "is-over") + '" style="left:' + (100 * Math.min(p, need)).toFixed(1) + "%;width:" + (100 * gap).toFixed(1) + '%"></em></div>' +
      '<p class="pl-need"><span style="left:' + (100 * need).toFixed(1) + "%;transform:translateX(-" + (100 * need).toFixed(1) + '%)">needs ' + pct(need) + " to break even</span></p>";
  }
  // The expected result, and what it is not.
  // `checked` is Picks' BET on a boosted ticket, if there is one now: this one or another.
  function verdict(f, legs, checked) {
    var w = f.w, off = w.evOff < 0 ? "it loses " : "it gains ";
    return '<div class="pl-cost"><b class="' + (w.ev < 0 ? "is-cost" : "") + '" data-n="ev">' + cost(f, legs) + "</b><p>" + (w.ev < 0
      ? "That is DraftKings’ cut" + (f.on ? ", even with the boost" : "") + ". Fine for fun, not a bet we recommend."
      : "On average, if the chances are right. If each team is " + Math.round(100 * f.pts) + " points less likely, " + off + small(w.evOff) + ". " + (!checked ? "Not a verified bet: check the odds on your slip." : checked.same ? "It is a verified bet too: see below." : "Not a verified bet. A different parlay is: see below.")) + "</p></div>";
  }

  // WITH A BOOST, Picks' own answer, which is not this page's estimate: every leg checked
  // against other books in the last 15 minutes, or no BET. It searches every side for the
  // most value, so it is usually ANOTHER TICKET than the likeliest one above it: Houston +
  // UNLV above, Tulane + UNLV verified, on 2026-12-24. The heading was "Is it a verified
  // bet?", which read as an answer about the first (the owner's reviewer). `k` is the ticket
  // on screen, and `same` says whether the two are one.
  function answered(k, o) {
    var a = o && SP.picks.boost(data, o.t.day || null, o), b = a && a.boost;
    // Its games are over. The line under the offer's own name says so.
    if (!a || a.code === "no_terms" || (o.t.day && o.t.day < F().day(Date.now()))) return null;
    if (a.code === "old_terms") b.ticket = null;
    a.same = !!b.ticket && b.ticket.legs.length === k.legs.length && b.ticket.legs.every(function (l) { return k.legs.some(function (m) { return m.key === keyOf(l); }); });
    return withdrawn(a, b, o);
  }
  function keyOf(l) { return l.sport + ":" + l.id + ":" + l.side; }
  // AN ANSWER IS FOR THE PRICES IT WAS GIVEN AT (2026-12-24, the owner's reviewer). With UNLV
  // typed at −161 the slip said it broke the offer, and BET stayed in green beside it at −155.
  // So a price typed for a game the answer rests on, either side of it, or a slip of that very
  // ticket whose numbers do not match or do not pay enough, takes the answer away. It only ever takes: Picks' own
  // function is never told of a typed price, no other ticket is looked for, and typing the
  // checked odds again brings back what was checked, while its 15 minutes last. A price typed
  // for a game it does not rest on changes nothing. What was recorded that morning is in
  // data/decisions and is not this page's to change; the words say what the check had found.
  function withdrawn(a, b, o) {
    if (a.status !== "BET" && a.code !== "no_ticket_worth_it") return a;
    var t = b.ticket, moved = SP.offers.typed(t ? t.legs.map(function (l) { return l.sport + ":" + l.id; }) : b.games);
    var slip = t && !moved.length && SP.offers.against(t.legs.map(keyOf), t.p);
    if (!moved.length && !(slip && slip.why)) { a.slip = slip; return a; }
    if (t) moved.sort(function (x, y) { return has(y) - has(x); });          // its own teams first, then the other side of a game
    function has(x) { return t.legs.some(function (l) { return keyOf(l) === x.key; }) ? 1 : 0; }
    var had = t ? "This was a verified bet" : "No ticket was worth its stake", when = t && time(t.legs);
    a.status = "UNAVAILABLE"; a.code = moved.length ? "typed_prices" : slip.why === "low" ? "typed_payout" : "typed_slip"; a.gone = true;
    a.line = had + (when ? " at " + when : "") + ". " + (moved.length ? "You typed " + M().listed(moved.map(function (x) { return named(x.key) + " " + R().signed(x.now) + " (" + R().signed(x.was) + " was checked)"; })) + ", so that no longer holds."
      : slip.why === "low" ? slipPays(slip) + ". To be worth its stake it has to pay " + money(M().leastBack(t.p, slip.stake)) + " or more."
      : "The numbers on your slip are not the ones it was checked at.");
    return a;
  }
  // When the comparison behind these legs was made: the oldest of them.
  function time(legs) {
    var at = Math.min.apply(null, (legs || []).map(function (l) { return Date.parse((l.shop || {}).captured_at || ""); }));
    return isNaN(at) || !isFinite(at) ? "" : F().clock(new Date(at).toISOString());
  }
  function slipPays(s) { return s.typed ? "Your slip pays " + money(s.payout) + " on " + money(s.stake) : "On " + money(s.stake) + " it would pay " + money(s.payout); }
  // To a tenth of a percent, or to the first figure that is not a nought: +0.05%, never "+0.0%".
  function worth(x) { var v = Math.abs(100 * x); return (x >= 0 ? "+" : "−") + (v < 0.1 ? +v.toPrecision(1) : v.toFixed(1)) + "%"; }
  // A BET IS DESCRIBED BY THE FIGURES IT WAS JUDGED ON (2026-12-24, the owner's reviewer). Held
  // to $10 of extra winnings, $15 and $17 on the slip were judged at their own payouts, worth
  // +2.1% and +0.05%, under "+10.8%" and "less than $38.45 on $10", the offer's. So once the
  // slip's stake, or the payout typed off it, is not the offer's to the cent, the slip's are
  // the ones described, at the checked chance, and the offer's are named after them as the
  // offer's. Only a BET: any other answer is about the offer's terms, whatever the slip says.
  function checkedBoost(a, k, o) {
    if (!a) return "";
    var b = a.boost, t = b.ticket, bet = a.status === "BET", paid = t && M().price(t.legs.reduce(function (d, l) { return d * l.decimal; }, 1), o.t), slip = bet && a.slip, word = t && t.legs.length === 1 ? "pick" : "parlay", out = "";
    var days = t ? t.legs.map(function (l) { return F().day(Date.parse(l.start_utc)); }).filter(function (d, i, all) { return all.indexOf(d) === i; }).sort() : [];
    var far = days.some(function (d) { return d !== at.day; }) ? "t is for " + M().listed(days.map(function (d) { return F().dayLabel(d).replace(/^To/, "to"); })) + "’s games. " : "";
    var apart = !t || a.same ? "" : bet ? far && "I" + far : "Not the " + word + " above" + (far ? ": i" + far : ". ");      // a BET's heading has said it is another
    if (slip && M().cents(slip.stake) === M().cents(paid.stake) && (!slip.typed || M().cents(slip.payout) === M().cents(paid.payout))) slip = null;
    if (t) out += '<p class="pick-boost-t"><b>' + esc(t.legs.map(a.name).join(" + ")) + "</b></p>";
    if (a.gone) out += "<p>" + esc(apart + a.line) + "</p>";
    else if (t) {
      out += "<p>" + esc(apart + (bet ? "Those odds were checked at " + time(t.legs) + ". Good until " + F().clock(new Date(b.until).toISOString()) + "." : a.line)) + "</p><p>" + (slip ? slipPays(slip) + " (" + R().toAmerican(slip.payout / slip.stake) + ")" : "Pays " + esc(t.pays) + (t.limited ? " on " + money(paid.stake) + " with the boost and its limit" : " with the boost")) + ", wins about " + pct(t.p) + ", worth " + worth(slip ? t.p * slip.payout / slip.stake - 1 : t.ev) + " per $1 after " +
        Math.round(100 * data.insights.picks.allowance) + " points off each team’s chance." + (bet ? " Skip it if the slip pays back less than " + money(M().leastBack(t.p, (slip || paid).stake)) + " on " + money((slip || paid).stake) + " (" + esc(b.least) + " if you go by the odds)." : "") +
        (slip ? " The offer’s terms make it " + esc(t.pays) + " on " + money(paid.stake) + ", worth " + worth(t.ev) + "." : "") + "</p>";
    } else out += "<p>" + esc(a.line) + "</p>" + (a.code === "old_terms" ? '<button type="button" class="win-act" data-pl="today">These are still today’s terms</button>' : "");
    return '<section class="pick-boost" data-status="' + a.status + '" data-code="' + esc(a.code) + '" data-same="' + a.same + '" data-evidence="estimate"><header><h3>' + (bet ? (a.same ? "This " : "A different ") + word + " is a verified bet" : a.gone && t ? "Not a verified bet now" : "No verified bet with this boost") + "</h3>" +
      SP.picks.pill(a.status, a.code) + "</header>" + out + "</section>";
  }

  function strip(o) {
    if (!o) return "";
    var away = o.t.day && o.t.day !== at.day && !own, over = o.t.day && o.t.day < F().day(Date.now());
    return '<div class="pl-boost"><b>' + esc(o.name) + "</b><span>" + esc(o.words) + '</span><span class="pl-boost-acts"><button type="button" data-pl="terms">Edit</button><button type="button" data-pl="drop">Remove</button></span>' +
      (over ? "<p>It was for " + esc(M().date(o.t.day)) + "’s games.</p>" : away ? '<p>It is for ' + esc(F().dayLabel(o.t.day)) + "’s games, so it is not on this ticket.</p>" : "") + "</div>";
  }

  function ticketPart(k, checked) {
    var o = k.o, f = k.legs.length ? figures(k.legs, o) : null, enough = k.legs.length > 1 || (f && f.on && o.t.max === 1);
    var stake = o ? staked(o.t) : STAKE;
    var out = '<section class="pl-ticket" data-evidence="estimate" data-own="' + k.own + '"><header><h2>' + (k.own ? "Your parlay" : k.legs.length === 1 ? "Suggested pick" : "Suggested parlay") + "</h2>" +
      (k.own ? "" : '<div class="pl-pays" role="group" aria-label="Pays back at least">' + PAYS.map(function (x) { return '<button type="button" data-pl-pays="' + x + '" aria-pressed="' + (x === pays) + '" aria-label="' + x + ' times your stake">' + x + "×</button>"; }).join("") + "</div>") + "</header>";
    out += '<p class="pl-rule">' + SP.evidence.tag("estimate") + " " + (k.own ? "Your teams, one a game." : "The likeliest to win that " + (o ? "fits the boost and " : "") + "pays back at least " + backs(pays, stake) + ", your stake included.") + "</p>";
    if (note) out += '<p class="of-warn" role="status">' + esc(note) + "</p>";
    if (k.legs.length) out += '<ul class="pl-legs">' + k.legs.map(legRow).join("") + "</ul>";
    if (k.why) out += '<p class="pl-none">' + esc(k.why) + "</p>" + (k.own || k.legs.length ? "" : otherDay());
    if (f && f.no.length) out += '<p class="of-warn">This does not fit the boost: ' + esc(f.no.join("; ")) + ". The figures are without it.</p>";
    if (f && !enough) out += '<p class="pl-none">Add another team to make a parlay.</p>';
    if (f) {
      out += numbers(f, k.legs) + verdict(f, k.legs, checked);
      if (k.legs.some(function (l) { return l.dec > SOUND + 1e-9; })) out += '<p class="pick-note">Chances for underdogs past +100 have not been checked against results, and are probably a little high.</p>';
    }
    out += '<div class="pl-acts">' + (o && k.legs.length ? '<button type="button" class="pl-main" data-pl="slip">Check my slip</button>' : o ? "" : '<button type="button" class="pl-main" data-pl="boost">Add a boost</button>') +
      '<button type="button" class="win-act" data-pl="edit" aria-expanded="' + editing + '">' + (editing ? "Done" : "Change teams") + "</button>" + (k.own ? '<button type="button" class="win-act" data-pl="reset">Back to the suggestion</button>' : "") + "</div></section>";
    return out;
  }
  // The soonest other day that has one, by the same rule.
  function otherDay() {
    var days = at.days.filter(function (d) { return d !== at.day && d !== "undated"; });
    for (var i = 0; i < days.length; i++) {
      var cards = at.cards.filter(function (c) { return c.start_utc && F().day(Date.parse(c.start_utc)) === days[i]; });
      if (suggest(cards, pays, offerFor(days[i])).legs) return '<button type="button" class="win-act" data-win-day="' + days[i] + '">See ' + esc(F().dayLabel(days[i])) + "’s</button>";
    }
    return "";
  }

  // Every game of the day, both sides. One that cannot be on a ticket is there and says why.
  function editor(k) {
    if (!editing) return "";
    var on = k.legs.map(function (l) { return l.key; }), f = k.legs.length ? figures(k.legs, k.o) : null;
    var games = at.shown.slice().sort(function (a, b) { return (Date.parse(a.start_utc) || 9e15) - (Date.parse(b.start_utc) || 9e15) || (a.id < b.id ? -1 : 1); });
    return '<section class="pl-edit"><p class="pl-live" role="status">' + (f ? "<b>" + R().toAmerican(f.paid.boosted) + "</b> " + pct(f.w.p) + " to win, " + money(f.paid.stake) + " pays " + money(+f.paid.payout.toFixed(2)) : "<b>No teams yet</b>") + "</p>" +
      games.map(function (c) {
        return '<div class="pl-game"><span class="win-when">' + esc(c.sport_label + " · " + F().startTime(c)) + '</span><div>' + ["away", "home"].map(function (side) {
          var l = leg(c, side), no = barred(c, side), picked = on.indexOf(l.key) >= 0;
          return '<button type="button" data-pl-side="' + esc(l.key) + '" aria-pressed="' + picked + '"' + (no ? " disabled" : "") + ">" + logos(c.sport, l.side) + "<b>" + esc(l.name) + "</b><small>" + (no ? esc(no) : R().signed(l.american) + " · " + pct(l.p)) + "</small></button>";
        }).join("") + "</div></div>";
      }).join("") + "</section>";
  }

  function how() {
    return '<details class="win-status pl-how"' + (howOpen ? " open" : "") + '><summary><b>How parlays are chosen</b></summary><div class="win-panel"><dl>' + [
      ["2×, 3×, 5×", "everything you get back, with your stake in it. 2× on $10 is $20 back, so at least $10 up."],
      ["Which teams", "every combination of that day’s likely winners is looked at, one team a game, and the one most likely to win that pays enough is shown. Never an underdog, never a game that has started, has no odds or has an unconfirmed quarterback."],
      ["To win", "the teams’ chances from the Winners list, multiplied. That is right only when the games have nothing to do with each other."],
      ["On average", "what you would win or lose per ticket over many tickets like it, if the chances are right. DraftKings takes a cut of every team, so more teams usually cost more."],
      ["With a boost", "the same rule, with the boost, your stake and every limit you typed counted in. It is an estimate at the odds shown above, which can be hours old."],
      ["A verified bet", "a different test. Every team’s price has to be checked against other books within 15 minutes, and that is possible only for a few minutes around 5 AM ET."],
      ["Has it worked?", "nobody knows yet. No record of these tickets is kept, so none is shown."]
    ].map(function (x) { return "<dt>" + esc(x[0]) + "</dt><dd>" + esc(x[1]) + "</dd>"; }).join("") + "</dl></div></details>";
  }

  // ---------------------------------------------------------------- drawing
  // The calculator keeps its own place in the page: its fields are typed in, and a redraw of
  // the ticket above them must never take them away.
  function paint(name, html) { var el = host && host.querySelector('[data-pl-part="' + name + '"]'); if (el && el.innerHTML !== html) el.innerHTML = html; }
  function draw() {
    if (!shown()) return;
    at = F().scope(data);
    var none = F().empty(data, at), o = SP.offers && SP.offers.active(), days = host.querySelector(".win-days"), scroll = days ? days.scrollLeft : 0;
    var k = none ? null : ticket(), a = k && answered(k, o), box = document.activeElement, typing = box && box.closest && box.closest(".pl-calc") && host.contains(box), was = typing && box.getBoundingClientRect().top;
    paint("head", F().heading("Parlay") + (SP.build ? SP.build.switcher("Suggested") : "") + (none ? at.missing : F().controls(at)) + strip(o));
    paint("ticket", none ? '<p class="empty-state">' + esc(none) + "</p>" : '<div class="win-cols">' + F().oddsLine(k.legs.length ? k.legs.map(function (l) { return l.c; }) : at.shown) + "<span>Market’s chance</span></div>" + ticketPart(k, a && a.status === "BET" ? a : null));
    paint("edit", none ? "" : editor(k));
    paint("check", checkedBoost(a, k, o));
    paint("foot", how() + '<a class="win-link" href="#/record">Track record and how this works</a>');
    if (scroll && host.querySelector(".win-days")) host.querySelector(".win-days").scrollLeft = scroll;
    // A BET GOES WHEN IT RUNS OUT, not at the next tick of a page timer, which was up to half a
    // minute late for the offer and a minute for the prices. `look` first: with the offer over
    // the calculator says so and the parlay loses its boost in the same breath. A NO BET goes
    // too, when the first price it rests on does (2026-12-30). ONE THAT RAN OUT SINCE IT WAS
    // GIVEN GOES AT ONCE: with the timer set only for a time still ahead, a BET that ended while
    // the page was being drawn stayed on it (the owner's reviewer, the same day). It cannot go
    // round: the next answer is asked after that time, so it never rests on it again.
    // A browser's timer holds 24.8 days and fires at once past that: an offer ending in 30 drew
    // the page a thousand times a second. So a longer wait is cut to that and set again after.
    clearTimeout(runsOut);
    if (a && (a.lapsed || a.status !== "UNAVAILABLE") && isFinite(a.boost.until)) runsOut = setTimeout(function () { SP.offers.look(); draw(); }, Math.min(2147483647, Math.max(0, a.boost.until - Date.now()) + 20));
    // A price typed below can change the words above it. The field stays under his thumb.
    var by = typing ? box.getBoundingClientRect().top - was : 0;
    if (by) window.scrollBy(0, by);
  }
  function shown() { return !!(host && host.isConnected && host.querySelector(".parlay")); }
  function render(d, root, open) {
    data = d; host = root;
    logos = SP.sport ? SP.sport.teamMarks(d || {}) : logos;
    F().hold(d, root);
    if (open) panel = true;
    root.innerHTML = '<div class="parlay"><div data-pl-part="head"></div><div data-pl-part="ticket"></div><div data-pl-part="edit"></div><div data-pl-part="check"></div>' +
      '<details class="pl-panel"' + (panel ? " open" : "") + '><summary><b>DraftKings boost</b> <span>calculator and my offers</span></summary><div class="pl-calc"></div></details><div data-pl-part="foot"></div></div>';
    SP.offers.render(d, root.querySelector(".pl-calc"));
    draw();
    if (open) root.querySelector(".pl-panel").scrollIntoView({ block: "start" });
  }
  function openPanel(sel) {
    var box = host.querySelector(".pl-panel");
    panel = box.open = true;
    setTimeout(function () { (sel && host.querySelector(sel) || box).scrollIntoView({ block: "start" }); }, 0);
  }

  // THE CARD ON THE WINNERS LIST: the same suggestion, for the day on screen.
  function card(d, scope) {
    data = d; at = scope;
    if (!SP.bets || !SP.offerMath) return "";
    var o = offerFor(at.day), s = suggest(at.shown, pays, o), f = s.legs && figures(s.legs, o);
    var head = '<span class="pl-card-top"><span>Suggested ' + (s.legs && s.legs.length === 1 ? "pick" : "parlay") + (f ? " " + SP.evidence.tag("estimate") : "") + "</span>";
    if (!f) return '<a class="pl-card is-none" href="#/parlay">' + head + "</span><span>" + esc(s.why) + "</span></a>";
    return '<a class="pl-card" href="#/parlay" data-evidence="estimate">' + head + "<span>" + money(f.paid.stake) + " pays " + money(+f.paid.payout.toFixed(2)) + "</span></span>" +
      '<span class="pl-card-legs">' + s.legs.map(function (l) { return logos(l.sport, l.side); }).join("") + "<b>" + esc(s.legs.map(function (l) { return l.name; }).join(" + ")) + "</b><strong>" + R().toAmerican(f.paid.boosted) + "</strong></span>" +
      '<span class="pl-card-foot"><span><b>' + pct(f.w.p) + "</b> to win" + (f.on ? " · with your " + esc(o.name) : "") + '</span><span class="' + (f.w.ev < 0 ? "is-cost" : "") + '">' + cost(f, s.legs) + "</span></span></a>";
  }
  // On a game's row. It joins his own ticket, never the suggestion.
  function button(c, k) {
    var no = barred(c, k), l = leg(c, k), on = own && own.indexOf(l.key) >= 0;
    return no ? '<button type="button" class="win-act" disabled>No parlay: ' + esc(no) + "</button>"
      : '<button type="button" class="win-act" data-pl-add="' + esc(l.key) + '" aria-pressed="' + !!on + '">' + (on ? "✓ In your parlay" : "Add to parlay") + "</button>" + (on ? '<a class="win-act" href="#/parlay">See it (' + own.length + ")</a>" : "");
  }

  // ---------------------------------------------------------------- taps
  var ACT = {
    edit: function () { editing = !editing; },
    reset: function () { own = null; editing = false; note = ""; },
    boost: function () { openPanel(".pl-panel"); },
    terms: function () { SP.offers.edit(); openPanel('[data-part="terms"]'); },
    drop: function () { SP.offers.drop(); },
    today: function () { SP.offers.today(); },
    slip: function () { SP.offers.load(ticket().legs.map(function (l) { return { key: l.key, game: l.game }; })); openPanel('[data-part="games"]'); }
  };
  document.addEventListener("click", function (e) {
    var t = e.target.closest && e.target.closest("[data-pl],[data-pl-pays],[data-pl-side],[data-pl-add]");
    if (!t || t.disabled) return;
    var d = t.dataset;
    if (d.plAdd) { put(d.plAdd); document.dispatchEvent(new Event("picks:redraw")); return; }
    if (!shown() || !host.contains(t)) return;
    if (d.pl) ACT[d.pl]();
    else if (d.plPays) pays = +d.plPays;
    else if (d.plSide) put(d.plSide, ticket().legs.map(function (l) { return l.key; }));
    draw();
    var sel = d.plSide ? '[data-pl-side="' + d.plSide.replace(/["\\]/g, "") + '"]' : d.plPays ? '[data-pl-pays="' + d.plPays + '"]' : d.pl === "edit" ? '[data-pl="edit"]' : null, el = sel && host.querySelector(sel);
    if (el) el.focus({ preventScroll: true });
  });
  document.addEventListener("toggle", function (e) {
    if (!e.target.classList) return;
    if (e.target.classList.contains("pl-panel")) panel = e.target.open;
    if (e.target.classList.contains("pl-how")) howOpen = e.target.open;
  }, true);
  // The day or the league changed, the minute turned, or the offer did.
  ["picks:scope", "picks:lapse", "offers:terms"].forEach(function (n) { document.addEventListener(n, draw); });
  document.addEventListener("picks:scope", function () { if (shown()) SP.offers.look(); });      // a new offer is for the day on screen
  // An offer was just entered: what he wants next is the ticket, not the form.
  document.addEventListener("offers:worked", function () {
    if (!shown()) return;
    panel = host.querySelector(".pl-panel").open = false;
    setTimeout(function () { window.scrollTo(0, 0); }, 0);
  });

  SP.parlay = { render: render, card: card, button: button, day: function () { return at && at.day !== "undated" ? at.day : null; }, likeliest: likeliest };
})();
