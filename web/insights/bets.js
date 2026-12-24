// Bets tab: every priced moneyline lean on today's boards, across sports, as
// STRAIGHT BETS and PARLAY PIECES, with a tray that prices the legs you pick.
//
// Rendered from data.insights.bets, which bet_board.py builds. Every number on
// a row is computed there -- the price, what it needs, the record at that
// price -- so this file only lays it out. The one sum done here is the parlay
// tray's, because the legs are the reader's choice: it MULTIPLIES the decimal
// odds bet_board already converted, and turns the product back into American
// odds for display. That conversion is the only odds formula in the browser.
//
// CROSS-SPORT ON PURPOSE. Every other insights view is scoped to the league
// picker; this one answers "what is worth a look today" across all of them, so
// it has its own sport filter and ignores the picker's selection.
//
// TODAY'S BOOST TICKETS (2026-11-12). The page used to list legs and leave
// the building to the reader. It now names the tickets for the promo typed:
// the best value per dollar, and the best for bankroll growth (Kelly). See
// `suggest` below and parlay_boost.suggest, which it copies. The promo is
// remembered in this browser, and a game that has started leaves the board.
//
// It never ranks or colours a row as "good". A Signal Score cannot see price,
// and until a price band has PROVEN_MIN_N graded picks there is nothing to say
// a pick beats its price -- the rows say so rather than implying it.
//
// ONLY BETS WORTH MORE THAN THEIR STAKE (2026-12-07). Owner: "Negative ROI is
// trash." The page builds its boost tickets from board.legs, every priced side
// of every game, not the model's leans (the evidence is in bet_board.py's
// docstring).
//
// Lead with boost tickets, then show straight bets before parlay pieces.
// Price edges stay above the two model lists. The separate ticket builder
// shows both sides of each game without presenting both as picks.
//
// SIMPLER (2026-12-10). Owner: "The bets UI page is crazy busy. Simplify it
// without losing important data." On the real board of 2026-12-10 the page
// ran 2,524px and 780 words at 430px, and about 490 of those words were eight
// explanatory paragraphs (the intro, the price-edges note, the picks note,
// the two list notes, the tickets' and the tray's fine print, the
// build-your-own note) plus the ticket record's two long sentences. Every
// number stays on the page; the prose moved:
//   * each section keeps one line, and the definitions and caveats live in
//     ONE closed "How to read this page" section at the foot (helpBox);
//   * the boost terms fold to a one-line summary once a boost is saved
//     (promoForm), open while none is;
//   * the ticket record is a closed section whose summary line carries its
//     headline numbers (recordBox);
//   * a row prints one fair chance: Pinnacle's where prices were shopped
//     (the sharper of the two), the book's own otherwise.
(function () {
  "use strict";
  var SP = (window.SP = window.SP || {});

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  // Selected legs and the sport filter live for the page session only. The
  // slate turns over daily, so a remembered parlay would be yesterday's games.
  var picked = {};
  var teamMark;
  var teamColors = new Map();

  function teamName(leg) {
    var color = teamColors.get(leg.sport + ":" + leg.side);
    return color ? '<span class="team-ink" style="--team:' + color + '">' + esc(leg.side) + '</span>' : esc(leg.side);
  }
  //
  // THE FILTER OPENS ON THE SOONEST DAY WITH BETS (2026-12-06). Owner: "I want
  // this to give me bets every day." Each Eastern day on the board has a chip
  // (Today, Tomorrow, Sun), and the page opens on the first day that still has
  // a game to start: today's games in the morning, tomorrow's once tonight's
  // are all under way. The tickets are built from that day's legs, so what is
  // named can be bet today and settles tonight -- not a Thursday NFL leg sat
  // on Monday's ticket, which is how one CFB leg ended up on 54 of the logged
  // tickets (boost_log). "All" and the sport chips still show every day.
  //
  // Before this the tab opened on NFL (owner, 2026-11-11), which on a weekday
  // listed only games days away. That rule is kept for a board whose rows
  // carry no start instant (an older payload), where no day can be named: NFL
  // when it has leans, All otherwise -- a Tuesday with only college prices
  // must not open on an empty list. null means "not chosen yet": the default
  // is settled at the first render that has a board, and after that the
  // reader's own tap is never overridden (unless the board no longer has it).
  var DEFAULT_SPORT = "nfl";
  var pickType = "all";
  var sportFilter = null;     // "day:YYYY-MM-DD", "all", or a sport key
  var lastData = null;
  var lastRoot = null;

  function legKey(l) { return l.sport + ":" + l.id + ":" + l.side; }
  // What kind of number is it: evidence.js draws the label.
  function tag(kind) { return SP.evidence.tag(kind); }

  // Every side the reader can tap, each once: the market legs, then any lean
  // they do not cover (an older payload has leans only). A lean and a leg on
  // the same side share a key, so a tick on one is a tick on both.
  function leans(board) { return (board.straight || []).concat(board.parlay || []); }
  function tappable(board) {
    var seen = {}, out = [];
    (board.legs || []).concat(leans(board)).forEach(function (l) {
      var k = legKey(l);
      if (!seen[k]) { seen[k] = true; out.push(l); }
    });
    return out;
  }
  // What the tickets, chips and leg list are built from: the market legs, or
  // the leans on a payload from before 2026-12-07.
  function sourceLegs(board) { return board.legs ? board.legs : leans(board); }

  // TODAY'S PROMO, typed by the reader. There is NO default promo anywhere:
  // DraftKings' terms change by day and state (the owner, 2026-11-10: "3+
  // legs, +300 minimum", sometimes +400, sometimes a per-leg floor of -200 or
  // -250, sometimes only +100 on the ticket). A blank field means that term is
  // not part of today's offer.
  //
  // REMEMBERED BETWEEN VISITS (2026-11-12), in this browser only. The terms
  // repeat far more often than they change, and retyping four numbers on a
  // phone every visit was most of the work of using this page. What comes back
  // is what THIS reader last typed -- still not a default. localStorage can
  // throw (private mode, a full quota) and can hold anything, so both ends are
  // guarded and a bad value is just a blank form.
  var PROMO_KEY = "sp.bets.promo.v1";
  var promo = { boost: "", legs: "", maxlegs: "", total: "", floor: "" };
  (function restorePromo() {
    try {
      var saved = JSON.parse(window.localStorage.getItem(PROMO_KEY) || "null");
      if (saved && typeof saved === "object") {
        Object.keys(promo).forEach(function (k) {
          if (typeof saved[k] === "string" && saved[k].length <= 12) promo[k] = saved[k];
        });
      }
    } catch (err) { /* no storage: the form starts blank */ }
  })();
  // The Eastern day the terms were last typed, for the Picks tab: a saved boost
  // is a memory of an offer, and only today's terms can support a bet there.
  var PROMO_DAY_KEY = "sp.bets.promo.day";
  function savePromo() {
    try {
      window.localStorage.setItem(PROMO_KEY, JSON.stringify(promo));
      window.localStorage.setItem(PROMO_DAY_KEY, easternDay(Date.now()));
    } catch (err) { /* fine */ }
  }
  // Labels short enough for three fields to a row on a phone (2026-12-10).
  var PROMO_FIELDS = [
    ["boost", "Boost %", "50"],
    ["legs", "Min legs", "3"],
    // 2026-12-07: a boost on one straight bet is Min 1, Max 1. Blank is no
    // maximum (parlay_boost.check's max_legs).
    ["maxlegs", "Max legs", "any"],
    ["total", "Min total odds", "+300"],
    ["floor", "Shortest leg", "-200"]
  ];

  // "+300", "-200", "−200" (a typographic minus, as phones insert) or "50%".
  // Anything else is "not set" rather than zero -- a zero would silently turn
  // a typo into a term.
  function num(s) {
    var t = String(s == null ? "" : s).replace(/\u2212/g, "-").replace(/[+%\s]/g, "");
    if (t === "" || !/^-?\d+(\.\d+)?$/.test(t)) return null;
    return parseFloat(t);
  }
  function toDecimal(american) {
    if (american == null || american === 0) return null;
    return 1 + (american > 0 ? american / 100 : 100 / Math.abs(american));
  }
  function toAmerican(dec) {
    return dec >= 2 ? "+" + Math.round((dec - 1) * 100) : "\u2212" + Math.round(100 / (dec - 1));
  }
  function signed(american) {
    return (american > 0 ? "+" : "\u2212") + Math.abs(american);
  }
  function pct(x, digits) {
    var v = (100 * x).toFixed(digits == null ? 0 : digits);
    return (x > 0 ? "+" : x < 0 ? "\u2212" : "") + v.replace("-", "") + "%";
  }

  // THE BOOST LINE. This repeats parlay_boost.evaluate for the legs picked;
  // that module holds the formula's derivation and the evidence behind the
  // "market chance" (the book's two-sided price with the vig removed -- NOT a
  // model estimate), and tools/verify/run.js pins these numbers to it.
  //   P = product of the legs' fair chances, D = product of their prices
  //   unboosted value  P*D - 1                       (what the vig costs)
  //   boosted value    P*(1 + (D-1)*(1+b)) - 1       (b multiplies WINNINGS)
  //   break-even boost (1 - P*D) / (P*D - P)
  function boostLines(legs, dec) {
    var lines = [];
    var reasons = [];
    var minLegs = num(promo.legs), minTotal = toDecimal(num(promo.total)),
        floor = num(promo.floor), floorDec = toDecimal(floor), boost = num(promo.boost);
    if (minLegs != null && legs.length < minLegs) reasons.push("needs " + minLegs + "+ legs");
    var maxLegs = num(promo.maxlegs);
    if (maxLegs != null && legs.length > maxLegs) reasons.push("takes at most " + maxLegs + (maxLegs === 1 ? " leg" : " legs"));
    if (floorDec != null) legs.forEach(function (l) {
      if (l.decimal < floorDec - 1e-9) reasons.push(l.side + " is shorter than " + signed(floor));
    });
    if (minTotal != null && dec < minTotal - 1e-9) reasons.push("pays under " + signed(num(promo.total)));
    if (reasons.length) {
      lines.push('<div class="bet-tray-promo is-out">Doesn\u2019t qualify: ' + esc(reasons.join("; ")) + "</div>");
    } else if (minLegs != null || maxLegs != null || floorDec != null || minTotal != null) {
      lines.push('<div class="bet-tray-promo is-in">Meets the promo terms entered.</div>');
    }
    if (!legs.every(function (l) { return typeof l.fair === "number"; })) {
      lines.push('<div class="bet-tray-ev">No market chance: a leg has no two-sided price.</div>');
      return lines.join("");
    }
    var win = legs.reduce(function (p, l) { return p * l.fair; }, 1);
    var gross = win * dec;
    var need = gross > win ? (1 - gross) / (gross - win) : null;
    lines.push('<div class="bet-tray-ev" data-evidence="estimate">' + tag("estimate") + ' Market chance ' + (100 * win).toFixed(1) + "% \u00b7 unboosted " +
      pct(gross - 1, 1) + " per $1" +
      (need == null ? "" : need > 0 ? " \u00b7 breaks even at a " + Math.ceil(100 * need) + "% boost"
                                    : " \u00b7 already worth its stake") + "</div>");
    if (boost != null && boost >= 0) {
      var boosted = 1 + (dec - 1) * (1 + boost / 100);
      var ev = win * boosted - 1;
      lines.push('<div class="bet-tray-ev bet-tray-boosted ' + (ev > 0 ? "is-pos" : "is-neg") + '" data-evidence="estimate">With a ' +
        boost + "% boost: pays " + toAmerican(boosted) + ", worth " + pct(ev, 1) + " per $1</div>");
    }
    // The caveat on these chances (the market's, not the model's, about
    // +/-3.5 points a leg) is said once beside the boost tickets,
    // and in full in helpBox (2026-12-10: it was repeated here too).
    return lines.join("");
  }

  // THE TERMS, IN ONE LINE. What the form holds, as the closed box's summary,
  // so a reader whose promo is remembered sees it without four fields.
  function promoSummary() {
    var boost = num(promo.boost);
    if (boost == null || boost <= 0) return "Type the terms of today\u2019s boost";
    var parts = [boost + "% boost"];
    var mn = num(promo.legs), mx = num(promo.maxlegs);
    var legWord = function (n) { return n === 1 ? " leg" : " legs"; };
    if (mn != null && mx != null) parts.push(mn === mx ? mn + legWord(mn) : mn + "\u2013" + mx + " legs");
    else if (mn != null) parts.push(mn + "+ legs");
    else if (mx != null) parts.push("up to " + mx + legWord(mx));
    var total = num(promo.total);
    if (total != null) parts.push("pays " + signed(total) + " or more");
    var floor = num(promo.floor);
    if (floor != null) parts.push("no leg shorter than " + signed(floor));
    return parts.join(" \u00b7 ");
  }

  // FOLDED ONCE A BOOST IS SAVED (2026-12-10). The five fields took three
  // rows of a phone screen on every visit, though the terms repeat far more
  // often than they change. The box opens by itself while no boost is
  // entered; after that the reader's own open or close is kept across
  // re-renders (render reads it from the DOM, as for the games section).
  var promoOpen = null;           // null: not touched yet, so it follows the boost

  function promoForm() {
    var open = promoOpen == null ? num(promo.boost) == null : promoOpen;
    return (
      '<details class="bet-promo-box"' + (open ? " open" : "") + ">" +
      '<summary class="bet-promo-sum"><span class="bet-promo-terms">' + esc(promoSummary()) + "</span>" +
      '<span class="bet-promo-edit">Terms</span></summary>' +
      '<div class="bet-promo" role="group" aria-label="Today\u2019s boost terms">' +
      PROMO_FIELDS.map(function (f) {
        return '<label class="bet-promo-field"><span>' + esc(f[1]) + "</span>" +
          '<input type="text" inputmode="text" autocomplete="off" class="bet-promo-input" data-promo="' +
          f[0] + '" placeholder="' + esc(f[2]) + '" value="' + esc(promo[f[0]]) + '"></label>';
      }).join("") +
      "</div></details>"
    );
  }

  // The record at this price, in words. "No graded picks yet" is the honest
  // state for nearly every band until priced picks accumulate (capture began
  // 2026-09-24) -- it is shown rather than hidden so the absence of evidence
  // is on screen next to every price.
  // WINS BESIDE WHAT THE PRICE NEEDED (2026-12-22). It read "17–5 (77%) at
  // 70-80% prices", and "unproven" under 30 picks, so that a row without the
  // word looked proven. `proven` is a sample size and nothing more: a band that
  // has it can still be losing.
  function recordText(r) {
    if (!r || !r.n) return "no graded picks at this price yet";
    return "past picks at similar prices: won " + r.hits + " of " + r.n + " (" + r.rate_display + "), needed " + r.band +
      (r.proven ? "" : " · too few to judge");
  }

  // The sharp reference's name for the row's shop line, set by render from
  // the board (line_shop.attach's shop_reference).
  var shopRef = "Pinnacle";
  var snapshotsOpen = false;
  var snapshotLines = new Map();

  // The archive has its own display fields. Never pass it to shopLine or
  // the ticket builder, even when a board price happens to match.
  function snapshotSection(board) {
    snapshotLines.clear();
    var now = Date.now();
    var games = (board.price_snapshots || []).filter(function (g) {
      return inView(g) && Date.parse(g.captured_at) <= now && now < Date.parse(g.until);
    });
    if (!games.length) return "";
    var rows = games.map(function (g) {
      var stamp = new Date(g.captured_at).toLocaleString("en-US", {
        timeZone: EASTERN, month: "short", day: "numeric", hour: "numeric", minute: "2-digit"
      }) + " ET";
      var expiry = ' data-quote-until="' + esc(g.until) + '"';
      var lines = [g.away, g.home].map(function (s) {
        var price = esc(s.book) + " " + signed(s.american) + " · " + esc(shopRef) + " " +
          (100 * s.fair).toFixed(1) + "%";
        snapshotLines.set(legKey({ sport: g.sport, id: g.id, side: s.side }),
          '<div class="bet-snapshot"' + expiry + '>Snapshot · ' + stamp + "<br>" + price + "</div>");
        return "<div><b>" + esc(s.side) + "</b> · " + price + "</div>";
      });
      return "<li" + expiry + "><span>" + esc(g.sport.toUpperCase()) + " · As of " +
        stamp + "</span>" + lines.join("") + "</li>";
    });
    return '<details class="bet-fold bet-snapshots"' + (snapshotsOpen ? " open" : "") + ">" +
      '<summary class="bet-fold-h">Price snapshots <span class="bet-count">' + games.length + "</span></summary>" +
      '<p class="bet-note">Historical prices only. ' + esc(shopRef) +
      ' percentages exclude the vig. Check current odds before betting.</p>' +
      '<ul class="bet-list">' + rows.join("") + "</ul></details>";
  }

  function row(l, shared) {
    var notes = (l.notes || []).filter(function (n) { return shared.indexOf(n) < 0; });
    var key = legKey(l);
    var on = !!picked[key];
    // ONE FAIR CHANCE PER ROW (2026-12-10). Where prices were shopped the row
    // printed "market 68%" and, a line lower, "Sharp chance 68.1%": two
    // estimates of one number. The shop line's (the sharp book's) is the
    // better one, so "market" is shown only on a row without it.
    var shop = fresh(l.shop) && l.american === l.shop.draftkings ? l.shop : null;
    var cap = l.max_break_even;
    var capText = cap > 0.5 && cap < 1 ? "−" + Math.floor(100 * cap / (1 - cap)) : "sport";
    var sharp = shop && typeof l.shop.fair === "number" && typeof l.shop.edge === "number";
    return (
      '<li class="bet' + (on ? " is-picked" : "") + '" data-key="' + esc(key) + '">' +
      '<div class="bet-main">' +
      '<div class="bet-line">' +
      '<span class="bet-sport">' + esc(l.sport_label) + "</span>" +
      teamMark(l.sport, l.side) +
      '<span class="bet-side">' + teamName(l) + "</span>" +
      '<span class="bet-opp">' + (l.at_home ? "vs " : "@ ") + esc(l.opponent) + "</span>" +
      '<span class="bet-price">' + esc(l.display) + "</span>" +
      "</div>" +
      '<div class="bet-facts"' + (sharp && typeof l.fair === "number" ?
        ' data-market="' + Math.round(100 * l.fair) + '"' : "") + '>' +
      (l.start ? "<span>" + esc(l.start) + "</span>" : "") +
      '<span>score <b class="signal">' + esc(l.score) + "</b></span>" +
      "<span>needs <b>" + esc(l.break_even_display) + "</b></span>" +
      // The market's own chance for this side (the price with the vig taken
      // out). It sits beside "needs" because the gap between them is the vig
      // -- the cost of the bet before any opinion about the game.
      (!sharp && typeof l.fair === "number" ? "<span>market " + Math.round(100 * l.fair) + "%</span>" : "") +
      (l.past_cap ? '<span class="bet-cap">past ' + capText + ' cap</span>' : "") +
      picksSays(l) +
      "</div>" +
      '<div class="bet-record" data-evidence="market">' + esc(recordText(l.record)) + "</div>" +
      shopLine(shop) +
      (snapshotLines.get(key) || "") +
      (splitOf(l) ? '<div class="bet-warn bet-split">' + esc(splitOf(l)) + "</div>" : "") +
      (notes.length
        ? '<div class="bet-notes">' + notes.map(function (n) {
            return '<div class="bet-warn">' + esc(n) + "</div>";
          }).join("") + "</div>"
        : "") +
      "</div>" +
      '<button type="button" class="bet-add" aria-pressed="' + on + '" aria-label="' +
      (on ? "Remove " : "Add ") + esc(l.side) + ' to parlay">' + (on ? "✓" : "+") + "</button>" +
      "</li>"
    );
  }

  // PICKS DECIDES WHAT IS A BET (owner, 2026-12-22). Every side listed here as a
  // possible one carries that tab's answer, and none of this file's own.
  function picksSays(l) { return SP.picks ? SP.picks.tag(lastData, l.sport, l.id, l.side) : ""; }
  function splitOf(l) { return SP.picks ? SP.picks.split(lastData, l.sport, l.id) : ""; }
  function authority() {
    return !SP.picks ? "" : esc(SP.picks.standing(lastData, function (c) {
      return inView({ sport: c.sport, start_utc: c.start_utc });
    }));
  }

  function fresh(s) {
    var now = Date.now();
    return !!s && Date.parse(s.captured_at) <= now && now < Date.parse(s.expires_at);
  }

  function quoteDetails(s) {
    var stamp = function (t) {
      return new Date(t).toLocaleTimeString("en-US", {
        timeZone: "America/New_York", hour: "numeric", minute: "2-digit"
      });
    };
    var a = s.minimum_american;
    var threshold = typeof a === "number" ? " · Needs " +
      (a > 0 ? "+" + a : "−" + Math.abs(a)) + " or better" : "";
    return threshold + " · " + stamp(s.captured_at) + " ET · expires " + stamp(s.expires_at) + " ET";
  }

  // Remove expired quotes in an open tab without repainting the promo
  // editor, dropping keyboard focus, or switching back to a departed route.
  var expiryTimer;
  function expireQuotes() {
    clearTimeout(expiryTimer);
    var box = lastRoot && lastRoot.querySelector(".bets");
    if (!box) return;
    var next = Infinity, now = Date.now();
    box.querySelectorAll("[data-quote-until]").forEach(function (el) {
      var until = Date.parse(el.dataset.quoteUntil);
      if (until > now) next = Math.min(next, until);
      else {
        if (el.classList.contains("bet-shop")) {
          var facts = el.parentNode.querySelector(".bet-facts[data-market]");
          if (facts) {
            var market = document.createElement("span");
            market.textContent = "market " + facts.dataset.market + "%";
            facts.appendChild(market);
            delete facts.dataset.market;
          }
        }
        el.remove();
      }
    });
    var section = box.querySelector(".bet-edges");
    if (section) {
      var n = section.querySelectorAll(".bet-edge").length;
      section.querySelector(".bet-count").textContent = n;
      if (!n) section.querySelector(".bet-note").textContent = noEdges;
    }
    var archive = box.querySelector(".bet-snapshots");
    if (archive) {
      var remaining = archive.querySelectorAll("li").length;
      if (remaining) archive.querySelector(".bet-count").textContent = remaining;
      else archive.remove();
    }
    if (isFinite(next)) expiryTimer = setTimeout(expireQuotes, Math.min(2147483647, Math.max(1, next - now)));
  }
  document.addEventListener("visibilitychange", expireQuotes);
  // Picks' answers run out on a page left open. Text only: no field, row or
  // button is replaced (see onChange for why that matters).
  document.addEventListener("picks:lapse", function () {
    var line = lastRoot && lastRoot.querySelector(".bet-authority span"), says = lastRoot && lastRoot.querySelector(".bet-boost-says");
    if (line) line.innerHTML = authority();
    if (says) says.outerHTML = boostSays();
  });
  var noEdges = "No current, verified price edges in this view.";

  function shopLine(s) {
    if (!s || s.best_american == null) return "";
    var a = function (v) { return v > 0 ? "+" + v : "−" + Math.abs(v); };
    var elsewhere = s.best_book && s.best_book !== "DraftKings" && s.best_american !== s.draftkings;
    var parts = [];
    if (elsewhere) {
      parts.push("Best " + esc(a(s.best_american)) + " at " + esc(s.best_book) +
        (s.draftkings != null ? " (DraftKings " + esc(a(s.draftkings)) + ")" : ""));
    }
    // "Pinnacle 61.0% · worth -4.4% per $1" since 2026-12-10 (was "Sharp
    // chance 61.0% · -4.4% against the sharp price"): the reference by name,
    // and "worth ... per $1" as the tickets and price edges word it.
    if (typeof s.fair === "number" && typeof s.edge === "number") {
      parts.push(esc(shopRef) + " " + (100 * s.fair).toFixed(1) + '% · <span class="' +
        (s.edge > 0 ? "is-pos" : "is-neg") + '">worth ' + pct(s.edge, 1) + " per $1</span>");
    }
    if (!parts.length) return "";
    var line = parts.join(" · ");
    return '<div class="bet-shop" data-evidence="estimate" data-quote-until="' + esc(s.expires_at) + '">' +
      line.charAt(0).toUpperCase() + line.slice(1) + esc(quoteDetails(s)) + "</div>";
  }

  // PRICE EDGES: sides where a book the reader uses pays more than the sharp
  // reference's chance is worth. Market against market; the model is not
  // consulted. Not yet proven here: line_shop.py logs every one and the
  // record is what decides whether they pay.
  function edgesSection(board) {
    if (!board.shop_captured_at) return "";
    var ref = board.shop_reference || "Pinnacle";
    var a = function (v) { return v > 0 ? "+" + v : "−" + Math.abs(v); };
    var shown = (board.edges || []).filter(inView).filter(fresh);
    return (
      '<section class="bet-section bet-edges">' +
      '<h2 class="bet-h">Price edges <span class="bet-count">' + shown.length + "</span></h2>" +
      (shown.length
        ? '<p class="bet-note">' + tag("estimate") + ' ' + esc(ref) +
          ' alone says so. Picks also needs the other books to agree.</p>'
        : '<p class="bet-note">' + noEdges + '</p>') +
      (shown.length
        ? '<ul class="bet-list">' + shown.map(function (e) {
            return '<li class="bet bet-edge" data-quote-until="' + esc(e.expires_at) + '"><div class="bet-main"><div class="bet-line">' +
              '<span class="bet-sport">' + esc(String(e.sport).toUpperCase()) + "</span>" +
              '<span class="bet-side">' + esc(e.side) + "</span>" +
              '<span class="bet-opp">' + (e.at_home ? "vs " : "@ ") + esc(e.opponent) + "</span>" +
              '<span class="bet-price">' + esc(a(e.best_american)) + "</span></div>" +
              '<div class="bet-facts"><span>at ' + esc(e.best_book) + "</span>" +
              "<span>" + esc(ref) + " chance " + (100 * e.fair).toFixed(1) + "%</span>" +
              '<span class="is-pos" data-evidence="estimate">worth ' + pct(e.edge, 1) + " per $1</span>" + picksSays(e) +
              "<span>" + esc(quoteDetails(e)) + "</span></div></div></li>";
          }).join("") + "</ul>"
        : "") +
      "</section>"
    );
  }

  // BUILD YOUR OWN TICKET (2026-12-07), closed. Every priced game on one row,
  // both prices side by side, so two sides of one game never read as two
  // picks: the owner's screenshot of the flat leg list asked "Both sides of
  // the same game are picks?". The tickets above are built from these same
  // sides; here the reader picks his own. A + is offered only on a side up to
  // +100 (the ticket rule, parlay_boost.SUGGEST_LEG_MAX_AMERICAN): a longer
  // price is shown and cannot be added. No score, no record, no shop line --
  // the model chose none of these, and the model's own side is in the picks
  // above.
  function gameSide(l) {
    var key = legKey(l);
    var on = !!picked[key];
    var add = typeof l.decimal === "number" && l.decimal <= LEG_MAX_DEC + 1e-9;
    return (
      '<div class="bet-gside' + (on ? " is-picked" : "") + '" data-key="' + esc(key) + '">' +
      '<span class="bet-side">' + teamName(l) + "</span>" +
      '<span class="bet-price">' + esc(l.display) + "</span>" +
      '<span class="bet-gfacts">needs ' + esc(l.break_even_display) +
      (typeof l.fair === "number" ? " · market " + Math.round(100 * l.fair) + "%" : "") + "</span>" +
      (add
        ? '<button type="button" class="bet-add" aria-pressed="' + on + '" aria-label="' +
          (on ? "Remove " : "Add ") + esc(l.side) + ' to parlay">' + (on ? "✓" : "+") + "</button>"
        : '<span class="bet-add-none" title="Past +100: never a boost leg">—</span>') +
      "</div>"
    );
  }

  // The section's open state survives a re-render: every tap on a + repaints
  // the view, and a section that closed under the finger after each tap made
  // building a ticket here one leg per reopen (found by the browser suite,
  // 2026-12-07). render() reads it from the DOM before replacing it.
  var gamesOpen = false;

  function gamesSection(board) {
    if (!board.legs) return "";
    var order = [], byGame = {};
    board.legs.filter(inView).forEach(function (l) {
      var g = l.sport + ":" + l.id;
      if (!byGame[g]) { byGame[g] = []; order.push(g); }
      byGame[g].push(l);
    });
    var games = order.map(function (g) {
      // Away first, then home, as the game is written ("NYM @ WSH").
      return byGame[g].slice().sort(function (a, b) { return (a.at_home ? 1 : 0) - (b.at_home ? 1 : 0); });
    });
    return (
      '<details class="bet-games"' + (gamesOpen ? " open" : "") + ">" +
      '<summary class="bet-games-h">Build your own ticket <span class="bet-count">' + games.length +
      (games.length === 1 ? " game" : " games") + "</span></summary>" +
      '<p class="bet-note">Both sides of every priced game, not picks. Tap + to add a side to the tray ' +
      "(sides up to +100).</p>" +
      (games.length
        ? '<ul class="bet-list">' + games.map(function (sides) {
            var l = sides[0];
            return '<li class="bet bet-game" data-game="' + esc(l.sport + ":" + l.id) + '">' +
              '<div class="bet-line"><span class="bet-sport">' + esc(l.sport_label) + "</span>" +
              (l.start ? '<span class="bet-gstart">' + esc(l.start) + "</span>" : "") + "</div>" +
              '<div class="bet-gsides">' + sides.map(gameSide).join('<span class="bet-gat">@</span>') + "</div>" +
              "</li>";
          }).join("") + "</ul>"
        : '<div class="empty-state">No priced games in view.</div>') +
      "</details>"
    );
  }

  // THE MODEL'S PICKS, OPEN (2026-12-07; owner: "I wanted ML picks to place
  // bets on", then "Both, edges first"). Its side of each game it leans on,
  // with the record at similar prices on every row. They were closed at the
  // foot of the page for a few hours that day, as "Model leans: not bets";
  // the owner wanted them made better, not hidden. Nothing found makes them
  // pay at the price (CLAUDE.md, "Searched for a positive-ROI moneyline
  // rule"), so the note above the lists prints each sport's record at the
  // price, and says in words when every sport's is below zero. The picks stay
  // price-blind (invariant 1): nothing here re-ranks them by a price.
  //
  // TWO KINDS OF NUMBER, EACH UNDER ITS OWN LABEL (2026-12-22, evidence.js).
  // This read "Record at listed odds · W–L & ROI", with "Standalone picks lost
  // money in every league". Nobody staked anything, and 0 of 401 graded picks
  // had a price anybody confirmed could be had. So the headline is
  // what the ledger can say, wins beside what the prices needed, and the return
  // is kept (it is why the picks are not bets) as the simulation it is.
  // THE VERDICT IS PRINTED ONLY WHEN IT IS TRUE: "a loss in every league" when
  // every league is below zero.
  function gradedResults(board) {
    var rec = board.lean_record || {};
    var keys = Object.keys(rec);
    if (!keys.length) return '<p class="bet-note">No pick has been graded at a price yet.</p>';
    var lost = keys.every(function (k) { return rec[k].roi < 0; });
    var share = function (x) { return Math.round(100 * x) + "%"; };
    return '<div class="graded"><div data-evidence="market"><div>' + tag("market") + ' How often past picks won, and what their prices needed</div>' +
      '<div class="graded-grid">' + keys.map(function (k) {
        var r = rec[k], short = r.needed != null && r.hits / r.n < r.needed;
        return '<div><b>' + esc(r.sport_label) + '</b> ' + esc(r.hits) + ' of ' + esc(r.n) +
          ' <strong' + (short ? ' class="loss"' : "") + '>' + share(r.hits / r.n) + '</strong>' +
          (r.needed == null ? "" : '<span>needed ' + share(r.needed) + '</span>') + '</div>';
      }).join("") + '</div></div>' +
      '<div class="graded-warning" data-evidence="' + SP.evidence.known(rec[keys[0]].evidence) + '">' + tag(rec[keys[0]].evidence) +
      ' One unit on each at the last listed price would have returned ' + keys.map(function (k) {
        return esc(rec[k].sport_label) + " " + esc(pct(rec[k].roi, 1));
      }).join(", ") + (lost ? ": a loss in every league" : "") + '. Nobody confirmed those prices could be had.</div></div>';
  }

  function picksSection(board, sub) {
    var parlay = (board.parlay || []).filter(inView);
    var straight = (board.straight || []).filter(inView);
    var count = straight.length + parlay.length;
    var controls = "";
    if (straight.length && parlay.length) {
      controls = '<div class="pick-types" role="group" aria-label="Pick type">' +
        [["all", "All", count], ["straight", "Straight", straight.length], ["parlay", "Parlay", parlay.length]]
        .map(function (t) {
          return '<button type="button" data-pick-type="' + t[0] + '" aria-pressed="' +
            (pickType === t[0]) + '">' + t[1] + ' ' + t[2] + '</button>';
        }).join("") + '</div>';
    } else pickType = "all";
    return (
      '<section class="bet-picks">' +
      '<h2 class="bet-h bet-picks-h">Signal Score picks <span class="bet-count">' + count + "</span></h2>" +
      gradedResults(board) + controls +
      (count
        ? section("straight", "Straight bets", sub.straight, straight) +
          section("parlay", "Parlay pieces", sub.parlay, parlay)
        : '<div class="empty-state">No Signal Score picks in view.</div>') +
      "</section>"
    );
  }

  function section(type, title, sub, shown) {
    if (!shown.length) return "";
    // A repeated league-wide caution belongs above the list. Keep any
    // game-specific warning next to its own price, including on mixed slates.
    var shared = Object.create(null);
    var warnings = "";
    shown.forEach(function (leg) {
      if (shared[leg.sport]) return;
      var league = shown.filter(function (l) { return l.sport === leg.sport; });
      shared[leg.sport] = league.length < 2 ? [] : (leg.notes || []).filter(function (n) {
        return league.every(function (l) { return (l.notes || []).indexOf(n) >= 0; });
      });
      shared[leg.sport].forEach(function (n) {
        warnings += '<div class="bet-warn shared">' + esc(leg.sport_label) + ' · ' + esc(n) + '</div>';
      });
    });
    return (
      '<section class="bet-section" data-type="' + type + '"' +
      (pickType === "all" || pickType === type ? "" : " hidden") + '>' +
      // The count first, then the list's line, which may wrap on a phone.
      '<h3 class="bet-h bet-sub">' + esc(title) + ' <span class="bet-count">' + shown.length + "</span>" +
      (sub ? ' <span class="bet-sub-note">· ' + esc(sub) + "</span>" : "") + "</h3>" +
      warnings +
      '<ul class="bet-list">' + shown.map(function (l) { return row(l, shared[l.sport]); }).join("") + "</ul>" +
      "</section>"
    );
  }

  // A GAME THAT HAS STARTED IS NOT A BET. The page is static between deploys,
  // so the board's rows outlive their kickoffs: at 11:44 PM on 2026-11-11 two
  // 7:30 PM games were still listed. Each row now carries its start as an
  // instant (start_utc) and is dropped once the reader's own clock passes it.
  // A row with no instant (an older payload, a builder with no time) is kept:
  // hiding what cannot be dated would empty the board on a missing field.
  function live(l) {
    if (!l.start_utc) return true;
    var t = Date.parse(l.start_utc);
    return isNaN(t) || t > Date.now();
  }

  // THE DAY is the game's EASTERN date (invariant 3), from its start instant,
  // whatever the reader's own time zone: the slate is Eastern everywhere else
  // on the site. en-CA formats a date as YYYY-MM-DD. A row with no instant has
  // no day: it is under All and its sport, never under a day.
  var EASTERN = "America/New_York";
  function easternDay(ms) {
    return new Date(ms).toLocaleDateString("en-CA", { timeZone: EASTERN });
  }
  function legDay(l) {
    var t = l.start_utc ? Date.parse(l.start_utc) : NaN;
    return isNaN(t) ? null : easternDay(t);
  }
  function dayLabel(day) {
    var today = easternDay(Date.now());
    // Tomorrow from today's date at 12:00 UTC (07:00-08:00 Eastern), so a
    // daylight-saving night cannot make "24 hours later" the same date.
    var tomorrow = easternDay(Date.parse(today + "T12:00:00Z") + 864e5);
    if (day === today) return "Today";
    if (day === tomorrow) return "Tomorrow";
    return new Date(day + "T12:00:00Z").toLocaleDateString("en-US", { timeZone: "UTC", weekday: "short" });
  }
  function inView(l) {
    if (!live(l)) return false;
    if (sportFilter === "all") return true;
    if (sportFilter && sportFilter.indexOf("day:") === 0) return legDay(l) === sportFilter.slice(4);
    return l.sport === sportFilter;
  }
  // Games kept off every list above because a fact they turn on could not be
  // verified (bet_board.build). Named, or a missing game is a mystery.
  function heldNote(board) {
    var rows = (board.held || []).filter(inView);
    if (!rows.length) return "";
    return '<p class="bet-note bet-held">Held back: ' + rows.map(function (h) {
      return esc(h.away) + " @ " + esc(h.home) + " (" + esc((h.why || []).join("; ")) + ")";
    }).join(", ") + ". No bet until it is settled.</p>";
  }
  function shownLegs(board) {
    return sourceLegs(board).filter(inView);
  }

  // WHICH TICKET. A copy of parlay_boost.suggest, which holds the reasoning
  // and the measurements; tools/verify/run.js pins this copy to that module's
  // output on the same board. In short: a boost multiplies WINNINGS, so it is
  // worth most on the fewest legs the terms allow at the longest prices they
  // allow, and every extra leg costs another slice of vig. Two tickets are
  // named because "best" depends on what limits the stake:
  //   value   the highest boosted value per $1 (best when the promo caps the
  //           stake, as boosts nearly always do)
  //   growth  the highest expected growth of a bankroll staked at Kelly,
  //           f* = EV / b, g = P*ln(1 + f*b) + (1-P)*ln(1 - f*)
  // Legs are favourites only (nothing past +100): the owner's rule for boosted
  // parlays. The chance is the market's; the model is not consulted.
  var LEG_MAX_DEC = 2.0;          // +100
  var QUOTE_MS = 15 * 6e4;        // line_shop.QUOTE_TTL
  var EXTRA_LEGS = 2;
  var MAX_COMBOS = 1500000;

  function combos(n, r) {
    if (r < 0 || r > n) return 0;
    var out = 1;
    for (var i = 0; i < r; i++) out = Math.floor(out * (n - i) / (i + 1) + 0.5);
    return out;
  }

  function sameLegs(a, b) {
    return a.length === b.length && a.every(function (l, i) { return l === b[i]; });
  }

  function suggest(legs) {
    var out = { eligible: 0, qualifying: 0, skipped: [], value: null, growth: null, shared: [], opposed: [], why: null };
    var boostPct = num(promo.boost);
    if (boostPct == null || boostPct <= 0) { out.why = "no boost entered"; return out; }
    var boost = boostPct / 100;
    var floorDec = toDecimal(num(promo.floor));
    var minTotal = toDecimal(num(promo.total));
    // A single counts since 2026-12-07 (parlay_boost's SUGGEST_EXTRA_LEGS
    // block): Min legs 1 searches singles too, Max legs 1 singles only.
    var minLegs = Math.max(1, Math.floor(num(promo.legs) || 2));
    var maxLegs = num(promo.maxlegs) == null ? null : Math.floor(num(promo.maxlegs));
    if (maxLegs != null && maxLegs < minLegs) { out.why = "the most legs allowed is fewer than the fewest"; return out; }
    var pool = legs.filter(function (l) {
      if (typeof l.fair !== "number" || typeof l.decimal !== "number") return false;
      if (l.decimal > LEG_MAX_DEC + 1e-9) return false;
      if (floorDec != null && l.decimal < floorDec - 1e-9) return false;
      return true;
    });
    pool.sort(function (a, b) {
      return b.decimal - a.decimal || (a.side + " " + a.display < b.side + " " + b.display ? -1 : 1);
    });
    out.eligible = pool.length;
    if (pool.length < minLegs) { out.why = "fewer than " + minLegs + " legs fit these terms"; return out; }

    var bestValue = null, bestGrowth = null, chosen = [], games = {};
    function walk(start, need, dec, p) {
      if (need === 0) {
        if (minTotal != null && dec < minTotal - 1e-9) return;
        out.qualifying++;
        var net = (dec - 1) * (1 + boost);
        var ev = p * (1 + net) - 1;
        var f = 0, g = 0;
        if (net > 0 && ev > 1e-12) {
          f = Math.min(ev / net, 1 - 1e-9);
          g = p * Math.log(1 + f * net) + (1 - p) * Math.log(1 - f);
        }
        if (!bestValue || ev > bestValue.ev + 1e-12 ||
            (Math.abs(ev - bestValue.ev) <= 1e-12 && p > bestValue.p + 1e-12)) {
          bestValue = { ev: ev, p: p, dec: dec, f: f, legs: chosen.slice() };
        }
        if (g > 0 && (!bestGrowth || g > bestGrowth.g + 1e-15 ||
            (Math.abs(g - bestGrowth.g) <= 1e-15 && p > bestGrowth.p + 1e-12))) {
          bestGrowth = { ev: ev, p: p, dec: dec, f: f, g: g, legs: chosen.slice() };
        }
        return;
      }
      for (var i = start; i <= pool.length - need; i++) {
        // Both sides of a game can be legs (2026-12-07), never on one ticket:
        // exactly one of them wins. parlay_boost.suggest skips the same way.
        var g = pool[i].sport + ":" + pool[i].id;
        if (games[g]) continue;
        chosen.push(pool[i]);
        games[g] = true;
        walk(i + 1, need - 1, dec * pool[i].decimal, p * pool[i].fair);
        delete games[g];
        chosen.pop();
      }
    }
    var sizes = [];
    for (var size = minLegs; size <= minLegs + EXTRA_LEGS && size <= pool.length &&
         (maxLegs == null || size <= maxLegs); size++) {
      if (combos(pool.length, size) > MAX_COMBOS) { out.skipped.push(size); continue; }
      sizes.push(size);
    }
    sizes.forEach(function (n) { walk(0, n, 1, 1); });
    function ticket(c) {
      return { legs: c.legs, p: c.p, ev: c.ev, kelly: c.f, pays: toAmerican(1 + (c.dec - 1) * (1 + boost)) };
    }
    if (!bestValue) { out.why = "no combination of these legs meets the terms"; return out; }
    out.value = ticket(bestValue);
    out.growth = bestGrowth ? ticket(bestGrowth) : null;
    // The legs both tickets carry (parlay_boost.suggest's `shared`, where the
    // measurement behind reporting rather than avoiding them is written).
    if (bestGrowth && !sameLegs(bestValue.legs, bestGrowth.legs)) {
      out.shared = bestValue.legs.filter(function (l) { return bestGrowth.legs.indexOf(l) >= 0; });
      // The other side of a game the first ticket is on (parlay_boost.suggest
      // `opposed`): exactly one side wins, so the two can never both cash.
      bestGrowth.legs.forEach(function (l) {
        if (bestValue.legs.indexOf(l) >= 0) return;
        bestValue.legs.forEach(function (v) {
          if (v.sport === l.sport && String(v.id) === String(l.id)) out.opposed.push([v, l]);
        });
      });
    }
    if (!bestGrowth) out.why = "no qualifying ticket is worth its stake at this boost";
    return out;
  }

  // HOW THE NAMED TICKETS HAVE DONE (board.ticket_log, from boost_log.py). Each
  // morning the pipeline logs the tickets this page would name for five
  // typical promos and settles them when the games finish. No verdict:
  //
  // THE TICKETS SHARE LEGS (2026-12-06), so their record is set against a
  // RANGE, not an interval: if every leg won as often as its price said, the
  // cash rate and return these exact tickets would land in, simulated with
  // each distinct leg drawn once (boost_log.ticket_null). On the log of
  // 2026-12-06 that range ran from 7% to 50% for a stated 23%: one lost leg
  // sinks every ticket it is on. Then the legs themselves, which are separate
  // games: how often they won against what their prices said, with an
  // interval over game days. A payload from before this has neither, and the
  // sentence just stops after the counts.
  //
  // ONE RECORD PER LEG RULE (2026-12-07). `lead` names it: the rule the page
  // uses now, then the old lean-only tickets (board.ticket_log_lean), which
  // cannot speak for tickets built another way.
  function ticketLog(log, lead) {
    lead = lead || "Ticket record";
    if (!log || !log.logged) return "";
    if (!log.settled) {
      return '<p class="bet-note bet-log">' + esc(lead) + ": " + log.logged + " logged, none settled yet.</p>";
    }
    var whole = function (x) { return (100 * x).toFixed(0) + "%"; };
    var text = lead + ": " + log.cashed + " of " + log.settled +
      " reference tickets cashed (" + whole(log.cash_rate) + ", against " + whole(log.expected_rate) +
      " stated). Nobody was offered these promos. $1 on each would have returned " + pct(log.roi, 0) + ", against " + pct(log.expected_roi, 0) + " stated.";
    var nl = log.null;
    if (nl && nl.cash && nl.roi) {
      var inside = log.cash_rate >= nl.cash[0] - 1e-9 && log.cash_rate <= nl.cash[1] + 1e-9 &&
                   log.roi >= nl.roi[0] - 1e-9 && log.roi <= nl.roi[1] + 1e-9;
      text += " They share legs, so if every leg had won as often as its price said they would have cashed " +
        whole(nl.cash[0]) + " to " + whole(nl.cash[1]) + " of the time and returned " + pct(nl.roi[0], 0) +
        " to " + pct(nl.roi[1], 0) + ": what happened is " + (inside ? "inside" : "outside") + " that range.";
    }
    var lg = log.legs;
    if (lg && lg.n && typeof lg.gap === "number") {
      text += " Their " + lg.n + " legs won " + whole(lg.rate) + " against " + whole(lg.fair) + " by their prices (" +
        (lg.gap > 0 ? "+" : lg.gap < 0 ? "\u2212" : "") + Math.abs(100 * lg.gap).toFixed(1) + " points" +
        (lg.gap_ci ? ", " + pct(lg.gap_ci[0], 0).replace("%", "") + " to " + pct(lg.gap_ci[1], 0).replace("%", "") : "") +
        ").";
    }
    return '<p class="bet-note bet-log" data-evidence="' + SP.evidence.known(log.evidence) + '">' + tag(log.evidence) + " " + esc(text) + "</p>";
  }

  // THE RECORD, FOLDED (2026-12-10). The two sentences above ran to about
  // 130 words at the foot of every visit. They are kept word for word inside
  // a closed section whose summary carries the headline: the current rule's
  // cashed count against what was stated (the old lean-only record's, on a board
  // where the current rule has logged nothing). THE RETURN IS NOT IN IT since
  // 2026-12-22: "+36% per $1" headlined a page of bets, from 16 winners among 60
  // tickets for promos nobody was offered, where luck alone reaches from -55% to
  // +121%. It is inside, beside that range.
  var recordOpen = false;

  function recordBox(board) {
    var cur = board.ticket_log, old = board.ticket_log_lean;
    var body = ticketLog(cur, old ? "Ticket record (every priced side, from 2026-12-07)" : "Ticket record") +
      ticketLog(old, "Before that, tickets built from the model’s leans only");
    if (!body) return "";
    var head = cur && cur.logged ? cur : old;
    var sum = !head.settled ? head.logged + " logged, none settled yet"
      : head.cashed + " of " + head.settled + " cashed (" + Math.round(100 * head.cash_rate) + "%), " + Math.round(100 * head.expected_rate) + "% stated";
    return (
      '<details class="bet-fold bet-recordbox"' + (recordOpen ? " open" : "") + ">" +
      '<summary class="bet-fold-h" data-evidence="' + SP.evidence.known(head.evidence) + '">Ticket record ' + tag(head.evidence) + ' <span class="bet-count">' + esc(sum) + "</span></summary>" +
      body + "</details>"
    );
  }

  // HOW TO READ THIS PAGE (2026-12-10): every definition and caveat the
  // sections used to print in full, said once, closed by default. Nothing
  // here is a number; the numbers stay where they are read.
  var helpOpen = false;

  function helpBox(board) {
    var ref = board.shop_reference || "Pinnacle";
    var book = board.shop_books || "your book";
    var items = [
      ["Needs", "the win rate a price requires to break even, the book’s vig included."],
      ["Market", "the book’s own chance for a side: its two prices with the vig removed. Where prices were " +
        "shopped a row shows " + ref + "’s chance instead, the sharper estimate, and “worth” is what $1 at " +
        book + "’s price returns if that chance is right."],
      ["Score", "the Signal Score. It cannot see the price, so a high score is not value."],
      ["Past picks at similar prices", "how often the model’s graded picks won where the price needed the same ten-point band of " +
        "wins. It says nothing about today’s price. Under " + (board.proven_min_n || 30) + " picks it is too few to judge, and over that it is still only a count."],
      ["Price edges", "where " + book + " pays more than " + ref + "’s price says the side is worth (its two " +
        "prices with the vig removed). Market against market: the model is not consulted. Only sides " + ref +
        " prices from −250 to +100, where that chance was measured unbiased. Not yet proven here: each one " +
        "is logged and settled. Comparisons expire within 15 minutes. The minimum price gives positive " +
        "estimated value if the reference probability holds."]
    ].concat(Object.keys(SP.evidence.KINDS).map(function (k) { return SP.evidence.KINDS[k]; })).concat([
      ["Picks", "the only tab that recommends a bet. BET and NO BET mean every price behind the answer was checked in " +
        "the last 15 minutes. UNAVAILABLE means something it needs is missing or too old, so nobody can say. Everything " +
        "on this page is hypothetical, for working out prices."],
      ["Signal Score picks", "the Signal Score’s side of each game it leans on, graded at the price it was offered. " +
        "The Win Model on the Picks and Games tabs is a different model, for the NFL only, and can name the other club. " +
        "Parlay pieces are priced " + board.parlay_max + " or shorter, straight bets longer." +
        (board.singles_min == null ? "" : " At your singles line (" + board.singles_min + " or longer) " +
          "there is no measured edge: the model has not beaten the price.") +
        " The price cap varies by sport."],
      ["Boost tickets", "a boost multiplies the winnings, so it is worth most on the fewest legs at the " +
        "longest prices the terms allow. Legs are every priced side up to +100, never two from one game, " +
        "chosen by the price alone. Take the first ticket when the promo caps your stake; the second " +
        "cashes more often and grows a bankroll fastest (Kelly). Kelly is a ceiling: most bettors stake a " +
        "fraction of it. Two tickets that share a leg lose together."],
      ["Chances", "every chance on a ticket or in the tray is the book’s price with the vig removed, legs " +
        "treated as independent: the market’s, not the model’s. Each leg’s is only known to about ±3.5 points."],
      ["Days", "each day chip holds the games starting that day, Eastern time, and everything on the page " +
        "follows the chip. A game that has started leaves the board."]
    ]);
    return (
      '<details class="bet-fold bet-help"' + (helpOpen ? " open" : "") + ">" +
      '<summary class="bet-fold-h">How to read this page</summary>' +
      '<dl class="bet-help-list">' + items.map(function (it) {
        return "<dt>" + esc(it[0]) + "</dt><dd>" + esc(it[1]) + "</dd>";
      }).join("") + "</dl></details>"
    );
  }

  // The last suggestion painted, so "Use these legs" loads exactly the ticket
  // on screen rather than re-deriving one.
  var lastTickets = null;

  function ticketCard(kind, title, t, shared, opposed) {
    return (
      '<div class="bet-ticket" data-ticket="' + kind + '" data-evidence="estimate">' +
      '<div class="bet-ticket-head"><span class="bet-ticket-title"><span class="bet-hypo">Hypothetical</span> ' + esc(title) + "</span>" +
      '<span class="bet-ticket-pays">pays ' + esc(t.pays) + "</span></div>" +
      '<div class="bet-ticket-legs">' + t.legs.map(function (l) {
        return '<span class="bet-ticket-leg">' + teamMark(l.sport, l.side) + teamName(l) + " " + esc(l.display) + "</span>";
      }).join("") + "</div>" +
      '<div class="bet-ticket-facts"><span>cashes ' + (100 * t.p).toFixed(1) + "%</span>" +
      '<span class="' + (t.ev > 0 ? "is-pos" : "is-neg") + '">worth ' + pct(t.ev, 1) + " per $1</span>" +
      // Full Kelly, as a ceiling: the usual practice is a fraction of it,
      // because each leg's chance is only known to a few points.
      (t.kelly > 0 ? '<span class="bet-ticket-kelly">Kelly: at most ' + (100 * t.kelly).toFixed(1) + "% of bankroll</span>" : "") +
      '<button type="button" class="bet-ticket-use" data-ticket-use="' + kind + '">Use these legs</button></div>' +
      // One losing leg in common sinks both tickets. Named, not avoided: a
      // second ticket off the first's legs was usually worth nothing.
      (shared && shared.length ? '<div class="bet-ticket-shared">Shares ' + esc(shared.map(function (l) {
        return l.side + " " + l.display; }).join(" · ")) + " with the ticket above: if " +
        (shared.length === 1 ? "it loses" : "any of them loses") + ", both tickets lose.</div>" : "") +
      // The other side of a game the ticket above is on: they cannot both
      // cash. Named for the same reason as a shared leg.
      (opposed && opposed.length ? '<div class="bet-ticket-shared bet-ticket-opposed">Takes ' +
        esc(opposed.map(function (o) { return o[1].side + " " + o[1].display + " where the ticket above takes " +
          o[0].side + " " + o[0].display; }).join("; ")) +
        ": these two tickets can never both cash.</div>" : "") +
      "</div>"
    );
  }

  // PICKS' ANSWER TO THE SAME BOOST, above this page's own tickets. On 2026-12-22
  // the two tabs answered one boost with NO BET and "worth +25.6%".
  function boostSays() {
    var day = sportFilter && sportFilter.indexOf("day:") === 0 ? sportFilter.slice(4) : null;
    var a = SP.picks && SP.picks.boost(lastData, day);
    if (!a || a.code === "no_terms") return "";
    return '<div class="bet-boost-says">' + SP.picks.pill(a.status) + " <span><b>Picks’ answer to this boost.</b> " +
      esc(a.status === "BET" ? a.boost.ticket.legs.map(a.name).join(" + ") + ", worth " + pct(a.boost.ticket.ev, 1) + " per $1 after its checks." : a.line) +
      "</span></div>";
  }

  function tickets(board) {
    var s = suggest(shownLegs(board));
    lastTickets = s;
    var day = sportFilter && sportFilter.indexOf("day:") === 0;
    // A day with no ticket says whether the whole board has one, so a quiet
    // night does not read as "nothing to bet" when the weekend has plenty.
    var wider = "";
    if (day && !s.growth && s.why !== "no boost entered") {
      var all = suggest(sourceLegs(board).filter(live));
      if (all.growth) wider = " Across every day on the board there is one: tap All.";
    }
    if (s.why === "no boost entered") {
      return '<div class="bet-tickets is-empty">The best tickets appear here once a boost is entered. ' +
        "A boosted single is Min legs 1, Max legs 1.</div>";
    }
    var same = s.value && s.growth && sameLegs(s.value.legs, s.growth.legs);
    var cards = "";
    if (s.value && s.growth) {
      cards = same
        ? ticketCard("value", "Best value per $1, and best for bankroll growth", s.value)
        : ticketCard("value", "Best value per $1", s.value) + ticketCard("growth", "Best for bankroll growth", s.growth, s.shared, s.opposed);
    }
    // The heading lives in boostSection (2026-12-10), outside this block, so
    // the block onChange swaps holds no heading and no field. One line of
    // fine print: what the legs are and whose chance it is; which ticket to
    // take, and why, is in helpBox.
    return (
      '<div class="bet-tickets">' + boostSays() +
      (cards || '<div class="bet-tickets-none">' + esc(s.why ? s.why.charAt(0).toUpperCase() + s.why.slice(1) + "." : "") +
        (s.value && !s.growth ? " The closest is " + esc(s.value.legs.map(function (l) {
          return l.side + " " + l.display; }).join(" · ")) + ", worth " + pct(s.value.ev, 1) + " per $1." : "") +
        esc(wider) + "</div>") +
      '<div class="bet-tray-fine">From ' + s.eligible + " leg" + (s.eligible === 1 ? "" : "s") +
      " that fit: every priced side up to +100, never two from one game, chosen by the price alone. " +
      "Chances are the book’s own, about ±3.5 points a leg, and not checked against other books." +
      (s.skipped.length ? " Tickets of " + s.skipped.join(" and ") + " legs were not searched (too many)." : "") +
      "</div></div>"
    );
  }

  // THE BOOST, AS ONE BLOCK (2026-12-10): its heading, the folded terms and
  // the tickets they name. The tray stays outside it, a child of the page,
  // because its sticky position is bounded by its parent.
  function boostSection(board) {
    var day = sportFilter && sportFilter.indexOf("day:") === 0 ? sportFilter.slice(4) : null;
    return (
      '<section class="bet-boost">' +
      '<h2 class="bet-h bet-boost-h">Boost tickets' + (day ? " · " + esc(dayLabel(day)) : "") + "</h2>" +
      promoForm() +
      tickets(board) +
      '<p class="bet-note bet-offer-link">Stake limits, winnings caps and the prices on your slip: <a href="#/offer">Offer calculator</a></p>' +
      "</section>"
    );
  }

  // THE TRAY. Combined decimal odds are the product of the legs'; the win rate
  // that price needs is its reciprocal, which is the product of the legs'
  // break-evens -- so a four-leg parlay of -200s needs 0.667^4 = 20%, and
  // shows it. "From records" appears only when every leg's price band is
  // proven; otherwise it says why it cannot.
  function tray(board) {
    var legs = tappable(board).filter(function (l) { return live(l) && picked[legKey(l)]; });
    if (!legs.length) {
      return '<div class="bet-tray is-empty">Tap + on any row to build a parlay.</div>';
    }
    var dec = legs.reduce(function (p, l) { return p * l.decimal; }, 1);
    var american = dec >= 2 ? "+" + Math.round((dec - 1) * 100) : "−" + Math.round(100 / (dec - 1));
    var needs = Math.round(100 / dec) + "%";
    // ONE CHANCE, THE MARKET'S (2026-12-22). This line also multiplied the win
    // rates of past picks in each leg's price band and printed "18% from
    // records", beside "no proven record for every leg" where it could not: a
    // second chance for the same ticket, from picks that do not beat their prices.
    return (
      '<div class="bet-tray">' +
      '<div class="bet-tray-main">' +
      '<span class="bet-tray-legs">' + legs.length + (legs.length === 1 ? " leg" : " legs") + "</span>" +
      '<span class="bet-tray-price">' + american + "</span>" +
      '<span class="bet-tray-needs">needs ' + needs + "</span>" +
      '<button type="button" class="bet-clear">Clear</button>' +
      "</div>" +
      '<div class="bet-tray-sub">' + esc(legs.map(function (l) { return l.side + " " + l.display; }).join(" · ")) + "</div>" +
      boostLines(legs, dec) +
      "</div>"
    );
  }

  function filters(board) {
    var sports = [], days = [];
    sourceLegs(board).filter(live).forEach(function (l) {
      if (sports.indexOf(l.sport) < 0) sports.push(l.sport);
      var d = legDay(l);
      if (d && days.indexOf(d) < 0) days.push(d);
    });
    days.sort();
    var isDay = sportFilter && sportFilter.indexOf("day:") === 0;
    var have = sportFilter === "all" || (isDay ? days.indexOf(sportFilter.slice(4)) >= 0
                                               : sports.indexOf(sportFilter) >= 0);
    if (sportFilter === null || !have) {
      // Also re-settles a choice the board no longer has (the slate turned
      // over, or the day's last game started, while the page stayed open),
      // instead of showing nothing.
      sportFilter = days.length ? "day:" + days[0]
        : sports.indexOf(DEFAULT_SPORT) >= 0 ? DEFAULT_SPORT : "all";
    }
    var labels = {};
    sourceLegs(board).forEach(function (l) { labels[l.sport] = l.sport_label; });
    var opts = days.map(function (d) { return ["day:" + d, dayLabel(d)]; })
      .concat([["all", "All"]])
      .concat(sports.map(function (s) { return [s, labels[s]]; }));
    return (
      '<div class="bet-filters" role="group" aria-label="Day or league"><div class="filter-line">' +
      opts.map(function (o) {
        // data-bet-sport, NOT data-sport: insights.js's root click handler
        // treats any [data-sport] as the league picker, so the shared name
        // swallowed these taps and moved the global league selection instead.
        return (o[0] === "all" && days.length ? '</div><div class="filter-line">' : "") +
          '<button type="button" class="bet-filter" data-bet-sport="' + esc(o[0]) + '" aria-pressed="' +
          (sportFilter === o[0]) + '">' + esc(o[1]) + "</button>";
      }).join("") +
      "</div></div>"
    );
  }

  function render(data, root) {
    if (!teamMark || data !== lastData) {
      teamMark = SP.sport.teamMarks(data || {});
      teamColors.clear();
      var games = data && data.insights && data.insights.games;
      (games || []).forEach(function (game) {
        [game.away, game.home].forEach(function (team) {
          if (team && /^#[a-f0-9]{6}$/i.test(team.color)) teamColors.set(game.sport + ":" + team.abbr, team.color);
        });
      });
    }
    lastData = data;
    lastRoot = root;
    var board = data && data.insights && data.insights.bets;
    if (!board) {
      root.innerHTML = '<div class="empty-state">No bets board in this update.</div>';
      return;
    }
    var line = board.parlay_max;
    shopRef = board.shop_reference || "Pinnacle";
    // Every closed-by-default section keeps the reader's open or close
    // across a re-render (each tap repaints the view).
    var games = root.querySelector(".bet-games");
    if (games) gamesOpen = games.open;
    var snapshots = root.querySelector(".bet-snapshots");
    if (snapshots) snapshotsOpen = snapshots.open;
    var box = root.querySelector(".bet-promo-box");
    if (box) promoOpen = box.open;
    var rec = root.querySelector(".bet-recordbox");
    if (rec) recordOpen = rec.open;
    var help = root.querySelector(".bet-help");
    if (help) helpOpen = help.open;
    var chips = filters(board);     // settles sportFilter before anything reads it
    // Started GAMES, counted once however many sides of them are listed.
    var gone = {};
    tappable(board).forEach(function (l) { if (!live(l)) gone[l.sport + ":" + l.id] = true; });
    var started = Object.keys(gone).length;
    // THE OWNER'S SINGLES LINE (-150 or longer, 2026-11-10) is narrower than
    // the list's own -200 split, so the list says how many rows meet it. It
    // also says what was measured there, because a list headed "Straight
    // bets" reads as a recommendation and the evidence does not make one:
    // the model's NFL picks at -150 or longer returned -7.4% over 279 at
    // closing prices (nfl_odds_backtest.py).
    var singles = board.singles_min;
    var singleCount = (board.straight || []).filter(function (l) {
      return inView(l) && singles != null && l.american >= singles;
    }).length;
    // In the list's heading since 2026-12-10; "no measured edge there" is in
    // helpBox, and each row's record at its price says it where it is read.
    var sub = {
      parlay: line + " or shorter",
      straight: "longer than " + line + (singles == null ? "" :
        " · " + singleCount + " at your singles line (" + singles + " or longer)")
    };
    root.innerHTML =
      '<div class="bets">' +
      chips +
      '<p class="bet-note bet-authority">A calculator, not advice. Only <a href="#/picks">Picks</a> recommends a bet. <span>' + authority() + "</span></p>" +
      '<details class="bet-review"><summary>Model comparison <span class="bet-count">simulated</span></summary><div>Loading replay…</div></details>' +
      boostSection(board) +
      edgesSection(board) +
      snapshotSection(board) +
      picksSection(board, sub) +
      tray(board) +
      gamesSection(board) +
      recordBox(board) +
      heldNote(board) +
      (started || board.unpriced ? '<p class="bet-note bet-foot">' +
        (started ? started + " game" + (started === 1 ? " has" : "s have") +
          " started and " + (started === 1 ? "is" : "are") + " off the board. " : "") +
        (board.unpriced ? board.unpriced + " more pick" + (board.unpriced === 1 ? " has" : "s have") +
          " no price from the book." : "") + "</p>" : "") +
      helpBox(board) +
      "</div>";
    var review = root.querySelector(".bet-review");
    review.addEventListener("toggle", function () {
      if (!review.open || review.dataset.loaded) return;
      review.dataset.loaded = "yes";
      var target = review.querySelector("div");
      fetch("roi.json", {cache:"no-cache"}).then(function (r) {
        if (!r.ok) throw new Error("Replay unavailable");
        return r.json();
      }).then(function (data) { window.renderROI(target, data); })
        .catch(function () { target.textContent = "Replay unavailable for this build."; });
    });
    expireQuotes();
  }

  // One delegated handler for the whole view: filter chips, the add buttons,
  // and Clear. Re-rendering from the last data is cheap and keeps the tray and
  // the rows' pressed state from ever disagreeing.
  function onClick(e) {
    if (!lastRoot || !lastRoot.contains(e.target)) return;
    var type = e.target.closest("[data-pick-type]");
    if (type) {
      pickType = type.dataset.pickType;
      lastRoot.querySelectorAll("[data-pick-type]").forEach(function (button) {
        button.setAttribute("aria-pressed", button === type);
      });
      lastRoot.querySelectorAll(".bet-picks [data-type]").forEach(function (section) {
        section.hidden = pickType !== "all" && section.dataset.type !== pickType;
      });
      return;
    }
    var f = e.target.closest(".bet-filter");
    var add = e.target.closest(".bet-add");
    var clear = e.target.closest(".bet-clear");
    var use = e.target.closest(".bet-ticket-use");
    if (use) {
      // Load the ticket on screen into the tray, replacing whatever was
      // picked: the tray then shows its sums and the rows show their ticks.
      var t = lastTickets && lastTickets[use.getAttribute("data-ticket-use")];
      if (!t) return;
      picked = {};
      t.legs.forEach(function (l) { picked[legKey(l)] = true; });
    } else if (f) {
      sportFilter = f.getAttribute("data-bet-sport");
      pickType = "all";
    }
    else if (add) {
      // The nearest keyed element: a pick row, or one side of a game row
      // (which holds two sides, so the row itself carries no key).
      var key = add.closest("[data-key]").getAttribute("data-key");
      if (picked[key]) delete picked[key]; else picked[key] = true;
    } else if (clear) picked = {};
    else return;
    render(lastData, lastRoot);
  }
  document.addEventListener("click", onClick);

  // Promo fields commit on `change` (blur or Enter), not on every keystroke,
  // and a change repaints ONLY THE TRAY, never the whole view. Both halves
  // were found by the browser suite on 2026-11-10:
  //   * typing a boost and then tapping "+" on a row blurs the field, which
  //     fires `change` between the tap's mousedown and its click. Rebuilding
  //     the rows there replaced the button under the finger and the tap was
  //     silently lost -- the leg never joined the parlay;
  //   * rebuilding the view also removes the focused field, and that removal
  //     fires a second `change` from inside the render, which threw.
  // Swapping the tray alone touches neither the rows nor the fields.
  function onChange(e) {
    if (!lastRoot || !lastRoot.contains(e.target)) return;
    var input = e.target.closest && e.target.closest(".bet-promo-input");
    if (!input) return;
    promo[input.getAttribute("data-promo")] = input.value;
    savePromo();
    var board = lastData && lastData.insights && lastData.insights.bets;
    if (!board) return;
    // The tray and the suggested tickets both read the promo; neither holds a
    // field or a row, so swapping them is safe for the reasons above.
    [[".bet-tray", tray], [".bet-tickets", tickets]].forEach(function (pair) {
      var old = lastRoot.querySelector(pair[0]);
      if (!old) return;
      var holder = document.createElement("div");
      holder.innerHTML = pair[1](board);
      old.parentNode.replaceChild(holder.firstChild, old);
    });
    // The folded box's one-line summary of the terms (2026-12-10): text in
    // the <summary>, beside the fields but not holding one, so it is as safe
    // to rewrite as the tray.
    var terms = lastRoot.querySelector(".bet-promo-terms");
    if (terms) terms.textContent = promoSummary();
  }
  document.addEventListener("change", onChange);

  // FOR THE PICKS TAB: what the saved terms can make of the day's legs.
  // `judge(leg)` says {fair, sure, until}: the chance the betting rule allows it
  // (for a leg nobody could check, the most it ever could), whether every input
  // was checked, and when that runs out. Python's copy is decision_log.boost_answer.
  //   ticket  the best ticket of checked legs, if it is worth its stake
  //   hope    whether one would be with the unchecked legs at their best
  function boostAfter(board, judge, day) {
    var saved = null;
    try { saved = window.localStorage.getItem(PROMO_DAY_KEY); } catch (err) { /* unknown day */ }
    var pct = num(promo.boost), out = { entered: pct != null && pct > 0, terms: promoSummary(), day: saved, ticket: null, least: null };
    if (!out.entered) return out;
    var pool = sourceLegs(board).filter(function (l) {
      return live(l) && (!day || legDay(l) === day);
    }).map(function (l) { return Object.assign({}, l, judge(l)); });
    function best(legs) { var t = suggest(legs).value; return t && t.ev > 0 ? t : null; }
    var games = {};
    pool.forEach(function (l) { games[l.sport + ":" + l.id] = true; });
    out.need = Math.max(1, Math.floor(num(promo.legs) || 2));
    out.games = Object.keys(games);
    out.legs = pool.length;
    out.unsure = pool.filter(function (l) { return !(l.sure && l.until > Date.now()); }).length;
    out.ticket = best(pool.filter(function (l) { return l.sure; }));
    out.hope = !!best(pool);
    // When the first price read behind any leg runs out. NaN when one has no time.
    out.readUntil = Math.min.apply(null, pool.map(function (l) { return Date.parse(l.price_captured_at || "") + QUOTE_MS; }));
    if (out.ticket) {
      out.least = toAmerican(1 / out.ticket.p);
      out.until = Math.min.apply(null, out.ticket.legs.map(function (l) { return l.until; }));
    }
    return out;
  }

  // `rules` is for the offer calculator (offer-math.js, 2026-12-24): one reading of an
  // odds field, one +100 leg limit and one 15-minute limit on a price, not two.
  SP.bets = { render: render, boost: boostAfter,
              rules: { num: num, toDecimal: toDecimal, toAmerican: toAmerican, signed: signed, combos: combos, LEG_MAX_DEC: LEG_MAX_DEC, MAX_COMBOS: MAX_COMBOS, QUOTE_MS: QUOTE_MS } };
})();
