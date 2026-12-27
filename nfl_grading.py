"""NFL's grading adapter for signal_report.py.

Same arrangement epl_grading.py and cfb_grading.py have: signal_report was
written around MLB's StatsAPI shape and no other sport answers to it, so this
supplies NFL's implementations of the small surface the grading rules need and
signal_report dispatches through SPORT_ADAPTERS. MLB's, EPL's and CFB's entries
are their own functions. The one thing shared is college's reading of an event's
Eastern date, and the error it raises when a scoreboard ignored the date.

WHAT IS DIFFERENT ABOUT NFL, and why each of these is a rule rather than an
accident:

  THE STORE'S KEY IS NOT THE FEED'S KEY. Every other sport here stores games
  under an id its own grading feed also uses. fetchers/nfl keys the store by
  nflverse's `game_id` ("2026_01_DAL_PHI"), which ESPN has never heard of. But
  nflverse's games.csv carries an `espn` column holding ESPN's own event id, so
  the join exists in data already -- fetch_slate re-keys the ESPN scoreboard
  through it and hands signal_report a slate in the store's own id space.
  Verified on a real season: all 272 rows of 2026 carry an espn id.

  THE DAY IS CHECKED, NOT TRUSTED (2026-12-27, before the playoffs). College's
  scoreboard ignored the date it was asked for in bowl season and put four picks
  on the wrong day; the NBA's and college's graders keep only events whose own
  Eastern date is the one asked for, and this one now does too. It also has what
  they lack: nflverse's schedule, already in hand for the join, says which games
  the day should have had. See slate_from_events.

  A TIE IS A REAL RESULT. Unlike college football, an NFL regular-season game
  can end level -- overtime does not have to produce a winner, and roughly one
  a season does. A moneyline tie is a PUSH at every book, so it grades PUSH:
  not a HIT (the named side did not win), not a MISS (the bettor was not
  wrong), and emphatically not UNRESOLVED, which is what cfb_grading returns
  for the same score line because there it means the feed is broken. Getting
  this backwards is a quiet one-a-season error in an append-only ledger.

  THE STORE SPANS A WEEK. fetchers/nfl.build_game_entities looks seven days
  ahead (the NFL week runs Thursday to Monday; a one-date slate leaves the
  Games tab empty most days), so store_spans_dates is True and a pick whose
  game is not on the graded date is DEFERRED rather than UNRESOLVED.

The verdict vocabulary is signal_report's (HIT / MISS / PUSH / PENDING /
POSTPONED / UNRESOLVED / UNPRICED) and this module returns nothing outside it.
UNPRICED is unreachable -- moneyline needs no line.
"""

import datetime
import os
import sys

import espn_dates
from cfb_grading import OffDateSlate, event_slate_date  # the same check, once

REQUEST_TIMEOUT = 30
ESPN_NFL_SCOREBOARD = ("https://site.api.espn.com/apis/site/v2/sports/"
                       "football/nfl/scoreboard")
# ESPN status names meaning "no result on this date".
CALLED_OFF_STATES = {"STATUS_POSTPONED", "STATUS_CANCELED", "STATUS_CANCELLED",
                     "STATUS_ABANDONED", "STATUS_SUSPENDED"}
# How far ahead to look for a postponed game that was replayed. The NFL moves a
# game by days, not months (a weather postponement is usually played Monday or
# Tuesday of the same week), so this is deliberately short -- a wide window
# would only ever find next season's fixture between the same two clubs.
REPLAY_LOOKAHEAD_DAYS = 21


def _scoreboard_url(config=None):
    """(url,) for ESPN's NFL scoreboard, from config's `nfl` block with this
    module's constant as the fallback. Mirrors cfb_grading._scoreboard_url;
    tools/verify/test_nfl_grading.py asserts the two agree so a grader cannot
    quietly read a different endpoint from the one documented."""
    cfg = (config or {}).get("nfl") or {}
    return cfg.get("scoreboard_url") or ESPN_NFL_SCOREBOARD


def _status(event):
    comp = (event.get("competitions") or [{}])[0]
    return (comp.get("status") or {}).get("type") or {}


def _sides(event):
    """{"home": {...}, "away": {...}} with abbr and int score, or {} if the
    event is not a readable two-sided game."""
    comp = (event.get("competitions") or [{}])[0]
    out = {}
    for c in comp.get("competitors") or []:
        team = c.get("team") or {}
        try:
            score = int(c.get("score"))
        except (TypeError, ValueError):
            score = None
        out[c.get("homeAway")] = {"abbr": team.get("abbreviation"),
                                  "name": team.get("displayName"), "score": score}
    return out if set(out) == {"home", "away"} else {}


def _schedule(session, date):
    """nflverse's rows for the season `date` falls in: the join the module docstring
    describes (`espn` to `game_id`), and the Eastern day of every game (`gameday`).

    One games.csv fetch, which fetchers/nfl already caches nothing of -- it is a
    single plain CSV and the grader runs once a day."""
    from fetchers import nfl
    return nfl.get_schedule(session, nfl.season_for_date(date))


def _by_espn_id(schedule):
    """{espn event id: nflverse game_id}."""
    pairs = (((row.get("espn") or "").strip(), row.get("game_id")) for row in schedule)
    return {espn_id: game_id for espn_id, game_id in pairs if espn_id and game_id}


def due_on(schedule, date):
    """The game_ids nflverse has on that Eastern date, with an ESPN id or without."""
    return {row["game_id"] for row in schedule if row.get("game_id") and row.get("gameday") == date}


def _fetch_events(session, config, params):
    url = _scoreboard_url(config)
    r = session.get(url, params=params, timeout=REQUEST_TIMEOUT)
    r.raise_for_status()
    # Raises on a full page, which may be a cut one (invariant 11).
    return espn_dates.checked_events(r.json(), limit=params.get("limit", espn_dates.SCOREBOARD_LIMIT),
                                     what="nfl scoreboard " + str(params.get("dates")))


def fetch_slate(session, config, date):
    """{gamePk: event} for one date, keyed by NFLVERSE's game_id -- the key
    fetchers/nfl writes into the store -- not by ESPN's own event id.

    An ESPN event with no nflverse counterpart is DROPPED rather than kept
    under its raw id. That is not defensive padding: ESPN's NFL scoreboard
    carries preseason and Pro Bowl events that games.csv does not, and keeping
    one under an id the store can never match would put a permanently
    UNRESOLVED row in front of whoever reads the report.

    A SHORT ANSWER IS NAMED, NOT REFUSED. A game nflverse has that day and ESPN
    does not may have moved, or ESPN may have left it out, and nothing here can
    tell. Refusing the whole slate would cost the games that did come back, since
    the run regenerates the store next and no later one can grade this day. But a
    pick on a game left out is never graded by itself, so it is said out loud."""
    schedule = _schedule(session, date)
    slate = slate_from_events(_fetch_events(session, config, {
        "dates": date.replace("-", ""), "limit": espn_dates.SCOREBOARD_LIMIT}), date, schedule)
    odd = _disagreements(slate, date, schedule)
    if odd:
        said = "nfl {}: {}".format(date, ". ".join(odd))
        sys.stderr.write("nfl_grading: warning: {}\n".format(said))
        if os.environ.get("GITHUB_ACTIONS"):
            print("::warning title=NFL schedules disagree::" + said)
    return slate


def _disagreements(slate, date, schedule):
    """Where ESPN's slate and nflverse's schedule differ on the games of a day, in
    sentences. Counted against nflverse's games alone: a game nflverse has on
    another day used to be added to both sides, so one stray game and none of the six
    due read "1 of the 7 games nflverse has that day"."""
    due, days = due_on(schedule, date), {row.get("game_id"): row.get("gameday") for row in schedule}
    absent, extra, out = sorted(due - set(slate)), sorted(set(slate) - due), []
    if absent:
        out.append("ESPN's answer has {} of the {} games nflverse has that day. Not in it: {}. Moved, or left "
                   "out: a pick on one is not graded by this run".format(len(due) - len(absent), len(due), ", ".join(absent)))
    if extra:
        out.append("ESPN has {} that day and nflverse does not: {}. Graded on ESPN's day".format(
            "a game" if len(extra) == 1 else "{} games".format(len(extra)),
            ", ".join("{} (nflverse: {})".format(g, days.get(g) or "no day") for g in extra)))
    return out


def slate_from_events(events, date, schedule):
    """{game_id: event} for the events whose own Eastern date is `date`, split out
    of fetch_slate so that it is tested with no network.

    An 8:20 PM ET kickoff is stamped the next UTC day (01:20Z) and belongs to `date`.
    An event with no readable time is on no day. A POSTPONED game still listed on
    `date` is kept, and graded POSTPONED; one ESPN has given a new day is not here.

    AN ANSWER WITH NO GAME FOR THE DATE IS "NO GAMES" ONLY WHEN THAT CAN BE TRUE.
    It raises OffDateSlate (a failed fetch: no row, the step fails) when
      * nflverse has games that day and NOT ONE of them is in it. Empty, all on other
        days, undated or not in the join, the answer is not a day off, whatever its
        reason. A game nflverse has on ANOTHER day does not change that: an answer
        that shares nothing with the day's schedule is not a short one;
      * ESPN sent only games from days that do not reach `date`, college's rule: it
        was asked one question and answered another;
      * or ESPN sent games and nflverse sent no season at all, so none of them can be
        joined. An empty file is not a day without football.
    The cost, accepted: when the only game of a day is moved, ESPN's true answer is
    empty while nflverse still has the old day, and the step fails until it
    catches up. Nothing is lost by that: the pick is graded on the new day.

    A GAME THE TWO PUT ON DIFFERENT DAYS IS GRADED ON ESPN'S, and named. That is what
    a real move looks like while nflverse has not caught up, and ESPN's own date is
    what every other league here goes by. Leaving it out would lose the pick: ESPN
    will not list the game on nflverse's day either. It takes one of the day's own
    games beside it, or a day on which nflverse has none, to be believed."""
    ids, due = _by_espn_id(schedule), due_on(schedule, date)
    on, seen = {}, []
    for e in events:
        day, game_id = event_slate_date(e), ids.get(str(e.get("id")))
        if day:
            seen.append(day)
        if game_id and day == date:
            on[game_id] = e
    reached = bool(seen) and min(seen) <= date <= max(seen)
    if (due and not due & set(on)) or (not on and events and not (schedule and reached)):
        raise OffDateSlate("ESPN answered nfl dates={} with {} event{} ({}) and none of the games nflverse has on "
                           "{}: {}".format(date.replace("-", ""), len(events), "" if len(events) == 1 else "s",
                                           "{} to {}".format(min(seen), max(seen)) if seen else "none with a readable date",
                                           date, ", ".join(sorted(due)) or "it has none"))
    return on


def fetch_replay_dates(session, config, pks):
    """{gamePk: date} for a postponed game that has since been played. One
    ranged call rather than one per pk -- see REPLAY_LOOKAHEAD_DAYS."""
    if not pks:
        return {}
    today = datetime.date.today()
    end = today + datetime.timedelta(days=REPLAY_LOOKAHEAD_DAYS)
    id_map = _by_espn_id(_schedule(session, today.isoformat()))
    # BY MONTH -- ESPN stopped serving date ranges on 2026-09-15. See
    # espn_dates. Only runs when a game was postponed.
    events = espn_dates.fetch_window(
        lambda params: {"events": _fetch_events(session, config, params)},
        today, end, params={"limit": espn_dates.SCOREBOARD_LIMIT})
    out = {}
    for e in events:
        game_id = id_map.get(str(e.get("id")))
        if game_id in pks and is_final(e):
            out[game_id] = (e.get("date") or "")[:10]
    return out


# ESPN's event-level `season.type`. Verified live on 2026-09-24 against real
# dates: NFL 2026-09-20 and CFB 2026-09-19 (FBS) are all type 2
# "regular-season"; NFL 2026-01-10 (wild card) and 2026-02-08 (Super Bowl), CFB
# 2025-12-20 (bowls) and 2026-01-19 (the championship) are all type 3
# "post-season". Type 1 is the preseason. Anything else maps to None, so an
# unfamiliar value is never promoted into the regular-season record.
_ESPN_PHASES = {1: "preseason", 2: "regular", 3: "postseason"}


def season_phase(event):
    """This sport's season phase for a slate event -- "regular", "postseason",
    "preseason", or None. See signal_report.season_phase for why picks carry
    it: NFL the playoffs are graded like any other slate, and must not be
    folded into the regular-season record."""
    if not event:
        return None
    return _ESPN_PHASES.get((event.get("season") or {}).get("type"))


def is_final(event):
    """A game that actually finished, with both scores readable.

    Reads the status type's `completed` flag rather than matching a status NAME
    or a detail string -- the lesson cfb_grading records, and it applies here
    for the same reason: an overtime game keeps name=STATUS_FINAL and moves the
    overtime into detail="Final/OT".

    The score check is not redundant with the flag: a game abandoned for
    weather can carry partial scores with completed=false, and a data glitch
    can carry the flag with nulls. Both must fail this rather than grade."""
    if not _status(event).get("completed"):
        return False
    sides = _sides(event)
    return bool(sides) and all(s["score"] is not None for s in sides.values())


def is_called_off(event):
    """Postponed, cancelled, abandoned or suspended -- no result on this date."""
    return _status(event).get("name") in CALLED_OFF_STATES


def live_state(event):
    """A short human status for a game that has not finished."""
    st = _status(event)
    detail = st.get("shortDetail") or st.get("detail") or st.get("description")
    if detail:
        return detail
    date = event.get("date") or ""
    return "Scheduled (kickoff {}Z)".format(date[11:16]) if len(date) >= 16 else "Scheduled"


def observed_facts(event):
    """The raw numbers a verdict can be RE-DERIVED from later, stored per pick,
    so a rule that changes can be re-applied to rows written under the old one."""
    if event is None or not is_final(event):
        return None
    sides = _sides(event)
    home, away = sides["home"]["score"], sides["away"]["score"]
    return {
        "away_score": away, "home_score": home,
        "result": "H" if home > away else ("A" if away > home else "T"),
        "state": _status(event).get("description"),
    }


def _picked_abbr(side):
    """The club a side names -- the leading token, the same rule insights.js's
    sideColor uses, so the card and the ledger cannot disagree about whose pick
    it was."""
    return str(side or "").split(" ")[0]


def grade(pick, event, assume_lines):
    """(result_text, verdict, basis) for one NFL pick against one game.

    `assume_lines` is accepted and ignored: it exists for MLB totals, which
    need a number this repo holds no prices for. Moneyline resolves off the
    result alone, so no UNPRICED verdict is reachable.
    """
    bet_type, side = pick["bet_type"], pick["side"]
    away, home = pick["away_abbr"], pick["home_abbr"]

    if event is None:
        return "not on this date's schedule", "UNRESOLVED", None
    if is_called_off(event):
        st = _status(event)
        text = st.get("description") or "Postponed"
        if pick.get("replayed_on"):
            text += " → played {}".format(pick["replayed_on"][5:])
        return text, "POSTPONED", None
    if not is_final(event):
        return live_state(event), "PENDING", None

    picked = _picked_abbr(side)
    # A pick's side must name a club in this game. If it does not, say so --
    # never fall through to a comparison that scores a malformed side as a
    # clean MISS, the guard every other sport's grade() applies.
    if picked not in (away, home):
        return "side {!r} names neither club".format(side), "UNRESOLVED", None
    if bet_type != "moneyline":
        return "bet type {!r} has no NFL grading rule".format(bet_type), "UNRESOLVED", None

    facts = observed_facts(event)
    result = facts["result"]
    text = "{} {}-{} {}".format(away, facts["away_score"], facts["home_score"], home)

    # A TIE IS A PUSH, NOT A LOSS AND NOT AN ERROR. NFL overtime does not have
    # to produce a winner and about one game a season ends level; every book
    # returns the stake on a tied moneyline. cfb_grading returns UNRESOLVED for
    # the same score line because college football abolished ties in 1996, so
    # there it means the feed is wrong. Same shape, opposite meaning -- which
    # is why these two adapters are separate files rather than one shared
    # "football" grader.
    if result == "T":
        return text + " (tie)", "PUSH", "outcome"

    winner = home if result == "H" else away
    return text, "HIT" if winner == picked else "MISS", "outcome"


def list_markets(scored):
    """Delegates to nfl_signals so `--all-markets` ranks NFL rows by the same
    rules the site did. Imported lazily: signal_report builds its adapter
    registry at import time and should not pull the scoring layer in for a run
    that never grades NFL."""
    import nfl_signals
    return nfl_signals.list_markets(scored)


def top_market(scored, threshold):
    import nfl_signals
    return nfl_signals.top_market(scored, threshold)
