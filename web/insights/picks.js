/* The Picks tab: one card per game (prediction_cards.py builds them).
 *
 * WHO WINS AND WHETHER TO BET ARE TWO QUESTIONS, and every card answers both:
 * a likely winner at a bad price reads "WAS to win, 70%" and "NO BET" on the
 * same card. Every chance says whose it is. The NBA and college have no
 * validated chance of our own, so theirs is named as the market's, and the
 * Signal Score is a strength rating that never carries a percent sign.
 *
 * The words and numbers are decided in Python. This file chooses which side a
 * view features, orders the cards, drops games that have started, and lets a
 * BET lapse when its price is no longer confirmed. */
(function () {
  "use strict";
  var SP = window.SP || (window.SP = {});
  var EASTERN = "America/New_York";
  var VIEWS = [
    ["likely", "Likely winners"],
    ["model", "Our model’s picks"],
    ["value", "Best value"]
  ];
  var view = "likely", filter = null, open = {}, last = null;
  var teamMark = function () { return ""; };

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function pct(p) { return Math.round(100 * p) + "%"; }
  function signedPct(v) { return (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(100 * v).toFixed(1) + "%"; }
  function odds(a) { return (a > 0 ? "+" : "−") + Math.abs(a); }
  function day(ms) { return new Date(ms).toLocaleDateString("en-CA", { timeZone: EASTERN }); }
  function clock(iso) {
    var t = Date.parse(iso);
    if (isNaN(t)) return null;
    var at = new Date(t).toLocaleTimeString("en-US", { timeZone: EASTERN, hour: "numeric", minute: "2-digit" }) + " ET";
    return day(t) === day(Date.now()) ? at
      : new Date(t).toLocaleDateString("en-US", { timeZone: EASTERN, month: "short", day: "numeric" }) + ", " + at;
  }
  function live(c) {
    var t = Date.parse(c.start_utc || "");
    return isNaN(t) || t > Date.now();
  }
  function cardDay(c) {
    var t = Date.parse(c.start_utc || "");
    return isNaN(t) ? null : day(t);
  }
  function dayLabel(d) {
    var today = day(Date.now());
    if (d === today) return "Today";
    if (d === day(Date.parse(today + "T12:00:00Z") + 864e5)) return "Tomorrow";
    // The weekday alone inside a week, as on Bets. Further out it needs a date.
    var near = Date.parse(d + "T12:00:00Z") - Date.parse(today + "T12:00:00Z") < 7 * 864e5;
    return new Date(d + "T12:00:00Z").toLocaleDateString("en-US", near ? { timeZone: "UTC", weekday: "short" } : { timeZone: "UTC", month: "short", day: "numeric" });
  }

  // THE SIDE A VIEW FEATURES. Likely: the market's favorite, the most accurate
  // forecast tested. Model: our own pick. Value: whichever side is priced better.
  function featured(c) {
    var h = c.sides.home, a = c.sides.away;
    if (view === "model") return c.model ? c.model.side : null;
    if (view === "value") return h.value == null || a.value == null ? null : h.value >= a.value ? "home" : "away";
    if (h.market != null) return h.market >= 0.5 ? "home" : "away";
    return c.model ? c.model.side : null;
  }
  // A BET LAPSES IN THE BROWSER. Its price was confirmed for 15 minutes and the
  // page can sit open for hours, so past that it is a question, not a bet.
  function betOf(side) {
    var b = side.bet;
    if (b.status === "BET" && !(Date.parse(b.expires_at) > Date.now())) {
      return { status: "UNAVAILABLE", why: "It was worth a bet when the price was checked. That was over 15 minutes ago." };
    }
    return b;
  }
  function rank(c) {
    var s = c.sides[featured(c)];
    if (view === "value") return s.value;
    if (view === "model") return c.model.chance != null ? 1 + c.model.chance : (c.model.score || 0) / 100;
    return s.market != null ? 1 + s.market : c.model && c.model.chance != null ? c.model.chance : 0;
  }

  function pill(b) {
    return '<span class="pick-pill" data-status="' + esc(b.status) + '">' + esc(b.status) + "</span>";
  }
  function chip(t) {
    var tint = /^#[a-f0-9]{6}$/i.test(t.color || "") ? ' style="--team:' + t.color + '"' : "";
    return '<span class="team-chip team-ink"' + tint + ">" + esc(t.abbr) + "</span>";
  }
  function stat(label, value, cls) {
    return '<div class="pick-stat"><dt>' + esc(label) + "</dt><dd" + (cls ? ' class="' + cls + '"' : "") + ">" + value + "</dd></div>";
  }

  // AN UNVERIFIED STARTER GIVES TWO ANSWERS, not one: the model's with him out
  // and with him playing. When they name different winners there is no pick.
  function range(c, s) {
    var u = c.unverified;
    if (!u || !u.if_out) return null;
    var lo = Math.min(u.if_out[s.abbr], u.if_playing[s.abbr]), hi = Math.max(u.if_out[s.abbr], u.if_playing[s.abbr]);
    return { text: pct(lo).replace("%", "") + "–" + pct(hi), unclear: lo < 0.5 && hi > 0.5 };
  }
  // The one large number, and whose it is.
  function headline(c, s) {
    var own = s.model != null, word = c.sport_label;
    var r = range(c, s);
    if (r && (view === "model" || s.market == null)) {
      return { big: r.text, unclear: r.unclear, who: "Our win model for " + s.abbr + ", with the quarterback out or playing" };
    }
    if (view === "model" && own) return { big: pct(s.model), who: "Our win model" };
    if (s.market != null) {
      return { big: pct(s.market), who: own ? "The market’s chance" : "The market’s chance. We have none of our own for " + (c.sport === "cfb" ? "college" : "the " + word) };
    }
    if (own) return { big: pct(s.model), who: "Our win model. No market yet" };
    return { big: "—", who: "No chance to show: no price yet, and none of our own for " + (c.sport === "cfb" ? "college" : "the " + word) };
  }

  function starters(c) {
    var p = c.probables;
    if (!p) return "";
    var one = function (k) {
      var man = p[k] || {}, state = man.status === "unverified" ? "unverified" : man.status === "unknown" || !man.name ? "TBD" : man.name + (man.status === "projected" ? " (projected)" : "");
      return esc(c[k].abbr) + " " + esc(state);
    };
    return "<li>Quarterbacks: " + one("away") + ", " + one("home") + ".</li>";
  }

  // HOW OLD THE PRICE IS, on the face of the card. Every number under it is only
  // as good as the price, and prices are read a few times a day. The same rule
  // as the stamp at the top (freshness.js): amber once it is from an earlier
  // Eastern day.
  function priceAge(c) {
    if (!c.price) return "";
    var t = Date.parse(c.price.seen_at), old = isNaN(t) || day(t) !== day(Date.now());
    return '<p class="pick-asof' + (old ? " is-old" : "") + '">' + esc(c.price.provider) + " price read " +
      (isNaN(t) ? "at an unknown time" : esc((day(t) === day(Date.now()) ? "at " : "") + clock(c.price.seen_at))) +
      (old ? ". Not updated today" : "") + ". Check it before you bet.</p>";
  }

  function rows(items) { return "<ul>" + items.join("") + "</ul>"; }
  function part(title, body) { return body ? '<section class="pick-part"><h4>' + esc(title) + "</h4>" + body + "</section>" : ""; }

  function details(c, key, s, b) {
    var reasons = c.factors.filter(function (f) { return f.favors === key; }).slice(0, 3)
      .map(function (f) { return "<li>" + esc(f.text) + ".</li>"; });
    var voices = c.votes.map(function (v) {
      return "<li>" + esc(v.who) + ": " + esc(c.sides[v.side].abbr) + " <b>" + esc(v.text) + "</b>" +
        (v.who === "Signal Score" ? " strength, not a chance" : "") + "</li>";
    });
    var record = [view === "model" ? s.model_record : null, s.record, view !== "model" ? s.model_record : null]
      .filter(Boolean).slice(0, 2).map(function (t) { return "<li>" + esc(t) + "</li>"; });
    var health = starters(c) + c.warnings.map(function (n) { return "<li>" + esc(String(n).replace(/\.$/, "")) + ".</li>"; }).join("");
    // The NBA builder already says this on a game it leans on.
    var said = c.warnings.some(function (n) { return n.indexOf("injury report") >= 0; });
    if (!c.injuries && said) health += "";
    else if (!c.injuries) health += "<li>We do not read " + (c.sport === "nba" ? "NBA injury lists" : "college absences or opt-outs") + ". Check who is playing.</li>";
    else if (!c.warnings.length) health += "<li>No quarterback is listed on the injury report.</li>";
    var fresh = [];
    if (c.price) fresh.push("<li>" + esc(c.price.provider) + " price: " + esc(clock(c.price.seen_at) || "time unknown") + "</li>");
    if (c.market && c.market.source === "books") fresh.push("<li>Average of " + c.market.books + " other books: " + esc(clock(c.market.seen_at)) + "</li>");
    if (c.built_at) fresh.push("<li>Team numbers and injuries: " + esc(clock(c.built_at)) + "</li>");
    return part("In their favor", reasons.length ? rows(reasons) : "<p>Nothing in our numbers favors " + esc(s.abbr) + ". The chance comes from the market.</p>") +
      part("Why " + b.status.toLowerCase(), "<p>" + esc(b.why) + "</p>") +
      part("Who picks whom", voices.length ? rows(voices) : "") +
      part("Track record", record.length ? rows(record) : "") +
      part("Who is playing", health ? "<ul>" + health + "</ul>" : "") +
      part("How fresh", fresh.length ? rows(fresh) : "");
  }

  function card(c) {
    var key = featured(c), s = c.sides[key], b = betOf(s), h = headline(c, s), id = c.sport + ":" + c.id;
    var second = [];
    if (view !== "model" && s.model != null && s.market != null && !c.unverified) second.push("Our win model: " + esc(s.model >= 0.5 ? s.abbr : c.sides[key === "home" ? "away" : "home"].abbr) + " " + pct(Math.max(s.model, 1 - s.model)));
    if (c.unverified && s.market != null) second.push(view === "model" ? "Market: " + pct(s.market) : range(c, s) ? "Our win model: " + range(c, s).text + ", depending on the quarterback" : "");
    if (view === "model" && s.model != null && s.market != null && !c.unverified) second.push("Market: " + pct(s.market));
    if (s.score != null) second.push("Signal Score " + s.score + "/100, a strength rating");
    return (
      '<article class="pick-card" data-pick="' + esc(id) + '" data-side="' + esc(s.abbr) + '">' +
      '<header class="pick-top"><span class="pick-teams">' + teamMark(c.sport, c.away.abbr) + chip(c.away) + '<span class="gr-at">@</span>' +
        teamMark(c.sport, c.home.abbr) + chip(c.home) + "</span>" +
        '<span class="pick-when">' + esc(c.sport_label) + " · " + esc(c.start) + "</span></header>" +
      '<div class="pick-main"><div class="pick-win"><h3>' + (h.unclear ? "Winner unclear" : esc(s.name)) + (h.unclear ? "" : view !== "value" ? " to win" : s.american == null ? "" : " at " + odds(s.american)) + "</h3>" +
        '<p class="pick-who">' + h.who + "</p></div>" + '<div class="pick-big">' + h.big + "</div></div>" +
      (second.filter(Boolean).length ? '<p class="pick-second">' + second.filter(Boolean).join(" · ") + "</p>" : "") +
      '<div class="pick-bet">' + pill(b) + '<dl class="pick-stats">' +
        stat("Price", s.american == null ? "—" : odds(s.american)) +
        stat("Needs", s.break_even == null ? "—" : pct(s.break_even)) +
        stat("Value per $1", s.value == null ? "—" : signedPct(s.value), s.value > 0 ? "is-pos" : s.value < 0 ? "is-neg" : "") + "</dl></div>" + priceAge(c) +
      (c.unverified ? '<p class="pick-alert">' + esc(s.against) + "</p>"
        : '<p class="pick-against"><b>Against:</b> ' + esc(s.against || "No strong argument found.") + "</p>") +
      '<details class="pick-more"' + (open[id] ? " open" : "") + "><summary>Reasons, record and sources</summary>" + details(c, key, s, b) + "</details>" +
      "</article>"
    );
  }

  var NOTES = {
    likely: "Ranked by the market’s chance, the most accurate forecast we have tested. A likely winner is usually priced as one, so most of these are not bets.",
    model: "Chosen without looking at odds. The NFL has a win chance of its own. NBA and college have only a Signal Score, so the chance shown for them is the market’s.",
    value: ""
  };

  // YOUR BOOST. Never assumed: it needs terms typed today on the Bets tab, legs
  // that meet them, and value left after the allowance comes off every leg.
  function boost(data, allowance) {
    var board = data.insights && data.insights.bets;
    if (!board || !SP.bets || !SP.bets.boost) return "";
    // A LEG IS HELD TO A SINGLE'S STANDARD: another book has to back its price,
    // and it takes the lowest of the references, less the allowance. Named by
    // club: "IND + NYG + IND" was the Colts and the Pacers (2026-12-20).
    var sides = {};
    data.insights.picks.cards.forEach(function (c) {
      if (c.unverified || !c.market || c.market.source !== "books") return;
      ["home", "away"].forEach(function (k) { sides[c.sport + ":" + c.id + ":" + c.sides[k].abbr] = c.sides[k]; });
    });
    var b = SP.bets.boost(board, function (l) {
      var s = sides[l.sport + ":" + l.id + ":" + l.side], pinnacle = l.shop && l.shop.fair;
      if (!s || s.american !== l.american || typeof pinnacle !== "number" || typeof l.fair !== "number") return null;
      return Math.min(s.market, pinnacle, l.fair) - allowance;
    }, filter && filter.indexOf("day:") === 0 ? filter.slice(4) : null);
    var pts = Math.round(100 * allowance), body, state = "UNAVAILABLE";
    if (!b.entered) body = "<p>No boost entered. A boost’s value depends on its exact terms, so type today’s on <a href=\"#/bets\">Bets</a>.</p>";
    else if (b.day !== day(Date.now())) body = "<p>" + esc(b.terms) + ". These terms were not entered today. Confirm today’s on <a href=\"#/bets\">Bets</a>.</p>";
    else if (b.ticket && b.ticket.ev > 0) {
      // The same 15 minutes a single bet gets. A leg that has moved has a new
      // chance too, and a slip that pays MORE than this can be the worse bet.
      var fresh = Date.now() - b.seen <= 15 * 6e4;
      state = fresh ? "BET" : "UNAVAILABLE";
      body = "<p><b>" + esc(b.ticket.legs.map(function (l) { return sides[l.sport + ":" + l.id + ":" + l.side].name + " " + odds(l.american); }).join(" + ")) + "</b></p><p>" + esc(b.terms) +
        ".</p><p>Pays " + esc(b.ticket.pays) + " and wins about " + pct(b.ticket.p) + " of the time. Worth " + signedPct(b.ticket.ev) + " per $1 after " + pts +
        " points come off each leg’s chance.</p><p>" + (fresh ? "Skip it if the slip pays less than " + esc(b.least) + "."
          : "Prices last read " + esc(isNaN(b.seen) ? "at an unknown time" : clock(new Date(b.seen).toISOString())) + ". It is a bet only if the slip still shows these.") + "</p>";
    } else { state = "NO BET"; body = "<p>" + esc(b.terms) + ". No ticket that fits is worth its stake. Each leg needs a second book behind its price, and " + pts + " points come off its chance.</p>"; }
    return '<section class="pick-boost"><header><h3>With your boost</h3>' + pill({ status: state }) + "</header>" + body + "</section>";
  }

  function list(cards) { return '<div class="pick-list">' + cards.map(card).join("") + "</div>"; }

  function body(data, shown, allowance) {
    var cards = shown.filter(function (c) { return featured(c); }).sort(function (a, b) { return rank(b) - rank(a) || (a.id < b.id ? -1 : 1); });
    var pts = Math.round(100 * allowance);
    if (view !== "value") {
      var none = shown.length - cards.length;
      return '<p class="pick-note">' + NOTES[view] + "</p>" + (cards.length ? list(cards) : '<p class="empty-state">No picks here yet.</p>') +
        (none ? '<p class="pick-note">' + none + (none === 1 ? " game has" : " games have") + (view === "model" ? " no clear pick from our model." : " no price or model yet.") + "</p>" : "");
    }
    var bets = cards.filter(function (c) { return betOf(c.sides[featured(c)]).status === "BET"; });
    var rest = cards.filter(function (c) { return bets.indexOf(c) < 0; });
    return '<p class="pick-note">A bet has to beat Pinnacle and the average of the other books by more than the ' + pts +
      " points their numbers can be off.</p>" +
      (bets.length ? list(bets) : '<p class="pick-none"><b>No bet qualifies right now.</b> That is the usual answer.</p>') +
      boost(data, allowance) +
      (rest.length ? '<h3 class="pick-h">Closest to qualifying</h3>' + list(rest.slice(0, 3)) : "");
  }

  function controls(cards) {
    var days = [], sports = [], labels = {};
    cards.forEach(function (c) {
      var d = cardDay(c);
      if (d && days.indexOf(d) < 0) days.push(d);
      if (sports.indexOf(c.sport) < 0) { sports.push(c.sport); labels[c.sport] = c.sport_label; }
    });
    days.sort();
    var opts = days.map(function (d) { return ["day:" + d, dayLabel(d)]; }).concat([["all", "All"]], sports.map(function (s) { return [s, labels[s]]; }));
    if (!opts.some(function (o) { return o[0] === filter; })) filter = opts[0][0];
    function button(cls, attr, value, label, on) {
      return '<button type="button"' + cls + " " + attr + '="' + esc(value) + '" aria-pressed="' + on + '">' + esc(label) + "</button>";
    }
    // The Bets tab's own controls: underlined views, days on one line, then
    // All and the leagues in the glass pill.
    return '<div class="pick-types pick-views" role="group" aria-label="View">' +
      VIEWS.map(function (v) { return button("", "data-pick-view", v[0], v[1], v[0] === view); }).join("") + "</div>" +
      '<div class="bet-filters" role="group" aria-label="Day or league"><div class="filter-line">' + opts.map(function (o, i) {
        return (i && i === days.length ? '</div><div class="filter-line">' : "") + button(' class="bet-filter"', "data-pick-filter", o[0], o[1], o[0] === filter);
      }).join("") + "</div></div>";
  }

  function render(data, root) {
    last = { data: data, root: root };
    teamMark = SP.sport ? SP.sport.teamMarks(data || {}) : teamMark;
    var block = data.insights && data.insights.picks;
    if (!block || !block.cards) { root.innerHTML = '<p class="empty-state">No picks in this update.</p>'; return; }
    var cards = block.cards.filter(live);
    if (!cards.length) { root.innerHTML = '<p class="empty-state">Every game in this update has started. New picks come with the next one.</p>'; return; }
    var bar = controls(cards);
    var shown = cards.filter(function (c) {
      return filter === "all" || (filter.indexOf("day:") === 0 ? cardDay(c) === filter.slice(4) : c.sport === filter);
    });
    root.innerHTML = '<div class="picks">' + bar + body(data, shown, block.allowance) + "</div>";
    [].forEach.call(root.querySelectorAll(".pick-more"), function (d) {
      d.addEventListener("toggle", function () { open[d.closest(".pick-card").getAttribute("data-pick")] = d.open; });
    });
  }

  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-pick-view],[data-pick-filter]");
    if (!b || !last) return;
    if (b.hasAttribute("data-pick-view")) view = b.getAttribute("data-pick-view");
    else filter = b.getAttribute("data-pick-filter");
    var again = b.hasAttribute("data-pick-view") ? '[data-pick-view="' + view + '"]' : '[data-pick-filter="' + filter + '"]';
    render(last.data, last.root);
    var now = last.root.querySelector(again);
    if (now) now.focus({ preventScroll: true });
  });
  // A page left open: drop games as they start and let a bet lapse.
  setInterval(function () {
    if (last && last.root.querySelector(".picks") && !document.hidden) render(last.data, last.root);
  }, 60000);

  SP.picks = { render: render };
})();
