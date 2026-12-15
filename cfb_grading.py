"""CFB's grading adapter for signal_report.py.

Same arrangement epl_grading.py has, and for the same reason: signal_report was
written around MLB's StatsAPI shape (codedGameState, linescore innings) and no
ESPN college-football event answers to any of it. This file supplies CFB's
implementations of the small surface the grading rules need, and signal_report
dispatches through SPORT_ADAPTERS. MLB's and EPL's entries in that registry are
their own functions, unchanged and uncalled from here.

WHAT MAKES CFB DIFFERENT FROM THE OTHER TWO, and why each of these is a rule
rather than an accident:

  ONE MARKET, ONE OUTCOME. Moneyline only, and college football has had
  overtime since 1996 -- a regulation tie goes to OT and OT does not end tied.
  So unlike EPL there is no draw to place inside or outside the bet, and unlike
  MLB there is no total that can land on the number. HIT and MISS are the only
  outcome verdicts reachable, and a tie in the data is treated as UNRESOLVED
  rather than graded, because it means the source is wrong and not that the
  game ended level.

  THE STORE SPANS A WEEK. fetchers/cfb.build_game_entities looks seven days
  ahead (college football is a Saturday sport; a one-date slate leaves the tab
  empty most of the week), so the store holds fixtures for dates other than the
  one being graded. store_spans_dates is True in the adapter for exactly this,
  which makes a pick whose game is not on the graded date DEFERRED rather than
  UNRESOLVED -- the same correction EPL needed.

  THE TEAM STRING IS RESOLVED, NOT READ. A pick's side carries the abbreviation
  fetchers/cfb._team_ref produced from team_meta, which is NOT always ESPN's own
  `team.abbreviation`. Rather than compare two abbreviation vocabularies, both
  sides of the comparison are put through _team_ref, so the pick and the event
  cannot disagree about a program's name by construction.

The verdict vocabulary is signal_report's (HIT / MISS / PUSH / PENDING /
POSTPONED / UNRESOLVED / UNPRICED) and this module returns nothing outside it.
PUSH and UNPRICED are unreachable, per the paragraph above.
"""

import datetime

import requests

import espn_dates
import slate_clock

REQUEST_TIMEOUT = 30
# ESPN status names that mean "no result on this date". Weather is the common
# one in college football (a lightning delay that runs out of daylight), and a
# cancelled non-conference game is never rescheduled at all.
CALLED_OFF_STATES = {"STATUS_POSTPONED", "STATUS_CANCELED", "STATUS_CANCELLED",
                     "STATUS_ABANDONED", "STATUS_SUSPENDED"}
# How far ahead to look for a postponed game that was replayed. Shorter than
# EPL's 120 days on purpose: a college season is thirteen weeks with no midweek
# replay slots, so a postponed game is either made up within a few weeks or
# never played. Looking half a year ahead would only ever find next season.
REPLAY_LOOKAHEAD_DAYS = 45


def _scoreboard_url(config=None):
    """(url, fbs_group) for ESPN's college-football scoreboard.

    Read from config.yaml's `cfb` block, matching how epl_grading gets its
    endpoint, and FALLING BACK to fetchers/cfb's own constants. The fallback is
    not defensive padding: that module needs the same endpoint for the schedule
    fallback and declares it as a module constant, so there are legitimately two
    consumers. tools/verify/test_cfb_grading.py asserts the two agree, which is
    what stops them drifting -- a silent divergence would have the grader
    reading a different endpoint from the builder."""
    from fetchers import cfb
    cfg = (config or {}).get("cfb") or {}
    return (cfg.get("scoreboard_url") or cfb.ESPN_CFB_SCOREBOARD,
            cfg.get("fbs_group", cfb.ESPN_FBS_GROUP))


def _team_abbr(school):
    from fetchers import cfb
    return cfb._team_ref(school)["abbr"]


def _status(event):
    comp = (event.get("competitions") or [{}])[0]
    return (comp.get("status") or {}).get("type") or {}


def _sides(event):
    """{"home": {...}, "away": {...}} with abbr and int score, or {} if the
    event is not a readable two-sided game.

    `abbr` comes from _team_abbr, NOT from ESPN's own abbreviation field -- see
    the module docstring."""
    comp = (event.get("competitions") or [{}])[0]
    out = {}
    for c in comp.get("competitors") or []:
        team = c.get("team") or {}
        try:
            score = int(c.get("score"))
        except (TypeError, ValueError):
            score = None
        school = team.get("location")
        out[c.get("homeAway")] = {"abbr": _team_abbr(school), "name": school,
                                  "score": score}
    return out if set(out) == {"home", "away"} else {}


def fetch_slate(session, config, date):
    """{gamePk: event} for one date, keyed by ESPN's event id as a string.

    THAT KEY IS ALSO CFBD'S. The store is written with whatever `game_id` the
    schedule carried, and the two possible schedule sources turn out to share
    an id space: on 2025-11-15 all 25 ESPN events matched a cfbfastR game_id
    exactly. (25 was the truncated page -- see the limit below -- so that
    check covered 25 games, not the whole Saturday.) So one lookup serves picks made from either source, and a stored
    pick does not have to record which one built it.

    ONE DATE, not the builder's seven-day window -- the grader is asked about a
    specific date and must not pull in a neighbouring Saturday. Picks for the
    rest of the window are handled by store_spans_dates, not by widening this.
    And ESPN's answer is FILTERED to that date (slate_from_events), because in
    bowl season ESPN does not honour the date it is asked for.
    """
    url, group = _scoreboard_url(config)
    # SCOREBOARD_LIMIT, never more: this asked for 1000 until 2026-09-27, and
    # above 500 ESPN silently returns 25 events -- 25 of 65 FBS games that
    # Saturday, so 12 of 17 picks were deferred and never graded.
    r = session.get(url, params={"dates": date.replace("-", ""),
                                 "groups": group, "limit": espn_dates.SCOREBOARD_LIMIT},
                    timeout=REQUEST_TIMEOUT)
    r.raise_for_status()
    return slate_from_events(espn_dates.checked_events(r.json(), what="cfb slate " + date), date)


class OffDateSlate(requests.RequestException):
    """ESPN answered a one-date request with games from other dates only, and
    the asked date lies outside the dates it did return: it ignored the date,
    so this response cannot say whether the date had games.

    A RequestException on purpose: signal_report treats it like any failed
    schedule fetch (die, no ledger row, the step fails), which is what it is.
    A later run that finds the store rolled past the date records the gap as
    no_store, loudly, rather than this run calling it a day with no games."""


def event_slate_date(event):
    """The Eastern slate date of an event's own start instant, or None."""
    stamp = slate_clock.utc_iso((event or {}).get("date"))
    if not stamp:
        return None
    return slate_clock.eastern_date(
        datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00")))


def slate_from_events(events, date):
    """The events whose own Eastern date is `date`, keyed by id.

    ESPN IGNORES THE DATE IN BOWL SEASON (measured 2026-12-15). Every month key
    (202609, 202611, 202612) returned the same 47 postseason events, 12-15 to
    01-25. And the one-date requests the grader makes returned bowl games for
    12-12 and 12-13 on the mornings of 12-13 and 12-14 (the rows prove it: their
    `result` is ESPN's own "12/18 - 2:30 PM EST" status for games played 12-15
    to 12-18), while the same requests returned the right slate by 12-15. Taken
    as given, that put four bowl picks on 12-12's and 12-13's slates, graded
    PENDING by nine runs (six for 12-12, three for 12-13), and left 12-12's real
    game (Army-Navy, no pick) out, so that morning's first run, still reading
    the Army-Navy week's store, found no overlap and recorded a false no_store
    gap. Nothing was lost: PENDING is not counted, and each game is graded under
    its own date once played.

    So the date is enforced here, the way nba_grading has always done it:
      * a game is kept only if its own start is on `date`, Eastern
        (BUFF @ UNT, 02:00Z on 12-16, is a 9 PM ET game on 12-15);
      * an answer with games but none on `date` is trusted as "no games that
        day" only when `date` lies inside the span of dates it did return (a
        bowl block asked about 12-17, a day off between bowls). Outside that
        span ESPN plainly answered another question, and this raises
        OffDateSlate rather than grade nothing.
    An empty answer is still "no games" (12-13, 12-14 and 12-17 return none).

    ON A NORMAL DAY THIS REMOVES NOTHING (measured 2026-12-15): every one of
    the 958 events ESPN listed on the 151 days 2025-08-23..2026-01-20, one
    request a day, was on its own Eastern date. That includes Hawaii's late
    home kickoffs (03:59Z in September is 11:59 PM EDT; 04:00Z in November is
    11 PM EST), and the 9 PM ET bowls stamped the next UTC day.
    """
    on, seen = {}, []
    for e in events:
        day = event_slate_date(e)
        if day:
            seen.append(day)
        if e.get("id") and day == date:
            on[str(e["id"])] = e
    if events and not on and seen and not (min(seen) <= date <= max(seen)):
        raise OffDateSlate(
            "ESPN answered cfb dates={} with {} event{} from {} to {}, none on {}: "
            "it ignored the date".format(date.replace("-", ""), len(events),
                                         "" if len(events) == 1 else "s",
                                         min(seen), max(seen), date))
    return on


def fetch_replay_dates(session, config, pks):
    """{gamePk: date} for a postponed game that has since been played.

    One ranged call rather than one per pk, same as EPL's. See
    REPLAY_LOOKAHEAD_DAYS for why the range is much shorter here.
    """
    if not pks:
        return {}
    url, group = _scoreboard_url(config)
    today = datetime.date.today()
    end = today + datetime.timedelta(days=REPLAY_LOOKAHEAD_DAYS)
    # BY MONTH -- ESPN stopped serving date ranges on 2026-09-15. See
    # espn_dates. This path only runs when a game was postponed, so it would
    # have failed the first time it was needed, which is the worst time.
    # A college month is 290-330 FBS events, so the limit matters most here.
    def _get(params):
        r = session.get(url, params=params, timeout=REQUEST_TIMEOUT)
        r.raise_for_status()
        return {"events": espn_dates.checked_events(r.json(), what="cfb replay " + params["dates"])}

    out = {}
    for e in espn_dates.fetch_window(_get, today, end,
                                     params={"groups": group, "limit": espn_dates.SCOREBOARD_LIMIT}):
        pk = str(e.get("id"))
        if pk in pks and is_final(e):
            out[pk] = (e.get("date") or "")[:10]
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
    it: CFB bowls and the playoff are graded like any other slate, and must not be
    folded into the regular-season record."""
    if not event:
        return None
    return _ESPN_PHASES.get((event.get("season") or {}).get("type"))


def is_final(event):
    """A game that actually finished, with both scores readable.

    Reads the status type's `completed` flag rather than matching a status
    NAME or a detail string, the same lesson epl_grading records. On this
    endpoint an overtime game keeps name=STATUS_FINAL and moves the overtime
    into detail="Final/OT" (verified on a real one: SMU 26-20 Miami, in the
    fixture) -- so a grader matching on `detail == "Final"` would defer every
    overtime result, and college football reaches overtime often. The flag is
    correct in both cases and costs nothing.

    The score check is not redundant with the flag: a game called for weather
    can carry partial scores with completed=false, and a data glitch can carry
    the flag with nulls. Both must fail this rather than grade as a result.
    """
    if not _status(event).get("completed"):
        return False
    sides = _sides(event)
    return bool(sides) and all(s["score"] is not None for s in sides.values())


def is_called_off(event):
    """Postponed, cancelled, abandoned or suspended -- never a result on this
    date."""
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
    """The raw numbers a verdict can be RE-DERIVED from later, stored per pick.

    Same purpose as MLB's and EPL's: a rule that changes later must be
    re-applicable to rows written under the old one. `result` is stored
    alongside the scores even though it is derivable from them, because it is
    what the grading rule branches on.
    """
    if event is None or not is_final(event):
        return None
    sides = _sides(event)
    home, away = sides["home"]["score"], sides["away"]["score"]
    return {
        "away_score": away, "home_score": home,
        "result": "H" if home > away else ("A" if away > home else "T"),
        "state": _status(event).get("description"),
    }


def _picked_abbr(side, away=None, home=None):
    """The program a side names -- the leading token, the same rule
    insights.js's sideColor uses to tint a market chip, so the card and the
    ledger cannot disagree about whose pick it was. CFB sides are a bare abbr
    today; this keeps working if a compound side is ever added.

    A SIDE THAT IS EXACTLY ONE OF THE TWO PROGRAMS IS TAKEN WHOLE. A program
    team_meta has no abbreviation for goes by its school name, and the leading
    token of "Sacramento State" is "Sacramento", which names neither side --
    so every pick on such a team was recorded UNRESOLVED. Found 2026-09-27:
    Sacramento State (2026-09-12) and North Dakota State (2026-09-19)."""
    text = str(side or "")
    if text and text in (away, home):
        return text
    return text.split(" ")[0]


def grade(pick, event, assume_lines):
    """(result_text, verdict, basis) for one CFB pick against one game.

    `assume_lines` is accepted and ignored: it exists for MLB totals, which
    need a number this repo holds no prices for. Moneyline resolves off the
    result alone, so no UNPRICED verdict is reachable here.
    """
    bet_type, side = pick["bet_type"], pick["side"]
    away, home = pick["away_abbr"], pick["home_abbr"]

    if event is None:
        return "not on this date's schedule", "UNRESOLVED", None
    if is_called_off(event):
        st = _status(event)
        text = st.get("description") or "Postponed"
        if pick.get("replayed_on"):
            # Month-day only: the year is in the report header already and the
            # full ISO date pushes this row past the RESULT column.
            text += " → played {}".format(pick["replayed_on"][5:])
        return text, "POSTPONED", None
    if not is_final(event):
        return live_state(event), "PENDING", None

    picked = _picked_abbr(side, away, home)
    # A pick's side must name a program in this game. If it does not, say so --
    # never fall through to a comparison that would score a malformed side as a
    # clean MISS, which is the guard MLB's and EPL's grade() both apply.
    if picked not in (away, home):
        return "side {!r} names neither program".format(side), "UNRESOLVED", None
    if bet_type != "moneyline":
        return "bet type {!r} has no CFB grading rule".format(bet_type), "UNRESOLVED", None

    facts = observed_facts(event)
    result = facts["result"]
    text = "{} {}-{} {}".format(away, facts["away_score"], facts["home_score"], home)

    # A TIE IS NOT A RESULT IN THIS SPORT. Overtime has settled every regulation
    # tie since 1996, so a level final score means the source is wrong, not that
    # the game ended level. Grading it MISS would write a confident wrong
    # verdict into an append-only ledger; UNRESOLVED says what is actually true.
    if result == "T":
        return text + " (tie -- not possible in regulation+OT; source suspect)", "UNRESOLVED", None

    winner = home if result == "H" else away
    return text, "HIT" if winner == picked else "MISS", "outcome"


def list_markets(scored):
    """Delegates to cfb_signals so `--all-markets` ranks CFB rows by the same
    rules the site did. Imported lazily: signal_report builds its adapter
    registry at import time and should not pull the scoring layer in for a run
    that never grades CFB."""
    import cfb_signals
    return cfb_signals.list_markets(scored)


def top_market(scored, threshold):
    import cfb_signals
    return cfb_signals.top_market(scored, threshold)
