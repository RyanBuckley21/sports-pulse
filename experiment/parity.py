"""Do the pure-Python models still give the numbers the research measured?

    python3 -m experiment.parity nfl|nba|cfb [--every N]

Rebuilds this season's predictions from the live free files, each from games
before it only, and compares them with experiment/research/expected_<sport>.csv
(what the pandas research produced for the same games). The accuracy claims in
README.md belong to the research code; this is what lets the frozen models
inherit them. Needs pyarrow for nba and cfb. Read only.

It passes when at most 2% of games differ. On 2026-12-22: none of 221 NFL games,
1 of 424 NBA games (by .0012) and 12 of 784 college games (by at most .012).
The college ones are clubs whose passers tie on one or two dropbacks, which
only happens because the feed names almost nobody this season."""

import argparse
import csv
import datetime
import os
import sys

from experiment import cfb, feeds, nba, nfl, seasons
from fetchers import nba as site_nba

TOLERANCE, ALLOWED = .001, .02


def nfl_rows(session, season, every):
    fz, tables = feeds.frozen("nfl", season), feeds.nfl_tables(session, season)
    for week in range(1, 23)[::every]:
        games = [g for g in tables["schedule"] if g["week"] == str(week) and g["home_score"]]
        if games:
            # The research read the schedule's starters uncorrected.
            feats, _, _ = feeds.nfl_features(tables, fz, games, season, week, starters="schedule")
            for gid, f in feats.items():
                yield gid, nfl.predict(fz, f)


def nba_rows(session, season, every):
    fz = feeds.frozen("nba", season)
    decided = [g for g in site_nba.fetch_season_games(session, season) if site_nba._decided(g)]
    teams, players = feeds.nba_tables(session, season, decided)
    for day in sorted({g["slate_date"] for g in decided})[::every]:
        today = [g for g in decided if g["slate_date"] == day]
        for gid, f in nba.features(decided, teams, players, fz, today, season, day).items():
            yield gid, nba.predict(fz, f)


def cfb_rows(session, season, every):
    fz = feeds.frozen("cfb", season)
    schedule, _, games, passes = feeds.cfb_tables(session, season)
    for day in sorted({g["day"] for g in schedule if g["margin"] is not None})[::every]:
        # The research read this season's passer names as they came: 1.3% of
        # them (cfb.NAMED_FLOOR). Reproduced here, not in the forward test.
        for gid, f in cfb.features(schedule, games, passes, fz, day, named_floor=0.0).items():
            yield gid, cfb.predict(fz, f)


ROWS = {"nfl": nfl_rows, "nba": nba_rows, "cfb": cfb_rows}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("sport", choices=sorted(ROWS))
    p.add_argument("--every", type=int, default=1, help="check every Nth week or day")
    args = p.parse_args(argv)
    path = os.path.join(feeds.HERE, "research", "expected_{}.csv".format(args.sport))
    with open(path, encoding="utf-8") as fh:
        want = {r["id"]: r for r in csv.DictReader(fh)}
    season, gaps, begun = min(v["season"] for v in seasons.registry()["versions"] if v["sport"] == args.sport), {}, datetime.datetime.now()
    for gid, got in ROWS[args.sport](feeds.session(), season, args.every):
        for name in want.get(gid, {}):
            if name != "id" and want[gid][name]:
                gaps.setdefault(name, []).append((abs(got[name]["prob"] - float(want[gid][name])), gid))
    worst = 1.0 if not gaps else 0.0
    for name, g in sorted(gaps.items()):
        over = [x for x in g if x[0] > TOLERANCE]
        worst = max(worst, len(over) / len(g))
        print("{:22s} {} games, largest gap {:.6f}, over {}: {} {}".format(
            name, len(g), max(g)[0], TOLERANCE, len(over), [x[1] for x in sorted(over, reverse=True)[:5]]))
    print("{:.0f} s".format((datetime.datetime.now() - begun).total_seconds()))
    return 0 if worst <= ALLOWED else 1


if __name__ == "__main__":
    sys.exit(main())
