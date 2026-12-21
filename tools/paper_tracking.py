"""Forward grading independent of whether the production model made a pick."""

import json
from pathlib import Path

import boost_log
import line_shop
import slate_clock
from tools import boost_replay

RESULTS = Path("data/paper_results.jsonl")
PROMOS = Path("data/paper_promos.jsonl")


def read(path):
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def append(path, rows):
    if rows:
        encoded = "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows)
        with path.open("a") as f:
            f.write(encoded)


def settle(rows, today, resolve, path=RESULTS):
    """Resolve each completed event once using the same scoreboard adapters as the grader."""
    seen = {(r["sport"], r["id"]) for r in read(path)}
    new = []
    for row in rows:
        key = row["sport"], row["id"]
        if key in seen:
            continue
        day = slate_clock.eastern_date(line_shop._instant(row["start"]))
        if day >= today:
            continue
        seen.add(key)
        result = resolve(dict(sport=key[0], id=key[1], game_date=day, side_is_home=True))
        if result:
            new.append(dict(sport=key[0], id=key[1], day=day, home_result=result))
    append(path, new)
    return new


def freeze_promos(board, now, path=PROMOS):
    """Freeze model, market and reference tickets on the same confirmed pairs."""
    day = slate_clock.eastern_date(now)
    if any(r["day"] == day for r in read(path)):
        return
    leans = {(l["sport"], str(l["id"]), l["side"]) for l in board["parlay"] + board["straight"]}
    pool = []
    for leg in board.get("legs", []):
        quote = leg.get("shop")
        if not quote or not quote.get("fair") or not leg.get("fair"):
            continue
        if slate_clock.eastern_date(line_shop._instant(leg["start_utc"])) != day:
            continue
        sport, gid = leg["sport"], str(leg["id"])
        pool.append(
            dict(
                game=(sport, gid),
                key=(sport, day, gid),
                side=leg["side"],
                home=leg["at_home"],
                label=leg["side"],
                decimal=leg["decimal"],
                fair=leg["fair"],
                reference=quote["fair"],
                lean=(sport, gid, leg["side"]) in leans,
            )
        )
    if not pool:
        return
    append(
        path,
        [
            dict(day=day, at=now.isoformat(), offer=offer, promo=promo, tickets=choices)
            for offer, promo, choices in boost_replay.decisions(pool)
        ],
    )


def promo_report(outcomes, path=PROMOS):
    grades = {name: [] for name in ("market", "reference", "lean", "growth")}
    offers = read(path)
    for row in offers:
        for name, t in row["tickets"].items():
            if not t:
                continue
            results = {}
            for leg in t["legs"]:
                leg["key"] = tuple(leg["key"])
                sport, _, gid = leg["key"]
                results[leg["key"]] = outcomes.get((sport, gid))
            settled = boost_replay.settle(t, results, row["promo"])
            if settled:
                grades[name].append(settled)
    return {k: boost_replay.metrics(v) for k, v in grades.items()} if offers else {}


def run(config, log):
    import requests

    with requests.Session() as session:
        resolve = boost_log.adapter_resolver(session, config)
        print("New paper outcomes", len(settle(read(log), slate_clock.eastern_date(), resolve)))
