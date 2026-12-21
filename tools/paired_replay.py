"""Strict shadow replay on the overlap of committed sportsbook pairs and ESPN cards."""

import json
from collections import Counter

import line_shop
import roi_lab as lab
from tools.boost_replay import history


def compare(config, ledger, snapshots, archive):
    results = {tuple(r["key"]): r["home_result"] for r in snapshots if r["type"] == "result"}
    models, first, picked = {}, {}, {}
    counts = Counter()
    cfg = line_shop.settings(config)
    for snap, game in archive:
        if not game or game.get("status") != "Preview":
            continue
        sport, gid = snap["sport"], snap["game"]["id"]
        key = sport, gid
        now = lab.instant(snap["captured_at"])
        o = game.get("odds") or {}
        signal = (game.get("betting_signals") or {}).get("moneyline") or {}
        rules = config["betting_signals"][sport]
        side = signal.get("side")
        if (
            side not in (snap["game"]["home"], snap["game"]["away"])
            or signal.get("score", 0) < rules["standout_threshold"]
            or o.get("moneyline_off")
        ):
            continue
        prices = line_shop.fresh_prices(snap, now)
        stamp = lab.instant(o.get("captured_at"))
        if (
            not stamp
            or not now - line_shop.QUOTE_TTL < stamp <= now
            or not prices.get("draftkings")
            or (o.get("provider") or "").lower().replace(" ", "") != "draftkings"
            or any(
                prices["draftkings"][s] != o[s + "_ml"] or game[s]["abbr"] != snap["game"][s]
                for s in ("home", "away")
            )
        ):
            continue
        home = side == snap["game"]["home"]
        quote = line_shop._shop(snap, home, cfg, prices, stamp)
        if not quote or not quote["in_band"]:
            continue
        # At capture, start time and prices are known. Do not filter on results.
        model_key = sport, now
        if model_key not in models:
            models[model_key] = lab.train(ledger, sport, now)
        row = lab.sample(
            sport,
            gid,
            snap["game"]["game_date"],
            side,
            signal["score"],
            quote["draftkings"],
            o["away_ml" if home else "home_ml"],
            signal.get("flags"),
            phase="regular",
            home=home,
            result_key=(sport, snap["capture_date"], gid),
        )
        decision = lab.decide(row, models[model_key], rules["max_break_even"])
        first.setdefault(key, row)
        counts[decision["reason"]] += 1
        if decision["selected"] and quote["fair"] * row["decimal"] > 1:
            picked.setdefault(key, row)

    def settle(group):
        settled = []
        for row in group.values():
            result = results.get(row["result_key"])
            if result in ("won", "lost"):
                settled.append(dict(row, won=int(row["home"] == (result == "won"))))
        return dict(lab.metrics(settled), logged=len(group))

    return dict(passes_by_observation=counts, matched=settle(first), paper=settle(picked))


if __name__ == "__main__":
    print(
        json.dumps(
            compare(
                lab.signal_report.load_config(),
                lab.ledger(lab.signal_report.load_ledger()),
                line_shop.load(),
                history(),
            ),
            indent=2,
        )
    )
