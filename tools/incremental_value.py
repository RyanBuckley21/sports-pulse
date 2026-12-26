"""Does our model know anything the price does not? The arithmetic, and only that.

    python3 -m tools.incremental_value --status        # how many games so far; no weight, ever
    python3 -m tools.incremental_value --read main     # the one finding, NBA (about March 2028)
    python3 -m tools.incremental_value --read hint     # does the price move toward the ensemble?
    python3 -m tools.incremental_value --read late     # late injury news
    python3 -m tools.incremental_value --read early    # early NFL prices
    python3 -m tools.incremental_value --read main --sport cfb    # a range, never a finding

THE RULES ARE NOT HERE. They are docs/incremental-value-plan.md, fixed when PR #101 was
merged. Where this file and that one disagree, that one wins and this is a bug.

IT WRITES NOTHING. It reads committed files with `git show` (fetch first) and prints. The one
thing it asks the internet for is ESPN's season schedule, free, for the coverage of a reading;
`--schedule FILE` reads a saved one instead.

IT REFUSES TO LOOK EARLY. `--read` answers "not yet" and exits 3 until the plan's own date for
that part has passed. `--status` counts games and cannot fit anything. Nobody works out the
weight before then, here or by calling the functions below by hand: a number seen early is a
number that can change what somebody does about it.

Nothing on the site and no workflow reads this. No price and no result here reaches a model.
"""

import argparse
import datetime
import hashlib
import json
import math
import os
import random
import re
import subprocess
import sys
from collections import Counter, defaultdict
from zoneinfo import ZoneInfo

import requests

import parlay_boost
import slate_clock
from fetchers import cfb, nba, nfl
from tools.devig_calibration import devig_methods

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_REF = "origin/claude/forward-test-data"
MAIN_REF = "origin/main"
EASTERN = ZoneInfo("America/New_York")

MERGED_AT = "2026-12-26T18:16:05Z"           # GitHub's merged_at for PR #101, so START is 2026-12-27
EXPERIMENT = "2026-12"
PLANNED = {"nba": 1535, "cfb": 1090, "nfl": 1070}
PHASE = {"nba": "REG", "nfl": "REG", "cfb": "regular"}
SETTLE_DAYS = 10                             # a result or a close recorded later than this changes nothing
CLOSES = "2028-04-30"                        # game 1,535 not played by then: record incomplete
FIRST_SEASON_ENDS = "2027-04-30"             # the last day of the 2026-27 rows (regular season only)
FIRST_READ = "2027-05-01"                    # the hint and the late-news question
MIN_COVERAGE = .90
PLANNING_SIZE = .40
SEED, RESAMPLES = 17, 2000                   # the forward test's own (experiment/report.py)
MIN_DAYS = 5
BANDS, BAND_GAMES = (.5, .6, .7, .8, .9, 1.01), 100
EARLY_GAMES, EARLY_DAYS, EARLY_CLOSES = 200, 3, "2028-02-29"
SURVEY = ("fanduel", "betmgm", "betrivers", "espnbet", "hardrockbet", "ballybet", "betparx", "fliff")
MIN_BOOKS, FRESH_MINUTES = 5, 15
CLUB = {"WSH": "WAS", "LAR": "LA"}           # ESPN's NFL name where nflverse's differs


# ------------------------------------------------------------------- time

def instant(text):
    when = datetime.datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    if when.tzinfo is None:
        raise ValueError("timestamp without a zone: {!r}".format(text))
    return when.astimezone(datetime.timezone.utc)


def first_full_day(merged_at):
    """The first full Eastern calendar day after the merge."""
    day = datetime.date.fromisoformat(slate_clock.eastern_date(instant(merged_at)))
    return (day + datetime.timedelta(days=1)).isoformat()


def midnight(day):
    """00:00 Eastern on `day`, as an instant."""
    d = datetime.date.fromisoformat(day)
    return datetime.datetime(d.year, d.month, d.day, tzinfo=EASTERN).astimezone(datetime.timezone.utc)


def plus(day, n):
    return (datetime.date.fromisoformat(day) + datetime.timedelta(days=n)).isoformat()


def monday(day):
    return plus(day, -datetime.date.fromisoformat(day).weekday())


# -------------------------------------------------------------- arithmetic

def logit(p):
    return math.log(p / (1 - p))


def sigmoid(z):
    return 1 / (1 + math.exp(-z)) if z >= 0 else math.exp(z) / (1 + math.exp(z))


def solve(m, v):
    """m x = v by elimination, or None when m cannot be inverted."""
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


def normal(xs, weights, targets):
    """(X'WX, X'Wt)."""
    k = len(xs[0])
    m, v = [[0.0] * k for _ in range(k)], [0.0] * k
    for x, w, t in zip(xs, weights, targets):
        for i in range(k):
            wx = w * x[i]
            v[i] += wx * t
            for j in range(i, k):
                m[i][j] += wx * x[j]
    for i in range(k):
        for j in range(i):
            m[i][j] = m[j][i]
    return m, v


def least_squares(xs, ys, counts=None, start=None):
    m, v = normal(xs, counts or [1.0] * len(xs), ys)
    return solve(m, v)


def logistic(xs, ys, counts=None, start=None):
    """Maximum likelihood by Newton's method, no penalty. None when it does not
    settle, which is an answer the caller has to deal with, never a zero."""
    counts = counts or [1.0] * len(xs)
    b = list(start or [0.0] * len(xs[0]))
    for _ in range(50):
        ps = [sigmoid(sum(c * v for c, v in zip(b, x))) for x in xs]
        ws = [max(p * (1 - p), 1e-12) for p in ps]
        m, _ = normal(xs, [n * w for n, w in zip(counts, ws)], ys)
        _, g = normal(xs, counts, [y - p for y, p in zip(ys, ps)])
        step = solve(m, g)
        if step is None or max(map(abs, step)) > 25:
            return None
        b = [c + s for c, s in zip(b, step)]
        if max(map(abs, step)) < 1e-9:
            return b
    return None


def draws(days):
    """{day: how often it was drawn}, 2,000 times: the forward test's own day
    bootstrap (experiment/report.py `interval`), same seed and same calls."""
    keys, rng = sorted(set(days)), random.Random(SEED)
    for _ in range(RESAMPLES):
        yield Counter(keys[rng.randrange(len(keys))] for _ in keys)


def middle(values):
    values = sorted(values)
    return values[int(.025 * RESAMPLES)], values[int(.975 * RESAMPLES) - 1]


def day_range(fit, xs, ys, days, which):
    """The 95% range of coefficient `which` when whole game days are redrawn and
    the fit is made again each time. None under five days, or if any refit fails."""
    if len(set(days)) < MIN_DAYS:
        return None
    start, out = fit(xs, ys), []
    if start is None:
        return None
    for drawn in draws(days):
        keep = [(x, y, float(drawn[d])) for x, y, d in zip(xs, ys, days) if drawn[d]]
        b = fit([k[0] for k in keep], [k[1] for k in keep], [k[2] for k in keep], start)
        if b is None:
            return None
        out.append(b[which])
    return middle(out)


def mean_range(values, days):
    """The 95% range of a mean over whole game days."""
    if len(set(days)) < MIN_DAYS:
        return None
    total, n = defaultdict(float), Counter(days)
    for v, d in zip(values, days):
        total[d] += v
    return middle([sum(k * total[d] for d, k in drawn.items()) / sum(k * n[d] for d, k in drawn.items())
                   for drawn in draws(days)])


def t_critical(df):
    """The two-sided 95% point of Student's t (Cornish-Fisher; 2.045 at 29)."""
    z = 1.959964
    return (z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)
            + (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / (384 * df ** 3))


def club_range(xs, ys, clubs, b, which):
    """The same coefficient's range when ANY two games sharing a club may be
    related. The sum over all such pairs of score x score' is the clubs' own
    sums less the pairs of clubs' (a rematch shares both and is counted twice)."""
    k, by_club, by_pair = len(b), defaultdict(lambda: [0.0] * len(b)), defaultdict(lambda: [0.0] * len(b))
    ps = [sigmoid(sum(c * v for c, v in zip(b, x))) for x in xs]
    for x, y, p, pair in zip(xs, ys, ps, clubs):
        for i in range(k):
            s = x[i] * (y - p)
            by_club[pair[0]][i] += s
            by_club[pair[1]][i] += s
            by_pair[tuple(sorted(pair))][i] += s
    meat = [[sum(v[i] * v[j] for v in by_club.values()) - sum(v[i] * v[j] for v in by_pair.values())
             for j in range(k)] for i in range(k)]
    bread, _ = normal(xs, [p * (1 - p) for p in ps], ys)
    row = solve(bread, [1.0 if i == which else 0.0 for i in range(k)])
    if row is None:
        return None
    variance = sum(row[i] * meat[i][j] * row[j] for i in range(k) for j in range(k))
    if variance <= 0:
        return None
    half = t_critical(len(by_club) - 1) * math.sqrt(variance)
    return b[which] - half, b[which] + half


# ---------------------------------------------------- which rows may be used

def unapproved(row, reg):
    """Why a row does not belong to the approved forward test, or None. The
    questions experiment/seasons.py `unexplained` and `set_aside` ask, on the
    same list; that file is on another branch and cannot be imported."""
    got, day = row["version"], row["slate_date"]
    season = (nba.season_year_for_date(datetime.date.fromisoformat(day)) if row["sport"] == "nba"
              else {"nfl": nfl, "cfb": cfb}[row["sport"]].season_for_date(day))
    if {a["fingerprint"] for a in reg["set_aside"]} & {got.get(k) for k in ("frozen", "nfl_winprob", "config", "method", "code")}:
        return "set aside by the owner"
    v = next((x for x in reg["versions"] if (x["sport"], x["season"]) == (row["sport"], season)), None)
    if v is None or row["slate_date"] < v["from"]:
        return "season not approved"
    if any(got.get(role) != item["fingerprint"] for role, item in v["files"].items()):
        return "numbers not approved"
    if got.get("config") != v["config"]:
        return "settings not approved"
    if "method" in got:
        if got["method"] not in {a["fingerprint"] for a in reg["approved"]["method"]} or (got.get("id"), got.get("season")) != (v["id"], season):
            return "code not approved"
    elif got.get("code") not in reg["code_before_method"]:
        return "code not approved"
    return None


def draftkings(name):
    """The feeds write it "DraftKings" and "Draft Kings". Nothing else is it."""
    return "".join(str(name or "").lower().split()) == "draftkings"


def usable(row, reg, start):
    """Rules 1 to 3 of the plan, bar the sport and slot. The reason it fails, or None."""
    if row.get("type") != "prediction" or row.get("experiment") != EXPERIMENT or row.get("pilot") is not False:
        return "not this experiment"
    if row["phase"] != PHASE[row["sport"]]:
        return "not the regular season"
    if row["slate_date"] < start or instant(row["predicted_at"]) < midnight(start):
        return "before START"
    if instant(row["predicted_at"]) >= instant(row["start"]):
        return "written after the start"
    price = (row.get("market") or {}).get("decision") or {}
    if row.get("eligible") is not True:
        return "not eligible: " + ("; ".join(row.get("why_not") or []) or "no reason given")
    if not draftkings(price.get("provider")):
        return "not DraftKings' price"
    ours = ((row.get("models") or {}).get(row["sport"] + "_ensemble") or {}).get("prob")
    if not all(isinstance(p, (int, float)) and 0 < p < 1 for p in (price.get("fair_home"), ours)):
        return "no usable chance"
    return unapproved(row, reg)


def firsts(rows):
    """({key: first row}, [keys written again])."""
    out, again = {}, []
    for r in rows:
        if r["key"] in out:
            again.append(r["key"])
        else:
            out[r["key"]] = r
    return out, again


def market(row):
    return logit(row["market"]["decision"]["fair_home"])


def ensemble(row):
    return logit(row["models"][row["sport"] + "_ensemble"]["prob"])


def result_at(history, when):
    """1 or 0 for the home team, by the last word on file before `when`; None if
    there was none, or it was not a finished game with a winner."""
    seen = [r for r in history if instant(r["settled_at"]) < when]
    if not seen or seen[-1]["status"] != "final" or seen[-1].get("winner") not in ("home", "away"):
        return None
    return 1 if seen[-1]["winner"] == "home" else 0


def settled_by(row):
    return instant(row["start"]) + datetime.timedelta(days=SETTLE_DAYS)


def order(row):
    return instant(row["start"]), int(row["id"])


def in_time(sport, day):
    """Whether a game played on `day` can still count. Only the NBA's plan has a last day."""
    return sport != "nba" or day <= CLOSES


def qualifying(files, sport, start):
    """Every game that qualifies, in the plan's order, and why the rest do not."""
    rows, again = firsts([r for r in files["predictions"] if r.get("sport") == sport and r.get("slot") == "morning"])
    results = defaultdict(list)
    for r in files["results"]:
        results[r["key"]].append(r)
    good, why = [], Counter()
    for r in rows.values():
        reason = usable(r, files["versions"], start) or (None if in_time(sport, r["slate_date"]) else "after the plan closed")
        history = results["{}|{}".format(sport, r["id"])]
        won = None if reason else result_at(history, settled_by(r))
        if reason or won is None:
            why[reason or ("called off or moved" if any(h["status"] == "void" for h in history) else "no final result on file")] += 1
            continue
        good.append(dict(r, won=won, history=history,
                         late_words=sum(instant(h["settled_at"]) >= settled_by(r) for h in history)))
    return sorted(good, key=order), why, again


def coverage(good, last, schedule, start):
    """Qualifying games over games PLAYED, on every Eastern date from START to
    `last`. Played is the schedule's word, so a day we never ran counts."""
    played = {str(g["id"]): g["slate_date"] for g in schedule if start <= g["slate_date"] <= last and g["completed"]}
    mine = {r["id"]: r["slate_date"] for r in good if r["slate_date"] <= last}
    strange = sorted(i for i in mine if i not in played)
    if strange:
        raise ValueError("the schedule does not list {} counted game(s), first {}: it is not whole".format(len(strange), strange[0]))
    if not played:
        raise ValueError("the schedule lists no games from {} to {}".format(start, last))
    return {"share": len(mine) / len(played), "counted": len(mine), "played": len(played),
            "blank_days": sorted(set(played.values()) - set(mine.values()))}


# ---------------------------------------------------------------- main test

def finding(rng, share):
    """The plan's table, in its order."""
    if share < MIN_COVERAGE:
        return "Record incomplete"
    low, high = rng
    if low > 0:
        return "Positive association"
    if high < 0:
        return "Negative association"
    if high < PLANNING_SIZE:
        return "Not established; +0.40 or more excluded"
    return "Not settled"


MEANS = {
    "Record incomplete": "No finding. The numbers below are printed and are not one.",
    "Positive association": "The ensemble carries information beyond this price. Not yet a better forecast, and not a bet.",
    "Negative association": "Also information, if real: given the price, home teams the ensemble likes more won less often. "
                            "Not proof the model is backwards, and not a reason to bet against it.",
    "Not established; +0.40 or more excluded": "This does not show the model adds nothing. Smaller positive effects, and negative "
                                               "ones inside the range, remain possible.",
    "Not settled": "This cannot tell a sizeable contribution from none.",
}


def association(sample):
    """The fit, its range over game days, and the checks that cannot change it."""
    xs, ys = [[1.0, market(r), ensemble(r)] for r in sample], [r["won"] for r in sample]
    days, clubs = [r["slate_date"] for r in sample], [(r["home"], r["away"]) for r in sample]
    b = logistic(xs, ys)
    if b is None:
        raise ValueError("the fit did not settle")
    books = [r for r in sample if (r["market"].get("consensus") or {}).get("fair_home")]
    bx, by = [[1.0, logit(r["market"]["consensus"]["fair_home"]), ensemble(r)] for r in books], [r["won"] for r in books]
    bare = [x[1:] for x in xs]
    return {"b": b, "range": day_range(logistic, xs, ys, days, 2), "clubs": club_range(xs, ys, clubs, b, 2),
            "no_home": ((logistic(bare, ys) or [None] * 2)[1], day_range(logistic, bare, ys, days, 1), len(sample)),
            "all_books": ((logistic(bx, by) or [None] * 3)[2] if books else None,
                          day_range(logistic, bx, by, [r["slate_date"] for r in books], 2) if books else None, len(books))}


NAMES = ("DraftKings", "DraftKings recalibrated", "recalibrated, plus the ensemble", "the frozen mix", "the ensemble alone")
PAIRS = ((2, 1, "what the ensemble adds"), (1, 0, "what recalibration adds"), (3, 0, "the frozen mix as written"))


def in_time_order(sample):
    """[(row, [five home chances])] for the sample's games after the first
    season. Before each Monday the two fitted forecasts are made again from
    results on file by then, as they stood then. A game's own ten days hold here
    too: a correction the finding ignores must not teach a forecast."""
    out, fits = [], {}
    for r in sample:
        if r["slate_date"] <= FIRST_SEASON_ENDS:
            continue
        week = monday(r["slate_date"])
        if week not in fits:
            now = midnight(week)
            past = [(g, result_at(g["history"], min(now, settled_by(g)))) for g in sample if instant(g["start"]) < now]
            past = [(g, y) for g, y in past if y is not None]
            ys = [y for _, y in past]
            fits[week] = (logistic([[1.0, market(g)] for g, _ in past], ys),
                          logistic([[1.0, market(g), ensemble(g)] for g, _ in past], ys)) if past else (None, None)
        two, three = fits[week]
        if two is None or three is None:
            raise ValueError("no forecast could be fitted for the week of {}".format(week))
        m, e, mix = market(r), ensemble(r), r["rules"]["combined"]
        out.append((r, [sigmoid(m), sigmoid(two[0] + two[1] * m), sigmoid(three[0] + three[1] * m + three[2] * e),
                        sigmoid(mix["strength"] * (1 if mix["side"] == "home" else -1)), sigmoid(e)]))
    return out


def log_loss(p, won):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return -math.log(p if won else 1 - p)


def brier(p, won):
    return (p - won) ** 2


def scores(scored):
    days, won = [r["slate_date"] for r, _ in scored], [r["won"] for r, _ in scored]
    table, pairs, bands = [], [], []
    for i, name in enumerate(NAMES):
        ps = [c[i] for _, c in scored]
        line = logistic([[1.0, logit(p)] for p in ps], won)
        table.append((name, sum(map(log_loss, ps, won)) / len(ps), sum(map(brier, ps, won)) / len(ps),
                      line and line[1], (sum(ps) - sum(won)) / len(ps)))
        for low, high in zip(BANDS, BANDS[1:]):
            mine = [(max(p, 1 - p), (p > .5) == bool(y)) for p, y in zip(ps, won) if low <= max(p, 1 - p) < high]
            if len(mine) >= BAND_GAMES:
                bands.append((name, low, min(high, 1.0), len(mine), sum(m[0] for m in mine) / len(mine), sum(m[1] for m in mine) / len(mine)))
    for a, b, words in PAIRS:
        for loss, what in ((log_loss, "log loss"), (brier, "Brier")):
            gap = [loss(c[a], y) - loss(c[b], y) for (_, c), y in zip(scored, won)]
            pairs.append((words, what, sum(gap) / len(gap), mean_range(gap, days)))
    return {"n": len(scored), "table": table, "pairs": pairs, "bands": bands}


# ---------------------------------------------------- the price as the answer

def closes(rows):
    """{key: [(seen_at, fact, DraftKings' home no-vig chance at the close)]}."""
    out = defaultdict(list)
    for r in rows:
        if r.get("event") == "cleared":
            continue
        for book in r["fact"]["books"]:
            if book.get("basis") == "close" and draftkings(book.get("provider")):
                fair = parlay_boost.no_vig(book.get("home_close"), book.get("away_close"))
                if fair:
                    out[r["key"]].append((instant(r["seen_at"]), r["fact"], fair[0]))
    return out


def close_of(found, start):
    """The last close recorded within ten days of the game, or None."""
    good = [c for c in found if c[0] < start + datetime.timedelta(days=SETTLE_DAYS)]
    return good[-1] if good else None


def moved(xs, ys, days, names):
    """Least squares and each coefficient's range over game days."""
    b = least_squares(xs, ys)
    return {"n": len(ys), "days": len(set(days)),
            "terms": [(name, b and b[i + 1], day_range(least_squares, xs, ys, days, i + 1)) for i, name in enumerate(names)]}


def hint(files, start):
    rows, _ = firsts([r for r in files["predictions"] if r.get("sport") == "nba" and r.get("slot") == "morning"])
    known, why, use = closes(files["closing"]), Counter(), []
    for r in rows.values():
        reason = usable(r, files["versions"], start) or ("after the first season" if r["slate_date"] > FIRST_SEASON_ENDS else None)
        end = None if reason else close_of(known["nba|" + r["id"]], instant(r["start"]))
        if reason or end is None:
            why[reason or "no closing price"] += 1
        else:
            use.append((r, logit(end[2]) - market(r)))
    use.sort(key=lambda u: order(u[0]))
    return use, why


def adjustment(row, review):
    """(home-team log odds the injury list moves the ensemble by, None), or
    (None, why it is missing). Nobody newly out is 0.0. Not knowing never is."""
    if row.get("availability") is None:
        return None, "no injury list had answered"
    if review is None:
        return None, "no ensemble review"
    if not all((row.get("what_if") or {}).get(side) for side in ("home", "away")):
        return None, "no list of regulars"
    said = review["sensitivity"].get("tonight's list")
    if said is None:
        return 0.0, None
    if not (0 < said < 1 and 0 < review["chance"] < 1):
        return None, "no usable answer"
    return (logit(said) - logit(review["chance"])) * (1 if review["side"] == "home" else -1), None


def ruled_out(row):
    """Regulars who played last time and are Out on this row's list."""
    listed = {str(p[4]): p[2] for side in ("home", "away") for p in row["availability"][side]}
    return {m["id"] for side in ("home", "away") for m in row["what_if"][side] if m["last"] and listed.get(str(m["id"])) == "Out"}


def late_pairs(files, start):
    rows, _ = firsts([r for r in files["predictions"] if r.get("sport") == "nba"])
    reviews, _ = firsts([dict(r, key=r["prediction"]) for r in files["reviews"] if r.get("forecaster") == "nba_ensemble"])
    known, why, kinds, use = closes(files["closing"]), Counter(), Counter(), []
    for key, first in rows.items():
        if first["slot"] != "morning" or first["slate_date"] > FIRST_SEASON_ENDS:
            continue
        second = rows.get("nba|{}|late".format(first["id"]))
        reason = usable(first, files["versions"], start)
        if reason:
            why["morning row: " + reason] += 1
            continue
        reason = "no late row" if second is None else usable(second, files["versions"], start)
        if reason:
            why[reason if second is None else "late row: " + reason] += 1
            continue
        if first["models"]["nba_ensemble"]["prob"] != second["models"]["nba_ensemble"]["prob"]:
            why["the ensemble's own inputs changed"] += 1
            continue
        (was, no1), (now, no2) = adjustment(first, reviews.get(key)), adjustment(second, reviews.get(second["key"]))
        end = close_of(known["nba|" + first["id"]], instant(second["start"]))
        if no1 or no2 or end is None:
            why["morning: " + no1 if no1 else "late: " + no2 if no2 else "no closing price"] += 1
            continue
        a, b = ruled_out(first), ruled_out(second)
        kinds["both" if b - a and a - b else "newly out" if b - a else "no longer out" if a - b else "no change"] += 1
        use.append((second, [1.0, now - was, was, market(second) - market(first)], logit(end[2]) - market(second)))
    use.sort(key=lambda u: order(u[0]))
    return use, why, kinds


def power(home, away):
    """The home chance with the margin removed by the power method."""
    fair = devig_methods(parlay_boost.american_to_decimal(home), parlay_boost.american_to_decimal(away))["power"]
    return fair[0] if isinstance(fair, (tuple, list)) else fair


def proportional(home, away):
    return parlay_boost.no_vig(home, away)[0]


def snapshot_prices(snap):
    """{book: (home, away)} for books with both prices, fresh at the capture."""
    at, out = instant(snap["captured_at"]), {}
    for book, p in snap["prices"].items():
        if p.get("home") is None or p.get("away") is None or not p.get("last_update"):
            continue
        age = at - instant(p["last_update"])
        if datetime.timedelta(0) <= age <= datetime.timedelta(minutes=FRESH_MINUTES) and parlay_boost.no_vig(p["home"], p["away"]):
            out[book] = (p["home"], p["away"])
    return out


def early_games(files, start, sport):
    """The usable games in kickoff order, and why the rest are not."""
    known, by_clubs = closes(files["closing"]), defaultdict(set)
    for key, found in known.items():
        fact = found[-1][1]
        if fact["sport"] == "nfl":
            by_clubs[(CLUB.get(fact["away"], fact["away"]), CLUB.get(fact["home"], fact["home"]),
                      slate_clock.eastern_date(instant(fact["start"])))].add(key)
    games = {}
    for r in files["lines"]:
        if r.get("type") == "snapshot" and r["sport"] == sport:
            games.setdefault(r["game"]["id"], []).append(r)
    use, why = [], Counter()
    for snaps in games.values():
        mine = [s for s in snaps if s["capture_date"] == plus(s["game"]["game_date"], -EARLY_DAYS)]
        snap = min(mine, key=lambda s: s["captured_at"]) if mine else None
        if snap is None:
            why["no snapshot three days before"] += 1
            continue
        if snap["capture_date"] < start:
            why["before START"] += 1
            continue
        prices, g = snapshot_prices(snap), snap["game"]
        others = [prices[b] for b in SURVEY if b in prices]
        if "draftkings" not in prices or "pinnacle" not in prices or len(others) < MIN_BOOKS:
            why["too few fresh prices"] += 1
            continue
        match = by_clubs[(g["away"], g["home"], g["game_date"])] if sport == "nfl" else {k for k in ["{}|{}".format(sport, g["id"])] if k in known}
        if len(match) != 1:
            why["no closing price matched" if not match else "matches several games"] += 1
            continue
        end = close_of(known[next(iter(match))], instant(g["start_utc"]))
        if end is None:
            why["no closing price in time"] += 1
            continue
        book = next(b for b in end[1]["books"] if b.get("basis") == "close" and draftkings(b.get("provider")))
        use.append({"at": g["start_utc"], "id": g["id"], "day": g["game_date"], "dk": prices["draftkings"], "pin": prices["pinnacle"],
                    "others": others, "close": (book["home_close"], book["away_close"])})
    return sorted(use, key=lambda u: (instant(u["at"]), u["id"])), why


def early_fit(use, fair):
    xs, ys = [], []
    for u in use:
        dk, others = logit(fair(*u["dk"])), logit(sum(fair(*o) for o in u["others"]) / len(u["others"]))
        xs.append([1.0, others - dk, logit(fair(*u["pin"])) - others])
        ys.append(logit(fair(*u["close"])) - dk)
    return moved(xs, ys, [u["day"] for u in use], ("other books - DraftKings", "Pinnacle - other books"))


# ------------------------------------------------------------------ reading

class NotYet(Exception):
    """The plan's own date for this part has not come."""


def reading_day(good, sport, today):
    """(the sample, its last date, whole), or NotYet. `whole` is False when the
    plan closed before the planned number was played. The deadline is asked
    BEFORE the count: a later season must never complete a plan that has closed."""
    sample = [g for g in good if in_time(sport, g["slate_date"])][:PLANNED[sport]]
    if len(sample) == PLANNED[sport]:
        last = sample[-1]["slate_date"]
        if today <= plus(last, SETTLE_DAYS):
            raise NotYet("game {:,} was on {}. Results are taken for {} days: read after {}.".format(
                PLANNED[sport], last, SETTLE_DAYS, plus(last, SETTLE_DAYS)))
        return sample, last, True
    if sport == "nba" and today > plus(CLOSES, SETTLE_DAYS):
        return sample, CLOSES, False
    raise NotYet("{:,} of {:,} games so far.".format(len(sample), PLANNED[sport]))


def num(x, places=2):
    return "n/a" if x is None else "{:+.{}f}".format(x, places)


def span(rng, places=2):
    return "not worked out" if rng is None else "{} to {}".format(num(rng[0], places), num(rng[1], places))


def reasons(why):
    return ["- {}: {}".format(k, n) for k, n in sorted(why.items(), key=lambda kv: (-kv[1], kv[0]))] or ["- none"]


def read_main(files, start, today, sport="nba", schedule=None):
    good, why, again = qualifying(files, sport, start)
    sample, last, whole = reading_day(good, sport, today)
    out = ["# Is the ensemble associated with results beyond DraftKings' price? ({})".format(sport.upper()), ""]
    if not whole:
        return out + ["**Record incomplete.** {:,} of {:,} games by {}. The plan is closed and nothing is worked out.".format(
            len(sample), PLANNED[sport], CLOSES)]
    cover = coverage(good, last, schedule, start) if schedule is not None else None
    if sport == "nba" and cover is None:
        raise ValueError("the main reading needs the season schedule for its coverage")
    fit = association(sample)
    if fit["range"] is None:
        raise ValueError("a range could not be worked out")
    if sport == "nba":
        said = finding(fit["range"], cover["share"])
        out += ["**Finding: {}.** {}".format(said, MEANS[said]), ""]
    else:
        out += ["**A range, not a finding.**", ""]
    out += ["- Games: {:,}, {} to {}".format(len(sample), sample[0]["slate_date"], last),
            "- Weight on the ensemble: {}, 95% range {}".format(num(fit["b"][2]), span(fit["range"])),
            "- Weight on the market: {}. Home term: {}".format(num(fit["b"][1]), num(fit["b"][0]))]
    if cover:
        out += ["- Coverage: {:,} of {:,} games played, {:.1%}. Days with games and no counted one: {}".format(
            cover["counted"], cover["played"], cover["share"], ", ".join(cover["blank_days"]) or "none")]
    out += ["", "## Checks that cannot change it", "", "- Repeated clubs: {}".format(span(fit["clubs"]))]
    if sport == "nba" and fit["clubs"] and finding(fit["clubs"], cover["share"]) != said:
        out += ["  - **Sensitive to repeated clubs:** this range alone would read \"{}\".".format(finding(fit["clubs"], cover["share"]))]
    for key, words in (("no_home", "No home term"), ("all_books", "The morning average of all books")):
        out.append("- {}: {}, range {}, {:,} games".format(words, num(fit[key][0]), span(fit[key][1]), fit[key][2]))
    out += ["", "## Rows left out", ""] + reasons(why) + ["- written twice, first kept: {}".format(", ".join(again) or "none"),
            "- counted games with a later correction, not used: {}".format(sum(bool(r["late_words"]) for r in sample))]
    if sport == "nba":
        s = scores(in_time_order(sample))
        out += ["", "## Would it have made better forecasts?", "", "{:,} games of 2027-28, each forecast from earlier results only.".format(s["n"]), "",
                "| Forecast | Log loss | Brier | Slope (1 is right) | Home chance less home wins |", "| --- | --- | --- | --- | --- |"]
        out += ["| {} | {:.4f} | {:.4f} | {} | {} |".format(n, l, b, num(c), num(h, 3)) for n, l, b, c, h in s["table"]]
        out += ["", "| Below 0 is better | Score | Difference | 95% range |", "| --- | --- | --- | --- |"]
        out += ["| {} | {} | {} | {} |".format(w, k, num(g, 4), span(r, 4)) for w, k, g, r in s["pairs"]]
        out += ["", "| Forecast | Favored side given | Games | Said | Won |", "| --- | --- | --- | --- | --- |"]
        out += ["| {} | {:.0%} to {:.0%} | {} | {:.1%} | {:.1%} |".format(*b) for b in s["bands"]]
    return out


def read_moves(title, fits, why, notes=()):
    out = ["# " + title, "", "**Not a finding.** Nothing here shows a profit or stands in for results.", ""]
    for name, f in fits:
        out += ["**{}**: {:,} games over {} days".format(name, f["n"], f["days"])]
        out += ["- {}: {}, 95% range {}".format(t, num(b), span(r)) for t, b, r in f["terms"]] + [""]
    return out + list(notes) + ["## Left out", ""] + reasons(why)


def read_hint(files, start, today):
    if today < FIRST_READ:
        raise NotYet("read from {}.".format(FIRST_READ))
    use, why = hint(files, start)
    fit = moved([[1.0, market(r), ensemble(r)] for r, _ in use], [m for _, m in use], [r["slate_date"] for r, _ in use], ("market", "ensemble"))
    return read_moves("Does the price move toward the ensemble by the close? (NBA, 2026-27)", [("Morning to close", fit)], why)


def read_late(files, start, today):
    if today < FIRST_READ:
        raise NotYet("read from {}.".format(FIRST_READ))
    use, why, kinds = late_pairs(files, start)
    fit = moved([x for _, x, _ in use], [y for _, _, y in use], [r["slate_date"] for r, _, _ in use],
                ("new (since the morning)", "known (by the morning)", "the price's move, morning to evening"))
    return read_moves("Is late injury news already in the evening price? (NBA, 2026-27)", [("Evening to close", fit)], why,
                      ["Injury list since the morning: " + ("; ".join("{} {}".format(k, n) for k, n in sorted(kinds.items())) or "nothing") + ".", ""])


def early_sample(files, start):
    """The NFL games that count, for the reading and for --status alike."""
    use, why = early_games(files, start, "nfl")
    return [u for u in use if u["day"] <= EARLY_CLOSES][:EARLY_GAMES], why


def read_early(files, start, today):
    use, why = early_sample(files, start)
    last = use[-1]["day"] if len(use) == EARLY_GAMES else EARLY_CLOSES
    if today <= plus(last, SETTLE_DAYS):
        raise NotYet("{} of {} usable games. Read after {}.".format(len(use), EARLY_GAMES, plus(last, SETTLE_DAYS))
                     if len(use) == EARLY_GAMES else "{} of {} usable games so far.".format(len(use), EARLY_GAMES))
    college = [u for u in early_games(files, start, "cfb")[0] if u["day"] <= last]
    fits = [("NFL", early_fit(use, proportional)), ("NFL, margin removed by the power method", early_fit(use, power))]
    return read_moves("Does an early DraftKings price come back into line? (NFL, three days before)",
                      fits + ([("College, for comparison", early_fit(college, proportional))] if college else []), why)


def status(files, start, today):
    """Counts and nothing else. It never fits anything."""
    out = ["START {}. Nothing earlier counts. Today is {}.".format(start, today), ""]
    for sport, n in PLANNED.items():
        good, why, _ = qualifying(files, sport, start)
        try:
            closed = not reading_day(good, sport, today)[2]
        except NotYet:
            closed = False
        out += ["{}: {:,} of {:,} games{}".format(sport.upper(), min(len(good), n), n, ". Closed: record incomplete" if closed else "")]
        out += ["  " + r for r in reasons(why)]
    out += ["", "Hint: {} games".format(len(hint(files, start)[0])), "Late news: {} pairs".format(len(late_pairs(files, start)[0])),
            "Early prices: {} of {} NFL games".format(len(early_sample(files, start)[0]), EARLY_GAMES)]
    return out


# ------------------------------------------------------------------- files

def show(ref, path):
    return subprocess.run(["git", "show", "{}:{}".format(ref, path)], cwd=ROOT, check=True, capture_output=True).stdout


def committed():
    """({name: rows}, [what each file was]): the records, as committed."""
    code = re.search(rb"^\s*CODE:\s*([0-9a-f]{40})\s*$", show(MAIN_REF, ".github/workflows/forward-test.yml"), re.M).group(1).decode()
    where = {n: (DATA_REF, "live/{}.jsonl".format(n)) for n in ("predictions", "results", "reviews", "closing")}
    where.update(lines=(MAIN_REF, "data/line_prices.jsonl"), versions=(code, "experiment/versions.json"))
    files, seen = {}, []
    for name, (ref, path) in where.items():
        blob = show(ref, path)
        seen.append("- `{}` at {}: {}".format(path, ref, hashlib.sha256(blob).hexdigest()[:16]))
        files[name] = json.loads(blob) if path.endswith(".json") else [json.loads(x) for x in blob.splitlines() if x.strip()]
    return files, seen


def espn_schedule(today):
    """Every counted game of the seasons since START, from ESPN, free."""
    last = nba.season_year_for_date(datetime.date.fromisoformat(today))
    with requests.Session() as session:
        return [g for season in range(2027, last + 1) for g in nba.fetch_season_games(session, season)]


def main(argv=None, today=None):
    p = argparse.ArgumentParser(description="The arithmetic of docs/incremental-value-plan.md. Reads, prints, writes nothing.")
    what = p.add_mutually_exclusive_group(required=True)
    what.add_argument("--status", action="store_true")
    what.add_argument("--read", choices=("main", "hint", "late", "early"))
    p.add_argument("--sport", choices=sorted(PLANNED), default="nba", help="with --read main; only the NBA has a finding")
    p.add_argument("--schedule", metavar="FILE", help="a saved ESPN season schedule, in place of asking for it")
    args = p.parse_args(argv)
    today, start = today or slate_clock.eastern_date(), first_full_day(MERGED_AT)
    files, seen = committed()
    if args.status:
        print("\n".join(status(files, start, today)))
        return 0
    try:
        if args.read == "main":
            schedule = None
            if args.sport == "nba":
                reading_day(qualifying(files, "nba", start)[0], "nba", today)         # before asking ESPN for anything
                if args.schedule:
                    with open(args.schedule, encoding="utf-8") as fh:
                        schedule = json.load(fh)
                else:
                    schedule = espn_schedule(today)
            lines = read_main(files, start, today, args.sport, schedule)
        else:
            lines = {"hint": read_hint, "late": read_late, "early": read_early}[args.read](files, start, today)
    except NotYet as why:
        print("Not yet: {}".format(why))
        return 3
    print("\n".join(lines + ["", "## Read from", ""] + seen))
    return 0


if __name__ == "__main__":
    sys.exit(main())
