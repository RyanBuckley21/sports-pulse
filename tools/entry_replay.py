"""Compare models at actual archived quotes, independently of subsequent ledger selection."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

import betting_signals
import cfb_challenger
from roi_lab import instant, metrics, sample, signal_report
from tools.nba_shadow_report import paired_ci

ET = ZoneInfo("America/New_York")


def grades(arms, quotes, cap=1, audit=None):
    """Each arm can pass. Quote and outcome match for any picked side."""
    results = defaultdict(list)
    counts = defaultdict(int)
    for key, options in arms.items():
        for label, side in options.items():
            counts[label] += int(bool(side))
            if key not in quotes or not side:
                continue
            q, home_win, day = quotes[key]
            assert side in (q["home"], q["away"])
            is_home = side == q["home"]
            prices = [q["price"][s + "_ml"] for s in ("home", "away")]
            row = sample(
                q["sport"],
                key,
                day,
                side,
                0,
                prices[int(not is_home)],
                prices[int(is_home)],
                won=int(is_home == home_win),
            )
            if row and 1 / row["decimal"] <= cap:
                results[label].append(row)
                if audit is not None:
                    audit.setdefault(key, {})[label] = dict(
                        row, matchup=q["away"] + " @ " + q["home"], at=q["at"]
                    )
    reference = "archived" if "archived" in counts else "current"
    out = {}
    for label in counts:
        groups = defaultdict(lambda: [0, 0, 0, 0])
        for offset, arm in ((0, label), (2, reference)):
            for r in results[arm]:
                d = instant(r["date"] + "T00:00:00Z").date()
                key = d.isocalendar()[:2] if r["sport"] == "cfb" else d
                groups[key][offset] += 1
                groups[key][offset + 1] += r["decimal"] * r["won"] - 1
        ci = paired_ci(list(groups.values())) if len(groups) > 1 and label != reference else None
        out[label] = dict(metrics(results[label]), paired_delta_ci=ci)
    return out


def cfb(config, rows, folder, first, audit=None):
    cfg = config["betting_signals"]["cfb"]
    schedule = {r["game_id"]: r for r in csv.DictReader((folder / "2026.csv").open())}
    offers = {}
    for q in rows:
        if q["sport"] != "cfb" or q["id"] not in schedule:
            continue
        g = schedule[q["id"]]
        at, start = instant(q["at"]), instant(g["start_date"])
        if (
            g["season_type"] != "regular"
            or g["completed"] != "TRUE"
            or at >= start
            or at.astimezone(ET).date() != start.astimezone(ET).date()
            or g["home_points"] == g["away_points"]
        ):
            continue
        if not first or q["id"] not in offers:
            offers[q["id"]] = (
                q,
                int(g["home_points"]) > int(g["away_points"]),
                at.astimezone(ET).date().isoformat(),
            )
    models, cache = {}, {}
    for key, (q, _, day) in offers.items():
        g = schedule[key]
        cut = int(g["week"]), day
        if cut not in cache:
            cache[cut] = cfb_challenger.ratings(schedule.values(), *cut)
        pick = cfb_challenger.pick(config, g, cache[cut], q["away"], q["home"])
        side = pick and pick["side"]
        signal = q["signal"] or {}
        base = signal.get("side") if signal.get("score", 0) >= cfg["standout_threshold"] else None
        if base not in (q["away"], q["home"]):
            base = None
        models[key] = dict(archived=base, schedule=side, agree=side if side == base else None)
    return dict(games=len(offers), **grades(models, offers, cfg["max_break_even"], audit))


def mlb(config, rows, audit=None):
    def read(name):
        return {
            str(g["gamePk"]): g
            for g in map(
                json.loads, Path("data/training/mlb_" + name + ".jsonl").read_text().splitlines()
            )
        }

    features, outcomes = read("features"), read("outcomes")
    archive = json.loads(Path("data/mlb_replay_2026.json").read_text())
    f5 = dict(picks=0, wins=0, pushes=0)
    prior_runs = defaultdict(list)
    for gid, obs in outcomes.items():
        if gid in archive and obs.get("total_runs") is not None:
            prior_runs[archive[gid]["venue"]].append((instant(obs["resolved_at"]), obs["total_runs"]))
    quotes, arms, accuracy = {}, {}, defaultdict(lambda: [0, 0])
    for q in rows:
        k = q["id"]
        if q["sport"] != "mlb" or k not in features or outcomes.get(k, {}).get("home_win") is None:
            continue
        f = features[k]
        if instant(f["captured_at"]) <= instant(q["at"]) < instant(f["start_utc"]):
            quotes.setdefault(k, (q, outcomes[k]["home_win"], f["date"]))
    for k, f in features.items():
        game = outcomes.get(k, {})
        if (
            game.get("home_win") is None
            or f["date"] != game["date"]
            or not f.get("start_utc")
            or instant(f["captured_at"]) >= instant(f["start_utc"])
        ):
            continue
        values = f["features"]
        availability = f["availability"]

        def pick(data, market="moneyline"):
            m = betting_signals.score_game(config, "mlb", data, availability)[market]
            if m["score"] >= config["betting_signals"]["mlb"]["standout_threshold"] and m["side"] in (
                values["home_abbr"],
                values["away_abbr"],
            ):
                return m["side"]

        base = pick(values)
        arms[k] = {"current": base}
        archived = archive.get(k, {})
        first = pick(values, "first_five_moneyline")
        if (
            first
            and archived
            and archived["date"] == f["date"]
            and archived["home_f5"] + archived["away_f5"] == game.get("f5_total_runs")
        ):
            diff = archived["home_f5"] - archived["away_f5"]
            f5["picks"] += 1
            f5["pushes"] += int(not diff)
            f5["wins"] += int(bool(diff) and (diff > 0) == (first == values["home_abbr"]))
        arms[k]["f5_agree"] = base if base == first else None
        if archived and archived["date"] == f["date"]:
            # One conservative pass rule for high-scoring venues. Regress to
            # nine combined runs with twenty games of prior weight.
            cutoff = instant(f["captured_at"])
            runs = [v for at, v in prior_runs[archived["venue"]] if at < cutoff]
            arms[k]["park"] = base if (sum(runs) + 180) / (len(runs) + 20) <= 10 else None
            side = "home" if base == values["home_abbr"] else "away"
            if "home_relief" in archived and "away_relief" in archived:
                arms[k]["workload"] = base if archived[side + "_relief"] < 180 else None
        for label, field in (("no_bullpen", "bullpen"), ("no_starter", "starter_era")):
            arms[k][label] = pick(dict(values, **{s + "_" + field: None for s in ("home", "away")}))
        arms[k]["complete"] = (
            base
            if not any(availability.values())
            and all(
                values.get(s + "_" + v) is not None
                for v in ("ops", "bullpen", "starter_era")
                for s in ("home", "away")
            )
            else None
        )
        for label, side in arms[k].items():
            if side:
                accuracy[label][0] += 1
                accuracy[label][1] += (side == values["home_abbr"]) == game["home_win"]
    return dict(
        games=len(arms),
        f5=f5,
        workload_coverage=sum("workload" in arms[k] for k in quotes if k in arms),
        picks_wins=accuracy,
        quoted=len(quotes),
        priced=grades(arms, quotes, audit=audit),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("quotes", type=Path)
    p.add_argument("schedules", type=Path)
    args = p.parse_args()
    cfg = signal_report.load_config()
    rows = sorted(map(json.loads, args.quotes.read_text().splitlines()), key=lambda q: q["at"])
    print(
        json.dumps(
            dict(
                cfb_first=cfb(cfg, rows, args.schedules, True),
                cfb_last=cfb(cfg, rows, args.schedules, False),
                mlb=mlb(cfg, rows),
            ),
            indent=2,
        )
    )
