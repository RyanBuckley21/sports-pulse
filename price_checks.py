"""Price checks after the morning's one: noon and 6 PM Eastern, and one the owner can
ask for (owner, 2026-12-22). OFF until `line_shop.extra_checks.active` is true.

WHY. The day's one paid check is at 5 AM and its answer lasts 15 minutes, a median 14
hours before the games (docs/price-availability.md). Whether a later look finds better
bets, or only more of them, is what price_study.py measures. IT RUNS 30 DAYS AND STOPS:
after its last day this file buys nothing on a schedule.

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
balance that cannot be read buys nothing.

A SPORT IS BOUGHT ONLY IF A BET COULD COME OF IT: a game still to start today, with a
current DraftKings price, one side of it in the range the betting rule allows. For a
check the owner asks for, any time in the next 24 hours.

ONCE A WINDOW, AND NEVER TWICE FOR THE SAME QUARTER HOUR. A scheduled window is bought
once per sport and day. A check asked for while a sport's prices are still good buys
nothing for that sport. Runs queue behind one another (price-check.yml), each reading
what the last one committed, so two taps cannot buy twice.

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
SCHEDULE, MANUAL = "schedule", "manual"
MORNING = "morning"
MORNING_HOUR = 5
# A scheduled check belongs to the hour that begins at its time. The clock starts it
# within five minutes. GitHub's own copy of the same entry comes hours late, and a
# "noon" price from 3 PM would be another question.
OPEN_FOR = datetime.timedelta(hours=1)
# Too close to the start to be read, opened and bet: the page takes about two minutes.
LEAD = datetime.timedelta(minutes=10)
# A tap beside a scheduled check would buy the same prices twice. It could also lose the
# scheduled one: GitHub keeps one run waiting, and a second tap would take its place.
BEFORE, AFTER = datetime.timedelta(minutes=5), datetime.timedelta(minutes=10)
# THE PROVIDER DOES NOT SAY WHEN THE MONTH'S CREDITS COME BACK (its guide, FAQ and terms,
# read 2026-12-22), and no reset has been seen: the key is from December 3. So the 1st is
# a guess, and near it a week of scheduled checks is held back all the same.
COVER_DAYS = 7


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


# -------------------------------------------------------------- when one is due

def _at(day, hour):
    return datetime.datetime.combine(day, datetime.time(hour), EASTERN)


def window_now(now, config):
    """The scheduled window open at this moment, or None."""
    for name, hour in settings(config)["windows"].items():
        opens = _at(_day(now), hour)
        if opens <= now < opens + OPEN_FOR:
            return name
    return None


def _done(rows, day):
    """{(window, sport)} already answered on this Eastern day, bought or passed over."""
    return {(r["window"], r["sport"]) for r in rows if r["type"] == "run" and r["trigger"] == SCHEDULE and r["capture_date"] == str(day)}


def due(trigger, now, config, rows, study):
    """(window, None), or (None, why not). Free, and asked before anything is built."""
    if not settings(config)["active"]:
        return None, "extra price checks are switched off (config.yaml, line_shop.extra_checks.active)"
    why = price_study.closed(study, trigger, _day(now))
    if why:
        return None, why
    every = {s for s in line_shop.settings(config)["sports"]}
    if trigger == MANUAL:
        for name, hour in settings(config)["windows"].items():
            opens = _at(_day(now), hour)
            if opens - BEFORE <= now < opens + AFTER and not {(name, s) for s in every} <= _done(rows, _day(now)) and not price_study.closed(study, SCHEDULE, _day(now)):
                return None, "the {} check is about to run, and will be on the page within {} minutes".format(name, int(AFTER.total_seconds() // 60))
        return MANUAL, None
    window = window_now(now, config)
    if window is None:
        return None, "not a check time: it is {} Eastern".format(now.astimezone(EASTERN).strftime("%H:%M"))
    if {(window, s) for s in every} <= _done(rows, _day(now)):
        return None, "today's {} check is already recorded".format(window)
    return window, None


# ------------------------------------------------------------------ the credits

def _month_end(day):
    return (day.replace(day=28) + datetime.timedelta(days=4)).replace(day=1) - datetime.timedelta(days=1)


def budget(left, now, config, morning, rows, study):
    """What the balance is already promised to, and what is left of it.
      mornings   for the 5 AM checks still to come
      scheduled  those, and noon and 6 PM while the study runs
      spare      for the owner: the balance less the reserve and less `scheduled`
    `through` is the last day counted: the month's, and never less than a week out."""
    cfg, windows = line_shop.settings(config), settings(config)
    today = _day(now)
    through = max(_month_end(today), today + datetime.timedelta(days=COVER_DAYS - 1))
    taken = line_shop._done_keys(morning)
    counted = {MORNING: 0, "later": 0}
    day = today
    while day <= through:
        done = _done(rows, day)
        for sport in cfg["sports"]:
            counted[MORNING] += (sport, str(day)) not in taken
            if windows["active"] and not price_study.closed(study, SCHEDULE, day):
                counted["later"] += sum((name, sport) not in done and _at(day, hour) + OPEN_FOR > now for name, hour in windows["windows"].items())
        day += datetime.timedelta(days=1)
    scheduled = counted[MORNING] + counted["later"]
    return {"left": left, "reserve": cfg["reserve_credits"], "mornings": counted[MORNING], "scheduled": scheduled, "through": str(through),
            "spare": None if left is None else max(0, left - cfg["reserve_credits"] - scheduled)}


def last_balance(morning, rows):
    """The balance the provider gave with its newest answer, or None."""
    seen = [r for r in morning + rows if r["type"] == "run" and r.get("credits_left") is not None]
    return max(seen, key=lambda r: r["captured_at"])["credits_left"] if seen else None


# ----------------------------------------------------------- which sports to buy

def eligible(data, sport, now, trigger):
    """(the soonest start of a game a bet could come of, None), or (None, why not)."""
    until = now + datetime.timedelta(hours=24) if trigger == MANUAL else _at(_day(now) + datetime.timedelta(days=1), 0)
    soon = [g for g in line_shop.board_games(data, sport, now + LEAD) if line_shop._instant(g["start_utc"]) < until]
    if not soon:
        return None, "no game left {}".format("in the next 24 hours" if trigger == MANUAL else "today")
    ids, low, high = {str(g["id"]) for g in soon}, *line_shop.EDGE_BAND
    legs = [l for l in ((data.get("insights") or {}).get("bets") or {}).get("legs") or [] if l["sport"] == sport and str(l["id"]) in ids]
    legs = [l for l in legs for read in [line_shop._instant(l.get("price_captured_at"))] if read and now - line_shop.QUOTE_TTL < read <= now]
    if not legs:
        return None, "no current DraftKings price on its games"
    legs = [l for l in legs if low <= l["american"] <= high]
    if not legs:
        return None, "no price from {} to +{}, so no bet could come of it".format(low, high)
    return min(line_shop._instant(l["start_utc"]) for l in legs), None


def _still_good(sport, now, rows):
    """Minutes since this sport's prices were last bought, if they are still good."""
    ages = [now - line_shop._instant(r["captured_at"]) for r in rows if r["type"] == "run" and r["sport"] == sport and r.get("credits_used")]
    ages = [a for a in ages if a < line_shop.QUOTE_TTL]
    return int(min(ages).total_seconds() // 60) if ages else None


def check(data, trigger, window, client, config, now, morning, rows, study, run=None, live=False):
    """(rows to add, notes, errors). Buys at most one credit a sport."""
    cfg, today = line_shop.settings(config), str(_day(now))
    out, notes, errors, wanted = [], [], [], []

    def passed_over(sport, why):
        notes.append("{}: not bought, {}".format(sport.upper(), why))
        if trigger == SCHEDULE:     # a window has an answer for every sport, once
            out.append({"type": "run", "schema": line_shop.SCHEMA, "sport": sport, "capture_date": today, "captured_at": _iso(now),
                        "trigger": trigger, "window": window, "credits_used": 0, "skipped": why, "run": run})
    for sport in cfg["sports"]:
        if trigger == SCHEDULE and (window, sport) in _done(rows, today):
            continue
        soon, why = eligible(data, sport, now, trigger)
        age = _still_good(sport, now, morning + rows) if trigger == MANUAL and not why else None
        if age is not None:
            why = "its prices were checked {} minute{} ago and are still good".format(age, "" if age == 1 else "s")
        if why:
            passed_over(sport, why)
        else:
            wanted.append((soon, sport))
    if not wanted:
        return out, notes, errors
    try:
        left = client.credits_left()
    except Exception as exc:  # noqa: BLE001 -- unread is not empty, and what was passed over is kept
        left, why = None, "{}: {}".format(type(exc).__name__, str(exc)[:160])
        notes.append("the balance: " + why)
    money = budget(left, now, config, morning, rows + out, study)
    if left is None:
        return out, notes + ["nothing bought: the balance could not be read"], ["the balance could not be read"]
    # A scheduled check gives way to the mornings to come. One asked for gives way to every scheduled one.
    free = money["spare"] if trigger == MANUAL else left - money["reserve"] - money["mornings"]
    if trigger == MANUAL and free < len(wanted):
        return out, notes + ["nothing bought: {left} credits left, {reserve} held in reserve and {scheduled} promised to scheduled checks through {through} "
                             "leave {spare}, and this check needs {need}".format(need=len(wanted), **money)], errors
    for soon, sport in sorted(wanted):
        if free < 1 or left <= money["reserve"]:
            passed_over(sport, "{} credits left, {} in reserve and {} promised to the mornings".format(left, money["reserve"], money["mornings"]))
            continue
        try:
            events, used, after = client.odds(line_shop.SPORT_KEYS[sport], [cfg["reference"]] + cfg["books"] + cfg["survey"])
        except Exception as exc:  # noqa: BLE001 -- the sports already bought are kept
            errors.append("{}: {}: {}".format(sport.upper(), type(exc).__name__, str(exc)[:160]))
            continue
        spent = 1 if used is None else used
        left, free = after if after is not None else left - spent, free - spent
        received = _now() if live else now
        got = line_shop.priced_rows(data, sport, events, spent, left, received, today, cfg)
        out += [dict(r, trigger=trigger, window=window, **({"run": run} if r["type"] == "run" else {})) for r in got]
        notes.append("{}: {} games priced, {} credit{}, {} left".format(sport.upper(), got[-1]["joined"], spent, "" if spent == 1 else "s", left))
    return out, notes, errors


# ---------------------------------------------------------------- on the page

def checks(morning, rows):
    """[{id, sport, window, trigger, captured_at, credits, games}] for every check that
    bought prices, oldest first. The morning's are read from its own file."""
    out = {}
    for r in morning + rows:
        if r["type"] == "run" and (r.get("credits_used") or not r.get("skipped")):
            out[r["sport"], r["captured_at"]] = {"id": "{}|{}".format(r["sport"], r["captured_at"]), "sport": r["sport"], "window": r.get("window", MORNING),
                                                 "trigger": r.get("trigger", SCHEDULE), "captured_at": r["captured_at"], "day": r["capture_date"],
                                                 "credits": r["credits_used"] or 0, "games": set()}
    for r in morning + rows:
        if r["type"] == "snapshot" and (r["sport"], r["captured_at"]) in out:
            out[r["sport"], r["captured_at"]]["games"].add(str(r["game"]["id"]))
    return sorted(out.values(), key=lambda c: (c["captured_at"], c["sport"]))


def page_block(config, now, morning, rows, study):
    """What the page says about checks, and what the recorder needs to name them. No
    key, and nothing the reader could not see on the page or in the repository."""
    since = _iso(now - datetime.timedelta(hours=36))
    live = settings(config)["active"] and not price_study.closed(study, MANUAL, _day(now))
    money = budget(last_balance(morning, rows), now, config, morning, rows, study)
    coming = [_at(day, hour) for day in (_day(now), _day(now) + datetime.timedelta(days=1))
              for name, hour in [(MORNING, MORNING_HOUR)] + sorted(settings(config)["windows"].items())
              if name == MORNING or settings(config)["active"] and not price_study.closed(study, SCHEDULE, day)]
    return {"active": live, "url": NOW_URL if live else None, "next": _iso(min(at for at in coming if at > now)),
            "spare": money["spare"] if live else None, "most": len(line_shop.settings(config)["sports"]),
            "checks": [{k: v for k, v in c.items() if k != "games"} for c in checks(morning, rows) if c["captured_at"] >= since]}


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


def unrecorded(rows, decisions, now):
    """The checks of the last day that no page on record carries, by id. What the job
    asks last: a check is not finished until the recorder has read its page."""
    seen = {r["check"] for r in decisions if r["type"] == "look" and not r["missed"]}
    since = _iso(now - datetime.timedelta(hours=24))
    return [c["id"] for c in checks([], rows) if c["captured_at"] >= since and c["id"] not in seen]


# -------------------------------------------------- how long a bet's price lasted

FOLLOW_EVERY = datetime.timedelta(minutes=2)
FOLLOW_FOR = datetime.timedelta(minutes=60)     # from the minute the page went up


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


def follow(bets, read, now, sleep):
    """Rows for each bet: every price DraftKings showed for it, until it is worse than
    the one recommended, the game starts, or an hour has passed. FREE (ESPN's copy of
    DraftKings' price). It says how long the PRICE lasted, and not whether it was still
    a bet: the other books are not read again. `read(bet)` gives the American price, or
    None when there is none to read.

    `held` is the last minute it was seen as good, and `minutes` the one it was seen
    gone: it ended somewhere between, and the first look can come late."""
    import parlay_boost
    out, open_, last, held = [], list(bets), {}, {}
    while open_:
        for bet in list(open_):
            at, price, why = now(), None, None
            minutes = round((at - line_shop._instant(bet["since"])).total_seconds() / 60, 1)
            if at >= line_shop._instant(bet["start"]):
                why = "started"
            else:
                price = read(bet)
                if price is not None and parlay_boost.american_to_decimal(price) < bet["decimal"] - 1e-9:
                    why = "worse"
                elif minutes >= FOLLOW_FOR.total_seconds() / 60:
                    why = "hour_up"
                if price is not None and why != "worse":
                    held[bet["bet"]] = minutes
            if why or price != last.get(bet["bet"], bet["american"]):
                out.append({"type": "follow", "schema": 1, "bet": bet["bet"], "sport": bet["sport"], "read_at": _iso(at), "since": bet["since"],
                            "recommended": bet["american"], "american": price, "held": held.get(bet["bet"], 0), "minutes": minutes, "ended": why})
                last[bet["bet"]] = price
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
    for name in ("due", "check", "deploy", "record", "recorded", "to-follow", "follow"):
        parser.add_argument("--" + name, action="store_true")
    parser.add_argument("--trigger", choices=(SCHEDULE, MANUAL), default=SCHEDULE)
    parser.add_argument("--data", default=line_shop.DATA_PATH)
    args = parser.parse_args(argv)
    with open(os.path.join(ROOT, "config.yaml"), encoding="utf-8") as fh:
        config = yaml.safe_load(fh)
    now, rows, study = _now(), load(), price_study.load()
    if args.due or args.check:
        broken = price_study.broken(study) if settings(config)["active"] else None
        if broken:
            print("::error title=Price checks stopped::" + broken)
            _output("go", "false")
            return 1
        began = price_study.begin(study, now) if settings(config)["active"] else None
        if began and args.check:
            price_study.append([began])
        window, why = due(args.trigger, now, config, rows, study + ([began] if began else []))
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
            _tell(["NOT ON RECORD: " + ", ".join(missing)] if missing else ["Every check of the last day is on record."])
            return 1 if missing else 0
        bets = to_follow(decisions, load(FOLLOW_PATH), now)
        _output("bets", len(bets))
        print("price check: {} bet{} to follow".format(len(bets), "" if len(bets) == 1 else "s"))
        if args.follow and bets:
            import requests
            append(follow(bets, espn_reader(requests.Session(), for_page()), _now, time.sleep), FOLLOW_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main())
