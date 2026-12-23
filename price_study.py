"""The 30-day price availability study: do price checks at noon and 6 PM Eastern make
better decisions than the one at 5 AM, or only more of them (owner, 2026-12-22)?

THE PLAN IS learning/price_checks.json: what is measured, what each word means, and what
each result leads to. It was registered, with the code that measures it, before any
later check was bought: data/price_study.jsonl holds both digests. Change either and
price_checks.py buys nothing more (`broken`), because the answer would no longer be to
the question that was asked. The study counts from the day after it is switched on, and
every extra check stops after the last day.

WHAT IT READS. decision_log's record of what the page said, so a bet here is a bet a
reader could have placed; both price files; the closing prices (closing_prices.py). It
writes nothing but its own reports, and nothing in the pipeline reads them.

WHAT IT KEEPS APART
  * the checks on a schedule, and the ones the owner asked for. Nobody taps at random.
  * verified bets; passes, whose results are what would have happened; and prices nobody
    confirmed, which are market research and in no verdict.
  * one recommendation shown at three checks is one bet.
  * FOUR ANSWERS (`finding`): evidence for, evidence against, not enough evidence, and
    evidence that was not collected. The first version had two. With every later check
    refused for want of credits it said "no meaningful improvement", and with no closing
    price for any bet it said they were not better decisions (owner's reviewer,
    2026-12-22). What was not looked at is not evidence of anything.

  python3 price_study.py --register                  before the first check, and never after
  python3 price_study.py --report --forward DIR      where it stands
  python3 price_study.py --due DIR --forward DIR     each file that is due: weekly, the
                                                     last, and the owner's list on the day
                                                     of the third added bet
"""

import argparse
import ast
import collections
import datetime
import hashlib
import inspect
import json
import math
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
REVIEW = "review.md"     # the list for the owner, written the day the third added bet comes
SETTLE_DAYS = 3         # the last games' results and closing prices are in by then
WAIT_DAYS = 10          # and when they are not, the last report waits for them until here
# WHAT BECAME OF EACH SCHEDULED CHECK. The first group cost the study nothing: there was no
# game, or no price the betting rule could ever have taken. The rest is evidence lost.
NOTHING_THERE = ("no_game", "out_of_range")
WHY = collections.OrderedDict((
    ("kept", "on record whole"), ("partial", "the feed left games out"), ("incomplete", "page or record incomplete"), ("unread", "page never recorded"), ("no_credits", "no credits to spare"),
    ("provider", "the provider failed"), ("not_loaded", "our own list of its games did not load"), ("no_price", "no current DraftKings price to compare"), ("not_run", "did not run"), ("unknown", "its own record does not say enough to judge it"),
    ("no_game", "no game to check"), ("out_of_range", "no price in range")))
FOR, AGAINST, THIN, LOST = "Evidence for", "Evidence against", "Not enough evidence", "Evidence not collected"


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
    import closing_prices
    import prediction_cards
    import price_checks
    code = [offers, first, standing, rated, side_said, research, quality, passed_on, compared, became, window_rows, asked_for, added_bets, missed_bets, unplaced, collected, looked_at, finding, at_most, verdict,
            _in, _money, _lasted, _known, _table, closing_prices.known, closing_prices.closing, closing_prices.key,
            price_checks.checks, price_checks.unpriced, price_checks.holes, price_checks.held, price_checks.window_now, price_checks.eligible, price_checks.wanted_this_morning, price_checks.to_follow, price_checks.worse, price_checks.follow,
            decision_log.reading, decision_log.offered, decision_log.profit, decision_log._graded, decision_log.results, decision_log.tally, decision_log.looks, decision_log.news, decision_log.purchase, decision_log.named,
            prediction_cards.bet, prediction_cards.judged, prediction_cards._worth, line_shop.latest_snapshots, line_shop.fresh_prices, line_shop.readable,
            learning_report.closes, learning_report._worth_at_close, learning_report.spread, learning_report.reach.__wrapped__, learning_report.tail]
    numbers = [NOTHING_THERE, str(price_checks.FOLLOW_GAP), str(price_checks.LEAD), sorted(prediction_cards.PRODUCTION.items()), str(decision_log.PUBLISH_LAG), str(line_shop.QUOTE_TTL), learning_report.RANGE_DAYS]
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


def over(filed, day):
    """Whether the study's last day is behind us."""
    span = days(filed)
    return span is not None and day > span[1]


def closed(filed, day):
    """Why no check may be bought on this day, or None. The schedule and the owner's button
    ask the same question, and end on the same day (his decision, 2026-12-23): leaving the
    switch on cannot carry either past it."""
    if registration(filed) is None:
        return "the study these checks belong to is not registered"
    span = days(filed)
    if span is None:
        return "the study has not begun"
    if day < span[0]:
        return "the study begins on {}".format(span[0])
    if over(filed, day):
        return "the study ended on {}, and every extra check with it".format(span[1])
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
    decided in it, and neither is any later page of that game, whether or not its check can
    be proved. A bet whose check nobody can prove (decision_log.purchase) is no check's:
    `unplaced` lists it, and the game's other pages still count. It used to be put down to
    whichever check its stamp named."""
    import decision_log
    out = []
    for row in game["pages"]:
        for key in decision_log.KEYS:
            if decision_log.shown(row, key) != "BET":
                continue
            check = decision_log.purchase(game["sport"], row["id"], key, row["sides"][key]["shop"], row["published_at"], known)
            if (check["day"] if check else str(slate_clock.eastern_date(decision_log.instant(row["published_at"])))) < str(span[0]):
                return []
            if check and _in(check["day"], span, until):
                out.append((row, key, check))
    return out


def unplaced(tab, known, span, until):
    """The games a page said BET on, inside the study, and no page of them can be put down
    to a check. Bets all the same, in decision_log's record. Here they are evidence for
    nothing, and are listed so that nobody takes them for bets never made."""
    import decision_log
    return ["{} vs {}, {}".format(g["away"], g["home"], g["slate"]) for g in tab if not offers(g, known, (datetime.date.min, datetime.date.max), "9999")
            and any(decision_log.shown(row, key) == "BET" and _in(str(slate_clock.eastern_date(decision_log.instant(row["published_at"]))), span, until) for row in g["pages"] for key in decision_log.KEYS)]


def first(found, windows):
    """The first of them in these windows, or None: one bet a game."""
    return next((o for o in found if o[2]["window"] in windows), None)


def standing(game, check, looks):
    """What the page said of this game after this check: "BET", "NO BET", "UNAVAILABLE",
    or "unrecorded" when no page of that check was read before the game began. The
    recorder kept every game's answer with the check (decision_log.looks). ONLY WHAT RESTS
    ON THIS CHECK IS ITS ANSWER: a game the recorder listed as not whole is unrecorded,
    whatever its card said."""
    look, gid = looks.get(check["id"]) or {"missed": True}, game["key"].split("|", 1)[1]
    said = None if look["missed"] or gid in look["absent"] else look["answers"].get(gid)
    if not said:
        return "unrecorded"
    return next((word for word in ("BET", "NO BET") if word in (s[0] for s in said.values() if s[2] == check["captured_at"])), "UNAVAILABLE")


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


def side_said(game_id, key, check, looks):
    """What the page said of ONE SIDE after this check: its status, or None when it is
    not on record, or rests on another check. Not another side's: a game can have one side
    confirmed."""
    look = looks.get(check["id"]) or {"missed": True}
    said = None if look["missed"] or str(game_id) in look["absent"] else look["answers"].get(str(game_id))
    return said[key][0] if said and key in said and said[key][2] in (None, check["captured_at"]) else None


def research(known, snapshots, shut, span, until, looks=None):
    """[{day, sport, window, morning, later, verified}]: on the day of the game, what the
    best-rated side's price was worth at the close, at the 5 AM check and at each later
    scheduled one. The same games both times. None where no closing price is known.

    THESE ARE RAW PRICES FROM THE PAID FEED. `verified` is True only when the page said
    BET or NO BET of that side at both checks, which is what shows somebody could have had
    the price. The rest is market research and is in no verdict."""
    import learning_report
    worth = collections.defaultdict(dict)
    for s in snapshots:
        check = known.get((s["sport"], s["captured_at"]))
        game = s["game"]
        if not check or check["trigger"] != SCHEDULE or check["day"] != game["game_date"] or not _in(check["day"], span, until):
            continue
        side = rated(s)
        if side:
            worth[s["sport"], str(game["id"]), check["day"]][check["window"]] = (
                learning_report._worth_at_close(shut, s["sport"], game["id"], game["game_date"], game["home"], side[0] == "away", side[1]),
                side_said(game["id"], side[0], check, looks or {}) in ("BET", "NO BET"))
    return [{"day": day, "sport": sport, "id": gid, "window": window, "morning": got[MORNING][0], "later": value, "verified": sure and got[MORNING][1]}
            for (sport, gid, day), got in sorted(worth.items()) if MORNING in got for window, (value, sure) in got.items() if window != MORNING]


def quality(known, snapshots, shut, span, until, looks=None):
    """The verified comparisons of `research`, and no others: the later price against the
    morning's on the same game, both of them prices somebody could have had. NEEDS NO BET,
    so it is the one measure here with enough in it to say something in 30 days."""
    return [i for i in research(known, snapshots, shut, span, until, looks) if i["verified"]]


def passed_on(known, snapshots, looks, shut, span, until):
    """{window: [value at the close or None]} of the best-rated side of each game a
    scheduled check's page PASSED on, verified. HYPOTHETICAL: nobody was told to bet
    these, and none of it is a return."""
    import learning_report
    out = {MORNING: [], "noon": [], "evening": []}
    for s in snapshots:
        check, game, side = known.get((s["sport"], s["captured_at"])), s["game"], rated(s)
        if check and side and check["trigger"] == SCHEDULE and check["day"] == game["game_date"] and _in(check["day"], span, until) and side_said(game["id"], side[0], check, looks) == "NO BET":
            out[check["window"]].append(learning_report._worth_at_close(shut, s["sport"], game["id"], game["game_date"], game["home"], side[0] == "away", side[1]))
    return out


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
    schedule made, each or None. `said` is what the morning's page made of it. Checks the
    owner asked for are in neither.

    `same` marks a MATCHED game: on one day, the 5 AM page gave a verified answer on it, BET
    or NO BET, and so did a page after it. THE TWO CAN BE COMPARED ON THOSE AND NO OTHERS.
    For a bet found later, that later page is the bet's own. (The 5 AM check has been made
    in the afternoon, when the runs before it failed. That one came after noon's bet and
    missed nothing.) It used to mean that both checks had bought a price, so a morning whose page was never
    recorded, or could confirm nothing, was matched, and everything found after it was
    something the morning had missed (the owner's reviewer, 2026-12-23)."""
    out, windows, sure = [], (MORNING, "noon", "evening"), ("BET", "NO BET")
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
        early = [c for c in mine if c["window"] == MORNING and (new is None or c["captured_at"] <= new[2]["captured_at"])]
        clear = [c for c in mine if standing(game, c, looks) in sure]
        after = [new[2]] if new and new[2]["window"] != MORNING else [c for c in clear if c["window"] != MORNING]
        same = any(a["window"] == MORNING and a["day"] == b["day"] and a["captured_at"] < b["captured_at"] for a in clear for b in after if not new or b["day"] == new[2]["day"])
        out.append({"key": game["key"], "sport": game["sport"], "day": new[2]["day"] if new else mine[-1]["day"],
                    "same": same, "said": standing(game, early[-1], looks) if early else "not priced",
                    "old": old and _money(game, old, shut), "new": new and _money(game, new, shut)})
    return out


def _known(bets):
    """([{day, x}] for each bet with a known value at the close, how many could have one).
    A game called off has none to have."""
    could = [b for b in bets if b.get("outcome") != "void"]
    return [{"day": b["day"], "x": b["close"]} for b in could if b["close"] is not None], len(could)


def worth(known, total):
    """An average value at the close, NEVER WITHOUT HOW MANY IT RESTS ON. The first version
    printed +9.8% over three bets of which one had a closing price."""
    import learning_report as lr
    if not total:
        return "—"
    return "{}{} of {} known{}".format(lr.pct(lr.mean(i["x"] for i in known), True) + ", " if known else "", len(known), total, " ({:.0%})".format(len(known) / total) if total else "")


def finding(known, total, plan):
    """Which of the four answers these values give. `known`: [{day, x}], more than zero in
    favor. FOR and AGAINST need the whole 95% range on one side; too few known out of
    `total` is LOST whatever the rest say."""
    import learning_report as lr
    if total and len(known) < plan["close_coverage"] * total:
        return LOST
    got = lr.spread(known, lambda i: i["x"])
    return FOR if got and got[1] > 0 else AGAINST if got and got[2] < 0 else THIN


def at_most(n):
    """The most a true average could be when `n` were seen, 19 times in 20 (Poisson)."""
    low, high = float(n), n + 20.0
    for _ in range(60):
        mid = (low + high) / 2
        term = total = math.exp(-mid)
        for k in range(1, n + 1):
            term *= mid / k
            total += term
        low, high = (mid, high) if total > .05 else (low, mid)
    return high


def _table(bets):
    """How a list of bets came out, for a row of a table."""
    import decision_log
    import learning_report as lr
    t = decision_log.tally(bets)
    settled = [b for b in bets if b["outcome"] in ("won", "lost")]
    waiting = sum(b["outcome"] is None for b in bets)
    return [worth(*_known(bets)),
            ("{} of {} ({}), needs {}".format(t["won"], len(settled), lr.pct(t["won"] / len(settled)), lr.pct(lr.mean(b["need"] for b in settled))) if settled else "—") + (", {} to play".format(waiting) if waiting else ""),
            "{} on {}".format(lr.pct(t["roi"], True), t["staked"]) if t["staked"] else "—"]


def _lasted(bets, followed):
    """How long the prices lasted, in words. A price is good for as long as it was SEEN to
    be. One nobody could read at the end is neither gone nor good, and is counted so."""
    ends = {r["bet"]: r for r in followed if r["ended"]}
    got = [ends[b["bet"]] for b in bets if b["bet"] in ends]
    if not got:
        return "not followed" if bets else "—"
    held, kinds = sorted(r["held"] for r in got if r["held"] is not None), collections.Counter(r["ended"] for r in got)
    never = sum(r["held"] is None and r["ended"] == "unread" for r in got)
    parts = [(kinds["worse"], "got worse"), (kinds["hour_up"] + kinds["started"], "still good at the end"), (kinds["unread"] - never, "lost sight of"), (never, "never read")]
    return "{}{} of {} followed: {}".format("at least {:.0f} min, ".format(held[len(held) // 2]) if held else "", len(got), len(bets), ", ".join("{} {}".format(n, what) for n, what in parts if n))


def became(tab, known, looks, runs, plan, span, until, now=None):
    """{(sport, window, day): one of WHY} for every scheduled check of the study so far.
    `now` leaves out those whose time has not passed. "Nothing there" HAS TO BE SHOWN: the
    check's own row says so, or another check of that day does and no game of that league
    is on any record. A row with no reason, and no row at all, are evidence lost."""
    import price_checks
    last = min(datetime.date.fromisoformat(until), span[1])
    mine, rows, out = {}, collections.defaultdict(list), {}
    for c in known.values():
        if c["trigger"] == SCHEDULE:
            mine[c["sport"], c["window"], c["day"]] = c
    for r in runs:
        if r["type"] == "run" and r.get("trigger") == SCHEDULE and r.get("window"):
            rows[r["sport"], r["window"], r["capture_date"]].append(r)
    played = {(g["sport"], g["slate"]) for g in tab} | {(c["sport"], slate_clock.eastern_date(line_shop._instant(start))) for c in known.values() for start in (c.get("expect") or {}).values()}
    idle = {(sport, day) for (sport, _, day), group in rows.items() if any(r.get("code") == "no_game" for r in group)} - played
    for n in range(max(0, (last - span[0]).days + 1)):
        date = span[0] + datetime.timedelta(days=n)
        day = str(date)
        for sport in plan["sports"]:
            for window in (MORNING, "noon", "evening"):
                at = (sport, window, day)
                if now is not None and at not in mine and at not in rows and price_checks._opens(date, window, {"line_shop": {"extra_checks": {"windows": plan["windows"]}}}) + price_checks.OPEN_FOR > now:
                    continue
                if at in mine:
                    look = looks.get(mine[at]["id"]) or {"missed": True}
                    # AN ANSWER IS HELD AGAINST WHAT IT WAS FOR, THE MORNING'S TOO. Without
                    # that an empty one, on a day with ten games, was a whole check.
                    asked, short = mine[at].get("asked"), mine[at].get("short") or ()
                    if asked is None:
                        out[at] = "unknown"
                    elif not asked:
                        out[at] = mine[at].get("code") if mine[at].get("code") in NOTHING_THERE else "unknown"
                    else:
                        full = asked - len(short) >= plan["coverage"] * asked
                        out[at] = "unread" if look["missed"] else "incomplete" if not look.get("complete", True) else "kept" if full else "partial"
                elif any(r.get("skipped") for r in rows.get(at, ())):
                    code = next(r for r in rows[at] if r.get("skipped")).get("code")
                    out[at] = code if code in WHY else "unknown"
                elif rows.get(at):
                    code = rows[at][-1].get("code")
                    out[at] = code if code in WHY else "provider"
                else:
                    out[at] = "no_game" if (sport, day) in idle else "not_run"
    return out


def window_rows(tab, known, looks, games, runs, followed, shut, plan, span, until, now=None):
    """{(sport, window): figures} for each scheduled window. `answered` is the checks that
    bought prices or had nothing to buy, and `usable` the day's games it has a verified
    answer for, BET or NO BET."""
    out, fate = {}, became(tab, known, looks, runs, plan, span, until, now)
    for sport in plan["sports"]:
        for window in (MORNING, "noon", "evening"):
            why = collections.Counter(code for (s, w, _), code in fate.items() if (s, w) == (sport, window))
            mine = [c for c in known.values() if c["sport"] == sport and c["window"] == window and c["trigger"] == SCHEDULE and _in(c["day"], span, until)]
            lost = [r for r in runs if r["type"] == "run" and r.get("failed") and r.get("window") == window and r["sport"] == sport and _in(r["capture_date"], span, until)]
            guess = [r for r in runs if r["type"] == "run" and r.get("window") == window and r["sport"] == sport and _in(r["capture_date"], span, until) and (r.get("charge") == line_shop.UNKNOWN or r.get("cost_from") == "assumed")]
            seen = [(c, g, standing(g, c, looks)) for c in mine for g in tab if g["sport"] == sport and g["key"].split("|", 1)[1] in c["games"]]
            found = [g for g in games if g["sport"] == sport and g["new"] and g["new"]["window"] == window]
            bets = [g["new"] for g in found]
            out[sport, window] = {"days": sum(why.values()), "answered": len({c["day"] for c in mine} | {day for (s, w, day), code in fate.items() if (s, w) == (sport, window) and code in NOTHING_THERE}), "bought": len(mine),
                                  "credits": sum(c["credits"] for c in mine) + sum(r["credits_used"] or 0 for r in lost), "recorded": why["kept"], "why": why,
                                  "short": sum(len(c.get("short") or ()) for c in mine), "said": collections.Counter(word for _, _, word in seen),
                                  "usable": {(c["day"], g["key"]) for c, g, word in seen if word in ("BET", "NO BET") and g["slate"] == c["day"]},
                                  "unsure": sum(r["credits_used"] or 0 for r in guess),
                                  "bets": bets, "added": [g["new"] for g in found if window != MORNING and not g["old"]], "lasted": _lasted(bets, followed)}
    return out


def asked_for(tab, known, followed, shut, games, span, until, runs=()):
    """The checks the owner asked for, by sport, apart from everything else: what they
    cost, one that failed and was charged included, the bets only they showed first, and how
    many a scheduled check showed too."""
    planned = {g["key"] for g in games if g["new"]}
    out = {}
    for run in runs:
        if run["type"] == "run" and run.get("failed") and run["trigger"] == MANUAL and str(span[0]) <= run["capture_date"] <= until and run["credits_used"]:
            mine = out.setdefault(run["sport"], {"checks": 0, "credits": 0, "bets": [], "also": 0})
            mine["checks"] += 1
            mine["credits"] += run["credits_used"]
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


def added_bets(games):
    """The bets a later scheduled check made and no morning on record did. THE LIST THE OWNER
    IS ASKED TO LOOK AT: bets a reader could have had and was not shown at 5 AM, for
    whatever reason."""
    return [g["new"] for g in games if g["new"] and g["new"]["window"] != MORNING and not g["old"]]


def missed_bets(games):
    """Those of `added_bets` the morning MISSED: that day's 5 AM page had looked at the game
    with every price verified, and said no bet. Of the others nobody knows what it would
    have said."""
    return [g["new"] for g in games if g["same"] and g["new"] in added_bets(games)]


def collected(windows, later):
    """(checks on record whole, checks there was something to look at), of the later ones or
    of the mornings. A day without a game is in neither: it was never going to say
    anything. THE TWO ARE HELD TO THE SAME SHARE APART: ninety mornings that ran would
    have carried a study with four in ten of its later checks lost."""
    mine = [w for (_, name), w in windows.items() if (name != MORNING) is later]
    return sum(w["recorded"] for w in mine), sum(w["days"] - sum((w.get("why") or {}).get(k, 0) for k in NOTHING_THERE) for w in mine)


def looked_at(windows):
    """The games with a verified answer at noon or 6 PM, each once: {(day, game)}."""
    return set().union(*(w.get("usable") or () for (_, name), w in windows.items() if name != MORNING))


def missed_in_words(added, missed):
    """What may be said of the morning, for a number of added bets."""
    if len(missed) == len(added):
        return "On {} the 5 AM page had looked, with every price verified, and said no bet.".format("each" if len(added) > 1 else "it")
    return "On {} of {} the 5 AM page had looked, with every price verified, and said no bet. For the other{} there is no verified 5 AM answer, so nothing shows that 5 AM missed {}.".format(
        len(missed), len(added), " {}".format(len(added) - len(missed)) if len(added) - len(missed) > 1 else "", "them" if len(added) - len(missed) > 1 else "it")


def verdict(windows, games, better, plan, span, until):
    """(state, what it means). The rules of the plan, in its order. BEFORE THE LAST DAY
    THERE IS NO VERDICT, only a request to look once the third bet has come. AND NONE
    AFTER IT ON EVIDENCE THAT IS NOT THERE: what was lost is asked about first."""
    import learning_report as lr
    added, missed = added_bets(games), missed_bets(games)
    (kept, needed), (early, mornings) = collected(windows, True), collected(windows, False)
    looked = looked_at(windows)
    values, total = _known(added)
    bets = "{} bet{} added".format(len(added) or "No", "" if len(added) == 1 else "s") + (", value at the closing price: {}. {}".format(worth(values, total), missed_in_words(added, missed)) if added else ".")
    ran = "Of the checks with something to look at, {} of {} later ones and {} of {} mornings are on record whole.".format(kept, needed, early, mornings)
    last = datetime.date.fromisoformat(until)
    if last < span[1]:
        day = max(0, (last - span[0]).days + 1)
        if len(added) >= plan["review_at"]:
            return "REVIEW REQUESTED", "Day {} of {}. {} The list in reports/price-checks/review.md is for the owner to look at. {} bets cannot show a profit, and this does not justify a subscription. {}".format(day, plan["days"], bets, len(added), ran)
        return "UNDER WAY", "Day {} of {}. {} {} No verdict before the last day.".format(day, plan["days"], bets, ran)
    theirs = " The list in reports/price-checks/review.md is for the owner to look at." if len(added) >= plan["review_at"] else ""
    nothing = theirs + " This is no evidence for the later checks and none against them. They have stopped, and going on would need a new study."
    if kept < plan["coverage"] * needed or early < plan["coverage"] * mornings:
        why = collections.Counter()
        for w in windows.values():
            why.update({k: n for k, n in (w.get("why") or {}).items() if k != "kept" and k not in NOTHING_THERE})
        return "INCONCLUSIVE: THE EVIDENCE WAS NOT COLLECTED", "{}{} {}{}".format(ran, " Lost: {}.".format(", ".join("{} {}".format(n, WHY[k]) for k, n in why.most_common())) if why else "", bets, nothing)
    if len(looked) < plan["min_games"] or len({day for day, _ in looked}) < plan["min_days"]:
        return "INCONCLUSIVE: TOO FEW GAMES", "{} games on {} days had a verified answer at noon or 6 PM, and {} on {} were needed. {}{}".format(
            len(looked), len({day for day, _ in looked}), plan["min_games"], plan["min_days"], bets, nothing)
    if len(added) < plan["review_at"]:
        spent = sum(w["credits"] for (_, name), w in windows.items() if name != MORNING)
        return "NO MEANINGFUL IMPROVEMENT: STOP", "{} {} games looked at, for {} credits. As many as {:.0f} in {} days cannot be ruled out, so this means rare and not never. I recommend against continuing.".format(
            bets, len(looked), spent, math.ceil(at_most(len(added)) * needed / kept), plan["days"])
    word, wide = finding(values, total, plan), lr.span(lr.spread(values, lambda i: i["x"]))
    small = " {} bets cannot show a profit, and this does not justify a subscription.".format(len(added))
    if word == LOST:
        return "INCONCLUSIVE: CLOSING PRICES ARE MISSING", "{} Whether these were good prices is not known.{}{}".format(bets, small, nothing)
    if word == AGAINST:
        return "MORE ACTIVITY, NOT BETTER DECISIONS: STOP", "{} The whole range is below zero ({}). I recommend against continuing.".format(bets, wide)
    if len(missed) < plan["review_at"]:
        return "INCONCLUSIVE: NOTHING TO COMPARE THEM WITH", "{} That is too few to say 5 AM misses bets.{}{}".format(bets, small, nothing)
    if word == FOR:
        return "OWNER'S REVIEW: THE ADDED BETS BEAT THE CLOSE", "{} The whole range is above zero ({}).{}{}".format(bets, wide, small, theirs)
    return "OWNER'S REVIEW: NOT SETTLED", "{} {} {}{}{}".format(bets, "The range includes zero ({}).".format(wide) if wide != "—" else "Too few days for a range.",
                                                             "The later checks had to show something and have not, so I recommend against continuing." if lr.mean(i["x"] for i in values) <= 0 else
                                                             "It points their way and does not show it. Going on would need a new study.", small, theirs)


# -------------------------------------------------------------------- the report

def figures(decisions, morning, runs, followed, shut, filed, until, now=None):
    """Everything the report says, before it is said."""
    import decision_log
    import price_checks
    plan, span = load_plan(), days(filed)
    known = {(c["sport"], c["captured_at"]): c for c in price_checks.checks(morning, runs)}
    # A 5 AM call that failed is on file as well, with what it cost.
    fates = runs + [dict(r, trigger=SCHEDULE, window=MORNING, code="provider") for r in morning if r["type"] == "run" and r.get("failed")]
    tab, snaps, by = decision_log.games(decisions), [r for r in morning + runs if r["type"] == "snapshot"], {c["id"]: c for c in known.values()}
    # NOT THE RECORDER'S WORD FOR IT: each look is held against the receipts again here.
    looks = {r["check"]: price_checks.held(r, by.get(r["check"]), snaps) for r in decisions if r["type"] == "look"}
    games = compared(tab, known, looks, shut, span, until)
    windows = window_rows(tab, known, looks, games, fates, followed, shut, plan, span, until, now)
    raw = research(known, snaps, shut, span, until, looks)
    better = [i for i in raw if i["verified"]]
    state, words = verdict(windows, games, better, plan, span, until)
    why = broken(filed)
    if why:
        state, words = "SUSPENDED", why[0].upper() + why[1:] + ". Nothing below may be read as a result."
    return {"plan": plan, "span": span, "known": known, "looks": looks, "tab": tab, "games": games, "windows": windows, "raw": raw, "better": better,
            "passes": passed_on(known, snaps, looks, shut, span, until), "unplaced": unplaced(tab, known, span, until), "asked": asked_for(tab, known, followed, shut, games, span, until, runs),
            "state": state, "words": words}


def answers(f):
    """The four questions, each with one of the four findings and what it rests on."""
    import learning_report as lr
    plan, added, missed = f["plan"], added_bets(f["games"]), missed_bets(f["games"])
    (kept, needed), (early, mornings), looked = collected(f["windows"], True), collected(f["windows"], False), looked_at(f["windows"])
    short = kept < plan["coverage"] * needed or early < plan["coverage"] * mornings
    values, total = _known(added)
    both = [i for i in f["better"] if None not in (i["morning"], i["later"])]
    gain = [{"day": i["day"], "x": i["later"] - i["morning"]} for i in both]
    few = len(looked) < plan["min_games"] or len({day for day, _ in looked}) < plan["min_days"]
    return [["Did the checks run, and are they on record?", LOST if short else "Collected so far", "{} of {} later checks, {} of {} mornings".format(kept, needed, early, mornings)],
            ["Do later checks find bets that 5 AM missed?", LOST if short else THIN if few else FOR if len(missed) >= plan["review_at"] else AGAINST if len(added) < plan["review_at"] else THIN,
             "{} added in {} games looked at".format(len(added), len(looked)) + (", {} of them on a game with a verified 5 AM answer".format(len(missed)) if added else "") + (". {} are too few to settle it".format(len(looked)) if few else "")],
            ["Were the bets they added good prices?", finding(values, total, plan) if added else THIN, "Worth at the close: {}. Range {}".format(worth(values, total), lr.span(lr.spread(values, lambda i: i["x"]))) if added else "None added"],
            ["Was the same game's price better later?", finding(gain, len(f["better"]), plan) if f["better"] else THIN,
             "Change by the closing price: {}. Range {}".format(worth(gain, len(f["better"])), lr.span(lr.spread(gain, lambda i: i["x"]))) if f["better"] else "No game verified at both"]]


def build(decisions, morning, runs, followed, shut, filed, until, now=None):
    """The report, as text. `until` is the last day it counts, and `now` is given when that
    day is not over yet."""
    import learning_report as lr
    plan, span = load_plan(), days(filed)
    if span is None or until < str(span[0]):
        return "# Price checks\n\nThe study has not begun. Its plan is `learning/price_checks.json`.\n"
    f = figures(decisions, morning, runs, followed, shut, filed, until, now)
    games, windows, added, missed = f["games"], f["windows"], added_bets(f["games"]), missed_bets(f["games"])
    out = ["# Price checks, to " + until, "", "**{}.** {}".format(f["state"], f["words"]), "",
           "Study days: {} to {}. The rules were fixed before the first check (`learning/price_checks.json`).".format(*span), "",
           "## What the evidence says", ""]
    out += lr.table(["Question", "Finding", "It rests on"], answers(f))
    out += ["“{}” is not an answer either way. “{}” means it should have been there and is not.".format(THIN, LOST), "", "## Each check", ""]
    rows = []
    for (sport, window), w in windows.items():
        n = len(w["added"])
        lost = {k: c for k, c in w["why"].items() if k != "kept" and k not in NOTHING_THERE}
        rows.append([NAMES[sport] + ", " + WORDS[window], w["days"], sum(w["why"][k] for k in NOTHING_THERE), w["recorded"], ", ".join("{} {}".format(c, WHY[k]) for k, c in lost.items()) or "none",
                     "{}{}".format(w["credits"], " ({} not certain)".format(w["unsure"]) if w["unsure"] else ""), "—" if window == MORNING or not w["credits"] else "{:.3g}".format(w["credits"] / n) if n else "none added for {}".format(w["credits"])])
    out += lr.table(["Check", "Days", "Nothing to look at", "On record whole", "Lost", "Credits", "Credits an added bet"], rows)
    out += ["**What the page said of each game**", ""]
    out += lr.table(["Check", "Bet", "Passed, verified", "Unavailable", "Not on record", "Not priced by the feed", "New bets"],
                    [[NAMES[s] + ", " + WORDS[w], got["said"]["BET"], got["said"]["NO BET"], got["said"]["UNAVAILABLE"], got["said"]["unrecorded"], "—" if w == MORNING else got["short"], len(got["bets"])]
                     for (s, w), got in windows.items() if got["bought"]])
    out += ["Every game at every check. “New bets” counts a game once, at the check that called it first.", "", "# Verified bets", "",
            "The page said BET, at a price it could prove somebody could still have had.", ""]
    rows = [[NAMES[s] + ", " + WORDS[w], len(got["bets"])] + _table(got["bets"]) + [got["lasted"]] for (s, w), got in windows.items() if got["bets"]]
    out += lr.table(["Check", "Bets", "Worth at the close", "Won", "Return at the price shown", "How long the price lasted"], rows) if rows else ["None yet.", ""]
    if f["unplaced"]:
        out += ["**Bets nobody can put down to a check:** {}. The page said BET, and nothing proves which paid check its price came from. They stay in the decision record, and are in no figure here.".format("; ".join(f["unplaced"])), ""]

    def listed(bets):
        return lr.table(
            ["Day", "Game", "Bet", "Found at", "The 5 AM page said", "Worth at the close", "Result"],
            [[g["new"]["day"], g["new"]["versus"], "{} {:+d}".format(g["new"]["side"], g["new"]["american"]), WORDS[g["new"]["window"]],
              {"NO BET": "No bet", "UNAVAILABLE": "No answer", "unrecorded": "Not on record", "not priced": "Not priced yet"}.get(g["said"], g["said"]),
              "not known" if g["new"]["close"] is None else lr.pct(g["new"]["close"], True), {"void": "called off", None: "waiting"}.get(g["new"]["outcome"], g["new"]["outcome"])]
             for g in games if g["new"] in bets])
    if missed:
        out += ["## What the 5 AM check missed", "", "It had looked at these games, with every price verified, and said no bet.", ""] + listed(missed)
    if len(added) > len(missed):
        out += ["## Added later, with no verified 5 AM answer to compare", "", "Real bets a reader could have had. NOT shown to be ones 5 AM missed: its page was never recorded, could not verify a price, or had none.", ""]
        out += listed([b for b in added if b not in missed])
    same = [g for g in games if g["same"]]
    out += ["## The same games, two ways", "", "{} games with a verified answer at 5 AM and at a later check of the same day. The other {} are not matched, and are left out.".format(len(same), len(games) - len(same)), ""]
    out += lr.table(["", "Bets", "Worth at the close", "Won", "Return at the price shown"],
                    [[name, sum(bool(g[k]) for g in same)] + _table([g[k] for g in same if g[k]]) for name, k in (("5 AM only", "old"), ("All three checks", "new"))])
    out += ["# Not bets", "", "## Passes (hypothetical)", "", "The best-rated side of each game the page passed on, with every price verified. Nobody was told to bet these, and none is in a return above.", ""]
    rows = []
    for window, got in f["passes"].items():
        shut_ = [x for x in got if x is not None]
        if got:
            rows.append([WORDS[window], len(got), worth([{"x": x} for x in shut_], len(got)), "{} of {}".format(sum(x <= 0 for x in shut_), len(shut_)) if shut_ else "—"])
    out += lr.table(["Check", "Verified passes", "Would have been worth at the close", "Right to pass, where known"], rows) if rows else ["None yet.", ""]

    def by_check(items, sports):
        rows = []
        for window in ("noon", "evening"):
            for sport in sports:
                mine = [i for i in items if i["window"] == window and sport in (None, i["sport"])]
                both = [i for i in mine if None not in (i["morning"], i["later"])]
                gain = [{"day": i["day"], "x": i["later"] - i["morning"]} for i in both]
                if mine:
                    rows.append(["{}, {}".format(NAMES.get(sport, "All"), WORDS[window]), lr.pct(lr.mean(i["morning"] for i in both), True), lr.pct(lr.mean(i["later"] for i in both), True),
                                 worth(gain, len(mine)), lr.span(lr.spread(gain, lambda i: i["x"])), finding(gain, len(mine), plan)])
        return rows
    head = ["Check", "At 5 AM", "At this check", "Change", "Range", "Finding"]
    every = list(plan["sports"]) + [None]
    out += ["## Better prices, or only later ones", "", "What the best-rated side was worth at the closing price, bet or not, on the games verified at both checks.", ""]
    out += lr.table(head, by_check(f["better"], every)) if f["better"] else ["No game has been verified at both yet.", ""]
    loose = [i for i in f["raw"] if not i["verified"]]
    out += ["## Market research: prices nobody confirmed", "", "The paid feed’s own prices on the other games. The page did not call them confirmed, so nobody is shown to have been able to have them. In no finding and no verdict.", ""]
    out += lr.table(head[:-1], [row[:-1] for row in by_check(loose, [None])]) if loose else ["None.", ""]
    asked = f["asked"]
    out += ["# Checks the owner asked for", "", "In no figure above: a button is pressed when something looks good.", ""]
    out += lr.table(["League", "Checks", "Credits", "Bets they showed first", "Also found on schedule", "Worth at the close", "Won", "Return", "How long the price lasted"],
                    [[NAMES[s], a["checks"], a["credits"], len(a["bets"]), a["also"]] + _table(a["bets"]) + [a["lasted"]] for s, a in sorted(asked.items())]) if asked else ["None.", ""]
    return "\n".join(out + [plan["not_shown"], ""])


def due(filed, today, folder, added=0, ready=True):
    """[(file name, last day)] for each report that is due and not there: every seventh
    day; the last one, once its games are settled and `ready` says their closing prices
    are in, or WAIT_DAYS after the end whatever is missing; and THE OWNER'S LIST THE DAY
    THE THIRD ADDED BET COMES, not at the end of its week. `added` is how many there are
    now. The recorder runs this after every check, so that is minutes later."""
    span = days(filed)
    if span is None:
        return []
    ends = [span[0] + datetime.timedelta(days=n - 1) for n in range(7, load_plan()["days"], 7)]
    out = [(str(end) + ".md", str(end)) for end in ends if today > end]
    if added >= load_plan()["review_at"]:
        out.append((REVIEW, str(min(today, span[1]))))
    if today >= span[1] + datetime.timedelta(days=SETTLE_DAYS if ready else WAIT_DAYS):
        out.append(("final.md", str(span[1])))
    return [(name, until) for name, until in out if not os.path.exists(os.path.join(folder, name))]


def waiting_for(f):
    """Whether the last report still has something to wait for: a bet with no result or no
    closing price, or too few closing prices among the games it compares."""
    bets = [b for g in f["games"] for b in (g["old"], g["new"]) if b]
    known = sum(None not in (i["morning"], i["later"]) for i in f["better"])
    return any(b["outcome"] is None or b["close"] is None and b["outcome"] != "void" for b in bets) or known < f["plan"]["close_coverage"] * len(f["better"])


def closed_with(f, now):
    """The row the study ends with, beside its registration: what was found, whatever it
    was. Unsuccessful ones are kept as carefully as the other kind."""
    values, total = _known(added_bets(f["games"]))
    return {"type": "verdict", "schema": 1, "id": f["plan"]["id"], "written_at": now.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "to": str(f["span"][1]), "state": f["state"], "words": f["words"],
            "findings": {q: a for q, a, _ in answers(f)}, "added": len(added_bets(f["games"])), "missed": len(missed_bets(f["games"])), "closing_prices_known": len(values), "closing_prices_wanted": total,
            "credits": sum(w["credits"] for w in f["windows"].values())}


def summary(forward, now, filed=None):
    """(state, words) for the learning report, or None before the study has begun."""
    import closing_prices
    import decision_log
    import price_checks
    filed = load() if filed is None else filed
    over = next((r for r in filed if r["type"] == "verdict"), None)
    if over:
        return over["state"], over["words"]
    until = datetime.date.fromisoformat(slate_clock.eastern_date(now)) - datetime.timedelta(days=1)
    if days(filed) is None or until < days(filed)[0]:
        return None
    f = figures(decision_log.load(), line_shop.load(), price_checks.load(), price_checks.load(price_checks.FOLLOW_PATH), closing_prices.known(forward), filed, str(until))
    return f["state"], f["words"]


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
    import closing_prices
    import decision_log
    import price_checks
    today = datetime.date.fromisoformat(slate_clock.eastern_date(now))
    if args.due and (days(filed) is None or any(r["type"] == "verdict" for r in filed)):
        return 0
    record = decision_log.load(), line_shop.load(), price_checks.load(), price_checks.load(price_checks.FOLLOW_PATH)

    def look(shut, until, moment=None):
        return figures(*record, shut, filed, until, moment)
    shut = closing_prices.known(args.forward)
    if not args.due:
        print(build(*record, shut, filed, str(today - datetime.timedelta(days=1))))
        return 0
    if today < days(filed)[0]:
        return 0
    at = str(min(today, days(filed)[1]))
    f = look(shut, at, now)
    # Anything that could be due is asked about with every closing price that can be had.
    if due(filed, today, args.due, len(added_bets(f["games"]))):
        shut = closing_prices.fill([g for g in f["tab"] if g["slate"] >= str(days(filed)[0]) and (g["sport"], g["key"].split("|", 1)[1]) in {(c["sport"], gid) for c in f["known"].values() for gid in c["games"]}],
                                   args.forward, now)
        f = look(shut, at, now)
    for name, until in due(filed, today, args.due, len(added_bets(f["games"])), not waiting_for(f)):
        text = build(*record, shut, filed, until, now if name == REVIEW else None)
        os.makedirs(args.due, exist_ok=True)
        with open(os.path.join(args.due, name), "w", encoding="utf-8") as fh:
            fh.write(text)
        print("price study: wrote " + name)
        if name == REVIEW:
            print("::warning title=Price checks: your review::{} bets that 5 AM did not show are listed in reports/price-checks/{}. {} They cannot show a profit.".format(
                len(added_bets(f["games"])), REVIEW, missed_in_words(added_bets(f["games"]), missed_bets(f["games"]))))
            price_checks._output("review", "true")
        if name == "final.md":
            append([closed_with(look(shut, until), now)])
    return 0


if __name__ == "__main__":
    sys.exit(main())
