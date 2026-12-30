// The Track record page (#/record, 2026-12-24): what past picks did, the Signal Score's
// picks for the games ahead, the price comparisons, and what every word means. It was the
// Bets tab until the owner asked for one place to pick winners and build a parlay: the
// promo form, the "+" buttons, the tray and the named boost tickets went to the Parlay
// section (parlay.js) and the offer calculator inside it (offers.js), so the same terms are
// never typed twice. Nothing that was a RECORD went.
//
// Rendered from data.insights.bets, which bet_board.py builds. Every number on a row is
// computed there, so this file only lays it out.
//
// TWO THINGS HERE ARE NOT DRAWN AND MUST STAY:
//   * `suggest`, a copy of parlay_boost.suggest, which boost_log.py logs every morning. The
//     verified answer to a boost is built on it (`boostAfter`, for picks.js), and
//     tools/verify/run.js pins it to that module's own output;
//   * `rules`: one reading of an odds field, one +100 leg limit and one 15-minute limit on
//     a price, for the calculator and the Parlay section.
//
// CROSS-SPORT ON PURPOSE. Every other insights view is scoped to the league picker; this one
// has its own filter and ignores the picker's selection.
//
// It never ranks or colours a row as "good". A Signal Score cannot see price, and until a
// price band has PROVEN_MIN_N graded picks there is nothing to say a pick beats its price --
// the rows say so rather than implying it.
(function () {
  "use strict";
  var SP = (window.SP = window.SP || {});

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  var teamMark;
  var teamColors = new Map();

  function teamName(leg) {
    var color = teamColors.get(leg.sport + ":" + leg.side);
    return color ? '<span class="team-ink" style="--team:' + color + '">' + esc(leg.side) + '</span>' : esc(leg.side);
  }
  //
  // THE FILTER OPENS ON THE SOONEST DAY WITH A GAME (2026-12-06), one chip per Eastern day,
  // then All, then the leagues. A board whose rows carry no start instant (an older payload)
  // opens on NFL when it has leans and All otherwise. null means "not chosen yet": the
  // default is settled at the first render that has a board, and after that the reader's own
  // tap is never overridden (unless the board no longer has it).
  var DEFAULT_SPORT = "nfl";
  var pickType = "all";
  var sportFilter = null;     // "day:YYYY-MM-DD", "all", or a sport key
  var lastData = null;
  var lastRoot = null;

  function legKey(l) { return l.sport + ":" + l.id + ":" + l.side; }
  // What kind of number is it: evidence.js draws the label.
  function tag(kind) { return SP.evidence.tag(kind); }

  // Every side on the board, each once: the market legs, then any lean they do not cover (an
  // older payload has leans only).
  function leans(board) { return (board.straight || []).concat(board.parlay || []); }
  function listed(board) {
    var seen = {}, out = [];
    (board.legs || []).concat(leans(board)).forEach(function (l) {
      var k = legKey(l);
      if (!seen[k]) { seen[k] = true; out.push(l); }
    });
    return out;
  }
  // What the chips and the boost's search are built from: the market legs, or the leans
  // on a payload from before 2026-12-07.
  function sourceLegs(board) { return board.legs ? board.legs : leans(board); }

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
    // ONE FAIR CHANCE PER ROW (2026-12-10). Where prices were shopped the row
    // printed "market 68%" and, a line lower, "Sharp chance 68.1%": two
    // estimates of one number. The shop line's (the sharp book's) is the
    // better one, so "market" is shown only on a row without it.
    var shop = fresh(l.shop) && l.american === l.shop.draftkings ? l.shop : null;
    var cap = l.max_break_even;
    var capText = cap > 0.5 && cap < 1 ? "−" + Math.floor(100 * cap / (1 - cap)) : "sport";
    var sharp = shop && typeof l.shop.fair === "number" && typeof l.shop.edge === "number";
    return (
      '<li class="bet" data-key="' + esc(key) + '">' +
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

  // Remove expired quotes in an open tab without repainting the page,
  // dropping keyboard focus, or switching back to a departed route.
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
  // Picks' answers run out on a page left open. Text only: no row or button is replaced.
  document.addEventListener("picks:lapse", function () {
    var line = lastRoot && lastRoot.querySelector(".bet-authority span");
    if (line) line.innerHTML = authority();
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
        [["all", "All", count], ["straight", "Longer odds", straight.length], ["parlay", "Shorter odds", parlay.length]]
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
        ? section("straight", "Longer odds", sub.straight, straight) +
          section("parlay", "Shorter odds", sub.parlay, parlay)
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
  // WHICH TICKET A BOOST IS WORTH MOST ON. A copy of parlay_boost.suggest, which holds the
  // reasoning and the measurements; tools/verify/run.js pins this copy to that module's
  // output on the same board. Not drawn since 2026-12-24: the verified answer (`boostAfter`)
  // is its one reader here. `promo` is the offer's terms as typed: {boost, legs, maxlegs,
  // total, floor}. In short: a boost multiplies WINNINGS, so it is worth most on the fewest
  // legs the terms allow at the longest prices they allow, and every extra leg costs another
  // slice of vig. Two tickets come back because "best" depends on what limits the stake:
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

  // Whether a leg is shorter than the shortest price an offer allows. Its own American price
  // decides, because the board's decimal is rounded to six places: until 2026-12-26 a -155 leg
  // was refused as shorter than -155. parlay_boost.shorter_than, which has the rest of it.
  function shorterThan(l, floor) {
    var line = toDecimal(floor), own = toDecimal(num(l.american));
    return line != null && (own == null ? l.decimal < line - 1e-9 : own < line);
  }

  // What a minimum total is held to: a leg's decimal price from its own American one. The
  // board's six places, multiplied, put -300 and -200 at 1.9999995 and "under +100"
  // (2026-12-26). What a ticket pays still comes from `decimal`. parlay_boost.own_price, which
  // has why the tolerance is no wider.
  function ownPrice(l) {
    var own = toDecimal(num(l.american));
    return own == null ? l.decimal : own;
  }

  function sameLegs(a, b) {
    return a.length === b.length && a.every(function (l, i) { return l === b[i]; });
  }

  function suggest(legs, promo) {
    var out = { eligible: 0, qualifying: 0, skipped: [], value: null, growth: null, shared: [], opposed: [], why: null };
    var boostPct = num(promo.boost);
    if (boostPct == null || boostPct <= 0) { out.why = "no boost entered"; return out; }
    var boost = boostPct / 100;
    var floor = num(promo.floor);
    var minTotal = toDecimal(num(promo.total));
    // A single counts since 2026-12-07 (parlay_boost's SUGGEST_EXTRA_LEGS
    // block): Min legs 1 searches singles too, Max legs 1 singles only.
    var minLegs = Math.max(1, Math.floor(num(promo.legs) || 2));
    var maxLegs = num(promo.maxlegs) == null ? null : Math.floor(num(promo.maxlegs));
    if (maxLegs != null && maxLegs < minLegs) { out.why = "the most legs allowed is fewer than the fewest"; return out; }
    var pool = legs.filter(function (l) {
      if (typeof l.fair !== "number" || typeof l.decimal !== "number") return false;
      if (l.decimal > LEG_MAX_DEC + 1e-9) return false;
      return !shorterThan(l, floor);
    });
    pool.sort(function (a, b) {
      return b.decimal - a.decimal || (a.side + " " + a.display < b.side + " " + b.display ? -1 : 1);
    });
    out.eligible = pool.length;
    if (pool.length < minLegs) { out.why = "fewer than " + minLegs + " legs fit these terms"; return out; }

    var bestValue = null, bestGrowth = null, chosen = [], games = {}, own = pool.map(ownPrice);
    function walk(start, need, dec, at, p) {
      if (need === 0) {
        if (minTotal != null && at < minTotal - 1e-9) return;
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
        walk(i + 1, need - 1, dec * pool[i].decimal, at * own[i], p * pool[i].fair);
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
    sizes.forEach(function (n) { walk(0, n, 1, 1, 1); });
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

  // WHAT THE WORDS MEAN (2026-12-10): every definition and caveat, said once, closed by
  // default. Nothing here is a number; the numbers stay where they are read.
  var helpOpen = false;

  function helpBox(board) {
    var ref = board.shop_reference || "Pinnacle";
    var book = board.shop_books || "your book";
    var items = [
      ["Market’s chance", "the number on the Winners list. The average of the other books’ prices with their cut taken out, while DraftKings’ price is " +
        "still the one they were compared with. DraftKings’ own two prices with its cut taken out when it is not. Each game says which."],
      ["Suggested parlay", "the ticket most likely to win among those that pay back what you chose, stake included. Its teams come from the Winners list, " +
        "one a game. The chances are multiplied, which is right only when the games have nothing to do with each other."],
      ["Needs", "the win rate a price requires to break even, the book’s vig included."],
      ["Market, on this page", "the book’s own chance for a side: its two prices with the vig removed. Where prices were " +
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
      ["A verified bet", "only the Winners list gives one. BET and “No bet” mean every price behind the answer was checked in " +
        "the last 15 minutes. Any other label says what is missing or too old, so nobody can say."],
      ["Signal Score picks", "the Signal Score’s side of each game it leans on, graded at the price it was offered. " +
        "The Win Model is a different model, for the NFL only, and can name the other club. " +
        "The two lists are split at " + board.parlay_max + "." +
        (board.singles_min == null ? "" : " At your singles line (" + board.singles_min + " or longer) " +
          "there is no measured edge: the model has not beaten the price.") +
        " The price cap varies by sport."],
      ["Reference tickets", "the tickets our search names each morning for five typical boosts nobody was offered, built from " +
        "every side up to +100 by price alone. They are not the suggested parlay, which has no record yet."],
      ["Chances", "each one is only known to about ±3.5 points a team."],
      ["Days", "each day chip holds the games starting that day, Eastern time. A game that has started leaves the board."]
    ]);
    return (
      '<details class="bet-fold bet-help"' + (helpOpen ? " open" : "") + ">" +
      '<summary class="bet-fold-h">What the words mean</summary>' +
      '<dl class="bet-help-list">' + items.map(function (it) {
        return "<dt>" + esc(it[0]) + "</dt><dd>" + esc(it[1]) + "</dd>";
      }).join("") + "</dl></details>"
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
        // data-bet-sport, NOT data-sport: insights.js's root click handler treats any
        // [data-sport] as the league picker.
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
      root.innerHTML = '<div class="empty-state">No records in this update.</div>';
      return;
    }
    var line = board.parlay_max;
    shopRef = board.shop_reference || "Pinnacle";
    // Every closed-by-default section keeps the reader's open or close
    // across a re-render (each tap repaints the view).
    var snapshots = root.querySelector(".bet-snapshots");
    if (snapshots) snapshotsOpen = snapshots.open;
    var rec = root.querySelector(".bet-recordbox");
    if (rec) recordOpen = rec.open;
    var help = root.querySelector(".bet-help");
    if (help) helpOpen = help.open;
    var chips = filters(board);     // settles sportFilter before anything reads it
    // Started GAMES, counted once however many sides of them are listed.
    var gone = {};
    listed(board).forEach(function (l) { if (!live(l)) gone[l.sport + ":" + l.id] = true; });
    var started = Object.keys(gone).length;
    // THE OWNER'S SINGLES LINE (-150 or longer, 2026-11-10) is narrower than the list's own
    // -200 split, so the list says how many rows meet it. The lists were headed "Straight
    // bets" and "Parlay pieces" until 2026-12-24. This page recommends neither, and the
    // model's NFL picks at -150 or longer returned -7.4% over 279 at closing prices
    // (nfl_odds_backtest.py), so they are named for their odds and nothing else.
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
      '<div class="bets"><p class="bet-back"><a href="#/picks">‹ Picks</a></p>' +
      '<p class="bet-note bet-authority">Records and price comparisons, not advice. Only the <a href="#/picks">Winners</a> list says when something is a bet. <span>' + authority() + "</span></p>" +
      (SP.picks ? SP.picks.record(data) : "") +
      chips +
      picksSection(board, sub) +
      heldNote(board) +
      (started || board.unpriced ? '<p class="bet-note bet-foot">' +
        (started ? started + " game" + (started === 1 ? " has" : "s have") +
          " started and " + (started === 1 ? "is" : "are") + " off the board. " : "") +
        (board.unpriced ? board.unpriced + " more pick" + (board.unpriced === 1 ? " has" : "s have") +
          " no price from the book." : "") + "</p>" : "") +
      edgesSection(board) +
      snapshotSection(board) +
      recordBox(board) +
      '<details class="bet-review"><summary>Model comparison <span class="bet-count">simulated</span></summary><div>Loading replay…</div></details>' +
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

  // One delegated handler for the whole view: the pick types and the filter chips.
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
    if (!f) return;
    sportFilter = f.getAttribute("data-bet-sport");
    pickType = "all";
    render(lastData, lastRoot);
  }
  document.addEventListener("click", onClick);

  // IS ANY TICKET THE TERMS ALLOW WORTH ITS STAKE? A copy of parlay_boost.possible, step for
  // step, where the proof is written. `suggest` looks at three sizes and names a ticket;
  // this looks at every size and names none, so only this can say there is nothing.
  //   answer  false is proof, true comes with a size, null is not known
  var POSSIBLE_STEPS = 200000;
  function possible(legs, promo, steps) {
    var boost = (num(promo.boost) || 0) / 100, floor = num(promo.floor), total = toDecimal(num(promo.total)) || 0, by = {}, used = 0;
    if (legs.some(function (l) { return typeof l.fair !== "number" || isNaN(l.fair); })) return { answer: null, size: null };
    legs.forEach(function (l) {
      if (typeof l.decimal !== "number" || l.decimal > LEG_MAX_DEC + 1e-9 || shorterThan(l, floor)) return;
      var g = l.sport + ":" + l.id, p = Math.max(0, l.fair);
      (by[g] = by[g] || []).push({ k: p * l.decimal, d: ownPrice(l), p: p });
    });
    function top(g, f) { return Math.max.apply(null, g.map(f)); }
    var games = Object.keys(by).map(function (g) { return { key: g, sides: by[g], k: top(by[g], function (s) { return s.k; }), d: top(by[g], function (s) { return s.d; }), p: -top(by[g], function (s) { return -s.p; }) }; })
      .sort(function (a, b) { return b.k - a.k || (a.key < b.key ? -1 : 1); });
    var n = games.length, longest = [], least = [];
    function running(list) { return list.reduce(function (out, v) { out.push(out[out.length - 1] * v); return out; }, [1]); }
    for (var i = 0; i <= n; i++) {
      longest.push(running(games.slice(i).map(function (g) { return g.d; }).sort(function (a, b) { return b - a; })));
      least.push(running(games.slice(i).map(function (g) { return g.p; }).sort(function (a, b) { return a - b; })));
    }
    function walk(at, m, k, d, p) {
      if (++used > (steps || POSSIBLE_STEPS)) return null;
      if (!m) return d >= total - 1e-9 && (1 + boost) * k - boost * p > 1 + 1e-12;
      if (n - at < m || d * longest[at][m] < total - 2e-9) return false;
      for (var j = at, most = k; j < at + m; j++) most *= games[j].k;
      if ((1 + boost) * most - boost * p * least[at][m] <= 1 + 1e-12) return false;
      for (var s = 0; s < games[at].sides.length; s++) {
        var side = games[at].sides[s], found = walk(at + 1, m - 1, k * side.k, d * side.d, p * side.p);
        if (found !== false) return found;
      }
      return walk(at + 1, m, k, d, p);
    }
    var low = Math.max(1, Math.floor(num(promo.legs) || 2)), high = num(promo.maxlegs) == null ? n : Math.min(n, Math.floor(num(promo.maxlegs)));
    for (var size = low; size <= high; size++) {
      var said = walk(0, size, 1, 1, 1);
      if (said !== false) return { answer: said, size: said ? size : null };
    }
    return { answer: false, size: null };
  }

  // THE VERIFIED CHECK ON A BOOST, for picks.js: what an offer's terms can make of the day's
  // legs. `promo` is the terms as typed ({boost, legs, maxlegs, total, floor}); null is no
  // offer. `judge(leg)` says {fair, most, sure, until}: the chance the betting rule allows it,
  // the most it ever could, whether every input was checked, and when that runs out.
  // Python's copy is decision_log.boost_answer.
  //   ticket  the best ticket of checked legs, if it is worth its stake
  //   none    PROOF that no ticket the terms allow is, with every leg at the most it can be
  //           now: its checked chance while that is current, `most` once it is not
  //   began   when it was asked. The work takes time and prices do not wait for it, so whatever
  //           is said from this has to look at `until` again when it is said
  //   untried `possible`'s answer on the legs checked now: not false means more prices would
  //           not settle it, because the search for `ticket` did not look everywhere
  function boostAfter(board, judge, day, promo) {
    var pct = promo ? num(promo.boost) : null, out = { entered: pct != null && pct > 0, ticket: null, least: null, began: Date.now() };
    if (!out.entered) return out;
    var pool = sourceLegs(board).filter(function (l) {
      return live(l) && (!day || legDay(l) === day);
    }).map(function (l) { return Object.assign({}, l, judge(l)); });
    function best(legs) { var t = suggest(legs, promo).value; return t && t.ev > 0 ? t : null; }
    var games = {};
    pool.forEach(function (l) { games[l.sport + ":" + l.id] = true; });
    out.need = Math.max(1, Math.floor(num(promo.legs) || 2));
    out.games = Object.keys(games);
    out.legs = pool.length;
    var held = pool.filter(function (l) { return l.sure && l.until > out.began; });
    out.unsure = pool.length - held.length;
    out.ticket = best(pool.filter(function (l) { return l.sure; }));
    // When the first price read behind any leg runs out. NaN when one has no time.
    out.readUntil = Math.min.apply(null, pool.map(function (l) { return Date.parse(l.price_captured_at || "") + QUOTE_MS; }));
    if (out.ticket) {
      out.least = SP.offerMath.leastOdds(out.ticket.p);      // on the page only: Python records no such figure
      out.until = Math.min.apply(null, out.ticket.legs.map(function (l) { return l.until; }));
      return out;
    }
    out.none = possible(pool.map(function (l) { return held.indexOf(l) >= 0 ? l : Object.assign({}, l, { fair: l.most }); }), promo).answer === false;
    out.untried = possible(held, promo);
    out.until = Math.min.apply(null, held.map(function (l) { return l.until; }).concat(out.readUntil));
    return out;
  }

  // `rules` is for the offer calculator (offer-math.js, 2026-12-24): one reading of an
  // odds field, one +100 leg limit and one 15-minute limit on a price, not two.
  SP.bets = { render: render, boost: boostAfter, suggest: suggest, possible: possible,
              rules: { num: num, toDecimal: toDecimal, toAmerican: toAmerican, signed: signed, combos: combos, LEG_MAX_DEC: LEG_MAX_DEC, EXTRA_LEGS: EXTRA_LEGS, MAX_COMBOS: MAX_COMBOS, QUOTE_MS: QUOTE_MS } };
})();
