"""Where a fresh, checkable price could come from, measured on our own records
(2026-12-22; the write-up is docs/price-availability.md).

    python3 -m tools.price_availability

Read-only and offline: data/line_prices.jsonl, data/nba_prices.jsonl and the games
store's git history (a shallow clone needs `git fetch --unshallow origin main` first,
or `agreement` finds fewer pairs and says how many it lost). Spends no credit.

  looks      how often any book's price beat BOTH references (Pinnacle's no-vig chance
             and the other books' average), before and after the 2-point margin
  agreement  ESPN's free DraftKings price against the paid feed's: how far apart the
             two were read, how old the paid price said it was, and whether ESPN had
             kept up when the price had moved
  moves      how often DraftKings' price changes within an hour (NBA, hourly capture)
  credits    what other check times would cost, and how near a start they fall
"""

import collections
import datetime
import json
import os
import statistics
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BAND = (-250, 100)          # config.yaml's range for a price edge
MARGIN = 0.02               # prediction_cards.ALLOWANCE, read not imported: this file changes nothing
ET = datetime.timedelta(hours=-5)
UTC = datetime.timezone.utc


def _rows(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8") as fh:
        return [json.loads(line) for line in fh]


def _at(text):
    return datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))


def _need(american):
    return 100 / (american + 100) if american > 0 else -american / (100 - american)


def _fair(pair):
    home, away = _need(pair["home"]), _need(pair["away"])
    return {"home": home / (home + away), "away": away / (home + away)}


def looks(snapshots):
    """{book: [prices in range, worth more than they cost, still so after the margin]}"""
    out, days = collections.defaultdict(lambda: [0, 0, 0]), set()
    for s in snapshots:
        prices = {b: p for b, p in s["prices"].items() if p.get("home") and p.get("away")}
        if "pinnacle" not in prices or len(prices) < 4:
            continue
        days.add(s["captured_at"][:10])
        for book, price in prices.items():
            if book == "pinnacle":
                continue
            others = [_fair(p) for b, p in prices.items() if b not in (book, "pinnacle")]
            for side in ("home", "away"):
                if not BAND[0] <= price[side] <= BAND[1]:
                    continue
                chance = min(_fair(prices["pinnacle"])[side], sum(o[side] for o in others) / len(others))
                row = out[book]
                row[0] += 1
                row[1] += chance / _need(price[side]) > 1
                row[2] += (chance - MARGIN) / _need(price[side]) > 1
    return out, days


def agreement(snapshots):
    """[{game, points apart, seconds between the two reads, age of the paid price when
    ESPN was read, both prices, hours to the start}] and how many snapshots had no
    ESPN price beside them.

    A COMMIT TIME IS NOT A READING TIME. The four minutes only find the games store
    that run committed. The gaps are measured from what each side stamped: ESPN's
    block when it was read, our paid call when it was made, and the book's own
    `last_update` in the paid feed. ESPN never says how old its price is. The first
    version stopped at the commit and called the pairs "same minute" (found by the
    owner's reviewer, 2026-12-22)."""
    git = lambda *a: subprocess.run(["git", "-C", ROOT] + list(a), capture_output=True, text=True).stdout
    log = sorted((datetime.datetime.fromisoformat(when).astimezone(UTC), sha) for sha, when in
                 (line.split() for line in git("log", "--format=%H %cI", "--since=2026-12-02", "--", "data/insights.games.json").splitlines()))
    by_time, out, lost = collections.defaultdict(list), [], 0
    for s in snapshots:
        by_time[s["captured_at"]].append(s)
    for when, group in sorted(by_time.items()):
        sha = next((h for w, h in log if datetime.timedelta(0) <= w - _at(when) <= datetime.timedelta(minutes=4)), None)
        store = {}
        stack = [json.loads(git("show", sha + ":data/insights.games.json"))] if sha else []
        while stack:
            node = stack.pop()
            for key, value in (node.items() if isinstance(node, dict) else enumerate(node)):
                if isinstance(value, dict) and "odds" in value and "home" in value:
                    store[str(key)] = value["odds"] or {}
                if isinstance(value, (dict, list)):
                    stack.append(value)
        for s in group:
            free, paid = store.get(str(s["game"]["id"])) or {}, s["prices"].get("draftkings")
            if not paid or not free.get("home_ml") or not free.get("away_ml") or not free.get("captured_at") or not paid.get("last_update"):
                lost += 1
                continue
            out.append({"game": (s["sport"], str(s["game"]["id"])), "espn": (free["home_ml"], free["away_ml"]), "paid": (paid["home"], paid["away"]),
                        "apart": max(abs(_need(free["home_ml"]) - _need(paid["home"])), abs(_need(free["away_ml"]) - _need(paid["away"]))),
                        "between_reads": abs((_at(when) - _at(free["captured_at"])).total_seconds()),
                        "paid_age": abs((_at(free["captured_at"]) - _at(paid["last_update"])).total_seconds()),
                        "to_start": (_at(s["game"]["start_utc"]) - _at(when)).total_seconds() / 3600})
    return out, lost


def followed(pairs):
    """(times a game's paid price had moved since the last look, ESPN on the new one,
    ESPN still on the old one). THE HARDER QUESTION: a price that has not moved
    agrees with itself however stale either copy is."""
    last, moved, new, old = {}, 0, 0, 0
    for p in pairs:
        before = last.get(p["game"])
        if before and before["paid"] != p["paid"]:
            moved, new, old = moved + 1, new + (p["espn"] == p["paid"]), old + (p["espn"] == before["paid"])
        last[p["game"]] = p
    return moved, new, old


def moves(rows):
    """{hours before tip: [points moved]} between two captures 45 to 75 minutes apart."""
    runs = [r for r in rows if r["type"] == "run"]
    games = collections.defaultdict(list)
    for r in rows:
        if r["type"] == "price" and r.get("home_ml") and r.get("away_ml"):
            games[r["event_id"]].append(r)
    last = lambda game, when: next((r for r in reversed(games[game]) if _at(r["captured_at"]) <= when), None)
    out = collections.defaultdict(list)
    for a, b in zip(runs, runs[1:]):
        then, now = _at(a["captured_at"]), _at(b["captured_at"])
        if not 45 <= (now - then).total_seconds() / 60 <= 75:
            continue
        for game in set(a["priced_ids"]) & set(b["priced_ids"]) & set(games):
            x, y, left = last(game, then), last(game, now), (_at(games[game][0]["start"]) - now).total_seconds() / 3600
            if x and y and left >= 0:
                out["under 3" if left < 3 else "3 to 8" if left < 8 else "8 to 16" if left < 16 else "over 16"].append(
                    abs(_need(x["home_ml"]) - _need(y["home_ml"])) if x["home_ml"] != y["home_ml"] or x["away_ml"] != y["away_ml"] else None)
    return out


def credits(snapshots, rows, plans, first, days):
    starts = {("nba", r["event_id"]): _at(r["start"]) for r in rows if r["type"] == "price"}
    starts.update({(s["sport"], str(s["game"]["id"])): _at(s["game"]["start_utc"]) for s in snapshots if s["game"].get("start_utc")})
    for name, hours in plans:
        cost, lead, games = 0, [], 0
        for i in range(days):
            day = first + datetime.timedelta(i)
            midnight = datetime.datetime.combine(day, datetime.time(), UTC)
            checks = [midnight + datetime.timedelta(hours=h) for h in hours]
            for sport in ("nba", "nfl", "cfb"):
                today = [at + ET for (s, _), at in starts.items() if s == sport and (at + ET).date() == day]
                # The 5 AM check buys a sport with any later game on its feed, as today's
                # rule does; a later one only while that day still has a game to start.
                cost += sum((n == 0 and hours[0] == 5) or any(g > c for g in today) for n, c in enumerate(checks))
                games += len(today)
                lead += [(g - max(c for c in checks if c < g)).total_seconds() / 3600 for g in today if any(c < g for c in checks)]
        print("  {:<24} {:>5} credits a month   last check {:>4.1f} h before the start, {:>3.0f}% of games checked within 2 h".format(
            name, round(cost / days * 31), statistics.median(lead), 100 * sum(h <= 2 for h in lead) / games))


def main():
    snapshots = [r for r in _rows("line_prices.jsonl") if r["type"] == "snapshot"]
    nba = _rows("nba_prices.jsonl")
    found, days = looks(snapshots)
    print("LOOKS: prices from {} to {}, {} mornings".format(BAND[0], BAND[1], len(days)))
    for book, (n, worth, clears) in sorted(found.items()):
        print("  {:<12} {:>4} prices   worth more than they cost {:>2}   after the margin {:>2}".format(book, n, worth, clears))
    print("  {:<12} {:>4} prices   {:>26}   {:>19}".format("all", *(sum(r[i] for r in found.values()) for i in range(3))))
    pairs, lost = agreement(snapshots)
    print("AGREEMENT: {} pairs on {} games, {} without one; identical {:.0%}, furthest apart {:.1f} points".format(
        len(pairs), len({p["game"] for p in pairs}), lost, sum(p["apart"] == 0 for p in pairs) / len(pairs), 100 * max(p["apart"] for p in pairs)))
    print("  the two were read {:.0f} seconds apart at the median, {:.0f} at most".format(
        statistics.median(p["between_reads"] for p in pairs), max(p["between_reads"] for p in pairs)))
    print("  the paid price's own stamp was {:.0f} seconds old at the median, {:.0f} at most, and inside a minute for {} of {}".format(
        statistics.median(p["paid_age"] for p in pairs), max(p["paid_age"] for p in pairs), sum(p["paid_age"] <= 60 for p in pairs), len(pairs)))
    print("  the price had moved since the last look {} times: ESPN was on the new one {} times, the old one {}".format(*followed(pairs)))
    near = [p for p in pairs if p["to_start"] <= 3]
    print("  within 3 hours of the start: {} pairs, {} identical".format(len(near), sum(p["apart"] == 0 for p in near)))
    print("MOVES: DraftKings' NBA price an hour later")
    for left, moved in sorted(moves(nba).items()):
        print("  {:<8} hours before tip: {:>4} looks   changed {:.0%}   by 1+ point {:.0%}   by 2+ points {:.0%}".format(
            left, len(moved), sum(m is not None for m in moved) / len(moved), *(sum((m or 0) >= p for m in moved) / len(moved) for p in (.01, .02))))
    print("CREDITS: December 5 to 21, three sports, Eastern check times")
    credits(snapshots, nba, [("5 AM (today)", [5]), ("5 AM, 6 PM", [5, 18]), ("5 AM, noon, 6 PM", [5, 12, 18]), ("noon, 6 PM", [12, 18]),
                             ("hourly, 10 AM to 10 PM", list(range(10, 23))), ("every 15 min, same", [10 + i / 4 for i in range(49)]),
                             ("every 5 min, same", [10 + i / 12 for i in range(145)])],
            datetime.date(2026, 12, 5), 17)


if __name__ == "__main__":
    main()
