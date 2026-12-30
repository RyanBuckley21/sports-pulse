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
  // THE APP OPENS ON PICKS (owner, 2026-12-24), which has three sections with an address
  // each, Winners, Parlay and Ideas, all lit up as Picks. Before that it opened on Who's Hot, whose
  // address is still "#/": a saved link keeps its meaning, and only a cold launch moved.
  //
  // NO ADDRESS WAS DROPPED, WHICH IS NOT THE SAME AS A BOOKMARK OPENING IT. Bets was a tab until
  // the same day. Followed INSIDE the running app, "#/bets" opens Parlay, where its ticket
  // building went, "#/offer" opens Parlay with the calculator out, and what Bets kept on record
  // is at "#/record". Opened COLD, every address but "#/components" lands on Picks (`start`
  // below), as every tab's always landed on the first one.
  var DEFAULT_HASH = "#/picks";
  var ROUTES = [
    {
      hash: "#/picks", id: "picks", label: "Picks", tab: true,
      section: "insights", view: "picks",
      title: "Picks",
    },
    {
      hash: "#/games", id: "games", label: "Games", tab: true,
      section: "insights", view: "games",
      title: "Games",
    },
    { hash: "#/", id: "whos-hot", label: "Who's Hot", section: "app", tab: true },
    {
      hash: "#/players", id: "players", label: "Players", tab: true,
      section: "insights", view: "players",
      title: "Players",
    },
    {
      hash: "#/teams", id: "teams", label: "Teams", tab: true,
      section: "insights", view: "teams",
      title: "Teams",
    },
    {
      hash: "#/parlay", id: "parlay", label: "Parlay", tab: false, under: "picks",
      section: "insights", view: "parlay",
      title: "Parlay",
    },
    // One tap from Winners (owner, 2026-12-30): it was two levels down, inside Build your own.
    {
      hash: "#/ideas", id: "ideas", label: "Ideas", tab: false, under: "picks",
      section: "insights", view: "ideas",
      title: "Ideas",
    },
    // The reader's own ticket, the other half of Parlay (build.js). Its own address, so that
    // none of the moneyline parlay or its journal runs beside it.
    {
      hash: "#/build", id: "build", label: "Parlay", tab: false, under: "picks",
      section: "insights", view: "build",
      title: "Build your own",
    },
    {
      hash: "#/bets", id: "bets", label: "Parlay", tab: false, under: "picks",
      section: "insights", view: "parlay",
      title: "Parlay",
    },
    {
      hash: "#/offer", id: "offer", label: "Parlay", tab: false, under: "picks",
      section: "insights", view: "offer",
      title: "Parlay",
    },
    {
      hash: "#/record", id: "record", label: "Track record", tab: false, under: "picks",
      section: "insights", view: "record",
      title: "Track record",
    },
    // Development scaffolding, deliberately absent from the tab bar -- the same
    // "reach it by direct URL only" arrangement components.html has always had.
    {
      hash: "#/components", id: "components", label: "Components", tab: false,
      section: "insights", view: "components",
      title: "Card gallery", note: "Each reusable card in isolation — mock data.",
    },
  ];

  // The NFL half of Ideas (insights/nfl-ideas.js). While it is switched off there is no such address. It
  // has Ideas' own id, so everything drawn for that page's frame holds for this one.
  if (SP.nflIdeas && SP.nflIdeas.on) {
    ROUTES.push({
      hash: "#/ideas/nfl", id: "ideas", label: "Ideas", tab: false, under: "picks",
      section: "insights", view: "ideas-nfl",
      title: "NFL Ideas",
    });
  }

  function match(hash) {
    // Tolerate a trailing slash. No hash at all is not "#/", which is Who's Hot: the caller
    // sends it to the default.
    if (!hash || hash === "#") return null;
    var h = hash.replace(/\/$/, "") || "#";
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
    var html = "";
    for (var i = 0; i < ROUTES.length; i++) {
      var r = ROUTES[i];
      if (!r.tab) continue;
      html += '<a class="tab" href="' + r.hash + '" data-route="' + r.id + '">' + r.label + "</a>";
    }
    tabbar.innerHTML = html;
  }

  function markActiveTab(route) {
    var tabs = tabbar.querySelectorAll(".tab");
    tabbar.style.setProperty("--tab-count", tabs.length);
    for (var i = 0; i < tabs.length; i++) {
      var isCurrent = tabs[i].getAttribute("data-route") === (route.under || route.id);
      if (isCurrent) {
        tabs[i].setAttribute("aria-current", "page");
        tabbar.style.setProperty("--tab-index", i);
      } else tabs[i].removeAttribute("aria-current");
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
    // Winners, Parlay and Ideas head their page with their own three links, so app.css puts this
    // page's title out of sight there (still read out) and the update time under them.
    document.body.setAttribute("data-route", route.id);

    // Symmetric [hidden] toggle (app.css:30). Both containers are permanent:
    // hidden and emptied, never removed, which is what lets both modules keep
    // their listeners bound from load.
    CONTAINERS.app.hidden = route.section !== "app";
    CONTAINERS.insights.hidden = route.section !== "insights";

    if (route.section === "insights") {
      titleEl.textContent = route.title;
      noteEl.textContent = route.note || "";
      noteEl.hidden = !route.note;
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
