/*
 * Browser verification suite for the navigation shell.
 *
 *     python3 -m tools.verify.make_fixture   # once, writes web/data.json
 *     node tools/verify/run.js               # from the repo root
 *
 * Exits non-zero on any failure. Groups:
 *
 *   insights-scope-leak-check  The regression guard for the cascade leak found
 *                              while scoping insights.css: four class rules it
 *                              shares with app.css (.breakdown-label and the
 *                              three .vs-starter-* rules) would silently win in
 *                              the Who's Hot player detail once both sheets
 *                              live in one document. Nothing errors when this
 *                              breaks -- the detail view just quietly looks
 *                              wrong -- so it is measured, not eyeballed.
 *   re-entry                   app.js / insights.js must be mountable many
 *                              times without leaking, double-binding, or
 *                              carrying state across a section change.
 *   router                     Hash routing, cold-launch normalisation, tab
 *                              state, and the single-document guarantee.
 *   standalone                 The home-screen/PWA declarations whose absence
 *                              was the original bug.
 *   boards failed              A league whose boards failed this build stays in
 *                              the picker and Who's Hot says so, with the error,
 *                              instead of the line for a league with no boards.
 *   nfl starters               The NFL card's starters line against its own
 *                              injury notes, on real games the live builder
 *                              built: projected, confirmed or "Starter TBD".
 *   picks                      Winners: one chance a game and whose it is, a
 *                              likely winner that is no bet, a bet that lapses,
 *                              a reason in place of UNAVAILABLE, and "No bet at
 *                              5:04 AM" only where that was verified.
 *   parlay                     The suggested parlay against every ticket that could
 *                              be made, its sums, his own teams, a boost's terms,
 *                              and the verified answer kept apart from the estimate.
 *   offers                     The offer calculator: the reviewer's known answers,
 *                              the three limits, the search against every ticket,
 *                              and no chance without two current prices.
 *   offer slip                 The owner's own slip: figures typed for another
 *                              ticket, tickets the offer will not take, Picks'
 *                              answer beside another price, and what was searched.
 *   offer journal              Its private journal: suggestions that cannot change
 *                              once a game begins, bets settled apart from them,
 *                              and an export that comes back whole.
 *   offer kept                 Nothing in it goes missing: past 2,000 offers, through an
 *                              export and a restore, and when the browser is full.
 *   offer record               What counts in it: the first finished comparison,
 *                              amounts read off the slip, games called off, and cents.
 *   offer limits               The offer's own limits to the cent, what rounding can
 *                              and cannot explain, a payout kept only for the odds it
 *                              was read beside, and a receipt that breaks the offer.
 *   offer count                A restore that deletes no bet, and typed prices that
 *                              count only after Done, whatever order they came in, and
 *                              are remembered as typed when he never taps it.
 *   player logs                The NBA player pages: every count against a second one
 *                              made from the raw box scores, nights off, trades, missing
 *                              numbers, the threshold, and no price or prediction.
 *   ticket rules               The reader's own SGPx ticket, on made-up games: what cannot
 *                              win, what adds nothing, legs counted two ways, caps, and
 *                              what one more selection needs, against sums done by hand.
 *   ticket                     Its page: built from a player's page, typed a digit at a
 *                              time, kept through a reload, and no byte of the journal moved.
 *   ideas section              Ideas as a section of Picks: one tap from Winners, what is read and
 *                              when, back and forward, and nothing typed or open lost on the way.
 *   ideas history              Each opening of a player is its own place in the history: back never
 *                              gives one visit the game or the number of another.
 *   ticket review              A second tab, a tipoff or a changed offer under his thumb:
 *                              nothing typed for one ticket lands on another.
 *   ticket odds                Each one's own odds: known from a ticket of one, in conflict, or
 *                              old. And a line typed just as another selection is opened.
 *   ticket failures            No board, no storage, an unreadable draft, small phones.
 *   track record               The page behind Picks: the -200 split and the
 *                              record shown beside every price, on a board
 *                              bet_board.py built from real games.
 *   track record by day        The same page's day chips.
 *
 * Groups run INDEPENDENTLY (see GROUPS near the bottom). A group that throws --
 * a page.click timing out on a selector the app no longer renders is the real
 * case -- is reported as CRASH, counted as a failure, and the remaining groups
 * still run. Before that, one such throw killed the process: the ai-note group
 * timing out meant router, safe-area and standalone never executed at all, and
 * the suite reported a Node stack trace instead of results. That silence is
 * unaffordable for a check meant to gate PRs, where the groups that vanish are
 * invisible precisely when something is already broken.
 *
 * A crashed group is PARTIALLY REPORTED -- whatever it never reached is neither
 * passed nor failed -- so crashes are surfaced separately from assertion
 * failures rather than folded into the same count. Exit code is unchanged: 0
 * only when everything ran and passed, 1 for any failure or crash, 2 when the
 * harness itself cannot start (no Playwright, no data.json), since there is
 * nothing to isolate if nothing can run.
 *
 * VERIFY_TIMEOUT_MS overrides the per-action timeout (default 30000, matching
 * Playwright's own). It bounds what a hung group costs before the runner moves
 * on, so CI can trade a slower runner's headroom for a faster red.
 *
 * Playwright is resolved from node_modules if present, otherwise from the
 * global install. This repo intentionally has no package.json; wiring the suite
 * into CI is a separate decision from having it runnable.
 */

"use strict";

const http = require("http");
const fs = require("fs");
const path = require("path");

const REPO = path.resolve(__dirname, "..", "..");
// Defaults to the source tree. Point it at a built site/ directory to verify
// the actual deploy artefact instead -- cache-busted URLs, assets in their
// shipped position -- which is the only way to catch breakage that exists only
// after the workflow assembles things:
//     VERIFY_ROOT=/path/to/site node tools/verify/run.js
const WEB = process.env.VERIFY_ROOT
  ? path.resolve(process.env.VERIFY_ROOT)
  : path.join(REPO, "web");
const IS_SOURCE_TREE = WEB === path.join(REPO, "web");

let chromium;
for (const candidate of ["playwright", "/opt/node22/lib/node_modules/playwright"]) {
  try { chromium = require(candidate).chromium; break; } catch (e) { /* try next */ }
}
if (!chromium) {
  console.error("playwright not found (tried ./node_modules and the global install)");
  process.exit(2);
}

// ---------------------------------------------------------------- tiny server
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css",
                ".json": "application/json", ".png": "image/png", ".svg": "image/svg+xml" };

function serve(root) {
  const server = http.createServer((req, res) => {
    const rel = decodeURIComponent(req.url.split("?")[0].split("#")[0]);
    // The deploy copies web/* and assets/* side by side into the site root, so
    // /assets/... resolves there but not under a bare web/ root. Mapping it back
    // to the repo root reproduces the deployed layout rather than tolerating
    // 404s that would be real in production. A built site/ already has assets
    // in place, so it needs no mapping.
    const base = (IS_SOURCE_TREE && rel.startsWith("/assets/")) ? REPO : root;
    const file = path.join(base, rel === "/" ? "/index.html" : rel);
    if (!file.startsWith(base)) { res.writeHead(403).end(); return; }
    fs.readFile(file, (err, buf) => {
      if (err) { res.writeHead(404).end("not found"); return; }
      res.writeHead(200, { "Content-Type": TYPES[path.extname(file)] || "application/octet-stream" });
      res.end(buf);
    });
  });
  return new Promise((resolve) => server.listen(0, "127.0.0.1", () =>
    resolve({ server, base: "http://127.0.0.1:" + server.address().port })));
}

// ------------------------------------------------------------------- harness
let pass = 0, fail = 0, group = "";
const failures = [];
// Groups that threw rather than merely failing. Tracked apart from `failures`
// because the two say different things about how much of the suite actually ran.
const crashed = [];

function heading(name) { group = name; console.log("\n" + name); }
function ok(name, cond, detail) {
  if (cond) { pass++; console.log("  PASS  " + name + (detail ? "  (" + detail + ")" : "")); }
  else { fail++; failures.push(group + " / " + name + (detail ? ": " + detail : ""));
         console.log("  FAIL  " + name + (detail ? "  (" + detail + ")" : "")); }
}

// How long any single Playwright action may block. Stated explicitly rather
// than left to Playwright's implicit default, because with per-group isolation
// this is the ONLY thing bounding a crashed group -- every way this suite can
// hang goes through an action, so it is what a hung group costs before the
// runner moves on to the next one. The value IS Playwright's 30s default, so
// timing is unchanged; it lives here so CI can dial it down
// (VERIFY_TIMEOUT_MS=10000) without editing the suite.
const ACTION_TIMEOUT_MS = Number(process.env.VERIFY_TIMEOUT_MS) || 30000;

// Fonts are remote; blocking them keeps the suite offline-deterministic and
// stops networkidle waits hanging on a host that cannot reach Google.
async function newPage(browser, opts) {
  const p = await browser.newPage(Object.assign({ viewport: { width: 430, height: 900 } }, opts));
  p.setDefaultTimeout(ACTION_TIMEOUT_MS);
  await p.route("**://fonts.*/**", (r) => r.abort());
  return p;
}

function collectProblems(page, base) {
  const problems = [];
  page.on("pageerror", (e) => problems.push("threw: " + e.message));
  page.on("console", (m) => {
    if (m.type() === "error" && !/fonts\.|ERR_FAILED|ERR_CONNECTION/.test(m.text())) {
      problems.push("console: " + m.text());
    }
  });
  page.on("response", (r) => {
    if (r.status() >= 400 && !/fonts\./.test(r.url())) {
      problems.push("HTTP " + r.status() + " " + r.url().replace(base, ""));
    }
  });
  return problems;
}

const ROUTES = ["#/picks", "#/games", "#/", "#/players", "#/teams"];

// Navigate the way a user would, through the router, so container visibility and
// the scope class are applied. Calling a view's mount() directly exercises the
// module contract but leaves the shell untouched.
async function goRoute(page, hash) {
  await page.evaluate((h) => { window.location.hash = h; }, hash);
  await page.waitForTimeout(450);
}

// The app opens on Picks since 2026-12-24. The groups about Who's Hot start there, by tapping
// its tab as a reader would.
async function openHot(page, base) {
  await page.goto(base + "/index.html", { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(150);
  await goRoute(page, "#/");
}

// ------------------------------------------------------- insights-scope-leak
// Loads app.css and insights.css together -- what the shell does -- and reads
// the computed values the Who's Hot player detail depends on, with the scope
// class off and on. Off must equal app.css; on must equal insights.css.
async function scopeLeakCheck(browser, base) {
  const p = await newPage(browser);
  // "load", not "domcontentloaded": computed styles are only meaningful once
  // the stylesheets have applied.
  await p.route("**/__leak.html", (r) => r.fulfill({ contentType: "text/html", body: LEAK_PAGE }));
  await p.goto(base + "/__leak.html", { waitUntil: "load" });
  await p.waitForTimeout(200);

  // THE DISCRIMINATING PROPERTIES CHANGED IN PHASE 3, AND THE CHECK HAD TO
  // FOLLOW. This used to read fontFamily on .breakdown-label / .vs-starter-line
  // -- "JetBrains Mono" unscoped vs "Space Grotesk" scoped -- which was the
  // sharpest available signal while app.css was a mono-typeset stylesheet. Both
  // files now resolve to var(--font-body), so fontFamily is IDENTICAL in both
  // states: keeping it would have left an assertion that can no longer fail,
  // which is worse than no assertion because it still reads like coverage.
  //
  // Swapped for the properties where the two rules genuinely still disagree --
  // weight (500 vs 600) and letter-spacing (0.3px vs -0.01em) -- so the check
  // keeps measuring what it was built to measure: that insights.css, which
  // loads second, does not win on selectors app.css also owns.
  const read = () => p.evaluate(() => {
    const g = (sel, prop) => getComputedStyle(document.querySelector(sel))[prop];
    return {
      bodyBackground: getComputedStyle(document.body).backgroundColor,
      breakdownLabelWeight: g(".breakdown-label", "fontWeight"),
      breakdownLabelMargin: g(".breakdown-label", "marginBottom"),
      vsStarterLineSpacing: g(".vs-starter-line", "letterSpacing"),
      vsStarterSectionMargin: g(".vs-starter-section", "marginTop"),
      vsStarterCaveatSpacing: g(".vs-starter-caveat", "letterSpacing"),
    };
  });

  const APP = {  // app.css -- what Who's Hot must keep
    breakdownLabelWeight: "500",
    breakdownLabelMargin: "4px",
    vsStarterLineSpacing: "0.3px",
    vsStarterSectionMargin: "22px",
    vsStarterCaveatSpacing: "0.5px",
  };
  const INSIGHTS = {  // insights.css -- what the insights section must get
    breakdownLabelWeight: "600",
    breakdownLabelMargin: "10px",
    vsStarterLineSpacing: "-0.15px",
    vsStarterSectionMargin: "18px",
    vsStarterCaveatSpacing: "0.4px",
  };

  const off = await read();
  for (const k of Object.keys(APP)) {
    ok("unscoped keeps app.css " + k, off[k] === APP[k], off[k] + " vs " + APP[k]);
  }
  await p.evaluate(() => document.body.classList.add("insights-scope"));
  const on = await read();
  for (const k of Object.keys(INSIGHTS)) {
    ok("scoped applies insights.css " + k, on[k] === INSIGHTS[k], on[k] + " vs " + INSIGHTS[k]);
  }

  // The inverse of everything above, and new in Phase 3: the page background
  // must now be THE SAME in both states. It was the clearest evidence of the
  // two-palette document (rgb(10,10,11) unscoped, rgb(12,13,16) scoped) --
  // toggling the class re-themed the canvas. One consolidated :root is what
  // lets a glass surface read as the same material on Who's Hot and on
  // Players, so a difference here now means someone reintroduced a
  // section-scoped token block.
  ok("one palette: the canvas does not re-theme on scope",
     off.bodyBackground === on.bodyBackground,
     "unscoped=" + off.bodyBackground + " scoped=" + on.bodyBackground);
  ok("  and it is the consolidated --bg", on.bodyBackground === "rgb(12, 13, 16)",
     on.bodyBackground);
  await p.close();
}

// ------------------------------------------------------------------ re-entry
async function reEntryChecks(browser, base) {
  const p = await newPage(browser);
  let json = [];
  p.on("request", (r) => { if (/\.json/.test(r.url())) json.push(r.url().replace(base, "")); });
  await p.goto(base + "/index.html", { waitUntil: "domcontentloaded" });
  await p.waitForTimeout(500);
  ok("one data fetch on load", json.length === 1, json.join(","));
  json = [];
  await goRoute(p, "#/");
  await p.waitForTimeout(300);
  ok("Who's Hot renders its leaderboard, on one fetch of its own", (await p.$$eval(".player-row", (e) => e.length)) > 0 && json.length === 1, json.join(","));

  // Detail -> leave section -> return must land on the list, as a reload does.
  // Detects the detail view by .pcat-list, not the old .hero-value: the 68px
  // hero was retired when the page became a multi-category list, and .pcat-list
  // is now the element that exists there and nowhere else.
  await p.click(".player-row");
  await p.waitForTimeout(250);
  const inDetail = await p.evaluate(() => !!document.querySelector(".pcat-list"));
  ok("player detail opens", inDetail);
  json = [];
  await p.evaluate(() => { SP.views.whosHot.unmount(); return SP.views.whosHot.mount(); });
  await p.waitForTimeout(300);
  ok("unmount+mount returns to the list",
     (await p.$$eval(".player-row", (e) => e.length)) > 0 &&
     !(await p.evaluate(() => !!document.querySelector(".pcat-list"))));
  ok("re-mount inside the staleness window does not refetch", json.length === 0, json.join(",") || "none");

  // Scroll reset: [hidden] clears descendant scroll but never the document's.
  await p.evaluate(() => document.documentElement.style.minHeight = "3000px");
  await p.evaluate(() => window.scrollTo(0, 500));
  await p.waitForTimeout(120);
  const before = await p.evaluate(() => window.scrollY);
  await p.evaluate(() => SP.views.whosHot.mount());
  await p.waitForTimeout(250);
  const after = await p.evaluate(() => window.scrollY);
  ok("mount resets document scroll", before > 0 && after === 0, before + " -> " + after);
  await p.evaluate(() => document.documentElement.style.minHeight = "");

  // Staleness threshold fires only past the window.
  json = [];
  await p.evaluate(() => SP.views.whosHot.mount());
  await p.waitForTimeout(250);
  ok("fresh copy: still no refetch", json.length === 0, json.join(",") || "none");
  await p.evaluate(() => { const real = Date.now; Date.now = () => real() + 11 * 60 * 1000; });
  json = [];
  await p.evaluate(() => SP.views.whosHot.mount());
  await p.waitForTimeout(400);
  ok("past the staleness window: refetches", json.length === 1, json.join(",") || "none");
  await p.evaluate(() => { delete Date.now; });

  // Insights cache is keyed by source file, not by view.
  json = [];
  await p.goto(base + "/index.html", { waitUntil: "domcontentloaded" });
  await p.waitForTimeout(700);
  ok("first insights view: one fetch", json.length === 1, json.join(",") || "none");
  json = [];
  await p.evaluate(() => SP.views.insights.mount("games"));
  await p.waitForTimeout(400);
  ok("the next one shares it: no fetch", json.length === 0, json.join(",") || "none");
  json = [];
  await p.evaluate(() => SP.views.insights.mount("players"));
  await p.waitForTimeout(400);
  ok("view sharing the same source: no fetch", json.length === 0, json.join(",") || "none");
  json = [];
  await p.evaluate(() => SP.views.insights.mount("teams"));
  await p.waitForTimeout(400);
  ok("teams now shares data.json too: no fetch", json.length === 0, json.join(",") || "none");
  // Components is the last view still on the mock, so it is what proves the
  // cache keys on SOURCE rather than view. This assertion used to be teams'
  // job; teams moved to the live pipeline, components did not.
  json = [];
  await p.evaluate(() => SP.views.insights.mount("components"));
  await p.waitForTimeout(400);
  ok("view on the other source: exactly one fetch", json.length === 1, json.join(",") || "none");
  ok("and it is the mock", /mock-insights\.json/.test(json[0] || ""), json[0] || "none");

  // The accordion must start collapsed on every visit (insights.js:566) --
  // which only holds because mount() re-renders instead of re-showing cached DOM.
  // Routed rather than mounted directly: the container is only made visible by
  // the router, and these checks need to actually click.
  await goRoute(p, "#/games");
  await p.click(".gr-row");
  await p.waitForTimeout(200);
  ok("game row expands", (await p.$$eval(".gr-item.is-open", (e) => e.length)) === 1);
  await goRoute(p, "#/teams");
  await goRoute(p, "#/games");
  ok("leaving and returning collapses it again", (await p.$$eval(".gr-item.is-open", (e) => e.length)) === 0);

  // Delegated handlers are bound once at load to permanent nodes: repeated
  // mounts must neither lose them nor stack them.
  for (let i = 0; i < 5; i++) {
    await p.evaluate(() => SP.views.insights.mount("games"));
    await p.waitForTimeout(120);
  }
  await goRoute(p, "#/games");
  await p.click(".gr-row");
  await p.waitForTimeout(200);
  ok("clicks still work after five re-mounts",
     (await p.$$eval(".gr-item.is-open", (e) => e.length)) === 1);

  // WHAT THE PICK COSTS. The Signal Score beside it cannot see price at all, so
  // without this line a 78 quoted at -180 and a 78 quoted at -8000 render
  // identically -- and on a real college board those sit two rows apart. The
  // mock carries one priced game and one deliberately unpriced one, because
  // "draws nothing when there is no line" is the half that regresses silently:
  // ESPN drops the odds block at kickoff, so most cards lose their price mid-game
  // and an empty row or a stray "undefined" there would be on screen for hours.
  const openAll = async () => {
    await goRoute(p, "#/games");
    await p.$$eval(".gr-row", (rows) => rows.forEach((r) => r.click()));
    await p.waitForTimeout(250);
  };
  await openAll();
  const prices = await p.$$eval("#insightsRoot .ba-price", (n) => n.map((x) => x.textContent.trim()));
  ok("the price reaches the Best Angle card", prices.length === 1, prices.join(" | ") || "none");
  ok("  showing the moneyline", /-180/.test(prices[0] || ""), prices[0] || "none");
  ok("  and the break-even the score cannot see", /must win\s*64%/.test(prices[0] || ""),
     prices[0] || "none");
  // LABELLED ROWS (2026-09-25): the one-line version was unreadable without
  // knowing the code, so every fact now carries its label on the card.
  const labels = await p.$$eval("#insightsRoot .ba-price dt", (n) => n.map((x) => x.textContent.trim()));
  ok("  each fact is labelled: Price, Break-even, Market, Game",
     labels.join(",") === "Price,Break-even,Market,Game", labels.join(","));
  ok("  naming the book rather than an anonymous consensus",
     /DraftKings/.test(prices[0] || ""), prices[0] || "none");
  // Two Best Angles, not three: the fixture's third game is suppressed for
  // price and renders a No bet block in that slot instead (asserted below).
  const angles = await p.$$eval("#insightsRoot .best-angle", (n) => n.length);
  ok("the UNPRICED pick still renders its Best Angle", angles === 2, angles);
  ok("  but draw no price row at all -- not an empty one",
     prices.length === 1, prices.length + " price rows for " + angles + " angles");
  const undef = await p.$$eval("#insightsRoot .best-angle",
     (n) => n.filter((x) => /undefined|null|NaN/.test(x.textContent)).length);
  ok("  and no card leaks undefined/null/NaN", undef === 0, undef);
  const raggedBA = await p.$$eval("#insightsRoot .ba-price",
     (n) => n.filter((x) => x.scrollWidth > x.clientWidth + 1).length);
  ok("  the price row does not overflow its card at 430px", raggedBA === 0, raggedBA);

  // WHICH WAY THE MARKET MOVED since the book opened -- the only figure on the
  // card that is the market's opinion rather than the model's, and the one
  // that answers "does anyone else agree" without waiting a season for an ROI.
  ok("  the card shows where the market opened and where it is now",
     /opened -150 → -180/.test(prices[0] || ""), prices[0] || "none");
  ok("  and which way that is, named for the picked side",
     /moved toward \w+/.test(prices[0] || ""), prices[0] || "none");
  ok("  in words, not probability-point jargon", !/pp\b/.test(prices[0] || ""), prices[0] || "none");
  const dir = await p.$$eval("#insightsRoot .ba-price-move.is-toward", (n) => n.length);
  ok("  tinted by direction", dir === 1, dir);

  // The game's SHAPE -- spread, its travel, total. Display only: this repo
  // predicts neither margin nor total, and the moneyline lean transfers to
  // neither, so it must never read as a second pick.
  const shape = await p.$$eval("#insightsRoot .ba-shape", (n) => n.map((x) => x.textContent.trim()));
  ok("the card carries the game's shape", shape.length === 1, shape.join(" | ") || "none");
  ok("  the spread", /BOS -1\.5/.test(shape[0] || ""), shape[0] || "none");
  ok("  where it opened, naming the favoured team", /\(opened BOS -1\)/.test(shape[0] || ""),
     shape[0] || "none");
  ok("  and the total", /total 8\.5/.test(shape[0] || ""), shape[0] || "none");
  // Measured on the VALUE cells: each row is `display: contents`, which has no
  // box of its own, so measuring the row would pass vacuously.
  const raggedShape = await p.$$eval("#insightsRoot .ba-price dd",
     (n) => n.filter((x) => x.scrollWidth > x.clientWidth + 1 || x.clientWidth === 0).length);
  ok("  no price value overflows (or collapses) at 430px", raggedShape === 0, raggedShape);

  // A PICK SUPPRESSED FOR PRICE must say so. The board's most confident games
  // are systematically its least bettable -- -4000, -8000, -50000 sat at the
  // top of a real college slate -- so the filter removes the bet. If the card
  // then just went quiet, a reader could not tell "the model saw nothing" from
  // "the model saw plenty and it costs -8000", which is a worse failure than
  // showing the bad price was.
  const nb = await p.$$eval("#insightsRoot .no-bet", (n) => n.map((x) => x.textContent.trim()));
  // "Not offered", not "No bet": NO BET is the Picks tab's word, for a price that
  // was checked against other books and was not enough. This one never was.
  ok("a price-suppressed pick renders a Not offered block", nb.length === 1 && /^Not offered/.test(nb[0]), nb.join(" | ") || "none");
  ok("  naming the price that killed it", /-8000/.test(nb[0] || ""), nb[0] || "none");
  ok("  and what it would have needed", /99%/.test(nb[0] || ""), nb[0] || "none");
  ok("  and the model's own ceiling it passed", /91%/.test(nb[0] || ""), nb[0] || "none");
  ok("  while still showing the score the model gave it", /91/.test(nb[0] || ""), nb[0] || "none");
  // THE MODEL'S PICK LINE (2026-11-11): on the one fixture game that carries
  // a fitted chance, with the market's chance for the same side beside it and
  // the "has not beaten the market" line in the text itself, not a tooltip.
  const mp = await p.$$eval("#insightsRoot .ba-model", (n) => n.map((x) => x.textContent.replace(/\s+/g, " ")));
  ok("the model's pick renders once, on the game that has one", mp.length === 1, mp.join(" | ") || "none");
  ok("  with its side and chance, rounded to a whole percent", /^Win Model pick \S+ 63%/.test(mp[0] || ""), mp[0] || "none");
  ok("  the market's chance for the same side beside it", /market 59%/.test(mp[0] || ""), mp[0] || "none");
  ok("  and the caveat in the line itself", /has not beaten the market/.test(mp[0] || ""), mp[0] || "none");
  ok("  a game with no fitted chance draws no model line (and no empty box)",
     (await p.$$eval("#insightsRoot .ba-model", (n) => n.filter((x) => !x.textContent.trim()).length)) === 0);
  // WHO MIGHT NOT PLAY, above the pick it could undo (2026-09-25: CHI's QB
  // missed every practice while CHI was the model's side).
  const avail = await p.$$eval("#insightsRoot .avail-note", (n) => n.map((x) => x.textContent));
  ok("an availability note renders on its game's card", avail.length === 1 &&
     /Caleb Williams: did not practice/.test(avail[0]), avail.join(" | ") || "none");
  ok("  above that card's Best Angle, so it is read first",
     await p.$eval("#insightsRoot .avail-notes", (x) => {
       const ba = x.parentElement.querySelector(".best-angle");
       return !!ba && !!(x.compareDocumentPosition(ba) & Node.DOCUMENT_POSITION_FOLLOWING);
     }));
  // THE OPINION SURVIVES: the suppressed game keeps its Signal Scores table.
  // Removing those too would be hiding the analysis, not declining the bet.
  const ss = await p.$$eval("#insightsRoot .signal-scores", (n) => n.length);
  ok("  and the suppressed game keeps its Signal Scores", ss === 3, ss);
  const nbRagged = await p.$$eval("#insightsRoot .no-bet",
     (n) => n.filter((x) => x.scrollWidth > x.clientWidth + 1).length);
  ok("  the No bet block does not overflow at 430px", nbRagged === 0, nbRagged);

  await p.close();
}

// ------------------------------------------------------- player-detail
// The detail page lists EVERY board a player qualifies on, hottest first, each
// collapsing into its per-category breakdown. Three things here are only ever
// wrong silently -- the page still renders, it just shows the wrong boards, in
// the wrong order, or quietly stops deferring them -- so all three are measured.
//
// Ordering is the subtlest. The fixture deliberately gives its multi-board
// player DIFFERENT ranks per board (1/2/3/4/6), because a fixture where
// everyone is #1 everywhere lets a broken sort pass.
async function playerDetailChecks(browser, base) {
  const p = await newPage(browser);
  await openHot(p, base);
  await p.waitForTimeout(600);

  const read = () => p.evaluate(() => {
    const items = [...document.querySelectorAll(".pcat-item")];
    return {
      count: items.length,
      labels: items.map((i) => i.querySelector(".pcat-label").textContent),
      ranks: items.map((i) => Number(i.querySelector(".pcat-rank").textContent.replace("#", ""))),
      // Bar width is the pulse score, so it must fall as rank rises. Read the
      // inline width rather than the rendered px, which varies with viewport.
      widths: items.map((i) => parseFloat(i.querySelector(".mag-fill").style.width)),
      open: items.map((i) => i.classList.contains("is-open")),
      aria: items.map((i) => i.querySelector("[data-pcat-btn]").getAttribute("aria-expanded")),
      // Measured, not inferred from the class: a collapsed section that still
      // has height is the failure mode a class check cannot see.
      heights: items.map((i) => Math.round(i.querySelector(".pcat-detail-inner").getBoundingClientRect().height)),
      heatDots: items.map((i) => !!i.querySelector(".heat-dot")),
    };
  });

  // Aaron Judge -- five boards at ranks 1/2/3/4/6. He is #2 on home_runs, the
  // first board, so tapping row 2 of the default leaderboard reaches him.
  await p.evaluate(() => document.querySelectorAll(".player-row")[1].click());
  await p.waitForTimeout(300);
  let s = await read();

  ok("multi-board player lists every board", s.count === 5, s.count + " -> " + s.labels.join(", "));
  ok("  ranks ascending (hottest first)",
     s.ranks.every((r, i) => i === 0 || s.ranks[i - 1] <= r), s.ranks.join(","));
  ok("  bar length falls with rank",
     s.widths.every((w, i) => i === 0 || s.widths[i - 1] >= w), s.widths.join(","));
  // 100 - (rank-1)*7, the _pulse() formula ported into app.js.
  ok("  bar encodes pulse, not share-of-leader",
     s.widths.every((w, i) => w === Math.max(30, Math.min(100, 100 - (s.ranks[i] - 1) * 7))),
     s.ranks.map((r, i) => "#" + r + "=" + s.widths[i] + "%").join(" "));
  ok("  exactly one heat dot, on the hottest board",
     s.heatDots.filter(Boolean).length === 1 && s.heatDots[0], s.heatDots.join(","));

  // The premise of the redesign: no category is privileged, INCLUDING the one
  // tapped in from. Judge was reached via home_runs, which is not first here.
  ok("  nothing expanded on arrival", s.open.every((o) => o === false), s.open.join(","));
  ok("  and collapsed means zero height", s.heights.every((h) => h === 0), s.heights.join(","));
  ok("  aria-expanded matches", s.aria.every((a) => a === "false"), s.aria.join(","));
  ok("  the tapped category is not promoted to the top",
     s.labels[0] === "Total Bases / G", s.labels[0]);

  // The retired hero: its absence is the change, so assert it rather than
  // trusting that nothing re-adds a 68px restatement of the tapped row.
  ok("  no hero restating the leaderboard row",
     (await p.$$eval(".hero-value, .hero-row", (e) => e.length)) === 0);

  await p.evaluate(() => document.querySelectorAll("[data-pcat-btn]")[2].click());
  await p.waitForTimeout(450);
  s = await read();
  ok("tapping a row expands it in place", s.open[2] === true && s.aria[2] === "true",
     "open=" + s.open.join(",") + " aria=" + s.aria.join(","));
  ok("  the section has height", s.heights[2] > 0, s.heights[2] + "px");
  ok("  and the others stay closed (accordion)",
     s.open.filter(Boolean).length === 1, s.open.join(","));
  ok("  the full per-category detail is inside it",
     await p.evaluate(() => {
       const d = document.querySelectorAll(".pcat-item")[2];
       return !!(d.querySelector(".key-row") && d.querySelector(".bars-row") && d.querySelector(".breakdown-row"));
     }));

  await p.evaluate(() => document.querySelectorAll("[data-pcat-btn]")[0].click());
  await p.waitForTimeout(450);
  s = await read();
  ok("opening another closes the first", s.open[0] === true && s.open[2] === false,
     s.open.join(","));

  await p.evaluate(() => document.querySelectorAll("[data-pcat-btn]")[0].click());
  await p.waitForTimeout(450);
  s = await read();
  ok("tapping the open row closes it", s.open.every((o) => o === false) && s.heights[0] === 0,
     "open=" + s.open.join(",") + " h=" + s.heights[0]);

  // vs-next-starter used to render once PER CATEGORY -- identical every time,
  // since fetchers/mlb.py caches it per team and per (batter, pitcher) pair,
  // never per stat category. Judge is on 5 hitting boards here, so 5 identical
  // copies would be the old bug; exactly 1 is the fix.
  const vs = await p.evaluate(() => {
    const sections = [...document.querySelectorAll(".vs-starter-section")];
    const list = document.querySelector(".pcat-list");
    return {
      count: sections.length,
      insideAnyRow: sections.some((el) => el.closest(".pcat-item") !== null),
      // Sibling of .pcat-list (page level), not a descendant of it.
      isPageLevel: sections.length === 1 && sections[0].parentElement === list.parentElement,
      // Comes after the category list in document order, per the spec.
      afterList: sections.length === 1 &&
        !!(list.compareDocumentPosition(sections[0]) & Node.DOCUMENT_POSITION_FOLLOWING),
      text: sections[0] && sections[0].textContent,
    };
  });
  ok("vs-next-starter renders exactly once, not once per category",
     vs.count === 1, "count=" + vs.count);
  ok("  at the page level, not inside any category row",
     !vs.insideAnyRow, "insideAnyRow=" + vs.insideAnyRow);
  ok("  as a sibling of .pcat-list, after it", vs.isPageLevel && vs.afterList,
     "isPageLevel=" + vs.isPageLevel + " afterList=" + vs.afterList);
  ok("  showing the shared matchup", /Chris Sale/.test(vs.text || ""), JSON.stringify(vs.text));

  // Back must still work, and still land where the reader left the list.
  await p.evaluate(() => { document.documentElement.style.minHeight = "3000px"; window.scrollTo(0, 300); });
  await p.waitForTimeout(150);
  await p.evaluate(() => document.querySelector("#backBtn").click());
  await p.waitForTimeout(350);
  ok("back returns to the leaderboard",
     (await p.$$eval(".player-row", (e) => e.length)) > 0 &&
     (await p.$$eval(".pcat-item", (e) => e.length)) === 0);

  // N=1: a player on a single board. A collapsed row would put a tap between
  // the reader and the only thing the page has to say, so it opens expanded.
  await p.evaluate(() => {
    document.querySelector('[data-cat="strikeouts"]').click();
  });
  await p.waitForTimeout(350);
  await p.evaluate(() => document.querySelector(".player-row").click());
  await p.waitForTimeout(350);
  s = await read();
  ok("single-board player auto-expands", s.count === 1 && s.open[0] === true,
     "count=" + s.count + " open=" + s.open.join(","));
  ok("  with aria and height agreeing", s.aria[0] === "true" && s.heights[0] > 0,
     "aria=" + s.aria[0] + " h=" + s.heights[0]);

  await p.close();
}

// ------------------------------------------------------------ detail-history
// Entering the player-detail page used to be a pure state swap with no
// history footprint at all -- confirmed live: native OS edge-swipe-back had
// no entry of ours to pop, so it fell through to whatever hash-route entry
// was on the stack before the CURRENT Who's Hot visit (i.e. whichever tab was
// open immediately before it), landing on THAT tab instead of returning here.
//
// Playwright has no literal iOS edge-swipe simulator, so page.goBack() is
// used as the closest available equivalent: it drives the same underlying
// primitive a native gesture does (moves the browser's real session-history
// position back by one, firing a genuine popstate) rather than anything the
// app's own click/touch handlers are involved in. That is precisely the path
// the fix's popstate listener exists for, and precisely the path the original
// bug happened on.
async function detailHistoryChecks(browser, base) {
  const p = await newPage(browser);
  await openHot(p, base);
  await p.waitForTimeout(600);

  // ---- reproduce the ORIGINAL bug's exact setup ----
  // Visit Players, then come back to Who's Hot, THEN open a detail view. Before
  // the fix this is exactly the sequence that made native back land on Players.
  await goRoute(p, "#/players");
  await goRoute(p, "#/");
  await p.waitForTimeout(200);

  await p.evaluate(() => window.scrollTo(0, 300));
  await p.waitForTimeout(100);
  const scrollBeforeOpen = await p.evaluate(() => window.scrollY);
  await p.evaluate(() => document.querySelectorAll(".player-row")[1].click());
  await p.waitForTimeout(300);

  const opened = await p.evaluate(() => ({
    hash: location.hash,
    state: history.state,
    onDetail: !!document.querySelector(".pcat-list"),
  }));
  ok("opening detail pushes a history entry", opened.state && opened.state.whosHotDetail === true,
     JSON.stringify(opened.state));
  ok("  without changing the hash (router must not see this)", opened.hash === "#/", opened.hash);

  // ---- the actual regression test: real back-navigation, not the in-app button ----
  await p.goBack();
  await p.waitForTimeout(400);
  const afterNativeBack = await p.evaluate(() => ({
    hash: location.hash,
    appHidden: document.getElementById("app").hidden,
    insightsHidden: document.getElementById("insightsView").hidden,
    onList: !!document.querySelector(".board"),
    scroll: window.scrollY,
    activeTab: document.querySelector('.tab[aria-current="page"]').getAttribute("data-route"),
  }));
  ok("native back-navigation returns to the Who's Hot LIST, not the previous tab",
     afterNativeBack.onList && !afterNativeBack.appHidden && afterNativeBack.insightsHidden,
     JSON.stringify(afterNativeBack));
  ok("  the active tab is still Who's Hot", afterNativeBack.activeTab === "whos-hot",
     afterNativeBack.activeTab);
  ok("  the hash never changed (router took no part in this)",
     afterNativeBack.hash === "#/", afterNativeBack.hash);
  ok("  scroll position survives the round trip",
     afterNativeBack.scroll === scrollBeforeOpen,
     "before=" + scrollBeforeOpen + " after=" + afterNativeBack.scroll);

  // ---- the in-app back button: same destination, and the stack stays flat ----
  // history.length never DECREASES on back() (it only repositions; going back
  // leaves a now-stale forward entry sitting past the current position), so
  // flatness is only observable by comparing length AFTER each round trip
  // completes: the next push must truncate that stale forward entry rather
  // than stacking a new one behind it. Two full round trips, different rows.
  const lens = [];
  for (let i = 0; i < 2; i++) {
    await p.evaluate((idx) => document.querySelectorAll(".player-row")[idx].click(), i);
    await p.waitForTimeout(250);
    await p.evaluate(() => document.querySelector("#backBtn").click());
    await p.waitForTimeout(250);
    lens.push(await p.evaluate(() => history.length));
  }
  ok("in-app back button also returns to the list",
     await p.evaluate(() => !!document.querySelector(".board")));
  ok("  repeated visits to different rows do not deepen the history stack",
     lens[0] === lens[1], "lengths=" + lens.join(","));

  // ---- scroll survives the in-app back button too, not just native back ----
  await p.evaluate(() => window.scrollTo(0, 250));
  await p.waitForTimeout(100);
  const scrollBeforeBtn = await p.evaluate(() => window.scrollY);
  await p.evaluate(() => document.querySelectorAll(".player-row")[2].click());
  await p.waitForTimeout(300);
  await p.evaluate(() => document.querySelector("#backBtn").click());
  await p.waitForTimeout(300);
  const scrollAfterBtn = await p.evaluate(() => window.scrollY);
  ok("scroll position survives the in-app back button",
     scrollAfterBtn === scrollBeforeBtn,
     "before=" + scrollBeforeBtn + " after=" + scrollAfterBtn);

  // ---- the hand-rolled swipe-to-dismiss gesture, kept deliberately untouched
  // by this fix, still has to work: real Touch objects, not plain shapes, or
  // Chromium rejects the TouchEvent construction outright.
  await p.evaluate(() => window.scrollTo(0, 180));
  await p.waitForTimeout(100);
  const scrollBeforeSwipe = await p.evaluate(() => window.scrollY);
  await p.evaluate(() => document.querySelectorAll(".player-row")[0].click());
  await p.waitForTimeout(300);
  const lenBeforeSwipe = await p.evaluate(() => history.length);
  await p.evaluate(() => {
    const target = document.querySelector("#app .wrap");
    function fire(type, x, y) {
      const t = new Touch({ identifier: 0, target, clientX: x, clientY: y });
      const ev = new TouchEvent(type, {
        touches: type === "touchend" ? [] : [t], changedTouches: [t],
        bubbles: true, cancelable: true,
      });
      document.getElementById("app").dispatchEvent(ev);
    }
    fire("touchstart", 20, 400);
    fire("touchmove", 60, 400);
    fire("touchmove", 160, 400); // clearly rightward, past the 12px decide threshold
    fire("touchend", 160, 400);
  });
  await p.waitForTimeout(400); // 180ms slide transition + goBack()'s 170ms setTimeout
  const afterSwipe = await p.evaluate(() => ({
    onList: !!document.querySelector(".board"), scroll: window.scrollY, len: history.length,
  }));
  ok("the hand-rolled swipe gesture still returns to the list, untouched by this fix",
     afterSwipe.onList, JSON.stringify(afterSwipe));
  ok("  and still restores scroll", afterSwipe.scroll === scrollBeforeSwipe,
     "before=" + scrollBeforeSwipe + " after=" + afterSwipe.scroll);
  ok("  and still pairs its own push/pop (flat stack)", afterSwipe.len === lenBeforeSwipe,
     "before=" + lenBeforeSwipe + " after=" + afterSwipe.len);

  await p.close();
}

// ------------------------------------------------------------- ai-note
// The AI note is a SECOND, NESTED disclosure inside the row-level accordion,
// and the two are independent: a note lives inside an open row, so opening a
// row must not reveal its note and revealing a note must not disturb the row.
// That independence is the thing most likely to break silently -- nothing
// throws, the card just starts giving away the paragraph it was meant to defer
// (or the row starts collapsing when you tap the badge).
//
// Also covers the shared-component claim. .ai-summary is emitted by
// gameInsight, playerInsight, teamInsight and the gallery from ONE function, so
// forking the behaviour per screen is the regression to watch for: the checks
// run the same assertions on Games and on Players.
//
// GATED ON data.aiInsightsEnabled. config.yaml has ai_insights.enabled: false,
// so real pipeline output carries the flag false and Cards.aiSummary returns ""
// for every entity -- there is no note to disclose and every assertion below is
// unanswerable. That is not a regression, it is the flag doing its job, so the
// disclosure checks are skipped. What replaces them is the flag's OWN contract,
// which is just as testable and currently untested: nothing renders a note
// anywhere. Skipping outright would leave that unverified, and a leak past a
// disabled flag is the more expensive bug of the two -- it ships AI prose from
// a build that was configured to have none.
//
// The fixture omits the key entirely, which is the third case on purpose:
// insights.js defaults AI_ENABLED true on absence (mock-insights.json predates
// the flag), so `node tools/verify/run.js` after make_fixture still runs the
// full disclosure suite. Point VERIFY_ROOT at a built site/ to exercise the
// disabled path against what actually deploys.
async function aiNoteChecks(browser, base) {
  const p = await newPage(browser);
  await p.goto(base + "/index.html", { waitUntil: "domcontentloaded" });
  await p.waitForTimeout(600);

  // Read from the same data.json the app just fetched, not from config.yaml:
  // this asserts against the artefact under test, which is the only thing that
  // can be wrong here. A built site/ carries its own data.json.
  const aiEnabled = JSON.parse(
    fs.readFileSync(path.join(WEB, "data.json"), "utf8")).aiInsightsEnabled !== false;
  if (!aiEnabled) {
    console.log("  SKIP  disclosure checks -- data.json has aiInsightsEnabled: false");
    for (const route of ["#/games", "#/players"]) {
      await goRoute(p, route);
      await p.waitForTimeout(300);
      // Open a row: the note is built lazily inside it, so an unopened row
      // would report zero notes whether the flag worked or not.
      const row = route === "#/games" ? ".gr-row" : ".pi-row";
      await p.click(row);
      await p.waitForTimeout(400);
      const found = await p.evaluate(() => ({
        boxes: document.querySelectorAll(".ai-summary").length,
        heads: document.querySelectorAll("[data-ainote]").length,
      }));
      ok("the flag is off, so " + route + " renders no AI note",
         found.boxes === 0 && found.heads === 0,
         "ai-summary=" + found.boxes + " data-ainote=" + found.heads);
      // The gate is on the note alone -- the deterministic card must survive it.
      const detail = await p.$$eval(
        route === "#/games" ? ".gr-item.is-open .gr-detail" : ".pi-item.is-open .pi-detail",
        (e) => e.length);
      ok("  and the row still opens its deterministic detail", detail === 1,
         "open details=" + detail);
    }
    await p.close();
    return;
  }

  const state = () => p.evaluate(() => {
    const box = document.querySelector(".ai-summary");
    if (!box) return null;
    const btn = box.querySelector("[data-ainote]");
    const body = box.querySelector(".ai-body");
    return {
      revealed: box.classList.contains("is-revealed"),
      aria: btn && btn.getAttribute("aria-expanded"),
      isButton: btn && btn.tagName,
      rows: body && getComputedStyle(body).gridTemplateRows,
      // The measured height of the clipped inner is what the user actually
      // gets; the class could be right while the CSS silently failed.
      innerH: Math.round(box.querySelector(".ai-body-inner").getBoundingClientRect().height),
      openRows: document.querySelectorAll(".gr-item.is-open").length,
    };
  });

  // ---- Games ----
  await goRoute(p, "#/games");
  await p.click(".gr-row");
  await p.waitForTimeout(400);
  let s = await state();
  ok("games: an expanded row renders an AI note", s !== null);
  ok("  it is collapsed on open", s.revealed === false && s.aria === "false",
     "revealed=" + s.revealed + " aria-expanded=" + s.aria);
  ok("  and collapsed means zero height, not just an unset class", s.innerH === 0, s.innerH + "px");
  // Row-level and note-level state must not have been conflated.
  ok("  opening the row did not reveal the note", s.openRows === 1 && !s.revealed,
     "openRows=" + s.openRows + " revealed=" + s.revealed);
  // A real button, so the platform supplies Enter/Space and focus.
  ok("  the control is a real button", s.isButton === "BUTTON", String(s.isButton));
  // Through getByRole, not textContent: the chevron is aria-hidden, so it is in
  // the text but must NOT be in the accessible name. textContent cannot tell the
  // difference and would pass on a button that announces "AI Note >" to a screen
  // reader. This runs the real accessible-name computation.
  const named = await p.getByRole("button", { name: "AI Note", exact: true }).count();
  ok("  named by the badge, with the chevron excluded", named >= 1, "matches=" + named);

  await p.click("[data-ainote]");
  await p.waitForTimeout(450);
  s = await state();
  ok("games: tapping the header reveals it", s.revealed === true && s.aria === "true",
     "revealed=" + s.revealed + " aria-expanded=" + s.aria);
  ok("  the body actually has height", s.innerH > 0, s.innerH + "px");
  ok("  it uses the grid-rows mechanism, not display", s.rows !== "0px", s.rows);
  ok("  revealing the note left the row open", s.openRows === 1, "openRows=" + s.openRows);

  await p.click("[data-ainote]");
  await p.waitForTimeout(450);
  s = await state();
  ok("games: tapping again collapses it", s.revealed === false && s.innerH === 0,
     "revealed=" + s.revealed + " innerH=" + s.innerH);

  // The clamp/"Read full note" pair this disclosure replaced. Two gates on one
  // paragraph was the thing being removed, so its return is a regression.
  const stale = await p.evaluate(() => ({
    readmore: document.querySelectorAll("[data-readmore], .ai-readmore").length,
    clamped: document.querySelectorAll(".ai-summary.clamp").length,
  }));
  ok("no second gate behind the first", stale.readmore === 0 && stale.clamped === 0,
     "readmore=" + stale.readmore + " clamp=" + stale.clamped);

  // ---- Players: same component, so the same behaviour, unforked ----
  // The players list is an accordion now ("players: collapsible rows, accordion
  // like Games"), so playerInsight -- and the AI note inside it -- is built
  // lazily into .pi-detail-inner on first tap, exactly like gameInsight. These
  // checks used to read the note straight off #/players because the card was
  // rendered inline there; that is no longer a thing the page does, so the row
  // gets opened first, the same way the Games half above does.
  const noteCount = () => p.$$eval(".ai-summary", (e) => e.length);
  await goRoute(p, "#/players");
  await p.waitForTimeout(300);
  ok("players: the list arrives with no note built yet", (await noteCount()) === 0,
     "notes=" + (await noteCount()));
  await p.click(".pi-row");
  await p.waitForTimeout(400);
  s = await state();
  ok("  an expanded row renders one", s !== null);
  ok("  collapsed on open, same as games", s.revealed === false && s.innerH === 0,
     "revealed=" + s.revealed + " innerH=" + s.innerH);
  await p.click("[data-ainote]");
  await p.waitForTimeout(450);
  s = await state();
  ok("  and reveals the same way", s.revealed === true && s.innerH > 0,
     "revealed=" + s.revealed + " innerH=" + s.innerH);

  // Same guarantee the row accordion has: state is a class on re-rendered DOM,
  // so leaving and returning must reset it rather than restore it. With the
  // accordion that now holds at BOTH levels -- the row closes, and the note
  // behind it comes back collapsed rather than remembering it was open.
  await goRoute(p, "#/games");
  await goRoute(p, "#/players");
  await p.waitForTimeout(300);
  ok("  leaving and returning closes the row that held it", (await noteCount()) === 0,
     "notes=" + (await noteCount()));
  await p.click(".pi-row");
  await p.waitForTimeout(400);
  s = await state();
  ok("  and its note is rebuilt collapsed, not restored open",
     s !== null && s.revealed === false && s.innerH === 0,
     s && "revealed=" + s.revealed + " innerH=" + s.innerH);

  await p.close();
}

// ------------------------------------------------------------- track record
// THE PAGE THE BETS TAB BECAME (2026-12-24, "#/record"). The Signal Score's picks and their
// record, the price comparisons, the reference tickets' record and what each word means.
// The promo form, the "+" buttons, the tray and the named tickets went to Parlay (its own
// group, below), with their checks. Two pieces of code stayed here undrawn, and are held to
// parlay_boost.py's own numbers: `suggest`, and the one reading of an odds field.
async function recordPageChecks(browser, base) {
  const p = await newPage(browser);
  const problems = collectProblems(p, base);
  await p.goto(base + "/index.html", { waitUntil: "domcontentloaded" });
  await p.waitForTimeout(500);
  await goRoute(p, "#/record");
  const heads = async (pg) => pg.$$eval("#insightsRoot .bet-picks .bet-h", (n) => n.map((x) => x.textContent.replace(/\s+/g, " ").trim()));
  const pressed = async (pg) => pg.$eval('.bet-filter[aria-pressed="true"]', (x) => x.getAttribute("data-bet-sport"));
  // NFL FIRST (owner, 2026-11-11) when the board's rows carry no start instant (the
  // fixture's do not), so no day can be named.
  const opening = await heads(p);
  ok("track record: opens on the NFL filter when no row has a day", (await pressed(p)) === "nfl");
  ok("  showing NFL only, in two lists named for their odds and nothing else",
     opening.join(" | ") === "Signal Score picks 3 | Longer odds 1 · longer than -200 · 1 at your singles line (-150 or longer) | Shorter odds 2 · -200 or shorter", opening.join(" | "));
  // Exercise the mobile report with deterministic pending and graded replays.
  await p.route("**/roi.json*", route => route.fulfill({ json: {
    rows: [], paper: { observations: 0, n: 0, pending: 0, roi: null, last_quote_clv: null, clv_n: 0 },
    reports: {
      "Forward · NBA": { current: { n: 0, wins: 0, roi: null } },
      "NBA · replay": { current: { n: 25, wins: 16, roi: -0.05 }, blend: { n: 20, wins: 15, roi: 0.03, paired_delta_ci: [-0.16, 0.14] } }
    }
  } }));
  const viewport = p.viewportSize();
  await p.setViewportSize({width: 320, height: 700});
  await p.click(".bet-review > summary");
  await p.waitForSelector(".roi-lab .pending");
  ok("forward models awaiting results do not report a zero return", !(await p.$(".model td")));
  ok("the comparison is labelled hypothetical, and says no other book confirmed these prices", await p.$eval(".roi-lab", el =>
    el.dataset.evidence === "hypothetical" && (el.querySelector(".ev") || {}).textContent === "Hypothetical" &&
    el.textContent.includes("Not a reason to bet") && el.textContent.includes("No other book confirmed these prices")));
  await p.selectOption(".roi-lab .which", {index: 1});
  ok("mobile comparison keeps the return, named as one nobody made, and its uncertainty visible without horizontal scrolling",
    await p.$eval(".roi-lab", el => (el.querySelector('.model [data-label="Return, if bet"] .neg') || {}).textContent === "-5.00%" &&
      (el.querySelector('.model [data-label="Return, if bet"] .pos') || {}).textContent === "3.00%" && !/\bROI\b/.test(el.textContent) && el.textContent.includes("-16.0 to 14.0") &&
      Array.from(el.querySelectorAll(".scroll")).every(box => box.scrollWidth <= box.clientWidth) &&
      document.body.scrollWidth <= innerWidth));
  await p.click(".bet-review > summary");
  await p.setViewportSize(viewport);
  ok("  every keyed row on screen is NFL",
     (await p.$$eval("#insightsRoot [data-key]", (n) => n.length > 0 && n.every((x) => /^nfl:/.test(x.getAttribute("data-key"))))));
  // The rest of this group reads the whole board, so widen to All -- and the
  // reader's own choice must then stick through every later re-render.
  await p.click('.bet-filter[data-bet-sport="all"]'); await p.waitForTimeout(100);
  const all = await heads(p);
  ok("All shows the longer odds first, with each list's line in its heading",
     all.join(" | ") === "Signal Score picks 8 | Longer odds 3 · longer than -200 · 3 at your singles line (-150 or longer) | Shorter odds 5 · -200 or shorter", all.join(" | "));
  // THE FIXTURE'S CFB record is positive (+6.7% on its 30 edited rows), so the page must NOT
  // say "a loss in every league" here.
  const picksBox = await p.$eval("#insightsRoot .bet-picks", (x) => ({
    records: Array.from(x.querySelectorAll(".graded-grid > div"), v => v.textContent).join("|"),
    warning: (x.querySelector(".graded-warning") || { textContent: "" }).textContent })).catch(() => ({}));
  ok("  each league's wins sit beside what its prices needed, and the return beside neither",
     picksBox.records === "CFB 24 of 30 80%needed 75%|NFL 0 of 1 0%needed 71%", JSON.stringify(picksBox));
  ok("  the return is under its own label, positive and negative alike, without a blanket verdict",
     picksBox.warning === "Hypothetical One unit on each at the last listed price would have returned CFB +6.7%, NFL −100.0%. Nobody confirmed those prices could be had.", JSON.stringify(picksBox));
  await p.click('[data-pick-type="straight"]');
  ok("the Longer odds button leaves its three rows visible", await p.locator(".bet-picks .bet:visible").count() === 3 && await p.isVisible('[data-type="straight"]'));
  await p.click('[data-pick-type="parlay"]');
  ok("  and Shorter odds its five", await p.locator(".bet-picks .bet:visible").count() === 5 && await p.isVisible('[data-type="parlay"]'));
  await p.click('[data-pick-type="all"]');
  // NOTHING HERE BUILDS A TICKET. One place does.
  ok("NO SECOND PLACE TO BUILD A TICKET: no form, no + button, no tray, no ticket named",
     !(await p.$("#insightsRoot .bets input, #insightsRoot .bet-add, #insightsRoot .bet-tray, #insightsRoot .bet-ticket, #insightsRoot .bet-promo, #insightsRoot .bet-games")));
  ok("  it opens with the way back to Picks, says it is not advice, and gives the verified record next",
     await p.$eval("#insightsRoot .bets", (x) => x.children[0].className === "bet-back" && x.children[0].querySelector("a").getAttribute("href") === "#/picks" && x.children[1].classList.contains("bet-authority")) &&
     /^Records and price comparisons, not advice\. Only the Winners list says when something is a bet\./.test(await p.$eval(".bet-authority", (x) => x.textContent)));
  const keyed = await p.$$eval("#insightsRoot .bet-picks .bet", (n) => n.map((x) => [x.getAttribute("data-key"), x.textContent.replace(/\s+/g, " ").trim()]));
  const find = (side) => (keyed.find((k) => k[0].endsWith(":" + side)) || [null, ""])[1];
  const shorter = await p.$$eval('[data-type="parlay"] .bet', bets => bets.map(b => b.dataset.key.split(":").pop()));
  ok("  Signal Score ranks KC above BAY within a list", shorter[0] === "KC" && shorter.indexOf("BAY") > 0, shorter.join(","));
  ok("  and the historical band never shows a gap against today’s price", (await p.$$eval("#insightsRoot .bet-gap", (n) => n.length)) === 0);
  ok("  every row says what its price needs", keyed.length === 8 && keyed.every((r) => /needs \d+%/.test(r[1])), keyed.length + " rows");
  ok("  an underdog with no priced history says so, rather than borrowing a favourite's record",
     /no graded picks at this price yet/.test(find("APP")), find("APP"));
  ok("  a tiny record says it is too few to judge, and no row is called proven or unproven",
     /past picks at similar prices: won 0 of 1 \(0%\), needed 70-80% · too few to judge/.test(find("BUF")) && !keyed.some((r) => /proven/.test(r[1])), find("BUF"));
  ok("  a row shows the market's chance beside what the price needs (BUF: needs 77%, market 74%)", /needs 77%/.test(find("BUF")) && /market 74%/.test(find("BUF")), find("BUF"));
  ok("  a price past the -1000 cap is flagged", /past −1000 cap/.test(find("TULN")), find("TULN"));
  ok("  the pick the book pulled is counted, not hidden", /1 more pick has no price/.test(await p.$eval("#insightsRoot .bets", (x) => x.textContent)));
  ok("  nothing leaks undefined/null/NaN", !/undefined|null|NaN/.test(await p.$eval("#insightsRoot .bets", (x) => x.textContent)));
  const league = await p.evaluate(() => SP.sport && SP.sport.get && SP.sport.get());
  await p.click('.bet-filter[data-bet-sport="nfl"]'); await p.waitForTimeout(100);
  const sports = await p.$$eval("#insightsRoot .bet-sport", (n) => n.map((x) => x.textContent));
  ok("filter: NFL shows only NFL rows, without moving the app-wide league selection", sports.length > 0 && sports.every((s) => s === "NFL") &&
     (await p.evaluate(() => SP.sport && SP.sport.get && SP.sport.get())) === league, sports.join(",") + " " + league);
  // A board with NO NFL leans must open on All, not on an empty NFL list: a fresh page (the
  // default is settled once per page) served the same data.json with its NFL rows taken out.
  const q = await newPage(browser);
  await q.route("**/data.json*", async (route) => {
    const data = JSON.parse(fs.readFileSync(path.join(WEB, "data.json"), "utf8"));
    const b = data.insights.bets;
    ["parlay", "straight", "legs"].forEach((k) => { b[k] = b[k].filter((l) => l.sport !== "nfl"); });
    await route.fulfill({ contentType: "application/json", body: JSON.stringify(data) });
  });
  await q.goto(base + "/index.html", { waitUntil: "domcontentloaded" });
  await q.waitForTimeout(500);
  await goRoute(q, "#/record");
  ok("no NFL games on the board: it opens on All, with every pick showing", (await pressed(q)) === "all" &&
     (await q.$$eval("#insightsRoot .bet-picks .bet", (n) => n.length)) === 5 && !(await q.$('.bet-filter[data-bet-sport="nfl"]')));
  // THE VERDICT WHEN IT IS TRUE: every sport's leans below zero (the real
  // ledger of 2026-12-07's figures, injected) and the page says so, twice.
  const lost = await q.evaluate(() => fetch("data.json").then((r) => r.json()).then((d) => {
    const root = document.getElementById("insightsRoot");
    d.insights.bets.lean_record = {
      cfb: { hits: 186, n: 253, needed: 0.79, roi: -0.074, sport_label: "CFB" },       // needed: made up here
      nba: { hits: 61, n: 90, needed: 0.76, roi: -0.1068, sport_label: "NBA" },
      nfl: { hits: 39, n: 64, roi: -0.1367, sport_label: "NFL" } };
    SP.bets.render(d, root);
    return Array.from(root.querySelectorAll(".graded-grid > div,.graded-warning"), v => v.textContent).join("|");
  }));
  ok("negative results in every league show the records and a warning",
     lost === "CFB 186 of 253 74%needed 79%|NBA 61 of 90 68%needed 76%|NFL 39 of 64 61%|Hypothetical One unit on each at the last listed price would have returned " +
       "CFB −7.4%, NBA −10.7%, NFL −13.7%: a loss in every league. Nobody confirmed those prices could be had.", lost);
  await q.close();
  const wide = await p.evaluate(() => ({
    doc: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    rows: [].filter.call(document.querySelectorAll(".bet"), (r) => r.scrollWidth > r.clientWidth + 1).length,
  }));
  ok("no row overflows, and the page does not scroll sideways at 430px", wide.doc <= 0 && wide.rows === 0, JSON.stringify(wide));
  // The row renders the builder's availability notes. Injected into the live
  // page's own board rather than the fixture, whose games had no QB on the
  // report: this pins the renderer, test_caution_notes pins the data.
  const warn = await p.evaluate(() => {
    const root = document.getElementById("insightsRoot");
    return fetch("data.json").then((r) => r.json()).then((d) => {
      d.insights.bets.parlay.filter((l) => l.sport === "nfl")[0].notes =
        ["CHI QB Caleb Williams: did not practice (hamstring) (week 3 injury report)"];
      SP.bets.render(d, root);
      return [].map.call(root.querySelectorAll(".bet-warn"), (x) => x.textContent);
    });
  });
  ok("a row shows its availability note", warn.length === 1 && /did not practice/.test(warn[0]), warn.join(" | ") || "none");
  // Every definition and caveat, said once, closed at the foot.
  const helpBox = await p.$eval("#insightsRoot .bet-help", (x) => ({ open: x.open, last: x === x.parentNode.lastElementChild, all: x.textContent,
    terms: [].map.call(x.querySelectorAll("dt"), (d) => d.textContent) })).catch(() => ({}));
  ok("the help is closed, last on the page, and defines every term the page uses",
     helpBox.open === false && helpBox.last === true &&
     (helpBox.terms || []).join("|") === "Market’s chance|Suggested parlay|Needs|Market, on this page|Score|Past picks at similar prices|Price edges|Verified|Hypothetical|Forecast accuracy|Against the market|Estimate|A verified bet|Signal Score picks|Reference tickets|Chances|Days",
     JSON.stringify(helpBox.terms));
  ok("  and says there is no edge at the owner's singles line", /At your singles line \(-150 or longer\) there is no measured edge: the model has not beaten the price/.test(helpBox.all));
  await p.click("#insightsRoot .bet-help .bet-fold-h"); await p.waitForTimeout(80);
  await p.click('.bet-filter[data-bet-sport="all"]'); await p.waitForTimeout(100);
  ok("  once opened, it stays open when a tap re-renders the page", (await p.$eval("#insightsRoot .bet-help", (x) => x.open)) === true);

  // THE SEARCH BEHIND THE VERIFIED ANSWER TO A BOOST. bets.js repeats parlay_boost.suggest,
  // and these are that module's own numbers on this same board (test_parlay_boost sections 8
  // and 9). It was read off the ticket cards until they went; the function is what matters,
  // because picks.js answers with it and decision_log.boost_answer grades the same ticket.
  const found = await p.evaluate((legs) => {
    const one = (t) => t ? t.legs.map((l) => l.side + l.display).sort().join(" ") + " " + t.pays + " " + (100 * t.p).toFixed(1) + " " + (100 * t.ev).toFixed(1) + " " + (100 * t.kelly).toFixed(1) : "none";
    const run = (x) => { const s = SP.bets.suggest(legs, Object.assign({ boost: "50", legs: "3", maxlegs: "", total: "", floor: "" }, x)); return one(s.value) + " / " + one(s.growth) + (s.shared.length ? " shares " + s.shared.map((l) => l.side).join() : "") + (s.why ? " " + s.why : ""); };
    return { total: run({ total: "+300" }), open: run({}), single: run({ legs: "1", maxlegs: "1" }), either: run({ legs: "1" }), few: run({ maxlegs: "2" }), small: run({ boost: "5" }), typo: run({ boost: "abc" }), minus: run({ floor: "−200" }),
             num: ["−200", "$1,000", "abc", "", "+300"].map((x) => String(SP.bets.rules.num(x))).join() };
  }, JSON.parse(fs.readFileSync(path.join(WEB, "data.json"), "utf8")).insights.bets.legs);
  ok("THE BOOST SEARCH IS parlay_boost.suggest's: 50%, 3+ legs, +300 names NYM TOR CAR, +686, 15.7%, +23.7%, and WSH CAR BAY, +456, 21.8%, +21.2%",
     /^CAR-148 NYM-109 TOR-136 \+686 15\.7 23\.7 [\d.]+ \/ BAY-380 CAR-148 WSH-110 \+456 21\.8 21\.2 [\d.]+ shares CAR$/.test(found.total), found.total);
  ok("  with no total: the same one, Kelly 3.4%, and WSH CAR SMU, +335, 27.6%, +20.1%, Kelly 6.0%",
     found.open === "CAR-148 NYM-109 TOR-136 +686 15.7 23.7 3.4 / CAR-148 SMU-9000 WSH-110 +335 27.6 20.1 6.0 shares CAR", found.open);
  ok("  a boosted single: NYM -109, +138, 49.9%, +18.5%, Kelly 13.5%, and with no maximum the parlay and that single",
     found.single === "NYM-109 +138 49.9 18.5 13.5 / NYM-109 +138 49.9 18.5 13.5" && /^CAR-148 NYM-109 TOR-136 \+686 .* \/ NYM-109 \+138 /.test(found.either), found.single + " | " + found.either);
  ok("  a maximum under the minimum names nothing and says why, and a 5% boost is worth no ticket",
     found.few === "none / none the most legs allowed is fewer than the fewest" && !(+(found.small.match(/\+\d+ [\d.]+ (-?[\d.]+)/) || [])[1] > 0), found.few + " | " + found.small);
  ok("  a field that is not a number is ignored, not read as zero, and a phone's minus sign is a minus",
     /no boost entered$/.test(found.typo) && !/CWS|BUF|KC|BAY|SMU/.test(found.minus) && found.num === "-200,null,null,null,300", found.typo + " | " + found.minus + " | " + found.num);

  // A LEG AT EXACTLY THE SHORTEST PRICE AN OFFER ALLOWS (2026-12-26). The board's decimal is
  // rounded to six places, so -155 was "shorter than -155". Every minimum from -101 to -400
  // and even money both ways, against Python's own answers (make_fixture._leg_minimum): the
  // leg a point shorter, the leg at it, a point longer.
  const limit = JSON.parse(fs.readFileSync(path.join(WEB, "data.json"), "utf8")).verify_leg_minimum;
  if (!limit) ok("leg minimum: the fixture carries Python's answers", !IS_SOURCE_TREE);
  else {
    const page = await p.evaluate((table) => {
      const one = (floor, leg) => SP.bets.suggest([Object.assign({ sport: "nfl", id: "1", side: "A", display: "", fair: 0.5 }, leg)], { boost: "50", legs: "1", maxlegs: "1", total: "", floor: String(floor) }).eligible;
      const exact = (a) => 1 + (a > 0 ? a / 100 : 100 / -a), six = (a) => +exact(a).toFixed(6);
      return table.map((r) => ({ floor: r.floor, legs: r.legs, board: r.legs.map((a) => one(r.floor, { american: a, decimal: six(a) })).join(""),
        exact: r.legs.map((a) => one(r.floor, { decimal: exact(a) })).join(""), rounded: r.legs.map((a) => one(r.floor, { decimal: six(a) })).join("") }));
    }, limit.table);
    const at = (f) => (page.find((r) => r.floor === f) || {}).board;
    ok("A LEG AT EXACTLY THE SHORTEST PRICE ALLOWED IS ALLOWED: at a -155 minimum -156 is out, -155 and -154 are in",
       at(-155) === "011" && page.find((r) => r.floor === -155).legs.join() === "-156,-155,-154", JSON.stringify(page.find((r) => r.floor === -155)));
    ok("  even money is one price however the leg or the offer spells it, and -200 and -250 are as they were",
       at(-100) === "011" && at(100) === "011" && at(-200) === "011" && at(-250) === "011", [at(-100), at(100), at(-200), at(-250)].join());
    const other = page.filter((r, i) => JSON.stringify(r) !== JSON.stringify(limit.table[i]));
    ok("  THE PAGE AND PYTHON AGREE AT ALL 302 MINIMUMS, with an American price and without one",
       page.length === 302 && other.length === 0 && page.every((r) => r.board === "011" && r.exact === "011"), other.length + " differ, the first " + JSON.stringify(other[0]));
  }

  // A TICKET AT EXACTLY THE LOWEST TOTAL AN OFFER ALLOWS (2026-12-26): the same rounding,
  // multiplied. Every ticket near enough a line for it to matter, with the truth from whole
  // numbers and Python's answer beside it (make_fixture._total_minimum). The calculator works
  // from exact prices and never had the fault, so it is held to the same list.
  const totals = JSON.parse(fs.readFileSync(path.join(WEB, "data.json"), "utf8")).verify_total_minimum;
  if (!totals) ok("total minimum: the fixture carries Python's answers", !IS_SOURCE_TREE);
  else {
    const said = await p.evaluate((rows) => rows.map(([total, legs]) => {
      const dec = (a) => 1 + (a > 0 ? a / 100 : 100 / -a), sign = (n) => (n > 0 ? "+" : "") + n, n = String(legs.length);
      const board = legs.map((a, i) => ({ sport: "nfl", id: String(i), side: "S" + i, display: sign(a), american: a, decimal: +dec(a).toFixed(6), fair: 0.5 }));
      const exact = legs.map((a, i) => ({ dec: dec(a), game: String(i), side: "S" + i }));
      return [SP.bets.suggest(board, { boost: "50", legs: n, maxlegs: n, total: sign(total), floor: "" }).qualifying,
        SP.offerMath.misfit(exact, exact.reduce((x, l) => x * l.dec, 1), { min: legs.length, max: null, floor: null, total: total, day: null, sports: [] }).length ? 0 : 1];
    }), totals);
    const near = totals.map((r, i) => ({ total: r[0], legs: r[1].join("/"), truth: r[2], python: r[3], page: said[i][0], calculator: said[i][1] }));
    const of = (t, l) => near.find((x) => x.total === t && x.legs === l) || {};
    ok("A TICKET AT EXACTLY THE LOWEST TOTAL IS ALLOWED: -200 and -300 at +100, and -155 alone at -155 with -156 out",
       of(100, "-200/-300").page === 1 && of(-155, "-155").page === 1 && of(-155, "-156").page === 0 && of(-155, "-154").page === 1, JSON.stringify([of(100, "-200/-300"), of(-155, "-155")]));
    ok("  and it is no looser: -258/-282/-303, a hundred-thousandth of a point short of +150, was let in and is refused",
       of(150, "-258/-282/-303").page === 0, JSON.stringify(of(150, "-258/-282/-303")));
    const wrong = near.filter((x) => x.page !== x.truth || x.python !== x.truth), calc = near.filter((x) => x.calculator !== x.truth);
    ok("  THE PAGE AND PYTHON ARE RIGHT ON ALL 1,267 TICKETS ROUNDING COULD DECIDE", near.length === 1267 && !wrong.length, near.length + " tickets, " + wrong.length + " wrong, the first " + JSON.stringify(wrong[0]));
    ok("  and the boost calculator says the same of every one", !calc.length, calc.length + " wrong, the first " + JSON.stringify(calc[0]));
    const kept = await p.evaluate(() => { const legs = [-300, -200].map((a, i) => ({ sport: "nfl", id: String(i), side: "S" + i, display: String(a), american: a, decimal: +(1 + 100 / -a).toFixed(6), fair: [0.74, 0.65][i] }));
      const run = (total) => { const t = SP.bets.suggest(legs, { boost: "50", legs: "2", maxlegs: "2", total: total, floor: "" }).value; return t && [t.ev, t.p, t.pays]; }; return [run("+100"), run(""), 0.74 * 0.65 * (1 + (legs[0].decimal * legs[1].decimal - 1) * 1.5) - 1]; });
    ok("  only who qualifies changed: what that ticket pays and is worth still comes from the board's own prices",
       !!kept[0] && JSON.stringify(kept[0]) === JSON.stringify(kept[1]) && Math.abs(kept[0][0] - kept[2]) < 1e-12 && kept[2] < 0.2025 - 3e-7, JSON.stringify(kept));
  }

  // A GAME THAT HAS STARTED IS NOT ON THE BOARD. BUF's game an hour gone and KC's an hour
  // away (start_utc is the one field edited; the fixture's rows predate it and carry none,
  // which must keep them listed).
  const g = await newPage(browser);
  await g.route("**/data.json*", async (route) => {
    const data = JSON.parse(fs.readFileSync(path.join(WEB, "data.json"), "utf8"));
    // A start belongs to a GAME: both of its sides among the legs get it.
    const when = {};
    data.insights.bets.parlay.forEach((l) => {
      if (l.side === "BUF") when[l.id] = l.start_utc = new Date(Date.now() - 3600e3).toISOString();
      if (l.side === "KC") when[l.id] = l.start_utc = new Date(Date.now() + 3600e3).toISOString();
    });
    data.insights.bets.legs.forEach((l) => { if (when[l.id]) l.start_utc = when[l.id]; });
    // boost_log.summary's shape (2026-12-06): the counts, the range the
    // tickets would land in if the prices were right, and the legs.
    data.insights.bets.ticket_log = { logged: 9, settled: 6, reduced: 1, cashed: 2, cash_rate: 2 / 6,
      expected_rate: 0.21, roi: 0.4, expected_roi: 0.22,
      null: { cash: [0.0, 0.5], roi: [-1.0, 1.85], cash_p: 0.41, roi_p: 0.55 },
      legs: { n: 14, won: 8, rate: 8 / 14, fair: 0.6437, gap: 8 / 14 - 0.6437, gap_ci: [-0.231, 0.094], days: 3 } };
    // The old rule's record (boost_log.summary(rule="lean")), its own line.
    data.insights.bets.ticket_log_lean = { logged: 122, settled: 103, reduced: 0, cashed: 10, cash_rate: 10 / 103,
      expected_rate: 0.227, roi: -0.525, expected_roi: 0.208,
      null: { cash: [0.068, 0.495], roi: [-0.705, 1.939], cash_p: 0.19, roi_p: 0.19 },
      legs: { n: 72, won: 42, rate: 42 / 72, fair: 0.649, gap: 42 / 72 - 0.649, gap_ci: [-0.193, 0.038], days: 20 } };
    await route.fulfill({ contentType: "application/json", body: JSON.stringify(data) });
  });
  await g.goto(base + "/index.html", { waitUntil: "domcontentloaded" });
  await g.waitForTimeout(500);
  await goRoute(g, "#/record");
  ok("a board with a dated row opens on that row's day",
     (await pressed(g)) === "day:" + new Date(Date.now() + 3600e3).toLocaleDateString("en-CA", { timeZone: "America/New_York" }));
  await g.click('.bet-filter[data-bet-sport="all"]'); await g.waitForTimeout(80);
  const gSides = await g.$$eval("#insightsRoot [data-key]", (n) => n.map((x) => x.getAttribute("data-key").split(":").pop()));
  ok("a game that has started is off the board; one still to start, and rows with no time, stay",
     gSides.indexOf("BUF") < 0 && gSides.indexOf("KC") >= 0 && gSides.indexOf("CAR") >= 0, gSides.join(","));
  const gHeads = await heads(g);
  ok("  the counts drop with it, and the page says a game has started",
     /^Signal Score picks 7$/.test(gHeads[0] || "") && /^Shorter odds 4 /.test(gHeads[2] || "") &&
     /1 game has started and is off the board/.test(await g.$eval("#insightsRoot .bets", (x) => x.textContent)), gHeads.join(" | "));
  const logLine = await g.$eval("#insightsRoot .bet-log", (x) => x.textContent).catch(() => "");
  ok("the ticket record gives its counts, cash rate and return against what was stated",
     /^Hypothetical .*2 of 6 reference tickets cashed \(33%, against 21% stated\)\. Nobody was offered these promos\./.test(logLine) &&
     /\$1 on each would have returned \+40%, against \+22% stated/.test(logLine), logLine);
  ok("  then the range those tickets would land in if the prices were right, and where they landed",
     /They share legs, so if every leg had won as often as its price said they would have cashed 0% to 50% of the time and returned −100% to \+185%: what happened is inside that range\./.test(logLine), logLine);
  ok("  then the legs against their prices, with the interval",
     /Their 14 legs won 57% against 64% by their prices \(−7\.2 points, −23 to \+9\)\./.test(logLine) &&
     !/NaN|undefined|null|Too few/.test(logLine), logLine);
  ok("  the record is folded, its summary labelled and carrying the count, never the return",
     (await g.$eval("#insightsRoot .bet-recordbox", (x) => x.open).catch(() => null)) === false &&
     (await g.$eval("#insightsRoot .bet-recordbox .bet-fold-h", (x) => x.textContent.replace(/\s+/g, " ").trim()).catch(() => "")) ===
       "Ticket record Hypothetical 2 of 6 cashed (33%), 21% stated" &&
     !(await g.isVisible("#insightsRoot .bet-log")));
  const logLines = await g.$$eval("#insightsRoot .bet-log", (n) => n.map((x) => x.textContent));
  ok("ONE RECORD PER RULE: the current rule's record is named as such, and the old lean-only tickets get their own line",
     logLines.length === 2 && /^Hypothetical Ticket record \(every priced side, from 2026-12-07\): 2 of 6/.test(logLines[0]) &&
     /^Hypothetical Before that, tickets built from the model’s leans only: 10 of 103 reference tickets cashed \(10%, against 23% stated\)\. .*would have returned −53%/.test(logLines[1]),
     logLines.join(" | "));
  // THE REFERENCE TICKETS ARE NOT THE SUGGESTED PARLAY, whose record nobody keeps.
  ok("  and the help keeps them apart from the suggested parlay",
     /Reference ticketsthe tickets our search names each morning for five typical boosts nobody was offered.*They are not the suggested parlay, which has no record yet\./.test(await g.$eval(".bet-help", (x) => x.textContent)));
  await g.close();
  ok("  and with nothing logged the page says nothing about a record",
     !(await p.$("#insightsRoot .bet-log")) && !(await p.$("#insightsRoot .bet-recordbox")));

  // LINE SHOPPING (2026-12-03, line_shop.py). The fixture board predates it,
  // so the default page must show no shop line and no price-edges section;
  // then the board is given what line_shop.attach produced on
  // test_line_shop's edited capture (CLE -150 at BetRivers against
  // Pinnacle's 61.0%, +1.7%), and a second time with no edge at all.
  ok("line shop: a board without snapshots shows no best-price line and no price-edges section",
     !(await p.$("#insightsRoot .bet-shop")) && !(await p.$("#insightsRoot .bet-edges")));
  // In an isolated fixture, duplicating live prices, skipping the market
  // fallback and sport filter, claiming EV and retaining started games
  // failed exactly the five snapshot checks (2026-12-21).
  const shopPage = async (edges, expired = false) => {
    const s = await newPage(browser);
    await s.route("**/data.json*", async (route) => {
      const data = JSON.parse(fs.readFileSync(path.join(WEB, "data.json"), "utf8"));
      const b = data.insights.bets;
      const captured = new Date(Date.now() - 120e3).toISOString();
      const expires = new Date(Date.now() + (expired ? -60e3 : 600e3)).toISOString();
      // The leans and the market legs both carry line_shop.attach's line.
      b.parlay.concat(b.legs).forEach((l) => {
        if (l.side === "BUF") l.shop = { best_american: -320, best_book: "FanDuel", draftkings: -340,
          fair: 0.7412, edge: -0.0274, in_band: true, captured_at: "2026-12-03T20:30:00Z", books: 5 };
        // The owner's case (DraftKings only): the best price is the row's own.
        if (l.side === "KC") {
          l.american = -179;
          l.display = "-179";
          l.shop = { best_american: -179, best_book: "DraftKings", draftkings: -179,
          fair: 0.61004, edge: -0.04391, in_band: true, captured_at: "2026-12-03T20:30:00Z", books: 2 };
        }
        if (l.shop) Object.assign(l.shop, { captured_at: captured, expires_at: expires });
      });
      b.edges = edges.map(e => ({ ...e, captured_at: captured, expires_at: expires, minimum_american: -156 }));
      b.shop_captured_at = captured;
      const buf = b.parlay.find(l => l.side === "BUF");
      b.price_snapshots = [{ sport: buf.sport, id: buf.id, start_utc: future, until: future, captured_at: captured,
        away: { side: "BUF", american: -320, book: "FanDuel", fair: 0.7412 },
        home: { side: buf.opponent, american: 285, book: "DraftKings", fair: 0.2588 } }];
      b.shop_reference = "Pinnacle";
      b.shop_books = "DraftKings";
      await route.fulfill({ contentType: "application/json", body: JSON.stringify(data) });
    });
    await s.goto(base + "/index.html", { waitUntil: "domcontentloaded" });
    await s.waitForTimeout(500);
    await goRoute(s, "#/record");
    await s.click('.bet-filter[data-bet-sport="all"]'); await s.waitForTimeout(80);
    return s;
  };
  const future = new Date(Date.now() + 6 * 3600e3).toISOString();
  const sp1 = await shopPage([{ sport: "nba", id: "401910087", side: "CLE", opponent: "CHI", at_home: false,
    best_american: -150, best_book: "BetRivers", draftkings: -179, fair: 0.61004, edge: 0.01673,
    in_band: true, start_utc: future, captured_at: "2026-12-03T20:30:00Z", books: 5 }]);
  const shopRow = await sp1.$eval('.bet-picks .bet[data-key*=":BUF"] .bet-shop', (x) => x.textContent).catch(() => "");
  ok("line shop: a row names its best price and book, DraftKings' beside it, and what it is worth at Pinnacle's chance",
     /^Best −320 at FanDuel \(DraftKings −340\) · Pinnacle 74\.1% · worth −2\.7% per \$1 · .* ET · expires .* ET$/.test(shopRow), shopRow);
  const dkRow = await sp1.$eval('.bet[data-key*=":KC"] .bet-shop', (x) => x.textContent).catch(() => "");
  ok("line shop: a DraftKings-only row repeats no price, and shows Pinnacle's chance and the worth",
     !/Best/.test(dkRow) && /^Pinnacle 61\.0% · worth −4\.4% per \$1 · .* ET · expires .* ET$/.test(dkRow), dkRow);
  // ONE FAIR CHANCE PER ROW (2026-12-10): a shopped row drops "market" (its
  // shop line has the sharper chance); a row with no shop line keeps it.
  const facts = async (side) => sp1.$eval('.bet-picks .bet[data-key*=":' + side + '"] .bet-facts', (x) => x.textContent).catch(() => "");
  ok("  a shopped row (KC) prints no 'market' chance; an unshopped one (CAR) still does",
     /needs \d+%/.test(await facts("KC")) && !/market/.test(await facts("KC")) && /market \d+%/.test(await facts("CAR")),
     (await facts("KC")) + " / " + (await facts("CAR")));
  const edgeSec = await sp1.$eval("#insightsRoot .bet-edges", (x) => x.textContent.replace(/\s+/g, " ")).catch(() => "");
  ok("line shop: Price edges lists CLE −150 at BetRivers, Pinnacle chance 61.0%, worth +1.7% per $1",
     /Price edges 1/.test(edgeSec) && /CLE\s*@ CHI\s*−150/.test(edgeSec) && /at BetRivers/.test(edgeSec) &&
     /Pinnacle chance 61\.0%/.test(edgeSec) && /worth \+1\.7% per \$1/.test(edgeSec), edgeSec);
  const edgeOrder = await sp1.$eval("#insightsRoot .bets", (x) => [".bet-picks", ".bet-edges", ".bet-review", ".bet-help"]
    .map((c) => [].indexOf.call(x.children, x.querySelector(c))));
  ok("  price edges follow the picks, with a minimum price and expiry",
     edgeOrder.every((v, i) => v > (i ? edgeOrder[i - 1] : 0)) &&
     /Needs −156 or better · .* ET · expires .* ET/.test(edgeSec),
     edgeOrder.join(",") + " " + edgeSec);
  const help1 = await sp1.$eval("#insightsRoot .bet-help", (x) => x.textContent).catch(() => "");
  ok("  and the help says it is market against market, not yet proven, inside -250..+100",
     /Price edges\s*where DraftKings pays more than Pinnacle’s price says the side is worth/.test(help1) &&
     /model is not consulted/.test(help1) && /Not yet proven here/.test(help1) && /−250 to \+100/.test(help1), help1);
  await sp1.click('.bet-filter[data-bet-sport="nfl"]'); await sp1.waitForTimeout(80);
  ok("line shop: the edges follow the sport filter (none on NFL)",
     /Price edges 0/.test(await sp1.$eval("#insightsRoot .bet-edges", (x) => x.textContent.replace(/\s+/g, " "))));
  const archived = '.bet-picks .bet[data-key*=":BUF"] .bet-snapshot';
  ok("a live row does not repeat the historical price", await sp1.isHidden(archived) && !!(await sp1.$(archived)));
  const advance = (page, minutes) => page.evaluate(m => {
    const now = Date.now();
    Date.now = () => now + m * 60e3;
    document.dispatchEvent(new Event("visibilitychange"));
  }, minutes);
  await advance(sp1, 11);
  const historical = await sp1.$eval(archived, x => x.innerText).catch(() => "");
  ok("quote expiry restores market odds and reveals only a dated, non-actionable snapshot",
    !(await sp1.$(".bet-shop")) && /market \d+%/.test(await facts("KC")) && await sp1.isVisible(archived) &&
    /Snapshot · \w+ \d+, .* ET\s+FanDuel −320 · Pinnacle 74.1%/.test(historical) &&
    !/worth|Needs|expires/.test(historical), historical);
  await sp1.click('.bet-filter[data-bet-sport="cfb"]');
  ok("price snapshots respect the sport filter", !(await sp1.$(".bet-snapshots, .bet-snapshot")));
  await sp1.close();
  const sp2 = await shopPage([{ sport: "nba", id: "expired", side: "CLE", start_utc: future }], true);
  const none = await sp2.$eval("#insightsRoot .bet-edges", (x) => x.textContent.replace(/\s+/g, " ")).catch(() => "");
  ok("line shop: stale feeds remove all expired edges and comparisons, even on static pages",
     /^Price edges 0\s*No current, verified price edges in this view\.$/.test(none.trim()) && !(await sp2.$(".bet-shop")) &&
     !(await sp2.$("#insightsRoot .bet-edges .bet-list")) && !/NaN|undefined|null/.test(none), none);
  await sp2.click(".bet-snapshots summary");
  const archive = await sp2.$eval(".bet-snapshots", x => x.innerText);
  ok("expired on page load keeps the paired prices with an Eastern timestamp and no EV",
     /Historical prices only/.test(archive) && /As of .* ET/.test(archive) && /DraftKings \+285/.test(archive) &&
     !/worth|Needs|expires/.test(archive), archive);
  await advance(sp2, 361);
  ok("kickoff clears the last saved game and its row labels", !(await sp2.$(".bet-snapshots, .bet-snapshot")));
  await sp2.close();

  ok("track record: no console errors or 4xx", problems.length === 0, problems.join("; ") || "clean");
  await p.close();
}

// ------------------------------------------------------- track record by day
// IT OPENS ON THE SOONEST DAY WITH A GAME (2026-12-06; owner: "give me bets every day").
// The fixture board's rows carry no start instant, so the one field each branch reads,
// start_utc, is set relative to the clock running the suite: TOR, CAR and CWS two hours out
// (day A), BUF and BAY a day later (day B), KC two days later (day C); the rest stay undated.
// Days are Eastern dates, computed here the same way the page must.
async function recordDayChecks(browser, base) {
  const day = (ms) => new Date(ms).toLocaleDateString("en-CA", { timeZone: "America/New_York" });
  const now = Date.now();
  // KC tips in the evening Eastern, when the UTC date is already the next
  // one (00:00-03:59 UTC): the first such half hour at least 50 hours out.
  // A page that read days in UTC would put KC under the wrong date.
  let kc = 50;
  while (new Date(now + kc * 3600e3).getUTCHours() > 3) kc += 0.5;
  const at = { TOR: 2, CAR: 2, CWS: 2, BUF: 26, BAY: 26, KC: kc };
  const A = day(now + 2 * 3600e3), B = day(now + 26 * 3600e3), C = day(now + kc * 3600e3);
  const problems = [];
  const open = async (first, held) => {
    const p = await newPage(browser);
    p.problems = collectProblems(p, base);
    await p.route("**/data.json*", async (route) => {
      const data = JSON.parse(fs.readFileSync(path.join(WEB, "data.json"), "utf8")), b = data.insights.bets, when = {};
      // EDIT: two games held back over an unverified quarterback, one a day away
      // and one already started (bet_board.build writes them).
      if (held) b.held = [["JAX", "DAL", 26], ["MIA", "BUF", -1]].map((h) => ({ sport: "nfl", id: h[0], away: h[0], home: h[1],
        start_utc: new Date(now + h[2] * 3600e3).toISOString(), why: [h[0] + " starting quarterback unverified"] }));
      // A start belongs to a GAME: the lean's game id carries it to both of
      // that game's sides among the legs (TOR's opponent CIN, CAR's CLE...).
      b.parlay.concat(b.straight).forEach((l) => {
        if (at[l.side]) when[l.id] = l.start_utc = new Date(now + (at[l.side] === 2 ? first : at[l.side]) * 3600e3).toISOString();
      });
      b.legs.forEach((l) => { if (when[l.id]) l.start_utc = when[l.id]; });
      await route.fulfill({ contentType: "application/json", body: JSON.stringify(data) });
    });
    await p.goto(base + "/index.html", { waitUntil: "domcontentloaded" });
    await p.waitForTimeout(500);
    await goRoute(p, "#/record");
    return p;
  };
  const p = await open(2, true);
  const pressed = (pg) => pg.$eval('.bet-filter[aria-pressed="true"]', (x) => x.getAttribute("data-bet-sport"));
  const chips = await p.$$eval(".bet-filter", (n) => n.map((x) => [x.getAttribute("data-bet-sport"), x.textContent]));
  const sides = async () => (await p.$$eval("#insightsRoot .bet-picks .bet", (n) => n.map((x) => x.getAttribute("data-key").split(":").pop()))).sort().join(",");
  ok("track record by day: one chip per Eastern day, soonest first, then All, then the sports",
     chips.slice(0, 4).map((c) => c[0]).join("|") === ["day:" + A, "day:" + B, "day:" + C, "all"].join("|"), JSON.stringify(chips));
  ok("  the soonest day is labelled Today (or Tomorrow, late in the evening)", chips[0][1] === (A === day(now) ? "Today" : "Tomorrow"), chips[0][1]);
  ok("it opens on the soonest day, with that day's picks: CAR, CWS, TOR", (await pressed(p)) === "day:" + A && (await sides()) === "CAR,CWS,TOR", (await pressed(p)) + " " + (await sides()));
  ok("  with no word of a game held back on another day", !(await p.$("#insightsRoot .bet-held")));
  await p.click('.bet-filter[data-bet-sport="day:' + B + '"]'); await p.waitForTimeout(80);
  ok("the next day's chip shows BUF and BAY", (await sides()) === "BAY,BUF", await sides());
  const held = (await p.$$eval("#insightsRoot .bet-held", (n) => n.map((x) => x.textContent))).join("|");
  ok("  and names the game held back that day, with the reason, not the one that has started",
     held === "Held back: JAX @ DAL (JAX starting quarterback unverified). No bet until it is settled.", held);
  // A list with nothing in view is left out (2026-12-10), not printed as "None on this board".
  const subs = await p.$$eval("#insightsRoot .bet-picks .bet-sub", (n) => n.map((x) => x.textContent.replace(/\s+/g, " ").trim()));
  ok("  both are at shorter odds, and the empty list is left out, not printed empty",
     subs.length === 1 && /^Shorter odds 2 /.test(subs[0]) && !/None on this board/.test(await p.$eval("#insightsRoot .bets", (x) => x.textContent)), subs.join(" | "));
  await p.click('.bet-filter[data-bet-sport="all"]'); await p.waitForTimeout(80);
  ok("rows with no start time are under All, not under any day", /APP/.test(await sides()) && (await sides()).split(",").length === 8, await sides());
  ok("  nothing unreadable", !/NaN|undefined|null/.test(await p.$eval("#insightsRoot .bets", (x) => x.textContent)));
  problems.push(...p.problems); await p.close();
  // Day A's games all under way: it opens on day B instead of an empty day.
  // (A, B and C are a day apart, so distinct dates except within an hour of
  // a daylight-saving change, when this suite is not the thing to trust.)
  const q = await open(-1, false), opened = await pressed(q);
  ok("once a day's games have all started, it opens on the next day with some", opened === "day:" + B, opened + " (expected day:" + B + ")");
  problems.push(...q.problems); await q.close();
  ok("track record by day: no console errors or 4xx", problems.length === 0, problems.join("; ") || "clean");
}

// --------------------------------------------------------------- hot context
// Who's Hot rows say how long a player is on the floor and who he plays next
// (2026-11-12). Both come from fields the fixture's sport does not carry, so
// they are set on the fixture's own top three rows in a copy -- `usage` and a
// per-game `min` on the first, and three games on the slate: one an hour
// away, one an hour gone, one with no start instant at all.
async function hotContextChecks(browser, base) {
  const p = await newPage(browser);
  const problems = collectProblems(p, base);
  let teams = [];
  await p.route("**/data.json*", async (route) => {
    const data = JSON.parse(fs.readFileSync(path.join(WEB, "data.json"), "utf8"));
    const sport = Object.keys(data.sports)[0];
    const rows = data.sports[sport].categories[0].players;
    teams = rows.slice(0, 4).map((r) => r.team_abbr);
    rows[0].usage = { minutes: 26.6, per36: 44.1, prev_minutes: 33.3, prev_games: 3 };
    rows[0].series.forEach((x, i) => { x.min = 20 + i; });
    // The breakdown lines live on per-game (rate) boards, which is what every
    // NBA board is; the fixture's first board is a count, so the same player's
    // rows on the other boards carry the usage too.
    data.sports[sport].categories.forEach((c) => c.players.forEach((r) => {
      if (r.entity === rows[0].entity) r.usage = rows[0].usage;
    }));
    rows[1].usage = { minutes: 31.0, per36: 22.5, prev_minutes: null, prev_games: 1 };
    const game = (away, home, start, startUtc) => ({ id: away + home, sport: sport, away: { abbr: away },
      home: { abbr: home }, start: start, start_utc: startUtc });
    data.insights.games = [
      game("OPP", rows[0].team_abbr, "8:00 PM ET", new Date(Date.now() + 3600e3).toISOString()),
      game(rows[1].team_abbr, "GONE", "7:00 PM ET", new Date(Date.now() - 3600e3).toISOString()),
      game(rows[2].team_abbr, "UND", "9:00 PM ET", null),
    ];
    await route.fulfill({ contentType: "application/json", body: JSON.stringify(data) });
  });
  await openHot(p, base);
  await p.waitForSelector("#app .player-row");
  const subs = await p.$$eval("#app .player-row", (n) => n.slice(0, 4).map((x) => {
    const sub = x.querySelector(".row-sub");
    return sub ? Array.from(sub.children).map((c) => c.textContent).join(" | ") : "";
  }));
  const distinct = new Set(teams.slice(0, 3)).size === 3;
  ok("hot: the fixture's top three rows are on three different clubs (the checks below need it)", distinct, teams.join(","));
  ok("hot: a row shows minutes, what they were before, and the stat per 36",
     /26\.6 min \(was 33\.3\) · 44\.1 per 36/.test(subs[0]), subs[0]);
  ok("  and who he plays next, home or away, with the time",
     /Next: vs OPP · 8:00 PM ET/.test(subs[0]), subs[0]);
  ok("hot: one earlier game is not a baseline: minutes with no 'was'",
     /31\.0 min · 22\.5 per 36/.test(subs[1]) && !/was/.test(subs[1]), subs[1]);
  ok("  and a game that has started is not his next game", !/Next:/.test(subs[1]), subs[1]);
  ok("hot: a game with no start instant is still named (away side: '@')",
     /Next: @ UND · 9:00 PM ET/.test(subs[2]), subs[2]);
  ok("hot: a row with neither says nothing, and nothing unreadable is printed",
     (teams[3] === teams[0] || teams[3] === teams[2] || subs[3] === "") &&
     !/NaN|undefined|null/.test(subs.join(" ")), subs[3]);
  await p.click('#app .player-row[data-rank="1"]');
  await p.waitForSelector(".identity-row");
  const ident = await p.$eval(".identity-sub", (x) => x.textContent);
  ok("hot: the player page names the next game too", /Next: vs OPP · 8:00 PM ET/.test(ident), ident);
  const detail = await p.$eval(".pcat-list", (x) => x.textContent.replace(/\s+/g, " "));
  ok("  and carries his minutes, the earlier minutes and the per-36 rate",
     /Minutes per [A-Za-z]+ ?26\.6/.test(detail) && /Minutes, 3 [a-z]+ before ?33\.3/.test(detail) &&
     /Per 36 minutes ?44\.1/.test(detail), detail.slice(0, 400));
  ok("  with the minutes of each game under its bar", /20m/.test(detail) && /21m/.test(detail), detail.slice(0, 400));
  ok("hot context: no console errors or 4xx", problems.length === 0, problems.join("; ") || "clean");
  await p.close();
}

// ------------------------------------------------------------- boards failed
// A league whose Who's Hot boards FAILED to build says so (2026-12-04). From
// 11-26 to 12-03 NBA's boards raised on every run; the deploy left NBA out of
// data.json's sports, and this screen told the reader "No player leaderboards
// for NBA. Its games and teams are on the Insights tabs" -- CFB's by-design
// line -- under a stamp that read "Updated". generate_stats now writes
// boards_failed, set here on a copy of the fixture with the production error
// verbatim. NBA is given NO games and NO label anywhere else, so the picker
// can only offer it through boards_failed; cfb gets a label only, to prove the
// by-design line is unchanged for a league that never had boards.
async function boardsFailedChecks(browser, base) {
  const p = await newPage(browser);
  const problems = collectProblems(p, base);
  const ERR = "ValueError: NBA box score for Nique Clifford on 2026-11-25 has no minutes";
  let home = null;
  await p.route("**/data.json*", async (route) => {
    const data = JSON.parse(fs.readFileSync(path.join(WEB, "data.json"), "utf8"));
    home = Object.keys(data.sports)[0];
    data.boards_failed = { nba: { label: "NBA", error: ERR } };
    const ins = data.insights || (data.insights = {});
    ins.ui = Object.assign({}, ins.ui, {
      sport_labels: Object.assign({}, (ins.ui || {}).sport_labels, { cfb: "College Football" }),
    });
    await route.fulfill({ contentType: "application/json", body: JSON.stringify(data) });
  });
  await openHot(p, base);
  await p.waitForSelector("#app .player-row");
  const offered = await p.$$eval("#app [data-sport]", (b) => b.map((x) => x.getAttribute("data-sport")));
  ok("boards failed: the picker still offers a league whose boards failed", offered.includes("nba"),
     offered.join(","));
  const active = await p.$eval("#app .sport-opt.active", (x) => x.getAttribute("data-sport"));
  ok("  and the default is unchanged (the first league with boards)", active === home, active);

  await p.click('#app [data-sport="nba"]');
  await p.waitForSelector("#app .empty-state");
  const msg = await p.$eval("#app .empty-state", (x) => ({ text: x.textContent, cls: x.className }));
  ok("boards failed: choosing it says its leaderboards failed to build in this update",
     /NBA's leaderboards failed to build in this update/.test(msg.text) && /boards-failed/.test(msg.cls),
     msg.text);
  ok("  never the by-design line for a league without boards", !/No player leaderboards/.test(msg.text),
     msg.text);
  ok("  and names the error the run raised", msg.text.includes(ERR), msg.text);
  const stamp = await p.$eval("#statusText", (x) => x.textContent);
  ok("  under the same stamp as every other league (the build itself is on time)",
     /Updated|Not updated/.test(stamp), stamp);

  await p.click('#app [data-sport="cfb"]');
  await p.waitForTimeout(200);
  const cfb = await p.$eval("#app .empty-state", (x) => ({ text: x.textContent, cls: x.className }));
  ok("boards failed: a league with no boards BY DESIGN keeps its own line",
     /No player leaderboards for College Football/.test(cfb.text) && !/boards-failed/.test(cfb.cls),
     cfb.text);
  ok("boards failed: no console errors or 4xx", problems.length === 0, problems.join("; ") || "clean");
  await p.close();
}

// -------------------------------------------------------------------- picks
// THE DRAWN PAGE. prediction_cards.py decides the numbers (test_prediction_cards pins
// them); this reads what a person reads. Its own clock, because the cards are the real
// morning of 2026-12-20 (and the late page of 12-21), from make_fixture._picks:
//   morning    the 5 AM page: one call that stands on every price, and it is no bet
//   bet        the same page with Washington at -185, the one edited price
//   afternoon  the same page, read at 2 PM
//   late       a page with a quarterback nobody can vouch for and a line taken down
// Until 2026-12-24 this tab had three views and said UNAVAILABLE. It is one list now, and a
// label is the reason. The WORD that goes on record is still there, in `data-status` and
// `data-code`, and the checks below hold the two together.
function pickPages(browser, base) {
  const sets = JSON.parse(fs.readFileSync(path.join(WEB, "data.json"), "utf8")).verify_picks;
  const problems = [];
  const text = (s) => s.replace(/\s+/g, " ").trim();
  const open = async (name, opts) => {
    opts = opts || {};
    const p = await newPage(browser, { viewport: { width: opts.width || 390, height: 844 } });
    p.problems = collectProblems(p, base);
    await p.clock.install({ time: new Date(new Date(opts.at || sets[name].now).getTime() + 2 * 60e3) });
    await p.route("**/data.json*", async (route) => {
      const data = JSON.parse(fs.readFileSync(path.join(WEB, "data.json"), "utf8"));
      data.generated_at = sets[name].now;
      data.insights.picks = JSON.parse(JSON.stringify(sets[name].picks));
      data.insights.bets = Object.assign({}, data.insights.bets, { legs: sets[name].legs }, sets[name].rows);
      if (opts.edit) opts.edit(data.insights);
      await route.fulfill({ contentType: "application/json", body: JSON.stringify(data) });
    });
    await p.goto(base + "/index.html", { waitUntil: "domcontentloaded" });
    await p.waitForTimeout(400);
    if (opts.route) await goRoute(p, opts.route);
    return p;
  };
  // roi.json is written by the deploy and is not in the source tree; the record page says
  // so in its own words. Everything else is a problem.
  const close = async (p) => {
    const roi = p.problems.some((x) => /roi\.json/.test(x));
    problems.push(...p.problems.filter((x) => !/roi\.json/.test(x) && !(roi && /status of 404/.test(x))));
    await p.close();
  };
  // The rows, as drawn. `one` is every number with a % on a closed row.
  const rows = (p) => p.$$eval(".win", (n) => n.map((c) => {
    const t = (q) => { const x = c.querySelector(q); return x ? x.textContent.replace(/\s+/g, " ").trim() : ""; }, says = c.querySelector(".win-says");
    return { id: c.dataset.pick, side: c.dataset.side, name: t(".win-name").replace(/ [+−]\d+$/, ""), odds: t(".win-odds"), when: t(".win-when"), big: t(".win-big"), own: t(".win-own"), split: t(".win-split"),
             says: says.textContent, status: says.dataset.status, code: says.dataset.code, more: t(".win-more"), one: (t(".win-row").match(/\d+%/g) || []).length, all: c.textContent.replace(/\s+/g, " ") };
  }));
  const say = async (p, q) => text(await p.$$eval(q || "#insightsRoot", (n) => n.map((x) => x.textContent).join(" ")));
  const unfold = async (p) => { await p.$$eval("#insightsRoot details", (d) => d.forEach((x) => { x.open = true; })); await p.waitForTimeout(60); };
  const day = async (p, d) => { await p.click('[data-win-day="' + d + '"]'); await p.waitForTimeout(80); };
  const days = (p) => p.$$eval("[data-win-day]", (n) => n.map((x) => x.dataset.winDay));
  // Green is a recommendation here. Everything drawn in it, by its words.
  const green = (p) => p.evaluate(() => {
    const probe = document.body.appendChild(document.createElement("i")); probe.style.color = "var(--good)";
    const good = getComputedStyle(probe).color, out = []; probe.remove();
    document.querySelectorAll("#insightsRoot *").forEach((e) => {
      if (!e.getClientRects().length || e.closest(".club-mark, svg")) return;
      const s = getComputedStyle(e), own = [].some.call(e.childNodes, (n) => n.nodeType === 3 && n.nodeValue.trim());
      if ((own && s.color === good) || s.backgroundColor === good || (s.borderTopWidth !== "0px" && s.borderTopStyle !== "none" && s.borderTopColor === good)) out.push((e.closest("[data-status]") || e).textContent.replace(/\s+/g, " ").trim().slice(0, 40));
    });
    return out;
  });
  const fits = (p) => p.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);
  return { sets, problems, text, open, close, rows, say, unfold, day, days, green, fits };
}
// An offer, typed as he types it. The caps are under "More limits".
async function enterOffer(p, f) {
  await p.$$eval('.pl-panel, [data-fold="limits"]', (d) => d.forEach((x) => { x.open = true; })); await p.waitForTimeout(40);
  for (const k of Object.keys(f)) await p.fill("#of-" + k, f[k]);
  await p.click('[data-of="work"]'); await p.waitForTimeout(100);
}

// -------------------------------------------------------------- games failed
// A LEAGUE WHOSE GAMES DID NOT LOAD, AGAINST A LEAGUE WITH A DAY OFF (2026-12-25). The
// payload differs by one word, insights.games_failed: the league's cards and games are gone
// either way. That morning the 5 and 9 AM pages had lost college football. Picks left it out
// without a word and Games said "No College Football games in this update", as on a day off.
// The real morning of 2026-12-20 with its three college games taken out, both ways.
async function gamesFailedChecks(browser, base) {
  const { sets, problems, open, close, say, rows, fits } = pickPages(browser, base);
  if (!sets) { ok("games failed: the fixture carries the cards", !IS_SOURCE_TREE); return; }
  const without = (failed, more) => (i) => {
    i.picks.cards = i.picks.cards.filter((c) => c.sport !== "cfb");
    i.games = i.games.map((g) => Object.assign({}, g, { sport: "mlb" }));     // the mock's rows carry no league
    i.ui = Object.assign({}, i.ui, { sport_labels: { nfl: "NFL", nba: "NBA", cfb: "College Football" } });
    if (failed) i.games_failed = failed;
    if (more) more(i);
  };
  const NOTE = "College Football games did not load in this update, so none are listed. There may still be some.";
  const note = (p) => p.$$eval(".win-missing", (n) => n.map((x) => x.textContent));
  const colour = (p, q) => p.$eval(q, (x) => { const i = document.body.appendChild(document.createElement("i")); i.style.color = "var(--warning)"; const c = getComputedStyle(i).color; i.remove(); return getComputedStyle(x).color === c; });
  const games = async (p, league) => { await goRoute(p, "#/games"); await p.click('#insightsRoot [data-sport="' + league + '"]'); await p.waitForTimeout(120); return p.$$eval("#insightsRoot .empty-state", (n) => n.map((x) => x.textContent).join(" ")); };

  let p = await open("morning", { width: 320, edit: without(["cfb"]) });
  ok("games failed: Winners says the league did not load, once, in the warning colour", (await note(p)).join("|") === NOTE && await colour(p, ".win-missing"), (await note(p)).join("|"));
  ok("  with every other game still drawn, on a 320px phone", (await rows(p)).length === 9 && await fits(p), String((await rows(p)).length));
  await goRoute(p, "#/parlay");
  ok("  and so does Parlay, which builds from the same games", (await note(p)).join("|") === NOTE && !!(await p.$(".pl-ticket")) && await fits(p), (await note(p)).join("|"));
  let text = await games(p, "cfb");
  ok("  GAMES DOES NOT CALL IT A DAY OFF", text === "College Football games did not load in this update. There may still be some." && await colour(p, "#insightsRoot .empty-state") && await fits(p), text);
  text = await games(p, "nba");
  ok("  and says nothing of the kind about a league that did load", text === "No NBA games in this update.", text);
  text = await games(p, "mlb");
  ok("  whose games are listed as ever", text === "" && (await p.$$("#insightsRoot .gr-row")).length === 3, text);
  await close(p);

  for (const [name, failed] of [["a day off", []], ["a page from before this was recorded", null]]) {
    p = await open("morning", { edit: without(failed) });
    const winners = await note(p);
    await goRoute(p, "#/parlay");
    const parlay = await note(p);
    text = await games(p, "cfb");
    ok("  " + name.toUpperCase() + " has no warning on Picks, and Games keeps its own line", !winners.length && !parlay.length && text === "No College Football games in this update.", JSON.stringify([winners, parlay, text]));
    await close(p);
  }

  // What was left out may be today's. So nothing on the page may say today is over. (The
  // real board of Christmas Eve, late that evening: its next loaded game is on the 25th.)
  const EVENING = "2026-12-25T02:00:00Z";
  p = await open("eve", { at: EVENING, edit: without([]) });
  const off = await say(p);
  await close(p);
  p = await open("eve", { at: EVENING, edit: without(["cfb"]) });
  const out = await say(p);
  await close(p);
  ok("  WITH TODAY'S LOADED GAMES OVER it does not say there are none left; after a day off it does", /No games left today\./.test(off) && !/No games left today/.test(out) && out.includes(NOTE), JSON.stringify([off.slice(0, 80), out.slice(0, 160)]));
  for (const [name, edit] of [["every loaded game started", without(["cfb"])], ["no cards at all", without(["cfb"], (i) => { delete i.picks; })]]) {
    p = await open("morning", { at: name === "no cards at all" ? null : "2026-12-30T12:00:00Z", edit });
    const a = (await note(p)).join("|"), b = await say(p, ".empty-state");
    await goRoute(p, "#/parlay");
    ok("  with " + name + ", both halves still say which league is missing", a === NOTE && (await note(p)).join("|") === NOTE && !!b, a + " / " + b);
    await close(p);
  }
  p = await open("morning", { edit: without(["cfb", "nba"], (i) => { i.ui.sport_labels.cfb = "<img src=x onerror=window.pwned=1>"; }) });
  ok("  two leagues get a line each, and a name is text, not markup", (await note(p)).length === 2 && !(await p.evaluate(() => window.pwned || document.querySelector('#insightsRoot img[src="x"]'))));
  await close(p);
  ok("games failed: no errors in any of it", problems.length === 0, problems.join(" | "));
}

async function picksChecks(browser, base) {
  const { sets, problems, text, open, close, rows, say, unfold, day, days, green, fits } = pickPages(browser, base);
  if (!sets) { ok("picks: the fixture carries the cards", !IS_SOURCE_TREE); return; }
  const by = (list, s) => list.find((x) => x.side === s) || {};
  const card = (name, abbr) => sets[name].picks.cards.find((c) => c.home.abbr === abbr || c.away.abbr === abbr);

  // ---- the real morning: nothing is a bet, and every game still has a winner
  let p = await open("morning");
  ok("picks: THE APP OPENS HERE, on Winners, on the first day with a game", (await p.evaluate(() => location.hash)) === "#/picks" &&
     (await p.$eval(".duo [aria-current]", (x) => x.textContent)) === "Winners" && (await p.$eval('[data-win-day][aria-pressed="true"]', (x) => x.textContent)) === "Today 9");
  let r = await rows(p);
  const big = r.map((x) => parseInt(x.big, 10));
  ok("  WHO SHOULD I PICK: a row for every game, the likeliest winner first, each club by name with its odds",
     r.length === 9 && big.every((v, i) => !i || v <= big[i - 1]) && r[0].name === "Packers" && r[0].big === "87%" && r[0].odds === "−930" && r[0].when === "vs Dolphins · 1:00 PM", JSON.stringify(r[0]));
  ok("  ONE CHANCE A GAME: no row has a second percentage, except to name a model that picks the other club",
     r.every((x) => x.one === 1 + (x.split.match(/\d+%/g) || []).length) && r.filter((x) => x.split).length === 1, JSON.stringify(r.map((x) => [x.side, x.one, x.split])));
  // THE METHOD THE RECORD GRADES. DraftKings' own two prices give Washington 69% and the
  // other books' average 70%; printing the first here was proposed and refused (2026-12-24).
  const cardOf = (name, id) => sets[name].picks.cards.find((c) => c.sport + ":" + c.id === id);
  const own = (c, k) => { const q = (a) => a < 0 ? -a / (100 - a) : 100 / (100 + a), s = c.sides, me = q(s[k].american); return me / (me + q(s[k === "home" ? "away" : "home"].american)); };
  const told = r.map((x) => { const c = cardOf("morning", x.id), k = c.views.likely; return { side: x.side, page: x.big, market: Math.round(100 * c.sides[k].market) + "%", draftkings: Math.round(100 * own(c, k)) + "%", source: c.market.source, named: c.sides[k].abbr === x.side }; });
  ok("  IT IS THE AVERAGE OF THE OTHER BOOKS, NOT DRAFTKINGS' OWN, and the winner is the one on record",
     told.every((x) => x.named && x.page === x.market) && told.filter((x) => x.source === "books" && x.draftkings !== x.market).length >= 2, JSON.stringify(told));
  ok("  and DraftKings' own where its price has moved since they were compared, which the details say",
     told.filter((x) => x.source === "book").map((x) => x.side + x.page + x.draftkings).join() === "GB87%87%", JSON.stringify(told.filter((x) => x.source === "book")));
  const tb = by(r, "TB"), gb = by(r, "GB");
  ok("  A LIKELY WINNER THAT IS NO BET SAYS BOTH: Buccaneers 72%, No bet", tb.name === "Buccaneers" && tb.big === "72%" && tb.says === "No bet" && tb.status === "NO BET", JSON.stringify(tb));
  ok("  ONE NOBODY COULD CHECK SAYS WHY, and is not a pass: Packers, Odds changed", gb.says === "Odds changed" && gb.status === "UNAVAILABLE" && gb.code === "prices_disagree", JSON.stringify(gb));
  ok("  the odds say when they were read, once, over the list", (await say(p, ".win-asof")) === "DraftKings odds as of 5:02 AM ET", await say(p, ".win-asof"));
  ok("  WHAT'S THE PARLAY is under the first five winners, and what is under 60% has its own heading",
     (await p.$eval(".picks", (x) => [...x.querySelectorAll(".win, .pl-card, .win-h")].map((e) => e.matches(".win") ? "w" : e.matches(".pl-card") ? "P" : "h" + e.textContent.slice(0, 5)).join(" "))) === "w w w w w P hMore  w w hClose w w");
  ok("  nothing on it is green: no bet has been verified", (await green(p)).length === 0, (await green(p)).join(" | "));
  ok("  and in one line, that none was", (await say(p, ".win-status summary")) === "No verified bets checked just now, none passed", await say(p, ".win-status summary"));
  // EVERYTHING ELSE IS A TAP AWAY.
  ok("  explanations and statistics are folded", (await p.$$eval(".picks details", (d) => d.length === 2 && d.every((x) => !x.open))) && !(await p.$(".win-more")) && (await p.$$eval(".win-row", (n) => n.every((x) => x.getAttribute("aria-expanded") === "false"))));
  await p.click('[data-pick="nba:401910153"] .win-row'); await p.waitForTimeout(60);
  r = await rows(p);
  const heat = by(r, "MIA").more;
  ok("  a tap gives the reasons, who is playing, the price, the check, both models, the record and how fresh",
     (await p.$$eval(".win-more dt", (n) => n.map((x) => x.textContent).join())) === "For,Against,Who is playing,Price,Bet check,Our models,Track record,How fresh" &&
     /Average of \d other books: 5:0\d AM ET/.test(heat) && /The 84% is the average of \d other books, their cut taken out\./.test(heat), heat);
  ok("  with the Signal Score as a strength, never a chance, and one word that NBA injuries are not read",
     /Signal Score: Heat \d+\/100 strength, not a chance/.test(heat) && (heat.match(/injury report|injury lists/g) || []).length === 1, heat);
  ok("  the tap keeps the keyboard's place", await p.evaluate(() => document.activeElement.closest(".win") && document.activeElement.closest(".win").dataset.pick) === "nba:401910153");
  await day(p, "2026-12-21"); r = await rows(p);
  ok("OTHER DAYS ARE ONE TAP: tomorrow's one game, then the two later ones by their weekday", r.length === 1 && r[0].name === "Texas State" &&
     (await p.$$eval("[data-win-day]", (n) => n.map((x) => x.textContent).join("|"))) === "Today 9|Tomorrow 1|Wed 1|Sat 1", (await days(p)).join());
  ok("  the parlay under it is that day's", /Only one game here can be on a parlay, and it takes two\./.test(await say(p, ".pl-card")), await say(p, ".pl-card"));
  await day(p, "2026-12-20");
  ok("  coming back, the game he opened is still open", (await p.$$eval(".win-more", (n) => n.length)) === 1);
  await p.selectOption("[data-win-league]", "nba"); await p.waitForTimeout(80); r = await rows(p);
  ok("  a league can be chosen, and the day's counts follow it", r.length === 3 && r.every((x) => x.id.startsWith("nba:")) && (await p.$eval("[data-win-day]", (x) => x.textContent)) === "Today 3", r.length);
  await p.selectOption("[data-win-league]", "all"); await p.waitForTimeout(80);
  await unfold(p);
  const own_ = await p.$$eval(".win-models li", (n) => n.map((x) => ({ side: x.dataset.side, text: x.textContent.replace(/\s+/g, " ").trim() })));
  ok("OUR MODELS' PICKS ARE ALL STILL HERE: the Win Model's chances first, highest first, then the Signal Score's",
     own_.length >= 7 && own_.slice(0, 6).every((x) => /Win Model \d+%/.test(x.text)) && own_[0].side === "GB" && /Win Model 74% · market 87%/.test(own_[0].text) && own_.slice(6).every((x) => /Signal Score \d+\/100, a strength/.test(x.text)), own_.map((x) => x.text).join(" | "));
  ok("  A MODEL THAT PICKS THE OTHER CLUB SAYS SO on the face of the row, and there with how it differs",
     by(await rows(p), "CIN").split === "Win Model picks Panthers, 51%" && /Panthers.*Win Model 51% · market 38% · the market picks Bengals/.test((own_.find((x) => x.side === "CAR") || {}).text), JSON.stringify(own_.find((x) => x.side === "CAR")));
  ok("  and the games neither has a pick for are counted, not hidden", /\d games? ha(s|ve) no clear pick from either model/.test(await say(p, ".win-models")));
  let page = await say(p);
  // The first number after its name, wherever it is named, is out of 100.
  const scores = [...page.matchAll(/Signal Score\D{0,40}(\d+)(.{0,4})/g)];
  ok("  THE SIGNAL SCORE IS NEVER A PERCENTAGE, with everything open", scores.length >= 2 && scores.every((m) => m[2] === "/100"), scores.map((m) => m[0]).join(" | "));
  ok("  AND THE WORD UNAVAILABLE IS NOWHERE ON IT", !/unavailable/i.test(page));
  ok("  the panel says what each label on screen means, and no others", (await p.$$eval(".win-status dt", (n) => n.map((x) => x.textContent).join())) === "BET,No bet,Odds changed");
  const near = await p.$$eval(".win-near li", (n) => n.map((x) => x.textContent.replace(/\s+/g, " ").trim()));
  ok("  and what came nearest, which are not bets: Saints +264, worth +1.3%, inside the error",
     near.length === 3 && /^Saints \+264 worth \+1\.3% per \$1\..*inside the 2-point error/.test(near[0]) && /Closest, not bets Estimate/.test(await say(p, ".win-near h4")), near.join(" | "));
  await close(p);

  // ---- WHAT A LABEL MAY SAY LATER
  // Sixteen minutes on, the comparison is over. "No bet at 5:02 AM" is said only where that
  // answer was given with everything checked, which Python wrote down (`then`), never guessed.
  p = await open("morning", { edit: (i) => { delete i.picks.cards.find((c) => c.home.abbr === "TB").sides.home.bet.lapsed.then; } });      // EDIT: one with no answer kept
  await p.clock.runFor(16 * 60e3); await p.waitForTimeout(80); r = await rows(p);
  ok("LEFT OPEN PAST ITS 15 MINUTES, every label says so by itself, and the page never says No bet as if it were now",
     r.length === 9 && r.every((x) => x.status === "UNAVAILABLE" && x.says !== "No bet") && /last checked 5:02 AM ET/.test(await say(p, ".win-status summary")), JSON.stringify(r.map((x) => x.side + ":" + x.says)));
  ok("  A PAST NO BET ONLY WHERE ONE WAS GIVEN: seven with their time, one that has none kept, one that never had one",
     r.filter((x) => /^No bet at 5:0\d AM$/.test(x.says)).length === 7 && by(r, "TB").says === "Comparison expired" && by(r, "GB").says === "Odds changed", JSON.stringify(r.map((x) => x.side + ":" + x.says)));
  await unfold(p);
  ok("  the panel says why: once a day, good for 15 minutes, and what the last one found", /Nothing can be called right now\. Prices are compared with other books once a day, about 5 AM ET, and a comparison is good for 15 minutes\. The last was 5:0\d AM ET\. Of \d+ prices still the same, none was worth a bet then\./.test(await say(p, ".win-panel")), await say(p, ".win-panel"));
  await close(p);
  // THE ORDINARY EVENING, 5:30 PM, on a page built at 2 PM from the 5 AM prices.
  p = await open("afternoon", { at: "2026-12-20T22:28:00Z" }); r = await rows(p);
  ok("THE ORDINARY EVENING: the games still to come, last checked at 5 AM, and nothing that reads as live",
     r.map((x) => x.side).join() === "MIA,OKC" && r.every((x) => /^No bet at 5:0\d AM$/.test(x.says)) && (await say(p, ".win-asof")) === "DraftKings odds as of 5:02 AM ET" &&
     /^No verified bets last checked 5:0\d AM ET$/.test(await say(p, ".win-status summary")) && (await green(p)).length === 0, JSON.stringify(r.map((x) => [x.side, x.says])) + (await say(p, ".win-status summary")));
  await close(p);
  p = await open("afternoon", { at: "2026-12-21T01:00:00Z" }); r = await rows(p);
  ok("  when today's have all started it opens on the next day, and says there are none left today", r.map((x) => x.side).join() === "TXST" && /No games left today\./.test(await say(p)) && (await days(p))[0] === "2026-12-21", r.map((x) => x.side).join());
  await close(p);
  p = await open("afternoon", { at: "2026-12-21T15:00:00Z" }); r = await rows(p);
  ok("  the next morning, yesterday's odds and yesterday's answer both carry their date, and the odds are marked old",
     (await say(p, ".win-asof")) === "DraftKings odds as of Dec 20, 5:02 AM ET" && (await p.$eval(".win-asof", (x) => x.classList.contains("is-old"))) && /^No bet Dec 20, 5:0\d AM$/.test(r[0].says), JSON.stringify([await say(p, ".win-asof"), r[0].says]));
  await close(p);
  // EVERY REASON HAS ITS OWN WORDS. Read from prediction_cards.py, so a new one fails here
  // instead of being drawn as another.
  const python = fs.readFileSync(path.join(REPO, "prediction_cards.py"), "utf8");
  const given = [...new Set([...python.matchAll(/"UNAVAILABLE", "(\w+)"/g), ...python.matchAll(/return "(\w+)"\s*(?:#.*)?$/gm), ...(python.match(/^GAPS = \{[\s\S]*?^\}/m) || [""])[0].matchAll(/"(\w+)":/g)].map((m) => m[1]))].filter((x) => /_/.test(x));
  p = await open("morning");
  const words = await p.evaluate((codes) => codes.map((c) => [c, SP.picks.frame.word({ status: "UNAVAILABLE", code: c })]), given.concat("unverified_starter", "missing_statistics"));
  ok("EVERY REASON PYTHON CAN GIVE HAS ITS OWN PLAIN WORDS", words.length >= 11 && new Set(words.map((x) => x[1])).size === new Set(words.map((x) => x[0])).size && !words.some((x) => /unavailable|undefined|_/i.test(x[1])), JSON.stringify(words));
  await close(p);

  // ---- a bet, and its fifteen minutes
  p = await open("bet"); r = await rows(p);
  let bet = await say(p, ".win-bet");
  ok("A VERIFIED BET leads the page, in green, with its price and how long it is good", /^BET ?Commanders −185 ?vs Falcons · 1:00 PM ET ?.*Good until 5:17 AM ET\.$/.test(bet) && by(r, "WAS").says === "BET" && r.filter((x) => x.status === "BET").length === 1 &&
     (await p.$eval(".picks", (x) => !!(x.querySelector(".win-bet").compareDocumentPosition(x.querySelector(".win-list")) & Node.DOCUMENT_POSITION_FOLLOWING))), bet);
  let lit = await green(p);
  ok("  and it is the only green there is", lit.length > 0 && lit.every((x) => /^BET/.test(x)), lit.join(" | "));
  await p.clock.runFor(16 * 60e3); await p.waitForTimeout(80); r = await rows(p); await unfold(p); page = await say(p);
  ok("  LEFT OPEN PAST ITS PRICE IT LAPSES BY ITSELF: no BET, no green, Bet expired", !(await p.$(".win-bet")) && by(r, "WAS").says === "Bet expired" && by(r, "WAS").status === "UNAVAILABLE" && (await green(p)).length === 0 &&
     /1 was worth a bet then/.test(page) && !/No price passed/.test(page), by(r, "WAS").says + " " + (await green(p)).join());
  await close(p);

  // ---- a quarterback nobody can vouch for, and a line taken down
  p = await open("late"); r = await rows(p);
  let j = by(r, "JAX"), n = by(r, "NE");
  ok("an unconfirmed starter: the market's chance, and the reason there is no answer", j.big === "64%" && j.says === "Starter unconfirmed" && j.code === "unverified_starter", JSON.stringify(j));
  await p.click('[data-pick$="JAX_DAL"] .win-row'); await p.waitForTimeout(60); j = by(await rows(p), "JAX").more;
  ok("  THE PAGE NEVER NAMES HIM AS THE STARTER, NOR SAYS HE IS OUT", /Quarterbacks: JAX unverified, DAL Dak Prescott \(projected\)/.test(j) && !/Trevor Lawrence \(projected\)/.test(j) && !/starting quarterback is out/.test(j), j);
  ok("  gives both claims with their dates, and our model's two answers", /the schedule says Trevor Lawrence started week 15, but he was Out/.test(j) && /injury report updated Dec 21/.test(j) && /47–59%, depending on the quarterback/.test(j), j);
  ok("a line taken down: a winner with whose chance it is, no odds, and Line pulled", n.name === "Patriots" && n.own === "Win Model’s chance. No market yet" && n.odds === "" && n.says === "Line pulled", JSON.stringify(n));
  ok("  a price nobody has compared in a day is not called a pass", by(r, "BAL").says === "Not checked yet" && by(r, "BAL").status === "UNAVAILABLE");
  await unfold(p);
  const range = await p.$eval('.win-models li[data-pick$="JAX_DAL"]', (x) => x.textContent.replace(/\s+/g, " ").trim());
  ok("  in our models' picks a range across 50% names no winner", /^Winner unclear Jaguars at Cowboys ?Win Model 41–53%/.test(range), range);
  await close(p);

  // ---- PICKS DECIDES, the other pages ask it
  p = await open("bet");
  const answers = {};
  for (const d of await days(p)) { await day(p, d); (await rows(p)).forEach((x) => { answers[x.id + ":" + x.side] = "Picks: " + x.says; }); }
  const rowsSay = () => p.$$eval("#insightsRoot .picks-says", (x) => x.map((e) => [e.getAttribute("data-picks-side").replace(/\|/g, ":"), e.textContent, e.dataset.status]));
  await goRoute(p, "#/record"); await p.click('[data-bet-sport="all"]');
  let says = await rowsSay(), top = await say(p, ".bet-authority");
  ok("THE RECORD PAGE NEVER ANSWERS FOR ITSELF: it repeats what Picks says, in the same words", / Picks recommends Commanders −185 right now\.$/.test(top) && !!(await p.$('.bet-authority a[href="#/picks"]')) &&
     says.length >= 3 && says.every((x) => !answers[x[0]] || answers[x[0]] === x[1]) && says.some((x) => x[1] === "Picks: BET") && says.some((x) => x[1] === "Picks: No bet"), top + JSON.stringify(says));
  await p.clock.runFor(16 * 60e3); await p.waitForTimeout(80);
  says = await rowsSay(); top = await say(p, ".bet-authority");
  ok("  LEFT OPEN PAST THE PRICES, every one of them lapses there too", says.length >= 3 && says.every((x) => x[2] === "UNAVAILABLE" && !/: (BET|No bet)$/.test(x[1])) && /Picks has no current answer: prices were last compared 5:0\d AM ET\.$/.test(top), top + JSON.stringify(says));
  await close(p);

  // ---- TWO MODELS, TWO NAMES. EDIT: the Signal Score on the Jets, as on 2026-12-22.
  const split = "Our two models disagree. Win Model: NE, 55%. Signal Score: NYJ, 58/100.";
  p = await open("late", { edit: (i) => {
    const c = i.picks.cards.find((x) => x.home.abbr === "NYJ"), leg = sets.morning.rows.straight.concat(sets.morning.rows.parlay)[0];
    c.split = split;
    c.votes = c.votes.filter((v) => v.who !== "Signal Score").concat({ who: "Signal Score", side: "home", text: "58/100" });
    i.bets.straight = [Object.assign({}, leg, { sport: "nfl", id: c.id, away: "NE", home: "NYJ", side: "NYJ", start_utc: c.start_utc })];
    i.ui.sport_labels = { nfl: "NFL" };
    i.games = [Object.assign({}, i.games[0], { sport: "nfl", id: c.id, start_utc: c.start_utc, pulse: null, model_pick: { side: "NE", chance: 0.55 }, best_angle: { market: "Moneyline", side: "NYJ", score: 58 } })];
  } });
  ok("THE TWO MODELS DISAGREEING IS SAID ON THE FACE OF THE ROW", by(await rows(p), "NE").split === "Signal Score picks Jets, 58/100", by(await rows(p), "NE").split);
  await p.click('[data-pick$="NE_NYJ"] .win-row'); await p.waitForTimeout(60);
  ok("  and in full inside it", by(await rows(p), "NE").more.includes(split));
  await goRoute(p, "#/record");
  ok("  on that game's row on the record page", (await p.$$eval(".bet-split", (x) => x.map((e) => e.textContent))).join("|") === split);
  await goRoute(p, "#/picks");
  await p.click("[data-win-game]"); await p.waitForTimeout(450);
  ok("  FULL MATCHUP goes to that game on Games, already open", (await p.evaluate(() => location.hash)) === "#/games" && (await p.$$eval(".gr-item.is-open", (e) => e.length)) === 1);
  const seen = await say(p);
  ok("  where each pick is named for the model that made it, and Picks' answer is in the same words",
     (await p.$$eval(".gi-split", (x) => x.map((e) => e.textContent))).join("|") === split + "|" + split && /Win Model pick NE 55%/.test(seen) && /Best Angle by Signal Score/.test(seen) && /Picks: Line pulled/.test(seen), seen.slice(0, 500));
  await p.click(".gr-row"); await p.waitForTimeout(150);
  // Every word was right, and printed over the teams' names, on production, for a day.
  // Every element inside is asked, because the row of names was squeezed to no width and
  // spilled out of it: its own box overlapped nothing.
  const over = await p.$eval(".gr-row", (r) => { const s = r.querySelector(".gi-split").getBoundingClientRect(); return [...r.querySelectorAll("*")].filter((x) => { const b = x.getBoundingClientRect(); return x.className !== "gi-split" && b.top < s.bottom && s.top < b.bottom && b.left < s.right && s.left < b.right; }).map((x) => x.className); });
  ok("  in the closed row, over nothing (no game on the site has the badge that used to hold it off)", !over.length && !(await p.$(".gr-row .gr-pulse")), over.join(" "));
  await close(p);

  // ---- FROM THE DRAWN PAGE TO THE REPORT. The record is written from data.json, not from
  // the screen, so every game is read here and held to its own row: the winner named or
  // none, the word on record, and the odds, for the market's pick and for our model's. The
  // first record graded a card that said "Winner unclear" as a pick.
  let read = 0, unclear = 0, value = 0;
  const off = [];
  for (const name of ["morning", "late", "bet", "afternoon"]) {
    p = await open(name);
    for (const d of await days(p)) {
      await day(p, d); await unfold(p);
      const held = await p.$$eval(".win-models li, .win-near li, .win-bet", (n) => n.map((x) => ({ view: x.closest(".win-models") ? "model" : "value", id: x.dataset.pick, side: x.dataset.side, name: x.querySelector("b,h3").textContent })));
      for (const x of (await rows(p)).map((x) => Object.assign(x, { view: "likely" })).concat(held)) {
        const g = sets[name].record[x.id], s = g && g.sides[x.side], none = x.name === "Winner unclear", c = sets[name].picks.cards.find((y) => x.id === y.sport + ":" + y.id);
        const price = s && (s.american == null ? "" : (s.american < 0 ? "−" : "+") + Math.abs(s.american));
        read += 1; unclear += none; value += x.view === "value";
        if (!s || x.side !== g.views[x.view] || none !== (g.unclear.indexOf(x.view) >= 0) || (x.view === "likely" && (x.status !== s.status || x.odds !== price ||
            (c.sides[c.views.likely].market != null && x.big !== Math.round(100 * c.sides[c.views.likely].market) + "%"))) || (x.view === "value" && !x.name.includes(price))) off.push([name, x.view, x.id, x.side, x.name, x.status, JSON.stringify(g)].join(" "));
      }
    }
    await close(p);
  }
  ok("EVERY GAME DRAWN IS WHAT THE RECORD KEEPS: the winner or none, the answer, the odds, the chance", off.length === 0 && read === 69 && unclear === 1 && value >= 7,
     off.length ? off.slice(0, 3).join(" | ") : read + " read, " + unclear + " unclear, " + value + " by value");
  const won = sets.bet.graded, line = (sets.bet.report.match(/\| Recommended bets \| All time .*/) || [""])[0];
  ok("  and the one BET is followed to the end: drawn at −185, graded at −185, lost, one unit in the report",
     /Commanders −185/.test(bet) && won.side === "WAS" && won.american === -185 && won.outcome === "lost" && won.profit === -1 &&
     /\| 1 \| 0–1–0 \| 0 \/ 0 \| −1\.0 \| −100\.0% \| — \| Too few to judge \|/.test(line), JSON.stringify(won) + " -> " + line);

  // ---- "Check prices now": the owner's link (price_checks.page_block)
  const PRICES = { active: true, url: "https://github.com/ryanbuckley21/sports-pulse/actions/workflows/check-prices-now.yml", next: "2026-12-20T17:00:00Z", spare: 71, most: 3, checks: [] };
  const AFTER = "2026-12-20T14:00:00Z";       // hours after the 5 AM comparison ran out
  const button = async (o) => {
    const q = await open("morning", Object.assign({ at: AFTER, edit: (i) => { i.price_checks = Object.assign({}, PRICES, o.block); } }, o));
    const got = await q.evaluate(() => { const b = document.querySelector(".pick-check"), a = b && b.querySelector("a");
      return { all: b ? b.textContent.replace(/\s+/g, " ").trim() : null, href: a && a.href, rel: a && a.rel, target: a && a.target, high: a ? a.getBoundingClientRect().height : 0, wide: document.documentElement.scrollWidth > window.innerWidth }; });
    await close(q);
    return got;
  };
  const REVIEW = "https://github.com/ryanbuckley21/sports-pulse/blob/main/reports/price-checks/review.md", GONE = { all: null };
  const [link, fresh_, offed, before, poor, held, free, due, dueNow, dueEnd, dueOff, dueBad, bad] = await Promise.all([
    { width: 320 }, { at: sets.morning.now }, { block: { active: false, url: null } }, { block: { active: undefined } }, { block: { spare: 2 } },
    { at: "2026-12-20T16:39:00Z", block: { hold: 20 } }, { at: "2026-12-20T16:37:00Z", block: { hold: 20 } },       // open() adds two minutes: 11:41 and 11:39
    { width: 320, block: { review: REVIEW } }, { at: sets.morning.now, block: { review: REVIEW } }, { block: { review: REVIEW, url: null, spare: null } }, { block: { review: REVIEW, active: false } },
    { block: { review: "javascript:window.pwned=1//https://github.com/" } }, { block: { url: "javascript:window.pwned=1//https://github.com/" } }].map(button));
  ok("CHECK PRICES NOW: with no current answer there is a link to the owner's own page on GitHub, big enough to tap, on a 320px phone",
     link.href === PRICES.url && /noopener/.test(link.rel) && link.target === "_blank" && link.high >= 44 && !link.wide, JSON.stringify(link));
  ok("  it says who may, what to do, how many are left and when the next one runs",
     link.all === "Check prices now" + "Owner only. Opens GitHub: tap Run workflow, then reload this page in about 3 minutes. Credits left for 23 more. Next scheduled check: 12:00 PM ET.", link.all);
  ok("  while an answer is current there is nothing to press", fresh_.all === GONE.all);
  ok("  switched off, as it is today, there is no button, and none on a page from before it", offed.all === null && before.all === null);
  ok("  with too few credits to spare there is a sentence and no link", poor.href === null && /^No credits to spare/.test(poor.all), JSON.stringify(poor));
  // A scheduled check goes first (price_checks.BEFORE): a tap just before one buys nothing.
  ok("  IN THE 20 MINUTES BEFORE A SCHEDULED CHECK there is nothing to press, and it says why; two minutes earlier there is", held.href === null && held.all === "Prices are about to be checked. Next scheduled check: 12:00 PM ET." && free.href === PRICES.url, JSON.stringify([held, free]));
  ok("THE THIRD ADDED BET PUTS A LINK TO THE OWNER'S REVIEW ON THE PAGE, first, and says three show no profit",
     due.href === REVIEW && /^Owner: your review is due\. The later checks have found three bets that 5 AM did not show\. Three cannot show a profit\./.test(due.all) && /Check prices now/.test(due.all) && !due.wide, JSON.stringify(due));
  ok("  also while an answer is current, when there is nothing else to press", /^Owner: your review is due\./.test(dueNow.all || ""));
  ok("  and after the study's last day, when the button is gone and the review is not", dueEnd.href === REVIEW && /^Owner: your review is due\./.test(dueEnd.all) && !/Check prices now/.test(dueEnd.all), JSON.stringify(dueEnd));
  ok("  not with the checks off, and never to anywhere but GitHub, nor is the button", dueOff.all === null && !/review/.test(dueBad.all) && bad.all === null, JSON.stringify([dueOff, dueBad, bad]));

  // ---- narrow, empty and hostile
  const wide = [];
  await Promise.all([320, 375, 393, 440].map(async (width) => {
    const q = await open("bet", { width });
    await q.$$eval(".win-row", (n) => n.length); await q.click(".win-row"); await unfold(q);
    if (!(await fits(q))) wide.push(width);
    if ((await q.$$eval(".win-row, [data-win-day], .win-act, .pl-card, .duo a", (n) => n.filter((x) => x.getBoundingClientRect().height < 40).map((x) => x.className))).length) wide.push(width + " small");
    await close(q);
  }));
  ok("Winners fits phones 320 to 440 wide with everything open, and nothing to tap is under 40px high", wide.length === 0, wide.join(","));
  p = await open("morning", { edit: (i) => { delete i.picks; } });
  ok("an update without cards says so", /No picks in this update/.test(await say(p)));
  await close(p);
  p = await open("morning", { at: "2026-12-30T12:00:00Z" });
  ok("a page whose games have all started says that", /Every game in this update has started/.test(await say(p)));
  await close(p);
  p = await open("morning", { edit: (i) => i.picks.cards.forEach((x) => { x.sides.home.name = x.sides.away.name = x.start = "<img src=x onerror=window.pwned=1>"; }) });
  await p.click(".win-row"); await unfold(p); await goRoute(p, "#/parlay"); await p.click('[data-pl="edit"]');
  ok("names and times are text, not markup, on both halves", !(await p.evaluate(() => window.pwned || document.querySelector('#insightsRoot img[src="x"]'))));
  await close(p);
  ok("picks: no errors in any of it", problems.length === 0, problems.join(" | "));
}

// ------------------------------------------------------------------- parlay
// "WHAT'S THE SUGGESTED PARLAY?" (2026-12-24, parlay.js). The likeliest ticket of the day's
// likely winners whose whole return is 2, 3 or 5 times the stake, and the one place to
// change it or put a boost on it. Every figure drawn is held to one worked out here from
// data.json by trying every ticket, which shares no code with the page's search.
async function parlayChecks(browser, base) {
  const { sets, problems, open, close, rows, say, unfold, day, green, fits } = pickPages(browser, base);
  if (!sets) { ok("parlay: the fixture carries the cards", !IS_SOURCE_TREE); return; }
  const TODAY = "2026-12-20", eastern = (iso) => new Date(iso).toLocaleDateString("en-CA", { timeZone: "America/New_York" });
  const dec = (a) => (a > 0 ? 1 + a / 100 : 1 - 100 / a), pct = (x) => Math.round(100 * x) + "%";
  const usd = (x) => "$" + x.toFixed(2).replace(/\.00$/, ""), am = (d) => (d >= 2 ? "+" + Math.round(100 * (d - 1)) : "−" + Math.round(100 / (d - 1)));
  const signed = (a) => (a > 0 ? "+" : "−") + Math.abs(a), small = (x) => { const c = Math.round(100 * Math.abs(x)); return c < 100 ? c + "¢" : usd(c / 100); };
  // The day's likely winners, from the payload alone.
  const winners = (name, at, d) => sets[name].picks.cards.filter((c) => eastern(c.start_utc) === (d || TODAY) && Date.parse(c.start_utc) > Date.parse(at || sets[name].now) + 12e4 && !c.line_off && !c.unverified && !c.unclear.includes("likely"))
    .map((c) => { const s = c.sides[c.views.likely], o = c.sides[c.views.likely === "home" ? "away" : "home"]; return s.american != null && o.american != null && s.market ? { side: s.abbr, name: s.name, am: s.american, dec: dec(s.american), p: s.market } : null; }).filter(Boolean);
  // What an offer pays back per ticket, by the reading of its limits the owner's reviewer agreed.
  const back = (d, t) => { const stake = Math.min(t.stake, t.maxStake || 1e9); return { stake, back: stake + Math.min(stake * (d - 1) + Math.min(stake * (d - 1) * t.boost, t.maxExtra == null ? 1e9 : t.maxExtra), t.maxWin == null ? 1e9 : t.maxWin) }; };
  const every = (legs, times, t) => {
    let best = null;
    t = Object.assign({ boost: 0, stake: 10, min: 2, max: 99 }, t);
    for (let m = 1; m < 1 << legs.length; m++) {
      const ls = legs.filter((l, i) => m >> i & 1), d = ls.reduce((x, l) => x * l.dec, 1), p = ls.reduce((x, l) => x * l.p, 1), f = back(d, t);
      if (ls.length < t.min || ls.length > t.max || f.back < times * f.stake - 1e-7 || (t.total && d < dec(t.total) - 1e-9) || (t.floor && ls.some((l) => l.dec < dec(t.floor) - 1e-9))) continue;
      if (!best || p > best.p + 1e-12) best = Object.assign({ legs: ls.sort((a, b) => b.p - a.p), d, p, ev: p * f.back - f.stake, off: ls.reduce((x, l) => x * (l.p - 0.02), 1) * f.back - f.stake, boosted: f.back / f.stake }, f);
    }
    return best;
  };
  const drawn = (p) => p.$eval(".pl-ticket", (x) => {
    const t = (q) => { const e = x.querySelector(q); return e ? e.textContent.replace(/\s+/g, " ").trim() : ""; };
    return { title: t("h2"), rule: t(".pl-rule"), none: t(".pl-none"), chance: t('[data-n="chance"]'), odds: t('[data-n="odds"]'), pays: t('[data-n="pays"]'), ev: t('[data-n="ev"]'), cost: t(".pl-cost"), need: t(".pl-need"), warn: t(".of-warn"), own: x.dataset.own,
             legs: [].map.call(x.querySelectorAll(".pl-legs li"), (l) => l.dataset.leg.split(":").pop() + " " + l.querySelector(".win-odds").textContent + " " + l.querySelector(".win-big").textContent), keys: [].map.call(x.querySelectorAll(".pl-legs li"), (l) => l.dataset.leg), all: x.textContent.replace(/\s+/g, " ") };
  });
  const same = (d, b) => b && d.legs.join() === b.legs.map((l) => l.side + " " + signed(l.am) + " " + pct(l.p)).join() && d.chance === pct(b.p) && d.odds === am(b.boosted) && d.pays === usd(+b.back.toFixed(2)) && d.need === "needs " + pct(b.stake / b.back) + " to break even";
  const pays = async (p, x) => { await p.click('[data-pl-pays="' + x + '"]'); await p.waitForTimeout(60); return drawn(p); };
  const T = (o) => ({ boost: +o.boost / 100, stake: +o.stake, min: +(o.min || 2), max: +(o.max || 99), total: o.total && +o.total, floor: o.floor && +o.floor, maxStake: o.maxStake && +o.maxStake, maxExtra: o.maxExtra && +o.maxExtra, maxWin: o.maxWin && +o.maxWin });

  // ---- the suggestion
  let p = await open("morning"), pool = winners("morning"), b = every(pool, 2);
  const front = await say(p, ".pl-card");
  ok("parlay: THE SUGGESTED PARLAY IS ON THE FIRST SCREEN, with its teams, odds, chance, payout and cost", !!b && front.startsWith("Suggested parlay Estimate") && b.legs.every((l) => front.includes(l.name)) &&
     [am(b.d), pct(b.p) + " to win", "$10 pays " + usd(+b.back.toFixed(2)), "Loses " + small(b.ev) + " per $10 on average"].every((x) => front.includes(x)), front);
  await p.click(".pl-card"); await p.waitForTimeout(450);
  let d = await drawn(p);
  ok("  a tap opens it: the same ticket, 2× chosen, called Suggested parlay", (await p.evaluate(() => location.hash)) === "#/parlay" && d.title === "Suggested parlay" && same(d, b) && (await p.$eval('[data-pl-pays][aria-pressed="true"]', (x) => x.textContent)) === "2×", JSON.stringify(d));
  ok("  2× IS EVERYTHING BACK, THE STAKE IN IT, in words beside it", d.rule === "Estimate The likeliest to win that pays back at least $20 for $10, your stake included.", d.rule);
  const got = [];
  for (const x of [2, 3, 5]) { b = every(pool, x); d = await pays(p, x); got.push([x, same(d, b), d.ev === "Loses " + small(b.ev) + " per $10 on average", new Set(d.keys.map((k) => k.replace(/:[^:]*$/, ""))).size === d.keys.length, d.rule.includes("$" + 10 * x + " for $10"), b.p]); }
  ok("  2×, 3× AND 5× ARE EACH THE LIKELIEST OF EVERY TICKET that pays that much: teams, odds, chance, payout, cost, one team a game", got.every((x) => x.every(Boolean)) && got[0][5] > got[1][5] && got[1][5] > got[2][5], JSON.stringify(got));
  ok("  the expected loss is in the same box, called DraftKings' cut, and not a bet we recommend", /^Loses .* on average ?That is DraftKings’ cut\. Fine for fun, not a bet we recommend\.$/.test(d.cost), d.cost);
  ok("  NOTHING HERE IS GREEN OR SAYS BET: an estimate is not a recommendation", (await green(p)).length === 0 && !(await p.$('.parlay .pick-pill, .parlay [data-status="BET"]')) && !/\bBET\b/.test(await say(p, ".pl-ticket")), (await green(p)).join("|"));
  const tried = await p.evaluate(() => {
    let x = 11; const rnd = () => (x = (x * 16807) % 2147483647) / 2147483647, bad = [], seen = { none: 0, some: 0 };
    for (let n = 0; n < 400; n++) {
      const legs = Array.from({ length: 2 + Math.floor(rnd() * 9) }, (_, i) => { const p = 0.42 + 0.55 * rnd(); return { key: "k" + i, p, dec: Math.max(1.005, (0.93 + 0.09 * rnd()) / p) }; });
      const want = [2, 3, 5, 1.4][n % 4], lo = 1 + n % 3, hi = n % 5 ? null : lo + 1; let best = 0;
      for (let m = 1; m < 1 << legs.length; m++) {
        const ls = legs.filter((l, i) => m >> i & 1), dec = ls.reduce((a, l) => a * l.dec, 1), p = ls.reduce((a, l) => a * l.p, 1);
        if (ls.length >= lo && ls.length <= (hi || 99) && dec >= want && p > best) best = p;
      }
      const t = SP.parlay.likeliest(legs, want, lo, hi), p = t ? t.reduce((a, l) => a * l.p, 1) : 0;
      seen[t ? "some" : "none"] += 1;
      if (Math.abs(p - best) > 1e-9 || (t && t.reduce((a, l) => a * l.dec, 1) < want * (1 - 1e-8))) bad.push(n + ": " + p + " vs " + best);
    }
    return { bad, seen };
  });
  ok("THE SEARCH AGAINST EVERY TICKET on 400 made-up boards: never a likelier one missed, never one that pays too little, and none when there is none", !tried.bad.length && tried.seen.none > 20 && tried.seen.some > 200, tried.bad.slice(0, 3).join(" ") + JSON.stringify(tried.seen));

  // ---- his own ticket
  await pays(p, 2); d = await drawn(p);
  const first = d.keys, KEY = { TB: "nfl:2026_15_NO_TB", WAS: "nfl:2026_15_ATL_WAS", CIN: "nfl:2026_15_CIN_CAR" };       // whole keys: both MIAs play today
  await p.click('[data-pl="edit"]'); await p.waitForTimeout(60);
  const games = await p.$$eval(".pl-game", (n) => n.length), on = () => p.$$eval('[data-pl-side][aria-pressed="true"]', (n) => n.map((x) => x.dataset.plSide));
  ok("CHANGE TEAMS lists every game of the day, both sides, the suggestion ticked", games === 9 && (await on()).sort().join() === first.slice().sort().join(), games + " " + (await on()).join());
  const tap = async (q) => { await p.click('[data-pl-side="' + q + '"]'); await p.waitForTimeout(60); return drawn(p); };
  const free_ = Object.keys(KEY).find((x) => !first.includes(KEY[x] + ":" + x)), spare = KEY[free_] + ":" + free_;
  d = await tap(spare);
  ok("  a tap adds a team, and the ticket becomes his", d.title === "Your parlay" && d.own === "true" && d.legs.length === first.length + 1 && !(await p.$("[data-pl-pays]")) && (await p.evaluate(() => document.activeElement.dataset.plSide)) === spare, d.title + " " + d.legs.join());
  const other = KEY[free_] + ":" + { TB: "NO", WAS: "ATL", CIN: "CAR" }[free_];
  d = await tap(other);
  ok("  THE OTHER SIDE OF A GAME TAKES ITS PLACE, never both", d.legs.length === first.length + 1 && d.keys.includes(other) && !d.keys.includes(spare), d.keys.join());
  const mine = sets.morning.picks.cards.flatMap((c) => ["home", "away"].map((k) => Object.assign({ key: c.sport + ":" + c.id + ":" + c.sides[k].abbr }, c.sides[k]))).filter((s) => first.concat(other).includes(s.key)).map((s) => ({ side: s.abbr, am: s.american, dec: dec(s.american), p: s.market }));
  ok("  priced the same way", same(d, every(mine, 0, { min: mine.length })), JSON.stringify(d));
  ok("  an underdog is a team he can pick, and past +100 the page says its chance was never checked", /underdogs past \+100 have not been checked against results/.test(d.all), d.all.slice(-300));
  for (const x of first.concat(other)) d = await tap(x);
  ok("  with none left it asks for one, and prints no figure", d.none === "No teams on it yet. Tap one below." && !d.chance && /No teams yet/.test(await say(p, ".pl-live")), JSON.stringify(d));
  d = await tap(spare);
  ok("  one team is not a parlay", d.none === "Add another team to make a parlay.", d.none);
  await p.click('[data-pl="reset"]'); await p.waitForTimeout(60);
  ok("  and one tap goes back to the suggestion", same(await drawn(p), every(pool, 2)) && (await drawn(p)).own === "false");
  await goRoute(p, "#/picks"); await p.click('[data-pick="nba:401910153"] .win-row'); await p.click('[data-pl-add$=":MIA"]'); await p.waitForTimeout(60);
  ok("ADD TO PARLAY on a winner starts his own with that team", (await say(p, ".win-acts")).startsWith("✓ In your parlaySee it (1)"), await say(p, ".win-acts"));
  await p.click('.win-acts a[href="#/parlay"]'); await p.waitForTimeout(450); d = await drawn(p);
  ok("  and it is there", d.title === "Your parlay" && d.legs.length === 1 && d.legs[0].startsWith("MIA "), JSON.stringify(d.legs));
  // Its game begins while the page is open.
  await p.clock.fastForward(13 * 3600e3); await p.waitForTimeout(80); d = await drawn(p);
  ok("  A GAME THAT BEGINS COMES OFF IT BY ITSELF, and is named", !d.legs.length && /^Heat is off your ticket: started, or no odds now\.$/.test(d.warn), JSON.stringify([d.legs, d.warn]));
  await close(p);

  // ---- NEVER FORCED, and which games can be on one
  p = await open("afternoon", { at: "2026-12-20T22:28:00Z", route: "#/parlay" }); pool = winners("afternoon", "2026-12-20T22:28:00Z"); d = await drawn(p);
  ok("THE ORDINARY EVENING: only games still to come, at odds dated 5:02 AM, and nothing that says they are current", pool.length === 2 && same(d, every(pool, 2)) && (await say(p, ".win-asof")) === "DraftKings odds as of 5:02 AM ET" &&
     !/\b(live|current|latest|right now|up to date)\b/i.test(await say(p, ".parlay [data-pl-part=ticket]")) && (await green(p)).length === 0, JSON.stringify(d.legs) + (await say(p, ".win-asof")));
  d = await pays(p, 5);
  ok("  TOO FEW GAMES FOR 5×: none is named, and it says so", !every(pool, 5) && !d.legs.length && !d.pays && d.none === "No parlay of these likely winners pays back 5× your stake. One is never forced.", JSON.stringify(d));
  await day(p, "2026-12-21"); d = await drawn(p);
  ok("  ONE GAME IS NOT A PARLAY, and the soonest day that has one is offered", d.none === "Only one game here can be on a parlay, and it takes two." && !d.legs.length && !(await p.$('.pl-ticket [data-win-day]')), JSON.stringify(d));
  d = await pays(p, 2);
  ok("  at 2× that is today", (await say(p, ".pl-ticket [data-win-day]")) === "See Today’s", await say(p, ".pl-ticket"));
  await p.click(".pl-ticket [data-win-day]"); await p.waitForTimeout(60);
  ok("  and a tap goes there", (await drawn(p)).legs.length === 2);
  await close(p);
  p = await open("late", { route: "#/parlay" }); d = await drawn(p); await p.click('[data-pl="edit"]'); await p.waitForTimeout(60);
  const why = await p.$$eval("[data-pl-side]", (n) => n.map((x) => x.dataset.plSide.split(":").pop() + ":" + (x.disabled ? x.querySelector("small").textContent : "yes")).sort().join());
  ok("AN UNCONFIRMED QUARTERBACK OR A PULLED LINE IS NEVER ON ONE, and each says why where it is listed", !d.legs.length && why === "BAL:yes,CLE:yes,DAL:starter unconfirmed,JAX:starter unconfirmed,NE:line pulled,NYJ:line pulled", why);
  await goRoute(p, "#/picks"); await p.click('[data-pick$="JAX_DAL"] .win-row'); await p.waitForTimeout(60);
  ok("  nor from its row", /^No parlay: starter unconfirmed/.test(await say(p, ".win-acts")) && (await p.$eval(".win-acts button", (x) => x.disabled)));
  await close(p);

  // ---- WITH A BOOST: the same rule with the offer counted in, and two answers kept apart
  p = await open("morning", { route: "#/parlay" }); pool = winners("morning");
  const estimate = async (f, x) => { d = await pays(p, x || 2); b = every(pool, x || 2, T(f)); return [same(d, b), !b || d.ev === (b.ev < 0 ? "Loses " + small(b.ev) + " per " + usd(b.stake) + " on average" : "Est. gain " + small(b.ev) + " per " + usd(b.stake) + ", at 5:02 AM odds")]; };
  let offer = { boost: "50", stake: "25", min: "3", total: "+300", floor: "-250" };
  await enterOffer(p, offer);
  let fit = await estimate(offer);
  ok("A BOOST, 50% on $25, three legs, +300, nothing past −250: the likeliest ticket that fits it, every figure by hand", fit.every(Boolean) && b.legs.length >= 3, JSON.stringify([fit, d]));
  ok("  A GAIN NEVER APPEARS WITHOUT THE TIME OF ITS ODDS, what it is with 2 points off each team, and to check the slip",
     b.ev > 0 && /^Est\. gain \$[\d.]+ per \$25, at 5:02 AM odds ?On average, if the chances are right\. If each team is 2 points less likely, it (gains|loses) [\d.$¢]+\. Not a verified bet\. A different parlay is: see below\.$/.test(d.cost) && d.cost.includes((b.off < 0 ? "loses " : "gains ") + small(b.off)), d.cost);
  const checked = async () => p.$eval(".pick-boost", (x) => ({ status: x.dataset.status, code: x.dataset.code, title: x.querySelector("h3").textContent, pill: x.querySelector(".pick-pill").textContent, text: x.textContent.replace(/\s+/g, " ").trim(), apart: !x.closest(".pl-ticket") })).catch(() => ({ text: "", none: true }));
  let v = await checked();
  ok("  THE VERIFIED ANSWER IS ANOTHER BOX, which says first that it is another ticket: BET, Hawks + Giants + Bengals, worth +10.5% after the allowance",
     v.apart && v.title === "A different parlay is a verified bet" && v.pill === "BET" && /Hawks −106 \+ Giants −147 \+ Bengals −171 ?Those odds were checked at 5:02 AM ET\. Good until 5:17 AM ET\. ?Pays \+\d+ with the boost, wins about \d+%, worth \+10\.5% per \$1 after 2 points off each team’s chance\. Skip it if the slip pays back less than \$164\.31 on \$25 \(\+558 if you go by the odds\)\.$/.test(v.text), v.text);
  // decision_log.py writes this answer down from Python, for the same terms.
  const kept = sets.morning.boosts.find((x) => x.promo_id === "b50-3leg-300-floor250");
  ok("  and it is the one the record keeps", kept.status === "BET" && Math.abs(100 * kept.value - 10.5) < 0.051 && kept.legs.length === 3 && kept.legs.every((l) => v.text.includes(signed(l.american))), JSON.stringify(kept.legs));
  let lit = await green(p);
  ok("  the only green on the page is that box", lit.length > 0 && (await p.$$eval(".pl-ticket, .pl-edit, .pl-boost", (n) => n.length)) > 0 && lit.every((x) => /verified bet|^BET/.test(x)), lit.join("|"));
  await p.clock.runFor(16 * 60e3); await p.waitForTimeout(80); v = await checked();
  ok("  SIXTEEN MINUTES ON IT IS NOT A BET, says which time ran out, and the estimate above still names its odds' time",
     v.status === "UNAVAILABLE" && v.pill === "Comparison expired" && /The prices behind it have run out \(5:1\d AM ET\)\. It is a bet only if they are checked again\./.test(v.text) && (await green(p)).length === 0 && /at 5:02 AM odds/.test((await drawn(p)).ev), v.text);
  await p.click('[data-pl="drop"]'); await p.waitForTimeout(80); d = await drawn(p);
  ok("  REMOVE takes it off the ticket and keeps the offer in his journal", same(d, every(pool, 2)) && !(await p.$(".pl-boost, .pick-boost")) && (await p.evaluate(() => JSON.parse(localStorage.getItem("sp.offers.v1")).entries.length)) === 1);
  await close(p);
  // Each limit, alone, against every ticket under the same limits.
  const off = [];
  await Promise.all([[{ boost: "100", stake: "50", maxStake: "20" }, 3], [{ boost: "50", stake: "40", maxExtra: "15" }, 3], [{ boost: "50", stake: "20", maxWin: "45" }, 3], [{ boost: "30", stake: "10", min: "2", max: "2" }, 2], [{ boost: "25", stake: "10", min: "1", max: "1", floor: "-300" }, 2], [{ boost: "50", stake: "10", min: "4", total: "+500" }, 5]].map(async ([f, x]) => {
    const q = await open("morning", { route: "#/parlay" });
    await enterOffer(q, f); await q.click('[data-pl-pays="' + x + '"]'); await q.waitForTimeout(80);
    const at = await drawn(q), want = every(pool, x, T(f));
    if (!(want ? same(at, want) : !at.legs.length && at.none) || at.warn) off.push(JSON.stringify([f, x, at.legs, at.chance, at.odds, at.pays, at.none, want && [want.legs.map((l) => l.side), want.p, want.back]]));
    await close(q);
  }));
  ok("EVERY TERM AND LIMIT IS IN THE SEARCH: most staked, most added, most won, fewest and most legs, shortest leg, lowest total", !off.length, off.join(" | "));
  p = await open("morning", { route: "#/parlay" });
  await enterOffer(p, { boost: "50", stake: "25", maxWin: "20" }); d = await pays(p, 2);
  ok("  a limit that stops it paying 2× says so and names no ticket", d.none === "This boost’s limits stop it paying back 2× your stake." && !d.legs.length, JSON.stringify(d.none));
  v = await checked();
  ok("  AND A LIMIT THE VERIFIED SEARCH NEVER SAW CANNOT LEAVE A BET STANDING", v.status === "UNAVAILABLE" && v.code === "limits" && v.pill === "Capped by the offer" && !/skip it if/i.test(v.text), v.text);
  await close(p);
  // The terms are for one day's games, and have to be today's to be a bet.
  p = await open("morning", { route: "#/parlay" }); await enterOffer(p, offer);
  await day(p, "2026-12-21");
  ok("AN OFFER FOR TODAY IS NOT PUT ON TOMORROW'S TICKET, and says so", /It is for Today’s games, so it is not on this ticket\./.test(await say(p, ".pl-boost")) && !/fits this boost/.test((await drawn(p)).none), await say(p, ".pl-boost"));
  await close(p);
  p = await open("morning", { route: "#/parlay" }); await p.click(".pl-panel > summary"); await p.click('[data-of="day"][data-value="any"]').catch(() => {}); await enterOffer(p, { boost: "50", stake: "10" });
  await p.clock.fastForward(24 * 3600e3); await p.waitForTimeout(80); v = await checked();
  ok("  TERMS TYPED YESTERDAY ARE NOT TODAY'S OFFER until he says they still stand", v.code === "old_terms" && v.pill === "Confirm the terms" && /not entered today/.test(v.text), v.text);
  await p.click('[data-pl="today"]').catch(() => {}); await p.waitForTimeout(80);
  ok("  and then they are", (await checked()).code !== "old_terms", (await checked()).code);
  await close(p);
  // The calculator inside it, over a kickoff. Five of the day's games start at 1 PM, and
  // until 2026-12-24 every second one stayed on the list and stopped the refresh, with the
  // answer from before kickoff left on screen.
  p = await open("morning", { route: "#/parlay", at: "2026-12-20T17:55:00Z" });
  await enterOffer(p, { boost: "50", stake: "10" }); await p.$$eval('.pl-panel, [data-fold="more"]', (n) => n.forEach((x) => { x.open = true; }));
  for (const g of await p.$$eval('[data-of="game"]', (n) => n.map((x) => x.dataset.game))) await p.evaluate((k) => { const x = [].find.call(document.querySelectorAll('[data-of="game"]'), (y) => y.dataset.game === k); if (x) x.click(); }, g);
  const priced = () => p.$$eval(".of-game", (n) => n.length), early = await priced();
  const stopped = await p.clock.runFor(4 * 60e3).then(() => "", (e) => e.message.split("\n")[0]);
  ok("THE CALCULATOR LETS EVERY GAME GO THAT BEGINS AT THE SAME MINUTE, and keeps refreshing", !stopped && early === 9 && (await priced()) === 4, stopped + " " + early + " then " + (await priced()));
  await close(p);
  // EDIT: the Giants' card has only DraftKings behind it, as BAL at PIT did that morning,
  // where the first cut put PIT on a ticket its own card would not back.
  p = await open("morning", { route: "#/parlay", edit: (i) => { i.picks.cards.find((x) => x.home.abbr === "NYG").market.source = "book"; } });
  await enterOffer(p, offer); v = await checked();
  ok("  A LEG NO OTHER BOOK BACKS IS NOT ON A VERIFIED TICKET", v.status === "BET" && !/Giants|Browns/.test(v.text), v.text);
  // His slip, from the ticket on screen.
  const want = (await drawn(p)).legs.map((x) => x.split(" ")[0]).sort().join();
  await p.click('[data-pl="slip"]'); await p.waitForTimeout(150);
  ok("CHECK MY SLIP opens the calculator with this ticket on it, its games first to be priced", (await p.$eval(".pl-panel", (x) => x.open)) &&
     (await p.$$eval('[data-of="leg"][aria-pressed="true"]', (n) => n.map((x) => x.closest("[data-side]").dataset.side.split(":").pop()).sort().join())) === want, want + " / " + (await p.$$eval('[data-of="leg"][aria-pressed="true"]', (n) => n.map((x) => x.closest("[data-side]").dataset.side).join())));
  await close(p);

  // ---- PYTHON'S ANSWER AND THE PAGE'S, for every reference promo. decision_log.py writes
  // the first down and the reader sees the second.
  const said = (code) => ({ expired_before_published: "expired", publication_unknown: "expired" })[code] || code, differ = [], codes = {};
  await Promise.all(["morning", "bet", "afternoon"].map(async (name) => {
    const at = await open(name);
    const got = await at.evaluate(([promos, day]) => fetch("data.json").then((r) => r.json()).then((data) => promos.map((x) => {
      const a = SP.picks.boost(data, day, { day: day, sports: [], t: {}, promo: { boost: String(x.boost_pct), legs: String(x.min_legs), maxlegs: "", total: "+" + x.min_total_american, floor: String(x.leg_floor_american || "") } });
      return { status: a.status, code: a.code, line: a.line };
    })), [sets[name].boosts.map((x) => x.promo), TODAY]);
    got.forEach((g, i) => { const x = sets[name].boosts[i]; codes[g.status + " " + g.code] = g.line; if (g.status !== x.status || g.code !== said(x.code)) differ.push(name + " " + x.promo_id + ": page " + g.status + " " + g.code + ", record " + x.status + " " + x.code); });
    await close(at);
  }));
  ok("THE BOOST'S ANSWER IS THE SAME ON THE PAGE AND IN THE RECORD, all five kinds of it", differ.length === 0 &&
     Object.keys(codes).sort().join() === "BET bet,NO BET no_ticket_worth_it,NO BET too_few_games,UNAVAILABLE expired,UNAVAILABLE legs_unverified", differ.join(" | ") || Object.keys(codes).join());
  ok("  NO BET only when every price was read, or the terms cannot be met; otherwise it says what is missing",
     /4 games are left on this page and these terms need 5 legs/.test(codes["NO BET too_few_games"]) && /No ticket that fits is worth its stake, even with the unchecked legs at their best/.test(codes["NO BET no_ticket_worth_it"]) &&
     /8 of 8 legs have no current price from other books/.test(codes["UNAVAILABLE legs_unverified"]), JSON.stringify(codes));

  // ---- NO BET IS A PROOF, NOT AN EMPTY SEARCH (2026-12-30): make_fixture._boost_proofs.
  const all = JSON.parse(fs.readFileSync(path.join(WEB, "data.json"), "utf8")), proof = all.verify_boost_proofs;
  const terms = (x) => ({ boost: String(x.boost_pct), legs: String(x.min_legs), maxlegs: x.max_legs == null ? "" : String(x.max_legs), total: x.min_total_american ? "+" + x.min_total_american : "", floor: x.leg_floor_american == null ? "" : String(x.leg_floor_american) });
  p = await open("morning", { at: new Date(new Date(proof.now).getTime() - 2 * 60e3) });      // `open` adds the two minutes back
  const ruled = await p.evaluate(([boards, asks, day]) => asks.map((x) => {
    const a = SP.picks.boost(JSON.parse(boards[x.board]), day, { day: day, sports: x.sports, t: {}, promo: x.terms });
    return { status: a.status, code: a.code, line: a.line, legs: a.status === "BET" ? a.boost.ticket.legs.length : 0, value: a.status === "BET" ? a.boost.ticket.ev : null };
  }), [proof.boards, proof.cases.map((x) => ({ board: x.board, sports: x.sports, terms: terms(x.promo) })), proof.day]);
  const line = {}, off2 = proof.cases.filter((x, i) => {
    const g = ruled[i], w = x.python || x.page; line[x.name] = g.line;
    return g.status !== w[0] || g.code !== w[1] || (x.python && (g.legs !== x.legs || (g.value || 0).toFixed(9) !== (x.value || 0).toFixed(9)));
  }).map((x) => x.name + ": page " + JSON.stringify(ruled[proof.cases.indexOf(x)]));
  ok("NO BET IS SAID ONLY WHERE IT IS PROVEN, the same on the page and in the record, on 28 made-up pages: sizes, 47 games, a league missing, a sport not here, a comparison run out", off2.length === 0 && ruled.length === 28, off2.join(" | "));
  ok("  and each says what it did not look at", /looks for tickets of 2 to 4 legs\. A longer one/.test(line["2 to 5 legs"]) && /too many 5-leg tickets/.test(line["47 games"]) &&
     /NFL games did not load/.test(line["NFL offer, the NFL missing"]) && !/games are left/.test(line["NFL offer, the NFL missing"]) && /a sport this page has no prices for/.test(line["hockey offer"]) &&
     /for the games on this page, with no leg longer than \+100/.test(line["nothing worth it"]), JSON.stringify(line));
  const sided = JSON.parse(all.verify_possible).map(([legs, x, want]) => [legs.map(([g, a, f]) => ({ sport: "nba", id: g, american: a, decimal: 1 + (a > 0 ? a / 100 : 100 / -a), fair: f })), terms(x), want]);
  const apart = await p.evaluate((rows) => rows.filter(([legs, x, want]) => { const a = SP.bets.possible(legs, x); return a.answer !== want[0] || a.size !== want[1]; }).length +
    (rows.filter((r) => r[2][0]).slice(0, 1).every(([legs, x]) => SP.bets.possible(legs, x, 0.5).answer === null) ? 0 : 1000), sided);
  ok("  ANY TICKET AT ALL? bets.js and parlay_boost say the same on 300 made-up boards, and out of steps is not a no", sided.length === 300 && apart === 0, apart + " apart");
  await close(p);

  // ---- A CLOCK THAT RUNS WHILE THE ANSWER IS WORKED OUT OR DRAWN (the owner's reviewer,
  // 2026-12-30). `late` moves time on by itself inside the work: on the page's Nth read of the
  // clock, for every N it reads, the last one too: a BET was given on a price that had gone
  // by the last read, and this left that read out (the reviewer's third look).
  p = await open("morning", { at: new Date(new Date(proof.now).getTime() - 2 * 60e3) });
  const raced = await p.evaluate(([boards, cases, day]) => {
    const real = Date.now, t0 = real(), out = {};
    cases.forEach((c) => {
      const data = JSON.parse(boards[c.board]), seen = [];
      let reads = 0;
      const ask = (at) => { let n = 0, late = 0; Date.now = () => { if (++n === at) late = c.jump; return t0 + late; };
        try { const a = SP.picks.boost(data, day, { day: day, sports: [], t: c.ends == null ? {} : { expires: t0 + c.ends }, promo: c.terms }); reads = Math.max(reads, n); return { a, n }; } finally { Date.now = real; } };
      seen.push(ask(0).a.status + " " + ask(0).a.code);
      for (let at = 1; at <= reads; at++) { const x = ask(at); if (x.n < at) continue;      // time never moved: this answer reads the clock less often
        seen.push(x.a.status + " " + x.a.code + (x.a.lapsed ? " again" : "")); }
      out[c.name] = { reads: reads, first: seen[0], after: seen.slice(1) };
    });
    return out;
  }, [proof.boards, [["reference", "current", { boost_pct: 25, min_legs: 1, max_legs: 1 }, null, 90e3], ["bet", "five", { boost_pct: 50, min_legs: 3, max_legs: 5, min_total_american: 800 }, null, 15 * 60e3],
    ["bet, offer over", "five", { boost_pct: 50, min_legs: 3, max_legs: 5, min_total_american: 800 }, 60e3, 2 * 60e3], ["no bet, offer over", "short", { boost_pct: 5, min_legs: 2 }, 60e3, 2 * 60e3],
    ["too few, offer over", "three", { boost_pct: 50, min_legs: 5 }, 60e3, 2 * 60e3]].map(([name, board, x, ends, jump]) => ({ name, board, terms: terms(x), ends, jump })), proof.day]);
  const wrongAt = Object.keys(raced).filter((k) => /UNAVAILABLE/.test(raced[k].first) || raced[k].reads < 3 || raced[k].after.some((x) => !/^UNAVAILABLE/.test(x)));
  ok("NO ANSWER OUTLIVES WHAT IT RESTS ON WHILE IT IS WORKED OUT: a comparison, a price or the offer running out at any read of the clock", wrongAt.length === 0 && /legs_unverified again/.test(raced.reference.after.join()) && /offer_ended again/.test(raced["too few, offer over"].after.join()), JSON.stringify(raced));
  await close(p);
  // Drawn, on the real page: time runs out between the answer and the timer that takes it down.
  const drawnLate = async (board, x, jump, days) => {
    const at = new Date(proof.now).getTime(), q = await open("morning", { at: new Date(at - 2 * 60e3), edit: (i) => { const d = JSON.parse(proof.boards[board]).insights; Object.keys(i).forEach((k) => { if (!(k in d) && k !== "ui") delete i[k]; }); Object.assign(i, d); } });
    await q.clock.pauseAt(new Date(at + 1000)); await goRoute(q, "#/parlay");
    await q.evaluate(() => { const f = SP.picks.boost; window.asked = 0; window.shift = 0; const real = Date.now; Date.now = () => real() + window.shift; SP.picks.boost = function () { const a = f.apply(this, arguments); window.asked++; if (window.jump && a && a.status !== "UNAVAILABLE") { window.was = a.status; window.shift = window.jump; window.jump = 0; } return a; }; });
    await q.evaluate((j) => { window.jump = j; const set = window.setTimeout; window.longest = 0; window.setTimeout = function (f, ms) { window.longest = Math.max(window.longest, ms || 0); return set.apply(window, arguments); }; }, jump);
    if (days) x = Object.assign({ expires: await q.evaluate((d) => { const t = new Date(Date.now() + d * 864e5); return new Date(t - t.getTimezoneOffset() * 6e4).toISOString().slice(0, 16); }, days) }, x);
    await enterOffer(q, Object.assign({ stake: "10" }, x));
    await q.clock.runFor(100); const asked = await q.evaluate(() => window.asked); await q.clock.runFor(2000);
    const got = await q.evaluate((n) => ({ was: window.was, status: (document.querySelector(".pick-boost") || { dataset: {} }).dataset.status, code: (document.querySelector(".pick-boost") || { dataset: {} }).dataset.code, asked: n, more: window.asked - n, longest: window.longest }), asked);
    await close(q); return got;
  };
  const [lateNo, lateBet] = await Promise.all([drawnLate("current", { boost: "25", min: "1", max: "1" }, 90e3), drawnLate("five", { boost: "50", min: "3", max: "5", total: "+800" }, 15 * 60e3)]);
  ok("  AND NONE STAYS ON THE PAGE WHEN ITS TIME RAN OUT WHILE IT WAS DRAWN: gone within a tenth of a second, and not asked for over and over",
     lateNo.was === "NO BET" && lateNo.code === "legs_unverified" && lateBet.was === "BET" && lateBet.code === "expired" && lateNo.asked <= 6 && lateBet.asked <= 6 && lateNo.more === 0 && lateBet.more === 0, JSON.stringify([lateNo, lateBet]));
  // A browser's timer holds 24.8 days. Past that it fires at once, and drew the page over and over.
  const month = await drawnLate("three", { boost: "50", min: "4" }, 0, 30);
  ok("  an offer that ends in 30 days is not asked about again and again: no timer is longer than a browser can hold", month.status === "NO BET" && month.code === "too_few_games" && month.more === 0 && month.longest === 2147483647, JSON.stringify(month));

  // ---- where the old addresses go, and what was saved before
  p = await open("morning", { route: "#/bets" });
  ok("OLD ADDRESSES STILL WORK: Bets opens Parlay", (await drawn(p)).title === "Suggested parlay" && (await p.$eval('.tab[aria-current="page"]', (x) => x.textContent.trim())) === "Picks" && !(await p.$eval(".pl-panel", (x) => x.open)));
  await enterOffer(p, offer);
  await p.evaluate(() => localStorage.setItem("sp.bets.promo.v1", '{"boost":"33","legs":"3"}'));
  const book = await p.evaluate(() => localStorage.getItem("sp.offers.v1"));
  await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(300); await goRoute(p, "#/offer"); await unfold(p);
  ok("  the calculator's opens Parlay with the calculator out, and an offer saved before is on the ticket and in the journal", (await p.$eval(".pl-panel", (x) => x.open)) && /50% boost/.test(await say(p, ".pl-boost")) &&
     /1 offer/.test(await say(p, '[data-part="journal"]')) && (await p.evaluate(() => localStorage.getItem("sp.offers.v1"))) === book, await say(p, ".pl-boost"));
  ok("  terms saved by the old Bets form are not taken for an offer, and are left where they are", !/33%/.test(await say(p)) && (await p.evaluate(() => localStorage.getItem("sp.bets.promo.v1"))) === '{"boost":"33","legs":"3"}');
  await close(p);

  // ---- phones, and nothing to draw
  const wide = [];
  await Promise.all([320, 375, 393, 440].map(async (width) => {
    const q = await open("morning", { width, route: "#/parlay" });
    await q.click('[data-pl-pays="5"]'); await q.click('[data-pl="edit"]'); await enterOffer(q, offer); await unfold(q);
    if (!(await fits(q))) wide.push(width);
    const tiny = await q.$$eval(".pl-pays button, .pl-acts button, [data-pl-side], .duo a, [data-win-day]", (n) => n.filter((x) => x.getBoundingClientRect().height < 40).length), cut = await q.$$eval(".pl-need span, .pl-nums b", (n) => n.filter((x) => { const r = x.getBoundingClientRect(); return r.left < 0 || r.right > innerWidth; }).length);
    if (tiny || cut) wide.push(width + ": " + tiny + " small, " + cut + " cut off");
    await close(q);
  }));
  ok("Parlay fits phones 320 to 440 wide with everything open, and nothing to tap is under 40px high", wide.length === 0, wide.join(","));
  p = await open("morning", { route: "#/parlay", edit: (i) => { delete i.picks; } });
  ok("an update without cards has no ticket, says so, and still has the calculator", /No picks in this update/.test(await say(p)) && !(await p.$(".pl-ticket")) && !!(await p.$('.pl-panel [data-part="terms"]')));
  await close(p);
  ok("parlay: no errors in any of it", problems.length === 0, problems.join(" | "));
}

// ------------------------------------------------------------- parlay offer
// AN OFFER, THE TICKET ON SCREEN AND THE VERIFIED ANSWER, held together. Each case is the
// owner's reviewer's, on the board it was found on: 2026-12-24 at 5:05 AM ET, that day's three
// games and Christmas Day's eight (christmas_eve_fixture.json). 50% on $10, two legs, +100.
async function parlayOfferChecks(browser, base) {
  const { sets, problems, open, close, say, day } = pickPages(browser, base);
  if (!sets) { ok("parlay offer: the fixture carries the cards", !IS_SOURCE_TREE); return; }
  const EVE = "2026-12-24", XMAS = "2026-12-25", OFFER = { boost: "50", stake: "10", min: "2", total: "+100" };
  const one = (p, q) => p.$eval(q, (x) => x.innerText.replace(/\s+/g, " ").trim()).catch(() => "");
  const book = (p) => p.evaluate(() => JSON.parse(localStorage.getItem("sp.offers.v1") || '{"entries":[]}').entries);
  const ticket = (p) => p.$eval(".pl-ticket", (x) => { const t = (q) => { const e = x.querySelector(q); return e ? e.textContent.replace(/\s+/g, " ").trim() : ""; };
    return { legs: [].map.call(x.querySelectorAll(".pl-legs li"), (l) => l.dataset.leg.split(":").pop()).sort().join("+"), n: ["chance", "odds", "pays", "ev"].map((k) => t('[data-n="' + k + '"]')).join(" | "), cost: t(".pl-cost"), warn: t(".of-warn") }; });
  const checked = (p) => p.$eval(".pick-boost", (x) => ({ status: x.dataset.status, code: x.dataset.code, same: x.dataset.same, title: x.querySelector("h3").textContent, pill: x.querySelector(".pick-pill").textContent, text: x.innerText.replace(/\s+/g, " ").trim() })).catch(() => ({ none: true, text: "" }));
  const eve = async (f, any) => {
    const p = await open("eve", { route: "#/parlay" });
    if (any) { await p.click(".pl-panel > summary"); await p.click('[data-of="day"][data-value="any"]'); }
    await enterOffer(p, Object.assign({}, OFFER, f)); return p;
  };
  // The ticket becomes these teams, by hand.
  const mine = async (p, sides) => {
    if (!(await p.$("[data-pl-side]"))) await p.click('[data-pl="edit"]');
    for (let had; (had = await p.$('[data-pl-side][aria-pressed="true"]'));) await had.click();
    for (const s of sides) { if (/ /.test(s)) await day(p, s.split(" ")[1]); await p.click('[data-pl-side$=":' + s.split(" ")[0] + '"]'); }
    await p.waitForTimeout(60);
  };
  const load = async (p, sides) => { await mine(p, sides); await p.click('[data-pl="slip"]'); await p.waitForTimeout(150); };
  const slip = async (p, f) => { for (const k of Object.keys(f)) await p.fill('[data-of-slip="' + k + '"]', f[k]); await p.waitForTimeout(330); };
  // A price typed off DraftKings: its sign is a button, its number a field.
  const price = async (p, side, am) => {
    const at = '.of-side[data-side="' + side + '"] ', want = am[0] === "-" ? "−" : "+";
    if (!(await p.$(at + "[data-of-price]"))) {
      const c = sets.eve.picks.cards.find((x) => x.sides.home.abbr === side || x.sides.away.abbr === side);
      await p.$$eval('.pl-panel, [data-fold="more"]', (n) => n.forEach((x) => { x.open = true; })); await p.click('[data-of="game"][data-game="' + c.sport + ":" + c.id + '"]', { timeout: 5000 });
    }
    if ((await one(p, at + ".of-sign")) !== want) await p.click(at + ".of-sign");
    await p.fill(at + "[data-of-price]", am.slice(1)); await p.waitForTimeout(330);      // the page waits a quarter of a second after typing
  };
  const locked = (p) => p.$eval('[data-of="used"]', (x) => x.disabled);
  const settle = async (p) => { const id = (await book(p))[0].id; return p.evaluate((id) => { SP.offerJournal.settle(id, "won", null, Date.now()); return SP.offerJournal.summary(Date.now()).bets; }, id); };
  const runs = [], step = (label, f) => runs.push([label, f]);

  // ---- 1. the day is a term like the rest
  step("AN OFFER FOR DECEMBER 24, LOOKING AT CHRISTMAS DAY: the suggestion leaves it out, $21.35 and −87¢, and THE SAME TEAMS TAPPED IN BY HAND are given nothing more, and say why", async () => {
    const p = await eve(); await day(p, XMAS); const a = await ticket(p);
    await p.click('[data-pl="edit"]'); await p.click('[data-pl-side$=":MIN"]'); await p.click('[data-pl-side$=":MIN"]'); await p.waitForTimeout(60); const b = await ticket(p);
    return [p, a.legs === "BOS+MIN" && a.n === "43% | +114 | $21.35 | Loses 87¢ per $10 on average" && !a.warn && b.legs === a.legs && b.n === a.n && b.warn === "This does not fit the boost: Celtics and Timberwolves are not on Thu, Dec 24, the only day it is for. The figures are without it.", JSON.stringify([a, b])];
  });
  step("  one team from each day: the one that is not on it is named", async () => {
    const p = await eve(); await mine(p, ["UNLV", "BOS " + XMAS]); const a = await ticket(p);
    return [p, a.legs === "BOS+UNLV" && /^This does not fit the boost: Celtics is not on Thu, Dec 24, the only day it is for\./.test(a.warn) && /Loses/.test(a.n), JSON.stringify(a)];
  });
  step("  THE SLIP REFUSES IT: $10, +114 and $27.03 are not confirmed, and nothing can be saved", async () => {
    const p = await eve(); await day(p, XMAS); await load(p, ["BOS", "MIN"]); await slip(p, { stake: "10", odds: "114", payout: "27.03" }); const t = await one(p, '[data-ticket="slip"]');
    return [p, /Does not fit the offer: BOS and MIN are not on Thu, Dec 24, the only day it is for\./.test(t) && !/Positive|boost adds|5\.63/.test(t) && (await locked(p)) && (await book(p))[0].status === "open", t.slice(0, 400)];
  });
  step("  ANY DAY STILL MEANS ANY DAY: the boost is on Christmas Day's ticket, on one with both days, and on the slip", async () => {
    const p = await eve({}, true); await day(p, XMAS); const a = await ticket(p); await mine(p, ["BOS", "MIN"]); const b = await ticket(p); await load(p, ["MIN", "UNLV " + EVE]); const c = await ticket(p);
    return [p, /Est\. gain/.test(a.n) && !b.warn && /\$27\.03 \| Est\. gain \$1\.56/.test(b.n) && !c.warn && c.legs === "MIN+UNLV" && /Est\. gain/.test(c.n) && !/Does not fit/.test(await one(p, '[data-ticket="slip"]')) && !(await locked(p)), JSON.stringify([a.n, b, c.n])];
  });
  step("CORRECTING THE STAKE WITH CHRISTMAS DAY ON SCREEN LEAVES THE OFFER'S DAY ALONE, and the form shows whose day it is", async () => {
    const p = await eve(); await day(p, XMAS); await p.click('[data-pl="terms"]'); await p.waitForTimeout(80);
    const chips = await p.$$eval('[data-of="day"]', (n) => n.map((x) => x.textContent + (x.getAttribute("aria-pressed") === "true" ? "*" : "")).join());
    await p.fill("#of-stake", "15"); await p.click('[data-of="work"]'); await p.waitForTimeout(80); const e = (await book(p))[0];
    return [p, chips === "Today*,Tomorrow,Any day" && e.terms.day === EVE && e.terms.stake === 15 && /today’s games/.test(await one(p, ".pl-boost")), chips + " " + JSON.stringify(e.terms)];
  });
  step("  it moves when he moves it, and its log says what it was before", async () => {
    const p = await eve(); await p.click('[data-pl="terms"]'); await day(p, XMAS); await p.click('[data-of="day"][data-value="' + XMAS + '"]'); await p.click('[data-of="work"]'); await p.waitForTimeout(80); const a = (await book(p))[0];
    await p.click('[data-pl="terms"]'); await p.click('[data-of="day"][data-value="any"]'); await p.click('[data-of="work"]'); await p.waitForTimeout(80); const b = (await book(p))[0];
    return [p, a.terms.day === XMAS && /Before: .*Thu, Dec 24’s games/.test(a.log[0].what) && b.terms.day === null && /Before: .*Fri, Dec 25’s games/.test(b.log.map((x) => x.what).join(" ")), JSON.stringify([a.terms.day, b.terms.day, b.log])];
  });
  step("  and a new offer is for the day on screen, whichever it was tapped to before", async () => {
    const p = await open("eve", { route: "#/parlay" }); await p.click(".pl-panel > summary"); await day(p, XMAS); const chip = await one(p, '[data-of="day"]'); await enterOffer(p, OFFER); const e = (await book(p))[0];
    return [p, chip === "Tomorrow" && e.terms.day === XMAS, chip + " " + e.terms.day];
  });
  step("A REAL RECEIPT THAT BREAKS IT CAN STILL BE WRITTEN DOWN: asked once, kept on the second tap with its teams, counted, and none of it called the boost's", async () => {
    const p = await eve(); await day(p, XMAS); await load(p, ["BOS", "MIN"]);
    await p.evaluate(() => { document.querySelector(".of-journal").open = true; }); await p.waitForTimeout(100); await p.evaluate(() => { document.querySelector(".of-entry").open = true; }); await p.waitForSelector(".of-entry section", { state: "attached" });
    await p.click('[data-of="late"]'); await p.waitForTimeout(60); await p.fill("[data-late-stake]", "10"); await p.fill("[data-late-odds]", "114"); await p.fill("[data-late-payout]", "27.03");
    await p.click('[data-of="wrote"]'); await p.waitForTimeout(80); const asked = await one(p, ".of-journal"), before = (await book(p))[0].actual;
    await p.click('[data-of="wrote"]'); await p.waitForTimeout(80); const e = (await book(p))[0], b = await settle(p);
    return [p, /BOS −231 and MIN −204, the teams on your slip are kept with it/.test(asked) && /Check this first: BOS and MIN are not on Thu, Dec 24, the only day it is for\. If the slip really says it, tap Save again: the bet is kept as it was paid/.test(asked) && !before && e.actual.confirmed && e.actual.legs.map((l) => l.side).join() === "BOS,MIN" &&
      b.n === 1 && Math.abs(b.profit - 17.03) < 0.001 && b.promo === 0 && b.unsplit === 1, JSON.stringify([asked.slice(-420), e.actual && e.actual.legs.length, b])];
  });

  // ---- 2. a BET is for the prices it was given at
  const FLOOR = { max: "2", floor: "-160" }, AT = "Tulane −102 + UNLV −155", BET = (v) => v.status === "BET" && v.pill === "BET" && v.text.includes(AT) && /\+339 with the boost.*\+14\.1%/.test(v.text);
  step("THE VERIFIED TICKET, TYPED AT UNLV −161 AND SDSU +135: no BET, no value, no price to take, and which odds were checked", async () => {
    const p = await eve(FLOOR), a = await checked(p); await load(p, ["TULN", "UNLV"]); const b = await checked(p); await price(p, "UNLV", "-161"); await price(p, "SDSU", "+135"); const c = await checked(p);
    return [p, BET(a) && a.same === "false" && BET(b) && b.same === "true" && c.status === "UNAVAILABLE" && c.code === "typed_prices" && c.title === "Not a verified bet now" && c.pill === "Odds changed" && c.text.includes(AT) && /This was a verified bet at 5:04 AM ET\. You typed UNLV −161 \(−155 was checked\) and San Diego State \+135 \(\+130 was checked\), so that no longer holds\./.test(c.text) &&
      !/\+339|14\.1|Skip it|Good until|below/.test(c.text) && !/verified bet too/.test((await ticket(p)).cost) && /UNLV is shorter than −160/.test(await one(p, '[data-ticket="slip"]')), JSON.stringify([a.text, c])];
  });
  step("  the other side's price alone is enough, and a better one too; −155 and +130 typed again bring it back", async () => {
    const p = await eve(FLOOR); await load(p, ["TULN", "UNLV"]); await price(p, "SDSU", "+135"); const a = await checked(p); await price(p, "SDSU", "+130"); const b = await checked(p); await price(p, "UNLV", "-150"); const c = await checked(p); await price(p, "UNLV", "-155"); const d = await checked(p);
    return [p, a.code === "typed_prices" && !/You typed UNLV/.test(a.text) && BET(b) && c.code === "typed_prices" && c.status === "UNAVAILABLE" && BET(d), [a.code, b.status, c.code, d.status].join()];
  });
  step("  A PRICE TYPED FOR ANOTHER GAME TAKES NOTHING AWAY", async () => {
    const p = await eve(FLOOR); await price(p, "HOU", "-330"); const a = await checked(p); await price(p, "PHI", "+270"); const b = await checked(p);
    return [p, BET(a) && BET(b), a.text + b.text];
  });
  step("  A SLIP OF THAT TICKET THAT PAYS LESS THAN ITS ODDS MAKE, more than they can, or shows other odds, takes it away; the right figures do not", async () => {
    const p = await eve(FLOOR); await load(p, ["TULN", "UNLV"]); const seen = [];
    for (const f of [{ payout: "43.87" }, { payout: "38" }, { payout: "60" }, { payout: "", odds: "+226" }, { odds: "+190" }, { odds: "" }]) { await slip(p, f); seen.push((await checked(p)).code); }
    await slip(p, { payout: "38" }); const v = await checked(p);
    return [p, seen.join() === "bet,typed_slip,typed_slip,bet,typed_slip,bet" && v.pill === "Slip does not match" && /This was a verified bet at 5:04 AM ET\. The numbers on your slip are not the ones it was checked at\./.test(v.text), seen.join() + " " + v.text];
  });
  // The slip's own figures (the owner's reviewer, on 0401c29). The odds on it are a whole number,
  // so they are held to the ticket by the calculator's rounding and never set against its exact
  // price; what it says he gets back is exact, and has to be worth the stake at the checked chance.
  step("THE PAYOUT ON THE SLIP DECIDES. $17 with $10 at most from the boost, +226 typed: $65.28 and $65.35 lose and take BET away in words, $65.36 is worth its stake and keeps it", async () => {
    const p = await eve({ stake: "17", maxExtra: "10" }), a = await checked(p), seen = []; await load(p, ["TULN", "UNLV"]);
    for (const x of ["65.28", "65.35", "65.36", "65.39", ""]) { await slip(p, { stake: "17", odds: "+226", payout: x }); const v = await checked(p); seen.push([x, v.status, v.code, await locked(p)].join(" ")); }
    await slip(p, { payout: "65.28" }); const v = await checked(p);
    return [p, a.code === "bet" && seen.join() === "65.28 UNAVAILABLE typed_payout false,65.35 UNAVAILABLE typed_payout false,65.36 BET bet false,65.39 BET bet false, BET bet false" && v.pill === "Payout too low" && v.title === "Not a verified bet now" &&
      v.text.endsWith("This was a verified bet at 5:04 AM ET. Your slip pays $65.28 on $17. To be worth its stake it has to pay $65.36 or more."), seen.join() + " " + v.text];
  });
  step("  A BET IS DESCRIBED BY THE SLIP IT WAS JUDGED ON. $10 at most from the boost, entered at $10: $15 and $17 have their own odds, return and least payout, and the offer's are named as the offer's", async () => {
    const p = await eve({ maxExtra: "10" }), seen = [], own = "Pays +326 on $10 with the boost and its limit, wins about 26%, worth +10.8% per $1 after 2 points off each team’s chance. Skip it if the slip pays back less than $38.45 on $10 (+285 if you go by the odds).";
    const slips = (pays, worth, least) => pays + ", wins about 26%, worth " + worth + " per $1 after 2 points off each team’s chance. Skip it if the slip pays back less than " + least + " (+285 if you go by the odds). The offer’s terms make it +326 on $10, worth +10.8%.";
    const look = async (want) => { const v = await checked(p); seen.push(v.status === "BET" && v.text.replace(/^.* ET\. /, "") === want ? "ok" : v.status + " " + v.text); };
    await load(p, ["TULN", "UNLV"]); await look(own);
    for (const [stake, payout, want] of [["10", "42.58", own], ["15", "58.87", slips("Your slip pays $58.87 on $15 (+292)", "+2.1%", "$57.67 on $15")], ["17", "65.39", slips("Your slip pays $65.39 on $17 (+285)", "+0.05%", "$65.36 on $17")],
      ["17", "", slips("On $17 it would pay $65.42 (+285)", "+0.09%", "$65.36 on $17")], ["10", "", own], ["10", "42.58", own]]) { await slip(p, { stake, odds: "+226", payout }); await look(want); }
    // Another ticket on the slip says nothing of this one; back on it, the stake is still typed and the rest is not.
    await slip(p, { stake: "15", payout: "58.87" }); await load(p, ["HOU", "UNLV"]); await look(own); await load(p, ["TULN", "UNLV"]); await look(slips("On $15 it would pay $58.87 (+292)", "+2.1%", "$57.67 on $15"));
    await slip(p, { stake: "" }); await look(own);
    // Nothing on the slip outlives the check.
    await slip(p, { stake: "15", odds: "+226", payout: "58.87" }); await p.clock.runFor(16 * 60e3); await p.waitForTimeout(80); const v = await checked(p);
    return [p, seen.length === 10 && seen.every((x) => x === "ok") && v.code === "expired" && /Pays \+326 on \$10 with the boost and its limit/.test(v.text) && !/Your slip|58\.87/.test(v.text), seen.join(" | ") + " | " + v.text];
  });
  step("  THE PAGE'S OWN FIGURES KEEP IT: +330 and $59.53 on three legs, typed as printed; a total a point off, or a payout its odds do not make, still take it away", async () => {
    const p = await eve({ min: "3", total: "+300" }), seen = []; await load(p, ["HOU", "TULN", "UNLV"]); const t = await ticket(p);
    for (const f of [{ odds: "+330", payout: "59.53" }, { payout: "" }, { odds: "+331" }, { odds: "+329" }, { odds: "+330", payout: "55" }, { payout: "70" }]) { await slip(p, f); seen.push((await checked(p)).code); }
    return [p, / \| \$59\.53 \| /.test(t.n) && seen.join() === "bet,bet,bet,typed_slip,typed_slip,typed_slip", t.n + " " + seen.join()];
  });
  step("  AND NO SLIP MAKES ONE: with $1 at most from the boost Picks has no bet, and $38.50 on $10, which would pay, is not one", async () => {
    const p = await eve({ maxExtra: "1" }), a = await checked(p), seen = []; await load(p, ["TULN", "UNLV"]);
    for (const x of ["33.58", "38.50"]) { await slip(p, { stake: "10", odds: "+226", payout: x }); seen.push((await checked(p)).code); }
    return [p, a.code === "limits" && seen.join() === "limits,limits", a.code + " " + seen.join()];
  });
  // `expires` is typed in the phone's own time, whatever that is where this runs.
  const until = async (utc) => { const p = await open("eve", { route: "#/parlay" }); await enterOffer(p, Object.assign({}, OFFER, { expires: await p.evaluate((u) => new Date(Date.parse(u) - new Date(u).getTimezoneOffset() * 6e4).toISOString().slice(0, 16), utc) })); return p; };
  const reach = async (p, utc) => { await p.clock.runFor(Date.parse(utc) - (await p.evaluate(() => Date.now()))); await p.waitForTimeout(60); return checked(p); };
  step("IT IS GOOD UNTIL THE OFFER ENDS, when that is first: 5:10 and not 5:19, and at 5:10 the bet and the boost are gone, to the second", async () => {
    const p = await until("2026-12-24T10:10:00Z"), a = await checked(p), b = await reach(p, "2026-12-24T10:09:59Z"), c = await reach(p, "2026-12-24T10:10:01Z"), t = await ticket(p);
    return [p, BET(a) && /Good until 5:10 AM ET\./.test(a.text) && BET(b) && c.none && /Loses 54¢ per \$10/.test(t.n) && (await one(p, ".pl-boost")) === "", JSON.stringify([a.text, b.status, c, t.n])];
  });
  step("  an offer that ends later leaves it at 5:19, and it runs out then, to the second", async () => {
    const ends = sets.eve.legs.filter((l) => /^(TULN|UNLV)$/.test(l.side)).map((l) => Math.min(Date.parse(l.shop.expires_at), Date.parse(l.price_captured_at) + 15 * 60e3)), at = (s) => new Date(Math.min(...ends) + s * 1e3).toISOString();
    const p = await until("2026-12-24T10:30:00Z"), a = await checked(p), b = await reach(p, at(-1)), c = await reach(p, at(1));
    return [p, ends.length === 2 && BET(a) && /Good until 5:19 AM ET\./.test(a.text) && BET(b) && c.code === "expired", JSON.stringify([at(0), a.text, b.status, c.code])];
  });
  step("THE LEAST IT CAN PAY IS WORTH MORE THAN THE STAKE, NEVER THE SAME: +285 and +444, with the exact payout beside each; and breaking even is one short, at every sort of price", async () => {
    const p = await eve(), a = await checked(p), q = await eve({ min: "3", total: "+300" }), b = await checked(q); await close(q);
    const m = await p.evaluate(() => { const M = SP.offerMath; return { odds: [0.5, 0.6, 0.25, 0.4, 0.1 + 0.2, 0.260102766, 0.184089813458628].map(M.leastOdds).join(), back: [M.leastBack(0.25, 10), M.leastBack(0.260102766, 17)].join(), even: M.beats(0.25, 40, 10), over: M.beats(0.25, 40.01, 10) }; });
    return [p, /Skip it if the slip pays back less than \$38\.45 on \$10 \(\+285 if you go by the odds\)\.$/.test(a.text) && /less than \$54\.33 on \$10 \(\+444 if/.test(b.text) &&
      m.odds === "+101,−149,+301,+151,+234,+285,+444" && m.back === "40.01,65.36" && !m.even && m.over, JSON.stringify([a.text.slice(-90), b.text.slice(-90), m])];
  });
  step("  a slip of OTHER teams that does not add up says nothing about it", async () => {
    const p = await eve(FLOOR); await load(p, ["HOU", "TULN"]); await slip(p, { payout: "90" }); const v = await checked(p);
    return [p, BET(v) && (await locked(p)), v.text];
  });
  step("  WHEN ITS FIFTEEN MINUTES ARE UP the checked odds typed again bring back no BET", async () => {
    const p = await eve(FLOOR); await load(p, ["TULN", "UNLV"]); await price(p, "UNLV", "-161"); await p.clock.runFor(16 * 60e3); await p.waitForTimeout(80); const a = await checked(p); await price(p, "UNLV", "-155"); const b = await checked(p);
    return [p, a.code === "expired" && b.code === "expired" && /run out \(5:19 AM ET\)/.test(b.text), a.code + " " + b.text];
  });
  step("  AND TYPED PRICES NEVER MAKE ONE: an offer Picks answered No bet, at odds that would pay, is only no longer answered", async () => {
    const p = await eve({ min: "3", total: "+400" }), a = await checked(p); await price(p, "UNLV", "+150"); await price(p, "SDSU", "-170"); const b = await checked(p);
    return [p, a.status === "NO BET" && a.code === "no_ticket_worth_it" && b.status === "UNAVAILABLE" && b.code === "typed_prices" && /^No verified bet with this boost.*No ticket was worth its stake\. You typed/.test(b.text), JSON.stringify([a, b])];
  });

  // ---- 3. figures under the offer's limits
  for (const [k, v] of [["maxExtra", "1"], ["maxWin", "23.58"]]) step((k === "maxExtra" ? "HELD TO $1 FROM THE BOOST" : "  HELD TO $23.58 WON IN ALL") + ": the ticket is shown at +236 and −12.7%, never +339 and +14.1%, before its prices run out and after", async () => {
    const p = await eve({ [k]: v }), a = await checked(p); await p.clock.runFor(16 * 60e3); await p.waitForTimeout(80); const b = await checked(p), right = (x) => x.text.includes(AT) && /Pays \+236 on \$10 with the boost and its limit, wins about 26%, worth −12\.7% per \$1/.test(x.text) && !/339|14\.1|Skip it/.test(x.text);
    return [p, a.code === "limits" && a.status === "UNAVAILABLE" && right(a) && b.code === "expired" && right(b), JSON.stringify([a, b])];
  });

  // ---- 4. whose answer it is
  // His offer with a shortest leg of -155, the price UNLV was at (2026-12-26): the verified
  // answer said No bet over the ticket it called a BET at -156.
  step("AN OFFER THAT ALLOWS NO LEG SHORTER THAN -155 CAN USE UNLV AT -155: a BET there and at -156, and No bet at -154", async () => {
    const seen = []; let p;
    for (const floor of ["-156", "-155", "-154"]) { if (p) await close(p); p = await eve({ max: "2", floor }); seen.push(await checked(p)); }
    return [p, BET(seen[0]) && BET(seen[1]) && seen[2].status === "NO BET" && seen[2].code === "no_ticket_worth_it", JSON.stringify(seen.map((v) => [v.status, v.code, v.text.slice(0, 160)]))];
  });
  step("  and the record says the same three things", async () => {
    const p = await open("eve"), want = JSON.parse(fs.readFileSync(path.join(WEB, "data.json"), "utf8")).verify_leg_minimum.offers;
    const got = await p.evaluate(([floors, day]) => fetch("data.json").then((r) => r.json()).then((data) => floors.map((f) => {
      const a = SP.picks.boost(data, day, { day: day, sports: [], t: {}, promo: { boost: "50", legs: "2", maxlegs: "", total: "+100", floor: String(f) } }), t = a.status === "BET" ? a.boost.ticket : null;
      return { floor: f, status: a.status, code: a.code, legs: t ? t.legs.map((l) => l.side + " " + l.display) : [], value: t ? +t.ev.toFixed(6) : null };
    })), [want.map((x) => x.floor), EVE]);
    return [p, want.length === 3 && JSON.stringify(got) === JSON.stringify(want.map((x) => Object.assign({}, x, { value: x.value == null ? null : +x.value.toFixed(6) }))), JSON.stringify([got, want])];
  });
  step("HOUSTON + UNLV SUGGESTED, TULANE + UNLV VERIFIED: the heading says it is another, the ticket above says it is not one, and each is said when they are the same", async () => {
    const p = await eve(), a = await ticket(p), v = await checked(p); await mine(p, ["TULN", "UNLV"]); const b = await ticket(p), w = await checked(p);
    return [p, a.legs === "HOU+UNLV" && /Not a verified bet\. A different parlay is: see below\.$/.test(a.cost) && v.title === "A different parlay is a verified bet" && BET(v) && /Those odds were checked at 5:04 AM ET\. Good until 5:19 AM ET\./.test(v.text) && !/Is it a/.test(await say(p)) &&
      /It is a verified bet too: see below\.$/.test(b.cost) && w.title === "This parlay is a verified bet" && BET(w), JSON.stringify([a.cost, v.text, b.cost, w.title])];
  });
  step("  looking at another day it says which day's games it is for, and once that day is over it says nothing", async () => {
    const p = await eve(); await day(p, XMAS); const v = await checked(p); await p.clock.fastForward(24 * 3600e3); await p.waitForTimeout(100); const w = await checked(p);
    return [p, BET(v) && /It is for today’s games\. Those odds/.test(v.text) && w.none && /It was for Thu, Dec 24’s games\./.test(await one(p, ".pl-boost")), JSON.stringify([v.text, w]) + (await one(p, ".pl-boost"))];
  });
  // Chromium keeps a page still by itself when something above changes height; Safari, which is
  // what he has, does not. So once with that help and once without: held, and not twice.
  step("  and a price typed in the calculator stays under his thumb when the words above it change, with the browser's help or none", async () => {
    const p = await eve(FLOOR), out = [], q = '.of-side[data-side="UNLV"] [data-of-price]'; await load(p, ["TULN", "UNLV"]); await p.focus(q);
    const at = () => p.$eval(q, (x) => x.getBoundingClientRect().top), tall = () => p.$eval(".pick-boost", (x) => x.offsetHeight);
    for (const v of ["161", "155"]) { const was = await at(), h = await tall(); await p.fill(q, v); await p.waitForTimeout(400); out.push([h - (await tall()), Math.round((await at()) - was)]); if (v === "161") await p.addStyleTag({ content: "* { overflow-anchor: none !important; }" }); }
    return [p, out[0][0] > 20 && out[1][0] < -20 && out.every((x) => Math.abs(x[1]) < 3) && (await p.evaluate(() => document.activeElement.hasAttribute("data-of-price"))), JSON.stringify(out)];
  });

  // Four pages at a time; printed in order.
  const done = []; let next = 0;
  await Promise.all([0, 1, 2, 3].map(async () => { while (next < runs.length) { const i = next++; try { const r = await runs[i][1](); await close(r[0]); done[i] = r.slice(1); } catch (e) { done[i] = [false, String(e.message).split("\n")[0]]; } } }));
  runs.forEach((r, i) => ok((i ? "" : "parlay offer: ") + r[0], done[i][0], done[i][1]));
  ok("parlay offer: no errors in any of it", problems.length === 0, problems.join(" | "));
}

// ----------------------------------------------------------------- evidence
// EVERY RESULT SAYS WHAT KIND OF NUMBER IT IS (2026-12-22, evidence.py). Not a list of
// the places known to print one: this opens every fold on every tab and reads what is
// on screen. A sentence or cell that states a result (a return, wins out of picks,
// tickets cashed) must sit in an element naming its kind, and under the label, or for
// a market comparison beside what the price needed. A new figure on any tab fails here
// until somebody says which kind it is.
async function evidenceChecks(browser, base) {
  const fixture = JSON.parse(fs.readFileSync(path.join(WEB, "data.json"), "utf8"));
  const sets = fixture.verify_picks;
  if (!sets) { ok("evidence: the fixture carries the cards", !IS_SOURCE_TREE); return; }
  const stats = { n: 40, wins: 26, units: 2.5, roi: 0.0625, drawdown: 3.1 };
  const rowOf = (i, won) => ({ sport: "nba", date: "2026-12-" + (10 + i), matchup: "A @ B", side: "B", score: 91, price: -150, fair: 0.58, p: 0.6, reason: "x", selected: i % 2 === 0, won: won, baseline: true, n: i, phase: "regular", minimum: -140, qb: false, net: won ? 0.6667 : -1 });
  const log = { evidence: "hypothetical", logged: 64, settled: 60, reduced: 0, cashed: 16, cash_rate: 0.2667, expected_rate: 0.2258, roi: 0.3559, expected_roi: 0.2229,
                null: { cash: [0.083, 0.4], roi: [-0.55, 1.21] }, legs: { n: 85, won: 53, rate: 0.6235, fair: 0.6028, gap: 0.0207, gap_ci: [-0.045, 0.094] } };
  const record = { evidence: "verified", since: "2026-12-22", games: 38, bets: 0, won: 0, lost: 0, pushed: 0, given_back: 0, waiting: 0, units: 0, roi: null };
  const problems = [];
  const open = async (set, edit) => {
    const p = await newPage(browser, { viewport: { width: 390, height: 844 } });
    p.problems = collectProblems(p, base);
    await p.clock.install({ time: new Date(new Date(sets[set].now).getTime() + 2 * 60e3) });
    await p.route("**/roi.json*", (route) => route.fulfill({ json: { evidence: "hypothetical", rows: [rowOf(0, 1), rowOf(1, 0), rowOf(2, 1)],
      paper: { observations: 9, n: 3, pending: 1, roi: 0.12, last_quote_clv: 0.01, clv_n: 3 },
      reports: { "Forward · NBA": { current: Object.assign({ needed: 0.7 }, stats) }, "CFB · first quote": { current: stats }, "Boosts · per offer": { market: { n: 60, won: 11, roi: 0.33, unboosted_roi: -0.05 } }, "Confirmed pairs": { matched: stats } } } }));
    await p.route("**/data.json*", async (route) => {
      const data = JSON.parse(JSON.stringify(fixture));
      data.generated_at = sets[set].now;
      data.insights.picks = JSON.parse(JSON.stringify(sets[set].picks));
      data.insights.picks.betting_record = Object.assign({}, record, set === "bet" ? { bets: 1, lost: 1, units: -1, roi: -1 } : {});
      data.insights.bets = Object.assign({}, data.insights.bets, { legs: sets[set].legs, ticket_log: log, ticket_log_lean: Object.assign({}, log, { roi: -0.42 }) }, sets[set].rows);
      // The three places a shopped price is drawn: a row, a price edge, a snapshot.
      const b = data.insights.bets, row = b.straight.concat(b.parlay)[0], at = new Date(sets[set].now), later = new Date(at.getTime() + 10 * 60e3).toISOString();
      const quote = { best_american: -150, best_book: "DraftKings", draftkings: -150, fair: 0.61, edge: 0.0167, in_band: true, captured_at: at.toISOString(), expires_at: later, minimum_american: -156, books: 5 };
      if (row) {
        row.shop = Object.assign({}, quote, { best_american: row.american, draftkings: row.american });   // the page draws it only when the two agree
        b.edges = [Object.assign({ sport: row.sport, id: row.id, side: row.side, opponent: row.opponent, at_home: row.at_home, start_utc: row.start_utc }, quote)];
        b.price_snapshots = [{ sport: row.sport, id: row.id, start_utc: row.start_utc, until: row.start_utc, captured_at: at.toISOString(),
          away: { side: row.side, american: -150, book: "DraftKings", fair: 0.61 }, home: { side: row.opponent, american: 135, book: "DraftKings", fair: 0.39 } }];
        Object.assign(b, { shop_captured_at: at.toISOString(), shop_reference: "Pinnacle", shop_books: "DraftKings" });
      }
      if (edit) edit(data.insights);
      await route.fulfill({ contentType: "application/json", body: JSON.stringify(data) });
    });
    await p.goto(base + "/index.html", { waitUntil: "domcontentloaded" });
    await p.waitForTimeout(400);
    return p;
  };
  // Every block of words on screen that states a result, and what is wrong with it.
  const read = (p) => p.evaluate(() => {
    const RESULT = /\bROI\b|\breturn(s|ed|ing)?\b.*\d|\d.*\breturned\b|\bunits?\b.*\d|\d.*per \$1|per \$1.*\d|\bwon \d|\d+ of [\d,]+ (\S+ )*(won|cashed)|\bcashed\b.*\d|\bcashes \d|lost money|\bprofit|\bworth [+−-]\d|\b(loses|gains?) [$\d]/i;
    const BLOCK = "p,li,td,dd,summary,.pick-stat,.bet-record,.graded-warning,.graded-grid > div,.bet-ticket-facts > span,.bet-facts > span,.bet-shop,.pl-cost,.win-near li,.win-bet p";
    const out = { seen: {}, bad: [], words: [] };
    const root = document.querySelector("main") || document.body, walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), blocks = new Set();
    while (walk.nextNode()) {
      const e = walk.currentNode.parentElement;
      if (!walk.currentNode.nodeValue.trim() || !e.getClientRects().length || e.closest("script,style,option")) continue;
      blocks.add(e.closest(BLOCK) || e);
    }
    blocks.forEach((e) => {
      const own = e.cloneNode(true);                      // a row's own words, not those of the blocks inside it
      own.querySelectorAll(BLOCK).forEach((x) => x.remove());
      let text = own.textContent.replace(/\s+/g, " ").trim();
      const label = e.getAttribute("data-label");
      if (label) text = label + " " + text;
      if (/\b(un)?proven\b|guarantee|sure thing|lost money|\bROI\b/i.test(text) && !/Not yet proven here/.test(text)) out.words.push(text.slice(0, 120));
      if (e.closest('.bet-help, [data-fold="help"]') || !/\d/.test(text)) return;      // definitions, and words with no figure in them
      if (!RESULT.test(text)) return;
      const home = e.closest("[data-evidence]"), kind = home && home.dataset.evidence;
      out.seen[kind] = (out.seen[kind] || 0) + 1;
      ["shop", "edge"].forEach((k) => { if (/worth/.test(text) && e.closest(".bet-" + k)) out.seen[k] = (out.seen[k] || 0) + 1; });
      if (!home) { out.bad.push("no kind: " + text.slice(0, 140)); return; }
      const pill = home.querySelector('.ev[data-kind="' + kind + '"]');
      if (kind === "estimate" || (pill && pill.getClientRects().length) || (kind === "market" && /needed/.test(text)) || (kind === "forecast" && /replayed/.test(text))) return;
      out.bad.push("no label (" + kind + "): " + text.slice(0, 140));
    });
    return out;
  });
  const openAll = async (p) => { await p.evaluate(() => document.querySelectorAll("main details").forEach((d) => { d.open = true; })); await p.waitForTimeout(150); };
  const seen = {}, bad = [], words = [];
  const take = async (p, where) => {
    await openAll(p);
    const r = await read(p);
    Object.keys(r.seen).forEach((k) => { seen[k] = (seen[k] || 0) + r.seen[k]; });
    bad.push(...r.bad.map((x) => where + ": " + x)); words.push(...r.words.map((x) => where + ": " + x));
  };
  for (const set of ["morning", "bet"]) {
    const p = await open(set);
    for (const tab of ["#/", "#/games", "#/players", "#/teams"]) { await goRoute(p, tab); await take(p, set + " " + tab); }
    // Winners: the list, then every game opened in turn (one is open at a time).
    await goRoute(p, "#/picks"); await take(p, set + " winners");
    for (const id of await p.$$eval(".win", (n) => n.map((x) => x.dataset.pick))) { await p.click('[data-pick="' + id + '"] .win-row'); await take(p, set + " winners/" + id); }
    // Parlay: each payout, his own ticket, and with a boost on it and the verified answer.
    await goRoute(p, "#/parlay");
    for (const x of ["2", "3", "5"]) { await p.click('[data-pl-pays="' + x + '"]'); await take(p, set + " parlay/" + x); }
    await p.click('[data-pl="edit"]'); await take(p, set + " parlay/edit");
    await enterOffer(p, { boost: "50", stake: "25", min: "3", total: "+300", floor: "-250" }); await take(p, set + " parlay/boost");
    ok("evidence: on " + set + ", the boosted ticket and the verified answer were both on screen", (await p.$$(".pl-boost, .pick-boost, .pl-ticket [data-n=ev]")).length === 3);
    await goRoute(p, "#/record");
    await p.click('.bet-filter[data-bet-sport="all"]'); await p.waitForTimeout(80);
    await openAll(p);
    await p.waitForSelector(".roi-lab .which");
    const n = await p.$eval(".roi-lab .which", (x) => x.options.length);
    for (let i = 0; i < n; i++) { await p.selectOption(".roi-lab .which", { index: i }); await take(p, set + " record/" + i); }
    problems.push(...p.problems);
    await p.close();
  }
  ok("evidence: EVERY RESULT ON EVERY TAB SAYS WHAT KIND OF NUMBER IT IS, with every fold open", bad.length === 0, Array.from(new Set(bad)).slice(0, 6).join(" | "));
  ok("  a shopped price's worth was among them, on a row and as a price edge", seen.shop > 0 && seen.edge > 0, JSON.stringify(seen));
  ok("  and all five kinds were read, so the reading is not blind", ["verified", "hypothetical", "forecast", "market", "estimate"].every((k) => seen[k] > 0), JSON.stringify(seen));
  ok("  nothing is called proven, unproven, a money loss or ROI", words.length === 0, Array.from(new Set(words)).slice(0, 4).join(" | "));

  // ---- the only betting record there is
  const betting = async (edit) => {
    const p = await open("morning", edit);
    await goRoute(p, "#/record");
    const text = await p.$eval(".pick-record", (x) => x.textContent.replace(/\s+/g, " ").trim()).catch(() => "");
    problems.push(...p.problems); await p.close();
    return text;
  };
  let say = await betting();
  ok("no bet yet is said as that, with how many games were recorded, and no zero for a return",
     say === "Verified bets VerifiedNo bet yet in 38 games recorded since December 22, so there is no betting result to show. Any return elsewhere on this site is hypothetical.", say);
  say = await betting((i) => Object.assign(i.picks.betting_record, { games: 90, bets: 5, won: 2, lost: 1, pushed: 1, waiting: 1, units: 0.4, roi: 0.1 }));
  ok("  bets are counted out with their return, and too few to tell from luck",
     /Since December 22: 5 bets, 2 won, 1 lost, 1 pushed, 1 not finished\. One unit on each returned \+10\.0%\. Too few to tell from luck\.$/.test(say), say);
  say = await betting((i) => { i.picks.betting_record = { evidence: "verified", unread: "OSError: x" }; });
  ok("  a record that could not be read is not \"no bets\"", /VerifiedThe record could not be read in this update\.$/.test(say), say);
  say = await betting((i) => { delete i.picks.betting_record; });
  ok("  and a page from before it says nothing", say === "", say);

  // ---- a figure must never look better than it is
  const p = await open("morning", (i) => { i.bets.ticket_log.evidence = "certain"; delete i.bets.ticket_log_lean.evidence; });
  await goRoute(p, "#/record"); await openAll(p);
  const kinds = await p.$$eval(".bet-log", (n) => n.map((x) => x.dataset.evidence + ":" + x.querySelector(".ev").textContent));
  ok("a kind nobody defined, or none, is drawn as Hypothetical", kinds.length === 2 && kinds.every((k) => k === "hypothetical:Hypothetical"), kinds.join(" "));
  problems.push(...p.problems);
  await p.close();
  ok("evidence: no errors in any of it", problems.length === 0, problems.join(" | "));
}

// ------------------------------------------------------------- nfl starters
// THE RENDERED CARD, NOT THE FIELD. On 2026-12-22 the owner read "Starters: Josh
// Allen vs Drake Maye" above "NE QB Drake Maye: Out", on a branch whose 230 NFL
// checks all passed: they read `probables` and `caution_notes` one at a time and
// nobody read the card. Each card here is the live builder's own entity for a
// real game (make_fixture._nfl_cards), drawn by the page and read as text.
async function nflStarterChecks(browser, base) {
  const cards = JSON.parse(fs.readFileSync(path.join(WEB, "data.json"), "utf8")).verify_nfl_cards;
  if (!cards) { ok("nfl starters: the fixture carries the quarterback cards", !IS_SOURCE_TREE); return; }
  const p = await newPage(browser, { viewport: { width: 390, height: 900 } });
  const problems = collectProblems(p, base);
  let extra = null;
  await p.route("**/data.json*", async (route) => {
    const data = JSON.parse(fs.readFileSync(path.join(WEB, "data.json"), "utf8"));
    data.insights.games = Object.values(cards).concat(extra || []);
    data.insights.ui = Object.assign({}, data.insights.ui, { sport_labels: { nfl: "NFL" } });
    await route.fulfill({ contentType: "application/json", body: JSON.stringify(data) });
  });
  const load = async () => {
    await p.goto(base + "/index.html", { waitUntil: "domcontentloaded" });
    await p.waitForTimeout(400);
    await goRoute(p, "#/games");
    await p.click('#insightsRoot [data-sport="nfl"]');
    await p.waitForSelector("#insightsRoot .gr-row");
    await p.$$eval("#insightsRoot .gr-row", (rows) => rows.forEach((r) => r.click()));
    await p.waitForTimeout(200);
    return p.$$eval("#insightsRoot .insight-card", (n) => n.map((c) => {
      const t = (q) => { const x = c.querySelector(q); return x ? x.textContent.replace(/\s+/g, " ").trim() : ""; };
      return { teams: t(".gi-teams"), when: t(".gi-when"), line: t(".gi-probables"),
               warn: t(".gi-reliability"), bet: t(".no-bet"), angle: t(".best-angle"), model: t(".ba-model"),
               notes: [...c.querySelectorAll(".avail-note")].map((x) => x.textContent) };
    }));
  };
  const drawn = await load();
  const card = (name) => {
    const g = cards[name];
    // Four cards are one game with a different file missing: matched in order.
    const same = (d) => d.when === g.start && d.teams.startsWith(g.away.abbr);
    const twins = Object.keys(cards).filter((k) => same({ when: cards[k].start, teams: cards[k].away.abbr }));
    return drawn.filter(same)[twins.indexOf(name)] || { line: "NOT DRAWN", notes: [] };
  };
  const says = (name, line, why) => {
    const c = card(name);
    ok(name + ": " + line, c.line === line, c.line);
    if (why) ok("  and the note says why", why.every((w) => c.notes.some((n) => n.includes(w))), c.notes.join(" | "));
  };
  // The fixture holds the named club's own season only, so an opponent it had
  // not met before that week has no starts on file and reads "Starter TBD" too.
  ok("nfl starters: every card is drawn", drawn.length === Object.keys(cards).length, drawn.length);
  says("first missed game, home", "Projected starters: ARI Jacoby Brissett vs SEA Starter TBD",
       ["SEA QB Sam Darnold: Out", "official week 9 injury report"]);
  says("first missed game, away", "Projected starters: JAX Starter TBD vs HOU C.J. Stroud",
       ["JAX QB Trevor Lawrence: Out", "official week 15 injury report"]);
  // The card the owner read as "Josh Allen vs Drake Maye".
  says("second missed game", "Projected starters: BUF Josh Allen vs NE Tommy DeVito",
       ["NE QB Drake Maye: Out", "official week 13 injury report"]);
  says("fourth missed game", "Projected starters: NE Tommy DeVito vs KC Starter TBD",
       ["NE QB Drake Maye: Out", "NE QB Tommy DeVito: Questionable"]);
  says("carried forward", "Projected starters: NE Tommy DeVito vs NYJ Geno Smith",
       ["NE QB Drake Maye: Out in week 15, carried forward (no official week 16 status yet)"]);
  says("reserve list", "Projected starters: DAL Andy Dalton vs WAS Starter TBD",
       ["DAL QB Dak Prescott: on the reserve list (week 7 roster)"]);
  says("backup out too", "Starters: DAL Starter TBD vs PHI Starter TBD",
       ["DAL QB Dak Prescott: on the reserve list", "DAL QB Andy Dalton: Out"]);
  says("backup on reserve too", "Starters: DET Starter TBD vs NE Starter TBD",
       ["NE QB Mac Jones: Doubtful", "NE QB Brian Hoyer: on the reserve list"]);
  // nflverse's schedule says Lawrence started week 15. Ewers took every snap.
  says("schedule named a man who sat", "Projected starters: JAX Quinn Ewers vs DAL Starter TBD",
       ["JAX QB Trevor Lawrence: Out in week 15, carried forward (no official week 16 status yet)"]);
  says("back from injury", "Projected starters: CHI Justin Fields vs GB Aaron Rodgers");
  ok("nobody has started: no starters line at all", card("nobody has started").line === "",
     card("nobody has started").line);

  // A FILE IS MISSING AND THE SOURCES DISAGREE. The reviewer read "Projected
  // starters: JAX Trevor Lawrence" and Dallas 56%, with no warning at all.
  for (const [name, stats] of [["statistics delayed", "updated Dec 21, 5:02 AM ET"],
    ["statistics partial", "updated Dec 21, 5:02 AM ET"], ["statistics unavailable", "unavailable"]]) {
    says(name, "Starters: JAX Starter unverified vs DAL Starter TBD",
         ["the schedule says Trevor Lawrence started week 15", "he was Out on that week's injury report",
          "injury report updated Dec 21, 12:01 PM ET", "player statistics " + stats]);
    const c = card(name);
    ok("  the prediction is marked down in words, with the model's answer each way",
       c.warn === "Reduced reliability. JAX starting quarterback unverified. Model: DAL 67% if he is out, DAL 56% if he plays.", c.warn);
    ok("  the model line still reads Dallas 67%, not 56%", c.model.includes("DAL 67%"), c.model);
    ok("  and it says no bet, with no Best Angle", c.angle === "" &&
       c.bet === "UnavailableHeld back until the starting quarterback is knownJAX starting quarterback unverified", c.bet);
  }
  says("roster unavailable", "Starters: MIA Starter unverified vs BUF Starter TBD",
       ["Malik Willis missed the last game", "roster unavailable"]);
  ok("  no bet there either", card("roster unavailable").bet.startsWith("Unavailable"), card("roster unavailable").bet);
  // A FILE THAT ANSWERS WITH NOTHING. It used to read as "nobody is hurt": no
  // warning, and a prediction moved by up to twelve points.
  says("injury report 404", "Starters: JAX Starter unverified vs DAL Starter TBD",
       ["Trevor Lawrence missed the last game", "no current injury report", "injury report unavailable",
        "inactive in week 15, carried forward (no injury report to read)"]);
  ok("  still Dallas 67%, marked down, no bet", card("injury report 404").model.includes("DAL 67%")
     && card("injury report 404").warn.startsWith("Reduced reliability.") && card("injury report 404").bet.startsWith("Unavailable"),
     card("injury report 404").model + card("injury report 404").bet);
  says("injury report empty", "Starters: GB Starter TBD vs NE Starter unverified",
       ["to say whether Drake Maye is fit to play", "injury report empty"]);
  says("roster empty", "Projected starters: MIN Starter TBD vs NE Tommy DeVito",
       ["No roster could be read (empty): a quarterback moved to injured reserve this week would not show."]);
  ok("  the report in hand rules Maye out, so the game stays eligible", card("roster empty").warn === ""
     && !card("roster empty").bet.includes("Held back"), card("roster empty").bet);
  ok("team statistics empty: its own reason, and no bet",
     card("team statistics empty").warn === "Reduced reliability. Team statistics unavailable."
     && card("team statistics empty").bet === "UnavailableHeld back until the team statistics are backTeam statistics unavailable"
     && card("team statistics empty").angle === "", card("team statistics empty").warn + card("team statistics empty").bet);
  ok("cards with every file read carry no such warning",
     Object.keys(cards).filter((k) => card(k).warn !== "").length === 7, Object.keys(cards).filter((k) => card(k).warn !== "").join());

  // THE RULE ITSELF, over every card drawn above.
  const clash = drawn.filter((c) => c.notes.some((n) => {
    const m = /QB (.+?): (Out|Doubtful|on the reserve list)/.exec(n);
    return m && c.line.includes(m[1]);
  }));
  ok("NO CARD NAMES A STARTER IT ALSO RULES OUT", clash.length === 0, clash.map((c) => c.line).join(" | ") || "none");
  const wide = await p.$$eval("#insightsRoot .gi-probables", (n) => n.filter((x) => x.scrollWidth > x.clientWidth + 1).length);
  ok("  and no starters line overflows at 390px", wide === 0, wide);

  // No NFL feed confirms a starter, so these two states are the first card with
  // its statuses edited: what a source that does confirm would draw.
  const edit = (away, home) => Object.assign({}, cards["first missed game, home"], { caution_notes: null, probables: {
    away: { name: "Jacoby Brissett", status: away }, home: { name: "Sam Darnold", status: home } } });
  for (const [a, h, want] of [
    ["confirmed", "confirmed", "Confirmed starters: ARI Jacoby Brissett vs SEA Sam Darnold"],
    ["confirmed", "projected", "Starters: ARI Jacoby Brissett (confirmed) vs SEA Sam Darnold (projected)"],
    ["unknown", "unknown", "Starters: ARI Starter TBD vs SEA Starter TBD"]]) {
    extra = [edit(a, h)];
    const lines = (await load()).map((c) => c.line);
    ok("states " + a + " and " + h + " read: " + want, lines.includes(want), lines[lines.length - 1]);
  }
  ok("nfl starters: no console errors or 4xx", problems.length === 0, problems.join("; ") || "clean");
  await p.close();
}

// ----------------------------------------------------------------- freshness
// Every tab says when its data was built, and turns amber/red once that is an
// earlier Eastern day (freshness.js; owner, 2026-11-16: "I need a last update
// time stamp on all relevant pages so I know I'm playing with stale data").
// The fixture's generated_at is the moment it was built, so it reads fresh; a
// copy exactly two days older is served for the stale half (generated_at is the
// one field edited) -- two, the red threshold itself, so a looser threshold fails.
async function freshnessChecks(browser, base) {
  const stampOf = async (pg) => pg.$eval("#insightsStamp", (x) => ({ t: x.textContent, c: x.className, h: x.hidden }));
  const tabs = ["#/picks", "#/parlay", "#/record", "#/games", "#/players", "#/teams"];

  const p = await newPage(browser);
  const problems = collectProblems(p, base);
  await openHot(p, base);
  await p.waitForSelector("#statusText");
  const head = await p.$eval("#statusText", (x) => ({ t: x.textContent, c: x.className }));
  ok("fresh: Who's Hot says when, in Eastern time, and how long ago",
     /^Updated \d{1,2}:\d\d [AP]M( ET)? · (just now|\d+ min ago)$/.test(head.t) && head.c === "status-text", JSON.stringify(head));
  for (const t of tabs) {
    await goRoute(p, t);
    await p.waitForTimeout(150);
    const st = await stampOf(p);
    ok("fresh: " + t + " carries the same stamp under its title",
       // Compared without the age: the header was read first, and a minute
       // turning over between the two reads ("3 min ago", "4 min ago") failed
       // this check on 2026-12-06 with both stamps right.
       !st.h && st.t.replace(/just now|\d+ min ago/, "") === head.t.replace(/just now|\d+ min ago/, "") &&
       /^Updated /.test(st.t) && st.c === "data-stamp", JSON.stringify(st));
  }
  await goRoute(p, "#/components");
  await p.waitForTimeout(150);
  ok("  the mock-data gallery has none (its timestamp would describe nothing)", (await stampOf(p)).h === true);

  // THE RULE, on chosen instants (Eastern: EST from 11-01, EDT in July).
  const rule = await p.evaluate(() => {
    const at = (g, n) => { const s = SP.freshness.info(g, new Date(n)); return s.text + " [" + s.cls + "]"; };
    return [
      at("2026-11-16T14:05:00Z", "2026-11-16T15:09:00Z"),
      at("2026-11-16T04:59:00Z", "2026-11-16T05:01:00Z"),
      at("2026-11-14T16:23:00Z", "2026-11-14T16:30:00Z"),
      at("2026-11-13T21:35:00Z", "2026-11-14T16:22:00Z"),
      at("2026-11-13T21:35:00Z", "2026-11-16T15:09:00Z"),
      at("2026-11-14T16:23:00Z", "2026-11-16T15:09:00Z"),
      at("2026-07-01T16:00:00Z", "2026-07-01T17:00:00Z"),
      at("garbage", "2026-11-16T15:09:00Z"),
      at(null, "2026-11-16T15:09:00Z"),
    ];
  });
  const NB = " ";
  ok("rule: built 9:05 AM, read at 10:09 AM the same day -- plain, with both",
     rule[0] === "Updated 9:05" + NB + "AM" + NB + "ET · 1 hr ago []", rule[0]);
  ok("rule: built 11:59 PM, read two minutes later -- already yesterday's slate (amber)",
     rule[1] === "Not updated today · last" + NB + "Sun" + NB + "11:59" + NB + "PM" + NB + "ET [stale-1]", rule[1]);
  ok("rule: Saturday 11:23 AM, minutes old -- fresh", /^Updated 11:23/.test(rule[2]) && /\[\]$/.test(rule[2]), rule[2]);
  ok("rule: THE CASE THAT STARTED THIS -- Friday 4:35 PM read Saturday 11:22 AM, only 19 hours old, is flagged",
     rule[3] === "Not updated today · last" + NB + "Fri" + NB + "4:35" + NB + "PM" + NB + "ET [stale-1]", rule[3]);
  ok("rule: two Eastern days behind is red (Saturday read Monday), and so is three",
     /\[stale-old\]$/.test(rule[5]) && /\[stale-old\]$/.test(rule[4]), rule[5] + " | " + rule[4]);
  ok("rule: summer time is Eastern daylight time (16:00Z is noon)", /^Updated 12:00 PM ET/.test(rule[6]), rule[6]);
  ok("rule: an unreadable or missing stamp says so, amber, and invents no age",
     rule[7] === "Update time unknown [stale-1]" && rule[8] === rule[7], rule.slice(7).join(" | "));

  // LEFT OPEN: the stamp re-judges itself against the clock, no reload.
  await goRoute(p, "#/");
  await p.waitForSelector("#statusText");
  await p.evaluate(() => SP.freshness.tick(new Date(Date.now() + 3 * 864e5)));
  const later = await p.$eval("#statusText", (x) => ({ t: x.textContent, c: x.className }));
  ok("a page left open turns red by itself when the clock moves on (the 30-second timer's path)",
     /^Not updated today · last/.test(later.t) && /stale-old/.test(later.c), JSON.stringify(later));
  ok("freshness (fresh half): no console errors or 4xx", problems.length === 0, problems.join("; ") || "clean");
  await p.close();

  // STALE: the same site, data three days old.
  const q = await newPage(browser);
  const qProblems = collectProblems(q, base);
  await q.route("**/data.json*", async (route) => {
    const data = JSON.parse(fs.readFileSync(path.join(WEB, "data.json"), "utf8"));
    data.generated_at = new Date(Date.now() - 2 * 864e5).toISOString();
    await route.fulfill({ contentType: "application/json", body: JSON.stringify(data) });
  });
  await openHot(q, base);
  await q.waitForSelector("#statusText");
  const sh = await q.$eval("#statusText", (x) => ({ t: x.textContent, c: x.className }));
  const dot = await q.$eval("#liveDot", (x) => x.className);
  ok("stale: Who's Hot says it was not updated today, in red, dot included",
     /^Not updated today · last \w{3} \d{1,2}:\d\d [AP]M/.test(sh.t) && /stale-old/.test(sh.c) && /stale-old/.test(dot),
     JSON.stringify(sh) + " " + dot);
  const wraps = await q.$eval("#statusText", (x) => getComputedStyle(x).whiteSpace);
  ok("  and wraps rather than cutting the time off", wraps === "normal", wraps);
  await q.click('#app .player-row[data-rank="1"]');
  await q.waitForSelector(".identity-row");
  const ds = await q.$eval(".detail-stamp", (x) => ({ t: x.textContent, c: x.className })).catch(() => ({ t: "(none)", c: "" }));
  ok("stale: a player's page carries it too", ds.t === sh.t && /stale-old/.test(ds.c), JSON.stringify(ds));
  for (const t of tabs) {
    await goRoute(q, t);
    await q.waitForTimeout(150);
    const st = await stampOf(q);
    ok("stale: " + t + " says so in red", !st.h && st.t === sh.t && /stale-old/.test(st.c), JSON.stringify(st));
  }
  ok("freshness (stale half): no console errors or 4xx", qProblems.length === 0, qProblems.join("; ") || "clean");
  await q.close();
}

// -------------------------------------------------------------------- router
async function routerChecks(browser, base) {

  // Cold launch with no hash.
  let p = await newPage(browser);
  await p.goto(base + "/index.html", { waitUntil: "domcontentloaded" });
  await p.waitForTimeout(600);
  // IT OPENS ON PICKS (owner, 2026-12-24). Until then a launch with no address was "#/",
  // Who's Hot, whose address that still is.
  ok("no hash -> normalises to #/picks", (await p.evaluate(() => location.hash)) === "#/picks");
  ok("the Picks container is visible", await p.evaluate(() => !document.getElementById("insightsView").hidden));
  ok("Who's Hot's is hidden", await p.evaluate(() => document.getElementById("app").hidden));
  ok("scope class on, on its route",
     await p.evaluate(() => document.body.classList.contains("insights-scope")));
  await p.close();

  // Cold launch on a *valid* inner route must still normalise -- the unknown-hash
  // fallback would happily honour it, so this needs its own check.
  p = await newPage(browser);
  await p.goto(base + "/index.html#/games", { waitUntil: "domcontentloaded" });
  await p.waitForTimeout(600);
  ok("cold launch on a saved #/games -> #/picks", (await p.evaluate(() => location.hash)) === "#/picks",
     await p.evaluate(() => location.hash));
  ok("and Picks is what rendered", (await p.$$eval("#insightsRoot .picks", (e) => e.length)) === 1);
  await p.close();

  // The dev route is exempt: direct URL is its only access path.
  p = await newPage(browser);
  await p.goto(base + "/index.html#/components", { waitUntil: "domcontentloaded" });
  await p.waitForTimeout(700);
  ok("cold launch on #/components is honoured",
     (await p.evaluate(() => location.hash)) === "#/components");
  ok("components renders the gallery",
     (await p.$$eval("#insightsRoot .gallery-item", (e) => e.length)) > 0);
  ok("components is absent from the tab bar",
     (await p.$$eval('.tab[data-route="components"]', (e) => e.length)) === 0);
  await p.close();

  // Unknown hash.
  p = await newPage(browser);
  await p.goto(base + "/index.html#/nope", { waitUntil: "domcontentloaded" });
  await p.waitForTimeout(600);
  ok("unknown hash -> #/picks", (await p.evaluate(() => location.hash)) === "#/picks");
  await p.close();

  // Navigation, tab state, and the single-document guarantee.
  p = await newPage(browser);
  const problems = collectProblems(p, base);
  await p.goto(base + "/index.html", { waitUntil: "domcontentloaded" });
  await p.waitForTimeout(600);
  // Pin a value to the window: it survives any same-document navigation and is
  // wiped by a real page load. (framenavigated is no good here -- Playwright
  // fires it for hash changes too.)
  await p.evaluate(() => { window.__sessionMarker = "alive-" + Date.now(); });
  const marker = await p.evaluate(() => window.__sessionMarker);

  ok("tab bar has five tabs, Picks first and no Bets", (await p.$$eval(".tab", (e) => e.map((x) => x.getAttribute("href")).join())) === ROUTES.join());
  // The pages under Picks have an address each and no tab. All of them light Picks up.
  for (const [hash, title] of [["#/parlay", "Parlay"], ["#/record", "Track record"], ["#/bets", "Parlay"], ["#/offer", "Parlay"]]) {
    await goRoute(p, hash);
    const at = await p.evaluate(() => [location.hash, document.getElementById("insightsTitle").textContent, [].map.call(document.querySelectorAll('.tab[aria-current="page"]'), (t) => t.getAttribute("data-route")).join()].join(" "));
    ok("  " + hash + " is still an address, opens " + title + ", and lights Picks up", at === hash + " " + title + " picks", at);
  }
  await goRoute(p, "#/picks");

  for (const hash of ROUTES) {
    await p.click('.tab[href="' + hash + '"]');
    await p.waitForTimeout(450);
    const st = await p.evaluate(() => ({
      hash: location.hash,
      appHidden: document.getElementById("app").hidden,
      insHidden: document.getElementById("insightsView").hidden,
      scoped: document.body.classList.contains("insights-scope"),
      current: [].map.call(document.querySelectorAll('.tab[aria-current="page"]'),
                           (t) => t.getAttribute("data-route")),
      rendered: document.querySelectorAll("#insightsRoot > *, #app .wrap").length,
    }));
    const isApp = hash === "#/";
    ok("navigate " + hash, st.hash === hash, st.hash);
    ok("  containers toggle symmetrically", st.appHidden === !isApp && st.insHidden === isApp,
       "app hidden=" + st.appHidden + " insights hidden=" + st.insHidden);
    ok("  scope class matches section", st.scoped === !isApp);
    ok("  exactly one active tab", st.current.length === 1, st.current.join(",") || "none");
    ok("  content rendered", st.rendered > 0, String(st.rendered));
  }

  ok("one document survives every tab switch",
     (await p.evaluate(() => window.__sessionMarker)) === marker,
     "marker " + ((await p.evaluate(() => window.__sessionMarker)) === marker ? "intact" : "lost"));

  // Back / forward through the hash history.
  // The loop ends on #/teams; clicking #/ while already there adds no entry, so
  // the previous entry is #/players.
  await p.goBack(); await p.waitForTimeout(450);
  ok("back returns to the previous route", (await p.evaluate(() => location.hash)) === "#/players",
     await p.evaluate(() => location.hash));
  ok("  and back re-renders that section",
     (await p.$$eval("#insightsRoot > *", (e) => e.length)) > 0);
  await p.goForward(); await p.waitForTimeout(450);
  ok("forward returns again", (await p.evaluate(() => location.hash)) === "#/teams",
     await p.evaluate(() => location.hash));

  // Route changes must reset document scroll.
  await p.click('.tab[href="#/games"]'); await p.waitForTimeout(400);
  await p.evaluate(() => document.documentElement.style.minHeight = "3000px");
  await p.evaluate(() => window.scrollTo(0, 600)); await p.waitForTimeout(150);
  const scrolled = await p.evaluate(() => window.scrollY);
  await p.click('.tab[href="#/teams"]'); await p.waitForTimeout(450);
  ok("route change resets scroll", scrolled > 0 && (await p.evaluate(() => window.scrollY)) === 0,
     scrolled + " -> " + (await p.evaluate(() => window.scrollY)));

  ok("no console errors or 4xx across the session", problems.length === 0,
     problems.join("; ") || "clean");
  await p.close();
}


// ---------------------------------------------------------------- safe area
// viewport-fit=cover only makes env(safe-area-inset-*) resolve to non-zero
// values; it insets nothing by itself. This group emulates a notched device via
// CDP so env() resolves for real, then asserts both ends actually apply it --
// the top was missing at first and put the header under the Dynamic Island,
// with nothing to signal it on any non-notched device or in a browser tab.
const INSET_TOP = 59;      // iPhone 15 Pro Dynamic Island
const INSET_BOTTOM = 34;   // home indicator

async function safeAreaChecks(browser, base) {
  // iPhone 15 Pro logical viewport.
  const p = await newPage(browser, { viewport: { width: 393, height: 852 } });
  const cdp = await p.context().newCDPSession(p);
  await cdp.send("Emulation.setSafeAreaInsetsOverride", {
    insets: { top: INSET_TOP, left: 0, bottom: INSET_BOTTOM, right: 0 },
  });
  await p.goto(base + "/index.html", { waitUntil: "domcontentloaded" });
  await p.waitForTimeout(700);

  // Phase 3 made the tab bar a floating pill: inset 14px from the left, right
  // and bottom edges instead of running edge to edge. The safe-area inset moved
  // with it, OUT of the bar's padding-bottom and INTO its bottom offset -- a
  // pill has to move as a whole, where the old bar could pad its labels up and
  // leave its background sitting under the home indicator.
  //
  // So this measures the bar's BOX rather than its padding string. That is a
  // stronger assertion than the one it replaces: padding-bottom: 34px was only
  // ever a proxy for "the bar clears the indicator", and it stopped being a
  // valid proxy the moment the bar left the bottom edge.
  const BAR_H = 62;         // .tabbar height
  const BAR_GAP = 14;       // how far it floats above the bottom edge
  const geom = await p.evaluate(() => {
    const bar = document.querySelector(".tabbar");
    const r = bar.getBoundingClientRect();
    return {
      mainTop: getComputedStyle(document.querySelector(".shell-main")).paddingTop,
      mainBottom: getComputedStyle(document.querySelector(".shell-main")).paddingBottom,
      barH: Math.round(r.height),
      barLeft: Math.round(r.left),
      barGapBelow: Math.round(window.innerHeight - r.bottom),
      viewportW: window.innerWidth,
    };
  });
  ok("shell-main applies the top inset", geom.mainTop === INSET_TOP + "px", geom.mainTop);
  ok("shell-main clears the floating bar + bottom inset",
     geom.mainBottom === (90 + INSET_BOTTOM) + "px", geom.mainBottom);
  ok("tab bar is the floating pill height", geom.barH === BAR_H, geom.barH + "px");
  // The whole point of the offset change: the pill's own bottom edge -- not
  // just its labels -- has to sit above the home indicator.
  ok("tab bar floats clear of the home indicator",
     geom.barGapBelow === BAR_GAP + INSET_BOTTOM,
     "gap=" + geom.barGapBelow + " expected " + (BAR_GAP + INSET_BOTTOM));
  // Inset from the side edges too, on a viewport narrower than the 402px cap.
  ok("tab bar is inset from the side edges",
     geom.barLeft === BAR_GAP, "left=" + geom.barLeft + " expected " + BAR_GAP);

  // Geometry, not just declarations: nothing may render inside either strip.
  const tops = {};
  for (const hash of ROUTES) {
    await goRoute(p, hash);
    const g = await p.evaluate(() => {
      const visible = document.querySelector("#app:not([hidden]), #insightsView:not([hidden])");
      // On Picks that is its three names: the update time stands under them (2026-12-30).
      const first = visible && (visible.querySelector(".duo") || visible.querySelector(".wrap > *"));
      const tab = document.querySelector(".tab");
      return {
        firstTop: first ? Math.round(first.getBoundingClientRect().top) : null,
        tabBottom: Math.round(tab.getBoundingClientRect().bottom),
        viewportH: window.innerHeight,
      };
    });
    tops[hash] = g.firstTop;
    ok("top content clears the island on " + hash,
       g.firstTop !== null && g.firstTop >= INSET_TOP, "y=" + g.firstTop + " vs inset " + INSET_TOP);
    ok("  tab labels clear the home indicator",
       g.tabBottom <= g.viewportH - INSET_BOTTOM,
       "bottom=" + g.tabBottom + " vs limit " + (g.viewportH - INSET_BOTTOM));
  }

  // Every route must START AT THE SAME HEIGHT. Clearing the inset is necessary
  // but not sufficient: the insights routes once sat 22px lower than Who's Hot
  // because .insights-h1 kept a top margin meant to separate it from a back link
  // the shell had already removed. Each route passed its own check in isolation,
  // so only comparing them catches it -- switching tabs made the content jump.
  const uniq = [...new Set(Object.values(tops))];
  ok("all routes share the same top offset", uniq.length === 1,
     Object.entries(tops).map(([h, y]) => h + "=" + y).join("  "));

  // The scrim masks the strip so SCROLLED content is not visible behind the
  // status bar. Padding cannot do this -- it only sets where content starts.
  const scrim = await p.evaluate(() => {
    const el = document.querySelector(".status-scrim");
    if (!el) return null;
    const cs = getComputedStyle(el);
    return { height: cs.height, position: cs.position, zIndex: cs.zIndex,
             opaque: cs.backgroundColor !== "rgba(0, 0, 0, 0)" };
  });
  ok("status scrim exists", scrim !== null);
  if (scrim) {
    ok("  covers exactly the top inset", scrim.height === INSET_TOP + "px", scrim.height);
    ok("  is fixed and opaque", scrim.position === "fixed" && scrim.opaque,
       scrim.position + " opaque=" + scrim.opaque);
    // Z-order proof: with hit-testing temporarily enabled the scrim must be the
    // topmost element in the strip, which is what "masks" actually means.
    // pointer-events is none in production so the area stays tappable-through.
    await goRoute(p, "#/games");
    const top = await p.evaluate(() => {
      const el = document.querySelector(".status-scrim");
      el.style.pointerEvents = "auto";
      const hit = document.elementFromPoint(Math.round(window.innerWidth / 2), 30);
      el.style.pointerEvents = "";
      return hit ? hit.className : "(none)";
    });
    ok("  paints above scrolled content", String(top).includes("status-scrim"), String(top));
  }

  // A sticky element pins to the SCROLLPORT, so the container padding above
  // does not move it -- it needs the inset on its own `top`.
  await goRoute(p, "#/");
  await p.evaluate(() => { const r = document.querySelector(".player-row"); if (r) r.click(); });
  await p.waitForTimeout(400);
  await p.evaluate(() => window.scrollTo(0, 400));
  await p.waitForTimeout(300);
  const back = await p.evaluate(() => {
    const el = document.querySelector(".detail-back-row");
    if (!el) return null;
    return { cssTop: getComputedStyle(el).top,
             pinnedAt: Math.round(el.getBoundingClientRect().top) };
  });
  ok("sticky detail back row exists once scrolled", back !== null);
  if (back) {
    ok("  sticky offset is the inset, not 0", back.cssTop === INSET_TOP + "px", back.cssTop);
    ok("  pins clear of the island", back.pinnedAt >= INSET_TOP,
       "y=" + back.pinnedAt + " vs inset " + INSET_TOP);
  }
  await p.close();
}

// ---------------------------------------------------------------- standalone
async function standaloneChecks(browser, base) {
  const p = await newPage(browser);
  await p.goto(base + "/index.html", { waitUntil: "domcontentloaded" });
  const meta = await p.evaluate(() => ({
    capable: document.querySelectorAll('meta[name="apple-mobile-web-app-capable"]').length,
    capableValue: (document.querySelector('meta[name="apple-mobile-web-app-capable"]') || {}).content,
    statusBar: document.querySelectorAll('meta[name="apple-mobile-web-app-status-bar-style"]').length,
    title: document.querySelectorAll('meta[name="apple-mobile-web-app-title"]').length,
    themeColor: document.querySelectorAll('meta[name="theme-color"]').length,
    viewportFit: /viewport-fit=cover/.test(
      (document.querySelector('meta[name="viewport"]') || {}).content || ""),
  }));
  ok("exactly one apple-mobile-web-app-capable", meta.capable === 1, String(meta.capable));
  ok("and it is yes", meta.capableValue === "yes", String(meta.capableValue));
  ok("one status-bar-style", meta.statusBar === 1, String(meta.statusBar));
  ok("one app title", meta.title === 1, String(meta.title));
  ok("one theme-color", meta.themeColor === 1, String(meta.themeColor));
  ok("viewport-fit=cover for the safe-area insets", meta.viewportFit);

  // The tab bar must clear the iOS home indicator rather than sit under it.
  //
  // This asserts the RULE references env(safe-area-inset-bottom), not a
  // computed value: there is no inset emulation on this page, so every computed
  // number here is identical whether the env() is present or not, and a
  // computed-value check would pass on a bar that ignores the indicator
  // entirely. (The old check -- paddingBottom !== "" -- was true of any element
  // with any padding, so it never had teeth. safeAreaChecks measures the real
  // geometry with the inset emulated; this one guards the declaration.)
  const reservesInset = await p.evaluate(() => {
    for (const sheet of document.styleSheets) {
      let rules;
      try { rules = sheet.cssRules; } catch { continue; }  // cross-origin (fonts)
      for (const r of rules) {
        if (r.selectorText === ".tabbar") {
          return /env\(\s*safe-area-inset-bottom/.test(r.style.getPropertyValue("bottom"));
        }
      }
    }
    return false;
  });
  ok("tab bar offsets itself by the safe-area inset", reservesInset);
  await p.close();

  // Repo-wide, not just this document. The original bug was five pages each
  // having to declare standalone capability, where one missing tag dropped the
  // user out of the home-screen app into Safari. A single shell means a single
  // declaration -- and the way that regresses is someone adding another HTML
  // entry point, which only a filesystem check can see.
  const shipped = htmlFilesUnder(path.join(REPO, "web")).filter((f) => !EXCLUDED_HTML.has(path.basename(f)));
  const declaring = shipped.filter((f) =>
    /apple-mobile-web-app-capable/.test(fs.readFileSync(f, "utf8")));
  ok("exactly one shipped HTML entry point",
     shipped.length === 1, shipped.map((f) => path.relative(REPO, f)).join(", ") || "none");
  ok("exactly one apple-mobile-web-app-capable in the repo",
     declaring.length === 1, declaring.map((f) => path.relative(REPO, f)).join(", ") || "none");
}

// Neither of these is a shipped entry point: tokens.html is a Phase 1 review
// artefact absent from the workflow's copy list, and __leak.html is this
// suite's own scratch page. Excluded by name so they cannot quietly satisfy or
// break the count -- anything else appearing under web/ is a real new entry
// point and should fail until it is deliberately accounted for.
const EXCLUDED_HTML = new Set(["tokens.html", "__leak.html"]);
function htmlFilesUnder(dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const full = path.join(dir, e.name);
    if (e.isDirectory()) return htmlFilesUnder(full);
    return e.name.endsWith(".html") ? [full] : [];
  });
}

// --------------------------------------------------------------------- groups
// Every group, in run order, and the single source of their names -- the driver
// prints the heading from here rather than each group printing its own. That
// matters for the failure this table exists to survive: a group that throws
// before it can announce itself would otherwise be reported under the PREVIOUS
// group's name, which is exactly backwards when the point is to say which one
// broke.
//
// Groups are independent by construction -- each opens its own page(s) and
// asserts against a freshly loaded app -- so the driver is free to run the rest
// after one of them dies. Adding a group means adding a row here.
// ------------------------------------------------------------- game-only-league
// A league can be fully active and publish NO player leaderboards. cfb is
// exactly that by design -- games and teams, no player boards, because there
// are no player props to bet -- and it broke two things that both failed
// silently.
//
// The picker was built from data.json's `sports` block, which only holds
// leagues WITH leaderboards. So cfb's games and teams shipped in the payload,
// correctly scoped and ready to render, with no control anywhere in the app
// that could select them: the league was unreachable, and nothing threw. The
// keys now come from SP.sport.options, which unions that block with the
// leagues the pipeline named in insights.ui.sport_labels.
//
// The second one DID throw, and only on the tab that has nothing to show:
// picking such a league on Games or Teams and walking back to Who's Hot handed
// renderChipRow an undefined sport. That page is now a named empty state, and
// crucially it leaves the SELECTION alone -- snapping back to the first league
// would silently undo a switch made one tab over.
//
// The cfb rows spliced in here are REAL pipeline output (a captured 2025-11-15
// slate: four games, six team profiles), not hand-written -- the shape of a
// game with no leaderboard league behind it is the thing under test, so it has
// to be the shape the pipeline actually emits. The fixture's own rows are
// tagged mlb on the way past, because scoped() deliberately keeps an UNTAGGED
// row (a single-league payload has nothing to scope), and a two-league payload
// with half its rows untagged is not a payload the pipeline can produce.
async function gameOnlyLeagueChecks(browser, base) {
  const extra = JSON.parse(
    fs.readFileSync(path.join(__dirname, "game_only_league_fixture.json"), "utf8"));
  const p = await newPage(browser);
  const problems = collectProblems(p, base);

  await p.route("**/data.json*", async (route) => {
    const res = await route.fetch();
    const data = JSON.parse(await res.text());
    const home = Object.keys(data.sports || {})[0] || "mlb";
    const ins = data.insights || (data.insights = {});
    ["players", "games", "teams"].forEach((k) => {
      ins[k] = (ins[k] || []).map((r) => Object.assign({}, r, { sport: r.sport || home }));
    });
    ins.games = (ins.games || []).concat(extra.games);
    ins.teams = (ins.teams || []).concat(extra.teams);
    ins.ui = Object.assign({}, ins.ui, {
      sport_labels: Object.assign({}, (ins.ui || {}).sport_labels, extra.sport_labels),
    });
    await route.fulfill({ body: JSON.stringify(data), contentType: "application/json" });
  });

  await openHot(p, base);
  await p.waitForTimeout(450);
  await goRoute(p, "#/games");

  const offered = () => p.$$eval("#insightsRoot [data-sport]",
    (b) => b.map((x) => x.getAttribute("data-sport")).sort());
  ok("the picker offers the game-only league", (await offered()).includes("cfb"),
     (await offered()).join(","));

  // Default selection is unchanged by any of this: still data.json's first
  // league, which is the one WITH leaderboards.
  const beforeAbbrs = () => p.$$eval("#insightsRoot .gr-row .gr-teams .team-chip",
    (n) => n.map((x) => x.textContent.trim()));
  const cfbAbbrs = extra.games.map((g) => g.home.abbr);
  ok("it is not selected by default", !(await beforeAbbrs()).some((a) => cfbAbbrs.includes(a)));

  ok("all leagues are visible in one tap", await p.$$eval("#insightsRoot .sport-opt",
     buttons => buttons.every(b => b.offsetWidth > 0 && b.offsetHeight >= 38)));
  await p.click('#insightsRoot [data-sport="cfb"]');
  await p.waitForTimeout(450);

  const shown = await beforeAbbrs();
  ok("selecting it shows its games", shown.length > 0 && shown.some((a) => cfbAbbrs.includes(a)),
     shown.join(",") || "none");
  ok("  and NOTHING from the other league", shown.every((a) => cfbAbbrs.includes(a) ||
     extra.games.some((g) => g.away.abbr === a)), shown.join(","));

  // THE CARDS JUST GOT A DATE ON THEM. NFL, CFB and EPL kickoffs now read
  // "Sat Sep 12 - 7:45 PM ET" rather than "7:45 PM ET", because those tabs span
  // days and a bare time could not say which one. That is eleven more
  // characters on a row that already carries two team chips and a Pulse, at
  // 430px. Nothing throws if it overflows -- the row just goes ragged or the
  // page starts scrolling sideways -- so it is measured here rather than
  // eyeballed once.
  const when = await p.$$eval("#insightsRoot .gr-when", (n) => n.map((x) => x.textContent.trim()));
  ok("the dated kickoff reaches the card", when.some((w) => /[A-Z][a-z]{2} [A-Z][a-z]{2} \d/.test(w)),
     when.slice(0, 2).join(" | ") || "none");
  const overflow = await p.evaluate(() => ({
    scroll: document.documentElement.scrollWidth,
    client: document.documentElement.clientWidth,
  }));
  ok("  and the page still does not scroll sideways at 430px",
     overflow.scroll <= overflow.client,
     overflow.scroll + " vs " + overflow.client);
  const ragged = await p.$$eval("#insightsRoot .gr-row", (rows) =>
    rows.filter((r) => r.scrollWidth > r.clientWidth + 1).length);
  ok("  and no game row overflows its own box", ragged === 0, ragged + " ragged rows");


  await goRoute(p, "#/teams");
  const teamNames = await p.$$eval("#insightsRoot .ti-name", (n) => n.map((x) => x.textContent.trim()));
  const cfbTeams = extra.teams.map((t) => t.name);
  ok("the selection carries to Teams", teamNames.length > 0 && teamNames.every((n) => cfbTeams.includes(n)),
     teamNames.join(",") || "none");

  // A Pulse computed over a DIFFERENT window than the card implies carries a
  // `qualifier`, and it has to reach the screen: these cards say "Scorching"
  // about programs that have not played a snap this season. Two assertions,
  // because the failure modes are opposite -- the text missing entirely, or
  // the season folded into the band word, which would miss pulseBand()'s
  // lookup table and silently grey out every band colour.
  const quals = extra.teams.filter((t) => t.pulse && t.pulse.qualifier);
  if (quals.length) {
    const labels = await p.$$eval("#insightsRoot .pulse-label", (n) => n.map((x) => x.textContent.trim()));
    ok("  a stale Pulse says which season it is from",
       labels.some((l) => l.includes(quals[0].pulse.qualifier.toUpperCase())
                       || l.includes(quals[0].pulse.qualifier)), labels.slice(0, 2).join(" | "));
    const bands = await p.$$eval("#insightsRoot .pulse", (n) => n.map((x) => x.className));
    ok("  and still resolves its band colour (not the grey fallback)",
       bands.length > 0 && bands.every((c) => !/pulse-cool/.test(c)), bands.slice(0, 2).join(" | "));
  }

  // The tab with nothing to show. It must NAME the league, and must not have
  // quietly reset the selection to get there.
  await goRoute(p, "#/");
  const app = await p.$eval("#app", (n) => n.innerText);
  ok("Who's Hot names the league instead of throwing", /College Football/.test(app),
     app.slice(0, 120).replace(/\n/g, " "));
  ok("  and renders no leaderboard chips", (await p.$$eval("#app .chip", (n) => n.length)) === 0);
  ok("  the selection survived the visit",
     (await p.evaluate(() => window.SP.sport.get())) === "cfb");

  // ...and switching back from that empty page still works, which is the only
  // way out of it.
  await p.click('#app [data-sport]:not(.active)');
  await p.waitForTimeout(450);
  ok("switching back from it restores the boards",
     (await p.$$eval("#app .chip", (n) => n.length)) > 0);

  ok("no errors anywhere in that walk", problems.length === 0, problems.join(" | ") || "clean");
  await p.close();
}

// ------------------------------------------------------------- offer calculator
// offers.js, offer-math.js, offer-journal.js (2026-12-24), on the real Dec 23 board
// (offer_fixture.json). The dollar figures in the first block were worked out by the
// owner's independent reviewer before this code existed, from the same Pinnacle prices.
function offerPages(browser, base) {
  const fx = JSON.parse(fs.readFileSync(path.join(__dirname, "offer_fixture.json"), "utf8"));
  const fixture = JSON.parse(fs.readFileSync(path.join(WEB, "data.json"), "utf8"));
  const near = (a, b, by) => Math.abs(a - b) <= (by || 0.005);
  const later = (min) => new Date(new Date(fx.now).getTime() + min * 60e3);
  const problems = [], asked = [];
  const open = async (o) => {
    o = o || {};
    const p = await newPage(browser, Object.assign({ viewport: { width: 390, height: 844 }, timezoneId: "America/New_York", acceptDownloads: true }, o.page));
    p.problems = collectProblems(p, base);
    await p.clock.install({ time: o.at || new Date(fx.now) });
    if (o.store) await p.addInitScript((s) => { if (!sessionStorage.getItem("seeded")) { sessionStorage.setItem("seeded", "1"); Object.keys(s).forEach((k) => localStorage.setItem(k, s[k])); } }, o.store);
    if (o.init) await p.addInitScript(o.init);
    await p.route("**/data.json*", (route) => {
      const d = JSON.parse(JSON.stringify(fixture));
      d.generated_at = fx.now;
      d.insights.picks = { cards: [], allowance: 0.02 };
      Object.assign(d.insights.bets, { legs: JSON.parse(JSON.stringify(fx.legs)), straight: [], parlay: [], shop_reference: "Pinnacle", shop_captured_at: fx.now });
      if (o.edit) o.edit(d.insights);
      return route.fulfill({ json: d });
    });
    await p.goto(base + "/index.html", { waitUntil: "domcontentloaded" });
    await p.waitForTimeout(300);
    await goRoute(p, "#/offer");
    p.on("request", (r) => asked.push(r.method() + " " + r.url()));       // from here on the page should ask for nothing
    return p;
  };
  const say = (p, part) => p.$eval('[data-part="' + part + '"]', (x) => x.innerText.replace(/\s+/g, " ").trim());
  // Entering a boost puts the calculator away, because what he wants next is the ticket
  // (offers.js `offers:worked`). These groups are about the calculator, so it comes back.
  const enter = async (p, f) => { await enterOffer(p, f); await p.$$eval(".pl-panel", (d) => d.forEach((x) => { x.open = true; })); };
  const type = async (p, side, digits) => { await p.fill('.of-side[data-side="' + side + '"] input', digits); await p.waitForTimeout(300); };
  const book = (p) => p.evaluate(() => JSON.parse(localStorage.getItem("sp.offers.v1") || '{"entries":[]}'));
  const close = async (p) => { problems.push(...p.problems); await p.close(); };
  const settled = () => {
    const sent = asked.filter((x) => !/^GET /.test(x) || !(x.startsWith("GET " + base) || /fonts\./.test(x)) || /offer=|boost|stake/.test(x.replace(/offers?(-\w+)?\.js/g, "")));
    ok("PRIVATE: nothing typed here is sent anywhere", sent.length === 0, sent.slice(0, 3).join(" "));
    ok("no errors in any of it", problems.length === 0, problems.slice(0, 5).join(" | "));
  };
  return { fx, fixture, near, later, open, say, enter, type, book, close, settled };
}
async function offerChecks(browser, base) {
  const { fx, fixture, near, later, open, say, enter, type, book, close, settled } = offerPages(browser, base);

  // ---- the arithmetic
  let p = await open();
  const known = await p.evaluate((legs) => {
    const M = SP.offerMath, pick = (s) => legs.find((l) => l.side === s), t = (x) => M.terms(Object.assign({ boost: "50", stake: "25" }, x));
    const run = (sides, terms) => { const ls = sides.map(pick), paid = M.price(ls.reduce((d, l) => d * l.decimal, 1), terms); return Object.assign({}, paid, M.worth(paid, ls.map((l) => l.shop.fair), 0.02)); };
    return { two: run(["ORST", "UL"], t()), three: run(["ORST", "UL", "LIB"], t()), two25: run(["ORST", "UL"], t({ maxExtra: "25" })), three25: run(["ORST", "UL", "LIB"], t({ maxExtra: "25" })) };
  }, fx.legs);
  ok("KNOWN ANSWER, two legs at $25 and 50% on Pinnacle's chances: $5.92, and $3.74 with two points off each leg",
     near(known.two.ev, 5.92) && near(known.two.evOff, 3.74), known.two.ev.toFixed(3) + " / " + known.two.evOff.toFixed(3));
  ok("  three legs: $6.31, and $3.14", near(known.three.ev, 6.31) && near(known.three.evOff, 3.14), known.three.ev.toFixed(3) + " / " + known.three.evOff.toFixed(3));
  ok("  with the boost's extra capped at $25: three legs fall to $2.18, two stay at $5.92",
     near(known.three25.ev, 2.18) && near(known.two25.ev, 5.92) && known.three25.limit === "extra" && known.two25.limit === null, known.three25.ev.toFixed(3) + " / " + known.two25.ev.toFixed(3));
  ok("  the ticket's own value and the boost's add up to it, and so do its two winnings",
     Object.values(known).every((k) => near(k.under + k.added, k.ev, 1e-9) && near(k.base + k.extra, k.profit, 1e-9) && near(k.stake / k.payout, k.need, 1e-12) && k.under < 0));
  const caps = await p.evaluate(() => {
    const M = SP.offerMath, t = (x) => M.terms(Object.assign({ boost: "50", stake: "40" }, x)), at = (x, slip) => M.price(3, t(x), slip);
    return { plain: at({}), stake: at({ maxStake: "25" }), extra: at({ maxExtra: "$30" }), win: at({ maxWin: "100" }), costs: at({ maxWin: "60" }), both: at({ maxStake: "25", maxExtra: "20", maxWin: "60" }),
             slip: at({ maxExtra: "30" }, { payout: 145 }), roomy: at({ maxStake: "50", maxExtra: "500", maxWin: "500" }) };
  });
  const paid = (k) => [caps[k].stake, caps[k].base, caps[k].extra, caps[k].payout, caps[k].limit].join("/");
  ok("$40 at +200 and 50%: wins $80 and $40 more, $160 back", paid("plain") === "40/80/40/160/" && paid("roomy") === paid("plain"), paid("plain"));
  ok("  THREE LIMITS, THREE MEANINGS: $25 on the stake, $30 on what the boost adds, $100 on everything won",
     paid("stake") === "25/50/25/100/" && paid("extra") === "40/80/30/150/extra" && paid("win") === "40/80/20/140/win", ["stake", "extra", "win"].map(paid).join(" "));
  ok("  a total limit below what the ticket wins alone makes the offer cost money, and all three can bind at once", paid("costs") === "40/80/-20/100/win" && paid("both") === "25/50/10/85/win", paid("costs") + " " + paid("both"));
  ok("  the payout on the slip beats anything worked out", caps.slip.payout === 145 && caps.slip.extra === 25 && caps.slip.worked === 150, paid("slip"));
  const fair = await p.evaluate(() => { const f = SP.offerMath.fair; return [f(-118, -102), f(-118, null), f(null, -102), f(118, 102), f(-300, -300), f(-110, -110)]; });
  ok("a chance needs two opposing prices that could be one game's: one alone, a wrong sign and a silly pair give none",
     near(fair[0], 0.5173, 0.0005) && fair.slice(1, 5).every((x) => x === null) && fair[5] === 0.5, JSON.stringify(fair));
  const read = await p.evaluate(() => {
    const T = (x) => SP.offerMath.terms(Object.assign({ boost: "50", stake: "25" }, x)).errors.join("; ");
    return { none: SP.offerMath.terms({}).errors.join("; "), good: T({ floor: "−200", total: "+300", maxStake: "$1,000", boost: "33.5%" }), bad: T({ floor: "-50", total: "300/1", maxExtra: "lots", min: "2.5", expires: "soon" }), legs: T({ min: "3", max: "2" }), zero: T({ boost: "0", stake: "0" }) };
  });
  ok("a term that cannot be read is an error, never dropped", read.none === "Boost is missing; Your stake is missing" && read.good === "" && read.bad.split("; ").length === 5 && /fewer than/.test(read.legs) && read.zero.split("; ").length === 2, JSON.stringify(read));

  // ---- the search, against every ticket OF THE SIZES IT CHECKS: the fewest legs allowed, one
  // more and two more. The loop below stops where the search stops (`t.min + 2`), so this
  // says nothing about larger tickets; "A LARGER TICKET CAN BE WORTH MORE" does.
  const tried = await p.evaluate((legs) => {
    let x = 7; const rnd = () => (x = (x * 16807) % 2147483647) / 2147483647, bad = [], sizes = {}, M = SP.offerMath, pool = legs.filter((l) => l.shop).map((l) => ({ key: l.side, game: l.sport + l.id, side: l.side, sport: l.sport, dec: l.decimal, p: l.shop.fair }));
    const pickOf = (list) => list[Math.floor(rnd() * list.length)];
    for (let n = 0; n < 60; n++) {
      const some = pool.filter(() => rnd() < 0.6), t = M.terms({ boost: pickOf(["10", "25", "50", "100"]), stake: pickOf(["5", "25", "100"]), min: pickOf(["", "2", "3"]), max: pickOf(["3", "4"]), floor: pickOf(["", "-200", "-300"]), total: pickOf(["", "+150", "+300"]), maxStake: pickOf(["", "20"]), maxExtra: pickOf(["", "10", "25"]), maxWin: pickOf(["", "60"]) });
      let best = null, simpler = null, all = [];
      for (let m = 1; m < 1 << some.length; m++) {
        const ls = some.filter((l, i) => m >> i & 1);
        if (ls.length > 4 || ls.length < t.min || ls.length > t.max || ls.length > t.min + 2 || ls.some((l) => l.dec > 2) || new Set(ls.map((l) => l.game)).size < ls.length) continue;
        const dec = ls.reduce((d, l) => d * l.dec, 1), chance = ls.reduce((d, l) => d * l.p, 1);
        if (M.misfit(ls, dec, t).length) continue;
        const stake = Math.min(t.stake, t.maxStake || 1e9); let extra = stake * (dec - 1) * t.boost;
        extra = Math.min(extra, t.maxExtra || 1e9); const win = Math.min(stake * (dec - 1) + extra, t.maxWin || 1e9);
        all.push({ n: ls.length, ev: chance * (win + stake) - stake });
      }
      best = all.reduce((b, k) => (!b || k.ev > b.ev + 1e-9 ? k : b), null);
      simpler = best && all.filter((k) => k.n < best.n).reduce((b, k) => (!b || k.ev > b.ev ? k : b), null);
      const got = M.search(some, t), ev = (k) => k && k.ev - Math.min(t.stake, t.maxStake || 1e9), same = (a, b) => (!a && !b) || (a && b && Math.abs(ev(a) - b.ev) < 1e-7);
      sizes[best ? best.n : "none"] = 1;
      if (!same(got.best, best) || !same(got.simpler, simpler) || got.qualifying !== all.length) bad.push(n + ":" + ev(got.best) + "/" + (best && best.ev));
    }
    return { bad: bad, sizes: Object.keys(sizes).join() };
  }, fx.legs);
  ok("OF THE SIZES IT CHECKS THE SEARCH FINDS THE MOST DOLLARS, and the best with fewer legs: 60 mixed offers against every ticket up to two legs over the fewest", tried.bad.length === 0 && /1/.test(tried.sizes) && /2/.test(tried.sizes) && /3/.test(tried.sizes) && /none/.test(tried.sizes), tried.bad.slice(0, 3).join(" ") + " sizes " + tried.sizes);
  await close(p);
  // The reference search (bets.js, parlay_boost.suggest), on the reference board. With no
  // cap there must not be two answers.
  const twins = [];
  for (const promo of [{ boost: "50", legs: "3", total: "+300" }, { boost: "50", legs: "2", total: "+100", floor: "-200" }, { boost: "25", legs: "1", maxlegs: "1" }, { boost: "50", legs: "3", total: "+400", floor: "-250" }]) {
    p = await open({ edit: (i) => { i.bets.legs = fixture.insights.bets.legs; } });
    twins.push(await p.evaluate(([promo, board]) => {
      const bets = SP.bets.suggest(board.legs, Object.assign({ legs: "", maxlegs: "", total: "", floor: "" }, promo)).value;
      const t = SP.offerMath.terms({ boost: promo.boost, stake: "1", min: promo.legs, max: promo.maxlegs, total: promo.total, floor: promo.floor });
      const mine = SP.offerMath.search(board.legs.map((l) => ({ key: l.side, game: l.sport + l.id, side: l.side, sport: l.sport, dec: l.decimal, p: l.fair })), t).best;
      const names = (k) => k.legs.map((l) => l.side).sort().join("+");
      return names(bets) + (names(bets) === names(mine) && Math.abs(bets.ev - (mine.ev - 1)) < 1e-9 ? "" : " IS NOT " + names(mine));
    }, [promo, { legs: fixture.insights.bets.legs }]).catch((e) => "THREW " + e.message.split("\n")[0]));
    await close(p);
  }
  ok("with no stake limit or cap it names the ticket the reference search names, at the same value, on four offers", twins.length === 4 && twins.every((x) => !/NOT|THREW/.test(x)), twins.join(" | "));

  // ---- the page, minutes after the morning's prices
  p = await open();
  ok("the form starts blank and nothing is saved by looking at it", (await p.$$eval(".offer input:not([type=file])", (n) => n.every((x) => x.value === ""))) && !(await p.evaluate(() => localStorage.getItem("sp.offers.v1"))));
  await enter(p, { boost: "50" });
  ok("  an offer with no stake is sent back, and not saved", /Your stake is missing\./.test(await say(p, "terms")) && (await book(p)).entries.length === 0);
  await enter(p, { stake: "25", min: "2" });
  let t = await say(p, "results");
  ok("INDEPENDENT PRICES: it says whose chances they are, and what DraftKings' own would say", /Independent market estimate\. Pinnacle’s two prices/.test(t) && /DraftKings’ own prices would say 18\.5%/.test(t) && /Positive estimated value/.test(t), t.slice(0, 260));
  const need = ["Expected profit +$6.31 +25.2% of the stake", "With 2 points off each leg +$3.14", "Chance it wins 18.9% breaks even at 15.1%", "Odds +375 → +562", "If it wins +$140.45 $165.45 back with your stake: $93.64 from the ticket, $46.81 from the boost", "If it loses −$25.00 81.1% of the time", "Without the boost −$2.55", "The boost adds +$8.86", "Room for error 4.1 points"];
  ok("  and every figure asked for: chance, break-even, both odds, payout, loss, value with and without the boost", need.every((x) => t.includes(x)), need.filter((x) => !t.includes(x)).join(" | "));
  ok("  beside a simpler ticket: 34 cents less on average, 67 more with two points off each leg", /3 legs 2 legs Expected profit \+\$6\.31 \+\$5\.97 With 2 points off \+\$3\.14 \+\$3\.81/.test(t) && /The 3-leg ticket is worth \$0\.34 more on average and wins 12\.9 points less often\. With 2 points off each leg the simpler one is worth more, by \$0\.67\./.test(t), t.slice(t.indexOf("Against")).slice(0, 420));
  ok("  and how many games it could not judge", /From 12 of 19 games\. The rest have no current independent price\./.test(t), t.slice(0, 120));
  await p.click('[data-of="edit"]'); await enter(p, { maxExtra: "25" });
  t = await say(p, "results");
  ok("A $25 CAP CHANGES THE TICKET: two legs, $5.97, and the page corrects the offer instead of saving a second", /Highest estimated value among tickets checked Estimate ORST −118 52\.1% LIB −170 60\.9%/.test(t) && /Expected profit \+\$5\.97/.test(t) && !/Against a simpler/.test(t) && (await book(p)).entries.length === 1, t.slice(0, 200));
  ok("  the offer's earlier terms are kept with it", /Terms changed\. Before: 50% boost · 2\+ legs · Wed, Dec 23’s games · \$25\.00 stake/.test(JSON.stringify((await book(p)).entries[0].log)));
  await p.clock.setFixedTime(later(16)); await p.clock.runFor(31e3).catch(() => {}); await p.evaluate(() => document.dispatchEvent(new Event("visibilitychange"))); await p.waitForTimeout(80);
  t = await say(p, "results");
  ok("PRICES OVER 15 MINUTES OLD GIVE NO CHANCE: what it pays and needs, and not enough information for the rest",
     /Not enough information/.test(t) && /No chance and no value yet/.test(t) && /Needs to win \d+\.\d% to break even/.test(t) && /If it wins \+\$/.test(t) && !/Expected profit|Chance it wins|Room for error|of the time|Without the boost/.test(t), t.slice(0, 300));
  const had = (await book(p)).entries[0].suggestion;
  ok("  what it said while they were current stays in the journal", had.kind === "ticket" && had.source === "market" && near(had.best.ev, 5.97) && had.at < later(1).toISOString(), JSON.stringify(had).slice(0, 160));
  await close(p);

  // ---- an evening, with prices typed off the slip
  p = await open({ at: later(12 * 60 + 5) });                       // 5:09 PM Eastern
  await enter(p, { boost: "50", stake: "25", min: "2", floor: "200", total: "250" });
  t = await say(p, "results");
  ok("an evening visit names games to look up and gives no chance for them", /A ticket to look up/.test(t) && /Not enough information/.test(t) && (await book(p)).entries[0].suggestion.kind === "old", t.slice(0, 200));
  const list = await p.$$eval(".of-game", (n) => n.map((g) => [].map.call(g.querySelectorAll(".of-side"), (s) => [s.dataset.side, s.querySelector("input").placeholder, s.querySelector(".of-sign").textContent])));
  const offered = await p.$$eval(".offer [data-game]", (n) => n.map((x) => x.dataset.game));
  ok("  the game that began at 2 PM cannot be picked or added; the other 18 of the day can", offered.length === 18 && offered.indexOf("cfb:401874412") < 0 && list.length === 3, offered.length + " " + JSON.stringify(list));
  const [a, b] = list;
  await type(p, a[0][0], a[0][1]);
  const state = () => p.$$eval(".of-game-state", (n) => n.map((x) => x.textContent));
  ok("  one side typed is still no chance", /Type the other side too/.test((await state())[0]) && /Not enough information/.test(await say(p, "results")), (await state())[0]);
  await type(p, a[1][0], a[1][1]);
  const flip = async () => { for (const s of b) await p.click('.of-side[data-side="' + s[0] + '"] .of-sign'); await p.waitForTimeout(100); };
  await type(p, b[0][0], b[0][1]); await type(p, b[1][0], b[1][1]); await flip();
  const wrong = (await state())[1];
  ok("  signs that make two prices no game could have give no chance", /do not belong/.test(wrong) && /Not enough information/.test(await say(p, "results")), b.join(" ") + " " + wrong);
  await flip();
  t = await say(p, "results");
  ok("BOTH SIDES TYPED: a chance, called a DraftKings-only estimate no other book has checked", /DraftKings-only estimate\. DraftKings’ two prices with the margin taken out\. No other book has checked it\./.test(t) && /Expected profit \+\$/.test(t) && !/Independent market/.test(t), t.slice(0, 260));
  ok("  the number pad needs no minus key, and typing never took the field away", (await p.$eval(".of-side input", (x) => x.inputMode)) === "numeric" && (await p.$$eval(".of-side input", (n) => n.map((x) => x.value).join())) === a.concat(b).map((s) => s[1]).concat("", "").join(), await p.$$eval(".of-side input", (n) => n.map((x) => x.value).join()));
  // The slip's own figures.
  await p.click('[data-ticket="best"] [data-of="use"]'); await p.waitForTimeout(80);
  await p.click('[data-of="finish"]'); await p.waitForTimeout(80);
  const worked = await p.evaluate(() => { const e = JSON.parse(localStorage.getItem("sp.offers.v1")).entries[0].suggestion.best; return { payout: e.payout, dec: e.dec }; });
  const lower = Math.floor(worked.payout) - 12, odds = Math.round(100 * (worked.dec - 1));
  await p.fill("#of-slip-stake", "25"); await p.fill("#of-slip-odds", String(odds)); await p.fill("#of-slip-payout", String(lower)); await p.waitForTimeout(300);
  t = await say(p, "slip");
  ok("THE SLIP'S PAYOUT is used in place of ours, and a short one is pointed out", t.includes("$" + lower.toFixed(2) + " back with your stake") && /The slip pays \$1\d\.\d\d less than these terms work out to/.test(t), t.slice(150, 900));
  await p.fill("#of-slip-odds", "192"); await p.waitForTimeout(300);
  t = await say(p, "slip");
  ok("  a total that is not these legs', and too short for the offer, is said", /The slip’s total is \+192, and these legs make/.test(t) && /Does not fit the offer: pays under \+250 before the boost/.test(t), t.slice(0, 420));
  await p.fill("#of-slip-odds", String(odds)); await p.fill("#of-slip-payout", "24"); await p.waitForTimeout(300);
  ok("  a payout that leaves the stake out is refused", /The payout is not more than the stake/.test(await say(p, "slip")) && (await p.$eval('[data-of="used"]', (x) => x.disabled)));
  await p.fill("#of-slip-payout", String(lower)); await p.waitForTimeout(300);
  await p.click('[data-of="used"]'); await p.waitForTimeout(120);
  let e = (await book(p)).entries[0];
  ok("WHAT WAS BET IS KEPT APART from what was suggested", e.status === "used" && e.actual.payout === lower && e.actual.confirmed === true && near(e.suggestion.best.payout, worked.payout, 1e-9) && e.suggestion.best.payout !== e.actual.payout, JSON.stringify(e.actual).slice(0, 120));
  const page = await p.$eval(".offer", (x) => x.innerText);
  ok("  nothing on the page recommends or oversells", !/\b(NO )?BET\b|\bROI\b/.test(page) && !/worth using|worth it|\b(un)?proven\b|guarantee|\bedge|confidence/i.test(page) && /An estimate, never a recommendation\./.test(page) && /the Winners list, the only place a bet is recommended/.test(await say(p, "words").catch(() => p.$eval(".offer", (x) => x.textContent))), (page.match(/.{0,20}(\bBET\b|\bROI\b|worth using|worth it|proven|guarantee|\bedge|confidence).{0,20}/) || [""])[0]);
  // The same games are riding on that bet: say it the next time.
  await enter(p, { boost: "50", stake: "10" });
  ok("  the next offer warns about a side already riding", /You already have \w+ in this game on a bet that has not settled\. If it loses, both lose\./.test(await say(p, "results")), (await say(p, "results")).slice(0, 200));
  await close(p);

  // The trap: DraftKings' price has not moved since morning, so the morning's Pinnacle chance would seem to fit.
  p = await open({ at: later(12 * 60 + 5) });
  await enter(p, { boost: "50", stake: "25", max: "1" });
  if (!(await p.$('.of-side[data-side="ORST"]'))) { await p.click('[data-fold="more"] > summary'); await p.click('[data-of="game"][data-game="cfb:401915245"]'); }
  await p.click('.of-game[data-game="cfb:401915245"] .of-same'); await p.waitForTimeout(80);
  t = await say(p, "results");
  ok("THIS MORNING'S INDEPENDENT CHANCE IS NOT REVIVED by an unchanged price: still the same means DraftKings only", /DraftKings-only estimate/.test(t) && !/Independent market|Pinnacle/.test(t) && /Your prices, 5:09 PM ET/.test(await say(p, "games")) && (await book(p)).entries[0].latest.source === "dk", t.slice(0, 260));
  await close(p);
  // Two sides of one game, and a leg typed longer than +100: recorded if he bets them, never given a chance.
  p = await open();
  await enter(p, { boost: "50", stake: "25" });
  for (const s of ["ORST", "STAN"]) { if (!(await p.$('.of-side[data-side="' + s + '"]'))) await p.click('[data-of="game"][data-game="cfb:401915245"]').catch(() => {}); await p.click('.of-side[data-side="' + s + '"] .of-add'); }
  await p.waitForTimeout(80); t = await say(p, "slip");
  ok("TWO SIDES OF ONE GAME on the slip get no chance", /No chance: two of these are one game, and cannot both win\./.test(t) && /two sides of one game/.test(t) && !/Expected profit|Chance it wins/.test(t), t.slice(120, 420));
  await p.click('.of-side[data-side="STAN"] .of-add'); await p.click('.of-side[data-side="ORST"] .of-sign'); await p.click('.of-side[data-side="STAN"] .of-sign'); await p.click('.of-side[data-side="STAN"] .of-sign');
  await type(p, "ORST", "104"); await type(p, "STAN", "125"); t = await say(p, "slip");
  ok("  nor does a leg typed longer than +100", /No chance: ORST is longer than \+100, which this page does not judge\./.test(t) && !/Expected profit|Chance it wins/.test(t) && !/ORST/.test(await p.$eval('[data-ticket="best"]', (x) => x.innerText)), t.slice(120, 420));
  await p.click('.of-side[data-side="ORST"] .of-add'); await p.waitForTimeout(80);
  ok("  and off the slip it cannot be put back on", !(await p.isVisible('.of-side[data-side="ORST"] .of-add')) && (await p.isVisible('.of-side[data-side="STAN"] .of-add')));
  await close(p);
  // Once its first game has begun the page still works, and says the journal has stopped listening.
  p = await open();
  await enter(p, { boost: "50", stake: "25", min: "2" });
  const first = (await book(p)).entries[0].suggestion;
  await p.clock.setFixedTime(new Date("2026-12-23T19:05:00Z")); await p.evaluate(() => document.dispatchEvent(new Event("visibilitychange"))); await p.waitForTimeout(80);
  t = await say(p, "results");
  ok("AFTER A SUGGESTION'S FIRST GAME BEGINS a newer answer is shown as not saved, and the terms cannot be changed", first.best.legs.some((l) => l.side === "UL") && /has begun, so your journal has stopped\. This newer answer is not saved\./.test(t) && !/\bUL\b/.test(t) && !(await p.$('[data-of="edit"]')) && JSON.stringify((await book(p)).entries[0].suggestion) === JSON.stringify(first), t.slice(-240));
  await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(300); await goRoute(p, "#/offer");
  ok("  and a reload then does not enter it again", (await book(p)).entries.length === 1 && /50% boost/.test(await say(p, "terms")));
  await close(p);

  // ---- "NO TICKET FITS" ONLY WHERE EVERY TICKET WAS TRIED (2026-12-30). EDIT: one made-up
  // game over and over, so nothing depends on the fixture's own prices.
  const many = (n, home, away, lost) => ({ edit: (i) => {
    const pair = fx.legs.filter((l) => l.id === fx.legs[0].id && l.sport === fx.legs[0].sport);
    i.bets.legs = [].concat(...Array.from({ length: n }, (_, k) => pair.map((l, s) => Object.assign({}, l, { id: "m" + k, side: "ab"[s] + k, opponent: "ba"[s] + k, american: [home, away][s], decimal: 1 + (s ? away / 100 : 100 / -home), shop: null }))));
    if (lost) i.games_failed = lost;
  } });
  const told = async (o, f) => { const q = await open(o); await enter(q, Object.assign({ boost: "50", stake: "25" }, f)); const x = { text: await say(q, "results"), kept: (await book(q)).entries[0].suggestion }; await close(q); return x; };
  const [crowd, longer, truly, missing] = await Promise.all([told(many(47, -150, 135), { min: "5", max: "5" }), told(many(16, -2000, 1000), { min: "1", total: "+110" }),
    told(many(3, -150, 135), { min: "2", max: "3", total: "+900" }), told(many(3, -150, 135, ["nba", "nfl", "nhl", "cfb"]), { min: "5" })]);
  ok("TOO MANY TICKETS TO TRY IS NOT 'NO TICKET FITS', on the page and in the journal", /Not every ticket was tried\. Too many games to try every ticket/.test(crowd.text) && !/No ticket fits/.test(crowd.text) && crowd.kept.kind === "none", crowd.text);
  ok("  nor is stopping short of the legs the offer allows", /Not every ticket was tried\. No ticket of up to \d+ legs pays \+110 or more\. The offer allows more legs, and those were not checked/.test(longer.text), longer.text);
  ok("  nor is a league that did not load", /Not every ticket was tried\. .*did not load in this update, and the offer covers them/.test(missing.text), missing.text);
  // The owner's reviewer's two (2026-12-30): an offer for the NBA and another sport, and one of
  // 13 legs or more, which tried no size at all. `both` still names a ticket when one is here.
  const mixed = async (f) => { const q = await open(many(3, -150, 135)); await q.click('[data-of="day"][data-value="any"]').catch(() => {}); await q.click('[data-of="sport"][data-value="' + fx.legs[0].sport + '"]'); await q.click('[data-of="sport"][data-value="other"]');
    await enter(q, Object.assign({ boost: "50", stake: "25", min: "2", max: "5" }, f)); const x = { text: await say(q, "results"), kept: (await book(q)).entries[0].suggestion }; await q.evaluate(() => { document.querySelector(".of-journal").open = true; }); x.journal = await say(q, "journal"); await close(q); return x; };
  const [beside, both, thirteen, crowded] = await Promise.all([mixed({ total: "+800" }), mixed({}), told(many(13, -150, 135), { boost: "200", min: "13" }), told(many(24, -150, 135), { boost: "200", min: "13" })]);
  ok("  NOR IS A SPORT THIS PAGE DOES NOT HAVE, beside one it does, in the journal too", /Not every ticket was tried\. The offer also covers a sport this page has no prices for/.test(beside.text) && !/No ticket fits/.test(beside.text) && beside.kept.kind === "none" &&
     /1 open\. 1 counted as no ticket found\./.test(beside.journal) && !/no ticket that fit|fitted/.test(beside.journal), beside.text + " / " + beside.journal);
  ok("  and a ticket from the games that are here is still named", /Highest estimated value among tickets checked/.test(both.text) && both.kept.kind === "ticket", both.text.slice(0, 200));
  ok("  13 LEGS OR MORE IS LOOKED AT, one size and no more; with too many it says that", /Checked: tickets of 13 legs/.test(thirteen.text) && thirteen.kept.kind === "ticket" && thirteen.kept.best.legs.length === 13 &&
     /Not every ticket was tried\. Too many games to try every ticket/.test(crowded.text) && !/No ticket fits/.test(crowded.text), [thirteen.text.slice(0, 160), crowded.text.slice(0, 200)].join(" / "));
  ok("  and where every one was, it still says so", /No ticket fits this offer\. No combination of these games pays \+900 or more with no leg longer than \+100\./.test(truly.text), truly.text);

  // ---- offers that fit nothing, or are over
  p = await open();
  await enter(p, { boost: "50", stake: "25", min: "2", floor: "110", total: "900" });
  t = await say(p, "results");
  ok("AN OFFER NOTHING FITS is saved as that", /No ticket fits this offer\./.test(t) && (await book(p)).entries[0].suggestion.kind === "none", t);
  await p.click('[data-of="new"]'); await p.click('[data-of="sport"][data-value="other"]'); await enter(p, { floor: "", total: "" });
  ok("  and one for a sport this page has no prices for, as that", /Not covered/.test(await say(p, "results")) && (await book(p)).entries[1].suggestion.kind === "uncovered", await say(p, "results"));
  await p.fill("#of-slip-odds", "400"); await p.waitForTimeout(300);
  t = await say(p, "slip");
  ok("  its payout and break-even can still be worked out, with no chance made up", !/Does not fit/.test(t) && /Needs to win 14\.3% to break even/.test(t) && /\+\$150\.00/.test(t) && !/Expected profit|Chance it wins/.test(t), t.slice(120, 520));
  await p.click('[data-of="new"]'); await enter(p, { expires: "2026-12-23T04:00" });
  ok("  an offer that had already ended is not worked out", /already ended/.test(await say(p, "terms")) && (await book(p)).entries.length === 2);
  await p.click('[data-of="sport"][data-value="any"]'); await enter(p, { expires: "2026-12-23T06:00", floor: "", total: "" });
  await p.clock.setFixedTime(later(60)); await p.evaluate(() => document.dispatchEvent(new Event("visibilitychange"))); await p.waitForTimeout(80);
  ok("  one that runs out on an open page stops there and reads as expired", (await say(p, "results")) === "" && /That offer has ended/.test(await say(p, "said")) && /1 expired/.test(await say(p, "journal").then(async () => { await p.evaluate(() => { document.querySelector(".of-journal").open = true; }); await p.waitForTimeout(80); return say(p, "journal"); })));
  await close(p);

  // ---- eligibility on the page
  p = await open();
  await p.click('[data-of="sport"][data-value="nba"]'); await enter(p, { boost: "50", stake: "25", min: "2", max: "2", floor: "160", total: "" });
  const legsNow = await p.$$eval('[data-ticket="best"] .of-legs li', (n) => n.map((x) => x.textContent.trim()));
  ok("sports, leg counts and the shortest leg are kept to, and no leg is longer than +100", legsNow.length === 2 && legsNow.every((x) => { const m = /([A-Z]+) ([−+])(\d+)/.exec(x), l = m && fx.legs.find((y) => y.side === m[1] && y.sport === "nba"); return l && l.american <= 100 && l.american >= -160; }), legsNow.join(" "));
  await close(p);

  // ---- Picks' answer is Picks' own
  const sets = fixture.verify_picks;
  if (sets && sets.bet) {
    p = await open({ at: new Date(new Date(sets.bet.now).getTime() + 60e3), edit: (i) => { i.picks = JSON.parse(JSON.stringify(sets.bet.picks)); i.bets = Object.assign({}, i.bets, { legs: sets.bet.legs }); } });
    await enter(p, { boost: "50", stake: "25" });
    const tags = await p.$$eval('[data-ticket="best"] .picks-says', (n) => n.map((x) => x.textContent));
    const own = await p.$$eval('[data-ticket="best"] .picks-says', (n) => n.map((x) => ({ "BET": "BET", "NO BET": "No bet" })[x.dataset.status] || "a reason"));
    ok("each leg carries the Picks tab's own answer, and the ticket none", tags.length > 0 && tags.every((x, i) => x === "Picks: " + own[i]) && !(await p.$(".offer .pick-pill")), tags.join(" "));
    await close(p);
  }

  // ---- a phone
  for (const width of [320, 390]) {
    p = await open({ page: { viewport: { width: width, height: 700 } } });
    await enter(p, { boost: "50", stake: "25", min: "2" });
    await p.click('[data-ticket="best"] [data-of="use"]'); await p.waitForTimeout(80);
    const fit = await p.evaluate(() => {
      document.querySelectorAll(".offer details").forEach((d) => { d.open = true; });
      const box = (x) => x.getBoundingClientRect(), shown = (x) => x.getClientRects().length;
      return { wide: document.documentElement.scrollWidth - innerWidth, out: [].filter.call(document.querySelectorAll(".offer *"), (x) => shown(x) && box(x).right > innerWidth + 1).map((x) => x.className || x.tagName).slice(0, 3),
               small: [].filter.call(document.querySelectorAll(".offer button,.offer input"), (x) => shown(x) && box(x).height < 40).map((x) => x.dataset.of || x.id).slice(0, 3), zoom: [].filter.call(document.querySelectorAll(".offer input"), (x) => shown(x) && parseFloat(getComputedStyle(x).fontSize) < 16).length };
    });
    ok("at " + width + "px nothing runs off the side, every tap target is 40px and no field makes iOS zoom", fit.wide <= 0 && !fit.out.length && !fit.small.length && !fit.zoom, JSON.stringify(fit));
    await close(p);
  }
  p = await open(); await goRoute(p, "#/bets");
  await p.$eval(".pl-panel", (x) => { x.open = false; }); await goRoute(p, "#/offer");
  ok("it is part of Parlay, and its old address opens it there", (await p.$eval(".pl-panel", (x) => x.open)) && (await p.$eval('.tab[aria-current="page"]', (x) => x.dataset.route)) === "picks");
  await close(p);
  settled();
}
async function offerJournalChecks(browser, base) {
  const { fx, near, later, open, say, enter, book, close, settled } = offerPages(browser, base);
  // ---- the rules, with the clock moved by hand. Every leg starts by 2026-12-24T00:30Z
  let p = await open();
  const rules = await p.evaluate((legs) => {
    const J = SP.offerJournal, out = {}, now = Date.parse("2026-12-23T10:04:00Z"), min = 6e4;
    const leg = (s) => { const l = legs.find((x) => x.side === s); return { key: l.sport + ":" + l.id + ":" + s, game: l.sport + ":" + l.id, sport: l.sport, side: s, opponent: l.opponent, at_home: l.at_home, start: l.start_utc, american: l.american, other: 100, p: 0.5 }; };
    const tick = (sides, payout) => ({ legs: sides.map(leg), dec: 3, stake: 25, base: 50, extra: payout - 75, payout: payout || 100, p: 0.3, ev: 5, under: -2, added: 7, evOff: 3, room: 0.05, reading: "positive" });
    const T = { boost: 0.5, stake: 25, min: 1, sports: [], expires: now + 22 * 3600e3 }, said = (sides) => ({ kind: "ticket", source: "dk", allowance: 0.02, best: tick(sides, 100), simpler: null });
    const a = J.add(T, now);
    out.first = J.freeze(a, said(["UL", "ORST"]), now); out.better = J.freeze(a, said(["UL", "LIB"]), now + min); out.old = J.freeze(a, { kind: "old", why: null }, now + 2 * min);
    const kick = Date.parse(leg("UL").start);
    out.late = J.freeze(a, said(["LIB", "ORST"]), kick + min);                        // UL has begun: nothing may change now
    out.kept = J.get(a).suggestion.best.legs.map((l) => l.side).join("+"); out.lock = J.get(a).suggestion.lock; out.latest = J.get(a).latest && J.get(a).latest.best.legs.map((l) => l.side).join("+");
    out.terms = J.correct(a, Object.assign({}, T, { stake: 50 }), kick + min, "");
    out.early = J.mark(a, leg("ORST").key, "won", kick + min);                        // ORST has not begun
    out.mark = J.mark(a, leg("UL").key, "won", kick + min);
    out.half = J.outcome(J.get(a), J.get(a).suggestion.best);
    const end = kick + 12 * 3600e3;
    J.mark(a, leg("ORST").key, "void", end); out.reduced = J.outcome(J.get(a), J.get(a).suggestion.best);
    J.mark(a, leg("UL").key, "lost", end); out.lostVoid = J.outcome(J.get(a), J.get(a).suggestion.best);
    J.mark(a, leg("ORST").key, "won", end); out.lostWon = J.outcome(J.get(a), J.get(a).suggestion.best); J.mark(a, leg("UL").key, "won", end); out.won = J.outcome(J.get(a), J.get(a).suggestion.best);
    out.noBet = J.bet(J.get(a)); out.beforeUse = J.summary(end);
    // Used at other odds and a smaller payout, and paid.
    out.used = J.decide(a, "used", { legs: [Object.assign(leg("ORST"), { american: 180 })], dec: 2.8, stake: 20, payout: 70, confirmed: true }, now + 3 * min);
    out.settled = J.settle(a, "won", null, end); out.bet = J.bet(J.get(a)); out.undo = J.decide(a, "declined", null, end);
    // The same ticket under a second offer, one that shares a game with it, and one that does not.
    const more = (sides) => { const id = J.add(T, now + 5 * min); J.freeze(id, said(sides), now + 5 * min); sides.forEach((s) => J.mark(id, leg(s).key, s === "HOU" ? "lost" : "won", end)); return id; };
    const b = more(["ORST", "UL"]), c = more(["UL", "ORL"]), d = more(["HOU", "PHX"]);
    J.decide(b, "declined", null, now + 6 * min); J.decide(d, "expired", null, now + 6 * min);
    const e = J.add(T, now + 7 * min); J.freeze(e, { kind: "none", why: "x" }, now + 7 * min);
    J.decide(e, "used", { legs: [], dec: 5, stake: 10, payout: 70, confirmed: true }, now + 8 * min); J.settle(e, "other", 4.5, end);
    out.sum = J.summary(end); out.passed = J.summary(now + 24 * 3600e3).count;
    out.odd = J.bet(J.get(e));
    return out;
  }, fx.legs);
  ok("THE FIRST TICKET NAMED IS THE ONE KEPT, a later one beside it, and neither changes once a game begins", rules.first && rules.better && !rules.late && rules.kept === "UL+ORST" && rules.latest === "UL+LIB" && rules.lock === "2026-12-23T19:00:00.000Z" && !rules.terms, JSON.stringify([rules.first, rules.better, rules.late, rules.kept, rules.lock, rules.terms]));
  ok("  prices running out later does not undo it", !rules.old);
  ok("  a leg can be marked only once its game has begun; a game called off is counted nowhere, beside a winner or a loser", !rules.early && rules.mark && rules.half === null && rules.reduced === "reduced" && rules.lostVoid === "reduced" && rules.lostWon === "lost" && rules.won === "won", JSON.stringify([rules.early, rules.half, rules.reduced, rules.lostVoid, rules.lostWon, rules.won]));
  ok("  settling the suggestion settles no bet", rules.noBet === null && rules.beforeUse.bets.n === 0 && rules.beforeUse.paper.n === 1);
  ok("A WIN IS SPLIT: $20 at 2.80 that paid $70 is $36 from the ticket and $14 from the boost", rules.used && near(rules.bet.profit, 50, 1e-9) && near(rules.bet.own, 36, 1e-9) && near(rules.bet.promo, 14, 1e-9) && !rules.undo, JSON.stringify(rules.bet));
  ok("  another amount is counted in the total and not split", rules.odd.profit === -5.5 && rules.odd.promo === null && rules.sum.bets.n === 2 && near(rules.sum.bets.profit, 44.5, 1e-9) && rules.sum.bets.unsplit === 1 && near(rules.sum.bets.promo, 14, 1e-9));
  ok("THE SAME TICKET IS COUNTED ONCE, and tickets sharing a game are one set: 3 tickets, 2 sets, 1 repeat", rules.sum.paper.n === 3 && rules.sum.paperSets === 2 && rules.sum.repeats === 1 && near(rules.sum.paper.profit, 125, 1e-9), JSON.stringify(rules.sum));
  ok("  used, declined, expired and nothing-that-fits are each counted, and an open offer expires by the clock", JSON.stringify(rules.sum.count) === '{"open":1,"used":2,"declined":1,"expired":1}' && rules.sum.none === 1 && rules.passed.expired === 2 && rules.passed.open === 0, JSON.stringify([rules.sum.count, rules.passed]));

  // ---- out and back in
  await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(300); await goRoute(p, "#/offer");
  await p.evaluate(() => { document.querySelector(".of-journal").open = true; }); await p.waitForTimeout(80);
  let j = await say(p, "journal");
  ok("the journal says these are the offers entered, not all that were received", /5 offers you entered: 2 used, 1 declined, 1 expired, 1 open\. 1 counted as no ticket found\. Offers you got and did not enter are not in any number here\./.test(j), j.slice(0, 500));
  ok("  in dollars and per $1, the bets and the hypothetical apart, each labelled", /Your bets 2 settled, \$30\.00 staked, \+\$44\.50, \+\$1\.48 per \$1\. From the tickets \+\$36\.00, from the boosts \+\$14\.00\. 1 could not be split\./.test(j) && /Hypothetical First finished comparison of each offer: 3 settled, \$75\.00 staked, \+\$125\.00, \+\$1\.67 per \$1\./.test(j) && /They rest on 2 separate sets of games/.test(j) && /1 repeat of a ticket already counted left out/.test(j), j.slice(250, 1100));
  const loose = await p.evaluate(() => { document.querySelectorAll(".offer details").forEach((d) => { d.open = true; }); return [].filter.call(document.querySelectorAll(".offer p,.offer dd,.offer td,.offer strong,.offer .of-sum > div"), (x) => /[+−]\$\d|per \$1/.test(x.textContent) && !x.closest("[data-evidence]") && !x.closest(".bet-help-list")).map((x) => x.textContent.slice(0, 80)); });
  ok("  no dollar result anywhere on the page is without a kind", loose.length === 0, loose.join(" | "));
  const [file] = await Promise.all([p.waitForEvent("download"), p.click('[data-of="export"]')]);
  const saved = fs.readFileSync(await file.path(), "utf8"), before = await book(p);
  ok("EXPORT is one file with everything in it", /^sports-pulse-offers-2026-12-2\d\.json$/.test(file.suggestedFilename()) && JSON.parse(saved).entries.length === 5 && /Last export/.test(await say(p, "journal")), file.suggestedFilename());
  const restore = async (body) => { await p.setInputFiles("[data-of-file]", { name: "x.json", mimeType: "application/json", buffer: Buffer.from(body) }); await p.waitForTimeout(150); return (await say(p, "journal")).match(/Restored:[^.]*\.( \d+ could not be read\.)?|That file[^.]*\./)[0]; };
  await p.evaluate(() => localStorage.removeItem("sp.offers.v1"));
  let r = await restore(saved);
  ok("RESTORE brings every offer back exactly", r === "Restored: 5 added, 0 updated, 0 already here." && JSON.stringify((await book(p)).entries) === JSON.stringify(before.entries), r);
  r = await restore(saved);
  ok("  twice changes nothing", r === "Restored: 0 added, 0 updated, 5 already here." && JSON.stringify((await book(p)).entries) === JSON.stringify(before.entries), r);
  const stale = JSON.parse(saved); stale.entries[0].updated_at = "2026-12-23T10:04:30Z"; stale.entries[0].status = "declined"; stale.entries[0].actual = null; stale.entries.pop();
  r = await restore(JSON.stringify(stale));
  ok("  an older copy never overwrites a newer one, nor removes what it lacks", r === "Restored: 0 added, 0 updated, 4 already here." && JSON.stringify((await book(p)).entries) === JSON.stringify(before.entries), r);
  for (const junk of ["not json", "[]", '{"format":"something else","entries":[]}', '{"format":"sports-pulse-offers","version":9,"entries":[]}']) r = await restore(junk);
  ok("  a file that is not one of these changes nothing", /another version/.test(r) && JSON.stringify((await book(p)).entries) === JSON.stringify(before.entries), r);
  const forged = JSON.parse(saved), f0 = forged.entries[0], evil = '<img src=x onerror="window.__hit=1">';
  forged.entries = [Object.assign(JSON.parse(JSON.stringify(f0)), { id: "forged-1", suggestion: Object.assign({}, f0.suggestion, { at: "2026-12-24T05:00:00Z" }) }), Object.assign(JSON.parse(JSON.stringify(f0)), { id: "forged-2" }), { id: "nonsense" }];
  forged.entries[1].suggestion.best.legs[0].side = evil.slice(0, 11); forged.entries[1].suggestion.why = evil; forged.entries[1].terms.sports = [evil.slice(0, 11)];
  r = await restore(JSON.stringify(forged));
  const back = (await book(p)).entries;
  ok("  A SUGGESTION DATED AFTER ITS GAMES BEGAN IS NOT LET IN by a file, nor anything that is not an offer", r === "Restored: 2 added, 0 updated, 0 already here. 1 could not be read." && back.find((x) => x.id === "forged-1").suggestion === null && back.find((x) => x.id === "forged-2").suggestion !== null, r);
  for (const id of ["forged-2", "forged-1"]) { await p.click('[data-entry="' + id + '"] > summary'); await p.waitForTimeout(80); }
  ok("  and markup in one is printed, not run", !(await p.evaluate(() => window.__hit)) && !(await p.$(".offer .of-entry img[src=x]")));
  const bin = p.locator('[data-entry="forged-1"] [data-of="remove"]');
  await bin.click(); await p.waitForTimeout(60); await bin.click(); await p.waitForTimeout(80);
  ok("  removing one takes two taps and is counted", (await book(p)).entries.length === 6 && /1 removed\./.test(await say(p, "journal")));
  await close(p);

  // ---- a bet written down afterwards
  p = await open();
  await enter(p, { boost: "50", stake: "25", min: "2", expires: "2026-12-23T08:00" });
  await p.clock.setFixedTime(later(20 * 60)); await p.evaluate(() => { document.dispatchEvent(new Event("visibilitychange")); document.querySelector(".of-journal").open = true; }); await p.waitForTimeout(80);
  await p.click(".of-entry > summary"); await p.waitForTimeout(80); await p.click('[data-of="late"]'); await p.waitForTimeout(80);
  await p.fill("[data-late-odds]", "191"); await p.fill("[data-late-payout]", "20"); await p.fill("[data-late-stake]", "20"); await p.click('[data-of="wrote"]'); await p.waitForTimeout(80);
  ok("A BET LOGGED AFTER THE OFFER ENDED: a payout without the stake is refused, and nothing typed is lost", /All three are needed/.test(await say(p, "journal")) && (await p.$eval("[data-late-odds]", (x) => x.value)) === "191" && (await book(p)).entries[0].status === "open");
  await p.fill("[data-late-payout]", "77.30"); await p.click('[data-of="wrote"]'); await p.waitForTimeout(80);
  let wrote = (await book(p)).entries[0];
  ok("  it is recorded as used, not left as expired, with no legs filled in from the suggestion", wrote.status === "used" && wrote.actual.payout === 77.3 && wrote.actual.stake === 20 && wrote.actual.legs.length === 0 && wrote.suggestion.best.legs.length === 3 && /1 used, 0 declined, 0 expired/.test(await say(p, "journal")), JSON.stringify(wrote.actual));
  await p.click('[data-of="settle"][data-result="won"]'); await p.waitForTimeout(80);
  ok("  and settles in dollars by its own numbers", /\+\$57\.30 \(\+\$38\.20 from the ticket, \+\$19\.10 from the boost\)/.test(await say(p, "journal")), (await say(p, "journal")).slice(-300));
  // The iPhone's share sheet, closed and then used.
  await p.evaluate(() => { window.__share = false; navigator.canShare = () => true; navigator.share = () => (window.__share ? Promise.resolve() : Promise.reject(new Error("closed"))); });
  await p.click('[data-of="export"]'); await p.waitForTimeout(80);
  const closed = await say(p, "journal"); await p.evaluate(() => { window.__share = true; }); await p.click('[data-of="export"]'); await p.waitForTimeout(80);
  ok("  a share sheet closed without saving is not an export", /Never exported/.test(closed) && /Not exported: the share sheet was closed/.test(closed) && /Last export/.test(await say(p, "journal")), closed.slice(0, 300));
  await close(p);

  // ---- a phone that forgets, refuses or was interrupted
  p = await open();
  await enter(p, { boost: "50", stake: "25", min: "2" });
  await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(300); await goRoute(p, "#/offer");
  ok("a reload goes on with the same offer and does not enter it twice", (await book(p)).entries.length === 1 && /Highest estimated value/.test(await say(p, "results")));
  await close(p);
  p = await open({ store: { "sp.offers.v1": '{"entries":[{"id' } });
  await p.evaluate(() => { document.querySelector(".of-journal").open = true; }); await p.waitForTimeout(80);
  ok("  a journal that cannot be read is put aside, not written over, and the page says so", /could not be read\. It was put aside/.test(await say(p, "journal")) && (await p.evaluate(() => Object.keys(localStorage).filter((k) => /unread/.test(k)).map((k) => localStorage.getItem(k))[0])) === '{"entries":[{"id');
  await close(p);
  p = await open({ init: () => { const set = Storage.prototype.setItem; Storage.prototype.setItem = function (k, v) { if (/^sp\.offers/.test(k)) throw new Error("full"); return set.call(this, k, v); }; } });
  await enter(p, { boost: "50", stake: "25", min: "2" });
  ok("  a browser that will not save still works it out, and warns", /This browser would not save the journal\. Export it/.test(await say(p, "said")) && /Expected profit/.test(await say(p, "results")));
  await close(p);
  settled();
}

// THE FIVE WAYS THE FIRST VERSION WAS WRONG (the owner's reviewer, 2026-12-24, on commit
// 8ed5572). Each was reproduced on that commit first, and these fail on it. `step` turns a
// throw into a failure, so the old code can be run through all of them.
function offerSteps(browser, base) {
  const pages = offerPages(browser, base), left = [];
  const step = async (name, fn) => {
    try { const [good, detail] = await fn(); ok(name, !!good, detail); }
    catch (err) { ok(name, false, "THREW " + String(err.message).split("\n")[0]); }
    while (left.length) await pages.close(left.pop()).catch(() => {});
  };
  const at = async (o) => { const p = await pages.open(o); p.setDefaultTimeout(2500); left.push(p); return p; };
  const wake = async (p) => { await p.evaluate(() => document.dispatchEvent(new Event("visibilitychange"))); await p.waitForTimeout(60); };
  const fields = (p) => p.$$eval("[data-of-slip]", (n) => n.reduce((o, x) => Object.assign(o, { [x.dataset.ofSlip]: x.value }), {}));
  const put = async (p, f) => { for (const k of Object.keys(f)) await p.fill("#of-slip-" + k, f[k]); await p.waitForTimeout(300); };
  const legsOn = (p) => p.$$eval('[data-ticket="slip"] .of-legs li b', (n) => n.map((x) => x.textContent).join("+"));
  const blocked = (p) => p.$eval('[data-of="used"]', (x) => x.disabled);
  // A side's game, listed if it is not yet. Returns its row.
  const listed = async (p, fx, side) => {
    const l = fx.legs.find((x) => x.side === side), row = '.of-game[data-game="' + l.sport + ":" + l.id + '"]';
    if (!(await p.$(row))) { await p.evaluate(() => { document.querySelector('[data-fold="more"]').open = true; }); await p.waitForTimeout(80); await p.click('[data-of="game"][data-game="' + l.sport + ":" + l.id + '"]'); await p.waitForTimeout(60); }
    return row;
  };
  // The three-leg ticket with what DraftKings would show for it.
  const three = async (o) => {
    const p = await at(o);
    await pages.enter(p, Object.assign({ boost: "50", stake: "25", min: "2" }, (o || {}).terms));
    await p.click('[data-ticket="best"] [data-of="use"]'); await put(p, { stake: "25", odds: "375", payout: "165.45" });
    return p;
  };
  return Object.assign({}, pages, { step, at, wake, fields, put, legsOn, blocked, listed, three });
}
async function offerSlipChecks(browser, base) {
  const { fx, fixture, later, say, enter, type, book, settled, step, at, wake, fields, put, legsOn, blocked, three } = offerSteps(browser, base);
  const stale = (t) => /165\.45|\+375|27\.54/.test(t), kept = async (p) => JSON.stringify(await fields(p));

  // ---- 1. figures typed for another ticket
  await step("A SMALLER TICKET DOES NOT INHERIT THE OLD ONE'S PAYOUT: $5.97, not $27.54", async () => {
    const p = await three(), before = await say(p, "slip");
    await p.evaluate(() => { document.querySelector('[data-fold="simpler"]').open = true; });
    await p.click('[data-ticket="simpler"] [data-of="use"]'); await p.waitForTimeout(100);
    const t = await say(p, "slip"), f = await fields(p);
    return [/Expected profit \+\$6\.31/.test(before) && (await legsOn(p)) === "ORST+LIB" && /Expected profit \+\$5\.97/.test(t) && !stale(t) && f.odds === "" && f.payout === "" && f.stake === "25" && /Cleared because the slip changed: total odds and payout\./.test(t), t.slice(120, 420)];
  });
  await step("  saved then, it is a bet with amounts not confirmed, never $165.45", async () => {
    const p = await three();
    await p.evaluate(() => { document.querySelector('[data-fold="simpler"]').open = true; });
    await p.click('[data-ticket="simpler"] [data-of="use"]'); await p.waitForTimeout(100); await p.click('[data-of="used"]'); await p.waitForTimeout(100);
    const a = (await book(p)).entries[0].actual;
    return [a.legs.length === 2 && a.confirmed === false && a.payout < 98, JSON.stringify([a.legs.length, a.dec, a.payout, a.confirmed])];
  });
  const moves = {
    "a leg tapped off": [async (p) => { await p.click('.of-side[data-side="UL"] .of-add'); }, "ORST+LIB"],
    "a leg's price typed again": [async (p) => { await type(p, "ORST", "128"); await type(p, "STAN", "105"); await p.click('.of-side[data-side="STAN"] .of-sign'); }, "ORST+LIB+UL"],
    "a leg's sign changed": [async (p) => { await p.click('.of-side[data-side="ORST"] .of-sign'); await type(p, "ORST", "104"); }, "ORST+LIB+UL"],
    "a newer page read with a moved price": [async (p) => { await p.evaluate(([bets]) => { const d = { insights: { picks: { cards: [], allowance: 0.02 }, bets: bets } }; d.insights.bets.legs.forEach((l) => { if (l.side === "UL") { l.american = -175; } }); SP.offers.render(d, document.querySelector(".offer").parentNode); }, [{ legs: JSON.parse(JSON.stringify(fx.legs)), shop_reference: "Pinnacle" }]); }, "ORST+LIB+UL"],
    "a game that begins, with nobody touching the page": [async (p) => { await p.clock.setFixedTime(new Date("2026-12-23T19:00:20Z")); await wake(p); }, "ORST+LIB"]
  };
  for (const name of Object.keys(moves)) {
    await step("  so does " + name, async () => {
      const p = await three(); await moves[name][0](p); await p.waitForTimeout(300);
      const t = await say(p, "slip"), f = await fields(p), on = (await legsOn(p)).split("+").sort().join("+");
      return [f.odds === "" && f.payout === "" && !stale(t) && on === moves[name][1].split("+").sort().join("+") && (!/begins/.test(name) || /UL has started or left the board, so it is off your slip\./.test(t)), JSON.stringify(f) + " " + on + " " + t.slice(100, 260)];
    });
  }
  await step("  the stake or a term changed clears the payout, which rests on them, and leaves the odds, which do not", async () => {
    const p = await three(); await put(p, { stake: "10" });
    const a = await fields(p), t = await say(p, "slip");
    await put(p, { payout: "66.25" });
    await p.click('[data-of="edit"]'); await enter(p, { boost: "20" });
    const b = await fields(p);
    await put(p, { payout: "57" }); await p.click('[data-of="edit"]'); await enter(p, { stake: "15" });
    const c = await fields(p);
    return [a.payout === "" && a.odds === "375" && !/165\.45/.test(t) && b.payout === "" && b.odds === "375" && b.stake === "10" && c.payout === "" && c.stake === "" && c.odds === "375", JSON.stringify([a, b, c])];
  });
  await step("  NOTHING IS CLEARED WHILE THE SLIP IS THE SAME: time, prices running out, still the same, the other side's price, another game listed", async () => {
    const p = await three(), was = await kept(p);
    await wake(p); await p.click('.of-game[data-game="cfb:401915245"] .of-same'); await type(p, "STAN", "104");
    await p.click('[data-fold="more"] > summary'); await p.click('[data-of="game"]');
    await p.clock.setFixedTime(later(40)); await wake(p);
    const t = await say(p, "slip");
    return [(await kept(p)) === was && !/Cleared/.test(t) && /No chance: both sides of every game need a current price\./.test(t) && /\$165\.45 back/.test(t), (await kept(p)) + t.slice(120, 300)];
  });
  await step("A GAME THAT BEGINS BETWEEN THE LAST REDRAW AND THE TAP: nothing is saved, and the page shows what is left", async () => {
    const p = await three(); await p.clock.setFixedTime(new Date("2026-12-23T19:00:10Z"));
    await p.click('[data-of="used"]'); await p.waitForTimeout(100);
    return [(await book(p)).entries[0].status === "open" && !(await book(p)).entries[0].actual && (await legsOn(p)) === "ORST+LIB" && (await fields(p)).payout === "", (await book(p)).entries[0].status + " " + (await legsOn(p))];
  });
  await step("FIGURES THAT DO NOT BELONG TOGETHER are refused even when freshly typed, with nothing worked out from them", async () => {
    const p = await at(); await enter(p, { boost: "50", stake: "25", min: "2", maxExtra: "25" });     // two legs, $97.53 back
    await p.click('[data-ticket="best"] [data-of="use"]'); await put(p, { odds: "375" });
    const a = await say(p, "slip"), offA = await blocked(p); await put(p, { odds: "", payout: "165.45" });
    const b = await say(p, "slip"), offB = await blocked(p); await put(p, { payout: "85" });
    const c = await say(p, "slip"), none = (t) => !/Expected profit|If it wins|Needs to win/.test(t);
    return [none(a) && offA && /The slip’s total is \+375, and these legs make \+193\./.test(a) && none(b) && offB && /is more than this offer can pay on this ticket, \$97\.53\./.test(b) && /Expected profit \+\$1\.99/.test(c) && !(await blocked(p)), [offA, offB].join() + " " + b.slice(120, 420) + " || " + c.slice(150, 500)];
  });

  // ---- 2. tickets the offer will not take, and stakes that are not stakes
  await step("A TICKET THAT DOES NOT FIT HAS NO BOOSTED VALUE: two legs on a three-leg, +300 offer show −$1.70 without the boost and no $5.97", async () => {
    const p = await at(); await enter(p, { boost: "50", stake: "25", min: "3", total: "300" });
    for (const s of ["ORST", "LIB"]) await p.click('.of-side[data-side="' + s + '"] .of-add');
    await p.waitForTimeout(80); const t = await p.$eval('[data-ticket="slip"]', (x) => x.innerText.replace(/\s+/g, " "));
    return [/Does not fit the offer: needs 3 or more legs; pays under \+300 before the boost\./.test(t) && !/Expected profit|Positive|5\.97|72\.53|97\.53|boost adds/i.test(t) && /Chance it wins 31\.8% breaks even at 34\.1%/.test(t) && /If it wins \+\$48\.35 \$73\.35 back/.test(t) && /Without the boost −\$1\.70/.test(t) && /Independent market estimate/.test(t) && (await blocked(p)), t.slice(0, 520)];
  });
  await step("  nor has one staked past the offer's limit", async () => {
    const p = await at(); await enter(p, { boost: "50", stake: "25", min: "2", maxStake: "50" });
    await p.click('[data-ticket="best"] [data-of="use"]'); await put(p, { stake: "60" });
    const t = await p.$eval('[data-ticket="slip"]', (x) => x.innerText.replace(/\s+/g, " "));
    return [/is over the \$50\.00 you can stake/.test(t) && !/Expected profit|Positive|boost adds/i.test(t) && (await blocked(p)), t.slice(0, 300)];
  });
  await step("A STAKE OR PAYOUT OF ZERO, OR ONE THAT IS NOT AN AMOUNT, is refused: no NaN, no figure, no saving", async () => {
    const p = await at(), seen = []; await enter(p, { boost: "50", stake: "25", min: "2" }); await p.click('[data-ticket="best"] [data-of="use"]');
    for (const [k, v] of [["stake", "0"], ["stake", "0.00"], ["stake", "-5"], ["stake", "abc"], ["payout", "0"], ["payout", "lots"]]) {
      await put(p, { stake: "", payout: "" }); await put(p, { [k]: v }); const t = await say(p, "slip");
      if (/NaN|Infinity|Expected profit|If it wins/.test(t) || !/has to be an amount above \$0/.test(t) || !(await blocked(p))) seen.push(k + "=" + v + ": " + t.slice(120, 260));
    }
    const nil = await p.evaluate(() => { const t = SP.offerMath.terms({ boost: "50", stake: "25" }); return [SP.offerMath.price(3, t, { stake: 0 }), SP.offerMath.price(1, t), SP.offerMath.terms({ boost: "50", stake: "0" }).errors.length]; });
    return [!seen.length && JSON.stringify(nil) === "[null,null,1]", seen.join(" | ") + JSON.stringify(nil)];
  });

  // ---- 3. Picks' answer is for Picks' price
  const sets = fixture.verify_picks && fixture.verify_picks.bet, row = '.of-game[data-game="nfl:2026_15_ATL_WAS"] ';
  if (sets) await step("PICKS' BET AT −185 IS NOT REPEATED BESIDE −249, nor a minute later, nor a NO BET beside another price", async () => {
    // The fixture's BET was made by editing Picks' price alone, so its board row is put at the same price here.
    const p = await at({ at: new Date(new Date(sets.now).getTime() + 60e3), edit: (i) => { i.picks = JSON.parse(JSON.stringify(sets.picks)); i.bets = Object.assign({}, i.bets, { legs: JSON.parse(JSON.stringify(sets.legs)) }); i.bets.legs.forEach((l) => { if (l.id === "2026_15_ATL_WAS" && l.side === "WAS") { l.american = -185; l.decimal = 1 + 100 / 185; } }); } });
    await enter(p, { boost: "50", stake: "25" });
    if (!(await p.$(row))) { await p.click('[data-fold="more"] > summary'); await p.click('[data-of="game"][data-game="nfl:2026_15_ATL_WAS"]'); }
    await p.click(row + '[data-side="WAS"] .of-add'); await p.waitForTimeout(80);
    const label = () => p.$eval('[data-ticket="slip"] .picks-says', (x) => x.textContent + "/" + x.dataset.status), own = await label();
    await p.fill(row + '[data-side="WAS"] input', "249"); await p.waitForTimeout(300); const other = await label();
    await p.clock.runFor(61e3); const minute = await label();
    await p.fill(row + '[data-side="WAS"] input', "185"); await p.waitForTimeout(300); const again = await label();
    await p.click(row + '[data-side="WAS"] .of-add'); await p.click(row + '[data-side="ATL"] .of-sign').catch(() => {}); await p.click(row + '[data-side="ATL"] .of-sign').catch(() => {});
    const no = await p.evaluate((d) => [SP.picks.tag(d, "nfl", "2026_15_ATL_WAS", "ATL", 206), SP.picks.tag(d, "nfl", "2026_15_ATL_WAS", "ATL", 210), SP.picks.tag(d, "nfl", "2026_15_ATL_WAS", "WAS")].map((x) => x.replace(/<[^>]*>/g, "")), { insights: { picks: sets.picks } });
    return [own === "Picks: BET/BET" && other === "Picks judged −185, not −249/" && minute === other && again === own && no.join() === "Picks: No bet,Picks judged +206, not +210,Picks: BET", [own, other, minute, again].concat(no).join(" | ")];
  });

  // ---- 5. what was searched
  await step("A LARGER TICKET CAN BE WORTH MORE, and the page says it did not look: 100% on one to four legs names three at $15.17, and four are worth $15.30", async () => {
    const p = await at(); await enter(p, { boost: "100", stake: "25", max: "4" });
    const a = await say(p, "results"); await p.click('[data-of="edit"]'); await enter(p, { min: "4" }); const b = await say(p, "results");
    return [/Highest estimated value among tickets checked/.test(a) && /Expected profit \+\$15\.17/.test(a) && /Checked: tickets of 1, 2 and 3 legs from these games that fit the offer, with no leg longer than \+100\. The offer allows more legs\. Those were not checked, and one could be worth more\./.test(a) &&
      /Expected profit \+\$15\.30/.test(b) && /Checked: tickets of 4 legs from these games/.test(b) && !/could be worth more/.test(b), a.slice(0, 200) + " || " + (b.match(/Checked:.{0,160}/) || [""])[0]];
  });
  settled();
}
async function offerRecordChecks(browser, base) {
  const { fx, later, say, book, settled, step, at, wake, enter, put, three } = offerSteps(browser, base);
  // Opening a fold redraws the part it is in, so a tap straight after can land on what was
  // just replaced. Wait for what the fold draws, not for a number of milliseconds.
  const journal = async (p, entry) => {
    await p.evaluate(() => { document.querySelector(".of-journal").open = true; }); await p.waitForTimeout(100);
    if (entry) { await p.evaluate(() => { document.querySelector(".of-entry").open = true; }); await p.waitForSelector(".of-entry section", { state: "attached" }); }
    return say(p, "journal");
  };
  const again = async (p) => { for (const g of await p.$$eval(".of-game", (n) => n.map((x) => x.dataset.game))) { await p.click('.of-game[data-game="' + g + '"] .of-same'); } await p.waitForTimeout(100); };
  const setup = (p, fn, extra) => p.evaluate(([legs, src, extra]) => {
    const J = SP.offerJournal, now = Date.parse("2026-12-23T10:04:00Z"), end = now + 48 * 3600e3;
    const leg = (s) => { const l = legs.find((x) => x.side === s); return { key: l.sport + ":" + l.id + ":" + s, game: l.sport + ":" + l.id, sport: l.sport, side: s, opponent: l.opponent, at_home: l.at_home, start: l.start_utc, american: l.american, other: 100, p: 0.5 }; };
    const tick = (sides) => ({ legs: sides.map(leg), dec: 3, stake: 25, base: 50, extra: 25, payout: 100, p: 0.3, ev: 5, under: -2, added: 7, evOff: 3, room: 0.05, reading: "positive" });
    const offer = (sides, source) => { const id = J.add({ boost: 0.5, stake: 25, min: 1, sports: [] }, now); if (sides) J.freeze(id, { kind: "ticket", source: source || "dk", allowance: 0.02, best: tick(sides), simpler: null }, now); return id; };
    return new Function("J", "now", "end", "leg", "tick", "offer", "extra", "return (" + src + ")()")(J, now, end, leg, tick, offer, extra);
  }, [fx.legs, fn.toString(), extra]);

  // ---- 4. the first answer, and whose it was
  await step("A DRAFTKINGS-ONLY ANSWER AT NOON DOES NOT TAKE THE PLACE OF THE MORNING'S INDEPENDENT ONE", async () => {
    const p = await at(); await enter(p, { boost: "50", stake: "25", min: "2" });
    const first = (await book(p)).entries[0].suggestion, quiet = !(await p.$("[data-first]"));
    await p.clock.setFixedTime(new Date("2026-12-23T16:00:00Z")); await wake(p); await again(p);
    const e = (await book(p)).entries[0], t = await say(p, "results"); const j = await journal(p, true);
    return [quiet && first.source === "market" && JSON.stringify(e.suggestion) === JSON.stringify(first) && e.latest && e.latest.source === "dk" && /DraftKings-only estimate/.test(t) && /Your journal counts the first finished comparison for this offer, at 5:04 AM ET from independent prices: ORST \+ UL \+ LIB\. This newer one is kept beside it and not counted\./.test(t) &&
      /Its first answer, from 5:04 AM ET, before its first game, from independent prices in 12 of 19 games\. This is the one that counts\./.test(j) && /Its last answer before then, from 11:00 AM ET, from DraftKings’ prices only: .* It is not settled and is in no total\./.test(j), e.suggestion.source + " " + (e.latest && e.latest.source) + " " + (j.match(/What the calculator said.{0,200}/) || [""])[0]];
  });
  await step("  asked about many times it is still one ticket in the record, and a restore keeps the first too", async () => {
    const p = await at();
    const r = await setup(p, function () {
      const id = offer(["UL", "ORST"], "market");
      const put = (sides, n) => J.freeze(id, { kind: "ticket", source: "dk", allowance: 0.02, best: tick(sides), simpler: null }, now + n * 6e4);
      put(["LIB", "UL"], 1); put(["LIB", "ORL"], 2);
      ["UL", "ORST", "LIB", "ORL"].forEach((s) => J.mark(id, leg(s).key, "won", end));
      const s = J.summary(end), f = JSON.parse(J.exported(end)), kept = J.get(id).suggestion;
      f.entries[0].suggestion = Object.assign(JSON.parse(JSON.stringify(f.entries[0].latest || f.entries[0].suggestion))); f.entries[0].latest = null; f.entries[0].updated_at = new Date(end + 1000).toISOString();
      const out = J.restore(JSON.stringify(f), end + 2000);
      return { n: s.paper.n, repeats: s.repeats, first: kept.best.legs.map((l) => l.side).join("+") + " " + kept.source, updated: out.updated, after: J.get(id).suggestion.best.legs.map((l) => l.side).join("+") + " " + J.get(id).suggestion.source };
    });
    return [r.n === 1 && r.repeats === 0 && r.first === "UL+ORST market" && r.updated === 0 && r.after === r.first, JSON.stringify(r)];
  });

  // ---- a bet is dollars only when its amounts were read off the slip
  await step("A BET WITH NOTHING TYPED OFF THE SLIP is used, not confirmed, cannot be settled and is in no total", async () => {
    const p = await at(); await enter(p, { boost: "50", stake: "25", min: "2" });
    await p.click('[data-ticket="best"] [data-of="use"]'); await p.waitForTimeout(80); await p.click('[data-of="used"]'); await p.waitForTimeout(100);
    const j = await say(p, "journal"), id = (await book(p)).entries[0].id, forced = await p.evaluate((id) => [SP.offerJournal.settle(id, "won", null, Date.now()), SP.offerJournal.summary(Date.now())], id);
    return [forced[0] === false && forced[1].bets.n === 0 && forced[1].bets.stake === 0 && forced[1].unconfirmed === 1 && forced[1].count.used === 1 && !(await p.$('[data-of="settle"]')) && /Your bets none settled yet\. 1 used with amounts not confirmed, in no dollar figure here\./.test(j) && /Amounts not confirmed\./.test(j), JSON.stringify(forced).slice(0, 200) + j.slice(300, 500)];
  });
  await step("  typed in later it is asked about when it does not match the offer, then settles by its own numbers", async () => {
    const p = await at(); await enter(p, { boost: "50", stake: "25", min: "2" });
    await p.click('[data-ticket="best"] [data-of="use"]'); await p.waitForTimeout(80); await p.click('[data-of="used"]'); await p.waitForTimeout(100);
    const wrote = async (o, pay, s) => { await p.fill("[data-late-odds]", o); await p.fill("[data-late-payout]", pay); await p.fill("[data-late-stake]", s); await p.click('[data-of="wrote"]'); await p.waitForTimeout(80); return say(p, "journal"); };
    const a = await wrote("375", "300", "25"), held = (await book(p)).entries[0].actual.confirmed;
    const z = await wrote("375", "165.45", "0"), zero = (await book(p)).entries[0].actual.confirmed;
    await wrote("375", "165.45", "25"); const e = (await book(p)).entries[0];
    await p.click('[data-of="settle"][data-result="won"]'); await p.waitForTimeout(80); const j = await say(p, "journal");
    return [/payout, \$300\.00, is more than this offer can pay on this ticket, \$165\.63\. If the slip really says it, tap Save again/.test(a) && !held && /All three are needed/.test(z) && !zero && e.actual.confirmed && e.actual.legs.length === 3 && /bet amounts confirmed\. Before, worked out here/.test(JSON.stringify(e.log)) && /Your bets 1 settled, \$25\.00 staked, \+\$140\.45/.test(j), a.slice(-420, -200) + JSON.stringify(e.actual).slice(-160)];
  });
  await step("  an unusual slip can still be entered, by a second tap, and one off the slip page says it is confirmed", async () => {
    const p = await three(); await p.click('[data-of="used"]'); await p.waitForTimeout(100); const a = (await book(p)).entries[0].actual;
    await enter(p, { boost: "50", stake: "25" }); await journal(p, true);
    const box = p.locator(".of-entry").first(); await box.locator('[data-of="late"]').click(); await p.waitForTimeout(60);
    await box.locator("[data-late-stake]").fill("25"); await box.locator("[data-late-odds]").fill("200"); await box.locator("[data-late-payout]").fill("130");
    await box.locator('[data-of="wrote"]').click(); await p.waitForTimeout(80); const once = (await book(p)).entries[1].status;
    await box.locator('[data-of="wrote"]').click(); await p.waitForTimeout(80); const b = (await book(p)).entries[1];
    return [a.confirmed === true && a.payout === 165.45 && a.dec === 4.75 && once === "open" && b.status === "used" && b.actual.payout === 130 && b.actual.confirmed === true, JSON.stringify([a.confirmed, once, b.status, b.actual && b.actual.payout])];
  });
  await step("  a file cannot bring in a result for amounts nobody confirmed", async () => {
    const p = await at();
    const r = await setup(p, function () {
      const id = offer(["UL", "ORST"]); J.decide(id, "used", { legs: [leg("UL")], dec: 3, stake: 25, payout: 100 }, now);
      const f = JSON.parse(J.exported(now)); Object.assign(f.entries[0].actual, { result: "won", settled_at: new Date(end).toISOString() }); f.entries[0].updated_at = new Date(end).toISOString();
      const up = J.restore(JSON.stringify(f), end).updated; return { up: up, result: J.get(id).actual.result, n: J.summary(end).bets.n };
    });
    return [r.up === 0 && r.result === null && r.n === 0, JSON.stringify(r)];
  });

  // ---- what is not settled, what was called off, and cents
  await step("SUGGESTED TICKETS THAT ARE NOT SETTLED ARE COUNTED OUT LOUD, with those already played", async () => {
    const p = await at();
    const s = await setup(p, function () {
      const mark = (id, s, r) => J.mark(id, leg(s).key, r, end), a = offer(["UL", "ORST"]), b = offer(["LIB", "ORL"]); offer(["HOU", "PHX"]);
      mark(a, "UL", "won"); mark(a, "ORST", "won"); mark(b, "LIB", "lost");
      const early = J.summary(Date.parse(leg("UL").start) - 6e4); return { late: J.summary(end), early: early, b: J.outcome(J.get(b), J.get(b).suggestion.best) };
    });
    await p.clock.setFixedTime(later(48 * 60)); await wake(p); const j = await journal(p);
    return [s.late.paper.n === 1 && s.late.unsettled === 2 && s.late.due === 2 && s.early.due === 0 && s.b === null && /1 settled, .* 2 not settled and in no figure here, 2 of them with a game that has started or passed and no result marked\./.test(j), JSON.stringify([s.late.paper.n, s.late.unsettled, s.late.due, s.early.unsettled, s.early.due, s.b]) + j.slice(250, 640)];
  });
  await step("A GAME CALLED OFF TAKES THE TICKET OUT WHETHER THE REST WON OR LOST", async () => {
    const p = await at();
    const r = await setup(p, function () {
      const run = (marks) => { const id = offer(Object.keys(marks)); Object.keys(marks).forEach((s) => J.mark(id, leg(s).key, marks[s], end)); return J.outcome(J.get(id), J.get(id).suggestion.best); };
      const out = [run({ UL: "void", ORST: "won" }), run({ LIB: "void", ORL: "lost" }), run({ HOU: "lost", PHX: "won" })], s = J.summary(end); return { out: out, n: s.paper.n, reduced: s.reduced, profit: s.paper.profit };
    });
    return [JSON.stringify(r) === '{"out":["reduced","reduced","lost"],"n":1,"reduced":2,"profit":-25}', JSON.stringify(r)];
  });
  await step("CENTS ADD UP: the three-leg ticket's $140.45 is $93.64 and $46.81, not $46.82, and twelve like it still add up", async () => {
    const p = await at();
    // The payouts are the ones worked out here, with their fractions of a cent: a typed one has none.
    const r = await setup(p, function () {
      const sides = ["UL", "ORST", "LIB", "ORL", "HOU", "PHX", "WYO", "OKC", "ATL", "DET", "NO", "STAN"].filter((x) => extra.indexOf(x) >= 0);
      const put = (s, stake, dec) => { const id = J.add({ boost: 0.5, stake: stake, min: 1, sports: [] }, now), k = Object.assign(tick([s]), { dec: dec, stake: stake, payout: stake * (1 + 1.5 * (dec - 1)) }); J.freeze(id, { kind: "ticket", source: "dk", allowance: 0.02, best: k, simpler: null }, now); J.mark(id, leg(s).key, "won", end); return J.paper(J.get(id), J.get(id).suggestion.best); };
      const c = (x) => Math.round(100 * Number(x.toFixed(2))), bad = [], one = put(sides[0], 25, 4.74543);
      sides.slice(1).forEach((s, i) => { const b = put(s, 10 + i * 1.37, 2 + i * 0.1234567); if (c(b.own) + c(b.promo) !== c(b.profit)) bad.push(i); });
      const s = J.summary(end).paper; return { one: [one.profit, one.own, one.promo].map((x) => x.toFixed(2)).join(), bad: bad, sum: [c(s.own) + c(s.promo), c(s.profit)], n: s.n, sides: sides.length };
    }, fx.legs.map((l) => l.side));
    return [r.one === "140.45,93.64,46.81" && !r.bad.length && r.sum[0] === r.sum[1] && r.n === r.sides && r.n > 8, JSON.stringify(r)];
  });
  settled();
}

// WHAT THE SECOND AND THIRD REVIEWS FOUND (the owner's reviewer, 2026-12-24, on commits
// d5fb2d9 and ebb2f9d), each
// reproduced there first. Two groups: what a slip may claim (`offer limits`), and what the
// journal keeps and counts (`offer count`).
async function offerLimitChecks(browser, base) {
  const { fx, say, enter, book, settled, step, at, fields, put, blocked, listed } = offerSteps(browser, base);
  const none = (t) => !/Expected profit|If it wins|Needs to win/.test(t), card = (p) => p.$eval('[data-ticket="slip"]', (x) => x.innerText.replace(/\s+/g, " "));
  // ORST −118 and LIB −170 at +193, $25 and 50%: $48.25 from the ticket, $24.13 from the boost.
  const two = async (terms) => {
    const p = await at(); await enter(p, Object.assign({ boost: "50", stake: "25", min: "2" }, terms));
    for (const s of ["ORST", "LIB"]) await p.click((await listed(p, fx, s)) + ' [data-side="' + s + '"] .of-add');
    await p.waitForTimeout(60); return p;
  };
  const bare = async () => { const p = await at(); await enter(p, { boost: "50", stake: "25" }); return p; };
  const win = async (p) => { const id = (await book(p)).entries[0].id; return p.evaluate((id) => { SP.offerJournal.settle(id, "won", null, Date.now()); return SP.offerJournal.summary(Date.now()).bets; }, id); };
  const late = async (p, f) => {
    if (!(await p.$("[data-late]"))) {
      await p.evaluate(() => { document.querySelector(".of-journal").open = true; }); await p.waitForTimeout(100);
      await p.evaluate(() => { document.querySelector(".of-entry").open = true; }); await p.waitForSelector(".of-entry section", { state: "attached" }); await p.click('[data-of="late"]'); await p.waitForTimeout(60);
    }
    for (const k of Object.keys(f)) await p.fill("[data-late-" + k + "]", f[k]);
    await p.click('[data-of="wrote"]'); await p.waitForTimeout(80); return say(p, "journal");
  };

  // ---- 1. a limit in the small print is not rounded away
  await step("THE BOOST HELD TO $5: $78.25 back is −$0.15, and $80.00 is refused, not worth +$0.41", async () => {
    const p = await two({ maxExtra: "5" }); await put(p, { stake: "25", odds: "193", payout: "78.25" });
    const a = await card(p), offA = await blocked(p); await put(p, { payout: "80" }); const b = await card(p), offB = await blocked(p);
    return [/Expected profit −\$0\.15/.test(a) && /\$48\.25 from the ticket, \$5\.00 from the boost/.test(a) && !offA && none(b) && offB && /payout, \$80\.00, is more than this offer can pay on this ticket, \$78\.25\. The boost adds at most \$5\.00, and this would need \$6\.75\./.test(b), offB + " " + b.slice(0, 420)];
  });
  await step("  winnings held to $50 in all: $75.00 back is taken and $77.00 is not", async () => {
    const p = await two({ maxWin: "50" }); await put(p, { stake: "25", odds: "193", payout: "75" });
    const a = await card(p), offA = await blocked(p); await put(p, { payout: "77" }); const b = await card(p), offB = await blocked(p);
    return [/Expected profit/.test(a) && !offA && none(b) && offB && /It wins at most \$50\.00 in all, and this would be \$52\.00\./.test(b), offB + " " + b.slice(0, 420)];
  });
  await step("  a stake a cent over the most it takes does not fit, and one at it does", async () => {
    const p = await two({ maxStake: "20" }); await put(p, { stake: "20" }); const a = await card(p), offA = await blocked(p); await put(p, { stake: "20.01" }); const b = await card(p);
    return [/Expected profit/.test(a) && !offA && /is over the \$20\.00 you can stake/.test(b) && !/Expected profit/.test(b) && (await blocked(p)), a.slice(0, 200) + " || " + b.slice(0, 200)];
  });
  await step("  each limit alone and all together, to the cent: rounding is less than a point of the odds shown and a cent, and the ticket's money, never the boost's", async () => {
    const p = await at();
    const r = await p.evaluate(() => {
      const M = SP.offerMath, t = (x) => M.terms(Object.assign({ boost: "50", stake: "25" }, x)), at = (pay, x, stake, dec) => { const s = M.share(stake || 25, dec || 2.93, pay, t(x)); return s.clash || [s.own, s.extra].map((v) => v.toFixed(2)).join("+"); };
      const extra = { maxExtra: "5" }, win = { maxWin: "50" }, both = { maxExtra: "5", maxWin: "50" };
      return [at(78.25, extra), at(78.35, extra), at(78.5, extra), at(78.51, extra), at(80, extra), at(75, win), at(75.01, win), at(77, win), at(75, both), at(75.01, both), at(3.03, { maxExtra: "0.10" }, 1), at(3.4, { maxExtra: "0.10" }, 1), at(97.38), at(97.75), at(97.76), at(120), at(80, { maxStake: "20" }), at(80, { maxStake: "25" })].join(" ");
    });
    return [r === "48.25+5.00 48.35+5.00 48.50+5.00 extra extra 48.25+1.75 win win 48.25+1.75 win 1.93+0.10 extra 48.25+24.13 48.25+24.50 payout payout stake 48.25+6.75", r];
  });
  await step("  settled at $78.35, a slip that rounded: $48.35 is the ticket's and the boost stays at $5.00", async () => {
    const p = await two({ maxExtra: "5" }); await put(p, { stake: "25", odds: "193", payout: "78.35" }); const t = await card(p);
    await p.click('[data-of="used"]'); await p.waitForTimeout(100); const s = await win(p);
    return [/\$48\.35 from the ticket, \$5\.00 from the boost/.test(t) && s.profit === 53.35 && s.own === 48.35 && s.promo === 5, JSON.stringify(s)];
  });
  await step("A RECEIPT THAT REALLY SAYS $80 can be written down in the journal: asked about once, then its $55.00 is counted and none of it is called the boost's", async () => {
    const p = await two({ maxExtra: "5" }); const a = await late(p, { stake: "25", odds: "193", payout: "80" }), held = (await book(p)).entries[0].status; await late(p, {});
    const e = (await book(p)).entries[0], s = await win(p); await p.evaluate(() => document.dispatchEvent(new Event("visibilitychange"))); await p.waitForTimeout(80); const j = await say(p, "journal");
    return [/Check this first: the slip’s payout, \$80\.00, is more than this offer can pay/.test(a) && held === "open" && e.actual.payout === 80 && s.profit === 55 && s.promo === 0 && s.unsplit === 1 && /cannot be told apart: the offer as you entered it cannot have paid this\./.test(j), held + " " + JSON.stringify(s)];
  });

  // ---- and nothing else is either: what a printed price can hide is less than one point
  await step("AN ALLOWANCE FOR ROUNDING IS NOT 3%: with 10% on $25, $78.07 is −$0.21 and $80.00 is refused, not worth +$0.41. On $1, $3.60 for $3.12 is refused, not +14.3%", async () => {
    const p = await two({ boost: "10" }); await put(p, { stake: "25", odds: "193", payout: "78.07" }); const a = await card(p), offA = await blocked(p); await put(p, { payout: "80" }); const b = await card(p), offB = await blocked(p);
    const q = await two({ boost: "10", stake: "1" }); await put(q, { stake: "1", odds: "193", payout: "3.12" }); const c = await card(q), offC = await blocked(q); await put(q, { payout: "3.60" }); const d = await card(q), offD = await blocked(q);
    return [/Expected profit −\$0\.21/.test(a) && !offA && none(b) && offB && /\$80\.00, is more than this offer can pay on this ticket, \$78\.08\./.test(b) && /Expected profit −\$0\.01/.test(c) && !offC && none(d) && offD && /\$3\.60, is more than/.test(d), [offA, offB, offC, offD].join() + " " + b.slice(40, 300) + " || " + d.slice(40, 300)];
  });
  await step("  +193.42 IS +193 OR +194 AND NEVER +200, whatever the offer needs: that is not how it gets to +200", async () => {
    const p = await two({ total: "+200" }), see = async (q, o) => { await put(q, { odds: o }); return [await card(q), await blocked(q)]; };
    const a = await see(p, "200"), b = await see(p, "193"), q = await two(), c = await see(q, "194"), d = await see(q, "195"), e = await see(q, "200");
    const near = await p.evaluate(() => { const M = SP.offerMath, t = M.terms({ boost: "50", stake: "25", total: "+200" }); return [2.996, 3, 2.99].map((d) => M.misfit([], d, t).join()); });
    return [none(a[0]) && a[1] && /The slip’s total is \+200, and these legs make \+193\./.test(a[0]) && b[1] && /pays under \+200 before the boost\./.test(b[0]) && !c[1] && /Expected profit/.test(c[0]) && d[1] && e[1] && /by less than a point: type the total DraftKings shows/.test(near[0]) && near[1] === "" && near[2] === "pays under +200 before the boost", [a[1], b[1], c[1], d[1], e[1]].join() + JSON.stringify(near) + a[0].slice(40, 260)];
  });
  await step("  every way of rounding is taken, to the nearest, down or up, at the total, the boosted odds and the cent; and five points more is not", async () => {
    const p = await at(), r = await p.evaluate(() => {
      const M = SP.offerMath, R = SP.bets.rules, ways = [Math.round, Math.floor, Math.ceil], odds = (d) => { const a = d >= 2 ? 100 * (d - 1) : -100 / (d - 1); return Math.abs(a - Math.round(a)) < 1e-6 ? Math.round(a) : a; };
      let n = 0, bad = [], over = 0;
      [[-118, -170], [-118, -170, -164], [-228], [-110, -110, -110, -105], [-300, -300], [100, -240, -135]].forEach((am) => [{}, { maxExtra: "5" }, { maxWin: "30" }].forEach((x) => ["1", "25", "100"].forEach((stake) => ways.forEach((total) => ways.forEach((boosted) => ways.forEach((cent) => [0, 1].forEach((exact) => {
        const legs = am.map((a) => ({ dec: R.toDecimal(a) })), made = legs.reduce((d, l) => d * l.dec, 1), shown = R.toDecimal(total(odds(made))), t = M.terms(Object.assign({ boost: "50", stake }, x)), s = +stake;
        const c = M.price(exact ? made : shown, Object.assign({}, t, { maxStake: null }), { stake: s }), top = R.toDecimal(boosted(odds(1 + c.profit / s)));
        [c.payout, t.maxWin == null ? s * top : c.payout].forEach((back) => {
          const pay = cent(+(100 * back).toFixed(6)) / 100; if (!(pay > s)) return;
          n++; const why = M.clash(legs, { stake: s, dec: shown }, { dec: shown, payout: pay }, t); if (why) bad.push([am.join("/"), stake, JSON.stringify(x), pay, why].join(" "));
        });
        const more = R.toDecimal(odds(1 + M.share(s, shown, s * shown, t).worked / s - 1) + (shown >= 2 ? 5 : 0)); if (s > 1 && shown >= 2 && !M.clash(legs, { stake: s, dec: shown }, { dec: shown, payout: s * more }, t)) over++;
      })))))));
      return { n, bad: bad.slice(0, 3), bads: bad.length, over };
    });
    return [r.n > 3000 && r.bads === 0 && r.over === 0, JSON.stringify(r)];
  });
  await step("A RECEIPT AT +200 ON AN OFFER THAT NEEDS +300: asked about once, its $75.00 is counted, and the boost is not credited $25", async () => {
    const run = async (total) => {
      const p = await at(); await enter(p, { boost: "50", stake: "25", total: total }); const a = await late(p, { stake: "25", odds: "200", payout: "100" }), held = (await book(p)).entries[0].status; if (await p.$("[data-late]")) await late(p, {});
      const s = await win(p); await p.evaluate(() => document.dispatchEvent(new Event("visibilitychange"))); await p.waitForTimeout(80); return [a, held, s, await say(p, "journal")];
    };
    const a = await run("+300"), b = await run("+200");
    return [/Check this first: the offer needs \+300 or more\. If the slip really says it, tap Save again: the bet is kept as it was paid, with nothing said about how much of it the boost was\./.test(a[0]) && a[1] === "open" && a[2].profit === 75 && a[2].promo === 0 && a[2].own === 0 && a[2].unsplit === 1 &&
      /cannot be told apart: the offer as you entered it does not take this bet\./.test(a[3]) && b[1] === "used" && b[2].own === 50 && b[2].promo === 25 && b[2].unsplit === 0, a[1] + JSON.stringify([a[2], b[2]])];
  });
  await step("  nor on odds its own legs do not make, or legs the offer does not take. A loss is still the ticket's own", async () => {
    const p = await at(); await enter(p, { boost: "50", stake: "25", min: "2" });
    const r = await p.evaluate(() => {
      const J = SP.offerJournal, now = Date.now(), t = J.load().entries[0], legs = t.suggestion.best.legs, out = [];
      const run = (terms, legs, dec, payout, result) => { const id = J.add(Object.assign({}, t.terms, terms), now); J.decide(id, "used", { legs, dec, stake: 25, payout, confirmed: true }, now); J.settle(id, result || "won", null, now); const b = J.bet(J.get(id)); out.push([b.profit, b.own, b.promo, b.clash || ""].join("/")); };
      run({}, legs, 4.75, 165.45); run({}, legs, 5, 175); run({ min: 4 }, legs, 4.75, 165.45); run({ floor: -110 }, legs, 4.75, 165.45); run({ min: 4 }, legs, 4.75, 165.45, "lost"); return out;
    });
    return [r.join(" ") === "140.45/93.75/46.7/ 150///odds 140.45///terms 140.45///terms -25/-25/0/", r.join(" ")];
  });

  // ---- 2. a payout is for the odds it was read beside
  await step("TOTAL ODDS TYPED AGAIN CLEAR THE PAYOUT: $100 at +200 is not kept at +400, where it gave the boost −$25", async () => {
    const p = await bare(); await put(p, { stake: "25", odds: "200", payout: "100" }); const a = await card(p); await put(p, { odds: "400" }); const f = await fields(p), t = await say(p, "slip");
    return [/\$50\.00 from the ticket, \$25\.00 from the boost/.test(a) && f.payout === "" && f.odds === "400" && f.stake === "25" && /Cleared because the slip changed: payout\./.test(t) && !/−\$25\.00 from the boost/.test(t), JSON.stringify(f) + t.slice(-300)];
  });
  await step("  so does taking the odds out, and it does not come back with the next ones; with legs chosen too", async () => {
    const p = await bare(); await put(p, { stake: "25", odds: "200", payout: "100" }); await put(p, { odds: "" }); const a = await fields(p); await put(p, { odds: "400" }); const b = await fields(p);
    const q = await two(); await put(q, { stake: "25", odds: "193", payout: "97.37" }); await put(q, { odds: "188" }); const c = await fields(q);
    return [a.payout === "" && b.payout === "" && c.payout === "" && c.odds === "188", JSON.stringify([a, b, c])];
  });
  await step("  typed and saved in one go, before the page has caught up: nothing is saved", async () => {
    const p = await bare(); await put(p, { stake: "25", odds: "200", payout: "100" });
    await p.evaluate(() => { const x = document.querySelector("#of-slip-odds"); x.value = "400"; x.dispatchEvent(new Event("input", { bubbles: true })); document.querySelector('[data-of="used"]').click(); }); await p.waitForTimeout(120);
    const e = (await book(p)).entries[0]; return [e.status === "open" && !e.actual && (await fields(p)).payout === "", JSON.stringify(e.actual)];
  });
  await step("LESS THAN THE TICKET PAYS WITH NO BOOST is refused, less than the terms work out to is not, and a limit that explains it is allowed", async () => {
    const p = await bare(); await put(p, { stake: "25", odds: "400", payout: "100" }); const a = await card(p), offA = await blocked(p);
    await put(p, { payout: "130" }); const b = await card(p), offB = await blocked(p);
    const q = await two({ maxWin: "40" }); await put(q, { stake: "25", odds: "193", payout: "65" }); const c = await card(q), offC = await blocked(q); await put(q, { payout: "60" }); const offD = await blocked(q);
    return [none(a) && offA && /The payout, \$100\.00, is less than this ticket pays with no boost, \$125\.00\./.test(a) && !offB && /\$100\.00 from the ticket, \$5\.00 from the boost/.test(b) && /The slip pays \$45\.00 less/.test(b) && !offC && /\$48\.25 from the ticket, −\$8\.25 from the boost/.test(c) && offD, [offA, offB, offC, offD].join() + " " + a.slice(0, 200)];
  });
  await step("  written down in the journal it is asked about, and then no boost is said to have cost $25", async () => {
    const p = await bare(); const a = await late(p, { stake: "25", odds: "400", payout: "100" }), held = (await book(p)).entries[0].status; await late(p, {}); const s = await win(p);
    return [/Check this first: the payout, \$100\.00, is less than this ticket pays with no boost, \$125\.00\./.test(a) && held === "open" && s.n === 1 && s.profit === 75 && s.promo === 0 && s.own === 0 && s.unsplit === 1, held + " " + JSON.stringify(s)];
  });
  settled();
}
async function offerCountChecks(browser, base) {
  const { fx, later, say, enter, type, book, settled, step, at, wake, listed } = offerSteps(browser, base);
  const evening = later(12 * 60 + 5);                             // 5:09 PM Eastern
  const opened = async (p) => { await p.evaluate(() => { document.querySelector(".of-journal").open = true; }); await p.waitForTimeout(100); await p.evaluate(() => { document.querySelector(".of-entry").open = true; }); await p.waitForSelector(".of-entry section", { state: "attached" }); };
  const names = (k) => (k && k.best ? k.best.legs.map((l) => l.side).sort().join("+") : null);

  // ---- 3. a restore and a real bet. Two phones that began from one export: `here` did one
  // thing to the offer and `there` another, and there's file is restored here by the page.
  const phones = async (here, there) => {
    const p = await at(); await enter(p, { boost: "50", stake: "25", min: "2" });
    const file = await p.evaluate(([here, there]) => {
      const J = SP.offerJournal, now = Date.now(), H = 3600e3, id = J.load().entries[0].id, from = localStorage.getItem(J.KEY), legs = J.get(id).suggestion.best.legs;
      const act = {
        bet: (h, pay, sure) => J.decide(id, "used", { legs: legs, dec: 4.75, stake: 25, payout: pay || 165.45, confirmed: sure !== false }, now + h * H),
        settle: (h, r) => J.settle(id, r, null, now + h * H), marks: (h, r) => legs.forEach((l) => J.mark(id, l.key, r, now + h * H)), pass: (h) => J.decide(id, "declined", null, now + h * H), undo: (h) => J.reopen(id, now + h * H)
      };
      const play = (list) => { localStorage.setItem(J.KEY, from); list.forEach((a) => act[a[0]].apply(null, a.slice(1))); return J.exported(now + 40 * H); };
      const file = play(there); play(here); return file;
    }, [here, there]);
    await p.clock.setFixedTime(later(41 * 60)); await wake(p);
    const load = async () => { await p.setInputFiles("[data-of-file]", { name: "x.json", mimeType: "application/json", buffer: Buffer.from(file) }); await p.waitForTimeout(150); return p.$eval(".of-journal .of-said", (x) => x.textContent); };
    const was = await p.evaluate(() => SP.offerJournal.summary(Date.now()).bets), said = await load(), e = (await book(p)).entries[0];
    return { p: p, was: was, now: await p.evaluate(() => SP.offerJournal.summary(Date.now()).bets), said: said, e: e, again: load, marks: Object.values(e.results).join() };
  };
  const alike = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  await step("A RESTORE DELETES NO BET: settled here, only the suggestion marked there and later. The $140.45 stays and the marks come in", async () => {
    const r = await phones([["bet", 1], ["settle", 20, "won"]], [["marks", 30, "won"]]);
    return [r.was.profit === 140.45 && alike(r.was, r.now) && r.e.status === "used" && r.e.actual.result === "won" && r.marks === "won,won,won" && r.said === "Restored: 0 added, 1 updated, 0 already here.", r.said + " " + JSON.stringify(r.now)];
  });
  await step("  and the other way round: the bet is in the file and this copy is the newer one. It comes in", async () => {
    const r = await phones([["marks", 30, "won"]], [["bet", 1], ["settle", 20, "won"]]);
    return [r.was.n === 0 && r.now.n === 1 && r.now.profit === 140.45 && r.e.status === "used" && r.marks === "won,won,won" && /1 updated/.test(r.said), r.said + " " + JSON.stringify(r.now)];
  });
  await step("TWO DIFFERENT BETS ON ONE OFFER: the one here is kept, and it is said on the page, with the offer after a reload, and once however often it is restored", async () => {
    const r = await phones([["bet", 1], ["settle", 20, "lost"]], [["bet", 2, 160], ["settle", 30, "won"]]), p = r.p, twice = await r.again();
    const log = (await book(p)).entries[0].log.filter((l) => /Restore/.test(l.what)); await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(300); await goRoute(p, "#/offer");
    await opened(p); const j = await say(p, "journal");
    return [alike(r.was, r.now) && r.now.profit === -25 && /0 updated, 1 already here\. 1 offer did not agree with the file: what was here is kept/.test(r.said) && twice === r.said && log.length === 1 && /When you restored a file, the file has another bet on it, \$25\.00 at 4\.75 to get back \$160\.00, won\./.test(j), r.said + " " + JSON.stringify([r.now, log])];
  });
  await step("  the same bet: a result fills a blank, and never replaces one", async () => {
    const a = await phones([["bet", 1], ["marks", 30, "won"]], [["bet", 1], ["settle", 20, "won"]]), b = await phones([["bet", 1], ["settle", 20, "won"]], [["bet", 1], ["settle", 30, "refunded"]]), c = await phones([["bet", 1], ["settle", 20, "won"]], [["bet", 1], ["settle", 20, "won"], ["settle", 30, null]]);
    return [a.now.profit === 140.45 && !/did not agree/.test(a.said) && alike(b.was, b.now) && b.now.profit === 140.45 && /did not agree/.test(b.said) && /the file has the bet as refunded, not won/.test(JSON.stringify(b.e.log)) && alike(c.was, c.now), [a.said, b.said, c.said].join(" | ")];
  });
  await step("  amounts off a slip beat amounts worked out here, whichever is newer; and passed on later there does not unbet it here", async () => {
    const a = await phones([["bet", 1]], [["bet", 9, 165.63, false]]), b = await phones([["bet", 9, 165.63, false]], [["bet", 1]]), c = await phones([["bet", 1], ["settle", 20, "won"]], [["pass", 9]]), d = await phones([["pass", 1], ["undo", 2], ["bet", 3]], [["pass", 1]]);
    return [[a, b].every((r) => r.e.actual.confirmed && r.e.actual.payout === 165.45) && c.e.status === "used" && alike(c.was, c.now) && /did not agree/.test(c.said) && d.e.status === "used" && !/did not agree/.test(d.said), [a, b, c, d].map((r) => r.e.status + "/" + (r.e.actual && r.e.actual.payout) + " " + r.said).join(" | ")];
  });

  // ---- 4. which comparison counts
  const same = async (p, side) => { await p.click((await listed(p, fx, side)) + " .of-same"); await p.waitForTimeout(80); };
  const DONE = '[data-of="finish"]', finish = async (p) => { if (await p.$(DONE)) await p.click(DONE); await p.waitForTimeout(80); };
  const typed = async (sides, terms) => { const p = await at({ at: evening }); await enter(p, Object.assign({ boost: "50", stake: "25", min: "2", max: "2" }, terms)); for (const s of sides) await same(p, s); return p; };
  await step("THE ORDER GAMES ARE TYPED IN DOES NOT CHOOSE THE TICKET: HOU, LAL, STAN, LIB counts STAN + LIB at $5.73, as STAN, LIB, HOU, LAL does", async () => {
    const out = [];
    for (const order of [["HOU", "LAL", "STAN", "LIB"], ["STAN", "LIB", "HOU", "LAL"]]) { const p = await typed(order); await finish(p); const e = (await book(p)).entries[0]; out.push(names(e.suggestion) + " " + (e.suggestion.best ? e.suggestion.best.ev.toFixed(2) : "") + " " + e.suggestion.from + "/" + e.suggestion.of); }
    return [out[0] === out[1] && out[0] === "LIB+STAN 5.73 4/18", out.join(" | ")];
  });
  await step("BEFORE DONE IT IS A PREVIEW: counted for nothing, said on the page and before the offer is closed, and an offer left like that is counted out loud", async () => {
    const p = await typed(["HOU", "LAL"]), e = (await book(p)).entries[0], g = await say(p, "games"), s = await say(p, "slip");
    await p.click('[data-of="declined"]'); await p.waitForTimeout(100); await p.clock.setFixedTime(later(40 * 60)); await wake(p); await opened(p);
    const j = await say(p, "journal"), sum = await p.evaluate(() => SP.offerJournal.summary(Date.now()));
    return [e.suggestion.kind === "old" && names(e.latest) === "HOU+LAL" && /The answer below is a preview from 2 games\. Your journal counts nothing for this offer until you tap this/.test(g) && /You have not tapped Done entering prices\./.test(s) && sum.unfinished === 1 && sum.old === 0 && sum.paper.n + sum.unsettled === 0 &&
      /1 with prices typed and Done never tapped, so nothing is counted for it\./.test(j) && /Not finished, so nothing is counted\. .* The last preview, .*LAL −185 \+ HOU −250, expected \+\$4\.25\./.test(j) && !(await p.$('[data-of="mark"]')), g.slice(-300) + JSON.stringify([e.suggestion.kind, names(e.latest), sum.unfinished])];
  });
  await step("THAT PRICES WERE TYPED IS NOT FORGOTTEN WHEN NO TICKET FITTED: HOU and LAL at +180, left, picked up again and passed on. Still unfinished, and the old prices are not put back", async () => {
    const out = [];
    for (const way of ["resume", "reload"]) {
      const p = await typed(["HOU", "LAL"], { total: "+180" }), was = (await book(p)).entries[0];
      if (way === "resume") { await p.click('[data-of="new"]'); await opened(p); await p.click('[data-of="resume"]'); } else { await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(300); await goRoute(p, "#/offer"); }
      await p.waitForTimeout(100);
      const fresh = await p.$$eval('.of-game-state[data-state="ok"]', (n) => n.length), g = await say(p, "games"), s = await say(p, "slip"); await p.click('[data-of="declined"]'); await p.waitForTimeout(100);
      if (way === "reload") await opened(p); const j = await say(p, "journal"), sum = await p.evaluate(() => SP.offerJournal.summary(Date.now())), e = (await book(p)).entries[0];
      out.push([was.latest === null && fresh === 0 && !!e.began && e.began === was.began && sum.unfinished === 1 && sum.old === 0 && !(await p.$(DONE)) && /You typed prices for this offer, the first at 5:09 PM ET, and did not finish\. They are not kept/.test(g) && /You have not tapped Done entering prices\./.test(s) &&
        /1 with prices typed and Done never tapped/.test(j) && /Prices were typed, the first at 5:09 PM ET, and Done entering prices was never tapped\./.test(j) && !/no current prices were typed/.test(j), way + " " + JSON.stringify([fresh, e.began, sum.unfinished, sum.old]) + j.slice(-260)]);
    }
    return [out.every((x) => x[0]), out.map((x) => x[1]).join(" || ")];
  });
  await step("  it comes through an export and a restore, on an empty browser and onto a copy that never had it; and an offer nobody typed for is not one", async () => {
    const p = await at({ at: evening }); await enter(p, { boost: "50", stake: "25", min: "2", max: "2", total: "+180" }); const before = await p.evaluate(() => { const J = SP.offerJournal; return [J.summary(Date.now()).unfinished, J.summary(Date.now()).old, localStorage.getItem(J.KEY)]; });
    await same(p, "HOU"); const r = await p.evaluate((bare) => { const J = SP.offerJournal, now = Date.now(), file = J.exported(now), began = J.load().entries[0].began, out = []; [null, bare].forEach((had) => { if (had) localStorage.setItem(J.KEY, had); else localStorage.removeItem(J.KEY); const x = J.restore(file, now), s = J.summary(now); out.push(x.added, x.updated, s.unfinished, s.old, J.load().entries[0].began === began && !!began); }); const again = J.restore(file, now); return out.concat(again.same); }, before[2]);
    return [before[0] === 0 && before[1] === 1 && r.join() === "1,0,1,0,true,0,1,1,0,true,1", before.slice(0, 2).join() + " " + r.join()];
  });
  await step("DONE WAITS FOR EVERY GAME THAT WAS STARTED: one side missing, or a price over 15 minutes old", async () => {
    const p = await typed(["HOU", "LAL"]), off = () => p.$eval(DONE, (x) => x.disabled), a = await off(); await type(p, "HOU", ""); const b = await off(), g = await say(p, "games");
    await same(p, "HOU"); await p.clock.setFixedTime(later(12 * 60 + 5 + 14)); await same(p, "HOU"); const c = await off(); await p.clock.setFixedTime(later(12 * 60 + 5 + 16)); await wake(p); const d = await off(), h = await say(p, "games"); await same(p, "LAL"); const e = await off(); await finish(p);
    return [!a && b && /First finish HOU @ PHI: both sides, read in the last 15 minutes\./.test(g) && !c && d && /First finish DEN @ LAL/.test(h) && !e && names((await book(p)).entries[0].suggestion) === "HOU+LAL", [a, b, c, d, e].join()];
  });
  await step("  and counts what was on screen: a price typed that instant is shown first and counted on the next tap", async () => {
    const p = await typed(["HOU", "LAL", "STAN", "LIB"]);
    await p.evaluate((d) => { const x = document.querySelector('.of-side[data-side="STAN"] input'); x.value = "140"; x.dispatchEvent(new Event("input", { bubbles: true })); document.querySelector(d).click(); }, DONE); await p.waitForTimeout(80);
    const a = (await book(p)).entries[0].suggestion.kind; await finish(p); const s = (await book(p)).entries[0].suggestion;
    return [a === "old" && s.kind === "ticket" && s.by === "done" && names(s) !== "LIB+STAN", a + " " + names(s)];
  });
  await step("THE FIRST DONE IS THE ONE THAT COUNTS: more games after it change the screen and not the record, and nothing is counted once a game or the offer is over", async () => {
    const p = await typed(["HOU", "LAL"], { expires: "2026-12-23T19:00" }); await finish(p); const first = (await book(p)).entries[0].suggestion; await same(p, "STAN"); await same(p, "LIB");
    const e = (await book(p)).entries[0], t = await say(p, "results"), g = await say(p, "games"), again = !!(await p.$(DONE));
    const r = await p.evaluate(() => { const J = SP.offerJournal, e = J.load().entries[0], s = (at) => J.freeze(e.id, Object.assign({}, e.latest, { by: "done" }), Date.parse(at)); return [s("2026-12-24T00:01:00Z"), s("2026-12-24T00:31:00Z"), JSON.stringify(J.get(e.id).suggestion) === JSON.stringify(e.suggestion)]; });
    const q = await typed(["HOU", "LAL"]), z = await q.evaluate(() => { const J = SP.offerJournal, e = J.load().entries[0]; return [J.freeze(e.id, Object.assign({}, e.latest, { by: "done" }), Date.parse("2026-12-24T00:31:00Z")), J.get(e.id).suggestion.kind]; });
    return [names(first) === "HOU+LAL" && first.by === "done" && alike(e.suggestion, first) && names(e.latest) === "LIB+STAN" && !again && /Done at 5:09 PM ET, from 2 games\./.test(g) && /This newer one is kept beside it and not counted\./.test(t) && r.join() === "false,false,true" && z.join() === "false,old", [names(first), names(e.latest), again, r, z].join(" ")];
  });
  await step("NOTHING FITS IS AN ANSWER TOO: after Done it stays, and a ticket found later is not counted in its place", async () => {
    const p = await typed(["HOU", "LAL"], { total: "+180" }); const early = (await book(p)).entries[0].suggestion.kind; await finish(p); const a = (await book(p)).entries[0]; await same(p, "STAN"); await same(p, "LIB"); const b = (await book(p)).entries[0], t = await say(p, "results"), s = await p.evaluate(() => SP.offerJournal.summary(Date.now()));
    return [early === "old" && a.suggestion.kind === "none" && a.suggestion.by === "done" && /None of the 2 games you priced/.test(a.suggestion.why) && alike(a.suggestion, b.suggestion) && names(b.latest) === "LIB+STAN" && /when no ticket was found\. This newer answer is kept beside it and not counted\./.test(t) && s.none === 1 && s.unfinished === 0 && s.unsettled === 0, JSON.stringify([early, a.suggestion.kind, b.suggestion.kind, names(b.latest), s.none])];
  });
  await step("THE MORNING'S INDEPENDENT ANSWER STILL COUNTS BY ITSELF, with no tap, and prices typed after it do not ask for one", async () => {
    const p = await at(); await enter(p, { boost: "50", stake: "25", min: "2", max: "2" }); const a = (await book(p)).entries[0].suggestion, quiet = !(await p.$(DONE)); await p.click('.of-game .of-same'); await p.waitForTimeout(80);
    const b = (await book(p)).entries[0].suggestion; return [a.kind === "ticket" && a.source === "market" && a.by === "page" && a.from === 12 && a.of === 19 && quiet && !(await p.$(DONE)) && alike(a, b) && !/have not tapped Done/.test(await say(p, "slip")), JSON.stringify([a.source, a.by, a.from, a.of])];
  });
  await step("  and a file cannot make a preview count", async () => {
    const p = await typed(["HOU", "LAL"]), r = await p.evaluate(() => { const J = SP.offerJournal, f = JSON.parse(J.exported(Date.now())); f.entries[0].id = "forged-1"; f.entries[0].suggestion = f.entries[0].latest; J.restore(JSON.stringify(f), Date.now()); const e = J.get("forged-1"); return [f.entries[0].suggestion.by, e.suggestion, J.summary(Date.now()).unsettled]; });
    return [r[0] === "preview" && r[1] === null && r[2] === 0, JSON.stringify(r).slice(0, 120)];
  });
  settled();
}

// NOTHING IN THE JOURNAL GOES MISSING (the independent review, 2026-12-27, backlog 77). Reading
// stopped at 2,000 offers and the next save wrote back what had been read, so number 2,001 was
// "saved" and then deleted, by an export too. Every offer here is made up, in a browser made for
// the check. "Full" is the browser's own limit and its own refusal, not a stand-in.
async function offerKeptChecks(browser, base) {
  const { open, say, enter, book, at, step, wake, later, settled } = offerSteps(browser, base);
  const KEY = "sp.offers.v1", T0 = Date.parse("2026-12-01T12:00:00Z"), iso = (ms) => new Date(ms).toISOString();
  const made = (i, more) => Object.assign({ id: "made-up-" + i, saved_at: iso(T0 + i * 1000), updated_at: iso(T0 + i * 1000), terms: { sports: [], day: null, boost: 0.5, stake: 10, min: 1, max: null, floor: null, total: null, maxStake: null, maxExtra: null, maxWin: null, expires: null },
    status: "declined", decided_at: null, suggestion: null, latest: null, began: null, results: {}, actual: null, log: [] }, more);
  const many = (n) => Array.from({ length: n }, (_, i) => made(i));
  const file = (entries) => JSON.stringify({ format: "sports-pulse-offers", version: 1, removed: 0, entries });
  const holding = (entries, o) => at(Object.assign({ store: { [KEY]: JSON.stringify({ entries, removed: 0, exported_at: null }) } }, o));
  const unfold = async (p) => { await p.evaluate(() => { document.querySelector(".of-journal").open = true; }); await p.waitForTimeout(120); };
  const restore = async (p, body) => { await p.setInputFiles("[data-of-file]", { name: "x.json", mimeType: "application/json", buffer: Buffer.from(body) }); await p.waitForTimeout(400); return p.$eval(".of-journal .of-said", (x) => x.textContent); };
  const save = async (p) => { const [f] = await Promise.all([p.waitForEvent("download"), p.click('[data-of="export"]')]); await p.waitForTimeout(150); return JSON.parse(fs.readFileSync(await f.path(), "utf8")); };
  const ids = (list) => list.map((e) => e.id).join(), alike = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  // Fills this origin's storage to the last character, less `spare`.
  const brim = (p, spare) => p.evaluate((spare) => {
    let lo = 0, hi = 8e6; localStorage.removeItem("filler");
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; try { localStorage.setItem("filler", "x".repeat(mid)); lo = mid; } catch (e) { hi = mid; } }
    localStorage.setItem("filler", "x".repeat(lo - spare)); return lo;
  }, spare || 0);
  const drain = (p) => p.evaluate(() => localStorage.removeItem("filler"));
  const TERMS = { boost: "50", stake: "25", min: "2" };
  const bet = (result) => ({ at: iso(T0 + 5e6), legs: [], dec: 3, stake: 10, payout: 40, confirmed: true, result, returned: null, settled_at: result && iso(T0 + 6e6) });
  const won = made(1, { status: "used", actual: bet("won") }), lost = made(1, { status: "used", actual: bet("lost") });
  // A second tab is this page again in a frame: its own copy of the journal's code on the same
  // storage. `refuse` makes one tab's saves fail, `shut` that many of its next reads.
  const tabs = async (entries) => {
    const p = await holding(entries, { init: () => {
      const set = Storage.prototype.setItem, get = Storage.prototype.getItem; window.refuse = false; window.shut = 0;
      Storage.prototype.setItem = function (k, v) { if (window.refuse && k === "sp.offers.v1") throw new Error("full"); return set.call(this, k, v); };
      Storage.prototype.getItem = function (k) { if (window.shut > 0 && k === "sp.offers.v1") { window.shut--; throw new Error("shut"); } return get.call(this, k); };
    } });
    await p.evaluate(() => new Promise((done) => { const f = document.createElement("iframe"); f.onload = () => { window.B = f.contentWindow.SP.offerJournal; window.A = SP.offerJournal; window.T = { boost: 0.5, stake: 10, min: 1, sports: [] }; done(); }; f.src = location.pathname; document.body.appendChild(f); }));
    return p;
  };

  await step("OFFER NUMBER 2,001 ENTERED ON THE PAGE STAYS: after its own save, the next one and a reload", async () => {
    const p = await holding(many(2000)); await enter(p, TERMS); await wake(p); await unfold(p);
    const one = await book(p), id = one.entries.map((e) => e.id).find((x) => !/^made-up/.test(x)), said = await say(p, "journal");
    await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(300); await goRoute(p, "#/offer"); await unfold(p);
    const got = await p.evaluate((id) => !!SP.offerJournal.get(id), id), after = await book(p), again = await say(p, "journal");
    return [id && one.entries.length === 2001 && got && after.entries.length === 2001 && after.entries.some((e) => e.id === id) && /2001 offers you entered/.test(said) && /2001 offers you entered/.test(again), JSON.stringify([id, one.entries.length, got, after.entries.length])];
  });
  await step("  on either side of the old limit: 1,999, 2,000, 2,001 and 5,000 stored, one more added, and every one still there after another save", async () => {
    const p = await at(), r = await p.evaluate(([all, KEY]) => {
      const J = SP.offerJournal, now = Date.parse("2026-12-23T10:04:00Z"), T = { boost: 0.5, stake: 10, min: 1, sports: [] };
      return [1999, 2000, 2001, 5000].map((n) => {
        localStorage.setItem(KEY, JSON.stringify({ entries: all.slice(0, n) }));
        const a = J.add(T, now), b = J.add(T, now + 1), held = JSON.parse(localStorage.getItem(KEY)).entries;
        return [n, !!J.get(a), !!J.get(b), J.load().entries.length - n, held.length - n, held[0].id === "made-up-0" && held[n - 1].id === "made-up-" + (n - 1), JSON.parse(J.exported(now)).entries.length - n].join(" ");
      });
    }, [many(5000), KEY]);
    return [r.every((x) => /^\d+ true true 2 2 true 2$/.test(x)), r.join(" | ")];
  });
  await step("ONE MORE RESTORED INTO 2,000 IS THERE AFTERWARDS, as the page says", async () => {
    const p = await holding(many(2000)); await unfold(p); const said = await restore(p, file([made(9000)]));
    const r = await p.evaluate(() => { const J = SP.offerJournal; J.reopen("made-up-1", Date.now()); return [!!J.get("made-up-9000"), J.load().entries.length]; }), n = (await book(p)).entries;
    return [said === "Restored: 1 added, 0 updated, 0 already here." && r[0] && r[1] === 2001 && n.length === 2001 && n[2000].id === "made-up-9000", said + " " + r + " " + n.length];
  });
  await step("A FILE OF 2,001 COMES IN WHOLE, and only what is not an offer is called unreadable", async () => {
    const p = await at(); await unfold(p); const a = await restore(p, file(many(2001))), n = (await book(p)).entries.length; await p.evaluate((k) => localStorage.removeItem(k), KEY);
    const mixed = many(2001); mixed.unshift({ id: "nonsense" }); mixed.splice(1500, 0, null); mixed.push(made(7000, { terms: { boost: -1 } }));
    const b = await restore(p, file(mixed)), after = (await book(p)).entries;
    return [a === "Restored: 2001 added, 0 updated, 0 already here." && n === 2001 && b === "Restored: 2001 added, 0 updated, 0 already here. 3 could not be read." && ids(after) === ids(many(2001)), a + " | " + b];
  });
  await step("A JOURNAL ALREADY PAST 2,000 IS READ, EXPORTED AND LEFT WHOLE: the file has all 2,503, and so has the browser once the export is done", async () => {
    const all = many(2503), p = await holding(all); await unfold(p); const said = await say(p, "journal"), out = await save(p), here = await book(p);
    const keys = Object.keys(out).sort().join();
    await p.evaluate((k) => localStorage.removeItem(k), KEY); const back = await restore(p, JSON.stringify(out)), round = await book(p), twice = await restore(p, JSON.stringify(out));
    return [/2503 offers you entered/.test(said) && alike(out.entries, all) && out.version === 1 && keys === "entries,exported_at,format,removed,version" && alike(here.entries, all) && !!here.exported_at &&
      back === "Restored: 2503 added, 0 updated, 0 already here." && alike(round.entries, all) && twice === "Restored: 0 added, 0 updated, 2503 already here.", [said.slice(0, 60), out.entries.length, here.entries.length, back, twice].join(" | ")];
  });
  await step("  and a restore still settles disagreements the same way out there: offer 2,400's own result is kept, 2,401's missing bet comes in", async () => {
    const mine = many(2500), its = many(2500); mine[2400] = made(2400, { status: "used", actual: bet("won") }); its[2400] = made(2400, { status: "used", actual: bet("lost") }); its[2401] = made(2401, { status: "used", actual: bet("won") });
    const p = await holding(mine); await unfold(p); const said = await restore(p, file(its)), e = (await book(p)).entries;
    return [/^Restored: 0 added, 1 updated, 2499 already here\. 1 offer did not agree with the file/.test(said) && e.length === 2500 && e[2400].actual.result === "won" && /the file has the bet as lost, not won/.test(e[2400].log.map((l) => l.what).join()) && e[2401].actual.result === "won", said];
  });
  await step("INSIDE ONE OFFER NOTHING IS CUT EITHER: 75 lines of its log, with an old disagreement first, 25 legs and 45 marks", async () => {
    const leg = (i) => ({ key: "nba:made-" + i + ":T" + i, game: "nba:made-" + i, sport: "nba", side: "T" + i, opponent: "U" + i, at_home: false, start: "2026-12-05T00:00:00Z", american: -110, other: -110, p: 0.5 });
    const legs = Array.from({ length: 25 }, (_, i) => leg(i)), results = {}; for (let i = 0; i < 45; i++) results["nba:made-" + i + ":T" + i] = "won";
    const full = made(1, { status: "used", results, actual: { at: iso(T0 + 5e6), legs, dec: 50, stake: 1, payout: 74.5, confirmed: true, result: null, returned: null, settled_at: null },
      log: Array.from({ length: 75 }, (_, i) => ({ at: iso(T0 + i), what: i ? "made-up line " + i : "Restore: the file has the bet as lost, not won" })) });
    const p = await holding([full]); await unfold(p); const out = await save(p), here = (await book(p)).entries[0], notes = await p.evaluate(() => SP.offerJournal.conflicts(SP.offerJournal.get("made-up-1")).length);
    return [alike(out.entries, [full]) && alike(here, full) && notes === 1, JSON.stringify([here.log.length, here.actual.legs.length, Object.keys(here.results).length, notes])];
  });
  await step("A STORED OFFER THIS VERSION CANNOT READ is said, counted nowhere, and still there after a save and in an export. One in a file is not let in", async () => {
    const odd = { id: "made-up-odd", saved_at: "later", note: "from another version" }, p = await holding([made(0), odd, made(1)]); await unfold(p);
    const said = await say(p, "journal"), out = await save(p); await p.evaluate(() => SP.offerJournal.reopen("made-up-1", Date.now())); const here = (await book(p)).entries;
    const back = await restore(p, file([made(5), { id: "from-a-file" }])), end = (await book(p)).entries;
    return [/1 saved offer could not be read by this version of the page\. It is kept as it is/.test(said) && /2 offers you entered/.test(said) && ids(out.entries) === "made-up-0,made-up-1,made-up-odd" && alike(here[2], odd) && /1 added.*1 could not be read/.test(back) && ids(end) === "made-up-0,made-up-1,made-up-5,made-up-odd", ids(end) + " | " + back];
  });

  await step("A FULL BROWSER IS NOT CALLED SAVED: what was stored is untouched, the page says so where he is looking, and an export has everything", async () => {
    const p = await holding(many(100)); await brim(p); const was = await p.evaluate((k) => localStorage.getItem(k), KEY); await enter(p, TERMS); await wake(p);
    const top = await say(p, "said"), kept = await p.evaluate((k) => localStorage.getItem(k), KEY);
    await p.$eval('[data-of="declined"]', (x) => x.click()); await p.waitForTimeout(150); const said = await p.$eval(".of-journal .of-said", (x) => x.textContent), out = await save(p), still = await p.evaluate((k) => localStorage.getItem(k), KEY);
    await drain(p); await p.evaluate(() => SP.offerJournal.reopen("made-up-1", Date.now())); await wake(p); const end = await book(p), quiet = await say(p, "said");
    return [/This browser would not save the journal\. Export it/.test(top) && kept === was && still === was && /^Not saved: /.test(said) && out.entries.length === 101 && out.entries[100].status === "declined" && end.entries.length === 101 && end.entries[100].status === "declined" && quiet === "",
      JSON.stringify([top, said, kept === was, out.entries.length, end.entries.length, quiet])];
  });
  await step("  nor one entered on the ticket: with no room the calculator is not put away, because the warning is in it", async () => {
    const panel = async (full) => { const p = await at(); if (full) await brim(p); await enterOffer(p, TERMS); return [await p.$eval(".pl-panel", (x) => x.open), full && /would not save/.test(await say(p, "said")), (await book(p)).entries.length].join(); };
    const a = await panel(false), b = await panel(true); return [a === "false,false,1" && b === "true,true,0", a + " | " + b];
  });
  await step("  room for the offer and not for its answer: that is said as well", async () => {
    const p = await at(); await brim(p, 700); await enter(p, TERMS); const e = (await book(p)).entries, top = await say(p, "said");
    return [e.length === 1 && e[0].suggestion === null && /This browser would not save the journal/.test(top), JSON.stringify([e.length, top])];
  });
  await step("  a restore with no room says it is on this page only. The stored journal is as it was, and an export has both", async () => {
    const p = await holding(many(50)); await brim(p, 400); await unfold(p); const was = await p.evaluate((k) => localStorage.getItem(k), KEY), said = await restore(p, file(many(60).slice(40)));
    const kept = await p.evaluate((k) => localStorage.getItem(k), KEY), out = await save(p); await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(300);
    return [said === "Not saved, on this page only: 10 added, 0 updated, 10 already here." && kept === was && ids(out.entries) === ids(many(60)) && ids((await book(p)).entries) === ids(many(50)), said + " | " + out.entries.length];
  });
  await step("  another tab's offer, saved while this one could not, is joined and not written over", async () => {
    const p = await holding(many(3)); await brim(p); await enter(p, TERMS); await drain(p);
    await p.evaluate(([k, b]) => localStorage.setItem(k, b), [KEY, JSON.stringify({ entries: many(3).concat(made(8)), removed: 2, exported_at: null })]);
    await p.evaluate(() => SP.offerJournal.reopen("made-up-1", Date.now())); const b = await book(p);
    return [b.entries.length === 5 && b.entries.some((e) => e.id === "made-up-8") && b.entries.some((e) => !/^made-up/.test(e.id)) && b.entries.find((e) => e.id === "made-up-1").status === "open" && b.removed === 2, ids(b.entries) + " " + b.removed];
  });
  await step("A JOURNAL THAT CANNOT BE READ, WITH NO ROOM TO PUT IT ASIDE, is left where it is, and nothing is saved over it. With room it is put aside, and what was entered since is saved", async () => {
    const torn = JSON.stringify({ entries: many(300) }).slice(0, -2), p = await at({ store: { [KEY]: torn, filler: "x".repeat(51e5) } }); await enter(p, TERMS); await wake(p);
    const top = await say(p, "said"), held = await p.evaluate((k) => localStorage.getItem(k), KEY); await drain(p); await p.evaluate(() => SP.offerJournal.add({ boost: 0.5, stake: 10, min: 1, sports: [] }, Date.now()));
    const since = (await book(p)).entries.length, still = await p.evaluate(() => SP.offerJournal.unsaved()); await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(300);
    const aside = await p.evaluate(() => Object.keys(localStorage).filter((k) => /unread/.test(k)).map((k) => localStorage.getItem(k)));
    return [/no room to put it aside\. It was left as it is/.test(top) && held === torn && since === 2 && !still && (await book(p)).entries.length === 2 && aside.length === 1 && aside[0] === torn, JSON.stringify([top, held === torn, since, still, aside.length])];
  });
  await step("  nor one whose offers are not a list, which used to read as an empty journal. One with no count and no date is read as before", async () => {
    const odd = JSON.stringify({ entries: { a: made(1) }, removed: 0 }), p = await at({ store: { [KEY]: odd } }); await enter(p, TERMS); const top = await say(p, "said"), n = (await book(p)).entries.length;
    const aside = await p.evaluate(() => Object.keys(localStorage).filter((k) => /unread/.test(k)).map((k) => localStorage.getItem(k))), q = await at({ store: { [KEY]: JSON.stringify({ entries: many(2) }) } }); await unfold(q);
    return [/It was put aside, not deleted/.test(top) && n === 1 && aside.length === 1 && aside[0] === odd && /2 offers you entered/.test(await say(q, "journal")) && (await say(q, "said")) === "", JSON.stringify([top, n, aside.length])];
  });
  await step("  and one the browser would not open is not replaced by an empty one when it saves again", async () => {
    const p = await tabs(many(5)), r = await p.evaluate(() => { shut = 1; const a = A.add(T, Date.now()), out = [A.unsaved()]; shut = 9; const b = A.add(T, Date.now() + 1); out.push(A.unsaved(), A.trouble()); shut = 0; const c = A.add(T, Date.now() + 2); return out.concat(A.unsaved(), A.trouble(), [a, b, c].every((id) => A.get(id))); }), n = (await book(p)).entries;
    return [r[0] === false && r[1] === true && /would not open the saved journal/.test(r[2]) && r[3] === false && r[4] === null && r[5] && n.length === 8 && ids(n.slice(0, 5)) === ids(many(5)), JSON.stringify(r) + " " + n.length];
  });

  // ---- the second review (2026-12-27): a copy that could not be saved, and then grew old
  await step("AN UNSAVED COPY NEVER TAKES BACK WHAT ANOTHER TAB SAVED: a bet settled there as lost stays lost, its offer removed there stays removed", async () => {
    const p = await tabs([won, made(2), made(3)]), r = await p.evaluate(() => {
      const now = Date.now(); refuse = true; const id = A.add(T, now); refuse = false; B.settle("made-up-1", "lost", null, now + 1); B.remove("made-up-2", now + 2);
      const file = JSON.parse(A.exported(now + 3)); A.kept(now + 3); return { id, file: file.entries, trouble: A.trouble(), notes: A.conflicts(A.get("made-up-1")).length };
    }), b = await book(p), e = b.entries.find((x) => x.id === "made-up-1");
    return [e.actual.result === "lost" && b.entries.length === 3 && b.removed === 1 && b.entries.some((x) => x.id === r.id) && !b.entries.some((x) => x.id === "made-up-2") && alike(r.file.map((x) => x.id).sort(), b.entries.map((x) => x.id).sort()) && r.notes === 0 && r.trouble === null && !!b.exported_at, JSON.stringify([e.actual.result, b.entries.length, b.removed, r.notes, r.trouble])];
  });
  await step("  the same offer changed in both is not guessed at: the saved one stays, the page says so, its file is not called a backup, and restoring that says where they differ", async () => {
    const p = await tabs([made(1, { status: "used", actual: bet(null) }), made(2)]); await p.evaluate(() => { const now = Date.now(); refuse = true; A.settle("made-up-1", "won", null, now); window.id = A.add(T, now); refuse = false; B.settle("made-up-1", "lost", null, now + 1); });
    const was = await p.evaluate((k) => localStorage.getItem(k), KEY); await wake(p); await unfold(p); const top = await say(p, "said"), refused = await restore(p, file([made(9)]));
    const [f] = await Promise.all([p.waitForEvent("download"), p.click('[data-of="export"]')]); await p.waitForTimeout(150); const said = await p.$eval(".of-journal .of-said", (x) => x.textContent), body = fs.readFileSync(await f.path(), "utf8"), kept = await p.evaluate((k) => localStorage.getItem(k), KEY), id = await p.evaluate(() => window.id);
    await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(300); await goRoute(p, "#/offer"); await unfold(p); const back = await restore(p, body), b = (await book(p)).entries, e = b.find((x) => x.id === "made-up-1");
    return [/both changed the same offer\. The other tab’s change is the one saved/.test(top) && /^Nothing was restored\. This page and another tab/.test(refused) && kept === was && /^sports-pulse-offers-this-page-only-/.test(f.suggestedFilename()) && /not counted as an export/.test(said) && /^Restored: 1 added.*1 offer did not agree/.test(back) &&
      e.actual.result === "lost" && /the file has the bet as won, not lost/.test(e.log.map((l) => l.what).join()) && b.some((x) => x.id === id) && b.length === 3, JSON.stringify([top.slice(0, 50), refused.slice(0, 50), kept === was, f.suggestedFilename(), back, e.actual.result, b.length])];
  });
  await step("A READ THAT FAILS IS NOT A LOOK AT THE JOURNAL: after 1, 2 or 5 of them the other tab's saved offer is still there, and so is this one's", async () => {
    const out = [];
    for (const n of [1, 2, 5]) {
      const p = await tabs([made(1)]), r = await p.evaluate((n) => { const now = Date.now(); refuse = true; const a = A.add(T, now); refuse = false; const b = B.add(T, now + 1); shut = n; A.reopen(a, now + 2); A.exported(now + 3); A.kept(now + 3); shut = 0; A.exported(now + 4); A.kept(now + 4); return [a, b, A.trouble()]; }, n), e = (await book(p)).entries.map((x) => x.id);
      out.push(e.length === 3 && e.includes(r[0]) && e.includes(r[1]) && r[2] === null);
    }
    return [out.every(Boolean), out.join()];
  });
  await step("  a restore waits for it: with the journal shut nothing is restored and the page says so. Tried again, the result here is kept and the disagreement is said", async () => {
    const out = [];
    for (const n of [0, 1, 2, 5]) {
      const p = await tabs([won]), r = await p.evaluate(([n, f]) => { const now = Date.now(); shut = n; const one = A.restore(f, now); shut = 0; A.add(T, now + 1); const mid = JSON.parse(localStorage.getItem(A.KEY)).entries[0].actual.result, two = A.restore(f, now + 2); return [one.error || [one.added, one.conflicts, one.unsaved].join(), mid, [two.added, two.conflicts, two.unsaved].join()]; }, [n, file([lost])]);
      const e = (await book(p)).entries; out.push([n ? /^Nothing was restored\. This browser would not open the saved journal/.test(r[0]) : r[0] === "0,1,false", r[1] === "won", r[2] === "0,1,false", e.length === 2, e[0].actual.result === "won", /as lost, not won/.test(e[0].log.map((l) => l.what).join())].every(Boolean));
    }
    return [out.every(Boolean), out.join()];
  });
  await step("NO EMPTY FILE IS CALLED A BACKUP: with the journal shut the page exports nothing and says so. What is only on this page can still be taken out, under another name, and neither counts as an export", async () => {
    const p = await tabs(many(5)); await unfold(p); let got = 0; p.on("download", () => got++); await p.evaluate(() => { shut = 1; }); await p.click('[data-of="export"]'); await p.waitForTimeout(150);
    const said = await p.$eval(".of-journal .of-said", (x) => x.textContent), first = await book(p), direct = await p.evaluate(() => { shut = 1; const f = A.exported(Date.now()); A.kept(Date.now()); return f; }), none = got;
    await p.evaluate(() => { refuse = true; A.add(T, Date.now()); refuse = false; }); await wake(p); await p.evaluate(() => { shut = 1; }); const [f] = await Promise.all([p.waitForEvent("download"), p.click('[data-of="export"]')]); await p.waitForTimeout(150);
    const part = await p.$eval(".of-journal .of-said", (x) => x.textContent), second = await book(p), whole = await save(p), last = await book(p);
    return [/^Not exported: this browser would not open the saved journal/.test(said) && none === 0 && direct === null && alike(first.entries, many(5)) && first.exported_at === null && /this-page-only/.test(f.suggestedFilename()) && /not counted as an export/.test(part) && second.exported_at === null && whole.entries.length === 6 && last.entries.length === 6 && !!last.exported_at,
      JSON.stringify([said, none, direct, first.exported_at, f.suggestedFilename(), second.exported_at, whole.entries.length])];
  });
  await step("  and storage wiped while this page held an unsaved copy: that copy is the last one, and it is saved whole", async () => {
    const p = await tabs(many(4)); await p.evaluate((k) => { refuse = true; A.add(T, Date.now()); refuse = false; localStorage.removeItem(k); A.add(T, Date.now() + 1); }, KEY); const b = (await book(p)).entries;
    return [b.length === 6 && ids(b.slice(0, 4)) === ids(many(4)), String(b.length)];
  });
  settled();
}

// -------------------------------------------------------------- player logs
// The NBA player pages (web/insights/player-logs.js), on 117 real games built by the real
// nba_player_logs.py. What the page prints is held to a second count made here from the raw
// capture, which shares no code with the page or the builder. Cases the capture lacks (a
// number ESPN left out, two men with one name, a run of nights off) are made up, and say so.
const NBA_MARKETS = { pts: ["points"], reb: ["rebounds"], ast: ["assists"], pra: ["points", "rebounds", "assists"],
                      fg3: ["threePointFieldGoalsMade-threePointFieldGoalsAttempted"], stl: ["steals"], blk: ["blocks"] };
function nbaTruth(name) {
  const raw = JSON.parse(fs.readFileSync(path.join(__dirname, "nba_boxscores_fixture.json"), "utf8"));
  const at = {};
  raw.events.forEach((e) => { at[e.id] = Date.parse(e.date); });
  const games = [];
  Object.keys(raw.summaries).forEach((id) => raw.summaries[id].boxscore.players.forEach((b) =>
    b.statistics.forEach((g) => g.athletes.forEach((a) => {
      if (a.athlete.displayName !== name || a.didNotPlay) return;
      const by = {};
      g.keys.forEach((k, i) => { by[k] = Number(a.stats[i].split("-")[0]); });
      games.push({ at: at[id], club: b.team.abbreviation, by: by });
    }))));
  return games.sort((a, b) => a.at - b.at);
}
// The day is fixed: the logs end on Nov 10, and whether the page calls that late depends on
// today. It says nothing from July to September, so on the real clock this group failed then.
const LOGS_DAY = "2026-12-29T17:00:00Z";
async function openPlayers(browser, base, edit, opts, day) {
  const p = await newPage(browser, opts);
  await p.clock.setFixedTime(new Date(day || LOGS_DAY));
  const problems = collectProblems(p, base);
  await p.route("**/data.json*", (route) => {
    const data = JSON.parse(fs.readFileSync(path.join(WEB, "data.json"), "utf8"));
    data.generated_at = day || LOGS_DAY;
    data.insights.ui = { sport_labels: { nba: "NBA", cfb: "College Football" } };
    data.insights.players.push({ sport: "nba", name: "Luka Doncic", team: "LAL", pos: "G", pulse: { score: 100, label: "Scorching" }, signals: [] });
    return route.fulfill({ contentType: "application/json", body: JSON.stringify(data) });
  });
  if (edit) await p.route("**/nba_player_logs.json*", edit);
  await p.goto(base + "/index.html", { waitUntil: "domcontentloaded" });
  await p.waitForTimeout(150);
  await goRoute(p, "#/players");
  return { p, problems };
}
const pickNba = async (p) => { await p.click('[data-sport="nba"]'); await p.waitForSelector("#nlQuery"); };
const openPlayer = async (p, name) => { await p.fill("#nlQuery", name); await p.click(".nl-row"); await p.waitForSelector(".nl-page"); };

async function playerLogChecks(browser, base) {
  const { p, problems } = await openPlayers(browser, base);
  ok("another league has no search", (await p.$("#nlQuery")) === null);
  await pickNba(p);
  ok("the NBA has a search above its own list", await p.isVisible("#nlHot .pi-row") && /2026-27 regular season, through Nov 10/.test(await p.innerText(".nl-through")));
  ok("  which says later games are not in", /Later games are not in yet/.test(await p.innerText(".nl-through")));

  const names = () => p.$$eval("#nlFound .nl-name", (x) => x.map((n) => n.textContent));
  await p.fill("#nlQuery", "dončić");
  ok("an accent finds the plain spelling, and the leaders step aside", (await names()).join() === "Luka Doncic" && !(await p.isVisible("#nlHot")), (await names()).join());
  await p.fill("#nlQuery", "lakers");
  const lakers = await names();
  await p.fill("#nlQuery", "");
  await p.selectOption("#nlClub", "LAL");
  ok("a team is found by typing it and by the menu", lakers.length > 9 && (await names()).join() === lakers.join(), lakers.length + " players");
  await p.selectOption("#nlClub", "");
  await p.fill("#nlQuery", "zzz");
  ok("nobody found is said", /No NBA player matches/.test(await p.innerText("#nlFound")));

  // Every market, both sides, five thresholds and four windows, against the raw capture.
  let cells = 0;
  const wrong = [];
  for (const name of ["Luka Doncic", "Nique Clifford", "Pascal Siakam", "Ivica Zubac"]) {
    const truth = nbaTruth(name);
    await openPlayer(p, name);
    for (const m of Object.keys(NBA_MARKETS)) {
      await p.click('[data-nl-market="' + m + '"]');
      const vs = truth.map((g) => NBA_MARKETS[m].reduce((s, k) => s + g.by[k], 0));
      const mean = vs.reduce((a, b) => a + b, 0) / vs.length;
      if (Number(await p.inputValue("#nlLine")) !== Math.floor(mean) + 0.5) wrong.push(name + " " + m + " start");
      for (const side of ["over", "under"]) {
        await p.click('[data-nl-side="' + side + '"]');
        const drawn = await p.$$eval(".nl-near tbody tr", (trs) => trs.map((tr) => [].map.call(tr.children, (c) => c.textContent)));
        for (const row of drawn) {
          [5, 10, 20, 0].forEach((n, i) => {
            const w = n ? vs.slice(-n) : vs, hit = w.filter((v) => side === "over" ? v > Number(row[0]) : v < Number(row[0])).length;
            cells++;
            if (row[i + 1] !== hit + "/" + w.length) wrong.push([name, m, side, row[0], n, row[i + 1], hit + "/" + w.length].join(" "));
          });
        }
      }
    }
    await p.click("[data-nl-back]");
    await p.waitForSelector("#nlQuery");
  }
  ok("every count equals one made from the raw box scores", !wrong.length && cells === 1120, wrong.slice(0, 3).join("; ") || cells + " counts");

  // A night off is listed and not counted; a trade is one player with two clubs.
  await openPlayer(p, "Pascal Siakam");
  const siakam = await p.innerText(".nl-page");
  ok("a night off is in the log and in no count", /Nov 2\s+\S+( \S+)?\s+Did not play/.test(siakam) && siakam.includes(nbaTruth("Pascal Siakam").length + " played · 1 did not play"));
  ok("fewer than 20 games is said", /Only \d+ games played, so/.test(siakam));
  await p.goBack();
  ok("the phone's own back returns to the search as it was", await p.inputValue("#nlQuery") === "Pascal Siakam" && await p.isVisible(".nl-row"));
  await openPlayer(p, "Nique Clifford");
  const cliff = await p.innerText(".nl-page");
  ok("a trade is one player: both clubs' games, and where he moved", /Joined OKC from SAC/.test(cliff) && /With SAC\s+\d\/6/.test(cliff) && /With OKC\s+\d\/1/.test(cliff) && /Oklahoma City Thunder/.test(cliff));

  // The threshold: steps, typing, a whole number, nonsense.
  await p.click("[data-nl-back]");
  await openPlayer(p, "Luka Doncic");
  await p.click('[data-nl-market="pts"]');
  await p.click('[data-nl-side="over"]');
  const start = Number(await p.inputValue("#nlLine"));
  await p.click('[data-nl-step="1"]');
  ok("plus raises it by one", Number(await p.inputValue("#nlLine")) === start + 1);
  const type = async (v) => { await p.fill("#nlLine", v); await p.press("#nlLine", "Enter"); await p.waitForTimeout(60); return p.inputValue("#nlLine"); };
  const pts = nbaTruth("Luka Doncic").map((g) => g.by.points);
  const season = () => p.innerText('[data-window="0"] b');
  ok("a whole number can be typed", await type("40") === "40");
  const over = await season();
  await p.click('[data-nl-side="under"]');
  const under = await season(), n = pts.length;
  ok("a game that lands on it is neither over nor under, and is said", over === pts.filter((v) => v > 40).length + "/" + n && under === pts.filter((v) => v < 40).length + "/" + n &&
     pts.includes(40) && /landed on exactly 40/.test(await p.innerText(".nl-page")), over + " " + under);
  ok("what is not a number puts the old one back", await type("abc") === "40" && await type("") === "40");
  await type("0");
  ok("it stops at 0.5", await p.inputValue("#nlLine") === "0.5" && await p.isDisabled('[data-nl-step="-1"]'));
  await p.click('.nl-near tbody tr:nth-child(3) button');
  ok("a nearby threshold can be tapped", await p.inputValue("#nlLine") === "2.5");
  ok("streaks are explained only when asked", !(await p.$(".nl-streak-note")) && (await p.click("[data-nl-info]"), await p.isVisible(".nl-streak-note")));
  const words = await p.innerText(".nl-page");
  ok("it says past games, and never a price, a chance or a projection", /not a prediction/.test(words) && !/odds|price|sportsbook|DraftKings|projected|expected|chance|matchup|\bbet\b/i.test(words));

  // Small and large phones, and the size of what is tapped.
  const tight = [];
  for (const w of [320, 390, 430]) {
    await p.setViewportSize({ width: w, height: 800 });
    await p.click('[data-nl-market="pra"]');
    if (await p.evaluate(() => document.documentElement.scrollWidth > innerWidth)) tight.push(w + " scrolls sideways");
    tight.push(...await p.$$eval(".nl-page button, #nlLine", (els) => els.filter((e) => e.getBoundingClientRect().height < 40).map((e) => e.textContent + " is short")));
  }
  ok("no sideways scroll at 320, 390 and 430, and nothing too small to tap", !tight.length, tight.join("; "));

  // From a leader's card.
  await p.click("[data-nl-back]");
  await p.fill("#nlQuery", "");
  await p.click('#nlHot .pi-row:has-text("Luka Doncic")');
  await p.click("#nlHot [data-nl-open]");
  ok("a leader's card opens the same page", /Luka Doncic/.test(await p.innerText(".nl-id")));
  await goRoute(p, "#/games");
  await goRoute(p, "#/players");
  ok("leaving the tab closes the page", !(await p.$(".nl-page")) && await p.isVisible("#nlQuery"));
  ok("no console errors or 4xx", problems.length === 0, problems.join("; ") || "clean");

  // MADE UP: what the capture has no example of.
  const made = await p.evaluate(() => {
    const M = SP.playerLogs.math, pts = M.MARKETS[0], pra = M.MARKETS[3];
    const row = (id, v, ast) => [id, 0, 10, v, 1, ast === undefined ? 1 : ast, 0, 0, 0];
    const game = (i, h, a, hr, ar) => ({ id: String(i), d: "2026-11-0" + i, h: h, a: a, s: [1, 1], rows: { h: hr, a: ar } });
    const model = M.build({
      season: 2027, through: "2026-11-09", fields: ["id", "started", "min", "pts", "reb", "ast", "fg3", "stl", "blk"], missing: [],
      teams: { AAA: { name: "Alpha" }, BBB: { name: "Beta" } }, players: { 1: ["Sam O'Neal-Jones Jr.", "G"], 2: ["Sam O'Neal-Jones Jr.", "C"], 3: ["Never Plays", "F"] },
      games: [game(1, "AAA", "BBB", [row("1", 5), ["3"]], [row("2", 50)]), game(2, "AAA", "BBB", [row("1", 6, null)], []),
              game(3, "BBB", "AAA", [], [["1"]]), game(4, "AAA", "BBB", [], []), game(5, "AAA", "BBB", [row("", 9)], []),
              game(6, "AAA", "BBB", [row("1", 0)], []), game(7, "AAA", "BBB", [], [row("1", 7)]), game(8, "AAA", "BBB", [], [])],
    });
    const one = model.players[1], ks = (id) => model.players[id].rows.map((r) => r.kind);
    return {
      lines: M.logLines(model.players[3].rows).map((x) => x.rows.length).join() + " " + M.logLines(one.rows).map((x) => x.rows.length).join(), kinds: ks(1), clubs: one.clubs, since: one.since, never: [model.players[3].played.length, ks(3).length],
      same: M.search(model, "oneal jones", "").map((p) => p.id).sort(), pts2: M.average(model.players[2].played, pts),
      pra: M.tally(one.played, pra, 6.5, "over"), pts: M.tally(one.played, pts, 5, "over"),
      zero: M.tally(one.played, pts, 0.5, "under").hit, streak: M.streaks(one.rows, pts, 4.5, "over"),
      cut: M.streaks(one.rows.slice(0, 2), pra, 6.5, "over"), rate: M.per36(one.played, pts),
      read: ["7", "7.5", "7,5", "7.3", ".", "-3", "1e2", "999", "0"].map(M.readLine), near: [M.near(0.5), M.near(1), M.near(7.5)],
    };
  });
  ok("nights off, games he is not in, a line with no name and a trade are told apart (made up)",
     made.kinds.join() === "played,played,dnp,absent,unclear,played,played,absent" && made.clubs.join() === "AAA,BBB" && made.since === 1, made.kinds.join());
  ok("three nights off in a row are one line, and an unclear one keeps its own", made.lines === "4,1,3 1,1,1,1,1,1,1,1", made.lines);
  ok("two men with one name stay two men", made.same.join() === "1,2" && made.pts2 === 50);
  ok("a man who never played has no games to count", made.never[0] === 0 && made.never[1] === 8, made.never.join());
  ok("a number ESPN left out leaves the sample, only where it is needed", made.pra.games === 3 && made.pra.missing === 1 && made.pts.games === 4 && made.pts.missing === 0, JSON.stringify(made.pra));
  ok("a zero is an under", made.zero === 1);
  ok("streaks: the run now, the longest, and none across a missing number", made.streak.way === "over" && made.streak.now === 1 && made.streak.longest === 2 && made.cut.way === null && made.cut.now === 0, JSON.stringify([made.streak, made.cut]));
  ok("per 36 is total over total", Math.abs(made.rate - 36 * 18 / 40) < 1e-9, String(made.rate));
  ok("thresholds read as typed, or not at all", JSON.stringify(made.read) === "[7,7.5,7.5,7.5,null,null,null,199.5,0.5]", JSON.stringify(made.read));
  ok("nearby thresholds never go under 0.5", JSON.stringify(made.near) === "[[0.5,1.5,2.5,3.5,4.5],[1,2,3,4,5],[5.5,6.5,7.5,8.5,9.5]]", JSON.stringify(made.near));

  // The file is not there: the tab still works, and trying again is offered.
  let down = true;
  const q = (await openPlayers(browser, base, (route) => down ? route.fulfill({ status: 404, body: "" }) : route.continue())).p;
  await q.click('[data-sport="nba"]');
  await q.waitForSelector("[data-nl-retry]");
  ok("no file: search is said to be off and the leaders stay", /search is off/.test(await q.innerText(".nl-search")) && await q.isVisible("#nlHot .pi-row"));
  down = false;
  await q.click("[data-nl-retry]");
  await q.waitForSelector("#nlQuery");
  ok("  and trying again brings it back", await q.isVisible("#nlQuery"));
  await q.close();

  // Summer: the same old file is not called late.
  const summer = (await openPlayers(browser, base, null, null, "2027-08-10T17:00:00Z")).p;
  await pickNba(summer);
  ok("in the off-season the last game day is not called late", !/not in yet/.test(await summer.innerText(".nl-through")));
  await summer.close();

  // MADE UP, after the review of PR 113: Michael Porter Jr.'s assists, over 1.5, with the game
  // two back gone. He is on 2 straight and 3 is his best; with that game unread the page said
  // 5 and 5. Each case is his season with one game known, unread, nameless, or a night off.
  const gap = await p.evaluate(() => {
    const M = SP.playerLogs.math, ast = M.MARKETS[2], day = (i) => "2026-11-" + String(i).padStart(2, "0");
    const row = (id, v) => [id, 0, 30, 9, 1, v, 0, 0, 0];
    const season = (vs, how, extra) => {
      const games = [], missing = [];
      vs.forEach((v, i) => {
        const g = { id: "g" + i, d: day(i + 1), h: "AAA", a: "BBB" }, k = how[i];
        if (k === "unread") { missing.push(g); return; }
        const his = k === "nameless" ? row("", v) : k === "dnp" ? ["1"] : k === "absent" ? null : row("1", v);
        games.push(Object.assign({ s: [1, 1], rows: { h: [row("2", 2)].concat(his ? [his] : []), a: [row("3", 2)] } }, g));
      });
      const more = extra || {};
      return M.build({ season: 2027, through: day(20), fields: ["id", "started", "min", "pts", "reb", "ast", "fg3", "stl", "blk"],
        teams: { AAA: { name: "Alpha" }, BBB: { name: "Beta" }, CCC: { name: "Gamma" }, DDD: { name: "Delta" } }, players: { 1: ["One", "G"], 2: ["Two", "G"], 3: ["Three", "G"], 4: ["Four", "G"] },
        missing: missing.concat(more.missing || []), games: games.concat(more.games || []) });
    };
    const say = (model, id) => {
      const pl = model.players[id], s = M.streaks(pl.rows, ast, 1.5, "over"), five = M.tally(M.last(pl.played, 5), ast, 1.5, "over");
      return [five.hit + "/" + five.games, s.way, s.now, s.more, s.longest, s.most, [5, 10, 0].map((n) => M.unsure(pl.rows, n)).join("")].join(" ");
    };
    const vs = [0, 3, 2, 4, 1, 2, 5], at = (k) => say(season(vs, { 4: k }), 1);
    const later = [0, 3, 1, 2, 5, 4, 1, 6];
    const other = { h: "CCC", a: "DDD", rows: { h: [row("4", 2)], a: [] }, s: [1, 1] };
    // Traded after g2: a game of the new club's between the two listings may have been his first there.
    const moved = (club) => say(season([2, 2, 2], {}, { missing: [{ id: "m", d: day(5), h: club, a: "XXX" }],
      games: [Object.assign({}, other, { id: "x", d: day(7), rows: { h: [row("1", 2)], a: [] } })] }), 1);
    return {
      known: at(), unread: at("unread"), nameless: at("nameless"), dnp: at("dnp"), absent: at("absent"),
      latest: say(season(vs, { 6: "unread" }), 1), first: say(season([2, 2, 2], { 0: "unread" }), 1),
      old: say(season(later, { 2: "unread" }), 1), small: say(season([0, 2, 2, 2, 2, 0, 1, 0, 2], { 6: "unread" }), 1),
      mate: say(season(vs, { 4: "nameless" }), 2), opponent: say(season(vs, { 4: "nameless" }), 3),
      elsewhere: say(season(vs, { 4: "unread" }, { games: [Object.assign({}, other, { id: "x", d: day(1) }), Object.assign({}, other, { id: "y", d: day(9) })] }), 4),
      moved: moved("CCC"), movedOther: moved("DDD"),
    };
  });
  const same = (k, want) => gap[k] === want;
  ok("a game known to have missed ends the streak, and nothing is qualified", same("known", "4/5 over 2 false 3 3 falsefalsefalse"), gap.known);
  ok("unread, it still ends it: at least 2 and at least 3, and Last 5 is only what is on file", same("unread", "5/5 over 2 true 3 6 truetruetrue"), gap.unread);
  ok("  and the same when his line has no name", same("nameless", gap.unread), gap.nameless);
  ok("a night off, listed or not, joins the games either side of it as before", same("dnp", "5/5 over 5 false 5 5 falsefalsefalse") && same("absent", gap.dnp), gap.dnp + " | " + gap.absent);
  ok("the latest game unread: no streak now", same("latest", "4/5  0 false 3 3 truetruetrue"), gap.latest);
  ok("the season's first game unread: at least", same("first", "2/2 over 2 true 2 3 truetruetrue"), gap.first);
  ok("an unread game older than five played leaves Last 5 exact", / falsetruetrue$/.test(gap.old), gap.old);
  ok("a best run no unread game could beat stays exact", / 4 4 truetruetrue$/.test(gap.small), gap.small);
  ok("a team-mate who is in that box score, his opponents and other clubs are not touched",
     [gap.mate, gap.opponent, gap.elsewhere].every((x) => / false (\d+) \1 falsefalsefalse$/.test(x)), [gap.mate, gap.opponent, gap.elsewhere].join(" | "));
  ok("across a trade the new club's unread game counts against him, another club's does not",
     same("moved", "4/4 over 1 true 3 5 truetruetrue") && same("movedOther", "4/4 over 4 false 4 4 falsefalsefalse"), gap.moved + " | " + gap.movedOther);
  await p.close();

  // The page itself, on the real capture: the same LAL game unread, then with his name gone.
  const all = nbaTruth("Luka Doncic");
  for (const how of ["unread", "nameless"]) {
    const { p: r, problems: bad } = await openPlayers(browser, base, (route) => {
      const data = JSON.parse(fs.readFileSync(path.join(WEB, "nba_player_logs.json"), "utf8"));
      const id = Object.keys(data.players).find((k) => data.players[k][0] === "Luka Doncic");
      const his = data.games.filter((g) => ["h", "a"].some((s) => g.rows[s].some((x) => x[0] === id && x.length > 1)));
      const g = his[his.length - 3];
      if (how === "unread") {
        data.missing = [{ id: g.id, d: g.d, h: g.h, a: g.a, why: "test" }];
        data.games = data.games.filter((x) => x !== g);
      } else ["h", "a"].forEach((s) => g.rows[s].forEach((x) => { if (x[0] === id) x[0] = ""; }));
      return route.fulfill({ contentType: "application/json", body: JSON.stringify(data) });
    }, { viewport: { width: 320, height: 800 } });
    await pickNba(r);
    const said = await r.innerText(".nl-through");
    await openPlayer(r, "Luka Doncic");
    await r.fill("#nlLine", "0.5"); await r.press("#nlLine", "Enter"); await r.waitForTimeout(60);
    const text = (await r.innerText(".nl-page")).replace(/\s+/g, " ");
    const why = how === "unread" ? /1 game by LAL could not be read\. It may include an appearance by Luka Doncic/ : /1 LAL box score has a line with no name\. It may include an appearance by Luka Doncic/;
    ok(how + ": the page says why, qualifies its windows and says at least",
       (how !== "unread" || /1 game could not be read and is left out/.test(said)) && why.test(text) &&
       /Last 5 on file 5\/5/.test(text) && text.includes("Season on file " + (all.length - 1) + "/" + (all.length - 1)) &&
       /Over 0\.5 in at least 2 straight/.test(text) && text.includes("At least " + (all.length - 3) + " games"), text.slice(0, 420));
    ok("  it fits 320 points, with no errors", !(await r.evaluate(() => document.documentElement.scrollWidth > innerWidth)) && !bad.length, bad.join("; "));
    await r.close();
  }
}

// ------------------------------------------------------------------- ticket
// The reader's own SGPx ticket (web/insights/ticket.js, build.js). EVERY PLAYER, CLUB, GAME, LINE,
// PRICE AND OFFER HERE IS MADE UP. The dollar answers are worked by hand in the comments, never
// taken from the code under test.
const TICKET_NOW = "2026-12-29T23:00:00Z";                       // 6:00 PM Eastern
const TICKET_TIP = { a: "2026-12-30T00:30:00Z", b: "2026-12-30T03:00:00Z" };
function ticketLogs() {
  const games = [], n = (i, k, m) => 1 + ((i * k) % m);
  for (let i = 0; i < 12; i++) {
    const d = "2026-12-" + String(5 + 2 * i).padStart(2, "0");
    games.push({ id: "g" + i, d, h: i % 2 ? "HBR" : "RVL", a: i % 2 ? "RVL" : "HBR", s: [1, 1], rows: { [i % 2 ? "h" : "a"]: [["1", 1, 33, 14 + n(i, 5, 9), 4, 2 + n(i, 3, 7), 2, 1, 0], ["2", 1, 34, 15 + n(i, 7, 11), 6, 3, 3, 1, 1]], [i % 2 ? "a" : "h"]: [["5", 1, 30, 11, 5, 4, 1, 0, 0]] } });
    games.push({ id: "k" + i, d, h: "SUM", a: "CAP", s: [1, 1], rows: { h: i < 10 ? [["4", 1, 25, 9, 2, 5, 1, 1, 0]] : [], a: [["3", 1, 31, 12, 9, 1, 0, 0, 2]] } });
  }
  return { season: 2027, through: "2026-12-28", source: "made up", fields: ["id", "started", "min", "pts", "reb", "ast", "fg3", "stl", "blk"], missing: [], games,
           teams: { HBR: { name: "Harbor" }, RVL: { name: "Riverline" }, CAP: { name: "Capital" }, SUM: { name: "Summit" }, OFF: { name: "Nobody" } },
           players: { 1: ["Theo Marsh", "G"], 2: ["Ivo Lang", "F"], 3: ["Cole Adair", "C"], 4: ["Dov Ames", "G"], 5: ["Sten Okoye", "G"] } };
}
function ticketData(edit) {
  const data = JSON.parse(fs.readFileSync(path.join(WEB, "data.json"), "utf8"));
  const game = (id, start, away, home) => ({ id, sport: "nba", start_utc: start, home: { abbr: home, name: home }, away: { abbr: away, name: away } });
  data.generated_at = TICKET_NOW;
  data.insights.ui = { sport_labels: { nba: "NBA" } };
  data.insights.players.push({ sport: "nba", name: "Theo Marsh", team: "HBR", pos: "G", pulse: { score: 100, label: "Scorching" }, signals: [] });
  data.insights.games = [game("901", TICKET_TIP.a, "HBR", "RVL"), game("902", TICKET_TIP.b, "CAP", "SUM")];
  data.insights.games_failed = [];
  if (edit) edit(data);
  return JSON.stringify(data);
}
const ESPN_LIST = (rows, at) => ({ timestamp: at || TICKET_NOW, status: "success", injuries: [{ id: "1", displayName: "Made-up", injuries: rows.map(([name, id, status, date]) => ({
  status, date, type: { name: status === "Out" ? "INJURY_STATUS_OUT" : "INJURY_STATUS_DAYTODAY" }, athlete: { displayName: name, links: id ? [{ href: "https://www.espn.com/nba/player/_/id/" + id + "/x" }, { href: "sportscenter://x?uid=s:40~l:46~a:" + id }] : [] } })) }] });
async function openTicket(browser, base, opts, edit, first) {
  // Its own context, so that a second tab shares the storage, the clock and the made-up board.
  const tabs = await browser.newContext(Object.assign({ viewport: { width: 390, height: 844 } }, opts));
  const p = await newPage(tabs), problems = collectProblems(p, base);
  await p.clock.setFixedTime(new Date(TICKET_NOW));
  const now = { edit, tabs };
  await tabs.route("**/data.json*", (r) => r.fulfill({ contentType: "application/json", body: ticketData(now.edit) }));
  await tabs.route("**/nba_player_logs.json*", (r) => r.fulfill({ contentType: "application/json", body: JSON.stringify(now.logs) }));
  now.logs = ticketLogs(); now.hurt = ESPN_LIST([["Nobody Known", "999", "Out", "2026-12-29T20:00Z"]]);
  // ESPN's injury list, made up. Nothing here ever asks the real one.
  await tabs.route("**/site.api.espn.com/**", (r) => typeof now.hurt === "function" ? now.hurt(r) : r.fulfill({ contentType: "application/json", headers: { "access-control-allow-origin": "*" }, body: typeof now.hurt === "string" ? now.hurt : JSON.stringify(now.hurt) }));
  if (first) await first(now);
  await p.goto(base + "/index.html", { waitUntil: "domcontentloaded" });
  await p.waitForTimeout(200);
  return { p, problems, now };
}
// Ideas and the ticket have an address each, so the page follows a moment after the tap.
const tkShows = (p, view) => p.waitForFunction((v) => { const x = document.querySelector('[data-tk-view="' + v + '"]'); return x && !x.hidden && location.hash === (v === "ideas" ? "#/ideas" : "#/build"); }, view);
const toTicket = async (p) => { await p.click("#ticketBar"); await tkShows(p, "ticket"); };
const toIdeas = async (p) => { await p.click('.duo a[href="#/ideas"]'); await tkShows(p, "ideas"); };
const tkSay = (p, part) => p.$eval('[data-tk-part="' + part + '"]', (x) => x.innerText.replace(/\s+/g, " ").trim());
const tkDraft = (p) => p.evaluate(() => JSON.parse(localStorage.getItem("sp.ticket.draft.v1")));
const tkAt = async (p, iso) => { await p.clock.setFixedTime(new Date(iso)); await p.evaluate(() => document.dispatchEvent(new Event("visibilitychange"))); };
const tkType = (p, name, v) => p.fill('[data-tk-in="' + name + '"]', v);
const tkTap = (p, act, arg) => p.click('[data-tk="' + act + '"]' + (arg == null ? "" : '[data-arg="' + arg + '"]'));
const tkPlayers = async (p) => { await goRoute(p, "#/players"); if (!(await p.$("#nlQuery"))) await pickNba(p); };
// Marsh over 5.5 assists and Lang 20+ points in one game, CAP to win in another, from the pages.
async function tkFill(p) {
  await tkPlayers(p);
  await openPlayer(p, "Theo Marsh");
  await p.click('[data-nl-market="ast"]'); await p.fill("#nlLine", "5.5"); await p.press("#nlLine", "Enter"); await p.waitForTimeout(60);
  await p.click('[data-tk-add="over"]');
  await p.click("[data-nl-back]"); await p.waitForSelector("#nlQuery");
  await openPlayer(p, "Ivo Lang");
  await p.click('[data-nl-market="pts"]'); await p.fill("#nlLine", "19.5"); await p.press("#nlLine", "Enter"); await p.waitForTimeout(60);
  await p.click('[data-tk-add="atleast"]');
  await p.click("#ticketBar"); await p.waitForSelector(".tk");
  await tkTap(p, "teams"); await tkTap(p, "team", "902|CAP"); await tkTap(p, "teams");
}
const MARSH = "prop|901|1|ast|over|5.5", LANG = "prop|901|2|pts|atleast|20", CAP = "win|902|CAP";

async function ticketRuleChecks(browser, base) {
  const { p, problems } = await openTicket(browser, base);
  await goRoute(p, "#/build");
  const r = await p.evaluate(({ now, tip }) => {
    const T = SP.ticket, X = T.math, at = Date.parse(now), M = SP.offerMath;
    const prop = (stat, form, line, player, game) => ({ kind: "prop", game: game || "901", start: tip.a, home: "RVL", away: "HBR", club: "HBR", player: player || "1", name: "P" + (player || "1"), stat, form, line, price: "" });
    const win = (club, game) => ({ kind: "win", game: game || "902", start: tip.b, home: "SUM", away: "CAP", club, name: club, price: "" });
    const said = (list) => X.issues(list).map((x) => x.title + (x.stop ? "!" : "")).join();
    // Every pair of made-up lines against a count of every box score a player could have.
    const stats = ["pts", "reb", "ast", "pra", "fg3"], lines = [];
    stats.forEach((s) => ["over", "under"].forEach((f) => [0.5, 2, 4.5, 6].forEach((l) => lines.push(prop(s, f, l)))));
    lines.push(prop("fg3", "atleast", 3), prop("pts", "atleast", 9), prop("pra", "atleast", 7));
    const boxes = [];
    for (let three = 0; three <= 7; three++) for (let pts = 3 * three; pts <= 24; pts++) for (let reb = 0; reb <= 8; reb++) for (let ast = 0; ast <= 8; ast++) boxes.push({ pts, reb, ast, fg3: three, pra: pts + reb + ast });
    const hit = (s, b) => { const v = b[s.stat]; return s.form === "over" ? v > s.line : s.form === "under" ? v < s.line : v >= s.line; };
    const wrong = []; let pairs = 0;
    lines.forEach((a, i) => lines.forEach((b, j) => {
      if (j <= i) return;
      pairs++;
      const got = said([a, b]).split(",")[0], both = boxes.some((x) => hit(a, x) && hit(b, x)), only = boxes.some((x) => hit(a, x) && !hit(b, x)) && boxes.some((x) => hit(b, x) && !hit(a, x));
      const want = !both ? "Cannot win!" : !only ? "Adds nothing" : "";
      if (got !== want) wrong.push([X.words(a), X.words(b), got, want].join(" / "));
    }));
    const offer = (raw, unit, types) => ({ on: true, unit: unit || "", types: types || ["sgp", "sgpx", "parlay", "single"], raw });
    const two = [prop("ast", "over", 5.5), prop("pts", "atleast", 20, "2")], three = two.concat(win("CAP")), four = three.concat(prop("reb", "over", 3.5, "3", "902"));
    const fits = (list, raw, unit, types, am) => { const o = offer(raw, unit, types); return X.fit(list, am == null ? 410 : am, M.terms(Object.assign({ boost: "30", stake: "10" }, raw)), o, o.unit, [], at); };
    const draft = (list, extra) => Object.assign({ sels: list, quotes: [], typed: "+410", stake: "25", paid: "", offer: { on: false, unit: "", types: [], raw: {} }, cmp: { id: "", typed: "" }, note: "" }, extra);
    const quoted = (list, am, back) => ({ key: X.keyOf(list), american: am, at: at - (back || 0) });
    const boost = (raw, unit, types) => ({ offer: offer(Object.assign({ boost: "30" }, raw), unit, types) });
    const look = (extra, list) => T.look(draft(list || three, Object.assign({ quotes: [quoted(list || three, 410)] }, extra)), at);
    const cents = (x) => x && [x.payout, x.profit, x.extra].map((v) => Math.round(100 * v) / 100).join();
    const cmp = (list, id, a, b, extra, backA) => T.compare(draft(list, Object.assign({ typed: "+" + b, cmp: { id, typed: "x" }, quotes: [quoted(list.filter((s) => X.idOf(s) !== id), a, backA), quoted(list, b)] }, extra)), at);
    const rows = (c) => c.rows.map((x) => x.boost + " " + (x.never ? "never" : (100 * x.need).toFixed(1))).join();
    const LANG = X.idOf(two[1]), over20 = [prop("ast", "over", 5.5), prop("pts", "over", 20, "2"), win("CAP")];
    return {
      wrong, pairs,
      three: said([prop("fg3", "atleast", 5), prop("pts", "under", 14.5)]), teams: said([win("CAP"), win("SUM")]), apart: said([prop("pts", "over", 20), prop("pts", "under", 10, "2")]),
      gap: said([prop("pts", "over", 19.5), prop("pts", "atleast", 20)]) + "|" + said([prop("pts", "over", 20), prop("pts", "atleast", 20)]),
      words: [prop("pts", "over", 20), prop("pts", "over", 19.5), prop("pts", "atleast", 20)].map((s) => X.words(s) + " " + X.wins(s)[0] + " " + X.canPush(s)).join("; "),
      ids: new Set([prop("pts", "over", 20), prop("pts", "over", 19.5), prop("pts", "atleast", 20)].map(X.idOf)).size,
      reform: [["over", 19.5, "atleast"], ["over", 20, "atleast"], ["atleast", 20, "over"], ["atleast", 20, "under"], ["under", 19.5, "over"]].map((x) => { const s = X.reform(prop("pts", x[0], x[1]), x[2]); return s.form + s.line; }).join(),
      counts: [two, three, four, [win("CAP")], [win("CAP"), win("RVL", "901")]].map((l) => { const c = X.counts(l); return [c.sel, c.groups, c.picks, c.type].join("/"); }).join(" "),
      legs: [["2", ""], ["3", ""], ["4", ""], ["3", "sel"], ["3", "picks"]].map((x) => fits(three, { min: x[0] }, x[1]).state).join(),
      most: [["3", ""], ["2", ""], ["1", ""], ["2", "picks"], ["2", "sel"]].map((x) => fits(three, { max: x[0] }, x[1]).state).join(),
      types: [fits(three, {}, "", []).state, fits(three, {}, "", ["sgp"]).state, fits(three, {}, "", ["sgpx"]).state].join(),
      total: [fits(three, { total: "+410" }).state, fits(three, { total: "+411" }).state].join(),
      floor: [["", "", ""], ["-110", "-120", "-600"], ["-600", "-120", "-110"], ["-110", "-120", "-500"]].map((ps) => fits(three.map((s, i) => Object.assign({}, s, { price: ps[i], priced: at })), { floor: "-500" }).state).join(),
      plain: cents(look().plain), boosted: cents(look(boost({})).boosted), extra: cents(look(boost({ maxExtra: "20" })).boosted), win: cents(look(boost({ maxWin: "110" })).boosted), under: cents(look(boost({ maxWin: "90" })).boosted),
      over: (() => { const k = look(boost({ maxStake: "10" })); return [k.tooMuch, k.boosted === undefined, k.fit === undefined, k.plain.stake].join(); })(),
      misfit: (() => { const k = look(boost({ min: "4" })); return [k.fit.state, k.boosted === undefined].join(); })(),
      slip: ["158.25", "127.50", "140.00", "20", "200"].map((v) => { const s = look(Object.assign({ paid: v }, boost({}))).slip; return s.bad ? "bad" : s.says; }).join(),
      noBoost: look({ paid: "127.50" }).slip.says, ended: (() => { const k = look(Object.assign({ paid: "158.25" }, boost({ expires: "2026-12-29T12:00:00Z" }))); return [k.over, k.boosted === undefined, k.slip === undefined].join(); })(),
      stops: [look({ quotes: [] }).stop, look({ quotes: [quoted(three, 410, 15 * 6e4)] }).stop, look({ quotes: [quoted(three, 410, 15 * 6e4 - 1)] }).stop, look({ stake: "" }).stop, look({}, [win("CAP"), win("SUM")]).stop, look({}, [Object.assign(prop("ast", "over", 5.5), { check: true })]).stop, look({ quotes: [quoted(two, 260)] }).stop].join(),
      a: rows(cmp(three, LANG, 210, 410)), b: rows(cmp(three, LANG, 210, 410, boost({ min: "3", maxExtra: "20" }, "sel"))), c: rows(cmp(three, LANG, 210, 410, boost({ min: "3", maxExtra: "20" }))),
      same: rows(cmp(three, LANG, 210, 410, boost({ min: "1" }))), only: rows(cmp(three, LANG, 210, 410, boost({ max: "2" }, "sel"))), unsaid: rows(cmp(four, X.idOf(four[3]), 410, 750, boost({}, "", []))),
      worse: rows(cmp(three, LANG, 410, 410)) + "|" + rows(cmp(three, LANG, 500, 410)),
      push: (() => { const c = cmp(over20, X.idOf(over20[2]), 210, 410); return c.rows.length + " " + c.push.length; })(), oldCmp: cmp(three, LANG, 210, 410, {}, 16 * 6e4).stop,
      cmpStake: (() => { const c = cmp(three, LANG, 210, 410, boost({})); return new Set([c.without.plain, c.with.plain, c.without.boosted, c.with.boosted].map((x) => x.stake)).size; })(),
      gone: T.compare(draft(three, { quotes: [quoted(three, 410)], cmp: { id: "nobody", typed: "+210" } }), at),
    };
  }, { now: TICKET_NOW, tip: TICKET_TIP });
  const is = (name, got, want) => ok(name, got === want, got === want ? got : got + " WANTED " + want);
  ok("one player's pairs: impossible, covered or neither, as every box score he could have says", !r.wrong.length && r.pairs > 800, r.wrong.slice(0, 3).join("; ") || r.pairs + " pairs");
  is("five threes are fifteen points", r.three, "Cannot win!");
  is("two teams in one game cannot both win, and two players are not one", r.teams + "|" + r.apart, "Cannot win!|");
  is("over 19.5 and 20+ cover each other; 20+ is covered by over 20", r.gap, "Adds nothing|Adds nothing");
  is("over 20, over 19.5 and 20+ stay three selections, and only over 20 can push", r.words + " " + r.ids, "Over 20 points 21 true; Over 19.5 points 20 false; 20+ points 20 false 3");
  is("changing the kind keeps the games it wins on", r.reform, "atleast20,atleast21,over19.5,under19.5,over19.5");
  is("selections, same-game groups and outer picks are three counts", r.counts, "2/1/1/sgp 3/1/2/sgpx 4/2/2/sgpx 1/0/1/single 2/0/2/parlay");
  is("N legs: fits both ways, neither way, or DraftKings says; and the offer's own words settle it", r.legs, "yes,check,no,yes,no");
  is("  the same for the most legs", r.most, "yes,check,no,yes,no");
  is("a type nobody stated is a question, one left out is a no", r.types, "check,no,yes");
  is("the shortest total is met by itself and missed by a point", r.total, "yes,no");
  is("each one's odds: asked for, a lone pick too short fails, inside a group it is a question", r.floor, "check,no,check,check");
  // $25 at +410 wins 102.50, so 127.50 back. 30% of 102.50 is 30.75: 158.25 back.
  is("$25 at +410", r.plain, "127.5,102.5,0");
  is("  with 30%", r.boosted, "158.25,133.25,30.75");
  is("  the boost held to $20", r.extra, "147.5,122.5,20");
  is("  all winnings held to $110, and to $90, under what it wins alone", r.win + "|" + r.under, "135,110,7.5|115,90,-12.5");
  is("a stake over the offer's limit is refused, never quietly lowered", r.over, "10,true,true,25");
  is("a ticket the offer does not take gets no boosted figure", r.misfit, "no,true");
  is("the slip's payout: boosted, not boosted, neither, under the stake, too much", r.slip, "boosted,plain,neither,bad,neither");
  is("  with no boost it is never called boosted, and once the offer ends it says nothing", r.noBoost + "|" + r.ended, "plain|true,true,true");
  is("no total, one 15 minutes old, one just under, no stake, an impossible ticket, our own line, another ticket's total", r.stops, "total,old,,stake,impossible,lines,total");
  // Without Lang +210: $25 is 77.50 back. With him 127.50, or 147.50 boosted to its $20 limit.
  // 77.50/127.50 = 60.8%. 77.50/147.50 = 52.5%. Both boosted, 52.50 x 30% = 15.75: 93.25/147.50 = 63.2%.
  is("with and without, no boost: 60.8%", r.a, "00 60.8");
  is("  he brings the third leg the offer asks for: 60.8%, and 52.5% with its boost", r.b, "00 60.8,01 52.5");
  is("  legs not defined, so 2 picks may not count: the same two answers", r.c, "00 60.8,01 52.5");
  // 93.25/158.25 = 58.9%
  is("  an offer both tickets fit: on both or on neither", r.same, "00 60.8,11 58.9");
  // 93.25/127.50 = 73.1%
  is("  an offer the longer one falls out of: he has to make up for the boost", r.only, "00 60.8,10 73.1");
  // $25 at +410 is 127.50, 158.25 boosted; at +750 it is 212.50, 268.75 boosted. 60.0% and 58.9%.
  is("  a type not stated is taken for both tickets or neither, being one type", r.unsaid, "00 60.0,11 58.9");
  is("a longer ticket that pays the same or less is never better", r.worse, "00 never|00 never");
  is("one that can push gets no rate at all", r.push, "0 1");
  is("an old total on the shorter ticket is not compared", r.oldCmp, "old");
  is("every figure compared is for one stake", String(r.cmpStake), "1");
  ok("a selection not on the ticket is not compared", r.gone === null);
  ok("no errors", !problems.length, problems.join("; ") || "clean");
  await p.close();
}

async function ticketPageChecks(browser, base) {
  const { p, problems, now } = await openTicket(browser, base);
  const JOURNAL = "sp.offers.v1", OLD = '{"entries":[{"made":"up"}],"removed":3,"exported_at":null}';
  await p.evaluate(([k, v]) => { localStorage.setItem(k, v); localStorage.setItem("sp.offers.draft.v1", "{}"); }, [JOURNAL, OLD]);
  const others = () => p.evaluate(() => JSON.stringify(Object.keys(localStorage).filter((k) => !/^sp\.(ticket|left)\./.test(k)).sort().map((k) => [k, localStorage.getItem(k)])));
  const before = await others();
  ok("no ticket, no bar over the tabs", !(await p.$("#ticketBar")));

  // From a player's page. The threshold nobody set is ours, and is not taken for a line.
  await tkPlayers(p);
  await openPlayer(p, "Theo Marsh");
  await p.click('[data-nl-market="ast"]');
  const start = await p.inputValue("#nlLine");
  ok("the page says its starting number is only that", (await p.innerText(".tk-box")).includes(start + " is only our starting number"), (await p.innerText(".tk-box")).replace(/\s+/g, " "));
  ok("  and still names no price, chance or book", !/odds|price|sportsbook|DraftKings|projected|expected|chance|matchup|\bbet\b/i.test(await p.innerText(".nl-page")));
  await p.click('[data-tk-add="over"]');
  ok("a tap adds it, marks it, and the bar counts it", (await p.getAttribute('[data-tk-add="over"]', "aria-pressed")) === "true" && /1 selection\b/.test(await p.innerText("#ticketBar")));
  await p.click("#ticketBar"); await p.waitForSelector(".tk");
  await tkType(p, "total", "120");
  ok("our own number has to be checked first, whatever total is typed", /We chose this number/.test(await tkSay(p, "confirm")) && /Check the number we chose/.test(await tkSay(p, "results")) && !(await p.$(".tk-pays")));
  await tkTap(p, "edit", (await tkDraft(p)).sels.map((s) => "prop|901|1|ast|over|" + s.line)[0]);
  await tkTap(p, "form", "atleast");
  ok("  calling it N+ does not make it his", (await tkDraft(p)).sels[0].check === true && (await tkDraft(p)).sels[0].line === Number(start) + 0.5);
  await tkTap(p, "form", "over");
  await p.fill("[data-tk-line]", "7.5"); await p.press("[data-tk-line]", "Tab"); await p.waitForTimeout(60);
  ok("  typing the slip's line does", (await tkDraft(p)).sels[0].line === 7.5 && !(await p.$(".tk-confirm")));
  await tkTap(p, "clear");
  ok("an empty ticket says what to do", /Build a ticket/.test(await tkSay(p, "ticket")) && !(await p.$('[data-tk-in="total"]')));

  await tkFill(p);
  const d = await tkDraft(p);
  ok("three selections from three places, kept as they were chosen", d.sels.map((s) => [s.kind, s.game, s.form, s.line].join(":")).join() === "prop:901:over:5.5,prop:901:atleast:20,win:902::", JSON.stringify(d.sels.map((s) => s.name)));
  ok("grouped by game, with the three counts", /SGPx.*HBR at RVL · 7:30 PM Same-game group .*Over 5\.5 assists.*20\+ points.*CAP at SUM · 10:00 PM Single pick/.test((await tkSay(p, "ticket")).replace(/ ET/g, "")) && (await tkSay(p, "counts")) === "3 selections 1 same-game group 2 outer picks", await tkSay(p, "ticket"));
  await tkTap(p, "teams"); await tkTap(p, "team", "902|SUM");
  ok("the other team takes the first one's place", (await tkDraft(p)).sels.filter((s) => s.kind === "win").map((s) => s.club).join() === "SUM");
  await tkTap(p, "team", "902|CAP"); await tkTap(p, "teams");

  // One number, typed a digit at a time as a thumb does, without the field going away.
  await tkType(p, "stake", "25");
  await p.click('[data-tk-in="total"]');
  await p.keyboard.type("410", { delay: 15 });
  ok("the field keeps its place while he types", await p.evaluate(() => document.activeElement.getAttribute("data-tk-in") === "total" && document.activeElement.value === "410"));
  ok("$25 at +410 pays back $127.50 and has to win 19.6%", /\$127\.50/.test(await tkSay(p, "results")) && /19\.6%/.test(await tkSay(p, "results")), await tkSay(p, "results"));
  ok("  and with no boost it repeats his own rule", /Your own rule is parlays only with one/.test(await tkSay(p, "offer")));
  await tkTap(p, "sign");
  ok("the sign is a tap: at −410 it is $31.10 back", /\$31\.10/.test(await tkSay(p, "results")), await tkSay(p, "results"));
  await tkTap(p, "sign");

  await tkTap(p, "offer");
  await tkType(p, "term:boost", "30"); await tkType(p, "term:min", "3");
  await tkTap(p, "type", "sgpx");
  await p.click(".tk-terms summary");
  await tkType(p, "term:maxExtra", "20");
  await p.click(".tk-terms [data-tk='terms']");
  const pays = await tkSay(p, "results");
  ok("the boost: $147.50, $20 where 30% is $30.75, 16.9%", /If boosted/.test(pays) && /\$147\.50/.test(pays) && /The boost adds \$20\.00 30% would be \$30\.75/.test(pays) && /16\.9%/.test(pays), pays);
  ok("  three selections and two picks for “3 legs” is for DraftKings to say", /Check DraftKings/.test(pays) && /3 selections, 2 outer picks\. The offer does not say which it counts/.test(pays));
  await tkType(p, "paid", "147.50");
  ok("  the slip's own payout shows the boost is on", /Your slip pays the boosted amount/.test(await tkSay(p, "says")) && /Boosted/.test(await tkSay(p, "results")) && !/If boosted/.test(await tkSay(p, "results")));
  await tkType(p, "stake", "20");
  ok("  and is dropped with the stake it was for", (await tkDraft(p)).paid === "" && (await p.inputValue('[data-tk-in="paid"]')) === "" && (await tkSay(p, "says")) === "");
  await tkType(p, "stake", "25");

  await tkTap(p, "cmp"); await tkTap(p, "leave", LANG);
  await tkType(p, "other", "210");
  let two = await tkSay(p, "two");
  ok("with and without: one more number, and 60.8% or 52.5%", /\$77\.50/.test(two) && /No boost on either 60\.8%/.test(two) && /Boost only with Ivo Lang 52\.5%/.test(two) && /not how likely it is/.test(two), two);
  ok("  the ticket itself was not touched", (await tkDraft(p)).sels.length === 3 && (await tkDraft(p)).typed === "+410");

  // Nothing on the page is a chance, a value or a recommendation, and nothing is green.
  const all = await p.innerText(".tk");
  ok("no BET, no chance, no value, no product of odds", !/\bBET\b|to win\b.*\d%|expected|Est\.|on average|edge/i.test(all.replace(/To win/g, "")) && !(await p.$('.tk .pick-pill, .tk [data-status]')), "read");

  // Away and back, and a cold launch.
  await goRoute(p, "#/parlay");
  ok("the switch goes to the suggested parlay and back", /Suggested parlay/.test(await p.innerText(".pl-ticket, [data-pl-part=ticket]").catch(() => "")) || (await p.isVisible(".parlay")), "");
  await p.click('.tk-switch a[href="#/build"]'); await p.waitForSelector(".tk");
  ok("  the draft, total, offer and comparison are as they were", (await p.inputValue('[data-tk-in="total"]')) === "410" && /52\.5%/.test(await tkSay(p, "two")));
  await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(300);
  ok("closed and opened it lands on Winners, with the ticket one tap away", (await p.evaluate(() => location.hash)) === "#/picks" && /3 selections/.test(await p.innerText("#ticketBar")));
  await p.click("#ticketBar"); await p.waitForSelector(".tk");
  ok("  and nothing was lost", /\$147\.50/.test(await tkSay(p, "results")) && /52\.5%/.test(await tkSay(p, "two")));

  // Change the ticket and the total goes. Put it back and it returns.
  await tkTap(p, "edit", MARSH); await tkTap(p, "step", "1");
  ok("another line clears the total and every figure", (await p.inputValue('[data-tk-in="total"]')) === "" && /Type the total/.test(await tkSay(p, "results")) && (await tkSay(p, "two")) === "", await tkSay(p, "results"));
  await tkTap(p, "step", "-1");
  ok("  the old line brings back what was typed for it", (await p.inputValue('[data-tk-in="total"]')) === "410" && /\$147\.50/.test(await tkSay(p, "results")));

  // Another tab.
  const q = await p.context().newPage();
  await q.goto(base + "/index.html", { waitUntil: "domcontentloaded" });
  await q.evaluate((id) => SP.ticket.remove(id), CAP);
  await p.waitForTimeout(150);
  ok("a change in another tab is drawn here, and built on, not written over", (await tkSay(p, "counts")).startsWith("2 selections 1 same-game group 1 outer pick") && (await p.inputValue('[data-tk-in="total"]')) === "");
  await tkTap(p, "teams"); await tkTap(p, "team", "902|CAP"); await tkTap(p, "teams");
  ok("  and the first ticket's total is still its own", (await p.inputValue('[data-tk-in="total"]')) === "410" && (await tkDraft(p)).sels.length === 3);
  await q.close();

  await tkAt(p, "2026-12-29T23:16:00Z");
  ok("after 15 minutes the total is asked about, and nothing is worked out", /You typed \+410 at 6:00 PM/.test(await tkSay(p, "results")) && !(await p.$(".tk-pays")) && (await tkSay(p, "two")) === "", await tkSay(p, "results"));
  await tkTap(p, "still");
  ok("  one tap says it still stands, and the other total is asked about too", /\$147\.50/.test(await tkSay(p, "results")) && /You typed \+210/.test(await tkSay(p, "two")), await tkSay(p, "two"));

  // The offer ends, then a game starts.
  await p.evaluate(() => SP.ticket.change((x) => { x.offer.raw.expires = "2026-12-29T23:20:00Z"; }));
  await tkAt(p, "2026-12-29T23:21:00Z");
  ok("an offer that has ended is off the figures", /Your boost has ended/.test(await tkSay(p, "results")) && !/boosted/i.test(await tkSay(p, "results").then((x) => x.replace("Your boost has ended", ""))) && /\$127\.50/.test(await tkSay(p, "results")), await tkSay(p, "results"));
  await tkAt(p, "2026-12-30T00:31:00Z");
  const left = await tkDraft(p);
  ok("a game that began takes its selections and totals with it, and says so", left.sels.length === 1 && left.quotes.length === 0 && left.typed === "" && /Theo Marsh over 5\.5 assists and Ivo Lang 20\+ points came off your ticket: the game has started/.test(await tkSay(p, "note")), await tkSay(p, "note"));
  ok("NOTHING HERE WROTE TO THE OFFER JOURNAL, or read it aside: every other stored byte is the same", (await others()) === before, await others());
  ok("no errors", !problems.length, problems.join("; ") || "clean");
  await p.close();
}

async function ticketFailChecks(browser, base) {
  // A board that did not load, one with no games, a player whose club is off, and one not seen lately.
  let { p, problems, now } = await openTicket(browser, base, { viewport: { width: 320, height: 700 } }, (d) => { d.insights.games = []; d.insights.games_failed = ["nba"]; });
  await tkPlayers(p); await openPlayer(p, "Theo Marsh");
  ok("games that failed to load are said to have failed, not to be none", /did not load/.test(await p.innerText(".tk-box")) && !(await p.$("[data-tk-add]")));
  await goRoute(p, "#/build"); await tkTap(p, "view", "ticket"); await tkTap(p, "teams");
  ok("  on the ticket too", /did not load in this update/.test(await tkSay(p, "add")));
  await p.close();
  ({ p, problems, now } = await openTicket(browser, base, { viewport: { width: 320, height: 700 } }, (d) => { d.insights.games = d.insights.games.slice(1); }));
  await tkPlayers(p); await openPlayer(p, "Theo Marsh");
  ok("a club with no game left cannot be added", /No HBR game still to come/.test(await p.innerText(".tk-box")) && !(await p.$("[data-tk-add]")));
  await p.click("[data-nl-back]"); await p.waitForSelector("#nlQuery"); await openPlayer(p, "Dov Ames");
  await p.click('[data-tk-add="over"]');
  await p.click("#ticketBar"); await p.waitForSelector(".tk");
  ok("a player missing from the last two box scores is flagged", /Dov Ames was not in SUM’s last 2 box scores/.test(await tkSay(p, "issues")), await tkSay(p, "issues"));

  // Storage that refuses, and a draft that cannot be read.
  await p.evaluate(() => { Storage.prototype.setItem = function () { throw new Error("full"); }; });
  await tkTap(p, "teams"); await tkTap(p, "team", "902|SUM");
  ok("a browser that will not save says so, and the page still works", /did not save/.test(await tkSay(p, "note")) && (await tkSay(p, "counts")).startsWith("2 selections"), await tkSay(p, "note"));
  await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(250);
  await p.evaluate(() => localStorage.setItem("sp.ticket.draft.v1", "{broken"));
  await goRoute(p, "#/build");
  ok("a draft that cannot be read is put aside, not written over", /could not be read/.test(await tkSay(p, "note")) && (await p.evaluate(() => localStorage.getItem("sp.ticket.draft.v1.unread"))) === "{broken", await tkSay(p, "note"));
  await p.evaluate(([a, b]) => localStorage.setItem("sp.ticket.draft.v1", JSON.stringify({ sels: [{ kind: "win", game: "902", start: b, club: "CAP", home: "SUM", away: "CAP", name: "<img src=x onerror=alert(1)>" }, { kind: "prop", game: "901", start: a, club: "HBR", stat: "pts", form: "atleast", line: 19.5, player: "1" }], quotes: [{ key: "x", american: 5, at: 1 }], offer: null })), [TICKET_TIP.a, TICKET_TIP.b]);
  await goRoute(p, "#/games"); await goRoute(p, "#/build");
  ok("a stored selection that is not one is left out and said, and a name is text", (await tkSay(p, "counts")).startsWith("1 selection ") && /Part of your saved ticket could not be read/.test(await tkSay(p, "note")) && !(await p.$(".tk-sel img[src=x]")));
  await p.close();

  // Small phones, everything open.
  const tight = [];
  for (const w of [320, 390, 430]) {
    ({ p, problems } = await openTicket(browser, base, { viewport: { width: w, height: 800 } }));
    await tkFill(p);
    await tkType(p, "total", "410"); await tkTap(p, "offer"); await tkType(p, "term:boost", "30"); await tkType(p, "term:min", "3");
    await p.click(".tk-terms summary"); await tkType(p, "term:floor", "500"); await tkTap(p, "cmp"); await tkTap(p, "leave", LANG); await tkType(p, "other", "210"); await tkTap(p, "edit", MARSH); await tkTap(p, "teams");
    if (await p.evaluate(() => document.documentElement.scrollWidth > innerWidth)) tight.push(w + " scrolls sideways");
    tight.push(...await p.$$eval(".tk button, .tk input, .tk-switch a, .tk summary", (els) => els.filter((e) => e.offsetParent && e.getBoundingClientRect().height < 40).map((e) => (e.textContent || e.getAttribute("data-tk-in")) + " is short")));
    tight.push(...await p.$$eval(".tk input", (els) => els.filter((e) => parseFloat(getComputedStyle(e).fontSize) < 16).map((e) => e.getAttribute("data-tk-in") + " would zoom")));
    tight.push(...problems);
    await p.close();
  }
  ok("320, 390 and 430: no sideways scroll, nothing too small to tap, no field that zooms", !tight.length, tight.join("; "));
}

// The review of PR 114 (2026-12-29), each finding as the taps that showed it. They were run on
// the reviewed code first, where they failed. A second tab here is a real one.
async function ticketReviewChecks(browser, base) {
  const later = (d) => d.insights.games.push({ id: "903", sport: "nba", start_utc: "2026-12-31T00:30:00Z", home: { abbr: "SUM" }, away: { abbr: "HBR" } });
  const has = async (p, part) => ((await p.$('[data-tk-part="' + part + '"]')) ? tkSay(p, part) : "");
  // A phone does not always tell a sleeping tab that another one wrote. Here it never does.
  const asleep = (p) => p.evaluate(() => { const tell = document.dispatchEvent.bind(document); document.dispatchEvent = (e) => e.type === "ticket:change" || tell(e); });
  const need = (p) => p.$$eval("[data-pair]", (x) => x.map((e) => e.getAttribute("data-pair") + " " + e.querySelector("dd").textContent).join());
  const boost = async (p, min) => {
    await tkType(p, "stake", "25"); await tkType(p, "total", "410"); await tkTap(p, "offer"); await tkType(p, "term:boost", "30");
    if (min) await tkType(p, "term:min", min);
    await tkTap(p, "type", "sgpx"); await p.click(".tk-terms summary"); await tkType(p, "term:maxExtra", "20");
  };
  let { p, problems } = await openTicket(browser, base, {}, later);
  await goRoute(p, "#/build"); await tkTap(p, "view", "ticket");

  // 1. Every term at once, each way of counting legs taken through all of them.
  const f = await p.evaluate((tip) => {
    const X = SP.ticket.math, M = SP.offerMath;
    const prop = (n, game, price) => ({ kind: "prop", game, start: tip.a, home: "RVL", away: "HBR", club: "HBR", player: String(n), name: "P" + n, stat: "pts", form: "over", line: 9.5, price: price || "", priced: 1000 });
    const four = [prop(1, "901"), prop(2, "901"), prop(3, "902"), prop(4, "902")];
    const fit = (list, raw, unit) => { const r = Object.assign({ boost: "30", stake: "10" }, raw); return X.fit(list, 410, M.terms(r), { on: true, unit: unit || "", types: ["sgp", "sgpx", "parlay"], raw: r }, unit || "", [], 1000); };
    const three = (a, b, c) => [prop(1, "901", a), prop(2, "901", b), prop(3, "902", c)];
    const st = (l, r, u) => fit(l, r, u).state;
    // Against a count done here: four, three or two selections, every min and max, no unit said.
    const bad = [];
    [four, four.slice(0, 3), four.slice(0, 2), [four[0], four[2]]].forEach((l) => { for (let min = 1; min <= 5; min++) for (let max = min; max <= 5; max++) {
      const picks = new Set(l.map((s) => s.game)).size, ways = [l.length, picks].map((n) => n >= min && n <= max), want = ways[0] && ways[1] ? "yes" : ways[0] || ways[1] ? "check" : "no";
      if (st(l, { min: "" + min, max: "" + max }) !== want) bad.push([l.length, picks, min, max, want].join("/"));
    } });
    return { exact: st(four, { min: "3", max: "3" }), bad, why: JSON.stringify(fit(four, { min: "3", max: "3" }).rows),
      floors: [["-600", "-110", "-110"], ["-600", "", "-110"], ["-110", "-110", "-110"], ["", "-110", "-110"]].map((x) => ["sel", "picks", ""].map((u) => st(three(...x), { floor: "-500" }, u)).join("/")).join(" "),
      single: st(three("-110", "-110", "-600"), { floor: "-500" }, "picks"),
      cross: st(three("-600", "-110", "-110"), { floor: "-500", min: "3" }), crossWhy: JSON.stringify(fit(three("-600", "-110", "-110"), { floor: "-500", min: "3" }).rows) };
  }, TICKET_TIP);
  ok("1. exactly 3 legs, with 4 selections in 2 outer picks: neither way of counting is 3, so it does not fit", f.exact === "no", f.exact + " " + f.why);
  ok("   every least and most from 1 to 5, held to a count done here", !f.bad.length, f.bad.join(" ") || "60 cases");
  ok("   -600 inside an SGP: each selection is judged alone when the offer says so; each outer pick is a question", f.floors === "no/check/check no/check/check yes/check/check check/check/check", f.floors);
  ok("   a lone outer pick that is too short fails", f.single === "no", f.single);
  ok("   two terms that no one way of counting meets together do not fit, and the page says why", f.cross === "no" && /no way of counting/i.test(f.crossWhy), f.cross + " " + f.crossWhy);

  await tkFill(p);
  await tkTap(p, "teams"); await tkTap(p, "team", "901|HBR"); await tkTap(p, "teams");           // four selections, two games
  await boost(p, "4"); await tkType(p, "term:max", "4"); await tkType(p, "term:min", "3"); await tkType(p, "term:max", "3");
  let r = await tkSay(p, "results");
  ok("   on the page: no boosted column", /Does not fit/.test(r) && !/If boosted|\$147\.50/.test(r), r);
  await p.context().close();

  // 2. What is typed belongs to the ticket on this screen, in this tab, now.
  ({ p, problems } = await openTicket(browser, base, {}, later));
  await tkFill(p); await tkType(p, "stake", "25"); await tkType(p, "total", "410");
  const q = await p.context().newPage(); await q.goto(base + "/index.html", { waitUntil: "domcontentloaded" });
  for (const told of [true, false]) {
    if (!told) await asleep(p);
    await p.click('[data-tk-in="total"]'); await p.keyboard.press("End"); await p.keyboard.press("Backspace"); await p.keyboard.press("Backspace"); await p.keyboard.type("2");
    await q.evaluate((id) => SP.ticket.remove(id), CAP); await p.waitForTimeout(80);
    await p.keyboard.type("0");
    const d = await tkDraft(p), two = d.quotes.find((x) => !x.key.includes("win|902"));
    ok("2. " + (told ? "another tab takes one off while the total is being typed" : "  the same, with this tab not told") + ": +420 is not put on the shorter ticket, and he is told", d.sels.length === 2 && !two && d.typed === "" && (await p.$$('.tk [data-tk-sel]')).length === 2 && /changed in another tab/.test(await has(p, "late")), JSON.stringify([d.typed, d.quotes.length, await has(p, "late")]));
    await q.evaluate((t) => SP.ticket.add({ kind: "win", game: "902", start: t, home: "SUM", away: "CAP", club: "CAP", name: "CAP" }), TICKET_TIP.b);
    await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(150); await goRoute(p, "#/build"); await tkTap(p, "view", "ticket");
    await tkType(p, "total", "410");
  }
  // A tap is no different: "Still +410" is about the ticket he can see.
  await asleep(p);
  await tkAt(p, "2026-12-29T23:16:00Z");
  await q.evaluate((id) => { SP.ticket.remove(id); SP.ticket.total("+260", Date.now() - 60e3); }, CAP);
  await tkTap(p, "still");
  let d = await tkDraft(p);
  ok("   a tap on a ticket that is gone changes nothing", d.quotes.filter((x) => x.american === 260).every((x) => x.at === Date.parse("2026-12-29T23:15:00Z")) && /changed in another tab/.test(await has(p, "late")), JSON.stringify(d.quotes.map((x) => x.american)));
  await p.context().close();

  ({ p, problems } = await openTicket(browser, base, {}, later));
  await tkFill(p); await tkType(p, "total", "410");
  await p.click('[data-tk-in="total"]'); await p.keyboard.press("End"); await p.keyboard.press("Backspace"); await p.keyboard.press("Backspace"); await p.keyboard.type("2");
  await p.clock.setFixedTime(new Date("2026-12-30T00:30:01Z"));                                   // the first game tips under his thumb
  await p.keyboard.type("0");
  d = await tkDraft(p);
  ok("   a game that starts while he types: the total is not put on what is left", d.sels.length === 1 && d.typed === "" && !d.quotes.length && /started/.test(await has(p, "late")), JSON.stringify([d.typed, d.quotes, await has(p, "late")]));
  await p.context().close();

  ({ p, problems } = await openTicket(browser, base, {}, later));
  await tkPlayers(p); await openPlayer(p, "Theo Marsh");
  await p.click('[data-nl-market="ast"]'); await p.fill("#nlLine", "5.5"); await p.press("#nlLine", "Enter");
  const stuck = await p.evaluate((t) => { const real = Date.now; Date.now = () => Date.parse(t); document.querySelector('[data-tk-add="over"]').click(); Date.now = real; return document.querySelector(".tk-box").innerText; }, "2026-12-30T00:30:01Z");
  ok("   a tap in the first second after tipoff, before anything is drawn again, adds nothing", /HBR at RVL has started/.test(stuck) && !((await tkDraft(p)) || { sels: [] }).sels.length, stuck.replace(/\s+/g, " "));
  await p.click("[data-nl-back]"); await p.waitForSelector("#nlQuery"); await openPlayer(p, "Theo Marsh"); await p.click('[data-nl-market="ast"]'); await p.fill("#nlLine", "5.5"); await p.press("#nlLine", "Enter");
  if ((await tkDraft(p) || { sels: [] }).sels.length) await p.evaluate(() => SP.ticket.change((x) => { x.sels = []; }));
  ok("   his page names the game", /at RVL/.test(await p.innerText(".tk-box")));
  await p.clock.setFixedTime(new Date("2026-12-30T00:30:01Z"));
  await p.click('[data-tk-add="over"]', { timeout: 1500 }).catch(() => {});                      // drawn away already, or refused
  let box = await p.innerText(".tk-box");
  ok("   left open past tipoff, a tap adds nothing: not that game, and not his next one", !((await tkDraft(p)) || { sels: [] }).sels.length && /HBR at RVL has started/.test(box) && /SUM/.test(box), box.replace(/\s+/g, " "));
  await p.click('[data-nl-step="1"]'); box = await p.innerText(".tk-box");
  ok("   and moving the line does not lose the reason", /has started/.test(box), box.replace(/\s+/g, " "));
  await p.click("[data-tk-next]", { timeout: 1500 }).catch(() => {});
  ok("   his next game has to be asked for by name, and that alone adds nothing", !((await tkDraft(p)) || { sels: [] }).sels.length && /at SUM/.test(await p.innerText(".tk-box")));
  await p.click('[data-tk-add="over"]');
  d = await tkDraft(p);
  ok("   then the button is for that game", !!d && d.sels.length === 1 && d.sels[0].game === "903" && !/has started/.test(await p.innerText(".tk-box")), JSON.stringify(d && d.sels.map((s) => s.game)));
  await p.context().close();

  // 3. A payout read off the slip is for the ticket, total and offer it was read beside.
  ({ p, problems } = await openTicket(browser, base, {}, later));
  await tkFill(p); await boost(p, "3");
  await tkType(p, "paid", "147.50");
  ok("3. the slip shows the boost is on", /Your slip pays the boosted amount/.test(await tkSay(p, "says")));
  const gone = async () => { const x = [(await tkDraft(p)).paid === "", (await tkSay(p, "says")) === "", !/Your slip|16\.9%.*Boosted/.test(await tkSay(p, "results"))].every(Boolean); return x; };
  await tkTap(p, "unit", "picks");                                                                 // two outer picks are not three
  ok("   legs counted another way: the confirmation goes", await gone(), await tkSay(p, "says"));
  await tkType(p, "paid", "147.50");
  let s = await tkSay(p, "says");
  ok("   typed again against terms that refuse the ticket: a disagreement, never a confirmation or a rate", /do not agree/.test(s) && !/%/.test(s.replace("30%", "")) && !/Boosted|\$147\.50/.test(await tkSay(p, "results")), s);
  await tkTap(p, "unit", "sel"); await tkType(p, "paid", "147.50"); await tkTap(p, "type", "sgpx");
  ok("   the types it takes", await gone(), await tkSay(p, "says"));
  await tkTap(p, "type", "sgpx"); await tkType(p, "term:floor", "500");
  for (const id of [MARSH, LANG, CAP]) await tkType(p, "price:" + id, "110");
  await tkType(p, "paid", "147.50"); await tkType(p, "price:" + LANG, "600");
  ok("   one selection's own odds", (await gone()) && /Does not fit/.test(await tkSay(p, "results")), await tkSay(p, "says"));
  await tkType(p, "price:" + LANG, "110"); await tkType(p, "paid", "147.50");
  await tkAt(p, "2026-12-29T23:16:00Z"); await tkTap(p, "still");
  ok("   the odds went old and only the odds were said to stand", /\$147\.50/.test(await tkSay(p, "results")) && (await gone()) && (await p.inputValue('[data-tk-in="paid"]')) === "", await tkSay(p, "says"));

  // 4. $25 pays 77.50 back without Lang. 77.50/147.40 = 52.58%. 77.50/127.40 = 60.83%, 77.50/127.50 = 60.78%.
  await tkTap(p, "cmp"); await tkTap(p, "leave", LANG); await tkType(p, "other", "210");
  ok("4. with no slip, both are worked out", (await need(p)) === "00 60.8%,01 52.5%", await need(p));
  await tkType(p, "paid", "147.40");
  r = await tkSay(p, "results"); s = await tkSay(p, "two");
  ok("   the slip's $147.40 is the payout everywhere: 17.0%, and 52.6%", (await need(p)) === "01 52.6%" && /\$147\.40/.test(r) && !/\$147\.50/.test(r + s) && /17\.0%/.test(r) && /from your slip/.test(s), (await need(p)) + " " + s);
  await tkType(p, "paid", "127.40"); s = await tkSay(p, "two");
  ok("   a slip with no boost on it is not compared as if it had one", (await need(p)) === "00 60.8%" && /\$127\.40/.test(s), (await need(p)) + " " + s);
  await tkType(p, "paid", "138"); s = await tkSay(p, "two");
  ok("   a slip that matches neither payout: no comparison, and it says why", (await need(p)) === "" && /slip/.test(s), (await need(p)) + " " + s);
  await tkType(p, "paid", "147.50"); await tkTap(p, "unit", "picks"); await tkType(p, "paid", "147.50"); s = await tkSay(p, "two");
  ok("   nor one the terms refuse", (await need(p)) === "" && /slip/.test(s), (await need(p)) + " " + s);
  await tkTap(p, "unit", "sel");

  // Odds missing for all three, each to be -500 or longer. The two are among the three, so a boost
  // the three can have the two can have as well: never "only with".
  const blanks = await p.evaluate((now) => {
    const d = SP.ticket.current(now), rows = (e) => { const x = JSON.parse(JSON.stringify(d)); x.paid = ""; x.offer.types.push("parlay"); x.sels.forEach((s) => { s.price = ""; }); e(x); return SP.ticket.compare(x, now).rows.map((r) => r.boost).join(); };
    return rows((x) => { x.offer.raw.min = ""; }) + " " + rows((x) => { x.offer.raw.min = "3"; });
  }, Date.parse("2026-12-29T23:16:30Z"));
  ok("   missing odds are missing from both tickets alike", blanks === "00,11,10 00,01", blanks);

  // A boost of 0.1% adds 10 cents, less than whole-number odds can hide: 127.55 is either payout, and still what it pays.
  const either = await p.evaluate((now) => { const x = JSON.parse(JSON.stringify(SP.ticket.current(now))); x.offer.raw = { boost: "0.1" }; x.paid = "127.55"; const c = SP.ticket.compare(x, now); return c.says + " " + c.rows.map((r) => r.boost + " " + r.with).join(); }, Date.parse("2026-12-29T23:16:30Z"));
  ok("   a slip too close to call is still the payout compared", either === "either 00 127.55,01 127.55", either);

  // 5. Clear is meant. Taking one off and putting it back is not.
  await tkTap(p, "remove", CAP); await tkTap(p, "teams"); await tkTap(p, "team", "902|CAP"); await tkTap(p, "teams");
  ok("5. one taken off and put back brings its total back", (await p.inputValue('[data-tk-in="total"]')) === "410");
  await tkTap(p, "clear"); d = await tkDraft(p);
  ok("   Clear forgets every total, payout and comparison", !d.quotes.length && !d.typed && !d.paid && !d.cmp.id && !d.cmp.typed, JSON.stringify(d.quotes));
  await tkPlayers(p); if (await p.$("[data-nl-back]")) await p.click("[data-nl-back]");
  await tkFill(p);
  ok("   and the same ticket built again starts blank", (await p.inputValue('[data-tk-in="total"]')) === "" && !(await p.$(".tk-pays")));
  ok("no errors", !problems.length, problems.join("; ") || "clean");
  await p.context().close();
}

// The second review (of 958d0bc, 2026-12-29): each one's own odds, and a line typed as another opens.
async function ticketOddsChecks(browser, base) {
  let { p, problems } = await openTicket(browser, base);
  await goRoute(p, "#/build");
  // Two selections at +125 pay 56.25 on $25, 65.63 with 30%. The one left alone at -600 pays 29.17,
  // 30.42 with 30%. 29.17/65.63 = 44.4%, 30.42/65.63 = 46.3%, 29.17/56.25 = 51.9%.
  const r = await p.evaluate(({ now, tip }) => {
    const T = SP.ticket, X = T.math, at = Date.parse(now), MIN = 6e4;
    const prop = (n, game, price, ago) => ({ kind: "prop", game, start: tip.b, home: "RVL", away: "HBR", club: "HBR", player: String(n), name: "P" + n, stat: "pts", form: "over", line: 9.5, price: price || "", priced: price ? at - (ago || 0) * MIN : 0, check: false, since: 0 });
    const q = (list, american, ago) => ({ key: X.keyOf(list), american, at: at - (ago || 0) * MIN });
    const draft = (sels, quotes, o) => ({ sels, quotes, typed: "+1", stake: "25", paid: o.paid || "", offer: { on: true, unit: o.unit == null ? "sel" : o.unit, types: o.types || ["single", "parlay"], raw: { boost: "30", floor: o.floor || "-500" } }, cmp: { id: o.less ? X.idOf(o.less) : "", typed: o.less ? "x" : "" }, note: "" });
    const see = (d) => { const k = T.look(d, at); return (k.fit ? k.fit.state : k.stop) + (k.boosted ? " boosted" : "") + (k.slip ? " " + k.slip.says : ""); };
    const cmp = (d) => { const c = T.compare(d, at); return c.stop || c.rows.map((x) => x.boost + " " + (100 * x.need).toFixed(1)).join(); };
    const why = (d) => T.look(d, at).fit.rows.map((x) => x.why).join(" ");
    const a = prop(1, "901"), b = prop(2, "902"), g = prop(2, "901"), c = prop(3, "902"), two = [a, b], sgp = [a, g];
    const both = (o) => draft(two, [q(two, 125), q([a], -600)], Object.assign({ less: b }, o)), group = (o) => draft(sgp, [q(sgp, 125), q([a], -600)], Object.assign({ less: g, unit: "picks", types: ["single", "sgp"] }, o));
    const a450 = prop(1, "901", "-450"), a110 = prop(1, "901", "-110"), g110 = prop(2, "901", "-110"), c110 = prop(3, "902", "-110");
    return {
      single: see(draft([a], [q([a], -600)], {})), before: see(draft(two, [q(two, 125)], { paid: "65.63" })),
      both: see(both({})) + " | " + cmp(both({})), paid: see(both({ paid: "65.63" })) + " | " + cmp(both({ paid: "65.63" })),
      group: see(group({ paid: "65.63" })) + " | " + cmp(group({ paid: "65.63" })),
      clash: see(draft([a450], [q([a450], -600)], {})), clashWhy: why(draft([a450], [q([a450], -600)], {})), clashPaid: see(draft([a450], [q([a450], -600)], { paid: "30.42" })),
      clashCmp: cmp(draft([a450, b], [q([a450, b], 125), q([a450], -600)], { less: b })), sure: see(draft([prop(1, "901", "-700")], [q([a], -600)], {})), same: see(draft([a110], [q([a], -110)], {})),
      sgp: [-600, -400].map((x) => see(draft(sgp, [q(sgp, x)], { unit: "picks", types: ["sgp"] }))).join() + " | " + see(draft(sgp, [q(sgp, -400)], { types: ["sgp"] })),
      inside: see(draft([a110, g110, c110], [q([a, g, c], 500)], { unit: "picks", types: ["sgpx"] })) + " | " + see(draft([a110, g110, c110], [q([a, g, c], 500), q([a, g], 250)], { unit: "picks", types: ["sgpx"] })) + " | " + see(draft([a110, g110, c110], [q([a, g, c], 500), q([a, g], 250, 16)], { unit: "picks", types: ["sgpx"] })),
      old: [0, 14, 15, 300].map((m) => see(draft([prop(1, "901", "-110", m), prop(2, "902", "-110")], [q(two, 125)], {}))).join(), oldShort: see(draft([prop(1, "901", "-600", 300), prop(2, "902", "-110")], [q(two, 125)], {})),
    };
  }, { now: TICKET_NOW, tip: TICKET_TIP });
  const is = (name, got, want) => ok(name, got === want, got === want ? got : got + " WANTED " + want);
  is("1. a ticket of one IS that one's odds: -600 is under -500 with its own field blank", r.single, "no");
  is("   nothing is known of either: the slip's boost can stand", r.before, "check boosted boosted");
  is("   once the one left is quoted at -600, the longer ticket holds it too, and fails with it", r.both, "no | 00 51.9");
  is("   so $65.63 off the slip is a disagreement, and gives no rate, not 46.3% and not 44.4%", r.paid, "no conflict | slip");
  is("   an offer that counts an SGP as one pick: +125 fits, the -600 left alone does not, and 44.4% is right", r.group, "yes boosted boosted | 01 44.4");
  is("   -450 typed for the one, -600 for the ticket of it: no answer and no boost", r.clash, "check");
  ok("     and it says which two", /−450/.test(r.clashWhy) && /−600/.test(r.clashWhy), r.clashWhy);
  is("     nor does a payout with the boost in it settle which", r.clashPaid, "check conflict");
  is("     nor is it compared", r.clashCmp, "clash");
  is("     two odds that both fail do fail, and two that agree are one", r.sure + "|" + r.same, "no|yes boosted");
  is("   an SGP that is the whole ticket is one pick at the ticket's own total; its selections are not", r.sgp, "no,yes boosted | check boosted");
  is("   an SGP inside a ticket is not guessed from what is in it, only from its own exact total while that is current", r.inside, "check boosted | yes boosted | check boosted");
  is("3. each one's odds count for 15 minutes, like the total", r.old, "yes boosted,yes boosted,check boosted,check boosted");
  is("   and old ones do not refuse either", r.oldShort, "check boosted");

  // The same, typed and tapped.
  await tkFill(p); await tkTap(p, "remove", LANG);
  await tkType(p, "stake", "25"); await tkType(p, "total", "125"); await tkTap(p, "offer"); await tkType(p, "term:boost", "30");
  await tkTap(p, "unit", "sel"); await tkTap(p, "type", "single"); await tkTap(p, "type", "parlay"); await p.click(".tk-terms summary"); await tkType(p, "term:floor", "500");
  await tkType(p, "price:" + MARSH, "110"); await tkType(p, "price:" + CAP, "120");
  ok("   on the page: typed now, it fits", /or longer Fits/.test(await tkSay(p, "results")), await tkSay(p, "results"));
  await tkAt(p, "2026-12-29T23:16:00Z"); await tkTap(p, "still");
  let s = await tkSay(p, "results");
  ok("   the total said to stand does not renew theirs", /or longer Check DraftKings/.test(s) && /15 minutes/.test(s) && (await tkDraft(p)).sels.every((x) => x.priced === Date.parse("2026-12-29T23:00:00Z")), s);
  const still = await p.$$('[data-tk="stillprice"]');
  ok("   each has its own button for that", still.length === 2);
  if (still.length) {
    await tkTap(p, "stillprice", MARSH);
    ok("     which is for that one alone", (await p.$$('[data-tk="stillprice"]')).length === 1 && /or longer Check DraftKings/.test(await tkSay(p, "results")));
    await tkTap(p, "stillprice", CAP);
  }
  ok("     and both make it fit again", /or longer Fits/.test(await tkSay(p, "results")), await tkSay(p, "results"));
  await tkTap(p, "remove", CAP); await tkType(p, "total", "600");
  if ((await tkDraft(p)).typed[0] === "+") await p.click('[data-tk-part="total"] [data-tk="sign"]');
  s = await tkSay(p, "results");
  ok("   one left, −110 on its own and −600 as the ticket: it asks which", /−110/.test(s) && /−600/.test(s) && !/If boosted/.test(s), s);
  ok("no errors", !problems.length, problems.join("; ") || "clean");
  await p.context().close();

  // 2. A phone sends the end of the typing and the tap that ended it together.
  ({ p, problems } = await openTicket(browser, base, { hasTouch: true, isMobile: true }));
  await tkFill(p);
  const lines = async () => (await tkDraft(p)).sels.filter((x) => x.kind === "prop").map((x) => x.form + x.line).join();
  const fresh = JSON.stringify(await tkDraft(p));
  const start = async () => { await goRoute(p, "#/parlay"); await p.evaluate((d) => localStorage.setItem("sp.ticket.draft.v1", d), fresh); await goRoute(p, "#/build"); await tkTap(p, "edit", MARSH); };
  const then = async (name, sel, want) => {
    for (const how of ["tap", "click", "same moment"]) {
      await start(); await p.fill("[data-tk-line]", "8.5");
      if (how === "tap") await p.tap(sel);
      else if (how === "click") await p.click(sel);
      else await p.evaluate((q) => { document.querySelector("[data-tk-line]").blur(); document.querySelector(q).click(); }, sel);
      await p.waitForTimeout(40);
      is((how === "tap" ? "2. " : "   ") + "a line typed, then " + name + " (" + how + ")", await lines(), want);
    }
  };
  await then("the other one opened", '[data-tk="edit"][data-arg="' + LANG + '"]', "over8.5,atleast20");
  await then("its own +", '[data-tk="step"][data-arg="1"]', "over9.5,atleast20");
  await then("its own N+", '[data-tk="form"][data-arg="atleast"]', "atleast9,atleast20");
  await then("its own ×", '[data-tk="remove"][data-arg="' + MARSH + '"]', "atleast20");
  ok("no errors", !problems.length, problems.join("; ") || "clean");
  await p.context().close();
}

// ------------------------------------------------------------------- ideas
// The Ideas view (web/insights/ideas.js). Twenty made-up games a club; every count in the comments
// was made by hand from the numbers below, which are oldest first.
const IDEA_PTS = {
  101: [20, 21, 12, 26, 11, 20, 9, 22, 13, 20, 22, 12, 21, 20, 14, 23, 20, 12, 24, 22],      // 20+: 13/20, last 10 7
  102: [17, 9, 16, 9, 17, 9, 15, 9, 17, 16, 17, 9, 16, 9, 17, 9, 15, 9, 17, 16],              // 15+: 12/20, last 10 6
  103: [20, 21, 12, 26, 11, 20, 9, 22, 13, 20, 22, 12, 21, 20, 14, 23, 20, 12, 24, 22],      // the same as 101
  104: [16, 16, 16, 16, 16, 16, 16, 16, 16, 9, 16, 9, 9, 16, 9, 9, 16, 9, 16, 9],              // 15+: 13/20 but 4 of the last 10
  105: [17, 9, 16, 9, 17, 9, 15, 9, 17, 16, 17, 9, 16, 9, 17, 9, 15, 9, -1, -1],              // 15+: 10/18, then out of two
  106: [22, 9, 22, 9, 22, 9, 22, 9, 22, 22, 22, 9, 22, 9, 22, 9, 22, 9, 22, 22],              // 20+: 12/20
  107: [22, 9, 22, 9, 22, 9, 22, 9, 22, 22, 22, 9, 22, 9, 22, 9, 22, 9, 22, 22],
  108: [-1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, 30, 30, 30, 30, 30, 30, 30, 30],      // 8 games: never listed
  109: [26, 21, 9, 26, 26, 9, 21, 26, 9, 26, 26, 21, 9, 26, 26, 9, 21, 26, 9, 26],            // 25+: 10/20, exactly half. 20+: 14/20, exactly 70%
  110: [21, 21, 21, 21, 21, 21, 21, 21, 9, 21, 21, 21, 21, 9, 21, 21, 21, 9, 21, 21],        // 20+: 17/20, exactly 85%
  111: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
};
const IDEA_WHO = { 101: ["Theo Marsh", "HBR"], 102: ["Ivo Lang", "RVL"], 103: ["Cole Adair", "CAP"], 104: ["Dov Ames", "SUM"], 105: ["Sten Okoye", "RVL"], 106: ["Abe Thorn", "CAP"], 107: ["Rex Vance", "SUM"], 108: ["Max Odell", "HBR"], 109: ["Jon Ferris", "CAP"], 110: ["Lee Quinn", "SUM"], 111: ["Pat Nolan", "RVL"] };
function ideaLogs() {
  const logs = ticketLogs(), games = [];
  // Nolan has 2 assists in 12 of 20, 6 of the last 10, and never 4.
  const side = (club, i) => Object.keys(IDEA_WHO).filter((id) => IDEA_WHO[id][1] === club).map((id) => IDEA_PTS[id][i] < 0 ? [id] : [id, 1, 30, IDEA_PTS[id][i], 0, id === "111" && i % 5 < 3 ? 2 : 0, 0, 0, 0]);
  for (let i = 0; i < 20; i++) [["HBR", "RVL"], ["CAP", "SUM"]].forEach(([h, a], k) => games.push({ id: k + "i" + i, d: new Date(Date.UTC(2026, 10, 20 + 2 * i)).toISOString().slice(0, 10), h, a, s: [1, 1], rows: { h: side(h, i), a: side(a, i) } }));
  return Object.assign(logs, { games, players: Object.fromEntries(Object.keys(IDEA_WHO).map((id) => [id, [IDEA_WHO[id][0], "G"]])) });
}
const IDEA_HURT = [["Abe Thorn", "106", "Out", "2026-12-29T17:06Z"], ["Rex Vance", "107", "Day-To-Day", "2026-12-28T22:34Z"]];
const openIdeas = async (browser, base, opts, edit, first) => {
  const got = await openTicket(browser, base, opts, edit, (now) => { now.logs = ideaLogs(); now.hurt = ESPN_LIST(IDEA_HURT); if (first) first(now); });
  await goRoute(got.p, "#/ideas");
  return got;
};
const tiSay = (p, part) => p.$eval('[data-ti-part="' + part + '"]', (x) => x.innerText.replace(/\s+/g, " ").trim());
// "open" is named by its beginning: a row's also carries the number and the game.
const tiTap = (p, act, arg) => p.click('[data-ti="' + act + '"]' + (arg == null ? "" : '[data-arg' + (act === "open" ? "^" : "") + '="' + arg + '"]'));
const tiRows = (p) => p.$$eval(".tk-i-row", (x) => x.map((li) => [li.querySelector(".tk-i-no").textContent, li.querySelector(".tk-i-who b").textContent, li.querySelector(".tk-i-num").textContent, [].map.call(li.querySelectorAll(".tk-i-counts b"), (b) => b.textContent).join(" ")].join("|")).join("; "));
const tiType = (p, v) => p.fill('[data-ti-in="line"]', v);
const tiTable = (p) => p.$$eval(".tk-i-table tbody tr", (x) => x.map((tr) => [].map.call(tr.children, (c) => c.textContent).join(" ")).join("; "));
const idea = (id, stat, form, line, game) => ["prop", game || "901", id, stat, form, line].join("|");
const sels = async (p) => (((await tkDraft(p)) || { sels: [] }).sels).map((s) => [s.name.split(" ")[1], s.stat, s.form, s.line, s.check].join(" ")).join("; ");

async function ideasPageChecks(browser, base) {
  const { p, problems } = await openIdeas(browser, base);
  const is = (name, got, want) => ok(name, got === want, got === want ? got : got + " WANTED " + want);
  // --- the list
  ok("Ideas opens on the list, under its own name alone, and the ticket is not on the screen with it", (await p.isVisible(".tk-i-list")) && !(await p.isVisible('[data-tk-part="ticket"]')) && !(await p.$(".tk-switch, .tk-views")) && (await p.innerText('.duo [aria-current="page"]')) === "Ideas");
  // 13/20, 13/20 (a tie: the lower ESPN id first), 12/20, 10/20. Okoye missed two; Vance is day-to-day.
  is("season share first, ties by id, one row a player, and those to check last with no place", await tiRows(p),
     "1|Theo Marsh|20+ points|13/20 13/20 7/10; 2|Cole Adair|20+ points|13/20 13/20 7/10; 3|Ivo Lang|15+ points|12/20 12/20 6/10; 4|Jon Ferris|25+ points|10/20 10/20 5/10; |Rex Vance|20+ points|12/20 12/20 6/10; |Sten Okoye|15+ points|10/18 10/18 6/10");
  const list = await tiSay(p, "list");
  ok("  with the reasons", /Rex Vance.*Day-To-Day on ESPN’s list, Dec 28, 5:34 PM\./.test(list) && /Did not play in RVL’s last 2 games/.test(list), list.slice(-420));
  ok("  a man listed as Out is named under the list, not in it", /Left out: listed as Out CAP Abe Thorn/i.test(list) && /Out on ESPN’s list, 12:06 PM/.test(list), list.slice(-330));
  ok("  4 of his last 10 is not listed, nor is 8 games, and no lower number is tried", !/Dov Ames|Max Odell/.test(list) && /1 player in these games has too few/.test(list), list.slice(-160));
  is("the three levels leave no number in two of them, or between", await p.$$eval(".tk-i-levels button", (x) => x.map((b) => b.innerText.replace(/\s+/g, " ")).join("; ")), "Most games 70% to 85%; Half or more 50% to under 70%; Under half 30% to under 50%");
  await tiTap(p, "level", "most");
  is("  exactly 70% and exactly 85% are Most games", await tiRows(p), "1|Lee Quinn|20+ points|17/20 17/20 8/10; 2|Jon Ferris|20+ points|14/20 14/20 7/10");
  await tiTap(p, "level", "under");
  ok("  and a number at exactly 50% is not Under half", !/Jon Ferris/.test(await tiSay(p, "list")), await tiRows(p));
  await tiTap(p, "level", "half"); await tiTap(p, "game", "902");
  is("one game", await tiRows(p), "1|Cole Adair|20+ points|13/20 13/20 7/10; 2|Jon Ferris|25+ points|10/20 10/20 5/10; |Rex Vance|20+ points|12/20 12/20 6/10");
  await tiTap(p, "game", ""); await tiTap(p, "stat", "ast");
  is("one statistic brings back its smallest number, which All leaves out", await tiRows(p), "1|Pat Nolan|2+ assists|12/20 12/20 6/10");
  await tiTap(p, "stat", "all");

  // --- adding, and back off
  await tiTap(p, "add", idea("101", "pts", "atleast", 20));
  is("one tap adds exactly that number, as ours", await sels(p), "Marsh pts atleast 20 true");
  ok("  without leaving Ideas; the bar over the tabs counts it and what is left to check", (await p.evaluate(() => location.hash)) === "#/ideas" && /1 selection · 1 to check/.test(await p.innerText("#ticketBar")) && (await p.isVisible(".tk-i-list")));
  await tiTap(p, "off", idea("101", "pts", "atleast", 20));
  is("  and the same button takes it off", await sels(p), "");

  // --- a number of his own
  await tiTap(p, "open", "101|pts|20");
  is("opened: our number, counted over 5, 10, 20 and the season", await tiTable(p), "20+ ours 4/5 7/10 13/20 13/20");
  await tiTap(p, "step", "1"); await tiTap(p, "step", "1");
  is("22+: ours stays for comparison and his is counted at once", await tiTable(p), "20+ ours 4/5 7/10 13/20 13/20; 22+ yours 3/5 4/10 6/20 6/20");
  is("  the button names it", await tiSay(p, "act"), "Add 22+ points");
  const bad = [];
  for (const v of ["", "abc", "22.5", "0", "200", "-3", "2 2", "22.", "1e1"]) {
    await tiType(p, v);
    if (!(await p.isDisabled('[data-ti-part="act"] button')) || !/whole number, 1 to 199/.test(await tiSay(p, "act")) || /yours \d/.test(await tiTable(p)) || (await sels(p))) bad.push(JSON.stringify(v) + " " + await tiSay(p, "act"));
  }
  ok("what is not an N+ number adds nothing, and the last good one is not on the button", !bad.length, bad.join("; ") || "9 tried");
  await tiType(p, "20"); await tiTap(p, "form", "over");
  is("N+ to Over keeps the games it wins on: 20+ is over 19.5", await p.inputValue('[data-ti-in="line"]') + " " + await tiTable(p), "19.5 20+ ours 4/5 7/10 13/20 13/20; Over 19.5 yours 4/5 7/10 13/20 13/20");
  await tiType(p, "20");
  // Over 20: 22, 21, 23, 24, 22 of the last 10 and 21, 26, 22 before: 8. Exactly 20: 1, 2, 5, 5.
  is("Over 20 counts exactly 20 apart, as a push", await tiTable(p), "20+ ours 4/5 7/10 13/20 13/20; Over 20 yours 3/5 5/10 8/20 8/20; Exactly 20 push 1 2 5 5");
  await tiTap(p, "form", "under");
  is("Under 20, the same pushes", await tiTable(p), "20+ ours 4/5 7/10 13/20 13/20; Under 20 yours 1/5 3/10 7/20 7/20; Exactly 20 push 1 2 5 5");
  await tiType(p, "19.5");
  is("  a half point has none", await tiTable(p), "20+ ours 4/5 7/10 13/20 13/20; Under 19.5 yours 1/5 3/10 7/20 7/20");
  await tiType(p, "19.7");
  ok("  and 19.7 is not rounded into a line", await p.isDisabled('[data-ti-part="act"] button'));
  await tiTap(p, "form", "over"); await tiType(p, "21.5"); await tiTap(p, "put");
  is("what goes on the ticket is what the button named, and his needs no second check", await sels(p), "Marsh pts over 21.5 false");
  await tiTap(p, "form", "atleast");
  is("22+ is still another selection than over 21.5, and is offered in its place by name", await tiSay(p, "act"), "Change over 21.5 to 22+ points");
  await tiTap(p, "swap");
  is("  which leaves one, not two", await sels(p), "Marsh pts atleast 22 false");
  ok("  and says it is there", /✓ 22\+ points is on your ticket/.test(await tiSay(p, "act")));
  await p.goBack(); await p.waitForTimeout(80);
  ok("the phone's own back returns to the list, still in Ideas", (await p.isVisible(".tk-i-list")) && (await p.evaluate(() => location.hash)) === "#/ideas");
  ok("  where his number shows, and + is not offered for a second one", /On your ticket: 22\+ points/.test(await tiSay(p, "list")) && !(await p.$('[data-ti="add"][data-arg="' + idea("101", "pts", "atleast", 20) + '"]')));

  // --- anybody at all
  await p.fill('[data-ti-in="query"]', "odell");
  ok("a player who does not qualify is found by name, with no ranked list beside him", /1 player\. .*Max Odell HBR at RVL · 7:30 PM/.test(await tiSay(p, "list")) && !(await p.$(".tk-i-row")), await tiSay(p, "list"));
  await tiTap(p, "open", "108");
  is("  his average is 30, so it starts at 31+, called only a start", (await p.inputValue('[data-ti-in="line"]')) + " " + /only our starting number, near his season average/.test(await tiSay(p, "act")), "31 true");
  ok("  with why he is not listed", /Too few games for his club/.test(await tiSay(p, "more")));
  await tiTap(p, "step", "-1"); await tiTap(p, "put");
  is("  and he can be added", await sels(p), "Marsh pts atleast 22 false; Odell pts atleast 30 false");
  await tiTap(p, "back"); await p.fill('[data-ti-in="query"]', "zzz");
  ok("nobody found is said", /No NBA player matches “zzz”/.test(await tiSay(p, "list")));
  await p.fill('[data-ti-in="query"]', "");

  // --- what it must not say
  await p.click(".tk-i-how summary");
  const words = await p.innerText('[data-tk-view="ideas"]');
  ok("How it works carries what the replay found, and its limits", /68% of their games so far/.test(words) && /cleared it 66% of the time/.test(words) && /two old seasons/.test(words) && /only players who played/.test(words) && /no injury lists/.test(words) && /not a chance for tonight or a reason to bet/.test(words));
  ok("no break-even, payout, value or projection anywhere in Ideas", !/break.even|pays back|\$|projected|expected to|edge|\bEV\b|recommend|best bet|\bBET\b/.test(words) && !(await p.$('[data-tk-view="ideas"] .pick-pill')));
  await toTicket(p);
  const ticket = await p.innerText(".tk");
  ok("  and no count of past games on the ticket", (await p.isVisible('[data-tk-part="ticket"]')) && !(await p.isVisible(".tk-i-list")) && !/\d+\/\d+|last 10|season/i.test(ticket), "read");
  ok("no errors", !problems.length, problems.join("; ") || "clean");
  await p.close();
}

async function ideasConfirmChecks(browser, base) {
  const add = async (p) => { for (const a of [idea("101", "pts", "atleast", 20), idea("102", "pts", "atleast", 15), idea("103", "pts", "atleast", 20, "902")]) await tiTap(p, "add", a); await toTicket(p); };
  let { p, problems, now } = await openIdeas(browser, base);
  await add(p);
  await tkType(p, "total", "410"); await tkType(p, "stake", "25");
  const box = await tkSay(p, "confirm");
  ok("the button stands under the exact selections it confirms", /We chose these 3 numbers.*20\+ points Theo Marsh HBR at RVL · 7:30 PM 15\+ points Ivo Lang HBR at RVL · 7:30 PM 20\+ points Cole Adair CAP at SUM · 10:00 PM All 3 are on my slip/.test(box), box);
  ok("  and until then a typed total works nothing out", /Check the 3 numbers we chose/.test(await tkSay(p, "results")) && !(await p.$(".tk-pays")));
  await tkTap(p, "edit", idea("102", "pts", "atleast", 15));
  await p.fill("[data-tk-line]", "17"); await p.press("[data-tk-line]", "Tab"); await p.waitForTimeout(60);
  ok("one he changes is his, and leaves the list", /We chose these 2 numbers.*Theo Marsh.*Cole Adair CAP at SUM · 10:00 PM All 2 are/.test(await tkSay(p, "confirm")) && !/Lang/.test(await tkSay(p, "confirm")), await tkSay(p, "confirm"));
  await tkTap(p, "same");
  ok("one tap confirms the rest, no others, and the page works", (await sels(p)) === "Marsh pts atleast 20 false; Lang pts atleast 17 false; Adair pts atleast 20 false" && !(await p.$(".tk-confirm")) && (await tkType(p, "total", "410"), /\$127\.50/.test(await tkSay(p, "results"))), await tkSay(p, "results"));
  ok("no errors", !problems.length, problems.join("; ") || "clean");
  await p.close();

  // A tap meant for another list. The other tab is a real one, and this one was not told of it.
  const asleep = (x) => x.evaluate(() => { const tell = document.dispatchEvent.bind(document); document.dispatchEvent = (e) => e.type === "ticket:change" || tell(e); });
  const cases = [
    ["another tab changed a line", (q) => q.evaluate((id) => SP.ticket.edit(id, "atleast", 25), idea("101", "pts", "atleast", 20)), "Marsh pts atleast 25 false; Lang pts atleast 15 true; Adair pts atleast 20 true"],
    ["another tab took one off", (q) => q.evaluate((id) => SP.ticket.remove(id), idea("101", "pts", "atleast", 20)), "Lang pts atleast 15 true; Adair pts atleast 20 true"],
    ["another tab added one of ours", (q) => q.evaluate(() => { const s = SP.ticket.current().sels[0]; SP.ticket.add(Object.assign({}, s, { stat: "reb", line: 4 })); }), "Marsh pts atleast 20 true; Lang pts atleast 15 true; Adair pts atleast 20 true; Marsh reb atleast 4 true"],
  ];
  for (const [what, act, want] of cases) {
    ({ p } = await openIdeas(browser, base)); await add(p); await asleep(p);
    const q = await p.context().newPage();
    await q.clock.setFixedTime(new Date(TICKET_NOW));
    await q.goto(base + "/index.html", { waitUntil: "domcontentloaded" }); await q.waitForTimeout(150);
    await act(q); await tkTap(p, "same");
    ok(what + ": the old button confirms nothing, and says so", (await sels(p)) === want && /changed in another tab\. Nothing was confirmed/.test(await tkSay(p, "late")), (await sels(p)) + " | " + await tkSay(p, "late"));
    await tkTap(p, "same");
    ok("  the list drawn again can be confirmed", !/true/.test(await sels(p)), await sels(p));
    await p.close();
  }
  ({ p } = await openIdeas(browser, base)); await add(p);
  await p.clock.setFixedTime(new Date(Date.parse(TICKET_TIP.a) + 1000));
  await tkTap(p, "same");
  ok("a game that tipped off under the button: nothing is confirmed, and his other one is asked for alone", (await sels(p)) === "Adair pts atleast 20 true" && /started.*Nothing was confirmed/.test(await tkSay(p, "late")) && /We chose this number.*Cole Adair CAP at SUM · 10:00 PM It is on my slip/.test(await tkSay(p, "confirm")), await tkSay(p, "late"));
  // The button's own list, without the ticket check in front of it.
  const direct = await p.evaluate((ids) => [SP.ticket.confirm(ids), SP.ticket.confirm(""), SP.ticket.current().sels.map((s) => s.check).join()].join(), [idea("101", "pts", "atleast", 20), idea("103", "pts", "atleast", 20, "902")].join(" & "));
  ok("  and a list that is not exactly ours is refused by itself", direct === "false,false,true", direct);
  await p.close();

  // The same for adding: a started game, and a number replaced elsewhere.
  ({ p } = await openIdeas(browser, base));
  await tiTap(p, "open", "101|pts|20");
  await p.clock.setFixedTime(new Date(Date.parse(TICKET_TIP.a) + 1000));
  await tiTap(p, "put");
  ok("a game that tipped off under Add: nothing is added, and it says why", !(await sels(p)) && /Nothing was added/.test(await tkSay(p, "late")) && /has started, so he cannot be added/.test(await tiSay(p, "act")), (await tkSay(p, "late")) + " | " + await tiSay(p, "act"));
  ok("  by the game's name", /HBR at RVL has started\. Nothing was added/.test(await tkSay(p, "late")), await tkSay(p, "late"));
  await tiTap(p, "back");
  ok("  and that game's players are off the list", !/Theo Marsh|Ivo Lang/.test(await tiSay(p, "list")) && /Cole Adair/.test(await tiSay(p, "list")));
  await p.close();
  ({ p } = await openIdeas(browser, base));
  await p.clock.setFixedTime(new Date(Date.parse(TICKET_TIP.a) + 1000));
  await tiTap(p, "add", idea("101", "pts", "atleast", 20));
  ok("the same for a + in the list that was drawn before it", !(await sels(p)) && /HBR at RVL has started\. Nothing was added/.test(await tkSay(p, "late")) && !/Theo Marsh/.test(await tiSay(p, "list")), await tkSay(p, "late"));
  await p.close();
  ({ p } = await openIdeas(browser, base));
  await tiTap(p, "add", idea("101", "pts", "atleast", 20)); await tiTap(p, "open", "101|pts|20"); await tiType(p, "22"); await asleep(p);
  const q = await p.context().newPage();
  await q.clock.setFixedTime(new Date(TICKET_NOW));
  await q.goto(base + "/index.html", { waitUntil: "domcontentloaded" }); await q.waitForTimeout(150);
  await q.evaluate((id) => SP.ticket.remove(id), idea("101", "pts", "atleast", 20));
  await tiTap(p, "swap");
  ok("“Change 20+ to 22+” after another tab took 20+ off adds nothing, and is offered afresh", !(await sels(p)) && /Nothing was added/.test(await tkSay(p, "late")) && (await tiSay(p, "act")) === "Add 22+ points", (await tkSay(p, "late")) + " | " + await tiSay(p, "act"));
  await p.close();
}

async function ideasInjuryChecks(browser, base) {
  const inj = (p) => tiSay(p, "injury"), Healthy = /\bhealthy\b|will play|is playing\.$|all clear|no injuries|nobody is (hurt|injured)/i;
  let { p, now, problems } = await openIdeas(browser, base);
  ok("the list's own time is on the screen, and no mark is not good news", /Injury list read 6:00 PM\. 1 Out, left off, 1 to check first\. No mark does not mean he is playing/.test(await inj(p)), await inj(p));
  await tiTap(p, "open", "101|pts|20");
  ok("  nor on a player with no entry", /Not on ESPN’s injury list read 6:00 PM\. That does not confirm he is playing/.test(await tiSay(p, "head")));
  await tiTap(p, "back"); await p.fill('[data-ti-in="query"]', "thorn"); await tiTap(p, "open", "106");
  ok("a man listed as Out can still be opened, with what the list says and when", /Out on ESPN’s list, 12:06 PM/.test(await tiSay(p, "head")));
  await tiType(p, "20"); await tiTap(p, "put"); await toTicket(p);
  ok("  and the ticket repeats it", /Out Abe Thorn is Out on ESPN’s list, 12:06 PM/.test(await tkSay(p, "injury")), await tkSay(p, "injury"));

  // Half an hour on it is old. Then a new one cannot be had.
  now.hurt = (r) => r.abort();
  await tkAt(p, "2026-12-29T23:31:00Z"); await p.waitForTimeout(150);
  ok("31 minutes on, with no new one to be had, the ticket says the list is old and still marks him", /Abe Thorn is Out/.test(await tkSay(p, "injury")) && /The injury list is from 6:00 PM/.test(await tkSay(p, "injury")), await tkSay(p, "injury"));
  await toIdeas(p); await tiTap(p, "back");
  await p.fill('[data-ti-in="query"]', "");
  ok("  as does Ideas, which keeps him out of the list", /This injury list is from 6:00 PM\. It could not be read again/.test(await inj(p)) && /Left out/i.test(await tiSay(p, "list")), await inj(p));
  now.hurt = ESPN_LIST([["Theo Marsh", "101", "Out", "2026-12-29T23:30Z"]], "2026-12-29T23:31:00Z");
  await tiTap(p, "read"); await p.waitForTimeout(150);
  ok("read again: the new time, the new man out, and the old ones back in", /read 6:31 PM/.test(await inj(p)) && !/\|Theo Marsh/.test(await tiRows(p)) && /Abe Thorn/.test(await tiRows(p)), (await inj(p)) + " " + await tiRows(p));
  ok("no errors", !problems.length, problems.join("; ") || "clean");
  await p.close();

  // Every way the answer can be no answer.
  const j = (x) => (r) => r.fulfill({ contentType: "application/json", headers: { "access-control-allow-origin": "*" }, body: JSON.stringify(x) });
  const good = ESPN_LIST(IDEA_HURT), bad = {
    "no connection": (r) => r.abort(), "ESPN refuses it": (r) => r.fulfill({ status: 403, contentType: "text/html", body: "Access Denied" }), "not JSON": (r) => r.fulfill({ headers: { "access-control-allow-origin": "*" }, body: "<html>" }),
    "an empty list": j(Object.assign({}, good, { injuries: [] })), "clubs with nobody on them": j(Object.assign({}, good, { injuries: [{ id: "1", injuries: [] }] })), "no time of its own": j(Object.assign({}, good, { timestamp: null })), "not a success": j(Object.assign({}, good, { status: "error" })),
    "only entries with no id": j(ESPN_LIST([["Theo Marsh", null, "Out", "2026-12-29T17:00Z"]])),
  }, off = [];
  for (const how of Object.keys(bad)) {
    const got = await openIdeas(browser, base, {}, null, (n) => { n.hurt = bad[how]; });
    await got.p.waitForTimeout(120);
    const said = await tiSay(got.p, "injury"), rows = await tiRows(got.p);
    await tiTap(got.p, "open", "101|pts|20");
    const one = await tiSay(got.p, "head");
    await tiTap(got.p, "put"); await toTicket(got.p);
    const tick = await tkSay(got.p, "injury");
    if (!/did not load\. Nobody here has been checked/.test(said) || !/Theo Marsh/.test(rows) || !/his status is not known/.test(one) || !/Nobody on this ticket has been checked/.test(tick) || Healthy.test(said + one + tick)) off.push(how + ": " + [said, one, tick].join(" | "));
    await got.p.close();
  }
  ok("eight kinds of no answer: each says nobody has been checked, and ideas still work", !off.length, off.join("; ") || Object.keys(bad).join(", "));

  // An answer that came late, an old copy, and entries that name nobody.
  ({ p, now } = await openIdeas(browser, base, {}, null, (n) => { n.hurt = () => {}; }));
  ok("while it is on its way, nobody has been checked", /Until it is here, nobody has been checked/.test(await inj(p)), await inj(p));
  await p.close();
  ({ p } = await openIdeas(browser, base, {}, null, (n) => { n.hurt = ESPN_LIST(IDEA_HURT, "2026-12-29T20:00:00Z"); }));
  ok("a three-hour-old copy is old by its own time, however lately it was fetched", /This injury list is from 3:00 PM\. It may be out of date/.test(await inj(p)), await inj(p));
  await p.close();
  ({ p } = await openIdeas(browser, base, {}, null, (n) => {
    n.hurt = ESPN_LIST(IDEA_HURT.concat([["Theo Marsh", null, "Out", "2026-12-29T17:00Z"], ["Ivo Lang", "555", "Out", "2026-12-29T17:00Z"], ["Cole Adair", "103", "Out", "2026-12-29T17:00Z"]]));
    n.hurt.injuries[0].injuries[4].athlete.links.push({ href: "https://www.espn.com/nba/player/_/id/104/x" });
  }));
  const rows = await tiRows(p), said = await inj(p);
  ok("matched by ESPN id alone: a right name with no id, another man's id or two ids marks nobody", /Theo Marsh/.test(rows) && /Ivo Lang/.test(rows) && /Cole Adair/.test(rows), rows);
  ok("  and those that match nobody are counted out loud", /2 entries could not be matched to a player, so somebody hurt may not be marked/.test(said), said);
  await p.close();
}

async function ideasFailChecks(browser, base) {
  let { p } = await openIdeas(browser, base, {}, (d) => { d.insights.games = []; d.insights.games_failed = ["nba"]; });
  ok("games that failed to load are not “no games”", /did not load in this update.*There may still be some/.test(await tiSay(p, "stop")), await tiSay(p, "stop")); await p.close();
  ({ p } = await openIdeas(browser, base, {}, (d) => { d.insights.games = []; }));
  ok("no games is said, and + Team is still in the builder", /No NBA game still to come/.test(await tiSay(p, "stop")) && (await goRoute(p, "#/build"), await p.isVisible('[data-tk="teams"]'))); await p.close();
  const got = await openTicket(browser, base);
  await got.p.context().route("**/nba_player_logs.json*", (r) => r.fulfill({ status: 404, body: "" }));
  await goRoute(got.p, "#/ideas");
  ok("no game logs: no ideas and no search, said", /did not load, so there are no ideas and no search/.test(await tiSay(got.p, "stop")));
  await got.p.context().route("**/nba_player_logs.json*", (r) => r.fulfill({ contentType: "application/json", body: JSON.stringify(ideaLogs()) }));
  await tiTap(got.p, "logs"); await got.p.waitForTimeout(150);
  ok("  and Try again works", /Theo Marsh/.test(await tiRows(got.p))); await got.p.close();
  // A number ESPN left out, a box score nobody could read, and logs two days behind.
  ({ p } = await openIdeas(browser, base, {}, null, (n) => {
    n.logs.games.forEach((g) => g.rows.h.forEach((r) => { if (r[0] === "101" && g.id === "0i19") r[3] = null; }));
    n.logs.missing = [{ id: "x", d: "2026-12-27", h: "RVL", a: "OFF", why: "test" }]; n.logs.through = "2026-12-26";
  }));
  ok("late logs and an unread box score are said above the list", /through Dec 26\. Later games are not in yet\. 1 game could not be read/.test(await tiSay(p, "injury")), await tiSay(p, "injury"));
  ok("  a man whose club's game is unread is under Check first", /\|Ivo Lang\|/.test("|" + (await tiRows(p)).replace(/^.*; \|/, "")) || /; \|Ivo Lang/.test(await tiRows(p)), await tiRows(p));
  await tiTap(p, "open", "101|pts|20");
  // Without the last game's 22: 12/19, 6/9 of ten played, 3/4 of five.
  ok("  a game with no number is in no count, and is said", (await tiTable(p)) === "20+ ours 3/4 6/9 12/19 12/19" && /1 game left out: ESPN gives no number/.test(await tiSay(p, "counts")), await tiTable(p));
  await p.close();

  const tight = [];
  for (const w of [320, 390, 430]) {
    const { p: s, problems } = await openIdeas(browser, base, { viewport: { width: w, height: 800 } });
    const look = async (where) => {
      if (await s.evaluate(() => document.documentElement.scrollWidth > innerWidth)) tight.push(w + " " + where + " scrolls sideways");
      tight.push(...await s.$$eval(".tk button, .tk input, .tk summary", (els, at) => els.filter((e) => e.offsetParent && !e.closest(".tk-i-inj") && (e.getBoundingClientRect().height < 40 || e.getBoundingClientRect().right > innerWidth + 1 && !e.closest(".tk-i-chips"))).map((e) => at + " " + (e.textContent || e.getAttribute("data-ti-in")) + " is short or cut"), w + " " + where));
      tight.push(...await s.$$eval(".tk input", (els) => els.filter((e) => e.offsetParent && parseFloat(getComputedStyle(e).fontSize) < 16).map((e) => "an input would zoom")));
    };
    await look("list"); await tiTap(s, "add", idea("101", "pts", "atleast", 20)); await tiTap(s, "open", "102|pts|15");
    await tiTap(s, "pstat", "pra"); await tiTap(s, "form", "over"); await tiType(s, "20"); await look("player");
    await tiTap(s, "put"); await tiTap(s, "back"); await toTicket(s); await look("ticket");
    tight.push(...problems); await s.close();
  }
  ok("320, 390 and 430: no sideways scroll, nothing too small to tap or cut off, no field that zooms", !tight.length, tight.join("; "));
}

// The review of PR 115 (2026-12-29), each finding as the taps that showed it. They were run on the
// reviewed code, 03241d5, first, where they failed. A second tab here is a real one.
async function ideasReviewChecks(browser, base) {
  const asleep = (x) => x.evaluate(() => { const tell = document.dispatchEvent.bind(document); window.tkWake = () => tell(new Event("ticket:change")); document.dispatchEvent = (e) => e.type === "ticket:change" || tell(e); });
  const other = async (p) => { const q = await p.context().newPage(); await q.clock.setFixedTime(new Date(TICKET_NOW)); await q.goto(base + "/index.html", { waitUntil: "domcontentloaded" }); await q.waitForTimeout(150); return q; };
  const value = (p, name) => p.inputValue('[data-tk-in="' + name + '"]');
  let p, q, problems;

  // 1. The ticket is changed elsewhere, this tab is not told, and he comes back to it from Ideas.
  // What stands in every field must be what the figures are made of.
  const swaps = [
    ["the total", (x) => x.evaluate(() => SP.ticket.total("+210", Date.now())), (x) => value(x, "total"), "210", /\$77\.50/],
    ["the stake", (x) => x.evaluate(() => SP.ticket.change((d) => { d.stake = "50"; })), (x) => value(x, "stake"), "50", /worked out for \$50\.00/],
    ["the boost", (x) => x.evaluate(() => SP.ticket.change((d) => { d.offer.raw.boost = "50"; })), (x) => value(x, "term:boost"), "50", /50% would be|adds \$51\.25/],
    ["one's own odds", (x) => x.evaluate((id) => SP.ticket.price(id, "-900", Date.now()), LANG), (x) => value(x, "price:" + LANG), "900", /Ivo Lang is shorter|Does not fit/],
    ["the comparison", (x) => x.evaluate(() => SP.ticket.other("+300", Date.now())), (x) => value(x, "other"), "300", /./],
  ];
  for (const back of ["the phone's back", "the bar"]) for (const [what, change, field, want, says] of swaps) {
    ({ p, problems } = await openTicket(browser, base));
    await tkFill(p); await tkType(p, "stake", "25"); await tkType(p, "total", "410"); await tkTap(p, "offer"); await tkType(p, "term:boost", "30"); await p.click(".tk-terms summary"); await tkType(p, "term:floor", "500");
    await tkType(p, "price:" + LANG, "110"); await tkTap(p, "cmp"); await tkTap(p, "leave", LANG); await tkType(p, "other", "210");
    await asleep(p); q = await other(p);
    await toIdeas(p); await change(q);
    if (back === "the bar") await toTicket(p); else { await p.goBack(); await tkShows(p, "ticket"); }
    await p.evaluate(() => window.tkWake());
    const got = await field(p), said = await tkSay(p, "results");
    ok("1. " + what + " changed elsewhere, back by " + back + ": the field and the figures are one", got === want && says.test(said), "field " + got + " | " + said.slice(0, 150));
    ok("     and he is told", /changed in another tab/.test(await tkSay(p, "late")), await tkSay(p, "late"));
    await p.context().close();
  }
  // The same through the notice's own OK, which was there before Ideas was.
  ({ p } = await openTicket(browser, base)); await tkFill(p); await tkType(p, "stake", "25"); await tkType(p, "total", "410"); await asleep(p); q = await other(p);
  await q.evaluate(() => SP.ticket.total("+300", Date.now())); await tkTap(p, "cmp").catch(() => {});                  // refused: the notice comes up
  await q.evaluate(() => SP.ticket.total("+210", Date.now())); await tkTap(p, "ok");
  ok("1. the same when OK on the notice is what finds it", (await value(p, "total")) === "210" && /\$77\.50/.test(await tkSay(p, "results")), (await value(p, "total")) + " | " + await tkSay(p, "results"));
  await p.context().close();
  // And in the moment between a typed line being saved and the page being drawn.
  ({ p } = await openTicket(browser, base)); await tkFill(p); await tkType(p, "stake", "25"); await tkType(p, "total", "410"); await tkTap(p, "edit", MARSH);
  await p.evaluate(() => {
    const f = document.querySelector("[data-tk-line]"); f.value = "5.5"; f.dispatchEvent(new Event("change", { bubbles: true }));
    const d = JSON.parse(localStorage.getItem(SP.ticket.KEY)); d.stake = "50"; localStorage.setItem(SP.ticket.KEY, JSON.stringify(d));
  });
  await p.waitForTimeout(60);
  ok("1. the same between a line saved and the page drawn", (await value(p, "stake")) === "50", await value(p, "stake"));
  await p.context().close();

  // 2. The ticket's own editor takes exactly what is typed, or nothing, like Ideas.
  const M20 = idea("101", "pts", "atleast", 20);
  const edit = async () => { ({ p, problems } = await openIdeas(browser, base)); await tiTap(p, "add", M20); await toTicket(p); await tkType(p, "stake", "25"); await tkType(p, "total", "410"); await tkTap(p, "edit", M20); };
  const bad = [];
  await edit();
  for (const v of ["21.5", "", " ", "abc", "22abc", "2 2", "0", "-3", "200", "1e1", "22.", "19.99"]) {
    await p.fill("[data-tk-line]", v); await p.press("[data-tk-line]", "Tab"); await p.waitForTimeout(40);
    const s = await sels(p), pays = !!(await p.$(".tk-pays")), text = await tkSay(p, "ticket");
    if (s !== "Marsh pts atleast 20 true" || pays || !/whole number, 1 to 199/.test(text)) bad.push(JSON.stringify(v) + ": " + s + (pays ? " PAYS" : "") + (/whole number/.test(text) ? "" : " unsaid"));
  }
  ok("2. twelve N+ lines that are not: the ticket keeps 20+, unconfirmed, nothing is worked out, and it says why", !bad.length, bad.join("; ") || "12 tried");
  await p.fill("[data-tk-line]", "21.5"); await tkTap(p, "same").catch(() => {});
  ok("   the confirm button straight after 21.5 confirms nothing", (await sels(p)) === "Marsh pts atleast 20 true", await sels(p));
  await p.waitForTimeout(40);
  await p.fill("[data-tk-line]", "21.5"); await tkTap(p, "step", "1").catch(() => {});
  ok("   nor does + step from the number he had typed over", (await sels(p)) === "Marsh pts atleast 20 true", await sels(p));
  await p.fill("[data-tk-line]", "21.5"); await tkTap(p, "form", "over");
  ok("   21.5 and then Over is over 21.5, as in Ideas", (await sels(p)) === "Marsh pts over 21.5 false", await sels(p));
  bad.length = 0;
  for (const v of ["21.7", "0", "200", "199.75", "", "x"]) {
    await p.fill("[data-tk-line]", v); await p.press("[data-tk-line]", "Tab"); await p.waitForTimeout(40);
    if ((await sels(p)) !== "Marsh pts over 21.5 false" || await p.$(".tk-pays") || !/whole or half number/.test(await tkSay(p, "ticket"))) bad.push(JSON.stringify(v) + ": " + await sels(p));
  }
  ok("   six Over lines that are not", !bad.length, bad.join("; ") || "6 tried");
  await tkTap(p, "edit", (await tkDraft(p)).sels.map((s) => "prop|901|101|pts|over|" + s.line)[0]);
  ok("   closing the editor on one says it was not used", /“x” was not used\. .*Your ticket still has over 21\.5 points/.test(await tkSay(p, "late")), await tkSay(p, "late"));
  await tkTap(p, "edit", "prop|901|101|pts|over|21.5");
  await p.fill("[data-tk-line]", "22"); await p.press("[data-tk-line]", "Tab"); await p.waitForTimeout(40);
  ok("   a good one is taken, and everything works again", (await sels(p)) === "Marsh pts over 22 false" && (await tkType(p, "total", "410"), /\$127\.50/.test(await tkSay(p, "results"))), (await sels(p)) + " " + await tkSay(p, "results"));
  await p.context().close();
  // A phone can tap a button and leave the field as it is, with no change event at all.
  await edit();
  await p.evaluate(() => { document.querySelector("[data-tk-line]").value = "25"; document.querySelector('[data-tk="same"]').click(); }); await p.waitForTimeout(40);
  ok("2. confirm tapped with 25 typed and the field still open: 20+ is not what gets confirmed", !/atleast 20 false/.test(await sels(p)), await sels(p));
  await p.context().close();

  ok("no errors", !problems.length, problems.join("; ") || "clean");
}

async function ideasGameChecks(browser, base) {
  let p, problems;
  // 3. One club, two games to come. The list, the search and the panel each name one, and that one is added.
  const twice = (d) => d.insights.games.push({ id: "903", sport: "nba", start_utc: "2026-12-31T00:30:00Z", home: { abbr: "RVL" }, away: { abbr: "HBR" } });
  const games = async (x) => (((await tkDraft(x)) || { sels: [] }).sels).map((s) => s.game + " " + s.line).join("; ");
  ({ p, problems } = await openIdeas(browser, base, {}, twice));
  await tiTap(p, "game", "903"); await p.click('.tk-i-row [data-ti="open"]');
  ok("3. filtered to the later game, his page names it", /HBR at RVL · Tomorrow 7:30 PM/.test(await tiSay(p, "head")), await tiSay(p, "head"));
  await tiType(p, "22"); await tiTap(p, "put");
  ok("   and what is added is for it", (await games(p)) === "903 22", await games(p));
  await tiTap(p, "back"); await tiTap(p, "game", "901"); await p.click('.tk-i-row [data-ti="add"]'); await tiTap(p, "game", "903"); await p.click('.tk-i-row [data-ti="add"][data-arg*="|102|"]');
  await tiTap(p, "game", "901"); await p.click('.tk-i-row [data-ti="add"][data-arg*="|102|"]');
  ok("   the same number in both games is two selections", (await games(p)) === "903 22; 901 20; 903 15; 901 15", await games(p));
  await toTicket(p);
  ok("   and the confirm list says which game each is", /15\+ points Ivo Lang.*HBR at RVL · Tomorrow 7:30 PM.*15\+ points Ivo Lang.*HBR at RVL · 7:30 PM/.test(await tkSay(p, "confirm")), await tkSay(p, "confirm"));
  await toIdeas(p); await tiTap(p, "game", ""); await p.fill('[data-ti-in="query"]', "odell");
  ok("   the search offers each of his games by name", (await p.$$('.tk-i-found [data-ti="open"]')).length === 2, await tiSay(p, "list"));
  await p.click('.tk-i-found li:nth-child(2) [data-ti="open"]'); await tiType(p, "30"); await tiTap(p, "put");
  ok("   and adds for the one tapped", /; 903 30$/.test(await games(p)), await games(p));
  await p.context().close();
  // The first tips off with his page open: nothing slides to the second.
  ({ p } = await openIdeas(browser, base, {}, twice));
  await tiTap(p, "game", "901"); await p.click('.tk-i-row [data-ti="open"]'); await tiType(p, "22");
  await p.clock.setFixedTime(new Date(Date.parse(TICKET_TIP.a) + 1000));
  await tiTap(p, "put");
  ok("3. the earlier game tips off under Add: nothing is added for either", !(await games(p)) && /HBR at RVL has started\. Nothing was added/.test(await tkSay(p, "late")) && /open him again for his next game/.test(await tiSay(p, "act")), (await tkSay(p, "late")) + " | " + await tiSay(p, "act"));
  await p.context().close();
  // The later one is open when the earlier one tips off: it is still the later one.
  ({ p } = await openIdeas(browser, base, {}, twice));
  await tiTap(p, "game", "903"); await p.click('.tk-i-row [data-ti="open"]'); await tiType(p, "22");
  await tkAt(p, "2026-12-30T00:30:01Z"); await tiTap(p, "put");
  ok("   the later game is not lost when the earlier one starts", (await games(p)) === "903 22", await games(p));
  await p.context().close();

  ok("no errors", !problems.length, problems.join("; ") || "clean");
}

// Winners, Parlay and Ideas side by side (Ryan, 2026-12-30). Ideas and the builder are one page with
// two addresses, so what matters is what survives the way there and back, and what is asked for.
async function ideasSectionChecks(browser, base) {
  const start = async (edit, opts) => {
    const asked = { espn: 0, logs: 0, data: 0 };
    const got = await openTicket(browser, base, opts, null, (n) => { n.logs = ideaLogs(); n.hurt = ESPN_LIST(IDEA_HURT); if (edit) edit(n); });
    got.p.on("request", (r) => { const u = r.url(); if (/site\.api\.espn\.com/.test(u)) asked.espn++; else if (/nba_player_logs/.test(u)) asked.logs++; else if (/data\.json/.test(u)) asked.data++; });
    return Object.assign(got, { asked, reads: () => [asked.espn, asked.logs, asked.data].join() });
  };
  const at = (p) => p.evaluate(() => location.hash + " " + document.getElementById("insightsTitle").textContent + " " + [].map.call(document.querySelectorAll('.duo [aria-current="page"], .tab[aria-current="page"]'), (x) => x.textContent).join("+"));
  const back = async (p) => { await p.goBack(); await p.waitForTimeout(80); };
  const M20 = idea("101", "pts", "atleast", 20);

  // --- one tap, and what is read
  let { p, problems, asked, reads } = await start();
  ok("the app opens on Winners, with three names over it", (await at(p)) === "#/picks Picks Winners+Picks" && (await p.$$eval(".duo a", (x) => x.map((a) => a.textContent + a.getAttribute("href")).join())) === "Winners#/picks,Parlay#/parlay,Ideas#/ideas", await at(p));
  await p.click('.duo a[href="#/parlay"]'); await p.waitForTimeout(80);
  await p.click('.tk-switch a[href="#/build"]'); await p.waitForSelector(".tk"); await tkAt(p, "2026-12-29T23:06:00Z"); await p.waitForTimeout(80);
  ok("Winners, Parlay and an empty builder ask ESPN nothing and read no game logs, on coming back to the app too", asked.espn === 0 && asked.logs === 0, reads());
  ok("  the builder is Parlay's, opens on the ticket and has two views", (await at(p)) === "#/build Build your own Parlay+Picks" && (await p.$$eval(".tk-views button", (x) => x.map((b) => b.textContent).join())) === "Ticket,Bets" && /Build a ticket/.test(await tkSay(p, "ticket")), await at(p));
  await tkTap(p, "teams"); await tkTap(p, "team", "902|CAP"); await tkTap(p, "teams");
  ok("  a team on the ticket asks nothing either", asked.espn === 0, reads());
  await goRoute(p, "#/picks"); await p.click('.duo a[href="#/ideas"]'); await p.waitForSelector(".tk-i-list");
  ok("ONE TAP FROM WINNERS IS THE LIST, with a ticket already begun", (await at(p)) === "#/ideas Ideas Ideas+Picks" && /Theo Marsh/.test(await tiRows(p)) && !(await p.isVisible('[data-tk-view="ticket"]')) && /1 selection/.test(await p.innerText("#ticketBar")), await at(p));
  ok("  which reads each list once", asked.espn === 1 && asked.logs === 1, reads());
  ok("  and calls itself past games", /Past games, not tonight’s chance/.test(await tiSay(p, "list")) && !/break even|pays back/i.test(await p.innerText(".tk")));
  const was = reads();
  for (let i = 0; i < 4; i++) { await toTicket(p); await toIdeas(p); }
  ok("  four trips to the ticket and back read nothing again", reads() === was, reads());

  // --- the ticket, a line still open, and a player half looked at
  await tiTap(p, "add", M20); await toTicket(p);
  await tkTap(p, "same"); await tkType(p, "total", "410"); await tkType(p, "stake", "25"); await tkTap(p, "edit", M20);
  await p.evaluate(() => { const f = document.querySelector("[data-tk-line]"); f.value = "22"; location.hash = "#/ideas"; });    // no change event, as on a phone
  await tkShows(p, "ideas");
  ok("a line typed and left open is saved on the way to Ideas", /Marsh pts atleast 22 false/.test(await sels(p)), await sels(p));
  await back(p);
  ok("  and back is the ticket, its stake kept, without the total typed for 20+", (await at(p)).startsWith("#/build") && (await p.inputValue('[data-tk-in="stake"]')) === "25" && (await p.inputValue('[data-tk-in="total"]')) === "", await at(p));
  await tkType(p, "total", "620"); await tkTap(p, "view", "ideas"); await tkShows(p, "ideas");
  ok("+ Ideas on the ticket goes there too", (await at(p)).startsWith("#/ideas"));
  await tiTap(p, "game", "902"); await tiTap(p, "open", "103|pts|20"); await tiType(p, "23"); await toTicket(p);
  ok("the bar leads from a player to the ticket, every figure as it was", (await p.inputValue('[data-tk-in="total"]')) === "620" && /\$180\.00/.test(await tkSay(p, "results")), await tkSay(p, "results"));
  await back(p);
  const on = async () => (await p.isVisible("[data-ti-panel]")) && (await tiSay(p, "head")).includes("Cole Adair") && (await p.inputValue('[data-ti-in="line"]')) === "23";
  ok("  back is the same player, his 23 still typed", await on());
  await back(p);
  ok("  back again is the list, still that game", (await p.isVisible(".tk-i-list")) && (await p.getAttribute('[data-ti="game"][data-arg="902"]', "aria-pressed")) === "true" && (await at(p)).startsWith("#/ideas"));
  await p.goForward(); await p.waitForTimeout(80);
  ok("  and forward the player", await on());
  await goRoute(p, "#/picks"); await back(p); await p.waitForSelector(".tk-i-table");
  ok("Winners and back: the same player and number", await on());
  await toTicket(p); await toIdeas(p);
  ok("the name Ideas, tapped on the ticket, returns to him as well", await on());
  await tiTap(p, "back"); await p.waitForTimeout(80);
  ok("  and All ideas is the list, not a step out of Ideas", (await at(p)).startsWith("#/ideas") && (await p.isVisible(".tk-i-list")), await at(p));
  await tiTap(p, "open", "103|pts|20"); await p.click('.duo a[href="#/ideas"]'); await p.waitForTimeout(80);
  ok("Ideas tapped over an open player is the list", (await at(p)).startsWith("#/ideas") && (await p.isVisible(".tk-i-list")), await at(p));
  await goRoute(p, "#/"); await p.click("#ticketBar"); await tkShows(p, "ticket");
  ok("from Ideas to Who's Hot, the bar still opens the ticket", /Marsh/.test(await tkSay(p, "ticket")) && (await p.inputValue('[data-tk-in="total"]')) === "620");
  await goRoute(p, "#/games"); await p.click('.tab[data-route="picks"]'); await p.waitForTimeout(80);
  ok("Picks in the bottom bar is Winners, as before", (await at(p)).startsWith("#/picks"), await at(p));

  // --- a bet half settled
  await tbTicket(p); await tbOpen(p); await tkTap(p, "log");
  const bet = (await tbRead(p))[0], keys = (await tbKeys(p, "sp.bet")).length;
  await tbOpen(p, "bets"); await tbTap(p, "open", bet.id); await tbTap(p, "how", "fix");
  const field = await p.$eval(".tk [data-tb-in]", (x) => x.getAttribute("data-tb-in"));
  await p.fill('[data-tb-in="' + field + '"]', "33"); await toIdeas(p); await back(p);
  ok("a bet half corrected is as he left it after Ideas, and nothing was written", (await p.isVisible('[data-tk-view="bets"]')) && (await p.inputValue('[data-tb-in="' + field + '"]')) === "33" && (await tbKeys(p, "sp.bet")).length === keys);
  ok("no errors", !problems.length, problems.join("; ") || "clean");
  await p.context().close();

  // --- a player on the ticket still has the injury list, and a failure is not asked for at every step
  ({ p, asked, reads } = await start((n) => { n.hurt = (r) => r.abort(); }));
  await goRoute(p, "#/ideas"); await p.waitForSelector(".tk-i-list"); await p.waitForTimeout(80); await tiTap(p, "add", M20);
  for (let i = 0; i < 3; i++) { await toTicket(p); await toIdeas(p); }
  ok("a list that failed is not asked for again by going back and forth", asked.espn === 1, reads());
  await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(150); asked.espn = asked.logs = 0;
  await p.click("#ticketBar"); await tkShows(p, "ticket"); await p.waitForTimeout(80);
  ok("the ticket alone asks once, for the player on it, and reads no logs", asked.espn === 1 && asked.logs === 0 && /did not load\. Nobody on this ticket has been checked/.test(await tkSay(p, "injury")), reads() + " " + await tkSay(p, "injury"));
  await p.context().close();

  // --- the three names, on real widths, with the longest update time there is
  const tight = [];
  for (const width of [320, 375, 390, 430]) for (const now of [TICKET_NOW, "2026-12-31T23:00:00Z"]) {
    ({ p } = await start(null, { viewport: { width, height: 800 } })); await p.clock.setFixedTime(new Date(now));
    for (const hash of ["#/picks", "#/parlay", "#/ideas", "#/build"]) {
      await goRoute(p, hash); await p.waitForTimeout(60);
      const bad = await p.evaluate(() => {
        const out = [], box = (x) => x.getBoundingClientRect(), a = [].map.call(document.querySelectorAll(".duo a"), box), stamp = box(document.getElementById("insightsStamp"));
        const next = [].map.call(document.querySelectorAll("#insightsRoot *"), (x) => [x, box(x)]).filter(([x, b]) => !x.closest(".duo") && !x.children.length && b.height && b.width > 1 && b.top >= a[0].bottom - 1).map((x) => x[1].top);
        if (a.length !== 3 || a.some((b, i) => b.height < 44 || b.right > innerWidth - 10 || i && b.left < a[i - 1].right + 8 || Math.abs(b.top - a[0].top) > 1)) out.push("the names");
        if (stamp.height > 20 || stamp.right > innerWidth || stamp.top < a[0].bottom - 2) out.push("the update time");
        if (next.length && Math.min(...next) < stamp.bottom) out.push("something under the update time");
        if (document.documentElement.scrollWidth > innerWidth) out.push("sideways");
        return out;
      });
      tight.push(...bad.map((b) => width + " " + hash + " " + b));
    }
    await p.context().close();
  }
  ok("320, 375, 390 and 430: three names on one line, 44 tall, the update time under them on one", !tight.length, tight.join("; "));
}

// EACH TIME A PLAYER IS OPENED IS ITS OWN PLACE IN THE HISTORY (review of PR 118, 2026-12-30). Places were
// told apart by the player alone, so going back to Game 1 at 23+ gave Game 2 at 31+, and Add put that on
// the ticket. Failed on 1d94e0b first. HBR at RVL is on twice: 901 tonight, 903 tomorrow.
async function ideasHistoryChecks(browser, base) {
  const twice = (d) => d.insights.games.push({ id: "903", sport: "nba", start_utc: "2026-12-31T00:30:00Z", home: { abbr: "RVL" }, away: { abbr: "HBR" } });
  const wait = (p) => p.waitForTimeout(90);
  const go = async (p, n) => { await p.evaluate((k) => history.go(k), n); await wait(p); };
  const winners = async (p) => { await goRoute(p, "#/picks"); await wait(p); };
  const ideas = async (p) => { await p.click('.duo a[href="#/ideas"]'); await p.waitForSelector(".tk"); await wait(p); };
  const visit = async (p, game, stat, form, n) => { await tiTap(p, "game", game); await p.click('.tk-i-row [data-ti="open"][data-arg^="101|"]'); await tiTap(p, "pstat", stat); await tiTap(p, "form", form); await tiType(p, n); };
  // What stands on the screen, and what its button would add.
  const at = (p) => p.evaluate(() => {
    const e = document.querySelector("[data-ti-panel]"), box = e && e.querySelector('[data-ti-in="line"]'), b = e && e.querySelector('[data-ti="put"], [data-ti="swap"]');
    if (location.hash !== "#/ideas") return location.hash;
    return !e || e.hidden || !e.offsetParent ? "list" : e.querySelector(".tk-i-id p").textContent.replace(/^HBR at RVL · /, "") + " | " + box.value + " | " + (b ? b.getAttribute("data-arg") : "");
  });
  const G1 = "7:30 PM | 23 | prop|901|101|pts|atleast|23", G2 = "Tomorrow 7:30 PM | 31 | prop|903|101|pts|atleast|31";
  const is = (name, got, want) => ok(name, got === want, got === want ? got : got + " WANTED " + want);
  let p, problems;
  const start = async () => { ({ p, problems } = await openIdeas(browser, base, {}, twice)); };

  // --- the review's own steps
  await start();
  await visit(p, "901", "pts", "atleast", "23"); await winners(p); await ideas(p);
  await visit(p, "903", "pts", "atleast", "31");
  is("the second visit is the later game at 31+", await at(p), G2);
  await go(p, -1); is("  back is the list", await at(p), "list");
  await go(p, -2); is("BACK AT THE FIRST VISIT: the first game, 23+, and Add for exactly that", await at(p), G1);
  await tiTap(p, "put");
  is("  which is what goes on the ticket", (await tkDraft(p)).sels.map((s) => s.game + " " + s.form + " " + s.line).join("; "), "901 atleast 23");
  await go(p, 3); is("  and forward the second is still itself", await at(p), G2);
  await p.context().close();

  // --- one game, two numbers, another statistic and kind
  await start();
  await visit(p, "901", "pts", "atleast", "23"); await tiTap(p, "back"); await wait(p);
  await visit(p, "901", "reb", "under", "7.5"); await winners(p); await ideas(p);
  await visit(p, "901", "pts", "atleast", "31");
  await go(p, -3); is("the same game with another number: the statistic, kind and number of that visit", await at(p), "7:30 PM | 7.5 | prop|901|101|reb|under|7.5");
  await go(p, 3); is("  and the later one unmoved", await at(p), "7:30 PM | 31 | prop|901|101|pts|atleast|31");
  await tiType(p, "abc"); await winners(p); await go(p, -1);
  is("  what is not a number comes back as typed, and offers nothing", await at(p), "7:30 PM | abc | ");
  await p.context().close();

  // --- by way of the ticket, where the open player is kept
  await start(); await tiTap(p, "add", idea("102", "pts", "atleast", 15));
  await visit(p, "901", "pts", "atleast", "23"); await toTicket(p); await toIdeas(p);
  is("Ideas tapped on the ticket still returns to the open player", await at(p), G1);
  await tiType(p, "25"); await go(p, -2);
  is("  what he then changed there does not change the visit before the ticket", await at(p), G1);
  await go(p, 2); is("  and is kept in its own", await at(p), "7:30 PM | 25 | prop|901|101|pts|atleast|25");
  await tiTap(p, "back"); await wait(p); is("  All ideas is the list, still in Ideas", await at(p), "list");
  await visit(p, "903", "pts", "atleast", "31"); await toTicket(p);
  await go(p, -4); is("  several steps back at once, past the ticket: the first visit, not the last", await at(p), G1);
  await go(p, -1); is("  one more is the list he started from", await at(p), "list");
  await go(p, 5); is("  and all the way forward the ticket", await at(p), "#/build");
  await go(p, -5); is("  from the ticket straight to that list: the list, and nobody opened", await at(p), "list");
  await p.context().close();

  // --- a game that has begun, and the page loaded again
  await start();
  await visit(p, "901", "pts", "atleast", "23"); await winners(p); await ideas(p); await visit(p, "903", "pts", "atleast", "31"); await winners(p);
  await p.clock.setFixedTime(new Date(Date.parse(TICKET_TIP.a) + 1000)); await go(p, -4);
  ok("the first game has started: his page says so and does not offer the second", (await at(p)) === "7:30 PM | 23 | " && /HBR at RVL has started, so he cannot be added/.test(await tiSay(p, "act")), (await at(p)) + " " + await tiSay(p, "act"));
  await p.context().close();
  await start();
  await visit(p, "901", "pts", "atleast", "23"); await winners(p); await p.reload({ waitUntil: "domcontentloaded" }); await wait(p);
  await ideas(p); await visit(p, "903", "pts", "atleast", "31"); await go(p, -3);
  is("a visit from before the page was loaded again is the list, never a newer visit", await at(p), "list");
  ok("no errors", !problems.length, problems.join("; ") || "clean");
  await p.context().close();
}

async function ideasListChecks(browser, base) {
  let p;
  // 4. ESPN's list: whose entry it is, and when it is from.
  ({ p } = await openIdeas(browser, base));
  const inj = await p.evaluate((nowIso) => {
    const now = Date.parse(nowIso), R = SP.ideas.rule.readInjuries, web = (id, path) => ({ href: "https://www.espn.com/nba/" + (path || "player/_") + "/id/" + id + "/x" }), app = (id) => ({ href: "sportscenter://x-callback-url/showClubhouse?uid=s:40~l:46~a:" + id });
    const list = (athlete, at) => ({ timestamp: at === undefined ? nowIso : at, status: "success", injuries: [{ injuries: [{ status: "Out", date: nowIso, athlete: { links: [web(999)] } }, { status: "Out", date: nowIso, athlete }] }] });
    const who = (a) => { const r = R(list(a), now); return r ? Object.keys(r.by).filter((k) => k !== "999").join("+") + "/" + r.unmatched : "none"; };
    const when = (at) => { const r = R(list({ links: [web(101)] }, at), now); return r ? String((r.at - now) / 6e4) : "refused"; };
    return {
      whole: who({ links: [web(101), web(101, "player/gamelog/_"), app(101)] }), one: who({ links: [app(101)] }),
      inOne: who({ links: [{ href: "https://www.espn.com/nba/player/_/id/101/x?uid=s:40~l:46~a:102" }] }), two: who({ links: [web(101), app(102)] }), head: who({ links: [web(101)], headshot: { href: "https://a.espncdn.com/i/headshots/nba/players/full/102.png" } }), own: who({ id: "102", links: [web(101)] }), uid: who({ uid: "s:40~l:46~a:102", links: [web(101)] }),
      team: who({ links: [web(101, "team/_")] }), story: who({ links: [{ href: "https://www.espn.com/nba/story/_/id/101/x" }] }), league: who({ links: [{ href: "https://www.espn.com/wnba/player/_/id/101/x" }, { href: "sportscenter://x?uid=s:40~l:59~a:101" }] }), host: who({ links: [{ href: "https://example.com/nba/player/_/id/101/x" }] }), beside: who({ links: [web(101), web(7, "team/_")] }),
      tails: ["101abc", "101.5", "101-7"].map((x) => who({ links: [app(x)] })).concat(who({ headshot: { href: "https://a.espncdn.com/i/headshots/nba/players/full/101.pngbackup" } })),
      ends: [app("101&section=stats"), app("101#x")].map((l) => who({ links: [l] })).concat(who({ headshot: { href: "https://a.espncdn.com/i/headshots/nba/players/full/101.png?w=96" } })),
      now: when(nowIso), skew: when("2026-12-29T23:03:00Z"), ahead: when("2026-12-29T23:20:00Z"), year: when("2027-12-29T23:00:00Z"), old: when("2026-12-29T20:00:00Z"), bare: when("2026"), zone: when("2026-12-29T23:00:00"), words: when("Dec 29, 2026"), num: when(1798585200000),
    };
  }, TICKET_NOW);
  const is = (name, got, want) => ok(name, got === want, got === want ? got : got + " WANTED " + want);
  is("4. his web and app links agree: matched; an app link alone is enough", inj.whole + " " + inj.one, "101/0 101/0");
  is("   two ids in one link, in two links, or a picture, an id or a uid of somebody else: nobody is marked, and it is counted", [inj.inOne, inj.two, inj.head, inj.own, inj.uid].join(" "), "/1 /1 /1 /1 /1");
  is("   a team's id, a story's, another league's or another site's is not a player's", [inj.team, inj.story, inj.league, inj.host].join(" "), "/1 /1 /1 /1");
  is("   and beside his own it does no harm", inj.beside, "101/0");
  is("   an id that runs on into something else is none: a:101abc, a:101.5, 101.pngbackup", inj.tails.join(" "), "/1 /1 /1 /1");
  is("   and one that ends where a link's part ends is one", inj.ends.join(" "), "101/0 101/0 101/0");
  is("4. a list's time: now, and a clock three minutes off", inj.now + " " + inj.skew, "0 0");
  is("   from 20 minutes or a year ahead it is refused, not called new", inj.ahead + " " + inj.year, "refused refused");
  is("   three hours old is that old; a year, a time with no zone, words or a number are refused", [inj.old, inj.bare, inj.zone, inj.words, inj.num].join(" "), "-180 refused refused refused refused");
  await p.context().close();
  ({ p } = await openIdeas(browser, base, {}, null, (n) => { n.hurt = ESPN_LIST(IDEA_HURT, "2026-12-30T12:00:00Z"); }));
  ok("   on the page such a list has not loaded, and nobody has been checked", /did not load\. Nobody here has been checked/.test(await tiSay(p, "injury")), await tiSay(p, "injury"));
  await p.context().close();
  const got = await openIdeas(browser, base); p = got.p;
  got.now.hurt = ESPN_LIST([["Theo Marsh", "101", "Out", "2026-12-29T17:00Z"]], "2026-12-29T22:50:00Z");
  await tiTap(p, "read"); await p.waitForTimeout(120);
  ok("   an older copy does not take the place of a newer one already read", /read 6:00 PM/.test(await tiSay(p, "injury")) && /Theo Marsh/.test(await tiRows(p)), await tiSay(p, "injury"));
  await tkAt(p, "2026-12-29T21:00:00Z");
  ok("   a phone's clock put back does not keep a list new", !/Injury list read/.test(await tiSay(p, "injury")), await tiSay(p, "injury"));
  ok("no errors", !got.problems.length, got.problems.join("; ") || "clean");
  await p.context().close();
}

// The second review of PR 115 (2026-12-29). A line is changed and the next tap or key is on odds that are
// still on the screen for the ticket as it was: 25+ was given 20+'s +410 with its sign turned, over
// its own +620. Each was run on 66c7b17 first.
async function ticketLateChecks(browser, base) {
  const M20 = idea("101", "pts", "atleast", 20), M25 = idea("101", "pts", "atleast", 25), L15 = idea("102", "pts", "atleast", 15);
  const HOWS = ["tap", "click", "no change event", "before the redraw"];
  let p, problems;
  const quotes = async () => Object.fromEntries((await tkDraft(p)).quotes.map((q) => [q.key, q.american]));
  const field = (name) => p.$eval('[data-tk-in="' + name + '"]', (x) => (x.parentNode.querySelector("button") || { textContent: "" }).textContent.replace("−", "-") + x.value).catch(() => "gone");
  const start = async (two) => {
    ({ p, problems } = await openIdeas(browser, base, { hasTouch: true, isMobile: true }));
    await tiTap(p, "add", M20); if (two) await tiTap(p, "add", L15);
    await p.click("#ticketBar"); await tkTap(p, "same"); await tkType(p, "stake", "25"); await tkType(p, "total", "410");
  };
  const own = (key, a, at) => p.evaluate(([k, v, t]) => { SP.ticket.change((d) => { d.quotes.push({ key: k, american: v, at: t || Date.now() }); }); }, [key, a, at]);
  // He types 25 over 20 and the very next thing is a tap on `sel`.
  // `quiet` leaves the key itself out, as a browser that fills a field in can: only what comes after it is seen.
  const then = async (how, sel, v, quiet) => {
    await tkTap(p, "edit", M20);
    if (how === "tap" || how === "click") { await p.fill("[data-tk-line]", v || "25"); await p[how](sel); }
    else await p.evaluate(([h, q, x, s]) => {
      const f = document.querySelector("[data-tk-line]"); f.focus(); f.value = x; if (!s) f.dispatchEvent(new Event("input", { bubbles: true }));
      if (h === "before the redraw") f.dispatchEvent(new Event("change", { bubbles: true }));
      document.querySelector(q).click();
    }, [how, sel, v || "25", quiet]);
    await p.waitForTimeout(60);
  };
  const SIGN = (part) => '[data-tk-part="' + part + '"] [data-tk="sign"]';

  for (const how of HOWS) {
    await start(); await then(how, SIGN("total"));
    let q = await quotes(), f = await field("total");
    ok("1. the total's sign after 25 is typed (" + how + "): 25+ gets no odds nobody typed", (await sels(p)) === "Marsh pts atleast 25 false" && !(M25 in q) && q[M20] === 410 && f === "+" && !(await p.$(".tk-pays")), JSON.stringify(q) + " field " + f);
    if (how !== "tap" && how !== "click") ok("     and he is told the tap was not used", /not used/.test(await tkSay(p, "late")), await tkSay(p, "late"));
    await p.context().close();
    await start(); await own(M25, 620); await then(how, SIGN("total"));
    q = await quotes(); f = await field("total");
    ok("     and a +620 it already had stands", q[M25] === 620 && q[M20] === 410 && f === "+620", JSON.stringify(q) + " field " + f);
    await p.context().close();
    // Without Lang the ticket is Marsh alone, at +210.
    await start(true); await tkTap(p, "cmp"); await tkTap(p, "leave", L15); await tkType(p, "other", "210"); await then(how, SIGN("cmp"));
    q = await quotes();
    ok("2. the comparison's sign (" + how + "): the new shorter ticket gets none either", !(M25 in q) && q[M20] === 210, JSON.stringify(q));
    await tkType(p, "total", "500");
    ok("     so with the longer total typed nothing is compared yet", !/has to do/.test(await tkSay(p, "two")) && (await field("other")) === "+", (await field("other")) + " " + (await tkSay(p, "two")).slice(0, 200));
    await p.context().close();
  }

  // The same gap, for whatever else is still on the screen for the ticket as it was.
  for (const how of HOWS.slice(2)) {
    await start(); await tkAt(p, "2026-12-29T23:16:00Z"); await own(M25, 620, Date.parse("2026-12-29T23:05:00Z")); await then(how, '[data-tk="still"]', "25", true);
    ok("3. “Still +410” (" + how + ") does not renew the +620 he has not looked at", (await tkDraft(p)).quotes.filter((q) => q.key === M25)[0].at === Date.parse("2026-12-29T23:05:00Z"));
    await p.context().close();
    const type = async (name, v) => { await tkTap(p, "edit", M20); await p.evaluate(([h, n, x]) => {
      const f = document.querySelector("[data-tk-line]"), t = document.querySelector('[data-tk-in="' + n + '"]'); f.value = "25"; if (h === "before the redraw") f.dispatchEvent(new Event("change", { bubbles: true }));
      t.focus(); t.value = x; t.dispatchEvent(new Event("input", { bubbles: true }));
    }, [how, name, v]); await p.waitForTimeout(60); };
    await start(); await type("total", "4105");
    ok("     a key in the total (" + how + ") is not 25+'s", !(M25 in await quotes()) && (await sels(p)) === "Marsh pts atleast 25 false" && (await field("total")) === "+" && /not saved/.test(await tkSay(p, "late")), JSON.stringify(await quotes()) + " " + await tkSay(p, "late"));
    ok("       and he is still in that field, now for 25+", (await p.evaluate(() => document.activeElement.getAttribute("data-tk-in"))) === "total" && (await p.keyboard.type("620"), (await quotes())[M25] === 620), JSON.stringify(await quotes()));
    await p.context().close();
    await start(); await tkTap(p, "offer"); await tkType(p, "term:boost", "30"); await type("paid", "127.50");
    ok("     nor is a payout off the old slip", (await tkDraft(p)).paid === "", (await tkDraft(p)).paid);
    await p.context().close();
    await start(); await type("stake", "255");
    ok("     but the stake is his whatever the line is", (await tkDraft(p)).stake === "255" && (await field("stake")).endsWith("255") && (await sels(p)) === "Marsh pts atleast 25 false", (await tkDraft(p)).stake);
    await p.keyboard.type("0");
    ok("       and he types on at its end", (await tkDraft(p)).stake === "2550", (await tkDraft(p)).stake);
    await p.context().close();
    // Each one's own odds: Marsh's went with his line, Lang's did not.
    await start(true); await tkTap(p, "offer"); await p.click(".tk-terms summary"); await tkType(p, "term:floor", "500"); await tkType(p, "price:" + M20, "110"); await tkType(p, "price:" + L15, "120");
    const at = (n) => '.tk-odds:has([data-tk-in="' + n + '"]) [data-tk="sign"]', price = async () => (await tkDraft(p)).sels.map((s) => s.price).join("/");
    await then(how, at("price:" + M20)); const got = await price();
    ok("     the sign on his own odds (" + how + ") sets none for 25+, and he is told", got === "/-120" && /not used/.test(await tkSay(p, "late")), got + " " + await tkSay(p, "late"));
    await p.context().close();
    await start(true); await tkTap(p, "offer"); await p.click(".tk-terms summary"); await tkType(p, "term:floor", "500"); await tkType(p, "price:" + L15, "120"); await then(how, at("price:" + L15));
    ok("       on the other one's it does what it says", (await price()) === "/+120", await price());
    await p.context().close();
    await start(); await tkTap(p, "offer"); await p.click(".tk-terms summary"); await tkType(p, "term:floor", "500"); await then(how, at("term:floor"));
    ok("       and so it does on a term of the offer", (await tkDraft(p)).offer.raw.floor === "+500", (await tkDraft(p)).offer.raw.floor);
    await p.context().close();
    // A line that is not one: the total on the screen is not for what he typed.
    await start(); await then(how, SIGN("total"), "21.5"); const q = await quotes();
    ok("     with 21.5 typed (" + how + ") the total keeps its sign", q[M20] === 410 && (await field("total")) === "+410" && /not used/.test(await tkSay(p, "late")), JSON.stringify(q) + " " + await field("total"));
    await tkType(p, "total", "620");
    ok("       and takes none until the line is right", (await quotes())[M20] === 410 && (await field("total")) === "+410", JSON.stringify(await quotes()));
    await p.context().close();
  }

  // 4. No figure stands beside a line that is still being typed.
  await start(true); await tkTap(p, "cmp"); await tkTap(p, "leave", L15); await tkType(p, "other", "210");
  const shown = async () => [!!(await p.$(".tk-pays")), !!(await p.$(".tk-two"))].join();
  const was = await shown(); await tkTap(p, "edit", M20); await p.focus("[data-tk-line]"); await p.keyboard.press("End"); await p.keyboard.press("Backspace");
  const inIt = () => p.evaluate(() => { const f = document.activeElement; return (f.hasAttribute("data-tk-line") ? f.value + "@" + f.selectionStart : "lost"); });
  ok("4. one key in the line and every figure goes, before he leaves the field", was === "true,true" && (await shown()) === "false,false" && /Finish/.test(await tkSay(p, "results")), was + " then " + await shown());
  ok("     he keeps his place in it", (await inIt()) === "2@1", await inIt());
  await p.keyboard.type("0");
  ok("     back at 20 they return", (await shown()) === "true,true" && (await inIt()) === "20@2", (await shown()) + " " + await inIt());
  await p.keyboard.press("Backspace"); await p.keyboard.type("5"); await p.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));
  ok("     another drawing in between brings none back and takes no key away", (await shown()) === "false,false" && (await inIt()) === "25@2", (await shown()) + " " + await inIt());
  await p.keyboard.press("Tab"); await p.waitForTimeout(60);
  ok("     Tab saves it and goes on to +", (await sels(p)) === "Marsh pts atleast 25 false; Lang pts atleast 15 false" && (await p.evaluate(() => document.activeElement.getAttribute("data-tk") + document.activeElement.getAttribute("data-arg"))) === "step1", (await sels(p)) + " " + await p.evaluate(() => document.activeElement.outerHTML.slice(0, 90)));
  await p.fill("[data-tk-line]", "26"); await p.click('[data-tk-in="total"]'); await p.waitForTimeout(60); await p.keyboard.type("700");
  ok("     from the line straight into the total: what is typed there is the new ticket's", (await tkDraft(p)).typed === "+700" && /26/.test(await sels(p)), (await tkDraft(p)).typed + " " + await sels(p));
  ok("no errors", !problems.length, problems.join("; ") || "clean");
  await p.context().close();
}

// ------------------------------------------------------------------- his logged bets
// web/insights/ticket-journal.js. EVERY BET IS MADE UP and every sum is worked by hand here.
// $25 at +410 pays back 127.50. A 30% boost capped at $20 makes that 147.50.
const tbTap = (p, act, arg) => p.click('[data-tb="' + act + '"]' + (arg == null ? "" : '[data-arg="' + arg + '"]'));
const tbSay = (p) => p.$eval('[data-tk-view="bets"]', (x) => x.innerText.replace(/\s+/g, " ").trim());
const tbKeys = (p, pre) => p.evaluate((x) => Object.keys(localStorage).filter((k) => k.indexOf(x) === 0).sort(), pre || "sp.bet.");
const tbRead = (p) => p.evaluate(() => SP.tickets.read().bets.map((b) => ({ id: b.id, now: b.now, review: b.review, late: b.late, at: b.placed.at, t: b.placed.ticket, did: b.steps.map((e) => e.do).join() })));
const tbLogs = (p) => p.$$eval('[data-tk="log"]', (els) => els.map((e) => e.innerText.replace(/\s+/g, " ").trim()));
// The draft, put there through the page's own functions: what a thumb does is tested in "ticket".
async function tbTicket(p, o) {
  o = Object.assign({ stake: "25", total: "+410", boost: true }, o);
  await p.evaluate(([o, tip]) => {
    const T = SP.ticket, a = { game: "901", start: tip.a, home: "RVL", away: "HBR", club: "HBR" }, b = { game: "902", start: tip.b, home: "SUM", away: "CAP", club: "CAP" };
    const all = { marsh: { kind: "prop", ...a, player: "1", name: "Theo Marsh", stat: "ast", form: "over", line: 5.5 }, marsh2: { kind: "prop", ...a, player: "1", name: "Theo Marsh", stat: "pts", form: "atleast", line: 10 }, lang: { kind: "prop", ...a, player: "2", name: "Ivo Lang", stat: "pts", form: "atleast", line: 20 }, cap: { kind: "win", ...b, name: "Capital" } };
    T.clear();
    (o.sels || ["marsh", "lang", "cap"]).forEach((k) => T.add(all[k]));
    T.change((d) => { d.stake = o.stake; d.offer = o.boost ? { on: true, unit: "", types: [], raw: { boost: "30", min: "2", maxExtra: "20" } } : { on: false, unit: "", types: [], raw: {} }; });
    if (o.total) T.total(o.total, Date.now());
    if (o.paid) T.change((d) => { d.paid = o.paid; });
  }, [o, TICKET_TIP]);
}
async function tbOpen(p, view) {
  await p.evaluate(() => { location.hash = "#/games"; }); await p.waitForTimeout(40);
  await goRoute(p, "#/build"); await p.waitForSelector(".tk"); await tkTap(p, "view", view || "ticket");
}

async function betLogChecks(browser, base) {
  const { p, problems } = await openTicket(browser, base, { hasTouch: true, isMobile: true });
  const OLD = '{"entries":[{"made":"up"}],"removed":3,"exported_at":null}';
  await p.evaluate((v) => { localStorage.setItem("sp.offers.v1", v); localStorage.setItem("sp.offers.draft.v1", "{}"); }, OLD);
  await tbTicket(p); await tbOpen(p);
  ok("a typed boost gives two answers, each with what it pays", (await tbLogs(p)).join(" | ") === "Placed, boost on pays $147.50 | Placed, no boost pays $127.50", (await tbLogs(p)).join(" | "));
  await p.tap('[data-tk="log"]');
  let b = (await tbRead(p))[0], d = await tkDraft(p);
  ok("ONE TAP LOGS IT: exact selections, stake, odds, terms, expected payout and time", (await tbRead(p)).length === 1 && b.now.stake === 2500 && b.now.american === 410 && b.now.pays === 14750 && b.t.boost === "on" && b.t.boost_by === "you" && b.t.pays_from === "worked out" && b.t.slip === null &&
     b.t.plain === 12750 && b.t.boosted === 14750 && b.t.offer.raw.maxExtra === "20" && b.t.typed_at === "2026-12-29T23:00:00.000Z" && b.at === "2026-12-29T23:00:00.000Z" && !b.late &&
     b.t.sels.map((s) => [s.kind, s.game, s.player, s.stat, s.form, s.line].join(":")).join() === "prop:901:1:ast:over:5.5,prop:901:2:pts:atleast:20,win:902::::", JSON.stringify(b));
  ok("  Bets opens on it, the ticket is cleared and the used boost with it, the stake stays", /Logged\. If it is not right/.test(await tbSay(p)) && !d.sels.length && !d.offer.on && d.stake === "25" && !d.quotes.length, await tbSay(p));
  ok("  a selection has room for a price somebody read, and no word of where it came from", b.t.sels.every((s) => s.odds === null) && !/idea|level|share/i.test(JSON.stringify(b.t)));

  // The slip's own payout, a total gone old, one's own odds, no boost.
  await tbTicket(p, { paid: "147.40", sels: ["marsh", "cap"] }); await tbOpen(p);
  ok("a payout typed off the slip leaves one button, and it is that payout", (await tbLogs(p)).join() === "Placed pays $147.40", (await tbLogs(p)).join());
  await p.evaluate(() => SP.ticket.price("prop|901|1|ast|over|5.5", "-120", Date.now())); await p.evaluate(() => SP.ticket.change((x) => { x.paid = "147.40"; }));
  await tkAt(p, "2026-12-29T23:40:00Z");
  ok("a total 40 minutes old is asked about for a payout, and can still be logged", /You typed \+410 at 6:00 PM/.test(await tkSay(p, "results")) && !(await p.$(".tk-pays")) && (await tbLogs(p)).join() === "Placed pays $147.40", await tkSay(p, "log"));
  await tkTap(p, "log");
  b = (await tbRead(p))[0];
  ok("  with the slip's figure and the sum kept apart, and one price with its time", b.t.slip === 14740 && b.t.pays === 14740 && b.t.boosted === 14750 && b.t.boost_by === "slip" && b.t.sels[0].odds.american === -120 && b.t.sels[0].odds.from === "typed" && b.at === "2026-12-29T23:40:00.000Z" && b.t.typed_at === "2026-12-29T23:00:00.000Z", JSON.stringify(b.t));
  await tbTicket(p, { boost: false, sels: ["lang", "cap"], total: "+200" }); await tbOpen(p);
  ok("no boost, one button", (await tbLogs(p)).join() === "Placed pays $75.00", (await tbLogs(p)).join());

  // What may not be logged.
  await p.evaluate(() => SP.ticket.change((x) => { x.sels[0].check = true; })); await tbOpen(p);
  ok("a number we chose is not logged before he confirms it", !(await tbLogs(p)).length);
  await tbTicket(p, { total: "" }); await tbOpen(p);
  ok("without a total there is no button, and it says why", !(await tbLogs(p)).length && /Type its total and stake above/.test(await tkSay(p, "log")));
  // A line typed and the button tapped with nothing between: the odds are another ticket's.
  await tbTicket(p, { sels: ["marsh", "lang"] }); await tbOpen(p);
  let n = (await tbRead(p)).length;
  await tkTap(p, "edit", MARSH);
  await p.evaluate(() => { const f = document.querySelector("[data-tk-line]"); f.focus(); f.value = "7.5"; document.querySelector('[data-tk="log"]').click(); });
  await p.waitForTimeout(60);
  ok("A LINE CHANGED UNDER THE TAP LOGS NOTHING", (await tbRead(p)).length === n && /Nothing was logged/.test(await tkSay(p, "late")), await tkSay(p, "late"));
  await tbTicket(p, { sels: ["marsh", "lang"] }); await tbOpen(p);
  await p.evaluate(() => { const raw = JSON.parse(localStorage.getItem(SP.ticket.KEY)); raw.stake = "50"; localStorage.setItem(SP.ticket.KEY, JSON.stringify(raw)); document.querySelector('[data-tk="log"]').click(); });
  ok("  nor does one drawn before another tab changed the stake", (await tbRead(p)).length === n && /Nothing was logged/.test(await tkSay(p, "late")), await tkSay(p, "late"));

  // Storage that refuses.
  await tbTicket(p, { sels: ["marsh", "lang"] }); await tbOpen(p);
  await p.evaluate(() => { const was = Storage.prototype.setItem; Storage.prototype.setItem = function (k, v) { if (/^sp\.bet\./.test(k)) throw new Error("full"); return was.call(this, k, v); }; });
  await tkTap(p, "log");
  ok("a browser that will not save says Not logged, and the ticket is still there", /Not logged/.test(await tkSay(p, "late")) && (await tkDraft(p)).sels.length === 2 && (await tbRead(p)).length === n && !(await p.isVisible('[data-tk-view="bets"]')), await tkSay(p, "late"));
  ok("THE BOOST CALCULATOR'S JOURNAL IS BYTE FOR BYTE WHAT IT WAS", (await p.evaluate(() => localStorage.getItem("sp.offers.v1") + localStorage.getItem("sp.offers.draft.v1"))) === OLD + "{}" && (await tbKeys(p, "sp.offers")).length === 2);
  ok("no errors", !problems.length, problems.join("; "));
  await p.context().close();
}

async function betTwiceChecks(browser, base) {
  let { p, problems } = await openTicket(browser, base);
  const second = async () => { const q = await p.context().newPage(); await q.clock.setFixedTime(new Date(TICKET_NOW)); await q.goto(base + "/index.html", { waitUntil: "domcontentloaded" }); await q.waitForTimeout(150); return q; };
  const wipe = () => p.evaluate(() => Object.keys(localStorage).filter((k) => /^sp\.(bet|left)/.test(k)).forEach((k) => localStorage.removeItem(k)));
  // A double tap, on the button as it was drawn.
  await tbTicket(p); await tbOpen(p);
  await p.evaluate(() => { const b = document.querySelector('[data-tk="log"]'); b.click(); b.click(); });
  await p.dblclick('[data-tk="view"]');
  ok("a double tap is one bet", (await tbRead(p)).length === 1 && (await tbKeys(p)).length === 1);
  // Two tabs on one ticket, tapped together, several times over.
  const q = await second(); let most = 0, least = 9, bad = 0;
  for (let i = 0; i < 8; i++) {
    await wipe(); await tbTicket(p); await tbOpen(p); await tbOpen(q);
    await Promise.all([p, q].map((x) => x.evaluate(() => document.querySelector('[data-tk="log"]').click()).catch(() => {})));
    const all = await tbRead(p); most = Math.max(most, all.length); least = Math.min(least, all.length); bad += all.filter((b) => b.review).length;
  }
  ok("two tabs tapped together, eight times: one bet each time", most === 1 && least === 1 && !bad, [least, most, bad].join());
  await q.close();
  // The worst order, forced: the other tab saves after this one has looked and before it writes.
  const between = async (which) => {
    await wipe(); await tbTicket(p); await tbOpen(p);
    await p.evaluate((i) => {
      const was = Storage.prototype.setItem, d = SP.ticket.current(), o = SP.tickets.options(d).list[i].ticket; let once = false;
      Storage.prototype.setItem = function (k, v) {
        if (/^sp\.bet\./.test(k) && !once) { once = true; const raw = JSON.stringify({ v: 1, bet: d.id, do: "placed", at: new Date(Date.now() + 3).toISOString(), after: [], ticket: o, now: { stake: o.stake, american: o.american, pays: o.pays, as: null, back: null, gone: false } }); was.call(this, "sp.bet." + d.id + "." + SP.ticket.hash(raw), raw); }
        return was.call(this, k, v);
      };
      document.querySelector('[data-tk="log"]').click(); Storage.prototype.setItem = was;
    }, which);
    return tbRead(p);
  };
  let r = await between(0);
  ok("WITH NO LOCK: both tabs wrote, neither write was lost, and it is one bet of $25", r.length === 1 && (await tbKeys(p)).length === 2 && !r[0].review && (await p.evaluate(() => SP.tickets.totals(SP.tickets.read(), Date.now()).open.stake)) === 2500, JSON.stringify(r.map((x) => x.did)));
  r = await between(1);
  ok("  and if they said different things it asks, and counts neither", r.length === 1 && r[0].review && /Needs a look.*2 versions/.test(await tbSay(p)) && (await p.evaluate(() => SP.tickets.totals(SP.tickets.read(), Date.now()).open.n)) === 0, await tbSay(p));
  // The page dies between the bet and the ticket being put away.
  await wipe(); await tbTicket(p); await tbOpen(p);
  await p.evaluate(() => { const was = Storage.prototype.setItem; let dead = false; Storage.prototype.setItem = function (k, v) { if (dead) return; was.call(this, k, v); if (/^sp\.bet\./.test(k)) dead = true; }; document.querySelector('[data-tk="log"]').click(); });
  ok("cut off after the bet was saved, the draft is still stored", (await tkDraft(p)).sels.length === 3 && (await tbKeys(p)).length === 1);
  await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(200); await tbOpen(p);
  ok("  and the next look puts it away: one bet, and nothing to log twice", (await tkDraft(p)).sels.length === 0 && (await tbRead(p)).length === 1 && !(await tbLogs(p)).length);
  // Meant: the same ticket, built again.
  await tbTicket(p); await tbOpen(p);
  ok("THE SAME TICKET BUILT AGAIN is named as one he has, and the button says again", /already logged this same ticket, 6:00 PM, for \$25\.00\. Tap only if you placed another/.test(await tkSay(p, "log")) && /^Placed again, boost on/.test((await tbLogs(p))[0]), await tkSay(p, "log"));
  await tkTap(p, "log");
  ok("  and then it is a second bet", (await tbRead(p)).length === 2 && (await p.evaluate(() => SP.tickets.totals(SP.tickets.read(), Date.now()).open.stake)) === 5000);
  // A draft saved by the page as it was before tickets had names.
  await wipe();
  await tbTicket(p); await p.evaluate(() => { const d = JSON.parse(localStorage.getItem(SP.ticket.KEY)); delete d.id; delete d.rest; localStorage.setItem(SP.ticket.KEY, JSON.stringify(d)); });
  const q2 = await second(), names = await Promise.all([p, q2].map((x) => x.evaluate(() => SP.ticket.current().id)));
  ok("a draft from before this release gets one name in both tabs", names[0] === names[1] && names[0].length > 4, names.join());
  ok("no errors", !problems.length, problems.join("; "));
  await p.context().close();
}

async function betTipoffChecks(browser, base) {
  const AFTER = "2026-12-30T00:36:00Z", kept = (p) => tkSay(p, "left"), whole = (x) => /HBR at RVL has started\. This was your ticket\. Did you place it\?.*Theo Marsh Over 5\.5 assists.*Ivo Lang 20\+ points.*Capital To win.*\$25\.00 at \+410, typed 6:00 PM/.test(x);
  // Every way the draft gets read after a tipoff, each from a phone that has only the stored draft.
  const ways = {
    "coming back from the background": async (p) => { await tkAt(p, AFTER); },
    "a reload on Winners": async (p) => { await p.clock.setFixedTime(new Date(AFTER)); await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(200); },
    "moving to another page": async (p) => { await p.clock.setFixedTime(new Date(AFTER)); await goRoute(p, "#/games"); },
    "another tab opening": async (p) => { const q = await p.context().newPage(); await q.clock.setFixedTime(new Date(AFTER)); await q.goto(base + "/index.html", { waitUntil: "domcontentloaded" }); await q.waitForTimeout(150); await q.close(); await p.clock.setFixedTime(new Date(AFTER)); },
    "adding a selection first": async (p) => { await p.clock.setFixedTime(new Date(AFTER)); await p.evaluate((t) => { SP.ticket.add({ kind: "win", game: "902", start: t, home: "SUM", away: "CAP", club: "SUM", name: "Summit" }); }, TICKET_TIP.b); },
    "typing a total first": async (p) => { await p.clock.setFixedTime(new Date(AFTER)); await p.evaluate(() => SP.ticket.total("+150", Date.now())); },
    "seven hours after the total was typed": async (p) => { await p.evaluate(() => { const d = JSON.parse(localStorage.getItem(SP.ticket.KEY)); d.quotes[0].at -= 6.5 * 36e5; localStorage.setItem(SP.ticket.KEY, JSON.stringify(d)); SP.ticket.change(() => {}); }); await tkAt(p, AFTER); }
  };
  const lost = [];
  for (const [name, go] of Object.entries(ways)) {
    const { p, problems } = await openTicket(browser, base);
    await tbTicket(p); await go(p); await tbOpen(p);
    const x = await kept(p), all = await tbRead(p);
    if (!(whole(x) || name.indexOf("seven") === 0 && /\$25\.00 at \+410/.test(x) && /Marsh.*Lang.*Capital/.test(x)) || all.length || (await tbKeys(p, "sp.left.")).length !== 1 || problems.length) lost.push(name + ": " + x + problems.join());
    await p.context().close();
  }
  ok("THE WHOLE TICKET IS KEPT, whatever reads the draft first (" + Object.keys(ways).length + " ways), and nothing is logged", !lost.length, lost.join(" || "));

  let { p, problems } = await openTicket(browser, base);
  await tbTicket(p); await tbOpen(p); await tkAt(p, AFTER);
  const d = await tkDraft(p);
  ok("the ticket itself has only what can still be bet: one selection, no total, no payout", d.sels.length === 1 && !d.quotes.length && d.typed === "" && !(await p.$(".tk-pays")) && !(await tbLogs(p)).length, JSON.stringify(d.sels.map((s) => s.name)));
  await goRoute(p, "#/games");
  ok("  the bar asks on every other page", /Game started\. Did you place it\?/.test(await p.innerText("#ticketBar")));
  await tbOpen(p);
  await tbTap(p, "log");
  let b = (await tbRead(p))[0];
  ok("one tap logs it as it stood, marked late", b.t.sels.length === 3 && b.now.stake === 2500 && b.now.pays === 14750 && b.late && b.t.rescued && b.at === "2026-12-30T00:36:00.000Z" && b.t.typed_at === "2026-12-29T23:00:00.000Z" && /after tipoff/.test(await tbSay(p)), JSON.stringify(b));
  await tbOpen(p);
  ok("  the question is gone, and what is left on the ticket is untouched", (await kept(p)) === "" && (await tkDraft(p)).sels.length === 1 && !(await tbKeys(p, "sp.left.")).length);
  await tkAt(p, "2026-12-30T03:05:00Z");
  ok("  and the leftovers are not asked about when their own game starts", (await kept(p)) === "" && !(await tkDraft(p)).sels.length);
  await p.context().close();

  ({ p, problems } = await openTicket(browser, base));
  await tbTicket(p); await tbOpen(p); await tkAt(p, AFTER);
  await tbTap(p, "drop"); await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(200); await tbOpen(p);
  ok("“I did not place it” is the end of it", (await kept(p)) === "" && !(await tbRead(p)).length);
  // No total was typed, and a number was still ours.
  await p.clock.setFixedTime(new Date(TICKET_NOW)); await tbTicket(p, { total: "" }); await p.evaluate(() => SP.ticket.change((x) => { x.sels[1].check = true; })); await tkAt(p, AFTER);
  ok("a number we chose is asked about before anything else", /We chose this number: Ivo Lang 20\+ points/.test(await kept(p)) && !(await p.$('[data-tb="log"]')), await kept(p));
  await tbTap(p, "sure");
  await p.click('.tk-b-left [data-signed]'); await p.keyboard.type("410"); await tbTap(p, "ask");
  ok("a total never typed can be copied off the bet, on this ticket only", (await p.$$eval('[data-tb="log"]', (e) => e.map((x) => x.innerText.replace(/\s+/g, " ")).join("|"))) === "Placed, boost on pays $147.50|Placed, no boost pays $127.50" && !(await tkDraft(p)).quotes.length, await kept(p));
  await tbTap(p, "log");
  b = (await tbRead(p))[0];
  ok("  and the time it was typed is the time it was typed", b.t.typed_at === "2026-12-30T00:36:00.000Z" && b.now.american === 410 && b.late, JSON.stringify(b && b.t.typed_at));
  await p.context().close();

  // The copy cannot be saved: the stored draft must not be cut down.
  ({ p, problems } = await openTicket(browser, base));
  await tbTicket(p); await tbOpen(p);
  await p.evaluate(() => { const was = Storage.prototype.setItem; Storage.prototype.setItem = function (k, v) { if (/^sp\.left\./.test(k)) throw new Error("full"); return was.call(this, k, v); }; });
  await tkAt(p, AFTER);
  ok("NO ROOM FOR THE COPY: it is said, the question is still asked, and the stored ticket is left whole", /would not keep the ticket/.test(await tkSay(p, "note")) && whole(await kept(p)) && (await tkDraft(p)).sels.length === 3, await tkSay(p, "note"));
  await tkTap(p, "remove", CAP);
  ok("  even after he changes something else", (await tkDraft(p)).sels.length === 3);
  await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(200); await tbOpen(p);
  ok("  and with room again the next look keeps it", whole(await kept(p)) && (await tbKeys(p, "sp.left.")).length === 1);
  // Logged, then cut off before the copy was put away.
  await p.evaluate(() => { const was = Storage.prototype.removeItem; Storage.prototype.removeItem = function (k) { if (!/^sp\.left\./.test(k)) was.call(this, k); }; });
  await tbTap(p, "log"); await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(200); await tbOpen(p);
  ok("logged and cut off: not asked again, and one bet", (await kept(p)) === "" && (await tbRead(p)).length === 1 && !(await tbKeys(p, "sp.left.")).length);
  await p.evaluate(() => localStorage.setItem("sp.left.broken1", "{no")); await tbOpen(p);
  ok("a copy that cannot be read is said, not dropped", /could not be read\. If you placed it, it is not logged/.test(await kept(p)));
  ok("no errors", !problems.length, problems.join("; "));
  await p.context().close();
}

async function betSettleChecks(browser, base) {
  const { p, problems } = await openTicket(browser, base);
  const add = async (o) => { await tbTicket(p, o); await tbOpen(p); await tkTap(p, "log"); return (await tbRead(p)).filter((b) => b.now.as === null && !b.now.gone && b.did === "placed").map((b) => b.id); };
  const open = async (id) => { await tbOpen(p, "bets"); await tbTap(p, "open", id); };
  const ids = [];
  for (const o of [{ sels: ["marsh", "cap"] }, { sels: ["lang", "cap"], stake: "20" }, { sels: ["marsh", "lang"], stake: "10", boost: false }, { sels: ["marsh", "marsh2", "cap"], stake: "30", boost: false, total: "+200" }]) ids.push((await add(o)).filter((x) => !ids.includes(x))[0]);

  // Open stakes: 25 + 20 + 10 + 30 = 85. HBR at RVL is on all four. Marsh is on three (25 + 10 + 30 = 65), twice on
  // the last one. Lang is on two (20 + 10 = 30). CAP at SUM is on three (25 + 20 + 30 = 75).
  const e = await p.evaluate(() => { const x = SP.tickets.exposure(SP.tickets.read().bets), f = (m) => Object.values(m).map((y) => [y.name, y.n, y.stake].join(":")).sort().join(); return f(x.games) + " | " + f(x.players); });
  ok("A STAKE COUNTS ONCE for a player and once for a game, however many selections", e === "CAP at SUM:3:7500,HBR at RVL:4:8500 | Ivo Lang:2:3000,Theo Marsh:3:6500", e);
  await tbTicket(p, { sels: ["marsh"], boost: false }); await tbOpen(p);
  ok("  and the ticket says so before he bets", /Already on your open bets Theo Marsh 3 bets, \$65\.00 HBR at RVL 4 bets, \$85\.00 Only bets logged here/.test(await tkSay(p, "riding")), await tkSay(p, "riding"));
  await p.evaluate(() => SP.ticket.clear());

  await open(ids[0]); await tbTap(p, "settle", "won");
  ok("it cannot have won before its last game starts", /has not started, so it cannot have won/.test(await tbSay(p)) && (await tbRead(p)).every((b) => b.now.as === null));
  await tbTap(p, "settle", "lost");
  ok("  or lost before any has", /cannot have lost yet/.test(await tbSay(p)));
  await tkAt(p, "2026-12-30T06:00:00Z");
  await open(ids[0]);
  ok("expected is called expected, and where it came from", /Won uses \$147\.50, which is worked out, not read off DraftKings/.test(await tbSay(p)) && /Expected payout \$147\.50 worked out/.test(await tbSay(p)) && /30% on, you said/.test(await tbSay(p)), await tbSay(p));
  await tbTap(p, "how", "other"); await p.fill('[data-tb-in="back"]', "141.20"); await tbTap(p, "other", "won");
  let b = (await tbRead(p)).filter((x) => x.id === ids[0])[0];
  ok("a win that paid something else: $141.20 back on $25 is +$116.20, and $147.50 is still what was expected", b.now.back === 14120 && b.now.pays === 14750 && b.t.pays === 14750 && /\+\$116\.20/.test(await tbSay(p)) && /Expected if it won: \$147\.50/.test(await tbSay(p)), await tbSay(p));
  ok("  with no word on what the boost earned", !/boost (added|earned|made|gave)|from the boost/i.test(await tbSay(p)));
  await open(ids[1]); await tbTap(p, "settle", "lost");
  await open(ids[2]); await tbTap(p, "settle", "refunded");
  await open(ids[3]); await tbTap(p, "how", "other"); await tbTap(p, "other", "repriced");
  ok("nothing typed is not zero", /Type what came back/.test(await tbSay(p)) && (await tbRead(p)).filter((x) => x.id === ids[3])[0].now.as === null);
  await p.fill('[data-tb-in="back"]', "52.35"); await tbTap(p, "other", "repriced");
  // Staked 25 + 20 + 10 + 30 = 85.00. Back 141.20 + 0 + 10 + 52.35 = 203.55. Profit 118.55.
  await tbOpen(p, "bets");
  ok("$85.00 staked, $203.55 back, +$118.55, to the cent", /4 settled bets \+\$118\.55 Staked \$85\.00, got back \$203\.55/.test(await tbSay(p)) && !/Logged before tipoff/.test(await tbSay(p)), (await tbSay(p)).slice(0, 200));

  // One logged late, settled for less than its stake.
  await p.evaluate((t) => { const T = SP.ticket; T.change((d) => { d.stake = "40"; }); }, 0);
  await p.clock.setFixedTime(new Date(TICKET_NOW)); await tbTicket(p, { stake: "40", boost: false }); await tkAt(p, "2026-12-30T00:40:00Z"); await tbOpen(p); await tbTap(p, "log");
  const late = (await tbRead(p)).filter((x) => x.late)[0].id;
  await open(late); await tbTap(p, "how", "other"); await p.fill('[data-tb-in="back"]', "15.5"); await tbTap(p, "other", "cashed");
  // 15.50 - 40.00 = -24.50. All: 118.55 - 24.50 = 94.05.
  await tbOpen(p, "bets");
  ok("LATE BETS ARE IN THE TOTAL AND HAVE THEIR OWN LINE", /5 settled bets \+\$94\.05/.test(await tbSay(p)) && /Logged before tipoff, 4 \+\$118\.55 Logged after tipoff, 1 −\$24\.50/.test(await tbSay(p)), (await tbSay(p)).slice(0, 300));

  // Undo, correct, settle, remove, put back: the first step is never touched.
  const first = await p.evaluate((id) => Object.keys(localStorage).filter((k) => k.indexOf("sp.bet." + id) === 0).map((k) => [k, localStorage.getItem(k)]).filter((x) => /"do":"placed"/.test(x[1])), late);
  await open(late); await tbTap(p, "undo"); await tbTap(p, "how", "fix");
  ok("the correction starts from what is there", (await p.inputValue('[data-tb-in="fix.stake"]')) === "40.00" && (await p.inputValue('[data-tb-in="fix.american"]')) === "410" && (await p.inputValue('[data-tb-in="fix.pays"]')) === "204.00");
  await p.fill('[data-tb-in="fix.stake"]', "50"); await p.fill('[data-tb-in="fix.pays"]', "30"); await tbTap(p, "fix");
  ok("  a payout under the stake is refused, and what he typed stays", /more than the stake/.test(await tbSay(p)) && (await p.inputValue('[data-tb-in="fix.stake"]')) === "50");
  await p.fill('[data-tb-in="fix.pays"]', "255"); await tbTap(p, "fix");
  await tbTap(p, "settle", "lost");
  b = (await tbRead(p)).filter((x) => x.id === late)[0];
  const now = await p.evaluate(([k]) => localStorage.getItem(k), first[0]);
  ok("CORRECTED AND SETTLED, it is still late, and what was logged first is still there", b.late && b.did === "placed,settled,reopened,fixed,settled" && b.now.stake === 5000 && b.t.stake === 4000 && b.at === "2026-12-30T00:40:00.000Z" && now === first[0][1] && /Stake \$40\.00/.test(await tbSay(p)), JSON.stringify(b.now));
  await tbTap(p, "remove"); await tbOpen(p, "bets");
  ok("removed: out of the total, counted, and kept", /4 settled bets \+\$118\.55/.test(await tbSay(p)) && /1 removed/.test(await tbSay(p)) && (await tbKeys(p, "sp.bet." + late)).length === 6);
  await p.click('[data-tb-more="gone"] summary'); await tbTap(p, "open", late); await tbTap(p, "putback"); await tbOpen(p, "bets");
  ok("  and put back it counts again: 118.55 - 50.00 = 68.55", /5 settled bets \+\$68\.55/.test(await tbSay(p)), (await tbSay(p)).slice(0, 120));

  // Settled in another tab while this one is open on it.
  await p.clock.setFixedTime(new Date(TICKET_NOW)); const two = await add({ sels: ["cap"], boost: false, total: "+120" }); await tkAt(p, "2026-12-30T06:00:00Z");
  await open(two[0]);
  await p.evaluate((id) => { const b = SP.tickets.get(id); SP.tickets.settle(id, b.sig, "lost", 0, Date.now()); document.querySelector('[data-tb="settle"][data-arg="won"]').click(); }, two[0]);
  b = (await tbRead(p)).filter((x) => x.id === two[0])[0];
  ok("a tap on a bet that has changed since it was drawn does nothing, and says so", b.now.as === "lost" && /changed somewhere else/.test(await tbSay(p)), await tbSay(p));
  await tkAt(p, "2027-01-20T17:00:00Z"); await tbOpen(p, "bets"); await tbTap(p, "open", two[0]);
  ok("weeks later a bet still has its date, and its year once that has changed", /Logged Dec 29, 2026, 6:00 PM, before tipoff/.test(await tbSay(p)), await tbSay(p));
  ok("no return percentage, no chance, nothing green, no errors", !/%/.test((await tbSay(p)).replace(/30%/g, "")) && !(await p.$('.tk .pick-pill, .tk [data-status]')) && !problems.length, problems.join("; "));
  await p.context().close();
}

async function betRestoreChecks(browser, base) {
  // Two phones, and the files between them.
  const phone = async () => { const o = await openTicket(browser, base); await o.p.clock.setFixedTime(new Date(TICKET_NOW)); return o.p; };
  const file = (p) => p.evaluate(() => (SP.tickets.file(Date.now()) || {}).body);
  const put = (p, body) => p.evaluate((x) => SP.tickets.restore(x, Date.now()), body);
  const log = async (p, o) => { await tbTicket(p, o); await p.evaluate(() => { const d = SP.ticket.current(); const w = SP.tickets.log(d, SP.tickets.options(d).list[0].key); if (w) throw new Error(w); }); return (await tbRead(p))[0].id; };
  const act = (p, id, what, x, y) => p.evaluate(([id, what, x, y]) => { const b = SP.tickets.get(id), t = Date.parse("2026-12-30T06:00:00Z"); return what === "settle" ? SP.tickets.settle(id, b.sig, x, y, t) : SP.tickets.act(id, b.sig, what, x, t); }, [id, what, x, y]);
  const all = (p) => p.evaluate(() => JSON.stringify(Object.keys(localStorage).filter((k) => k.indexOf("sp.bet.") === 0).sort().map((k) => [k, localStorage.getItem(k)])));
  const a = await phone(), id = await log(a, {}), older = await file(a);
  await log(a, { sels: ["lang", "cap"], stake: "20" });
  const b = await phone();
  let r = await put(b, await file(a));
  ok("an empty phone gets every bet back, exactly", r.added === 2 && (await all(a)) === (await all(b)), JSON.stringify(r));
  r = await put(b, await file(a));
  ok("  the same file again changes nothing", !r.added && r.same === 2 && (await all(a)) === (await all(b)));
  await act(a, id, "settle", "won", 14750);
  r = await put(b, await file(a));
  ok("a newer file brings the result", r.added === 1 && (await tbRead(b)).filter((x) => x.id === id)[0].now.as === "won");
  r = await put(b, older);
  ok("an older file does not take it back", !r.added && (await tbRead(b)).filter((x) => x.id === id)[0].now.as === "won");
  await act(a, id, "removed", { gone: true }); r = await put(a, await file(b));
  ok("a bet removed here is not brought back by a file from before", !r.added && (await tbRead(a)).filter((x) => x.id === id)[0].now.gone === true);

  // Both changed it, not knowing of each other.
  await put(b, await file(a)); const c = await phone(); await put(c, older); await act(c, id, "settle", "lost", 0);
  r = await put(b, await file(c));
  let x = (await tbRead(b)).filter((y) => y.id === id)[0];
  ok("TWO HISTORIES THAT DISAGREE are both kept, and in no total", x.review && (await b.evaluate(() => SP.tickets.totals(SP.tickets.read(), Date.now()))).done.n === 0 && r.added === 1, JSON.stringify(x.did));
  await put(c, await file(b));
  ok("  and are the same on both phones, whichever file went first", (await all(b)) === (await all(c)));
  await tbOpen(b, "bets");
  ok("  the page asks for him to look", /1 bet needs a look and is in no total above/.test(await tbSay(b)));
  await tbTap(b, "open", id);
  const said = await tbSay(b);
  ok("  showing both versions", /2 versions that do not agree/.test(said) && /Removed\. \$25\.00/.test(said) && /Lost, \$0\.00 back/.test(said), said.slice(0, 500));
  const pick = await b.$$eval(".tk-b-way", (els) => els.findIndex((e) => /Lost/.test(e.innerText)));
  await (await b.$$('[data-tb="choose"]'))[pick].click();
  x = (await tbRead(b)).filter((y) => y.id === id)[0];
  ok("  he picks one, and nothing is deleted", !x.review && x.now.as === "lost" && (await tbKeys(b, "sp.bet." + id)).length === 5, x.did);
  await put(c, await file(b));
  ok("  and the other phone takes his answer", (await tbRead(c)).filter((y) => y.id === id)[0].now.as === "lost" && !(await tbRead(c)).some((y) => y.review));
  // Both settled it the same way.
  const d1 = await phone(), d2 = await phone(); await put(d1, older); await put(d2, older); await act(d1, id, "settle", "lost", 0); await d2.evaluate(() => {}); await act(d2, id, "settle", "lost", 0); await put(d1, await file(d2));
  ok("two that agree are not a disagreement", !(await tbRead(d1))[0].review && (await tbRead(d1))[0].now.as === "lost");

  // Damage.
  const e = await phone(), keep = await file(a); await put(e, keep);
  const last = await e.evaluate((id) => { const b = SP.tickets.get(id), k = "sp.bet." + id + "." + b.steps[b.steps.length - 1].id; localStorage.setItem(k, localStorage.getItem(k).slice(0, 90)); return k; }, id);
  x = (await tbRead(e)).filter((y) => y.id === id)[0];
  ok("A DAMAGED LAST STEP does not fall back to the one before without a word", x.review, JSON.stringify(x));
  const hurt = await file(e);
  r = await put(e, keep);
  ok("  the file puts it right, because the name proves the text", r.mended === 1 && (await all(e)) === (await all(a)), JSON.stringify(r));
  r = await put(e, hurt);
  ok("  and a damaged file does not harm a good copy", r.kept === 1 && !r.added && (await all(e)) === (await all(a)), JSON.stringify(r));
  const f = await phone();
  await f.evaluate(() => { localStorage.setItem("sp.bet.what", "odd"); localStorage.setItem("sp.bet.later1.zzzz", '{"v":2}'); });
  const odd = await file(f), g = await phone(); r = await put(g, odd); await tbOpen(g, "bets");
  ok("what cannot be read is counted, backed up and restored as it is", (await all(f)) === (await all(g)) && r.unread === 2 && /2 saved records could not be read/.test(await tbSay(g)), JSON.stringify(r));

  // Files that are not one.
  const was = await all(a), wrong = [];
  for (const [name, body] of [["not JSON", "{no"], ["an offer export", '{"format":"sports-pulse-offers","version":1,"entries":[]}'], ["a later version", '{"format":"sports-pulse-tickets","version":2,"records":[]}'], ["null", "null"], ["other keys", '{"format":"sports-pulse-tickets","version":1,"records":[["sp.offers.v1","x"],["sp.ticket.draft.v1","x"],["sp.bet.a",5],null]}']]) {
    r = await put(a, body);
    if ((await all(a)) !== was || !(r.error || r.odd === 4) || (await tbKeys(a, "sp.offers")).length) wrong.push(name + " " + JSON.stringify(r));
  }
  ok("a file that is not a backup changes nothing, and the boost calculator's is sent home", !wrong.length && /boost calculator/.test((await put(a, '{"format":"sports-pulse-offers"}')).error), wrong.join("; "));

  // Cut off after every write in turn.
  const whole = await file(c), n = JSON.parse(whole).records.length, slips = [];
  for (let i = 0; i <= n; i++) {
    const h = await phone();
    const got = await h.evaluate(([body, stop]) => {
      const set = Storage.prototype.setItem; let left = stop + 1;                    // the marker is the first
      Storage.prototype.setItem = function (k, v) { if (left-- <= 0) throw new Error("full"); return set.call(this, k, v); };
      const r = SP.tickets.restore(body, Date.now()); Storage.prototype.setItem = set;
      const now = SP.tickets.read(), again = SP.tickets.restore(body, Date.now());
      return { short: r.short || 0, open: now.bets.filter((b) => !b.review && !b.now.gone && b.now.as === null).map((b) => b.id), again };
    }, [whole, i]);
    if (got.short !== n - i || got.open.includes(id) || got.again.short || (await all(h)) !== (await all(c)) || (await tbKeys(h, "sp.bets.restoring")).length) slips.push(i + " " + JSON.stringify(got));
    await h.context().close();
  }
  ok("CUT OFF AFTER EACH OF ITS " + n + " WRITES: a settled bet never reads as open, and the file finishes the job", !slips.length, slips.join("; "));
  const h = await phone();
  await h.evaluate((body) => { const set = Storage.prototype.setItem; let left = 3; Storage.prototype.setItem = function (k, v) { if (left-- <= 0) throw new Error("full"); return set.call(this, k, v); }; SP.tickets.restore(body, Date.now()); Storage.prototype.setItem = set; }, whole);
  await tbOpen(h, "bets");
  ok("  and until then Bets says a restore did not finish", /A restore did not finish/.test(await tbSay(h)), await tbSay(h));

  // By hand: the file picker, the download, and the share sheet closed.
  await tbOpen(a, "bets");
  ok("never backed up is said", /Never backed up/.test(await tbSay(a)));
  await a.evaluate(() => { navigator.canShare = () => true; navigator.share = () => Promise.reject(new Error("closed")); });
  await tbTap(a, "backup"); await a.waitForTimeout(50);
  ok("a share sheet closed is not a backup", /Not backed up/.test(await tbSay(a)) && /Never backed up/.test(await tbSay(a)));
  await a.evaluate(() => { navigator.share = (x) => x.files[0].text().then((t) => { window.sent = t; }); });
  await tbTap(a, "backup"); await a.waitForTimeout(80);
  ok("  one that went is, and holds everything", /Backed up as sports-pulse-bets-2026-12-29\.json/.test(await tbSay(a)) && !/Never|since the last/.test(await tbSay(a)) && JSON.parse(await a.evaluate(() => window.sent)).records.length === (await tbKeys(a)).length, await tbSay(a));
  const i = await phone(); await tbOpen(i, "bets");
  await i.setInputFiles("[data-tb-file]", { name: "x.json", mimeType: "application/json", buffer: Buffer.from(whole) }); await i.waitForTimeout(100);
  ok("the file picker restores it and says what came", new RegExp(n + " records added").test(await tbSay(i)) && (await all(i)) === (await all(c)), await tbSay(i));
  await i.evaluate((n) => { const k = "sp.bet.evil0001.", raw = JSON.stringify({ v: 1, bet: "evil0001", do: "placed", at: "2026-12-29T23:00:00Z", after: [], ticket: { sels: [{ kind: "win", game: "1", start: "2026-12-30T03:00:00Z", club: "X", home: "X", away: "Y", name: "<img src=x onerror=alert(1)>" }], pays: 200, stake: 100, american: 100, typed_at: "2026-12-29T23:00:00Z", boost: "<b>", boost_by: "x", offer: { raw: { boost: "<i>" } } }, now: { stake: 100, american: 100, pays: 200, as: null, back: null, gone: false } }); localStorage.setItem(k + SP.ticket.hash(raw), raw); }, 0);
  await tbOpen(i, "bets"); await tbTap(i, "open", "evil0001");
  ok("a name in a file is text", !(await i.$(".tk img[src=x], .tk-b-as i")));
}

// The independent review of PR 116 (2026-12-29): six findings, each reproduced here before it was mended.
function betReviewTools(browser, base) {
  const fresh = async () => (await openTicket(browser, base)).p, say = (p, part) => tkSay(p, part || "left");
  const buttons = (p) => p.$$eval('[data-tb="log"]', (e) => e.map((x) => x.innerText.replace(/\s+/g, " ").trim()).join(" | "));
  const floor = (p) => p.evaluate(() => SP.ticket.change((d) => { d.offer.raw.floor = "-500"; d.offer.unit = "sel"; }));
  const add = (p, id, o) => p.evaluate(([id, o]) => { const raw = JSON.stringify(Object.assign({ v: 1, bet: id }, o)), h = SP.ticket.hash(raw); localStorage.setItem("sp.bet." + id + "." + h, raw); return h; }, [id, o]);
  const totals = (p) => p.evaluate(() => { const r = SP.tickets.read(), t = SP.tickets.totals(r, Date.now()), e = SP.tickets.exposure(r.bets); return [t.done.n, t.open.n, t.open.stake, t.review, Object.keys(e.games).length, Object.keys(e.players).length].join(); });
  const BOTH = "Placed, boost on pays $147.50 | Placed, no boost pays $127.50", PLAIN = "Placed pays $127.50";

  return { fresh, say, buttons, floor, add, totals, BOTH, PLAIN, AFTER: "2026-12-30T00:36:00Z" };
}
async function betReviewChecks(browser, base) {
  const { fresh, say, buttons, floor, add, totals, BOTH, PLAIN, AFTER } = betReviewTools(browser, base);

  // 1. What the offer refuses, the journal does not offer.
  let p = await fresh();
  await tbTicket(p); await floor(p); await tbOpen(p);
  ok("1. an offer with a floor and no odds known yet still gives both answers", (await tbLogs(p)).join(" | ") === BOTH);
  await p.clock.setFixedTime(new Date("2026-12-29T23:01:30Z")); await tkType(p, "price:" + MARSH, "600");
  ok("  -600 TYPED 90 SECONDS AFTER THE TOTAL: the calculator refuses the boost and so does the journal", !/If boosted/.test(await say(p, "results")) && (await tbLogs(p)).join(" | ") === PLAIN && /does not fit this ticket/.test(await say(p, "log")), (await tbLogs(p)).join(" | ") + " // " + await say(p, "results"));
  await tkAt(p, "2026-12-29T23:50:00Z");
  ok("  and still 50 minutes on", (await tbLogs(p)).join(" | ") === PLAIN, (await tbLogs(p)).join(" | "));
  await p.evaluate(() => SP.ticket.change((d) => { d.paid = "147.50"; })); await tbOpen(p);
  ok("  his slip can still say what DraftKings did: that payout, with the boost not clear", (await tbLogs(p)).join(" | ") === "Placed pays $147.50" && (await p.evaluate(() => SP.tickets.options(SP.ticket.current()).list[0].ticket.boost)) === "unclear", (await tbLogs(p)).join(" | "));
  await p.context().close(); p = await fresh();
  await tbTicket(p); await floor(p); await tbOpen(p); await p.clock.setFixedTime(new Date("2026-12-29T23:01:30Z")); await tkType(p, "price:" + MARSH, "400");
  ok("  odds the offer takes leave both answers", (await tbLogs(p)).join(" | ") === BOTH, (await tbLogs(p)).join(" | "));
  await p.context().close();
  for (const total of ["+410", ""]) {
    p = await fresh();
    await tbTicket(p, { sels: ["cap"], total: "-600" }); await p.clock.setFixedTime(new Date("2026-12-29T23:05:00Z"));
    await p.evaluate(([tip, total]) => { const T = SP.ticket, a = { kind: "prop", game: "901", start: tip, home: "RVL", away: "HBR", club: "HBR" }; T.add({ ...a, player: "1", name: "Theo Marsh", stat: "ast", form: "over", line: 5.5 }); T.add({ ...a, player: "2", name: "Ivo Lang", stat: "pts", form: "atleast", line: 20 }); T.change((d) => { d.offer.raw.floor = "-500"; }); if (total) T.total(total, Date.now()); }, [TICKET_TIP.a, total]);
    await tbOpen(p);
    if (total) ok("  -600 known as a ticket alone refuses it before tipoff", (await tbLogs(p)).join(" | ") === PLAIN, (await tbLogs(p)).join(" | "));
    await tkAt(p, AFTER);
    if (!total) { await p.click('.tk-b-left [data-signed]'); await p.keyboard.type("410"); await tbTap(p, "ask"); }
    ok("  A RESCUED TICKET " + (total ? "KEEPS THAT EVIDENCE" : "with its total copied later keeps it too"), (await buttons(p)) === PLAIN && /does not fit this ticket/.test(await say(p)), await buttons(p));
    await p.context().close();
  }

  // 2. A form belongs to the bet as it was when the form was opened.
  p = await fresh();
  await tbTicket(p, { boost: false }); await tbOpen(p); await tkTap(p, "log");
  const id = (await tbRead(p))[0].id, q = await p.context().newPage();
  await q.clock.setFixedTime(new Date(TICKET_NOW)); await q.goto(base + "/index.html", { waitUntil: "domcontentloaded" }); await q.waitForTimeout(150);
  const both = async (x) => { await tbOpen(x, "bets"); await tbTap(x, "open", id); };
  await both(p); await both(q);
  await tbTap(q, "how", "fix"); await q.fill('[data-tb-in="fix.american"]', "420");
  await tbTap(p, "how", "fix"); await p.fill('[data-tb-in="fix.stake"]', "50"); await p.fill('[data-tb-in="fix.pays"]', "255"); await tbTap(p, "fix"); await q.waitForTimeout(150);
  const told = await tbSay(q);
  if (await q.$('[data-tb="fix"]')) await tbTap(q, "fix");
  let b = (await tbRead(p))[0];
  ok("2. A CORRECTION BEGUN BEFORE ANOTHER TAB'S IS NOT SAVED OVER IT, and says so", b.now.stake === 5000 && b.now.pays === 25500 && b.did === "placed,fixed" && /changed somewhere else/.test(told), JSON.stringify(b.now) + b.did);
  await tbTap(q, "how", "fix");
  ok("  opened again, it starts from what the other tab saved", (await q.inputValue('[data-tb-in="fix.stake"]')) === "50.00" && (await q.inputValue('[data-tb-in="fix.pays"]')) === "255.00");
  await q.fill('[data-tb-in="fix.stake"]', "9");
  await q.evaluate((id) => { const b = SP.tickets.get(id); SP.tickets.act(id, b.sig, "fixed", { stake: 6000, pays: 30600 }, Date.now()); document.querySelector('[data-tb="fix"]').click(); }, id);
  ok("  the same with no redraw between", (await tbRead(p))[0].now.stake === 6000 && /changed somewhere else/.test(await tbSay(q)), await tbSay(q));
  await both(q); await tbTap(q, "how", "other"); await q.fill('[data-tb-in="back"]', "82");
  await p.evaluate((id) => { const b = SP.tickets.get(id); SP.tickets.act(id, b.sig, "fixed", { stake: 7000, pays: 35700 }, Date.now()); }, id); await q.waitForTimeout(150);
  if (await q.$('[data-tb="other"]')) await tbTap(q, "other", "cashed");
  ok("  and the same for an amount that came back", (await tbRead(p))[0].now.as === null && /changed somewhere else/.test(await tbSay(q)));
  await p.context().close();

  // 3. Two first steps. Each version carries the ticket IT was logged with.
  const two = async (edit) => {
    const p = await fresh(); await tbTicket(p); await tbOpen(p);
    const made = await p.evaluate(() => { const d = SP.ticket.current(), l = SP.tickets.options(d).list.map((x) => x.ticket); return { id: d.id, on: l[0], off: l[1] }; });
    const now = (t) => ({ stake: t.stake, american: t.american, pays: t.pays, as: null, back: null, gone: false });
    const x = { do: "placed", at: "2026-12-29T23:00:00.000Z", after: [], ticket: made.on, now: now(made.on) }, y = JSON.parse(JSON.stringify(x));
    if (edit === "boost") { y.ticket = made.off; y.now = now(made.off); }
    if (edit === "sels") y.ticket.sels = y.ticket.sels.slice(1);
    if (edit === "late") y.at = "2026-12-30T00:40:00.000Z";
    if (edit === "ms") y.at = "2026-12-29T23:00:00.004Z";
    const hx = await add(p, made.id, x), hy = await add(p, made.id, y);
    await tkAt(p, "2026-12-30T06:00:00Z"); await tbOpen(p, "bets"); await tbTap(p, "open", made.id);
    return { p, id: made.id, hx, hy, x, y };
  };
  for (const [edit, name] of [["boost", "one boosted, one plain"], ["sels", "the same money on different selections"], ["late", "the same bet, one logged before tipoff and one after"]]) {
    for (const which of ["hx", "hy"]) {
      const t = await two(edit); let r = (await tbRead(t.p))[0], was = await totals(t.p), want = which === "hx" ? t.x : t.y, list = await tbSay(t.p);
      const asks = r.review && was === "0,0,0,1,0,0" && /2 versions/.test(list);
      if (asks) await tbTap(t.p, "choose", t[which]);
      r = (await tbRead(t.p))[0]; const page = await tbSay(t.p);
      ok("3. " + name + ", " + (which === "hx" ? "first" : "second") + " chosen: ITS OWN ORIGINAL IS WHAT SHOWS, and until then it is in no total or exposure", asks && !r.review && JSON.stringify(r.t) === JSON.stringify(want.ticket) && r.at === want.at && r.late === (edit === "late" && which === "hy") && r.now.pays === want.now.pays &&
        page.includes("Expected payout $" + (want.now.pays / 100).toFixed(2)) && page.includes(want.ticket.boost === "on" ? "30% on, you said" : "30% off, you said") && /Theo Marsh/.test(page) === want.ticket.sels.some((s) => s.name === "Theo Marsh") && (await tbKeys(t.p)).length === 3, was + " " + JSON.stringify([asks, r.did, r.t.boost, r.at]) + page.slice(0, 300));
      if (which === "hy" && !r.review && await t.p.$('[data-tb="settle"]')) {
        await tbTap(t.p, "settle", "lost"); r = (await tbRead(t.p))[0];
        ok("  and the next step keeps it", r.now.as === "lost" && JSON.stringify(r.t) === JSON.stringify(want.ticket) && r.at === want.at);
      }
      await t.p.context().close();
    }
  }
  let t = await two("ms");
  b = (await tbRead(t.p))[0];
  ok("  the same ticket saved twice in one moment is not a disagreement, and the first time stands", !b.review && b.at === t.x.at && (await totals(t.p)).indexOf("0,1,2500,0,") === 0);
  await t.p.context().close();
  t = await two("boost"); if ((await tbRead(t.p))[0].review) await tbTap(t.p, "choose", t.hy);
  await t.p.evaluate(([id, h]) => localStorage.setItem("sp.bet." + id + "." + h, "{cut"), [t.id, t.hy]); await tbOpen(t.p, "bets");
  b = (await tbRead(t.p))[0];
  ok("  the chosen original damaged: it asks again, and does not show the other one as if it were his", !!b && b.review && (await totals(t.p)).indexOf("0,0,0,1") === 0, JSON.stringify(b && [b.review, b.t.boost]));
  await t.p.context().close();

}

async function betDraftChecks(browser, base) {
  const { fresh, say, buttons, add, AFTER } = betReviewTools(browser, base);
  let p;
  // 4. Only a bet that can be read puts a ticket away.
  for (const [name, junk] of [["a result with no bet", (p, id) => add(p, id, { do: "settled", at: "2026-12-29T23:00:00.000Z", of: "gone1", after: ["gone1"], now: { stake: 2500, american: 410, pays: 14750, as: "lost", back: 0, gone: false } })], ["a damaged bet", (p, id) => p.evaluate((id) => localStorage.setItem("sp.bet." + id + ".zzzz", '{"v":1,"do":"pla'), id)]]) {
    p = await fresh(); await tbTicket(p); const mine = (await tkDraft(p)).id;
    await junk(p, mine); await p.evaluate(() => SP.ticket.change(() => {})); await tbOpen(p);
    ok("4. " + name + " under this ticket's name DOES NOT ERASE THE TICKET, and is said", (await tkDraft(p)).sels.length === 3 && (await tkDraft(p)).offer.on && /may be in Bets already/.test(await say(p, "log")), await say(p, "log"));
    await tkAt(p, AFTER); await tbOpen(p);
    ok("  and a tipoff still keeps the whole of it", /Theo Marsh.*Ivo Lang.*Capital/.test(await say(p)) && /may be in Bets already/.test(await say(p)) && (await tbKeys(p, "sp.left.")).length === 1, await say(p));
    await p.context().close();
  }
  // A real one: logged and settled on one phone, whose draft is still on another, and the restore cut off.
  p = await fresh(); await tbTicket(p); const draft = await p.evaluate(() => localStorage.getItem(SP.ticket.KEY)); await tbOpen(p); await tkTap(p, "log");
  await p.evaluate(() => { const b = SP.tickets.read().bets[0]; SP.tickets.settle(b.id, b.sig, "refunded", 2500, Date.now()); });
  const body = await p.evaluate(() => SP.tickets.file(Date.now()).body), other = await fresh();
  await other.evaluate(([raw, body]) => { localStorage.setItem(SP.ticket.KEY, raw); const set = Storage.prototype.setItem; let left = 2; Storage.prototype.setItem = function (k, v) { if (left-- <= 0) throw new Error("full"); return set.call(this, k, v); }; SP.tickets.restore(body, Date.now()); Storage.prototype.setItem = set; SP.ticket.change(() => {}); }, [draft, body]);
  const held = (await tkDraft(other)).sels.length;
  await other.evaluate((body) => { SP.tickets.restore(body, Date.now()); SP.ticket.change(() => {}); }, body);
  ok("  a restore cut off keeps the draft, and the finished one puts it away as one settled bet", held === 3 && !(await tkDraft(other)).sels.length && (await tbRead(other)).length === 1 && (await tbRead(other))[0].now.as === "refunded", String(held));
  await p.context().close(); await other.context().close();

  // 5. One boost, one bet.
  const used = async (before) => { const p = await fresh(); await tbTicket(p); await tbOpen(p); await tkAt(p, AFTER); if (before) await before(p); await tbTap(p, "log"); await tbOpen(p); return p; };
  const longer = (p) => p.evaluate((tip) => { SP.ticket.add({ kind: "prop", game: "902", start: tip, home: "SUM", away: "CAP", club: "SUM", player: "9", name: "Someone Else", stat: "pts", form: "atleast", line: 10 }); SP.ticket.total("+210", Date.now()); }, TICKET_TIP.b);
  p = await used(); await longer(p); await tbOpen(p);
  // 25 x 3.10 = 77.50, and a boost used twice said 93.25.
  ok("5. A BOOST THAT WENT WITH THE RESCUED BET is off what is left of the ticket", !(await tkDraft(p)).offer.on && /\$77\.50/.test(await say(p, "results")) && !/93\.25/.test(await say(p, "results") + (await tbLogs(p)).join()) && (await tkDraft(p)).sels.length === 2, await say(p, "results"));
  await p.context().close();
  const again = async (p, pct) => { await tkTap(p, "drop"); await tkTap(p, "offer"); await tkType(p, "term:boost", pct); await tkType(p, "term:min", "2"); await p.click(".tk-terms details:not([open]) summary"); await tkType(p, "term:maxExtra", "20"); };
  for (const [name, pct] of [["another boost", "50"], ["one with the very same terms", "30"]]) {
    p = await used((p) => again(p, pct)); const o = (await tkDraft(p)).offer;
    ok("  " + name + " added after tipoff is not touched", o.on && o.raw.boost === pct && o.raw.maxExtra === "20" && (await tbRead(p))[0].t.offer.raw.boost === "30", JSON.stringify(o));
    await p.context().close();
  }
  p = await used(async (p) => { await tkTap(p, "terms"); await tkType(p, "term:boost", "50"); });
  ok("  nor is one typed over the old one", (await tkDraft(p)).offer.on && (await tkDraft(p)).offer.raw.boost === "50");
  await p.context().close();
  p = await used(async (p) => { await tkTap(p, "terms"); await p.click(".tk-terms details:not([open]) summary"); await tkType(p, "term:maxExtra", "25"); });
  ok("  the same boost with a limit corrected is switched off, not wiped, and it says so", !(await tkDraft(p)).offer.on && (await tkDraft(p)).offer.raw.maxExtra === "25" && /boost went with the bet you logged/.test(await say(p, "note")), JSON.stringify((await tkDraft(p)).offer) + await say(p, "note"));
  await tkTap(p, "offer");
  ok("  and one tap has it back", (await tkDraft(p)).offer.on && (await tkDraft(p)).offer.raw.maxExtra === "25");
  await p.context().close();
  p = await fresh(); await tbTicket(p); await tbOpen(p); await tkAt(p, AFTER);
  await p.click('.tk-b-left .tk-b-log.is-other');
  ok("  logged without the boost, the boost is still his to use", (await tbRead(p))[0].t.boost === "off" && (await tkDraft(p)).offer.on, JSON.stringify((await tkDraft(p)).offer));
  await p.context().close();
  p = await fresh(); await tbTicket(p); await tbOpen(p); await tkAt(p, AFTER);
  await p.evaluate(() => { const was = Storage.prototype.setItem; let dead = false; Storage.prototype.setItem = function (k, v) { if (dead) return; was.call(this, k, v); if (/^sp\.bet\./.test(k)) dead = true; }; document.querySelector('[data-tb="log"]').click(); });
  await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(200); await longer(p); await tbOpen(p);
  ok("  cut off right after the bet was saved, it is off at the next look", !(await tkDraft(p)).offer.on && !/93\.25/.test(await say(p, "results")), await say(p, "results"));
  await p.context().close();
  // Two copies of one boost: the first game's tip, then the second's.
  p = await fresh(); await tbTicket(p); await tbOpen(p); await tkAt(p, AFTER); await longer(p); await tkAt(p, "2026-12-30T03:05:00Z"); await tbOpen(p);
  const n = (await p.$$(".tk-b-left")).length; await tbTap(p, "log"); await tbOpen(p);
  ok("  two kept tickets with one boost: once the first is logged with it, the second is not offered it", n === 2 && (await buttons(p)) === "Placed pays $77.50" && !(await tkDraft(p)).offer.on, n + " " + await buttons(p));
  await p.context().close();

  // 6. Nothing is called logged that could not be read back.
  p = await fresh();
  await tbTicket(p, { sels: ["marsh", "cap"], stake: "0.01", total: "-1500", boost: false }); await tbOpen(p);
  if (await p.$('[data-tk="log"]')) await tkTap(p, "log");
  ok("6. A PAYOUT THAT ROUNDS TO THE STAKE is not logged, and the ticket stays", !(await tbKeys(p)).length && (await tkDraft(p)).sels.length === 2 && /too small to log/.test(await say(p, "log")), (await tbKeys(p)).length + " " + await say(p, "log"));
  await tkAt(p, AFTER);
  ok("  the same after tipoff, with a way to type it again", /too small to log/.test(await say(p)) && !!(await p.$('[data-tb="ask"]')) && !(await buttons(p)), await say(p));
  await p.fill('.tk-b-left [data-tb-in$=":stake"]', "25"); await p.click('.tk-b-left [data-signed]'); await p.keyboard.type("410"); await tbTap(p, "ask"); await tbTap(p, "log");
  ok("  and typed right it logs", (await tbRead(p)).length === 1 && (await tbRead(p))[0].now.pays === 12750);
  const odd = await p.evaluate(() => { const out = []; [["0.01", -110], ["0.004", 400], ["0.01", 100], ["0.03", -9900], ["1", -10000], ["25", 100000]].forEach(([stake, am]) => { SP.ticket.clear(); SP.ticket.add({ kind: "win", game: "902", start: "2026-12-30T03:00:00Z", home: "SUM", away: "CAP", club: "CAP", name: "Capital" }); SP.ticket.change((d) => { d.stake = stake; }); SP.ticket.total(String(am), Date.now()); const d = SP.ticket.current(), o = SP.tickets.options(d), n = SP.tickets.read(); o.list.slice(0, 1).forEach((x) => { const why = SP.tickets.log(d, x.key), m = SP.tickets.read(); if (m.unread || (why === "") !== (m.bets.length === n.bets.length + 1)) out.push(stake + " at " + am); }); }); return out; });
  ok("  whatever is said to be logged can be read", !odd.length, odd.join());
  await p.context().close();
}

// The second review of PR 116 (2026-12-29): a payout typed while the boost was on outlived the boost.
// $25 at +210 pays 77.50, and with 30% on it 93.25. At +410: 127.50, and 147.50 with the boost's $20 cap.
async function betBoostChecks(browser, base) {
  const { fresh, say, buttons, AFTER } = betReviewTools(browser, base), LATER = "2026-12-30T03:05:00Z";
  const paid = async (p) => (await tkDraft(p)).paid, bets = async (p) => (await tbRead(p)).sort((a, b) => a.t.american - b.t.american);
  // The first ticket kept by its tipoff; two selections left on the draft at +210, its boosted payout off the slip.
  const start = async (slip, first) => {
    const p = await fresh(); await tbTicket(p, first ? { paid: first } : {}); await tbOpen(p); await tkAt(p, AFTER);
    await p.evaluate((tip) => { SP.ticket.add({ kind: "prop", game: "902", start: tip, home: "SUM", away: "CAP", club: "SUM", player: "9", name: "Someone Else", stat: "pts", form: "atleast", line: 10 }); SP.ticket.total("+210", Date.now()); }, TICKET_TIP.b);
    await tbOpen(p); if (slip) await tkType(p, "paid", slip);
    return p;
  };
  const card = (p, n) => p.$$eval(".tk-b-left", (els, n) => els.findIndex((e) => e.innerText.includes(n)), n);
  const inCard = async (p, n, pick) => { const c = (await p.$$(".tk-b-left"))[await card(p, n)]; if (pick == null) return c.$$eval('[data-tb="log"]', (e) => e.map((x) => x.innerText.replace(/\s+/g, " ").trim()).join(" | ")); await (await c.$$('[data-tb="log"]'))[pick].click(); };
  const ASK = "Placed, no boost pays $77.50 | Placed, another boost pays $93.25";

  let p = await start("93.25"), q = await p.context().newPage();
  await q.clock.setFixedTime(new Date(AFTER)); await q.goto(base + "/index.html", { waitUntil: "domcontentloaded" }); await q.waitForTimeout(150); await tbOpen(q);
  ok("with its boost, the slip's payout is what the ticket on the draft pays", (await tbLogs(p)).join() === "Placed pays $93.25" && (await tbLogs(q)).join() === "Placed pays $93.25");
  await inCard(p, "+410", 0); await tbOpen(p); await q.waitForTimeout(150);
  ok("THE BOOST GOES TO THE FIRST TICKET, and the payout typed with it goes too, and that is said", (await tbLogs(p)).join() === "Placed pays $77.50" && (await paid(p)) === "" && !(await p.$('[data-tk-in="paid"]')) && /payout you typed with it/.test(await say(p, "note")), (await tbLogs(p)).join() + " " + await say(p, "note"));
  ok("  the other tab says the same", (await tbLogs(q)).join() === "Placed pays $77.50" && !(await q.$('[data-tk-in="paid"]')), (await tbLogs(q)).join());
  await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(200); await tbOpen(p);
  ok("  and so does a reload", (await tbLogs(p)).join() === "Placed pays $77.50" && (await paid(p)) === "", (await tbLogs(p)).join());
  await tkTap(p, "log"); let b = (await bets(p))[0];
  ok("  logged, it expects $77.50 with no boost", b.t.american === 210 && b.now.pays === 7750 && b.t.boost === "none" && b.t.slip === null, JSON.stringify(b.t));
  await tkAt(p, "2026-12-30T06:00:00Z"); await tbOpen(p, "bets"); await tbTap(p, "open", b.id); await tbTap(p, "settle", "won");
  ok("  and Won is +$52.50", (await bets(p))[0].now.back === 7750 && /\+\$52\.50/.test(await tbSay(p)), await tbSay(p));
  await p.context().close();

  // The page closed right after the first bet was saved.
  p = await start("93.25");
  await p.evaluate(() => { const was = Storage.prototype.setItem; let dead = false; Storage.prototype.setItem = function (k, v) { if (dead) return; was.call(this, k, v); if (/^sp\.bet\./.test(k)) dead = true; }; document.querySelector('[data-tb="log"]').click(); });
  await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(200); await tbOpen(p);
  ok("cut off right after the first was saved: the same at the next look", (await tbLogs(p)).join() === "Placed pays $77.50", (await tbLogs(p)).join());
  await p.context().close();

  // The draft first, then the kept one.
  for (const first of ["", "147.50"]) {
    p = await start("93.25", first); await tkTap(p, "log"); await tbOpen(p);
    const got = await buttons(p);
    ok("the other order" + (first ? ", with a payout typed on the kept one: he is asked, and no answer is taken for him" : ": the kept one is not offered the boost"), got === (first ? "Placed, no boost pays $127.50 | Placed, another boost pays $147.50" : "Placed pays $127.50") && (!first || /boost is already on a bet you logged/.test(await say(p))), got);
    await p.context().close();
  }

  // Both kept before either is logged, in both orders, with and without a reload between.
  for (const order of ["+410", "+210"]) for (const reload of [false, true]) {
    p = await start("93.25", "147.50"); await tkAt(p, LATER); await tbOpen(p);
    const other = order === "+410" ? "+210" : "+410", plain = other === "+210" ? 7750 : 12750, slip = other === "+210" ? 9325 : 14750;
    await inCard(p, order, 0); if (reload) { await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(200); } await tbOpen(p);
    const got = await buttons(p), text = await say(p), want = other === "+210" ? ASK : "Placed, no boost pays $127.50 | Placed, another boost pays $147.50";
    ok("BOTH KEPT, " + order + " logged first" + (reload ? ", then a reload" : "") + ": the other is asked about, plain first", got === want && /boost is already on a bet you logged/.test(text), got + " // " + text);
    await inCard(p, other, reload && got === want ? 1 : 0);
    b = (await tbRead(p)).filter((x) => x.t.american === +other)[0]; const a = (await tbRead(p)).filter((x) => x.t.american === +order)[0];
    if (!reload) ok("  no boost: the plain payout is expected, and what the slip said is on file", b.now.pays === plain && b.t.boost === "off" && b.t.slip === slip && b.t.pays_from === "worked out", JSON.stringify(b.t));
    else ok("  another boost, he says: the slip's payout, under no name the first one has", b.now.pays === slip && b.t.boost === "on" && b.t.boost_by === "other" && a.t.token && b.t.token !== a.t.token && /another one, you said/.test(await tbSay(p)), JSON.stringify(b.t));
    await p.context().close();
  }
  // A payout that was the plain one all along needs no question.
  p = await start("77.50"); await tkAt(p, LATER); await tbOpen(p); await inCard(p, "+410", 0); await tbOpen(p);
  ok("a slip that shows the plain payout is still taken at its word", (await buttons(p)) === "Placed pays $77.50", await buttons(p));
  await p.context().close();

  // A button drawn before the other tab logged the first.
  p = await start("93.25"); await tkAt(p, LATER); await tbOpen(p);
  const at = await card(p, "+210");
  await p.evaluate(() => { const r = SP.ticket.left().filter((x) => x.american === 410)[0], d = { id: r.id, token: r.token, sels: r.sels, quotes: [{ key: SP.ticket.math.keyOf(r.sels), american: 410, at: r.typed_at }], stake: r.stake, paid: "", offer: r.offer, cmp: { id: "", typed: "" }, typed: "+410" }; SP.tickets.log(d, SP.tickets.options(d).list[0].key); });
  await (await (await p.$$(".tk-b-left"))[at].$('[data-tb="log"]')).click();
  ok("a button drawn before the boost was used logs nothing", (await tbRead(p)).length === 1 && /Nothing was logged/.test(await say(p)), await say(p));
  await p.context().close();

  // Another boost with the same terms, added after the tipoff, and its payout.
  p = await start(""); await tkTap(p, "drop"); await tkTap(p, "offer"); await tkType(p, "term:boost", "30"); await tkType(p, "paid", "93.25"); await inCard(p, "+410", 0); await tbOpen(p);
  ok("A SEPARATE BOOST WITH THE SAME TERMS keeps its payout", (await tbLogs(p)).join() === "Placed pays $93.25" && (await tkDraft(p)).offer.on && (await paid(p)) === "93.25", (await tbLogs(p)).join());
  await tkTap(p, "log"); b = await bets(p);
  ok("  and the two bets have two boosts, with nothing to warn of", b.length === 2 && b.every((x) => x.t.boost === "on") && b[0].t.token !== b[1].t.token && !/same boost/.test(await tbSay(p)));
  await p.context().close();

  // No lock: two tabs can still each log one at the same moment, and a removed bet can be put back.
  p = await start("93.25"); await tkAt(p, LATER); await tbOpen(p); await inCard(p, "+410", 0);
  const one = (await tbRead(p))[0].id; await tbTap(p, "remove"); await tbOpen(p);
  ok("a removed bet gives its boost back", (await buttons(p)) === "Placed pays $93.25", await buttons(p));
  await inCard(p, "+210", 0); const two = (await tbRead(p)).filter((x) => x.id !== one)[0].id;
  await tkAt(p, "2026-12-30T06:00:00Z"); await tbOpen(p, "bets"); await p.click('[data-tb-more="gone"] summary'); await tbTap(p, "open", one); await tbTap(p, "putback");
  ok("ONE BOOST ON TWO BETS, however it came about, is said on both, and Won has no amount ready", /same boost is on another/.test(await tbSay(p)) && !(await p.$('[data-tb="settle"][data-arg="won"]')) && !!(await p.$('[data-tb="how"][data-arg="other"]')), await tbSay(p));
  await tbOpen(p, "bets"); ok("  and on the list", /2 open bets have the same boost/.test(await tbSay(p)), (await tbSay(p)).slice(0, 400));
  await tbTap(p, "open", two); await tbTap(p, "how", "fix"); await p.fill('[data-tb-in="fix.pays"]', "77.50"); await tbTap(p, "fix");
  ok("  one corrected, both can be settled in a tap again", /Won \$77\.50/.test(await tbSay(p)) && !/same boost is on/.test(await tbSay(p)), await tbSay(p));
  await tbOpen(p, "bets"); await tbTap(p, "open", one); ok("  the other too", /Won \$147\.50/.test(await tbSay(p)));
  await p.context().close();
}

async function betLayoutChecks(browser, base) {
  const tight = [], dir = process.env.VERIFY_SHOTS;
  for (const w of [320, 390, 430]) {
    const { p, problems } = await openTicket(browser, base, { viewport: { width: w, height: 844 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2 });
    const look = async (name) => {
      if (await p.evaluate(() => document.documentElement.scrollWidth > innerWidth)) tight.push(w + " " + name + " scrolls sideways");
      tight.push(...(await p.$$eval(".tk button, .tk summary, .tk label.tk-btn", (els) => els.filter((e) => e.offsetParent && e.getBoundingClientRect().height < 40).map((e) => e.textContent + " is short"))).map((x) => w + " " + name + ": " + x));
      tight.push(...await p.$$eval(".tk input:not([type=file])", (els) => els.filter((e) => e.offsetParent && parseFloat(getComputedStyle(e).fontSize) < 16).map((e) => e.outerHTML.slice(0, 60) + " would zoom")));
      if (dir) await p.screenshot({ path: path.join(dir, w + "-" + name + ".png"), fullPage: true });
    };
    await tbTicket(p, { sels: ["marsh", "cap"], stake: "1234.50" }); await tbOpen(p); await tkTap(p, "log"); await look("3-logged");
    await tbTicket(p, { sels: ["marsh", "marsh2", "lang"], stake: "20", boost: false }); await tbOpen(p); await tkTap(p, "log");
    await tbTicket(p); await tbOpen(p); await look("1-ticket"); await tkAt(p, "2026-12-30T00:36:00Z"); await look("2-tipoff");
    await tbTap(p, "log"); await tkAt(p, "2026-12-30T06:00:00Z");
    const all = await tbRead(p);
    await tbOpen(p, "bets"); await tbTap(p, "open", all[0].id); await tbTap(p, "settle", "lost"); await tbTap(p, "home"); await tbTap(p, "open", all[1].id); await look("4-settle"); await tbTap(p, "how", "other"); await look("5-other"); await p.fill('[data-tb-in="back"]', "82"); await tbTap(p, "other", "repriced");
    await tbTap(p, "home"); await p.click('[data-tb-more="where"] summary'); await look("6-bets");
    await tbTap(p, "open", all[2].id); await tbTap(p, "how", "fix"); await look("7-fix");
    await p.evaluate((id) => { const b = SP.tickets.get(id); const raw = JSON.stringify({ v: 1, bet: id, do: "settled", at: "2026-12-30T05:00:00.000Z", of: b.placed.id, after: [b.placed.id], now: Object.assign({}, b.now, { as: "lost", back: 0 }) }); SP.tickets.settle(id, b.sig, "refunded", b.now.stake, Date.now()); localStorage.setItem("sp.bet." + id + "." + SP.ticket.hash(raw), raw); }, all[2].id);
    await tbOpen(p, "bets"); await tbTap(p, "open", all[2].id); await look("8-look");
    // Two originals that differ, each with its own ticket; and an offer the ticket does not fit.
    await p.evaluate((id) => { const b = SP.tickets.get(id), e = b.placed, t = Object.assign({}, e.ticket, { sels: e.ticket.sels.slice(1) }), raw = JSON.stringify({ v: 1, bet: id, do: "placed", at: "2026-12-30T00:40:00.000Z", after: [], ticket: t, now: e.now }); localStorage.setItem("sp.bet." + id + "." + SP.ticket.hash(raw), raw); }, all[1].id);
    await tbOpen(p, "bets"); await tbTap(p, "open", all[1].id); await look("9-apart");
    await p.clock.setFixedTime(new Date(TICKET_NOW)); await tbTicket(p); await p.evaluate(() => SP.ticket.change((d) => { d.offer.raw.min = "5"; })); await tbOpen(p); await look("10-no-boost");
    // One boost, two kept tickets, both with a payout off the slip.
    await tbTicket(p, { paid: "147.50" }); await tkAt(p, "2026-12-30T00:36:00Z"); await p.evaluate(() => { SP.ticket.total("+210", Date.now()); SP.ticket.change((d) => { d.offer.raw.min = "1"; }); SP.ticket.change((d) => { d.paid = "93.25"; }); });
    await tkAt(p, "2026-12-30T03:05:00Z"); await tbOpen(p); await tbTap(p, "log"); await tbOpen(p); if (!/It can be on one bet only/.test(await tkSay(p, "left"))) tight.push("the boost was not asked about"); await look("11-twice");
    tight.push(...problems); await p.context().close();
  }
  ok("320, 390 and 430: no sideways scroll, nothing too small to tap, no field that zooms, no errors", !tight.length, tight.join("; "));
}

// ------------------------------------------------------------------- NFL ideas
// The NFL half of Ideas (web/insights/nfl-ideas.js) on an invented league: four made-up clubs, fifteen games
// each in Weeks 1 to 16 with Week 7 off. Every count in these checks was made by hand from the numbers below,
// oldest first. The page ships switched off, so these groups turn its one switch on in the copy they serve, and
// `nfl off` holds the page to showing nothing at all as it is on disk.
const NFL_WEEKS = [1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 15, 16];
const NFL_SRC = fs.readFileSync(path.join(WEB, "insights/nfl-ideas.js"), "utf8");
const NFL_ON = (s) => s.replace(/^  var ON = (true|false);/m, "  var ON = true;"), NFL_OFF = (s) => s.replace(/^  var ON = (true|false);/m, "  var ON = false;");
//        cmp att pyd  car ryd  tgt rec wyd
const nflCatch = (t, r, y) => [0, 0, 0, 0, 0, t, r, y], nflRun = (c, y) => [0, 0, 0, c, y, 0, 0, 0], nflPass = (c, a, y) => [c, a, y, 2, -1, 0, 0, 0];
const VANCE = [62, 50, 41, 88, 12, 50, 73, 49, 95, 20, 104, 51, 66, 38, 77];       // 50+: 10 of 15, last 10 7, last 5 4. Exactly 50 twice
const VANCE_T = [5, 6, 5, 6, 4, 5, 6, 5, 6, 5, 9, 8, 10, 8, 9];                    // 8.8 in his last 5, 5.3 before
const NFL_MEN = {
  "00-0000001": ["Theo Vance", "WR", "HBR", (i) => [80, nflCatch(VANCE_T[i], 4, VANCE[i])]],
  "00-0000002": ["Cole Brandt", "QB", "HBR", (i) => i === 9 ? [30, nflPass(5, 9, 60)] : [100, nflPass(20, 30, 210 + 5 * i)]],       // hurt in Week 11
  "00-0000003": ["Ned Alder", "QB", "HBR", (i) => i === 9 ? [70, nflPass(10, 18, 120)] : null],
  "00-0000004": ["Marcus Dell", "TE", "HBR", (i) => i % 3 === 0 ? [20, null] : i === 14 ? [0, null, 0, 12] : [60, nflCatch(4, 3, 31)]],     // Weeks 1, 4, 8, 11, 14: on the field, no row
  "00-0000005": ["Eli Crane", "RB", "RVL", (i) => [65, nflRun(i < 10 ? 10 : 18, i === 3 ? -4 : 60)]],
  "00-0000006": ["Sam Ortiz", "WR", "RVL", (i) => i === 4 || i === 7 ? null : [75, nflCatch(6, 5, 55)]],                             // Week 5 out, Week 9 not confirmed
  "00-0000007": ["Abe Holt", "WR", "CAP", (i) => i === 3 ? "held" : [85, nflCatch(7, 5, 60)]],                                       // Week 4 held out
  "00-0000008": ["Rex Munro", "WR", ["HBR", "SUM"], (i) => i > 5 && i < 8 ? null : [70, nflCatch(6, 4, 45)]],                         // moved after Week 6
  "00-0000009": ["Ivo Lund", "RB", "SUM", (i) => [55, nflRun(12, 52)]],
  "00-0000010": ["Jon O'Rell-Díaz", "TE", "SUM", (i) => [50, nflCatch(5, 4, 40)]],
};
function nflLogs(edit) {
  const games = [], players = {}, pairs = [["HBR", "RVL"], ["CAP", "SUM"]];
  NFL_WEEKS.forEach((w) => pairs.forEach(([a, h]) => games.push({ id: "2026_" + String(w).padStart(2, "0") + "_" + a + "_" + h, w, a, h, as: [60, a === "CAP" && w === 4 ? 0 : 1, a === "CAP" && w === 4 ? 0 : 1], hs: [60, 1, h === "RVL" && w === 9 ? 0 : 1] })));
  Object.keys(NFL_MEN).forEach((id) => {
    const [n, p, club, at] = NFL_MEN[id], two = Array.isArray(club), g = [];
    NFL_WEEKS.forEach((w, i) => { const x = at(i), c = two ? club[i < 6 ? 0 : 1] : club; if (x) g.push(x === "held" ? [w, c] : [w, c, x[0], Math.round(0.6 * x[0]), 0, x[3] || 0].concat(x[1] || [])); });
    players[id] = { n, p, c: two ? club[1] : club, a: 1, g };
  });
  Object.assign(players["00-0000005"], { s: "Questionable", w: "Limited" });
  Object.assign(players["00-0000004"], { s: "", w: "Full" });
  const d = { season: 2026, through: 16, read: "2026-12-29", files: { stats: "2026-12-29T10:03:10Z", clubs: "2026-12-29T10:03:10Z", snaps: "2026-12-29T10:03:39Z", roster: "2026-12-29T07:04:14Z", injuries: "2026-12-29T07:01:17Z" },
    credit: { text: "Data: nflverse, CC BY 4.0, reduced and combined by Sports Pulse", source: "https://github.com/nflverse/nflverse-data", license: "https://creativecommons.org/licenses/by/4.0/" },
    fields: ["week", "club", "share", "off", "def", "st", "completions", "attempts", "passing_yards", "carries", "rushing_yards", "targets", "receptions", "receiving_yards"],
    teams: { HBR: { report: 17 }, RVL: { report: 17 }, CAP: { report: 16 }, SUM: { report: 17 } }, players, games };
  if (edit) edit(d);
  return d;
}
const NFL_BOARD = (d) => {
  const g = (id, start) => ({ id, sport: "nfl", start_utc: start, away: { abbr: id.split("_")[2], name: id.split("_")[2] }, home: { abbr: id.split("_")[3], name: id.split("_")[3] } });
  d.insights.games.push(g("2026_17_RVL_HBR", "2026-12-30T01:15:00Z"), g("2026_17_SUM_CAP", "2027-01-02T18:00:00Z"));
};
async function openNfl(browser, base, opts, edit, first) {
  const asked = [], got = await openTicket(browser, base, opts, (d) => { NFL_BOARD(d); if (edit) edit(d); }, async (now) => {
    now.nfl = nflLogs(); now.source = NFL_ON; now.logs = ideaLogs(); now.hurt = ESPN_LIST(IDEA_HURT);
    if (first) first(now);
    now.tabs.on("request", (r) => { const m = /nfl_player_logs|nba_player_logs|espn\.com/.exec(r.url()); if (m) asked.push(m[0]); });
    await now.tabs.route("**/insights/nfl-ideas.js*", (r) => r.fulfill({ contentType: "text/javascript", body: now.source(NFL_SRC) }));
    await now.tabs.route("**/nfl_player_logs.json*", (r) => typeof now.nfl === "function" ? now.nfl(r) : r.fulfill({ contentType: "application/json", body: JSON.stringify(now.nfl) }));
  });
  got.asked = asked;
  return got;
}
const nflGo = async (p) => { await goRoute(p, "#/ideas/nfl"); await p.waitForSelector("[data-ni-host]"); };
const niPart = (p, k) => p.$eval('[data-ni-part="' + k + '"]', (x) => x.innerText.replace(/\s+/g, " ").trim());
const niTap = (p, act, arg) => p.click('[data-ni="' + act + '"]' + (arg == null ? "" : '[data-arg="' + arg + '"]'));
const niType = (p, v) => p.fill('[data-ni-in="line"]', v);
const niRows = (p) => p.$$eval('[data-ni-part="counts"] tbody tr', (x) => x.map((tr) => [].map.call(tr.children, (c) => c.textContent).join(" ")).join("; "));
const niLog = (p, week) => p.$$eval(".ni-log tbody tr", (x, w) => { const i = x.findIndex((tr) => tr.querySelector("th") && tr.querySelector("th").textContent === String(w)); if (i < 0) return "absent"; const more = x[i + 1] && x[i + 1].className === "ni-words" ? " [" + x[i + 1].textContent + "]" : ""; return [].slice.call(x[i].children, 1).map((c) => c.textContent.replace(" cleared", "")).join(" ") + more; }, week);
const niOpen = async (p, name) => { if (await p.isVisible("[data-ni-one]")) await niTap(p, "back"); await p.waitForSelector('[data-ni-in="query"]', { state: "visible" }); await p.fill('[data-ni-in="query"]', name); await p.click('[data-ni-part="list"] [data-ni="open"]'); };
const niAt = (p) => p.evaluate(() => { const one = document.querySelector("[data-ni-one]"); return location.hash !== "#/ideas/nfl" ? location.hash : !one || one.hidden ? "list" : one.querySelector("h2").textContent + " " + one.querySelector('[data-ni="market"][aria-pressed="true"]').textContent + " " + one.querySelector('[data-ni="form"][aria-pressed="true"]').textContent + " " + one.querySelector('[data-ni-in="line"]').value; });
const isOk = (name, got, want) => ok(name, got === want, got === want ? got : got + " WANTED " + want);

// Off, as it ships: no choice of league, no address, no request, and Ideas is the page it was.
async function nflOffChecks(browser, base) {
  const { p, problems, asked } = await openNfl(browser, base, {}, null, (now) => { now.source = NFL_OFF; });
  await goRoute(p, "#/ideas/nfl");
  isOk("switched off there is no such address: it opens Winners", await p.evaluate(() => location.hash), "#/picks");
  await toIdeas(p);
  ok("nothing on Ideas names the NFL", !(await p.$(".ni-league, .ni")) && !/NFL/.test(await p.innerText("#insightsRoot")));
  ok("the NFL file is never asked for", asked.indexOf("nfl_player_logs") < 0, asked.join());
  ok("nothing threw", problems.length === 0, problems[0]);
  await p.context().close();
}

async function nflPlayerChecks(browser, base) {
  const { p, problems, asked } = await openNfl(browser, base);
  await nflGo(p);
  isOk("opened by its own address, it asks for its own file once and for nothing of the NBA's", asked.join(), "nfl_player_logs");
  isOk("the league and the section are both marked", (await p.innerText('.duo [aria-current="page"]')) + " " + (await p.innerText('.ni-league [aria-current="page"]')), "Ideas NFL");
  ok("the games to come, off our own board", (await niPart(p, "games")) === "All games RVL at HBR 8:15 SUM at CAP Sat 1:00", await niPart(p, "games"));
  // --- finding somebody
  await p.fill('[data-ni-in="query"]', "orell diaz");
  ok("a name is found without its marks", /Jon O'Rell-Díaz/.test(await niPart(p, "list")));
  await p.fill('[data-ni-in="query"]', "hbr");
  isOk("a club finds everybody on it now, and not the man who left", (await p.$$eval('[data-ni-part="list"] b', (x) => x.map((b) => b.textContent).sort().join())), "Cole Brandt,Marcus Dell,Ned Alder,Theo Vance");
  await p.fill('[data-ni-in="query"]', "nobody");
  ok("nobody found is said", /Nobody matches “nobody”/.test(await niPart(p, "list")));
  await p.fill('[data-ni-in="query"]', ""); await niTap(p, "game", "2026_17_SUM_CAP");
  isOk("one game's players, both clubs", (await p.$$eval('[data-ni-part="list"] .ni-all .tk-i-found b', (x) => x.map((b) => b.textContent).sort().join())), "Abe Holt,Ivo Lund,Jon O'Rell-Díaz,Rex Munro");
  await niTap(p, "game", "");

  // --- Vance: 62 50 41 88 12 50 73 49 95 20 104 51 66 38 77
  await niOpen(p, "vance");
  isOk("50+ receiving yards: season, last 10, last 5, by hand", (await niRows(p)).split("; ")[0], "50+ 10/15 7/10 4/5");
  isOk("targets beside them", (await niRows(p)).split("; ")[1], "Targets a game 6.5 7.1 8.8");
  await niTap(p, "form", "over");
  isOk("Over keeps the games it wins on", (await niRows(p)).split("; ")[0], "Over 49.5 10/15 7/10 4/5");
  await niType(p, "50");
  isOk("over 50 wins on 8, and the two games of exactly 50 are pushes, apart", (await niRows(p)).split("; ").slice(0, 2).join("; "), "Over 50 8/15 6/10 4/5; Exactly 50 push 2 1 0");
  await niTap(p, "form", "under");
  isOk("under 50 wins on the other 5", (await niRows(p)).split("; ").slice(0, 2).join("; "), "Under 50 5/15 3/10 1/5; Exactly 50 push 2 1 0");
  ok("a change in his workload gives both numbers and no reason", /workload changed Targets 8\.8 in his last 5, 5\.3 before\. Offense snaps 80% in his last 5, 80% before\./.test(await niPart(p, "counts")), await niPart(p, "counts"));

  // --- what is typed
  await niTap(p, "form", "atleast");
  for (const [form, text, want] of [["atleast", "49.5", 0], ["atleast", "0", 0], ["atleast", "400", 0], ["atleast", "399", 1], ["atleast", "", 0], ["atleast", "-5", 0], ["atleast", "5e1", 0], ["over", "49.5", 1], ["over", "49.25", 0], ["over", "399.5", 1], ["over", "400", 0], ["over", "0", 0], ["under", "0.5", 1]]) {
    await niTap(p, "form", form); await niType(p, text);
    const head = (await niRows(p)).split("; ")[0], said = await p.innerText("#niWants");
    ok((want ? "taken as typed: " : "refused, nothing counted, and left in the field: ") + form + " “" + text + "”", want ? !said && head.includes(text) : /Nothing is counted/.test(said) && head === "– – – –" && (await p.inputValue('[data-ni-in="line"]')) === text, head + " | " + said);
  }
  for (const [m, top, over] of [["pyd", "599.5", "600"], ["ryd", "399.5", "400"], ["att", "99.5", "100"], ["cmp", "99.5", "100"], ["car", "49.5", "50"], ["rec", "49.5", "50"]]) {
    await niTap(p, "market", m); await niTap(p, "form", "over"); await niType(p, top);
    const a = await p.innerText("#niWants"); await niType(p, over);
    ok("the highest number for " + m + " is " + top, !a && /Nothing is counted/.test(await p.innerText("#niWants")));
  }
  await niTap(p, "market", "wyd"); await niTap(p, "step", "1");
  isOk("yards step by 5", await p.inputValue('[data-ni-in="line"]'), "55");
  await niTap(p, "market", "rec"); await niTap(p, "step", "-1");
  isOk("receptions step by 1", await p.inputValue('[data-ni-in="line"]'), "3");

  // --- on the field with nothing to show for it, and only on special teams
  await niOpen(p, "dell");
  isOk("games with no statistics row count, as zeros: 25+ in 9 of 15, and not 9 of 9", (await (niType(p, "25").then(() => niRows(p)))).split("; ")[0], "25+ 9/15 6/10 3/5");
  isOk("such a game in his list", await niLog(p, 1), "at RVL 0 0 20% [Limited · Low snaps for him, reason not known]");
  await niTap(p, "form", "under"); await niType(p, "0.5");
  isOk("and it is an under", (await niRows(p)).split("; ")[0], "Under 0.5 6/15 4/10 2/5");
  ok("on the report with no game status: said, and never “healthy”", /On the Week 17 report, full practice\. No game status given\./.test(await niPart(p, "head")) && !/healthy/i.test(await p.innerText("#insightsRoot")));

  // --- a passer hurt in a game, and the man who came in
  await niOpen(p, "brandt");
  ok("the day he left early is a low one, for no reason given, and still counts", /60 9 30% \[Low snaps for him, reason not known\]|60 9 30% \[.*Low snaps/.test(await niLog(p, 11)) && (await niRows(p)).startsWith("225+ 11/15"), (await niLog(p, 11)) + " | " + (await niRows(p)));
  isOk("another passer had more snaps that day", await niLog(p, 11), "at RVL 60 9 30% [Relief · Low snaps for him, reason not known]");
  isOk("any other day he had the most", await niLog(p, 10), "at RVL 250 30 100% [Most snaps]");
  await niOpen(p, "alder");
  isOk("the other man had the most in it", await niLog(p, 11), "at RVL 120 18 70% [Most snaps]");
  ok("nothing is said of the weeks before his first", /first game on file is Week 11/.test(await niPart(p, "log")) && (await niLog(p, 5)) === "absent");
  isOk("after it, he did not play", await niLog(p, 12), "at RVL Did not play");

  // --- what cannot be settled
  await niOpen(p, "ortiz"); await niTap(p, "market", "wyd");
  isOk("not listed on a whole list: did not play", await niLog(p, 5), "vs HBR Did not play");
  isOk("not listed on a short one: not confirmed", await niLog(p, 9), "vs HBR Not confirmed");
  ok("which is said over his counts, and is in no count", /Week 9: not confirmed that he did not play/.test(await niPart(p, "head")) && (await niRows(p)).startsWith("50+ 13/13"), await niRows(p));
  await niOpen(p, "holt");
  isOk("a club game held out has no numbers", await niLog(p, 4), "at SUM Held out");
  ok("and is said over his counts", /Week 4 is held out/.test(await niPart(p, "head")) && (await niRows(p)).startsWith("50+ 14/14"));
  ok("no report for this week is not “not listed”", /No Week 17 injury report from CAP on file yet/.test(await niPart(p, "head")));
  await niOpen(p, "munro");
  ok("a trade: each game is his club's of that day, and nothing is said of the weeks between", /for HBR/.test(await niLog(p, 6)) && !/for/.test(await niLog(p, 10)) && (await niLog(p, 8)) === "absent" && (await niRows(p)).startsWith("50+ 0/13"));
  await niOpen(p, "crane");
  ok("Questionable, for this week, with his practice", /Listed Questionable for Week 17, limited practice\./.test(await niPart(p, "head")));
  isOk("yards can be under zero", await niLog(p, 4), "vs HBR -4 10 65%");
  ok("the credit names the source and the license, with links", (await p.$$eval('[data-ni-part="foot"] a', (x) => x.map((a) => a.href).join())) === "https://github.com/nflverse/nflverse-data,https://creativecommons.org/licenses/by/4.0/");
  ok("no price, chance of ours or green anywhere", !/DraftKings|odds of|edge|value bet|BET\b|probab/i.test(await p.innerText("#insightsRoot")));
  ok("nothing is stored on the phone", (await p.evaluate(() => Object.keys(localStorage).filter((k) => /nfl/i.test(k)).join())) === "");
  ok("nothing threw", problems.length === 0, problems[0]);
  await p.context().close();
}

async function nflEdgeChecks(browser, base) {
  // --- playoffs, a missing game, an old report, no report time, not active
  let { p, problems, now } = await openNfl(browser, base, {}, null, (now) => {
    now.nfl = nflLogs((d) => {
      ["HBR", "CAP"].forEach((a, i) => d.games.push({ id: "2026_19_" + a + "_" + ["RVL", "SUM"][i], w: 19, a, h: ["RVL", "SUM"][i], p: 1, as: [60, 1, 1], hs: [60, 1, 1] }));
      d.players["00-0000001"].g.push([19, "HBR", 90, 54, 0, 0, 0, 0, 0, 0, 0, 9, 8, 120]);
      d.players["00-0000009"].a = 0;
      d.files.injuries = "2026-12-28T07:01:17Z";
    });
  });
  await nflGo(p); await niOpen(p, "vance");
  ok("a playoff game is apart, and in none of the season's counts", (await niRows(p)).startsWith("50+ 10/15 7/10 4/5") && /Playoffs, apart 50\+ in 1 of 1/.test(await niPart(p, "counts")), await niPart(p, "counts"));
  isOk("and marked in his list", await niLog(p, 19), "at RVL 120 9 90% [Playoffs]");
  ok("a report over 36 hours old says so", /from Mon, Dec 28, 2:01 AM\. It may be out of date/.test(await niPart(p, "head")), await niPart(p, "head"));
  await niOpen(p, "lund");
  ok("not on an active roster: his history, and no next game", /not on a club’s active roster/.test(await niPart(p, "head")) && !/SUM at CAP/.test(await niPart(p, "head")) && (await niRows(p)).startsWith("50+ 15/15"));
  ok("nothing threw", problems.length === 0, problems[0]);
  await p.context().close();

  ({ p, problems } = await openNfl(browser, base, {}, null, (now) => { now.nfl = nflLogs((d) => { d.games = d.games.filter((g) => !(g.w === 16 && g.a === "HBR")); Object.values(d.players).forEach((x) => { x.g = x.g.filter((r) => r[0] !== 16 || !/HBR|RVL/.test(r[1])); }); delete d.files.injuries; }); }));
  await nflGo(p); await niOpen(p, "vance");
  ok("a club game that never arrived is named", /1 game of HBR’s is not on file \(Week 7 or 16\)/.test(await niPart(p, "head")), await niPart(p, "head"));
  ok("a report with no time says nobody knows its age", /no time that can be trusted/.test(await niPart(p, "head")));
  await p.context().close();

  // --- the file missing, broken, then there
  ({ p, problems, now } = await openNfl(browser, base, {}, (d) => { d.insights.games = []; d.insights.games_failed = ["nfl"]; }, (now) => { now.nfl = (r) => r.fulfill({ status: 404, body: "" }); }));
  await nflGo(p); await p.waitForSelector('[data-ni="read"]');
  ok("no file: said, and nothing to search", /did not load/.test(await niPart(p, "stop")) && !(await p.isVisible("[data-ni-browse]")));
  now.nfl = { games: [] }; await niTap(p, "read"); await p.waitForTimeout(100);
  ok("an empty one is no better", /did not load/.test(await niPart(p, "stop")));
  now.nfl = nflLogs(); await niTap(p, "read"); await p.waitForSelector('[data-ni-in="query"]', { state: "visible" });
  ok("a board whose NFL games failed is not a week off", /NFL games did not load in this update/.test(await niPart(p, "list")));
  await p.context().close();

  // --- tipoff with the page open
  ({ p } = await openNfl(browser, base));
  await nflGo(p); await niOpen(p, "vance");
  await tkAt(p, "2026-12-30T01:16:00Z");
  ok("once his game has started it is no longer his next one", /RVL at HBR has started\./.test(await niPart(p, "head")) && !/8:15 PM|Week 17/.test(await niPart(p, "head")), await niPart(p, "head"));
  await p.context().close();
}

// The review of PR 119 (2026-12-30): how old the injury file is, whose season it is, a former club's missing
// game, a share nobody can read, and one man twice in a week.
async function nflReviewChecks(browser, base) {
  const see = async (edit, board, look) => {
    const { p, problems } = await openNfl(browser, base, {}, board, (now) => { now.nfl = nflLogs(edit); });
    await nflGo(p); await look(p);
    ok("  nothing threw", problems.length === 0, problems[0]);
    await p.context().close();
  };
  const find = async (p, name) => { if (await p.isVisible("[data-ni-one]")) await niTap(p, "back"); await p.fill('[data-ni-in="query"]', name); return niPart(p, "list"); };
  await see(null, null, async (p) => {
    ok("a fresh injury file gives its time over the list, and no warning", /^Injury report file from Tue, Dec 29, 2:01 AM\. No mark does not mean he is playing\.$/.test(await niPart(p, "note")), await niPart(p, "note"));
    await niOpen(p, "crane");
    ok("and on a player, once", /from Tue, Dec 29, 2:01 AM/.test(await niPart(p, "head")) && !(await niPart(p, "note")));
    await niOpen(p, "lund"); await tkAt(p, "2026-12-30T19:06:00Z");          // his game is on Saturday
    ok("36 hours on, with the page open, it warns", /may be out of date/.test(await niPart(p, "head")), await niPart(p, "head"));
  });
  for (const [what, time, says] of [["eight days old", "2026-12-21T07:01:17Z", /may be out of date.*from Mon, Dec 21/], ["with no time", null, /may be out of date.*no time that can be trusted/], ["from the future", "2027-01-20T07:00:00Z", /may be out of date.*no time that can be trusted/]]) {
    await see((d) => { d.files.injuries = time; }, null, async (p) => {
      const top = await niPart(p, "note"); await niTap(p, "game", "2026_17_RVL_HBR"); const game = await niPart(p, "note"); await niTap(p, "game", ""); await find(p, "vance");
      ok("an injury file " + what + " is said over the list, a game and a search", says.test(top) && says.test(game) && says.test(await niPart(p, "note")) && !!(await p.$('[data-ni-injury="old"].tk-check')), top);
      await niOpen(p, "vance");
      ok("  and beside “not listed” on his page", /Not listed on HBR’s Week 17 report\. That does not confirm he is playing\. That file may be out of date\./.test(await niPart(p, "head")), await niPart(p, "head"));
    });
  }
  await see((d) => {
    d.teams.HBR.lost = 1; const x = d.players;
    Object.assign(x["00-0000002"], { s: "Out", w: "None", i: 17, d: 1 }); Object.assign(x["00-0000005"], { i: 16 }); Object.assign(x["00-0000008"], { s: "Questionable", w: "Limited", i: 17 });
    d.read = "2026-12-27";
  }, null, async (p) => {
    ok("a daily read that was missed is said", /last read Sun, Dec 27/.test(await niPart(p, "note")), await niPart(p, "note"));
    ok("an entry that fits nobody: every unlisted man of that club is uncertain", /Injury status not certain/.test(await find(p, "vance")));
    await niOpen(p, "vance"); ok("  with the reason", /1 entry on HBR’s Week 17 report cannot be matched to a player, so he may be on it/.test(await niPart(p, "head")), await niPart(p, "head"));
    await niOpen(p, "brandt"); ok("listed Out and then dropped: still Out, and said", /Listed Out for Week 17, did not practice\. Today’s file no longer lists him/.test(await niPart(p, "head")), await niPart(p, "head"));
    await niOpen(p, "crane"); ok("last week's listing is not this week's", /Not listed on RVL’s Week 17 report/.test(await niPart(p, "head")), await niPart(p, "head"));
    await niOpen(p, "munro"); ok("a listing goes with the man, whichever club wrote it", /Listed Questionable for Week 17/.test(await niPart(p, "head")));
  });

  // --- seasons
  const nextYear = (d) => { d.insights.games.filter((g) => g.sport === "nfl").forEach((g) => { g.id = g.id.replace("2026_17", "2027_01"); }); };
  await see(null, nextYear, async (p) => {
    ok("last season's file beside a new season's Week 1: no game, and it says that season is over", /2026 season’s games, and that season is over/.test(await niPart(p, "note")) && !(await niPart(p, "games")) && !/RVL at HBR/.test(await niPart(p, "list")) && /No game of the 2026 season/.test(await niPart(p, "list")), await niPart(p, "note") + (await niPart(p, "list")));
    ok("  a man is found by his history, dated", /15 games in 2026/.test(await find(p, "vance")) && !/RVL at HBR/.test(await niPart(p, "list")), await niPart(p, "list"));
    await niOpen(p, "crane");
    ok("  with no next game and no status now", /From the 2026 season, which is over/.test(await niPart(p, "head")) && !/Questionable|Injury report|at HBR/.test(await niPart(p, "head")), await niPart(p, "head"));
    ok("  and his games say whose they are", /2026 season, game by game/i.test(await niPart(p, "log")) && /Past games of the 2026 season/.test(await niPart(p, "counts")));
  });
  await see((d) => { Object.assign(d, { read: "2027-01-10" }); d.files.injuries = "2027-01-10T07:00:00Z"; d.teams.HBR.report = 19; }, (d) => { d.insights.games.push(...d.insights.games.filter((g) => g.id === "2026_17_RVL_HBR").map((g) => Object.assign({}, g, { id: "2026_19_RVL_HBR", start_utc: "2027-01-11T01:15:00Z" }))); }, async (p) => {
    await tkAt(p, "2027-01-10T18:00:00Z");
    ok("a playoff game in January is still the 2026 season's", /RVL at HBR/.test(await niPart(p, "games")) && !/is over/.test(await niPart(p, "note")), await niPart(p, "games"));
  });

  // --- a former club's missing game, shares, and two games in one week
  const drop = (w, club) => (d) => { d.games = d.games.filter((g) => !(g.w === w && (g.a === club || g.h === club))); Object.values(d.players).forEach((x) => { x.g = x.g.filter((r) => !(r[0] === w && (club === "HBR" ? /HBR|RVL/ : /CAP|SUM/).test(r[1]))); }); };
  await see(drop(5, "HBR"), null, async (p) => {
    ok("a man traded since, whose old club has a game missing: found with the warning", /1 game not settled/.test(await find(p, "munro")), await niPart(p, "list"));
    await niOpen(p, "munro");
    ok("  and told which club and which weeks", /1 game of HBR’s, a former club, is not on file \(Week 5 or 7\), so his counts may be short/.test(await niPart(p, "head")), await niPart(p, "head"));
  });
  await see((d) => { drop(14, "HBR")(d); d.players["00-0000008"].g[5][1] = "SUM"; }, null, async (p) => { ok("a game his old club played after he left, before its week off, is nothing to him", !/not settled/.test(await find(p, "munro")) && /1 game not settled/.test(await find(p, "vance"))); });
  await see((d) => { d.players["00-0000001"].g[14][2] = null; d.players["00-0000008"].g[7] = [10, "HBR", 70, 42, 0, 0]; d.players["00-0000008"].g.push([10, "SUM", 70, 42, 0, 0, 0, 0, 0, 0, 0, 6, 4, 99]); }, null, async (p) => {
    await niOpen(p, "vance");
    ok("a share nobody can read is a dash, not 0, out of the average, and the game still counts", /10 –$|10 – /.test((await niLog(p, 16)) + " ") || /9 –$/.test(await niLog(p, 16)), await niLog(p, 16));
    ok("  80% either way", /Offense snaps 80% 80% 80%/.test(await niRows(p)) && (await niRows(p)).startsWith("50+ 10/15"), await niRows(p));
    await niOpen(p, "munro");
    ok("two games in one week: neither replaces the other, and it is held out", /Held out/.test(await niLog(p, 10)) && /Week 10 is held out/.test(await niPart(p, "head")), await niLog(p, 10));
  });
  await see((d) => { d.games.push(Object.assign({}, d.games[0], { id: "2026_01_HBR_SUM", h: "SUM" })); }, null, async (p) => { ok("a club with two games in one week: the file is not used", /did not load/.test(await niPart(p, "stop")), await niPart(p, "stop")); });
}

// From Winners, back and forward, and what the other half and the ticket keep through all of it.
async function nflNavChecks(browser, base) {
  const { p, problems, asked, now } = await openNfl(browser, base);
  const wait = () => p.waitForTimeout(120), go = async (n) => { await p.evaluate((k) => history.go(k), n); await wait(); }, store = () => p.evaluate(() => JSON.stringify(Object.keys(localStorage).sort().map((k) => [k, localStorage.getItem(k)])));
  // A ticket, a damaged bet and an offer journal, all made up. Parlay is not opened in between: opening it
  // is what sets a damaged offer journal aside.
  await tkFill(p); await goRoute(p, "#/build"); await tkType(p, "total", "410");
  await p.evaluate(() => { localStorage.setItem("sp.offers.v1", '{"made":"up"}'); localStorage.setItem("sp.bet.x.y", "{broken"); });
  await toIdeas(p); await tiTap(p, "stat", "ast"); await wait();
  const before = await store(), list = await p.$eval(".tk", (x) => x.innerText), nba = asked.length;
  await p.click('.ni-league a[href="#/ideas/nfl"]'); await p.waitForSelector("[data-ni-host]"); await wait();
  isOk("one tap from the NBA list, and only the NFL file is asked for", asked.slice(nba).join(), "nfl_player_logs");
  ok("the ticket stays over the tabs", await p.isVisible("#ticketBar"));
  await niOpen(p, "vance"); await niType(p, "60"); await niOpen(p, "ortiz");
  isOk("the next man at his position opens at the same number", await niAt(p), "Sam Ortiz Rec yards N+ 60");
  await niTap(p, "market", "rec"); await niType(p, "6");
  await go(-1); isOk("back is the list", await niAt(p), "list");
  isOk("with what he searched for still in it", await p.inputValue('[data-ni-in="query"]'), "ortiz");
  await go(1); isOk("forward is that player, his statistic and his number", await niAt(p), "Sam Ortiz Receptions N+ 6");
  await p.click('.duo a[href="#/ideas/nfl"]'); await wait();
  isOk("“Ideas” over an open player is the list", await niAt(p), "list");
  const seen = asked.length;
  await goRoute(p, "#/picks"); await p.click('.duo a:has-text("Ideas")'); await p.waitForSelector("[data-ni-host]"); await wait();
  isOk("from Winners, Ideas goes back to the league he was on, and nothing is read again", (await niAt(p)) + " " + asked.slice(seen).join(), "list ");
  await go(-1); isOk("and back from there is Winners", await niAt(p), "#/picks");
  await go(1); await niOpen(p, "vance"); await goRoute(p, "#/games"); await go(-1); await p.waitForSelector("[data-ni-host]"); await wait();
  isOk("back into an open player from another section", await niAt(p), "Theo Vance Receptions N+ 6");
  isOk("nothing of the ticket, the offers or the journal has moved", await store(), before);
  await p.click('.ni-league a[href="#/ideas"]'); await p.waitForSelector(".tk-i-list"); await wait();
  isOk("the NBA list is as he left it, filter included", await p.$eval(".tk", (x) => x.innerText), list);
  await p.click("#ticketBar"); await tkShows(p, "ticket");
  ok("and so is the ticket, its total still typed", (await p.inputValue('[data-tk-in="total"]')) === "410" && /Marsh/.test(await tkSay(p, "ticket")));
  // Tipoff on the NFL page: the ticket is rescued exactly as from any other section.
  await p.click('.duo a:has-text("Ideas")'); await p.click('.ni-league a[href="#/ideas/nfl"]'); await p.waitForSelector("[data-ni-host]");
  await tkAt(p, "2026-12-30T00:31:00Z"); await wait();
  ok("a game that starts while he is here leaves the ticket's copy and its question, as anywhere", /Did you place it/.test(await p.innerText("#ticketBar")) && (await p.evaluate(() => Object.keys(localStorage).filter((k) => /^sp\.left\./.test(k)).length)) === 1, await p.innerText("#ticketBar"));
  ok("nothing threw", problems.length === 0, problems[0]);
  await p.context().close();
}

const nlRanks = (p) => p.$$eval('[data-ni-part="list"] .tk-i-list', (x) => x.map((ol) => [].map.call(ol.children, (li) => [li.querySelector(".tk-i-no").textContent, li.querySelector("b").textContent].concat([].map.call(li.querySelectorAll(".tk-i-counts b"), (b) => b.textContent)).join(" ").trim()).join("; ")).join(" CHECK "));
// The ranked list. Vance 62 50 41 88 12 50 73 49 95 20 104 51 66 38 77; Munro 45 in each of 13; O'Rell-Díaz 40 in each of 15.
async function nflRankChecks(browser, base) {
  let { p, problems } = await openNfl(browser, base);
  await nflGo(p); await niTap(p, "stat", "pyd"); await p.waitForSelector(".ni-ladder");
  isOk("passing yards open at 225", await nlRanks(p), "1 Cole Brandt 11/15 9/10 5/5");
  await niTap(p, "stat", "wyd");
  isOk("receiving yards open at 50: the most often first, then more games before fewer", await nlRanks(p), "1 Vance 10/15 7/10 4/5; 2 Jon O'Rell-Díaz 0/15 0/10 0/5; 3 Rex Munro 0/13 0/10 0/5".replace("1 Vance", "1 Theo Vance"));
  ok("who was compared and who was left out are counted", /3 players compared.*4 or more targets in at least 6 of his last 8\. Left out: 5 with too few games or too little of the ball, 2 with a game that is not settled\./.test(await niPart(p, "list")), await p.innerText("[data-ni-left]"));
  await niTap(p, "line", "40");
  isOk("one number for everybody: at 40", await nlRanks(p), "1 Jon O'Rell-Díaz 15/15 10/10 5/5; 2 Rex Munro 13/13 10/10 5/5; 3 Theo Vance 12/15 8/10 4/5");
  ok("workload is on the row, last 5 beside the season", /Targets 6\.5 a game, 8\.8 in his last 5/.test(await niPart(p, "list")));
  await niTap(p, "stat", "rec");
  isOk("the numbers offered are the fixed ones", await p.$$eval(".ni-ladder button", (x) => x.map((b) => b.textContent).join(" ")), "3+ 4+ 5+ 6+ 7+");
  await niTap(p, "stat", "ryd");
  isOk("Questionable is listed apart, with no place", await nlRanks(p), "1 Ivo Lund 15/15 10/10 5/5 CHECK Eli Crane 14/15 10/10 5/5");
  // --- a row to the player and back
  await niTap(p, "stat", "wyd"); await p.click('.tk-i-list [data-arg^="00-0000001|"]');
  isOk("a row opens him at the list's own statistic and number", await niAt(p), "Theo Vance Rec yards N+ 40");
  isOk("with the same counts", (await niRows(p)).split("; ")[0], "40+ 12/15 8/10 4/5");
  await p.evaluate(() => history.back()); await p.waitForTimeout(120);
  isOk("back is the list at the same statistic and number", (await p.innerText('[data-ni="stat"][aria-pressed="true"]')) + " " + (await p.innerText('[data-ni="line"][aria-pressed="true"]')), "Rec yards 40+");
  await goRoute(p, "#/picks"); await p.click('.duo a:has-text("Ideas")'); await p.waitForSelector(".ni-ladder");
  isOk("and still is after Winners", await p.innerText('[data-ni="line"][aria-pressed="true"]'), "40+");
  await p.fill('[data-ni-in="query"]', "ortiz");
  ok("a man left off is found by the search, with the reason", !(await p.$(".ni-ladder")) && /Sam Ortiz.*1 game not settled/.test(await niPart(p, "list")));
  ok("no price, chance of ours or BET in it, and nothing threw", !/odds of|edge|value|BET\b|probab/i.test(await p.innerText("#insightsRoot")) && !problems.length, problems[0]);
  await p.context().close();

  // --- each way on and off it, at its edge
  const at = async (stat, edit, board) => {
    const got = await openNfl(browser, base, {}, board, (now) => { now.nfl = nflLogs(edit); });
    await nflGo(got.p); await got.p.waitForSelector('[data-ni-part="list"] :is(.tk-i-chips, .tk-wait)'); if (await got.p.$('[data-ni="stat"]')) await niTap(got.p, "stat", stat);
    const out = [(await nlRanks(got.p)), await niPart(got.p, "list"), await niPart(got.p, "note")];
    await got.p.context().close();
    return out;
  };
  const V = "00-0000001", L = "00-0000009", weeks = (n) => (d) => { d.players[L].g = d.players[L].g.slice(-n); };
  const [eight, seven, five, six, out, doubt, old, off, gone, tie, post, none, stale, lost, left, traded, january, blank] = await Promise.all([
    at("ryd", weeks(8)), at("ryd", weeks(7)),
    at("ryd", (d) => { d.players[L].g.slice(-8).forEach((r, i) => { if (i < 3) r[9] = 7; }); }), at("ryd", (d) => { d.players[L].g.slice(-8).forEach((r, i) => { r[9] = i < 2 ? 7 : 8; }); }),
    at("ryd", (d) => { Object.assign(d.players[L], { s: "Out", w: "None" }); }), at("ryd", (d) => { Object.assign(d.players[L], { s: "Doubtful", w: "None" }); }), at("ryd", (d) => { Object.assign(d.players[L], { s: "Out", w: "None" }); d.teams.SUM.report = 16; }),
    at("ryd", (d) => { d.players[L].a = 0; }), at("ryd", (d) => { d.games = d.games.filter((g) => !(g.w === 2 && g.h === "SUM")); Object.values(d.players).forEach((x) => { x.g = x.g.filter((r) => r[0] !== 2 || !/CAP|SUM/.test(r[1])); }); }),
    at("wyd", (d) => { const a = JSON.parse(JSON.stringify(d.players[V])); a.n = "Tied Man"; d.players["00-0000099"] = a; d.players["00-0000098"] = Object.assign(JSON.parse(JSON.stringify(a)), { n: "Below Man", g: a.g.map((r) => r.slice(0, 13).concat(10)) }); }),
    at("wyd", (d) => { d.games.push({ id: "2026_19_HBR_RVL", w: 19, a: "HBR", h: "RVL", p: 1, as: [60, 1, 1], hs: [60, 1, 1] }); d.players[V].g.push([19, "HBR", 90, 54, 0, 0, 0, 0, 0, 0, 0, 9, 8, 120]); }),
    at("wyd", null, (d) => { d.insights.games = d.insights.games.filter((g) => g.sport !== "nfl"); }),
    // The review of PR 119 and 120 (2026-12-30).
    at("ryd", (d) => { d.files.injuries = "2026-12-21T07:01:17Z"; }), at("ryd", (d) => { d.teams.SUM.lost = 1; }),
    at("ryd", (d) => { Object.assign(d.players[L], { s: "", w: "None", i: 17, d: 1 }); }),
    at("wyd", (d) => { d.games = d.games.filter((g) => !(g.w === 5 && g.a === "HBR")); Object.values(d.players).forEach((x) => { x.g = x.g.filter((r) => r[0] !== 5 || !/HBR|RVL/.test(r[1])); }); }),
    at("wyd", null, (d) => { d.insights.games.filter((g) => g.sport === "nfl").forEach((g) => { g.id = g.id.replace("2026_17", "2027_01"); }); }),
    at("wyd", (d) => { d.players[V].g[14][2] = null; }),
  ]);
  ok("8 games is enough, 7 is not", /Lund 8\/8/.test(eight[0]) && !/Lund/.test(seven[0]), eight[0] + " | " + seven[0]);
  ok("8 carries in 6 of his last 8 is enough, in 5 is not", /Lund/.test(six[0]) && !/Lund/.test(five[0]), six[0] + " | " + five[0]);
  ok("Out is left off and counted", !/Lund/.test(out[0]) && /1 listed Out/.test(out[1]), out[1]);
  ok("Doubtful is under Check first", /CHECK.*Lund/.test(doubt[0].replace(/^/, "CHECK ")) && !/^\d+ Ivo/.test(doubt[0]), doubt[0]);
  ok("last week's Out is not this week's: listed, saying there is no report yet", /1 Ivo Lund/.test(old[0]) && /No Week 17 injury report yet/.test(old[1]), old[0]);
  ok("not on an active roster, not listed", !/Lund/.test(off[0]));
  ok("a club's game that never arrived takes its men off", !/Lund/.test(gone[0]) && /not settled/.test(gone[1]), gone[0]);
  ok("the same share of the same games is the same place, and the next place counts both", /^1 Theo Vance .*; 1 Tied Man .*; 3 /.test(tie[0]), tie[0]);
  ok("a playoff game is beside his season and does not move it", /1 Theo Vance 10\/15 7\/10 4\/5/.test(post[0]) && /Playoffs, apart 1\/1/.test(post[1]), post[1]);
  ok("an injury file eight days old warns over the list, before any name", /^1 Ivo Lund/.test(stale[0]) && /^Injury news here may be out of date/.test(stale[2]), stale[2]);
  ok("an entry that fits nobody puts the club's unlisted men under Check first", /^Ivo Lund/.test(lost[0]) && /Injury status not certain/.test(lost[1]), lost[0]);
  ok("and so does a man dropped from this week's report", /^Ivo Lund/.test(left[0]), left[0]);
  ok("a traded man whose old club has a game missing is off, counted, and not lost quietly", !/Munro/.test(traded[0]) && /with a game that is not settled/.test(traded[1]), traded[0]);
  ok("last season's games never rank anybody for a new season's Week 1", !january[0] && /No game of the 2026 season is still to come/.test(january[1]) && /that season is over/.test(january[2]), january[0]);
  ok("a share nobody can read changes nobody's place", /^1 Theo Vance 10\/15 7\/10 4\/5/.test(blank[0]), blank[0]);
  ok("no game to come, no list, and the search still there", !none[0] && /No NFL game still to come/.test(none[1]), none[1]);
}

// ALL PROPS, on one invented set at the end of a season: 17 club games in Weeks 1 to 18, week 7 off, Week 19 to
// come. One page and one file for every edge, because the browser job has little time to spare. Each man
// reaches one number in the games marked: SPAN(games, a, b, c) is `a` hits in the games before his last 10,
// then b in five and c in the last five. 45 yards is a hit at 40+, 16 carries at 15+, 4 catches at 4+.
const ALL_WEEKS = Array.from({ length: 18 }, (_, i) => i + 1).filter((w) => w !== 7);
const SPAN = (n, a, b, c) => [[n - 10, a], [5, b], [5, c]].flatMap(([k, hits]) => Array.from({ length: k }, (_, i) => i < hits));
const allYds = (hit) => nflCatch(6, 1, hit ? 45 : 10), allCar = (hit) => nflRun(hit ? 16 : 9, 5), allAtt = (hit) => nflPass(10, hit ? 32 : 24, 100), allRec = (hit) => nflCatch(6, hit ? 4 : 1, 10);
//  name, position, club, hits, a game's statistics (hit, games from the end), and anything else about him
const ALL_MEN = [
  // Half or more, in the order they must come
  ["Dane Voss", "WR", "HBR", SPAN(13, 2, 4, 3), allYds],                       // 9/13
  ["Milo Keane", "WR", "RVL", SPAN(16, 4, 3, 4), allYds],                      // 11/16
  ["Cole Brandt", "QB", "HBR", SPAN(17, 3, 4, 4), allAtt],                     // 11/17, last 10 8
  ["Theo Vance", "RB", "HBR", SPAN(17, 5, 3, 3), allCar],                      // 11/17, 6, 3
  ["Ivo Lund", "TE", "CAP", SPAN(17, 5, 3, 3), allRec],                        // the same, and a later kickoff
  ["Rhys Calder", "RB", "RVL", SPAN(17, 5, 4, 2), allCar],                     // 11/17, 6, 2
  ["Nico Farrow", "WR", "HBR", SPAN(17, 4, 3, 3), (h) => nflCatch(6, h ? 4 : 1, h ? 45 : 10)],                     // both 10/17: receptions come first
  ["Joel Marsh", "WR", "SUM", SPAN(17, 4, 3, 3), (h, k) => nflCatch(6, k < 9 ? 4 : 1, h ? 45 : 10)],               // yards 10/17 over receptions 9/17
  ["Eli Crane", "WR", "RVL", SPAN(17, 3, 3, 3), (h, k) => nflCatch(k === 0 ? 8 : k < 5 ? 7 : 10, 1, h ? 45 : 10)], // targets down 28%: not enough
  ["Owen Pike", "WR", "RVL", SPAN(17, 3, 3, 3), (h, k) => nflCatch(k < 5 ? 8 : 5, 1, h ? 45 : 10), { snaps: (k) => k < 5 ? 66 : 80 }],   // targets up, snaps down 14
  ["Abe Holt", "WR", "CAP", SPAN(17, 3, 3, 3), allYds, { from: "RVL", since: 5 }],          // five games for his club
  ["Sam Ortiz", "WR", "RVL", SPAN(16, 3, 2, 3), allYds],                       // 8/16
  ["Finn Doyle", "WR", "SUM", SPAN(10, 0, 3, 2), allYds],                      // 5/10: the same share of fewer games
  // Most games
  ["Rex Munro", "RB", "SUM", SPAN(17, 6, 4, 4), allCar],                       // 14/17
  ["Jon O'Rell-Díaz", "TE", "SUM", SPAN(17, 5, 4, 3), allRec],                 // 12/17 is 70.6%: not under 70
  ["Gus Hale", "WR", "HBR", SPAN(10, 0, 4, 3), allYds],                        // 7/10 is 70%
  ["Kit Rowan", "WR", "HBR", SPAN(17, 7, 4, 4), allYds],                       // 15/17 is over 85: nowhere
  // Under half
  ["Ty Beck", "WR", "RVL", SPAN(17, 3, 1, 2), allYds],                         // 6/17
  ["Lars Winn", "WR", "CAP", SPAN(10, 0, 2, 1), allYds],                       // 3/10: 4 more missed than cleared, against 5 for Beck
  ["Max Stroud", "WR", "CAP", SPAN(17, 3, 1, 1), allYds],                      // 5/17 is 29%: nowhere
  // Nowhere, each for its own reason
  ["Pat Ames", "WR", "RVL", SPAN(9, 0, 3, 3).slice(1), allYds],                // nine games
  ["Lee Sorrel", "WR", "RVL", SPAN(16, 6, 2, 2), (h, k) => nflCatch(6, 1, h ? 55 : k === 0 ? 45 : 10)],            // 50+ 10/16 but 4 of 10. 40+ would do
  ["Roy Tamm", "TE", "HBR", SPAN(17, 5, 3, 3), (h) => nflCatch(6, h ? 3 : 1, h ? 30 : 10)],                        // only our smallest numbers
  ["Cy Dorn", "WR", "HBR", SPAN(17, 5, 3, 3), (h, k) => nflCatch(k === 3 || k === 5 || k === 7 ? 3 : 6, 1, h ? 45 : 10)],                    // 4 targets in 5 of his last 8
  // Check first
  ["Ned Alder", "WR", "HBR", SPAN(17, 5, 3, 3), allYds, { s: "Questionable" }],
  ["Bo Trask", "WR", "RVL", SPAN(17, 5, 3, 3), (h, k) => nflCatch(k < 5 ? 7 : 10, 1, h ? 45 : 10)],                // targets down exactly 30%
  ["Ian Wells", "TE", "CAP", SPAN(17, 5, 3, 3), allRec, { snaps: (k) => k < 5 ? 65 : 80 }],                        // snaps down exactly 15
  ["Vic Lowry", "WR", "SUM", SPAN(16, 4, 3, 3), allYds, { missed: 1 }],        // Week 18
  ["Hal Boone", "QB", "RVL", SPAN(17, 4, 3, 3), allAtt, { snaps: (k) => k === 0 ? 20 : 100 }],
  ["Zed Marlow", "WR", "HBR", SPAN(17, 3, 3, 3), (h, k) => k ? allYds(h) : null, { snaps: (k) => k ? 65 : 0, st: 1 }],     // special teams only in Week 18: 52% in his last 5, 13 down
  ["Jed Cobb", "WR", "CAP", SPAN(17, 4, 3, 3), allYds, { from: "RVL", since: 4 }],
  // Off it altogether
  ["Dex Moran", "QB", "RVL", [true], () => nflPass(10, 20, 100), { snaps: () => 80 }],
  ["Art Quill", "WR", "SUM", SPAN(17, 5, 3, 3), allYds, { s: "Out" }],
  ["Ben Roach", "WR", "SUM", SPAN(17, 5, 3, 3), allYds, { a: 0 }],
  ["Del Yates", "WR", "SUM", SPAN(17, 5, 3, 3), allYds, { held: 4 }],
];
function allLogs(edit) {
  const d = nflLogs(), n = ALL_WEEKS.length; d.players = {}; d.games = [];
  ALL_WEEKS.forEach((w) => [["HBR", "RVL"], ["CAP", "SUM"]].forEach(([a, h]) => d.games.push({ id: "2026_" + String(w).padStart(2, "0") + "_" + a + "_" + h, w, a, h, as: [60, 1, 1], hs: [60, 1, 1] })));
  ALL_MEN.forEach(([name, pos, club, hits, stats, more], j) => {
    const x = more || {}, end = n - (x.missed || 0), g = hits.map((hit, i) => {
      const k = hits.length - 1 - i, w = ALL_WEEKS[end - 1 - k], c = x.from && k >= x.since ? x.from : club, snaps = x.snaps ? x.snaps(k) : pos === "QB" ? 100 : 80;
      return x.held === k ? [w, c] : [w, c, snaps, Math.round(0.6 * snaps), 0, k ? 0 : x.st || 0].concat(stats(hit, k) || []);
    });
    // Ids run backwards, so that nothing in the wanted order can come from them by luck.
    d.players["00-00001" + String(99 - j)] = Object.assign({ n: name, p: pos, c: club, a: x.a == null ? 1 : x.a, g }, x.s ? { s: x.s, w: "Limited" } : {});
  });
  Object.assign(d, { through: 18, read: "2027-01-08" }); d.files.injuries = "2027-01-08T07:01:17Z";
  Object.values(d.teams).forEach((t) => { t.report = 19; });
  if (edit) edit(d);
  return d;
}
const ALL_BOARD = (d) => {
  const g = d.insights.games.filter((x) => x.sport === "nfl")[0], at = (id, start) => Object.assign({}, g, { id, start_utc: start, away: { abbr: id.split("_")[2] }, home: { abbr: id.split("_")[3] } });
  d.insights.games = d.insights.games.filter((x) => x.sport !== "nfl").concat(at("2026_19_RVL_HBR", "2027-01-09T21:30:00Z"), at("2026_19_SUM_CAP", "2027-01-10T18:00:00Z"));
};
const openAll = async (browser, base, opts, edit, board, time) => {
  const got = await openNfl(browser, base, opts, board || ALL_BOARD, (now) => { now.nfl = allLogs(edit); });
  await tkAt(got.p, time || "2027-01-08T18:00:00Z"); await nflGo(got.p); await got.p.waitForSelector('[data-ni="stat"]');
  return got;
};
const naRows = (p) => p.$$eval('[data-ni-part="list"] .tk-i-list', (x) => x.map((ol) => [].map.call(ol.children, (li) => [li.querySelector(".tk-i-no").textContent, li.querySelector("b").textContent, li.querySelector(".tk-i-num").textContent].concat([].map.call(li.querySelectorAll(".tk-i-counts b"), (b) => b.textContent)).join(" ").trim())));
const naWhy = (p, name) => p.$$eval('[data-ni-part="list"] .tk-i-list li', (x, n) => { const li = x.find((l) => l.querySelector("b").textContent === n); return !li ? "absent" : [].map.call(li.querySelectorAll(".tk-i-why"), (w) => w.textContent.replace(/\u00a0/g, " ")).join(); }, name);
async function nflAllChecks(browser, base) {
  const { p, problems, asked } = await openAll(browser, base);
  const on = () => p.$$eval('.ni [aria-pressed="true"]', (x) => x.filter((b) => b.offsetParent).map((b) => b.firstChild.textContent).join(", "));
  isOk("it opens on All props, Half or more", await on(), "All games, All props, Half or more");
  isOk("ten, and the rest behind Show more", (await naRows(p))[0].length + " " + (await p.innerText('[data-ni="more"]')), "10 Show 3 more");
  await niTap(p, "more");
  const half = await naRows(p), want = ["1 Dane Voss 40+ receiving yards 9/13 7/10 3/5", "2 Milo Keane 40+ receiving yards 11/16 7/10 4/5", "3 Cole Brandt 30+ pass attempts 11/17 8/10 4/5",
    "4 Theo Vance 15+ carries 11/17 6/10 3/5", "4 Ivo Lund 4+ receptions 11/17 6/10 3/5", "6 Rhys Calder 15+ carries 11/17 6/10 2/5",
    "7 Nico Farrow 4+ receptions 10/17 6/10 3/5", "7 Joel Marsh 40+ receiving yards 10/17 6/10 3/5",
    "9 Owen Pike 40+ receiving yards 9/17 6/10 3/5", "9 Eli Crane 40+ receiving yards 9/17 6/10 3/5", "9 Abe Holt 40+ receiving yards 9/17 6/10 3/5",
    "12 Sam Ortiz 40+ receiving yards 8/16 5/10 3/5", "13 Finn Doyle 40+ receiving yards 5/10 5/10 2/5"];
  want.forEach((w, i) => isOk("half " + (i + 1), half[0][i], w));
  isOk("nobody else is on it: 12/17 and 7/10 are not under 70%, and the rest have their reasons", half[0].length, want.length);
  isOk("Check first, by the same order and with no place", half[1].join("; "), ["Bo Trask 40+ receiving yards 11/17 6/10 3/5", "Ned Alder 40+ receiving yards 11/17 6/10 3/5", "Ian Wells 4+ receptions 11/17 6/10 3/5", "Vic Lowry 40+ receiving yards 10/16 6/10 3/5", "Hal Boone 30+ pass attempts 10/17 6/10 3/5", "Jed Cobb 40+ receiving yards 10/17 6/10 3/5", "Zed Marlow 40+ receiving yards 9/17 6/10 3/5"].join("; "));
  for (const [name, why] of [["Ned Alder", "Questionable"], ["Bo Trask", "Targets down: 7.0 in his last 5, 10.0 before"], ["Ian Wells", "Offense snaps down: 65% in his last 5, 80% before"], ["Vic Lowry", "Did not play in SUM’s latest game, Week 18. The files do not say why"],
    ["Hal Boone", "Another quarterback played more in the last game he played, Week 18. The files do not say why. Offense snaps down: 84% in his last 5, 100% before"], ["Jed Cobb", "Only 4 games for CAP"], ["Zed Marlow", "No offensive snaps in the last game he played, Week 18. The files do not say why"], ["Eli Crane", ""], ["Abe Holt", ""]]) isOk("why, " + name, await naWhy(p, name), why);
  const text = await niPart(p, "list");
  ok("more work is a note and moves nobody", /Owen Pike[^·]*[^+]*\+ receiving yards 9\/17 season 6\/10 L10 3\/5 L5 Targets 5\.9 a game, 8\.0 in his last 5 Targets up: 5\.0 before his last 5 /.test(text), text.slice(text.indexOf("Owen Pike"), text.indexOf("Owen Pike") + 220));
  ok("who was left out is counted", /29 players compared, each with 10 or more games.*Not listed: 3 with too few games or too little of the ball, 1 with a game that is not settled, 1 listed Out, 9 with no number/.test(text), await p.innerText("[data-ni-left]"));
  ok("the injury file's time is over it", /^Injury report file from Fri, Jan 8, 2:01 AM/.test(await niPart(p, "note")));
  ok("no word on Under until it is asked for", !(await p.$("[data-ni-under]")));

  await niTap(p, "level", "most");
  isOk("Most games: 70% itself is in, over 85% is not", (await naRows(p)).map((x) => x.join("; ")).join(" CHECK "), "1 Rex Munro 15+ carries 14/17 8/10 4/5; 2 Jon O'Rell-Díaz 4+ receptions 12/17 7/10 3/5; 3 Gus Hale 40+ receiving yards 7/10 7/10 3/5");
  await niTap(p, "level", "under");
  isOk("Under half: 6 of 17 before 3 of 10, a higher share of more games", (await naRows(p)).map((x) => x.join("; ")).join(" CHECK "), "1 Ty Beck 40+ receiving yards 6/17 3/10 2/5; 2 Lars Winn 40+ receiving yards 3/10 3/10 1/5");
  ok("and it says that this is not the Under", /does not mean the Under\..*still that many or more.*fewer than half/.test(await niPart(p, "list")));

  // --- to the player and back
  await p.click('.tk-i-list li:nth-child(1) [data-ni="open"]');
  isOk("a row opens him at its own statistic and number", await niAt(p), "Ty Beck Rec yards N+ 40");
  isOk("with the same counts", (await niRows(p)).split("; ")[0], "40+ 6/17 3/10 2/5");
  await p.evaluate(() => history.back()); await p.waitForTimeout(120);
  isOk("back is the same list and level", (await on()) + " " + (await naRows(p))[0].length, "All games, All props, Under half 2");
  await niTap(p, "stat", "wyd");
  isOk("one statistic holds everybody to one number, with no levels and no number on the row", (await on()) + " " + (await p.$$(".ni .tk-i-levels, .ni .tk-i-num")).length, "All games, Rec yards, 50+ 0");
  await niTap(p, "line", "40");
  ok("  where a drop in work or a missed Week 18 moves nobody, as before", /\d Bo Trask 11\/17/.test(await nlRanks(p)) && /\d Vic Lowry 10\/16/.test(await nlRanks(p)) && /CHECK Ned Alder/.test(await nlRanks(p)), (await nlRanks(p)).slice(0, 300));
  ok("  and nine games are enough", /Pat Ames/.test((await niTap(p, "more"), await nlRanks(p))));
  await niTap(p, "stat", "all");
  isOk("the level is kept", await on(), "All games, All props, Under half");
  ok("no NBA or ESPN file, no price or chance, and nothing threw", asked.every((x) => x === "nfl_player_logs") && !/odds of|edge|value|BET\b|probab/i.test(await p.innerText("#insightsRoot")) && !problems.length, asked.join() + problems[0] + (/.{20}(odds of|edge|value|BET\b|probab).{20}/i.exec(await p.innerText("#insightsRoot")) || ""));
  await p.context().close();

  ok("the wording Ryan chose, and no claim about what follows", /These thresholds were selected using past results, which can overstate future consistency\. NFL performance has not been independently validated\./.test(text) && !/usually follows/.test(NFL_SRC));

  // --- after a playoff game, Week 19, with Week 20 to come: it can raise or settle a warning and touch nothing else
  const EXTRA = { "Vic Lowry": [0, 1, null], "Cole Brandt": [0, 1, null], "Abe Holt": [0, 1, null], "Theo Vance": null };       // special teams only; Vance is not there at all
  const post = await openAll(browser, base, {}, (d) => {
    [["HBR", "RVL"], ["CAP", "SUM"]].forEach(([a, h]) => d.games.push({ id: "2026_19_" + a + "_" + h, w: 19, a, h, p: 1, as: [60, 1, 1], hs: [60, 1, 1] }));
    const copy = Object.values(d.players).filter((x) => x.n === "Vic Lowry")[0]; d.players["00-0000001"] = Object.assign(JSON.parse(JSON.stringify(copy)), { n: "Lou Quinn" });
    Object.values(d.players).forEach((x) => {
      const [snaps, st, row] = x.n in EXTRA ? EXTRA[x.n] || [] : [80, 0, x.p === "QB" ? nflPass(40, 60, 500) : nflCatch(20, 20, 200)];
      if (snaps != null) x.g.push([19, x.c, snaps, Math.round(0.6 * snaps), 0, st].concat(row || []));
    });
    Object.assign(d, { through: 19, read: "2027-01-15" }); d.files.injuries = "2027-01-15T07:01:17Z"; Object.values(d.teams).forEach((t) => { t.report = 20; });
  }, (d) => { ALL_BOARD(d); d.insights.games.filter((g) => g.sport === "nfl").forEach((g) => { g.id = g.id.replace("_19_", "_20_"); g.start_utc = g.start_utc.replace("2027-01-09", "2027-01-16").replace("2027-01-10", "2027-01-17"); }); }, "2027-01-15T18:00:00Z");
  if (await post.p.$('[data-ni="more"]')) await niTap(post.p, "more");
  const after = await naRows(post.p), said = (n) => naWhy(post.p, n);
  isOk("a missed Week 18, then special teams only in the playoffs: still Check first", await said("Vic Lowry"), "No offensive snaps in the last game he played, Week 19 (playoffs). The files do not say why");
  isOk("  a missed Week 18, then back on offense: ranked, with the season he had", (after[0].find((x) => /Lou Quinn/.test(x)) || "absent").replace(/^\d+ /, ""), "Lou Quinn 40+ receiving yards 10/16 6/10 3/5");
  isOk("  a missed playoff game", await said("Theo Vance"), "Did not play in HBR’s latest game, Week 19 (playoffs). The files do not say why");
  isOk("  a quarterback with no snaps: only what is known, and nothing about another", await said("Cole Brandt"), "No offensive snaps in the last game he played, Week 19 (playoffs). The files do not say why");
  isOk("  a regular last 5 is not touched by it", await said("Bo Trask"), "Targets down: 7.0 in his last 5, 10.0 before");
  isOk("  a Week 18 on special teams, then offense, is settled", (after[0].find((x) => /Zed Marlow/.test(x)) || "absent").replace(/^\d+ /, ""), "Zed Marlow 40+ receiving yards 9/17 6/10 3/5");
  const bare = (x) => x.replace(/^\d+ /, ""), everybody = half[0].concat(half[1]).map(bare).sort().join("; ");
  isOk("  200 yards or 500 in the playoffs change nobody's number or counts", after[0].concat(after[1]).map(bare).filter((x) => !/Lou Quinn/.test(x)).sort().join("; "), everybody);
  isOk("  nor the order of those still ranked", after[0].map(bare).filter((x) => want.some((w) => bare(w) === x)).join("; "), want.map(bare).filter((x) => !/Brandt|Vance|Holt/.test(x)).join("; "));
  ok("  and they are shown apart", /Playoffs, apart 1\/1/.test(await niPart(post.p, "list")) && !post.problems.length, post.problems[0]);
  await post.p.context().close();

  // --- a season too young, and a level with nobody
  const cut = (n) => (d) => { Object.values(d.players).forEach((x) => { x.g = x.g.slice(-n); }); };
  const young = await openAll(browser, base, {}, cut(9)), few = await openAll(browser, base, {}, (d) => { Object.keys(d.players).forEach((id) => { if (d.players[id].n !== "Gus Hale") delete d.players[id]; }); });
  isOk("before anybody has 10 games it opens on one statistic", await young.p.$$eval('.ni [aria-pressed="true"]', (x) => x.map((b) => b.textContent).join(", ")), "All games, Pass yards, 225+");
  await niTap(young.p, "stat", "all");
  ok("  and All props says nobody, and why", /Nobody with a game to come.*0 players compared.*too few games/.test(await niPart(young.p, "list")), await niPart(young.p, "list"));
  ok("nobody at this level is said, and nothing is loosened to fill it", /Nobody with a game to come has a number he reached in 50% to under 70%/.test(await niPart(few.p, "list")) && !(await few.p.$(".tk-i-list")), await niPart(few.p, "list"));
  await young.p.context().close(); await few.p.context().close();
}

// ONE GAME PICKED, on the same men as `nfl all`. The filter comes before the order, the places and the ten: Holt and
// Doyle are 11th and 13th of everybody, so off the ten, and 3rd and 4th of their own game.
async function nflGameChecks(browser, base) {
  const { p, problems, asked } = await openAll(browser, base), G = "2026_19_SUM_CAP", H = "2026_19_RVL_HBR";
  const on = () => p.$$eval('.ni [data-ni-browse] [aria-pressed="true"]', (x) => x.map((b) => b.firstChild.textContent).join(", ")), list = async () => (await naRows(p)).map((x) => x.join("; ")).join(" CHECK ");
  const again = (edit) => p.evaluate((e) => { const g = (id, at) => ({ id, sport: "nfl", start_utc: at, away: { abbr: id.split("_")[2] }, home: { abbr: id.split("_")[3] } }); SP.nflIdeas.render({ insights: { games: e.games.map((x) => g(x[0], x[1])), games_failed: e.failed ? ["nfl"] : [] } }, document.querySelector("#insightsRoot")); }, edit);
  isOk("the games come first, on All games, with their kickoffs", (await niPart(p, "games")) + " | " + (await on()), "All games RVL at HBR Tomorrow 4:30 SUM at CAP Sun 1:00 | All games, All props, Half or more");
  ok("  over the statistics, and nowhere else on the page", await p.evaluate(() => { const y = (s) => document.querySelector(s).getBoundingClientRect().top; return y('[data-ni="game"]') < y('[data-ni="stat"]'); }) && !/Games to come/.test(await niPart(p, "list")));
  const ten = (await list()).split(" CHECK ")[0];
  ok("Holt and Doyle are off the ten of everybody", !/Holt|Doyle/.test(ten) && ten.split("; ").length === 10, ten);
  await niTap(p, "more"); await niTap(p, "game", G);
  const game = "1 Ivo Lund 4+ receptions 11/17 6/10 3/5; 2 Joel Marsh 40+ receiving yards 10/17 6/10 3/5; 3 Abe Holt 40+ receiving yards 9/17 6/10 3/5; 4 Finn Doyle 40+ receiving yards 5/10 5/10 2/5 CHECK Ian Wells 4+ receptions 11/17 6/10 3/5; Vic Lowry 40+ receiving yards 10/16 6/10 3/5; Jed Cobb 40+ receiving yards 10/17 6/10 3/5";
  isOk("IN THEIR OWN GAME THEY ARE, with places of its own and its own Check first", await list(), game);
  ok("  the counts are that game's", /11 players in this game compared, each with 10 or more games and a regular share of the ball\. Not listed: 1 with a game that is not settled, 1 listed Out, 4 with no number of ours at this level\./.test(await niPart(p, "list")), await p.innerText("[data-ni-left]"));
  ok("  and the game and its kickoff are over the list", /SUM at CAP · Sun, Jan 10, 1:00 PM/.test(await p.innerText('[data-ni-part="list"] h3')));
  isOk("everybody in it can be opened, listed above or not", (await p.innerText(".ni-all summary")) + ": " + (await p.$$eval(".ni-all b", (x) => x.map((b) => b.textContent).sort().join(", "))), "All 13 players in SUM at CAP: Abe Holt, Art Quill, Del Yates, Finn Doyle, Ian Wells, Ivo Lund, Jed Cobb, Joel Marsh, Jon O'Rell-Díaz, Lars Winn, Max Stroud, Rex Munro, Vic Lowry");
  await p.click(".ni-all summary"); await p.click('.ni-all li:has-text("Art Quill") button'); await p.evaluate(() => history.back()); await p.waitForTimeout(120);
  ok("  and it is still open on the way back from one of them", await p.isVisible('.ni-all li:has-text("Art Quill")'));

  // Each statistic, against everybody's list with the other game's men taken out by hand.
  const mine = await p.$$eval(".ni-all b", (x) => x.map((b) => b.textContent)), names = async () => { if (await p.$('[data-ni="more"]')) await niTap(p, "more"); return p.$$eval('[data-ni-part="list"] .tk-i-list', (x) => x.map((ol) => [].map.call(ol.children, (li) => [li.querySelector("b").textContent, li.querySelector(".tk-i-counts").textContent, li.querySelector(".tk-i-no").textContent])).flat()); };
  for (const [stat, line] of [["all"], ["pyd", 175], ["att", 25], ["cmp", 15], ["rec", 4], ["wyd", 40], ["ryd", 25], ["car", 15]]) {
    await niTap(p, "game", ""); await niTap(p, "stat", stat); if (line) await niTap(p, "line", line);
    const all = await names(), want = all.filter((x) => mine.includes(x[0]));
    await niTap(p, "game", G); const got = await names(), bare = (x) => x.map((r) => r.slice(0, 2).join(" ")).join("; "), places = got.map((x) => +x[2]).filter(Boolean);
    ok("  " + stat + ": the same men, counts and order as in everybody's list, placed from 1", bare(got) === bare(want) && (!places.length || places[0] === 1) && (got.length > 0 || /Nobody in this game can be listed/.test(await niPart(p, "list"))) && all.length > got.length, all.length + " to " + got.length + ": " + bare(got).slice(0, 160));
  }

  await niTap(p, "game", H); await niTap(p, "stat", "att"); await niTap(p, "line", "30");
  isOk("  attempts in the game that has the passers", await nlRanks(p), "1 Cole Brandt 11/17 8/10 4/5; 2 Hal Boone 10/17 6/10 3/5");
  await niTap(p, "game", G);

  // --- what is kept
  await niTap(p, "stat", "wyd"); await niTap(p, "line", "60"); await niTap(p, "stat", "all"); await niTap(p, "level", "most");
  isOk("kept through a statistic, a number and a level", (await on()) + " | " + (await list()), "SUM at CAP Sun 1:00, All props, Most games | 1 Rex Munro 15+ carries 14/17 8/10 4/5; 2 Jon O'Rell-Díaz 4+ receptions 12/17 7/10 3/5");
  await p.click('.tk-i-list li:nth-child(2) [data-ni="open"]'); await niType(p, "5"); await niTap(p, "back"); await p.waitForTimeout(120);
  isOk("  a player's page and back", await on(), "SUM at CAP Sun 1:00, All props, Most games");
  await goRoute(p, "#/picks"); await p.click('.duo a:has-text("Ideas")'); await p.waitForSelector('[data-ni="game"]');
  isOk("  and Winners and back", await on(), "SUM at CAP Sun 1:00, All props, Most games");
  await p.fill('[data-ni-in="query"]', "o");
  const hits = await p.$$eval('[data-ni-part="list"] .tk-i-found b', (x) => x.map((b) => b.textContent)), away = hits.findIndex((n) => !mine.includes(n));
  ok("search looks at everybody, this game's own first, and says so", away > 0 && hits.slice(away).every((n) => !mine.includes(n)) && /Search looks at every game\. Clear it to go back to SUM at CAP\./.test(await niPart(p, "list")) && !(await niPart(p, "games")), hits.join(", "));
  await p.fill('[data-ni-in="query"]', "keane");
  ok("  a man of another game is found, where he was once “nobody”", /Milo Keane.*RVL at HBR/.test(await niPart(p, "list")));
  await p.fill('[data-ni-in="query"]', "");
  isOk("  cleared, the game is back", await on(), "SUM at CAP Sun 1:00, All props, Most games");

  // --- games that go
  await niTap(p, "level", "half"); await niTap(p, "game", H); await niTap(p, "game", G);
  isOk("from one game to the other and back, it is the same list", await list(), game);
  await again({ games: [[H, "2027-01-09T21:30:00Z"], [G, "2027-01-11T01:15:00Z"]] });
  ok("a game moved is still picked, at its new time", (await on()).startsWith("SUM at CAP") && /SUM at CAP Sun 8:15/.test(await niPart(p, "games")) && /Jan 10, 8:15 PM/.test(await niPart(p, "list")), await niPart(p, "games"));
  await again({ games: [[H, "2027-01-09T21:30:00Z"]] });
  ok("one that left the board: all games, said, and nobody of its clubs", (await on()).startsWith("All games") && /SUM at CAP is no longer on the board\. These are all the games to come\./.test(await niPart(p, "games")) && !/Lund|Holt/.test(await list()), await niPart(p, "games"));
  await niTap(p, "game", H); ok("  and the note goes when a game is picked", !(await p.$("[data-ni-gone]")));
  await again({ games: [], failed: true });
  ok("a board that failed says that, and not that the game is off", /RVL at HBR is not in this update\.$/.test(await niPart(p, "games")) && /did not load in this update/.test(await niPart(p, "list")), await niPart(p, "games"));
  // A club with two games on the board: a listing is for one of them, and so is his page.
  const two = "2026_20_HBR_SUM"; await again({ games: [[H, "2027-01-09T21:30:00Z"], [G, "2027-01-10T18:00:00Z"], [two, "2027-01-15T01:15:00Z"]] });
  await niTap(p, "game", two); await names();
  ok("the later of a club's two games: this week's Questionable and Out are not next week's", /No Week 20 injury report yet/.test(await niPart(p, "list")) && !/listed Out/.test(await p.innerText("[data-ni-left]")) && /^\d+ Ned Alder/m.test((await naRows(p))[0].join("\n")) && /^\d+ Art Quill/m.test((await naRows(p))[0].join("\n")), (await naRows(p))[0].join("; "));
  await p.click('.tk-i-list li:has-text("Ned Alder") [data-ni="open"]');
  ok("  and his page is for that game", /HBR at SUM/.test(await niPart(p, "head")) && !/Questionable/.test(await niPart(p, "head")), await niPart(p, "head"));
  await niTap(p, "back"); await p.waitForTimeout(120);
  await niTap(p, "game", H); await p.click('.tk-i-list li:has-text("Ned Alder") [data-ni="open"]');
  ok("  from the first game's list, for the first", /RVL at HBR/.test(await niPart(p, "head")) && /Listed Questionable for Week 19/.test(await niPart(p, "head")), await niPart(p, "head"));
  // Kickoff while he is on the player, then with the list open and a chip that is already old.
  await tkAt(p, "2027-01-09T21:31:00Z"); await niTap(p, "back"); await p.waitForTimeout(120);
  ok("kickoff while he was reading a player: all games, and why", (await on()).startsWith("All games") && /RVL at HBR has started\. These are all the games to come\./.test(await niPart(p, "games")) && !(await p.$('[data-ni="game"][data-arg="' + H + '"]')), await niPart(p, "games"));
  await p.clock.setFixedTime(new Date("2027-01-10T18:00:30Z")); await niTap(p, "game", G);
  ok("a chip tapped in the seconds after its kickoff picks nothing", (await on()).startsWith("All games") && /SUM at CAP has started/.test(await niPart(p, "games")), await niPart(p, "games"));
  // A full week of games: the one picked is on the screen when the row is drawn again.
  await p.setViewportSize({ width: 390, height: 844 });
  await again({ games: "ABCDEFGHIJKLMN".split("").map((c, i) => ["2026_20_" + c + "Y_" + c + "Z", "2027-01-17T" + (10 + Math.floor(i / 2)) + ":00:00Z"]).concat([[two, "2027-01-17T23:00:00Z"], ["2026_20_RVL_CAP", "2027-01-18T01:15:00Z"]]) });
  const seen = () => p.$eval('[data-ni="game"][aria-pressed="true"]', (b) => { const r = b.getBoundingClientRect(); return b.textContent + " " + (r.left >= 0 && r.right <= innerWidth); });
  isOk("sixteen games: it opens at the left", await seen(), "All games true");
  await niTap(p, "game", two); await p.fill('[data-ni-in="query"]', "x"); await p.fill('[data-ni-in="query"]', "");
  isOk("  and with the fifteenth picked, a row drawn again shows it", await seen(), "HBR at SUM Jan 17 6:00 true");
  ok("one file asked for, no price or chance, and nothing threw", asked.every((x) => x === "nfl_player_logs") && !/odds of|edge|value|BET\b|probab/i.test(await p.innerText("#insightsRoot")) && !problems.length, asked.join() + " " + problems[0]);
  await p.context().close();
}

// AN OPEN PLAYER STAYS WITH HIS GAME (review of PR 123, 2026-12-31). HBR has two on the board: Week 19, for which
// Ned Alder is Out here, and Week 20. The page is left open while each one goes.
async function nflIdentityChecks(browser, base) {
  const A = ["2026_19_RVL_HBR", "2027-01-09T21:30:00Z"], B = ["2026_20_HBR_SUM", "2027-01-15T01:15:00Z"], C = ["2026_19_SUM_CAP", "2027-01-10T18:00:00Z"];
  const { p, problems, asked } = await openAll(browser, base, {}, (d) => { Object.values(d.players).filter((x) => x.n === "Ned Alder")[0].s = "Out"; });
  const put = (games, failed) => p.evaluate((e) => { SP.nflIdeas.render({ insights: { games: e.games.map((x) => ({ id: x[0], sport: "nfl", start_utc: x[1], away: { abbr: x[0].split("_")[2] }, home: { abbr: x[0].split("_")[3] } })), games_failed: e.failed ? ["nfl"] : [] } }, document.querySelector("#insightsRoot")); }, { games, failed });
  const head = () => niPart(p, "head"), on = () => p.innerText('[data-ni="game"][aria-pressed="true"]');
  const see = async (game) => { if (await p.isVisible("[data-ni-one]")) { await niTap(p, "back"); await p.waitForTimeout(120); } await niTap(p, "game", game); if (!(await p.$(".ni-all[open]"))) await p.click(".ni-all summary"); await p.click('.ni-all li:has-text("Ned Alder") button'); };
  const counts = "40+ 11/17 6/10 3/5", NONE = /Questionable|Listed|Not listed|injury report|Injury report|\bOut\b/;
  await put([A, B, C]);

  // 1. Opened for the earlier game, which kicks off.
  await see(A[0]); await niTap(p, "market", "wyd"); await niType(p, "40");
  ok("1. open for the earlier game: that game, and its Out", /RVL at HBR/.test(await head()) && /Listed Out for Week 19/.test(await head()), await head());
  await p.clock.setFixedTime(new Date("2027-01-09T21:30:20Z")); await niTap(p, "step", "1"); await niTap(p, "step", "-1");
  ok("A LATE TAP AFTER KICKOFF, PAGE OPEN: it says that game has started and takes on no other", /RVL at HBR has started\. This page was opened for that game, so no injury status is shown\./.test(await head()) && !/Week 20/.test(await head()) && !NONE.test((await head()).replace("no injury status", "")), await head());
  ok("   his counts and his games are still there, at the number he typed", (await niRows(p)).startsWith(counts) && (await niLog(p, 18)) !== "absent" && (await p.inputValue('[data-ni-in="line"]')) === "40", await niRows(p));
  isOk("   the other game is offered, by name", await p.$$eval('[data-ni="other"]', (x) => x.map((b) => b.textContent).join()), "Open him for HBR at SUM · Thu, Jan 14, 8:15 PM");
  const tight = [];
  for (const width of [320, 390, 430]) { await p.setViewportSize({ width, height: 844 }); tight.push(...await p.evaluate((w) => (document.documentElement.scrollWidth > innerWidth ? [w + " runs off"] : []).concat([].filter.call(document.querySelectorAll('[data-ni-one] [data-ni="other"], [data-ni-one] [data-ni="back"]'), (b) => b.getBoundingClientRect().height < 44 || b.scrollWidth > b.clientWidth + 1).map((b) => w + " " + b.textContent)), width)); }
  ok("   and it fits at 320, 390 and 430 px", !tight.length, tight.join());
  await niTap(p, "back"); await p.waitForTimeout(120);
  ok("   back is all games, and says why", (await on()) === "All games" && /RVL at HBR has started\. These are all the games to come\./.test(await niPart(p, "games")), await niPart(p, "games"));
  await p.evaluate(() => history.forward()); await p.waitForTimeout(120);
  ok("   forward is the same page, still for the game that started", /RVL at HBR has started/.test(await head()), await head());
  await niTap(p, "other", B[0]);
  ok("   and the other game comes only by a tap, with its own week", /HBR at SUM · Thu, Jan 14/.test(await head()) && /No Week 20 injury report/.test(await head()) && !/has started/.test(await head()) && (await niRows(p)).startsWith(counts), await head());
  await niTap(p, "back"); await p.waitForTimeout(120); isOk("   from which back is the list", await niAt(p), "list");

  // 2. Opened for the later game, which leaves the board while the earlier one is still to come.
  await p.clock.setFixedTime(new Date("2027-01-08T18:00:00Z")); await put([A, B, C]); await see(B[0]);
  ok("2. open for the later game: that game, with no report yet", /HBR at SUM/.test(await head()) && /No Week 20 injury report/.test(await head()), await head());
  await put([A, C]);
  ok("THE LATER GAME GONE, PAGE OPEN: said, and the earlier game's Out is not his here", /HBR at SUM is no longer on the board\./.test(await head()) && !NONE.test((await head()).replace("no injury status", "")) && !/Week 19/.test(await head()), await head());
  ok("   his counts are still there, and the earlier game only by a tap", (await niRows(p)).startsWith(counts) && (await p.innerText('[data-ni="other"]')) === "Open him for RVL at HBR · Sat, Jan 9, 4:30 PM");
  await put([A, B, C]); ok("   back on the board, it is his game again", /HBR at SUM · Thu/.test(await head()) && /No Week 20 injury report/.test(await head()) && !(await p.$("[data-ni-lost]")), await head());
  await put([], true); ok("   a board that failed says only that, with no game to offer", /HBR at SUM is not in this update\./.test(await head()) && !(await p.$('[data-ni="other"]')), await head());
  await put([A, [B[0], "2027-01-16T18:00:00Z"], C]); ok("   moved, it is the same game at its new time", /HBR at SUM · Sat, Jan 16, 1:00 PM/.test(await head()) && !(await p.$("[data-ni-lost]")), await head());
  await put([A, C]); await p.clock.setFixedTime(new Date("2027-01-16T18:01:00Z")); await put([A, C]);
  ok("   off the board, its old time going by is not a kickoff", /HBR at SUM is no longer on the board/.test(await head()), await head());
  await niTap(p, "back"); await p.waitForTimeout(120); ok("   back is all games", (await niPart(p, "games")) === "HBR at SUM is no longer on the board.", await niPart(p, "games"));

  // 3. A row, and then the button for the other game, each tapped in the seconds after its own kickoff.
  await p.clock.setFixedTime(new Date("2027-01-08T18:00:00Z")); await put([A, B, C]); await niTap(p, "game", A[0]); if (!(await p.$(".ni-all[open]"))) await p.click(".ni-all summary");
  await p.clock.setFixedTime(new Date("2027-01-09T21:30:20Z")); await p.click('.ni-all li:has-text("Ned Alder") button');
  ok("3. a row tapped just after kickoff opens for the game it named", /RVL at HBR has started/.test(await head()) && !/Week 20/.test(await head()), await head());
  await p.clock.setFixedTime(new Date("2027-01-15T01:15:20Z")); await niTap(p, "other", B[0]);
  ok("   and so does the other game's button", /HBR at SUM has started/.test(await head()) && !(await p.$('[data-ni="other"]')), await head());
  await niTap(p, "back"); await p.waitForTimeout(120);
  ok("nothing else was asked for, and nothing threw", asked.every((x) => x === "nfl_player_logs") && !problems.length, asked.join() + " " + problems[0]);
  await p.context().close();
}

async function nflLayoutChecks(browser, base) {
  for (const width of [320, 375, 390, 430]) {
    const { p, problems } = await openAll(browser, base, { viewport: { width, height: 844 } });
    for (const level of ["half", "most", "under", "one game"]) {
      if (level === "one game") { await niTap(p, "level", "half"); await niTap(p, "game", "2026_19_SUM_CAP"); await p.click(".ni-all summary"); }
      else await niTap(p, "level", level);
      const over = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth), out = await p.$$eval(".ni .tk-i-levels button, .ni .tk-i-main > span", (x) => x.filter((b) => b.scrollWidth > b.clientWidth + 1 || b.getBoundingClientRect().right > innerWidth).map((b) => b.textContent).join()), low = await p.$$eval(".ni button", (x) => x.filter((b) => b.offsetParent && b.getBoundingClientRect().height < 44).length);
      ok(width + "px: All props, " + level + ": nothing is cut off and everything tapped is big enough", over <= 0 && !out && !low && !problems.length, over + " " + out + " " + low);
    }
    await p.context().close();
  }
  for (const width of [320, 375, 390, 430]) {
    const { p, problems } = await openNfl(browser, base, { viewport: { width, height: 844 } });
    const wide = () => p.evaluate(() => document.documentElement.scrollWidth - innerWidth), small = () => p.$$eval(".ni button, .ni input, .ni-league a, .ni summary", (x) => x.filter((b) => b.offsetParent && b.getBoundingClientRect().height < (b.closest(".tk-seg") ? 40 : 44)).map((b) => b.textContent || b.getAttribute("aria-label")).join());
    await nflGo(p);
    const a = await wide(), b = await small();
    await niOpen(p, "o'rell"); await niTap(p, "form", "over"); await niType(p, "399.5");
    ok(width + "px: nothing runs off either page and everything tapped is big enough", a <= 0 && (await wide()) <= 0 && !b && !(await small()), a + " " + b + " " + (await wide()) + " " + (await small()));
    const cut = await p.$$eval(".ni table", (x) => x.filter((t) => t.getBoundingClientRect().right > innerWidth - 8).length);
    ok(width + "px: the tables fit, and the fields are 16px or the phone zooms", !cut && (await p.$$eval(".ni input", (x) => x.every((i) => parseFloat(getComputedStyle(i).fontSize) >= 16))) && !problems.length, problems[0]);
    await p.context().close();
  }
}

const GROUPS = [
  ["insights-scope-leak-check", scopeLeakCheck],
  ["re-entry", reEntryChecks],
  ["player-detail", playerDetailChecks],
  ["detail-history", detailHistoryChecks],
  ["ai-note", aiNoteChecks],
  ["game-only-league", gameOnlyLeagueChecks],
  ["router", routerChecks],
  ["picks", picksChecks],
  ["parlay", parlayChecks],
  ["parlay offer", parlayOfferChecks],
  ["track record", recordPageChecks],
  ["track record by day", recordDayChecks],
  ["offers", offerChecks],
  ["offer slip", offerSlipChecks],
  ["offer journal", offerJournalChecks],
  ["offer kept", offerKeptChecks],
  ["offer record", offerRecordChecks],
  ["offer limits", offerLimitChecks],
  ["offer count", offerCountChecks],
  ["evidence", evidenceChecks],
  ["hot context", hotContextChecks],
  ["player logs", playerLogChecks],
  ["ticket rules", ticketRuleChecks],
  ["ticket", ticketPageChecks],
  ["ticket failures", ticketFailChecks],
  ["ticket review", ticketReviewChecks],
  ["ticket odds", ticketOddsChecks],
  ["ideas", ideasPageChecks],
  ["ideas confirm", ideasConfirmChecks],
  ["ideas injuries", ideasInjuryChecks],
  ["ideas failures", ideasFailChecks],
  ["ideas review", ideasReviewChecks],
  ["ideas games", ideasGameChecks],
  ["ideas list", ideasListChecks],
  ["ideas section", ideasSectionChecks],
  ["ideas history", ideasHistoryChecks],
  ["ticket late", ticketLateChecks],
  ["bets log", betLogChecks],
  ["bets twice", betTwiceChecks],
  ["bets tipoff", betTipoffChecks],
  ["bets settle", betSettleChecks],
  ["bets restore", betRestoreChecks],
  ["bets review", betReviewChecks],
  ["bets draft", betDraftChecks],
  ["bets boost", betBoostChecks],
  ["bets layout", betLayoutChecks],
  ["nfl off", nflOffChecks],
  ["nfl player", nflPlayerChecks],
  ["nfl edges", nflEdgeChecks],
  ["nfl review", nflReviewChecks],
  ["nfl ways", nflNavChecks],
  ["nfl ranks", nflRankChecks],
  ["nfl all", nflAllChecks],
  ["nfl games", nflGameChecks],
  ["nfl game kept", nflIdentityChecks],
  ["nfl layout", nflLayoutChecks],
  ["boards failed", boardsFailedChecks],
  ["games failed", gamesFailedChecks],
  ["nfl starters", nflStarterChecks],
  ["freshness", freshnessChecks],
  ["safe-area", safeAreaChecks],
  ["standalone", standaloneChecks],
];

// ------------------------------------------------------------------- fixtures
// The leak check needs a page with both stylesheets and the markup app.js emits
// for the player detail. Answered at an address beside the app so relative hrefs resolve.
// It was a file in web/ until 2026-12-24, which two runs side by side wrote and deleted
// under each other.
const LEAK_PAGE = `<!doctype html><meta charset="utf-8">
<link rel="stylesheet" href="app.css">
<link rel="stylesheet" href="insights/insights.css">
<body>
  <div class="vs-starter-section">
    <div class="breakdown-label">Vs next starter</div>
    <div class="vs-starter-line">2-7 &middot; 1 HR</div>
    <div class="vs-starter-caveat">Small sample</div>
  </div>
</body>`;

(async () => {
  if (!fs.existsSync(path.join(WEB, "data.json"))) {
    console.error(path.join(WEB, "data.json") + " missing" +
      (IS_SOURCE_TREE ? " -- run: python3 -m tools.verify.make_fixture" : ""));
    process.exit(2);
  }
  const { server, base } = await serve(WEB);
  const browser = await chromium.launch();
  try {
    // VERIFY_GROUPS="nfl starters,bets" runs those groups alone while working on
    // one; the full suite is still the check, and says so when it was not run.
    const only = (process.env.VERIFY_GROUPS || "").split(",").map((g) => g.trim()).filter(Boolean);
    if (only.length) console.log("PARTIAL RUN: " + only.join(", "));
    for (const [name, run] of GROUPS.filter((g) => !only.length || only.includes(g[0]))) {
      heading(name);
      try {
        await run(browser, base);
      } catch (e) {
        // A crash is NOT the same as a failed assertion and is not reported as
        // one: a FAIL is one known answer being wrong, a CRASH is an unknown
        // number of this group's remaining assertions never having run. It
        // still counts toward `fail`, so the exit code is unchanged.
        crashed.push(name);
        fail++;
        const why = (e && e.message ? String(e.message) : String(e)).split("\n")[0];
        // The first real stack frame, not stack[1]: a Playwright error folds its
        // whole call log into .stack ahead of the frames, so the naive second
        // line is "Call log:" rather than the line that actually threw -- which
        // is the one thing worth printing here.
        const frame = ((e && e.stack ? e.stack : "").split("\n")
          .find((l) => /^\s*at /.test(l)) || "").trim();
        failures.push(name + " / GROUP CRASHED: " + why);
        console.log("  CRASH " + name + " -- " + why);
        if (frame) console.log("         " + frame);
        console.log("         remaining checks in this group did not run");
      } finally {
        // Groups close their own pages on the way out; one that threw did not.
        // newPage() gives each page its own context, so a leaked page would
        // otherwise stay live -- with its timers, its routes and its console
        // listeners -- inside every group that follows.
        for (const ctx of browser.contexts()) {
          await ctx.close().catch(() => {});
        }
      }
    }
  } finally {
    await browser.close();
    server.close();
  }

  console.log("\n" + pass + " passed, " + fail + " failed" +
              (crashed.length ? ", " + crashed.length + " group(s) crashed" : ""));
  if (crashed.length) {
    console.log("crashed: " + crashed.join(", ") +
                " -- those groups are PARTIALLY REPORTED; counts above exclude " +
                "whatever they never reached");
  }
  if (fail) {
    console.log("\nfailures:");
    failures.forEach((f) => console.log("  " + f));
  }
  process.exit(fail ? 1 : 0);
})();
