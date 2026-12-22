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
so each game is graded once:
  THE PRIMARY DECISION is the first page built at or after 5 AM Eastern on the
    day of the game. That is the page carrying the day's one paid price capture
    (daily-stats-and-grade.yml, 10:00 UTC). It is marked when it is written.
  A BET is the exception, and counts from the first page that said it, on any
    day, at that page's price. A recommendation somebody could have taken is
    never left out because it came at another hour.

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
import parlay_boost
import slate_clock

ROOT = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.join(ROOT, "data", "decisions")
PAGE = "https://ryanbuckley21.github.io/sports-pulse/data.json"
SCHEMA = 1
UTC = datetime.timezone.utc
EASTERN = zoneinfo.ZoneInfo("America/New_York")
# The first daily entry is 10:00 UTC, 5 AM Eastern in winter and 6 in summer. A
# page built before it still carries yesterday's paid prices.
PRIMARY_FROM = 5
# A final score is read again once, this many days later. Leagues correct scores
# within a day or two; one more look costs one free request a sport.
RECHECK_AFTER = 3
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

def _side(side):
    bet = side["bet"]
    out = {k: side.get(k) for k in ("abbr", "american", "decimal", "break_even", "market", "model", "score", "value", "against")}
    return dict(out, **{k: v for k, v in bet.items() if v is not None})


def decision(card, game, versions, now, published_at):
    """One card as a row: everything it said, and what it was built on."""
    start = instant(card["start_utc"])
    return {
        "type": "decision", "schema": SCHEMA, "key": "{}|{}".format(card["sport"], card["id"]),
        "sport": card["sport"], "id": str(card["id"]), "home": card["home"]["abbr"], "away": card["away"]["abbr"],
        "start": _iso(start), "slate": _day(start), "phase": game.get("season_phase"),
        "seen_at": _iso(now), "built_at": card["built_at"], "published_at": published_at,
        "minutes_to_start": int((start - now).total_seconds() // 60), "primary": False,
        "versions": versions, "views": card["views"], "sides": {k: _side(card["sides"][k]) for k in KEYS},
        "market": card["market"], "price": card["price"], "votes": card["votes"],
        "unverified": card["unverified"], "warnings": card["warnings"], "starters": card["probables"],
        "inputs": (game.get("win_prob") or {}).get("features"), "factors": card["factors"],
        # Straight bets carry no promo. The boost rows carry theirs.
        "promo": None,
    }


def said(row):
    """What the card SAID, without the clocks. Two rows alike here are one
    decision looked at twice. The versions are part of it: the same words under a
    new rule are a new decision. So is `shown`: a bet that had run out on one
    page and was live on the next has only now been offered."""
    sides = {k: dict({f: v for f, v in s.items() if f != "expires_at"}, shown=shown(row, k)) for k, s in row["sides"].items()}
    market = {k: v for k, v in (row["market"] or {}).items() if k != "seen_at"}
    return json.dumps([row["start"], row["versions"], row["views"], sides, market, row["unverified"], row["warnings"],
                       row["starters"], row["votes"]], sort_keys=True)


def shown(row, key):
    """The status a reader saw. A BET's price is confirmed for 15 minutes, and
    one that ran out before the page went up was never on it."""
    side = row["sides"][key]
    if side["status"] == "BET" and row["published_at"] and side.get("expires_at"):
        if instant(side["expires_at"]) <= instant(row["published_at"]):
            return "UNAVAILABLE"
    return side["status"]


def _is_primary_page(built, slate):
    local = built.astimezone(EASTERN)
    return _day(built) == slate and local.hour >= PRIMARY_FROM


def capture(data, existing, now, published_at=None):
    """(new rows, notes). Only games still to start, and only what changed."""
    block = (data.get("insights") or {}).get("picks")
    if not block or "cards" not in block:
        raise ValueError("the page carries no picks block")
    games = {(g["sport"], str(g["id"])): g for g in data["insights"].get("games") or []}
    last, primaries = {}, set()
    for row in existing:
        if row["type"] == "decision":
            last[row["key"]] = row
            if row["primary"]:
                primaries.add((row["key"], row["slate"]))
    new, undated = [], []
    for card in block["cards"]:
        start, built = instant(card.get("start_utc")), instant(card.get("built_at"))
        if start is None or built is None:
            undated.append("{}|{}".format(card["sport"], card["id"]))
            continue
        if start <= now:
            continue
        row = decision(card, games.get((card["sport"], str(card["id"])), {}), block["versions"], now, published_at)
        before = last.get(row["key"])
        if before and built < instant(before["built_at"]):
            continue            # an older copy of the page, out of a cache
        row["primary"] = (row["key"], row["slate"]) not in primaries and _is_primary_page(built, row["slate"])
        if row["primary"] or before is None or said(before) != said(row):
            new.append(row)
    new += boosts(data, existing, now, published_at)
    notes = ["{} card{}, {} row{} added, {} primary".format(
        len(block["cards"]), "" if len(block["cards"]) == 1 else "s", len(new), "" if len(new) == 1 else "s",
        sum(bool(r.get("primary")) for r in new))]
    if undated:
        notes.append("NOT RECORDED, no start time: " + ", ".join(undated))
    return new, notes


def boosts(data, existing, now, published_at=None):
    """The Picks tab's boost answer for each reference promo, once a day.

    THE SAME LEGS THE PAGE ALLOWS (picks.js, `boost`): no unverified starter, a
    second book behind the price, and the lowest of the market's, Pinnacle's and
    the book's own chance, less the allowance. A test holds the two together."""
    block, board = data["insights"]["picks"], data["insights"].get("bets") or {}
    built, day = instant(block.get("built_at")), _day(now)
    if built is None or not _is_primary_page(built, day):
        return []
    done = {(r["slate"], r["promo_id"]) for r in existing if r["type"] == "boost"}
    sides = {(c["sport"], str(c["id"]), c["sides"][k]["abbr"]): c["sides"][k] for c in block["cards"] for k in KEYS
             if not c["unverified"] and (c["market"] or {}).get("source") == "books"}
    raw = {(l["sport"], str(l["id"]), l["side"]): l for l in board.get("legs") or []}
    legs = []
    for leg in boost_log.day_legs(board, now, day):
        at = (leg["sport"], leg["id"], leg["side"])
        side, pinnacle = sides.get(at), (raw[at].get("shop") or {}).get("fair") if at in raw else None
        if side and pinnacle is not None and side["american"] == leg["american"]:
            legs.append(dict(leg, fair=min(side["market"], pinnacle, leg["fair"]) - block["allowance"],
                             read=raw[at].get("price_captured_at")))
    out = []
    for promo_id, promo in boost_log.REFERENCE_PROMOS:
        if (day, promo_id) in done:
            continue
        ticket = parlay_boost.suggest(legs, promo)["value"]
        worth = bool(ticket and ticket["ev_boosted"] > 0)
        row = {"type": "boost", "schema": SCHEMA, "slate": day, "promo_id": promo_id, "promo": promo, "basis": "reference promo",
               "status": "BET" if worth else "NO BET", "code": "bet" if worth else "no_ticket_worth_it", "legs_allowed": len(legs),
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
    for row in waiting(rows, today):
        got = read(row["sport"], row["slate"], row["id"])
        if got:
            out.append(_result("result", row, got[0], got[1], now))
    again = str(datetime.date.fromisoformat(today) - datetime.timedelta(days=RECHECK_AFTER))
    for old in results(rows).values():
        if old["slate"] != again:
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
    tie is a bad feed, never a result. A game called off returns the stake; the
    book's own terms on postponed games are NOT verified here, so such a bet is
    counted apart and never in a return."""
    if result["status"] == "called_off":
        return "void", 0.0
    if result["winner"] == "tie":
        return ("push", 0.0) if result["sport"] != "cfb" else (None, None)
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


def games(rows):
    """One entry per game. `status` is what counts for it:
      BET          the first page that recommended it, and that price
      NO BET       the primary decision passed. `side` is the better-priced one,
                   and its outcome is HYPOTHETICAL
      UNAVAILABLE  the primary decision could not answer: a data problem
      None         no page was read on the day of the game (audit() lists it)"""
    have, by, out = results(rows), collections.OrderedDict(), []
    for row in rows:
        if row["type"] == "decision":
            by.setdefault(row["key"], []).append(row)
    for key, group in by.items():
        slate, result = group[-1]["slate"], have.get((key, group[-1]["slate"]))
        primary = next((r for r in group if r["primary"] and r["slate"] == slate), None)
        bet = next(((r, k) for r in group for k in KEYS if shown(r, k) == "BET"), None)
        game = {"key": key, "sport": group[-1]["sport"], "slate": slate, "home": group[-1]["home"], "away": group[-1]["away"],
                "result": result, "primary": primary, "versions_seen": len(group), "last": group[-1],
                "status": None, "side": None, "likely": None, "model": None}
        if primary:
            for view in ("likely", "model"):
                if primary["views"][view]:
                    game[view] = _graded(primary, primary["views"][view], result)
            pick = primary["views"]["value"] or primary["views"]["likely"] or "home"
            game["status"], game["side"] = shown(primary, pick), _graded(primary, pick, result)
            if primary["sides"][pick]["status"] == "BET" and game["status"] != "BET":
                game["side"]["code"] = "expired_before_published"
        if bet:
            # A bet taken for a day the game was then called off is void, even
            # when the game is played later.
            first = have.get((key, bet[0]["slate"]))
            off = first if first and first["status"] == "called_off" else result
            game["status"], game["side"] = "BET", dict(_graded(bet[0], bet[1], off), at=bet[0]["seen_at"])
        out.append(game)
    return out


def tickets(rows):
    """The boost rows with an outcome. A lost leg settles a ticket. One with a
    leg given back is `reduced`: the book re-prices it and this log cannot."""
    have, out = results(rows), []
    for row in rows:
        if row["type"] != "boost":
            continue
        legs = []
        for leg in row["legs"]:
            result = have.get(("{}|{}".format(leg["sport"], leg["id"]), row["slate"]))
            legs.append(profit("home" if leg["side_is_home"] else "away", leg["decimal"], result)[0] if result else None)
        outcome = (None if not legs else "lost" if "lost" in legs else None if None in legs
                   else "reduced" if {"push", "void"} & set(legs) else "won")
        boost = 1 + row["promo"]["boost_pct"] / 100.0
        out.append(dict(row, leg_outcomes=legs, outcome=outcome,
                        profit={"won": (row.get("decimal", 1) - 1) * boost, "lost": -1.0}.get(outcome)))
    return out


def audit(rows, ledger, now):
    """[(code, text)], everything wrong with the record. Nothing here is fixed or
    hidden: a missing result is listed until it arrives."""
    today, out, seen = _day(now), [], collections.Counter()
    for row in rows:
        if row["type"] == "decision":
            if row["primary"]:
                seen["primary", row["key"], row["slate"]] += 1
            if row["seen_at"] >= row["start"]:
                out.append(("after_start", "{} was written down after it started".format(row["key"])))
        elif row["type"] == "result":
            seen["result", row["key"], row["slate"]] += 1
        elif row["type"] == "correction":
            out.append(("corrected", "{}: {}–{} is now {}–{}".format(
                row["key"], row["was"]["away_score"], row["was"]["home_score"], row["away_score"], row["home_score"])))
    out += [("duplicate", "{} has {} {} rows for {}".format(key, n, kind, slate)) for (kind, key, slate), n in seen.items() if n > 1]
    for row in waiting(rows, today):
        days = (datetime.date.fromisoformat(today) - datetime.date.fromisoformat(row["slate"])).days
        if days > WAIT_DAYS:
            out.append(("no_result", "{} on {} has had no result for {} days".format(row["key"], row["slate"], days)))
    have, first = results(rows), min((r["slate"] for r in rows if r["type"] == "decision"), default=None)
    # The day the log began is only half covered, so it starts counting the next.
    logged = {(r["key"], r["slate"]): None for r in rows if r["type"] == "decision"}
    for game in games(rows):
        if game["slate"] < today and not game["primary"] and game["slate"] > first:
            out.append(("no_primary", "{} on {}: no page was read that day before it started".format(game["key"], game["slate"])))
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

def _money(picks):
    done = [p for p in picks if p["outcome"] in ("won", "lost", "push")]
    if not done:
        return "none settled"
    return "{} of {} won, {:+.2f} units, {:+.1f}% a unit".format(
        sum(p["outcome"] == "won" for p in done), len(done), sum(p["profit"] for p in done),
        100 * sum(p["profit"] for p in done) / len(done))


def report(rows):
    table = games(rows)
    count = collections.Counter(g["status"] for g in table)
    lines = ["{} games logged, {} with a result".format(len(table), sum(bool(g["result"]) for g in table)),
             "BET {}, NO BET {}, UNAVAILABLE {}, no decision on the day {}".format(*(count[k] for k in ("BET", "NO BET", "UNAVAILABLE", None))),
             "Recommended bets: " + _money([g["side"] for g in table if g["status"] == "BET"]),
             "Passed on (hypothetical): " + _money([g["side"] for g in table if g["status"] == "NO BET"])]
    for view, name in (("likely", "Likely winners"), ("model", "Our model's picks")):
        done = [g[view] for g in table if g[view] and g[view]["outcome"] in ("won", "lost")]
        lines.append("{}: {} of {} right".format(name, sum(p["outcome"] == "won" for p in done), len(done)))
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
            new, notes = capture(data, rows, now, published)
        except Exception as exc:  # noqa: BLE001 -- said loudly; the results above are kept
            print("::error title=Picks not recorded::{}: {}".format(type(exc).__name__, str(exc)[:200]))
            bad = 1
        else:
            append(new, now, args.folder)
            rows += new
            print("decisions: " + "; ".join(notes))
    if args.report:
        print(report(rows))
    return bad


if __name__ == "__main__":
    sys.exit(main())
