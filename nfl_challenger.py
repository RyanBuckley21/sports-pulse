"""Shadow variants share the production score function, threshold and pregame inputs."""

import nfl_signals

LINE = {"C", "T", "G", "OT", "OG", "OL"}
DEFENSE = {"CB", "S", "LB", "DT", "DE", "DB", "DL", "OLB", "ILB"}


def forecast(config, inputs, availability, form, schedule, injuries, week, starters=None):
    """Use only earlier weeks for team stats and starting QB identity.
    Injury designations are the current week's report, never the actual starter.
    `starters` is {side: qb_id}, the man fetchers.nfl.qb_status found missing.
    Without it the last man to start is assumed, which is the backup himself
    from the second missed game on.
    All constants are research hypotheses, not optimized production weights.
    """
    threshold = config["betting_signals"]["nfl"]["standout_threshold"]

    def pick(values, flags):
        top = nfl_signals.top_market(nfl_signals.score_game(config, "nfl", values, flags), threshold)
        return dict(side=top["side"], score=top["score"]) if top else None

    out = any(availability.values())
    variants = {"skip_qb": None if out else pick(inputs, availability)}
    adjusted, personnel, replacement = (dict(inputs) for _ in range(3))
    for side, other in (("home", "away"), ("away", "home")):
        team = inputs[side + "_abbr"]
        opponents, starts = [], []
        for g in schedule:
            if (
                g.get("game_type") != "REG"
                or not g.get("week")
                or int(g["week"]) >= week
                or g.get("home_score") in (None, "")
                or g.get("away_score") in (None, "")
            ):
                continue
            for loc, opp in (("home", "away"), ("away", "home")):
                if g.get(loc + "_team") != team:
                    continue
                opponents.append(form.get(g.get(opp + "_team"), {}))
                if g.get(loc + "_qb_id"):
                    diff = float(g[loc + "_score"]) - float(g[opp + "_score"])
                    starts.append((int(g["week"]), g[loc + "_qb_id"], diff))
        # One pass of schedule adjustment shrunk toward no correction.
        for stat, opposing in (("off_epa", "def_epa_allowed"), ("def_epa_allowed", "off_epa")):
            key = side + "_" + stat
            if inputs[key] is not None:
                values = [t[opposing] for t in opponents if t.get(opposing) is not None]
                league = [t[opposing] for t in form.values() if t.get(opposing) is not None]
                if league:
                    adjusted[key] -= (sum(values) - len(values) * sum(league) / len(league)) / (
                        len(values) + 4
                    )
        missing = {
            r["gsis_id"]: r.get("position")
            for r in injuries
            if r.get("team") == team
            and str(r.get("week")) == str(week)
            and r.get("gsis_id")
            and r.get("report_status") in ("Out", "Doubtful")
            and (r.get("game_type") or "REG") == "REG"
        }
        for field, positions, impact in (("off_epa", LINE, -0.015), ("def_epa_allowed", DEFENSE, 0.01)):
            key = side + "_" + field
            if personnel[key] is not None:
                personnel[key] += impact * min(4, sum(p in positions for p in missing.values()))
        if availability.get(side + "_qb_out") and starts:
            # Proxy backup: most recent different starter who is not ruled out.
            # Regress his team's margin in his starts toward a -4 point penalty.
            starter = (starters or {}).get(side) or max(starts)[1]
            backup = next(
                (qb for _, qb, _ in sorted(starts, reverse=True) if qb != starter and qb not in missing),
                None,
            )
            if backup is None or replacement[side + "_off_epa"] is None:
                replacement = dict(replacement, missing=True)
            else:
                base = inputs[side + "_scoring_margin"] or 0
                diffs = [m - base for _, qb, m in starts if qb == backup]
                replacement[side + "_off_epa"] += (sum(diffs) - 4 * 6) / (len(diffs) + 6) / 65
        elif availability.get(side + "_qb_out"):
            replacement["missing"] = True
    variants.update(
        schedule_epa=pick(adjusted, availability),
        personnel=pick(personnel, availability),
        backup_proxy=None if replacement.get("missing") else pick(replacement, {}),
    )
    return variants
