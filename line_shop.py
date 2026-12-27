"""Line shopping: every book's moneyline for the games on the board, the best
price the reader can get for each side, and whether that price beats the
sharp market's own chance.

    python3 line_shop.py --capture --settle    # the daily workflow, after regenerate
    python3 line_shop.py --report              # read-only

WHY THIS EXISTS (2026-12-03). The owner's goal is a positive ROI. Every
measurement in this repo says the Signal Score carries nothing the closing
price does not (NFL, 1,245 picks at the close: +0.01pp [-2.5, +2.4]; live NBA
-6.4pp, CFB -1.3pp, NFL -5.6pp against the no-vig price on the same picks), and
fading it breaks even (+1.2% [-3.0, +5.0] on 1,856 NFL games). So the model is
not the way to a positive return. Two things are, and neither needs a model:

  1. THE BEST PRICE. ESPN shows DraftKings only. Books disagree by more than
     their margin: on 2026-12-03, CLE @ CHI paid CHI +150 at DraftKings and
     FanDuel, +158 at the exchanges; UTAH @ POR paid UTAH +331 at DraftKings
     and +360 on Betfair. Taking the best price on a bet you were going to make
     anyway is free return.
  2. A PRICE THAT BEATS THE SHARP MARKET. Pinnacle takes large limits and is
     the usual reference for a fair price in the betting literature: its
     two-sided price with the vig removed is the chance used here. When a
     book the reader can use pays more than that chance is worth, the bet has
     positive expected value by that reference. THIS IS NOT YET MEASURED HERE:
     the edges are logged (write-once, first capture of the day) and settled,
     and `--report` prints cash rate against the stated chance and return
     against zero, with intervals. Until that record says so, an "edge" on the
     page is the arithmetic of two prices, and the page says that.

THE FEED is The Odds API (free plan, 500 credits a month, the owner's key in
the ODDS_API_KEY secret, sent as the `x-api-key` header). Costs, from its v4
docs, 2026-12-03: `/sports` and `/events` are FREE; `/odds` costs one credit
per region per market, and naming up to 10 bookmakers counts as ONE region.
So one call per sport -- h2h, Pinnacle plus up to nine books -- costs 1 credit.
History is paid-only, which is why this file is the only record there will be.

THE BUDGET, three guards, each enough on its own (the owner, 2026-12-03:
"don't go wasting all 500 credits"):
  * at most ONE paid call per sport per Eastern day (write-once, below), and
    none for a sport with no game still to start on the board: about 3 a day
    in the busiest week, ~93 a month;
  * before any paid call, a FREE `/sports` call reads the API's own
    `x-requests-remaining`; nothing is bought at or below
    `line_shop.reserve_credits`, so the key keeps a balance for the owner's
    own use however often this runs;
  * no key, no call: an unset ODDS_API_KEY logs and exits 0.
Every run logs `line shop: N credits used this run, M left`.

THE FILE, data/line_prices.jsonl, is APPEND-ONLY (invariant 6):
  run rows       one per (sport, Eastern capture date): the write-once key, the
                 call's cost and the credits left after it. A call that FAILED leaves
                 one too, with its cost, and is no key unless it was charged.
  snapshot rows  one per joined game: our game id and clubs, the feed's event,
                 and every book's two prices with their `last_update`, and the
                 market's own stamp where the feed gave one (added 2026-12-27). Raw
                 prices, never derived numbers, so any rule can be re-applied.
  result rows    one per snapshot once its game is decided, through the
                 graders' own adapters (boost_log.adapter_resolver).

THE JOIN. A feed event is our game when the Eastern date of its start equals
ours and BOTH clubs match: NBA and NFL by the full names below; CFB by school
name (the feed's "Miami Hurricanes" starts with our "Miami "). A clock window
is not used: on 2026-12-03 ESPN had WSH @ MIA at 7:30 PM ET and the feed 7:40.
Two candidates for one game join neither: no guess.

Nothing here reaches a Signal Score, a weight or the graded ledger
(invariant 1): it reads the built board and writes its own file.
"""

import argparse
import datetime
import json
import math
import os
import random
import sys

import parlay_boost
import slate_clock

ROOT = os.path.dirname(os.path.abspath(__file__))
LOG_PATH = os.path.join(ROOT, "data", "line_prices.jsonl")
DATA_PATH = os.path.join(ROOT, "output", "data.json")
API = "https://api.the-odds-api.com/v4"
SCHEMA = 1
TIMEOUT = 20

SPORT_KEYS = {"nba": "basketball_nba", "nfl": "americanfootball_nfl", "cfb": "americanfootball_ncaaf"}

# The feed's full club names. NFL: all 32 read from the free /events response
# of 2026-12-03 (tools/verify/line_shop_fixture.json carries it). NBA: the 13
# clubs in that response, plus team_meta.NBA_TEAMS' own comments for the other
# 17; a name the feed spells differently simply fails to join (logged, never
# guessed), and test_line_shop says which were seen.
NBA_NAMES = {
    "ATL": "Atlanta Hawks", "BKN": "Brooklyn Nets", "BOS": "Boston Celtics",
    "CHA": "Charlotte Hornets", "CHI": "Chicago Bulls", "CLE": "Cleveland Cavaliers",
    "DAL": "Dallas Mavericks", "DEN": "Denver Nuggets", "DET": "Detroit Pistons",
    "GS": "Golden State Warriors", "HOU": "Houston Rockets", "IND": "Indiana Pacers",
    "LAC": "Los Angeles Clippers", "LAL": "Los Angeles Lakers", "MEM": "Memphis Grizzlies",
    "MIA": "Miami Heat", "MIL": "Milwaukee Bucks", "MIN": "Minnesota Timberwolves",
    "NO": "New Orleans Pelicans", "NY": "New York Knicks", "OKC": "Oklahoma City Thunder",
    "ORL": "Orlando Magic", "PHI": "Philadelphia 76ers", "PHX": "Phoenix Suns",
    "POR": "Portland Trail Blazers", "SA": "San Antonio Spurs", "SAC": "Sacramento Kings",
    "TOR": "Toronto Raptors", "UTAH": "Utah Jazz", "WSH": "Washington Wizards",
}
NFL_NAMES = {
    "ARI": "Arizona Cardinals", "ATL": "Atlanta Falcons", "BAL": "Baltimore Ravens",
    "BUF": "Buffalo Bills", "CAR": "Carolina Panthers", "CHI": "Chicago Bears",
    "CIN": "Cincinnati Bengals", "CLE": "Cleveland Browns", "DAL": "Dallas Cowboys",
    "DEN": "Denver Broncos", "DET": "Detroit Lions", "GB": "Green Bay Packers",
    "HOU": "Houston Texans", "IND": "Indianapolis Colts", "JAX": "Jacksonville Jaguars",
    "KC": "Kansas City Chiefs", "LV": "Las Vegas Raiders", "LAC": "Los Angeles Chargers",
    "LA": "Los Angeles Rams", "MIA": "Miami Dolphins", "MIN": "Minnesota Vikings",
    "NE": "New England Patriots", "NO": "New Orleans Saints", "NYG": "New York Giants",
    "NYJ": "New York Jets", "PHI": "Philadelphia Eagles", "PIT": "Pittsburgh Steelers",
    "SF": "San Francisco 49ers", "SEA": "Seattle Seahawks", "TB": "Tampa Bay Buccaneers",
    "TEN": "Tennessee Titans", "WAS": "Washington Commanders",
}
FULL_NAMES = {"nba": NBA_NAMES, "nfl": NFL_NAMES}

# WHERE AN EDGE CAN BE CLAIMED: the reference's own price for the side must be
# between -250 and +100. Proportional de-vig was tested against power, Shin,
# additive and odds-ratio on 4,161 NFL games (tools/devig_calibration.py
# --methods, 2026-11-12): no band across -250..+100 was measurably off, but at
# the extremes it is (-500 or shorter: +2.8pp under-rated; +200 or longer: the
# no-vig chance OVER-rates the side by 1.4pp). An edge of a point or two on a
# long underdog is exactly that bias: the first capture's only "edge" was WSH
# +370 at BetRivers, +1.7% by the no-vig chance and about -5% with the
# measured 1.4pp taken off. Outside the band the best price is still shown;
# the edge is not computed. Re-measure before widening it.
EDGE_BAND = (-250, 100)


# THE BOOKMAKER CAP. The Odds API counts every 10 named bookmakers as one
# region, and a region is a credit per market per call (v4 docs, 2026-12-03).
# The reference + `books` + `survey` must therefore stay at 10 names or fewer,
# or every daily call silently costs 2 credits. settings() refuses an 11th
# name rather than truncate it: a truncated survey would look like a book that
# never priced anything.
MAX_BOOKMAKERS = 10


def settings(config):
    """The `line_shop` config block, with its reference book first-class.

    `survey` (2026-12-07) is the books priced and logged but never offered:
    the page's best price and its edges come from `books` alone (the owner
    bets at DraftKings). They ride on the same call at no extra credit, so
    `--report` can say whether a second account would have found edges that
    DraftKings did not. Raises ValueError past MAX_BOOKMAKERS names."""
    block = (config or {}).get("line_shop") or {}
    reference = block.get("reference", "pinnacle")
    books = list(block.get("books") or [])
    survey = [b for b in (block.get("survey") or []) if b not in books and b != reference]
    names = {reference, *books, *survey}
    if len(names) > MAX_BOOKMAKERS:
        raise ValueError("line_shop names {} bookmakers (reference, books and survey); more than "
                         "{} cost two credits a call".format(len(names), MAX_BOOKMAKERS))
    return {
        "reference": reference,
        "books": books,
        "survey": survey,
        "reserve_credits": int(block.get("reserve_credits", 150)),
        "sports": list(block.get("sports") or SPORT_KEYS),
    }


# ---------------------------------------------------------------- the join

def _club_matches(sport, club, feed_name):
    """Does our club ({"abbr", "name"}) name the feed's club?"""
    if not club or not feed_name:
        return False
    full = FULL_NAMES.get(sport, {}).get(club.get("abbr"))
    if full is not None:
        return full == feed_name
    school = (club.get("name") or "").strip()
    if not school:
        return False
    if feed_name == school:
        return True
    if not feed_name.startswith(school + " "):
        return False
    # The rest must be a mascot, not the rest of a LONGER school's name: the
    # free /events capture of 2026-12-03 has both "Texas Longhorns" and "Texas
    # Tech Red Raiders", and both "Miami Hurricanes" and "Miami (OH)
    # RedHawks". "Texas" + "Tech" is itself a school in team_meta.CFB_TEAMS,
    # so "Texas" does not name the second.
    import team_meta
    words = feed_name[len(school) + 1:].split()
    return not any(" ".join([school] + words[:i]) in team_meta.CFB_TEAMS
                   for i in range(1, len(words) + 1))


def _eastern_day(iso):
    if not iso:
        return None
    when = datetime.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return str(slate_clock.eastern_date(when))


def join(sport, events, games):
    """[(event, game)] for each of our `games` that exactly one feed event
    names; plus the feed events nothing joined (for the log line)."""
    pairs, used = [], set()
    for game in games:
        day = _eastern_day(game.get("start_utc"))
        hits = [e for e in events
                if _eastern_day(e.get("commence_time")) == day
                and _club_matches(sport, game.get("home"), e.get("home_team"))
                and _club_matches(sport, game.get("away"), e.get("away_team"))]
        if len(hits) == 1:
            pairs.append((hits[0], game))
            used.add(hits[0].get("id"))
    return pairs, [e for e in events if e.get("id") not in used]


# ------------------------------------------------------------- the prices

def book_prices(event, books, reference):
    """{book: {"home", "away", "title", "last_update"}} from one feed event's
    h2h market, for the configured books and the reference. A book without
    both prices is left out: one side cannot be compared or de-vigged.

    `last_update` is the BOOKMAKER's stamp, and every freshness test reads it. The v4 docs
    (read 2026-12-27) call it deprecated and define only the market's own: when the provider
    last saw that market's odds, which stops when the market is suspended. That one is kept
    beside it as `market_last_update`, TO BE LOOKED AT AND NOTHING ELSE (backlog 76): no
    price, answer or expiry reads it. A row without it is from before, or the feed gave
    none. Only text is kept, as it came: price_checks.eligible takes any number in a book's
    entry for a price."""
    want = set(books) | {reference}
    out = {}
    for bm in event.get("bookmakers") or []:
        if bm.get("key") not in want:
            continue
        market = next((m for m in bm.get("markets") or [] if m.get("key") == "h2h"), None)
        if not market:
            continue
        price = {o.get("name"): o.get("price") for o in market.get("outcomes") or []}
        home, away = price.get(event.get("home_team")), price.get(event.get("away_team"))
        if not isinstance(home, (int, float)) or not isinstance(away, (int, float)):
            continue
        out[bm["key"]] = {"home": home, "away": away, "title": bm.get("title"),
                          "last_update": bm.get("last_update")}
        if isinstance(market.get("last_update"), str):
            out[bm["key"]]["market_last_update"] = market["last_update"]
    return out


def side_view(prices, side_is_home, books, reference):
    """For one side: the reference's no-vig chance, the best price among the
    reader's books (and which book), and the edge of that price against the
    chance -- or None for whatever cannot be known, and for the edge whenever
    the reference's price for the side is outside EDGE_BAND. The reference
    book is not a place to bet unless it is also in `books`."""
    key = "home" if side_is_home else "away"
    ref = prices.get(reference)
    fair = None
    if ref:
        pair = parlay_boost.no_vig(ref["home"], ref["away"])
        fair = None if pair is None else (pair[0] if side_is_home else pair[1])
    best = None
    for book in books:
        p = prices.get(book)
        if not p:
            continue
        dec = parlay_boost.american_to_decimal(p[key])
        if dec is not None and (best is None or dec > best["decimal"] + 1e-12):
            best = {"book": book, "title": p.get("title") or book, "american": p[key], "decimal": dec}
    in_band = bool(ref) and EDGE_BAND[0] <= ref[key] <= EDGE_BAND[1]
    edge = None if (fair is None or best is None or not in_band) else fair * best["decimal"] - 1.0
    return {"fair": fair, "best": best, "edge": edge, "in_band": in_band}


# ----------------------------------------------------------------- capture

def paid_for(run):
    """Whether a run row leaves nothing to buy: it was answered, or its call failed and WAS
    CHARGED. One that failed for nothing is still owed. One nobody could tell of is still
    owed too, until the next balance says which it was (`turned_out_charged`)."""
    return not run.get("failed") or run.get("charge") == CHARGED


def _done_keys(rows):
    return {(r["sport"], r["capture_date"]) for r in rows if r.get("type") == "run" and paid_for(r)}


# WHAT A CALL THAT GAVE US NOTHING COST (2026-12-23, found by the owner's reviewer). The
# job that made it knew, and did not call again. The next job, five minutes later, read
# "failed" and bought the league a second time.
CHARGED, FREE, UNKNOWN = "charged", "free", "unknown"


class Purse:
    """The balance while leagues are bought one after another. WHAT THE PROVIDER SAID AND
    WHAT WE ALLOW FOR ARE TWO NUMBERS (2026-12-23, found by the owner's reviewer). They were
    one: with 430 left, a call failed for nothing and the balance could not be read, so 429
    was assumed. The next league's call failed and WAS charged, the provider said 429, and
    429 less 429 made it free. It was bought again, in the same job.

      seen    the balance the provider last gave. A cost is read from this and nothing else
      spent   what the calls answered since then said they cost
      lost    the calls since then whose cost nobody could read
      left    the least there can be, a credit off for each lost one. It decides whether the
              next league can be afforded, and is evidence of nothing"""

    def __init__(self, seen):
        self.seen, self.spent, self.lost = seen, 0, 0

    @property
    def known(self):
        return self.seen - self.spent

    @property
    def left(self):
        return None if self.seen is None else self.known - self.lost

    def cost(self, now):
        """What the last call cost by the balance read after it, or None when that does not
        show it: there is more than there was (the month began again), or no more is gone
        than the lost calls before it could have taken, a credit each."""
        gone = self.known - now
        return 0 if gone == 0 else gone - self.lost if gone > self.lost else None

    def note(self, now, cost):
        """After a call: the balance read since, or None, and its cost, or None."""
        if now is not None:
            self.seen, self.spent, self.lost = now, 0, 0
        elif cost is None:
            self.lost += 1
        else:
            self.spent += cost


def cost_of_failure(balance, purse):
    """(charge, credits, the balance now) after a call that broke off. `balance()` asks
    again, free. Where that shows no cost (`Purse.cost`) nobody can say, and it is counted
    as one credit until a later balance shows otherwise."""
    try:
        now = balance()
    except Exception:  # noqa: BLE001 -- no answer is an answer here
        now = None
    cost = None if now is None else purse.cost(now)
    purse.note(now, cost)
    return UNKNOWN if cost is None else CHARGED if cost else FREE, 1 if cost is None else cost, now


def cost_of_answer(used, now, purse):
    """(credits, where that number is from) for a call that was answered: `provider`, when
    its answer says; `balance`, when only the balance given with it does; `assumed`, one
    credit, when neither can. The first version worked the second out and then wrote down
    the first, so three purchases with no cost named in them went on file as nothing spent
    (found by the owner's reviewer, 2026-12-23)."""
    shown = used if used is not None else None if now is None else purse.cost(now)
    purse.note(now, shown)
    return (1, "assumed") if shown is None else (shown, "balance" if used is None else "provider")


def turned_out_charged(run, rows, left):
    """Whether a call of UNKNOWN cost was charged after all, by the balance `left` the
    provider gave since, never one we worked out. Everything bought in between is on file in
    `rows`: it left the balance under what it was before this call, which the clock cannot
    tell of two in one second. One whose own cost was assumed explains nothing. NOT SHOWN TO
    BE FREE IS CHARGED: a check that is missed costs less than one that is paid for twice."""
    before = run.get("balance")
    if before is None or left is None or left > before:
        return True
    return left < before - sum(r.get("credits_used") or 0 for r in rows if r.get("type") == "run" and r["captured_at"] >= run["captured_at"]
                               and r.get("charge") != UNKNOWN and r.get("cost_from") != "assumed" and r.get("credits_left") is not None and r["credits_left"] < before)


def failure(sport, today, stamp, why, charge, credits, balance, left):
    """The run row of a call that gave nothing to keep."""
    return {"type": "run", "schema": SCHEMA, "sport": sport, "capture_date": today, "captured_at": stamp, "events": 0, "joined": 0, "games_unjoined": [],
            "failed": why, "charge": charge, "credits_used": credits, "balance": balance, "credits_left": left}


def board_games(data, sport, now):
    """Our games for `sport` from the built payload whose start is a known
    instant still in the future: a price taken after the start is not a bet."""
    out = []
    for g in ((data.get("insights") or {}).get("games")) or []:
        if g.get("sport") != sport or not g.get("start_utc"):
            continue
        when = datetime.datetime.fromisoformat(g["start_utc"].replace("Z", "+00:00"))
        if when > now:
            out.append(g)
    return out


def capture(data, existing, client, config, now=None, failed=None):
    """New rows for every configured sport not yet captured today that has a
    game still to start. `client` is an OddsClient (or a test double with the
    same two methods). Spends at most one credit per sport; buys nothing once
    the free balance check reads at or below the reserve.

    A sport whose games did not load has none here, and is owed too: it is not a day off.

    ONE SPORT'S CALL FAILING KEEPS THE OTHERS (2026-12-22). It used to end the run, and
    what had been paid for a moment earlier was never saved: the 12:00 run bought it
    again. SO DOES AN ANSWER NOBODY CAN READ (2026-12-23): the first repair stopped at the
    request, and one bad start time in the second league's answer still lost the first.
    `failed`, a list, is given each sport that was not priced in full.

    A failed call leaves a row too, with what it cost. One that was charged is not made
    again today, and one that was free is (`paid_for`). `wanted` is what the answer should
    have held: today's games a bet could come of. Without it an empty answer on a day full
    of games read the same as a day off."""
    import price_checks
    live = now is None
    now = now or datetime.datetime.now(datetime.timezone.utc)
    cfg = settings(config)
    today = str(slate_clock.eastern_date(now))
    done = _done_keys(existing)
    todo = [s for s in cfg["sports"] if s in SPORT_KEYS and (s, today) not in done
            and board_games(data, s, now)]
    out, notes = [], []
    for sport in (data.get("insights") or {}).get("games_failed") or []:
        if sport in cfg["sports"] and (sport, today) not in done:
            notes.append("{}: FAILED, its games did not load".format(sport))
            if failed is not None:
                failed.append(sport)
    if not todo:
        return out, notes + ["nothing to capture (each sport done today, or no game still to start)"]
    # What each answer should hold, asked before anything is bought: one league's odd list
    # of its own games must not lose another's prices either.
    wanted = {}
    for sport in list(todo):
        try:
            wanted[sport] = price_checks.wanted_this_morning(data, sport, now)
        except Exception as exc:  # noqa: BLE001
            todo.remove(sport)
            notes.append("{}: FAILED, its own list of games could not be read ({}: {})".format(sport, type(exc).__name__, str(exc)[:160]))
            if failed is not None:
                failed.append(sport)
    purse = Purse(client.credits_left())
    for sport in todo:
        if purse.left is None or purse.left <= cfg["reserve_credits"]:
            notes.append("{}: skipped, {} credits left (reserve {})".format(
                sport, purse.left, cfg["reserve_credits"]))
            continue
        before = next((r for r in reversed(existing) if r.get("type") == "run" and (r["sport"], r["capture_date"]) == (sport, today) and r.get("charge") == UNKNOWN), None)
        if before and turned_out_charged(before, existing + out, purse.seen):
            notes.append("{}: not bought again, the call that failed at {} was charged, as far as the balance shows".format(sport, before["captured_at"]))
            continue
        games, code = wanted[sport]
        rows, why = bought(client, data, sport, purse, today, cfg, (lambda: datetime.datetime.now(datetime.timezone.utc)) if live else (lambda: now))
        rows[-1].update(wanted=games, **({"code": code} if code else {}))
        out += rows
        if why:
            notes.append("{}: FAILED ({})".format(sport, why))
            if failed is not None:
                failed.append(sport)
        run = rows[-1]
        if run.get("failed"):
            continue
        joined, missed, used, short = run["joined"], run["games_unjoined"], run["credits_used"], price_checks.unpriced(games, rows)
        notes.append("{}: {} events, {} of {} board games joined, {} credit{} used, {} left{}".format(
            sport, run["events"], joined, joined + len(missed), used, "" if used == 1 else "s", purse.left,
            ". PARTIAL: no full price for {} of today's {}".format(len(short), len(games)) if short else ""))
    return out, notes


def bought(client, data, sport, purse, today, cfg, clock, ask=None, balance=None):
    """(rows, what went wrong or None): one league bought, for the 5 AM check and the later
    ones alike. `purse` is kept up to date. NEVER RAISES, so that no league can lose
    another's rows, and always leaves a run row that says what was spent, and in `cost_from`
    how that is known when the answer did not say. `ask(call, charged)` makes the call, again
    if it may: (answer, what went wrong). `balance` is the free question."""
    cost = [None]

    def charged():
        before = purse.known
        cost[0] = cost_of_failure(balance or client.credits_left, purse) + (before,)
        return cost[0][0] != FREE

    def once(call, stop):
        try:
            return call(), None
        except Exception as exc:  # noqa: BLE001 -- said, and told by its cost
            stop()
            return None, "{}: {}".format(type(exc).__name__, str(exc)[:160])

    def stamp():
        return clock().astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    got, why = (ask or once)(lambda: client.odds(SPORT_KEYS[sport], [cfg["reference"]] + cfg["books"] + cfg["survey"]), charged)
    if got is None:
        if cost[0] is None:
            charged()
        charge, spent, now, before = cost[0]
        return [failure(sport, today, stamp(), why, charge, spent, before, now)], why
    before, (events, used, after) = purse.known, got
    spent, source = cost_of_answer(used, after, purse)
    try:
        rows = priced_rows(data, sport, events, spent, after, clock(), today, cfg)
    except Exception as exc:  # noqa: BLE001 -- it arrived, and nothing in it could be used
        why = "its answer could not be read: {}: {}".format(type(exc).__name__, str(exc)[:160])
        rows = [failure(sport, today, stamp(), why, UNKNOWN if source == "assumed" else CHARGED if spent else FREE, spent, before, after)]
    if source != "provider":
        rows[-1]["cost_from"] = source
    lost = rows[-1].get("unreadable")
    return rows, why or ("{} of {} games in its answer could not be read: {}".format(len(lost), rows[-1]["events"], "; ".join(lost[:3])) if lost else None)


def readable(events, cfg):
    """(the events of an answer that can be used, what is wrong with each of the others).
    One bad event is one game's, and the rest were paid for."""
    if not isinstance(events, list):
        raise ValueError("it is not a list of games")
    good, bad = [], []
    for event in events:
        try:
            if not _instant(event["commence_time"]):
                raise ValueError("start {!r}".format(event["commence_time"]))
            if not all(isinstance(event[k], str) and event[k] for k in ("home_team", "away_team")):
                raise ValueError("a club without a name")
            book_prices(event, cfg["books"] + cfg["survey"], cfg["reference"])
        except Exception as exc:  # noqa: BLE001
            name = event if isinstance(event, dict) else {}
            bad.append("{} at {} ({}: {})".format(name.get("away_team"), name.get("home_team"), type(exc).__name__, str(exc)[:80]))
        else:
            good.append(event)
    return good, bad


def priced_rows(data, sport, events, used, left, received, today, cfg):
    """One paid answer as rows: a snapshot for each of our games it names, then the
    run row. price_checks.py writes its own checks with this too, so a noon price is
    recorded exactly as a morning one is. `left` is the balance the provider gave, or None:
    the next job reads it as evidence, so no estimate of ours goes in its place."""
    stamp = received.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    games = board_games(data, sport, received)
    usable, bad = readable(events, cfg)
    pairs, _ = join(sport, usable, games)
    out = []
    for event, game in pairs:
        out.append({
            "type": "snapshot", "schema": SCHEMA, "sport": sport, "capture_date": today,
            "captured_at": stamp, "reference": cfg["reference"],
            "game": {"id": str(game.get("id")), "home": (game.get("home") or {}).get("abbr"),
                     "away": (game.get("away") or {}).get("abbr"),
                     "start_utc": game.get("start_utc"),
                     "game_date": _eastern_day(game.get("start_utc"))},
            "event": {k: event.get(k) for k in ("id", "commence_time", "home_team", "away_team")},
            "prices": book_prices(event, cfg["books"] + cfg["survey"], cfg["reference"]),
        })
    missed = [g for g in games if all(g is not pg for _, pg in pairs)]
    out.append({"type": "run", "schema": SCHEMA, "sport": sport, "capture_date": today,
                "captured_at": stamp, "events": len(events), "joined": len(pairs),
                "games_unjoined": ["{} @ {}".format((g.get("away") or {}).get("abbr"),
                                                    (g.get("home") or {}).get("abbr")) for g in missed],
                "credits_used": used, "credits_left": left})
    if bad:
        out[-1]["unreadable"] = bad
    return out


class OddsClient:
    """The two calls capture() makes. `credits_left` is the FREE /sports call;
    `odds` is the paid one. The key goes in the x-api-key header (the docs
    allow it, and it keeps the key out of URLs and logs)."""

    def __init__(self, session, key):
        self.session, self.key = session, key
        self.spent = 0

    def _get(self, path, params=None):
        resp = self.session.get(API + path, params=params or {}, timeout=TIMEOUT,
                                headers={"x-api-key": self.key, "Accept-Encoding": "gzip"})
        resp.raise_for_status()
        return resp

    @staticmethod
    def _int(resp, name):
        try:
            return int(resp.headers.get(name))
        except (TypeError, ValueError):
            return None

    def credits_left(self):
        return self._int(self._get("/sports"), "x-requests-remaining")

    def odds(self, sport_key, bookmakers):
        resp = self._get("/sports/{}/odds".format(sport_key), {
            "bookmakers": ",".join(bookmakers[:10]), "markets": "h2h", "oddsFormat": "american"})
        used = self._int(resp, "x-requests-last")
        self.spent += used or 0
        try:
            body = resp.json()
        except ValueError:
            body = None         # paid for all the same, and its headers say so (`bought`)
        return body, used, self._int(resp, "x-requests-remaining")


# ------------------------------------------------------------ the board

def latest_snapshots(rows):
    """{(sport, game id): newest snapshot row}."""
    out = {}
    for r in rows:
        if r.get("type") != "snapshot":
            continue
        key = (r["sport"], r["game"]["id"])
        if key not in out or r["captured_at"] > out[key]["captured_at"]:
            out[key] = r
    return out


# Maximum age of the oldest input to one comparison, including the static
# page's lifetime. This is an operational limit, not a tuned return threshold.
QUOTE_TTL = datetime.timedelta(minutes=15)


def _instant(stamp):
    if not isinstance(stamp, str):
        return None
    try:
        t = datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else None


def _start(snap):
    game = _instant(snap["game"].get("start_utc"))
    event = _instant(snap.get("event", {}).get("commence_time"))
    return min(game, event) if game and event else None


def fresh_prices(snap, now):
    """Eligible paired quotes as of now. Never revive a stale feed from a
    newer capture, nor accept a quote timestamped after its capture."""
    start = _start(snap)
    captured = _instant(snap.get("captured_at"))
    if not start or not captured or not now or not captured <= now < min(start, captured + QUOTE_TTL):
        return {}
    valid = {}
    for book, price in snap["prices"].items():
        updated = _instant(price.get("last_update"))
        if not updated or not now - QUOTE_TTL < updated <= captured:
            continue
        if all(isinstance(price.get(k), (int, float)) and math.isfinite(price[k])
               and abs(price[k]) >= 100 for k in ("home", "away")):
            valid[book] = price
    return valid


def minimum_american(fair):
    """Least generous whole American price producing strictly positive EV.
    A fair coin needs +101. A 60% chance needs -149, as -150 breaks even."""
    if fair is None or not 0 < fair < 1:
        return None
    threshold = -100 * fair / (1 - fair) if fair > 0.5 else 100 * (1 - fair) / fair
    price = math.floor(round(threshold, 9)) + 1
    return 100 if -100 <= price < 100 else price


def _shop(snap, home, cfg, prices, verified_at):
    ref = snap.get("reference") or cfg["reference"]
    view = side_view(prices, home, cfg["books"], ref)
    best = view["best"]
    if not best or ref not in prices:
        return None
    updated = prices[best["book"]]["last_update"]
    ref_updated = prices[ref]["last_update"]
    oldest = min(_instant(updated), _instant(ref_updated), verified_at,
                 _instant(prices["draftkings"]["last_update"]))
    expires = min(_start(snap), oldest + QUOTE_TTL)
    return {
        "best_american": best["american"], "best_book": best["title"],
        "draftkings": prices["draftkings"]["home" if home else "away"],
        "fair": view["fair"], "edge": view["edge"], "in_band": view["in_band"],
        "minimum_american": minimum_american(view["fair"]) if view["in_band"] else None,
        "reference": ref, "reference_updated_at": ref_updated, "book_updated_at": updated,
        "captured_at": snap["captured_at"], "expires_at": expires.isoformat(),
        "books": len(prices),
    }


def _confirmed_at(snap, prices, legs, now):
    """Use the current ESPN board as a free recheck, preserving the one
    paid call per sport/day budget. Both sides must still be available.
    A withdrawn market has no legs even if a sticky price remains."""
    dk = prices.get("draftkings")
    if not dk:
        return None
    stamps = []
    for side in ("home", "away"):
        leg = legs.get(snap["game"][side])
        if (not leg or leg.get("american") != dk[side]
                or (leg.get("provider") or "").lower().replace(" ", "") != "draftkings"
                or _instant(leg.get("start_utc")) != _instant(snap["game"]["start_utc"])):
            return None
        stamp = _instant(leg.get("price_captured_at"))
        if not stamp or not now - QUOTE_TTL < stamp <= now:
            return None
        stamps.append(stamp)
    return min(stamps)


def _snapshot(snap, cfg, sides, now):
    """Display-only history. Validate each book as of capture, never as of a
    later board price. A changed line is fine here, a changed game is not."""
    captured = _instant(snap.get("captured_at"))
    start = _start(snap)
    game = snap["game"]
    if not captured or not start or not captured <= now < start:
        return None
    for key in ("away", "home"):
        leg = sides.get(game[key])
        if (not leg or _instant(leg.get("start_utc")) != _instant(game["start_utc"])
                or leg.get("at_home", key == "home") != (key == "home")):
            return None
    prices = fresh_prices(snap, captured)
    if cfg["reference"] not in prices or "draftkings" not in prices:
        return None
    history = dict(sport=snap["sport"], id=game["id"], start_utc=game["start_utc"],
                   until=start.isoformat(), captured_at=snap["captured_at"])
    for key in ("away", "home"):
        view = side_view(prices, key == "home", cfg["books"], cfg["reference"])
        best = view["best"]
        if not best or view["fair"] is None:
            return None
        # No EV, minimum, selection or stake fields. Nothing in this object
        # can qualify a price for a ticket, a live edge or a paper decision.
        history[key] = dict(side=game[key], book=best["title"], american=best["american"],
                            fair=view["fair"])
    return history


def attach(board, rows, config, now=None):
    """Publish exact paired comparisons only for verified pre-game quotes."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    cfg = settings(config)
    snaps = latest_snapshots(rows)
    legs = {}
    for leg in board.get("legs") or []:
        key = leg["sport"], str(leg["id"])
        legs.setdefault(key, {})[leg["side"]] = leg
    edges, shops, history = [], {}, []
    for (sport, gid), snap in snaps.items():
        sides = legs.get((sport, gid))
        if not sides or snap.get("reference") != cfg["reference"]:
            continue
        saved = _snapshot(snap, cfg, sides, now)
        if saved:
            history.append(saved)
        prices = fresh_prices(snap, now)
        stamp = _confirmed_at(snap, prices, sides, now)
        if not stamp:
            continue
        g = snap["game"]
        for home in (True, False):
            s = _shop(snap, home, cfg, prices, stamp)
            if not s:
                continue
            side = g["home"] if home else g["away"]
            shops[sport, gid, side] = s
            if s["edge"] is not None and s["edge"] > 0:
                edges.append(dict(s, sport=sport, id=gid, start_utc=g["start_utc"],
                                  side=side, opponent=g["away"] if home else g["home"], at_home=home))
    for row in ((board.get("straight") or []) + (board.get("parlay") or [])
                + (board.get("legs") or [])):
        row.pop("shop", None)
        shop = shops.get((row.get("sport"), str(row.get("id")), row.get("side")))
        if shop and row.get("american") == shop["draftkings"]:
            row["shop"] = shop
    edges.sort(key=lambda e: (-e["edge"], e["sport"], e["side"]))
    board["price_snapshots"] = sorted(history, key=lambda s: _instant(s["start_utc"]))
    board["edges"] = edges
    board["shop_captured_at"] = max((s["captured_at"] for s in snaps.values()), default=None)
    board["shop_reference"] = cfg["reference"].capitalize()
    titles = {k: v.get("title") for s in snaps.values() for k, v in s["prices"].items()}
    board["shop_books"] = " or ".join(titles.get(b) or b for b in cfg["books"])
    return board


# ------------------------------------------------------ settle and report

def settle(rows, resolve, today=None):
    """A result row for every snapshot whose game has a decided result, once
    its Eastern date is before `today`. `resolve(leg)` is
    boost_log.adapter_resolver's: won / lost / void / None for the HOME side."""
    today = today or str(slate_clock.eastern_date())
    done = {tuple(r["key"]) for r in rows if r.get("type") == "result"}
    out = []
    for r in rows:
        if r.get("type") != "snapshot":
            continue
        key = (r["sport"], r["capture_date"], r["game"]["id"])
        if key in done or not r["game"].get("game_date") or r["game"]["game_date"] >= today:
            continue
        res = resolve({"sport": r["sport"], "id": r["game"]["id"],
                       "game_date": r["game"]["game_date"], "side_is_home": True})
        if res is None:
            continue
        out.append({"type": "result", "schema": SCHEMA, "key": list(key),
                    "home_result": res})
        done.add(key)
    return out


def _interval(values, iters=4000, seed=17):
    n = len(values)
    if n < 2:
        return None
    rng = random.Random(seed)
    means = sorted(sum(values[rng.randrange(n)] for _ in range(n)) / n for _ in range(iters))
    return means[int(0.025 * iters)], means[int(0.975 * iters)]


def first_entries(rows, books, reference):
    """Freeze the first positive, fresh, in-band observation per game.
    Choose before looking up outcomes, even if that entry remains unsettled.
    This replays quote availability, not later ESPN confirmation or a fill."""
    selected = {}
    for snap in sorted((r for r in rows if r["type"] == "snapshot"), key=lambda r: r["captured_at"]):
        key = snap["sport"], snap["game"]["id"]
        if key in selected or snap.get("reference") != reference:
            continue
        prices = fresh_prices(snap, _instant(snap["captured_at"]))
        views = [side_view(prices, home, books, reference) for home in (True, False)]
        best = max(views, key=lambda v: v["edge"] or 0)
        if (best["edge"] or 0) > 1e-12:
            selected[key] = snap, best is views[0], best
    return selected


def _edge_sides(rows, books, reference, results=None, exclude_books=None):
    """One (won, fair, return per $1, edge) tuple per game."""
    out = []
    for snap, home, v in first_entries(rows, books, reference).values():
        if exclude_books:
            prices = fresh_prices(snap, _instant(snap["captured_at"]))
            if (side_view(prices, home, exclude_books, reference)["edge"] or 0) > 1e-12:
                continue
        won = None
        if results is not None:
            res = results.get((snap["sport"], snap["capture_date"], snap["game"]["id"]))
            if res not in ("won", "lost"):
                continue
            won = (res == "won") == home
        out.append((won, v["fair"], None if won is None else (v["best"]["decimal"] - 1.0 if won else -1.0),
                    v["edge"]))
    return out


def price_replay(rows, config):
    """Matched, flat 1u returns at one pregame observation per game. The
    price-shopping experiment fixes the selection before varying the book."""
    cfg = settings(config)
    books, ref = cfg["books"], cfg["reference"]
    results = {tuple(r["key"]): r["home_result"] for r in rows if r["type"] == "result"}
    records = {}
    for name, available in (("configured", books), ("survey", books + cfg["survey"])):
        selected = first_entries(rows, available, ref)
        profit, paired = [], []
        for snap, home, v in selected.values():
            res = results.get((snap["sport"], snap["capture_date"], snap["game"]["id"]))
            if res not in ("won", "lost"):
                continue
            won = (res == "won") == home
            pnl = v["best"]["decimal"] - 1 if won else -1
            profit.append(pnl)
            prices = fresh_prices(snap, _instant(snap["captured_at"]))
            alt = side_view(prices, home, books, ref)["best"]
            if alt:
                paired.append((alt["decimal"] - 1 if won else -1, pnl))
        records[name] = {
            "evidence": "hypothetical", "selections": len(selected), "settled": len(profit),
            "wins": sum(p > 0 for p in profit), "units": sum(profit),
            "roi": sum(profit)/len(profit) if profit else None,
            "matched": len(paired),
            "matched_configured_roi": sum(p[0] for p in paired)/len(paired) if paired else None,
            "matched_best_roi": sum(p[1] for p in paired)/len(paired) if paired else None,
        }
    return records


def _record(picks):
    """'won W (x%) against y% stated, gap g [ci]; returned r [ci] per $1
    against +e stated' for settled edge sides."""
    n = len(picks)
    wins = sum(1 for p in picks if p[0])
    gap = [(1.0 if p[0] else 0.0) - p[1] for p in picks]
    ret = [p[2] for p in picks]
    gi, ri = _interval(gap), _interval(ret)
    fmt = lambda ci: "" if ci is None else " [{:+.1%}, {:+.1%}]".format(*ci)
    return "won {} ({:.1%}) against {:.1%} stated, gap {:+.1%}{}; would have returned {:+.1%}{} per $1 against +{:.1%} stated".format(
        wins, wins / n, sum(p[1] for p in picks) / n, sum(gap) / n, fmt(gi), sum(ret) / n, fmt(ri),
        sum(p[3] for p in picks) / n)


def report(rows, config):
    """Each game’s first positive edge at its best price, against what
    happened: cash rate against the stated chance, and the flat-stake return
    at that best price against zero. The question the page's edges must
    answer before they are believed.

    With a `survey` configured (2026-12-07), a second paragraph answers the
    owner's other question: would an account at another book have found
    edges DraftKings did not? It counts every logged edge side at the reader's
    books against the same at any priced book (reader's plus survey), settled
    or not, and the settled record of the sides only a surveyed book had.
    Snapshots from before the survey carry DraftKings and Pinnacle only, so
    the count starts on its first capture."""
    cfg = settings(config)
    results = {tuple(r["key"]): r["home_result"] for r in rows if r.get("type") == "result"}
    picks = _edge_sides(rows, cfg["books"], cfg["reference"], results)
    snaps = sum(1 for r in rows if r.get("type") == "snapshot")
    if not picks:
        text = "line shop: {} game snapshot{} logged; no settled side with an edge yet.".format(
            snaps, "" if snaps == 1 else "s")
    else:
        n = len(picks)
        text = ("line shop, HYPOTHETICAL (a price seen once a day, never confirmed as one anybody could have had): "
                "{} settled side{} priced above the reference's chance: {}. Only the first fresh edge "
                "per game is counted. Edges are small, so this needs hundreds before it means "
                "anything.").format(n, "" if n == 1 else "s", _record(picks))
    if not cfg["survey"]:
        return text
    surveyed = [r for r in rows if r.get("type") == "snapshot"
                and any(b in r["prices"] for b in cfg["survey"])]
    every = cfg["books"] + cfg["survey"]
    mine = len(_edge_sides(surveyed, cfg["books"], cfg["reference"]))
    anywhere = len(_edge_sides(surveyed, every, cfg["reference"]))
    # The settled sides only a surveyed book had: an edge at any book and none
    # at the reader's own books for that same side.
    only = _edge_sides(surveyed, every, cfg["reference"], results, exclude_books=cfg["books"])
    survey_text = ("\nline shop survey ({} logged, not offered): {} snapshot{} with a surveyed book; "
                   "{} side{} with an edge at {} against {} at any priced book.").format(
        ", ".join(cfg["survey"]), len(surveyed), "" if len(surveyed) == 1 else "s",
        mine, "" if mine == 1 else "s", " or ".join(cfg["books"]) or "the reader's books", anywhere)
    if only:
        survey_text += " Settled sides only another book had: {} side{}, {}.".format(
            len(only), "" if len(only) == 1 else "s", _record(only))
    return text + survey_text


# ------------------------------------------------------------------ files

def load(path=LOG_PATH):
    if not os.path.exists(path):
        return []
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def append(rows, path=LOG_PATH):
    if not rows:
        return
    with open(path, "a") as fh:
        for row in rows:
            fh.write(json.dumps(row, sort_keys=True) + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--settle", action="store_true")
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--replay", action="store_true", help="First fresh quote per game, survey vs configured books")
    parser.add_argument("--publish", metavar="PATH",
                        help="Write a site copy of --data with the latest committed quotes (offline)")
    parser.add_argument("--data", default=DATA_PATH, help="the built payload (output/data.json)")
    args = parser.parse_args(argv)
    import yaml
    with open(os.path.join(ROOT, "config.yaml")) as fh:
        config = yaml.safe_load(fh)
    rows = load()
    if args.publish:
        if args.capture or args.settle or args.replay or args.report:
            parser.error("--publish is an offline operation and must run alone")
        import price_checks
        rows = price_checks.for_page()
        with open(args.data) as fh:
            data = json.load(fh)
        board = data.get("insights", {}).get("bets")
        if board is not None:
            attach(board, rows, config)
        # The Picks cards read the same prices, so they are rebuilt with them.
        # Display only: a failure keeps the cards the build made.
        try:
            import evidence
            import prediction_cards
            import signal_report
            if (data.get("insights") or {}).get("games"):
                data["insights"]["picks"] = evidence.attach(prediction_cards.build(data, rows, signal_report.load_ledger(), config))
                data["insights"]["price_checks"] = price_checks.page()
        except Exception as exc:  # noqa: BLE001
            print("::warning title=Prediction cards not repriced::{}: {}".format(type(exc).__name__, str(exc)[:200]))
        with open(args.publish, "w") as fh:
            json.dump(data, fh, indent=2)
        return 0
    if args.settle:
        import requests
        import boost_log
        try:
            new = settle(rows, boost_log.adapter_resolver(requests.Session(), config))
        except Exception as exc:  # noqa: BLE001 -- retried next run
            print("line shop: settling FAILED ({}: {}); retried next run".format(
                type(exc).__name__, str(exc)[:200]))
        else:
            append(new)
            rows += new
            print("line shop: settled {} game{}".format(len(new), "" if len(new) == 1 else "s"))
    failed = []
    if args.capture:
        key = os.environ.get("ODDS_API_KEY")
        if not key:
            print("line shop: ODDS_API_KEY is not set -- nothing captured, no credit spent")
        else:
            import requests
            with open(args.data) as fh:
                data = json.load(fh)
            client = OddsClient(requests.Session(), key)
            new, notes = capture(data, rows, client, config, failed=failed)
            append(new)
            rows += new
            for note in notes:
                print("line shop: " + note)
            print("line shop: {} credit{} used this run".format(client.spent, "" if client.spent == 1 else "s"))
    if args.replay:
        print(json.dumps(price_replay(rows, config), indent=2))
    if args.report or not (args.capture or args.settle or args.replay):
        print(report(rows, config))
    for sport in failed:
        print("::error title=Line shop::{} was not priced in full this run".format(sport.upper()))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
