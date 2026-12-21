(function () {
  "use strict";

  // Navigation shell: hash router + tab bar.
  //
  // Loads after app.js and insights.js, both of which have registered
  // { mount, unmount } on window.SP.views by the time this runs. This file
  // never reaches into either section's internals -- it only decides which one
  // is on screen and tells it to mount.
  //
  // Hash routing rather than the History API because this deploys to GitHub
  // Pages, which has no rewrite/fallback configuration: /games would 404 on
  // refresh or deep link, and the usual 404.html shim costs a visible redirect
  // and a polluted history. The hash also keeps the document base URL fixed, so
  // every relative path in the app resolves the same on every route.

  var SP = window.SP || (window.SP = {});
  var views = SP.views || {};

  // ---------------- location adapter ----------------
  // Every read and write of the URL goes through here. Swapping hash routing
  // for the History API (if this ever moves to a host with SPA fallback --
  // Netlify, Cloudflare, Vercel all do it in a few lines of config) means
  // replacing this object, not touching the router below.
  var loc = {
    read: function () {
      return window.location.hash || "";
    },
    write: function (hash, replace) {
      if (replace) {
        // replaceState does not fire hashchange, which is what we want for
        // normalisation: the router applies the route itself, rather than
        // being re-entered by an event it caused.
        window.history.replaceState(null, "", hash);
      } else {
        window.location.hash = hash;
      }
    },
    subscribe: function (fn) {
      window.addEventListener("hashchange", fn);
    },
  };

  // ---------------- route table ----------------
  // `section` selects the container and the view module; `view` is passed
  // straight through to insights.js's mount(). `title`/`note` are shell chrome:
  // the standalone insights pages each carried their own <h1> and note, and the
  // shell owns that now so insights.js stays purely a content renderer.
  //
  // THE NOTES NAME NO LEAGUE. Every insights view is scoped to the selected one
  // now, and these strings are fixed per route -- the shell has no idea which
  // league is selected and reaching for it here would make the router a
  // consumer of view state it otherwise knows nothing about. "Today's MLB
  // slate" sitting above an empty Premier League Games tab is the same bug the
  // scoping fixed, one line higher up the page. What the note dropped, the
  // cards still say for themselves: the Teams cards label their own metrics
  // ("OPS (14d)", "Bullpen ERA (7d)"), and a league with nothing to show gets
  // an empty state that names it.
  var DEFAULT_HASH = "#/";
  var ROUTES = [
    { hash: "#/", id: "whos-hot", label: "Who's Hot", section: "app", tab: true },
    {
      hash: "#/games", id: "games", label: "Games", tab: true,
      section: "insights", view: "games",
      title: "Games", note: "Scores measure signal strength. Tap a game for details.",
    },
    {
      hash: "#/bets", id: "bets", label: "Bets", tab: true,
      section: "insights", view: "bets",
      title: "Bets", note: "Choose a day or a league. Tap + to build a parlay.",
    },
    {
      hash: "#/players", id: "players", label: "Players", tab: true,
      section: "insights", view: "players",
      title: "Players", note: "Tap a player for recent results and AI-assisted analysis.",
    },
    {
      hash: "#/teams", id: "teams", label: "Teams", tab: true,
      section: "insights", view: "teams",
      title: "Teams", note: "Recent form and key stats for upcoming games.",
    },
    // Development scaffolding, deliberately absent from the tab bar -- the same
    // "reach it by direct URL only" arrangement components.html has always had.
    {
      hash: "#/components", id: "components", label: "Components", tab: false,
      section: "insights", view: "components",
      title: "Card gallery", note: "Each reusable card in isolation — mock data.",
    },
  ];

  function match(hash) {
    // Tolerate a trailing slash and an empty hash landing on the default.
    var h = (hash || "").replace(/\/$/, "") || "#";
    for (var i = 0; i < ROUTES.length; i++) {
      var r = ROUTES[i];
      if (r.hash === hash || r.hash.replace(/\/$/, "") === h) return r;
    }
    return null;
  }

  // ---------------- DOM handles ----------------
  var appEl = document.getElementById("app");
  var insightsEl = document.getElementById("insightsView");
  var titleEl = document.getElementById("insightsTitle");
  var noteEl = document.getElementById("insightsNote");
  var tabbar = document.getElementById("tabbar");

  var CONTAINERS = { app: appEl, insights: insightsEl };
  var MODULES = { app: "whosHot", insights: "insights" };

  var current = null;

  // ---------------- tab bar ----------------
  // Built once. Active state is re-derived from the current route on every
  // navigation rather than tracked separately, so it cannot drift out of sync.
  function buildTabs() {
    var icons = {
      "whos-hot": "M2 12h5l3-9 4 18 3-9h5",
      games: "M4 5h16v16H4z M8 3v4m8-4v4M4 10h16M8 15h2m4 0h2",
      bets: "M5 3h14v18l-3.5-2-3.5 2-3.5-2L5 21z M9 8h6m-6 4h4",
      players: "M16 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0M4 21a8 7 0 0 1 16 0",
      teams: "M12 2l9 4v5q0 7-9 11Q3 18 3 11V6z M8 11l3 3 5-5"
    };
    var html = "";
    for (var i = 0; i < ROUTES.length; i++) {
      var r = ROUTES[i];
      if (!r.tab) continue;
      html += '<a class="tab" href="' + r.hash + '" data-route="' + r.id + '">' +
        '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="' + icons[r.id] + '"/></svg>' + r.label + "</a>";
    }
    tabbar.innerHTML = html;
  }

  function markActiveTab(route) {
    var tabs = tabbar.querySelectorAll(".tab");
    for (var i = 0; i < tabs.length; i++) {
      var isCurrent = tabs[i].getAttribute("data-route") === route.id;
      if (isCurrent) tabs[i].setAttribute("aria-current", "page");
      else tabs[i].removeAttribute("aria-current");
    }
  }

  // ---------------- navigation ----------------
  function apply(route) {
    // Leaving a section: let it reset whatever a full page load used to reset.
    if (current && current.section !== route.section) {
      var leaving = views[MODULES[current.section]];
      if (leaving && leaving.unmount) leaving.unmount();
    }

    // Token scope. On <body> rather than a descendant so `body { background }`
    // re-evaluates too -- see the header comment in insights.css.
    document.body.classList.toggle("insights-scope", route.section === "insights");

    // Symmetric [hidden] toggle (app.css:30). Both containers are permanent:
    // hidden and emptied, never removed, which is what lets both modules keep
    // their listeners bound from load.
    CONTAINERS.app.hidden = route.section !== "app";
    CONTAINERS.insights.hidden = route.section !== "insights";

    if (route.section === "insights") {
      titleEl.textContent = route.title;
      noteEl.textContent = route.note;
    }

    document.title = route.section === "app" ? "Who's Hot" : route.title + " — Who's Hot";

    markActiveTab(route);
    current = route;

    var mod = views[MODULES[route.section]];
    if (mod && mod.mount) mod.mount(route.view);
  }

  function onHashChange() {
    var route = match(loc.read());
    if (!route) {
      // Unknown hash: normalise to the default and apply it. replaceState keeps
      // the bad URL out of history, so Back does not land on it again.
      loc.write(DEFAULT_HASH, true);
      route = match(DEFAULT_HASH);
    }
    apply(route);
  }

  function start() {
    buildTabs();

    var initial = match(loc.read());

    // Cold launch normalises to the default tab. A bookmarked or saved #/games
    // is a *valid* route, so the unknown-hash fallback above would happily
    // honour it -- this is a separate, deliberate check. iOS relaunches a
    // home-screen app at whatever URL it was saved with, and reopening the app
    // days later onto a stale inner tab is not what "launch the app" should do.
    //
    // #/components is exempt. Direct URL is its only access path -- it is not in
    // the tab bar and nothing links to it -- so normalising it away would make
    // the dev route unreachable rather than merely inconvenient.
    if (!initial || initial.id !== "components") initial = match(DEFAULT_HASH);

    // Always write it back, so the address bar agrees with what is on screen
    // even when the document was opened with no hash at all.
    loc.write(initial.hash, true);
    apply(initial);

    loc.subscribe(onHashChange);
  }

  start();
})();
