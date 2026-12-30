"""What the Picks tab told people, written down before the game and graded after.

WHY IT EXISTS (owner, 2026-12-22). signal_report grades Signal Score picks,
boost_log the reference tickets, line_shop the price edges and roi_lab the paper
models. None of them records what a Picks card SAID: the winner it named, whose
chance it showed, and BET, NO BET or UNAVAILABLE with the reason. Without that,
nobody can ask later whether passing on a game was right.

IT READS THE PUBLISHED PAGE, not a rebuild. The deploy joins the day's prices to
a fresh or cached build, so a second build a minute later can say something else.
What is logged is the data.json readers were served, and `published_at` is the
moment GitHub Pages says it went up.

EVERY VERSION IS KEPT, ONE COUNTS. A game gets a row when what its card says
changes, so the whole history is here. Repeated looks must not inflate a record,
so each game is graded once for each day it is set for:
  THE PRIMARY DECISION is the first page built at or after 5 AM Eastern on the
    day of the game. That is the page carrying the day's one paid price capture
    (daily-stats-and-grade.yml, 10:00 UTC). It is marked when it is written.
  A BET is the exception, and counts from the first page that said it, on any
    day, at that page's price. A recommendation somebody could have taken is
    never left out because it came at another hour.

ONLY WHAT A READER COULD ACT ON IS A BET (`offered`). The record has to prove
it: when the page went up, and a price that still had a minute to run. No proof,
no bet.

A GAME MOVED TO ANOTHER DAY IS A NEW GAME HERE. What was said for the old day is
given back, whichever of the postponement and the new date was read first, and
the new day gets its own decision and its own result.

NEVER REWRITTEN. data/decisions/YYYY-MM.jsonl is append-only. A result is a row,
and a feed that changes a final score adds a `correction` row beside it. Grades
are worked out when read and never stored, so a rule can be re-applied.

NOT A BETTING HISTORY. Nobody's real wagers are here, and this repository is
public, so none should be. The reader's own boost terms stay in the browser; the
boost rows below use boost_log's reference promos and say so.

  python3 decision_log.py --capture --settle     the scheduled run
  python3 decision_log.py --report               the record so far
"""

import argparse
import collections
import datetime
import email.utils
import glob
import json
import os
import sys
import zoneinfo

import boost_log
import line_shop
import parlay_boost
import prediction_cards
import slate_clock

ROOT = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.join(ROOT, "data", "decisions")
PAGE = "https://ryanbuckley21.github.io/sports-pulse/data.json"
# 2: `versions.labels`, and boosts say what they could not check. 3: `shop.check`, the
# paid check a price came from. A row without it was written before there could be any
# check but the morning's.
SCHEMA = 3
UTC = datetime.timezone.utc
EASTERN = zoneinfo.ZoneInfo("America/New_York")
# The first daily entry is 10:00 UTC, 5 AM Eastern in winter and 6 in summer. A
# page built before it still carries yesterday's paid prices.
PRIMARY_FROM = 5
# A price has to outlast the publish. GitHub stamps Last-Modified about 2 seconds
# into the publish step, before readers have the page. Over 120 deploys to
# 2026-12-22 the step took 7 seconds at the median, 13 at most but for one of 41.
PUBLISH_LAG = datetime.timedelta(minutes=1)
# A result is read again every day for a week: leagues correct scores within a day
# or two, and a game called off can still be finished. EVERY day, not one: the
# first cut looked on day 3 only, and a day of failed runs lost the correction.
RECHECK_DAYS = 7
# With no result by now a game is listed as a problem. It is still retried.
WAIT_DAYS = 2
KEYS = ("home", "away")


def instant(stamp):
    if not stamp:
        return None
    when = datetime.datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    return when if when.tzinfo else None


def _iso(when):
    return when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _day(when):
    return str(slate_clock.eastern_date(when))


# ------------------------------------------------------------------ the files

def load(folder=FOLDER):
    rows = []
    for path in sorted(glob.glob(os.path.join(folder, "*.jsonl"))):
        with open(path, encoding="utf-8") as fh:
            rows += [json.loads(line) for line in fh if line.strip()]
    return rows


def append(rows, now, folder=FOLDER):
    if not rows:
        return
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, now.astimezone(UTC).strftime("%Y-%m") + ".jsonl"), "a", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n")


def fetch(session, now, url=PAGE):
    """(payload, when it was published). The query string is there because the
    page sits behind a cache that ignores a reload."""
    got = session.get(url, params={"t": int(now.timestamp())}, timeout=30)
    got.raise_for_status()
    stamp = got.headers.get("Last-Modified")
    return got.json(), _iso(email.utils.parsedate_to_datetime(stamp)) if stamp else None


# ---------------------------------------------------------------- the decision

def purchase(sport, gid, key, shop, published_at, checks):
    """The paid check one side's price came from, or None when nothing PROVES which.
    `checks`: {(sport, captured_at): check}, from the receipts (price_checks.checks).

    A NAME IS NOT PROOF, AND NOR IS THE PAGE'S WORD FOR IT (2026-12-23, found by the owner's
    reviewer in two rounds). A noon card on a page still carrying the 5 AM stamp was filed
    as a 5 AM bet. When that was closed by its expiry, the league and the minute still did
    for a receipt: a game nobody had a price for, one bought at -150 and shown at -112, and
    a page up a minute BEFORE the purchase were all noon's bets. So all of it has to agree:
      the game   that purchase priced it
      the price  DraftKings' on this side, and Pinnacle's chance, are the ones it paid for
      the time   the page went up after it, and the price runs out within 15 minutes of it
    One missing and the answer stays on record and belongs to no check. A price DraftKings
    has moved since is not this: the page then shows none as confirmed (line_shop.attach)."""
    shop = shop or {}
    check, until, up = checks.get((sport, shop.get("captured_at"))), instant(shop.get("expires_at")), instant(published_at)
    paid = ((check or {}).get("games") or {}).get(str(gid))
    if not paid or not until or until > instant(check["captured_at"]) + line_shop.QUOTE_TTL or up and up < instant(check["captured_at"]):
        return None
    book, sharp = paid["prices"].get("draftkings"), paid["prices"].get(paid["reference"])
    fair = parlay_boost.no_vig(sharp["home"], sharp["away"]) if sharp else None
    same = book and book[key] == shop.get("draftkings") and fair and shop.get("fair") is not None and abs(fair[KEYS.index(key)] - shop["fair"]) < 1e-9
    return check if same else None


def _side(side, shop, check):
    bet = side["bet"]
    out = {k: side.get(k) for k in ("abbr", "american", "decimal", "break_even", "market", "model", "score", "value", "against")}
    # What the rule read beyond the card: Pinnacle's chance and the confirmed
    # price. It cannot be rebuilt later, and without it no other rule could be
    # compared on the same games.
    out["shop"] = dict({k: shop.get(k) for k in ("draftkings", "fair", "captured_at", "expires_at")},
                       check=check and {k: check[k] for k in ("id", "window", "trigger")}) if shop else None
    return dict(out, **{k: v for k, v in bet.items() if v is not None})


def decision(card, game, versions, now, published_at, shops=None, checks=None):
    """One card as a row: everything it said, and what it was built on."""
    start = instant(card["start_utc"])
    paid = {k: (shops or {}).get((card["sport"], str(card["id"]), card["sides"][k]["abbr"])) for k in KEYS}
    return {
        "type": "decision", "schema": SCHEMA, "key": "{}|{}".format(card["sport"], card["id"]),
        "sport": card["sport"], "id": str(card["id"]), "home": card["home"]["abbr"], "away": card["away"]["abbr"],
        "start": _iso(start), "slate": _day(start), "phase": game.get("season_phase"),
        "seen_at": _iso(now), "built_at": card["built_at"], "published_at": published_at,
        "minutes_to_start": int((start - now).total_seconds() // 60), "primary": False,
        "versions": versions, "views": card["views"], "unclear": card["unclear"],
        "sides": {k: _side(card["sides"][k], paid[k], purchase(card["sport"], card["id"], k, paid[k], published_at, checks or {})) for k in KEYS},
        "market": card["market"], "line_off": card["line_off"], "price": card["price"], "votes": card["votes"],
        "unverified": card["unverified"], "warnings": card["warnings"], "starters": card["probables"],
        "inputs": (game.get("win_prob") or {}).get("features"), "factors": card["factors"],
        # Straight bets carry no promo. The boost rows carry theirs.
        "promo": None,
    }


def _answer(side):
    """The answer without its clock: one whose prices have since run out is still
    the answer it was."""
    was = side.get("then") if side["code"] == "comparison_expired" else None
    return [(was or side)["status"], (was or side)["code"]]


def said(row):
    """What the card SAID, without the clocks. Two rows alike here are one
    decision looked at twice. The versions are part of it: the same words under a
    new rule are a new decision. PRICES RUNNING OUT IS NOT ONE: every answer does,
    minutes after the day's one check, and logging it would double the file."""
    drop = ("status", "code", "why", "then", "lapsed", "after_allowance", "expires_at", "shop")
    sides = {k: dict({f: v for f, v in s.items() if f not in drop}, answer=_answer(s)) for k, s in row["sides"].items()}
    market = {k: v for k, v in (row["market"] or {}).items() if k not in ("seen_at", "current", "compared_at")}
    return json.dumps([row["start"], row["versions"], row["views"], row["unclear"], sides, market, row["unverified"], row["warnings"],
                       row["starters"], row["votes"]], sort_keys=True)


def news(before, row):
    """Whether this page is a new decision. New words are. So is an answer that is
    verified now and was not on the last page: a bet that had run out on one page
    and is live on the next has only now been offered. So is a BET that a NEW PAID
    CHECK stands behind (2026-12-22): the same words, and another quarter of an hour in
    which somebody could take it. It is another row and never another bet (`games`).
    And so is the same verified answer once the check behind it can be NAMED, when it could
    not be on the last page: until then it is evidence for no check at all."""
    def stood_on(r, k):
        return (r["sides"][k].get("shop") or {}).get("captured_at")
    return said(before) != said(row) or any(
        shown(row, k) in ("BET", "NO BET") and (shown(before, k) != shown(row, k) or named(row, k) and not named(before, k))
        or shown(row, k) == "BET" and stood_on(before, k) != stood_on(row, k) for k in KEYS)


def offered(published_at, expires_at):
    """True only when the row PROVES a reader could have acted: it knows when the
    page went up and when the price ran out, with PUBLISH_LAG between them. The
    first cut let a page with no publish time through, which is a guess."""
    up, out = instant(published_at), instant(expires_at)
    return bool(up and out and out - up >= PUBLISH_LAG)


def _unproven(published_at, expires_at):
    return "expired_before_published" if published_at and expires_at else "not_proven_shown"


def reading(row, key):
    """(status, code) of one side BY THE DEFINITIONS (prediction_cards), whatever
    word was printed. BET and NO BET both need every input verified, and prices
    that outlasted the publish: an answer that had run out was never on the page.

    THE FIRST DAY'S ROWS SAID NO BET WITHOUT THAT (labels 1). They are never
    edited. They are read as what they were, and `misread` lists them."""
    side = row["sides"][key]
    if side["status"] == "UNAVAILABLE":
        return "UNAVAILABLE", side["code"]
    if (row["market"] or {}).get("source") != "books" or not side.get("shop"):
        return "UNAVAILABLE", side["code"] if side["code"] == "no_second_book" else "comparison_expired"
    if side["shop"].get("draftkings") != side["american"]:
        return "UNAVAILABLE", "price_not_confirmed"
    if side["shop"].get("fair") is None:
        return "UNAVAILABLE", "no_pinnacle"
    if not offered(row["published_at"], side["shop"].get("expires_at")):
        return "UNAVAILABLE", _unproven(row["published_at"], side["shop"].get("expires_at"))
    return side["status"], side["code"]


def shown(row, key):
    return reading(row, key)[0]


def named(row, key):
    """Whether the paid check behind one side's price is known. A row from before that was
    kept had only the morning's to come from."""
    shop = row["sides"][key].get("shop") or {}
    return bool(shop) and bool(shop.get("check", True))


def misread(rows):
    """[(row, side or None for a boost, the word printed, status, code)]: every
    answer recorded under a word its own row does not support."""
    out = []
    for row in rows:
        if (row.get("versions") or {}).get("labels", 1) >= 2:
            continue        # built under the definitions. One that ran out unseen is not misnamed
        if row["type"] == "decision":
            out += [(row, k, row["sides"][k]["status"]) + reading(row, k) for k in KEYS
                    if row["sides"][k]["status"] == "NO BET" and shown(row, k) != "NO BET"]
        elif row["type"] == "boost" and row["status"] == "NO BET":
            out.append((row, None, "NO BET", "UNAVAILABLE", "legs_unverified"))
    return out


def _is_primary_page(built, slate):
    local = built.astimezone(EASTERN)
    return _day(built) == slate and local.hour >= PRIMARY_FROM


def looks(data, rows, existing, now, published_at, paid=()):
    """One row for each paid price check, the first time a page that carries it is read:
    what the page then said of every game. A card that said nothing new leaves no row of
    its own, so without this nobody could tell "checked at noon, still no bet" from
    "nobody looked at noon". `rows` are this page's cards as decision rows.

      answers   {game id: {side: [status, code, the check its price rests on, the price]}}
      absent    {game id: why} for each game the check priced that is not on record whole
                (price_checks.holes): not on the page, or one side of it; begun before
                anybody read it; its card on another check's prices, or on nobody can say
                whose; or its page read when its prices had run out
      complete  nothing is absent, the page went up after the purchase, and that is on file
      short     the games it was bought for and the feed did not price, or None when nothing
                says what it was bought for. THE RECORD OF AN EMPTY ANSWER IS WHOLE AND THE
                ANSWER IS NOT: on a day full of games this is all of them

    WHAT WAS PAID FOR IS SET BESIDE THE PAGE'S CARDS, by the receipts and by the page's own
    list (`expect`). The first version wrote down the cards it found and called that the
    check: with a whole league missing it still said "on record". The second believed the
    page's list, and a game gone from the list and the cards alike was missed by nobody but
    the paying job (the owner's reviewer, 2026-12-22 and 12-23).
    An incomplete one is asked for again by every later run, and gets another row when
    less is missing. The last row is the best there is.

    A CHECK WHOSE PAGE WAS NEVER READ IS `missed`: a later one for the same sport has
    replaced its prices, and what it said is gone. It is written down as that, listed by
    `audit`, and never filled in."""
    import price_checks
    checks, bought = (data["insights"].get("price_checks") or {}).get("checks") or [], [r for r in paid if r.get("type") == "snapshot"]
    before, newest, receipts = {r["check"]: r for r in existing if r["type"] == "look"}, {}, {c["id"]: c for c in price_checks.checks(list(paid), [])}
    for c in checks:
        newest[c["sport"]] = max(newest.get(c["sport"], ""), c["captured_at"])
    out = []
    for c in checks:
        had = before.get(c["id"])
        if had and (had["missed"] or had.get("complete", True)):
            continue
        replaced = c["captured_at"] != newest[c["sport"]]
        if replaced and (had or not before):
            continue            # nothing better can come; or from before this was kept: not a page anybody failed to read
        receipt = receipts.get(c["id"])
        c = dict(c, expect={**(c.get("expect") or {}), **(receipt or {}).get("expect", {})})
        got = {} if replaced else {r["id"]: r for r in rows if r["sport"] == c["sport"]}
        absent = {} if replaced else {gid: "began before its page was read" if instant(start) <= now else "no card, or one side of it missing"
                                      for gid, start in sorted(c["expect"].items()) if gid not in got}
        answers = {gid: {k: list(reading(r, k)) + [(r["sides"][k].get("shop") or {}).get("captured_at"), r["sides"][k]["american"]] for k in KEYS} for gid, r in got.items()}
        # THE SAME QUESTION THE JOB AND THE STUDY ASK (price_checks.held), with the same
        # receipts. It used to be asked by the job alone: it said INCOMPLETE of a page this
        # called whole, the study believed this, and a clean page read three minutes later
        # was not even written down (the owner's reviewer, 2026-12-23).
        look = price_checks.held({"type": "look", "schema": SCHEMA, "check": c["id"], "sport": c["sport"], "window": c["window"], "trigger": c["trigger"],
                                  "captured_at": c["captured_at"], "seen_at": _iso(now), "built_at": data["insights"]["picks"].get("built_at"), "published_at": published_at,
                                  "missed": replaced, "expected": sorted(c["expect"]), "absent": absent, "short": None if receipt is None or receipt["asked"] is None else sorted(receipt["short"]),
                                  "answers": answers}, c if receipt else None, bought)
        for gid, r in got.items():
            if gid in c["expect"] and gid not in look["absent"] and any(answers[gid][k][2] == c["captured_at"] and not named(r, k) for k in KEYS):
                look["absent"][gid], look["complete"] = "nothing proves which check its price came from", False
        if had and not look["complete"] and len(look["absent"]) >= len(had["absent"]):
            continue
        out.append(look)
    return out


def _on_look(row):
    """One look, in words for the log."""
    if row["missed"]:
        return "WAS NEVER ON A PAGE THAT WAS READ"
    if row["complete"]:
        return "on record, {} game{}".format(len(row["expected"]), "" if len(row["expected"]) == 1 else "s") + (", and {} it was bought for that the feed did not price".format(len(row["short"])) if row.get("short") else "")
    return "INCOMPLETE: " + ("; ".join("{}, {}".format(gid, why) for gid, why in row["absent"].items()) or "nothing shows when its page went up, or what was bought")


def capture(data, existing, now, published_at=None, faults=None, paid=()):
    """(new rows, notes). Only games still to start, and only what changed. `faults`, a
    list, is given everything that should have been written down and could not be: one bad
    card costs that game and no other, and is never passed over in silence.

    `paid` is every row of both price files: the receipts. They name the check behind each
    answer, and say what should have been on its page. Nothing else is read from them. With
    none given, nothing can be shown to be whole."""
    import price_checks
    block, faults = (data.get("insights") or {}).get("picks"), [] if faults is None else faults
    if not block or "cards" not in block:
        raise ValueError("the page carries no picks block")
    games = {(g["sport"], str(g["id"])): g for g in data["insights"].get("games") or []}
    shops = {(l.get("sport"), str(l.get("id")), l.get("side")): l["shop"]
             for l in (data["insights"].get("bets") or {}).get("legs") or [] if l.get("shop")}
    checks = {(c["sport"], c["captured_at"]): c for c in price_checks.checks(list(paid), [])}
    last, primaries = {}, set()
    for row in existing:
        if row["type"] == "decision":
            last[row["key"]] = row
            if row["primary"]:
                primaries.add((row["key"], row["slate"]))
    new, page, broken, old_copy = [], [], set(), False
    for card in block["cards"]:
        name = "{}|{}".format(card.get("sport"), card.get("id"))
        start, built = instant(card.get("start_utc")), instant(card.get("built_at"))
        if start is None or built is None:
            faults.append(name + ": no start time")
            continue
        if start <= now:
            continue
        try:
            row = decision(card, games.get((card["sport"], str(card["id"])), {}), block["versions"], now, published_at, shops, checks)
        except (KeyError, TypeError) as exc:
            broken.add((card["sport"], str(card["id"])))
            faults.append("{}: its card is not whole ({}: {})".format(name, type(exc).__name__, exc))
            continue
        before = last.get(row["key"])
        if before and built < instant(before["built_at"]):
            old_copy = True     # of the page, out of a cache
            continue
        page.append(row)
        row["primary"] = (row["key"], row["slate"]) not in primaries and _is_primary_page(built, row["slate"])
        if row["primary"] or before is None or news(before, row):
            new.append(row)
    # A league whose games did not load has no cards and no list to miss them from.
    faults += ["{}: its games did not load when this page was built".format(sport.upper()) for sport in data["insights"].get("games_failed") or [] if sport in prediction_cards.MARKET_HISTORY]
    # Every game on the page's own list has a card. One without is a page put together wrong.
    carded = {(c.get("sport"), str(c.get("id"))) for c in block["cards"]}
    faults += ["{}|{}: a game on the page with no card".format(*k) for k, g in games.items()
               if k[0] in prediction_cards.MARKET_HISTORY and k not in carded and g.get("start_utc") and instant(g["start_utc"]) > now]
    new += boosts(data, existing, now, published_at, broken)
    read = [] if old_copy else looks(data, page, existing, now, published_at, paid)
    notes = ["{} card{}, {} row{} added, {} primary".format(
        len(block["cards"]), "" if len(block["cards"]) == 1 else "s", len(new), "" if len(new) == 1 else "s",
        sum(bool(r.get("primary")) for r in new))]
    new += read
    notes += ["price check {} {}".format(r["check"], _on_look(r)) for r in read]
    # A PAGE THAT WENT UP TOO LATE IS NO FAULT OF THIS JOB. It is on record as that, and
    # listed by `audit`. A check that was paid for to be read in time is the paying job's to
    # answer for (price_checks.unrecorded).
    late = lambda r: bool(r["absent"]) and set(r["absent"].values()) == {price_checks.LATE}  # noqa: E731
    faults += ["price check {} {}".format(r["check"], _on_look(r)) for r in read if not r["complete"] and not r["missed"] and not late(r)]
    if faults:
        notes.append("NOT RECORDED: " + "; ".join(faults))
    return new, notes


RANK = {"UNAVAILABLE": 0, "NO BET": 1, "BET": 2}


def boost_answer(promo, legs, dark, games_on, published_at, failed=()):
    """(status, code, ticket, when its prices run out) for one promo. picks.js
    answers the same way for the reader's own terms, and a test holds them
    together.

    `legs`: every side on the board that day. `sure` marks one held to a single
    bet's standard, and `chance` is the lowest of its references less the
    allowance. `most` is the most the rule could ever give it: the book's own no-vig
    chance, less the same allowance. `dark`: games that day with no leg to read at all.
    `games_on`: all of them. `failed`: leagues whose games did not load.

      BET          a ticket of checked legs is worth its stake
      NO BET       too few games for the terms; or prices are current and not one ticket
                   the terms allow is worth its stake, the unchecked legs at their best
      UNAVAILABLE  otherwise: something that could change the answer is missing

    NO BET IS A PROOF, NOT AN EMPTY SEARCH (2026-12-30, parlay_boost.possible). The search
    that names a BET looks at three sizes, so finding nothing there proves nothing.

    A COMPARISON THAT HAS RUN OUT IS NO COMPARISON (the owner's reviewer, 2026-12-30). A leg
    whose books agreed at 54% twenty minutes ago was still held to 54% here, and a NO BET
    said "even at their best" where the best was worth +3.6%. So it is held to its lower
    chance only while that is current for a reader, and to `most` after. A BET needed no
    change: it already has to outlast its own legs."""
    def best(pool):
        ticket = parlay_boost.suggest([dict(l, fair=l["chance"]) for l in pool], promo)["value"]
        return ticket if ticket and ticket["ev_boosted"] > 0 else None

    def until(pool, key):
        ends = [l[key] for l in pool]
        return _iso(min(map(instant, ends))) if ends and all(ends) else None
    ticket = best([l for l in legs if l["sure"]])
    if ticket:
        ends = until(ticket["legs"], "until")
        return ("BET", "bet", ticket, ends) if offered(published_at, ends) else ("UNAVAILABLE", _unproven(published_at, ends), ticket, ends)
    if failed:          # it may have games, and nobody knows. A BET on the ones that loaded stands
        return "UNAVAILABLE", "league_failed", None, None
    if games_on < max(1, int(promo.get("min_legs") or 2)):
        return "NO BET", "too_few_games", None, None
    held = [l for l in legs if l["sure"] and offered(published_at, l["until"])]
    ends = until(legs, "read_until")
    if not dark and offered(published_at, ends) and parlay_boost.possible(
            [dict(l, fair=l["chance"] if l in held else l["most"]) for l in legs], promo)[0] is False:
        return "NO BET", "no_ticket_worth_it", None, min([ends] + [l["until"] for l in held])
    if parlay_boost.possible([dict(l, fair=l["chance"]) for l in held], promo)[0] is not False:
        return "UNAVAILABLE", "not_all_tried", None, None       # more prices would not settle it
    return "UNAVAILABLE", "legs_unverified", None, None


def boosts(data, existing, now, published_at=None, broken=()):
    """The Picks tab's boost answer for each REFERENCE promo. Nobody was offered
    these: a reader's own terms never leave the browser. Once a day, and again
    only when a page that could say less is followed by one that can say more.

    THE SAME LEGS THE PAGE ALLOWS (picks.js, `boost`): no unverified starter, a
    second book behind the price, and every price still inside its 15 minutes. A game in
    `broken`, whose card could not be read, is one whose legs are not verified."""
    block, board = data["insights"]["picks"], data["insights"].get("bets") or {}
    built, day = instant(block.get("built_at")), _day(now)
    if built is None or not _is_primary_page(built, day):
        return []
    done = collections.defaultdict(set)
    for r in existing:
        if r["type"] == "boost":
            done[r["slate"], r["promo_id"]].add(r["status"] if (r.get("versions") or {}).get("labels", 1) >= 2 or r["status"] != "NO BET" else "UNAVAILABLE")
    ahead = [c for c in block["cards"] if c.get("start_utc") and instant(c["start_utc"]) > now and _day(instant(c["start_utc"])) == day]
    sides = {(c["sport"], str(c["id"]), c["sides"][k]["abbr"]): c["sides"][k] for c in ahead if (c["sport"], str(c["id"])) not in broken for k in KEYS
             if not c["unverified"] and (c["market"] or {}).get("source") == "books"}
    raw, legs = {(l["sport"], str(l["id"]), l["side"]): l for l in board.get("legs") or []}, []
    for leg in boost_log.day_legs(board, now, day):
        at = (leg["sport"], leg["id"], leg["side"])
        side, own = sides.get(at), raw.get(at) or {}
        shop, read = own.get("shop") or {}, own.get("price_captured_at")
        sure = bool(side and side["american"] == leg["american"] and shop.get("fair") is not None and shop.get("expires_at"))
        read_until = _iso(instant(read) + line_shop.QUOTE_TTL) if read else None
        legs.append(dict(leg, sure=sure, read=read, read_until=read_until,
                         until=min(read_until, _iso(instant(shop["expires_at"]))) if sure and read_until else None,
                         chance=(min(side["market"], shop["fair"], leg["fair"]) if sure else leg["fair"]) - block["allowance"],
                         most=leg["fair"] - block["allowance"]))
    have = {(l["sport"], l["id"]) for l in legs}
    dark = [c for c in ahead if (c["sport"], str(c["id"])) not in have]
    failed = [s for s in data["insights"].get("games_failed") or [] if s in prediction_cards.MARKET_HISTORY]
    out = []
    for promo_id, promo in boost_log.REFERENCE_PROMOS:
        status, code, ticket, ends = boost_answer(promo, legs, dark, len(ahead), published_at, failed)
        if done[day, promo_id] and RANK[status] <= max(RANK[s] for s in done[day, promo_id]):
            continue
        row = {"type": "boost", "schema": SCHEMA, "slate": day, "promo_id": promo_id, "promo": promo, "basis": "reference promo",
               "status": status, "code": code, "expires_at": ends, "legs_allowed": sum(l["sure"] for l in legs),
               "legs_unverified": sum(not l["sure"] for l in legs), "games": len(ahead), "games_dark": len(dark),
               "seen_at": _iso(now), "built_at": block["built_at"], "published_at": published_at, "versions": block["versions"],
               "legs": []}
        if ticket:
            row.update(win_prob=ticket["win_prob"], decimal=ticket["decimal"], value=ticket["ev_boosted"],
                       legs=[{k: l[k] for k in ("sport", "id", "side", "side_is_home", "american", "decimal", "fair", "read")}
                             for l in ticket["legs"]])
        out.append(row)
    return out


# ----------------------------------------------------------------- the results

def results(rows):
    """{(key, slate): result}, the latest correction applied. The rows keep both."""
    out = {}
    for row in rows:
        if row["type"] in ("result", "correction"):
            out[(row["key"], row["slate"])] = row
    return out


def reader(session, config, notes):
    """read(sport, slate, id) -> ("final", facts), ("called_off", None) or None
    while nobody can say. The graders' own adapters, each slate asked for once.
    One league's outage is noted and the others go on."""
    import signal_report
    slates = {}

    def read(sport, slate, gid):
        adapter = signal_report.SPORT_ADAPTERS[sport]
        if (sport, slate) not in slates:
            try:
                slates[sport, slate] = adapter["fetch_slate"](session, config, slate)
            except Exception as exc:  # noqa: BLE001 -- retried next run
                slates[sport, slate] = {}
                notes.append("{} {}: results not read ({}: {})".format(sport, slate, type(exc).__name__, str(exc)[:120]))
        event = slates[sport, slate].get(gid)
        if event is None:
            return None
        if adapter["is_called_off"](event):
            return "called_off", None
        facts = adapter["observed_facts"](event)
        return ("final", facts) if facts else None
    return read


def _result(kind, row, status, facts, now):
    facts = facts or {}
    return {"type": kind, "schema": SCHEMA, "key": row["key"], "sport": row["sport"], "id": row["id"], "slate": row["slate"],
            "status": status, "home_score": facts.get("home_score"), "away_score": facts.get("away_score"),
            "winner": {"H": "home", "A": "away", "T": "tie"}.get(facts.get("result")), "at": _iso(now)}


def waiting(rows, today):
    """The decided games with no result: [last row for each]. A game whose start
    moved to another day waits on the new day only."""
    have, last = results(rows), {}
    for row in rows:
        if row["type"] == "decision":
            last[row["key"]] = row
    return [r for r in last.values() if r["slate"] < today and (r["key"], r["slate"]) not in have]


def settle(rows, read, now):
    """Result rows for finished games, and corrections to ones already written.
    A game nobody can settle yet stays open and is asked about on every run."""
    today, out = _day(now), []
    first_day = datetime.date.fromisoformat(today)
    for row in waiting(rows, today):
        got = read(row["sport"], row["slate"], row["id"])
        if got:
            out.append(_result("result", row, got[0], got[1], now))
    for old in results(rows).values():
        if not 0 < (first_day - datetime.date.fromisoformat(old["slate"])).days <= RECHECK_DAYS:
            continue
        got = read(old["sport"], old["slate"], old["id"])
        if not got:
            continue
        new = _result("correction", old, got[0], got[1], now)
        fields = ("status", "home_score", "away_score", "winner")
        if [new[f] for f in fields] != [old[f] for f in fields]:
            out.append(dict(new, was={f: old[f] for f in fields}, why="the feed changed its answer after the game was settled"))
    return out


# ----------------------------------------------------------------- the grading

def profit(side, decimal, result):
    """Per $1 at the price on the page: the winnings, -1, or 0 for a stake given
    back. A TIE IS A PUSH, the repository's rule for an NFL moneyline. A college
    tie is a bad feed, never a result, and so is a final that names no winner. A
    game called off or moved to another day returns the stake; the book's own
    terms on those are NOT verified here, so such a bet is counted apart and
    never in a return."""
    if result["status"] in ("called_off", "moved"):
        return "void", 0.0
    if result["winner"] == "tie":
        return ("push", 0.0) if result["sport"] != "cfb" else (None, None)
    if result["winner"] not in KEYS:
        return None, None
    return ("won", decimal - 1.0) if result["winner"] == side else ("lost", -1.0)


def _graded(row, key, result):
    side = row["sides"][key]
    out = {"key": key, "side": side["abbr"], "american": side["american"], "decimal": side["decimal"], "market": side["market"],
           "model": side["model"], "score": side["score"], "value": side["value"], "code": side["code"], "why": side["why"],
           "outcome": None, "profit": None}
    if result:
        if side["decimal"]:
            out["outcome"], out["profit"] = profit(key, side["decimal"], result)
        elif result["winner"] in KEYS:
            out["outcome"] = "won" if result["winner"] == key else "lost"
    return out


def _call(row, view, result):
    """(the winner a view named, graded, or None; why it named none). NAMING NO
    WINNER IS AN ABSTENTION, never a right or a wrong pick: "unclear" when the
    page printed "Winner unclear", "none" when it had no pick at all."""
    key = row["views"][view]
    if not key:
        return None, "none"
    if view in row["unclear"]:
        return None, "unclear"
    return _graded(row, key, result), None


def _pick(row):
    return row["views"]["value"] or row["views"]["likely"] or "home"


def day_page(primary, group, slate):
    """THE FIRST PAGE THAT DAY WITH CURRENT PRICES. Nearly always the primary
    decision's own. Not when a deploy went up between 5 AM and the price check:
    that page could not answer and the next one did."""
    day = [r for r in group if _is_primary_page(instant(r["built_at"]), slate)]
    return next((r for r in [primary] + day if shown(r, _pick(r)) != "UNAVAILABLE"), primary)


def games(rows):
    """One entry per game and day it was set for. `status` is what counts for it:
      BET          the first page that recommended it, and that price
      NO BET       the primary decision passed, on verified information. `side` is
                   the better-priced one, and its outcome is HYPOTHETICAL
      UNAVAILABLE  the primary decision could not answer: a data problem
    (by the definitions, `reading`, whatever word the row printed)
      None         no page was read on the day of the game (audit() lists it)
    `likely` and `model` are the winners those views named, or None, and then
    `abstained` says why. `pages` is every row the game had for that day, in order,
    and `basis` the one with current prices (`day_page`)."""
    have, by, last, out = results(rows), collections.OrderedDict(), {}, []
    for row in rows:
        if row["type"] == "decision":
            by.setdefault((row["key"], row["slate"]), []).append(row)
            last[row["key"]] = row
    for (key, slate), group in by.items():
        moved = last[key]["slate"] != slate
        result = {"status": "moved", "winner": None, "sport": group[-1]["sport"]} if moved else have.get((key, slate))
        primary = next((r for r in group if r["primary"]), None)
        bet = next(((r, k) for r in group for k in KEYS if shown(r, k) == "BET"), None)
        if moved and not primary and not bet:
            continue            # history only: the new day speaks for the game
        game = {"key": key, "sport": group[-1]["sport"], "slate": slate, "home": group[-1]["home"], "away": group[-1]["away"],
                "result": result, "primary": primary, "versions_seen": len(group), "last": group[-1], "moved": moved, "pages": group,
                "status": None, "side": None, "basis": None, "likely": None, "model": None, "abstained": {}}
        if primary:
            for view in ("likely", "model"):
                game[view], why = _call(primary, view, result)
                if why:
                    game["abstained"][view] = why
            basis = game["basis"] = day_page(primary, group, slate)
            key_ = _pick(basis)
            game["side"] = _graded(basis, key_, result)
            game["status"], game["side"]["code"] = reading(basis, key_)
            # What it said when the prices were last good, for a report on what the
            # missing information might have changed. Never a pass, and never graded as one.
            game["side"]["then"] = basis["sides"][key_].get("then")
        if bet:
            row, key_ = bet
            game["status"], game["side"] = "BET", dict(_graded(row, key_, result), at=row["seen_at"], row=row)
            # HOW LONG ANYONE HAD. The day's price is good for 15 minutes and takes
            # 6 to publish: on every morning from 2026-12-07 to 12-22 a bet would
            # have been up for 5 to 9 of them, about 5:10 AM Eastern.
            game["side"]["minutes"] = int((instant(row["sides"][key_]["expires_at"]) - instant(row["published_at"])).total_seconds() // 60)
        if game["status"] == "UNAVAILABLE":
            game["side"].update(outcome=None, profit=None)      # no answer was given, so there is nothing to grade
        out.append(game)
    return out


def tickets(rows):
    """Each DIFFERENT boost ticket a page could have shown, once, with its
    outcome. Five promos read one board, so the same legs come back under several
    of them (all five on the first day): `promos` names them, and one ticket is
    one result. A lost leg settles a ticket. One with a leg given back is
    `reduced`: the book re-prices it and this log cannot."""
    have, out = results(rows), collections.OrderedDict()
    moved = {(g["key"], g["slate"]): g["result"] for g in games(rows) if g["moved"]}
    for row in rows:
        if row["type"] != "boost" or row["status"] != "BET":
            continue
        same = (row["slate"], row["promo"]["boost_pct"], tuple(sorted((l["sport"], l["id"], l["side"]) for l in row["legs"])))
        if same in out:
            out[same]["promos"].append(row["promo_id"])
            continue
        legs = []
        for leg in row["legs"]:
            at = ("{}|{}".format(leg["sport"], leg["id"]), row["slate"])
            result = moved.get(at) or have.get(at)
            legs.append(profit("home" if leg["side_is_home"] else "away", leg["decimal"], result)[0] if result else None)
        outcome = ("lost" if "lost" in legs else None if None in legs else "reduced" if {"push", "void"} & set(legs) else "won")
        boost = 1 + row["promo"]["boost_pct"] / 100.0
        out[same] = dict(row, promos=[row["promo_id"]], leg_outcomes=legs, outcome=outcome,
                         profit={"won": (row["decimal"] - 1) * boost, "lost": -1.0}.get(outcome),
                         unboosted={"won": row["decimal"] - 1, "lost": -1.0}.get(outcome))
    return list(out.values())


def boost_rows(rows):
    """The same tickets in boost_log's own row shape, so its record (tickets that
    share a leg rise and fall together) is read by the code already tested for it."""
    out = []
    for t in tickets(rows):
        row = {"type": "ticket", "kind": "value", "pool": "market", "slate_date": t["slate"], "promo_id": t["promo_id"], "promo": t["promo"],
               "captured_at": t["seen_at"], "decimal": t["decimal"], "win_prob": t["win_prob"], "ev_boosted": t["value"],
               "legs": [dict(l, game_date=t["slate"]) for l in t["legs"]]}
        out.append(row)
        if t["outcome"]:
            out.append({"type": "result", "key": list(boost_log.ticket_key(row)), "outcome": t["outcome"], "return_per_dollar": t["profit"],
                        "legs": [{"result": "void" if o == "push" else o} for o in t["leg_outcomes"]]})
    return out


def replay(row, key, rule=None):
    """The betting rule run again on what the row kept. With no `rule` it is the
    one in use, and has to give back what the page said."""
    return prediction_cards.bet(row, key, row["sides"][key]["shop"], rule)


def _score(r):
    return "called off" if r["status"] == "called_off" else "{}–{}".format(r["away_score"], r["home_score"])


def audit(rows, ledger, now):
    """[(code, text)], everything wrong with the record. Nothing here is fixed or
    hidden: a missing result is listed until it arrives."""
    today, out, seen, checked_ = _day(now), [], collections.Counter(), {}
    for row in rows:
        if row["type"] == "decision":
            if row["primary"]:
                seen["primary", row["key"], row["slate"]] += 1
            for k in KEYS:
                if shown(row, k) in ("BET", "NO BET") and not named(row, k):
                    out.append(("check_unknown", "{} {} said {} on {}, and nothing proves which price check it came from. It is on record, and in no comparison of checks".format(
                        row["key"], row["sides"][k]["abbr"], shown(row, k), row["published_at"])))
            if row["seen_at"] >= row["start"]:
                out.append(("after_start", "{} was written down after it started".format(row["key"])))
            if row["versions"]["rule"] == prediction_cards.RULE:
                same = row["versions"].get("labels", 1) == prediction_cards.LABELS
                for k in KEYS:
                    # Under older labels only the bets have to come out the same:
                    # the rule for those has not moved, the words for the rest have.
                    again, was = replay(row, k), row["sides"][k]
                    if (again["status"], again["code"]) != (was["status"], was["code"]) if same else (again["status"] == "BET") != (was["status"] == "BET"):
                        out.append(("not_reproduced", "{} {} says {} ({}); the rule run again says {} ({})".format(
                            row["key"], row["sides"][k]["abbr"], row["sides"][k]["status"], row["sides"][k]["code"], again["status"], again["code"])))
        elif row["type"] == "result":
            seen["result", row["key"], row["slate"]] += 1
        elif row["type"] == "boost":
            seen["boost " + row["status"], row["promo_id"], row["slate"]] += 1
        elif row["type"] == "look":
            checked_[row["check"]] = row
        elif row["type"] == "correction":
            out.append(("corrected", "{}: {} is now {}".format(row["key"], _score(row["was"]), _score(row))))
    for row in checked_.values():
        if row["missed"]:
            out.append(("check_lost", "{}: the {} price check was replaced before its page was read. What it said is not on record".format(row["check"], row["window"])))
        elif not row.get("complete", True):     # one that was put right since is not here
            out.append(("check_incomplete", "{}: the {} price check is {}".format(row["check"], row["window"], _on_look(row).replace("INCOMPLETE", "not on record whole"))))
    out += [("duplicate", "{} has {} {} rows for {}".format(key, n, kind, slate)) for (kind, key, slate), n in seen.items() if n > 1]
    for row in waiting(rows, today):
        days = (datetime.date.fromisoformat(today) - datetime.date.fromisoformat(row["slate"])).days
        if days > WAIT_DAYS:
            out.append(("no_result", "{} on {} has had no result for {} days".format(row["key"], row["slate"], days)))
    have, first = results(rows), min((r["slate"] for r in rows if r["type"] == "decision"), default=None)
    # The day the log began is only half covered, so it starts counting the next.
    logged = {(r["key"], r["slate"]): None for r in rows if r["type"] == "decision"}
    for game in games(rows):
        if game["slate"] < today and not game["primary"] and not game["moved"] and game["slate"] > first:
            out.append(("no_primary", "{} on {}: no page was read that day before it started".format(game["key"], game["slate"])))
        if game["result"] and game["result"]["status"] == "final" and profit("home", 2.0, game["result"])[0] is None:
            out.append(("bad_result", "{} on {}: the final score {} settles nothing. A bad feed, not graded".format(
                game["key"], game["slate"], _score(game["result"]))))
        if game["status"] == "BET" and game["side"]["outcome"] == "void":
            out.append(("bet_given_back", "{} on {}: a recommended bet on a game {}. Counted as given back; check the book's terms".format(
                game["key"], game["slate"], "moved to another day" if game["moved"] else "called off")))
    checked = set()
    for pick in ledger:
        key, facts = "{}|{}".format(pick.get("sport"), pick.get("gamePk")), pick.get("observed") or {}
        if first is None or (pick.get("date") or "") <= first or (key, pick["date"]) in checked or not pick.get("gamePk"):
            continue
        checked.add((key, pick["date"]))
        if (key, pick["date"]) not in logged:
            out.append(("not_logged", "{} on {} was graded by signal_report and has no decision here".format(key, pick["date"])))
        got = have.get((key, pick["date"]))
        if got and got["status"] == "final" and facts.get("home_score") is not None and (
                (facts["home_score"], facts["away_score"]) != (got["home_score"], got["away_score"])):
            out.append(("contradiction", "{} on {}: {}–{} here, {}–{} in the graded ledger".format(
                key, pick["date"], got["away_score"], got["home_score"], facts["away_score"], facts["home_score"])))
    return out


# --------------------------------------------------------------------- the run

def tally(sides):
    """How a list of graded sides came out, the one way every report counts it.
    A PUSH IS A STAKE THAT CAME BACK: in the units staked and never a win, as
    signal_report counts it. Given back, waiting and unusable are in no return
    and are always printed, so nothing leaves the record quietly."""
    n = collections.Counter(s["outcome"] or "waiting" for s in sides)
    staked = [s["profit"] for s in sides if s["outcome"] in ("won", "lost", "push")]
    return {"n": len(sides), "won": n["won"], "lost": n["lost"], "push": n["push"], "void": n["void"], "waiting": n["waiting"],
            "staked": len(staked), "units": sum(staked), "roi": sum(staked) / len(staked) if staked else None}


def _money(sides):
    t = tally(sides)
    return "{n}: {won} won, {lost} lost, {push} pushed, {void} given back, {waiting} waiting".format(**t) + (
        "; {:+.2f} units, {:+.1f}% a unit staked".format(t["units"], 100 * t["roi"]) if t["staked"] else "")


def report(rows):
    table = games(rows)
    count = collections.Counter(g["status"] for g in table)
    lines = ["{} games logged, {} with a result".format(len(table), sum(bool(g["result"]) for g in table)),
             "BET {}, NO BET {}, UNAVAILABLE {}, no decision on the day {}".format(*(count[k] for k in ("BET", "NO BET", "UNAVAILABLE", None))),
             "{} answers were recorded as NO BET without a verified price, and are read as UNAVAILABLE".format(len(misread(rows))),
             "Recommended bets " + _money([g["side"] for g in table if g["status"] == "BET"]),
             "Passed on (hypothetical) " + _money([g["side"] for g in table if g["status"] == "NO BET"])]
    for view, name in (("likely", "Likely winners"), ("model", "Our model's picks")):
        t = tally([g[view] for g in table if g[view]])
        lines.append("{}: {} of {} right, {} named no winner".format(name, t["won"], t["won"] + t["lost"], sum(view in g["abstained"] for g in table)))
    return "\n".join(lines)


def main(argv=None):
    import requests
    import yaml
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--settle", action="store_true")
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--data", help="read this built payload instead of the published page")
    parser.add_argument("--url", default=PAGE)
    parser.add_argument("--folder", default=FOLDER)
    args = parser.parse_args(argv)
    now, rows, bad = datetime.datetime.now(UTC), load(args.folder), 0
    session = requests.Session()
    if args.settle:
        notes = []
        with open(os.path.join(ROOT, "config.yaml"), encoding="utf-8") as fh:
            config = yaml.safe_load(fh)
        new = settle(rows, reader(session, config, notes), now)
        append(new, now, args.folder)
        rows += new
        print("decisions: {} result{}, {} still waiting".format(
            len(new), "" if len(new) == 1 else "s", len(waiting(rows, _day(now)))))
        for note in notes:
            print("::warning title=Results not read::" + note)
    if args.capture:
        try:
            if args.data:
                with open(args.data, encoding="utf-8") as fh:
                    data, published = json.load(fh), None
            else:
                data, published = fetch(session, now, args.url)
            import price_checks
            faults = []
            new, notes = capture(data, rows, now, published, faults, price_checks.receipts())
        except Exception as exc:  # noqa: BLE001 -- said loudly; the results above are kept
            print("::error title=Picks not recorded::{}: {}".format(type(exc).__name__, str(exc)[:200]))
            bad = 1
        else:
            append(new, now, args.folder)
            rows += new
            print("decisions: " + "; ".join(notes))
            # What could be read is kept, and the run is red: the next one tries again.
            for fault in faults:
                print("::error title=Not recorded::" + fault)
                bad = 1
    if args.report:
        print(report(rows))
    return bad


if __name__ == "__main__":
    sys.exit(main())
