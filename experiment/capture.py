"""Write down every prediction for today's games, before they start.

    python3 -m experiment.capture --out DIR --slot morning
    python3 -m experiment.capture --out DIR --slot morning --pilot   # a trial run, never analysed

One row per game per slot in predictions.jsonl, written once and never edited.
A row holds every model's chance, the market's at that moment, what was known
about injuries, the inputs, what each selection rule would do with the game and
why. Results live in another file (experiment.settle) so nothing that happens
later can reach a prediction.

WHO GETS A ROW: every game on today's Eastern date that has not started, picked
or not, priced or not. A game we were too late for is counted in the run row
(`started`), because a missed game is a hole in the record, not an absence of
one."""

import argparse
import datetime
import json
import os
import subprocess
import sys

import yaml

import espn_odds
import line_shop
import parlay_boost
import slate_clock
from collect import run as collector
from collect import sources, store
from experiment import feeds, model, seasons

EXPERIMENT = "2026-12"
SCHEMA = 3                           # 2 adds `live` (2026-12-22, before the first counted row); 3, the season's version
SLOTS = ("morning", "late")
# When each slot may be written, UTC. GitHub starts jobs late and twice
# (CLAUDE.md, "Lessons"), so a run asks the clock which slot it is, never which
# cron line sent it. Outside a window it predicts nothing.
WINDOWS = {"morning": (datetime.time(12, 45), datetime.time(16, 30)),
           "late": (datetime.time(21, 0), datetime.time(23, 30))}
FILE = "predictions.jsonl"
RUNS = "experiment_runs.jsonl"
PRIMARY = "0.3"                      # the coverage every rule is judged at first
INJURY_MAX_AGE_HOURS = 30
CONSENSUS_MAX_AGE_HOURS = 30
STRATEGIES = ("market", "independent", "calibrated", "signal_score", "lower_bound",
              "least_spread", "combined")


def clip(p):
    return min(max(p, 1e-6), 1 - 1e-6)


# ------------------------------------------------------------------ prices

def decision_price(quote, seen_at):
    """The moneylines on offer now, with their break-evens, or None."""
    if not quote or quote.get("moneyline_off"):
        return None
    fair = parlay_boost.no_vig(quote.get("home_ml"), quote.get("away_ml"))
    if fair is None:
        return None
    return {"home": int(quote["home_ml"]), "away": int(quote["away_ml"]), "provider": quote.get("provider"),
            "seen_at": seen_at, "fair_home": round(fair[0], 6),
            "break_even_home": round(espn_odds.break_even(quote["home_ml"]), 6),
            "break_even_away": round(espn_odds.break_even(quote["away_ml"]), 6)}


def consensus(snapshot, now):
    """The mean no-vig chance across the books in this morning's paid snapshot
    (already bought by the site; nothing is spent here), or None when there is
    none from the last day. Its own time is kept: it is older than the price
    above, and the two are never mixed."""
    if not snapshot:
        return None
    age = now - store.instant(snapshot["captured_at"])
    if not datetime.timedelta(0) <= age <= datetime.timedelta(hours=CONSENSUS_MAX_AGE_HOURS):
        return None
    fair = [f[0] for f in (parlay_boost.no_vig(b.get("home"), b.get("away"))
                           for b in snapshot["prices"].values()) if f]
    if not fair:
        return None
    return {"fair_home": round(sum(fair) / len(fair), 6), "books": len(fair), "seen_at": snapshot["captured_at"]}


# ------------------------------------------------------------- what is known

def availability(folder, sport, home, away, now):
    """Who each club has listed right now, from the collected facts, or None
    where the source has not answered lately. None is UNKNOWN. An empty list
    means the source answered and lists nobody."""
    if sport == "cfb":
        return None                              # no free source holds this
    known = store.known_at(store.read(os.path.join(folder, "injuries.jsonl")),
                           store.read(os.path.join(folder, store.RUNS)),
                           "espn_injuries", sport, now, INJURY_MAX_AGE_HOURS)
    if known is None:
        return None
    out = {}
    for side, club in (("home", home), ("away", away)):
        out[side] = sorted([f["player"], f["position"], f["status"], f["source_time"], key.split("|")[-1]]
                           for key, f in known.items() if ALIAS.get(f["team"], f["team"]) == club)
    return out


# ESPN's name for a club where nflverse's differs.
ALIAS = {"WSH": "WAS", "LAR": "LA"}


# --------------------------------------------------------------- selections

def convictions(sport, models, played, signal, home, price, selection):
    """{rule: (side, conviction)}. `side` is None when the rule has nothing to
    say about this game. Every constant comes from the frozen file."""
    out = dict.fromkeys(STRATEGIES, (None, None))
    ens = models.get(sport + "_ensemble") or {}

    def side(z):
        return "home" if z > 0 else "away"
    lm = model.logit(clip(price["fair_home"])) if price else None
    if lm is not None:
        out["market"] = (side(lm), abs(lm))
    if ens.get("prob") is not None:
        z, spread = model.logit(clip(ens["prob"])), ens["spread"]
        c = selection["calibration"]
        cal = z * (c["all"] + (c["early"] if played < c["early_games"] else 0.0))
        out["independent"] = (side(z), abs(z))
        out["calibrated"] = (side(cal), abs(cal))
        out["lower_bound"] = (side(z), abs(z) - spread)
        out["least_spread"] = (side(z), -spread)
        if lm is not None:
            w = selection["combined"]
            both = w["market"] * lm + w["ensemble"] * z
            out["combined"] = (side(both), abs(both))
    if signal and signal.get("side") and signal.get("score") is not None:
        s = {home: "home"}.get(signal["side"]) or ("away" if signal["side"] != "No clear lean" else None)
        out["signal_score"] = (s, float(signal["score"]) if s else None)
    return out


def select(rules, thresholds, why_not):
    """What each rule does with the game: its side, how strongly, the tightest
    coverage it makes, and the reason in words."""
    out = {}
    for name, (side, strength) in rules.items():
        cuts = thresholds.get(name) or {}
        made = [c for c in sorted(cuts, key=float) if strength is not None and strength >= cuts[c]]
        if side is None:
            reason = "no side"
        elif why_not:
            reason = "held out: " + "; ".join(why_not)
        else:
            reason = "{} the {:.0%} cut: {:.3f} against {:.3f}".format(
                "makes" if PRIMARY in made else "misses", float(PRIMARY), strength, cuts[PRIMARY])
        out[name] = {"side": side, "strength": None if strength is None else round(strength, 6),
                     "coverages": [] if why_not else made, "reason": reason}
    return out


def production_probability(signal, home, selection):
    """The site's 0-100 Signal Score turned into a chance by a curve fitted on
    earlier seasons. It is OUR reading of the score, not a number the site
    shows. None when the score has no side."""
    if not signal or signal.get("score") is None or signal.get("side") in (None, "No clear lean"):
        return None
    c = selection["production_calibration"]
    score = signal["score"] if signal["side"] == home else -signal["score"]
    return model.sigmoid(c["per_point"] * score + c["home"])


def published(live, sport, day, fact, selection, now):
    """What the site itself was showing for this game when the row was written,
    with the version that made it. Kept apart from `models`: it is a benchmark
    that moves (main refits its NFL weights every week), the frozen
    "production" is one that does not, and neither chooses anything here."""
    if "error" in live:
        return {"missing": live["error"]}
    out = {"built_at": live["built_at"], "config": live["config"]}
    if sport == "nfl":
        out["nfl_winprob"] = live["nfl_winprob"]
    g = live["games"].get((sport, day, fact["away"], fact["home"]))
    if g is None:
        return dict(out, missing="not on the page")
    score = (g.get("betting_signals") or {}).get("moneyline")
    chance, basis = (g.get("win_prob") or {}).get("home"), "the site's win model"
    if chance is None:
        chance, basis = production_probability(score, fact["home"], selection), "Signal Score, read through a fitted curve"
    held = (g.get("no_bet") or {}).get("reason")
    return dict(out, prob=None if chance is None else round(chance, 6), basis=basis,
                fitted_at=(g.get("win_prob") or {}).get("fitted_at"),
                signal=None if not score else {"side": score.get("side"), "score": score.get("score")},
                pick=(g.get("best_angle") or {}).get("side"), held=held,
                reduced=(g.get("reliability") or {}).get("why"))


def prediction(sport, event, fact, quote, snapshot, avail, selection, now, stamp, live=None):
    """One row. Pure: everything it says is in its arguments."""
    price = decision_price(quote, store.stamp(now))
    models = {k: dict(v, prob=round(v["prob"], 6)) for k, v in fact["models"].items()}
    for v in models.values():
        if "spread" in v:
            v.update(spread=round(v["spread"], 6), members=[round(m, 6) for m in v["members"]])
    signal, home = fact["production"].get("signal"), fact["home"]
    direct = fact["production"].get("prob")
    if direct is not None:
        models["production"] = {"prob": round(direct, 6), "basis": "the site's win model"}
    curve = production_probability(signal, home, selection)
    if curve is not None:
        models["production_score"] = {"prob": round(curve, 6), "basis": "Signal Score, read through a fitted curve"}
    why_not = ([] if price else ["no two-sided moneyline"]) + list(fact["missing"])
    return dict(stamp, version=dict(stamp["version"], **fact["version"]), type="prediction", key="{}|{}|{}".format(sport, event["id"], stamp["slot"]),
                predicted_at=store.stamp(now), sport=sport, id=event["id"], start=event["start"],
                slate_date=event["slate_date"], home=home, away=fact["away"], neutral=event["neutral"],
                phase=fact["phase"], games=fact["games"], models=models, signal=signal,
                market={"decision": price, "consensus": consensus(snapshot, now)},
                availability=avail, what_if=fact.get("what_if"), starters=fact["production"].get("starters"),
                notes=fact["production"].get("notes"), live=live,
                inputs={k: (round(v, 5) if isinstance(v, float) else v) for k, v in fact["features"].items()},
                eligible=not why_not, why_not=why_not,
                rules=select(convictions(sport, models, fact["games"], signal, home, price, selection),
                             selection["thresholds"], why_not))


# --------------------------------------------------------------------- run

def slot_at(now):
    """The slot whose window `now` falls in, or None."""
    t = now.astimezone(store.UTC).time()
    return next((s for s, (first, last) in WINDOWS.items() if first <= t < last), None)


digest = seasons.file_digest


def version():
    """The code and the site's settings behind a row. The season's version and its
    frozen numbers are added from the build itself (feeds.facts)."""
    try:
        code = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True,
                              cwd=os.path.dirname(feeds.HERE)).stdout.strip()[:12]
    except (OSError, subprocess.CalledProcessError):
        code = None
    return {"code": code, "method": seasons.method(), "config": digest(os.path.join(seasons.ROOT, "config.yaml"))}


def upcoming(events, day):
    """([game], [ids already started]) among `events` on Eastern date `day`."""
    todo, started = [], []
    for e in events:
        start = store.instant(e["date"])
        if slate_clock.eastern_date(start) != day:
            continue
        game = {"id": str(e["id"]), "start": store.stamp(start), "slate_date": day,
                "neutral": bool(e["competitions"][0].get("neutralSite")), "at": start}
        state = ((e.get("status") or {}).get("type") or {}).get("state")
        (todo if state == "pre" else started).append(game)
    return todo, started


def capture(out, slot, pilot=False, config=None, clock=None, feed=None, sports=None):
    """Runs every sport. One sport failing costs that sport a run row that says
    so, and nothing else."""
    clock = clock or (lambda: datetime.datetime.now(store.UTC))
    feed = feed or feeds
    session, path = feed.session(), os.path.join(out, FILE)
    c = collector.Collector(out, clock(), session)
    day, runs = slate_clock.eastern_date(clock()), []
    try:
        live = feed.live_site(session)
    except Exception as exc:  # noqa: BLE001 -- a benchmark, not an input
        live = {"error": "{}: {}".format(type(exc).__name__, exc)[:160]}
    for sport, build in feed.SPORTS.items():
        if sports and sport not in sports:
            continue
        run = {"type": "run", "at": store.stamp(clock()), "sport": sport, "slot": slot, "pilot": pilot,
               "slate_date": day}
        try:
            if upcoming(c.events(sport, [day]), day)[0]:
                known = build(session, config, day)
            else:
                known = {}
            try:
                snaps = line_shop.latest_snapshots(feed.line_prices(session))
            except Exception as exc:  # noqa: BLE001 -- a benchmark, not an input
                snaps = {}
                run["consensus_error"] = str(exc)[:160]
            # The board is read again LAST, so the price and the clock belong
            # together, and a game that began meanwhile is not predicted.
            events = c.events(sport, [day])
            quotes, now = sources.odds(events), clock()
            todo, started = upcoming(events, day)
            have = {r["key"] for r in store.read(path)}
            # Only on a day with games: a season nobody has approved yet is no
            # failure in August. Its first game day is.
            selection = feed.frozen(sport, seasons.season_of(sport, day))["selection"] if todo else None
            stamp = {"schema": SCHEMA, "experiment": EXPERIMENT, "slot": slot, "pilot": pilot,
                     "version": version()}
            rows, unknown = [], []
            for game in todo:
                if "{}|{}|{}".format(sport, game["id"], slot) in have or game["at"] <= now:
                    continue
                fact = known.get(game["id"])
                if fact is None:
                    unknown.append(game["id"])
                    continue
                rows.append(prediction(sport, game, fact, quotes.get(game["id"]), snaps.get((sport, game["id"])),
                                       availability(out, sport, fact["home"], fact["away"], now),
                                       selection, now, stamp, published(live, sport, day, fact, selection, now)))
            store.append(path, rows)
            # Written all the same: a row is the evidence. The verdict is what stops.
            strange = seasons.doubts(rows)
            if strange:
                run["unapproved"] = strange
                print("::warning title=Forward test version::{}: {}".format(sport, "; ".join(strange)))
            run.update(ok=True, games=len(todo) + len(started), written=len(rows),
                       started=[g["id"] for g in started if "{}|{}|{}".format(sport, g["id"], slot) not in have],
                       unknown=unknown, eligible=sum(r["eligible"] for r in rows),
                       live=live.get("error") or live["built_at"],
                       on_page=sum((r["live"] or {}).get("prob") is not None for r in rows))
        except Exception as exc:  # noqa: BLE001 -- one sport must not cost the others
            run.update(ok=False, error="{}: {}".format(type(exc).__name__, exc)[:240])
        runs.append(run)
        print("experiment: {}".format(json.dumps(run)))
    store.append(os.path.join(out, RUNS), runs)
    return runs


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--slot", required=True, choices=SLOTS + ("auto",), help="auto: whichever window it is now, or none")
    p.add_argument("--pilot", action="store_true", help="a trial: logged, marked, and never analysed")
    p.add_argument("--sports", nargs="*", choices=sorted(feeds.SPORTS))
    args = p.parse_args(argv)
    with open(os.path.join(os.path.dirname(feeds.HERE), "config.yaml"), encoding="utf-8") as fh:
        config = yaml.safe_load(fh)
    slot = slot_at(datetime.datetime.now(store.UTC)) if args.slot == "auto" else args.slot
    if slot is None:
        print("experiment: outside both windows, nothing predicted")
        return 0
    runs = capture(args.out, slot, args.pilot, config, sports=args.sports)
    return 0 if all(r["ok"] for r in runs) else 1


if __name__ == "__main__":
    sys.exit(main())
