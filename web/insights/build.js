// Parlay, "Build your own" (2026-12-29): the page for ticket.js, which holds every rule and sum.
//
// ONE PAGE, TWO ADDRESSES (Ryan, 2026-12-30). #/ideas is Ideas, a section of Picks beside Winners and
// Parlay, and #/build is the ticket and the bets. Ideas was the first of three views in here, two
// levels under Parlay. Going between them only changes what is shown (`go`), so each side keeps
// whatever was open or typed in it, and no file or list is read again.
//
// ITS OWN ADDRESSES, so nothing of the suggested parlay, the boost calculator or its
// journal is drawn or run here. The one thing the two share is the switch between them.
//
// ONE NUMBER, TYPED ONCE. Fields keep their place while he types: only what is worked out
// from them is redrawn, or the iPhone's keyboard would close at every digit.
(function () {
  "use strict";
  var SP = window.SP || (window.SP = {});
  var host = null, painted = {}, open = { edit: "", teams: false, terms: false, limits: false, cmp: false, how: false }, timer = null, view = "ticket", side = "ticket", seen = "", late = "", moved = null, bad = null, drawn = "", logos = function () { return ""; };
  function T() { return SP.ticket; }
  function X() { return SP.ticket.math; }
  function R() { return SP.bets.rules; }
  function esc(s) { return SP.ticket.esc(s); }
  function usd(x) { return (x < -0.004 ? "−" : "") + "$" + Math.abs(x).toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ","); }
  function pct(x) { return (100 * x).toFixed(1) + "%"; }
  function clock(ms) { return SP.picks.frame.clock(new Date(ms).toISOString()).replace(/ ET$/, ""); }
  function plural(n, one) { return n + " " + one + (n === 1 ? "" : "s"); }

  function switcher(at) {
    return '<nav class="tk-switch" aria-label="Parlay">' + [["#/parlay", "Suggested"], ["#/build", "Build your own"]].map(function (x) {
      return '<a href="' + x[0] + '"' + (x[1] === at ? ' aria-current="page"' : "") + ">" + x[1] + "</a>";
    }).join("") + "</nav>";
  }

  // ---------------------------------------------------------------- fields
  // Odds carry their sign on a button: the iPhone's number pad has no minus.
  function sign(v) { return /^\s*[-−]/.test(v) ? "−" : "+"; }
  function digits(v) { return String(v || "").replace(/[^\d.]/g, ""); }
  function oddsField(name, label, value, normal, hint) {
    return '<span class="tk-odds"><button type="button" data-tk="sign" aria-label="Plus or minus">' + (value ? sign(value) : normal) + '</button><input type="text" inputmode="numeric" autocomplete="off" data-tk-in="' + esc(name) +
      '" data-signed value="' + esc(digits(value)) + '" placeholder="' + hint + '" aria-label="' + esc(label) + '"></span>';
  }
  function moneyField(name, label, value, hint) {
    return '<span class="tk-odds"><i>$</i><input type="text" inputmode="decimal" autocomplete="off" data-tk-in="' + name + '" value="' + esc(value) + '" placeholder="' + (hint || "") + '" aria-label="' + esc(label) + '"></span>';
  }
  function button(act, words, cls, arg) { return '<button type="button" class="' + (cls || "tk-btn") + '" data-tk="' + act + '"' + (arg == null ? "" : ' data-arg="' + esc(arg) + '"') + ">" + words + "</button>"; }

  // ---------------------------------------------------------------- the selections
  function row(s) {
    var id = X().idOf(s), on = open.edit === id, price = "";
    var out = '<li data-tk-sel="' + esc(id) + '"><div class="tk-sel"><button type="button" class="tk-what" data-tk="edit" data-arg="' + esc(id) + '"' + (s.kind === "win" ? " disabled" : ' aria-expanded="' + on + '"') + ">" + logos("nba", s.club) +
      "<span><b>" + esc(s.name) + "</b><small>" + esc(X().words(s)) + (s.kind === "win" ? "" : ' <u>Edit</u>') + (s.check ? ' <em class="tk-ours">our number</em>' : "") + '</small></span></button><button type="button" class="tk-x" data-tk="remove" data-arg="' + esc(id) + '" aria-label="Remove ' + esc(s.name + ", " + X().words(s)) + '">×</button></div>';
    var off = on && bad && bad.id === id ? bad : null;
    if (on) out += '<div class="tk-edit"><div class="tk-seg" role="group" aria-label="Kind">' + [["over", "Over"], ["under", "Under"], ["atleast", "N+"]].map(function (f) {
      return '<button type="button" data-tk="form" data-arg="' + f[0] + '" aria-pressed="' + (s.form === f[0]) + '">' + f[1] + "</button>";
    }).join("") + '</div><div class="tk-step">' + button("step", "−", "", "-1") + '<input type="text" inputmode="decimal" autocomplete="off" data-tk-line="' + esc(id) + '" data-form="' + s.form + '" value="' + esc(off ? off.text : s.line) + '"' + (off ? ' aria-invalid="true"' : "") + ' aria-label="Line">' + button("step", "+", "", "1") + "</div></div>" + (off ? '<p class="tk-note is-warn" role="alert">' + esc(notUsed()) + "</p>" : "") + price;
    return out + "</li>";
  }
  // A line that is not one is said beside the field and stands in it. Until it is put right nothing
  // is confirmed or worked out: the ticket still holds the old number, and he had typed over it.
  function notUsed() { var s = sel(bad.id); return (bad.text.trim() ? "“" + bad.text.trim().slice(0, 12) + "” was not used. " : "Nothing is typed. ") + bad.why + (s ? " Your ticket still has " + X().words(s).toLowerCase() + "." : ""); }
  function ticketPart(d) {
    if (!d.sels.length) return '<div class="tk-empty"><h2>Build a ticket</h2><p>Pick from Ideas, or add a team, then type the one total DraftKings shows for all of it.</p></div>';
    var c = X().counts(d.sels);
    return '<header class="tk-head"><h2>' + { single: "One selection", sgp: "SGP", sgpx: "SGPx", parlay: "Parlay" }[c.type] + "</h2>" + button("clear", "Clear", "tk-link") + "</header>" +
      X().groups(d.sels).map(function (g) {
        return '<section class="tk-game"><p class="tk-game-h"><span>' + esc(g.away + " at " + g.home + " · " + T().when(g.start)) + "</span><span>" + (g.sels.length > 1 ? "Same-game group" : "Single pick") + '</span></p><ul class="tk-sels">' + g.sels.map(row).join("") + "</ul>" +
          (g.sels.length > 1 ? '<p class="tk-note">One game, so these results are linked. DraftKings’ total already allows for that.</p>' : "") + "</section>";
      }).join("");
  }
  function addPart(d) {
    var out = '<div class="tk-row">' + button("view", "+ Ideas", "tk-btn", "ideas") + button("teams", open.teams ? "Done" : "+ Team to win") + "</div>";
    if (!open.teams) return out;
    var games = T().upcoming(Date.now()), on = d.sels.map(X().idOf);
    if (!games.length) return out + '<p class="tk-note' + (T().boardFailed() ? " is-warn" : "") + '">' + (T().boardFailed() ? "NBA games did not load in this update." : "No NBA game still to come on the current board.") + "</p>";
    return out + '<div class="tk-teams">' + games.map(function (g) {
      return '<div><span class="tk-note">' + esc(T().when(g.start)) + "</span>" + [g.away, g.home].map(function (club) {
        return '<button type="button" data-tk="team" data-arg="' + esc(g.id + "|" + club) + '" aria-pressed="' + (on.indexOf("win|" + g.id + "|" + club) >= 0) + '">' + logos("nba", club) + "<b>" + esc(T().clubName(g, club)) + "</b></button>";
      }).join("") + "</div>";
    }).join("") + "</div>";
  }
  // ONE BUTTON FOR ALL OF OUR NUMBERS, beside the list of exactly what it confirms. It carries that
  // list, so it cannot confirm one that was changed, added or taken off after it was drawn.
  function confirmPart(d) {
    var list = d.sels.filter(function (s) { return s.check; }), n = list.length;
    if (!n) return "";
    return '<section class="tk-check tk-confirm"><p><b>We chose ' + (n === 1 ? "this number" : "these " + n + " numbers") + ".</b> Find " + (n === 1 ? "it" : "each one") + " on your DraftKings slip.</p><ul>" + list.map(function (s) { return "<li><b>" + esc(X().words(s)) + "</b> " + esc(s.name) + " <small>" + esc(s.away + " at " + s.home + " · " + T().when(s.start).replace(/ ET$/, "")) + "</small></li>"; }).join("") +
      "</ul>" + button("same", n === 1 ? "It is on my slip" : "All " + n + " are on my slip", "tk-btn is-sure", X().keyOf(list)) + '<p class="tk-note">If one is different, tap it above and type yours.</p></section>';
  }
  // Ideas has nothing under its own name. The ticket's two views are Parlay's.
  function navPart() { return view === "ideas" ? SP.picks.frame.heading("Ideas") + (SP.nflIdeas ? SP.nflIdeas.choice("nba") : "") : SP.picks.frame.heading("Parlay") + switcher("Build your own"); }
  function viewsPart(d) {
    return view === "ideas" ? "" : '<div class="tk-views" role="group" aria-label="View">' + [["ticket", "Ticket" + (d.sels.length ? " " + d.sels.length : "")], ["bets", "Bets" + SP.tickets.openCount()]].map(function (v) { return button("view", v[1], "", v[0]).replace("<button", '<button aria-pressed="' + (view === v[0]) + '"'); }).join("") + "</div>";
  }
  function issuesPart(k) {
    return k.issues.map(function (x) {
      return '<div class="tk-issue' + (x.stop ? " is-stop" : "") + '"><b>' + x.title + "</b><p>" + esc(x.text) + "</p>" + (x.ids.length ? '<div class="tk-row">' + x.ids.map(function (id) {
        var s = k.sels.filter(function (y) { return X().idOf(y) === id; })[0];
        return button("remove", "Remove " + esc(s.kind === "win" ? s.name : X().words(s).toLowerCase()), "tk-btn", id);
      }).join("") + "</div>" : "") + "</div>";
    }).join("");
  }
  function countsPart(k) {
    return !k.sels.length ? "" : '<div class="tk-counts">' + [[k.counts.sel, "selection"], [k.counts.groups, "same-game group"], [k.counts.picks, "outer pick"]].map(function (x) {
      return "<div><b>" + x[0] + "</b><span>" + x[1] + (x[0] === 1 ? "" : "s") + "</span></div>";
    }).join("") + "</div>";
  }

  // ---------------------------------------------------------------- the total and the offer
  function totalPart(d) {
    return !d.sels.length ? "" : '<div class="tk-ask"><label><b>DraftKings total</b><small>' + (d.sels.length > 1 ? "All " + d.sels.length + " together" : "This selection") + ", before any boost</small></label>" + oddsField("total", "DraftKings total before the boost", d.typed, "+", "410") + "</div>" +
      '<div class="tk-ask"><label><b>Stake</b></label>' + moneyField("stake", "Stake", d.stake, "10") + "</div>";
  }
  function chips(name, list, on, act) {
    return '<div class="tk-chips" role="group" aria-label="' + name + '"><span>' + name + "</span><div>" + list.map(function (c) { return '<button type="button" data-tk="' + act + '" data-arg="' + c[0] + '" aria-pressed="' + on(c[0]) + '">' + c[1] + "</button>"; }).join("") + "</div></div>";
  }
  var LIMITS = [["total", "Shortest total odds"], ["floor", "Shortest odds for each"], ["max", "Most legs"], ["maxStake", "Most you can stake"], ["maxExtra", "Most the boost can add"], ["maxWin", "Most you can win in all"], ["expires", "Ends"]];
  function field(d, key, label, kind) {
    var v = d.offer.raw[key] || "", box = kind === "odds" ? oddsField("term:" + key, label, v, key === "total" ? "+" : "−", key === "total" ? "300" : "500")
      : kind === "money" ? moneyField("term:" + key, label, v)
      : '<span class="tk-odds"><input ' + (kind === "when" ? 'type="datetime-local"' : 'type="text" inputmode="numeric" autocomplete="off"') + ' data-tk-in="term:' + key + '" value="' + esc(v) + '" aria-label="' + esc(label) + '">' + (key === "boost" ? "<i>%</i>" : "") + "</span>";
    return '<div class="tk-ask"><label><b>' + label + "</b></label>" + box + "</div>";
  }
  function offerPart(d) {
    if (!d.sels.length && !d.offer.on) return "";
    var o = d.offer;
    if (!o.on) return '<div class="tk-row">' + button("offer", "Add a DraftKings boost", "tk-btn is-main") + '</div><p class="tk-note">No boost on this ticket. Your own rule is parlays only with one.</p>';
    var set = LIMITS.filter(function (l) { return o.raw[l[0]]; }).length;
    if (!open.terms) return '<div class="tk-offer"><b>' + (digits(o.raw.boost) ? esc(digits(o.raw.boost)) + "% boost" : "Boost") + "</b><span>" + button("terms", "Edit", "tk-link") + button("drop", "Remove", "tk-link") + "</span></div>" + ownOdds(d);
    return '<section class="tk-terms"><header class="tk-head"><h3>Your boost</h3>' + button("drop", "Remove", "tk-link") + "</header>" + field(d, "boost", "Boost", "whole") + field(d, "min", "Fewest legs it asks for", "whole") +
      chips("A “leg” is", [["", "Not stated"], ["sel", "Each selection"], ["picks", "Each outer pick"]], function (x) { return o.unit === x; }, "unit") +
      chips("It takes", [["sgp", "SGP"], ["sgpx", "SGPx"], ["parlay", "Parlay"], ["single", "Single"]], function (x) { return o.types.indexOf(x) >= 0; }, "type") +
      '<details class="tk-more"' + (open.limits ? " open" : "") + "><summary>Limits and end time" + (set ? " (" + set + " set)" : "") + "</summary>" + LIMITS.map(function (l) { return field(d, l[0], l[1], { total: "odds", floor: "odds", max: "whole", expires: "when" }[l[0]] || "money"); }).join("") + "</details>" +
      '<p class="tk-note">Leave blank what the offer does not say.</p><div class="tk-row">' + button("terms", "Done", "tk-btn is-main") + "</div></section>" + ownOdds(d);
  }
  function stalePrice(s) { return SP.offerMath.odds(s.price) != null && !T().priceFresh(s, Date.now()); }
  // Asked for only by an offer that sets a shortest price for each.
  function ownOdds(d) {
    return !d.offer.on || SP.offerMath.odds(d.offer.raw.floor) == null || !d.sels.length ? "" : '<section class="tk-own"><h3>Each one’s own odds</h3><p class="tk-note">Only to check the offer’s shortest odds. They are never multiplied.</p>' + d.sels.map(function (s) {
      return '<div class="tk-ask"><label><b>' + esc(s.name) + "</b><small>" + esc(X().words(s)) + "</small></label>" + oddsField("price:" + X().idOf(s), s.name + " " + X().words(s) + ", own odds", s.price, "−", "110") + "</div>" + (stalePrice(s) ? '<div class="tk-check"><p>' + (s.priced ? "Typed at " + clock(s.priced) + ", over 15 minutes ago." : "Not known when this was typed.") + "</p>" + button("stillprice", "Still " + R().signed(+s.price).replace("-", "−"), "tk-btn", X().idOf(s)) + "</div>" : "");
    }).join("") + "</section>";
  }

  // ---------------------------------------------------------------- what it pays
  var STATE = { yes: "Fits", no: "Does not fit", check: "Check DraftKings" };
  function results(k) {
    var d = k.d, out = "", n = k.sels.filter(function (s) { return s.check; }).length;
    if (d.offer.on && k.errors.length) out += k.errors.map(function (e) { return '<p class="tk-note is-warn">Your boost: ' + esc(e) + ".</p>"; }).join("");
    if (k.over) out += '<p class="tk-note is-warn">Your boost has ended. Everything below is without it.</p>';
    if (k.stop === "empty") return out;
    if (k.stop) return out + '<p class="tk-wait">' + { impossible: "Nothing is worked out until the ticket can win.", lines: "Check the " + (n === 1 ? "number" : n + " numbers") + " we chose, above, first.",
      total: "Type the total from your slip to see what it pays.", stake: "Type a stake.", old: "" }[k.stop] + "</p>" + (k.stop === "old" ? old(k.quote, "still") : "");
    var a = k.plain, b = k.boosted, push = k.push.length, s = k.slip, on = s && s.says === "boosted", read = on || s && s.says === "plain";
    function tr(label, f) { return '<tr><th scope="row">' + label + "</th><td>" + f(a) + "</td>" + (b ? "<td>" + f(b) + "</td>" : "") + "</tr>"; }
    out += '<section class="tk-pays"' + (b && !on ? " data-open" : "") + '><h2>What it pays <small>' + (read ? usd(s.paid) + " is off your slip" : "worked out for " + usd(k.stake)) + "</small></h2><table><thead><tr><th></th><th>No boost</th>" + (b ? "<th>" + (on ? "Boosted" : "If boosted") + "</th>" : "") + "</tr></thead><tbody>" +
      tr("Pays back", function (x) { return usd(x.payout); }) + tr("Profit", function (x) { return usd(x.profit); }) + tr("Same as odds of", function (x) { return R().toAmerican(x.boosted); }) +
      (push ? "" : tr("Must win to break even", function (x) { return pct(x.need); })) + "</tbody></table>";
    if (b) out += '<p class="tk-adds"><b>' + (b.extra >= 0 ? "The boost adds " + usd(b.extra) : "This limit makes the boost cost " + usd(-b.extra)) + "</b>" + (b.limit ? " " + pct(k.t.boost).replace(".0%", "%") + " would be " + usd(b.full) + ". Your offer’s limit cuts it." : "") + "</p>";
    if (push) out += '<p class="tk-note">' + esc(k.push.map(function (x) { return X().words(x); }).join(" and ")) + " can push. The ticket would then change, so no break-even rate is given.</p>";
    out += "</section>";
    if (k.tooMuch) out += '<p class="tk-note is-warn">Your boost takes at most ' + usd(k.tooMuch) + ", so it is not on these figures.</p>" + '<div class="tk-row">' + button("stake", "Use " + usd(k.tooMuch), "tk-btn", k.tooMuch) + "</div>";
    if (k.fit) out += '<section class="tk-fit"><h3>The offer, as you typed it <b data-fit="' + k.fit.state + '">' + STATE[k.fit.state] + "</b></h3>" + k.fit.rows.map(function (r) {
      return '<div><span>' + esc(r.label) + '</span><b data-fit="' + r.state + '">' + STATE[r.state] + "</b>" + (r.why && r.state !== "yes" ? "<small>" + esc(r.why) + ".</small>" : "") + "</div>";
    }).join("") + (k.fit.state === "no" || k.fit.clash ? '<p class="tk-note">So the figures are without the boost.</p>' : on ? "" : '<p class="tk-note">Only your slip shows whether the boost is on.</p>') + "</section>";
    return out + '<p class="tk-note">Nobody here knows this ticket’s chance, so this does not say it is worth betting. If a player sits out, DraftKings reprices or cancels, and these figures no longer hold.</p>';
  }
  function old(q, act) {
    return '<div class="tk-check"><p>You typed ' + R().signed(q.american).replace("-", "−") + " at " + clock(q.at) + ". Odds move, so look again.</p>" + button(act, "Still " + R().signed(q.american).replace("-", "−"), "tk-btn") + "</div>";
  }
  // The payout itself, off the slip: the only thing that shows a boost is on.
  function slipAsk(k) {
    return k.stop || !k.t || k.tooMuch ? "" : '<div class="tk-ask"><label><b>Payout on your slip</b><small>Optional. Shows if the boost is on</small></label>' + moneyField("paid", "Payout on your slip", k.d.paid) + "</div>";
  }
  function slipSays(k) {
    var s = k.slip;
    if (!s) return "";
    if (s.bad) return '<p class="tk-note is-warn">The payout has to be more than your stake. It includes the stake.</p>';
    return '<p class="tk-slip" data-says="' + s.says + '"><b>' + { boosted: "Your slip pays the boosted amount.", plain: "Your slip pays the amount without the boost.", either: "Too close to tell whether the boost is on.", neither: "This does not match either payout.", conflict: k.fit && k.fit.clash ? "The odds you typed do not agree." : "Your slip and the terms you typed do not agree." }[s.says] + "</b> " +
      { boosted: usd(s.paid) + (k.push.length ? "." : ", which must win " + pct(s.need) + " to break even."), plain: k.fit && k.fit.state === "no" ? "The terms you typed say the boost does not fit this ticket." : "Check that the boost is switched on.", either: "Look for the boost itself on your slip.",
        neither: "Check the total before the boost, the stake and the offer’s limits.", conflict: usd(s.paid) + " is what this ticket would pay with the boost, but " + (k.fit && k.fit.clash ? "two different odds are typed for one selection, so the offer’s terms cannot be checked. Correct one above." : "the terms above refuse it. Check them against the offer, and look for the boost itself on your slip.") }[s.says] + "</p>";
  }

  // ---------------------------------------------------------------- with and without one of them
  function cmpAsk(k) {
    var d = k.d;
    if (k.stop || d.sels.length < 2) return "";
    if (!open.cmp) return '<div class="tk-row">' + button("cmp", "Is each one worth it? Compare", "tk-btn") + "</div>";
    var one = d.sels.filter(function (s) { return X().idOf(s) === d.cmp.id; })[0];
    return '<section class="tk-cmp"><header class="tk-head"><h2>With and without</h2>' + button("cmp", "Close", "tk-link") + '</header><div class="tk-pick" role="group" aria-label="Leave out">' + d.sels.map(function (s) {
      return button("leave", esc(s.name) + " <small>" + esc(X().words(s)) + "</small>", "", X().idOf(s)).replace("<button", '<button aria-pressed="' + (s === one) + '"');
    }).join("") + "</div>" + (one ? '<div class="tk-ask"><label><b>Total without ' + esc(one.name) + "</b><small>Take it off in DraftKings and copy the new total. Your ticket here stays</small></label>" + oddsField("other", "DraftKings total without " + one.name, d.cmp.typed, "+", "210") + "</div>"
      : '<p class="tk-note">Tap the one to leave out.</p>') + "</section>";
  }
  var PAIRS = { "00": "No boost on either", "11": "Boost on both", "01": "Boost only with", "10": "Boost only without" };
  function cmpSays(d) {
    if (!open.cmp) return "";
    var c = T().compare(d, Date.now());
    if (!c || c.stop === "total") return "";
    if (c.stop === "old") return old(c.quote, "stillother");
    if (c.stop === "clash") return '<p class="tk-wait">Two different odds are typed for one selection, in its own field and as a ticket alone, so whether the boost fits cannot be checked. Correct one and this comes back.</p>';
    if (c.stop === "slip" && c.k.slip.says === "conflict") return '<p class="tk-wait">Your slip shows the boost on a ticket that the terms you typed refuse, so there is nothing to compare. The offer above says why.</p>';
    if (c.stop === "slip") return '<p class="tk-wait">The payout you typed off your slip does not match these figures, so there is nothing to compare. Sort that out first, or empty it.</p>';
    var name = esc(c.added.name), out = '<table class="tk-two"><thead><tr><th></th><th>Without</th><th>With</th></tr></thead><tbody>';
    function tr(label, x, y) { return '<tr><th scope="row">' + label + "</th><td>" + x + "</td><td>" + y + "</td></tr>"; }
    // The slip shows what this ticket pays, once. What it would pay the other way is not his.
    var paid = c.says ? usd(c.k.slip.paid) : "", no = "Does not fit";
    out += tr("Total, before boost", R().toAmerican(c.without.plain.dec), R().toAmerican(c.with.plain.dec)) + tr("Pays back" + (c.with.fit ? ", no boost" : ""), usd(c.without.plain.payout), c.says === "boosted" ? "–" : paid || usd(c.with.plain.payout));
    if (c.with.fit) out += tr("Pays back, " + (c.says === "boosted" ? "" : "if ") + "boosted", c.without.boosted ? usd(c.without.boosted.payout) : no, !c.with.boosted ? no : c.says === "plain" ? "–" : paid || usd(c.with.boosted.payout));
    out += "</tbody></table><p class=\"tk-note\">" + usd(c.k.stake) + " on each. " + (paid ? paid + " is from your slip. The rest is" : "All of it is") + " worked out from totals typed at " + clock(c.quote.at) + (clock(c.quote.at) === clock(c.k.quote.at) ? "" : " and " + clock(c.k.quote.at)) + ".</p>";
    if (c.push.length) return out + '<p class="tk-wait">' + esc(c.push.map(function (x) { return x.name + " " + X().words(x).toLowerCase(); }).join(" and ")) + " can push, which leaves a ticket nobody has quoted. So there is no rate to give here.</p>";
    out += '<h3 class="tk-h">What ' + name + " has to do</h3><p>Counting only the times the rest of the ticket wins, " + esc(X().words(c.added).replace(/^[A-Z]/, function (x) { return x.toLowerCase(); })) + " has to come in at least:</p>" + '<dl class="tk-need">' + c.rows.map(function (r) {
      return '<div data-pair="' + r.boost + '"><dt>' + PAIRS[r.boost] + (r.boost === "01" || r.boost === "10" ? " " + name : "") + "</dt><dd>" + (r.never ? "Never better" : pct(r.need)) + "</dd></div>";
    }).join("") + "</dl>" + (c.rows.some(function (r) { return r.never; }) ? '<p class="tk-note is-warn">“Never better”: the longer ticket pays no more, so the extra selection can only hurt.</p>' : "") +
      '<p class="tk-note">Below that, the ticket is better without. This is what it needs, not how likely it is, and it assumes nobody is ruled out and neither total has moved.</p>';
    return out + '<div class="tk-row">' + button("remove", "Take " + name + " off", "tk-btn", d.cmp.id) + "</div>";
  }
  function howPart() {
    return '<details class="tk-more tk-how"' + (open.how ? " open" : "") + "><summary>How this works</summary><dl>" + [
      ["Over 19.5 and 20+", "win on the same games, but they are separate markets with their own odds. Over 20 is different: exactly 20 is a push."],
      ["The total", "comes from your slip. Odds inside one game cannot be multiplied, so this page never does."],
      ["Selections, groups and picks", "every selection counts once. A same-game group is one outer pick, and so is a selection alone in its game. Offers do not all count the same one."],
      ["Fifteen minutes", "is how long a typed total is used before you are asked to look again. Changing the ticket clears it."],
      ["Where it is kept", "on this phone only, until you log it, clear it or a game starts. A ticket is not a bet until you tap Placed. Then it is in Bets, and never in the boost calculator’s journal."]
    ].map(function (x) { return "<dt>" + x[0] + "</dt><dd>" + x[1] + "</dd>"; }).join("") + "</dl></details>";
  }

  // ---------------------------------------------------------------- drawing
  // `same` says which drawing of a part this is. A part with fields is left alone while its
  // `same` holds, whatever is typed in it.
  function paint(part, same, html) {
    var el = host.querySelector('[data-tk-part="' + part + '"]');
    if (!el || painted[part] === same) return;
    painted[part] = same; el.innerHTML = html;
  }
  function shown() { return !!(host && host.isConnected && host.querySelector(".tk")); }
  // WHAT HE TYPES IS FOR THE TICKET HE CAN SEE. Another tab, or a tipoff, can change the stored
  // one under an open field: +420 typed beside three selections went on the two that were left
  // (review of PR 114, 2026-12-29). `seen` is the ticket as last drawn. A keystroke or a tap that
  // finds another one stored is refused, the page is drawn again, and `late` says why.
  function typing() { var el = document.activeElement; return !!el && host.contains(el) && (el.hasAttribute("data-tk-in") || el.hasAttribute("data-tk-line")); }
  function changed(d, what) { return (/ has started\.$/.test(d.note) ? d.note : "Your ticket was changed in another tab.") + " " + what; }
  // He comes back to the ticket, or puts a notice away, and another one is stored by then. Neither tap is
  // refused, but everything is drawn again: +410 stayed in the field over a payout at +210, and so did
  // the stake, the offer and the comparison (review of PR 115, 2026-12-29).
  function fresh() {
    var d = T().current();
    late = "";
    if (T().state(d) === seen) return false;
    late = changed(d, "This is how it stands now."); seen = "";
    return true;
  }
  function stale(what) {
    var d = T().current();
    if (T().state(d) === seen) { late = ""; return false; }
    late = changed(d, what); seen = "";
    draw(); T().told();
    return true;
  }
  // ODDS ARE FOR THE TICKET THEY STAND BESIDE. A line saves the moment he leaves it and the fields are
  // drawn again just after, so a tap can still land on odds of the ticket as it was: 25+ was given
  // 20+'s +410 with its sign turned, over its own +620, and so was a comparison (second review of
  // PR 115, 2026-12-29). `drawn` is the ticket the fields were drawn for. The stake and the offer's
  // terms are his whatever the ticket is.
  function lineField() { return host.querySelector("[data-tk-line]"); }
  function unsaved() { var f = lineField(); return !!f && f.value !== f.defaultValue; }
  function misfit(name, what) {
    var one = name.indexOf("price:") === 0 && name.slice(6);
    if (!one && ["total", "other", "paid"].indexOf(name) < 0) return false;
    if (one ? sel(one) && !(bad && bad.id === one) : !bad && X().keyOf(T().current().sels) === drawn) return false;
    late = (bad ? "Put the number marked on your ticket right first. " : "You changed a line, and those odds were for the ticket before it. ") + what;
    painted.total = painted.offer = painted.slip = painted.cmp = null;
    return true;
  }
  // Where he is, to be put back there when the part he is in is drawn again. A sign goes by its field.
  function spot(el) {
    if (!el || !host.contains(el)) return null;
    var own = el.getAttribute("data-tk-in"), act = el.getAttribute("data-tk"), arg = el.getAttribute("data-arg"), by = act === "sign" && el.parentNode.querySelector("input").getAttribute("data-tk-in");
    return { el: el, back: function (to) {
      if (el.isConnected) return;
      var again = [].filter.call(host.querySelectorAll(own ? "[data-tk-in]" : act ? '[data-tk="' + act + '"]' : "[data-tk-line]"), function (x) {
        return own ? x.getAttribute("data-tk-in") === own : by ? x.parentNode.querySelector("input").getAttribute("data-tk-in") === by : !act || x.getAttribute("data-arg") === (to == null ? arg : to);
      })[0];
      if (!again) return;
      again.focus({ preventScroll: true });
      if (again.type === "text") again.setSelectionRange(again.value.length, again.value.length);
    } };
  }
  function draw(how) {
    clearTimeout(timer);
    if (!shown()) return;
    var now = Date.now(), d = T().current(now), k = T().look(d, now), key = X().keyOf(d.sels), html, is = T().state(d);
    if (is !== seen && how !== "own") {
      if (seen && typing()) late = changed(d, "This is how it stands now.");
      how = "all"; bad = null;
    }
    if (bad && !d.sels.some(function (s) { return X().idOf(s) === bad.id; })) bad = null;
    seen = is; moved = null; drawn = key;
    if (how === "all") painted = {};
    function plain(part, s) { paint(part, s, s); }
    function fields(part, sig, s) { paint(part, JSON.stringify(sig), s); }
    plain("late", late ? '<div class="tk-late" role="alert"><p>' + esc(late) + "</p>" + button("ok", "OK", "tk-link") + "</div>" : "");
    plain("nav", navPart());
    plain("views", viewsPart(d));
    plain("note", (T().trouble() ? '<p class="tk-note is-warn" role="status">' + esc(T().trouble()) + "</p>" : "") + (d.note && view !== "bets" ? '<p class="tk-note is-warn" role="status">' + esc(d.note) + "</p>" : ""));
    fields("ticket", [d.sels, open.edit, bad], ticketPart(d));
    // While a line is being typed the ticket still holds the old one, and no figure may stand beside it.
    var wait = bad ? "Put the number marked above right first." : unsaved() ? "Finish the number above first." : "";
    plain("add", addPart(d));
    plain("confirm", confirmPart(d));
    plain("left", SP.tickets.leftPart());
    SP.ideas.watch(d.sels);
    plain("injury", SP.ideas.ticket(d.sels));
    plain("issues", issuesPart(k));
    plain("counts", countsPart(k));
    plain("riding", SP.tickets.ridingPart(d.sels));
    fields("total", [key], totalPart(d));
    fields("offer", [d.sels.length > 0 && key, d.offer.on, open.terms, d.offer.unit, d.offer.types, SP.offerMath.odds(d.offer.raw.floor) != null, d.sels.map(stalePrice), open.terms ? 0 : d.offer.raw.boost], offerPart(d));
    plain("results", wait ? '<p class="tk-wait">' + wait + "</p>" : results(k));
    html = slipAsk(k); fields("slip", [!html, key], html);
    plain("says", wait ? "" : slipSays(k));
    html = cmpAsk(k); fields("cmp", [!html, key, open.cmp, d.cmp.id], html);
    plain("log", wait ? "" : SP.tickets.logPart(d));
    plain("two", wait ? "" : cmpSays(d));
    plain("how", howPart());
    [].forEach.call(host.querySelectorAll("[data-tk-view]"), function (x) { x.hidden = x.getAttribute("data-tk-view") !== view; });
    SP.ideas.draw(); SP.tickets.draw();
    // The payout clears itself when what it was read for changes. Its field has to follow.
    var paid = host.querySelector('[data-tk-in="paid"]');
    if (paid && paid !== document.activeElement && paid.value !== d.paid) paid.value = d.paid;
    var next = T().nextChange(d, now);
    if (isFinite(next)) timer = setTimeout(function () { draw(); T().told(); }, Math.min(next - now + 50, 2e9));
  }
  function parts(list) { return list.map(function (p) { return '<div data-tk-part="' + p + '"></div>'; }).join(""); }
  // The list of ideas and the ticket are two views of one page and are never on screen together: a
  // count of past games beside a break-even rate reads as a comparison, and is not one.
  // `side` is which of the ticket's two views he was in, for when he comes back from Ideas.
  function show(v) {
    view = v; T().onIdeas(v !== "ticket");
    if (v === "ideas") SP.ideas.open(); else side = v;
  }
  // From one address to the other. What a view button does, so an open line is saved here too.
  function go(route) {
    var anew = fresh();
    if (!anew) saveLine(lineField());
    show(route === "ideas" ? "ideas" : side);
    draw(anew ? "all" : "own"); T().told();
  }
  function render(data, root, route) {
    host = root; logos = SP.sport ? SP.sport.teamMarks(data || {}) : logos;
    root.innerHTML = '<div class="tk">' + parts(["nav", "late", "views", "note"]) + '<div data-tk-view="ideas"></div><div data-tk-view="bets"></div><div data-tk-view="ticket">' +
      parts(["left", "ticket", "add", "confirm", "injury", "issues", "counts", "riding", "total", "offer", "results", "slip", "says", "log", "cmp", "two", "how"]) + "</div></div>";
    open.edit = ""; open.teams = false; open.terms = false; bad = null;
    var d = T().current();
    open.cmp = !!d.cmp.id;
    if (d.offer.on && !digits(d.offer.raw.boost)) open.terms = true;
    late = ""; seen = ""; side = "ticket";
    SP.tickets.attach(host.querySelector('[data-tk-view="bets"]'), { redraw: function () { draw(); T().told(); }, view: function (v) { show(v); draw(); T().told(); window.scrollTo(0, 0); } });
    SP.ideas.attach(host.querySelector('[data-tk-view="ideas"]'), {
      mark: function (club) { return logos("nba", club); }, redraw: function () { draw(); }, stale: stale,
      // ESPN's answer comes when it comes. It draws its own line and never the ticket under his finger.
      injury: function () { paint("injury", "read " + Date.now(), SP.ideas.ticket(T().current().sels)); painted.injury = null; SP.ideas.draw(); },
      say: function (what) { late = what; draw(); }, done: function () { draw("own"); T().told(); }, on: function () { return view === "ideas" && location.hash === "#/ideas"; }
    });
    show(route === "ideas" ? "ideas" : "ticket");
    draw("all");
  }

  // ---------------------------------------------------------------- taps and typing
  function sel(id) { return T().current().sels.filter(function (s) { return X().idOf(s) === id; })[0]; }
  // For the selection and the kind the field was drawn for, whatever has been opened since.
  function line(id, form, v) {
    var s = sel(id), n = X().readLine(form, v), to = id;
    if (!s || s.form !== form) return;
    if (n != null) to = T().edit(id, form, n);
    bad = n == null ? { id: id, text: String(v), why: X().lineWants(form) } : to === id && n !== s.line ? { id: id, text: String(v), why: "That one is already on your ticket." } : null;
    if (open.edit === id) open.edit = to;
    if (to !== id) moved = { from: id, to: to };
    painted.ticket = null;
  }
  // The field as it stands, once. A phone can tap a button and leave the field open with no change event.
  function saveLine(f) {
    if (!f || f.value === f.defaultValue) return;
    f.defaultValue = f.value;
    line(f.getAttribute("data-tk-line"), f.getAttribute("data-form"), f.value);
  }
  var ACT = {
    edit: function (id) { if (bad) { late = notUsed(); bad = null; } open.edit = open.edit === id ? "" : id; },
    same: function (key) { if (bad) late = notUsed() + " Nothing was confirmed."; else if (!T().confirm(key)) late = "Your ticket changed as you tapped. Nothing was confirmed."; },
    // 21.5 and then Over is over 21.5. One that is not a number of the new kind either waits to be put right.
    form: function (f) {
      var s = sel(open.edit), was = bad, n = was ? X().readLine(f, was.text) : null;
      if (!s || was && n == null) return;
      open.edit = was ? T().edit(open.edit, f, n, true) : T().edit(open.edit, f, s.line);
      var now = sel(open.edit);
      bad = was && !(now.form === f && now.line === n) ? { id: was.id, text: was.text, why: "That one is already on your ticket." } : null;
    },
    step: function (by) { var s = sel(open.edit); if (s && !bad && X().goodLine(s.form, s.line + Number(by))) line(open.edit, s.form, s.line + Number(by)); },
    remove: function (id) { T().remove(id); },
    clear: function () { T().clear(); open.cmp = false; },
    ok: function () {},
    view: function (v) {
      if (v === "ideas") { location.hash = "#/ideas"; return; }                      // shell.js brings it back to `go`
      show(v); SP.tickets.home(); window.scrollTo(0, 0);
    },
    // The button carries exactly what it named. A line, a stake or a tab that moved since, and nothing is logged.
    log: function (what) {
      var why = bad ? notUsed() + " Nothing was logged." : SP.tickets.log(T().current(), what);
      if (why) late = why; else { show("bets"); window.scrollTo(0, 0); }
    },
    teams: function () { open.teams = !open.teams; },
    team: function (a) {
      var id = a.split("|"), g = T().game(id[0]);
      if (sel("win|" + a)) T().remove("win|" + a);
      else if (g) T().add({ kind: "win", game: g.id, start: g.start, home: g.home, away: g.away, club: id[1], name: T().clubName(g, id[1]) });
    },
    offer: function () { T().change(function (d) { d.offer.on = true; }); open.terms = true; },
    terms: function () { open.terms = !open.terms; },
    drop: function () { T().change(function (d) { d.offer = { on: false, unit: "", types: [], raw: {} }; }); open.terms = false; },
    unit: function (u) { T().change(function (d) { d.offer.unit = u; }); },
    type: function (t) { T().change(function (d) { var i = d.offer.types.indexOf(t); if (i < 0) d.offer.types.push(t); else d.offer.types.splice(i, 1); }); },
    stake: function (v) { T().change(function (d) { d.stake = String(v); }); painted.total = null; },
    still: function () { if (!misfit("total", "Your tap was not used.")) T().total(T().current().typed, Date.now()); },
    stillprice: function (id) { if (misfit("price:" + id, "Your tap was not used.")) return; var s = sel(id); if (s) T().price(id, s.price, Date.now()); },
    stillother: function () { if (!misfit("other", "Your tap was not used.")) T().other(T().current().cmp.typed, Date.now()); },
    cmp: function () { open.cmp = !open.cmp; if (!open.cmp) T().choose("", Date.now()); },
    leave: function (id) { T().choose(id, Date.now()); },
    sign: function (a, b) {
      if (misfit(b.parentNode.querySelector("input").getAttribute("data-tk-in"), "Your tap was not used.")) return;
      b.textContent = b.textContent === "+" ? "−" : "+"; typed(b.parentNode.querySelector("input"));
    }
  };
  function typed(input) {
    var v = input.value, name = input.getAttribute("data-tk-in"), now = Date.now();
    if (input.hasAttribute("data-signed")) {
      var b = input.parentNode.querySelector("button");
      if (/^\s*[-−+]/.test(v)) { b.textContent = sign(v); input.value = digits(v); }                // he typed the sign himself
      v = digits(v) ? (b.textContent === "−" ? "-" : "+") + digits(v) : "";
    }
    if (name === "total") T().total(v, now);
    else if (name === "other") T().other(v, now);
    else if (name.indexOf("price:") === 0) T().price(name.slice(6), v, now);
    else T().change(function (d) {
      if (name === "stake") d.stake = v;
      else if (name === "paid") d.paid = v;
      else if (name.indexOf("term:") === 0) d.offer.raw[name.slice(5)] = v;
    });
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-tk]");
    if (!b || b.disabled || !shown() || !host.contains(b)) return;
    var act = b.getAttribute("data-tk"), arg = b.getAttribute("data-arg");
    // Its own "OK" and the two views change nothing, so they are never refused.
    var anew = (act === "ok" || act === "view") && fresh();
    if (act === "ok" || act === "view") {}
    else if (stale(act === "log" ? "Nothing was logged." : act === "same" ? "Nothing was confirmed." : "Your tap was not used.")) return;
    if (!anew) saveLine(lineField());
    var at = spot(b);
    if (moved && act !== "same" && act !== "stillprice" && arg === moved.from) arg = moved.to;          // the line just typed gave it a new name
    ACT[act](arg, b);
    draw(anew ? "all" : "own"); T().told();
    at.back(arg);
  });
  // The bar over the tabs leads to the ticket. From Bets that is the other view, at this same address;
  // from anywhere else its link does it.
  document.addEventListener("click", function (e) {
    if (!shown() || !(e.target.closest && e.target.closest("#ticketBar"))) return;
    side = "ticket";
    if (location.hash !== "#/build" || view === "ticket") return;
    e.preventDefault(); fresh(); show("ticket"); draw(); window.scrollTo(0, 0);
  });
  document.addEventListener("input", function (e) {
    if (!shown() || !host.contains(e.target) || !(e.target.hasAttribute("data-tk-in") || e.target.hasAttribute("data-tk-line"))) return;
    if (stale("What you just typed was not saved.")) return;
    if (e.target.hasAttribute("data-tk-line")) { draw("own"); return; }              // saved when he leaves it: until then only the figures go
    var at = spot(e.target);
    saveLine(lineField());
    if (!misfit(e.target.getAttribute("data-tk-in"), "What you just typed was not saved.")) typed(e.target);
    draw("own"); at.back();
  });
  document.addEventListener("change", function (e) {
    if (!shown() || !host.contains(e.target) || !e.target.hasAttribute("data-tk-line")) return;
    // SAVED NOW, DRAWN AFTER. The tap that ends the typing comes right behind, on a button that must
    // still be there. Saving waited for the drawing at first, and by then the tap had opened
    // another selection: it got the line (second review of PR 114, 2026-12-29).
    if (stale("That line was not saved.")) return;
    saveLine(e.target);
    seen = T().state(T().current());
    setTimeout(function () {
      var at = shown() && spot(document.activeElement), was = moved, arg = at && at.el.getAttribute("data-arg");
      draw(); T().told();
      if (at) at.back(was && arg === was.from ? was.to : arg);
    }, 0);          // not "own": another tab may have saved since
  });
  document.addEventListener("toggle", function (e) {
    if (!shown() || !host.contains(e.target) || !e.target.classList.contains("tk-more")) return;
    open[e.target.classList.contains("tk-how") ? "how" : "limits"] = e.target.open;
  }, true);
  // Another tab, or the page coming back from DraftKings.
  document.addEventListener("ticket:change", function () { draw(); });
  document.addEventListener("visibilitychange", function () { if (!document.hidden) { draw(); T().told(); } });
  window.addEventListener("pageshow", function () { draw(); });

  SP.build = { render: render, go: go, switcher: switcher };
})();
