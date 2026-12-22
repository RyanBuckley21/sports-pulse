"""The 30-day price availability study: do price checks at noon and 6 PM Eastern make
better decisions than the one at 5 AM, or only more of them (owner, 2026-12-22)?

THE PLAN IS learning/price_checks.json: what is measured, what each word means, and what
each result leads to. It was registered, with the code that measures it, before any
later check was bought: data/price_study.jsonl holds both digests. Change either and
price_checks.py buys nothing more (`broken`), because the answer would no longer be to
the question that was asked. The study counts from the day after it is switched on, and
its scheduled checks stop after the last day.

WHAT IT READS. decision_log's record of what the page said, so a bet here is a bet a
reader could have placed; both price files; the forward test's log of closing prices. It
writes nothing but its own reports, and nothing in the pipeline reads them.

THREE THINGS IT KEEPS APART
  * the checks on a schedule, and the ones the owner asked for. Nobody taps at random.
  * bets, passes and "no answer". A pass's result is what would have happened.
  * one recommendation shown at three checks is one bet.

  python3 price_study.py --register                  before the first check, and never after
  python3 price_study.py --report --forward DIR      where it stands
  python3 price_study.py --due DIR --forward DIR     the weekly file, if one is due
"""

import argparse
import ast
import collections
import datetime
import hashlib
import inspect
import json
import os
import sys
import textwrap

import line_shop
import slate_clock

ROOT = os.path.dirname(os.path.abspath(__file__))
PLAN_PATH = os.path.join(ROOT, "learning", "price_checks.json")
FILED_PATH = os.path.join(ROOT, "data", "price_study.jsonl")
UTC = datetime.timezone.utc
NAMES = {"nba": "NBA", "nfl": "NFL", "cfb": "College"}
MORNING, MANUAL, SCHEDULE = "morning", "manual", "schedule"
WORDS = {MORNING: "5 AM", "noon": "Noon", "evening": "6 PM", MANUAL: "Asked for"}
SETTLE_DAYS = 3         # the last games' results and closing prices are in by then


# ------------------------------------------------------------- the registration

def load_plan(path=PLAN_PATH):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def load(path=FILED_PATH):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def append(rows, path=FILED_PATH):
    with open(path, "a", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")


def _digest(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def fingerprint(plan):
    return _digest(json.dumps(plan, sort_keys=True, ensure_ascii=False))


def _source(f):
    """A function without its comments and docstring: words may be corrected and
    arithmetic may not."""
    text = textwrap.dedent(inspect.getsource(f))
    first = ast.parse(text).body[0].body[0]
    drop = set(range(first.lineno, first.end_lineno + 1)) if isinstance(first, ast.Expr) and isinstance(getattr(first, "value", None), ast.Constant) else set()
    lines = [line.split("  # ")[0].rstrip() for n, line in enumerate(text.splitlines(), 1) if n not in drop]
    return "\n".join(line for line in lines if line.strip() and not line.strip().startswith("#"))


def method():
    """A digest of everything that decides how the study comes out: which page counts,
    what a bet is, how it is graded and what a price was worth at the close."""
    import decision_log
    import learning_report
    import prediction_cards
    import price_checks
    code = [offers, first, standing, rated, quality, compared, window_rows, asked_for, verdict, _in, _money, _lasted, _table,
            price_checks.checks, price_checks.window_now, price_checks.eligible, price_checks.to_follow, price_checks.follow,
            decision_log.reading, decision_log.offered, decision_log.profit, decision_log._graded, decision_log.results, decision_log.tally, decision_log.looks, decision_log.news,
            prediction_cards.bet, prediction_cards.judged, prediction_cards._worth, line_shop.latest_snapshots, line_shop.fresh_prices,
            learning_report.closes, learning_report._worth_at_close, learning_report.spread, learning_report.reach.__wrapped__, learning_report.tail]
    numbers = [sorted(prediction_cards.PRODUCTION.items()), str(decision_log.PUBLISH_LAG), str(line_shop.QUOTE_TTL), learning_report.RANGE_DAYS]
    return _digest("\n".join([_source(f) for f in code] + [repr(numbers)]))


def registration(filed):
    """The registration the study runs under, or None: the last one, because none can be
    added once it has begun."""
    return next((r for r in reversed(filed) if r["type"] == "registration"), None)


def register(filed, now, plan=None):
    """The row the study is filed as. It says when, and holds the whole plan. UNTIL THE
    FIRST DAY a correction is filed as another row, and the first stays where it is:
    nothing had been bought or seen. From the first day there is no other."""
    if any(r["type"] == "begin" for r in filed):
        raise ValueError("it has begun. A changed plan is a new study, with a new id")
    plan, old = plan or load_plan(), registration(filed)
    row = {"type": "registration", "schema": 1, "written_at": now.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "id": plan["id"], "fingerprint": fingerprint(plan), "method": method(), "plan": plan}
    if old and (old["fingerprint"], old["method"]) == (row["fingerprint"], row["method"]):
        raise ValueError("already registered, exactly as it is")
    return row


def begin(filed, now):
    """The row that starts the clock: written by the first run after the owner switches
    the checks on, and counting from the NEXT day, so that every day is whole."""
    reg = registration(filed)
    if reg is None or any(r["type"] == "begin" for r in filed):
        return None
    day = datetime.date.fromisoformat(slate_clock.eastern_date(now)) + datetime.timedelta(days=1)
    return {"type": "begin", "schema": 1, "written_at": now.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "id": reg["id"],
            "from": str(day), "to": str(day + datetime.timedelta(days=reg["plan"]["days"] - 1))}


def days(filed):
    """(first day, last day) as dates, or None before it has begun."""
    row = next((r for r in filed if r["type"] == "begin"), None)
    return row and (datetime.date.fromisoformat(row["from"]), datetime.date.fromisoformat(row["to"]))


def closed(filed, trigger, day):
    """Why no check may be bought on this day, or None."""
    if registration(filed) is None:
        return "the study these checks belong to is not registered"
    span = days(filed)
    if span is None:
        return "the study has not begun"
    if day < span[0]:
        return "the study begins on {}".format(span[0])
    if trigger == SCHEDULE and day > span[1]:
        return "the study ended on {}, and its scheduled checks with it".format(span[1])
    return None


def broken(filed):
    """What is no longer as it was registered, in words, or None."""
    reg = registration(filed)
    if reg is None:
        return None         # `closed` says so
    if reg["fingerprint"] != fingerprint(load_plan()) or reg["fingerprint"] != fingerprint(reg["plan"]):
        return "the study's plan changed after it was registered"
    return "the code that measures the study changed after it was registered" if reg["method"] != method() else None


# --------------------------------------------------------------- what is counted

def _in(day, span, until):
    """Whether a check made on `day` counts: inside the study, and a day that is over."""
    return str(span[0]) <= day <= min(str(span[1]), until)


def offers(game, known, span, until):
    """[(page, side, check)]: every page that said BET on this game, oldest first, with
    the paid check it stood on. One already called a bet before the study began was not
    decided in it, and neither is any later page of that game."""
    import decision_log
    out = []
    for row in game["pages"]:
        for key in decision_log.KEYS:
            if decision_log.shown(row, key) != "BET":
                continue
            check = known.get((game["sport"], (row["sides"][key]["shop"] or {}).get("captured_at")))
            if check is None or check["day"] < str(span[0]):
                return []
            if _in(check["day"], span, until):
                out.append((row, key, check))
    return out


def first(found, windows):
    """The first of them in these windows, or None: one bet a game."""
    return next((o for o in found if o[2]["window"] in windows), None)


def standing(game, check, looks):
    """What the page said of this game after this check: "BET", "NO BET", "UNAVAILABLE",
    or "unrecorded" when no page of that check was read before the game began. The
    recorder kept every game's answer with the check (decision_log.looks)."""
    look = looks.get(check["id"]) or {"missed": True}
    said = None if look["missed"] else look["answers"].get(game["key"].split("|", 1)[1])
    if not said:
        return "unrecorded"
    return next((word for word in ("BET", "NO BET") if word in (s[0] for s in said.values())), "UNAVAILABLE")


def rated(snapshot):
    """(side, decimal price) of the side the betting rule rated best at DraftKings, bet
    or not: the lower of Pinnacle's chance and the other books' average, as the rule
    reads them. None without a side in the rule's range or without both."""
    import parlay_boost
    prices = snapshot["prices"]
    dk, fair = prices.get("draftkings"), {b: parlay_boost.no_vig(p["home"], p["away"]) for b, p in prices.items() if b != "draftkings"}
    fair = {b: f for b, f in fair.items() if f}
    if not dk or not fair.get("pinnacle") or len(fair) < 2:
        return None
    out = []
    for n, key in enumerate(("home", "away")):
        if line_shop.EDGE_BAND[0] <= dk[key] <= line_shop.EDGE_BAND[1]:
            decimal = parlay_boost.american_to_decimal(dk[key])
            out.append((min(sum(f[n] for f in fair.values()) / len(fair), fair["pinnacle"][n]) * decimal - 1, key, decimal))
    return max(out)[1:] if out else None


def quality(known, snapshots, shut, span, until):
    """[{day, sport, window, morning, later}]: on the day of the game, what the best-rated
    side's price was worth at the close, at the 5 AM check and at each later scheduled
    one. The same games both times. NEEDS NO BET, so it is the one measure here with
    enough in it to say something in 30 days."""
    import learning_report
    worth = collections.defaultdict(dict)
    for s in snapshots:
        check = known.get((s["sport"], s["captured_at"]))
        game = s["game"]
        if not check or check["trigger"] != SCHEDULE or check["day"] != game["game_date"] or not _in(check["day"], span, until):
            continue
        side = rated(s)
        value = side and learning_report._worth_at_close(shut, s["sport"], game["id"], game["game_date"], game["home"], side[0] == "away", side[1])
        if value is not None:
            worth[s["sport"], str(game["id"]), check["day"]][check["window"]] = value
    return [{"day": day, "sport": sport, "window": window, "morning": got[MORNING], "later": value}
            for (sport, _, day), got in sorted(worth.items()) if MORNING in got for window, value in got.items() if window != MORNING]


def _money(game, offer, shut):
    """One bet, graded at the price on its page: decision_log's rule for a result, and
    what the price was worth at the close."""
    import decision_log
    import learning_report
    row, key, check = offer
    side = decision_log._graded(row, key, game["result"])
    close = None if side["outcome"] == "void" else learning_report._worth_at_close(
        shut, game["sport"], game["key"].split("|", 1)[1], game["slate"], game["home"], key == "away", side["decimal"])
    return dict(side, close=close, day=check["day"], sport=game["sport"], window=check["window"], bet="{}|{}|{}".format(game["key"], game["slate"], side["side"]),
                need=1 / side["decimal"], at=row["published_at"], versus="{} vs {}".format(game["away"], game["home"]))


def compared(tab, known, looks, shut, span, until):
    """One entry a game: the bet the morning alone would have made, and the bet the whole
    schedule made, each or None. `same` marks a game the morning check had priced that
    day or before: the two can only be compared on those. `said` is what the morning's
    page made of it. Checks the owner asked for are in neither."""
    out, windows = [], (MORNING, "noon", "evening")
    priced = collections.defaultdict(list)
    for check in known.values():
        if check["trigger"] == SCHEDULE and _in(check["day"], span, until):
            for gid in check["games"]:
                priced[check["sport"], gid].append(check)
    for game in tab:
        mine = sorted(priced.get((game["sport"], game["key"].split("|", 1)[1])) or [], key=lambda c: c["captured_at"])
        if not mine:
            continue
        # A bet the 5 AM check found LATER was not missed by it, even after the last day.
        old = first(offers(game, known, (span[0], datetime.date.max), "9999"), (MORNING,))
        new = first(offers(game, known, span, until), windows)
        early = [c for c in mine if c["window"] == MORNING and (new is None or c["day"] <= new[2]["day"])]
        out.append({"key": game["key"], "sport": game["sport"], "day": new[2]["day"] if new else mine[-1]["day"],
                    "same": bool(early) and any(c["window"] != MORNING for c in mine), "said": standing(game, early[-1], looks) if early else "not priced",
                    "old": old and _money(game, old, shut), "new": new and _money(game, new, shut)})
    return out


def _table(bets):
    """How a list of bets came out, for a row of a table."""
    import decision_log
    import learning_report as lr
    t = decision_log.tally(bets)
    settled = [b for b in bets if b["outcome"] in ("won", "lost")]
    closes = [b["close"] for b in bets if b["close"] is not None]
    return [lr.pct(lr.mean(closes), True) + (" ({})".format(len(closes)) if closes else ""),
            "{} of {} ({}), needs {}".format(t["won"], len(settled), lr.pct(t["won"] / len(settled)), lr.pct(lr.mean(b["need"] for b in settled))) if settled else "—",
            "{} on {}".format(lr.pct(t["roi"], True), t["staked"]) if t["staked"] else "—"]


def _lasted(bets, followed):
    """(median minutes, how many were followed, how many outlasted the hour or the wait)."""
    ends = {r["bet"]: r for r in followed if r["ended"]}
    got = [ends[b["bet"]] for b in bets if b["bet"] in ends]
    held = sorted(r["held"] for r in got)
    return "{:.0f} min or more, {} followed, {} still good at the end".format(held[len(held) // 2], len(got), sum(r["ended"] != "worse" for r in got)) if got else "—"


def window_rows(tab, known, looks, games, runs, followed, shut, plan, span, until):
    """{(sport, window): figures} for each scheduled window."""
    out = {}
    last = min(datetime.date.fromisoformat(until), span[1])
    held = max(0, (last - span[0]).days + 1)
    for sport in plan["sports"]:
        for window in (MORNING, "noon", "evening"):
            mine = [c for c in known.values() if c["sport"] == sport and c["window"] == window and c["trigger"] == SCHEDULE and _in(c["day"], span, until)]
            answered = {c["day"] for c in mine} | {r["capture_date"] for r in runs if r["type"] == "run" and r.get("window") == window and r["sport"] == sport
                                                   and r["trigger"] == SCHEDULE and _in(r["capture_date"], span, until)}
            said = collections.Counter(standing(g, c, looks) for c in mine for g in tab if g["sport"] == sport and g["key"].split("|", 1)[1] in c["games"])
            found = [g for g in games if g["sport"] == sport and g["new"] and g["new"]["window"] == window]
            bets = [g["new"] for g in found]
            out[sport, window] = {"days": held, "answered": len(answered), "bought": len(mine), "credits": sum(c["credits"] for c in mine),
                                  "recorded": sum((looks.get(c["id"]) or {"missed": True})["missed"] is False for c in mine),
                                  "said": said, "bets": bets, "missed": [g["new"] for g in found if window != MORNING and not g["old"]], "lasted": _lasted(bets, followed)}
    return out


def asked_for(tab, known, followed, shut, games, span, until):
    """The checks the owner asked for, by sport, apart from everything else: what they
    cost, the bets only they showed first, and how many a scheduled check showed too."""
    planned = {g["key"] for g in games if g["new"]}
    out = {}
    for check in known.values():
        if check["trigger"] == MANUAL and str(span[0]) <= check["day"] <= until:
            mine = out.setdefault(check["sport"], {"checks": 0, "credits": 0, "bets": [], "also": 0})
            mine["checks"] += 1
            mine["credits"] += check["credits"]
    for game in tab:
        found = offers(game, known, (span[0], datetime.date.max), until)
        if found and found[0][2]["trigger"] == MANUAL:
            out[game["sport"]]["bets"].append(_money(game, found[0], shut))
            out[game["sport"]]["also"] += game["key"] in planned
    for mine in out.values():
        mine["lasted"] = _lasted(mine["bets"], followed)
    return out


def verdict(windows, games, better, plan, span, until):
    """(state, what it means). The rules of the plan, in its order. BEFORE THE LAST DAY
    THERE IS NO VERDICT, only a request to look once the third bet has come."""
    import learning_report as lr
    added = [g["new"] for g in games if g["new"] and g["new"]["window"] != MORNING and not g["old"]]
    planned = sum(w["days"] for w in windows.values())
    kept = sum(w["answered"] - (w["bought"] - w["recorded"]) for w in windows.values())
    last = datetime.date.fromisoformat(until)
    if last < span[1]:
        day = max(0, (last - span[0]).days + 1)
        if len(added) >= plan["review_at"]:
            return "REVIEW REQUESTED", "Day {} of {}. {} bets added. The list below is for the owner to look at. It does not show a profit and does not justify a subscription.".format(day, plan["days"], len(added))
        return "UNDER WAY", "Day {} of {}. {} bet{} added so far. No verdict before the last day.".format(day, plan["days"], len(added), "" if len(added) == 1 else "s")
    if kept < plan["coverage"] * planned:
        return "NOT A FAIR TEST: STOP", "Only {} of {} scheduled checks ran and are on record. Nothing here supports going on.".format(kept, planned)
    if len(added) < plan["review_at"]:
        return "NO MEANINGFUL IMPROVEMENT: STOP", "{} bet{} added in {} days, for {} credits. Good prices may exist and are rare. I recommend against continuing.".format(
            len(added) or "No", "" if len(added) == 1 else "s", plan["days"], sum(w["credits"] for (_, name), w in windows.items() if name != MORNING))
    worth = [b["close"] for b in added if b["close"] is not None]
    if not worth or lr.mean(worth) <= 0:
        return "MORE ACTIVITY, NOT BETTER DECISIONS: STOP", "{} bets added, worth {} a unit at the closing price ({} known). I recommend against continuing.".format(
            len(added), lr.pct(lr.mean(worth), True), len(worth))
    whole = lr.spread(better, lambda i: i["later"] - i["morning"])
    return "OWNER'S REVIEW", "{} bets added, worth {} a unit at the closing price. {} This shows that such bets exist. It does not show a profit and does not justify a subscription.".format(
        len(added), lr.pct(lr.mean(worth), True), "On every game, the later price was {} the morning's.".format(
            "better than" if whole and whole[1] > 0 else "worse than" if whole and whole[2] < 0 else "no better or worse, as far as this can tell, than"))


# -------------------------------------------------------------------- the report

def build(decisions, morning, runs, followed, shut, filed, until):
    """The report, as text. `until` is the last day that is over."""
    import decision_log
    import learning_report as lr
    import price_checks
    plan, span = load_plan(), days(filed)
    if span is None or until < str(span[0]):
        return "# Price checks\n\nThe study has not begun. Its plan is `learning/price_checks.json`.\n"
    known = {(c["sport"], c["captured_at"]): c for c in price_checks.checks(morning, runs)}
    looks = {r["check"]: r for r in decisions if r["type"] == "look"}
    tab = decision_log.games(decisions)
    games = compared(tab, known, looks, shut, span, until)
    windows = window_rows(tab, known, looks, games, runs, followed, shut, plan, span, until)
    better = quality(known, [r for r in morning + runs if r["type"] == "snapshot"], shut, span, until)
    asked = asked_for(tab, known, followed, shut, games, span, until)
    state, words = verdict(windows, games, better, plan, span, until)
    why = broken(filed)
    if why:
        state, words = "SUSPENDED", why[0].upper() + why[1:] + ". Nothing below may be read as a result."
    out = ["# Price checks, to " + until, "", "**{}.** {}".format(state, words), "",
           "Study days: {} to {}. The rules were fixed before the first check (`learning/price_checks.json`).".format(*span), "", "## Each window", ""]
    rows = []
    for (sport, window), w in windows.items():
        n = len(w["missed"])
        rows.append([NAMES[sport] + ", " + WORDS[window], "{} of {}".format(w["answered"], w["days"]), "{} of {}".format(w["recorded"], w["bought"]), w["credits"],
                     w["said"]["BET"], w["said"]["NO BET"], w["said"]["UNAVAILABLE"] + w["said"]["unrecorded"], len(w["bets"]),
                     "—" if window == MORNING else "{:.0f}".format(w["credits"] / n) if n else "none added for {}".format(w["credits"])])
    out += lr.table(["Check", "Ran", "On record", "Credits", "Said bet", "Passed", "No answer", "New bets", "Credits a new bet"], rows)
    out += ["\"Said\" counts every game at every check. \"New bets\" counts a game once, at the check that called it first.", ""]
    rows = [[NAMES[s] + ", " + WORDS[w], len(got["bets"])] + _table(got["bets"]) + [got["lasted"]] for (s, w), got in windows.items() if got["bets"]]
    out += ["## The bets", ""] + (lr.table(["Check", "Bets", "Worth at the close", "Won", "Return at the price shown", "How long the price lasted"], rows) if rows else ["None yet.", ""])
    added = [g for g in games if g["new"] and g["new"]["window"] != MORNING and not g["old"]]
    if added:
        out += ["### What the morning missed", ""] + lr.table(
            ["Day", "Game", "Bet", "Found at", "The morning said", "Worth at the close", "Result"],
            [[g["new"]["day"], g["new"]["versus"], "{} {:+d}".format(g["new"]["side"], g["new"]["american"]), WORDS[g["new"]["window"]],
              {"NO BET": "No bet", "UNAVAILABLE": "No answer", "unrecorded": "Not on record", "not priced": "Not priced yet"}.get(g["said"], g["said"]),
              lr.pct(g["new"]["close"], True), g["new"]["outcome"] or "waiting"] for g in added])
    same = [g for g in games if g["same"]]
    out += ["## The same games, two ways", "", "{} games both could see. {} more were first priced after 5 AM.".format(len(same), len(games) - len(same)), ""]
    out += lr.table(["", "Bets", "Worth at the close", "Won", "Return at the price shown"],
                    [[name, sum(bool(g[k]) for g in same)] + _table([g[k] for g in same if g[k]]) for name, k in (("5 AM only", "old"), ("All three checks", "new"))])
    out += ["## Better decisions, or more of them", "", "What the best-rated side of every game was worth at the closing price, bet or not.", ""]
    rows = []
    for window in ("noon", "evening"):
        for sport in list(plan["sports"]) + [None]:
            mine = [i for i in better if i["window"] == window and sport in (None, i["sport"])]
            if mine:
                rows.append(["{}, {}".format(NAMES.get(sport, "All"), WORDS[window]), len(mine), lr.pct(lr.mean(i["morning"] for i in mine), True),
                             lr.pct(lr.mean(i["later"] for i in mine), True), lr.pct(lr.mean(i["later"] - i["morning"] for i in mine), True),
                             lr.span(lr.spread(mine, lambda i: i["later"] - i["morning"]))])
    out += lr.table(["Check", "Games", "At 5 AM", "At this check", "Change", "Range"], rows) if rows else ["No game has both checks and a closing price yet.", ""]
    out += ["## Checks the owner asked for", "", "In no figure above: a button is pressed when something looks good.", ""]
    out += lr.table(["League", "Checks", "Credits", "Bets they showed first", "Also found on schedule", "Worth at the close", "Won", "Return", "How long the price lasted"],
                    [[NAMES[s], a["checks"], a["credits"], len(a["bets"]), a["also"]] + _table(a["bets"]) + [a["lasted"]] for s, a in sorted(asked.items())]) if asked else ["None.", ""]
    return "\n".join(out + [plan["not_shown"], ""])


def due(filed, today, folder):
    """[(file name, last day)] for each report that is due and not there: every seventh
    day, and the last one once its games are settled."""
    span = days(filed)
    if span is None:
        return []
    ends = [span[0] + datetime.timedelta(days=n - 1) for n in range(7, load_plan()["days"], 7)]
    out = [(str(end) + ".md", str(end)) for end in ends if today > end] + ([("final.md", str(span[1]))] if today >= span[1] + datetime.timedelta(days=SETTLE_DAYS) else [])
    return [(name, until) for name, until in out if not os.path.exists(os.path.join(folder, name))]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--register", action="store_true")
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--due", metavar="DIR")
    parser.add_argument("--forward", help="the forward test's data folder, for its closing prices")
    args = parser.parse_args(argv)
    filed, now = load(), datetime.datetime.now(UTC)
    if args.register:
        append([register(filed, now)])
        print("price study: registered")
        return 0
    import decision_log
    import learning_report
    import price_checks
    today = datetime.date.fromisoformat(slate_clock.eastern_date(now))
    want = due(filed, today, args.due) if args.due else [(None, str(today - datetime.timedelta(days=1)))]
    for name, until in want:
        text = build(decision_log.load(), line_shop.load(), price_checks.load(), price_checks.load(price_checks.FOLLOW_PATH), learning_report.closes(args.forward), filed, until)
        if name:
            os.makedirs(args.due, exist_ok=True)
            with open(os.path.join(args.due, name), "w", encoding="utf-8") as fh:
                fh.write(text)
            print("price study: wrote " + name)
        else:
            print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
