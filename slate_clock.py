"""THE SLATE BOUNDARY: one definition of "which day's games is this?".

WHY THIS FILE EXISTS. It did not, and the two halves of the pipeline disagreed.
generate_insights stamped a store with `generated_at.date()` -- a UTC date,
because generate_stats builds `generated_at` as datetime.now(timezone.utc) --
while signal_report asked for yesterday in US/Eastern. Those agree only for a
run landing between about 04:00 and 23:59 UTC, which the workflow's 13:40 and
15:40 cron entries comfortably do.

Then GitHub started firing them nine to eleven hours late, and both landed
either side of UTC midnight. On 2026-08-27 the 23:02Z run and the 00:34Z run
computed the SAME `yesterday_et` (2026-08-26, correctly, since both were still
2026-08-27 in Eastern) -- so no run ever asked about 2026-08-27 -- while the
second one rolled the store forward to a UTC date of 2026-08-28. By the time a
run did ask for 2026-08-27, its pre-game snapshot was gone. Two days of MLB
picks (2026-08-27 and 2026-08-28) went ungraded, and the ledger recorded them
as `no_store` gaps that no replay can honestly fill.

EASTERN IS THE RIGHT BOUNDARY, and not by convention. It is the boundary the
leagues themselves use: a game at 10pm Eastern on the 28th is on the 28th's
slate even though it is already the 29th in UTC, and MLB's StatsAPI returns it
under date=2026-08-28. It is also what the site displays (`start` is rendered
in ET) and what signal_report has always graded against.

So the rule is: ANYTHING that names a slate uses this module. A caller that
wants "the date whose games these are" must not reach for .date() on a UTC
timestamp, however obvious that looks.
"""

import datetime

# Fixed-offset fallback for a host with no tzdata. EDT, not EST, because the
# only thing this changes is which side of midnight a late-evening run lands
# on, and the seasons this repo covers (MLB, EPL, CFB) run overwhelmingly
# through the daylight-saving half of the year. Getting it wrong shifts a
# result by an hour, never by a day, for any run outside 23:00-01:00 UTC.
_FALLBACK = datetime.timezone(datetime.timedelta(hours=-4))
_ZONE = "America/New_York"


def eastern_now():
    """Now, in US/Eastern."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.datetime.now(ZoneInfo(_ZONE))
    except Exception:  # no tzdata available
        return datetime.datetime.now(_FALLBACK)


def eastern_date(when=None):
    """The SLATE DATE for `when` (a tz-aware datetime), as YYYY-MM-DD.

    Pass the run's `generated_at` and get the date whose games it is building.
    Passing a naive datetime is a caller bug and raises rather than guessing a
    zone -- a silent guess here is exactly the class of error this module was
    written to end.
    """
    if when is None:
        return eastern_now().date().isoformat()
    if when.tzinfo is None:
        raise ValueError(
            "slate_clock.eastern_date needs a timezone-aware datetime; got a naive "
            "one, which cannot be converted without inventing a zone")
    try:
        from zoneinfo import ZoneInfo
        return when.astimezone(ZoneInfo(_ZONE)).date().isoformat()
    except Exception:  # no tzdata available
        return when.astimezone(_FALLBACK).date().isoformat()


def eastern_stamp(when):
    """'Dec 21, 12:01 PM ET' for a tz-aware instant: how old a source is, for a
    reader."""
    try:
        from zoneinfo import ZoneInfo
        local = when.astimezone(ZoneInfo(_ZONE))
    except Exception:  # no tzdata available
        local = when.astimezone(_FALLBACK)
    return "{} {}, {}:{:02d} {} ET".format(local.strftime("%b"), local.day, local.hour % 12 or 12,
                                          local.minute, "AM" if local.hour < 12 else "PM")


def yesterday():
    """The slate date one day back -- what a grading run means by "yesterday"."""
    return (eastern_now().date() - datetime.timedelta(days=1)).isoformat()


# NOTHING GRADES "YESTERDAY" UNTIL ITS LAST GAME CAN HAVE ENDED (2026-12-12).
#
# Once the Eastern date turns, "yesterday" names a slate whose late games may
# still be on. A run in that window grades them PENDING, and the same run's
# regenerate then rolls the store forward to the new slate. The PENDING rows
# stick: every later run finds the date "already graded" with no store left to
# re-grade it from (daily-stats-and-grade.yml's header has called an 02:00 ET
# run unsafe since August for exactly this reason).
#
# It happened on 2026-12-11. GitHub's own copy of the 12-10 15:40 UTC entry
# arrived at 05:04 UTC, 00:04 ET, about 13 hours late (clock.yml had already
# run that slot on time). It graded 12-10 with three NBA games still being
# played ("8:48 - 3rd", "End of 3rd", "10:27 - 4th"), so MIN -408, LAL -248
# and HOU -405 were left PENDING, and the two that lost were missing from the
# record until they were re-graded from that commit's store.
#
# 04:00 ET, measured against the latest finishes: the latest late-night
# kickoff in November 2025 was 03:30 UTC (CFB), finishing around 07:00 UTC,
# 02:00 EST; NBA's latest tips are 10:30 PM ET (HOU @ LAC on 12-10 was in the
# 3rd quarter at 00:04 ET) and end near 1 AM ET. The daily workflow's first
# entry, 10:00 UTC, is 05:00 EST / 06:00 EDT, so no scheduled slot is held:
# only a late or manual run in the small hours is.
GRADING_HOLD_UNTIL_HOUR = 4


def grading_hold(when=None):
    """True from midnight to GRADING_HOLD_UNTIL_HOUR Eastern: a run then must
    neither grade yesterday nor regenerate past it. `when` is tz-aware (a naive
    one raises, as in eastern_date); None means now.

    Before midnight is not held. A run at 11 PM ET grades the day before
    yesterday, final long ago, and its regenerate leaves a started slate frozen
    (generate_insights._games_store_writable)."""
    if when is None:
        local = eastern_now()
    else:
        if when.tzinfo is None:
            raise ValueError(
                "slate_clock.grading_hold needs a timezone-aware datetime; got a naive "
                "one, which cannot be converted without inventing a zone")
        try:
            from zoneinfo import ZoneInfo
            local = when.astimezone(ZoneInfo(_ZONE))
        except Exception:  # no tzdata available
            local = when.astimezone(_FALLBACK)
    return local.hour < GRADING_HOLD_UNTIL_HOUR


# How far past an empty fixture window a slate may be pulled forward from.
#
# Two weeks, and both bounds are deliberate. Short enough that a genuine
# offseason still shows an EMPTY tab -- "nothing on" is information, and a
# college football Games tab quietly displaying September's opener all through
# March would be worse than a blank one. Long enough to cover every real
# in-season gap: an NFL preseason tail (nine days on the 2026 calendar), an EPL
# international break, the CFB midweek desert, a bye.
SLATE_LOOKAHEAD_DAYS = 14


def kickoff_label(time_label, date_iso, today=None):
    """A kickoff string that says WHICH DAY, for the sports whose tab spans one.

    MLB's Games tab is one date, so "4:05 PM ET" is unambiguous there and
    fetchers/mlb keeps emitting exactly that. The other three are not: NFL's
    window covers Thursday to Monday, CFB's a whole week, EPL's a round from
    Friday to Monday -- and they refresh on the pipeline's schedule, not per
    fixture. A reader looking at "1:00 PM ET" on a card had no way to tell
    whether that was today, Sunday, or the Monday nighter, and no way to tell a
    stale card from a current one.

    Returns "Sun Sep 13 - 1:00 PM ET". `today` (a YYYY-MM-DD string, defaulting
    to the current slate date) is accepted so a caller can pass its own notion
    of now; it is NOT used to substitute the word "Today", deliberately. These
    strings are written into the committed store that signal_report grades from
    days later, so a relative word would age into a lie -- the one place a date
    must be absolute is the one place it gets read back.

    Degrades to `time_label` unchanged when the date is missing or unparseable,
    and returns None when there is no time either, which is what every caller
    already handles.
    """
    if not date_iso:
        return time_label
    try:
        day = datetime.date.fromisoformat(str(date_iso)[:10])
    except (TypeError, ValueError):
        return time_label
    # "Sun Sep 13" -- weekday first because that is how a football week is read,
    # and no year because every fixture these tabs show is inside a fortnight.
    stamp = "{} {} {}".format(day.strftime("%a"), day.strftime("%b"), day.day)
    return "{} \u00b7 {}".format(stamp, time_label) if time_label else stamp


def first_week(rows, week_of):
    """`rows` narrowed to the earliest week present among them.

    WHY A DATE WINDOW IS NOT ENOUGH ON ITS OWN. window_start picks where a
    slate begins, and the caller takes everything within its own window length
    of that. For a sport played on a weekly cycle that window cannot help
    straddling a week boundary: seven days from a Saturday reaches the
    FOLLOWING Thursday, so the college slate showed all of week 3 and all of
    week 4 at once -- 104 games on a 52-game Saturday -- and the NFL tab showed
    week 2 with a week-3 Thursday nighter sitting in it. Both are real fixtures
    correctly scored; they are just not this week's slate, and a reader cannot
    tell which is which.

    Shortening the window is the wrong fix: it is what makes the tab survive
    the gaps (a Tuesday in college football has no fixtures within a day or
    two of it), and window_start's fall-forward depends on it. The window
    decides WHICH SLATE; this decides WHERE THAT SLATE ENDS. Both are needed.

    `week_of(row)` returns any sortable key -- an int, or a tuple where the
    season type leads, since college football restarts postseason weeks at 1
    and a bare week number would sort a bowl ahead of September. Returning
    None means "cannot classify": those rows are KEPT rather than dropped,
    because a schedule row with no usable week is a feed problem and silently
    vanishing is the worse failure of the two.

    Returns a new list in the caller's original order."""
    # Keyed once and zipped rather than re-called per comparison: `week_of`
    # parses a feed field, and an `or`-based default would also mistake a
    # falsy-but-valid key (week 0 -- college football has one) for "unknown".
    keyed = [(r, week_of(r)) for r in rows]
    present = [k for _, k in keyed if k is not None]
    if not present:
        return list(rows)
    first = min(present)
    return [r for r, k in keyed if k is None or k == first]


def window_start(available_dates, start, window_days,
                 lookahead_days=SLATE_LOOKAHEAD_DAYS):
    """Where a fixture window should actually begin.

    Normally `start` -- today. But a window tuned for a sport's usual cadence
    goes blank in any gap longer than itself, and then the tab shows nothing
    while the fixtures it would show are sitting in the schedule already,
    fully scoreable. That is what happened to NFL: the season opened nine days
    out, the window reached seven, and week 1 -- the most anticipated slate of
    the year, whose picks come from last season's margin and could not change
    between now and kickoff -- rendered as an empty tab for two days.

    So: if nothing falls inside [start, start + window_days], jump to the
    NEXT date that has fixtures and let the caller window from there. The
    caller keeps its own window length, so this shows the next SLATE rather
    than a single next game -- pulling NFL forward to 2026-09-09 picks up the
    whole of week 1 (Wed, Thu, Sun, Mon), not just the Wednesday opener.

    Returns `start` unchanged when the window already has fixtures, and also
    when the next one is further off than `lookahead_days` -- see
    SLATE_LOOKAHEAD_DAYS for why an offseason must stay visibly empty.

    `available_dates` is any iterable of YYYY-MM-DD strings; unparseable and
    empty entries are ignored rather than raising, since they come from feeds.
    """
    try:
        begin = datetime.date.fromisoformat(start)
    except (TypeError, ValueError):
        return start
    window_end = begin + datetime.timedelta(days=window_days)
    horizon = begin + datetime.timedelta(days=lookahead_days)
    upcoming = []
    for raw in available_dates or ():
        try:
            day = datetime.date.fromisoformat(str(raw)[:10])
        except (TypeError, ValueError):
            continue
        if day >= begin:
            upcoming.append(day)
    if not upcoming:
        return start
    if any(day <= window_end for day in upcoming):
        return start                      # the window already has fixtures
    nxt = min(upcoming)
    return nxt.isoformat() if nxt <= horizon else start


def utc_iso(stamp):
    """A feed's start instant as 'YYYY-MM-DDTHH:MM:SSZ', or None.

    Accepts what the feeds send: ESPN's '2026-11-12T00:30Z', cfbfastR's
    '2026-11-14T17:00:00.000Z', an offset form. A stamp with NO zone is
    refused (None) rather than guessed: the one reader of this value hides a
    bet once its game has started, and a start read five hours wrong hides a
    live bet or shows a dead one.

    WHY THE ENTITIES CARRY THIS (2026-11-12). `start` is a label for people
    ('Sun Nov 15 - 1:00 PM ET', no year, no zone arithmetic), and until now it
    was the only start time in the payload. The page is static between
    deploys, so at 11:44 PM on 2026-11-11 the Bets tab still listed two
    7:30 PM kickoffs as bets to place. A machine-readable instant lets the
    page compare against the reader's own clock."""
    if not stamp:
        return None
    try:
        when = datetime.datetime.fromisoformat(str(stamp).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if when.tzinfo is None:
        return None
    return when.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def eastern_to_utc_iso(date_iso, time_hhmm):
    """utc_iso for a wall-clock Eastern date and time (nflverse's `gameday` and
    `gametime` columns, documented as Eastern). None when either is missing or
    unreadable, or when the host has no tzdata: the fixed-offset fallback this
    module uses elsewhere is an hour wrong for half the year, which is
    harmless for 'which day' and not for 'has it kicked off'."""
    if not date_iso or not time_hhmm:
        return None
    try:
        day = datetime.date.fromisoformat(str(date_iso)[:10])
        hh, mm = (int(x) for x in str(time_hhmm).split(":")[:2])
        from zoneinfo import ZoneInfo
        local = datetime.datetime(day.year, day.month, day.day, hh, mm, tzinfo=ZoneInfo(_ZONE))
    except Exception:  # noqa: BLE001 -- unreadable input or no tzdata: say nothing
        return None
    return local.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
