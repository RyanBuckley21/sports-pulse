"""Price-blind NBA shadow models. Same functions score the live and replay slates.

See docs/roi.md for the fixed hypotheses. Never change a production
pick. A missing box score disables only the models which require that feed.
"""

import json
import os
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

import nba_signals
from fetchers import nba

PRIOR_GAMES = 10
DATA = Path(__file__).parent / "data"


def _ratings(history, prior, adj=False, possessions=False, garbage=False):
    # Solve a regularized schedule adjustment by fixed-point iteration.
    # The prior acts as ten games against a league-average opponent.
    total, opponents = defaultdict(float), defaultdict(list)
    for g in history:
        margin = g["adjusted"] if garbage else g["home_score"] - g["away_score"]
        if possessions:
            margin *= 100 / g["possessions"]
        if adj and not g["neutral_site"]:
            margin -= 2.028  # fitted home intercept from current config
        h, a = g["home"], g["away"]
        total[h] += margin
        total[a] -= margin
        opponents[h].append(a)
        opponents[a].append(h)
    teams = sorted(set(total) | set(prior))
    base = {t: total[t] + PRIOR_GAMES * prior.get(t, {}).get("margin", 0) for t in teams}
    weight = {t: len(opponents[t]) + PRIOR_GAMES for t in teams}
    rating = {t: base[t] / weight[t] for t in teams}
    if adj:
        for _ in range(80):
            updated = {t: (base[t] + sum(rating[o] for o in opponents[t])) / weight[t] for t in teams}
            if max((abs(updated[t] - rating[t]) for t in teams), default=0) < 1e-6:
                return updated
            rating = updated
    return rating


def _paint(history):
    """Points in the paint per 100 possessions, for and against average."""
    offense, allowed, count = defaultdict(float), defaultdict(float), defaultdict(int)
    for g in history:
        for side, opp in (("away", "home"), ("home", "away")):
            points = 100 * g["paint_" + side] / g["possessions"]
            offense[g[side]] += points
            allowed[g[opp]] += points
            count[g[side]] += 1
    avg = sum(offense.values()) / max(1, sum(count.values()))
    return {
        t: (
            (offense[t] - count[t] * avg) / (count[t] + PRIOR_GAMES),
            (allowed[t] - count[t] * avg) / (count[t] + PRIOR_GAMES),
        )
        for t in count
    }


def _fatigue(last, t, g):
    if t not in last:
        return 0
    previous = last[t]
    days = (date.fromisoformat(g["slate_date"]) - date.fromisoformat(previous["slate_date"])).days
    # Venue change is a travel proxy. No mileage or neutral venue inference.
    travel = (
        previous["home"] != g["home"]
        and not g["neutral_site"]
        and not previous["neutral_site"]
        and days <= 2
    )
    return (2 if days == 1 else 0) + (0.5 if travel else 0)


def _lineup_change(game, reports, as_of):
    """Only independently timestamped *pregame* projected net impact by team."""
    if not reports or not game.get("start_utc") or as_of is None:
        return None
    start = datetime.fromisoformat(game["start_utc"].replace("Z", "+00:00"))
    if as_of >= start:
        return None
    eligible = []
    for r in reports:
        if (r["id"], r["home"], r["away"]) != (game["id"], game["home"], game["away"]):
            continue
        stamp = datetime.fromisoformat(r["captured_at"].replace("Z", "+00:00"))
        if stamp <= as_of and r.get("source"):
            eligible.append((stamp, float(r["home_delta"]) - float(r["away_delta"])))
    return max(eligible, key=lambda item: item[0])[1] if eligible else None


def forecast(config, day, games, prior, lineup=None, as_of=None):
    """Return event ID -> variant -> {side, score} or None (pass).

    games follows fetchers.nba.parse_game. No input from day itself except the
    fixture identity, tip, and venue. prior must be last season's margins only.
    """
    history = sorted(
        (g for g in games if g["slate_date"] < day and nba._decided(g)),
        key=lambda g: (g["slate_date"], g["id"]),
    )
    season = nba.season_margins(history, day)
    last = {g[s]: g for g in history for s in ("home", "away")}
    blend = _ratings(history, prior)
    strength = _ratings(history, prior, adj=True)
    detailed = bool(history) and all(
        g.get("possessions", 0) > 0 and "adjusted" in g and "paint_home" in g and "paint_away" in g
        for g in history
    )
    if detailed:
        net = _ratings(history, prior, adj=True, possessions=True)
        cleaned = _ratings(history, prior, adj=True, possessions=True, garbage=True)
        paint = _paint(history)

    def pick(inputs):
        result = nba_signals.score_game(config, "nba", inputs)
        top = nba_signals.top_market(result, config["betting_signals"]["nba"]["standout_threshold"])
        return {"side": top["side"], "score": top["score"]} if top else None

    out = {}
    for g in games:
        if g["slate_date"] != day:
            continue
        h, a, neutral = g["home"], g["away"], g["neutral_site"]

        def rate(rating, extra=0):
            inp = nba_signals.build_inputs(
                a,
                h,
                away_season_margin=rating.get(a, 0),
                home_season_margin=rating.get(h, 0) + extra,
                neutral_site=neutral,
            )
            return pick(inp)

        fatigue = _fatigue(last, a, g) - _fatigue(last, h, g)
        choices = {
            "current": pick(nba.matchup_inputs(h, a, neutral, season, prior)),
            "blend": rate(blend),
            "schedule": rate(strength),
            "rest_travel": rate(strength, fatigue),
        }
        if detailed:
            off_h, def_h = paint.get(h, (0, 0))
            off_a, def_a = paint.get(a, (0, 0))
            # A paint-heavy attack meets an opponent conceding extra points there.
            adjustment = (max(0, off_h) * def_a - max(0, off_a) * def_h) / 10
            choices.update(
                net=rate(net, fatigue),
                garbage=rate(cleaned, fatigue),
                paint=rate(cleaned, fatigue + adjustment),
            )
            change = _lineup_change(g, lineup, as_of)
            if change is not None:
                choices["lineup"] = rate(cleaned, fatigue + adjustment + change)
        out[g["id"]] = choices
    return out


def attach(config, day, rows, entities):
    """Use cached summaries matching the live scoreboard. No extra live requests."""
    year = nba.season_year_for_date(date.fromisoformat(day))
    archive = json.loads((DATA / f"nba_replay_{year}.json").read_text())
    previous = {r["id"]: r for r in archive["games"]}
    games = []
    for g in rows:
        if not g["slate_date"] or g["season_year"] != year:
            continue
        saved = previous.get(g["id"], {})
        if all(saved.get(k) == v for k, v in g.items()):
            g = saved
        games.append(dict(g, start_utc=entities.get(g["id"], {}).get("start_utc")))
    # A game with no summary switches off net, garbage and paint for the whole
    # slate (forecast's `detailed`). Say so: until 2026-12-22 they just vanished
    # from that day's comparison and the run looked like any other.
    bare = [g["id"] for g in games if g["slate_date"] < day and nba._decided(g) and "possessions" not in g]
    if bare:
        print("{}nba shadow: {} finished game(s) have no box-score summary ({}); net, garbage and paint "
              "are not forecast for {}".format("::warning title=NBA shadow models incomplete::"
                                               if os.environ.get("GITHUB_ACTIONS") else "",
                                               len(bare), ", ".join(bare[:5]), day))
    path = DATA / "nba_lineups.json"
    reports = json.loads(path.read_text()) if path.exists() else []
    forecasts = forecast(config, day, games, archive["prior"], reports, datetime.now().astimezone())
    for key, choices in forecasts.items():
        if key in entities:
            entities[key]["challengers"] = {k: v for k, v in choices.items() if k != "current"}
