"""CLOSING-LINE CAPTURE, because a hit rate is not an edge.

WHY THIS EXISTS. Every hit rate in this repo answers "which side wins more
often". None of them answer "which side is mispriced", and the two come apart
hardest in college football: 48% of the CFB picks in the ledger were games
decided by 21+ points, where the model went 20-1. Those are not bets. Pricing
one week's board made it concrete -- of 28 priced leans, 23 agreed with the
market favourite at an average break-even of 79.7%, eight of them needing over
90%, and one (Kennesaw at Tennessee, which the model scored 61) priced at
-50000, i.e. 998 wins in 1000 just to stand still. A Signal Score has no idea
whether its 100 is priced at -180 or -8000.

nfl_odds_backtest.py could answer the question for NFL RETROSPECTIVELY because
nflverse's games.csv carries closing moneylines back past 2010. There is no
such archive for college football, and ESPN drops the odds block the moment a
game goes final -- verified: the 2026-09-19 scoreboard carries lines for 54 of
71 events, the 2026-09-12 one for 0 of 80. So the only honest path is to
capture the price BEFORE kickoff and keep it. That is all this module does.

KEYLESS AND CHEAP. The line rides inline on the same ESPN scoreboard the
graders already call -- one request per DATE, not per game -- so a CFB slate
costs one to three requests and an NFL slate one to four. No key, no quota, no
new dependency.

WHAT IT DOES NOT DO. It does not pick, rank, filter or weight anything. No
number from here reaches signal_core, and no model input changes because a
price moved -- that would make the model a line-follower and destroy the only
thing its record currently means. The price is recorded beside the pick and
rendered on the card so a reader can see what the pick costs. Deciding what to
do with that is a person's job.

ONE PROVIDER, NAMED. ESPN returns a single book (DraftKings on every event
observed). It is stored by name rather than averaged into an anonymous
consensus, so a later reader knows exactly whose number this was.
"""

import datetime

REQUEST_TIMEOUT = 20

# ESPN's sport/league path. The scoreboard's odds block is identical across all
# three -- verified for MLB on 2026-09-25: the same DraftKings moneyline
# home/away open/close shape, 12 of 17 events priced -- which is why one module
# serves them; another league is a line in this dict.
LEAGUE_PATHS = {"cfb": "football/college-football", "nfl": "football/nfl",
                "mlb": "baseball/mlb", "nba": "basketball/nba"}
# nba (2026-10-31): the same DraftKings open/close shape, parsed unchanged by
# parse_event (test_nba). LIVE-ONLY and intermittent -- see fetchers/nba.
# CFB only: ESPN's FBS group. Without it the scoreboard returns all divisions.
# Same value fetchers/cfb.py and cfb_grading.py use.
FBS_GROUPS = 80

_SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/{}/scoreboard"

# THE ONLY MARKET A MONEYLINE CAN PRICE IS THE MONEYLINE. for_side and clv match
# a pick to a price by the leading token of its side, which is the team abbr --
# and that token is the same for every market that names a team. NFL and CFB
# score moneyline alone, so market-blindness was harmless there; MLB scores
# six, and without this gate an MLB `team_total` pick ("NYM Under") would be
# stamped with NYM's full-game moneyline, a `run_line` pick with the moneyline
# instead of the -1.5 price, and a `first_five_moneyline` pick with the
# full-game line. Each is a confident wrong price in an append-only ledger,
# with nothing thrown. A market not listed here gets None: unpriced, which
# every reader already treats as "no price", never as a wrong one.
PRICED_MARKETS = ("moneyline",)


def american_to_decimal(value):
    """American odds -> decimal payout multiplier. None for anything
    unparseable, which is what a missing line looks like.

    Deliberately the same conversion nfl_odds_backtest.american_to_decimal
    does, kept here rather than imported from it so a backtest script is not a
    runtime dependency of the live path. The two are checked against each other
    in tools/verify/test_odds.py rather than trusted to stay in step."""
    try:
        n = float(str(value).strip().replace("+", ""))
    except (TypeError, ValueError):
        return None
    if n == 0:
        return None
    return 1.0 + (n / 100.0 if n > 0 else 100.0 / abs(n))


def break_even(value):
    """The hit rate a price needs just to stand still, as a fraction.

    This is the number the Signal Score cannot see. -180 needs 64.3%; -8000
    needs 98.8%. It is the RAW implied probability including the book's margin,
    NOT a de-vigged fair probability -- because the question being asked is
    "what must I clear to break even at this price", and the vig is part of
    that. Calling it an implied win probability would be wrong by the width of
    the hold."""
    dec = american_to_decimal(value)
    return None if dec is None else 1.0 / dec


# What a book prints when it has PULLED a market rather than never offered one.
# ESPN passes the string straight through: 10 of the 142 moneyline cells on the
# 2026-09-19 board read exactly this, all of them on games with spreads between
# 36 and 51.5 points. It is the most emphatic "unbettable" a feed can say --
# more so than -8000, which at least has a number -- and reading it as missing
# data was this module's worst bug: it promoted those games to the TOP of the
# filtered board, which is precisely backwards.
MONEYLINE_OFF = "OFF"


def _odds_raw(node, side, phase="close"):
    """The raw string in one cell of ESPN's nested moneyline block.

    The shape is moneyline -> {home,away} -> {open,close} -> odds, and `odds`
    is a STRING ('-180', '+150', or 'OFF'). `close` on an unplayed game means
    "latest", not "final"; the last capture before kickoff is what makes it a
    closing line, which is why build_game_entities keeps re-reading it and
    generate_insights never overwrites a stored price with None."""
    try:
        return ((node or {}).get(side) or {}).get(phase, {}).get("odds")
    except AttributeError:
        return None


def _odds_int(node, side, phase="close"):
    """One signed integer out of that cell, or None for OFF/absent/garbage."""
    try:
        return int(float(str(_odds_raw(node, side, phase)).replace("+", "")))
    except (TypeError, ValueError):
        return None


def _line_float(node, side, phase):
    """One spread line out of ESPN's pointSpread block, as a float.

    Same nesting as the moneyline (side -> phase -> value) but the key is
    `line` rather than `odds`, and the value is a signed string ('-4.5',
    '+4.5'). Home-relative throughout, matching nflverse's `spread_line`
    convention: negative means the home side is laying points."""
    try:
        raw = ((node or {}).get(side) or {}).get(phase, {}).get("line")
    except AttributeError:
        return None
    try:
        return float(str(raw).replace("+", ""))
    except (TypeError, ValueError):
        return None


def parse_event(event):
    """One scoreboard event -> its price block, or None when the feed carries
    no usable moneyline for it.

    Both sides are stored, never just the picked one: which side a game's lean
    falls on can change between runs, and a store holding only "the price of
    the side we liked on Tuesday" cannot be re-read honestly on Saturday."""
    try:
        comp = (event.get("competitions") or [{}])[0]
    except (AttributeError, IndexError):
        return None
    books = comp.get("odds") or []
    if not books:
        # NOTHING KNOWN -- genuinely no market published, which on a college
        # Saturday is mostly the FBS-vs-FCS games. Distinct from a market the
        # book has pulled; see MONEYLINE_OFF.
        return None
    book = books[0]
    ml = book.get("moneyline") or {}
    home, away = _odds_int(ml, "home"), _odds_int(ml, "away")
    off = any(str(_odds_raw(ml, side)).strip().upper() == MONEYLINE_OFF
              for side in ("home", "away"))
    if home is None or away is None:
        # Half a price is worse than none -- it would silently settle one side
        # at a real number and the other at nothing -- so neither is kept. The
        # block itself still is: its SPREAD is what says how lopsided the game
        # was, and `moneyline_off` is what tells the filter this is a refusal
        # to quote rather than an absence of data.
        home = away = None
    spread = book.get("spread")
    ps = book.get("pointSpread") or {}
    return {
        "provider": ((book.get("provider") or {}).get("name")
                     or (book.get("provider") or {}).get("displayName")),
        "home_ml": home,
        "away_ml": away,
        "moneyline_off": off,
        # THE OPENING NUMBER, which is what makes closing-line value
        # measurable. ESPN publishes it alongside the current one and it is a
        # genuinely different number -- 45 of 54 CFB games and 13 of 14 NFL
        # games on the 2026-09-19/20 boards had open != close. Without it,
        # "did the market move toward this pick" cannot be asked at all.
        #
        # Captured but NOT used to settle anything: a bet is graded at the
        # price it was available at, which is the close. See clv().
        "home_ml_open": _odds_int(ml, "home", "open"),
        "away_ml_open": _odds_int(ml, "away", "open"),
        "spread": float(spread) if isinstance(spread, (int, float)) else None,
        # The spread, both ends, home-relative. Display only -- nothing in this
        # repo predicts margin, and the moneyline lean does NOT transfer to a
        # spread (see the scoping note in nfl_spread_backtest's absence). It is
        # here because a card showing "-8000, no bet" is far more useful when
        # it can also say the game is a 29.5-point mismatch.
        "spread_open": _line_float(ps, "home", "open"),
        "spread_close": _line_float(ps, "home", "close"),
        "total": book.get("overUnder") if isinstance(book.get("overUnder"), (int, float)) else None,
        "details": book.get("details"),
        "captured_at": datetime.datetime.now(datetime.timezone.utc)
                               .replace(microsecond=0).isoformat().replace("+00:00", "Z"),
    }


def fetch_moneylines(session, sport, dates):
    """{espn_event_id: price block} across `dates` (YYYY-MM-DD strings).

    NEVER RAISES. A price is a nicety layered onto a slate that is already
    built and already scoreable; a book outage, a shape change or a 500 must
    cost the run nothing at all. Failures are counted and reported by the
    caller rather than swallowed in silence -- the one thing worse than no
    odds is no odds and no mention of it.
    """
    out = {}
    for event in _fetch_events(session, sport, dates):
        priced = parse_event(event)
        if priced:
            out[str(event.get("id"))] = priced
    return out


def _fetch_events(session, sport, dates):
    """Every scoreboard event across `dates`, one SINGLE-DAY request per date
    (ESPN answers 400 to a date range -- see espn_dates). Never raises: a day
    that fails contributes nothing, exactly as fetch_moneylines always did."""
    league = LEAGUE_PATHS.get(sport)
    if not league:
        return []
    url = _SCOREBOARD.format(league)
    events = []
    for day in sorted({str(d)[:10] for d in dates if d}):
        params = {"dates": day.replace("-", ""), "limit": 400}
        if sport == "cfb":
            params["groups"] = FBS_GROUPS
        try:
            resp = session.get(url, params=params, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            events.extend(resp.json().get("events") or [])
        except Exception:  # noqa: BLE001 -- see fetch_moneylines; never fatal
            continue
    return events


def for_side(odds, side_abbr, home_abbr, away_abbr, bet_type=None):
    """The American price for the side a pick actually took, or None.

    Matches on the LEADING TOKEN of `side`, the same rule web/insights' team
    tinting uses: EPL's double_chance sides read 'ARS or Draw', so an equality
    test against the abbr would silently price nothing on that market.

    `bet_type`, when given, must be a PRICED_MARKETS entry or the answer is
    None -- see PRICED_MARKETS for the MLB markets that would otherwise be
    priced from the wrong line. Every caller in this repo passes it; the
    default exists only so a market-less call keeps its old meaning."""
    if not odds or not side_abbr:
        return None
    if bet_type is not None and bet_type not in PRICED_MARKETS:
        return None
    lead = str(side_abbr).split()[0]
    if lead == home_abbr:
        return odds.get("home_ml")
    if lead == away_abbr:
        return odds.get("away_ml")
    return None


def attach(session, sport, entities, dates, espn_ids=None):
    """Hang an `odds` block on every entity the feed has a price for, and say
    out loud how many that was.

    THE TWO SPORTS KEY THEIR STORES DIFFERENTLY, which is the only thing
    `espn_ids` exists for. CFB's store is keyed by whatever `game_id` its
    schedule carried, and cfbfastR shares ESPN's id space (see
    cfb_grading.fetch_slate), so its keys ARE ESPN event ids and it passes
    nothing. NFL's are nflverse ids like '2026_01_CLE_JAX', so it passes
    {entity_key: espn_id} read off games.csv's own `espn` column -- the same
    join nfl_grading.py already does to grade at all.

    An entity whose key finds no price simply has no `odds` key, which every
    reader treats as "unpriced" rather than as an error.

    Returns the number priced. Never raises -- see fetch_moneylines."""
    if not entities:
        return 0
    priced = fetch_moneylines(session, sport, dates)
    espn_ids = espn_ids or {}
    hit = 0
    for key, ent in entities.items():
        block = priced.get(str(espn_ids.get(key, key)))
        if block:
            ent["odds"] = block
            hit += 1
    leaned = sum(1 for e in entities.values() if (e.get("standout") or {}).get("score"))
    unpriced_leans = sum(1 for e in entities.values()
                         if (e.get("standout") or {}).get("score") and not e.get("odds"))
    print("insights(games): {} odds -- {} of {} games priced ({} of {} leans unpriced). "
          "ESPN drops the line at final, so this is capture-before-kickoff only."
          .format(sport, hit, len(entities), unpriced_leans, leaned))
    return hit


# ------------------------------------------------------------------------- #
# The bettability filter.
# ------------------------------------------------------------------------- #

def _event_teams(event):
    """(away displayName, home displayName, start ISO) for one ESPN event, or
    None when the event does not name both sides."""
    try:
        comp = (event.get("competitions") or [{}])[0]
        names = {c.get("homeAway"): (c.get("team") or {}).get("displayName")
                 for c in comp.get("competitors") or []}
    except (AttributeError, IndexError, TypeError):
        return None
    if not names.get("away") or not names.get("home"):
        return None
    return names["away"], names["home"], event.get("date") or ""


def match_by_teams(events, games):
    """{entity_key: espn_event_id}, joining on FULL TEAM NAMES.

    `games` is {entity_key: (away_name, home_name, game_number, start_iso)}.

    NAMES, NOT ABBREVIATIONS, because the two feeds' abbreviations disagree:
    on the 2026-09-25 MLB slate StatsAPI says AZ and CWS where ESPN says ARI
    and CHW, while all 30 full names matched exactly. An abbreviation join
    would have priced every game but those two teams' -- and never said so.
    It is the same failure CFB's AF/AFA and BUF/BUFF join had.

    DOUBLEHEADERS put one name pair on the slate twice (two did on
    2026-09-25), so within a pair both sides are ordered -- ours by game number
    then start, ESPN's by start -- and zipped. If the two feeds disagree on how
    many games a pair has (a postponement one has caught and the other has
    not), that pair is LEFT UNMATCHED rather than guessed: an unpriced game is
    honest, a game priced from its sibling's line is not."""
    theirs = {}
    for ev in events or []:
        t = _event_teams(ev)
        if t and ev.get("id") is not None:
            theirs.setdefault((t[0], t[1]), []).append((t[2], str(ev.get("id"))))
    ours = {}
    for key, (away, home, number, start) in (games or {}).items():
        ours.setdefault((away, home), []).append((number or 1, start or "", str(key)))
    out = {}
    for pair, mine in ours.items():
        found = sorted(theirs.get(pair, []))
        if len(found) != len(mine):
            continue
        for (_, _, key), (_, eid) in zip(sorted(mine), found):
            out[key] = eid
    return out


def attach_by_teams(session, sport, entities, dates, games):
    """attach(), for a sport whose store keys share no id with ESPN and whose
    abbreviations do not match ESPN's either -- MLB, keyed by StatsAPI gamePk.
    The join is match_by_teams; everything after it is attach()'s own
    contract: the same one request per date, the same "never raises", the same
    count said out loud, and the same absent `odds` key for anything unpriced.
    Returns the number priced."""
    if not entities:
        return 0
    events = _fetch_events(session, sport, dates)
    ids = match_by_teams(events, games)
    priced = {}
    for ev in events:
        block = parse_event(ev)
        if block:
            priced[str(ev.get("id"))] = block
    hit = 0
    for key, ent in entities.items():
        block = priced.get(ids.get(str(key)))
        if block:
            ent["odds"] = block
            hit += 1
    print("insights(games): {} odds -- {} of {} games priced ({} joined to an ESPN event by "
          "team names). Display and CLV only; nothing here reaches a Signal Score."
          .format(sport, hit, len(entities), len(ids)))
    return hit


def unbettable(price_american, cap):
    """Whether a price is past the point where this model could ever clear it.

    Returns (True, break_even) when it is, (False, break_even) otherwise, and
    (False, None) for a price that does not exist -- UNPRICED IS NOT
    UNBETTABLE, and conflating the two is the failure mode worth naming. ESPN
    carries no line at all for a chunk of every board (17 of 71 events on
    2026-09-19, mostly the smaller programs), and dropping those picks would
    silently delete the part of the slate least likely to be efficiently
    priced -- the opposite of what a bettability filter is for. No price means
    unknown; the pick stands and says so."""
    be = break_even(price_american)
    if be is None or not cap:
        return False, be
    return be > cap, be


def apply_bettability(entities, cap, sport=""):
    """Strip the PICK from any game priced past `cap`, leaving the opinion.

    WHAT GETS REMOVED IS THE BET, NOT THE ANALYSIS. `standout` and
    `best_angle` go, so the game stops being presented as something to back.
    (This said it also "stops reaching the ledger". It never did: the grader
    falls back to the game's top market when the standout is blank, so past-cap
    leans have been graded since this shipped -- measured 2026-12-06: 41 CFB,
    21 NBA, 2 NFL. They are kept on purpose, because the Bets tab lists these
    games as parlay pieces and their record at that price is the evidence
    beside them; signal_report.priced_record_lines prints them apart from the
    bettable picks.) `betting_signals` and `signal_scores` stay
    exactly as they were: the model still thinks Notre Dame beats Michigan
    State, that is still worth showing, and hiding it would be pretending the
    model said nothing when it said something unbackable. The card renders the
    reason in place of the pick.

    WHY IT IS NEEDED. A Signal Score cannot see price, so the top of a college
    board is systematically the least bettable part of it: on the 2026-09-19
    slate the model's three highest-scored picks were quoted -4000, -8000 and
    -3200, needing 98%, 99% and 97%. Its best-ever measured band hit 90.9%
    (10-1 at scores of 90+). Everything above that line is a pick it has never
    demonstrated it can clear, presented at the top of the page as its most
    confident work.

    THE RECORD. The intent was that the graded CFB record would count
    bettable picks only, reading lower than the 77.3% that came before it --
    48% of those 44 picks were games decided by 21+ points. Because the grader
    kept recording past-cap leans (above), the headline never changed; the
    bettable record is printed on its own line instead ("bettable picks
    alone", 2026-12-06: CFB 152-60, 71.7%, ROI -6.4%).

    Returns the number of picks suppressed."""
    if not cap:
        return 0
    cut = 0
    for ent in (entities or {}).values():
        standout = ent.get("standout")
        if not standout:
            continue
        odds = ent.get("odds") or {}
        american = for_side(odds, standout.get("side"),
                            (ent.get("home") or {}).get("abbr"),
                            (ent.get("away") or {}).get("abbr"),
                            bet_type=standout.get("bet_type"))
        bad, be = unbettable(american, cap)
        if odds.get("moneyline_off"):
            # THE MOST EMPHATIC UNBETTABLE THERE IS. The book has pulled the
            # market rather than quote it -- on the 2026-09-19 board every one
            # of these sat behind a spread of 36 to 51.5 points. Checked before
            # the price test because there is no price to test.
            ent["no_bet"] = {
                "reason": "off_the_board",
                "american": None,
                "display": "OFF",
                "break_even": None,
                "break_even_display": None,
                "cap_display": "{:.0f}%".format(100.0 * cap),
                "spread": odds.get("details"),
                "score": standout.get("score"),
                "side": standout.get("side"),
            }
            ent["standout"] = None
            ent["best_angle"] = None
            cut += 1
            continue
        if not bad or american is None:
            # `american is None` cannot happen while unbettable() treats a
            # missing price as bettable, and is checked anyway: the formatter
            # below does int(american), so any future change to that rule would
            # turn a policy decision into a TypeError mid-slate. Belt and
            # braces on a path that runs unattended four times a day.
            continue
        ent["no_bet"] = {
            "reason": "price",
            "american": american,
            "display": "{:+d}".format(int(american)),
            "break_even": round(be, 4),
            "break_even_display": "{:.0f}%".format(100.0 * be),
            "cap_display": "{:.0f}%".format(100.0 * cap),
            "spread": odds.get("details"),
            "score": standout.get("score"),
            "side": standout.get("side"),
        }
        ent["standout"] = None
        ent["best_angle"] = None
        cut += 1
    if cut:
        print("insights(games): {} bettability -- {} pick{} suppressed for price "
              "(needs more than {:.0%}, this sport's cap: the best hit rate its model "
              "has measured -- see max_break_even in config.yaml). "
              "Their Signal Scores still render; they are no longer bets."
              .format(sport, cut, "" if cut == 1 else "s", cap))
    return cut


# ------------------------------------------------------------------------- #
# Closing-line value.
# ------------------------------------------------------------------------- #
#
# WHY THIS IS THE MEASUREMENT WORTH HAVING. Three walk-forward tests over
# 2010-2025 NFL (~7,000 games with real closing spreads) said this repo's
# signals cannot beat a spread: the margin gap explains R2=0.0001 of the
# closing line's residual, all six signals jointly explain R2=0.0027
# in-sample, and the unused columns -- wind, temperature, roof, surface,
# divisional, rest, referee -- are priced too (0 of 28 referee crews deviate
# at 2se, where chance alone predicts ~1). ATS came out 50.96% on 2,560
# out-of-sample bets against a 52.4% break-even.
#
# So the question is not "can we build a better number than the market" -- it
# is "does the market move toward our picks at all". That is closing-line
# value, and it is the standard proxy for edge precisely because it converges
# roughly an order of magnitude faster than ROI does: a read in weeks rather
# than a season, which for a board that grades a few dozen picks a week is the
# difference between knowing by November and knowing by next August.
#
# WHAT IT IS NOT. It is not profit, and it is not a claim that these prices
# were ever taken. The board publishes continuously and bets nothing. This
# measures one thing only: between the book's own opening number and its last
# published one, did the market move toward the side this model picked.

def clv(odds, side_abbr, home_abbr, away_abbr, bet_type=None):
    """Line movement toward a pick, or None when it cannot be measured.

    Returns {open, close, open_break_even, close_break_even, delta,
    direction}, where `delta` is in PROBABILITY POINTS and positive means the
    market moved TOWARD the picked side -- its price shortened, so the same
    bet got more expensive after the board named it.

    Probability points rather than raw American odds because American odds are
    not linear: -110 to -130 and +200 to +180 are wildly different moves in
    cents and comparable ones in probability. Summing raw American deltas
    across a board would be meaningless arithmetic.

    None whenever either end is missing -- an unpriced game, a market the book
    pulled, or a side the book does not quote. An unmeasurable pick is
    excluded from the aggregate rather than counted as zero movement, which
    would quietly drag every average toward nothing.

    `bet_type` gates exactly as in for_side: a moneyline's movement says nothing
    about a run line or a team total."""
    if not odds or not side_abbr:
        return None
    if bet_type is not None and bet_type not in PRICED_MARKETS:
        return None
    lead = str(side_abbr).split()[0]
    if lead == home_abbr:
        close_am, open_am = odds.get("home_ml"), odds.get("home_ml_open")
    elif lead == away_abbr:
        close_am, open_am = odds.get("away_ml"), odds.get("away_ml_open")
    else:
        return None
    return _movement(open_am, close_am, BASELINE_BOOK_OPEN)


# WHICH PRICE A MOVEMENT IS MEASURED FROM, stamped on every result so no reader
# can aggregate one baseline believing it is the other.
#
# BOOK_OPEN is ESPN's own opening number, and it is NOT A MODEL RESULT. Measured
# 2026-10-22 over 116 priced picks: from the book's open the market moved
# +2.96pp [+1.56, +4.41] toward our picks; from the price on the board when the
# pick first existed, +0.35pp [-0.31, +0.99]. NFL went from +7.90pp to -0.50pp.
# The open can predate our first sighting of a game by days, so it credits the
# model with movement that was over before the model had an opinion
# (2026_05_PHI_JAX: opened JAX +110, our first capture -285, closed -395).
#
# FIRST_SEEN is the honest baseline: the price when the pick existed. See
# clv_first_seen and generate_insights' `odds_first_seen`.
BASELINE_BOOK_OPEN = "book_open"
BASELINE_FIRST_SEEN = "first_seen"


def _movement(open_am, close_am, baseline):
    """The movement record both baselines share, so the two cannot drift apart
    in sign convention or rounding: `delta` in probability points, positive
    when the price shortened toward the picked side."""
    ob, cb = break_even(open_am), break_even(close_am)
    if ob is None or cb is None:
        return None
    delta = cb - ob
    return {
        "baseline": baseline,
        "open": int(open_am),
        "close": int(close_am),
        "open_break_even": round(ob, 4),
        "close_break_even": round(cb, 4),
        "delta": round(delta, 4),
        "delta_display": "{:+.1f}pp".format(100.0 * delta),
        "direction": "toward" if delta > 0 else ("away" if delta < 0 else "flat"),
    }


def clv_first_seen(first_seen, odds, side_abbr, home_abbr, away_abbr, bet_type=None):
    """Line movement toward a pick measured FROM OUR FIRST CAPTURE, or None.

    `first_seen` is the store's `odds_first_seen` snapshot: BOTH moneylines as
    they read the first time the game carried a scored standout and a price for
    that standout's side (generate_insights._first_seen_snapshot). `odds` is the
    sticky block, whose current prices are the last ones published before
    kickoff -- the close.

    The anchor price is read for the side ACTUALLY GRADED, from the snapshot of
    both sides. That is deliberately not the anchor tools/clv_first_seen_backfill
    used: it kept only the standout side's price at the anchoring moment, so a
    standout that flipped sides between that moment and grading compared one
    side's anchor with the other side's close.

    Same gates and the same return shape as clv() -- with `baseline` set to
    first_seen and `anchored_at` naming when the anchor was captured -- and
    None for anything unmeasurable, which is excluded from aggregates rather
    than counted as zero movement."""
    if not first_seen or not odds or not side_abbr:
        return None
    if bet_type is not None and bet_type not in PRICED_MARKETS:
        return None
    anchor = for_side(first_seen, side_abbr, home_abbr, away_abbr)
    close = for_side(odds, side_abbr, home_abbr, away_abbr)
    out = _movement(anchor, close, BASELINE_FIRST_SEEN)
    if out is not None:
        out["anchored_at"] = first_seen.get("captured_at")
    return out


def spread_move(odds):
    """How far the SPREAD moved, home-relative, or None.

    Display only. Nothing here predicts margin, and the moneyline lean does
    not transfer to a spread -- "does Notre Dame win" and "does Notre Dame
    cover -27.5" are different questions, and this model has only ever been
    calibrated against the first.

    SIGN: ESPN's line is home-relative and NEGATIVE when the home side lays
    points (ILL @ OSU reads home_line -27.5). That is the OPPOSITE of
    nflverse's `spread_line`, which is positive when the home team is
    favoured, and nfl_odds_backtest reads the nflverse one. Two conventions,
    both live in this repo; conflating them silently inverts every number
    built on top."""
    if not odds:
        return None
    op, cl = odds.get("spread_open"), odds.get("spread_close")
    if op is None or cl is None:
        return None
    return {"open": op, "close": cl, "move": round(cl - op, 2),
            "display": "{:+g} → {:+g}".format(op, cl)}


def favored_line(line, home_abbr, away_abbr):
    """A home-relative spread said the way a reader says it: "TB -1.5".

    ESPN's pointSpread cells are home-relative (negative = home lays points),
    which is why the card used to print "line -1.5 → +1.5" for MIN @ TB on
    2026-09-25 -- a line where the FAVOURITE CHANGED SIDES, readable only if
    you already knew the sign convention. Naming the favoured team removes the
    convention from the reader's side of the screen. 0 is a pick'em; None
    stays None."""
    if line is None:
        return None
    if line < 0:
        return "{} {:g}".format(home_abbr, line)
    if line > 0:
        return "{} {:g}".format(away_abbr, -line)
    return "pick'em"
