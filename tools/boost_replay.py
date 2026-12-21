"""Offline, paired replay of reference offers. Run python3 -m tools.boost_replay.

Use one common archive of pregame prices and final scores (line_prices.jsonl).
Only same-day snapshots from the first capture are eligible. Reconstruct the
lean at that capture from the matching games store commit. Using today's
ledger instead would leak both later changes to the picks and missing results.
"""

import argparse
import collections
import datetime
import json
import random
import subprocess
from pathlib import Path

import yaml

import boost_log
import parlay_boost
import slate_clock

ROOT = Path(__file__).resolve().parents[1]
LOG = "data/line_prices.jsonl"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True)


def history():
    """Match each captured snapshot to the commit that first logged it."""
    if git("rev-parse", "--is-shallow-repository").strip() == "true":
        raise SystemExit("Replay needs full history. Run git fetch --unshallow origin main.")
    previous = 0
    for rev in git("log", "--first-parent", "--reverse", "--format=%H", "--", LOG).split():
        lines = git("show", rev + ":" + LOG).splitlines()
        snapshots = [r for r in map(json.loads, lines[previous:]) if r["type"] == "snapshot"]
        previous = len(lines)
        if snapshots:
            store = json.loads(git("show", rev + ":data/insights.games.json"))
            for row in snapshots:
                yield row, store.get(row["sport"], {}).get(row["game"]["id"])


def slate_legs(rows, config):
    """Pair the two pricing sources on identical eligible games and quotes."""
    days = collections.defaultdict(list)
    first = {}
    for row, entity in rows:
        sport, day, game = row["sport"], row["capture_date"], row["game"]
        stamp = row["captured_at"]
        if first.setdefault(day, stamp) != stamp or game["game_date"] != day:
            continue
        if not entity or entity["slate_date"] != day or entity.get("status") != "Preview":
            continue
        if not game["start_utc"] or stamp >= game["start_utc"]:
            continue
        if any(entity[k]["abbr"] != game[k] for k in ("home", "away")):
            continue
        signal = entity["betting_signals"].get("moneyline") or {}
        threshold = config["betting_signals"][sport]["standout_threshold"]
        prices = row["prices"]
        books = ("draftkings", "pinnacle")
        if not all(b in prices for b in books):
            continue
        pairs = [parlay_boost.no_vig(prices[b]["home"], prices[b]["away"]) for b in books]
        if not all(pairs):
            continue
        for i, side in enumerate(("home", "away")):
            price = prices["draftkings"][side]
            key = (sport, day, game["id"])
            days[day].append(
                {
                    "game": (sport, game["id"]),
                    "key": key,
                    "side": game[side],
                    "home": i == 0,
                    "label": "{} {:+d}".format(game[side], price),
                    "decimal": round(parlay_boost.american_to_decimal(price), 6),
                    "fair": round(pairs[0][i], 6),
                    "reference": round(pairs[1][i], 6),
                    "lean": signal.get("side") == game[side] and (signal.get("score") or 0) >= threshold,
                }
            )
    return days


def decisions(legs, offers=boost_log.REFERENCE_PROMOS):
    """At most one ticket for each strategy and offer. A missing ticket is a pass."""
    pools = {
        "market": legs,
        "lean": [l for l in legs if l["lean"]],
        "reference": [dict(l, fair=l["reference"]) for l in legs],
    }
    for offer, promo in offers:
        choices = {}
        for name, pool in pools.items():
            named = parlay_boost.suggest(pool, promo)
            for kind in ("value", "growth") if name == "market" else ("value",):
                ticket = named[kind]
                choices[name if kind == "value" else kind] = (
                    ticket if ticket and ticket["ev_boosted"] > 0 else None
                )
        yield offer, promo, choices


def settle(ticket, outcomes, promo):
    """Require every outcome to avoid settling losses sooner than wins."""
    if ticket is None:
        return None
    legs = ticket["legs"]
    if any(outcomes.get(l["key"]) not in ("won", "lost") for l in legs):
        return None
    won = all((outcomes[l["key"]] == "won") == l["home"] for l in legs)
    base = ticket["decimal"] - 1 if won else -1
    return {
        "won": won,
        "base": base,
        "net": base * (1 + promo["boost_pct"] / 100) if won else -1,
        "legs": sorted((l["game"], l["side"]) for l in legs),
    }


def metrics(results):
    n = len(results)
    return {
        "n": n,
        "won": sum(r["won"] for r in results),
        "roi": sum(r["net"] for r in results) / n if n else None,
        "unboosted_roi": sum(r["base"] for r in results) / n if n else None,
    }


def paired(rows, strategy):
    """Whole-date bootstrap retains dependence across offers and both methods."""
    days = collections.defaultdict(list)
    for day, _, results in rows:
        a, b = results["market"], results[strategy]
        if a and b:
            days[day].append((a, b))
    pairs = [p for group in days.values() for p in group]
    out = {
        "days": len(days),
        "changed": sum(a["legs"] != b["legs"] for a, b in pairs),
        "market": metrics([a for a, b in pairs]),
        strategy: metrics([b for a, b in pairs]),
    }
    if len(days) >= 2:
        groups = [(len(g), sum(b["net"] - a["net"] for a, b in g)) for g in days.values()]
        rng = random.Random(17)
        samples = []
        for _ in range(4000):
            count, diff = zip(*rng.choices(groups, k=len(groups)))
            samples.append(sum(diff) / sum(count))
        samples.sort()
        out["roi_delta_95"] = [samples[100], samples[3900]]
    return out


def replay(days, outcomes):
    rows = []
    passes = collections.Counter()
    for day, legs in sorted(days.items()):
        for offer, promo, choices in decisions(legs):
            passes.update(name for name, ticket in choices.items() if ticket is None)
            rows.append((day, offer, {k: settle(t, outcomes, promo) for k, t in choices.items()}))
    strategies = ("market", "lean", "growth", "reference")
    result = {
        "days": sorted(days),
        "offers": len(rows),
        "strategies": {},
        "paired": {s: paired(rows, s) for s in strategies[1:]},
    }
    for name in strategies:
        settled = [v[name] for _, _, v in rows if v[name]]
        result["strategies"][name] = dict(
            metrics(settled), passes=passes[name], unresolved=len(rows) - passes[name] - len(settled)
        )
    return result, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true", help="Include per-offer ticket results")
    args = parser.parse_args()
    config = yaml.safe_load((ROOT / "config.yaml").read_text())
    days = slate_legs(history(), config)
    ledger = list(map(json.loads, git("show", "HEAD:" + LOG).splitlines()))
    outcomes = {tuple(r["key"]): r["home_result"] for r in ledger if r["type"] == "result"}
    # Stop before the latest archived Eastern day, which can be in progress.
    cutoff = slate_clock.eastern_date(
        datetime.datetime.fromisoformat(git("log", "-1", "--format=%cI").strip().replace("Z", "+00:00"))
    )
    result, rows = replay({d: legs for d, legs in days.items() if d < cutoff}, outcomes)
    if args.details:
        result["tickets"] = rows
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
