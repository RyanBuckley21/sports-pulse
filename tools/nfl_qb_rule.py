"""What should the NFL score do when a starting quarterback is out?

    python3 -m tools.nfl_qb_rule CACHE_DIR      # fetches nflverse once, then offline

THE QUESTION (2026-12-22). When either club's last starter is Out or Doubtful,
nfl_signals.score_game drops off_epa for BOTH clubs, renormalises what is left
(turnovers and defence, 16% of the weight) to a full lean, then moves it 0.30
away from the club without its quarterback. So two weak signals carry the whole
base, and they can outweigh the penalty: on 2026-10-04 and 2026-11-09 the
shipped picks were WAS +170 and MIN +164, each WITHOUT ITS OWN quarterback.
Both lost. Two games prove nothing, and the 0.30 was copied from MLB's
scratched-starter rule and never measured here.

THE RULES, fixed before any result was seen:
  current      production (score_game itself, not a copy)
  no_own_qb    current, but never a pick on a club whose own QB is out
  skip         no pick in a QB-out game
  avg_offense  the club without its QB is given that week's league-average
               offence; every weight kept; the same 0.30
  keep_offense both clubs' offence kept as measured; the same 0.30
  fitted       keep_offense with the penalty FITTED on the training seasons
               (logistic: QB-out coefficient over lean coefficient), not searched

THE TEST, also fixed first. Train 2010-2017, test 2018 on. Only QB-out games
differ, so only they are scored.
  1. SCORE QUALITY. One logistic curve from lean to home-win chance is fitted
     on the training seasons' HEALTHY games; a score is a calibration claim, so
     a QB-out lean must mean what a healthy one means. Each rule's leans are put
     through that curve and compared with current's by log loss on the test
     seasons' QB-out games, paired, resampled by season-week. A scoring rule is
     adopted only if its interval is wholly below zero.
  2. THE VETO. no_own_qb is adopted only if own-QB-out picks win less often than
     their closing no-vig price says in BOTH periods and the pooled interval is
     wholly below zero.
ROI is reported at the closing price and decides nothing: passing on any bet
"gains" the vig, so a rule that merely bets less always looks better.

THE ANSWER (2026-12-22; 4,382 games 2010 to week 15 of 2026, 241 with a starter
out, 111 train and 130 test): NOTHING ADOPTED, production unchanged.
  1. Log loss minus current's on the test games: avg_offense -0.012
     [-0.053, +0.027], keep_offense -0.026 [-0.068, +0.018], fitted (penalty
     0.538) -0.024 [-0.070, +0.025]. All three were WORSE in training.
  2. Own-QB-out picks: train 5, 40.0% against 54.4% priced; test 7, 28.6%
     against 46.1%. Both short, as the live losses suggested, but pooled
     -16.2pp [-44.2, +14.9] on 12 picks. Under one a season: it cannot be
     settled from this history, and it can hardly matter to the record.
What does stand out is the test period's score itself: current's log loss on
QB-out games is 0.690, a coin's is 0.693, the closing price's 0.618. The score
says close to nothing when a starter is out. That is a caution about those
picks, not evidence for any of these replacements.

LIMITS. nflverse revises stats: the live WAS +170 pick (score 51) is under the
bar on today's data. A starter moved straight to injured reserve is not on the
weekly report, so he is not counted as out here or in production.
"""

import csv
import json
import math
import random
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

import nfl_signals
import nfl_winprob
import parlay_boost
import signal_core
import signal_report
from fetchers import nfl

SEASONS = range(2010, 2027)
FIRST_TEST = 2018
PENALTY = 0.30
RULES = ("current", "avg_offense", "keep_offense", "fitted")


def load(folder):
    """{file name: rows}, fetched once into `folder`."""
    urls = [nfl.NFLDATA_SCHEDULES_URL] + [f(s) for s in SEASONS for f in (nfl._team_stats_url, nfl._injuries_url)]

    def one(url):
        path = folder / url.split("/")[-1]
        if not path.exists():
            response = requests.get(url, timeout=90)
            response.raise_for_status()
            path.write_bytes(response.content)
        with path.open(encoding="utf-8-sig") as fh:
            return url, list(csv.DictReader(fh))

    with ThreadPoolExecutor(6) as pool:
        return dict(pool.map(one, urls))


def lean(config, inputs, sig_weights, shift):
    """The unrounded lean toward home: signal_core's own steps, then `shift`."""
    cfg = config["betting_signals"]["nfl"]
    weights = cfg["bet_types"]["moneyline"]
    sig = nfl_signals._apply_fallback_tiers(
        nfl_signals._base_signals(inputs, cfg["scales"], cfg.get("home_field")), weights)
    used = {k: v for k, v in weights.items() if k in sig_weights}
    base, _, _ = signal_core.raw_lean({k: sig[k] for k in used}, used)
    return max(-1.0, min(1.0, (base or 0.0) + shift))


def games(data, config):
    """One row per decided, two-way-priced regular-season game, point in time."""
    schedule = data[nfl.NFLDATA_SCHEDULES_URL]
    every = set(config["betting_signals"]["nfl"]["bet_types"]["moneyline"])
    out = []
    for season in SEASONS:
        sched = [g for g in schedule if g["season"] == str(season) and g["game_type"] == "REG"]
        stats, injuries = data[nfl._team_stats_url(season)], data[nfl._injuries_url(season)]
        prior = nfl.build_prior_season_margin([g for g in schedule if g["season"] == str(season - 1)])
        weekly = {}
        for g in sched:
            hs, as_ = nfl._num(g["home_score"]), nfl._num(g["away_score"])
            pair = parlay_boost.no_vig(g["home_moneyline"], g["away_moneyline"])
            if hs is None or as_ is None or hs == as_ or not pair:
                continue
            week, home, away = int(g["week"]), g["home_team"], g["away_team"]
            if week not in weekly:
                weekly[week] = (nfl.build_team_form(stats, week), nfl.build_scoring_margins(sched, week),
                                nfl.build_scoring_margins(sched, week, min_games=nfl.SEASON_MARGIN_MIN_GAMES),
                                [r for r in injuries if str(r.get("week")) == str(week)])
            form, margins, season_margin, report = weekly[week]
            f = {s: form.get(t, {}) for s, t in (("home", home), ("away", away))}
            out_side = {s: nfl.qb_out(report, nfl.get_starting_qb(sched, t, week)[0], week)
                        for s, t in (("home", home), ("away", away))}
            inp = nfl_signals.build_inputs(
                away, home, f["away"].get("off_epa"), f["home"].get("off_epa"),
                f["away"].get("def_epa_allowed"), f["home"].get("def_epa_allowed"),
                f["away"].get("turnover_diff"), f["home"].get("turnover_diff"),
                margins.get(away), margins.get(home), nfl._num(g["away_rest"]), nfl._num(g["home_rest"]),
                season_margin.get(away), season_margin.get(home), prior.get(away), prior.get(home),
                neutral_site=(g.get("location") or "Home") != "Home")
            qb = out_side["away"] - out_side["home"]          # +1 favours home
            any_out = out_side["away"] or out_side["home"]
            avg = [t["off_epa"] for t in form.values() if t.get("off_epa") is not None]
            fixed = dict(inp)
            for s in ("home", "away"):
                if out_side[s] and avg:
                    fixed[s + "_off_epa"] = sum(avg) / len(avg)
            live = nfl_signals.score_game(config, "nfl", inp, {k + "_qb_out": v for k, v in out_side.items()})["moneyline"]
            row = dict(season=season, week=week, home=home, away=away, won=int(hs > as_), fair=pair[0],
                       qb=qb, any_out=any_out, out=out_side, live=live,
                       dec={"home": parlay_boost.american_to_decimal(g["home_moneyline"]),
                            "away": parlay_boost.american_to_decimal(g["away_moneyline"])},
                       lean=dict(current=lean(config, inp, every - {"off_epa"} if any_out else every, PENALTY * qb),
                                 avg_offense=lean(config, fixed, every, PENALTY * qb),
                                 keep_offense=lean(config, inp, every, PENALTY * qb),
                                 base=lean(config, inp, every, 0.0)))
            # The copy must BE production, or nothing below is about production.
            if any_out:
                assert signal_core.round_half_up(100 * abs(row["lean"]["current"])) == live["score"], (row, live)
            out.append(row)
    return out


def logistic(xs, ys):
    """Plain logistic regression by Newton's method; xs rows include the 1."""
    beta = [0.0] * len(xs[0])
    for _ in range(25):
        grad = [0.0] * len(beta)
        info = [[1e-9 * (i == j) for j in range(len(beta))] for i in range(len(beta))]
        for x, y in zip(xs, ys):
            p = nfl_winprob._sigmoid(sum(a * b for a, b in zip(x, beta)))
            for i, a in enumerate(x):
                grad[i] += a * (y - p)
                for j, b in enumerate(x):
                    info[i][j] += p * (1 - p) * a * b
        step = nfl_winprob._solve(info, grad)
        beta = [b + s for b, s in zip(beta, step)]
        if max(map(abs, step)) < 1e-9:
            break
    return beta


def interval(rows, value, iters=4000, seed=17):
    """(mean, low, high), whole season-weeks resampled."""
    weeks = defaultdict(lambda: [0, 0.0])
    for r in rows:
        weeks[r["season"], r["week"]][0] += 1
        weeks[r["season"], r["week"]][1] += value(r)
    groups, rng, means = list(weeks.values()), random.Random(seed), []
    for _ in range(iters):
        pick = [groups[rng.randrange(len(groups))] for _ in groups]
        means.append(sum(p[1] for p in pick) / sum(p[0] for p in pick))
    means.sort()
    return sum(map(value, rows)) / len(rows), means[int(.025 * iters)], means[int(.975 * iters)]


def fmt(t, scale=100.0, digits=1, unit="pp"):
    return "{:+.{d}f}{u} [{:+.{d}f}, {:+.{d}f}]".format(*(scale * v for v in t), d=digits, u=unit)


def bets(rows, rule, config, veto=False):
    """The picks a rule makes on these games: side, price, result."""
    cfg = config["betting_signals"]["nfl"]
    out = []
    for r in rows:
        if rule == "live":
            if r["live"]["side"] not in (r["home"], r["away"]):
                continue
            home = r["live"]["side"] == r["home"]
        else:
            if signal_core.round_half_up(100 * abs(r["lean"][rule])) < cfg["standout_threshold"]:
                continue
            home = r["lean"][rule] >= 0
        side = "home" if home else "away"
        if 1 / r["dec"][side] > cfg["max_break_even"] or (veto and r["out"][side]):
            continue
        won = r["won"] if home else 1 - r["won"]
        out.append(dict(r, own_out=r["out"][side], hit=won, p=r["fair"] if home else 1 - r["fair"],
                        pnl=r["dec"][side] - 1 if won else -1.0))
    return out


def line(name, picks):
    if len(picks) < 2:
        return "  {:30} {} picks".format(name, len(picks))
    n = len(picks)
    return "  {:30} {:4} picks  won {:.1%} vs {:.1%} priced  gap {}  ROI {}".format(
        name, n, sum(p["hit"] for p in picks) / n, sum(p["p"] for p in picks) / n,
        fmt(interval(picks, lambda p: p["hit"] - p["p"])), fmt(interval(picks, lambda p: p["pnl"]), unit="%"))


def main(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    config = signal_report.load_config()
    rows = games(load(folder), config)
    train = [r for r in rows if r["season"] < FIRST_TEST]
    test = [r for r in rows if r["season"] >= FIRST_TEST]
    healthy = [r for r in train if not r["any_out"]]
    curve = logistic([[1.0, r["lean"]["base"]] for r in healthy], [r["won"] for r in healthy])
    b = logistic([[1.0, r["lean"]["base"], float(r["qb"])] for r in train], [r["won"] for r in train])
    fitted = b[2] / b[1]
    for r in rows:
        r["lean"]["fitted"] = max(-1.0, min(1.0, r["lean"]["base"] + fitted * r["qb"]))
    print("{} games, {} with a starting QB out ({} train, {} test); one-sided {}".format(
        len(rows), sum(r["any_out"] for r in rows), sum(r["any_out"] for r in train),
        sum(r["any_out"] for r in test), sum(r["qb"] != 0 for r in rows)))
    print("healthy curve: logit = {:+.3f} {:+.3f} x lean; fitted penalty {:.3f} (production {:.2f})".format(
        *curve, fitted, PENALTY))

    def loss(r, rule):
        p = nfl_winprob._sigmoid(curve[0] + curve[1] * r["lean"][rule])
        return nfl_winprob.log_loss(p, r["won"])

    print("\n1. SCORE QUALITY: log loss on QB-out games, minus current's (below zero is better)")
    for label, part in (("train", train), ("TEST", test)):
        part = [r for r in part if r["any_out"]]
        print("  {} n={}  current {:.4f}  closing price {:.4f}  a coin {:.4f}".format(
            label, len(part), sum(loss(r, "current") for r in part) / len(part),
            sum(nfl_winprob.log_loss(r["fair"], r["won"]) for r in part) / len(part), math.log(2)))
        for rule in RULES[1:]:
            print("    {:14} {}".format(rule, fmt(interval(part, lambda r: loss(r, rule) - loss(r, "current")), 1, 4, "")))

    print("\n2. THE VETO: current's picks in QB-out games, by whose QB is out")
    for label, part in (("train", train), ("TEST", test), ("all", rows)):
        out = bets([r for r in part if r["any_out"]], "current", config)
        print(line(label + ": own QB out", [p for p in out if p["own_out"]]))
        print(line(label + ": only the opponent's", [p for p in out if not p["own_out"]]))

    print("\nPICKS each rule makes in QB-out games (report only)")
    for label, part in (("train", train), ("TEST", test)):
        part = [r for r in part if r["any_out"]]
        for rule in RULES:
            print(line(label + ": " + rule, bets(part, rule, config)))
        print(line(label + ": no_own_qb", bets(part, "current", config, veto=True)))
    print(line("healthy games, for scale (test)", bets([r for r in test if not r["any_out"]], "live", config)))
    return rows


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
