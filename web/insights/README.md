# Insights section

The part of Sports Pulse that shows today's games, teams, players, picks and records.
The scores, published chances, single-game decisions and records come from the Python
pipeline. The offer calculator, its journal, the ticket arithmetic and the answer to a boost
run in the reader's browser (`offer-math.js`, `offer-journal.js`, `offers.js`, `parlay.js`,
`bets.js`, `picks.js`), and so does the reader's own ticket (`ticket.js`, `ticket-journal.js`, `build.js`, `ideas.js`). **The production
pipeline makes no generative AI calls**: the AI summaries this section was first built
around (July 2026, MLB only) are switched off in `config.yaml`, and the code that generated
them was removed on 2026-08-04. The cards still have a slot for one (`Cards.aiSummary`),
which nothing fills.

## Structure

The standalone pages this directory used to hold (`index.html`, `games.html`,
`teams.html`, `players.html`, `components.html`) are gone. The site is now a
single-document navigation shell at `web/index.html`, and the Insights views are
routes inside it:

| Route | View | Source |
| --- | --- | --- |
| `#/picks` | Winners, where the app opens (`picks.js`) | `data.json` → `insights.picks`, every league |
| `#/parlay` | Parlay, with the boost calculator inside it (`parlay.js`, `offers.js`). `#/bets` and `#/offer` open it too, from inside the app: a cold launch lands on Picks whatever its address (`shell.js`) | `insights.picks`; the calculator reads `insights.bets.legs` |
| `#/ideas` | Ideas, beside Winners and Parlay (`ideas.js`). One page with `#/build`: going between them reads and redraws nothing | `insights.games` and `insights.picks` for today's NBA games, `nba_player_logs.json` for the counts, and ESPN's public injury list |
| `#/ideas/nfl` | The NFL half of Ideas (`nfl-ideas.js`). While `ON` there is false the address does not exist | `insights.games` for the next NFL games and `nfl_player_logs.json`. Nothing of the NBA's and nothing from ESPN |
| `#/build` | Build your own, the other half of Parlay: the ticket and the bets logged from it (`build.js`, `ticket.js`, `ticket-journal.js`) | The same games; ESPN's injury list only with a player on the ticket; everything else is typed by the reader |
| `#/record` | Track record (`bets.js`) | `insights.bets`, `roi.json` |
| `#/games` | Today's Games | `data.json` → `insights.games` |
| `#/players` | Players | `data.json` → `insights.players`, scoped to one league |
| `#/teams` | Teams | `data.json` → `insights.teams`, scoped to one league |
| `#/components` | Card gallery | `mock-insights.json` |

`#/components` is deliberately absent from the tab bar and reachable by direct
URL only — the same arrangement `components.html` always had. It is the one route
exempt from the shell's cold-launch normalisation, because direct URL is its only
access path.

What is here:

- `picks.js` — the Winners list, the only place a bet is recommended. Every other page
  asks it (`SP.picks.tag`, `.standing`, `.boost`) and repeats its words.
- `parlay.js` — the suggested parlay, the ticket editor, and the box that says whether a
  boosted ticket is a verified bet. Its chances are the Winners list's.
- `offers.js`, `offer-math.js`, `offer-journal.js` — the boost calculator, its arithmetic,
  and the journal that never leaves the browser.
- `ticket.js`, `build.js`, `ticket.css` — the reader's own NBA ticket: the draft, its arithmetic and
  the bar over the tabs, then the page. Kept in the browser, apart from the journal, and it never
  recommends anything.
- `ticket-journal.js` — the bets he logs from that ticket: one tap to log and to settle, what came back, what is
  open, backup and restore. In the browser only, one key for each step.
- `ideas.js` — the Ideas section, drawn inside `build.js`'s page: players in tonight's games by how often they cleared a number this
  season, any number typed instead, and ESPN's injury list read by the phone. Counts with `player-logs.js`.
- `nfl-ideas.js`, `nfl-ideas.css` — the NFL half: All props (each player's own number, at three levels), who cleared one number most often, either for one picked game, search a player or a club, seven statistics, any number, workload, injuries and his
  games. Its own page, counts and data file, sharing only the look (`.tk-`). Adds nothing to a ticket and stores nothing.
- `bets.js` — the Track record page, and the odds rules and reference ticket search the
  others share.
- `evidence.js` — draws the label that says what kind of number a figure is.
- `insights.js` — the six card builders plus the section's render entry point.
  Exposes `SP.Cards` for reuse and `SP.views.insights` (`mount(view)` /
  `unmount()`) for the router to drive.
- `insights.css` — section-only styles, scoped to `body.insights-scope` so they
  cannot reach the Who's Hot section now that both stylesheets share a document.
  See the header comment in that file for why the scope sits on `<body>`.
- `mock-insights.json` — the fixture behind the `#/components` gallery only. Teams
  moved to live data (`insights.teams`) on 2026-08-01.

## League scoping

**Selecting a league means the same thing on every tab: nothing from another one
is on screen.**

All three live views render a flat array spanning whatever sports the pipeline
built that run, each row carrying its own `sport`, and none of them filtered on
it. `insights.players` is ranked by pulse and nothing else, so with mlb and epl
both live it interleaved a Premier League goalkeeper into a column of MLB
hitters; Games and Teams meanwhile kept showing the MLB slate no matter which
league you picked. All three now filter, and all three render the shared sport
picker (`../sport-state.js`) above their list. That picker and its selection are
the same ones Who's Hot's header carries: pick a league on either tab and the
other agrees when you get there.

An **untagged** row is kept rather than dropped. The tag is what makes scoping
possible, and a payload without it is single-league by construction — the
committed mock behind the dev views is exactly that, and its games and teams
carry no `sport` at all.

Every league in the picker can fill Games: `active_game_sports` is
`[nfl, cfb, nba]` (2026-12-26). The NBA has no team profiles, so its Teams tab is
always empty; MLB and the EPL are stood down. This paragraph
used to say scoping could only ever EMPTY those tabs, because
`_active_game_sports` then resolved to `[mlb]`. That stopped being true as each
league went live.

An empty Games or Teams tab is still possible, and still gets a named empty
state rather than another league's slate: an EPL international break wider
than the 14-day lookahead (observed 2026-09-24, PR #61), a genuine offseason,
or a league whose builder failed this run. Hiding tabs per
league remains an option if that emptiness ever proves annoying. That would be a
change to the shell's tab bar, not to these views.

The route notes in `../shell.js` name no league for the same reason — "Today's
MLB slate" above an empty Premier League Games tab is the same bug one line
higher up the page.

## Testing

```
python3 -m tools.verify.make_fixture
node tools/verify/run.js
```

The suite covers the section's re-entry contract (cache keyed by source file,
accordion collapsing on return, delegated handlers surviving repeated mounts) and
the `insights-scope-leak-check` regression guard. See `tools/verify/README.md`.

## Phase roadmap (July 2026, finished)

1. ~~Scaffolding & placeholder pages~~ — done.
2. ~~Data layer — players and games render from the live pipeline output~~ — done.
3. ~~AI summaries~~ — built, switched off, and removed on 2026-08-04.
4. ~~Navigation from the main site + deploy wiring + go live~~ — done; the tab
   bar replaced the hub, which was retired rather than routed.
