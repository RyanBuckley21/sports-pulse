"""Fetcher for NFL data via nflverse's versioned CSV releases (CC BY 4.0).

Two sources, both plain CSV over `requests` -- no nflreadpy/nfl_data_py
dependency (nfl_data_py is archived as of Sept 2025; nflreadpy pulls in
polars, and this project's dependency footprint is deliberately just
requests + PyYAML, matching fetchers/mlb.py's own style):

  * Schedules -- nflverse/nfldata's `data/games.csv`, fetched from
    raw.githubusercontent.com (a plain git blob, not a GitHub Release asset,
    so it needs no redirect-following). One row per game, seasons
    1999-present, future weeks included with blank scores. Carries
    home_rest/away_rest directly -- no derivation needed, unlike MLB's OPS
    windows. LIVE-VERIFIED against the real 2025 season while building this
    fetcher (see the PR description).
  * Team weekly stats, player weekly stats, and injuries -- nflverse-data's
    `stats_team`, `stats_player` and `injuries` GitHub Releases, one CSV per
    season each (`stats_team_week_{season}.csv`,
    `stats_player_week_{season}.csv`, `injuries_{season}.csv`). URL
    construction verified against nflreadr's own R source
    (github.com/nflverse/nflreadr/R/load_stats.R, load_injuries.R) and
    live-fetched against the real 2025 season while building this fetcher --
    also see the PR description for the exact columns confirmed.

Attribution: this data is nflverse's, released under CC BY 4.0. The site's
credits/footer needs a visible "NFL data via nflverse (CC BY 4.0)" line
before this fetcher's output ships to production -- not added here, since
that is a site-wide presentation change outside this module's job.

This module feeds TWO independent pipelines, and the split is deliberate --
they share these HTTP helpers and nothing else:

  * build_game_entities() -> generate_insights.GAME_BUILDERS. Scored Game
    entities for the MONEYLINE market: weights, thresholds, graded picks, the
    ledger. See nfl_signals.py.
  * fetch() -> generate_stats.SPORT_FETCHERS. The "Who's Hot" leaderboard:
    players ranked by raw production over a trailing window. No weights, no
    thresholds-as-conviction, nothing graded, nothing written to a ledger.

Neither calls into the other, and a change to one market's weights cannot
move a leaderboard (or vice versa). See the "Who's Hot" section header at the
bottom of this file for the full boundary note.

Still out of scope here: CFB, and every NFL bet type other than moneyline.
"""

import csv
import email.utils
import datetime
import io
import math

import pulse
import espn_odds
import slate_clock

import requests

REQUEST_TIMEOUT = 20

# A plain git blob (not a Release asset) -- raw.githubusercontent.com serves
# it directly, one fetch covers every season on file.
NFLDATA_SCHEDULES_URL = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"
# Release assets: one CSV per season, generated from that season's completed
# games -- see _get_csv's 404-as-[] handling for a season with none yet.
NFLVERSE_RELEASES = "https://github.com/nflverse/nflverse-data/releases/download"

# HOW FAR AHEAD A SLATE REACHES. Same reason fetchers/cfb uses seven and
# fetchers/epl three: the NFL week runs Thursday to Monday, so a one-date slate
# leaves the Games tab empty most of the week. Measured on the real 2026
# opening week: Wed 0, Thu 1, Fri 0, Sat 0, Sun 13, Mon 1. Seven days always
# shows the week ahead, which is the slate a reader wants on a Tuesday.
FIXTURE_WINDOW_DAYS = 7

# Completed games a team needs THIS season before its own points margin is
# usable as a fallback signal. Five, and NOT the three CFB uses -- the number
# was measured for each sport separately. Walk-forward over 2002-2025, hit rate
# in weeks 1-5 at threshold 50: a floor of 3 hands off in week 4 and scores
# 63.7%; a floor of 5 hands off in week 6 and scores 65.1%, with weeks 6+
# unchanged at 71.4%. Week 6 is also where the measured crossover between last
# season's margin and this season's actually sits. See nfl_signals._FALLBACK_TIERS.
SEASON_MARGIN_MIN_GAMES = 5

# Games a team must have played LAST season before its margin is usable as the
# cold-start signal. Eight is half a season -- enough for a per-game average to
# mean something, and it excludes a team whose prior season was truncated in
# the source data rather than letting four games stand in for seventeen.
PRIOR_SEASON_MIN_GAMES = 8


def _team_stats_url(season):
    return "{}/stats_team/stats_team_week_{}.csv".format(NFLVERSE_RELEASES, season)


def _injuries_url(season):
    return "{}/injuries/injuries_{}.csv".format(NFLVERSE_RELEASES, season)


def _rosters_url(season):
    """One row per (player, week): the club's roster with each man's status.
    Read for quarterbacks on a reserve list only -- see get_qb_reserve."""
    return "{}/weekly_rosters/roster_weekly_{}.csv".format(NFLVERSE_RELEASES, season)


def _player_stats_url(season):
    """One row per (player, game) for a whole season -- the Who's Hot
    leaderboard's only data source. Same release/naming convention as the
    team file above, just the player summary level."""
    return "{}/stats_player/stats_player_week_{}.csv".format(NFLVERSE_RELEASES, season)


def _num(v):
    """CSV values arrive as strings (or '' for blank/unplayed); this is the
    one place that turns them into floats, or None for anything that isn't
    one -- never a bare 0.0 standing in for "missing"."""
    try:
        if v is None or v == "":
            return None
        return float(v)
    except (TypeError, ValueError):
        return None


def _get_csv(session, url, required=True, times=None, name=None):
    """GET a CSV over plain requests, parsed via csv.DictReader.

    Returns [] (not an error) for a 404 when `required=False` -- the one
    genuinely expected shape of "missing" this fetcher has to tolerate: a
    season with no completed weeks yet has no stats_team/injuries release
    file at all (the file is GENERATED from completed games), which is a
    normal early-season or preseason state, not a fetch failure. The
    schedules fetch never expects this (games.csv always exists) and stays
    required=True, matching fetchers/mlb.py's convention of raising on a
    genuinely unexpected response rather than degrading silently.

    `times`, when a dict is passed, gets {name: when} for the note a card
    prints when two sources disagree: "updated" with the file's own
    Last-Modified, or "read" with this moment where the host sends none
    (raw.githubusercontent.com, so the schedule)."""
    resp = session.get(url, timeout=REQUEST_TIMEOUT)
    if resp.status_code == 404 and not required:
        return []
    resp.raise_for_status()
    if times is not None:
        times[name] = _file_time(resp)
    return list(csv.DictReader(io.StringIO(resp.text)))


def _file_time(resp):
    stamp = (getattr(resp, "headers", None) or {}).get("Last-Modified")
    try:
        return "updated " + slate_clock.eastern_stamp(email.utils.parsedate_to_datetime(stamp))
    except (TypeError, ValueError):
        return "read " + slate_clock.eastern_stamp(datetime.datetime.now(datetime.timezone.utc))


# AN EMPTY FILE IS NOT GOOD NEWS (2026-12-22, found by the owner's reviewer).
# A roster that could not be reached held its games back, but the same file
# answering 404, or 200 with nothing in it, came back from _get_csv as [] and
# was read as "nobody is hurt": Maye's absence vanished and New England went
# from 48.94% to 60.52%, changing the pick, with no warning on the card. The
# injury report had the same hole. So the live builder asks each file whether
# it covers the weeks already PLAYED, and treats one that does not exactly like
# one that failed. What a real file looks like, over the 5,724 regular-season
# club-weeks of 2016-2026:
#
#   roster          every club has a quarterback in every week: 0 missing
#   injury report   0 weeks with no rows at all; 7 club-weeks with none for
#                   that club, 126 with nobody given a game status
#
# So a week with no rows from ANYONE is a broken report, a club with none in a
# week others have is a club with nobody hurt, and a club with no quarterback on
# the roster is always a broken roster. Before a season's first finished game
# there is nothing to cover, and an empty file is what it should be.
#
# WHAT A LOST FILE HIDES decides who is held back (full data against the same
# weeks without it, by whether the usual starter played the last game):
#
#                                       played it (4,644)   missed it (728)
#   injury report, before statuses are out        0               151
#   injury report, by game day                  119               109
#   roster, by game day                          49        all flagged already
#
#   * He MISSED the last game: unverified at once. Nothing left says whether he
#     is still out.
#   * He PLAYED it: nothing has been lost until this week's statuses are due.
#     From the day before kickoff a missing report hides a ruled-out starter in
#     2.6% of clubs, one game in 20, and those are the games where the price
#     has moved and the model has not. Then every game is held.
#   * The roster alone hides 1.1% there, once the official report is in hand. The
#     card says the file is missing and the game stays eligible.
#
# A FILE THAT STOPPED UPDATING looks like an ordinary Tuesday: last week's rows
# and none for this one. So on the day of a Saturday, Sunday or Monday game at
# least one of its two clubs must have a status in the file. In 2,064 of 2,065
# such games of 2016-2024 one did by that morning (rows dated by the file's own
# date_modified, taking the 17:01 UTC rewrite as the last before a 10:00 run).
# Not asked of a Thursday game: its statuses come out the evening before and
# reach the file that afternoon, so 58 of 149 had none in the morning.
#
# In the playoffs the report is patchier (7 of 122 games in weeks with no rows
# at all), so only the regular season is used to call the file broken.
_REPORT_COLUMNS = ("team", "week", "gsis_id", "report_status", "practice_status")


def _played_weeks(schedule_rows, before_week, team=None):
    """Weeks before `before_week` with a finished game: the league's in the
    regular season, or `team`'s own, playoffs included."""
    return {_row_week(r) for r in schedule_rows
            if (team or r.get("game_type") == "REG") and r.get("home_score") not in (None, "")
            and (_row_week(r) or before_week) < before_week
            and team in (None, r.get("home_team"), r.get("away_team"))}


def _believable(rows, name, schedule_rows, week, times, columns=("team", "week"), lag=0):
    """`rows`, or None when the file does not cover the last week played (less
    `lag` weeks): it failed (None), was not there, was empty, was not the file
    we read, or stops short. `times[name]` then says which, for the card."""
    played = _played_weeks(schedule_rows, week)
    due = max(played) - lag if played else 0
    if rows is None:
        times[name] = "unavailable"
        return None
    if due < 1:
        return rows
    if not rows:
        times[name] = "empty" if name in times else "unavailable"
    elif any(c not in rows[0] for c in columns):
        times[name] = "unreadable"
    else:
        reach = max((_row_week(r) or 0 for r in rows), default=0)
        if any(due <= (_row_week(r) or 0) <= week for r in rows):
            return rows
        times[name] = "ends at week {}".format(reach)
    return None


def _warn_missing(name, times, effect):
    print("::warning::nfl: {} {} -- {}".format(name, times.get(name) or "unavailable", effect))


def season_for_date(game_date):
    """nflverse's season convention: a season is named for the year it
    STARTS in. The regular season runs Sept-Dec and the playoffs run into
    Jan/Feb of the following calendar year (the 2025 season's Super Bowl was
    played 2026-02-08, still season "2025"), so a Jan/Feb date belongs to
    the PRIOR year's season. March-August (the offseason) resolves to the
    season about to start that autumn, so a preseason or backtest date in
    that range still finds the right schedule, even if it's mostly future
    rows."""
    d = datetime.date.fromisoformat(game_date) if isinstance(game_date, str) else game_date
    return d.year if d.month >= 3 else d.year - 1


def resolved_season(config):
    """The NFL season this run is about, from config if pinned and derived if
    not -- the SINGLE answer, used by fetch() and by generate_stats'
    `competition` label alike.

    `season` used to be a required config key, which is a standing annual trap:
    leave it at last year and every August the boards publish LAST season's
    leaders as if they were current, with nothing failing and nothing to notice.
    season_for_date already encodes nflverse's convention (a season is named for
    the year it starts; March-August resolves to the one about to begin), so the
    right value is derivable and does not need remembering.

    A pinned `season:` still wins, which is what a backtest or a replay needs.
    """
    pinned = (config.get("nfl") or {}).get("season")
    return pinned or season_for_date(slate_clock.eastern_date())


def get_schedule(session, season=None):
    """Every row of nflverse/nfldata's games.csv, optionally filtered to one
    season. One fetch covers 1999-present (including future, unplayed
    weeks), so a caller needing several seasons -- a rolling team-form
    window spanning a season boundary, a future backtest -- should fetch
    once and filter client-side rather than re-fetching per season."""
    rows = _get_csv(session, NFLDATA_SCHEDULES_URL)
    if season is None:
        return rows
    season_s = str(season)
    return [r for r in rows if r.get("season") == season_s]


def get_games_on_date(session, game_date):
    """Every scheduled game whose `gameday` is exactly `game_date`
    (YYYY-MM-DD) -- the NFL equivalent of MLB's one-date schedule call,
    except NFL's slate is weekly (mostly Sunday, plus Thursday/Monday/an
    occasional Saturday late in the season), so most calendar dates return
    []."""
    season = season_for_date(game_date)
    return [r for r in get_schedule(session, season) if r.get("gameday") == game_date]


def get_team_stats(session, season, times=None):
    """Every (team, week) row of that season's nflfastR-derived team stats
    (EPA/play, turnovers, etc. -- see build_team_form), or [] if the season
    has no completed weeks yet."""
    return _get_csv(session, _team_stats_url(season), required=False, times=times, name="team statistics")


def get_injuries(session, season, times=None):
    """Every (player, week) injury-report row for that season (practice
    participation + game status), or [] if none published yet."""
    return _get_csv(session, _injuries_url(season), required=False, times=times, name="injury report")


# The first season whose roster statuses can be read as of the week they name.
# Before it nflverse wrote a man's later status back over earlier weeks: 47
# quarterbacks are "RES" in weeks of 2010 that they STARTED, and 18 to 37 a
# season to 2015. From 2016 to 2026 there are 6 in all.
RESERVE_FIRST_SEASON = 2016


def get_qb_reserve(session, season, times=None):
    """Every quarterback's weekly roster row for that season (team, week,
    status), or [] before RESERVE_FIRST_SEASON or when none is published.

    WHY THE INJURY REPORT IS NOT ENOUGH. A player on injured reserve leaves
    it: 43 of 556 quarterback-weeks on reserve in 2022-2025 were also on that
    week's report. The longest absences were the ones the rule could not see.

    ~12MB a season, one request. Raises like every other fetch here; the
    live builder catches it, because this file is a refinement and the slate
    is not worth losing over it."""
    if int(season) < RESERVE_FIRST_SEASON:
        return []
    return [r for r in _get_csv(session, _rosters_url(season), required=False, times=times, name="roster")
            if r.get("position") == "QB"]


def get_player_stats(session, season, times=None):
    """Every (player, game) stat row for that season, or [] if the season has
    no completed games yet. One fetch (~8MB for a full season, ~19k rows)
    covers every player and every week -- see the Who's Hot section below for
    why that single bulk file removes the candidate-pool seeding MLB needs."""
    return _get_csv(session, _player_stats_url(season), required=False, times=times, name="player statistics")


# --------------------------------------------------------------------------- #
# Team form -- season-to-date, point-in-time (only weeks strictly before the
# game being scored), from the two fetched tables above.
# --------------------------------------------------------------------------- #

def build_team_form(team_stats_rows, upto_week):
    """Season-to-date per-game form for every team appearing in
    `team_stats_rows`, using only weeks STRICTLY BEFORE `upto_week` -- the
    same point-in-time discipline fetchers/mlb.py's byDateRange calls
    enforce (a team's form ahead of week W must never include week W's own
    result). Returns {team: {off_epa, def_epa_allowed, turnover_diff,
    games}}; a team absent from the return (or with a None field) has no
    qualifying games yet -- most commonly, every team in week 1.

    def_epa_allowed is not a column nflverse publishes -- team-level rows are
    attributed to the team that produced them (an offense's EPA is THAT
    team's passing_epa/rushing_epa), so a team's defensive efficiency has to
    be read off the OPPONENT's offensive row for the same game -- `team` and
    `opponent_team` share a `game_id`/week, which makes this a same-table
    lookup rather than a second fetch. This is a real derived signal from two
    already-fetched real numbers, not an invented one.

    passing_epa/rushing_epa are PER-GAME TOTALS, not per-play rates (verified
    live: a real IND week-9 row carried passing_epa -16.26 over 50 attempts)
    -- so both off_epa and def_epa_allowed are computed here as SUM(epa) /
    SUM(plays) across the qualifying weeks (attempts + carries), a
    volume-weighted per-play rate, not an average of per-game totals or an
    average of per-game rates. Getting this wrong would silently mismatch
    nfl_signals.py's off_epa_gap/def_epa_gap scales, which are sized for a
    genuine per-play EPA range (~+/-0.15); a few games' worth of raw totals
    would saturate that tanh on nearly every game.

    v1 applies NO shrinkage/stabilization toward a league baseline (unlike
    fetchers/mlb.py's shrink()/bullpen_prior(), whose constants were measured
    against months of this repo's own production data). Doing that here
    would mean guessing a k the same way the config weights were told not to
    be guessed -- it's a backtest-measured decision, deferred with the rest
    of calibration."""
    by_team_week = {}
    for row in team_stats_rows:
        if row.get("season_type") != "REG":
            continue
        try:
            week = int(row["week"])
        except (TypeError, ValueError, KeyError):
            continue
        if week >= upto_week:
            continue
        by_team_week.setdefault(row.get("team"), {})[week] = row

    def _plays(row):
        return (_num(row.get("attempts")) or 0.0) + (_num(row.get("carries")) or 0.0)

    def _epa_total(row):
        return (_num(row.get("passing_epa")) or 0.0) + (_num(row.get("rushing_epa")) or 0.0)

    out = {}
    for team, weeks in by_team_week.items():
        n = len(weeks)
        if not n:
            continue
        off_epa_sum = sum(_epa_total(r) for r in weeks.values())
        off_plays_sum = sum(_plays(r) for r in weeks.values())

        def_epa_sum = def_plays_sum = 0.0
        turnover_vals = []
        for wk, row in weeks.items():
            opp_row = by_team_week.get(row.get("opponent_team"), {}).get(wk)
            if opp_row is not None:
                def_epa_sum += _epa_total(opp_row)
                def_plays_sum += _plays(opp_row)
            # Takeaways: interceptions this defense made + fumbles it
            # recovered from the opponent. Giveaways: interceptions this
            # offense threw + fumbles it lost -- fumbles_lost_total is the
            # pre-summed column (sack/rushing/receiving fumbles lost
            # combined), used directly rather than re-summed here.
            takeaways = (_num(row.get("def_interceptions")) or 0.0) + (_num(row.get("fumble_recovery_opp")) or 0.0)
            giveaways = (_num(row.get("passing_interceptions")) or 0.0) + (_num(row.get("fumbles_lost_total")) or 0.0)
            turnover_vals.append(takeaways - giveaways)
        out[team] = {
            "off_epa": round(off_epa_sum / off_plays_sum, 4) if off_plays_sum else None,
            "def_epa_allowed": round(def_epa_sum / def_plays_sum, 4) if def_plays_sum else None,
            "turnover_diff": round(sum(turnover_vals) / len(turnover_vals), 4) if turnover_vals else None,
            "games": n,
        }
    return out


def matchup_is_cold(form, home_team, away_team):
    """Whether this matchup has no usable in-season form -- the test that
    decides whether the cold-start fallback is needed.

    BOTH SIDES, because every weighted signal is a PAIR: nfl_signals pairs home
    against away, so one club missing makes the signal None just as surely as
    both missing. A game where only one club has played scores on nothing, and
    calling that "warm" is what left sixteen games at zero on 2026-09-10.

    Module-level rather than a closure so it can be tested without a network
    round trip -- see tools/verify/test_nfl.py."""
    return not (form.get(home_team) and form.get(away_team))


def _slate_week_key(row):
    """Sort key identifying which week a schedule row belongs to, for
    slate_clock.first_week. None when the row carries no usable week.

    A plain int, because nflverse numbers the postseason straight on from the
    regular season (WC 19, DIV 20, CON 21, SB 22) -- so unlike CFB, whose bowls
    restart at week 1, no season-type term is needed to keep the order right."""
    try:
        return int(row["week"])
    except (TypeError, ValueError, KeyError):
        return None


def build_scoring_margins(schedule_rows, upto_week, min_games=0):
    """Season-to-date average point differential per team, from completed
    (scored) games strictly before `upto_week` -- straight off the
    schedule's own away_score/home_score, independent of team_stats
    entirely (a team could in principle have a scoring-margin reading with
    no team_stats row at all, though in practice the two sources agree on
    which games are complete).

    `min_games` defaults to 0, the unfiltered behaviour this has always had and
    what `context` and nfl_backtest still want. The FALLBACK path passes
    SEASON_MARGIN_MIN_GAMES -- see nfl_signals.SIGNAL_SPECS for why the floored
    and unfloored versions are deliberately two different numbers."""
    totals = {}
    for row in schedule_rows:
        if row.get("game_type") != "REG":
            continue
        try:
            week = int(row["week"])
        except (TypeError, ValueError, KeyError):
            continue
        if week >= upto_week:
            continue
        a_score, h_score = _num(row.get("away_score")), _num(row.get("home_score"))
        if a_score is None or h_score is None:
            continue
        totals.setdefault(row["away_team"], []).append(a_score - h_score)
        totals.setdefault(row["home_team"], []).append(h_score - a_score)
    return {team: round(sum(vals) / len(vals), 3) for team, vals in totals.items()
            if len(vals) >= min_games}


def build_prior_season_margin(prior_schedule_rows, min_games=PRIOR_SEASON_MIN_GAMES):
    """{team: last season's points margin per game}, regular season only.

    WHY: week 1 has no in-season data of any kind, and nflverse publishes a
    season's stats_team release only once that season has games -- so the whole
    of week 1 scored "No clear lean" every year, on the weekend the tab most
    needs to say something. This is the one real published number available
    before a snap.

    IT IS REAL BUT MODEST. Measured walk-forward over 2002-2025, the prior-season
    margin gap correlates with the eventual points margin at r=+0.27 in week 1
    (95% CI [+0.17, +0.36], 2,000 stdlib resamples, fixed seed), and picking the
    side it favours won 66.2% of week-1 games outright at threshold 50. That is
    well below the same measurement for college football (+0.46, 67.7%), which
    is what a far more compressed league should look like -- read it as "better
    than nothing and honestly scored", not as an edge.

    KEYLESS: the prior season's rows are already in the games.csv this fetcher
    fetches, so this costs no extra request at all.

    Reuses build_scoring_margins with no week ceiling -- "before week 999" is
    the whole regular season, and sharing it means the cold-start margin and the
    in-season one cannot drift on what counts as a game."""
    return build_scoring_margins(prior_schedule_rows, upto_week=999, min_games=min_games)


# --------------------------------------------------------------------------- #
# Teams tab -- built from the SCHEDULE alone.
# --------------------------------------------------------------------------- #

def build_schedule_form(schedule_rows, before_date, window=3):
    """Per-club form from COMPLETED SCHEDULE ROWS ALONE, mirroring
    fetchers/cfb.build_schedule_form.

    Deliberately separate from build_team_form, which is the nflverse
    team_stats/EPA path. This one needs no release asset at all -- games.csv is
    already fetched for the slate -- and it exists because the Teams tab needs
    a number on every run, including week 1 and every week before nflverse
    publishes that season's stats. A tab that renders only once a third party
    cuts a release is not a tab.

    It is NOT a substitute for the scored model and does not feed it: points
    scored and allowed are cruder than EPA, which is exactly why EPA carries the
    weights. Nothing here reaches nfl_signals.

    `before_date` of None means the whole (prior) season; a date means
    point-in-time, the same discipline as everywhere else in this repo.
    Regular season only -- a playoff run is a different competitive context and
    would flatter the teams that made it.
    """
    hist = {}
    for row in schedule_rows or []:
        if row.get("game_type") != "REG":
            continue
        date = row.get("gameday")
        if not date or (before_date and date >= before_date):
            continue
        hp, ap = _num(row.get("home_score")), _num(row.get("away_score"))
        if hp is None or ap is None:
            continue
        for team, pf, pa in ((row["home_team"], hp, ap), (row["away_team"], ap, hp)):
            hist.setdefault(team, []).append({"pf": pf, "pa": pa, "date": date, "won": pf > pa})
    form = {}
    for team, past in hist.items():
        past.sort(key=lambda p: p["date"])
        n = len(past)
        recent = past[-window:]
        form[team] = {
            "played": n,
            "pf_pg": sum(p["pf"] for p in past) / n,
            "pa_pg": sum(p["pa"] for p in past) / n,
            "margin_pg": sum(p["pf"] - p["pa"] for p in past) / n,
            "wins": sum(1 for p in past if p["won"]),
            "losses": sum(1 for p in past if not p["won"]),
            "form_string": "".join("W" if p["won"] else "L" for p in recent),
        }
    return form


def _nfl_team_pulse(form, cfg):
    """Deterministic 0-100 notability score for ONE club, the same shape
    fetchers/cfb._cfb_team_pulse and fetchers/mlb._team_pulse use: each
    component tanh-squashed against a league-average `base` by a `scale` that
    reads as a meaningful move, renormalized over whichever have data.

    Direction is intrinsic and lives here, not in config -- more points scored
    is good, FEWER allowed is good.

    Returns None below the sample floor. NFL's floor is the harshest in this
    repo relative to season length: three of seventeen games is a sixth of a
    season, and a single blowout moves a three-game average further here than
    anywhere else. A club with fewer gets no pulse rather than a number that
    would look measured."""
    if not cfg or not form:
        return None
    if (form.get("played") or 0) < cfg.get("min_games", 3):
        return None
    terms = []
    for key, metric, favors_high in (("offense", "pf_pg", True), ("defense", "pa_pg", False)):
        block = cfg.get(key) or {}
        value = form.get(metric)
        if value is None or not block.get("scale"):
            continue
        delta = (value - block["base"]) if favors_high else (block["base"] - value)
        terms.append((math.tanh(delta / block["scale"]), block.get("weight", 0.5)))
    if not terms:
        return None
    total_w = sum(w for _, w in terms) or 1.0
    lean = sum(t * w for t, w in terms) / total_w
    return pulse.pulse(max(0, min(100, int(math.floor(50 + 50 * lean * 1.0 + 0.5)))))


def _stale_pulse(p, prior_season):
    """A pulse computed from LAST season, marked as such.

    A separate `qualifier` rather than a changed `label`, for the reason
    fetchers/cfb._stale_pulse records: insights.js keys the band COLOUR off the
    label word, so folding a season into it would silently grey out every one
    of these cards."""
    if not p or not prior_season:
        return p
    return {**p, "qualifier": "{} season".format(prior_season)}


def build_nfl_team_entities(config, form, slate_teams, prior_form=None, prior_season=None):
    """One Team card per club ON THIS SLATE, mirroring cfb/mlb/epl.

    `prior_form` is last season's form, used only for a club with nothing this
    season -- which in week 1 is every club, and would otherwise be an empty
    Teams tab through the opening month. Same fallback discipline the scored
    signals use: one window or the other, never blended, and every row built
    that way is LABELLED with the season it came from.
    """
    cfg = ((config.get("team_pulse") or {}).get("nfl") or {})
    if not cfg:
        return []
    prior_form = prior_form or {}
    out = []
    for team in slate_teams:
        f = form.get(team)
        stale = False
        if not f:
            f = prior_form.get(team)
            stale = bool(f)
        if not f:
            continue
        ref = _team_ref(team)
        suffix = " ({})".format(prior_season) if stale and prior_season else ""
        off_base = ((cfg.get("offense") or {}).get("base"))
        def_base = ((cfg.get("defense") or {}).get("base"))
        signals = [
            {"label": "Points scored / game" + suffix, "value": "%.1f" % f["pf_pg"],
             "tone": "pos" if (off_base is None or f["pf_pg"] >= off_base) else "neg"},
            {"label": "Points allowed / game" + suffix, "value": "%.1f" % f["pa_pg"],
             "tone": "pos" if (def_base is None or f["pa_pg"] <= def_base) else "neg"},
            {"label": "Record" + suffix, "value": "%d-%d" % (f["wins"], f["losses"]),
             "tone": "pos" if f["wins"] >= f["losses"] else "neg"},
        ]
        if f.get("form_string"):
            signals.append({"label": "Last %d" % len(f["form_string"]) + suffix,
                            "value": f["form_string"], "tone": "pos"})
        p = _nfl_team_pulse(f, cfg)
        out.append({
            "id": team, "sport": "nfl", "abbr": ref.get("abbr"), "name": ref.get("name") or team,
            "team_color": ref.get("color"),
            "pulse": _stale_pulse(p, prior_season) if stale else p,
            "signals": signals,
        })
    out.sort(key=lambda e: (-((e.get("pulse") or {}).get("score") or 0), e.get("abbr") or ""))
    return out


# --------------------------------------------------------------------------- #
# QB availability -- the NFL analog of MLB's probable-starter-out override.
# --------------------------------------------------------------------------- #

def _row_week(row):
    try:
        return int(row["week"])
    except (TypeError, ValueError, KeyError):
        return None


def _qb_starts(schedule_rows, team, before_week):
    """[(week, qb_id, qb_name)] of this team's regular-season starts strictly
    before `before_week`, oldest first. nflverse fills the starter columns in
    for upcoming games too (seen 2026-12-22, a week ahead), but a finished
    game's are filled in with hindsight, so the game being predicted is never
    read: a backtest that did would be reading the answer. Pass rows that have
    been through correct_starters; a few of those columns are wrong."""
    starts = []
    for row in schedule_rows:
        week = _row_week(row)
        if row.get("game_type") != "REG" or week is None or week >= before_week:
            continue
        for side in ("away", "home"):
            if row.get(side + "_team") != team:
                continue
            if row.get(side + "_qb_conflict"):
                starts.append((week, None, None))      # played, by nobody knows whom
            elif row.get(side + "_qb_id"):
                starts.append((week, row[side + "_qb_id"], row.get(side + "_qb_name")))
            break
    return sorted(starts, key=lambda t: t[0])


# THE SCHEDULE'S STARTER IS SOMETIMES A MAN WHO NEVER PLAYED (2026-12-22). For
# 2026_15_JAX_HOU it names Trevor Lawrence, ruled out with a concussion; Quinn
# Ewers took all 69 snaps. These rows are not corrected later: Seattle's say
# Drew Lock for weeks 3 to 6, which Sam Darnold played. Checked against the
# first quarterback to drop back in nflverse's play-by-play, regular season:
#
#              team-games   schedule wrong   fixed below   broken below
#   2015-2023      4,565          19               5              0
#   2024             544          37              33              0
#   2025             544           8               7              0
#   2026 (wk 15)     446          14              14              0
#
# So a named man with no dropback in that game is replaced by the club's
# leading passer in it. The 19 left alone are games where both men threw, and
# this file cannot say who went first.
#
# WHY IT MATTERS HERE: qb_status asks who started last. Read as written, the
# schedule says Lawrence played in week 15, so for week 16 his "Out" no longer
# stands and the card would have projected him to start. With it corrected, the
# card names the right man in 94.1% of 5,170 team-games of 2016-2026, and
# NOBODY the rule below rules out has started: 0 of 506.
#
# WHEN THE STATISTICS ARE NOT THERE (2026-12-22, reported by the owner's
# reviewer on this very game: without week 15's rows the card went back to
# Lawrence, lost its warning, and moved Dallas from 66.84% to 55.76%). Missing
# evidence was being read as proof that he played. The rows that can settle a
# game are missing on any morning nflverse posts the schedule first, so:
#
#   * A game counts as settled only when its player rows add up to the club's
#     own attempts in the team file. They do in 5,968 of 5,968 team-games of
#     2016-2026, so a half-published week is seen for what it is.
#   * Where it is not settled, and the schedule names a man who was documented
#     absent that week (Out or Doubtful on the report, inactive or on reserve on
#     the roster), the schedule is NOT believed: nobody is named. It has named
#     such a man 22 times since 2016 and he sat out all 22. Everyone else it
#     names stands; those rows are wrong 37 times in 5,862 (0.6%), and nothing
#     in hand can tell which.
#
# Replayed over 5,470 team-weeks of 2016-2026 with the last game's statistics
# removed and this week's statuses not out yet: the quarterback flag the models
# read then differs from the full data's 3 times, against 9 when the schedule is
# believed. (The 3 are men named wrongly with no absence on record.)
#
# THAT IS NOT THE SAME AS KNOWING. Of the 13 such cases since played, the absent
# man missed the next game 7 times and came back 6. So no probability is
# adjusted, because 13 games support no number. The model gives its own answer
# for the last documented state, qb_status marks it `doubt` until this week's
# official report settles it, and _reliability shows the model's answer both
# ways and holds the game back from every bet list.
#
# It is a repair to a false fact, not a better forecast. It moves the win
# model's inputs in 10 of 3,106 games of 2015-2026, and its log loss there by
# +0.0004 [-0.0001, +0.0009]: slightly worse, on ten games.
def get_qb_games(session, season, team_stats, times=None):
    """{(week, team): {player_id: (name, dropbacks)}} for every quarterback who
    threw or was sacked, for the games whose player rows are COMPLETE: their
    attempts add up to the club's in `team_stats`. A game with no team row, or
    with rows still to come, is left out, never half read."""
    out, thrown = {}, {}
    for row in get_player_stats(session, season, times):
        key = (_row_week(row), row.get("team"))
        attempts = _num(row.get("attempts")) or 0
        thrown[key] = thrown.get(key, 0) + attempts
        dropbacks = attempts + (_num(row.get("sacks_suffered")) or 0)
        if row.get("position") == "QB" and dropbacks > 0:
            out.setdefault(key, {})[row.get("player_id")] = (
                row.get("player_display_name") or row.get("player_name"), dropbacks)
    whole = {(_row_week(r), r.get("team")): _num(r.get("attempts")) for r in team_stats or []}
    return {k: v for k, v in out.items() if k in whole and whole[k] == thrown[k]}


# What says a man was absent from a game ALREADY PLAYED, for a schedule row that
# names him. Of the 22 since 2016: Out 8, Doubtful 4, and 10 found only on the
# roster (6 on reserve, 4 inactive). Questionable alone is not one: 143 played.
_ABSENT_REPORT, _ABSENT_ROSTER = ("Out", "Doubtful"), ("INA", "RES")


def _documented_absence(injury_rows, reserve_rows, qb, team, week):
    """Why the record says this man did not play in `week`, or None."""
    report = (_qb_rows(injury_rows, qb, team).get(week) or {}).get("report_status")
    if report in _ABSENT_REPORT:
        return "{} on that week's injury report".format(report)
    roster = (_qb_rows(reserve_rows, qb, team).get(week) or {}).get("status")
    if roster in _ABSENT_ROSTER:
        return "inactive on that week's roster" if roster == "INA" else "on the reserve list that week"
    return None


def correct_starters(schedule_rows, qb_games, injury_rows=(), reserve_rows=(), unread=()):
    """One season's schedule with those rows put right; the rows passed in are
    not changed. Where `qb_games` cannot settle a game, the schedule's word
    stands unless the man it names was documented absent: then the row names
    nobody and carries `<side>_qb_conflict`, saying what disagreed. An unplayed
    game is never a conflict; its report is about whether he WILL play.

    `unread` holds the clubs whose injury report or roster could not be read.
    With the statistics gone too, nothing would show that the named man was
    absent, so the row names nobody there either (`why` None)."""
    out = []
    for row in schedule_rows:
        for side in ("away", "home"):
            qb, team, week = row.get(side + "_qb_id"), row.get(side + "_team"), _row_week(row)
            if not qb:
                continue
            played = qb_games.get((week, team)) or {}
            if played:
                if qb not in played:
                    qb = max(played, key=lambda i: (played[i][1], i))
                    row = dict(row, **{side + "_qb_id": qb, side + "_qb_name": played[qb][0]})
            elif row.get("home_score") not in (None, ""):
                why = _documented_absence(injury_rows, reserve_rows, qb, team, week)
                if why or team in unread:
                    row = dict(row, **{side + "_qb_id": "", side + "_qb_name": "", side + "_qb_conflict": {
                        "week": week, "id": qb, "name": row.get(side + "_qb_name"), "why": why}})
        out.append(row)
    return out


def get_starting_qb(schedule_rows, team, before_week):
    """The LAST man to start for this team before `before_week`: (qb_id,
    qb_name), or (None, None) if it has not played this season.

    Not the same as the team's starter -- after one missed game this is the
    backup, and in the playoffs it is whoever played while the starter rested.
    qb_status decides that; this is the fallback inside it."""
    starts = _qb_starts(schedule_rows, team, before_week)
    return (starts[-1][1], starts[-1][2]) if starts else (None, None)


# WHOSE ABSENCE COUNTS, AND FOR HOW LONG (2026-12-22). The rule used to ask
# whether the LAST man to start was on this week's report. After one missed
# game that man is the healthy backup, so the penalty lasted one week: on
# 2026-12-21 New England went to Kansas City without Drake Maye for a third
# game and neither the score nor the card knew. 2016-2026, 5,616 team-games:
#
#                              fires   flagged man started anyway
#   last man to start            160     8  (5.0%)
#   this rule                    512    18  (3.5%)
#
# (On the schedule as it stands. All 18 are games where it names a man who did
# not play: with those rows corrected, above, it is 506 and none.)
#
# and when nobody is flagged, the man it names is the one who starts 94.4% of
# the time (was 92.2%); in the playoffs 98.3% (was 74.0%: the last starter is
# often the man who played while the starter rested). 261 of the 512 are on
# reserve and in no injury report at all.
#
#   * THE STARTER is the man with at least HALF of this season's starts. The
#     override exists because the team's numbers describe a different
#     quarterback's play, so it applies while they still do, and it expires by
#     itself. Measured against an estimate blind to quarterbacks, teams missing
#     a man with half the starts or more finished 7 to 14 points below it (398
#     games); with less than half, 1 to 3 points, not distinguishable from zero
#     (183 games). A tie goes to the man who was displaced.
#   * UNLESS HE LOST THE JOB: someone started over him in a week he was fit to
#     play. Then the last man to start has it. Fields, 2025, was benched while
#     active and hurt a month later; that is not an absence. The final
#     regular-season week does not count, because that is when starters rest.
#
#   * UNTIL THIS WEEK'S STATUSES ARE OUT, LAST WEEK'S "OUT" STANDS. Nobody has
#     a game status from Tuesday to Friday, and reading that as health brought a
#     long-absent man back every Tuesday. Of men Out for the last game, 68.6%
#     missed the next (175). Doubtful and Questionable do not carry: 51% and
#     48%. A full practice this week ends it: 17% of those missed (47), against
#     99% with no practice and 85% with a limited one.
#
# Against the old rule, regular season, intervals by week: the win model's
# walk-forward log loss -0.0038 [-0.0067, -0.0009] on 3,105 games of 2015-2026,
# and -0.0237 [-0.0414, -0.0049] on the 483 since 2016 that either rule
# touches. The Signal Score's 2016-2026 picks went from 1,098 at 66.9% to 1,127
# at 68.8% (the price implied 67.9% of both). A better forecast, not an edge:
# at closing prices they still lose, -2.5% against -5.1%. The rule was designed
# on these same seasons, so read the gain as an upper guess; split in two it is
# -0.0018 [-0.0052, +0.0015] for 2016-2020 and -0.0059 [-0.0108, -0.0011] since.
# The playoffs show nothing either way (133 games, +0.0013 [-0.0114, +0.0141]).
#
# STILL NOT KNOWN: who the backup is, or how good; a starter hurt before he
# started this season; one hurt after the final report.

# Reasons a man did not play in a PAST week that say he was hurt rather than
# replaced. Wider than the bar for being out THIS week: Questionable is a
# coin flip beforehand and an explanation afterwards.
_MISSED_HURT = ("Out", "Doubtful", "Questionable")


def _qb_rows(rows, qb_id, team):
    """{week: row} for one quarterback AT ONE CLUB, so that a man traded away
    is never his old club's absence."""
    return {_row_week(r): r for r in rows or []
            if r.get("gsis_id") == qb_id and r.get("team") == team and _row_week(r) is not None}


def _on_reserve(reports, roster, week):
    """The week of the roster that puts him on reserve, or None. That is his
    latest roster row up to `week`, unless it is from an earlier week and he
    is back on this week's injury report, which is newer."""
    known = [w for w in roster if w <= week]
    if not known or roster[max(known)].get("status") != "RES":
        return None
    return max(known) if max(known) == week or week not in reports else None


def _still_out(injury_rows, reports, team, week):
    """The week of the "Out" that is still the newest word on him, or None:
    this club has no game status published for `week`, its latest one that has
    them ruled him out, and he has not practised fully since."""
    published = {_row_week(r) for r in injury_rows or []
                 if r.get("team") == team and r.get("report_status")} - {None}
    earlier = [w for w in published if w < week]
    if week in published or not earlier:
        return None
    if (reports.get(max(earlier)) or {}).get("report_status") != "Out":
        return None
    if (reports.get(week) or {}).get("practice_status") == "Full Participation in Practice":
        return None
    return max(earlier)


def qb_status(schedule_rows, injury_rows, reserve_rows, team, week, overdue=False):
    """{"id", "name", "out", "last_id", "last_name", "reserve", "carried",
    "doubt"} for this team's starting quarterback ahead of `week`. `reserve` and
    `carried` say why he is out when this week's report does not: the week of
    the roster that says so, the week of the "Out" still standing. Every value
    is None/False in week 1, when nobody has started. See the block above.

    `doubt` is None, or says why his availability is UNVERIFIED, whatever `out`
    says: "conflict" when nobody can say who played the last game
    (correct_starters); "report" when he missed it and the injury report could
    not be read (`injury_rows` None), or when this week's statuses are due and
    the report that holds them is missing or stale (`overdue`); "roster" when he
    missed it and the roster that would say whether he is on reserve could not
    be read (`reserve_rows` None). An empty list is a file that lists nobody:
    whether to believe one is the caller's question (_believable). This week's
    official report settles all of them.

    With no injury report, a man the roster had INACTIVE for the last game is
    still out: the last documented word, as with a carried "Out". Of 224 such
    starters 146 (65%) sat again; of men carried as Out, 68.6%."""
    starts = _qb_starts(schedule_rows, team, week)
    known = [s for s in starts if s[1]]
    if not known:
        return {"id": None, "name": None, "out": False, "last_id": None, "last_name": None,
                "reserve": None, "carried": None, "doubt": "conflict" if starts else None}
    names = {qb: name for _, qb, name in known}
    last_start = {qb: wk for wk, qb, _ in known}
    count = {}
    for _, qb, _ in known:
        count[qb] = count.get(qb, 0) + 1
    last = starts[-1][1]                    # None when that game is in conflict
    starter = max(count, key=lambda qb: (count[qb], -last_start[qb]))
    if 2 * count[starter] < len(starts):
        starter = known[-1][1]
    if starter != last:
        reports = _qb_rows(injury_rows, starter, team)
        roster = _qb_rows(reserve_rows, starter, team)
        final_week = max(_row_week(r) or 0 for r in schedule_rows if r.get("game_type") == "REG")
        for missed, played, _ in starts:
            if missed <= last_start[starter] or missed == final_week:
                continue
            if played is None:              # he may have played it himself
                continue
            hurt = ((reports.get(missed) or {}).get("report_status") in _MISSED_HURT
                    or (roster.get(missed) or {}).get("status") in ("INA", "RES")
                    or _on_reserve(reports, roster, missed) is not None)
            if not hurt:
                # With either file unread this is not a benching, it is a man
                # we cannot see: `doubt` below.
                if reserve_rows is not None and injury_rows is not None:
                    starter = known[-1][1]
                break
    reports = _qb_rows(injury_rows, starter, team)
    listed = qb_out(reports.values(), starter, week)
    reserve = None if listed else _on_reserve(reports, _qb_rows(reserve_rows, starter, team), week)
    # Only a man who missed the last game: one who played through his "Out"
    # has already answered it.
    carried = (_still_out(injury_rows, reports, team, week)
               if not listed and reserve is None and starter != last else None)
    if injury_rows is None and reserve is None and last is not None and starter != last:
        if (_qb_rows(reserve_rows, starter, team).get(starts[-1][0]) or {}).get("status") == "INA":
            carried = starts[-1][0]
    # A man on reserve leaves the report, so its silence about him settles
    # nothing while the roster is unread.
    published = any(r.get("team") == team and r.get("report_status") and _row_week(r) == week
                    for r in injury_rows or [])
    settled = listed or reserve is not None or (
        published and (reserve_rows is not None or week in reports))
    doubt = None
    if not settled and last is None:
        doubt = "conflict"
    elif not settled and (overdue or injury_rows is None and starter != last):
        doubt = "report"
    elif not settled and reserve_rows is None and starter != last and carried is None:
        doubt = "roster"
    return {"id": starter, "name": names[starter],
            "out": listed or reserve is not None or carried is not None,
            "last_id": last, "last_name": names.get(last), "reserve": reserve, "carried": carried,
            "doubt": doubt}


# WHO THE CARD SAYS WILL START (2026-12-22). Until then the card printed
# "Starters: Josh Allen vs Drake Maye" above "NE QB Drake Maye: Out", because in
# a man's first missed game the last man to start IS the man who is out, and no
# feed names his backup. Found by the owner on two real games, BUF at NE (week
# 13) and JAX at HOU (week 15), after a fix whose 230 checks all passed: every
# one of them read a field, and none read the card.
#
# Three states, and the card prints which:
#   projected  the starter, or while he is out the man who started last. Named
#              only if nothing this file reads has HIM out too. It is an
#              inference from past starts, right 94.4% of the time when the
#              starter is fit, never an announcement.
#   unknown    the starter is out and nobody is left to name: "Starter TBD".
#   confirmed  reserved for a source that says so before kickoff. NOTHING IN
#              THE NFL PIPELINE SETS IT. nflverse's schedule does name upcoming
#              starters (seen 2026-12-22, a week ahead, Will Howard for PIT
#              among them), but its past rows are filled in afterwards, so how
#              often it is right beforehand cannot be measured yet.
#   unverified the sources in hand disagree, or the one that would settle it
#              is missing (qb_status's `doubt`). Nobody is named, the card prints
#              what disagreed and when each source was updated, and the game is
#              held back from every bet list (_reliability).
STARTER_PROJECTED, STARTER_CONFIRMED, STARTER_UNKNOWN = "projected", "confirmed", "unknown"
STARTER_UNVERIFIED = "unverified"


def qb_expected(injury_rows, reserve_rows, status, team, week):
    """{"name", "status"} for the card's starters line, from qb_status. Never a
    man the same inputs rule out for `week`: see the block above."""
    if status["doubt"]:
        return {"name": None, "status": STARTER_UNVERIFIED}
    qb, name = status["id"], status["name"]
    if status["out"]:
        qb, name = status["last_id"], status["last_name"]
        reports = _qb_rows(injury_rows, qb, team)
        if (qb_out(reports.values(), qb, week)
                or _on_reserve(reports, _qb_rows(reserve_rows, qb, team), week) is not None):
            name = None
    return {"name": name, "status": STARTER_PROJECTED if name else STARTER_UNKNOWN}


def qb_out(injury_rows, qb_id, week):
    """Whether `qb_id`'s injury report for `week` says Out or Doubtful.
    Questionable is deliberately NOT treated as out -- same bar MLB's
    availability override uses (an announced absence, not a game-time-
    decision tag the player likely plays through)."""
    if not qb_id:
        return False
    for row in injury_rows:
        if row.get("gsis_id") != qb_id:
            continue
        try:
            if int(row.get("week", -1)) != week:
                continue
        except (TypeError, ValueError):
            continue
        if row.get("report_status") in ("Out", "Doubtful"):
            return True
    return False


# THE WARNING BELOW THE OVERRIDE. qb_out only fires on an official Out or
# Doubtful, which for a Monday game arrives on Saturday's final report. Until
# then a starter who has missed every practice looks healthy to the model:
# on 2026-09-25 Caleb Williams was "Did Not Participate In Practice" with no
# game status yet, CHI was the model's moneyline side at a score of 62, and
# the market had already moved CHI from -118 to +185. That case is why this
# note exists, and why it is DISPLAY ONLY: whether a missed practice should
# move the score is a model question for a backtest, not a display fix.
# The spellings are nflverse's own (injuries_2026.csv, weeks 1-3).
_PRACTICE_SHORT = {
    "Did Not Participate In Practice": "did not practice",
    "Limited Participation in Practice": "limited in practice",
}


def qb_availability_note(injury_rows, qb_id, qb_name, team, week):
    """One line for the card when this team's last starting QB is on this
    week's injury report with anything short of a clean bill, else None.

    Reads the same row qb_out reads. Names the game status when there is one
    (Out/Doubtful/Questionable) and the practice status when it is not Full,
    so "Did Not Participate" with no status yet reads as exactly that rather
    than as silence. Full participation with no status is no note at all.

    SAYS WHICH KIND OF WORD IT IS. A game status is the club's official
    designation for this week and is called that; a practice line without one
    is not a designation, and says so. An older week's word never comes from
    here -- qb_caution_notes writes those, marked "carried forward"."""
    if not qb_id:
        return None
    for row in injury_rows:
        if row.get("gsis_id") != qb_id:
            continue
        try:
            if int(row.get("week", -1)) != week:
                continue
        except (TypeError, ValueError):
            continue
        parts = []
        status = (row.get("report_status") or "").strip()
        if status:
            parts.append(status)
        practice = _PRACTICE_SHORT.get((row.get("practice_status") or "").strip())
        if practice:
            injury = (row.get("practice_primary_injury") or row.get("report_primary_injury") or "").strip()
            parts.append(practice + (" ({})".format(injury.lower()) if injury else ""))
        if not parts:
            return None
        return "{} QB {}: {} ({})".format(
            team, qb_name or row.get("full_name") or "starter", ", ".join(parts),
            ("official week {} injury report" if status else
             "week {} practice report, no game status").format(week))
    return None


def _reserve_note(who, listed_week, week):
    if listed_week == week:
        return who + "on the reserve list (week {} roster)".format(week)
    return who + "on the reserve list in week {}, carried forward (no week {} roster yet)".format(
        listed_week, week)


def _doubt_note(status, team, schedule_rows, times):
    """What disagrees about this club's quarterback and how old each source is,
    or None."""
    if not status["doubt"]:
        return None
    if status["doubt"] == "conflict":
        found = [r[s + "_qb_conflict"] for r in schedule_rows for s in ("away", "home")
                 if r.get(s + "_team") == team and r.get(s + "_qb_conflict")]
        clash = max(found, key=lambda c: c["week"])
        said = ("the schedule says {name} started week {week}, but the player statistics are not "
                "complete and the files that would show him absent could not be read"
                if clash["why"] is None else "the schedule says {name} started week {week}, but he was {why}, and the player "
                "statistics that would settle it are not complete").format(**clash)
        used = ("schedule", "injury report", "roster", "player statistics")
    elif status["doubt"] == "report":
        missed = status["id"] != status["last_id"]
        said = ("{} missed the last game, and there is no current injury report to say whether he is back"
                if missed else "there is no current injury report to say whether {} is fit to play").format(
                    status["name"])
        used = ("injury report", "roster")
    else:
        said = ("{} missed the last game, no report says he is back, and the roster file that lists "
                "injured reserve could not be read").format(status["name"])
        used = ("injury report", "roster")
    return "{} starter unverified: {}. Sources: {}.".format(team, said, "; ".join(
        "{} {}".format(n, (times or {}).get(n) or "unavailable") for n in used))


def _reliability(config, inputs, availability, doubts, home, away, statistics=True):
    """None, or why this game's numbers are worth less than they look:
    {"level": "reduced", "why": [...], "if_out", "if_playing"}. The two chances
    are the win model's own, with the unverified man out and playing: a range
    for the reader, not an adjustment. Only given when one side is in doubt.

    Which of the two is the headline is whatever the last document says: out
    after a carried "Out", playing when nothing says so. With the roster unread
    neither is the safe answer (484 such team-weeks of 2016-2026: the full data
    calls him out in 210, replaced in 274), which is why both are shown.

    `statistics` False means the club statistics could not be read. Both models
    are then running on points margins alone, whoever is playing."""
    if not statistics:
        return {"level": "reduced", "reason": "missing_statistics", "teams": sorted((home, away)),
                "why": ["Team statistics unavailable"]
                + ["{} starting quarterback unverified".format(t) for t in sorted(doubts)]}
    if not doubts:
        return None
    out = {"level": "reduced", "teams": sorted(doubts),
           "why": ["{} starting quarterback unverified".format(t) for t in sorted(doubts)]}
    if len(doubts) == 1:
        try:
            import nfl_winprob
            side = "home_qb_out" if home in doubts else "away_qb_out"
            for key, value in (("if_out", True), ("if_playing", False)):
                block = nfl_winprob.game_block(inputs, dict(availability, **{side: value}))
                out[key] = {home: block["home"], away: block["away"]}
        except Exception:  # noqa: BLE001 -- the range is an extra; the flag is not
            out.pop("if_out", None)
    return out


def qb_caution_notes(injury_rows, status, team, week, reserve_rows=None):
    """The card's quarterback lines for one team: its starter's (why he is
    out, or what he is carrying), then the man who started in his place. Both
    matter -- on 2026-12-21 Maye was Out and DeVito was Questionable.

    A word from an EARLIER week says "carried forward" and which week it is
    from. From Tuesday to Friday that is all there is, and a reader must not
    take it for this week's ruling."""
    notes = [qb_availability_note(injury_rows or (), status["id"], status["name"], team, week)]
    who = "{} QB {}: ".format(team, status["name"] or "starter")
    if status["reserve"] is not None:
        notes[0] = _reserve_note(who, status["reserve"], week)
    elif status["carried"] is not None:
        notes[0] = who + ("inactive in week {}, carried forward (no injury report to read)"
                          if injury_rows is None else
                          "Out in week {}, carried forward (no official week {} status yet)").format(
            status["carried"], week)
    if status["out"] and status["last_id"] and status["last_id"] != status["id"]:
        # He may be on reserve too, and then no report mentions him: Minshew,
        # KC, 2025 week 17. The card says "Starter TBD", so it says why.
        reports = _qb_rows(injury_rows, status["last_id"], team)
        reserve = _on_reserve(reports, _qb_rows(reserve_rows, status["last_id"], team), week)
        notes.append(
            _reserve_note("{} QB {}: ".format(team, status["last_name"]), reserve, week)
            if reserve is not None else
            qb_availability_note(injury_rows or (), status["last_id"], status["last_name"], team, week))
    return [n for n in notes if n]


# --------------------------------------------------------------------------- #
# Game insight entities -- fetchers.mlb.build_game_entities' NFL counterpart,
# registered into generate_insights.GAME_BUILDERS.
# --------------------------------------------------------------------------- #

def _fmt_epa(v):
    return None if v is None else "{:+.2f}".format(v)


def _format_kickoff(gameday, gametime):
    """'H:MM AM/PM ET' from nflverse's separate gameday (date) + gametime
    columns. nflverse documents gametime as already Eastern (unlike MLB's
    UTC gameDate, which fetchers/mlb.py converts) -- corroborated here by a
    live-fetched row (a Thursday-night kickoff read 20:20, matching that
    window's well-known 8:20pm ET slot) rather than independently verified
    against nflverse's own docs. None if either input is missing or
    unparseable."""
    if not gameday or not gametime:
        return None
    try:
        hh, mm = (int(x) for x in gametime.split(":")[:2])
        hour = hh % 12 or 12
        return "{}:{:02d} {} ET".format(hour, mm, "AM" if hh < 12 else "PM")
    except (ValueError, AttributeError):
        return None


def _display_signals(away, home, away_form, home_form,
                     away_season_margin=None, home_season_margin=None,
                     away_prior_margin=None, home_prior_margin=None):
    """Team-relative framing chips, mirroring fetchers/mlb.py's `signals`
    list: surface the single more-notable side per family.

    The two margin rows are FALLBACKS IN THE SAME ORDER nfl_signals scores in,
    and only one of the three tiers is ever shown. A card listing "last season"
    beside live EPA would suggest the lean used both; it never does, and the
    card has to say which one it did use."""
    signals = []
    ao, ho = away_form.get("off_epa"), home_form.get("off_epa")
    if ao is not None or ho is not None:
        if (ao if ao is not None else float("-inf")) > (ho if ho is not None else float("-inf")):
            signals.append({"label": "{} Off EPA/play".format(away), "value": _fmt_epa(ao), "tone": "pos"})
        else:
            signals.append({"label": "{} Off EPA/play".format(home), "value": _fmt_epa(ho), "tone": "pos"})
    ad, hd = away_form.get("def_epa_allowed"), home_form.get("def_epa_allowed")
    if ad is not None or hd is not None:
        # Lower allowed is better, so the HIGHER (worse) one is the side
        # worth flagging -- same framing rule MLB's bullpen ERA (7d) uses.
        if (hd if hd is not None else float("-inf")) > (ad if ad is not None else float("-inf")):
            signals.append({"label": "{} Def EPA/play allowed".format(home), "value": _fmt_epa(hd), "tone": "neg"})
        else:
            signals.append({"label": "{} Def EPA/play allowed".format(away), "value": _fmt_epa(ad), "tone": "neg"})
    if not signals:
        # Both sides on one row, LABELLED WITH THE WINDOW IT CAME FROM -- the
        # whole point of these rows is that the reader can tell at a glance
        # whether the number is this season's or last year's.
        if away_season_margin is not None or home_season_margin is not None:
            signals.append(_margin_signal("Points margin / game", away, home,
                                          away_season_margin, home_season_margin))
        elif away_prior_margin is not None or home_prior_margin is not None:
            signals.append(_margin_signal("Last season margin / game", away, home,
                                          away_prior_margin, home_prior_margin))
    return signals


def _margin_signal(label, away, home, away_margin, home_margin):
    return {
        "label": label,
        "value": "{} {} \u00b7 {} {}".format(
            home, _fmt_margin(home_margin), away, _fmt_margin(away_margin)),
        "tone": "pos" if (home_margin or 0) >= (away_margin or 0) else "neg",
    }


def _fmt_margin(v):
    return "n/a" if v is None else "{:+.1f}".format(v)


def _team_ref(abbr):
    """Branding for one club, following fetchers/cfb._team_ref and, behind it,
    fetchers/mlb._build_one_game's `teamref` -- the picks path's way of
    consuming team_meta, as distinct from generate_stats' leaderboard path.

    NFL_TEAMS is keyed by the SAME nflverse abbreviation every NFL row in this
    pipeline already carries, and its abbr value is that key, so the only
    field this actually changes is `color`. `name` deliberately stays the
    abbreviation: team_meta holds no full club name for the NFL (unlike MLB's
    table, which is keyed by name), and inventing one here would be a
    presentation change beyond closing the colour gap.

    Degrades to the previous behaviour for an unknown abbreviation -- abbr
    falls back to the input, colour stays None."""
    import team_meta  # local import, matching mlb.py's and cfb.py's convention
    meta = team_meta.get_team_meta("nfl", abbr) or {}
    return {"abbr": meta.get("abbr") or abbr, "name": abbr, "color": meta.get("color")}


def _build_one_game(config, g, schedule, team_stats, injuries, prior_margin=None, reserve=(),
                    times=None, unread_rosters=(), overdue=False):
    """`injuries`, `reserve` and `team_stats` are None when the file could not
    be believed; `unread_rosters` holds the clubs the roster leaves out;
    `overdue` is "this week's statuses are due and we do not have them". The
    backtests, on complete history, pass lists and none of the rest."""
    import nfl_signals

    away, home = g["away_team"], g["home_team"]
    week = int(g["week"])

    form = build_team_form(team_stats or [], week)
    margins = build_scoring_margins(schedule, week)
    season_margin = build_scoring_margins(schedule, week, min_games=SEASON_MARGIN_MIN_GAMES)
    prior_margin = prior_margin or {}
    away_form, home_form = form.get(away, {}), form.get(home, {})

    rosters = {t: None if t in unread_rosters else reserve for t in (away, home)}
    away_qb = qb_status(schedule, injuries, rosters[away], away, week, overdue)
    home_qb = qb_status(schedule, injuries, rosters[home], home, week, overdue)
    availability = {"away_qb_out": away_qb["out"], "home_qb_out": home_qb["out"]}

    inputs = nfl_signals.build_inputs(
        away_abbr=away, home_abbr=home,
        away_off_epa=away_form.get("off_epa"), home_off_epa=home_form.get("off_epa"),
        away_def_epa_allowed=away_form.get("def_epa_allowed"), home_def_epa_allowed=home_form.get("def_epa_allowed"),
        away_turnover_diff=away_form.get("turnover_diff"), home_turnover_diff=home_form.get("turnover_diff"),
        away_scoring_margin=margins.get(away), home_scoring_margin=margins.get(home),
        away_rest=_num(g.get("away_rest")), home_rest=_num(g.get("home_rest")),
        # Fallback tiers, both keyless and both off the same games.csv already
        # in hand. nfl_signals drops them the moment any in-season signal
        # exists, so neither can dilute a calibrated lean -- see
        # nfl_signals._FALLBACK_TIERS.
        away_season_margin=season_margin.get(away), home_season_margin=season_margin.get(home),
        away_prior_margin=prior_margin.get(away), home_prior_margin=prior_margin.get(home),
        # VENUE, for the home-field adjustment on the fallback tiers -- see
        # signal_core.home_field. games.csv's `location` is "Home" or
        # "Neutral"; 2026 has eight neutral games (the international series),
        # and crediting one of those clubs with a home edge would introduce
        # exactly the bias the adjustment exists to remove. Absent/unknown
        # reads as a normal home game, which is what 98.6% of them are.
        neutral_site=(g.get("location") or "Home") != "Home",
    )
    betting = nfl_signals.score_game(config, "nfl", inputs, availability=availability)
    # A calibrated, price-blind chance for EVERY game, beside the Signal Score
    # and never mixed into it (added 2026-11-10; see nfl_winprob's docstring
    # for what it is and, measured, what it is not). Built from the same
    # `inputs` the score just read, so the two can never describe different
    # games. Wrapped because it is an addition to a slate that already scores:
    # a failure here must cost this one field.
    try:
        import nfl_winprob
        win_prob = nfl_winprob.game_block(inputs, availability)
    except Exception as exc:  # noqa: BLE001
        print("nfl: win_prob unavailable for {} ({}: {})".format(
            g.get("game_id"), type(exc).__name__, str(exc)[:100]), file=sys.stderr)
        win_prob = None
    # Display only -- see qb_availability_note. Never reaches score_game.
    caution_notes = [n for status, team in ((away_qb, away), (home_qb, home))
                     for n in [_doubt_note(status, team, schedule, times)]
                     + qb_caution_notes(injuries, status, team, week, rosters[team]) if n]
    reliability = _reliability(config, inputs, availability,
                               {t for s, t in ((away_qb, away), (home_qb, home)) if s["doubt"]}, home, away,
                               statistics=team_stats is not None)
    # Said on every game a lost file touches, held back or not.
    if (away_qb["id"] or home_qb["id"]) and not (away_qb["doubt"] or home_qb["doubt"]):
        if injuries is None:
            caution_notes.append("No injury report could be read ({}): nobody's week {} status is known.".format(
                (times or {}).get("injury report") or "unavailable", week))
        elif None in rosters.values():
            caution_notes.append("No roster could be read ({}): a quarterback moved to injured reserve this week "
                                 "would not show.".format((times or {}).get("roster") or "unavailable"))
    standout_threshold = ((config.get("betting_signals") or {}).get("nfl") or {}).get("standout_threshold", 50)
    standout = nfl_signals.top_market(betting, standout_threshold)

    market_labels = ((config.get("insights_ui") or {}).get("nfl") or {}).get("market_labels") or {}
    raw_markets = nfl_signals.list_markets(betting)
    signal_scores = [{"market": market_labels.get(m["bet_type"], m["bet_type"]),
                      "side": m["side"], "score": m["score"]} for m in raw_markets]
    if standout:
        standout = {**standout, "market": market_labels.get(standout.get("bet_type"), standout.get("bet_type"))}

    # NO BET ON A QUARTERBACK NOBODY CAN VOUCH FOR. The lean and its score stay
    # on the card; the pick goes, and bet_board leaves both sides of the game
    # off every list, so neither a boosted ticket nor a price edge can use it.
    # The next run that can settle it puts the game back.
    no_bet = None
    if reliability:
        no_bet = {"reason": reliability.get("reason", "unverified_starter"), "display": "UNVERIFIED",
                  "side": (standout or {}).get("side"), "score": (standout or {}).get("score"),
                  "why": reliability["why"]}
        standout = None

    # Never a man the caution notes above rule out -- see qb_expected. None
    # (no line at all) only while nobody on either side has started a game.
    probables = None
    if away_qb["id"] or home_qb["id"] or reliability:
        probables = {"away": qb_expected(injuries, rosters[away], away_qb, away, week),
                     "home": qb_expected(injuries, rosters[home], home_qb, home, week)}

    challengers = {}
    if config.get("nfl_shadow"):
        try:
            import nfl_challenger
            challengers = nfl_challenger.forecast(
                config, inputs, availability, form, schedule, injuries or (), week,
                starters={"away": away_qb["id"], "home": home_qb["id"]})
        except Exception as exc:
            print("nfl: shadow unavailable", exc, file=sys.stderr)
    return {
        "challengers": challengers,
        "season_phase": "regular" if g.get("game_type") == "REG" else "postseason",
        "win_prob": win_prob,
        "inputs": inputs,      # what the score read; prediction_cards.factors puts it in words
        "gamePk": g["game_id"],  # generic "id" field name, reused across sports -- see generate_insights._build_games_section
        "sport": "nfl",
        # nflverse's schedule has no in-progress state (it is only ever
        # "not yet played" or "final", updated once the game ends) -- unlike
        # MLB's Preview/Live/Final, there is no "Live" this data source can
        # report. A cron that runs mid-game will see "Preview" (blank score)
        # right up until the final is posted; see the PR description for why
        # that is a known, flagged limitation rather than something fixed
        # here.
        "status": "Final" if g.get("home_score") not in (None, "") else "Preview",
        "away": _team_ref(away),
        "home": _team_ref(home),
        # DATED, because this tab spans Thursday to Monday -- see
        # slate_clock.kickoff_label.
        "start": slate_clock.kickoff_label(
            _format_kickoff(g.get("gameday"), g.get("gametime")), g.get("gameday")),
        # The same kickoff as an instant, for the Bets tab to drop a game once
        # it has started -- see slate_clock.utc_iso.
        "start_utc": slate_clock.eastern_to_utc_iso(g.get("gameday"), g.get("gametime")),
        "venue": g.get("stadium"),
        "probables": probables,
        "signals": _display_signals(away, home, away_form, home_form,
                                    season_margin.get(away), season_margin.get(home),
                                    prior_margin.get(away), prior_margin.get(home)),
        # No team_pulse.nfl config block exists (out of scope this pass --
        # see docs/leagues.md's branding/config-population steps for what a
        # full sport rollout still needs), so there is no deterministic
        # source for a game pulse the way MLB's OPS/bullpen-derived one has.
        # None renders without a Pulse rather than a fabricated placeholder.
        "pulse": None,
        "betting_signals": betting,
        "standout": standout,
        "best_angle": standout,
        "no_bet": no_bet,
        "reliability": reliability,
        "caution_notes": caution_notes or None,
        "signal_scores": signal_scores,
        "compare": None,   # no insights_ui.nfl.compare_sets config -- degrades to no table, same as a missing sport block does today
        "est_total": None,  # no NFL total market yet (moneyline only, v1)
        "f5_total": None,
        "context": {
            "away_team": away, "home_team": home,
            "away_off_epa": away_form.get("off_epa"), "home_off_epa": home_form.get("off_epa"),
            "away_def_epa_allowed": away_form.get("def_epa_allowed"), "home_def_epa_allowed": home_form.get("def_epa_allowed"),
            "away_turnover_diff": away_form.get("turnover_diff"), "home_turnover_diff": home_form.get("turnover_diff"),
            "away_scoring_margin": margins.get(away), "home_scoring_margin": margins.get(home),
            "away_rest": g.get("away_rest"), "home_rest": g.get("home_rest"),
            "away_season_margin": season_margin.get(away), "home_season_margin": season_margin.get(home),
            "away_prior_margin": prior_margin.get(away), "home_prior_margin": prior_margin.get(home),
        },
    }


def build_game_entities(config, game_date, boxscore_cache, team_entities=None):
    """NFL's entry in generate_insights.GAME_BUILDERS -- same calling
    convention and return shape as fetchers.mlb.build_game_entities, scoped
    to what the moneyline market needs (see nfl_signals.py).

    `boxscore_cache` is accepted for interface parity but unused, and the
    second return value is always {}: NFL's signals come pre-aggregated from
    nflverse's team_stats release, so unlike MLB's 7-day bullpen ERA there is
    no per-game boxscore to reconstruct and cache across runs.

    `team_entities`, when a list is passed, is left untouched: there is no
    team_pulse.nfl config (see _build_one_game's docstring), so there is
    nothing deterministic to build a Team profile from yet. Accepting the
    parameter without using it keeps this a drop-in match for
    generate_insights._build_game_entities' calling convention.

    Returns (entities, {}, training_rows): entities keyed by nflverse's own
    `game_id` string (e.g. "2025_01_DAL_PHI"); training_rows is always []
    -- training_capture's store schema is MLB-specific (probable-pitcher
    features, MLB leakage gates) and out of scope here.

    Per-game failures are isolated exactly like fetchers/mlb.py's: one bad
    game is logged and skipped, the rest of the slate still builds.
    """
    session = requests.Session()
    season = season_for_date(game_date)
    all_rows = get_schedule(session)
    times = {}
    schedule = [r for r in all_rows if r.get("season") == str(season)]
    if not schedule:
        return {}, {}, []

    # A WINDOW, NOT ONE DATE -- see FIXTURE_WINDOW_DAYS. The NFL week runs
    # Thursday to Monday, so a single-date slate is empty most days.
    #
    # AND IT FALLS FORWARD WHEN THE WINDOW IS EMPTY. Seven days is right in
    # season -- any Tuesday catches Thursday, Sunday and Monday, the whole week
    # -- but it goes blank in a gap longer than itself, and NFL has exactly one:
    # the tail of the preseason. On the 2026 calendar the opener was nine days
    # out, so week 1 rendered as an empty tab for two days while its fixtures
    # sat in the schedule already, fully scoreable (their picks come from last
    # season's margin and cannot change between now and kickoff). See
    # slate_clock.window_start.
    start = slate_clock.window_start(
        [r.get("gameday") for r in schedule], game_date, FIXTURE_WINDOW_DAYS)
    window_end = (datetime.date.fromisoformat(start)
                  + datetime.timedelta(days=FIXTURE_WINDOW_DAYS)).isoformat()
    if start != game_date:
        print("insights(games): nfl no fixtures within {} days of {} -- showing the "
              "next slate instead ({} to {})".format(
                  FIXTURE_WINDOW_DAYS, game_date, start, window_end))
    games = [r for r in schedule
             if r.get("gameday") and start <= r["gameday"] <= window_end]
    # ...AND THEN ONE WEEK OF IT. The window has to reach Monday to cover a
    # week that opens on Thursday, which means from Saturday onward it also
    # reaches the NEXT Thursday -- so week 2's tab carried a week-3 Thursday
    # nighter among its leans with nothing on the card to say so. Shortening
    # the window would break the Thursday-to-Monday span it exists for. See
    # slate_clock.first_week.
    #
    # `week` alone is the key here, unlike CFB: nflverse numbers the postseason
    # straight on from the regular season (WC 19, DIV 20, CON 21, SB 22), so it
    # already sorts correctly across the whole season.
    spanned = games
    games = slate_clock.first_week(games, _slate_week_key)
    if len(games) != len(spanned):
        print("insights(games): nfl slate window {} to {} spans more than one week -- "
              "serving the first ({} games, {} dropped to the following week)"
              .format(start, window_end, len(games), len(spanned) - len(games)))
    if not games:
        return {}, {}, []

    times["schedule"] = _file_time(None)
    week = int(games[0]["week"])

    # EACH FILE IS ASKED WHETHER IT CAN BE BELIEVED -- see _believable. None from
    # here on means "could not be read", never "nobody is hurt". No single one of
    # them costs the slate: the games are still predicted, and say what is missing.
    def read(name, load, effect, **kw):
        try:
            rows = load(session, season, times)
        except Exception as exc:  # noqa: BLE001
            print("nfl: {} fetch failed ({}: {})".format(name, type(exc).__name__, str(exc)[:120]))
            rows = None
        rows = _believable(rows, name, schedule, week, times, **kw)
        if rows is None:
            _warn_missing(name, times, effect)
        return rows

    # Two weeks behind, not one: the release fills in as games complete, and a
    # club read at one week old is what every Monday looks like.
    team_stats = read("team statistics", get_team_stats, "every game is held back this run", lag=1)
    injuries = read("injury report", get_injuries, "a quarterback who missed the last game is unverified, "
                    "and from the day before kickoff every starter is", columns=_REPORT_COLUMNS)
    reserve = read("roster", get_qb_reserve, "a quarterback who missed the last game is unverified this run",
                   columns=("team", "week", "gsis_id", "status"))
    clubs = {g[k] for g in games for k in ("home_team", "away_team")}
    covered = {(r.get("team"), _row_week(r)) for r in reserve or ()}
    unread_rosters = {t for t in clubs for w in [_played_weeks(schedule, week, t)]
                      if reserve is None or w and (t, max(w)) not in covered}
    if reserve is not None and unread_rosters:
        times["roster"] = "incomplete, " + str(times.get("roster") or "")
        _warn_missing("roster", times, "nothing for " + ", ".join(sorted(unread_rosters)))
    today = datetime.date.fromisoformat(game_date)
    stated = {(r.get("team"), _row_week(r)) for r in injuries or () if r.get("report_status")}

    def overdue(g):
        """This week's statuses are due and are not in hand -- see _believable."""
        day = datetime.date.fromisoformat(g["gameday"])
        if not _played_weeks(schedule, week):
            return False
        if injuries is None:
            return (day - today).days <= 1
        return (day <= today and day.strftime("%a") in ("Sat", "Sun", "Mon")
                and not stated & {(g[k], int(g["week"])) for k in ("home_team", "away_team")})

    # Isolated for the same reason. Without it the schedule's word stands only
    # where nothing contradicts it -- see correct_starters.
    try:
        qb_games = get_qb_games(session, season, team_stats, times)
    except Exception as exc:  # noqa: BLE001
        qb_games = {}
        print("::warning::nfl: player statistics unavailable ({}: {}) -- starters are the "
              "schedule's own, unchecked this run".format(type(exc).__name__, str(exc)[:120]))
    schedule = correct_starters(
        schedule, qb_games, injuries or (), reserve or (),
        unread={r[k] for r in schedule for k in ("home_team", "away_team")} if injuries is None
        else unread_rosters)

    # Last season's margins, from the SAME games.csv already in hand -- no
    # extra request -- and for EVERY week.
    #
    # THEY USED TO LOAD ONLY FOR A COLD START, and that starved the win model.
    # nfl_winprob is fitted and graded with last season's margin on every game;
    # served without it from week 2 on, it was a weaker model than its own
    # scorecard: null in 88 of 88 stored games from 2026-11-11 to 12-21, worth
    # 0.0097 log loss [+0.0045, +0.0147] walk-forward 2015-2026, and a different
    # favourite in 14.2% of games. The Signal Score does not move, because
    # nfl_signals._apply_fallback_tiers drops this margin wherever this
    # season's form exists. test_nfl_live_inputs pins both.
    #
    # COLDNESS IS PER GAME, NOT PER SLATE, and the difference is a bug this
    # shipped with. The test used to be `if not team_stats` -- "has nflverse
    # published this season's release yet" -- which reads the release existing
    # as the data being there. It is not: nflverse publishes stats_team
    # INCREMENTALLY as games complete. On 2026-09-10, the Thursday of week 2,
    # that release held TWO rows -- the two clubs from Wednesday's opener --
    # so thirty clubs had no form, the fallback never fired because the file
    # was non-empty, and all sixteen games on the tab scored 0 with no signals
    # at all. Asking per game is the same shape fetchers/cfb already uses.
    form_by_week = {}

    def _form(week):
        if week not in form_by_week:
            form_by_week[week] = build_team_form(team_stats or [], week)
        return form_by_week[week]

    prior_margin = build_prior_season_margin(
        [r for r in all_rows if r.get("season") == str(season - 1)])
    cold = [g for g in games
            if matchup_is_cold(_form(int(g["week"])), g["home_team"], g["away_team"])]
    if cold and prior_margin:
        print("insights(games): nfl cold start -- {} of {} games have no {} form "
              "on file yet, so their clubs carry a {} margin instead ({} teams; "
              "see build_prior_season_margin)"
              .format(len(cold), len(games), season, season - 1, len(prior_margin)))

    entities = {}
    for g in games:
        try:
            entities[g["game_id"]] = _build_one_game(
                config, g, schedule, team_stats, injuries, prior_margin, reserve, times,
                unread_rosters, overdue(g))
        except Exception as e:  # noqa: BLE001 -- one bad game must not cost the slate
            print("insights(games): nfl game {} ({} @ {}) failed to build ({}: {}); skipped"
                  .format(g.get("game_id"), g.get("away_team"), g.get("home_team"),
                          type(e).__name__, str(e)[:160]))

    # THE PRICE. Unlike CFB this sport HAS an archive -- games.csv carries
    # closing moneylines back past 2010, which is what nfl_odds_backtest.py
    # settles against -- so capturing live adds nothing retrospective here. It
    # is done anyway, and for two reasons: the card should show what a pick
    # costs while the pick is still live (the archive lands weeks later), and
    # a ledger that prices one sport and not the other cannot be read side by
    # side. Keyed through games.csv's own `espn` column, the same join
    # nfl_grading.py uses to grade at all.
    espn_odds.attach(session, "nfl", entities,
                     {g.get("gameday") for g in games},
                     espn_ids={g["game_id"]: (g.get("espn") or "").strip()
                               for g in games if g.get("espn")})
    espn_odds.apply_bettability(
        entities, ((config.get("betting_signals") or {}).get("nfl") or {}).get("max_break_even"),
        "nfl")

    if team_entities is not None:
        # Built from the SCHEDULE's own scores, never from the team_stats
        # release -- so the Teams tab renders on every run, including week 1
        # and any week nflverse has not published yet.
        schools = []
        for g in games:
            for key in ("home_team", "away_team"):
                if g.get(key) and g[key] not in schools:
                    schools.append(g[key])
        prior_form = {}
        form = build_schedule_form(schedule, game_date)
        if any(t not in form for t in schools):
            prior_rows = [r for r in all_rows if r.get("season") == str(season - 1)]
            prior_form = build_schedule_form(prior_rows, None)
        team_entities.extend(build_nfl_team_entities(
            config, form, schools, prior_form, season - 1))

    return entities, {}, []


# --------------------------------------------------------------------------- #
# "Who's Hot" leaderboard -- generate_stats.SPORT_FETCHERS path.
# --------------------------------------------------------------------------- #
#
# DELIBERATELY SEPARATE FROM EVERYTHING ABOVE. The section above builds scored
# Game entities for the moneyline market (nfl_signals.py, weights/thresholds,
# graded picks, the ledger); this section ranks players by raw production over
# a trailing window and stops there. No weights, no thresholds-as-conviction,
# no config from betting_signals, nothing graded, nothing written to a ledger.
# The two share this module and its HTTP helpers, and nothing else -- they are
# registered into two different registries (GAME_BUILDERS vs SPORT_FETCHERS)
# and neither calls into the other.
#
# fetchers/mlb.py's equivalent path carries a large candidate_pool_size /
# seed_leaderboards / recent_seed_leaderboards machinery. That exists ONLY
# because statsapi has no league-wide "last N games" leaderboard, so MLB has
# to seed a pool from season leaders and then re-query each player's rolling
# window one at a time. nflverse publishes every player-week of a season in a
# single CSV, so the exact window is computable for the entire league from one
# fetch. None of that seeding is reproduced here; copying it would be carrying
# a workaround for a constraint this data source does not have.


def _cat_num(row, field):
    """A stat field as a float, with blank/absent counted as 0.0.

    Distinct from the module-level `_num`, which returns None for a missing
    value so scoring inputs can tell "no data" from "zero". Here a blank IS a
    real zero: a player's row exists because they were active for that game,
    so an empty receiving_yards means they gained none, not that the figure is
    unknown."""
    return _num(row.get(field)) or 0.0


def _rows_by_player(player_stats, season):
    """{player_id: [rows]} for one season, each player's rows oldest-first.

    A row exists per game the player was actually active for -- verified
    against the real 2024 file: players carry between 1 and 17 regular-season
    rows, and a player who dressed but recorded nothing still has a row (all
    zeros). So "the last N rows" IS "the last N games they actually played",
    which is what makes byes and inactive weeks self-handling without any
    calendar arithmetic.

    Sorted by week, which orders postseason after regular season for free
    (nflverse numbers playoff weeks 19-22, continuing from the 18-week regular
    season) -- so a January board reads a player's genuinely most recent four
    games, whichever season type they fell in."""
    season_s = str(season)
    by_player = {}
    for row in player_stats:
        if row.get("season") != season_s:
            continue
        # Preseason is not published in this file at all (verified: the 2024
        # season_type values are only REG and POST), so there is nothing to
        # leak into a Week 1 window. Filtered explicitly anyway, so an upstream
        # schema change cannot quietly start counting exhibition production.
        if row.get("season_type") not in ("REG", "POST"):
            continue
        pid = row.get("player_id")
        if not pid:
            continue
        by_player.setdefault(pid, []).append(row)
    for rows in by_player.values():
        rows.sort(key=lambda r: int(r.get("week") or 0))
    return by_player


def _position_ok(row, positions, position_groups):
    """Whether a row survives a category's position filter. No filter
    configured means every position qualifies."""
    if positions and row.get("position") not in positions:
        return False
    if position_groups and row.get("position_group") not in position_groups:
        return False
    return True


def aggregate_category(by_player, cat_cfg, default_window, gameday_by_game_id):
    """Rank-ready raw records for ONE category, from the already-grouped
    per-player rows.

    The window is the player's most recent `window_games` rows -- games
    actually played, not calendar weeks (see _rows_by_player). `min_games`
    then drops anyone whose window is too thin to mean anything; without it a
    player returning from injury for one big game would top a four-game board
    off a single sample.

    `per_game: true` divides by the number of games IN THE PLAYER'S OWN
    WINDOW, not by window_games -- the same true-average rule
    fetchers/mlb.py's compute_category_value applies, so a player with 3 games
    in a 4-game window is averaged over 3.

    The position filter is applied HERE, at aggregation time, against the
    `position`/`position_group` already on every row -- no second fetch and no
    separate roster lookup. It is applied per ROW rather than once per player
    because position is a property of the row in this data; in practice a
    player's position is stable across a season, so this is equivalent to
    filtering the player, just without assuming it.
    """
    fields = cat_cfg["fields"]
    tiebreak_fields = cat_cfg.get("tiebreak_fields") or []
    window_games = cat_cfg.get("window_games", default_window)
    min_games = cat_cfg.get("min_games", 1)
    per_game = bool(cat_cfg.get("per_game"))
    positions = cat_cfg.get("positions")
    position_groups = cat_cfg.get("position_groups")

    records = []
    for pid, all_rows in by_player.items():
        rows = [r for r in all_rows if _position_ok(r, positions, position_groups)]
        window = rows[-window_games:]
        if len(window) < min_games:
            continue

        per_game_values = [sum(_cat_num(r, f) for f in fields) for r in window]
        total = sum(per_game_values)
        value = round(total / len(window), 2) if per_game else int(round(total))
        # Every window value being zero is not "hot" by any reading -- it is a
        # player who appeared and did nothing in this category (a WR with no
        # catches in four games, or any of the ~1,900 defenders whose rows
        # carry 0 for every offensive field). Dropping them here is what keeps
        # a low-volume board from filling its tail with zeroes.
        if total <= 0:
            continue

        latest = window[-1]
        records.append({
            "entity": latest.get("player_display_name") or latest.get("player_name"),
            "entity_id": pid,
            # Traded mid-season: the most recent row's team is the current one.
            "team": latest.get("team"),
            "team_id": None,
            "position": latest.get("position"),
            "stat_category": cat_cfg["key"],
            "window": "last_{}_games".format(window_games) + ("_per_game" if per_game else ""),
            "value": value,
            # How many games this player's window ACTUALLY spans, which is
            # <= window_games: early in a season nobody has four games yet,
            # and a bye or an inactive stretch leaves a returning player
            # short of the cap. Surfaced (rather than left implicit in
            # len(series)) so the rendered board label can state the real
            # depth instead of promising a four-game trend that does not
            # exist yet -- see generate_stats._resolve_sub.
            "games_window": len(window),
            # Small-integer boards (all four TD categories) pile up on ties --
            # a dozen players at 2 TDs is normal over four games. Ranking those
            # alphabetically by dict order would be arbitrary, so the
            # underlying yardage breaks it, reusing rank_records' existing
            # `tiebreak` key rather than adding a second sort mechanism.
            "tiebreak": sum(_cat_num(r, f) for r in window for f in tiebreak_fields) or None,
            "last_game_date": gameday_by_game_id.get(latest.get("game_id")),
            # The weekly rows ARE the per-game series, so it comes free here --
            # no post-ranking enrichment pass like fetchers/mlb.py needs. Same
            # as the World Cup fetcher, which also supplies its own series.
            "series": [
                {"date": gameday_by_game_id.get(r.get("game_id")), "value": v}
                for r, v in zip(window, per_game_values)
            ],
        })
    return records


def fetch(config, season=None):
    """Raw (unranked) Who's Hot records for every configured NFL stat
    category -- generate_stats.SPORT_FETCHERS' entry point for this sport.

    Two fetches total for the whole board set, regardless of how many
    categories are configured: the season's player-week file (every category
    aggregates from those same rows in memory) and the schedule (only to map
    game_id -> calendar date for `last_game_date` and the series labels).

    Returns [] when the season has no completed games yet -- get_player_stats
    passes required=False, so a 404 in the preseason is an empty board set
    rather than a failed build, and generate_stats simply emits no NFL section.
    """
    nfl_cfg = config["nfl"]
    season = season or resolved_season(config)
    default_window = nfl_cfg.get("window_games", 4)

    session = requests.Session()
    player_stats = get_player_stats(session, season)
    if not player_stats:
        print("whos-hot(nfl): no player stats published for {} yet -- no boards".format(season))
        return []

    gameday_by_game_id = {g["game_id"]: g.get("gameday")
                          for g in get_schedule(session, season) if g.get("game_id")}
    by_player = _rows_by_player(player_stats, season)

    records = []
    for cat_cfg in nfl_cfg["stat_categories"]:
        if cat_cfg["mode"] != "rolling_sum":
            # v1 ships four per-game rate boards and four counting boards, all
            # rolling_sum. threshold_rate/streak modes exist in MLB's config
            # and would need their own branch here; raising keeps a typo or a
            # half-added category from silently producing an empty board.
            raise ValueError("Unknown NFL stat category mode: {}".format(cat_cfg["mode"]))
        records.extend(aggregate_category(by_player, cat_cfg, default_window, gameday_by_game_id))
    return records
