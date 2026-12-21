"""Optional as-of team news for the paper log. Never infer starters from finals."""

import json
from datetime import datetime
from pathlib import Path


def read(path=Path("data/pregame_context.jsonl")):
    return [json.loads(s) for s in path.read_text().splitlines() if s] if path.exists() else []


def snapshot(reports, sport, key, home, away, now, start):
    candidates = []
    for r in reports:
        if (r.get("sport"), str(r.get("id")), r.get("home"), r.get("away")) != (
            sport,
            str(key),
            home,
            away,
        ) or not r.get("source"):
            continue
        stamp = datetime.fromisoformat(r["captured_at"].replace("Z", "+00:00"))
        if stamp.tzinfo and stamp <= now < start:
            candidates.append((stamp, r))
    return max(candidates, key=lambda item: item[0])[1] if candidates else None


def warnings(report, side):
    """Explicit abstention hypotheses, with missing data reported as unavailable."""
    if not report:
        return None
    home = side == report["home"]
    sport = report["sport"]
    reasons = []
    if sport in ("nfl", "cfb"):
        if not report.get("starters_confirmed"):
            reasons.append("Unconfirmed QB")
        if report.get("qb_changed"):
            reasons.append("QB change")
        if sport == "nfl":
            # Crosswind/strong-wind proxy on pass-heavy offenses only.
            share = report.get("home_pass_rate" if home else "away_pass_rate")
            if (
                share is not None
                and share >= 0.60
                and report.get("outdoors")
                and report.get("wind_mph", 0) >= 15
            ):
                reasons.append("Wind and passing exposure")
        else:
            if report.get("opt_outs") or report.get("transfer_absences"):
                reasons.append("Roster absences")
            returning = report.get("home_returning" if home else "away_returning")
            if returning is not None and returning < 0.5:
                reasons.append("Low returning production")
    if sport == "mlb":
        if not report.get("lineups_confirmed") or not report.get("starters_confirmed"):
            reasons.append("Unconfirmed lineup or starter")
        pitches = report.get("home_relief_pitches_3d" if home else "away_relief_pitches_3d")
        if pitches is not None and pitches >= 180:
            reasons.append("Bullpen workload")
    return reasons
