"""Offline date-by-date paired comparison. python3 -m tools.nba_shadow_report"""

import argparse
import json
import random
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from espn_odds import american_to_decimal, break_even
from fetchers import nba
from nba_challenger import forecast
from nba_price_capture import PRICES_PATH, read_rows

ET = ZoneInfo("America/New_York")


def stamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def quotes(rows, minutes=15):
    """Latest observed change by T-minus-N, observed on the slate after 8 am ET.

    Retain the OFF flag and incomplete pairs while selecting the last change.
    A pulled market invalidates any earlier offer.
    """
    latest = {}
    for r in rows:
        if r["type"] != "price" or not r["counted"] or not r["start"]:
            continue
        time = stamp(r["captured_at"]).astimezone(ET)
        if (
            time.date().isoformat() != r["slate_date"]
            or time.hour < 8
            or time > stamp(r["start"]) - timedelta(minutes=minutes)
        ):
            continue
        key = r["event_id"]
        if key not in latest or time > stamp(latest[key]["captured_at"]):
            latest[key] = r
    return {
        k: r
        for k, r in latest.items()
        if not r.get("moneyline_off")
        and r["provider"].lower().replace(" ", "") == "draftkings"
        and break_even(r["home_ml"])
        and break_even(r["away_ml"])
    }


def build_records(config, games, prior):
    daily = defaultdict(list)
    for g in games:
        daily[g["slate_date"]].append(g)
    records = []
    for day in sorted(daily):
        choices = forecast(config, day, games, prior)
        for g in daily[day]:
            winner = g["home"] if g["home_score"] > g["away_score"] else g["away"]
            records.append((g, winner, choices[g["id"]]))
    return records


def grade(g, win, choice, quote, cap):
    if not choice:
        return None
    side = choice["side"]
    row = {"side": side, "won": int(side == win), "profit": 0}
    if quote:
        odds = quote["home_ml"] if side == g["home"] else quote["away_ml"]
        if cap and break_even(odds) > cap:
            return None
        row.update(odds=odds, profit=(american_to_decimal(odds) if row["won"] else 0) - 1)
    return row


def paired_ci(dates):
    # Resample the same dates for both arms. Passes are zero stakes.
    rng = random.Random(17)
    draws = []
    for _ in range(4000):
        np, p, nb, b = map(sum, zip(*rng.choices(dates, k=len(dates))))
        if np and nb:
            draws.append(p / np - b / nb)
    draws.sort()
    if len(draws) > 3800:
        return [round(draws[int(q * len(draws))], 5) for q in (0.025, 0.975)]


def compare(records, offers=None, cap=None, details=None):
    variants = defaultdict(list)
    for g, win, choices in records:
        quote = None
        if offers is not None:
            quote = offers.get(g["id"])
            if not quote or any(quote[k] != g[k] for k in ("home", "away", "slate_date")):
                continue
        result = {k: grade(g, win, choice, quote, cap) for k, choice in choices.items()}
        if details is not None:
            details.append(
                {
                    "game": g["id"],
                    "day": g["slate_date"],
                    "winner": win,
                    "quote_time": quote["captured_at"],
                    "models": result,
                }
            )
        for name, pick in result.items():
            variants[name].append((g["slate_date"], pick or {}, result["current"] or {}))
    result = {}
    for name, rows in variants.items():
        picks = [r for _, r, _ in rows if r]
        wins = sum(p["won"] for p in picks)
        n = len(picks)
        stats = dict(
            games=len(rows),
            picks=n,
            wins=wins,
            hit=round(wins / n, 5) if n else None,
            added=sum(bool(p and not b) for _, p, b in rows),
            dropped=sum(bool(b and not p) for _, p, b in rows),
            flipped=sum(bool(b and p and b["side"] != p["side"]) for _, p, b in rows),
        )
        if offers is not None:
            dates = defaultdict(lambda: [0, 0, 0, 0])
            for date, p, b in rows:
                d = dates[date]
                d[0] += bool(p)
                d[1] += p.get("profit", 0)
                d[2] += bool(b)
                d[3] += b.get("profit", 0)
            units = sum(d[1] for d in dates.values())
            stats.update(
                units=round(units, 4),
                roi=round(units / n, 5) if n else None,
                paired_delta_ci=paired_ci(list(dates.values())) if name != "current" else None,
            )
        result[name] = stats
    return result


def prior_test(config):
    # Production itself was fit through the season ending 2025. Compare the
    # simple variants on 2025-26 with no price and no final-box features.
    from nba_backtest import DATASET, load

    dataset = load(DATASET, (2025, 2026))
    prior = nba.build_prior_season_margin([dict(g, completed=True) for g in dataset[2025]])
    games = [
        dict(g, id=str(i), completed=True, slate_date=g["date"], neutral_site=g["neutral"])
        for i, g in enumerate(dataset[2026])
    ]
    return compare(build_records(config, games, prior))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=Path("data/nba_replay_2027.json"))
    parser.add_argument("--through")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--details", type=Path)
    args = parser.parse_args()
    archive = json.loads(args.archive.read_text())
    config = yaml.safe_load(Path("config.yaml").read_text())
    through = args.through or archive["through"]
    rows, bad = read_rows(PRICES_PATH)
    if bad:
        raise ValueError(f"Malformed price rows {bad}")
    games = [g for g in archive["games"] if g["slate_date"] <= through]
    records = build_records(config, games, archive["prior"])
    cap = config["betting_signals"]["nba"]["max_break_even"]
    offers = quotes(rows)
    details = []
    result = {
        "through": through,
        "held_out_2025_26": prior_test(config),
        "season_accuracy": compare(records),
        "within_cap": compare(records, offers, cap, details),
        "uncapped": compare(records, offers),
        "within_cap_60m": compare(records, quotes(rows, minutes=60), cap),
    }
    output = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.write_text(output)
    else:
        print(output)
    if args.details:
        args.details.write_text("".join(json.dumps(d) + "\n" for d in details))


if __name__ == "__main__":
    main()
