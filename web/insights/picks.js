/* The Picks tab, which the app opens on (2026-12-24): Winners here, Parlay in parlay.js.
 * One card per game, built in Python (prediction_cards.py).
 *
 * WHAT IT IS FOR. The owner opens this on a phone with two questions, "who should I pick?"
 * and "what's the suggested parlay?", and wants both answered in five seconds. The page
 * before it took 5.7 phone screens and 954 words for one Christmas Day (Picks and Bets
 * together, 2026-12-24). So a game is one row, everything else about it is behind a tap,
 * and the parlay is under the first few winners.
 *
 * ONE CHANCE A GAME, and it is the one the decision record grades: `sides[k].market`, the
 * average of the other books while DraftKings' price is the one they were compared with,
 * DraftKings' own with its cut taken out otherwise (prediction_cards.consensus). Decided in
 * Python with the winner it names (`views.likely`). Nothing here works one out.
 *
 * WHO WINS AND WHETHER TO BET ARE TWO QUESTIONS. The number answers the first. The small
 * label under it answers the second, and is one of:
 *   BET      every input verified in the last 15 minutes, and all of the rule satisfied
 *   No bet   every input verified, and it was not enough
 *   a reason the thing that is missing, moved, expired or unconfirmed (WORDS)
 * The records, the reports and Python say UNAVAILABLE for all of the third kind, and still
 * do: `data-status` and `data-code` carry their word. The owner asked for the reason in
 * plain English instead (2026-12-24).
 *
 * A PAST "NO BET" IS SHOWN ONLY WHERE ONE WAS GIVEN: `bet.then` is written by Python when
 * every input had been checked and DraftKings has not moved since. Nothing here infers one.
 *
 * THIS LIST IS WHERE A BET IS RECOMMENDED, and the only place (owner, 2026-12-22). Every
 * other page asks it (`SP.picks.tag`, `.boost`) and never answers itself. Green is for a
 * verified BET and nothing else. */
(function () {
  "use strict";
  var SP = window.SP || (window.SP = {});
  var EASTERN = "America/New_York";
  var QUOTE_MS = 15 * 6e4;        // line_shop.QUOTE_TTL
  var CLOSE = 0.6;                // under this a favorite is a close call: a heading, not a rule about betting
  var LEAGUES = { nfl: "NFL", nba: "NBA", cfb: "College" };
  // The day and the league are the reader's for this visit, and both sections use them.
  var chosenDay = null, league = "all", open = {}, folds = {}, last = null;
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
    var t = Date.parse(iso || "");
    if (isNaN(t)) return "";
    var at = new Date(t).toLocaleTimeString("en-US", { timeZone: EASTERN, hour: "numeric", minute: "2-digit" }) + " ET";
    return day(t) === day(Date.now()) ? at
      : new Date(t).toLocaleDateString("en-US", { timeZone: EASTERN, month: "short", day: "numeric" }) + ", " + at;
  }
  function startTime(c) {
    var t = Date.parse(c.start_utc || "");
    return isNaN(t) ? c.start : new Date(t).toLocaleTimeString("en-US", { timeZone: EASTERN, hour: "numeric", minute: "2-digit" }) + " ET";
  }
  function live(c) {
    var t = Date.parse(c.start_utc || "");
    return isNaN(t) || t > Date.now();
  }
  function cardDay(c) {
    var t = Date.parse(c.start_utc || "");
    return isNaN(t) ? "undated" : day(t);
  }
  function dayLabel(d) {
    var today = day(Date.now());
    if (d === "undated") return "No date yet";
    if (d === today) return "Today";
    if (d === day(Date.parse(today + "T12:00:00Z") + 864e5)) return "Tomorrow";
    // The weekday alone inside a week. Further out it needs a date.
    var near = Date.parse(d + "T12:00:00Z") - Date.parse(today + "T12:00:00Z") < 7 * 864e5;
    return new Date(d + "T12:00:00Z").toLocaleDateString("en-US", near ? { timeZone: "UTC", weekday: "short" } : { timeZone: "UTC", month: "short", day: "numeric" });
  }
  function other(key) { return key === "home" ? "away" : "home"; }

  // AN ANSWER LAPSES IN THE BROWSER, a pass like a bet. Its prices were confirmed
  // for 15 minutes and the page can sit open for hours. What it becomes was
  // written with it (`lapsed`), in the words the next build would use.
  function betOf(side) {
    var b = side.bet;
    return b.expires_at && !(Date.parse(b.expires_at) > Date.now()) && b.lapsed ? b.lapsed : b;
  }

  // WHAT THE LABEL SAYS, by the reason Python wrote down (`code`). Many things used to read
  // UNAVAILABLE: the odds moved after they were compared, the comparison ran out, a book we
  // need had no price, or a fact about the game is unconfirmed. Each has its own words, and
  // what they mean, which the panel under "No verified bets" gives for the labels on screen.
  // `why` on the same answer is the full sentence, and opens with the game.
  var WORDS = {
    bet: ["BET", "the price passed every check in the last 15 minutes. The only label that recommends one."],
    no_bet: ["No bet", "checked in the last 15 minutes, and the price is not good enough."],
    was_no_bet: ["No bet, with a time", "the answer at that check. DraftKings has not moved since, but the check is over 15 minutes old."],
    was_bet: ["Bet expired", "it was a bet, and its 15 minutes are up. Not a bet now."],
    prices_disagree: ["Odds changed", "DraftKings moved after its price was compared, so nobody has checked the price you see."],
    comparison_expired: ["Comparison expired", "the check is over 15 minutes old and gave no answer to keep."],
    no_pinnacle: ["No Pinnacle price", "Pinnacle has to agree before anything is a bet, and it had no price at the check."],
    no_draftkings: ["DraftKings had no price", "at the check. The odds you see came later and nobody has compared them."],
    one_other_book: ["Too few books", "fewer than two other books had a price to compare."],
    no_comparison: ["Not checked yet", "no other book’s price has been looked at in the last day."],
    no_second_book: ["Not compared", "no other book’s price stands beside this one."],
    price_not_confirmed: ["Price not confirmed", "the other books were checked, and DraftKings’ price could not be confirmed beside them."],
    unverified_starter: ["Starter unconfirmed", "we cannot tell who is playing quarterback, so there is no answer."],
    missing_statistics: ["Stats missing", "a statistics file did not arrive, so our numbers for the game are not whole."],
    line_off: ["Line pulled", "DraftKings has taken the odds down."],
    no_price: ["No odds yet", "DraftKings has not priced both teams."]
  };
  function reason(b) {
    if (b.status === "BET") return "bet";
    if (b.status === "NO BET") return "no_bet";
    if (b.code === "comparison_expired" && b.then) return b.then.status === "NO BET" ? "was_no_bet" : "was_bet";
    return WORDS[b.code] ? b.code : "no_second_book";
  }
  function word(b) {
    var r = reason(b);
    return r === "was_no_bet" ? "No bet " + (day(Date.parse(b.then.at)) === day(Date.now()) ? "at " : "") + clock(b.then.at).replace(/ ET$/, "") : WORDS[r][0];
  }
  function label(b) {
    return '<span class="win-says" data-status="' + esc(b.status) + '" data-code="' + esc(b.code || "") + '">' + esc(word(b)) + "</span>";
  }
  // The same for a boost (`boostAnswer`), whose reasons are its own. The sentence is beside it.
  var BOOST = { no_terms: "No boost entered", old_terms: "Confirm the terms", offer_ended: "Offer ended", expired: "Comparison expired", limits: "Capped by the offer", legs_unverified: "Prices not checked", not_all_tried: "Not fully searched", league_failed: "Games missing", sport_not_covered: "Sport not covered",
                typed_prices: "Odds changed", typed_slip: "Slip does not match", typed_payout: "Payout too low" };      // parlay.js, `withdrawn`
  function pill(status, code) {
    return '<span class="pick-pill" data-status="' + esc(status) + '">' + esc(status === "BET" ? "BET" : status === "NO BET" ? "No bet" : BOOST[code] || "Not checked") + "</span>";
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
  // THE ONE LARGE NUMBER, and whose it is when it is not the market's.
  function headline(c, s) {
    var r = range(c, s);
    if (s.market != null) return { big: pct(s.market), p: s.market, own: null };
    if (r) return { big: r.text, p: null, own: "Win Model, quarterback out or playing", unclear: c.unclear.indexOf("likely") >= 0 };
    if (s.model != null) return { big: pct(s.model), p: s.model, own: "Win Model’s chance. No market yet" };
    return { big: "—", p: null, own: "No chance to show yet" };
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
  // Which of our models picks the other side, by name. A score is never a percentage.
  function against(c, key) {
    return c.votes.filter(function (v) { return v.who !== "Market" && v.side !== key; })
      .map(function (v) { return v.who + " picks " + c.sides[v.side].name + ", " + v.text; }).join(". ");
  }

  function part(title, body, kind) { return body ? "<div><dt>" + esc(title) + "</dt><dd" + (kind ? ' data-evidence="' + kind + '"' : "") + ">" + body + "</dd></div>" : ""; }
  function listOf(items) { return items.length ? "<ul>" + items.join("") + "</ul>" : ""; }

  function details(c, key, s, b) {
    var reasons = c.factors.filter(function (f) { return f.favors === key; }).slice(0, 3)
      .map(function (f) { return "<li>" + esc(f.text) + ".</li>"; });
    var voices = c.votes.filter(function (v) { return v.who !== "Market"; }).map(function (v) {
      return "<li>" + esc(v.who) + ": " + esc(c.sides[v.side].name) + " <b>" + esc(v.text) + "</b>" +
        (v.who === "Signal Score" ? " strength, not a chance" : "") + "</li>";
    });
    var both = range(c, s);
    if (both && s.market != null) voices.push("<li>Win Model on " + esc(s.name) + ": <b>" + both.text + "</b>, depending on the quarterback</li>");
    var record = [s.record, s.model_record].filter(Boolean).map(function (t) { return "<li>" + esc(t) + "</li>"; });
    var health = starters(c) + c.warnings.map(function (n) { return "<li>" + esc(String(n).replace(/\.$/, "")) + ".</li>"; }).join("");
    // The NBA builder already says this on a game it leans on.
    var said = c.warnings.some(function (n) { return n.indexOf("injury report") >= 0; });
    if (!c.injuries && said) health += "";
    else if (!c.injuries) health += "<li>We do not read " + (c.sport === "nba" ? "NBA injury lists" : "college absences or opt-outs") + ". Check who is playing.</li>";
    else if (!c.warnings.length) health += "<li>No quarterback is listed on the injury report.</li>";
    var fresh = [];
    if (c.price) fresh.push("<li>" + esc(c.price.provider) + " odds: " + esc(clock(c.price.seen_at) || "time unknown") + "</li>");
    if (c.market && c.market.source === "books") fresh.push("<li>Average of " + c.market.books + " other books: " + esc(clock(c.market.seen_at)) + "</li>");
    if (c.built_at) fresh.push("<li>Team numbers and injuries: " + esc(clock(c.built_at)) + "</li>");
    var whose = s.market == null ? "" : c.market && c.market.source === "books" ? "The " + pct(s.market) + " is the average of " + c.market.books + " other books, their cut taken out."
      : "The " + pct(s.market) + " is DraftKings’ own, its cut taken out. No other book’s price stands behind it now.";
    return "<dl>" +
      part("For", listOf(reasons) || "Nothing in our numbers favors " + esc(s.name) + ". The chance comes from the market.") +
      part(c.unverified ? "Unconfirmed" : "Against", esc(s.against || "No strong argument found."), c.unverified ? "" : "forecast") +
      part("Who is playing", health && "<ul>" + health + "</ul>") +
      part("Price", s.american == null ? "No usable price." : odds(s.american) + " needs " + pct(s.break_even) + " to break even." + (s.value == null ? "" : " Est. value per $1 at the " + esc(clock(c.price && c.price.seen_at) || "last") + " odds: " + signedPct(s.value) + ".") + (whose ? " " + whose : ""), "estimate") +
      part("Bet check", "<b>" + esc(word(b)) + ".</b> " + esc(b.why) + (b.then ? " On the " + esc(clock(b.then.at)) + " prices: " + esc(b.then.status === "BET" ? "BET" : "no bet") + ". " + esc(b.then.why) : ""), "estimate") +
      part("Our models", (listOf(voices) || "Neither has a pick here.") + (c.split ? "<p>" + esc(c.split) + "</p>" : "")) +
      part("Track record", record.length ? SP.evidence.tag("forecast") + listOf(record) : "", "forecast") +
      part("How fresh", listOf(fresh)) + "</dl>";
  }

  // THE ODDS ARE FROM ONE READING, AND THE PAGE SAYS WHEN. A game whose own price is older
  // than the rest (ESPN drops a line and the last one is kept) says so on its row.
  function readAt(cards) {
    return cards.reduce(function (t, c) { var at = Date.parse((c.price && c.price.seen_at) || ""); return at > t ? at : t; }, 0);
  }
  function oddsLine(cards) {
    var at = readAt(cards), from = (cards.filter(function (c) { return c.price; })[0] || {}).price;
    if (!at) return '<span class="win-asof">No odds yet</span>';
    var old = day(at) !== day(Date.now());
    return '<span class="win-asof' + (old ? " is-old" : "") + '">' + esc(from.provider) + " odds as of " + esc(clock(new Date(at).toISOString())) + "</span>";
  }

  function row(c, hero, newest) {
    var key = c.views.likely, s = c.sides[key], o = c.sides[other(key)], b = betOf(s), h = headline(c, s), id = c.sport + ":" + c.id, on = !!open[id];
    var no = against(c, key), read = Date.parse((c.price && c.price.seen_at) || ""), stale = newest && read < newest - 20 * 6e4;
    var tint = /^#[a-f0-9]{6}$/i.test(c[key].color || "") ? ' style="--team:' + c[key].color + '"' : "";
    return '<article class="win' + (hero ? " is-first" : "") + (h.p != null && h.p < CLOSE ? " is-close" : "") + '" data-pick="' + esc(id) + '" data-side="' + esc(s.abbr) + '"' + tint + ">" +
      '<button type="button" class="win-row" aria-expanded="' + on + '">' + (h.unclear ? "" : teamMark(c.sport, s.abbr)) +
        '<span class="win-id"><span class="win-name">' + (h.unclear ? "Winner unclear" : esc(s.name)) + (h.unclear || s.american == null ? "" : ' <span class="win-odds">' + odds(s.american) + "</span>") + "</span>" +
          '<span class="win-when">' + (h.unclear ? esc(c.sides.away.name + " at " + c.sides.home.name) : (key === "home" ? "vs " : "at ") + esc(o.name)) + " · " + esc(startTime(c).replace(/ ET$/, "")) + "</span>" +
          (h.own ? '<span class="win-own">' + esc(h.own) + "</span>" : "") +
          (stale ? '<span class="win-late">Odds from ' + esc(clock(c.price.seen_at)) + "</span>" : "") +
          (no && !h.unclear ? '<span class="win-split">' + esc(no) + "</span>" : "") + "</span>" +
        '<span class="win-num"><b class="win-big">' + h.big + "</b>" + label(b) + "</span></button>" +
      (h.p == null ? "" : '<span class="win-bar" style="width:' + (100 * h.p).toFixed(1) + '%"></span>') +
      (on ? '<div class="win-more">' + details(c, key, s, b) + '<div class="win-acts">' + (SP.parlay ? SP.parlay.button(c, key) : "") + '<button type="button" class="win-act" data-win-game>Full matchup</button></div></div>' : "") +
      "</article>";
  }

  // ---------------------------------------------------------------- a verified bet, or none
  // WHAT THE LAST PRICE CHECK FOUND.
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
  function betsIn(cards) {
    var out = [];
    cards.forEach(function (c) { ["home", "away"].forEach(function (k) { if (betOf(c.sides[k]).status === "BET") out.push({ c: c, k: k, s: c.sides[k] }); }); });
    return out;
  }
  function betCard(x) {
    var b = betOf(x.s);
    return '<section class="win-bet" data-evidence="estimate" data-pick="' + esc(x.c.sport + ":" + x.c.id) + '" data-side="' + esc(x.s.abbr) + '">' + teamMark(x.c.sport, x.s.abbr) +
      "<div><h3>" + pill(b.status) + " " + esc(x.s.name) + " " + odds(x.s.american) + "</h3><p>" + (x.k === "home" ? "vs " : "at ") + esc(x.c.sides[other(x.k)].name) + " · " + esc(startTime(x.c)) + "</p>" +
      "<p>" + esc(b.why) + (b.expires_at ? " Good until " + esc(clock(b.expires_at)) + "." : "") + "</p></div></section>";
  }

  // NOTHING QUALIFIES AND NOTHING COULD BE CHECKED ARE TWO ANSWERS.
  function nothing(cards) {
    var c = checked(cards);
    if (c.now) return "<p><b>No price passed.</b> Checked in the last 15 minutes. That is the usual answer.</p>";
    return "<p><b>Nothing can be called right now.</b> Prices are compared with other books once a day, about 5 AM ET, and a comparison is good for 15 minutes. " + (c.at
      ? "The last was " + esc(clock(c.at)) + ". Of " + c.sides + " prices still the same, " + (c.bets ? c.bets + (c.bets === 1 ? " was" : " were") : "none was") + " worth a bet then."
      : moved(cards) ? "The odds here have changed since the last one." : "None of these prices was in the last one.") + "</p>";
  }
  function moved(cards) { return cards.some(function (c) { return betOf(c.sides.home).code === "prices_disagree"; }); }
  function brief(cards) {
    var c = checked(cards);
    return c.now ? "checked just now, none passed" : c.at ? "last checked " + clock(c.at) : moved(cards) ? "odds changed since the check" : "none could be checked";
  }
  // The three prices nearest to passing. An old one is worth nothing as a comparison, so it
  // is not here: `value` view cards whose answer has not run out.
  function closest(cards) {
    var near = cards.filter(function (c) { return c.views.value && betOf(c.sides[c.views.value]).status === "NO BET"; })
      .sort(function (a, b) { return b.sides[b.views.value].value - a.sides[a.views.value].value || (a.id < b.id ? -1 : 1); }).slice(0, 3);
    return near.length ? '<div class="win-near" data-evidence="estimate"><h4>Closest, not bets ' + SP.evidence.tag("estimate") + "</h4><ul>" + near.map(function (c) {
      var s = c.sides[c.views.value];
      return '<li data-pick="' + esc(c.sport + ":" + c.id) + '" data-side="' + esc(s.abbr) + '"><b>' + esc(s.name) + " " + odds(s.american) + "</b> worth " + signedPct(s.value) + " per $1. " + esc(betOf(s).why) + "</li>";
    }).join("") + "</ul></div>" : "";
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
    return '<section class="pick-record" data-evidence="verified"><h3 class="pick-h">Verified bets ' + SP.evidence.tag("verified") + '</h3><p class="pick-note">' + esc(say) + "</p></section>";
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

  // THE ANSWER TO "IS ANY OF THIS A BET?", one line until it is asked for more.
  function status(data, cards) {
    var bets = betsIn(cards), check = checkNow(data, cards), seen = {};
    cards.forEach(function (c) { if (c.views.likely) seen[reason(betOf(c.sides[c.views.likely]))] = true; });
    return (bets.length ? '<div class="win-bets">' + bets.map(betCard).join("") + "</div>" : "") +
      '<details class="win-status" data-win-fold="status"' + (folds.status ? " open" : "") + "><summary><b>" + (bets.length ? "About this bet" : "No verified bets") + "</b> <span>" + esc(bets.length ? "and the other labels" : brief(cards)) + "</span></summary>" +
      '<div class="win-panel">' + (bets.length ? "" : nothing(cards)) + closest(cards) +
        "<dl>" + Object.keys(WORDS).filter(function (r) { return r === "bet" || seen[r]; }).map(function (r) { return "<dt>" + esc(WORDS[r][0]) + "</dt><dd>" + esc(WORDS[r][1]) + "</dd>"; }).join("") + "</dl></div></details>" + check;
  }

  // ---------------------------------------------------------------- our own models
  // "Our independent opinions stay reachable" (owner, 2026-12-24). A model that picks the
  // other side says so on the game's row. All of them are here, in the order and with the
  // numbers the decision record grades under `views.model`: the Win Model's chances first,
  // then the Signal Score, which gives none.
  function models(cards) {
    var list = cards.filter(function (c) { return c.views.model && c.model; }), none = cards.length - list.length;
    list.sort(function (a, b) {
      var r = function (c) { return c.model.chance != null ? 1 + c.model.chance : (c.model.score || 0) / 100; };
      return r(b) - r(a) || (a.id < b.id ? -1 : 1);
    });
    return '<details class="win-models" data-win-fold="models"' + (folds.models ? " open" : "") + "><summary>Our models’ picks <span>" + (list.length ? list.length + (list.length === 1 ? " game" : " games") : "none here") + "</span></summary>" +
      '<p class="pick-note">Made without looking at odds. The Win Model picks the NFL and gives a chance. The Signal Score picks the NBA and college and gives a strength out of 100, not a chance.</p><ul>' +
      list.map(function (c) {
        var key = c.views.model, s = c.sides[key], own = s.model != null, r = range(c, s), unclear = c.unclear.indexOf("model") >= 0;
        return '<li data-pick="' + esc(c.sport + ":" + c.id) + '" data-side="' + esc(s.abbr) + '">' + (unclear ? "" : teamMark(c.sport, s.abbr)) + "<span><b>" + (unclear ? "Winner unclear" : esc(s.name)) + "</b> " + (unclear ? esc(c.sides.away.name + " at " + c.sides.home.name) : (key === "home" ? "vs " : "at ") + esc(c.sides[other(key)].name)) +
          "<small>" + (r ? "Win Model " + r.text + ", with the quarterback out or playing" : own ? "Win Model " + pct(s.model) : "Signal Score " + s.score + "/100, a strength") + (s.market == null ? "" : " · market " + pct(s.market)) +
          (key !== c.views.likely && c.views.likely ? " · the market picks " + esc(c.sides[c.views.likely].name) : "") + "</small></span></li>";
      }).join("") + "</ul>" + (none ? '<p class="pick-note">' + none + (none === 1 ? " game has" : " games have") + " no clear pick from either model.</p>" : "") + "</details>";
  }

  // ---------------------------------------------------------------- the frame both sections share
  function heading(at) {
    return '<nav class="duo" aria-label="Picks">' + [["#/picks", "Winners"], ["#/parlay", "Parlay"]].map(function (x) {
      return '<a href="' + x[0] + '"' + (x[1] === at ? ' aria-current="page"' : "") + ">" + x[1] + "</a>";
    }).join("") + "</nav>";
  }
  // A LEAGUE THAT DID NOT LOAD IS NOT A DAY OFF (2026-12-25). College football's schedule
  // failed to download for the 5 AM and 9 AM pages, and this list just left the league out.
  // generate_insights names it in `games_failed`. Nobody knows what it has on, so this does
  // not say there are games either.
  function missing(data) {
    var ins = (data && data.insights) || {}, names = (ins.ui && ins.ui.sport_labels) || {};
    return (ins.games_failed || []).map(function (s) {
      return '<p class="win-missing">' + esc(names[s] || LEAGUES[s] || s.toUpperCase()) + " games did not load in this update, so none are listed. There may still be some.</p>";
    }).join("");
  }
  // Every game still to start, and which of them are on screen. `all` is every league.
  function scope(data) {
    var block = data && data.insights && data.insights.picks, cards = ((block && block.cards) || []).filter(live), days = [], sports = [];
    cards.forEach(function (c) {
      if (sports.indexOf(c.sport) < 0) sports.push(c.sport);
      if (days.indexOf(cardDay(c)) < 0) days.push(cardDay(c));
    });
    days.sort();
    if (sports.indexOf(league) < 0) league = "all";
    // The soonest day with a game, until he chooses one, and again when his has none left.
    var on = chosenDay && days.indexOf(chosenDay) >= 0 ? chosenDay : days[0] || null;
    var today = cards.filter(function (c) { return cardDay(c) === on; });
    return { cards: cards, days: days, sports: sports.sort(), day: on, today: today, missing: missing(data), shown: today.filter(function (c) { return league === "all" || c.sport === league; }) };
  }
  function controls(at) {
    var count = function (d) { return at.cards.filter(function (c) { return cardDay(c) === d && (league === "all" || c.sport === league); }).length; };
    return '<div class="win-controls"><div class="win-days" role="group" aria-label="Day">' + at.days.map(function (d) {
      return '<button type="button" data-win-day="' + esc(d) + '" aria-pressed="' + (d === at.day) + '"><span>' + esc(dayLabel(d)) + " <small>" + count(d) + "</small></span></button>";
    }).join("") + "</div>" + (at.sports.length < 2 ? "" : '<label class="win-league"><span class="sr-only">League</span><select data-win-league>' +
      [["all", "All"]].concat(at.sports.map(function (s) { return [s, LEAGUES[s] || s.toUpperCase()]; })).map(function (o) {
        return '<option value="' + esc(o[0]) + '"' + (o[0] === league ? " selected" : "") + ">" + esc(o[1]) + "</option>";
      }).join("") + "</select></label>") + "</div>" + at.missing +
      (!at.missing && at.day && at.day !== "undated" && at.day !== day(Date.now()) && at.day === at.days[0] ? '<p class="win-later">No games left today.</p>' : "");
  }
  function empty(data, at) {
    var block = data && data.insights && data.insights.picks;
    return !block || !block.cards ? "No picks in this update." : !at.cards.length ? "Every game in this update has started. New picks come with the next one." : "";
  }

  function render(data, root) {
    last = { data: data, root: root };
    teamMark = SP.sport ? SP.sport.teamMarks(data || {}) : teamMark;
    var at = scope(data), none = empty(data, at);
    if (none) { root.innerHTML = '<div class="picks">' + heading("Winners") + at.missing + '<p class="empty-state">' + esc(none) + "</p></div>"; return; }
    var chance = function (c) { var s = c.sides[c.views.likely]; return s.market != null ? 1 + s.market : s.model != null ? s.model : 0; };
    var picked = at.shown.filter(function (c) { return c.views.likely; }).sort(function (a, b) { return chance(b) - chance(a) || (a.id < b.id ? -1 : 1); });
    var newest = readAt(picked), dark = at.shown.length - picked.length;
    var sure = picked.filter(function (c) { return chance(c) >= 1 + CLOSE; }).length, first = picked.length <= 4 ? picked.length : Math.min(5, Math.max(sure, 1));
    var rows = function (from, to) { return picked.slice(from, to).map(function (c, i) { return row(c, !from && !i, newest); }).join(""); };
    var scroll = root.querySelector(".win-days") ? root.querySelector(".win-days").scrollLeft : 0;
    root.innerHTML = '<div class="picks">' + heading("Winners") + controls(at) + status(data, at.shown) +
      (picked.length ? '<div class="win-cols">' + oddsLine(picked) + "<span>Market’s chance</span></div>" +
        '<div class="win-list">' + rows(0, first) + "</div>" : '<p class="empty-state">' + (at.shown.length ? "No picks here yet." : "No " + esc(LEAGUES[league] || league) + " games that day.") + "</p>") +
      (SP.parlay ? SP.parlay.card(data, at) : "") +
      (sure > first ? '<h3 class="win-h">More likely winners</h3><div class="win-list">' + rows(first, sure) + "</div>" : "") +
      (picked.length > Math.max(first, sure) ? '<h3 class="win-h">Close calls, under 60%</h3><div class="win-list">' + rows(Math.max(first, sure), picked.length) + "</div>" : "") +
      (dark ? '<p class="pick-note">' + dark + (dark === 1 ? " game has" : " games have") + " no price or model yet.</p>" : "") +
      '<p class="win-foot">A likely winner is not a good bet by itself: the odds already charge for it.</p>' +
      models(at.shown) + '<a class="win-link" href="#/record">Track record and how this works</a></div>';
    if (scroll) root.querySelector(".win-days").scrollLeft = scroll;
  }

  // YOUR BOOST. Never assumed: it needs terms typed today, legs that meet them, and value
  // left after the allowance comes off every leg. `offer` is SP.offers.active() (null: none);
  // {status, code, line, ticket}: decision_log.boost_answer gives the same status and code
  // on the reference promos, and run.js holds the two together.
  function boostAnswer(data, on, offer) {
    var board = data.insights && data.insights.bets, block = data.insights && data.insights.picks;
    if (!board || !block || !block.cards || !SP.bets || !SP.bets.boost) return null;
    var covers = function (sport) { return !offer || !offer.sports || !offer.sports.length || offer.sports.indexOf(sport) >= 0; };
    // A LEG IS HELD TO A SINGLE'S STANDARD: another book has to back its price,
    // it takes the lowest of the references, less the allowance, and it lasts as
    // long as its comparison. Named by club: "IND + NYG + IND" was the Colts and
    // the Pacers (2026-12-20).
    var cards = block.cards.filter(function (c) { return live(c) && covers(c.sport) && (!on || cardDay(c) === on); }), sides = {}, all = {};
    cards.forEach(function (c) {
      ["home", "away"].forEach(function (k) {
        var at = c.sport + ":" + c.id + ":" + c.sides[k].abbr;
        all[at] = c.sides[k];
        if (!c.unverified && c.market && c.market.source === "books") sides[at] = c.sides[k];
      });
    });
    var own = Object.assign({}, board, board.legs ? { legs: board.legs.filter(function (l) { return covers(l.sport); }) } : {});
    var b = SP.bets.boost(own, function (l) {
      var s = sides[l.sport + ":" + l.id + ":" + l.side], shop = l.shop || {}, read = Date.parse(l.price_captured_at || "");
      var sure = !!s && s.american === l.american && typeof shop.fair === "number" && !!shop.expires_at;
      return { sure: sure, fair: (sure ? Math.min(s.market, shop.fair, l.fair) : l.fair) - block.allowance,
               most: typeof l.fair === "number" ? l.fair - block.allowance : null,
               until: Math.min(read + QUOTE_MS, Date.parse(shop.expires_at)) };
    }, on, offer && offer.promo);
    var out = { status: "UNAVAILABLE", boost: b, name: function (l) { return all[l.sport + ":" + l.id + ":" + l.side].name + " " + odds(l.american); } };
    function say(status, code, line) { out.status = status; out.code = code; out.line = line; return out; }
    if (!b.entered) return say("UNAVAILABLE", "no_terms", "No boost entered. A boost’s value depends on its exact terms.");
    if (offer.day !== day(Date.now())) return say("UNAVAILABLE", "old_terms", "These terms were not entered today. Confirm today’s.");
    // THE ANSWER IS FOR WHEN IT IS SAID, NOT WHEN IT WAS ASKED (the owner's reviewer, 2026-12-30).
    // The search above can take a second on a phone, and the offer or a price can run out in it:
    // NO BET stood on a comparison already over. So every clock is read again from here down,
    // nothing is worked out twice, and `lapsed` asks parlay.js to draw once more.
    var ends = offer.t && offer.t.expires != null ? offer.t.expires : Infinity;
    function over() { b.until = ends; out.lapsed = true; return say("UNAVAILABLE", "offer_ended", "The offer has ended."); }
    if (!(ends > Date.now())) return over();
    if (b.ticket) {
      // A LIMIT ON WHAT THE OFFER PAYS IS NOT IN THE SEARCH ABOVE, or in Python's record of it.
      // So the ticket it names is priced again under the limits before anything is said of it,
      // whatever the answer turns out to be. Until 2026-12-24 that was done only for a BET: a
      // boost held to $1 read "Capped by the offer" over +339 and +14.1%, the figures without
      // the limit, where the slip pays +236 and it is worth −12.7% (the owner's reviewer).
      if (offer.t && (offer.t.maxExtra != null || offer.t.maxWin != null)) {
        var paid = SP.offerMath.price(b.ticket.legs.reduce(function (d, l) { return d * l.decimal; }, 1), offer.t);
        b.ticket = paid && Object.assign({}, b.ticket, { ev: b.ticket.p * paid.payout / paid.stake - 1, pays: SP.bets.rules.toAmerican(paid.boosted), limited: !!paid.limit });
      }
      if (!(b.until > Date.now())) return say("UNAVAILABLE", "expired", "The prices behind it have run out" + (isNaN(b.until) ? "" : " (" + clock(new Date(b.until).toISOString()) + ")") + ". It is a bet only if they are checked again.");
      // When the limits take what it is worth there is no answer, rather than a BET at a
      // price the slip will not show.
      if (!b.ticket || !(b.ticket.ev > 0)) return say("UNAVAILABLE", "limits", "The offer’s limit on winnings leaves it worth less than its stake, and no other ticket was tried under it.");
      // It is good for as long as the prices are AND THE OFFER IS. An offer ending at 5:10 AM
      // read "Good until 5:19 AM" (2026-12-24, the owner's reviewer).
      b.until = Math.min(b.until, ends);
      if (!(ends > Date.now())) return over();
      return say("BET", "bet", "");
    }
    // GAMES NOBODY COULD LOOK AT ARE NOT GAMES THAT FAILED (2026-12-30). An NFL boost with the
    // NFL's games missing read "No bet. 0 games are left", and so did a hockey boost. A BET
    // on the games that did load is above this and stands. An offer that names no sport is
    // answered for the games on this page, and says so.
    var names = (data.insights.ui && data.insights.ui.sport_labels) || {}, lost = (data.insights.games_failed || []).filter(function (s) { return LEAGUES[s] && covers(s); });
    if (((offer.sports) || []).some(function (s) { return !LEAGUES[s]; })) {
      return say("UNAVAILABLE", "sport_not_covered", "The offer covers a sport this page has no prices for" + (cards.length ? ". Nothing was found in the games that are here" : "") + ".");
    }
    if (lost.length) {
      return say("UNAVAILABLE", "league_failed", SP.offerMath.listed(lost.map(function (s) { return names[s] || LEAGUES[s]; })) + " games did not load in this update, and the offer covers them.");
    }
    if (cards.length < b.need) {
      b.until = ends;           // it rests on no price
      return say("NO BET", "too_few_games", cards.length + (cards.length === 1 ? " game is" : " games are") + " left on this page and these terms need " + b.need + " legs.");
    }
    var dark = cards.filter(function (c) { return b.games.indexOf(c.sport + ":" + c.id) < 0; }).length;
    var now = Date.now();
    if (!(ends > now)) return over();
    b.until = Math.min(b.until, ends);
    out.lapsed = b.until > b.began && !(b.until > now);
    if (!dark && b.none && b.until > now) {
      return say("NO BET", "no_ticket_worth_it", "No ticket that fits is worth its stake" + (b.unsure ? ", even with the unchecked legs at their best" : "") + ". That is for the games on this page, with no leg longer than +100.");
    }
    if (out.lapsed) return say("UNAVAILABLE", "legs_unverified", "A price behind it ran out while it was being worked out.");
    if (b.untried.answer !== false) {
      var tried = b.need + SP.bets.rules.EXTRA_LEGS, size = b.untried.size;
      return say("UNAVAILABLE", "not_all_tried", (size > tried ? "This page looks for tickets of " + b.need + " to " + tried + " legs. A longer one that fits could be worth its stake"
        : size ? "There are too many " + size + "-leg tickets to compare here, and one could be worth its stake" : "There are too many tickets to check them all") + ", so this is not a no.");
    }
    return say("UNAVAILABLE", "legs_unverified", (b.unsure ? b.unsure + " of " + b.legs + " legs have no current price from other books to compare with" +
      (dark ? ", and " + dark + (dark === 1 ? " game has" : " games have") + " no usable line" : "")
      : dark + (dark === 1 ? " game has" : " games have") + " no usable line") + ". The day’s one comparison comes about 5 AM ET.");
  }

  // ---------------------------------------------------------------- taps
  function again(sel) {
    render(last.data, last.root);
    var el = sel && last.root.querySelector(sel);
    if (el) el.focus({ preventScroll: true });
  }
  function shown() { return !!(last && last.root.querySelector(".picks")); }
  document.addEventListener("click", function (e) {
    var t = e.target.closest && e.target.closest("[data-win-day],.win-row,[data-win-game]");
    if (!t || !last || !last.root.contains(t)) return;
    if (t.hasAttribute("data-win-day")) {
      chosenDay = t.getAttribute("data-win-day");
      if (shown()) again('[data-win-day="' + chosenDay + '"]'); else document.dispatchEvent(new Event("picks:scope"));
      return;
    }
    var id = t.closest("[data-pick]").getAttribute("data-pick");
    if (t.hasAttribute("data-win-game")) {
      // The Games tab, on this game's league with this game open (insights.js reads `openGame`).
      SP.sport.set(id.split(":")[0]); SP.openGame = id;
      window.location.hash = "#/games";
      return;
    }
    open[id] = !open[id];
    again('[data-pick="' + id.replace(/["\\]/g, "") + '"] .win-row');
  });
  document.addEventListener("change", function (e) {
    if (!last || !last.root.contains(e.target) || !e.target.hasAttribute("data-win-league")) return;
    league = e.target.value;
    if (shown()) again("[data-win-league]"); else document.dispatchEvent(new Event("picks:scope"));
  });
  document.addEventListener("picks:redraw", function () { if (shown()) again("[data-pl-add]:focus"); });
  document.addEventListener("toggle", function (e) {
    var f = e.target.getAttribute && e.target.getAttribute("data-win-fold");
    if (f) folds[f] = e.target.open;
  }, true);

  // ---------------------------------------------------------------- what the other pages ask
  // They show games, scores and prices of their own, and this file's answer beside them,
  // so no page can recommend what this list does not.
  function find(data, sport, id) {
    var block = data && data.insights && data.insights.picks;
    return ((block && block.cards) || []).filter(function (c) { return c.sport === sport && String(c.id) === String(id); })[0] || null;
  }
  // AN ANSWER IS ABOUT ONE PRICE. BET at −185 says nothing about −249, and read "Picks: BET"
  // beside it (the owner's reviewer, 2026-12-24). `shown` is the price printed next to the
  // label where that can differ from the one judged: the offer calculator, whose prices are
  // typed. Then neither BET nor No bet is repeated, nor one from this morning. The records
  // page and Games print the price of the same build this list read, and pass nothing.
  function answer(data, sport, id, abbr, shown) {
    var c = find(data, sport, id), s = c && [c.sides.home, c.sides.away].filter(function (x) { return x.abbr === abbr; })[0];
    if (!s || !live(c)) return null;
    var b = betOf(s);
    if (shown == null || s.american === shown || (b.status === "UNAVAILABLE" && !b.then)) return { status: b.status, code: b.code, text: "Picks: " + word(b) };
    return typeof s.american === "number" ? { status: "", code: "", text: "Picks judged " + odds(s.american) + ", not " + odds(shown) } : null;
  }
  var known = null;
  function tag(data, sport, id, abbr, shown) {
    known = data;
    var b = answer(data, sport, id, abbr, shown);
    return b ? '<span class="picks-says" data-picks-side="' + esc([sport, id, abbr].concat(shown == null ? [] : shown).join("|")) + '" data-status="' + esc(b.status) + '" data-code="' + esc(b.code) + '">' + esc(b.text) + "</span>" : "";
  }
  // Everything this list can say about the games `inView` keeps, in one line.
  function standing(data, inView) {
    var block = data && data.insights && data.insights.picks;
    var cards = ((block && block.cards) || []).filter(function (c) { return live(c) && (!inView || inView(c)); }), bets = betsIn(cards), c = checked(cards);
    return bets.length ? "Picks recommends " + bets.map(function (x) { return x.s.name + " " + odds(x.s.american); }).join(", ") + " right now." : c.now ? "Picks has checked today’s prices and recommends none of them."
      : "Picks has no current answer" + (c.at ? ": prices were last compared " + clock(c.at) + "." : moved(cards) ? ": the odds have changed since they were compared." : ": none of these prices could be compared.");
  }

  // A page left open: drop games as they start and let an answer lapse, here and
  // wherever another page is showing it.
  setInterval(function () {
    if (document.hidden) return;
    if (shown()) render(last.data, last.root);
    [].forEach.call(document.querySelectorAll("[data-picks-side]"), function (el) {
      var at = el.getAttribute("data-picks-side").split("|"), b = answer(known, at[0], at[1], at[2], at[3] == null ? null : Number(at[3]));
      if (!b) { el.remove(); return; }
      el.setAttribute("data-status", b.status);
      el.setAttribute("data-code", b.code);
      el.textContent = b.text;
    });
    document.dispatchEvent(new Event("picks:lapse"));
  }, 60000);

  SP.picks = {
    render: render, tag: tag, standing: standing, boost: boostAnswer, pill: pill,
    split: function (data, sport, id) { var c = find(data, sport, id); return (c && c.split) || ""; },
    record: function (data) { var b = data && data.insights && data.insights.picks; return b ? betting(b) : ""; },
    // For parlay.js, which is the other half of this page.
    frame: { heading: heading, scope: scope, controls: controls, empty: empty, oddsLine: oddsLine, label: function (s) { return label(betOf(s)); }, betOf: betOf, word: word, headline: headline,
             startTime: startTime, clock: clock, day: day, dayLabel: dayLabel, other: other, live: live, hold: function (data, root) { last = { data: data, root: root }; }, go: function (d) { chosenDay = d; } }
  };
})();
