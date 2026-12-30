// Ideas (2026-12-29), a section of Picks at #/ideas and one page with the builder (build.js): NBA
// players with a game still to come, a number each cleared often enough this season, and any number
// the reader would rather use.
//
// IT COUNTS PAST GAMES AND SAYS NOTHING ABOUT TONIGHT. No odds, projection, minutes estimate,
// chance or value is read or worked out here, nothing is picked for him, and no idea is saved.
// Every count is player-logs.js's own arithmetic, so this and a player's page always agree. The
// ticket's break-even figures are on the other view, never beside a count: they are not comparable.
//
// THE RULE WAS FIXED BEFORE IT WAS REPLAYED, once, on 2023-24 and 2024-25 (branch
// research/review, folder 2026-12-29-prop-ideas-replay, commit 53b6ed8), and Ryan approved it as
// it stands. Changing a bar, a ladder, a level or the order makes the 68% and 66% in "How it
// works" describe some other list. Ordering by season share was kept over his weakest stretch
// because the difference was not settled: +1.0 point, -0.8 to +2.8.
//
// NO NEWS IS NOT GOOD NEWS. ESPN's injury list is read by the phone. Missing, old, failed or
// unmatched, it says so in words, and a player with no status is never called healthy.
(function () {
  "use strict";
  var SP = window.SP || (window.SP = {});
  var LADDER = { pts: [10, 15, 20, 25, 30, 35, 40], reb: [4, 6, 8, 10, 12, 14], ast: [2, 4, 6, 8, 10, 12], fg3: [1, 2, 3, 4, 5, 6], pra: [15, 20, 25, 30, 35, 40, 45, 50], stl: [1, 2, 3], blk: [1, 2, 3] };
  var STATS = Object.keys(LADDER);                        // the order that settles the last tie
  // Percent of his season's games. The floor is in the level; the ceiling only where `top` says so.
  var LEVELS = {
    most: { name: "Most games", says: "70% to 85%", lo: 70, hi: 85, top: true },
    half: { name: "Half or more", says: "50% to under 70%", lo: 50, hi: 70 },
    under: { name: "Under half", says: "30% to under 50%", lo: 30, hi: 50 }
  };
  var MIN_GAMES = 15, REAL_MIN = 20, REAL_OF_10 = 7;
  var WINDOWS = [[5, "Last 5"], [10, "Last 10"], [20, "Last 20"], [0, "Season"]];
  var FIRST = 10, FOUND = 8;
  function T() { return SP.ticket; }
  function X() { return SP.ticket.math; }
  function M() { return SP.playerLogs.math; }
  function esc(s) { return SP.ticket.esc(s); }
  function plural(n, one) { return n + " " + one + (n === 1 ? "" : "s"); }

  // ---------------------------------------------------------------- the tested rule
  // Shares are compared as whole numbers, never as rounded decimals.
  function cmp(a, b) { return a[0] * b[1] - b[0] * a[1]; }
  function reaches(w, lo) { return w[1] > 0 && w[0] * 100 >= lo * w[1]; }
  function inLevel(w, L) { return reaches(w, L.lo) && (L.top ? w[0] * 100 <= L.hi * w[1] : w[0] * 100 < L.hi * w[1]); }
  function market(stat) { return M().MARKETS.filter(function (m) { return m.key === stat; })[0]; }
  function cleared(p, stat, n, k) { var t = M().tally(M().last(p.played, k), market(stat), n - 0.5, "over"); return [t.hit, t.games]; }
  function real(list) { return list.filter(function (r) { return r.min != null && r.min >= REAL_MIN; }).length; }
  // `out` when he is not listed at all. Else why he comes under Check first, if anything does.
  function standing(p) {
    if (p.played.filter(function (r) { return r.club === p.club; }).length < MIN_GAMES) return { out: true };
    if (real(M().last(p.played, 10)) < REAL_OF_10) return { out: true };
    var why = [], five = M().last(p.played, 5), before = p.played.slice(-15, -5), missed = 0;
    function starts(l) { return l.filter(function (r) { return r.started; }).length; }
    for (var i = p.rows.length - 1; i >= 0 && p.rows[i].kind !== "played"; i--) missed += p.rows[i].kind === "dnp" || p.rows[i].kind === "absent" ? 1 : 0;
    if (missed) why.push("missed");
    if (starts(five) <= 1 && starts(before) >= 8 || starts(five) >= 4 && starts(before) <= 2) why.push("role");
    if (real(five) <= 3) why.push("minutes");
    if (M().unsure(p.rows, 20)) why.push("unread");
    return { why: why, missed: missed, real5: real(five) };
  }
  // The highest number whose season share is inside the level. His last 10 and last 20 must then
  // reach its lower end too, and a lower number is not tried when they do not.
  function pick(p, stat, level, all) {
    var L = LEVELS[level], n = LADDER[stat].slice(all ? 1 : 0).filter(function (r) { var s = cleared(p, stat, r, 0); return s[1] >= MIN_GAMES && inLevel(s, L); }).pop();
    if (n == null) return null;
    var c = { id: p.id, club: p.club, stat: stat, n: n, l10: cleared(p, stat, n, 10), l20: cleared(p, stat, n, 20), season: cleared(p, stat, n, 0) };
    return reaches(c.l10, L.lo) && reaches(c.l20, L.lo) ? c : null;
  }
  // Every tie ends at the ESPN id and then the statistic, so the same games give the same list.
  function order(a, b) {
    return cmp(b.season, a.season) || b.season[1] - a.season[1] || Number(a.id) - Number(b.id) || STATS.indexOf(a.stat) - STATS.indexOf(b.stat);
  }
  // One row a player: his own first in that order. `clubs` is {club: game}, `status` what ESPN's
  // injury list says of an id, or null. Out leaves the list and is named under it.
  function rank(model, clubs, level, view, status) {
    var good = [], check = [], out = [], left = 0;
    model.list.forEach(function (p) {
      if (!clubs[p.club]) return;
      var st = p.played.length ? standing(p) : { out: true };
      if (st.out) { left++; return; }
      var c = (view === "all" ? STATS : [view]).map(function (s) { return pick(p, s, level, view === "all"); }).filter(Boolean).sort(order)[0], hurt = status(p.id);
      if (!c) return;
      c.game = clubs[p.club]; c.hurt = hurt; c.why = (hurt ? ["status"] : []).concat(st.why); c.missed = st.missed; c.real5 = st.real5;
      (hurt && hurt.out ? out : c.why.length ? check : good).push(c);
    });
    return { good: good.sort(order), check: check.sort(order), out: out.sort(order), left: left };
  }

  // ---------------------------------------------------------------- ESPN's injury list
  // Free and public, read by this browser from ESPN itself: no copy of it is kept or passed on.
  // An entry carries no player id of its own (2026-12-29: 0 of 117), only links that hold it, so
  // the id is taken from them, they must all agree, and a name is never matched instead.
  var URL_ = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries";
  var FRESH_MS = 30 * 6e4, SKEW_MS = 5 * 6e4, AGAIN_MS = 5 * 6e4, WAIT_MS = 12000;
  var hurt = { data: null, failed: false, busy: false, tried: 0 };
  // Only what names an NBA player counts: his page, his picture, his id in ESPN's app (sport 40, league
  // 46). A team's or a story's /id/ does not, nor one that runs on into something else: a:101abc is not
  // 101. Every one there is must agree, two in one link included: on December 29 they did, in all 117.
  var WEB_ID = /^https?:\/\/(?:[a-z0-9-]+\.)*espn\.com\/nba\/player\/(?:[a-z0-9-]+\/)?_\/id\/(\d+)(?=[\/?#]|$)/i;
  var FACE_ID = /^https?:\/\/(?:[a-z0-9-]+\.)*espncdn\.com\/i\/headshots\/nba\/players\/[a-z0-9]+\/(\d+)\.png(?=[?#]|$)/i;
  // A full time with its zone, and no further ahead than two clocks can differ. From later than that
  // nothing can say how old it is, so it is refused and never called new.
  function stamp(v, now) {
    var t = typeof v === "string" && /^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:?\d\d)$/.test(v) ? Date.parse(v) : NaN;
    return isNaN(t) || t > now + SKEW_MS ? null : Math.min(t, now);
  }
  function athleteId(a) {
    var ids = {};
    if (!a || typeof a !== "object") return null;
    if (a.id != null) ids[a.id] = true;
    (Array.isArray(a.links) ? a.links : []).map(function (l) { return l && l.href; }).concat(a.uid, (a.headshot && a.headshot.href) || a.headshot).forEach(function (x) {
      if (typeof x !== "string") return;
      var s = x.replace(/%3A/gi, ":").replace(/%7E/gi, "~"), m = WEB_ID.exec(s) || FACE_ID.exec(s), app = /(?:^|[^a-z0-9])s:40~l:46~a:(\d+)(?=[&#~]|$)/gi, n;
      if (m) ids[m[1]] = true;
      while ((n = app.exec(s))) ids[n[1]] = true;
    });
    ids = Object.keys(ids);
    return ids.length === 1 && /^\d+$/.test(ids[0]) ? ids[0] : null;
  }
  // null for anything that is not a list with somebody on it: an empty answer is not good news.
  function readInjuries(d, now) {
    var at = stamp(d && d.timestamp, now), by = {}, unmatched = 0;
    if (!d || d.status !== "success" || !Array.isArray(d.injuries) || at == null) return null;
    d.injuries.forEach(function (club) {
      if (!club || !Array.isArray(club.injuries)) { unmatched++; return; }
      club.injuries.forEach(function (x) {
        var id = x && athleteId(x.athlete), word = x && typeof x.status === "string" ? x.status.trim().slice(0, 40) : "";
        if (!id || !word) { unmatched++; return; }
        var e = { word: word, out: /^out\b/i.test(word) || !!x.type && x.type.name === "INJURY_STATUS_OUT", date: stamp(x.date, now) }, was = by[id];
        if (!was || e.out && !was.out || e.out === was.out && (e.date || 0) > (was.date || 0)) by[id] = e;
      });
    });
    // ESPN's own time for the answer, so a copy held somewhere on the way cannot pass for new.
    return Object.keys(by).length ? { at: at, by: by, unmatched: unmatched } : null;
  }
  function ahead(now) { return !!hurt.data && hurt.data.at > now + SKEW_MS; }       // the phone's clock was put back
  function phase(now) {
    if (!hurt.data) return hurt.failed && !hurt.busy ? "none" : "loading";
    return hurt.failed || now - hurt.data.at > FRESH_MS || ahead(now) ? "old" : "ok";
  }
  function status(id) { return (hurt.data && hurt.data.by[id]) || null; }
  function readAgain(asked) {
    var now = Date.now();
    if (hurt.busy || !asked && !hurt.failed && Math.abs(now - hurt.tried) < AGAIN_MS) return;
    hurt.busy = true; hurt.tried = now;
    var stop = window.AbortController ? new AbortController() : null, late = setTimeout(function () { if (stop) stop.abort(); }, WAIT_MS);
    fetch(URL_, { cache: "no-store", credentials: "omit", signal: stop ? stop.signal : undefined })
      .then(function (r) { if (!r.ok) throw new Error("injuries " + r.status); return r.json(); })
      .then(function (d) {
        var got = readInjuries(d, Date.now());
        if (!got) throw new Error("not an injury list");
        if (!hurt.data || got.at >= hurt.data.at || ahead(Date.now())) hurt.data = got;      // an older copy does not replace a newer one
        hurt.failed = false;
      })
      .catch(function () { hurt.failed = true; })
      .then(function () { clearTimeout(late); hurt.busy = false; if (shown()) hooks.injury(); });
  }
  // A past day by its date. The board's own labels are for days to come: they gave an entry from any
  // earlier week as "Mon".
  function clock(ms) {
    function as(o, at) { return new Date(at).toLocaleString("en-US", Object.assign({ timeZone: "America/New_York" }, o)); }
    var day = { month: "short", day: "numeric", year: "numeric" };
    return (as(day, ms) === as(day, Date.now()) ? "" : as({ month: "short", day: "numeric" }, ms) + ", ") + as({ hour: "numeric", minute: "2-digit" }, ms).replace(/\s/g, " ");
  }
  function said(e) { return e.word + " on ESPN’s list" + (e.date ? ", " + clock(e.date) : ""); }
  function again(words) { return ' <button type="button" class="tk-link" data-ti="read"' + (hurt.busy ? " disabled" : "") + ">" + (hurt.busy ? "Reading…" : words) + "</button>"; }
  function injuryHtml(r) {
    var is = phase(Date.now()), d = hurt.data, moved = r ? r.check.filter(function (c) { return c.hurt; }).length : 0;
    if (is === "loading") return '<p class="tk-note" role="status">Reading ESPN’s injury list. Until it is here, nobody has been checked.</p>';
    if (is === "none") return '<div class="tk-check" role="status"><p><b>ESPN’s injury list did not load.</b> Nobody here has been checked for injuries.</p>' + again("Try again") + "</div>";
    var lost = d.unmatched ? " " + plural(d.unmatched, "entry").replace("entrys", "entries") + " could not be matched to a player, so somebody hurt may not be marked." : "";
    if (is === "old") return '<div class="tk-check" role="status"><p><b>This injury list is from ' + clock(d.at) + ".</b> " + (hurt.failed ? "It could not be read again." : "It may be out of date.") + " Look for later news." + lost + "</p>" + again("Read it again") + "</div>";
    return '<p class="tk-note tk-i-inj" role="status"><b>Injury list read ' + clock(d.at) + ".</b> " + (r && (r.out.length || moved) ? [r.out.length ? r.out.length + " Out, left off" : "", moved ? moved + " to check first" : ""].filter(Boolean).join(", ") + ". " : "") +
      "No mark does not mean he is playing." + (lost ? '<span class="is-warn">' + lost + "</span>" : "") + again("Read again") + "</p>";
  }
  // The same, about one player or about those on a ticket.
  function oneStatus(id) {
    var is = phase(Date.now()), e = status(id);
    if (e) return '<p class="tk-note is-warn">' + esc(said(e)) + (is === "old" ? " (list from " + clock(hurt.data.at) + ")" : "") + ". It can change before the game.</p>";
    if (is !== "ok") return '<p class="tk-note is-warn">' + (is === "old" ? "The injury list is from " + clock(hurt.data.at) + "," : "ESPN’s injury list " + (is === "none" ? "did not load," : "is not here yet,")) + " so his status is not known.</p>";
    return '<p class="tk-note">Not on ESPN’s injury list read ' + clock(hurt.data.at) + ". That does not confirm he is playing.</p>";
  }
  function ticketHtml(sels) {
    var seen = {}, people = sels.filter(function (s) { return s.kind === "prop" && !seen[s.player] && (seen[s.player] = true); }), is = phase(Date.now());
    if (!people.length) return "";
    var on = people.filter(function (s) { return status(s.player); }), at = hurt.data ? clock(hurt.data.at) : "";
    return on.map(function (s) { return '<div class="tk-issue"><b>' + esc(status(s.player).word) + "</b><p>" + esc(s.name + " is " + said(status(s.player)) + ". Check before you bet.") + "</p></div>"; }).join("") +
      (is === "loading" ? '<p class="tk-note">Reading ESPN’s injury list…</p>'
        : is !== "ok" ? '<p class="tk-note is-warn">' + (is === "none" ? "ESPN’s injury list did not load. Nobody on this ticket has been checked." : "The injury list is from " + at + ". Look for later news.") + again("Try again") + "</p>"
        : '<p class="tk-note">Injury list read ' + at + ". " + (on.length < people.length ? "No mark does not mean a player is playing." : "") + (hurt.data.unmatched ? ' <span class="is-warn">' + (hurt.data.unmatched === 1 ? "1 entry" : hurt.data.unmatched + " entries") + " on it could not be matched to a player.</span>" : "") + "</p>");
  }

  // ---------------------------------------------------------------- a number of his own
  // Exactly what is typed or nothing: "21.3" is not rounded, and "" never leaves the last good one.
  function parse(form, text) {
    return X().readLine(form, text);
  }
  function noun(stat) { return stat === "pra" ? "PRA" : T().STATS[stat]; }
  function brief(s) { return s.form === "atleast" ? s.line + "+" : (s.form === "over" ? "over " : "under ") + s.line; }
  function called(s) { return brief(s) + " " + noun(s.stat); }
  function cap(s) { return s.charAt(0).toUpperCase() + s.slice(1); }
  // A CLUB CAN HAVE TWO GAMES TO COME. A row, a search result and an open player are each for one game,
  // carried by its id. The first one found went on the ticket for the later one (review of PR 115, 2026-12-29).
  function gamesOf(club) { return T().upcoming(Date.now()).filter(function (g) { return g.home === club || g.away === club; }); }
  function live(id, club) { return gamesOf(club).filter(function (g) { return g.id === id; })[0] || null; }
  function make(p, g, stat, form, line, ours) {
    return { kind: "prop", game: g.id, start: g.start, home: g.home, away: g.away, club: p.club, player: p.id, name: p.name, stat: stat, form: form, line: line, check: ours, since: p.since };
  }
  function others(sels, s) { return sels.filter(function (x) { return x.kind === "prop" && x.game === s.game && x.player === s.player && x.stat === s.stat && X().idOf(x) !== X().idOf(s); }); }

  // ---------------------------------------------------------------- drawing
  var host = null, hooks = null, model = null, failed = false, painted = {}, timer = null, cache = {}, rows = {}, scroll = 0;
  var ui = { query: "", game: "", stat: "all", level: "half", all: false, how: false }, panel = null;
  function shown() { return !!(host && host.isConnected); }
  function part(k) { return host.querySelector('[data-ti-part="' + k + '"]'); }
  function paint(k, html, same) {
    var el = part(k), sig = same == null ? html : same;
    if (painted[k] === sig) return;
    painted[k] = sig;
    var at = [].map.call(el.querySelectorAll(".tk-i-chips"), function (x) { return x.scrollLeft; });
    el.innerHTML = html;
    [].forEach.call(el.querySelectorAll(".tk-i-chips"), function (x, i) { x.scrollLeft = at[i] || 0; });
  }
  function chips(name, act, list, on) {
    return '<div class="tk-i-chips" role="group" aria-label="' + name + '">' + list.map(function (c) { return '<button type="button" data-ti="' + act + '" data-arg="' + esc(c[0]) + '" aria-pressed="' + (c[0] === on) + '">' + esc(c[1]) + "</button>"; }).join("") + "</div>";
  }
  function mark(club) { return hooks.mark(club) || '<span class="tk-i-club">' + esc(club) + "</span>"; }
  function where(g) { return g ? g.away + " at " + g.home + " · " + T().when(g.start).replace(/ ET$/, "") : "No game still to come"; }
  function ranked(games) {
    var clubs = {};
    games.forEach(function (g) { if (!ui.game || ui.game === g.id) [g.away, g.home].forEach(function (c) { clubs[c] = clubs[c] || g; }); });
    var key = JSON.stringify([Object.keys(clubs).map(function (c) { return [c, clubs[c].id]; }), ui.level, ui.stat]);
    if (cache.key !== key || cache.model !== model || cache.hurt !== hurt.data) cache = { key: key, model: model, hurt: hurt.data, list: rank(model, clubs, ui.level, ui.stat, status) };
    return cache.list;
  }
  function reasons(c, p) {
    return c.why.map(function (w) {
      return { status: c.hurt && said(c.hurt), missed: "Did not play in " + p.club + "’s last " + (c.missed === 1 ? "game" : c.missed + " games"), role: "His starting role changed in his last 5",
               minutes: "20+ minutes in only " + c.real5 + " of his last 5", unread: "A recent game of his could not be read" }[w];
    }).join(". ") + ".";
  }
  function strip(p, c) {
    return '<span class="tk-i-strip" aria-hidden="true">' + M().last(p.played, 10).map(function (r) { var v = M().value(r, market(c.stat)); return '<i class="' + (v == null ? "is-none" : v >= c.n ? "is-hit" : "") + '"></i>'; }).join("") + "</span>";
  }
  function row(c, place, sels) {
    var p = model.players[c.id], s = make(p, c.game, c.stat, "atleast", c.n, true), id = X().idOf(s), on = sels.some(function (x) { return X().idOf(x) === id; }), held = others(sels, s);
    rows[id] = s;
    return '<li class="tk-i-row"><button type="button" class="tk-i-open" data-ti="open" data-arg="' + esc(c.id + "|" + c.stat + "|" + c.n + "|" + c.game.id) + '"><span class="tk-i-no">' + (place || "") + "</span>" + mark(p.club) +
      '<span class="tk-i-main"><span class="tk-i-who"><b>' + esc(p.name) + "</b> <small>" + esc(where(c.game)) + '</small></span><span class="tk-i-num">' + c.n + "+ " + noun(c.stat) + strip(p, c) + '</span><span class="tk-i-counts"><span><b>' + c.season.join("/") + "</b> season</span> <span><b>" + c.l20.join("/") + "</b> L20</span> <span><b>" + c.l10.join("/") + "</b> L10</span></span>" +
      (c.why.length ? '<span class="tk-i-why">' + esc(reasons(c, p)) + "</span>" : "") + (held.length ? '<span class="tk-i-held">On your ticket: ' + esc(held.map(called).join(" and ")) + "</span>" : "") + "</span></button>" +
      (held.length && !on ? '<button type="button" class="tk-i-add is-edit" data-ti="open" data-arg="' + esc(c.id + "|" + c.stat + "|" + c.n + "|" + c.game.id) + '" aria-label="Change ' + esc(p.name + ", " + noun(c.stat)) + '">Edit</button>'
        : '<button type="button" class="tk-i-add" data-ti="' + (on ? "off" : "add") + '" data-arg="' + esc(id) + '" aria-pressed="' + on + '" aria-label="' + esc((on ? "Take off " : "Add ") + p.name + ", " + called(s)) + '">' + (on ? "✓" : "+") + "</button>") + "</li>";
  }
  function listHtml(r, sels) {
    var L = LEVELS[ui.level], show = ui.all ? r.good : r.good.slice(0, FIRST), more = r.good.length - show.length, out = "";
    rows = {};
    if (r.good.length) out += '<p class="tk-note">Most often cleared this season first. Past games, not tonight’s chance.</p><ol class="tk-i-list">' + show.map(function (c, i) { return row(c, i + 1, sels); }).join("") + "</ol>" + (more ? '<button type="button" class="tk-btn tk-i-more" data-ti="all">Show ' + more + " more</button>" : "");
    else out += '<p class="tk-wait">Nobody clears a number in ' + L.says + " of his games with nothing to check first" + (ui.stat === "all" && !ui.game ? "" : ", with these filters") + ".</p>";
    if (r.check.length) out += '<h3 class="tk-h">Check first</h3><p class="tk-note">The same rule. Listed last because something about them changed.</p><ol class="tk-i-list">' + r.check.map(function (c) { return row(c, 0, sels); }).join("") + "</ol>";
    if (r.out.length) out += '<h3 class="tk-h">Left out: listed as Out</h3><ul class="tk-i-found">' + r.out.map(function (c) { return found(model.players[c.id], c.game, c.hurt ? said(c.hurt) : ""); }).join("") + "</ul>";
    return out + '<p class="tk-note">' + (r.left ? plural(r.left, "player") + " in these games " + (r.left === 1 ? "has" : "have") + " too few games or minutes to be listed. " : "") + "Search above for anybody.</p>";
  }
  function found(p, g, say) {
    var e = status(p.id);
    return '<li><button type="button" class="tk-i-open" data-ti="open" data-arg="' + esc(p.id + "|||" + (g ? g.id : "")) + '"' + (g ? "" : " disabled") + ">" + mark(p.club) + '<span class="tk-i-main"><span class="tk-i-who"><b>' + esc(p.name) + "</b> <small>" + esc(where(g)) + "</small></span>" +
      (say || e ? '<span class="tk-i-why">' + esc(say || said(e)) + "</span>" : "") + "</span></button></li>";
  }
  function foundHtml() {
    var hits = M().search(model, ui.query, ""), some = hits.slice(0, FOUND);
    return hits.length ? '<p class="tk-note" role="status">' + (hits.length > FOUND ? "The first " + FOUND + " of " + hits.length + " players. Keep typing." : plural(hits.length, "player") + ".") + '</p><ul class="tk-i-found">' + some.map(function (p) { var all = gamesOf(p.club); return (all.length ? all : [null]).map(function (g) { return found(p, g); }).join(""); }).join("") + "</ul>"
      : '<p class="tk-wait" role="status">No NBA player matches “' + esc(ui.query) + "”. Only players listed in a box score this season are here.</p>";
  }
  function howHtml() {
    return '<details class="tk-more tk-i-how"' + (ui.how ? " open" : "") + "><summary>How Ideas works</summary><dl>" + [
      ["Who is listed", "players with a game still to come, 15 or more games for their club, and 20 or more minutes in at least 7 of their last 10."],
      ["Which number", "the highest one in our steps that he cleared in the share of games you chose. His last 10 and last 20 must reach the lower end of it too. With All, each statistic’s smallest number is left out. Each player has one row."],
      ["The order", "is his share of this season’s games, highest first. Places close together mean very little."],
      ["What past seasons showed", "we replayed this once on the 2023-24 and 2024-25 seasons. Each night’s first 10 at Half or more had cleared their number in 68% of their games so far. They then cleared it 66% of the time. So they came in a little less often than the counts had shown."],
      ["What that leaves out", "it is two old seasons and that one level. It counts only players who played, though about 1 in 12 listed did not, and it had no injury lists. It used no odds, so it says nothing about value. It is not a chance for tonight or a reason to bet."],
      ["Injuries", "come from ESPN’s public list, read by your phone. News can be later than the list, and a player with no mark is not confirmed."],
      ["DraftKings", "may not offer our number. You confirm it on your slip, or type the one you see."]
    ].map(function (x) { return "<dt>" + x[0] + "</dt><dd>" + x[1] + "</dd>"; }).join("") + "</dl></details>";
  }

  // ---------------------------------------------------------------- one player, any number
  function ours(p, stat) { var c = p.played.length && !standing(p).out ? pick(p, stat, ui.level, false) : null; return c && c.n; }
  function start(stat, n) {
    var p = model.players[panel.id];
    panel.stat = stat; panel.form = "atleast"; panel.chosen = false;
    panel.ours = n || ours(p, stat); panel.text = String(panel.ours || 1 + Math.floor(M().startLine(p.played, market(stat))));
  }
  function chosen() {                                     // the exact selection the panel shows, or null
    var p = model.players[panel.id], g = live(panel.game.id, p.club), line = parse(panel.form, panel.text);
    return g && line != null ? make(p, g, panel.stat, panel.form, line, !panel.chosen) : null;
  }
  function counts(p, form, line) {
    return WINDOWS.map(function (w) { return M().tally(M().last(p.played, w[0]), market(panel.stat), form === "atleast" ? line - 0.5 : line, form === "under" ? "under" : "over"); });
  }
  function panelHtml(sels) {
    var p = model.players[panel.id], g = live(panel.game.id, p.club), line = parse(panel.form, panel.text), s = chosen(), st = p.played.length ? standing(p) : { out: true, why: [] };
    paint("head", '<button type="button" class="tk-link tk-i-back" data-ti="back">‹ All ideas</button><div class="tk-i-id">' + mark(p.club) + "<div><h2>" + esc(p.name) + "</h2><p>" + esc(where(g || panel.game)) + "</p></div></div>" + oneStatus(p.id) + (SP.playerLogs.unknownNote(p) || ""));
    paint("set", chips("Statistic", "pstat", M().MARKETS.map(function (m) { return [m.key, m.chip]; }), panel.stat) + '<div class="tk-edit"><div class="tk-seg" role="group" aria-label="Kind">' + [["atleast", "N+"], ["over", "Over"], ["under", "Under"]].map(function (f) {
      return '<button type="button" data-ti="form" data-arg="' + f[0] + '" aria-pressed="' + (panel.form === f[0]) + '">' + f[1] + "</button>";
    }).join("") + '</div><div class="tk-step"><button type="button" class="tk-btn" data-ti="step" data-arg="-1" aria-label="Lower by 1">−</button><input type="text" inputmode="decimal" autocomplete="off" data-ti-in="line" aria-label="Number" value="' + esc(panel.text) + '"><button type="button" class="tk-btn" data-ti="step" data-arg="1" aria-label="Raise by 1">+</button></div></div>',
      JSON.stringify([panel.id, panel.stat, panel.form]));
    var box = part("set").querySelector("input");
    if (box.value !== panel.text) box.value = panel.text;
    box.setAttribute("aria-invalid", String(line == null));
    [].forEach.call(part("set").querySelectorAll('[data-ti="step"]'), function (b) { b.disabled = line == null || !X().goodLine(panel.form, line + Number(b.getAttribute("data-arg"))); });

    var base = panel.ours, both = base && !(panel.form === "atleast" && line === base), push = line != null && panel.form !== "atleast" && line % 1 === 0;
    function tr(words, small, cells, cls) { return "<tr" + (cls ? ' class="' + cls + '"' : "") + '><th scope="row">' + words + (small ? " <small>" + small + "</small>" : "") + "</th>" + cells.map(function (x) { return "<td>" + x + "</td>"; }).join("") + "</tr>"; }
    function share(t) { return t.games ? t.hit + "/" + t.games : "–"; }
    var now = line == null ? null : counts(p, panel.form, line), lost = now ? now[3].missing : 0;
    paint("counts", '<table class="tk-i-table"><thead><tr><th scope="col">' + cap(noun(panel.stat)) + "</th>" + WINDOWS.map(function (w) { return '<th scope="col">' + SP.playerLogs.windowName(p, w) + "</th>"; }).join("") + "</tr></thead><tbody>" +
      (both ? tr(base + "+", "ours", counts(p, "atleast", base).map(share)) : "") +
      (now ? tr(cap(brief({ form: panel.form, line: line })), panel.chosen ? "yours" : "ours", now.map(share), "is-on") : tr("–", "", ["–", "–", "–", "–"], "is-on")) +
      (push ? tr("Exactly " + line, "push", now.map(function (t) { return t.games ? t.equal : "–"; }), "is-push") : "") + "</tbody></table>" +
      '<p class="tk-note">' + (push ? "A push is neither won nor lost, and it is in the number of games. " : "") + (lost ? plural(lost, "game") + " left out: ESPN gives no number. " : "") + "Past games, not tonight’s chance.</p>");

    var id = s && X().idOf(s), on = s && sels.some(function (x) { return X().idOf(x) === id; }), held = s ? others(sels, s) : [], act;
    if (!g) act = '<p class="tk-note is-warn" role="status">' + esc(panel.game.away + " at " + panel.game.home) + (Date.parse((T().game(panel.game.id) || panel.game).start) <= Date.now() ? " has started" : " is no longer on the board") + ", so he cannot be added for it." + (gamesOf(p.club).length ? " Go back and open him again for his next game." : "") + "</p>";
    else if (!s) act = '<button type="button" class="tk-btn is-main" disabled>Nothing to add</button><p class="tk-note is-warn" role="status">' + X().lineWants(panel.form) + "</p>";
    else if (on) act = '<div class="tk-i-on"><b>✓ ' + esc(cap(called(s))) + ' is on your ticket</b><button type="button" class="tk-link" data-ti="off" data-arg="' + esc(id) + '">Take it off</button></div>';
    else act = (held.length ? held.map(function (x) { return '<button type="button" class="tk-btn is-main" data-ti="swap" data-arg="' + esc(id) + '" data-from="' + esc(X().idOf(x)) + '">Change ' + esc(brief(x)) + " to " + esc(called(s)) + "</button>"; }).join("")
      : '<button type="button" class="tk-btn is-main" data-ti="put" data-arg="' + esc(id) + '">Add ' + esc(called(s)) + "</button>");
    if (s && !on && !panel.chosen) act += '<p class="tk-note">' + brief(s) + " is " + (panel.ours ? "our number" : "only our starting number, near his season average") + ". You confirm it on the ticket.</p>";
    paint("act", act);

    var for_ = [], against = [], ten = M().last(p.played, 10), last20 = M().last(p.played, 20), vs = last20.map(function (r) { return M().value(r, market(panel.stat)); }), top = Math.max.apply(null, vs.concat(line || 0, 1)), html = "";
    if (ten.length) for_.push("20 or more minutes in " + real(ten) + " of his last " + ten.length);
    if (now && now[3].games) against.push(cap(brief({ form: panel.form, line: line })) + " did not come in in " + (now[3].games - now[3].hit - now[3].equal) + " of " + now[3].games + " games this season" + (push && now[3].equal ? ", besides " + plural(now[3].equal, "push").replace("pushs", "pushes") : ""));
    if (st.out) against.push("Too few games for his club, or too few of 20 minutes, for our list");
    else if (st.why.length) against.push(reasons({ why: st.why, missed: st.missed, real5: st.real5 }, p).slice(0, -1));
    if (last20.length) html = '<div class="tk-i-bars" role="img" aria-label="Last ' + plural(last20.length, "game") + ", oldest first: " + vs.map(function (v) { return v == null ? "no number" : v; }).join(", ") + '">' + vs.map(function (v) {
      var hit = v != null && line != null && (panel.form === "under" ? v < line : panel.form === "over" ? v > line : v >= line);
      return '<span class="' + (hit ? "is-hit" : "") + '"><b>' + (v == null ? "?" : v) + '</b><i style="height:' + Math.round(64 * (v || 0) / top) + 'px"></i></span>';
    }).join("") + '</div><p class="tk-note">Last ' + plural(last20.length, "game") + ", oldest first." + (line == null ? "" : " Bright: " + esc(called({ form: panel.form, line: line, stat: panel.stat })) + ".") + "</p>";
    else html = '<p class="tk-wait">He has not played a game on file this season, so there is nothing to count.</p>';
    [["For", for_], ["Against", against], ["Not known", ["Whether DraftKings offers it", "Whether he plays, and how much"]]].forEach(function (x) { if (x[1].length) html += '<h3 class="tk-h">' + x[0] + "</h3><ul class=\"tk-i-facts\">" + x[1].map(function (y) { return "<li>" + esc(y) + "</li>"; }).join("") + "</ul>"; });
    paint("more", html);
  }

  function draw() {
    clearTimeout(timer);
    if (!shown()) return;
    var now = Date.now(), games = T().upcoming(now), sels = T().current(now).sels, board = T().boardFailed(), stop = "";
    if (ui.game && !games.some(function (g) { return g.id === ui.game; })) ui.game = "";
    if (failed) stop = '<p class="tk-wait" role="status">The NBA game logs did not load, so there are no ideas and no search.</p><button type="button" class="tk-btn" data-ti="logs">Try again</button>';
    else if (!model) stop = '<p class="tk-wait" role="status">Loading every NBA player…</p>';
    else if (!games.length && !panel) stop = '<p class="tk-wait" role="status">' + (board ? "NBA games did not load in this update, so there are no ideas. There may still be some." : "No NBA game still to come on the current board.") + "</p>";
    paint("stop", stop);
    host.querySelector("[data-ti-browse]").hidden = !!stop || !!panel;
    host.querySelector("[data-ti-panel]").hidden = !!stop || !panel;
    if (stop) return;
    if (panel) panelHtml(sels);
    else {
      var asking = /[a-z0-9]/i.test(ui.query.normalize("NFD")), r = asking ? null : ranked(games);
      paint("find", '<input type="search" class="tk-i-find" autocomplete="off" autocorrect="off" spellcheck="false" placeholder="Find any player or team" aria-label="Find any NBA player or team" data-ti-in="query" value="' + esc(ui.query) + '">', "find");
      paint("filters", asking ? "" : chips("Game", "game", [["", "All games"]].concat(games.map(function (g) { return [g.id, g.away + " at " + g.home + " " + T().when(g.start).replace(/ [AP]M ET$| ET$/, "")]; })), ui.game) +
        chips("Statistic", "stat", [["all", "All"]].concat(M().MARKETS.map(function (m) { return [m.key, m.chip]; })), ui.stat) +
        '<p class="tk-i-lab" id="tkLevel">How often he cleared it this season</p><div class="tk-i-levels" role="group" aria-labelledby="tkLevel">' + Object.keys(LEVELS).map(function (k) {
          return '<button type="button" data-ti="level" data-arg="' + k + '" aria-pressed="' + (ui.level === k) + '">' + LEVELS[k].name + "<small>" + LEVELS[k].says + "</small></button>";
        }).join("") + "</div>");
      var through = SP.playerLogs.through(model.data), late = /is-late/.test(through);
      paint("injury", (late ? through : "") + injuryHtml(r));          // logs that are up to date are said under "How"
      paint("list", asking ? foundHtml() : listHtml(r, sels));
      paint("how", (late ? "" : through) + howHtml(), "how" + late);
    }
    // At the next tipoff, or when the injury list goes old, what is on screen stops being true.
    var next = games.map(function (g) { return Date.parse(g.start); }).concat(hurt.data ? hurt.data.at + FRESH_MS + 1 : []).filter(function (x) { return x > now; });
    if (next.length) timer = setTimeout(function () { hooks.redraw(); }, Math.min(Math.min.apply(null, next) - now + 50, 2e9));
  }
  function getLogs() {
    failed = false;
    SP.playerLogs.load().then(function (m) { if (panel && !m.players[panel.id]) panel = null; model = m; }, function () { failed = !model; }).then(function () { if (shown()) draw(); });
  }
  // NOTHING IS READ UNTIL IT IS NEEDED. The logs wait for Ideas itself, and ESPN's list for Ideas or for a
  // player on the ticket: an empty builder is only Parlay. Going between the two asks for neither again.
  // After that ESPN is asked again as it always was (`readAgain`): on coming from another section or back
  // to the app, once 5 minutes have passed or at once if the last try failed, and whenever he taps for it.
  var begun = false, listed = false;
  function readList() { if (!listed) { listed = true; readAgain(); } }
  function open() { arrive(); if (!begun) { begun = true; getLogs(); } readList(); }
  function onTicket(sels) { return sels.some(function (s) { return s.kind === "prop"; }); }
  function watch(sels) { if (onTicket(sels)) readList(); }
  // EACH TIME A PLAYER IS OPENED IS A PLACE OF ITS OWN in the phone's history, with its game, statistic and
  // number. Places were told apart by the player alone, so going back to one game's 23+ gave the next
  // game's 31+, and Add put that on the ticket (review of PR 118, 2026-12-30). `tkIdea` names the place: ""
  // is the list. The names are this page load's own, so one from before it is the list and never another.
  var visits = {}, mine = Math.random().toString(36).slice(2), count = 0;
  function visit(p) { var key = mine + "." + ++count; visits[key] = p; return key; }
  function place() { return history.state && typeof history.state.tkIdea === "string" ? history.state.tkIdea : null; }
  function named() { var p = visits[place()]; return p && (!model || model.players[p.id]) ? p : null; }
  // What this place shows. One he has not been to is the list, or the player he left open for the ticket:
  // a copy, so a number changed here is not changed in the visit before the ticket.
  function arrive() {
    if (location.hash !== "#/ideas") return;
    if (place() != null) panel = named();
    else if (!panel) history.replaceState({ tkIdea: "" }, "", location.href);
    else { panel = Object.assign({}, panel); history.replaceState({ tkIdea: visit(panel), tkKept: true }, "", location.href); }
  }
  // `h`: { mark(club), redraw(), injury(), stale(what), say(what), done(), on() } from build.js.
  function attach(el, h) {
    host = el; hooks = h; painted = {}; panel = null; begun = listed = false;
    if (location.hash !== "#/ideas" || !named()) { ui.query = ""; ui.game = ""; ui.all = false; }
    host.innerHTML = '<div data-ti-part="stop"></div><div data-ti-browse hidden>' + ["find", "filters", "injury", "list", "how"].map(function (k) { return '<div data-ti-part="' + k + '"></div>'; }).join("") +
      '</div><div data-ti-panel hidden>' + ["head", "set", "counts", "act", "more"].map(function (k) { return '<div data-ti-part="' + k + '"></div>'; }).join("") + "</div>";
  }
  function close() { panel = null; draw(); window.scrollTo(0, scroll); }

  // ---------------------------------------------------------------- taps and typing
  // A change to the ticket is for the ticket and the game he was looking at. `s` is what the button
  // named, made again now: another number, a started game or another tab's change adds nothing.
  function put(s, arg, from) {
    if (hooks.stale("Nothing was added.")) return;
    var of = panel ? panel.game : s && { id: s.game, away: s.away, home: s.home }, g = of && T().game(of.id);
    if (!g || Date.parse(g.start) <= Date.now()) { hooks.say((of ? of.away + " at " + of.home : "That game") + (g ? " has started." : " is no longer on the board.") + " Nothing was added."); return; }
    if (!s || X().idOf(s) !== arg) { hooks.say("That number changed as you tapped. Nothing was added."); return; }
    if (from ? T().swap(from, s) : T().add(s)) hooks.done();
    else hooks.say("Your ticket changed as you tapped. Nothing was added.");
  }
  var ACT = {
    game: function (a) { ui.game = a; ui.all = false; },
    stat: function (a) { ui.stat = a; ui.all = false; },
    level: function (a) { ui.level = a; ui.all = false; },
    all: function () { ui.all = true; },
    read: function () { readAgain(true); hooks.injury(); },
    logs: function () { getLogs(); },
    open: function (a) {
      var x = a.split("|"), p = model.players[x[0]], g = p && live(x[3], p.club);
      if (!g) { hooks.say("That game has started or is no longer on the board."); return; }
      scroll = window.scrollY || 0;
      panel = { id: x[0], game: g };
      start(x[1] || (ui.stat === "all" ? "pts" : ui.stat), Number(x[2]) || 0);
      history.pushState({ tkIdea: visit(panel) }, "", location.href);        // so the phone's own back returns to the list
      draw(); window.scrollTo(0, 0);
    },
    // Come to from the ticket, the place before this player is the ticket and not the list.
    back: function () {
      if (place() && !history.state.tkKept) { close(); history.back(); return; }
      history.replaceState({ tkIdea: "" }, "", location.href); close();
    },
    pstat: function (a) { start(a); },
    // The same games it wins on, as on the ticket: 20+ is over 19.5. What cannot be read stays as typed.
    form: function (f) {
      var line = parse(panel.form, panel.text);
      if (line != null && f !== panel.form) panel.text = String(X().reform({ form: panel.form, line: line }, f).line);
      panel.form = f;
    },
    step: function (by) { var line = parse(panel.form, panel.text); if (line != null) { panel.text = String(line + Number(by)); panel.chosen = true; } },
    add: function (id) { put(rows[id], id); },
    put: function (id) { put(chosen(), id); },
    swap: function (id, b) { put(chosen(), id, b.getAttribute("data-from")); },
    off: function (id) { if (!hooks.stale("Nothing was taken off.")) { T().remove(id); hooks.done(); } }
  };
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-ti]");
    if (!b || b.disabled || !shown() || !b.closest(".tk")) return;
    var act = b.getAttribute("data-ti"), arg = b.getAttribute("data-arg");
    ACT[act](arg, b);
    draw();
    if (!b.isConnected) {                                 // drawn again: leave him where he was
      var again = [].filter.call(host.querySelectorAll("[data-ti]"), function (x) { var a = x.getAttribute("data-ti"); return x.getAttribute("data-arg") === arg && (a === act || a === "off" || act === "off" && /^(add|put)$/.test(a)); })[0];
      if (again) again.focus({ preventScroll: true });
    }
  });
  document.addEventListener("input", function (e) {
    var k = shown() && host.contains(e.target) && e.target.getAttribute("data-ti-in");
    if (k === "query") ui.query = e.target.value;
    else if (k === "line" && panel) { panel.text = e.target.value; panel.chosen = true; }
    else return;
    draw();
  });
  document.addEventListener("toggle", function (e) { if (shown() && host.contains(e.target) && e.target.classList.contains("tk-i-how")) ui.how = e.target.open; }, true);
  document.addEventListener("visibilitychange", function () { if (!document.hidden && shown() && (hooks.on() || onTicket(T().current().sels))) readAgain(); });
  // A link to where he already is does nothing by itself, so "Ideas" over an open player is All ideas.
  document.addEventListener("click", function (e) {
    if (!panel || !shown() || !hooks.on() || !(e.target.closest && e.target.closest('.duo a[href="#/ideas"]'))) return;
    e.preventDefault(); ACT.back();
  });
  // Back and forward inside Ideas. From anywhere else shell.js hears of the new address, and `open` arrives.
  window.addEventListener("popstate", function () {
    if (!shown() || !hooks.on() || place() == null) return;
    var was = panel;
    arrive();
    if (panel === was) return;
    draw(); window.scrollTo(0, panel ? 0 : scroll);
  });

  SP.ideas = { attach: attach, open: open, watch: watch, draw: draw, ticket: ticketHtml,
               rule: { LADDER: LADDER, LEVELS: LEVELS, standing: standing, pick: pick, rank: rank, order: order, parse: parse, readInjuries: readInjuries } };
})();
