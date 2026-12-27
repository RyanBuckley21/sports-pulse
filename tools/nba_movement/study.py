"""Does DraftKings' price move toward the player model after a price we could see? The arithmetic only.

    python3 -m tools.nba_movement.study --status                  # games and prices so far; no forecast, no slope
    python3 -m tools.nba_movement.study --decisions d.json        # from 2027-05-01: which price each game is judged from
    python3 -m tools.nba_movement.model --decisions d.json --out f.json      # the forecasts, rebuilt afterwards
    python3 -m tools.nba_movement.study --read --forecasts f.json --hint-answer FILE       # the one reading

THE RULES ARE NOT HERE. They are docs/nba-movement-plan.md. Where the two disagree, that one wins and
this is a bug.

IT WRITES NOTHING IN THE REPOSITORY and nothing on the site or in a workflow reads it. It opens
data/nba_prices.jsonl, which an existing job already writes, and asks ESPN's free record for closing
prices and for the season's schedule. It never opens the forward test's records, a score, The Odds API,
or any other study.

IT REFUSES TO LOOK EARLY: exit 3 before 2027-05-01, before the incremental-value plan's own movement
answer is on file, or if a frozen file differs from the one that was merged.

Standard library only, so CI runs its tests without the packages model.py needs.
"""

import argparse
import datetime
import hashlib
import json
import math
import os
import random
import subprocess
import sys
from collections import Counter, defaultdict
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PLAN = "docs/nba-movement-plan.md"
PRICES = "data/nba_prices.jsonl"
FROZEN = ("study.py", "model.py", "reports.py", "frozen.json", "reference.json")
REPAIRABLE = ("model.py", "reports.py")   # only to read a public file whose format changed; see the plan
EASTERN = ZoneInfo("America/New_York")
UTC = datetime.timezone.utc

READ_FROM = "2027-05-01"
SEASON_ENDS = "2027-04-30"            # an outer bound: only regular-season games count
SEASON_YEAR = 2027                    # ESPN's name for 2026-27
OPEN_DATA_ENDS = "2026-12-21"         # the last day anything here may be rehearsed on

BOOK = "DraftKings"
DECIDE_AT = datetime.time(17, 30)     # Eastern
OPENS_BEFORE = 90                     # minutes before the scheduled start the window opens, if that is earlier
CLOSES_BEFORE = 30                    # and the latest it may close
WINDOW = 90                           # minutes the window stays open
PREVIOUS_WITHIN = 24                  # hours back the control price may come from
MAX_MARGIN = .15
MIN_PRIOR_GAMES = 5

SCHEDULE = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
CLUBS, CLUB_GAMES = 30, 82
SEASON_GAMES = CLUBS * CLUB_GAMES // 2

MEANINGFUL = .10
MIN_GAMES, MIN_COVERAGE = 300, .90    # usable games, and their share of the games played
MIN_CONTROL = .90                     # share of usable games that need an earlier price for the control
SEED, RESAMPLES = 17, 10000

MEANINGFUL_MOVEMENT = "Evidence of economically meaningful movement"
TOO_SMALL = "Evidence of positive but economically insufficient movement"
AGAINST = "Evidence against movement of the meaningful size"
INCONCLUSIVE = "Inconclusive"
INCOMPLETE = "Record incomplete"


# ------------------------------------------------------------------- time

def instant(text):
    when = datetime.datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    if when.tzinfo is None:
        raise ValueError("timestamp without a zone: {!r}".format(text))
    return when.astimezone(UTC)


def eastern_day(when):
    return when.astimezone(EASTERN).date().isoformat()


def minutes(a, b):
    """Minutes from b to a."""
    return (a - b).total_seconds() / 60


def window(start):
    """(opens, closes) for a game with this scheduled start. Both come from the schedule alone, so
    anybody watching knows them in advance. The FIRST good price inside is the one that counts."""
    day = start.astimezone(EASTERN).date()
    half_five = datetime.datetime.combine(day, DECIDE_AT, tzinfo=EASTERN).astimezone(UTC)
    opens = min(half_five, start - datetime.timedelta(minutes=OPENS_BEFORE))
    closes = min(opens + datetime.timedelta(minutes=WINDOW),
                 start - datetime.timedelta(minutes=CLOSES_BEFORE))
    return opens, closes


# ------------------------------------------------------------------ prices

def logit(p):
    return math.log(p / (1 - p))


def expit(z):
    return 1 / (1 + math.exp(-z)) if z >= 0 else math.exp(z) / (1 + math.exp(z))


def is_book(name):
    """ESPN writes "DraftKings" on some days and "Draft Kings" on others, sometimes both in one day (830
    of 1,849 counted rows to 2026-12-21 had the space). A live book ("DraftKings - Live Odds") is not it."""
    return str(name or "").lower().replace(" ", "") == BOOK.lower()


def fair_home(home, away):
    """DraftKings' home chance with the margin removed in proportion, or None unless both moneylines
    are real ones and the margin is one a book would post."""
    try:
        home, away = float(home), float(away)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(home) and math.isfinite(away)) or abs(home) < 100 or abs(away) < 100:
        return None
    h, a = (100 / (100 + m) if m > 0 else -m / (100 - m) for m in (home, away))
    if not 0 < h + a - 1 < MAX_MARGIN:
        return None
    return h / (h + a)


def observations(lines, first=None, last=None):
    """{event_id: [observation, ...]} in time order, from the recorder's own rows.

    The recorder writes a price row only when something changed, and one run row naming every game it
    saw priced. So a game NAMED by a run with no new price row was seen, unchanged. A game no run
    named was not seen, and is never filled in from the row before.

    captured_at is stamped BEFORE the scoreboard is read, so the real reading is a little later. The
    price can only be fresher than its stamp, and every cut-off here is measured from the stamp."""
    latest, seen, bad = {}, defaultdict(list), 0
    for line in lines:
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            stamp = instant(row["captured_at"])
        except (ValueError, KeyError, TypeError):
            bad += 1
            continue
        day = eastern_day(stamp)
        if last and day > last:
            continue
        if row.get("type") == "price":
            latest[str(row.get("event_id"))] = row
        elif row.get("type") == "run" and not (first and day < first):
            for event in row.get("priced_ids") or []:
                price = latest.get(str(event))
                if price is None or price.get("counted") is not True \
                        or price.get("season_type") != 2 or price.get("season_year") != SEASON_YEAR:
                    continue
                good = is_book(price.get("provider")) and not price.get("moneyline_off")
                seen[str(event)].append({
                    "at": stamp,
                    "start": instant(price["start"]),        # as last captured by then, never later news
                    "home": price.get("home"), "away": price.get("away"),
                    "chance": fair_home(price.get("home_ml"), price.get("away_ml")) if good else None,
                })
    for rows in seen.values():
        rows.sort(key=lambda o: o["at"])
    return dict(seen), bad


def decide(rows, day):
    """The one decision for a game on this Eastern day: (observation, previous good one or None, why not).

    It walks forward and stops at the first good price inside the window, using at each step only the
    schedule as captured by then. It never asks whether a later capture exists."""
    inside = False
    for i, now in enumerate(rows):
        if eastern_day(now["start"]) != day:
            continue
        opens, closes = window(now["start"])
        if not opens <= now["at"] <= closes:
            continue
        inside = True
        if now["chance"] is None:
            continue
        earlier = [o for o in rows[:i] if o["chance"] is not None
                   and minutes(now["at"], o["at"]) <= PREVIOUS_WITHIN * 60]
        return now, (earlier[-1] if earlier else None), None
    return None, None, ("no valid two-sided DraftKings price in the window" if inside
                        else "no capture in the window")


def decisions(seen, first, last):
    """One row a game and scheduled day, decided or not. A game moved to another day has one for each."""
    out = []
    for event, rows in seen.items():
        for day in sorted({eastern_day(o["start"]) for o in rows}):
            if not first <= day <= last:
                continue
            now, before, why = decide(rows, day)
            row = {"event_id": event, "day": day, "home": rows[-1]["home"], "away": rows[-1]["away"],
                   "why_not": why}
            if now:
                # Said, never acted on: nobody deciding at `at` knew of a later change to the start.
                row.update(at=now["at"].isoformat(), start=now["start"].isoformat(), price=now["chance"],
                           start_moved_later=any(o["start"] != now["start"] for o in rows if o["at"] > now["at"]),
                           previous=before and before["chance"],
                           previous_at=before and before["at"].isoformat())
            out.append(row)
    return sorted(out, key=lambda r: (r["day"], r["event_id"]))


def closing_prices(events, get=None):
    """{event_id: no-vig home chance} from ESPN's free record of DraftKings' last pre-game price."""
    if get is None:
        import requests
        session = requests.Session()

        def get(event):
            url = ("https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{0}/"
                   "competitions/{0}/odds?limit=100").format(event)
            for attempt in range(3):
                try:
                    answer = session.get(url, timeout=30)
                    answer.raise_for_status()
                    return answer.json()
                except (requests.RequestException, ValueError):
                    if attempt == 2:
                        return None
    out = {}
    for event in events:
        for item in (get(event) or {}).get("items") or []:
            if not is_book((item.get("provider") or {}).get("name")):
                continue
            sides = []
            for side in ("homeTeamOdds", "awayTeamOdds"):
                close = ((item.get(side) or {}).get("close") or {}).get("moneyLine") or {}
                text = str(close.get("american") or "").upper().replace("+", "")
                sides.append(100 if text == "EVEN" else text)
            chance = fair_home(*sides)
            if chance is not None:
                out[event] = chance
    return out


# ------------------------------------------------ the count of games played

def season_events(last=None, get=None):
    """Every event on ESPN's NBA scoreboard from October to June (or to `last`), a month at a time. A month
    that fails, is cut short or has no list of events raises: a season with a hole in it looks whole."""
    import espn_dates
    if get is None:
        import requests
        session = requests.Session()

        def get(month):
            for attempt in range(3):
                try:
                    answer = session.get(SCHEDULE, params={"dates": month, "limit": espn_dates.SCOREBOARD_LIMIT}, timeout=30)
                    answer.raise_for_status()
                    return answer.json()
                except (requests.RequestException, ValueError) as why:
                    if attempt == 2:
                        raise RuntimeError("ESPN's schedule for {} did not come: {}".format(month, why))
    end = datetime.date.fromisoformat(last) if last else datetime.date(SEASON_YEAR, 6, 30)
    out = []
    for month in espn_dates.month_keys(datetime.date(SEASON_YEAR - 1, 10, 1), end):
        payload = get(month)
        if not isinstance((payload or {}).get("events"), list):
            raise RuntimeError("ESPN's schedule for {} has no list of games".format(month))
        out += espn_dates.checked_events(payload, what="ESPN's schedule for " + month)
    return out


def count_played(events, first, last, box_days=None, whole=True, season=SEASON_YEAR):
    """The games coverage is measured against, from ESPN's schedule and nothing a forecast needs:
    {"played": [...], "absent": n, "problems": [...], "notes": [...]}.

    A counted game is the project's own rule (fetchers/nba.py): season type 2 AND competition type 1, and
    finished. It is written out here because that file is due to change for the playoffs before this is
    read, and because its reader drops a game it cannot read without a word. Here that is a problem.

    `absent` is how many of the league's 1,230 games the schedule does not show as finished. Nobody knows
    when they were, so each is taken as played in the period and missed. `box_days` is the day the
    box-score files give each game: it can add one to the count and never take one away."""
    games, unread, moved, box_days = {}, [], [], box_days or {}
    for event in events:
        try:
            if (int(event["season"]["type"]), int(event["season"]["year"])) != (2, season):
                continue
            one = event["competitions"][0]
            if int(one["type"]["id"]) != 1:       # the NBA Cup final and the All-Star games
                continue
            done = one["status"]["type"]["completed"]
            if not isinstance(done, bool):
                raise ValueError("no word on whether it finished")
            side = {c["homeAway"]: c["team"]["abbreviation"] for c in one["competitors"]}
            row = {"event_id": str(event["id"]), "day": eastern_day(instant(event["date"])),
                   "home": side["home"], "away": side["away"]}
        except (KeyError, IndexError, TypeError, ValueError):
            unread.append(str(event.get("id") if isinstance(event, dict) else event))
            continue
        if not done:                              # still to play, or the shell of a postponed game
            continue
        if games.setdefault(row["event_id"], row) != row:
            moved.append(row["event_id"])
    problems = []
    if unread:
        problems.append("{} event(s) could not be read: {}".format(len(unread), ", ".join(sorted(unread)[:5])))
    if moved:
        problems.append("listed twice with different days or clubs: " + ", ".join(sorted(set(moved))[:5]))
    days = defaultdict(list)
    for g in games.values():
        days[g["home"]].append(g["day"])
        days[g["away"]].append(g["day"])
    if whole:
        over = sorted(club for club, played in days.items() if len(played) > CLUB_GAMES)
        if over or len(days) > CLUBS:
            problems.append("more games than the league plays: {} clubs, over {} games: {}".format(
                len(days), CLUB_GAMES, ", ".join(over) or "none"))
    played = [
        {"event_id": i, "day": g["day"]} for i, g in sorted(games.items(), key=lambda x: (x[1]["day"], x[0]))
        if any(first <= day <= last for day in (g["day"], box_days.get(i, g["day"])))
        and min(sum(d < g["day"] for d in days[club]) for club in (g["home"], g["away"])) >= MIN_PRIOR_GAMES]
    only = sorted(i for i, day in box_days.items() if first <= day <= last and i not in games)
    return {"played": played, "absent": max(0, SEASON_GAMES - len(games)) if whole else 0, "problems": problems,
            "notes": ["played by ESPN's schedule and not in the box-score files: {}".format(
                          sum(g["event_id"] not in box_days for g in played)),
                      "on another day there: {}".format(
                          sum(box_days.get(g["event_id"], g["day"]) != g["day"] for g in played)),
                      "in those files and not finished on the schedule (never counted): " + (", ".join(only) or "none")]}


def unverified(count, usable):
    """Why the share of games played cannot be relied on, or None. Games the schedule does not show are
    allowed only while coverage passes with every one of them counted as missed."""
    if count["problems"]:
        return "; ".join(count["problems"])
    total = len(count["played"]) + count["absent"]
    if not total:
        return "the schedule lists no games played"
    if count["absent"] and usable / total < MIN_COVERAGE:
        return ("{} of the season's {:,} games are not on the schedule as finished, and with them counted as "
                "missed coverage is under {:.0%}").format(count["absent"], SEASON_GAMES, MIN_COVERAGE)
    return None


# -------------------------------------------------------------- arithmetic

def solve(m, v):
    n = len(v)
    a = [list(m[i]) + [v[i]] for i in range(n)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(a[r][i]))
        if abs(a[p][i]) < 1e-12:
            return None
        a[i], a[p] = a[p], a[i]
        for r in range(n):
            if r != i:
                f = a[r][i] / a[i][i]
                a[r] = [x - f * y for x, y in zip(a[r], a[i])]
    return [a[i][n] / a[i][i] for i in range(n)]


def columns(row, previous=False):
    x = [1.0, logit(row["price"]), logit(row["model"])]
    return x + [logit(row["previous"])] if previous else x


def sums(rows, previous=False):
    """The normal equations of  close - price = a + c x price + b x model (+ d x previous price)."""
    k = 4 if previous else 3
    m, v = [[0.0] * k for _ in range(k)], [0.0] * k
    for row in rows:
        x, y = columns(row, previous), logit(row["close"]) - logit(row["price"])
        for i in range(k):
            v[i] += x[i] * y
            for j in range(k):
                m[i][j] += x[i] * x[j]
    return m, v


def percentile(ordered, q):
    spot = q * (len(ordered) - 1)
    low = int(spot)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (spot - low)


def slope(rows, previous=False, resamples=RESAMPLES, seed=SEED):
    """b, its 95% range from resampling whole Eastern game days, and the spread of the resamples."""
    m, v = sums(rows, previous)
    whole = solve(m, v)
    if whole is None:
        return None
    days = defaultdict(list)
    for row in rows:
        days[row["day"]].append(row)
    parts = [sums(days[d], previous) for d in sorted(days)]
    flat = [[x for line in pm for x in line] + pv for pm, pv in parts]
    k, draw, found = len(v), random.Random(seed), []
    for _ in range(resamples):
        total = [sum(z) for z in zip(*(flat[draw.randrange(len(flat))] for _ in flat))]
        got = solve([total[i * k:(i + 1) * k] for i in range(k)], total[k * k:])
        if got is not None:
            found.append(got[2])
    found.sort()
    if len(found) < .99 * resamples:
        return None
    mean = sum(found) / len(found)
    return {"b": whole[2], "low": percentile(found, .025), "high": percentile(found, .975),
            "error": math.sqrt(sum((x - mean) ** 2 for x in found) / (len(found) - 1)),
            "games": len(rows), "days": len(parts)}


def plain_slope(rows, resamples=2000):
    """(close - price) on (model - price). The starting price is on both sides, so noise in it alone
    makes this positive. Printed so nobody has to work it out, and used for nothing."""
    days = defaultdict(lambda: [0.0] * 5)
    for r in rows:
        x, y = logit(r["model"]) - logit(r["price"]), logit(r["close"]) - logit(r["price"])
        days[r["day"]] = [a + b for a, b in zip(days[r["day"]], (1.0, x, y, x * x, x * y))]
    fit = lambda t: (t[4] - t[1] * t[2] / t[0]) / (t[3] - t[1] * t[1] / t[0])
    flat, draw = [days[d] for d in sorted(days)], random.Random(SEED)
    found = sorted(fit([sum(z) for z in zip(*(flat[draw.randrange(len(flat))] for _ in flat))]) for _ in range(resamples))
    return {"b": fit([sum(z) for z in zip(*flat)]), "low": percentile(found, .025), "high": percentile(found, .975)}


def shared_clubs(rows):
    """b's 95% range when any two games that share a club may be related. Printed beside the main one."""
    m, v = sums(rows)
    b = solve(m, v)
    inverse = [solve(m, [float(i == j) for i in range(3)]) for j in range(3)]
    scores = []
    for row in rows:
        x = columns(row)
        left = logit(row["close"]) - logit(row["price"]) - sum(p * q for p, q in zip(b, x))
        scores.append(sum(inverse[2][i] * x[i] for i in range(3)) * left)
    club, pair = defaultdict(float), defaultdict(float)
    for row, s in zip(rows, scores):
        club[row["home"]] += s
        club[row["away"]] += s
        pair[tuple(sorted((row["home"], row["away"])))] += s
    spread = sum(s * s for s in club.values()) - sum(s * s for s in pair.values())
    n = len(club)
    if spread <= 0 or n < 3:
        return None
    wide = 2.045 * math.sqrt(spread * n / (n - 1))          # t on 29, one fewer than the 30 clubs
    return {"b": b[2], "low": b[2] - wide, "high": b[2] + wide}


# ----------------------------------------------------------------- verdict

def verdict(main, control, games, coverage, rebuilt=True):
    """(finding, sentence). The order is the plan's, and it is the whole of the decision. `coverage` is None
    when the count of games played is not verified. `control` is None when it could not be run: then nothing
    positive can be claimed, and a finding against the model still can."""
    if not rebuilt:
        return INCOMPLETE, "the forecast code no longer reproduces its reference forecasts"
    if coverage is None:
        return INCOMPLETE, "the count of games played is not verified"
    if games < MIN_GAMES:
        return INCOMPLETE, "{} usable games, and the plan needs {}".format(games, MIN_GAMES)
    if coverage < MIN_COVERAGE:
        return INCOMPLETE, "{:.1%} of games usable, and the plan needs {:.0%}".format(coverage, MIN_COVERAGE)
    if main is None:
        return INCOMPLETE, "the slope could not be worked out"
    beyond_noise = control is not None and control["low"] > 0
    if main["high"] < MEANINGFUL:
        if main["low"] > 0 and beyond_noise:
            return TOO_SMALL, "the whole range is above 0 and below {:.2f}".format(MEANINGFUL)
        return AGAINST, "the whole range is below {:.2f}".format(MEANINGFUL) + (
            "; it is above 0, but the control could not be run" if main["low"] > 0 and control is None else "")
    if main["low"] > MEANINGFUL and beyond_noise and control["b"] >= MEANINGFUL:
        return MEANINGFUL_MOVEMENT, "the whole range is above {:.2f}, with the earlier price allowed for".format(MEANINGFUL)
    if main["low"] > 0 and control is None:
        return INCONCLUSIVE, "positive, but the control could not be run, so nothing positive is claimed"
    if main["low"] > 0 and not beyond_noise:
        return INCONCLUSIVE, "positive, but not once DraftKings' own earlier price is allowed for"
    if main["low"] > 0:
        return INCONCLUSIVE, "positive, and whether it reaches {:.2f} is not settled".format(MEANINGFUL)
    return INCONCLUSIVE, "the range includes both 0 and {:.2f}".format(MEANINGFUL)


def assemble(rows, forecasts, closes, played):
    """(usable rows, why each other played game was left out). `played` comes from count_played: every
    counted game in the period. A game with no price, no forecast or no box score is in it all the same."""
    decided = {(r["event_id"], r["day"]): r for r in rows}
    out, why = [], Counter()
    on = {(g["event_id"], g["day"]) for g in played}
    why["priced, then not played that day (not in the count of games played)"] = sum(
        not r["why_not"] and key not in on for key, r in decided.items())
    for game in played:
        key = (game["event_id"], game["day"])
        row = decided.get(key)
        if row is None:
            why["never seen by any capture on the day it was played"] += 1
        elif row["why_not"]:
            why[row["why_not"]] += 1
        elif forecasts.get(key) is None or forecasts[key].get("chance") is None:
            why["no forecast: " + ((forecasts.get(key) or {}).get("why_not") or "missing")] += 1
        elif forecasts[key]["at"] != row["at"]:
            raise ValueError("the forecast for {} was built for another price".format(key))
        elif closes.get(row["event_id"]) is None:
            why["no closing DraftKings price"] += 1
        else:
            out.append(dict(row, model=forecasts[key]["chance"], close=closes[row["event_id"]],
                            unmatched=len(forecasts[key]["names_not_matched"]),
                            no_report=len(forecasts[key]["clubs_with_no_report"])))
    return out, +why


def report(rows, why, count, rebuilt):
    """(finding, text). With an unverified count no slope is worked out, so the one reading is not spent."""
    doubt = unverified(count, len(rows))
    if doubt:
        finding, because = verdict(None, None, len(rows), None, rebuilt)
        return finding, "FINDING: {} ({}: {})\nNo slope was worked out.".format(finding, because, doubt)
    played = len(count["played"]) + count["absent"]
    main = slope(rows) if len(rows) > 10 else None
    paired = [r for r in rows if r["previous"] is not None]
    enough = len(rows) > 10 and len(paired) / len(rows) >= MIN_CONTROL
    control = slope(paired, previous=True) if enough else None
    coverage = len(rows) / played
    finding, because = verdict(main, control, len(rows), coverage, rebuilt)
    show = lambda s: "not available" if s is None else "{b:+.4f} [{low:+.4f}, {high:+.4f}]".format(**s)
    changed = [r for r in rows if abs(logit(r["close"]) - logit(r["price"])) > 1e-9]
    toward = sum((r["close"] - r["price"]) * (r["model"] - r["price"]) > 0 for r in changed)
    middle = lambda xs: sorted(xs)[len(xs) // 2] if xs else float("nan")
    lines = ["FINDING: {} ({})".format(finding, because),
             "usable {} of {} games played ({:.1%}); left out: {}".format(len(rows), played, coverage, dict(why) or "none"),
             "  season games ESPN does not show as finished, counted as played and missed: {}".format(count["absent"]),
             "  " + "; ".join(count["notes"]),
             "b, the later move for one unit of model with the price held fixed: " + show(main),
             "  error {:.4f} over {} days".format(main["error"], main["days"]) if main else "",
             "control, with DraftKings' earlier price added ({} of {} usable games have one): {}".format(
                 len(paired), len(rows), show(control)),
             "beside it, unable to change the finding:",
             "  if games that share a club are related: " + (show(shared_clubs(rows)) if main else "not available"),
             "  the plain slope of (close - price) on (model - price): " + show(plain_slope(rows) if main else None),
             "  price unchanged to the close {}; moved toward the model {} of {} that changed".format(
                 len(rows) - len(changed), toward, len(changed)),
             "  the price was seen a median {:.0f} minutes before the scheduled start, and was the same as at the "
             "capture before in {}".format(middle([minutes(instant(r["start"]), instant(r["at"])) for r in rows]),
                                           sum(abs(r["price"] - r["previous"]) < 1e-12 for r in paired)),
             "  start time moved after the price: {}; names not matched {}; club reports not yet in {}".format(
                 sum(r["start_moved_later"] for r in rows), sum(r["unmatched"] for r in rows),
                 sum(r["no_report"] for r in rows))]
    return finding, "\n".join(x for x in lines if x)


# --------------------------------------------------------- the refusals

def git(*args):
    return subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True, text=True, check=True).stdout


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprints():
    return {name: digest(open(os.path.join(HERE, name), "rb").read()) for name in FROZEN}


def first_full_day(merged):
    return (datetime.date.fromisoformat(eastern_day(merged)) + datetime.timedelta(days=1)).isoformat()


def merged_commit(ref="origin/main"):
    """(commit, when) of the merge that put the plan on main. Nobody types the start date in. A clone
    cut off after the merge would call its oldest commit the one that added everything: refused."""
    found = git("log", "--first-parent", "--diff-filter=A", "--format=%H %cI", ref, "--", PLAN).split("\n")
    found = [line for line in found if line.strip()]
    if not found:
        return None, None
    commit, when = found[-1].split(" ")
    if not git("log", "-1", "--format=%P", commit).strip():
        raise SystemExit("this clone's history stops too late to see the merge: git fetch --unshallow origin main")
    return commit, instant(when)


def why_not_yet(today, hint=None, reading=False):
    """None when a reading may go ahead, else the reason it may not."""
    if today < READ_FROM:
        return "not before {}".format(READ_FROM)
    if reading and not (hint and os.path.isfile(hint) and os.path.getsize(hint)):
        return ("the incremental-value plan's own movement question is read first: name the file that "
                "holds its answer with --hint-answer")
    return None


def unchanged_since(commit):
    """The frozen files here that differ from the ones that were merged."""
    changed = []
    for name in FROZEN:
        merged = subprocess.run(["git", "-C", ROOT, "show", "{}:tools/nba_movement/{}".format(commit, name)],
                                capture_output=True, check=True).stdout
        if digest(merged) != fingerprints()[name]:
            changed.append(name)
    return changed


def main(argv=None, today=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--decisions", metavar="OUT")
    parser.add_argument("--read", action="store_true")
    parser.add_argument("--forecasts")
    parser.add_argument("--hint-answer")
    parser.add_argument("--repair", metavar="PR", help="the approved pull request that repaired reading a public file")
    parser.add_argument("--rehearsal", action="store_true",
                        help="games to {} only: already looked at, and never evidence".format(OPEN_DATA_ENDS))
    args = parser.parse_args(argv)
    today = today or eastern_day(datetime.datetime.now(UTC))
    path = os.path.join(ROOT, PRICES)

    if args.rehearsal:
        first, last = "2026-11-01", OPEN_DATA_ENDS
    else:
        commit, merged = merged_commit()
        if commit is None:
            print("not started: the plan is not on main yet")
            return 3
        first, last = first_full_day(merged), SEASON_ENDS
    if args.status or not (args.decisions or args.read):
        with open(path, encoding="utf-8") as lines:
            seen, bad = observations(lines, last=min(last, today))
        rows = decisions(seen, first, min(last, today))
        print("start {}; read once, from {}; games scheduled and seen so far {}, with a usable starting price {}; "
              "unreadable lines {}".format(first, READ_FROM, len(rows), sum(not r["why_not"] for r in rows), bad))
        return 0
    if not args.rehearsal:
        no = why_not_yet(today, args.hint_answer, args.read)
        if no:
            print("not yet: " + no)
            return 3
        changed = unchanged_since(commit)
        if changed:
            print("changed since the plan was merged: {}. Repair: {}".format(", ".join(changed), args.repair or "none named"))
            if not args.repair or set(changed) - set(REPAIRABLE):
                return 3
    with open(path, encoding="utf-8") as lines:
        seen, bad = observations(lines, last=last)
    rows = decisions(seen, first, last)
    if args.decisions:
        with open(args.decisions, "w", encoding="utf-8") as out:
            json.dump({"first": first, "last": last, "rehearsal": args.rehearsal, "rows": rows}, out, indent=1)
        print("{} decisions written; unreadable lines in the price file: {}".format(len(rows), bad))
        return 0
    with open(args.forecasts, encoding="utf-8") as handle:
        built = json.load(handle)
    if (built["first"], built["last"]) != (first, last) or built["frozen"] != fingerprints():
        print("refused: these forecasts were built for another period or by other code")
        return 3
    try:
        events = season_events(last if args.rehearsal else None)
    except RuntimeError as why:
        print("not read, and no slope was worked out: {}".format(why))
        return 3
    count = count_played(events, first, last, built["box_days"], whole=not args.rehearsal)
    if count["problems"]:
        print("not read, and no slope was worked out: " + "; ".join(count["problems"]))
        return 3
    forecasts = {(r["event_id"], r["day"]): r for r in built["rows"]}
    closes = closing_prices(sorted({r["event_id"] for r in rows if not r["why_not"]}))
    usable, why = assemble(rows, forecasts, closes, count["played"])
    if args.rehearsal:
        print("REHEARSAL on games to {}. Already looked at. Not evidence.".format(OPEN_DATA_ENDS))
    print("forecasts file sha256 " + digest(open(args.forecasts, "rb").read()))
    print(report(usable, why, count, built["reference_ok"])[1])
    return 3 if unverified(count, len(usable)) else 0


if __name__ == "__main__":
    sys.exit(main())
