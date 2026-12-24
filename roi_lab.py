"""Offline moneyline replay and append-only paper decisions. No accounts or orders."""

import argparse
import json
import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import context_signals
import espn_odds
import line_shop
import nfl_winprob
import signal_report
import slate_clock
from tools import paper_tracking

LOG = Path("data/paper_decisions.jsonl")
VERSION = "market-offset-v1"
MIN_HISTORY = 40
BUFFER = 0.03
ACTIVE = ("nfl", "cfb", "nba")


def instant(s):
    if not s:
        return None
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return dt if dt.tzinfo else None


def sample(sport, gid, day, side, score, price, other, flags=(), **fields):
    d, opp = map(espn_odds.american_to_decimal, (price, other))
    if not d or not opp or min(d, opp) <= 1:
        return None
    return dict(
        sport=sport,
        id=str(gid),
        date=day,
        side=side,
        score=score,
        price=price,
        other=other,
        flags=flags or [],
        decimal=d,
        fair=opp / (d + opp),
        **fields,
    )


def ledger(rows):
    """Only settled two-sided moneylines. A push has no binary label."""
    out = []
    for group in signal_report.latest_run_rows(rows).values():
        for r in group:
            if (
                r.get("sport") not in ACTIVE
                or r.get("bet_type") != "moneyline"
                or r.get("verdict") not in ("HIT", "MISS", "PUSH")
                or not r.get("price")
            ):
                continue
            odds = r.get("odds") or {}
            key = "away_ml" if r["side"] == r["home"] else "home_ml"
            row = sample(
                r["sport"],
                r["gamePk"],
                r["date"],
                r["side"],
                r["score"],
                r["price"],
                odds.get(key),
                r.get("flags"),
                run=r["run_id"],
                won={"HIT": 1, "MISS": 0, "PUSH": None}[r["verdict"]],
                matchup=r["away"] + " @ " + r["home"],
                captured=odds.get("captured_at"),
                phase=r.get("season_phase") or "regular",
            )
            if row:
                out.append(row)
    return sorted(out, key=lambda r: (r["date"], r["sport"], r["id"]))


def features(row):
    return (1.0, (row["score"] - 70) / 30, 4 * (row["fair"] - 0.7))


def probability(row, weights):
    p = row["fair"]
    z = math.log(p / (1 - p)) + sum(x * w for x, w in zip(features(row), weights))
    return 1 / (1 + math.exp(-z))


def fit(history):
    """Ridge logistic regression with fixed market log-odds offset."""
    beta = [0.0] * 3
    ridge = 12.0
    for _ in range(8):
        grad = [-ridge * b for b in beta]
        info = [[ridge * float(i == j) for j in range(3)] for i in range(3)]
        for row in history:
            p = probability(row, beta)
            x = features(row)
            for i in range(3):
                grad[i] += x[i] * (row["won"] - p)
                for j in range(3):
                    info[i][j] += p * (1 - p) * x[i] * x[j]
        step = nfl_winprob._solve(info, grad)
        beta = [b + s for b, s in zip(beta, step)]
        if max(map(abs, step)) < 1e-7:
            break
    return beta


def train(rows, sport, cutoff):
    # Require both an earlier game date and grading strictly before the decision.
    pool = [
        r
        for r in rows
        if r["sport"] == sport
        and r["won"] is not None
        and r["date"] < cutoff.date().isoformat()
        and instant(r["run"]) < cutoff
        and r["phase"] == "regular"
    ]
    return len(pool), fit(pool) if len(pool) >= MIN_HISTORY else [0.0] * 3


def decide(r, model, cap):
    n, beta = model
    p = probability(r, beta)
    ev = p * r["decimal"] - 1
    minimum = (1 + BUFFER) / p
    limit = math.ceil((minimum - 1) * 100 if minimum >= 2 else -100 / (minimum - 1))
    if -100 <= limit < 100:
        limit = 100
    reason = "Paper pick"
    if 1 / r["decimal"] > cap:
        reason = "Price cap"
    elif n < MIN_HISTORY:
        reason = "Collecting history"
    elif r["phase"] != "regular":
        reason = "Postseason"
    elif any(f.endswith("qb_out") for f in r["flags"]):
        reason = "QB uncertainty"
    elif ev < BUFFER:
        reason = "Below buffer"
    return dict(
        p=p, ev=ev, minimum=limit, reason=reason, n=n, beta=beta, selected=reason == "Paper pick"
    )


def replay(rows, config):
    models = {}
    for r in rows:
        # Lock coefficients at midnight UTC, before that day's slate.
        key = r["sport"], r["date"]
        cut = datetime.fromisoformat(r["date"]).replace(tzinfo=timezone.utc)
        if r.get("captured"):
            cut = min(cut, instant(r["captured"]))
        key += (cut,)
        if key not in models:
            models[key] = train(rows, r["sport"], cut)
        cap = config["betting_signals"][r["sport"]]["max_break_even"]
        yield dict(r, **decide(r, models[key], cap), baseline=1 / r["decimal"] <= cap)


def net(r):
    return 0 if r["won"] is None else r["decimal"] * r["won"] - 1


def metrics(rows):
    """Drawdown at the end of each slate, never based on arbitrary intra-day order."""
    pnl = peak = draw = 0.0
    days = defaultdict(float)
    for r in rows:
        days[r["date"]] += net(r)
    for day in sorted(days):
        pnl += days[day]
        peak = max(peak, pnl)
        draw = max(draw, peak - pnl)
    n = len(rows)
    return dict(
        n=n,
        wins=sum(r["won"] == 1 for r in rows),
        needed=round(sum(1 / r["decimal"] for r in rows) / n, 6) if n and all(r.get("decimal") for r in rows) else None,
        units=round(pnl, 4),
        roi=round(pnl / n, 6) if n else None,
        drawdown=round(draw, 4),
    )


def quote_gap(q, lean, odds, now):
    """Why this lean's price cannot be judged against the reference, or None.

    Three different answers that were all logged as "No fresh pair" until
    2026-12-22, which hid the commonest one: of the seven NBA and
    NFL leans at the 12-21 capture, four had a confirmed DraftKings-Pinnacle
    pair and were stopped because Pinnacle's own price was outside
    line_shop.EDGE_BAND."""
    if odds.get("moneyline_off"):
        return "Line pulled"
    if not q or instant(q["expires_at"]) <= now or q["draftkings"] != lean["american"]:
        return "No fresh pair"
    if not q["in_band"]:
        return "Outside reference range"
    return None


HELD = "Held back"


def held(r):
    """Whether the site held this game back when the row was written: a starter nobody
    could verify, or statistics that were missing. It was offered to nobody."""
    return (r.get("reason") or "").startswith(HELD)


def usable_quote(r):
    """A logged observation compare_forward can grade on: a DraftKings price
    for both sides, read within the last QUOTE_TTL and before the start, on a
    game that was not held back. `capture` stops at the first one of the day by
    THIS test, so a row that cannot be graded must never pass it: a held game's
    price did, and the quote after its starter was confirmed was not kept
    (found by the owner's reviewer, 2026-12-23)."""
    odds = r.get("odds") or {}
    at, captured = instant(r["at"]), instant(odds.get("captured_at"))
    return bool(
        captured
        and not held(r)
        and at - line_shop.QUOTE_TTL < captured <= at < instant(r["start"])
        and not odds.get("moneyline_off")
        and odds.get("home_ml")
        and odds.get("away_ml")
        and (odds.get("provider") or "").lower().replace(" ", "") == "draftkings"
    )


def paper(board, games, rows, config, now, reports=()):
    """Capture both quotes and all passes. No qualifying price without a fresh pair."""
    leans = {(l["sport"], str(l["id"])): l for l in board["straight"] + board["parlay"]}
    models = {}
    for g in games:
        sport, gid = g["sport"], str(g["id"])
        start = instant(g.get("start_utc"))
        if sport not in ACTIVE or not start or start <= now:
            continue
        l = leans.get((sport, gid))
        out = dict(
            sport=sport,
            id=gid,
            start=g["start_utc"],
            version=VERSION,
            at=now.isoformat(),
            home=g["home"]["abbr"],
            away=g["away"]["abbr"],
            selected=False,
            reason=HELD + ": " + "; ".join(g["reliability"]["why"]) if g.get("reliability")
            else "No priced lean",
            challengers=g.get("challengers"),
            matchup=g["away"]["abbr"] + " @ " + g["home"]["abbr"],
            odds=g.get("odds"),
            signal=(g.get("betting_signals") or {}).get("moneyline"),
            phase=g.get("season_phase"),
            cap=config["betting_signals"][sport]["max_break_even"],
            threshold=config["betting_signals"][sport]["standout_threshold"],
        )
        if l:
            context = context_signals.snapshot(reports, sport, gid, out["home"], out["away"], now, start)
            # Keep provenance without copying a full news record into public output.
            out["context_at"] = context["captured_at"] if context else None
            out["warnings"] = context_signals.warnings(context, l["side"])
            out.update(
                side=l["side"],
                price=l["american"],
                score=l["score"],
                quote=l.get("shop"),
                reason="No fresh pair",
            )
            q = l.get("shop")
            odds = g.get("odds") or {}
            gap = quote_gap(q, l, odds, now)
            if gap:
                out["reason"] = gap
            else:
                other = odds.get("away_ml" if l["at_home"] else "home_ml")
                row = sample(
                    sport,
                    gid,
                    slate_clock.eastern_date(start),
                    l["side"],
                    l["score"],
                    l["american"],
                    other,
                    l.get("flags"),
                    phase=g.get("season_phase") or "unknown",
                )
                if row:
                    if sport not in models:
                        models[sport] = train(rows, sport, now)
                    out.update(row)
                    out.update(decide(row, models[sport], l["max_break_even"]))
                    if out["selected"] and q["fair"] * row["decimal"] <= 1:
                        out.update(selected=False, reason="Reference disagrees")
        yield out


def capture(data, config, history, snapshots, now, path=LOG):
    board = data["insights"]["bets"]
    line_shop.attach(board, snapshots, config, now)
    old = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
    seen = {(r["version"], r["sport"], r["id"], r["at"]) for r in old}
    picked = {(r["version"], r["sport"], r["id"]) for r in old if r["selected"]}
    # ONE USABLE OBSERVATION PER GAME PER EASTERN DAY (2026-12-22). Every run
    # used to log every game again: 247 rows and 196 KB in the first day, about
    # 6 MB a month, and nothing reads the repeats -- compare_forward freezes the
    # first usable quote of the game's day, `movement` starts from the first
    # quote ever. Runs keep logging a game until one observation is usable, and
    # a paper pick is always written.
    today = slate_clock.eastern_date(now)
    logged = {
        (r["version"], r["sport"], r["id"])
        for r in old
        if slate_clock.eastern_date(instant(r["at"])) == today and usable_quote(r)
    }
    first = {}
    for r in old:
        if r.get("odds") and not r["odds"].get("moneyline_off"):
            first.setdefault((r["sport"], r["id"]), r["odds"])
    batch = []
    for r in paper(board, data["insights"]["games"], history, config, now, context_signals.read()):
        if r.get("side") and r.get("odds") and not r["odds"].get("moneyline_off"):
            import parlay_boost

            opening = first.get((r["sport"], r["id"]), r["odds"])
            home = r["side"] == r["home"]
            before, current = (parlay_boost.fair_prob(o, home) for o in (opening, r["odds"]))
            if before and current:
                r["movement"] = current - before
                r["avoid_drift"] = current - before > -0.02
        key = r["version"], r["sport"], r["id"]
        if (*key, r["at"]) in seen:
            continue
        if key in picked:
            # An early selection is locked, but still observe its first usable game-day
            # price. ANY row used to end that day's watch, a stale or held one too, and
            # a hold was filed as "Already selected", so compare_forward graded a game
            # the site had not offered (2026-12-23; no such row was on file).
            if today != slate_clock.eastern_date(instant(r["start"])) or key in logged:
                continue
            r.update(selected=False, reason=r["reason"] if held(r) else "Already selected")
        elif key in logged and not r["selected"]:
            continue
        batch.append(json.dumps(r, sort_keys=True) + "\n")
        if r["selected"]:
            picked.add(key)
    if batch:
        tmp = path.with_suffix(".tmp")
        tmp.write_text((path.read_text() if path.exists() else "") + "".join(batch))
        tmp.replace(path)
    print("Paper decisions recorded", len(batch))


def compare_forward(decisions, results, outcomes):
    """Freeze the first same-day fresh quote, including passes. Grade all arms on that quote."""
    seen, groups = set(), defaultdict(lambda: defaultdict(list))
    for r in decisions:
        # A game held back for a starter nobody could verify was never offered, so no
        # arm has a return on it (2026-12-22; usable_quote says so).
        if r["version"] != VERSION or r.get("phase") != "regular":
            continue
        key = r["sport"], r["id"]
        odds = r.get("odds") or {}
        start = instant(r["start"])
        if (
            key in seen
            or not usable_quote(r)
            or slate_clock.eastern_date(instant(r["at"])) != slate_clock.eastern_date(start)
        ):
            continue
        seen.add(key)
        # Show each available model before the first result, with undefined ROI.
        for name in ["current", *(r.get("challengers") or {})]:
            groups[r["sport"]][name]
        final = results.get(key)
        if final:
            home_won = (
                final["won"] if final["side"] == r["home"] or final["won"] is None else 1 - final["won"]
            )
        elif outcomes.get(key) in ("won", "lost"):
            home_won = int(outcomes[key] == "won")
        else:
            continue
        baseline = r["signal"] if (r.get("signal") or {}).get("score", 0) >= r["threshold"] else None
        options = dict(r.get("challengers") or {}, current=baseline)
        if r["sport"] == "nfl":
            options["avoid_drift"] = baseline if r.get("avoid_drift") else None
        if r["sport"] == "cfb":
            options["agree"] = (
                baseline
                if (baseline or {}).get("side") == (options.get("schedule") or {}).get("side")
                else None
            )
        if r.get("warnings") is not None:
            options["context"] = baseline if not r["warnings"] else None
        for label, pick in options.items():
            arm = groups[r["sport"]][label]
            side = (pick or {}).get("side")
            if side not in (r["home"], r["away"]):
                continue
            home = side == r["home"]
            price = odds["home_ml" if home else "away_ml"]
            d = espn_odds.american_to_decimal(price)
            if d and 1 / d <= r["cap"]:
                arm.append(
                    dict(
                        date=slate_clock.eastern_date(start),
                        decimal=d,
                        won=home_won if home or home_won is None else 1 - home_won,
                    )
                )
    return {
        sport: {name: metrics(rows) for name, rows in arms.items()} for sport, arms in groups.items()
    }


def forward(history, snapshots, path=LOG):
    """Resolve frozen offers on read. Never substitute the grader's price."""
    decisions = [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []
    results = {(r["sport"], r["id"]): r for r in history}
    outcomes = {
        (r["key"][0], str(r["key"][2])): r["home_result"] for r in snapshots if r["type"] == "result"
    }
    if path == LOG:
        outcomes.update(
            {
                (r["sport"], r["id"]): r["home_result"]
                for r in paper_tracking.read(paper_tracking.RESULTS)
            }
        )
    graded, clv = [], []
    selected = [r for r in decisions if r["selected"] and r["version"] == VERSION]
    for r in selected:
        k = r["sport"], r["id"]
        final = results.get(k)
        if final:
            same = r["side"] == final["side"]
            won = final["won"] if final["won"] is None or same else 1 - final["won"]
            if final.get("captured") and instant(r["at"]) < instant(final["captured"]) < instant(
                r["start"]
            ):
                clv.append((final["fair"] if same else 1 - final["fair"]) * r["decimal"] - 1)
        elif outcomes.get(k) in ("won", "lost"):
            won = int((outcomes[k] == "won") == (r["side"] == r["home"]))
        else:
            continue
        graded.append(dict(r, won=won))
    return dict(
        metrics(graded),
        pending=len(selected) - len(graded),
        observations=len(decisions),
        variants=compare_forward(decisions, results, outcomes),
        promos=paper_tracking.promo_report(outcomes) if path == LOG else {},
        last_quote_clv=sum(clv) / len(clv) if clv else None,
        clv_n=len(clv),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", action="store_true")
    opts = parser.parse_args()
    config = signal_report.load_config()
    rows = ledger(signal_report.load_ledger())
    if opts.capture:
        data = json.loads(Path("output/data.json").read_text())
        now = datetime.now(timezone.utc)
        capture(
            data,
            config,
            rows,
            line_shop.load(),
            now,
        )
        paper_tracking.freeze_promos(data["insights"]["bets"], now)
        paper_tracking.run(config, LOG)
    else:
        tested = list(replay(rows, config))
        for sport in (*ACTIVE, "all"):
            group = [r for r in tested if r["sport"] == sport or sport == "all"]
            for label in ("baseline", "selected"):
                print(sport, label, metrics([r for r in group if r[label]]))
