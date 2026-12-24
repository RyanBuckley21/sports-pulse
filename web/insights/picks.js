/* The Picks tab: one card per game (prediction_cards.py builds them).
 *
 * WHO WINS AND WHETHER TO BET ARE TWO QUESTIONS, and every card answers both:
 * a likely winner at a bad price reads "WAS to win, 70%" and "NO BET" on the
 * same card. Every chance says whose it is. The NBA and college have no
 * validated chance of our own, so theirs is named as the market's, and the
 * Signal Score is a strength rating that never carries a percent sign.
 *
 * The words and numbers are decided in Python. This file chooses which side a
 * view features, orders the cards, drops games that have started, and lets an
 * answer lapse when its prices are no longer confirmed.
 *
 * THIS TAB IS WHERE A BET IS RECOMMENDED, and the only place (owner, 2026-12-22).
 * Bets and Games ask it (`SP.picks.answer`, `.boost`) and never answer themselves.
 *   BET          every input verified, and all of the rule satisfied
 *   NO BET       every input verified, and it was not enough
 *   UNAVAILABLE  an input is missing, expired, contradictory or unverified */
(function () {
  "use strict";
  var SP = window.SP || (window.SP = {});
  var EASTERN = "America/New_York";
  var VIEWS = [
    ["likely", "Likely winners"],
    ["model", "Our models’ picks"],
    ["value", "Best value"]
  ];
  var QUOTE_MS = 15 * 6e4;        // line_shop.QUOTE_TTL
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

  // The side a view features. Decided in Python (card_for's `views`), because
  // the decision record has to grade the side the page showed.
  function featured(c) { return c.views[view]; }
  // AN ANSWER LAPSES IN THE BROWSER, a pass like a bet. Its prices were confirmed
  // for 15 minutes and the page can sit open for hours. What it becomes was
  // written with it (`lapsed`), in the words the next build would use.
  function betOf(side) {
    var b = side.bet;
    return b.expires_at && !(Date.parse(b.expires_at) > Date.now()) && b.lapsed ? b.lapsed : b;
  }
  // The answer it had while its prices were good, as history. With none to show,
  // what is missing: UNAVAILABLE never stands on a card without its reason (the
  // starter alert is that reason where it is printed).
  function thenLine(b, alerted) {
    var words = b.then ? "On the " + esc(clock(b.then.at)) + " prices: <b>" + esc(b.then.status) + "</b>. " + esc(b.then.why)
      : b.status === "UNAVAILABLE" && !alerted ? esc(b.why) : "";
    return words && '<p class="pick-then" data-evidence="estimate">' + words + "</p>";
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
    return '<div class="pick-stat"' + (/^Est/.test(label) ? ' data-evidence="estimate"' : "") + "><dt>" + esc(label) + "</dt><dd" + (cls ? ' class="' + cls + '"' : "") + ">" + value + "</dd></div>";
  }

  // AN UNVERIFIED STARTER GIVES TWO ANSWERS, not one: the model's with him out
  // and with him playing. When they name different winners there is no pick
  // (`unclear`, decided in Python so the record abstains where the page does).
  function range(c, s) {
    var u = c.unverified;
    if (!u || !u.if_out) return null;
    var lo = Math.min(u.if_out[s.abbr], u.if_playing[s.abbr]), hi = Math.max(u.if_out[s.abbr], u.if_playing[s.abbr]);
    return { text: pct(lo).replace("%", "") + "–" + pct(hi) };
  }
  // The one large number, and whose it is.
  function headline(c, s) {
    var own = s.model != null, word = c.sport_label;
    var r = range(c, s);
    if (r && (view === "model" || s.market == null)) {
      return { big: r.text, unclear: c.unclear.indexOf(view) >= 0, who: "Our Win Model for " + s.abbr + ", with the quarterback out or playing" };
    }
    if (view === "model" && own) return { big: pct(s.model), who: "Our Win Model" };
    if (s.market != null && view === "model") return { big: pct(s.market), who: "The market’s chance. Our Signal Score made this pick, and gives none" };
    if (s.market != null) {
      return { big: pct(s.market), who: own ? "The market’s chance" : "The market’s chance. We have none of our own for " + (c.sport === "cfb" ? "college" : "the " + word) };
    }
    if (own) return { big: pct(s.model), who: "Our Win Model. No market yet" };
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
      (old ? ". Not updated today" : "") + ".</p>";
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
      part("Why " + b.status.toLowerCase(), '<p data-evidence="estimate">' + esc(b.why) + "</p>") +
      part("Who picks whom", voices.length ? rows(voices) : "") +
      part("Track record", record.length ? '<div data-evidence="forecast">' + SP.evidence.tag("forecast") + rows(record) + "</div>" : "") +
      part("Who is playing", health ? "<ul>" + health + "</ul>" : "") +
      part("How fresh", fresh.length ? rows(fresh) : "");
  }

  function card(c) {
    var key = featured(c), s = c.sides[key], b = betOf(s), h = headline(c, s), id = c.sport + ":" + c.id;
    var second = [];
    if (view !== "model" && s.model != null && s.market != null && !c.unverified) second.push("Our Win Model: " + esc(s.model >= 0.5 ? s.abbr : c.sides[key === "home" ? "away" : "home"].abbr) + " " + pct(Math.max(s.model, 1 - s.model)));
    if (c.unverified && s.market != null) second.push(view === "model" ? "Market: " + pct(s.market) : range(c, s) ? "Our Win Model: " + range(c, s).text + ", depending on the quarterback" : "");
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
      (c.split ? '<p class="pick-split">' + esc(c.split) + "</p>" : "") +
      '<div class="pick-bet">' + pill(b) + '<dl class="pick-stats">' +
        stat("Price", s.american == null ? "—" : odds(s.american)) +
        stat("Needs", s.break_even == null ? "—" : pct(s.break_even)) +
        stat("Est. value per $1", s.value == null ? "—" : signedPct(s.value), s.value > 0 ? "is-pos" : s.value < 0 ? "is-neg" : "") + "</dl></div>" + priceAge(c) + thenLine(b, c.unverified) +
      (c.unverified ? '<p class="pick-alert">' + esc(s.against) + "</p>"
        : '<p class="pick-against" data-evidence="forecast"><b>Against:</b> ' + esc(s.against || "No strong argument found.") + "</p>") +
      '<details class="pick-more"' + (open[id] ? " open" : "") + "><summary>Reasons, record and sources</summary>" + details(c, key, s, b) + "</details>" +
      "</article>"
    );
  }

  var NOTES = {
    likely: "Ranked by the market’s chance, the most accurate forecast we have tested. A likely winner is usually priced as one, so most of these are not bets.",
    model: "Chosen without looking at odds, by two models. The Win Model picks the NFL and gives a chance. The Signal Score picks the NBA and college and gives only a strength, so their chance is the market’s.",
    value: ""
  };

  // YOUR BOOST. Never assumed: it needs terms typed today on the Bets tab, legs
  // that meet them, and value left after the allowance comes off every leg.
  // {status, code, line, ticket}: decision_log.boost_answer gives the same status
  // and code on the reference promos, and run.js holds the two together.
  function boostAnswer(data, on) {
    var board = data.insights && data.insights.bets, block = data.insights && data.insights.picks;
    if (!board || !block || !block.cards || !SP.bets || !SP.bets.boost) return null;
    // A LEG IS HELD TO A SINGLE'S STANDARD: another book has to back its price,
    // it takes the lowest of the references, less the allowance, and it lasts as
    // long as its comparison. Named by club: "IND + NYG + IND" was the Colts and
    // the Pacers (2026-12-20).
    var cards = block.cards.filter(function (c) { return live(c) && (!on || cardDay(c) === on); }), sides = {}, all = {};
    cards.forEach(function (c) {
      ["home", "away"].forEach(function (k) {
        var at = c.sport + ":" + c.id + ":" + c.sides[k].abbr;
        all[at] = c.sides[k];
        if (!c.unverified && c.market && c.market.source === "books") sides[at] = c.sides[k];
      });
    });
    var b = SP.bets.boost(board, function (l) {
      var s = sides[l.sport + ":" + l.id + ":" + l.side], shop = l.shop || {}, read = Date.parse(l.price_captured_at || "");
      var sure = !!s && s.american === l.american && typeof shop.fair === "number" && !!shop.expires_at;
      return { sure: sure, fair: (sure ? Math.min(s.market, shop.fair, l.fair) : l.fair) - block.allowance,
               until: Math.min(read + QUOTE_MS, Date.parse(shop.expires_at)) };
    }, on);
    var out = { status: "UNAVAILABLE", boost: b, name: function (l) { return all[l.sport + ":" + l.id + ":" + l.side].name + " " + odds(l.american); } };
    function say(status, code, line) { out.status = status; out.code = code; out.line = line; return out; }
    if (!b.entered) return say("UNAVAILABLE", "no_terms", "No boost entered. A boost’s value depends on its exact terms.");
    if (b.day !== day(Date.now())) return say("UNAVAILABLE", "old_terms", "These terms were not entered today. Confirm today’s.");
    if (b.ticket) {
      return b.until > Date.now() ? say("BET", "bet", "")
        : say("UNAVAILABLE", "expired", "The prices behind it have run out" + (isNaN(b.until) ? "" : " (" + clock(new Date(b.until).toISOString()) + ")") + ". It is a bet only if they are checked again.");
    }
    if (cards.length < b.need) {
      return say("NO BET", "too_few_games", cards.length + (cards.length === 1 ? " game is" : " games are") + " left and these terms need " + b.need + " legs.");
    }
    if (b.games.length === cards.length && b.readUntil > Date.now() && !b.hope) {
      return say("NO BET", "no_ticket_worth_it", "No ticket that fits is worth its stake" + (b.unsure ? ", even with the unchecked legs at their best." : "."));
    }
    var dark = cards.length - b.games.length;
    return say("UNAVAILABLE", "legs_unverified", (b.unsure ? b.unsure + " of " + b.legs + " legs have no current price from other books to compare with" +
      (dark ? ", and " + dark + (dark === 1 ? " game has" : " games have") + " no usable line" : "")
      : dark + (dark === 1 ? " game has" : " games have") + " no usable line") + ". The day’s one comparison comes about 5 AM ET.");
  }

  function boost(data, allowance) {
    var a = boostAnswer(data, filter && filter.indexOf("day:") === 0 ? filter.slice(4) : null);
    if (!a) return "";
    var b = a.boost, pts = Math.round(100 * allowance), body, link = " <a href=\"#/bets\">Bets</a>";
    if (a.code === "no_terms") body = "<p>" + esc(a.line) + " Type today’s on" + link + ".</p>";
    else if (a.code === "old_terms") body = "<p>" + esc(b.terms) + ". " + esc(a.line) + " Today’s go on" + link + ".</p>";
    else if (b.ticket) {
      // A leg that has moved has a new chance too, and a slip that pays MORE than
      // this can be the worse bet.
      body = "<p><b>" + esc(b.ticket.legs.map(a.name).join(" + ")) + "</b></p><p>" + esc(b.terms) +
        ".</p><p>Pays " + esc(b.ticket.pays) + " and wins about " + pct(b.ticket.p) + " of the time. Worth " + signedPct(b.ticket.ev) + " per $1 after " + pts +
        " points come off each leg’s chance.</p><p>" + (a.status === "BET" ? "Skip it if the slip pays less than " + esc(b.least) + "." : esc(a.line)) + "</p>";
    } else body = "<p>" + esc(b.terms) + ". " + esc(a.line) + "</p>";
    return '<section class="pick-boost" data-code="' + esc(a.code) + '"><header><h3>With your boost</h3>' + pill({ status: a.status }) + "</header>" + body + "</section>";
  }

  // WHAT THE LAST PRICE CHECK FOUND, for a page with no current answer.
  function checked(cards) {
    var out = { now: 0, sides: 0, bets: 0, at: null };
    cards.forEach(function (c) {
      ["home", "away"].forEach(function (k) {
        var b = betOf(c.sides[k]);
        if (b.status !== "UNAVAILABLE") out.now += 1;
        if (!b.then) return;
        out.sides += 1;
        if (b.then.status === "BET") out.bets += 1;
        if (!out.at || Date.parse(b.then.at) > Date.parse(out.at)) out.at = b.then.at;
      });
    });
    return out;
  }

  // NOTHING QUALIFIES AND NOTHING COULD BE CHECKED ARE TWO ANSWERS.
  function nothing(cards) {
    var c = checked(cards);
    if (c.now) return '<p class="pick-none"><b>No bet qualifies right now.</b> That is the usual answer.</p>';
    return '<p class="pick-none"><b>Nothing can be called right now.</b> ' + (c.at
      ? "Prices were last compared " + esc(clock(c.at)) + ", and a comparison is good for 15 minutes. Of " + c.sides + " prices still the same, " +
        (c.bets ? c.bets + (c.bets === 1 ? " was" : " were") : "none was") + " worth a bet then."
      : "These prices have not been compared with another book’s.") + "</p>";
  }

  // THE ONLY BETTING RECORD ON THE SITE (2026-12-22, evidence.py): what this page
  // told people to bet, at prices it had checked. "No bets yet" and "could not be
  // read" are different answers, and neither is a zero.
  function betting(block) {
    var r = block.betting_record, say;
    if (!r) return "";
    var games = r.games + (r.games === 1 ? " game" : " games"), since = r.since && new Date(r.since + "T12:00:00Z").toLocaleDateString("en-US", { timeZone: "UTC", month: "long", day: "numeric" });
    if (r.unread) say = "The record could not be read in this update.";
    else if (!r.bets) say = "No bet yet" + (since ? " in " + games + " recorded since " + since : "") + ", so there is no betting result to show. Any return elsewhere on this site is hypothetical.";
    else say = "Since " + since + ": " + r.bets + (r.bets === 1 ? " bet, " : " bets, ") + r.won + " won, " + r.lost + " lost" +
      (r.pushed ? ", " + r.pushed + " pushed" : "") + (r.given_back ? ", " + r.given_back + " called off" : "") + (r.waiting ? ", " + r.waiting + " not finished" : "") +
      (r.roi == null ? "." : ". One unit on each returned " + signedPct(r.roi) + "." + (r.won + r.lost < 100 ? " Too few to tell from luck." : ""));
    return '<section class="pick-record" data-evidence="verified"><h3 class="pick-h">Betting record ' + SP.evidence.tag("verified") + '</h3><p class="pick-note">' + esc(say) + "</p></section>";
  }

  // THE OWNER'S BUTTON IS A LINK. This page is public and can keep no key, so the check
  // is started on GitHub, where only the owner's own sign-in can start it, and
  // check-prices-now.yml asks again. Not drawn while an answer on screen is still
  // current, or while the extra checks are switched off (price_checks.page_block).
  function checkNow(data, cards) {
    var p = data.insights.price_checks || {}, github = /^https:\/\/github\.com\//;
    if (!p.active) return "";
    // The study's third added bet asks for a look, whatever day it comes (price_study.due).
    var review = github.test(p.review || "") ? '<p class="pick-check-review"><a href="' + esc(p.review) + '" target="_blank" rel="noopener">Owner: your review is due.</a> ' +
      "The later checks have found three bets that 5 AM did not show. Three cannot show a profit.</p>" : "";
    if (!github.test(p.url || "") || checked(cards).now) return review && '<div class="pick-check">' + review + "</div>";
    var left = p.spare == null ? null : Math.floor(p.spare / (p.most || 1)), next = clock(p.next);
    // A scheduled check comes first (price_checks.BEFORE): a tap just before it buys nothing.
    var wait = Date.parse(p.next) - Date.now(), soon = wait > 0 && wait <= (p.hold || 0) * 60000;
    return '<div class="pick-check">' + review + (left === 0 || soon ? "" : '<a class="pick-check-now" href="' + esc(p.url) + '" target="_blank" rel="noopener">Check prices now</a>') +
      "<p>" + (soon ? "Prices are about to be checked." : left === 0 ? "No credits to spare: the rest are kept for the scheduled checks."
        : "Owner only. Opens GitHub: tap Run workflow, then reload this page in about 3 minutes." + (left ? " Credits left for " + left + " more." : "")) +
      (next ? " Next scheduled check: " + esc(next) + "." : "") + "</p></div>";
  }

  function list(cards) { return '<div class="pick-list">' + cards.map(card).join("") + "</div>"; }

  function body(data, shown, allowance) {
    var cards = shown.filter(function (c) { return featured(c); }).sort(function (a, b) { return rank(b) - rank(a) || (a.id < b.id ? -1 : 1); });
    var pts = Math.round(100 * allowance);
    if (view !== "value") {
      var none = shown.length - cards.length;
      return '<p class="pick-note">' + NOTES[view] + "</p>" + (cards.length ? list(cards) : '<p class="empty-state">No picks here yet.</p>') +
        (none ? '<p class="pick-note">' + none + (none === 1 ? " game has" : " games have") + (view === "model" ? " no clear pick from either model." : " no price or model yet.") + "</p>" : "");
    }
    var bets = cards.filter(function (c) { return betOf(c.sides[featured(c)]).status === "BET"; });
    var rest = cards.filter(function (c) { return bets.indexOf(c) < 0; });
    return '<p class="pick-note">A bet has to beat Pinnacle and the average of the other books by more than the ' + pts +
      " points their numbers can be off.</p>" +
      (bets.length ? list(bets) : nothing(shown)) +
      checkNow(data, shown) +
      boost(data, allowance) +
      (rest.length ? '<h3 class="pick-h">Closest to qualifying</h3>' + list(rest.slice(0, 3)) : "") +
      betting(data.insights.picks);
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
  // WHAT THE OTHER TABS ASK. They show games, scores and prices of their own, and
  // this file's answer beside them, so no tab can recommend what Picks does not.
  function find(data, sport, id) {
    var block = data && data.insights && data.insights.picks;
    return ((block && block.cards) || []).filter(function (c) { return c.sport === sport && String(c.id) === String(id); })[0] || null;
  }
  // AN ANSWER IS ABOUT ONE PRICE. BET at −185 says nothing about −249, and read "Picks: BET"
  // beside it (the owner's reviewer, 2026-12-24). `shown` is the price printed next to the
  // label where that can differ from the one judged: the offer calculator, whose prices are
  // typed. Then neither BET nor NO BET is repeated. Bets and Games print the price of the
  // same build Picks read, and pass nothing.
  function answer(data, sport, id, abbr, shown) {
    var c = find(data, sport, id), s = c && [c.sides.home, c.sides.away].filter(function (x) { return x.abbr === abbr; })[0];
    if (!s || !live(c)) return null;
    var b = betOf(s);
    if (shown == null || b.status === "UNAVAILABLE" || s.american === shown) return { status: b.status, text: "Picks: " + b.status };
    return typeof s.american === "number" ? { status: "", text: "Picks judged " + odds(s.american) + ", not " + odds(shown) } : null;
  }
  var known = null;
  function tag(data, sport, id, abbr, shown) {
    known = data;
    var b = answer(data, sport, id, abbr, shown);
    return b ? '<span class="picks-says" data-picks-side="' + esc([sport, id, abbr].concat(shown == null ? [] : shown).join("|")) + '" data-status="' + esc(b.status) + '">' + esc(b.text) + "</span>" : "";
  }
  // Everything Picks can say about the games `inView` keeps, in one line.
  function standing(data, inView) {
    var block = data && data.insights && data.insights.picks, bets = [];
    var cards = ((block && block.cards) || []).filter(function (c) { return live(c) && (!inView || inView(c)); });
    cards.forEach(function (c) {
      ["home", "away"].forEach(function (k) {
        if (betOf(c.sides[k]).status === "BET") bets.push(c.sides[k].name + " " + odds(c.sides[k].american));
      });
    });
    var c = checked(cards);
    return bets.length ? "Picks recommends " + bets.join(", ") + " right now." : c.now ? "Picks has checked today’s prices and recommends none of them."
      : "Picks has no current answer" + (c.at ? ": prices were last compared " + clock(c.at) + "." : ": no prices have been compared yet.");
  }

  // A page left open: drop games as they start and let an answer lapse, here and
  // wherever another tab is showing it.
  setInterval(function () {
    if (document.hidden) return;
    if (last && last.root.querySelector(".picks")) render(last.data, last.root);
    [].forEach.call(document.querySelectorAll("[data-picks-side]"), function (el) {
      var at = el.getAttribute("data-picks-side").split("|"), b = answer(known, at[0], at[1], at[2], at[3] == null ? null : Number(at[3]));
      if (!b) { el.remove(); return; }
      el.setAttribute("data-status", b.status);
      el.textContent = b.text;
    });
    document.dispatchEvent(new Event("picks:lapse"));
  }, 60000);

  SP.picks = {
    render: render, tag: tag, standing: standing, boost: boostAnswer, pill: function (status) { return pill({ status: status }); },
    split: function (data, sport, id) { var c = find(data, sport, id); return (c && c.split) || ""; }
  };
})();
