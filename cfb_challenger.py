"""College football shadow rating. Only prior regular FBS games contribute."""

from collections import defaultdict

import cfb_signals
from fetchers import cfb


def ratings(schedule, cutoff, before):
    index = cfb.fbs_matchup_index(schedule)
    margins, opponents = defaultdict(float), defaultdict(list)
    for g in schedule:
        info = index.get(str(g["game_id"]))
        if (
            not info
            or info["week"] >= cutoff
            or g.get("completed") != "TRUE"
            or not g.get("start_date")
            or g["start_date"] >= before
        ):
            continue
        home, away = info["home"], info["away"]
        d = float(g["home_points"]) - float(g["away_points"])
        # Separate venue effect from team strength. Limit blowout influence.
        d = max(-35, min(35, d)) - (0 if g["neutral_site"] == "TRUE" else 3)
        for team, opp, margin in [(home, away, d), (away, home, -d)]:
            margins[team] += margin
            opponents[team].append(opp)
    values = {t: 0.0 for t in opponents}
    for _ in range(60):
        values = {
            t: (margins[t] + sum(values[o] for o in opp)) / (len(opp) + 4)
            for t, opp in opponents.items()
        }
    return {t: v for t, v in values.items() if len(opponents[t]) >= 3}


def pick(config, g, rating, away, home):
    # Bowl transfers/opt-outs lack time-stamped evidence. Abstain.
    if g.get("season_type") != "regular" or g.get("neutral_site") not in ("TRUE", "FALSE"):
        return None
    inp = cfb_signals.build_inputs(
        away,
        home,
        None,
        None,
        None,
        None,
        None,
        None,
        rating.get(g["away_team"]),
        rating.get(g["home_team"]),
        neutral_site=g["neutral_site"] == "TRUE",
    )
    top = cfb_signals.top_market(
        cfb_signals.score_game(config, "cfb", inp),
        config["betting_signals"]["cfb"]["standout_threshold"],
    )
    return {"side": top["side"], "score": top["score"]} if top else None
