"""Price checks after the morning's one: noon and 6 PM Eastern, and one the owner can
ask for (owner, 2026-12-22). OFF until `line_shop.extra_checks.active` is true.

WHY. The day's one paid check is at 5 AM and its answer lasts 15 minutes, a median 14
hours before the games (docs/price-availability.md). Whether a later look finds better
bets, or only more of them, is what price_study.py measures. IT RUNS 30 DAYS AND STOPS:
after its last day this file buys nothing, on a schedule or for the owner.

THE FILE IS ITS OWN, data/price_checks.jsonl, and append-only. The morning's rows stay
in data/line_prices.jsonl and nothing is added there, because the forward test reads
that file from `main` for its 4:35 PM predictions (experiment/capture.py), and the paper
models, the edge record and the book survey read it too. A noon price in it would have
moved the market chance under running tests. The page alone reads both.

THE CREDITS (500 a month, free plan). A check costs one credit a sport. In this order:
  1. never at or below line_shop.reserve_credits (150);
  2. the mornings still to come are paid for first, then noon and 6 PM, each counted at
     its dearest, one credit for every sport;
  3. what is left is the owner's. A check he asks for that would eat into 1 or 2 is
     refused, with the numbers.
The balance is read from the provider (a free call) just before anything is bought. A
balance that cannot be read buys nothing. The month's credits come back on the 1st, by
the provider's own words (the-odds-api.com/manage/faqs.html, read 2026-12-22).

A SPORT IS BOUGHT ONLY IF A BET COULD COME OF IT: a game still to start today, with a
current DraftKings price, one side of it in the range the betting rule allows. For a
check the owner asks for, any time in the next 24 hours.

ONCE A WINDOW, AND NEVER TWICE FOR THE SAME QUARTER HOUR. A scheduled window is bought
once per sport and day. A check asked for while a sport's prices are still good buys
nothing for that sport. THE SCHEDULE COMES FIRST: from 20 minutes before 5 AM, noon or 6
PM until that check is in, the owner's button buys nothing (found by the owner's
reviewer: 11:54 by hand and 12:01 on schedule bought the same two leagues twice). Runs
queue behind one another (price-check.yml), each reading what the last one committed, so
two taps cannot buy twice.

WHY NOTHING WAS BOUGHT IS ON RECORD, one word each: no_game, no_price, out_of_range,
no_credits, provider, not_loaded. "There was nothing to look at" and "we could not look" are different
answers, and the study counts them apart. A failed call is made again for
four minutes, and stays owed until its window closes.

THE KEY never leaves the Actions secret. The button on the page is a link to GitHub,
where only the owner's own sign-in can start the job; the job checks again who did.

  python3 price_checks.py --due --trigger schedule     is one due? free, offline
  python3 price_checks.py --check --trigger manual     buy it (needs ODDS_API_KEY)
  python3 price_checks.py --deploy                     put it on the page
  python3 price_checks.py --record                     have the recorder read that page
  python3 price_checks.py --follow                     how long a bet's price lasted (free)
"""

import argparse
import datetime
import json
import os
import sys
import time
import zoneinfo

import line_shop
import price_study
import slate_clock

ROOT = os.path.dirname(os.path.abspath(__file__))
LOG_PATH = os.path.join(ROOT, "data", "price_checks.jsonl")
FOLLOW_PATH = os.path.join(ROOT, "data", "price_follow.jsonl")
UTC = datetime.timezone.utc
EASTERN = zoneinfo.ZoneInfo("America/New_York")
NOW_URL = "https://github.com/ryanbuckley21/sports-pulse/actions/workflows/check-prices-now.yml"
REVIEW_URL = "https://github.com/ryanbuckley21/sports-pulse/blob/main/reports/price-checks/" + price_study.REVIEW
SCHEDULE, MANUAL = "schedule", "manual"
MORNING = "morning"
# A scheduled check belongs to the hour that begins at its time. The clock starts it
# within five minutes. GitHub's own copy of the same entry comes hours late, and a
# "noon" price from 3 PM would be another question.
OPEN_FOR = datetime.timedelta(hours=1)
# Too close to the start to be read, opened and bet: the page takes about two minutes.
LEAD = datetime.timedelta(minutes=10)
# The daily job's first line is 10:00 UTC, which is 5 AM in New York in winter and 6 in
# summer. Everything else here is by the Eastern clock.
MORNING_UTC = 10
# HOW LONG BEFORE A SCHEDULED CHECK THE BUTTON STOPS: as long as a bought price is good,
# and five minutes for the job to get from the tap to the purchase. It was 5 minutes in
# all, so prices bought at 11:54 were bought again at 12:01 while still good. It starts
# again when that check is in, or when its hour is over. A tap could also LOSE the
# scheduled one: GitHub keeps one run waiting, and a second tap would take its place.
BEFORE = line_shop.QUOTE_TTL + datetime.timedelta(minutes=5)
# "Usage credits are automatically reset on the first of every month" (the provider's
# FAQ, read 2026-12-22; an earlier version of this file said it did not say). THE HOUR IS
# NOT GIVEN and no reset has been seen here yet. On the last day of a month they may be
# back already (midnight UTC is 7 PM in New York), and what a tap then spends is the new
# month's. So that day the button is held to ALL of the next month's checks as well.
# Without it, taps on the evening of December 31 took January's (test_price_checks plays
# both months through). WHAT IS LEFT OPEN: were they back only after 10:40 AM Eastern on
# the 1st, and every spare credit gone by then, that morning would go without its check.
TOMORROW = datetime.timedelta(days=1)
# A call that failed is made again after these seconds. Never one the provider refused
# (a bad key, a bad request), and never one it charged for all the same.
AGAIN_AFTER = (15, 60, 180)


def _iso(when):
    return when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _day(when):
    return datetime.date.fromisoformat(slate_clock.eastern_date(when))


def load(path=LOG_PATH):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def append(rows, path=LOG_PATH):
    if rows:
        with open(path, "a", encoding="utf-8") as fh:
            for row in rows:
                fh.write(json.dumps(row, sort_keys=True) + "\n")


def settings(config):
    """The switch and the times. A window is a name and its Eastern hour."""
    block = ((config or {}).get("line_shop") or {}).get("extra_checks") or {}
    return {"active": block.get("active") is True, "windows": dict(block.get("windows") or {})}


def for_page():
    """Every price the PAGE may show: the morning's and the later ones. Nothing but the
    page's build may read this; see THE FILE IS ITS OWN."""
    return line_shop.load() + load()


def receipts():
    """The same rows for the RECORDER, which reads no price from them: which purchase an
    answer rests on, and what that purchase should have put on the page."""
    return line_shop.load() + load()


# -------------------------------------------------------------- when one is due

def _at(day, hour):
    return datetime.datetime.combine(day, datetime.time(hour), EASTERN)


def _opens(day, name, config):
    """When that day's check of this name begins."""
    if name == MORNING:
        return datetime.datetime.combine(day, datetime.time(MORNING_UTC), UTC)
    return _at(day, settings(config)["windows"][name])


def window_now(now, config):
    """The scheduled window open at this moment, or None."""
    for name, hour in settings(config)["windows"].items():
        opens = _at(_day(now), hour)
        if opens <= now < opens + OPEN_FOR:
            return name
    return None


def _done(rows, day):
    """{(window, sport)} with nothing left to buy on this Eastern day: bought, passed over,
    or failed AND CHARGED. A call that failed for nothing is still owed while its window is
    open. The first version left out the second kind, so a league charged for at 12:03 was
    bought again by the run of 12:08 (found by the owner's reviewer, 2026-12-23)."""
    return {(r["window"], r["sport"]) for r in rows if r["type"] == "run" and r["trigger"] == SCHEDULE and r["capture_date"] == str(day) and line_shop.paid_for(r)}


def _first_call(now, config, morning, rows):
    """The scheduled check that comes before anything asked for now, or None. One that is
    20 minutes off or less, or whose hour has begun and which is not in yet."""
    day, sports = _day(now), set(line_shop.settings(config)["sports"])
    for name in [MORNING] + sorted(settings(config)["windows"]):
        if not _opens(day, name, config) - BEFORE <= now < _opens(day, name, config) + OPEN_FOR:
            continue
        # The morning buys every league it is going to in one go, and leaves no row for
        # one without a game. A later check leaves a row for each.
        done = any(day_ == str(day) for _, day_ in line_shop._done_keys(morning)) if name == MORNING else {(name, s) for s in sports} <= _done(rows, day)
        if not done:
            return name
    return None


def due(trigger, now, config, rows, study, morning=()):
    """(window, None), or (None, why not). Free, and asked before anything is built."""
    if not settings(config)["active"]:
        return None, "extra price checks are switched off (config.yaml, line_shop.extra_checks.active)"
    why = price_study.closed(study, _day(now))
    if why:
        return None, why
    every = {s for s in line_shop.settings(config)["sports"]}
    if trigger == MANUAL:
        name = _first_call(now, config, list(morning), rows)
        if name:
            return None, "the {} check comes first, and will be on the page a few minutes after it runs. If it does not, ask again after {} Eastern".format(
                {"evening": "6 PM"}.get(name, name), (_opens(_day(now), name, config) + OPEN_FOR).astimezone(EASTERN).strftime("%-I %p"))
        return MANUAL, None
    window = window_now(now, config)
    if window is None:
        return None, "not a check time: it is {} Eastern".format(now.astimezone(EASTERN).strftime("%H:%M"))
    if {(window, s) for s in every} <= _done(rows, _day(now)):
        return None, "today's {} check has been made".format(window)
    return window, None


# ------------------------------------------------------------------ the credits

def _month_end(day):
    return (day.replace(day=28) + datetime.timedelta(days=4)).replace(day=1) - datetime.timedelta(days=1)


def budget(left, now, config, morning, rows, study):
    """What the balance is already promised to, and what is left of it.
      mornings   the 5 AM checks to the end of the month
      scheduled  every check, noon and 6 PM too, to the end of the month tomorrow is in
      spare      for the owner: the balance less the reserve and less `scheduled`
    `through` is the last day `scheduled` counts."""
    cfg, windows = line_shop.settings(config), settings(config)
    today = _day(now)
    near, through = _month_end(today), _month_end(today + TOMORROW)
    taken = line_shop._done_keys(morning)
    counted = {"near": 0, MORNING: 0, "later": 0}
    day = today
    while day <= through:
        done = _done(rows, day)
        for sport in cfg["sports"]:
            counted[MORNING] += (sport, str(day)) not in taken
            counted["near"] += day <= near and (sport, str(day)) not in taken
            if windows["active"] and not price_study.closed(study, day):
                counted["later"] += sum((name, sport) not in done and _at(day, hour) + OPEN_FOR > now for name, hour in windows["windows"].items())
        day += datetime.timedelta(days=1)
    scheduled = counted[MORNING] + counted["later"]
    return {"left": left, "reserve": cfg["reserve_credits"], "mornings": counted["near"], "scheduled": scheduled, "through": str(through),
            "spare": None if left is None else max(0, left - cfg["reserve_credits"] - scheduled)}


def last_balance(morning, rows):
    """The balance the provider gave with its newest answer, or None."""
    seen = [r for r in morning + rows if r["type"] == "run" and r.get("credits_left") is not None]
    return max(seen, key=lambda r: r["captured_at"])["credits_left"] if seen else None


# ----------------------------------------------------------- which sports to buy

def eligible(data, sport, now, trigger, rows=()):
    """({game id: start} for each game a bet could come of, None), or ({}, (code, why not)).
    `no_game` and `out_of_range` mean there was nothing to look at. `no_price` means we do
    not know: there is a game, and its DraftKings price is missing or old.

    AN EMPTY LIST IS NOT A DAY OFF UNTIL SOMETHING SAYS SO (2026-12-22, found rereading
    this). A league whose games failed to load looks exactly like one that is not playing,
    and was written down as "no game left today", which the study counts as nothing to
    look at. `not_loaded`: the build says it failed, or a check earlier today priced a game
    that should still be to come and is not on the list. Such a game beside others that
    are there is asked for with them, so that the check is short by it. (One that was
    postponed since looks the same from here. It is said, and somebody looks.)"""
    until = now + datetime.timedelta(hours=24) if trigger == MANUAL else _at(_day(now) + datetime.timedelta(days=1), 0)
    soon = {str(g["id"]) for g in line_shop.board_games(data, sport, now + LEAD) if line_shop._instant(g["start_utc"]) < until}
    listed = {str(g["id"]) for g in (data.get("insights") or {}).get("games") or [] if g.get("sport") == sport}
    low, high = line_shop.EDGE_BAND
    gone = {str(r["game"]["id"]): r["game"]["start_utc"] for r in rows if r["type"] == "snapshot" and r["sport"] == sport and _day(line_shop._instant(r["captured_at"])) == _day(now)
            and now + LEAD < line_shop._instant(r["game"]["start_utc"]) < until and str(r["game"]["id"]) not in listed
            and any(low <= a <= high for a in (r["prices"].get("draftkings") or {}).values() if isinstance(a, (int, float)))}
    if sport in ((data.get("insights") or {}).get("games_failed") or ()):
        return {}, ("not_loaded", "its games did not load, so nobody knows what there was to check")
    lost = "not_loaded", "{} game{} priced earlier today {} no longer on the list ({}): it did not load in full, or {} postponed".format(
        len(gone), "" if len(gone) == 1 else "s", "is" if len(gone) == 1 else "are", ", ".join(sorted(gone)), "it was" if len(gone) == 1 else "they were")
    if not soon:
        return {}, lost if gone else ("no_game", "no game left {}".format("in the next 24 hours" if trigger == MANUAL else "today"))
    legs = [l for l in ((data.get("insights") or {}).get("bets") or {}).get("legs") or [] if l["sport"] == sport and str(l["id"]) in soon]
    legs = [l for l in legs for read in [line_shop._instant(l.get("price_captured_at"))] if read and now - line_shop.QUOTE_TTL < read <= now]
    if not legs:
        return {}, ("no_price", "no current DraftKings price on its games")
    legs = [l for l in legs if low <= l["american"] <= high]
    if not legs:
        return {}, lost if gone else ("out_of_range", "no price from {} to +{}, so no bet could come of it".format(low, high))
    return dict(gone, **{str(l["id"]): l["start_utc"] for l in legs}), None


def wanted_this_morning(data, sport, now):
    """({game id: start}, None) for the games of today the 5 AM answer should price, or
    ({}, why there are none). THE SAME RULE AS A LATER CHECK (`eligible`), but for one thing:
    with no current DraftKings price of ours the league is still asked about, so every game
    of today is wanted. The morning also prices games of other days, and is not short by
    those: a feed that has not opened tomorrow's games has left nothing out."""
    games, no = eligible(data, sport, now, SCHEDULE)
    if no and no[0] == "no_price":
        midnight = _at(_day(now) + datetime.timedelta(days=1), 0)
        return {str(g["id"]): g["start_utc"] for g in line_shop.board_games(data, sport, now + LEAD) if line_shop._instant(g["start_utc"]) < midnight}, None
    return games, no[0] if no else None


def _still_good(sport, now, rows):
    """Minutes since this sport's prices were last bought, if they are still good."""
    ages = [now - line_shop._instant(r["captured_at"]) for r in rows if r["type"] == "run" and r["sport"] == sport and r.get("credits_used") and not r.get("failed")]
    ages = [a for a in ages if a < line_shop.QUOTE_TTL]
    return int(min(ages).total_seconds() // 60) if ages else None


def _refused(exc):
    """Whether the provider answered and said no: a bad key or request stays bad."""
    status = getattr(getattr(exc, "response", None), "status_code", None)
    return status is not None and 400 <= status < 500 and status not in (408, 429)


def _tried(call, sleep, stop=lambda: False, late=lambda: None):
    """(answer, None), or (None, what went wrong) after the last try. `late` says why it may
    not be made again now, after the wait."""
    for wait in AGAIN_AFTER + (None,):
        try:
            return call(), None
        except Exception as exc:  # noqa: BLE001 -- said, and kept beside what did work
            why = "{}: {}".format(type(exc).__name__, str(exc)[:160])
            if stop() or wait is None or _refused(exc):
                return None, why
            sleep(wait)
            if late():
                return None, "{}; not asked again, {}".format(why, late())


def check(data, trigger, window, client, config, now, morning, rows, study, run=None, live=False, sleep=None):
    """(rows to add, notes, errors). Buys at most one credit a sport.

    WHETHER IT MAY BUY IS ASKED AGAIN BEFORE EVERY PAID REQUEST (`late`), by the clock at
    that moment and in the words the job was let in by (`due`). It was asked once, at the
    start, and the waits between tries run to minutes: a tap at 11:59:55 PM on day 30 bought
    two leagues on day 31 (found by the owner's reviewer, 2026-12-23)."""
    cfg, today = line_shop.settings(config), str(_day(now))
    sleep, clock = sleep or (time.sleep if live else lambda seconds: None), _now if live else lambda: now

    def late():
        open_, why = due(trigger, clock(), config, rows, study, morning)
        return None if open_ == window else why or "its hour is over"
    out, notes, errors, wanted, unsure = [], [], [], {}, {}

    def kept(sport, **more):
        if trigger == SCHEDULE:     # a window has an answer for every sport, once
            out.append(dict({"type": "run", "schema": line_shop.SCHEMA, "sport": sport, "capture_date": today, "captured_at": _iso(now),
                             "trigger": trigger, "window": window, "credits_used": 0, "run": run}, **more))

    def passed_over(sport, code, why):
        notes.append("{}: not bought, {}".format(sport.upper(), why))
        kept(sport, code=code, skipped=why, wanted=wanted.get(sport, {}))

    def failed(sport, why, code="provider"):
        errors.append("{}: {}".format(sport.upper(), why))
        kept(sport, code=code, failed=why, wanted=wanted.get(sport, {}))
    for sport in cfg["sports"]:
        if trigger == SCHEDULE and (window, sport) in _done(rows, today):
            continue
        games, no = eligible(data, sport, now, trigger, morning + rows)
        age = _still_good(sport, now, morning + rows) if trigger == MANUAL and not no else None
        if age is not None:
            no = "still_good", "its prices were checked {} minute{} ago and are still good".format(age, "" if age == 1 else "s")
        lost = next((r for r in reversed(rows) if r["type"] == "run" and (r["sport"], r["window"]) == (sport, window) and (trigger == MANUAL or r["capture_date"] == today) and r.get("charge")), None)
        if lost and trigger == MANUAL and now - line_shop._instant(lost["captured_at"]) >= line_shop.QUOTE_TTL:
            lost = None         # the owner's button has no window to be used up, nor a day: a tap an hour later is a new question
        if lost and lost["charge"] == line_shop.CHARGED and not no:
            no = "still_good", "its call at {} UTC failed and was charged. Another is not made within 15 minutes of it".format(lost["captured_at"][11:16])
        if lost and lost["charge"] == line_shop.UNKNOWN:
            unsure[sport] = lost
        if no and no[0] == "not_loaded":        # still owed: a later run of this hour asks again
            failed(sport, no[1], code=no[0])
        elif no:
            passed_over(sport, *no)
        else:
            wanted[sport] = games
    if not wanted:
        return out, notes, errors
    left, why = _tried(client.credits_left, sleep)
    money = budget(left, now, config, morning, rows + out, study)
    if left is None:        # unread is not empty, and what was passed over is kept
        for sport in wanted:
            kept(sport, code="provider", failed="the balance could not be read" + (" ({})".format(why) if why else ""), wanted=wanted[sport])
        return out, notes + ["the balance: {}".format(why or "not given"), "nothing bought: the balance could not be read"], ["the balance could not be read"]
    for sport, row in unsure.items():       # what an earlier call cost was not known then
        if sport in wanted and line_shop.turned_out_charged(row, morning + rows, left):
            notes.append("{}: not bought again, the call that failed at {} UTC was charged, as far as the balance shows".format(sport.upper(), row["captured_at"][11:16]))
            del wanted[sport]
    # A scheduled check gives way to the mornings to come. One asked for gives way to every scheduled one.
    free = money["spare"] if trigger == MANUAL else left - money["reserve"] - money["mornings"]
    if trigger == MANUAL and free < len(wanted):
        return out, notes + ["nothing bought: {left} credits left, {reserve} held in reserve and {scheduled} promised to scheduled checks through {through} "
                             "leave {spare}, and this check needs {need}".format(need=len(wanted), **money)], errors
    purse = line_shop.Purse(left)
    for sport in sorted(wanted, key=lambda s: (min(map(line_shop._instant, wanted[s].values())), s)):
        if free < 1 or purse.left <= money["reserve"]:
            passed_over(sport, "no_credits", "{} credits left, {} in reserve and {} promised to the mornings".format(purse.left, money["reserve"], money["mornings"]))
            continue
        shut = late()
        if shut and trigger == SCHEDULE:        # the study is owed an answer: an error
            failed(sport, shut, code="not_run")
        elif shut:
            passed_over(sport, "not_run", shut)
        if shut:
            continue
        # What was bought before this league is kept, and what this one cost, whatever comes of it.
        got, why = line_shop.bought(client, data, sport, purse, today, cfg, clock,
                                    ask=lambda call, charged: _tried(call, sleep, charged, late), balance=lambda: _tried(client.credits_left, sleep)[0])
        lost = bool(got[-1].get("failed"))
        got[-1].update(run=run, wanted=wanted[sport], **({"code": "provider"} if lost else {}))
        spent = got[-1]["credits_used"]
        free -= spent
        out += [dict(r, trigger=trigger, window=window) for r in got]
        if why:
            errors.append("{}: {}".format(sport.upper(), why))
        if lost:
            continue
        short = unpriced(wanted[sport], got)
        notes.append("{}: {} games priced, {} credit{}, {} left{}".format(sport.upper(), got[-1]["joined"], spent, "" if spent == 1 else "s", purse.left,
                                                                          ". PARTIAL: no full price for {} of the {} it was asked for".format(len(short), len(wanted[sport])) if short else ""))
    return out, notes, errors


def unpriced(wanted, rows):
    """The games a check was made for that its answer did not price in full: not named, or
    without DraftKings, Pinnacle or a second book to compare."""
    full = {str(r["game"]["id"]) for r in rows if r["type"] == "snapshot" and {"draftkings", r["reference"]} <= set(r["prices"]) and len(r["prices"]) > 2}
    return sorted(set(wanted) - full)


# ---------------------------------------------------------------- on the page

def checks(morning, rows):
    """[{id, sport, window, trigger, captured_at, credits, games, expect, short}] for every
    check that was answered, oldest first. The morning's are read from its own file.
      games   {id: the snapshot} of those it priced: the receipt itself
      expect  {id: start} of those far enough off to be on its page: the cards the
              recorder must find there
      short   the ids it was made for and did not price in full, of `asked`: how many it
              was made for. None for a morning from before that was kept, which nobody can
              say was whole
      code    why a morning was made for none: no game that day, or no price in range"""
    out, snaps = {}, {}
    for r in morning + rows:
        if r["type"] == "run" and not r.get("failed") and (r.get("credits_used") or not r.get("skipped")):
            out[r["sport"], r["captured_at"]] = {"id": "{}|{}".format(r["sport"], r["captured_at"]), "sport": r["sport"], "window": r.get("window", MORNING),
                                                 "trigger": r.get("trigger", SCHEDULE), "captured_at": r["captured_at"], "day": r["capture_date"],
                                                 "credits": r["credits_used"] or 0, "wanted": r.get("wanted"), "code": r.get("code")}
        elif r["type"] == "snapshot":
            snaps.setdefault((r["sport"], r["captured_at"]), []).append(r)
    for at, c in out.items():
        mine = snaps.get(at) or []
        c["games"] = {str(r["game"]["id"]): r for r in mine}
        c["expect"] = {str(r["game"]["id"]): r["game"]["start_utc"] for r in mine if line_shop._instant(r["game"]["start_utc"]) > line_shop._instant(c["captured_at"]) + LEAD}
        made_for = c.pop("wanted")
        c["asked"], c["short"] = None if made_for is None else len(made_for), unpriced(made_for or {}, mine)
    return sorted(out.values(), key=lambda c: (c["captured_at"], c["sport"]))


def page_block(config, now, morning, rows, study):
    """What the page says about checks, and what the recorder needs to name them. No
    key, and nothing the reader could not see on the page or in the repository."""
    since = _iso(now - datetime.timedelta(hours=36))
    on = settings(config)["active"]
    live, review = on and not price_study.closed(study, _day(now)), review_asked(study) if on else None
    money = budget(last_balance(morning, rows), now, config, morning, rows, study)
    coming = [_opens(day, name, config) for day in (_day(now), _day(now) + datetime.timedelta(days=1))
              for name in [MORNING] + sorted(settings(config)["windows"])
              if name == MORNING or on and not price_study.closed(study, day)]
    # `active`: there is something to draw. The review outlives the button by the days the
    # last report waits for results.
    return {"active": live or bool(review), "url": NOW_URL if live else None, "next": _iso(min(at for at in coming if at > now)),
            "hold": int(BEFORE.total_seconds() // 60), "spare": money["spare"] if live else None, "most": len(line_shop.settings(config)["sports"]),
            "review": review,
            "checks": [{k: v for k, v in c.items() if k not in ("games", "short", "asked", "code")} for c in checks(morning, rows) if c["captured_at"] >= since]}


def review_asked(study):
    """The address of the study's list for the owner, from its third added bet until the
    study is closed."""
    return REVIEW_URL if not any(r["type"] == "verdict" for r in study) and os.path.exists(os.path.join(ROOT, "reports", "price-checks", price_study.REVIEW)) else None


def page():
    """page_block as the build calls it, from the files."""
    import yaml
    with open(os.path.join(ROOT, "config.yaml"), encoding="utf-8") as fh:
        config = yaml.safe_load(fh)
    return page_block(config, _now(), line_shop.load(), load(), price_study.load())


# ------------------------------------------------- published, and then recorded

def wait_for(client, workflow, since, now, sleep, limit):
    """True once a run of `workflow` created at or after `since` has succeeded. A newer
    deploy cancels an older one and carries the same prices, so any of them will do."""
    end = now() + limit
    while now() < end:
        runs = [r for r in client.runs(workflow) if line_shop._instant(r["created_at"]) >= since]
        if any(r["status"] == "completed" and r["conclusion"] == "success" for r in runs):
            return True
        if runs and all(r["status"] == "completed" and r["conclusion"] != "cancelled" for r in runs):
            return False
        sleep(5)
    return False


def start(client, workflow, now, sleep, minutes=6):
    """Start `workflow` and wait for it. Used for the deploy and then for the recorder:
    A RUN STARTED WITH THE JOB'S OWN TOKEN WAKES NO OTHER WORKFLOW (measured
    2026-12-07), so the recorder would not follow this deploy by itself, and its next
    cron is the following morning. A bet shown at noon and gone by 6 PM would have left
    no trace."""
    since = now() - datetime.timedelta(seconds=5)
    client.dispatch(workflow)
    return wait_for(client, workflow, since, now, sleep, datetime.timedelta(minutes=minutes))


LATE = "its page was read when its prices had run out"
EARLY = "its page went up before its prices were bought"
NO_RECEIPT = "what was paid for it is not on file"


def holes(check, look, snapshots):
    """{game id: what is wrong} for the games of one check that its page did not carry
    whole. `look` is the recorder's row and `snapshots` what was paid for. THE TWO ARE
    COMPARED GAME BY GAME, because the page can go up without a league or a game and say
    nothing about it (found by the owner's reviewer: three NBA cards taken out, and the
    recorder called the check recorded).

    A card that is there and stands on another check is a hole too. One that stands on NO
    check is not, when DraftKings had moved between the two readings: then the page was
    right not to call it confirmed. That is the ordinary case, and it is on record. ONE THAT
    SAYS THIS CHECK CONFIRMED IT has to give the price that was paid for, and be one of the
    games it was paid for: a receipt at -150 is no proof of a card at -112, and a page from
    before the purchase shows none of it (the owner's reviewer, 2026-12-23).

    AND A PAGE READ TOO LATE SAYS NOTHING OF THE CHECK. Once its prices have run out every
    answer is "expired", whatever the page said while they were good. The first version
    took the 4 PM reading of a noon page nobody had read for the noon check itself, whole,
    with no bet on it (found rereading, 2026-12-23)."""
    import decision_log
    out, up = dict(look.get("absent") or {}), line_shop._instant(look["published_at"])
    late = up is not None and not decision_log.offered(look["published_at"], _iso(line_shop._instant(check["captured_at"]) + line_shop.QUOTE_TTL))
    early = up is not None and up < line_shop._instant(check["captured_at"])
    bought, answers = {str(s["game"]["id"]): s for s in snapshots if (s["sport"], s["captured_at"]) == (check["sport"], check["captured_at"])}, look.get("answers") or {}
    resting = [gid for gid, said in sorted(answers.items()) if gid not in bought and any(s[2] == check["captured_at"] for s in said.values())]
    for gid in [*(check.get("expect") or {}), *resting]:
        if gid in out:
            continue
        said, snap = answers.get(gid) or {}, bought.get(gid)
        paid = snap and snap["prices"].get("draftkings")
        if set(said) != {"home", "away"}:
            out[gid] = "no card, or one side of it missing"
        elif snap is None:
            out[gid] = NO_RECEIPT
        elif early or late:
            out[gid] = EARLY if early else LATE
        elif any(said[k][2] not in (None, check["captured_at"]) for k in said):
            out[gid] = "its card does not rest on this check"
        elif any(said[k][2] is not None and said[k][3] != (paid or {}).get(k) for k in said):
            out[gid] = "its card gives another price than the one paid for"
        elif paid and all(said[k][3] == paid[k] for k in said) and {"draftkings", snap["reference"]} <= set(line_shop.fresh_prices(snap, up)) and any(said[k][2] is None for k in said):
            out[gid] = "its card does not rest on this check"
    return out


def held(look, check, snapshots):
    """One look with what is missing from it, `absent` and `complete`, HELD AGAINST THE
    RECEIPTS. The recorder asks this of a page it has just read, the job of what the recorder
    wrote, and the study of what it finds on file: one question, so that they cannot answer
    it differently. `check` is from the receipts (`checks`), or None when there are none for
    it: then there is nothing it could be whole against."""
    if look["missed"]:
        return dict(look, complete=False)
    if check is None:
        return dict(look, complete=False, absent={**{gid: NO_RECEIPT for gid in look["expected"]}, **look["absent"]})
    absent, up = holes(check, look, snapshots), line_shop._instant(look["published_at"])
    return dict(look, absent=absent, complete=not absent and up is not None and up >= line_shop._instant(check["captured_at"]))


def unrecorded(rows, decisions, now):
    """The checks of the last day that are not on record WHOLE, each with what is missing.
    What the job asks last: a check is not finished until the recorder has read its page,
    and every game it priced was there, both sides, with this check behind it."""
    best = {r["check"]: r for r in decisions if r["type"] == "look"}
    since, out = _iso(now - datetime.timedelta(hours=24)), []
    snaps = [r for r in rows if r["type"] == "snapshot"]
    for c in checks([], rows):
        if c["captured_at"] < since:
            continue
        look = best.get(c["id"])
        if look is None:
            out.append(c["id"] + ": no page that carries it has been read")
        elif look["missed"]:
            out.append(c["id"] + ": a later check replaced it before its page was read")
        else:
            look = held(look, c, snaps)
            if look["absent"]:
                out.append("{}: {} of {} games not on record whole ({})".format(c["id"], len(look["absent"]), len({*c["expect"], *look["absent"]}), "; ".join("{}, {}".format(g, w) for g, w in sorted(look["absent"].items()))))
            elif not look["complete"]:
                out.append(c["id"] + ": nothing shows when its page went up")
    return out


# -------------------------------------------------- how long a bet's price lasted

FOLLOW_EVERY = datetime.timedelta(minutes=2)
FOLLOW_FOR = datetime.timedelta(minutes=60)     # from the minute the page went up


# Two missed looks. A price last seen good longer ago than this was not seen good at the end.
FOLLOW_GAP = datetime.timedelta(minutes=5)


def following(config, study, now):
    """Whether a new bet's price is followed now. ONLY FOR THE STUDY: while it runs, with
    the later checks switched on. The first version asked nothing, so an ordinary 5 AM
    bet would have started an hour's job with everything switched off (found by the
    owner's reviewer)."""
    span = price_study.days(study)
    return bool(settings(config)["active"] and span and span[0] <= _day(now) <= span[1])


def to_follow(decisions, followed, now):
    """The bets first offered in the last hour that nobody has followed yet."""
    import decision_log
    seen, out = {r["bet"] for r in followed}, []
    for g in decision_log.games(decisions):
        if g["status"] != "BET":
            continue
        side = g["side"]
        row = side["row"]
        bet = "{}|{}|{}".format(g["key"], g["slate"], side["side"])
        if bet not in seen and _iso(now - FOLLOW_FOR) < row["published_at"] <= _iso(now) < row["start"]:
            out.append({"bet": bet, "sport": g["sport"], "id": row["id"], "key": side["key"], "american": side["american"],
                        "decimal": side["decimal"], "start": row["start"], "slate": g["slate"], "since": row["published_at"]})
    return out


def worse(price, than):
    """Whether one American price pays less than another. BOTH ARE TURNED INTO DECIMALS
    HERE, the same way, and compared exactly. The first version set a fresh decimal
    against the page's, which is kept to six places: 1.909091 for -110 is above the true
    1.9090909..., so an unchanged -110, -150 or -185 was "worse" after two minutes, and
    so was every other price that rounds up (found by the owner's reviewer)."""
    import parlay_boost
    return parlay_boost.american_to_decimal(price) < parlay_boost.american_to_decimal(than)


def follow(bets, read, now, sleep):
    """Rows for each bet: every price DraftKings showed for it, until it is worse than
    the one recommended, the game starts, or an hour has passed. FREE (ESPN's copy of
    DraftKings' price). It says how long the PRICE lasted, and not whether it was still
    a bet: the other books are not read again. `read(bet)` gives the American price, or
    None when there is none to read. One that fails is one that could not be read.

      held      the last minute it was SEEN as good. None: never seen
      minutes   the minute of this row. A price seen gone went somewhere between the two
      ended     worse     seen below the one recommended
                hour_up   still good at the last look, an hour on
                started   still good at the last look before the game
                unread    over with no price read in its last five minutes. NOT KNOWN,
                          whatever it was before: silence is not a price that held"""
    out, open_, last, held, reads = [], list(bets), {}, {}, {}
    while open_:
        for bet in list(open_):
            at, price, why, name = now(), None, None, bet["bet"]
            minutes = round((at - line_shop._instant(bet["since"])).total_seconds() / 60, 1)
            over = "started" if at >= line_shop._instant(bet["start"]) else "hour_up" if minutes >= FOLLOW_FOR.total_seconds() / 60 else None
            if over != "started":
                try:
                    price = read(bet)
                except Exception as exc:  # noqa: BLE001 -- one bad answer is not the end of the hour
                    print("price check: {} not read at {} min ({}: {})".format(name, minutes, type(exc).__name__, str(exc)[:120]))
                if not isinstance(price, (int, float)) or abs(price) < 100:
                    price = None        # no such American price
            ok, no = reads.get(name, (0, 0))
            if over != "started":
                reads[name] = ok, no = (ok + (price is not None), no + (price is None))
            if price is not None:
                if worse(price, bet["american"]):
                    why = "worse"
                else:
                    held[name] = minutes
            if why is None and over:
                why = over if name in held and minutes - held[name] <= FOLLOW_GAP.total_seconds() / 60 else "unread"
            if why or price != last.get(name, bet["american"]):
                out.append({"type": "follow", "schema": 2, "bet": name, "sport": bet["sport"], "read_at": _iso(at), "since": bet["since"],
                            "recommended": bet["american"], "american": price, "held": held.get(name), "minutes": minutes, "ended": why, "reads": ok, "unread": no})
                last[name] = price
            if why:
                open_.remove(bet)
        if open_:
            sleep(FOLLOW_EVERY.total_seconds())
    return out


def espn_reader(session, snapshots):
    """read(bet) from ESPN's scoreboard. Its ids are ours for the NBA and college; an NFL
    game is found by the clubs' full names, which the paid feed gave us."""
    import espn_odds
    names = {(s["sport"], str(s["game"]["id"])): s["event"] for s in snapshots if s["type"] == "snapshot"}

    def read(bet):
        events = espn_odds._fetch_events(session, bet["sport"], [bet["slate"]])
        named = names.get((bet["sport"], bet["id"])) or {}
        for event in events:
            if str(event.get("id")) != bet["id"] and (espn_odds._event_teams(event) or ("", ""))[:2] != (named.get("away_team"), named.get("home_team")):
                continue
            price = espn_odds.parse_event(event) or {}
            if "draftkings" in (price.get("provider") or "").lower().replace(" ", ""):
                return price.get("home_ml" if bet["key"] == "home" else "away_ml")
        return None
    return read


# ------------------------------------------------------------------------ the run

def _tell(lines):
    """To the log, and to the page GitHub shows the person who tapped the button."""
    print("\n".join("price check: " + line for line in lines))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as fh:
            fh.write("\n".join("- " + line for line in lines) + "\n")


def _output(name, value):
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as fh:
            fh.write("{}={}\n".format(name, value))


def _github():
    import workflow_clock
    return workflow_clock.GitHub(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"])


def _now():
    return datetime.datetime.now(UTC)


def main(argv=None):
    import yaml
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    for name in ("due", "board", "check", "deploy", "record", "recorded", "to-follow", "follow"):
        parser.add_argument("--" + name, action="store_true")
    parser.add_argument("--trigger", choices=(SCHEDULE, MANUAL), default=SCHEDULE)
    parser.add_argument("--data", default=line_shop.DATA_PATH)
    args = parser.parse_args(argv)
    with open(os.path.join(ROOT, "config.yaml"), encoding="utf-8") as fh:
        config = yaml.safe_load(fh)
    now, rows, study = _now(), load(), price_study.load()
    if args.board:      # is the list just built whole? The job builds it again if not
        with open(args.data, encoding="utf-8") as fh:
            data = json.load(fh)
        missing = [(sport, no[1]) for sport in line_shop.settings(config)["sports"] for _, no in [eligible(data, sport, now, args.trigger, line_shop.load() + rows)] if no and no[0] == "not_loaded"]
        _tell(["{}: {}.".format(sport.upper(), why) for sport, why in missing])
        return 1 if missing else 0
    if args.due or args.check:
        # Once it is over nothing can be bought, so a later change to its code is no alarm.
        broken = price_study.broken(study) if settings(config)["active"] and not price_study.over(study, _day(now)) else None
        if broken:
            print("::error title=Price checks stopped::" + broken)
            _output("go", "false")
            return 1
        began = price_study.begin(study, now) if settings(config)["active"] else None
        if began and args.check:
            price_study.append([began])
        window, why = due(args.trigger, now, config, rows, study + ([began] if began else []), line_shop.load())
        # The day the switch is turned on, the only thing to write down is the first day.
        _output("go", "true" if window or began else "false")
        if why:
            _tell(["Nothing bought: " + why + "."])
            return 0
        if args.due:
            return 0
        key = os.environ.get("ODDS_API_KEY")
        if not key:
            _tell(["Nothing bought: ODDS_API_KEY is not set."])
            return 1
        import requests
        with open(args.data, encoding="utf-8") as fh:
            data = json.load(fh)
        new, notes, errors = check(data, args.trigger, window, line_shop.OddsClient(requests.Session(), key), config, _now(), line_shop.load(), rows, study,
                                   run=os.environ.get("GITHUB_RUN_ID"), live=True)
        append(new)
        # An empty answer costs nothing and is a check all the same: the recorder is asked
        # for it, so its page goes up.
        _output("bought", "true" if checks([], new) else "false")
        _tell(notes)
        for error in errors:
            print("::error title=Price check::" + error)
        return 1 if errors else 0
    if args.deploy or args.record:
        done = start(_github(), "deploy-pages.yml" if args.deploy else "record-picks.yml", _now, time.sleep)
        _tell([("The page is up." if done else "THE PAGE WAS NOT PUBLISHED.") if args.deploy else "The recorder has run." if done else "THE RECORDER DID NOT FINISH."])
        return 0 if done else 1
    if args.recorded or args.to_follow or args.follow:
        import decision_log
        decisions = decision_log.load()
        if args.recorded:
            missing = unrecorded(rows, decisions, now)
            _tell(["INCOMPLETE. " + m for m in missing] or ["Every check of the last day is on record, with every game it priced."])
            return 1 if missing else 0
        bets = to_follow(decisions, load(FOLLOW_PATH), now) if following(config, study, now) else []
        _output("bets", len(bets))
        print("price check: {} bet{} to follow".format(len(bets), "" if len(bets) == 1 else "s"))
        if args.follow and bets:
            import requests
            append(follow(bets, espn_reader(requests.Session(), for_page()), _now, time.sleep), FOLLOW_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main())
