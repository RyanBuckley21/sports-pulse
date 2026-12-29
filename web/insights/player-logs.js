(function () {
  "use strict";

  // NBA player search and player pages, on the Players tab.
  //
  // IT COUNTS WHAT HAPPENED AND SAYS NOTHING ELSE. Every number is worked out here, on
  // the phone, from nba_player_logs.json (nba_player_logs.py: one row per player per
  // finished regular-season game). There is no line, price, projection, matchup rating
  // or expected-minutes figure on this page, and the threshold is the reader's own.
  // A count of past games is never called a chance (.claude/rules/picks-and-web.md).
  //
  // THREE THINGS A COUNT GETS WRONG QUIETLY, and what is done about each:
  //   * a night off is not a zero. Only games PLAYED fill "last 5"; nights off are listed
  //     in the log and counted apart;
  //   * a zero is not a night off. Eight minutes and no assists is an under;
  //   * a number ESPN left out is neither. It is dropped from that market's sample, and
  //     the sample is always printed;
  //   * a game nobody can read is not a night off. A box score still owed, or a line with no
  //     name on his club's side, may hold a game of his. Leave it out unsaid and the games
  //     either side of it join up: Michael Porter Jr. over 1.5 assists read "5 straight" with
  //     Dec 23 2026 missing, and was on 2 (review of PR 113). So it keeps its place in his
  //     season, no streak is counted across it, and a window it may belong to says "on file".
  // A player is his ESPN id and never his name. His club is each box score's own.

  var SP = window.SP || (window.SP = {});
  var root = document.getElementById("insightsRoot");
  var SCRIPT_URL = (document.currentScript && document.currentScript.src) || location.href;
  var MAX_AGE_MS = 10 * 60 * 1000;      // insights.js's own ceiling for data.json

  var MARKETS = [
    { key: "pts", chip: "Points", noun: "points", of: ["pts"] },
    { key: "reb", chip: "Rebounds", noun: "rebounds", of: ["reb"] },
    { key: "ast", chip: "Assists", noun: "assists", of: ["ast"] },
    { key: "pra", chip: "PRA", noun: "points, rebounds and assists", of: ["pts", "reb", "ast"] },
    { key: "fg3", chip: "Threes", noun: "threes made", of: ["fg3"] },
    { key: "stl", chip: "Steals", noun: "steals", of: ["stl"] },
    { key: "blk", chip: "Blocks", noun: "blocks", of: ["blk"] },
  ];
  var WINDOWS = [[5, "Last 5"], [10, "Last 10"], [20, "Last 20"], [0, "Season"]];
  var LOG_ROWS = 10, FOUND_ROWS = 25;

  function esc(s) {
    var div = document.createElement("div");
    div.textContent = s == null ? "" : String(s);
    return div.innerHTML.replace(/"/g, "&quot;");
  }
  function plural(n, one, many) { return n + " " + (n === 1 ? one : many || one + "s"); }

  // ---------------------------------------------------------------- the arithmetic

  // {id: player}, each with every game of his clubs from his first listing on, oldest first.
  // `kind` is played, dnp (listed, did not play), absent (his club played and he is not in
  // the box score), or one of two that MAY have been his: unread (the box score is owed) and
  // unclear (he is not in it, but ESPN left one line of his club's without a name).
  function index(data) {
    var players = {}, clubGames = {};
    function add(g, side, kind) {
      var club = g[side], away = side === "a";
      var base = { id: g.id, d: g.d, club: club, opp: away ? g.h : g.a, at: g.n ? "n" : side };
      (clubGames[club] || (clubGames[club] = [])).push({ base: base, kind: kind });
      return base;
    }
    (data.games || []).forEach(function (g) {
      ["h", "a"].forEach(function (side) {
        var base = add(g, side, g.rows[side].some(function (r) { return !r[0]; }) ? "unclear" : "absent");
        g.rows[side].forEach(function (r) {
          var who = data.players[r[0]];
          if (!who) return;
          var p = players[r[0]] || (players[r[0]] = { id: r[0], name: who[0], pos: who[1], listed: [] });
          var row = Object.assign({}, base, { kind: r.length > 1 ? "played" : "dnp" });
          if (r.length > 1) data.fields.forEach(function (f, i) { if (i) row[f] = r[i]; });
          p.listed.push(row);
        });
      });
    });
    (data.missing || []).forEach(function (g) { add(g, "h", "unread"); add(g, "a", "unread"); });
    // By date, which is enough: a club plays once a day, and so does a player.
    Object.keys(clubGames).forEach(function (club) {
      clubGames[club].sort(function (a, b) { return a.base.d < b.base.d ? -1 : a.base.d > b.base.d ? 1 : 0; });
    });
    // A club's games strictly between two dates. `loose` keeps only those that may have been
    // his, for the times nobody can say whose player he was: before he was first listed, and
    // across a trade. His other club-less nights are still not called missed.
    function between(club, from, to, loose) {
      return clubGames[club].filter(function (cg) {
        return (!from || cg.base.d > from) && (!to || cg.base.d < to) && (!loose || cg.kind !== "absent");
      }).map(function (cg) { return Object.assign({}, cg.base, { kind: cg.kind, loose: !!loose }); });
    }
    Object.keys(players).forEach(function (id) {
      var p = players[id], listed = p.listed, rows = between(listed[0].club, null, listed[0].d, true);
      listed.forEach(function (row, i) {
        var next = listed[i + 1];
        rows.push(row);
        if (!next || next.club === row.club) { rows = rows.concat(between(row.club, row.d, next && next.d)); return; }
        var ids = {};
        rows = rows.concat(between(row.club, row.d, next.d, true).concat(between(next.club, row.d, next.d, true))
          .filter(function (r) { return ids[r.id] ? false : (ids[r.id] = true); })
          .sort(function (a, b) { return a.d < b.d ? -1 : a.d > b.d ? 1 : 0; }));
      });
      p.rows = rows;
      p.club = listed[listed.length - 1].club;
      p.clubs = listed.reduce(function (all, r) { return all.indexOf(r.club) < 0 ? all.concat(r.club) : all; }, []);
      p.played = rows.filter(function (r) { return r.kind === "played"; });
      p.unknown = rows.filter(mayBe);
      p.since = 0;                                    // his club's box scores since he was last in one
      for (var i = rows.length - 1; rows[i].kind === "absent" || rows[i].kind === "unread"; i--) p.since += rows[i].kind === "absent";
      delete p.listed;
    });
    return players;
  }
  // A game that may have been one of his, and nobody can say.
  function mayBe(r) { return r.kind === "unread" || r.kind === "unclear"; }
  // Whether such a game may belong in his last `n` played (0 is the season). One older than
  // all n of them cannot, so a window that has filled up since is exact again.
  function unsure(rows, n) {
    for (var i = rows.length - 1, seen = 0; i >= 0; i--) {
      if (mayBe(rows[i])) return true;
      if (rows[i].kind === "played" && ++seen === n) return false;
    }
    return false;
  }

  // One game's number for a market, or null when ESPN gave none. PRA needs all three.
  function value(row, market) {
    var total = 0;
    for (var i = 0; i < market.of.length; i++) {
      var v = row[market.of[i]];
      if (v == null) return null;
      total += v;
    }
    return total;
  }
  // "over", "under", or "equal" on a whole number; null when there is no number.
  function result(row, market, line) {
    var v = value(row, market);
    return v == null ? null : v > line ? "over" : v < line ? "under" : "equal";
  }
  function last(played, n) { return n ? played.slice(-n) : played; }

  function tally(played, market, line, side) {
    var t = { hit: 0, equal: 0, games: 0, missing: 0 };
    played.forEach(function (row) {
      var r = result(row, market, line);
      if (r == null) { t.missing++; return; }
      t.games++;
      if (r === side) t.hit++;
      if (r === "equal") t.equal++;
    });
    return t;
  }
  function average(played, market) {
    var vs = played.map(function (r) { return value(r, market); }).filter(function (v) { return v != null; });
    return vs.length ? vs.reduce(function (a, b) { return a + b; }, 0) / vs.length : null;
  }
  function minutes(played) { return average(played, { of: ["min"] }); }
  // Total over total, never an average of each game's rate, which a two-minute game would run.
  function per36(played, market) {
    var made = 0, mins = 0;
    played.forEach(function (r) {
      var v = value(r, market);
      if (v != null && r.min != null) { made += v; mins += r.min; }
    });
    return mins ? 36 * made / mins : null;
  }
  // The run the latest game is part of, either way, and the season's longest for `side`.
  // `rows` is the whole season, not only the games played: a game with no number, and one that
  // may have been his, both end a run, because nobody knows which way it went. What a run
  // could then have been is said too: `more` when the present one stops at such a game, and
  // `most`, the longest there would be if every one of them had gone `side`.
  function streaks(rows, market, line, side) {
    var seq = rows.filter(function (r) { return r.kind === "played" || mayBe(r); });
    var rs = seq.map(function (r) { return result(r, market, line); });
    var end = rs.length - 1, way = end < 0 ? null : rs[end], i = end;
    while (way && i >= 0 && rs[i] === way) i--;
    var longest = function (counts) {
      var best = 0, run = 0;
      rs.forEach(function (r) { run = counts(r) ? run + 1 : 0; best = Math.max(best, run); });
      return best;
    };
    return { way: way, now: end - i, more: !!way && i >= 0 && rs[i] == null, latest: end < 0 ? null : seq[end].kind,
             longest: longest(function (r) { return r === side; }),
             most: longest(function (r) { return r === side || r == null; }) };
  }
  // Where the page starts: the half point nearest the season average. Arithmetic, nobody's line.
  function startLine(played, market) { return Math.floor(average(played, market) || 0) + 0.5; }
  // Whole and half numbers from 0.5 to 199.5, or null for anything that is not one.
  function readLine(text) {
    var s = String(text).trim().replace(",", ".");
    if (!/^\d{0,3}(\.\d*)?$/.test(s) || !/\d/.test(s)) return null;
    return Math.min(199.5, Math.max(0.5, Math.round(Number(s) * 2) / 2));
  }
  function near(line) {
    var first = Math.max(line - 2, line % 1 ? 0.5 : 1);
    return [0, 1, 2, 3, 4].map(function (i) { return first + i; });
  }

  // "Dončić" is found by "doncic", "O'Neale" by "oneale", "P.J." by "pj".
  function plain(s) {
    return String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
      .replace(/['’.]/g, "").replace(/[^a-z0-9]+/g, " ").trim();
  }
  // Every typed word must begin a word of the name, or of the club's name or code.
  function search(model, query, club) {
    var words = plain(query).split(" ").filter(Boolean);
    return model.list.filter(function (p) {
      if (club && p.club !== club) return false;
      var hay = " " + plain(p.name) + " " + plain(((model.teams[p.club] || {}).name) + " " + p.club);
      return words.every(function (w) { return hay.indexOf(" " + w) >= 0; });
    });
  }

  function build(data) {
    var players = index(data);
    // Most minutes played first: the man somebody is looking for is usually a regular.
    var total = function (p) { return p.played.reduce(function (s, r) { return s + (r.min || 0); }, 0); };
    var list = Object.keys(players).map(function (id) { return players[id]; });
    list.forEach(function (p) { p.total = total(p); });
    list.sort(function (a, b) { return b.total - a.total || (a.name < b.name ? -1 : 1); });
    return { data: data, players: players, list: list, teams: data.teams || {} };
  }

  // ---------------------------------------------------------------- loading

  var loaded = null, loadedAt = 0;
  function load() {
    if (loaded && Date.now() - loadedAt < MAX_AGE_MS) return Promise.resolve(loaded);
    return fetch(new URL("../nba_player_logs.json", SCRIPT_URL).href, { cache: "no-store" })
      .then(function (r) {
        if (!r.ok) throw new Error("player logs " + r.status);
        return r.json();
      })
      .then(function (data) { loaded = build(data); loadedAt = Date.now(); return loaded; });
  }

  // ---------------------------------------------------------------- words and pieces

  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  function day(iso) { var p = String(iso).split("-"); return MONTHS[p[1] - 1] + " " + Number(p[2]); }
  function one(v) { return v == null ? "–" : v.toFixed(1); }
  function count(t) { return t.games ? t.hit + "/" + t.games : "–"; }
  function cap(s) { return s.charAt(0).toUpperCase() + s.slice(1); }

  // "2026-27 regular season, through Dec 28", amber when last night is not in it yet.
  function through(data) {
    var today;
    try {
      today = new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date());
    } catch (err) { today = new Date().toISOString().slice(0, 10); }
    var late = Date.parse(today) - Date.parse(data.through) > 864e5 && !/-0[789]-/.test(today);
    var owed = (data.missing || []).length;
    return '<p class="nl-through' + (late || owed ? " is-late" : "") + '">' +
      (data.season - 1) + "-" + String(data.season).slice(2) + " regular season, through " + day(data.through) +
      (late ? ". Later games are not in yet" : "") +
      (owed ? ". " + plural(owed, "game") + " could not be read and " + (owed === 1 ? "is" : "are") + " left out" : "") + "</p>";
  }
  function logo(team) {
    return team && /^assets\/logos\/nba\/\w+\.png$/.test(team.logo || "") ? '<img class="club-mark" alt="" loading="lazy" src="' + team.logo + '">' : "";
  }
  function clubTag(model, club) {
    var t = model.teams[club] || {};
    return logo(t) + '<span class="nl-club team-ink" style="--team:' + (/^#[0-9A-Fa-f]{6}$/.test(t.color || "") ? t.color : "#a1acbc") + '">' + esc(club) + "</span>";
  }

  // ---------------------------------------------------------------- the search, above the tab's own list

  var ui = { query: "", club: "", all: false, scroll: 0 };
  var page = null;            // the open player's choices, or null while the list is up
  var pref = { market: "pts", side: "over" };      // kept from one player to the next
  var redrawList = null;      // draws the Players list again, given by insights.js

  function searchRow(model, p) {
    var n = p.played.length;
    var line = n ? plural(n, "game") + (p.unknown.length ? " on file" : "") + " · " + one(minutes(p.played)) + " min · " +
      one(average(p.played, MARKETS[0])) + " pts, " + one(average(p.played, MARKETS[1])) + " reb, " + one(average(p.played, MARKETS[2])) + " ast"
      : p.unknown.length ? "Listed, and has not played in a game on file" : "Listed, and has not played this season";
    return '<li><button type="button" class="nl-row" data-nl-open="' + esc(p.id) + '">' +
      '<span class="nl-who"><span class="nl-name">' + esc(p.name) + "</span>" + clubTag(model, p.club) +
      '<span class="nl-pos">' + esc(p.pos) + "</span></span>" +
      '<span class="nl-line">' + line + "</span></button></li>";
  }

  function drawFound() {
    var box = root.querySelector("#nlFound"), hot = root.querySelector("#nlHot");
    if (!box || !loaded) return;
    var asking = plain(ui.query) || ui.club;
    if (hot) hot.hidden = !!asking;
    if (!asking) { box.innerHTML = ""; return; }
    var found = search(loaded, ui.query, ui.club);
    var shown = ui.all ? found : found.slice(0, FOUND_ROWS);
    box.innerHTML = found.length
      ? '<p class="nl-count" role="status">' + plural(found.length, "player") + ", most minutes first</p><ul class=\"nl-list\">" +
        shown.map(function (p) { return searchRow(loaded, p); }).join("") + "</ul>" +
        (shown.length < found.length ? '<button type="button" class="nl-more" data-nl-all>Show all ' + found.length + "</button>" : "")
      : '<p class="empty-state" role="status">No NBA player' + (ui.club ? " on " + esc(ui.club) : "") + (ui.query ? " matches “" + esc(ui.query) + "”" : "") +
        ". Only players listed in a box score this season are here.</p>";
  }

  // Called by insights.js once it has drawn the tab for the NBA. `redraw` draws it again.
  function attach(redraw) {
    redrawList = redraw;
    page = null;
    var bar = root.querySelector(".league-bar");
    var hot = document.createElement("div");
    hot.id = "nlHot";
    while (bar ? bar.nextSibling : root.firstChild) hot.appendChild(bar ? bar.nextSibling : root.firstChild);
    var top = document.createElement("div");
    top.className = "nl-search";
    top.innerHTML = '<p class="nl-through">Loading every NBA player…</p>';
    root.appendChild(top);
    root.appendChild(hot);
    hot.insertAdjacentHTML("afterbegin", '<h2 class="nl-h">Hot right now</h2>');
    return load().then(function (model) {
      if (!top.isConnected) return;
      top.innerHTML =
        '<div class="nl-ask"><input id="nlQuery" type="search" autocomplete="off" autocorrect="off" spellcheck="false" placeholder="Any player or team" aria-label="Search NBA players and teams" value="' + esc(ui.query) + '">' +
        '<select id="nlClub" aria-label="Team"><option value="">All teams</option>' +
        Object.keys(model.teams).map(function (k) {
          return '<option value="' + esc(k) + '"' + (k === ui.club ? " selected" : "") + ">" + esc(model.teams[k].name) + "</option>";
        }).join("") + "</select></div>" + through(model.data) + '<div id="nlFound"></div>';
      drawFound();
    }).catch(function () {
      if (top.isConnected) {
        top.innerHTML = '<p class="empty-state boards-failed" role="status">The NBA game logs did not load, so search is off. ' +
          '<button type="button" class="nl-more" data-nl-retry>Try again</button></p>';
      }
    });
  }

  // ---------------------------------------------------------------- the player page

  function market() { return MARKETS.filter(function (m) { return m.key === page.market; })[0]; }
  function line() {
    if (page.lines[page.market] == null) page.lines[page.market] = startLine(page.player.played, market());
    return page.lines[page.market];
  }

  function chart(p, m, at, side) {
    var rows = last(p.played, 20), vs = rows.map(function (r) { return value(r, m); });
    var top = Math.max.apply(null, vs.concat(at)) * 1.04;
    var pct = function (v) { return (100 * v / top).toFixed(1) + "%"; };
    return '<div class="nl-chart" role="img" aria-label="' + esc(cap(m.noun)) + " in the last " + plural(rows.length, "game") + (unsure(p.rows, 20) ? " on file" : "") + ", oldest first: " +
      vs.map(function (v) { return v == null ? "no number" : v; }).join(", ") + '"><div class="nl-plot">' +
      rows.map(function (r, i) {
        var v = vs[i], hit = result(r, m, at) === side;
        return '<span class="nl-bar' + (hit ? " is-hit" : "") + '" style="height:' + (v == null ? 0 : pct(v)) + '"><b>' + (v == null ? "?" : v) + "</b></span>";
      }).join("") + '<i class="nl-at" style="bottom:' + pct(at) + '"></i></div>' +
      '<div class="nl-ends"><span>' + day(rows[0].d) + "</span><span>" + (rows.length > 1 ? day(rows[rows.length - 1].d) : "") + "</span></div></div>" +
      '<p class="nl-key"><i class="is-hit"></i>' + side + " " + at + "<i></i>not</p>";
  }

  // "Last 5", or "Last 5 on file" when a game nobody can read may belong among them.
  function windowName(p, w) { return w[1] + (unsure(p.rows, w[0]) ? " <em>on file</em>" : ""); }

  function windowsHtml(p, m, at, side) {
    var played = p.played;
    return '<div class="nl-windows">' + WINDOWS.map(function (w) {
      var rows = last(played, w[0]), t = tally(rows, m, at, side);
      return '<div data-window="' + w[0] + '"><span>' + windowName(p, w) + "</span><b>" + count(t) + "</b><small>" +
        (t.games ? Math.round(100 * t.hit / t.games) + "%" : "no games") + "</small></div>";
    }).join("") + "</div>";
  }

  // What cannot be read, by club, and what it does to the counts.
  function unknownNote(p) {
    if (!p.unknown.length) return "";
    var by = {}, said = [];
    p.unknown.forEach(function (r) { var k = r.kind + " " + r.club; by[k] = by[k] || { kind: r.kind, club: r.club, n: 0 }; by[k].n++; });
    Object.keys(by).forEach(function (k) {
      var b = by[k];
      said.push(b.kind === "unread" ? plural(b.n, "game") + " by " + esc(b.club) + " could not be read"
        : plural(b.n, esc(b.club) + " box score") + (b.n === 1 ? " has" : " have") + " a line with no name");
    });
    return '<p class="nl-note is-late nl-unknown">' + said.join(", and ") + ". " + (p.unknown.length === 1 ? "It" : "They") +
      " may include an appearance by " + esc(p.name) + ", so “on file” counts only the games we have.</p>";
  }

  function notes(p, m, at) {
    var played = p.played, t = tally(played, m, at, "over"), out = [];
    if (played.length < 20) out.push("Only " + plural(played.length, "game") + (p.unknown.length ? " on file, so " : " played, so ") +
      (played.length < 5 ? "every column is" : played.length < 10 ? "Last 10, Last 20 and Season are" : "Last 20 and Season are") + " the same games.");
    if (t.equal) out.push(plural(t.equal, "game") + " landed on exactly " + at + ", which is neither over nor under.");
    if (t.missing) out.push(plural(t.missing, "game") + " left out: ESPN gives no number for " + m.noun + ".");
    return out.map(function (n) { return '<p class="nl-note">' + n + "</p>"; }).join("");
  }

  function nearHtml(p, m, at, side) {
    var played = p.played;
    return '<table class="nl-table nl-near"><thead><tr><th scope="col">' + cap(side) + "</th>" +
      WINDOWS.map(function (w) { return '<th scope="col">' + windowName(p, w) + "</th>"; }).join("") + "</tr></thead><tbody>" +
      near(at).map(function (n) {
        return "<tr" + (n === at ? ' class="is-on"' : "") + '><th scope="row"><button type="button" data-nl-line="' + n + '"' +
          (n === at ? ' aria-current="true"' : "") + ' aria-label="' + cap(side) + " " + n + '">' + n + "</button></th>" +
          WINDOWS.map(function (w) { return "<td>" + count(tally(last(played, w[0]), m, n, side)) + "</td>"; }).join("") + "</tr>";
      }).join("") + "</tbody></table>";
  }

  function streakHtml(p, m, at, side) {
    var s = streaks(p.rows, m, at, side), unsureBest = s.most > s.longest;
    var now = s.latest === "unread" ? "Not known: the latest game could not be read"
      : s.latest === "unclear" ? "Not known: the latest box score has a line with no name"
      : !s.way ? "No number for the last game" : s.way === "equal" ? "Last game landed on " + at
      : cap(s.way) + " " + at + " in " + (s.more ? "at least " + (s.now === 1 ? "the last game" : s.now + " straight") : s.now === 1 ? "the last game" : s.now + " straight");
    return '<div class="nl-h-row"><h2 class="nl-h">Streaks</h2><button type="button" class="nl-info" data-nl-info aria-expanded="' + !!page.info + '" aria-label="About streaks">i</button></div>' +
      (page.info ? '<p class="nl-note nl-streak-note">A streak describes games already played. With this many players and thresholds, long runs turn up by luck alone. It does not say what comes next.</p>' : "") +
      '<dl class="nl-facts"><div><dt>Now</dt><dd>' + now + "</dd></div><div><dt>Longest " + side + " " + at + " this season</dt><dd>" +
      (s.longest ? (unsureBest ? "At least " : "") + plural(s.longest, "game") : unsureBest ? "None on file" : "None") + "</dd></div></dl>";
  }

  function ratesHtml(p, m) {
    var played = p.played, cols = [WINDOWS[0], WINDOWS[1], WINDOWS[3]];
    var line = function (label, fn) {
      return '<tr><th scope="row">' + label + "</th>" + cols.map(function (w) { return "<td>" + one(fn(last(played, w[0]))) + "</td>"; }).join("") + "</tr>";
    };
    return '<h2 class="nl-h">Minutes and rate</h2><table class="nl-table"><thead><tr><th scope="col">Per game</th>' +
      cols.map(function (w) { return '<th scope="col">' + windowName(p, w) + "</th>"; }).join("") + "</tr></thead><tbody>" +
      line("Minutes", minutes) + line(m.chip, function (r) { return average(r, m); }) +
      line(m.chip + " per 36 min", function (r) { return per36(r, m); }) + "</tbody></table>";
  }

  function splitsHtml(p, m, at, side) {
    var groups = [["Home", function (r) { return r.at === "h"; }], ["Away", function (r) { return r.at === "a"; }],
      ["Neutral site", function (r) { return r.at === "n"; }], ["Started", function (r) { return r.started; }],
      ["Off the bench", function (r) { return !r.started; }]];
    if (p.clubs.length > 1) p.clubs.forEach(function (c) { groups.push(["With " + c, function (r) { return r.club === c; }]); });
    return '<h2 class="nl-h">Splits, season' + (p.unknown.length ? " on file" : "") + '</h2><table class="nl-table"><thead><tr><th scope="col"></th><th scope="col">' + cap(side) + " " + at +
      '</th><th scope="col">Average</th><th scope="col">Min</th></tr></thead><tbody>' +
      groups.map(function (g) {
        var rows = p.played.filter(g[1]);
        if (!rows.length) return "";
        return '<tr><th scope="row">' + esc(g[0]) + "</th><td>" + count(tally(rows, m, at, side)) + "</td><td>" + one(average(rows, m)) + "</td><td>" + one(minutes(rows)) + "</td></tr>";
      }).join("") + "</tbody></table>";
  }

  var OUT = { dnp: "Did not play", absent: "Not in the box score", unclear: "Unclear: ESPN left a name blank", unread: "Box score could not be read" };
  var COLS = [["min", "Min"], ["pts", "Pts"], ["reb", "Reb"], ["ast", "Ast"], ["fg3", "3s"], ["stl", "Stl"], ["blk", "Blk"]];
  // Three or more nights off in a row are one line, so a man back from a month out still
  // shows his games first. An unclear one always keeps its own line.
  function logLines(rows) {
    var out = [];
    rows.forEach(function (r) {
      var run = out[out.length - 1];
      var off = r.kind === "dnp" || r.kind === "absent";
      if (off && run && run.off && run.rows[0].club === r.club) run.rows.push(r);
      else out.push({ off: off, rows: [r] });
    });
    return out.reduce(function (all, x) {
      return all.concat(x.off && x.rows.length > 2 ? [x] : x.rows.map(function (r) { return { rows: [r] }; }));
    }, []);
  }
  function logHtml(model, p, m, at, side) {
    var lines = logLines(p.rows.slice().reverse()), shown = page.allGames ? lines : lines.slice(0, LOG_ROWS);
    var kinds = { played: 0, dnp: 0, absent: 0, unclear: 0, unread: 0 };
    p.rows.forEach(function (r) { kinds[r.kind]++; });
    var said = [kinds.played + " played", kinds.dnp && kinds.dnp + " did not play", kinds.absent && kinds.absent + " not in the box score", kinds.unclear && kinds.unclear + " unclear", kinds.unread && kinds.unread + " could not be read"].filter(Boolean).join(" · ");
    return '<h2 class="nl-h">Game log</h2><p class="nl-note">' + said + "</p>" +
      '<table class="nl-table nl-log"><thead><tr><th scope="col">Date</th><th scope="col">Opp</th>' +
      COLS.map(function (c) { return '<th scope="col"' + (m.of.indexOf(c[0]) >= 0 ? ' class="is-on"' : "") + ">" + c[1] + "</th>"; }).join("") + "</tr></thead><tbody>" +
      shown.map(function (x, i) {
        var r = x.rows[0], first = x.rows[x.rows.length - 1], html;
        // A game across a trade that may have been his says nothing about when he moved.
        var older = r.loose ? null : lines.slice(i + 1).map(function (y) { return y.rows[0]; }).filter(function (y) { return !y.loose; })[0];
        if (x.off) html = '<tr class="is-off"><td class="nl-out" colspan="9">' + day(first.d) + " to " + day(r.d) + ": missed " + x.rows.length + " games</td></tr>";
        else html = '<tr><td>' + day(r.d) + "</td><td>" + (r.at === "a" ? "@" : r.at === "n" ? "n " : "") + esc(r.opp) + "</td>" +
          (r.kind === "played" ? COLS.map(function (c) {
            var on = m.of.indexOf(c[0]) >= 0;
            return "<td" + (on ? ' class="is-on' + (result(r, m, at) === side ? " is-hit" : "") + '"' : "") + ">" + (r[c[0]] == null ? "?" : r[c[0]]) + "</td>";
          }).join("") : '<td class="nl-out" colspan="7">' + OUT[r.kind] + "</td>") + "</tr>";
        return html + (older && older.club !== r.club ? '<tr class="nl-moved"><td colspan="9">Joined ' + esc(r.club) + " from " + esc(older.club) + "</td></tr>" : "");
      }).join("") + "</tbody></table>" +
      (shown.length < lines.length ? '<button type="button" class="nl-more" data-nl-games>Show the whole season</button>' : "") +
      '<p class="nl-note">Regular season only. The Cup final and preseason are not counted. Minutes are whole minutes, as ESPN gives them. Box scores can be corrected for a few days.</p>';
  }

  function draw() {
    var p = page.player, model = loaded, m = market(), side = pref.side, n = p.played.length;
    var chips = root.querySelector(".nl-chips"), scrolled = chips ? chips.scrollLeft : 0;
    var focus = document.activeElement && root.contains(document.activeElement) && document.activeElement.getAttribute("data-nl-key");
    var t = model.teams[p.club] || {};
    var head = '<div class="nl-page"><button type="button" class="nl-back" data-nl-back><span aria-hidden="true">‹</span> All players</button>' +
      '<div class="nl-id"><h2>' + esc(p.name) + '</h2><p>' + clubTag(model, p.club) + "<span>" + esc(t.name || "") + (p.pos ? " · " + esc(p.pos) : "") + "</span></p></div>" +
      (p.since ? '<p class="nl-note">Not in ' + (p.since === 1 ? "the last " + esc(p.club) + " box score" : "the last " + p.since + " " + esc(p.club) + " box scores") + ".</p>" : "") +
      through(model.data) + unknownNote(p);
    if (!n) {
      root.innerHTML = head + '<p class="empty-state">Listed in ' + plural(p.rows.filter(function (r) { return r.kind === "dnp"; }).length, "box score") + (p.unknown.length ? " and has not played in a game on file, so" : " and has not played this season, so") + " there is nothing to count.</p></div>";
      return;
    }
    var at = line();
    root.innerHTML = head +
      '<div class="nl-chips" role="group" aria-label="Statistic">' + MARKETS.map(function (x) {
        return '<button type="button" class="chip' + (x === m ? " active" : "") + '" aria-pressed="' + (x === m) + '" data-nl-key="m-' + x.key + '" data-nl-market="' + x.key + '">' + x.chip + "</button>";
      }).join("") + "</div>" +
      '<div class="nl-set"><div class="nl-side" role="group" aria-label="Over or under">' + ["over", "under"].map(function (s) {
        return '<button type="button" aria-pressed="' + (s === side) + '" data-nl-key="s-' + s + '" data-nl-side="' + s + '">' + cap(s) + "</button>";
      }).join("") + '</div><div class="nl-step"><button type="button" data-nl-key="down" data-nl-step="-1" aria-label="Lower by 1"' + (at <= 0.5 ? " disabled" : "") + ">−</button>" +
      '<input id="nlLine" data-nl-key="line" type="text" inputmode="decimal" autocomplete="off" aria-label="Threshold" value="' + at + '">' +
      '<button type="button" data-nl-key="up" data-nl-step="1" aria-label="Raise by 1">+</button></div></div>' +
      windowsHtml(p, m, at, side) +
      '<p class="nl-note nl-what">Past games played, not a prediction. The threshold starts near the season average. Tap it to type your own.</p>' +
      (SP.ticket ? SP.ticket.playerBox(p, m.key, at, side, !!page.chosen[m.key]) : "") +
      notes(p, m, at) + chart(p, m, at, side) +
      '<h2 class="nl-h">Nearby thresholds</h2>' + nearHtml(p, m, at, side) +
      streakHtml(p, m, at, side) + ratesHtml(p, m) + splitsHtml(p, m, at, side) + logHtml(model, p, m, at, side) + "</div>";
    root.querySelector(".nl-chips").scrollLeft = scrolled;
    var back = focus && root.querySelector('[data-nl-key="' + focus + '"]');
    if (back) back.focus({ preventScroll: true });
  }

  function open(id) {
    var p = loaded && loaded.players[id];
    if (!p) return;
    ui.scroll = window.scrollY || 0;
    page = { player: p, market: pref.market, lines: {}, chosen: {}, info: false, allGames: false };
    draw();
    var on = root.querySelector(".nl-chips .active");
    if (on) root.querySelector(".nl-chips").scrollLeft = on.offsetLeft - 60;
    window.scrollTo(0, 0);
    // A real history entry at the same address, as Who's Hot does (app.js): the phone's own
    // swipe back then returns to the list, and no hashchange reaches the router.
    history.pushState({ nlPlayer: id }, "", location.href);
  }
  function close() {
    page = null;
    var y = ui.scroll;
    if (redrawList) redrawList();
    window.scrollTo(0, y);
  }

  // The Hot list's cards carry a name and a club and no id, so the match has to be the only one.
  function find(name, club) {
    var hits = loaded ? loaded.list.filter(function (p) { return plain(p.name) === plain(name); }) : [];
    if (hits.length > 1) hits = hits.filter(function (p) { return p.club === club; });
    return hits.length === 1 ? hits[0] : null;
  }
  function link(p) {
    var hit = p && p.sport === "nba" ? find(p.name, p.team) : null;
    return hit ? '<button type="button" class="nl-more" data-nl-open="' + esc(hit.id) + '">Game log and thresholds</button>' : "";
  }

  if (root) {
    root.addEventListener("click", function (ev) {
      var b = ev.target.closest && ev.target.closest("button");
      if (!b || b.disabled) return;
      var has = function (k) { return b.hasAttribute("data-nl-" + k); };
      var get = function (k) { return b.getAttribute("data-nl-" + k); };
      if (has("open")) return open(get("open"));
      if (has("all")) { ui.all = true; return drawFound(); }
      if (has("retry")) return redrawList && redrawList();
      if (!page) return;
      if (has("back")) { close(); return history.back(); }
      if (has("market")) pref.market = page.market = get("market");
      else if (has("side")) pref.side = get("side");
      else if (has("step")) page.chosen[page.market] = true, page.lines[page.market] = Math.min(199.5, Math.max(0.5, line() + Number(get("step"))));
      else if (has("line")) page.chosen[page.market] = true, page.lines[page.market] = Number(get("line"));
      else if (has("info")) page.info = !page.info;
      else if (has("games")) page.allGames = true;
      else return;
      draw();
    });
    root.addEventListener("input", function (ev) {
      if (ev.target.id === "nlQuery") ui.query = ev.target.value;
      else if (ev.target.id === "nlClub") ui.club = ev.target.value;
      else return;
      ui.all = false;
      drawFound();
    });
    // The typed threshold counts when the reader is done with it. What cannot be read puts the old one back.
    root.addEventListener("change", function (ev) {
      if (!page || ev.target.id !== "nlLine") return;
      var v = readLine(ev.target.value);
      if (v != null) { page.lines[page.market] = v; page.chosen[page.market] = true; }      // his own now, even if it is the same number
      // After the browser has finished moving the focus: a redraw inside its own change event
      // would take away the button the reader is in the middle of tapping.
      setTimeout(function () { if (page && root.querySelector("#nlLine")) draw(); }, 0);
    });
    root.addEventListener("keydown", function (ev) {
      if (ev.target.id === "nlLine" && ev.key === "Enter") ev.target.blur();
    });
    window.addEventListener("popstate", function () { if (page && root.querySelector(".nl-page")) close(); });
  }

  SP.playerLogs = {
    attach: attach, link: link,
    load: load, through: through, windowName: windowName, unknownNote: unknownNote,      // for ideas.js, which counts with `math`
    math: { MARKETS: MARKETS, build: build, value: value, tally: tally, streaks: streaks, unsure: unsure, average: average, per36: per36,
            last: last, startLine: startLine, readLine: readLine, near: near, search: search, logLines: logLines },
  };
})();
