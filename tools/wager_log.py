"""Private journal of actual offers, accepted tickets and book settlements.

Run python3 -m tools.wager_log --help. No credentials, network, public
pipeline, or default wagers. See docs/wagers.md for examples and conventions.
"""

import argparse
import collections
import datetime
import json
import math
import sqlite3
from decimal import Decimal, InvalidOperation
from pathlib import Path

import parlay_boost

JOURNAL = Path.home() / ".sports-pulse" / "wagers.sqlite3"


def money(raw):
    try:
        amount = Decimal(raw)
        if amount.is_finite() and 0 <= amount and amount == amount.quantize(Decimal(".01")):
            return int(amount * 100)
    except InvalidOperation:
        pass
    raise argparse.ArgumentTypeError("Enter nonnegative dollars and cents")


def american(raw):
    value = int(raw)
    if abs(value) < 100:
        raise argparse.ArgumentTypeError("American odds require +100 or longer, or -100 or shorter")
    return value


def leg(raw):
    try:
        game, side, odds = raw.rsplit(":", 2)
        if game.strip() and side.strip():
            return {"game": game, "side": side, "american": american(odds)}
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("Expected game:side:american")


def closing_pair(raw):
    try:
        side, opponent = raw.split(":")
        return [american(side), american(opponent)]
    except ValueError:
        raise argparse.ArgumentTypeError("Expected chosen:opponent American odds") from None


def options():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    offer = commands.add_parser("offer", help="Record one available profit-boost token")
    offer.add_argument("id")
    offer.add_argument("--book", required=True)
    offer.add_argument("--pct", required=True, type=float)
    offer.add_argument("--cap", required=True, type=money, help="Maximum eligible stake in dollars")
    offer.add_argument("--min-legs", type=int, default=1)
    offer.add_argument("--max-legs", type=int)
    offer.add_argument("--min-total-american", type=american)
    offer.add_argument("--leg-floor-american", type=american)
    offer.add_argument("--terms", help="Record any additional terms or expiry for manual review")
    skip = commands.add_parser("pass", help="Close an unused offer without a stake")
    skip.add_argument("id", help="Token ID")
    skip.add_argument("--reason", required=True)
    accept = commands.add_parser("accept", help="Record the accepted price, including any boost")
    accept.add_argument("id", help="Unique local ticket ID")
    accept.add_argument("--book", required=True)
    accept.add_argument("--offer", help="Token ID if boosted")
    accept.add_argument("--stake", required=True, type=money)
    accept.add_argument("--odds", required=True, type=american, help="Final accepted American odds")
    accept.add_argument("--base", type=american, help="Original combined price required for boosts")
    accept.add_argument(
        "--leg", action="append", type=leg, required=True, help="game:side:original_odds"
    )
    accept.add_argument("--placed-at", help="ISO 8601 with timezone for historical entries")
    settle = commands.add_parser("settle", help="Log the actual payout, including returned stake")
    settle.add_argument("id")
    settle.add_argument(
        "--result", required=True, choices=("won", "lost", "void", "push", "reduced", "cashout")
    )
    settle.add_argument("--payout", required=True, type=money)
    settle.add_argument(
        "--close",
        action="append",
        type=closing_pair,
        help="Chosen:opposing American close per leg in ticket order",
    )
    settle.add_argument("--source", help="Closing book and observation time, required with --close")
    report = commands.add_parser(
        "report", help="Results from settled tickets and exposure on open games"
    )
    report.add_argument("--history", action="store_true", help="Include the full local event journal")
    return parser


def validate(row, events):
    action, key = row["action"], row["id"]
    if not key.strip():
        raise ValueError("Use a nonempty ID")
    if action == "offer":
        if not math.isfinite(row["pct"]) or row["pct"] <= 0 or not row["cap"]:
            raise ValueError("Boost and eligible stake must be positive")
        if row["min_legs"] < 1 or (row["max_legs"] is not None and row["max_legs"] < row["min_legs"]):
            raise ValueError("Invalid leg count range")
    if action == "pass" or (action == "accept" and row["offer"] is not None):
        token = key if action == "pass" else row["offer"]
        offer = events.get(("offer", token))
        if not offer:
            raise ValueError("Unknown offer")
        if ("pass", token) in events or any(x.get("offer") == token for x in events.values()):
            raise ValueError("Offer already used or passed")
    if action == "accept":
        if row["placed_at"] is not None:
            placed = datetime.datetime.fromisoformat(row["placed_at"].replace("Z", "+00:00"))
            if placed.tzinfo is None:
                raise ValueError("Include a timezone for --placed-at")
        if not row["stake"] or len({l["game"] for l in row["leg"]}) != len(row["leg"]):
            raise ValueError("Use a positive stake and one side per game")
        if row["offer"] is not None:
            if not row["base"] or row["book"] != offer["book"] or row["stake"] > offer["cap"]:
                raise ValueError("Check the offer's book, maximum stake and original combined odds")
            if parlay_boost.american_to_decimal(row["odds"]) < parlay_boost.american_to_decimal(
                row["base"]
            ):
                raise ValueError("Accepted odds are worse than the original price")
            legs = [dict(decimal=parlay_boost.american_to_decimal(l["american"])) for l in row["leg"]]
            issues = parlay_boost.check(legs, dict(offer, min_total_american=None))
            floor = offer.get("min_total_american")
            if floor and parlay_boost.american_to_decimal(
                row["base"]
            ) < parlay_boost.american_to_decimal(floor):
                issues.append("ticket below minimum odds")
            if issues:
                raise ValueError(", ".join(issues))
        elif row["base"] is not None:
            raise ValueError("--base is only for a boosted ticket")
        if len(row["leg"]) == 1 and row["leg"][0]["american"] != (row["base"] or row["odds"]):
            raise ValueError("Single leg price differs from ticket")
    if action == "settle":
        ticket = events.get(("accept", key))
        if not ticket:
            raise ValueError("Unknown ticket")
        outcome, gross = row["result"], row["payout"]
        if (
            (outcome == "lost" and gross)
            or (outcome == "won" and gross <= ticket["stake"])
            or (outcome in ("push", "void") and gross != ticket["stake"])
        ):
            raise ValueError("Payout conflicts with result. Include the returned stake.")
        if row["close"] and (len(ticket["leg"]) != len(row["close"]) or not row["source"]):
            raise ValueError("Provide one close per leg in order and name the source")


def summarize(events):
    offers = {k for action, k in events if action == "offer"}
    passes = {k for action, k in events if action == "pass"}
    used = set()
    exposure = collections.defaultdict(list)
    groups = collections.defaultdict(list)
    for (action, key), ticket in events.items():
        if action != "accept":
            continue
        if ticket["offer"]:
            used.add(ticket["offer"])
        paid = events.get(("settle", key))
        if not paid:
            for item in ticket["leg"]:
                exposure[item["game"]].append((key, item["side"], ticket["stake"]))
            continue
        groups["total"].append((ticket, paid))
        group = "single" if len(ticket["leg"]) == 1 else "parlay"
        groups[group + ("_boosted" if ticket["offer"] else "_plain")].append((ticket, paid))
    results = {}
    for group, tickets in groups.items():
        risk = profit = clv_risk = 0
        clv = 0.0
        for ticket, paid in tickets:
            if paid["result"] == "void":
                continue  # fully refunded cancellation, no action
            risk += ticket["stake"]
            profit += paid["payout"] - ticket["stake"]
            if paid["close"] and paid["result"] in ("won", "lost"):
                fair = math.prod(parlay_boost.no_vig(*pair)[0] for pair in paid["close"])
                clv_risk += ticket["stake"]
                clv += ticket["stake"] * (fair * parlay_boost.american_to_decimal(ticket["odds"]) - 1)
        results[group] = {
            "settled": len(tickets),
            "stake_cents": risk,
            "profit_cents": profit,
            "roi": profit / risk if risk else None,
            "clv_stake_cents": clv_risk,
            "clv": clv / clv_risk if clv_risk else None,
        }
    return {
        "settled": results,
        "open_exposure": exposure,
        "offers_open": sorted(offers - passes - used),
        "used": len(used),
        "passed": len(passes),
    }


def run(db, row):
    # Serialize read / validate / append so two shells cannot use one token twice.
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            "CREATE TABLE IF NOT EXISTS journal(action TEXT, id TEXT, data TEXT, PRIMARY KEY(action,id))"
        )
        events = {
            (a, k): json.loads(data) for a, k, data in db.execute("SELECT * FROM journal ORDER BY rowid")
        }
        if row["action"] != "report":
            validate(row, events)
            key = row["action"], row["id"]
            if key in events:
                raise ValueError("Already recorded")
            events[key] = dict(row, recorded_at=datetime.datetime.now(datetime.timezone.utc).isoformat())
            db.execute("INSERT INTO journal VALUES (?,?,?)", (*key, json.dumps(events[key])))
        result = summarize(events)
        if row.get("history"):
            result["events"] = list(events.values())
        return result


def main():
    parser = options()
    args = parser.parse_args()
    JOURNAL.parent.mkdir(mode=0o700, exist_ok=True)
    db = sqlite3.connect(JOURNAL)
    try:
        print(json.dumps(run(db, vars(args)), indent=2))
    except ValueError as exc:
        parser.error(str(exc))
    finally:
        db.close()


if __name__ == "__main__":
    main()
