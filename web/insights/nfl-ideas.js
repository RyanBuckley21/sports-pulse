// NFL Ideas (2026-12-30), the other half of Ideas, at #/ideas/nfl: search a quarterback, running back,
// receiver or tight end, or a club, and count how often he cleared any number this season. Over that, All
// props (each player's own number, across the seven statistics), and for one statistic who cleared one
// number most often, the same number for everybody. A game can be picked over both (2026-12-31), and then only
// that game's players are ranked.
//
// IT COUNTS PAST GAMES AND SAYS NOTHING ABOUT THE NEXT ONE. No odds, projection, opponent rating or chance
// is read or worked out here, nothing can be put on a ticket, and nothing is saved on the phone. The NBA
// half (ideas.js), its ranking, the ticket and the journal are not touched by anything in this file.
//
// THE RULES WERE FIXED BEFORE THIS WAS BUILT (Ryan, 2026-12-30) and none came from hit rates. The numbers
// below are his to change: `limit`, `ladder`, `by`, `regular`, LIMITED, LOW, MOVED, NEEDS, the LIST_ pair,
// LEVELS and the ALL_ pair. nfl_player_logs.py holds the rule for
// which club games can be used, and says why.
//
// THREE THINGS THAT WOULD BE WRONG WITHOUT LOOKING WRONG:
//   - on the field with nothing thrown to him is a real 0, and the statistics file has no row for it. The
//     row here comes from the snaps, so the 0 is made in `value`;
//   - a club game held out may have been his, so it is said, never passed over;
//   - a man who is not listed "did not play" only where the club's list is whole;
//   - last season's games beside this season's schedule. A game to come counts only if it is of the season
//     the file holds (`season`), and a season that is over says so.
//
// Its data is asked for by this page alone, and this page asks for nothing else: not the NBA's logs and not
// ESPN's injury list.
(function () {
  "use strict";
  var SP = window.SP || (window.SP = {});
  // THE SWITCH, with `LIVE` in nfl_player_logs.py (a test holds them together). Off, there is no address, no
  // choice of league and no request: Ideas is the NBA page it was. On only with Ryan's approval.
  var ON = true;
  var SCRIPT_URL = (document.currentScript && document.currentScript.src) || location.href;

  // `at` is the column in the file; `work` the statistic his chances come from.
  var MARKETS = [
    { key: "pyd", chip: "Pass yards", name: "Passing yards", at: "passing_yards", work: "att", open: 225, limit: 599.5, step: 5, ladder: [175, 200, 225, 250, 275, 300] },
    { key: "att", chip: "Attempts", name: "Pass attempts", at: "attempts", work: "att", open: 30, limit: 99.5, step: 1, ladder: [25, 30, 35, 40] },
    { key: "cmp", chip: "Completions", name: "Completions", at: "completions", work: "att", open: 20, limit: 99.5, step: 1, ladder: [15, 18, 20, 22, 25] },
    { key: "rec", chip: "Receptions", name: "Receptions", at: "receptions", work: "tgt", open: 4, limit: 49.5, step: 1, ladder: [3, 4, 5, 6, 7] },
    { key: "wyd", chip: "Rec yards", name: "Receiving yards", at: "receiving_yards", work: "tgt", open: 50, limit: 399.5, step: 5, ladder: [25, 40, 50, 60, 75, 100] },
    { key: "ryd", chip: "Rush yards", name: "Rushing yards", at: "rushing_yards", work: "car", open: 50, limit: 399.5, step: 5, ladder: [25, 40, 50, 60, 75, 100] },
    { key: "car", chip: "Carries", name: "Carries", at: "carries", work: "car", open: 12, limit: 49.5, step: 1, ladder: [10, 12, 15, 18, 20] }
  ];
  // `by` is what a change in workload has to be, besides 30%: a game's worth of it. `regular` is what a game
  // needs for the list to call it a regular one.
  var WORK = { att: { at: "attempts", name: "Pass attempts", head: "Att", by: 5, regular: 20 }, car: { at: "carries", name: "Carries", head: "Car", by: 3, regular: 8 }, tgt: { at: "targets", name: "Targets", head: "Tgt", by: 2, regular: 4 } };
  // The order they are offered in, his own first: seven do not fit across a phone.
  var ORDER = { QB: ["pyd", "att", "cmp", "ryd", "car", "rec", "wyd"], RB: ["ryd", "car", "rec", "wyd", "pyd", "att", "cmp"], WR: ["wyd", "rec", "ryd", "car", "pyd", "att", "cmp"] };
  ORDER.TE = ORDER.WR;
  var WINDOWS = [[0, "Season"], [10, "Last 10"], [5, "Last 5"]];
  var LIMITED = 25, LOW = 30, MOVED = 15, NEEDS = 4;          // shares in points of the club's offensive snaps
  var OLD_MS = 36 * 3600 * 1000, KEEP_MS = 10 * 60 * 1000, SKEW_MS = 5 * 60 * 1000, FOUND = 12;
  var LIST_GAMES = 8, LIST_REGULAR = 6, TOP = 10;             // on the list: 8 games, and 6 of his last 8 regular ones
  // ALL PROPS (Ryan, 2026-12-30). A share of this season's games, in percent. The floor is in the level; the
  // ceiling only where `top` says so. 10 games, so that "last 10" is out of 10 for everybody on it.
  var LEVELS = {
    most: { name: "Most games", says: "70% to 85%", lo: 70, hi: 85, top: true },
    half: { name: "Half or more", says: "50% to under 70%", lo: 50, hi: 70 },
    under: { name: "Under half", says: "30% to under 50%", lo: 30, hi: 50 }
  };
  var ALL_GAMES = 10, ALL_CLUB = 5;                           // games on file, and games for the club he is on now
  var REGULAR = 17, LAST_BYE = 14, REGULAR_WEEKS = 18;
  // For the search. The file has each club's code and no name.
  var CLUBS = { ARI: "Arizona Cardinals", ATL: "Atlanta Falcons", BAL: "Baltimore Ravens", BUF: "Buffalo Bills", CAR: "Carolina Panthers", CHI: "Chicago Bears", CIN: "Cincinnati Bengals", CLE: "Cleveland Browns", DAL: "Dallas Cowboys", DEN: "Denver Broncos", DET: "Detroit Lions", GB: "Green Bay Packers", HOU: "Houston Texans", IND: "Indianapolis Colts", JAX: "Jacksonville Jaguars", KC: "Kansas City Chiefs", LA: "Los Angeles Rams LAR", LAC: "Los Angeles Chargers", LV: "Las Vegas Raiders", MIA: "Miami Dolphins", MIN: "Minnesota Vikings", NE: "New England Patriots", NO: "New Orleans Saints", NYG: "New York Giants", NYJ: "New York Jets", PHI: "Philadelphia Eagles", PIT: "Pittsburgh Steelers", SEA: "Seattle Seahawks", SF: "San Francisco 49ers", TB: "Tampa Bay Buccaneers", TEN: "Tennessee Titans", WAS: "Washington Commanders" };

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function plural(n, one) { return n + " " + one + (n === 1 ? "" : "s"); }
  function plain(s) { return String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/['’.]/g, "").replace(/[^a-z0-9]+/g, " ").trim(); }
  function market(key) { return MARKETS.filter(function (m) { return m.key === key; })[0]; }

  // ---------------------------------------------------------------- the season, read once
  function index(data) {
    if (!data || !Array.isArray(data.games) || !data.games.length || !data.players || !data.teams || !Array.isArray(data.fields) || data.season !== Math.floor(data.season)) throw new Error("not an NFL log file");
    var F = data.fields, clubs = {}, players = {}, passers = {};
    data.games.forEach(function (g) {
      [[g.a, g.h, g.as, false], [g.h, g.a, g.hs, true]].forEach(function (x) {
        clubs[x[0]] = clubs[x[0]] || {};
        if (clubs[x[0]][g.w]) throw new Error("a club with two games in one week");
        clubs[x[0]][g.w] = { week: g.w, club: x[0], opp: x[1], home: x[3], playoff: !!g.p, usable: !!x[2][1], whole: !!x[2][2] };
      });
    });
    Object.keys(data.players).forEach(function (id) {
      var x = data.players[id], p = players[id] = { id: id, name: x.n, pos: x.p, club: x.c, active: !!x.a, status: x.s, practice: x.w, reported: x.i, dropped: !!x.d, rows: {} };
      x.g.forEach(function (r) {
        var g = (clubs[r[1]] || {})[r[0]];
        if (!g) throw new Error("a row with no game");
        // Two games in one week cannot both be his, and the second must not quietly replace the first: the
        // week keeps its place and neither game's numbers.
        if (p.rows[r[0]]) { p.rows[r[0]] = { week: r[0], club: r[1], game: g, read: false }; return; }
        var row = p.rows[r[0]] = { week: r[0], club: r[1], game: g, read: r.length > 2 };
        F.forEach(function (f, i) { if (i > 1) row[f] = r[i] == null && f !== "share" ? 0 : r[i]; });        // played, credited with nothing: 0. A share nobody can read is not 0
        if (p.pos === "QB" && row.read) (passers[r[1] + r[0]] = passers[r[1] + r[0]] || []).push(row.off);
      });
    });
    Object.keys(players).forEach(function (id) { log(players[id], clubs, passers); });
    var list = Object.keys(players).map(function (id) { return players[id]; });
    list.forEach(function (p) { p.total = p.played.concat(p.playoffs).reduce(function (n, r) { return n + r.off; }, 0); });
    list.sort(function (a, b) { return b.total - a.total || (a.id < b.id ? -1 : 1); });
    return { data: data, clubs: clubs, players: players, list: list };
  }
  // Which clubs' games a week without him may have been his. Between two games for one club, that
  // club's. Across a move, both. After his last, that club's and the one he is on now.
  function clubsAt(p, week) {
    var weeks = Object.keys(p.rows).map(Number).sort(function (a, b) { return a - b; }), before = weeks.filter(function (w) { return w < week; }).pop(), after = weeks.filter(function (w) { return w > week; })[0], out = {};
    if (before != null) out[p.rows[before].club] = true;
    if (after != null) out[p.rows[after].club] = true;
    else if (p.club) out[p.club] = true;
    return Object.keys(out);
  }
  // His season, newest first: played, held out, not confirmed, or did not play.
  function log(p, clubs, passers) {
    var weeks = {}, first = Math.min.apply(null, Object.keys(p.rows).map(Number));
    p.unsure = [];
    Object.keys(p.rows).concat(p.club || []).forEach(function (k) { Object.keys(clubs[p.rows[k] ? p.rows[k].club : k] || {}).forEach(function (w) { weeks[w] = true; }); });
    p.log = [];
    Object.keys(weeks).map(Number).sort(function (a, b) { return b - a; }).forEach(function (w) {
      var r = p.rows[w];
      if (r) {
        r.kind = r.read ? "played" : "held";
        p.log.push(r);
        if (!r.read) p.unsure.push(r);
        return;
      }
      var at = clubsAt(p, w), games = at.map(function (c) { return (clubs[c] || {})[w]; }).filter(Boolean), open = games.filter(function (g) { return !g.usable || !g.whole; })[0];
      if (open) { var u = { week: w, club: open.club, game: open, kind: open.usable ? "unconfirmed" : "held" }; p.unsure.push(u); if (w > first) p.log.push(u); }
      // Before his first game nobody can say whose he was, and across a move nobody can say when it was.
      else if (w > first && at.length === 1 && games.length) p.log.push({ week: w, club: at[0], game: games[0], kind: "out" });
    });
    var played = p.log.filter(function (r) { return r.kind === "played"; });
    p.played = played.filter(function (r) { return !r.game.playoff; });
    p.playoffs = played.filter(function (r) { return r.game.playoff; });
    p.first = first;
    played.forEach(function (r) {
      var rest = played.filter(function (x) { return x !== r && x.share != null; }).map(function (x) { return x.share; }), usual = rest.length >= 3 ? median(rest) : null, words = [];
      if (!r.off) words.push(r.def ? "No offense" : "Special teams only");
      else {
        if (p.pos === "QB") { var most = Math.max.apply(null, passers[r.club + r.week]); if (r.off < most) words.push("Relief"); else if (passers[r.club + r.week].filter(function (n) { return n === most; }).length === 1) words.push("Most snaps"); }
        if (r.share != null && r.share < LIMITED && words[0] !== "Relief") words.push("Limited");
        if (r.share != null && usual != null && usual - r.share >= LOW) words.push("Low snaps for him, reason not known");
      }
      r.words = words;
    });
  }
  function median(list) { var s = list.slice().sort(function (a, b) { return a - b; }), n = s.length; return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2; }

  // ---------------------------------------------------------------- the counts
  function last(rows, n) { return n ? rows.slice(0, n) : rows; }
  function value(r, m) { return r[m.at]; }
  // A push is in the games and in neither side. N+ cannot push.
  function tally(rows, m, form, line) {
    var t = { hit: 0, equal: 0, games: rows.length };
    rows.forEach(function (r) {
      var v = value(r, m);
      if (form !== "atleast" && v === line) t.equal++;
      else if (form === "under" ? v < line : form === "over" ? v > line : v >= line) t.hit++;
    });
    return t;
  }
  function average(rows, at) {
    var known = rows.filter(function (r) { return r[at] != null; });
    return known.length ? known.reduce(function (n, r) { return n + r[at]; }, 0) / known.length : null;
  }
  // His last 5 beside every earlier game this season. Both are always shown; `moved` only adds the note.
  function change(p, work) {
    var now = p.played.slice(0, 5), then = p.played.slice(5), w = WORK[work];
    if (then.length < NEEDS) return null;
    var a = average(now, w.at), b = average(then, w.at), s = average(now, "share"), t = average(then, "share"), by = Math.abs(a - b);
    return { now: a, then: b, share: s, was: t, work: by >= w.by - 1e-9 && by >= 0.3 * b - 1e-9, snaps: s != null && t != null && Math.abs(s - t) >= MOVED - 1e-9, games: then.length };
  }

  // ---------------------------------------------------------------- a number, as typed or nothing
  function good(m, form, line) {
    return typeof line === "number" && line <= m.limit && (form === "atleast" ? line >= 1 && line % 1 === 0 : line >= 0.5 && (line * 2) % 1 === 0);
  }
  // Never rounded and never pulled back to the limit: 49.5 under N+ is not 50, and 700 is not 599.5.
  function readLine(m, form, text) {
    var s = String(text).trim().replace(",", ".");
    if (!/^\d{1,3}(\.\d{1,2})?$/.test(s)) return null;
    return good(m, form, Number(s)) ? Number(s) : null;
  }
  function wants(m, form) { return form === "atleast" ? "N+ takes a whole number, 1 to " + Math.floor(m.limit) + "." : "Over and Under take a whole or half number, 0.5 to " + m.limit + "."; }
  // Between over and N+ it keeps the games it wins on: over 49.5 is 50+, over 50 is 51+.
  function reform(line, from, to) { return to === "atleast" && from !== "atleast" ? Math.floor(line) + 1 : from === "atleast" && to !== "atleast" ? line - 0.5 : line; }
  function brief(form, line) { return form === "atleast" ? line + "+" : (form === "over" ? "Over " : "Under ") + line; }

  // ---------------------------------------------------------------- the games to come, off our own board
  var board = { games: [], failed: false };
  function setBoard(data) {
    var ins = (data && data.insights) || {};
    board = { failed: (ins.games_failed || []).indexOf("nfl") >= 0, games: (ins.games || []).filter(function (g) { return g && g.sport === "nfl" && g.home && g.away && /^\d{4}_\d\d_[A-Z]+_[A-Z]+$/.test(g.id) && !isNaN(Date.parse(g.start_utc)); }).map(function (g) {
      return { id: g.id, season: Number(g.id.slice(0, 4)), week: Number(g.id.slice(5, 7)), start: g.start_utc, away: g.away.abbr, home: g.home.abbr };
    }).sort(function (a, b) { return Date.parse(a.start) - Date.parse(b.start) || (a.id < b.id ? -1 : 1); }) };
  }
  // The id carries the season it belongs to, so a playoff game in January is still last year's. Week 1 of a new
  // one beside last season's file once ranked everybody for it (review of PR 119, 2026-12-30).
  function upcoming() { return board.games.filter(function (g) { return Date.parse(g.start) > Date.now() && (!model || g.season === model.data.season); }); }
  // Over: the board has moved on to a later season, or it is March.
  function over() {
    var season = model.data.season;
    return board.games.some(function (g) { return g.season > season; }) || Date.now() >= Date.UTC(season + 1, 2, 1, 5);
  }
  function nextGame(club) { return upcoming().filter(function (g) { return g.home === club || g.away === club; })[0] || null; }
  // THE GAME A MAN IS SHOWN FOR: the picked one where his club is in it, else his next. The board runs a week
  // ahead, so on a Saturday a club can have both Sunday's game and Thursday's on it, and an Out for the first
  // is not one for the second.
  function plays(p, g) { return !!(g && p.active && p.club && (g.home === p.club || g.away === p.club)); }
  function gameFor(p, g) { return plays(p, g) ? g : (p.active && nextGame(p.club)) || null; }
  function day(ms) { return new Date(ms).toLocaleDateString("en-US", { timeZone: "America/New_York", weekday: "short", month: "short", day: "numeric" }); }
  function clock(ms) { return new Date(ms).toLocaleTimeString("en-US", { timeZone: "America/New_York", hour: "numeric", minute: "2-digit" }).replace(/\s/g, " "); }
  function when(iso) { var t = Date.parse(iso); return (day(t) === day(Date.now()) ? "today" : day(t)) + ", " + clock(t); }
  function where(g) { return g.away + " at " + g.home + " · " + when(g.start); }
  // A CLUB'S GAME THAT NEVER ARRIVED looks like nothing at all: his counts are only one game short. Every
  // club plays each week but one, and all have had their week off by Week 14, so after that the number of
  // games before a week is known. Before it, one short may be the week off.
  function behind(club) {
    var g = nextGame(club), week = Math.min(g ? g.week : model.data.through, REGULAR_WEEKS + 1), have = model.clubs[club] || {}, n = 0, empty = [];
    for (var w = 1; w < week; w++) { if (have[w]) n++; else empty.push(w); }
    return { club: club, games: Math.max(0, (week > REGULAR_WEEKS ? REGULAR : week - 2) - n) || 0, empty: empty };
  }
  // Those that may have been his: of a club he was on, in a week he has no game of his own for. A former
  // club's game from after he left is nothing to him.
  function missing(p) {
    var clubs = {};
    Object.keys(p.rows).forEach(function (w) { clubs[p.rows[w].club] = true; });
    if (p.club) clubs[p.club] = true;
    return Object.keys(clubs).map(behind).filter(function (x) {
      x.weeks = x.empty.filter(function (w) { return !p.rows[w] && clubsAt(p, w).indexOf(x.club) >= 0; });
      return x.games && x.weeks.length;
    });
  }
  function unsettled(p) { return p.unsure.length + missing(p).reduce(function (n, x) { return n + Math.min(x.games, x.weeks.length); }, 0); }

  // ---------------------------------------------------------------- what is known about his next game
  function reportAge() {
    var t = Date.parse((model.data.files || {}).injuries || "");
    if (isNaN(t) || t > Date.now() + SKEW_MS) return { old: true, words: "The injury report file has no time that can be trusted, so nobody can say how old it is." };
    return { old: Date.now() - t > OLD_MS, words: "Injury report file from " + day(t) + ", " + clock(t) + "." };
  }
  // Over everything that finds a player: the list, the search and a game. Not a word when the season is over.
  function injuryNote() {
    if (over()) return "";
    var a = reportAge();
    return a.old ? '<div class="tk-check" role="status" data-ni-injury="old"><p><b>Injury news here may be out of date.</b> ' + esc(a.words) + " Look for later news before you use any of this.</p></div>"
      : '<p class="tk-note" data-ni-injury="new">' + esc(a.words) + " No mark does not mean he is playing.</p>";
  }
  // The daily read missed: what is here is good, and not today's. Mornings are left alone, because that is
  // when it is read.
  function readNote() {
    var now = new Date(), zone = { timeZone: "America/New_York" }, today = now.toLocaleDateString("en-CA", zone), hour = Number(now.toLocaleTimeString("en-GB", zone).slice(0, 2)) % 24, days = Math.round((Date.parse(today) - Date.parse(model.data.read)) / 864e5);
    if (over()) return '<div class="tk-check" role="status"><p><b>These are the ' + model.data.season + " season’s games, and that season is over.</b> Nothing here is about a game to come.</p></div>";
    return days > 1 || days === 1 && hour >= 12 || isNaN(days) ? '<div class="tk-check" role="status"><p><b>These files were last read ' + (isNaN(days) ? "at an unknown time" : esc(day(Date.parse(model.data.read + "T12:00:00Z")))) + ".</b> A later game or correction is not in the counts.</p></div>" : "";
  }
  // {warn, short, text}, for his next game or the one given. Not listed is never called healthy, and no
  // report is not "not listed".
  function health(p, game) {
    if (over()) return { warn: true, short: "", text: "From the " + model.data.season + " season, which is over. His club and his health now are not known here." };
    if (!p.club) return { warn: true, short: "Club not known", text: "The roster file does not give him one club, so no next game is shown." };
    if (!p.active) return { warn: true, short: "Not on an active roster", text: "He is not on a club’s active roster now, so no next game is shown." };
    var g = gameFor(p, game), team = model.data.teams[p.club] || {}, listed = p.reported !== undefined ? p.reported : p.practice !== undefined ? team.report : null, practice = p.practice ? ({ Full: "full practice", Limited: "limited practice", None: "did not practice" })[p.practice] : "", early = p.dropped ? " Today’s file no longer lists him, and does not say why." : "", late = reportAge().old ? " That file may be out of date." : "";
    if (!g) return { warn: false, short: "", text: board.failed ? "NFL games did not load in this update, so his next one is not known here." : "His next game is not on our board yet." };
    // His own line for this week comes first, whichever club wrote it.
    if (listed === g.week && p.status) return { warn: true, status: p.status, short: p.status, text: "Listed " + p.status + " for Week " + g.week + (practice ? ", " + practice : "") + "." + early + late };
    if (listed === g.week) return { warn: true, doubt: p.dropped, short: practice ? "On the report, " + practice : "On the report", text: "On the Week " + g.week + " report" + (practice ? ", " + practice : "") + ". No game status given." + early + late };
    if (team.report !== g.week) return { warn: true, short: "No Week " + g.week + " injury report yet", text: "No Week " + g.week + " injury report from " + p.club + " on file yet, so his status is not known." };
    if (team.lost) return { warn: true, doubt: true, short: "Injury status not certain", text: plural(team.lost, "entry").replace("entrys", "entries") + " on " + p.club + "’s Week " + g.week + " report cannot be matched to a player, so he may be on it." + late };
    return { warn: false, short: "", text: "Not listed on " + p.club + "’s Week " + g.week + " report. That does not confirm he is playing." + late };
  }

  // ---------------------------------------------------------------- who cleared it most often
  // For one statistic, ONE NUMBER FOR EVERYBODY, CHOSEN BY THE READER from a short row fixed beforehand
  // (`ladder`), never one picked for each man: that is what makes a share look high by choice. (All props,
  // below, does pick one for each man, and is the only place that may.) Neither the numbers, the bars nor the
  // order came from how often anything was cleared (Ryan, 2026-12-30: no tuning against hit rates).
  //
  // A man with any game that cannot be settled is left off, because it could be the one that puts him on or
  // moves him. He is still found by the search, with the reason.
  function settled(p) { return !unsettled(p); }
  // With a `game`, only its two clubs are looked at, before anybody is counted, ordered or placed.
  function compare(a, b) { return b.season.hit * a.season.games - a.season.hit * b.season.games || b.season.games - a.season.games || (a.p.id < b.p.id ? -1 : 1); }
  function rank(m, line, game) {
    var out = { list: [], check: [], few: 0, unsettled: 0, out: 0 }, w = WORK[m.work];
    model.list.forEach(function (p) {
      var g = gameFor(p, game), h = health(p, game);
      if (!g || game && g !== game) return;
      var regular = p.played.slice(0, LIST_GAMES).filter(function (r) { return r[w.at] >= w.regular; }).length;
      if (!settled(p)) { out.unsettled++; return; }
      if (p.played.length < LIST_GAMES || regular < LIST_REGULAR) { out.few++; return; }
      if (h.status === "Out") { out.out++; return; }
      var c = { p: p, game: g, season: tally(p.played, m, "atleast", line), l10: tally(last(p.played, 10), m, "atleast", line), l5: tally(last(p.played, 5), m, "atleast", line), post: tally(p.playoffs, m, "atleast", line), work: average(p.played, w.at), work5: average(last(p.played, 5), w.at) };
      out[h.status || h.doubt ? "check" : "list"].push(c);
    });
    out.list.sort(compare); out.check.sort(compare);
    // The same share of the same number of games is the same place.
    out.list.forEach(function (c, i) { var up = out.list[i - 1]; c.place = up && up.season.hit === c.season.hit && up.season.games === c.season.games ? up.place : i + 1; });
    return out;
  }

  // ---------------------------------------------------------------- all props
  // EACH MAN'S OWN NUMBER, here and nowhere else (Ryan changed his rule for this view alone, 2026-12-30). One
  // common number a statistic cannot be used across seven: the easiest one wins, and the list fills with
  // numbers nearly everybody clears. What it costs is said on the page: a number picked by past results can
  // overstate how steady he will be, nothing here has been validated, and shares close together mean very little.
  //
  // THE ORDER IS THE SHARE ITSELF (Ryan's choice). Games cleared less games missed was turned down because
  // under half it prefers FEWER games: 3 of 10 (-4) came before 6 of 17 (-5). Known and accepted: 17 games
  // can show 11/17 under 70% and 13 can show 9/13, so a full season is often placed below a shorter one.
  function reaches(t, lo) { return t.games > 0 && t.hit * 100 >= lo * t.games; }
  function inLevel(t, L) { return reaches(t, L.lo) && (L.top ? t.hit * 100 <= L.hi * t.games : t.hit * 100 < L.hi * t.games); }
  function regulars(p, m) { var w = WORK[m.work]; return p.played.slice(0, LIST_GAMES).filter(function (r) { return r[w.at] >= w.regular; }).length; }
  // The highest number whose share of the season is inside the level, the row's smallest left out. His last
  // 10 must then reach the level's floor, and a lower number is not tried when they do not.
  function pick(p, m, L) {
    var n = m.ladder.slice(1).filter(function (x) { return inLevel(tally(p.played, m, "atleast", x), L); }).pop();
    if (n == null) return null;
    var c = { p: p, m: m, line: n, season: tally(p.played, m, "atleast", n), l10: tally(last(p.played, 10), m, "atleast", n), l5: tally(last(p.played, 5), m, "atleast", n) };
    return reaches(c.l10, L.lo) ? c : null;
  }
  // Season share, more games, last 10, last 5. As whole numbers, never as rounded shares. The last two
  // are out of 10 and out of 5 for everybody here.
  function better(a, b) { return b.season.hit * a.season.games - a.season.hit * b.season.games || b.season.games - a.season.games || b.l10.hit - a.l10.hit || b.l5.hit - a.l5.hit; }
  // What to look at before anything else about him, or nothing. The files never say why a man sat out or
  // came off, and WEEK 18 GETS NO PASS: that a man was only rested cannot be known from them (Ryan).
  //
  // THE PLAYOFFS COUNT HERE AND NOWHERE ELSE (Ryan, 2026-12-30). `p.log` has them, so his club's latest game
  // and the last one he played may be playoff games. `p.played` has not, and the number, the order, the
  // windows, the workload bar and `change` all come from that.
  //
  // `seen` is the last game he played. With no snap on offense in it he is not ranked: one such game takes
  // only 13 points off a 65% man's last 5, under MOVED, so nothing else said a word (review of PR 122). It is
  // also what keeps a special teams outing from clearing a game missed the week before.
  function weekOf(r) { return "Week " + r.week + (r.game.playoff ? " (playoffs)" : ""); }
  function doubts(c, h) {
    var p = c.p, w = WORK[c.m.work], now = p.log[0], seen = p.log.filter(function (r) { return r.kind === "played"; })[0], d = change(p, c.m.work), out = [], here = p.played.filter(function (r) { return r.club === p.club; }).length;
    if (h.status || h.doubt) out.push(h.short);
    if (now.kind === "out") out.push("Did not play in " + p.club + "’s latest game, " + weekOf(now) + ". The files do not say why");
    if (!seen.off) out.push("No offensive snaps in the last game he played, " + weekOf(seen) + ". The files do not say why");
    // "Relief" is set only where another quarterback of his club has more snaps on file for that game.
    else if (seen.words.indexOf("Relief") >= 0) out.push("Another quarterback played more in the last game he played, " + weekOf(seen) + ". The files do not say why");
    if (here < ALL_CLUB) out.push("Only " + plural(here, "game") + " for " + p.club);
    if (d && d.work && d.now < d.then) out.push(w.name + " down: " + one(d.now) + " in his last\u00a05, " + one(d.then) + " before");
    if (d && d.snaps && d.share < d.was) out.push("Offense snaps down: " + pct(d.share) + " in his last\u00a05, " + pct(d.was) + " before");
    return out;
  }
  // One row a man: his best by the same order, then the statistics' own order. `none` had no number at this level.
  function rankAll(level, game) {
    var L = LEVELS[level], out = { list: [], check: [], few: 0, unsettled: 0, out: 0, none: 0 };
    model.list.forEach(function (p) {
      var g = gameFor(p, game), h = health(p, game);
      if (!g || game && g !== game) return;
      if (!settled(p)) { out.unsettled++; return; }
      var able = p.played.length < ALL_GAMES ? [] : MARKETS.filter(function (m) { return regulars(p, m) >= LIST_REGULAR; });
      if (!able.length) { out.few++; return; }
      if (h.status === "Out") { out.out++; return; }
      var c = able.map(function (m) { return pick(p, m, L); }).filter(Boolean).sort(function (a, b) { return better(a, b) || MARKETS.indexOf(a.m) - MARKETS.indexOf(b.m); })[0];
      if (!c) { out.none++; return; }
      var w = WORK[c.m.work];
      Object.assign(c, { game: g, post: tally(p.playoffs, c.m, "atleast", c.line), work: average(p.played, w.at), work5: average(last(p.played, 5), w.at), why: doubts(c, h) });
      out[c.why.length ? "check" : "list"].push(c);
    });
    function order(a, b) { return better(a, b) || Date.parse(a.game.start) - Date.parse(b.game.start) || (a.p.id < b.p.id ? -1 : 1); }
    out.list.sort(order); out.check.sort(order);
    out.list.forEach(function (c, i) { var up = out.list[i - 1]; c.place = up && !better(up, c) ? up.place : i + 1; });
    return out;
  }

  // ---------------------------------------------------------------- drawing
  var model = null, failed = false, busy = false, at = 0, host = null, painted = {}, visits = [], panel = null, league = "nba", scroll = 0, coming = "";
  // `game` is the picked game itself, or null for all of them. `gone` says why one was dropped.
  var ui = { query: "", game: null, gone: "", everybody: false, how: false, kept: {}, stat: "", level: "half", line: {}, more: false };
  // It opens on All props. Before anybody has the games for that (about Week 11), on the first statistic.
  function view() { return ui.stat || (model.list.some(function (p) { return p.played.length >= ALL_GAMES; }) ? "all" : MARKETS[0].key); }
  function shown() { return !!(host && host.isConnected); }
  function part(k) { return host.querySelector('[data-ni-part="' + k + '"]'); }
  function paint(k, html, same) {
    var el = part(k), sig = same == null ? html : same;
    if (painted[k] === sig) return;
    painted[k] = sig;
    var chips = el.querySelector(".tk-i-chips"), left = chips ? chips.scrollLeft : 0, was = chips && pressed(chips);
    el.innerHTML = html;
    if (!(chips = el.querySelector(".tk-i-chips"))) return;
    chips.scrollLeft = left;
    // A row drawn anew starts at its left edge, and 16 games do not fit: the one that is on must be seen.
    var on = pressed(chips);
    if (!on || was && was.getAttribute("data-arg") === on.getAttribute("data-arg")) return;
    var a = chips.getBoundingClientRect(), b = on.getBoundingClientRect();
    if (b.left < a.left) chips.scrollLeft -= a.left - b.left;
    else if (b.right > a.right) chips.scrollLeft += Math.min(b.right - a.right + 24, b.left - a.left);
  }
  function pressed(chips) { return chips.querySelector('[aria-pressed="true"]'); }
  function mark(club) {
    var path = ((model && model.data.teams[club]) || {}).logo;
    return /^assets\/logos\/nfl\/[\w.-]+\.png$/.test(path || "") ? '<img class="club-mark" alt="" loading="lazy" src="' + path + '">' : '<span class="tk-i-club">' + esc(club || "–") + "</span>";
  }
  function button(act, words, cls, arg) { return '<button type="button" class="' + cls + '" data-ni="' + act + '"' + (arg == null ? "" : ' data-arg="' + esc(arg) + '"') + ">" + words + "</button>"; }

  function search(query, clubs) {
    var words = plain(query).split(" ").filter(Boolean);
    return model.list.filter(function (p) {
      if (clubs && (clubs.indexOf(p.club) < 0 || !p.active)) return false;
      var hay = " " + plain(p.name) + " " + plain(p.club + " " + (CLUBS[p.club] || ""));
      return words.every(function (w) { return hay.indexOf(" " + w) >= 0; });
    });
  }
  function count(p) { return plural(p.played.length, "game") + (over() ? " in " + model.data.season : "") + (p.playoffs.length ? " and " + p.playoffs.length + " in the playoffs" : ""); }
  function foundRow(p) {
    var g = gameFor(p, ui.game), h = health(p, g), open = unsettled(p);
    return '<li><button type="button" class="tk-i-open" data-ni="open" data-arg="' + esc(p.id + "|||" + (g ? g.id : "")) + '">' + mark(p.club) + '<span class="tk-i-main"><span class="tk-i-who"><b>' + esc(p.name) + "</b> <small>" + esc(p.pos + (p.club ? " · " + p.club : "")) + "</small></span>" +
      '<span class="ni-sub">' + esc((g ? where(g) + " · " : "") + count(p)) + "</span>" + (h.warn && h.short ? '<span class="tk-i-why">' + esc(h.short) + "</span>" : "") + (open ? '<span class="tk-i-why">' + plural(open, "game") + " not settled</span>" : "") + "</span></button></li>";
  }
  function share(t) { return t.hit + "/" + t.games; }
  function rankRow(c, m) {
    var p = c.p, h = health(p, c.game), w = WORK[m.work], n = c.line || ui.line[m.key], why = (h.warn && (!c.why || c.why.indexOf(h.short) < 0) ? [h.short] : []).concat(c.why || []).join(". "), d = c.why && change(p, m.work);
    return '<li><button type="button" class="tk-i-open" data-ni="open" data-arg="' + esc(p.id + "|" + m.key + "|" + n + "|" + c.game.id) + '"><span class="tk-i-no">' + (c.place || "") + "</span>" + mark(p.club) + '<span class="tk-i-main"><span class="tk-i-who"><b>' + esc(p.name) + "</b> <small>" + esc(where(c.game)) + "</small></span>" + (c.line ? '<span class="tk-i-num">' + esc(n + "+ " + m.name.toLowerCase()) + "</span>" : "") + '<span class="tk-i-counts"><span><b>' + share(c.season) + "</b> season</span> <span><b>" + share(c.l10) + "</b> L10</span> <span><b>" + share(c.l5) + "</b> L5</span></span>" +
      '<span class="ni-sub">' + esc(w.name + " " + one(c.work) + " a game, " + one(c.work5) + " in his last\u00a05" + (c.post.games ? " · Playoffs, apart " + share(c.post) : "")) + "</span>" +
      (d && d.work && d.now > d.then ? '<span class="ni-sub">' + esc(w.name + " up: " + one(d.then) + " before his last\u00a05") + "</span>" : "") + (why ? '<span class="tk-i-why">' + esc(why) + "</span>" : "") + "</span></button></li>";
  }
  function chips(name, act, list, on) {
    return '<div class="tk-i-chips" role="group" aria-label="' + name + '">' + list.map(function (x) { return '<button type="button" data-ni="' + act + '" data-arg="' + esc(x[0]) + '" aria-pressed="' + (x[0] === on) + '">' + esc(x[1]) + "</button>"; }).join("") + "</div>";
  }
  function stats(on) { return chips("Statistic", "stat", [["all", "All props"]].concat(MARKETS.map(function (m) { return [m.key, m.chip]; })), on); }
  function match(g) { return g.away + " at " + g.home; }
  // As the NBA's chips say it: the day unless it is today, and the time. A morning game keeps its AM.
  function kickoff(g) {
    var F = SP.picks.frame, d = F.day(Date.parse(g.start));
    return (d === F.day(Date.now()) ? "" : F.dayLabel(d) + " ") + clock(Date.parse(g.start)).replace(/ PM$/, "");
  }
  // Why a game he picked or opened is no longer one to come. Once a game was seen to leave the board, its old
  // time going by does not mean that it was played.
  function whyGone(g) {
    var here = board.games.some(function (x) { return x.id === g.id; }), past = Date.parse(g.start) <= Date.now();
    if (!here && !past && !board.failed) g.off = true;
    return match(g) + (!here && g.off ? " is no longer on the board." : past ? " has started." : board.failed ? " is not in this update." : " is no longer on the board.");
  }
  // A PICKED GAME THAT HAS KICKED OFF OR LEFT THE BOARD goes back to all games, and says so: everybody under
  // it has just changed. One that was moved is the same game at its new time.
  function settleGame(games) {
    if (!ui.game) return;
    var was = ui.game;
    ui.game = games.filter(function (g) { return g.id === was.id; })[0] || null;
    if (ui.game) return;
    ui.more = ui.everybody = false;
    ui.gone = whyGone(was) + (games.length ? " These are all the games to come." : "");
  }
  function gamesHtml(games) {
    return (games.length ? chips("Game", "game", [["", "All games"]].concat(games.map(function (g) { return [g.id, match(g) + " " + kickoff(g)]; })), ui.game ? ui.game.id : "") : "") +
      (ui.gone ? '<p class="tk-note is-warn" role="status" data-ni-gone>' + esc(ui.gone) + "</p>" : "");
  }
  // Everybody on the two clubs, listed above or not, with the reason where one is known.
  function everybodyHtml(g) {
    var men = search("", [g.away, g.home]);
    return '<details class="tk-more ni-all"' + (ui.everybody ? " open" : "") + "><summary>" + (men.length === 1 ? "The 1 player" : "All " + men.length + " players") + " in " + esc(match(g)) + '</summary><p class="tk-note">Listed above or not. Most snaps on offense first.</p><ul class="tk-i-found">' + men.map(foundRow).join("") + "</ul></details>";
  }
  function headHtml() { return ui.game ? '<h3 class="tk-h">' + esc(where(ui.game)) + "</h3>" : ""; }
  function compared(n) { return plural(n, "player") + (ui.game ? " in this game" : "") + " compared, each with "; }
  function restHtml() { return ui.game ? " Everybody in this game is at the end of this list." : " Search finds anybody."; }
  function moreHtml(list, show) { return show.length < list.length ? button("more", "Show " + (list.length - show.length) + " more", "tk-btn tk-i-more") : ""; }
  function allHtml() {
    var L = LEVELS[ui.level], r = rankAll(ui.level, ui.game), show = ui.more ? r.list : r.list.slice(0, TOP), n = r.list.length + r.check.length + r.none;
    var left = [r.few ? r.few + " with too few games or too little of the ball" : "", r.unsettled ? r.unsettled + " with a game that is not settled" : "", r.out ? r.out + " listed Out" : "", r.none ? r.none + " with no number of ours at this level" : ""].filter(Boolean);
    function row(c) { return rankRow(c, c.m); }
    return stats("all") + '<p class="tk-i-lab" id="niLevel">How often he reached his number this season</p><div class="tk-i-levels" role="group" aria-labelledby="niLevel">' + Object.keys(LEVELS).map(function (k) { return '<button type="button" data-ni="level" data-arg="' + k + '" aria-pressed="' + (k === ui.level) + '">' + LEVELS[k].name + "<small>" + LEVELS[k].says + "</small></button>"; }).join("") + "</div>" +
      (ui.level === "under" ? '<p class="tk-note" data-ni-under><b>Under half does not mean the Under.</b> Each number is still that many or more, and he reached it in fewer than half of his past games.</p>' : "") + headHtml() +
      (r.list.length ? '<p class="tk-note">Each player’s own number, picked from his past games. Highest season share first. Not a chance for this game.</p><ol class="tk-i-list">' + show.map(row).join("") + "</ol>" + moreHtml(r.list, show)
        : '<p class="tk-wait">Nobody ' + (ui.game ? "in this game" : "with a game to come") + ' has a number he reached in ' + L.says + " of his games, with nothing to check first.</p>") +
      (r.check.length ? '<h3 class="tk-h">Check first</h3><p class="tk-note">The same rule, with something to look at before you use it. They have no place above.</p><ol class="tk-i-list">' + r.check.map(row).join("") + "</ol>" : "") +
      '<p class="tk-note" data-ni-left>' + compared(n) + ALL_GAMES + " or more games and a regular share of the ball." + (left.length ? " Not listed: " + left.join(", ") + "." : "") + restHtml() + "</p>" +
      '<p class="tk-note">These thresholds were selected using past results, which can overstate future consistency. NFL performance has not been independently validated. Over 16 games, luck alone can move a share by about 12 points either way, so places close together mean very little. These numbers are ours, not DraftKings’ lines.</p>';
  }
  function rankHtml() {
    if (!upcoming().length) return "";
    if (view() === "all") return allHtml();
    var m = market(view()), line = ui.line[m.key] = ui.line[m.key] || m.open, r = rank(m, line, ui.game), w = WORK[m.work], show = ui.more ? r.list : r.list.slice(0, TOP), n = r.list.length + r.check.length;
    var left = [r.few ? r.few + " with too few games or too little of the ball" : "", r.unsettled ? r.unsettled + " with a game that is not settled" : "", r.out ? r.out + " listed Out" : ""].filter(Boolean);
    return stats(m.key) + '<div class="ni-ladder" role="group" aria-label="Number, the same for everybody">' + m.ladder.map(function (x) { return '<button type="button" data-ni="line" data-arg="' + x + '" aria-pressed="' + (x === line) + '">' + x + "+</button>"; }).join("") + "</div>" + headHtml() +
      (r.list.length ? '<p class="tk-note">Share of ' + model.data.season + ' regular season games with ' + line + "+ " + m.name.toLowerCase() + ', highest first. Past games. Not a chance for this game.</p><ol class="tk-i-list">' + show.map(function (c) { return rankRow(c, m); }).join("") + "</ol>" + moreHtml(r.list, show)
        : '<p class="tk-wait">Nobody ' + (ui.game ? "in this game" : "with a game to come") + ' can be listed for this statistic.</p>') +
      (r.check.length ? '<h3 class="tk-h">Check first</h3><p class="tk-note">Listed Questionable or Doubtful, or the report leaves a doubt about them, so they have no place above.</p><ol class="tk-i-list">' + r.check.map(function (c) { return rankRow(c, m); }).join("") + "</ol>" : "") +
      '<p class="tk-note" data-ni-left>' + compared(n) + LIST_GAMES + " or more games and " + w.regular + " or more " + w.name.toLowerCase() + " in at least " + LIST_REGULAR + " of his last " + LIST_GAMES + "." + (left.length ? " Left out: " + left.join(", ") + "." : "") + restHtml() + "</p>" +
      '<p class="tk-note">Over 16 games, luck alone can move a share by about 12 points either way, so places close together mean very little. These numbers are ours, not DraftKings’ lines.</p>';
  }
  // SEARCH LOOKS AT EVERYBODY, whatever game is picked, as on the NBA's page: held to one game it said "nobody
  // matches" of a man who was two taps away. The picked game's own come first, and it is there again when the
  // search is cleared.
  function findHtml(games, asking) {
    if (!asking) {
      return rankHtml() + (ui.game ? everybodyHtml(ui.game) : games.length ? "" : '<p class="tk-wait">' + (board.failed ? "NFL games did not load in this update. There may still be some." : over() ? "No game of the " + model.data.season + " season is still to come." : "No NFL game still to come on the current board.") + " You can still search anybody.</p>");
    }
    var g = ui.game, hits = search(ui.query), all = ui.all || hits.length <= FOUND, first = g ? hits.filter(function (p) { return plays(p, g); }) : [];
    hits = first.concat(hits.filter(function (p) { return first.indexOf(p) < 0; }));
    return (g ? '<p class="tk-note" data-ni-wide>Search looks at every game. Clear it to go back to ' + esc(match(g)) + ".</p>" : "") +
      (hits.length ? '<p class="tk-note" role="status">' + plural(hits.length, "player") + (first.length && first.length < hits.length ? ", " + esc(match(g)) + " first, then most snaps on offense." : ", most snaps on offense first.") + '</p><ul class="tk-i-found">' + (all ? hits : hits.slice(0, FOUND)).map(foundRow).join("") + "</ul>" + (all ? "" : button("all", "Show " + (hits.length - FOUND) + " more", "tk-btn tk-i-more"))
      : '<p class="tk-wait" role="status">Nobody matches “' + esc(ui.query) + "”. Only quarterbacks, running backs, receivers and tight ends with a game on file this season are here.</p>");
  }
  function footHtml() {
    var d = model.data, c = d.credit || {}, read = d.read === new Date().toLocaleDateString("en-CA", { timeZone: "America/New_York" });
    function link(url, words) { return /^https:\/\/(github\.com|creativecommons\.org)\//.test(url || "") ? '<a href="' + esc(url) + '" target="_blank" rel="noopener">' + words + "</a>" : words; }
    return '<p class="tk-note">The ' + d.season + " season, games on file through Week " + d.through + ". Files read " + (read ? "today" : esc(day(Date.parse(d.read + "T12:00:00Z")))) + '.</p><details class="tk-more ni-how"' + (ui.how ? " open" : "") + "><summary>What this counts</summary><dl>" + [
      ["A game", "is any one he was on the field for, special teams included. On the field with nothing to show for it counts as 0. Nothing is left out to change a count."],
      ["Left out", "a club’s game is held out for everybody on it when its snap counts, its players’ statistics and its totals do not agree. The page names it. This is a consistency check on one source, and a man listed for a snap or two too few could go unseen."],
      ["Not confirmed", "means his club’s special teams list looks short, so nobody can say he did not play."],
      ["Low snaps", "is 30 points or more under his usual share of the offense. The files do not say why, and they do not mark a man who left early."],
      ["All props", "gives each player one number of his own: the highest in our steps that he reached in the share of games you chose, if his last 10 reach the lower end of it too. Each step row’s smallest number is left out. The statistic with his highest share is his one row. Players in one game tend to rise and fall together. The numbers were selected using past results, which can overstate future consistency, and NFL performance has not been independently validated."],
      ["Check first, in All props", "is for an injury listing, less work or fewer snaps in his last 5, his club’s latest game missed, no snaps on offense in the last game he played, another quarterback with more snaps in it, or fewer than " + ALL_CLUB + " games for his club."],
      ["Week 18", "counts like any other week. Some clubs rest players then. The files do not say who was rested and who was hurt, so nobody is excused for it."],
      ["Playoffs", "are always apart from the season, and in no other count. All props looks at the latest one for Check first only: whether he played, and whether he was on offense. It never changes his number, his counts or his place."],
      ["Injuries", "come from the league’s report. It does not list who is inactive on game day, so check before you bet."],
      ["What it is not", "a forecast, a chance or a reason to bet. There are no odds here."]
    ].map(function (x) { return "<dt>" + x[0] + "</dt><dd>" + x[1] + "</dd>"; }).join("") + '</dl></details><p class="tk-note">' + esc(c.text || "Data: nflverse") + ". " + link(c.source, "Source") + " · " + link(c.license, "License") + "</p>";
  }

  // ---------------------------------------------------------------- one player
  function weeksOf(list) { return "Week" + (list.length > 1 ? "s " : " ") + list.map(function (r) { return r.week; }).sort(function (a, b) { return a - b; }).join(", "); }
  function warnings(p) {
    var held = p.unsure.filter(function (r) { return r.kind === "held"; }), un = p.unsure.filter(function (r) { return r.kind === "unconfirmed"; }), out = [];
    if (held.length) out.push(weeksOf(held) + (held.length > 1 ? " are" : " is") + " held out, because the files do not agree. The counts may be missing " + (held.length > 1 ? "them." : "it."));
    if (un.length) out.push(weeksOf(un) + ": not confirmed that he did not play, so the counts may be short.");
    missing(p).forEach(function (x) {
      out.push(plural(x.games, "game") + " of " + x.club + "’s" + (x.club !== p.club ? ", a former club," : "") + (x.games > 1 ? " are" : " is") + " not on file (Week " + x.weeks.join(" or ") + "), so his counts may be short.");
    });
    return out.length ? '<div class="tk-check" role="status">' + out.map(function (x) { return "<p>" + esc(x) + "</p>"; }).join("") + "</div>" : "";
  }
  function pct(x) { return x == null ? "–" : Math.round(x) + "%"; }
  function one(x) { return x == null ? "–" : (Math.round(x * 10) / 10).toFixed(1); }
  // A PLAYER'S PAGE IS FOR THE GAME IT WAS OPENED FOR, UNTIL HE TAPS ANOTHER. It fell back to the club's next one
  // by itself: at kickoff the page took on the later game's status, and when the later game left the board the
  // earlier one's Out (review of PR 123, 2026-12-31). So a page whose game is gone says so and has no status at
  // all. One that was moved is the same game. Opened with no game to come, it takes the first there is, once.
  function panelGame(p) {
    var games = upcoming(), was = panel.game;
    if (!was) return (panel.game = gameFor(p));
    var g = games.filter(function (x) { return x.id === was.id; })[0];
    if (g) panel.game = g;
    return g && plays(p, g) ? g : null;
  }
  function goneHtml(p) {
    var was = panel.game, on = upcoming().some(function (g) { return g.id === was.id; }), others = upcoming().filter(function (g) { return g.id !== was.id && plays(p, g); });
    return '<div class="tk-check" role="status" data-ni-lost><p><b>' + esc(on ? "He is no longer on the active roster of either club in " + match(was) + "." : whyGone(was)) + "</b> This page was opened for that game, so no injury status is shown. His past games are below.</p></div>" +
      others.map(function (g) { return button("other", "Open him for " + esc(where(g)), "tk-btn ni-other", g.id); }).join("");
  }
  function panelHtml() {
    var p = model.players[panel.id], m = market(panel.market), w = WORK[m.work], line = readLine(m, panel.form, panel.text), g = panelGame(p), lost = !g && !!panel.game && !over(), h = health(p, g), age = reportAge();
    paint("head", '<button type="button" class="tk-link tk-i-back" data-ni="back">‹ All players</button><div class="tk-i-id">' + mark(p.club) + "<div><h2>" + esc(p.name) + "</h2><p>" + esc(p.pos + (p.club ? " · " + p.club : "") + (g ? " · " + where(g) : "")) + "</p></div></div>" + (lost ? goneHtml(p) : '<p class="tk-note' + (h.warn ? " is-warn" : "") + '">' + esc(h.text) + "</p>" +
      (!over() ? '<p class="tk-note' + (age.old ? " is-warn" : "") + '">' + esc(age.words) + (age.old ? " It may be out of date. Look for later news." : "") + " Who is inactive on the day is not known here.</p>" : "")) + warnings(p));
    paint("set", '<div class="tk-i-chips" role="group" aria-label="Statistic">' + ORDER[p.pos].map(market).map(function (x) { return '<button type="button" data-ni="market" data-arg="' + x.key + '" aria-pressed="' + (x === m) + '">' + x.chip + "</button>"; }).join("") + '</div><div class="tk-edit"><div class="tk-seg" role="group" aria-label="Kind">' + [["atleast", "N+"], ["over", "Over"], ["under", "Under"]].map(function (f) {
      return '<button type="button" data-ni="form" data-arg="' + f[0] + '" aria-pressed="' + (panel.form === f[0]) + '">' + f[1] + "</button>";
    }).join("") + '</div><div class="tk-step"><button type="button" class="tk-btn" data-ni="step" data-arg="-1" aria-label="Lower by ' + m.step + '">−</button><input type="text" inputmode="decimal" autocomplete="off" data-ni-in="line" aria-label="' + m.name + '" aria-describedby="niWants"><button type="button" class="tk-btn" data-ni="step" data-arg="1" aria-label="Raise by ' + m.step + '">+</button></div></div><p class="tk-note is-warn" id="niWants" role="status"></p>',
      JSON.stringify([panel.id, panel.market, panel.form]));
    var box = part("set").querySelector("input");
    if (box.value !== panel.text) box.value = panel.text;
    box.setAttribute("aria-invalid", String(line == null));
    part("set").querySelector("#niWants").textContent = line == null ? "Nothing is counted. " + wants(m, panel.form) : "";
    [].forEach.call(part("set").querySelectorAll('[data-ni="step"]'), function (b) { b.disabled = line == null || !good(m, panel.form, line + m.step * Number(b.getAttribute("data-arg"))); });

    var cells = WINDOWS.map(function (x) { return last(p.played, x[0]); }), counts = line == null ? null : cells.map(function (r) { return tally(r, m, panel.form, line); }), push = counts && panel.form !== "atleast" && line % 1 === 0, c = change(p, m.work);
    function tr(words, list, cls) { return "<tr" + (cls ? ' class="' + cls + '"' : "") + '><th scope="row">' + words + "</th>" + list.map(function (x) { return "<td>" + x + "</td>"; }).join("") + "</tr>"; }
    function some(t) { return t.games ? share(t) : "–"; }
    var after = p.playoffs.length ? '<p class="ni-post"><b>Playoffs, apart</b> ' + (line == null ? "–" : (function (t) { return esc(brief(panel.form, line)) + " in " + t.hit + " of " + t.games + (t.equal ? ", " + plural(t.equal, "push").replace("pushs", "pushes") : ""); })(tally(p.playoffs, m, panel.form, line))) + "</p>" : "";
    paint("counts", '<table class="tk-i-table"><thead><tr><th scope="col">' + m.name + "</th>" + WINDOWS.map(function (x) { return '<th scope="col">' + x[1] + "</th>"; }).join("") + "</tr></thead><tbody>" +
      tr(line == null ? "–" : brief(panel.form, line), counts ? counts.map(some) : ["–", "–", "–"], "is-on") + (push ? tr("Exactly " + line + " <small>push</small>", counts.map(function (t) { return t.games ? t.equal : "–"; }), "is-push") : "") +
      tr(w.name + " <small>a game</small>", cells.map(function (r) { return one(average(r, w.at)); }), "ni-work") + tr("Offense snaps", cells.map(function (r) { return pct(average(r, "share")); }), "ni-work") + "</tbody></table>" + after +
      '<p class="tk-note">' + (push ? "A push is neither over nor under, and it is in the number of games. " : "") + (p.playoffs.length ? "The table is the regular season. " : "") + "Past games of the " + model.data.season + " season. Not a chance for this game.</p>" +
      (c ? '<div class="ni-change' + (c.work || c.snaps ? " is-moved" : "") + '">' + (c.work || c.snaps ? "<b>His " + (c.work && c.snaps ? "workload and snaps" : c.work ? "workload" : "snaps") + " changed</b>" : "") + "<span>" + w.name + " " + one(c.now) + " in his last 5, " + one(c.then) + " before.</span><span>Offense snaps " + pct(c.share) + " in his last 5, " + pct(c.was) + " before.</span></div>"
        : p.played.length ? '<p class="tk-note">Too few games to compare his last 5 with the ones before.</p>' : ""));

    var both = m.work !== m.key;
    paint("log", '<h3 class="tk-h">' + model.data.season + ' season, game by game</h3><table class="ni-log"><thead><tr><th scope="col">Week</th><th scope="col">Game</th><th scope="col">' + m.chip + "</th>" + (both ? '<th scope="col">' + w.head + "</th>" : "") + '<th scope="col">Snaps</th></tr></thead><tbody>' + p.log.map(function (r) {
      var head = '<th scope="row">' + r.week + "</th><td>" + esc((r.game.home ? "vs " : "at ") + r.game.opp) + (r.club !== p.club ? " <small>for " + esc(r.club) + "</small>" : "") + "</td>", span = both ? 3 : 2;
      if (r.kind !== "played") return '<tr class="is-off">' + head + '<td colspan="' + span + '">' + { held: "Held out", unconfirmed: "Not confirmed", out: "Did not play" }[r.kind] + "</td></tr>";
      var v = value(r, m), t = line == null ? null : tally([r], m, panel.form, line), words = (r.game.playoff ? ["Playoffs"] : []).concat(r.words);
      return "<tr" + (t && t.hit ? ' class="is-hit"' : "") + ">" + head + "<td><b>" + v + "</b>" + (t && t.hit ? '<span class="sr-only"> cleared</span>' : t && t.equal ? " <small>push</small>" : "") + "</td>" + (both ? "<td>" + r[w.at] + "</td>" : "") + "<td>" + pct(r.share) + "</td></tr>" +
        (words.length ? '<tr class="ni-words"><td></td><td colspan="' + (span + 1) + '">' + words.join(" · ") + "</td></tr>" : "");
    }).join("") + "</tbody></table>" + (p.first > 1 ? '<p class="tk-note">His first game on file is Week ' + p.first + ". Nothing is said here about the weeks before it.</p>" : "") + '<p class="tk-note">Bright means it cleared your number.</p>');
  }

  function draw() {
    if (!shown()) return;
    var ready = !!model;
    paint("stop", ready ? (failed ? '<p class="tk-note is-warn">The NFL games could not be read again. These are from the last time they were.</p>' : "") : failed ? '<div class="tk-check" role="status"><p><b>The NFL games did not load.</b> Nothing can be counted without them.</p>' + button("read", busy ? "Reading…" : "Try again", "tk-btn") + "</div>" : '<p class="tk-wait" role="status">Reading this season’s NFL games…</p>');
    host.querySelector("[data-ni-browse]").hidden = !ready || !!panel;
    host.querySelector("[data-ni-one]").hidden = !ready || !panel;
    if (!ready) return;
    paint("foot", footHtml());
    paint("note", readNote() + (panel ? "" : injuryNote()));
    if (panel) { panelHtml(); return; }
    paint("find", '<input type="search" class="tk-i-find" data-ni-in="query" placeholder="Search a player or a team" aria-label="Search a player or a team" autocomplete="off" autocorrect="off" spellcheck="false">', "find");
    var box = part("find").querySelector("input");
    if (box.value !== ui.query) box.value = ui.query;
    var games = upcoming(), asking = !!plain(ui.query);
    settleGame(games);
    paint("games", asking ? "" : gamesHtml(games));
    paint("list", findHtml(games, asking));
  }
  function read(asked) {
    if (busy || !asked && model && !failed && Date.now() - at < KEEP_MS) return;
    busy = true;
    fetch(new URL("../nfl_player_logs.json", SCRIPT_URL).href, { cache: "no-store" })
      .then(function (r) { if (!r.ok) throw new Error("nfl logs " + r.status); return r.json(); })
      .then(function (d) { model = index(d); at = Date.now(); failed = false; if (panel && !model.players[panel.id]) panel = null; })
      .catch(function () { failed = true; })
      .then(function () { busy = false; painted = {}; draw(); });
  }

  // ---------------------------------------------------------------- places in the phone's history
  // Each opening of a player is its own place, with its statistic and number, as in ideas.js: one found by
  // the player gave an earlier visit a later one's number (review of PR 118).
  function place() { return history.state && typeof history.state.nflIdea === "number" ? history.state.nflIdea : null; }
  function arrive() { panel = visits[place()] || null; }
  // Off the whole board, not the games to come: one that kicked off since the button was drawn is still the game he
  // tapped, and is said to have started.
  function onBoard(id) { return board.games.filter(function (g) { return g.id === id; })[0] || null; }
  // From the list it opens at the list's own statistic, number and game.
  function open(arg) {
    var part = arg.split("|"), id = part[0], p = model.players[id];
    if (part[1]) ui.kept[p.pos] = { market: part[1], form: "atleast", text: part[2] };
    var kept = ui.kept[p.pos] || { market: ORDER[p.pos][0], form: "atleast" };
    panel = { id: id, game: onBoard(part[3]), market: kept.market, form: kept.form, text: kept.text || String(market(kept.market).open) };
    scroll = window.scrollY;
    history.pushState({ nflIdea: visits.push(panel) - 1 }, "", location.href);
    draw(); window.scrollTo(0, 0);
  }
  // The same number for the next man at his position, so two can be compared.
  function keep() { ui.kept[model.players[panel.id].pos] = { market: panel.market, form: panel.form, text: panel.text }; }
  var ACT = {
    read: function () { failed = false; read(true); },
    open: open,
    all: function () { ui.all = true; },
    stat: function (k) { ui.stat = k; ui.more = false; },
    level: function (k) { ui.level = k; ui.more = false; },
    line: function (n) { ui.line[view()] = Number(n); ui.more = false; },
    more: function () { ui.more = true; },
    game: function (id) { ui.game = onBoard(id); ui.gone = ""; ui.more = ui.everybody = false; },
    // The same place in the phone's history, so back is still the list.
    other: function (id) { panel.game = onBoard(id); window.scrollTo(0, 0); },
    back: function () { if (place() != null) history.back(); else panel = null; },
    market: function (k) { panel.market = k; panel.form = "atleast"; panel.text = String(market(k).open); keep(); },
    form: function (f) {
      var m = market(panel.market), line = readLine(m, panel.form, panel.text);
      if (line != null && f !== panel.form) panel.text = String(reform(line, panel.form, f));
      panel.form = f; keep();
    },
    step: function (by) {
      var m = market(panel.market), line = readLine(m, panel.form, panel.text), to = line == null ? null : line + m.step * Number(by);
      if (to != null && good(m, panel.form, to)) { panel.text = String(to); keep(); }
    }
  };
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-ni]");
    if (!b || b.disabled || !shown() || !host.contains(b)) return;
    var act = b.getAttribute("data-ni"), arg = b.getAttribute("data-arg");
    ACT[act](arg);
    draw();
    if (!b.isConnected && act !== "open") {                 // drawn again: leave him where he was
      var next = [].filter.call(host.querySelectorAll('[data-ni="' + act + '"]'), function (x) { return x.getAttribute("data-arg") === arg; })[0];
      if (next) next.focus({ preventScroll: true });
    }
  });
  document.addEventListener("input", function (e) {
    var k = shown() && host.contains(e.target) && e.target.getAttribute("data-ni-in");
    if (k === "query") { ui.query = e.target.value; ui.all = false; }
    else if (k === "line" && panel) { panel.text = e.target.value; keep(); }
    else return;
    draw();
  });
  document.addEventListener("toggle", function (e) {
    if (!shown() || !host.contains(e.target)) return;
    if (e.target.classList.contains("ni-how")) ui.how = e.target.open;
    else if (e.target.classList.contains("ni-all")) ui.everybody = e.target.open;
  }, true);
  // "Ideas" over an open player goes back to the players. A link to where he already is does nothing by itself.
  document.addEventListener("click", function (e) {
    if (!panel || !shown() || !(e.target.closest && e.target.closest('.duo a[href="#/ideas/nfl"]'))) return;
    e.preventDefault(); ACT.back(); draw();
  });
  window.addEventListener("popstate", function () {
    if (!shown() || !model || location.hash !== "#/ideas/nfl") return;
    var was = panel;
    arrive();
    if (panel === was) return;
    draw(); window.scrollTo(0, panel ? 0 : scroll);
  });
  document.addEventListener("visibilitychange", function () { if (!document.hidden && shown()) { read(); draw(); } });
  // A game that starts while the page is open is no longer his next one.
  setInterval(function () { if (!shown()) return; var now = upcoming().map(function (g) { return g.id; }).join(); if (now !== coming) { coming = now; draw(); } }, 30000);

  // ---------------------------------------------------------------- the way in
  // The choice is remembered until the app is closed, so "Ideas" goes back to the league he was on and
  // reading about the NFL does not load the NBA's files each time.
  function choice(now) {
    if (!ON) return "";
    league = now;
    return '<nav class="ni-league" aria-label="League">' + [["#/ideas", "NBA", "nba"], ["#/ideas/nfl", "NFL", "nfl"]].map(function (x) { return '<a href="' + x[0] + '"' + (x[2] === now ? ' aria-current="page"' : "") + ">" + x[1] + "</a>"; }).join("") + "</nav>";
  }
  function render(data, root) {
    setBoard(data);
    coming = upcoming().map(function (g) { return g.id; }).join();
    painted = {}; ui.gone = "";
    var nav = choice("nfl");
    root.innerHTML = SP.picks.frame.heading("Ideas") + nav + '<div class="tk ni" data-ni-host><div data-ni-part="stop"></div><div data-ni-part="note"></div><div data-ni-browse hidden><div data-ni-part="find"></div><div data-ni-part="games"></div><div data-ni-part="list"></div></div><div data-ni-one hidden>' + ["head", "set", "counts", "log"].map(function (k) { return '<div data-ni-part="' + k + '"></div>'; }).join("") + '</div><div data-ni-part="foot"></div></div>';
    host = root.querySelector("[data-ni-host]");
    arrive();
    draw();
    read();
  }

  SP.nflIdeas = {
    on: ON, render: render, choice: choice, home: function () { return ON && league === "nfl" ? "#/ideas/nfl" : "#/ideas"; },
    math: { MARKETS: MARKETS, index: index, tally: tally, change: change, readLine: readLine, reform: reform, median: median },
    ranked: function (key, line) { return rank(market(key), line); }, rankedAll: rankAll
  };
})();
