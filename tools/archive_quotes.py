"""Reconstruct the first valid pair per game from pregame git commits."""

import json
import subprocess
from datetime import timedelta

from roi_lab import instant


def quotes():
    path = "data/insights.games.json"
    if subprocess.check_output(["git", "rev-parse", "--is-shallow-repository"]).strip() == b"true":
        raise SystemExit("Full history required")
    commits = subprocess.check_output(
        [
            "git",
            "log",
            "HEAD",
            "--first-parent",
            "--reverse",
            "--format=%H %cI",
            "--since=2026-07-01",
            "--",
            path,
        ],
        text=True,
    )
    for commit in commits.splitlines():
        sha, at = commit.split()
        store = json.loads(subprocess.check_output(["git", "show", sha + ":" + path]))
        for sport in ("cfb", "mlb", "nfl"):
            for gid, g in store.get(sport, {}).items():
                o = g.get("odds") or {}
                if (
                    not o.get("home_ml")
                    or not o.get("away_ml")
                    or o.get("moneyline_off")
                    or g.get("status") != "Preview"
                    or not o.get("captured_at")
                ):
                    continue
                if not timedelta(0) <= instant(at) - instant(o["captured_at"]) < timedelta(minutes=15):
                    continue
                yield dict(
                    sport=sport,
                    id=gid,
                    at=at,
                    sha=sha[:8],
                    price=o,
                    home=g["home"]["abbr"],
                    away=g["away"]["abbr"],
                    signal=(g.get("betting_signals") or {}).get("moneyline"),
                )


if __name__ == "__main__":
    for r in quotes():
        print(json.dumps(r))
