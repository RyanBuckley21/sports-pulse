"""Collect everything once and append what changed.

    python3 -m collect.run --out DIR              # every source
    python3 -m collect.run --out DIR --only odds  # one group

Each source fails alone: an outage costs that source a run row saying so, and
nothing else. No key, no paid credit, no CFBD call, no AI call."""

import argparse
import concurrent.futures
import datetime
import os
import sys

import requests

import espn_dates
import espn_odds
import slate_clock
from collect import sources, store

LEAGUES = {"nba": "basketball/nba", "nfl": "football/nfl", "cfb": "football/college-football"}
CLOSING_DAYS = 3        # how far back an unfinished closing price is retried


class Collector:
    def __init__(self, out, now=None, session=None):
        self.out, self.now = out, now or datetime.datetime.now(store.UTC)
        self.session = session or requests.Session()
        self.seen_at = store.stamp(self.now)
        self.runs, self.today = [], slate_clock.eastern_date(self.now)
        self.season = self.now.year if self.now.month >= 3 else self.now.year - 1

    def path(self, name):
        return os.path.join(self.out, name)

    def record(self, name, source, scope, fetch, times=None):
        """Fetch one source and append its changes. Never raises."""
        try:
            facts = fetch()
            rows = store.changes(store.read(self.path(name)), facts, self.seen_at, source, scope)
            store.append(self.path(name), rows)
            self.runs.append(store.run_row(self.seen_at, source, scope, True, len(facts), len(rows),
                                           updated=(times or {}).get("updated")))
        except Exception as exc:  # noqa: BLE001 -- one feed must not cost the others
            self.runs.append(store.run_row(self.seen_at, source, scope, False,
                                           error="{}: {}".format(type(exc).__name__, exc)))

    def site(self, sport, path, **params):
        return sources.get_json(self.session, sources.SITE.format(LEAGUES[sport]) + path, **params)

    # ------------------------------------------------------------- groups
    def injuries(self):
        for sport in ("nba", "nfl"):
            self.record("injuries.jsonl", "espn_injuries", sport,
                        lambda s=sport: sources.espn_injuries(self.site(s, "injuries")))
        # College is NOT collected: on 2026-12-22 the same feed held three rows,
        # dated 2020 to 2022. See README, "What has no reliable source".

    def rotations(self):
        ids = [str(i) for i in range(1, 31)]

        def fetch():
            with concurrent.futures.ThreadPoolExecutor(6) as pool:
                charts = list(pool.map(lambda i: self.site("nba", "teams/{}/depthcharts".format(i)), ids))
            return {c["team"]["abbreviation"]: sources.depth(c) for c in charts}
        self.record("rotations.jsonl", "espn_depth", "nba", fetch)

    def week(self, schedule):
        upcoming = [int(r["week"]) for r in schedule if r["season"] == str(self.season)
                    and not r["home_score"] and r["gameday"] >= self.today]
        return min(upcoming) if upcoming else None

    def nfl(self):
        try:
            schedule = sources.get_csv(self.session, sources.SCHEDULE)
            week = self.week(schedule)
        except Exception as exc:  # noqa: BLE001
            self.runs.append(store.run_row(self.seen_at, "nflverse_schedule", "nfl", False, error=exc))
            return
        if week is None:
            return
        rel = sources.NFLVERSE
        self.record("nfl_starters.jsonl", "nflverse_schedule", "nfl",
                    lambda: sources.nfl_named_starters(schedule, self.season, week))

        def table(name, times=None):
            return sources.get_csv(self.session, rel + name.format(self.season), times)
        aged = [{}, {}, {}]
        self.record("nfl_designations.jsonl", "nflverse_injuries", "nfl", lambda: sources.nfl_designations(
            table("injuries/injuries_{}.csv", aged[0]), week), aged[0])
        self.record("nfl_reserve.jsonl", "nflverse_rosters", "nfl", lambda: sources.nfl_reserve(
            table("weekly_rosters/roster_weekly_{}.csv", aged[1]), week), aged[1])
        self.record("nfl_statistics.jsonl", "nflverse_player_stats", "nfl", lambda: sources.nfl_statistics(
            schedule, table("stats_player/stats_player_week_{}.csv", aged[2]),
            table("stats_team/stats_team_week_{}.csv"), self.season), aged[2])

        def qbs():
            with concurrent.futures.ThreadPoolExecutor(6) as pool:
                charts = list(pool.map(lambda i: self.site("nfl", "teams/{}/depthcharts".format(i)),
                                       [i for i in range(1, 35) if i not in (31, 32)]))
            return {c["team"]["abbreviation"]: {"qb": sources.depth(c, ("qb",)).get("qb")} for c in charts}
        self.record("nfl_starters.jsonl", "espn_depth", "nfl", qbs)

    def events(self, sport, days):
        """Every event ESPN lists for `days`, once each. RAISES when a day does
        not answer: espn_odds._fetch_events skips it, which is right for a
        display and wrong here, because a missing day would read as withdrawn
        prices."""
        out = {}
        for day in days:
            params = {"dates": day.replace("-", ""), "limit": espn_dates.SCOREBOARD_LIMIT}
            if sport == "cfb":
                params["groups"] = espn_odds.FBS_GROUPS
            for event in espn_dates.checked_events(self.site(sport, "scoreboard", **params)):
                out[event["id"]] = event
        return list(out.values())

    def odds(self):
        # NBA prices are already captured hourly on main (nba_price_capture.py).
        first = datetime.date.fromisoformat(self.today)
        for sport, ahead in (("nfl", 7), ("cfb", 7)):
            days = [(first + datetime.timedelta(days=i)).isoformat() for i in range(ahead)]
            self.record("odds.jsonl", "espn_odds", sport,
                        lambda s=sport, d=days: self._odds(s, d))

    def _odds(self, sport, days):
        facts = sources.odds(self.events(sport, days))
        # A game that has kicked off leaves the scoreboard's pre-game list. That
        # is not a withdrawn price, so its last quote is carried, not cleared.
        held = store.latest(store.read(self.path("odds.jsonl")), "espn_odds", sport)
        for key, row in held.items():
            if (row["event"] != "cleared" and key not in facts
                    and store.instant(row["fact"]["start"]) <= self.now):
                facts[key] = row["fact"]
        return facts

    def inactives(self):
        """NFL lists come out about 90 minutes before kickoff. A row carries
        whether we saw it before kickoff; one seen after is history only."""
        def fetch():
            out = {k: r["fact"] for k, r in store.latest(
                store.read(self.path("nfl_inactives.jsonl")), "espn_game_roster", "nfl").items()}
            for event in self.events("nfl", [self.today]):
                start = store.instant(event["date"])
                if not datetime.timedelta(0) <= start - self.now <= datetime.timedelta(minutes=100):
                    continue
                for c in event["competitions"][0]["competitors"]:
                    url = sources.CORE.format("football", "nfl", event["id"], event["id"])
                    names = sources.nfl_inactives(sources.get_json(
                        self.session, "{}competitors/{}/roster".format(url, c["id"])))
                    out["{}|{}".format(event["id"], c["team"]["abbreviation"])] = {
                        "game": event["id"], "team": c["team"]["abbreviation"], "inactive": names,
                        "start": event["date"], "before_kickoff": True}
            return out
        self.record("nfl_inactives.jsonl", "espn_game_roster", "nfl", fetch)

    def closing(self):
        """Opening and closing moneylines of games already finished. The
        scoreboard strips prices at kickoff; ESPN's core feed keeps them."""
        done = {r["key"] for r in store.read(self.path("closing.jsonl"))}
        first = datetime.date.fromisoformat(self.today)
        days = [(first - datetime.timedelta(days=i)).isoformat() for i in range(CLOSING_DAYS)]
        for sport, league in LEAGUES.items():
            try:
                finished = [e for e in self.events(sport, days) if e["status"]["type"]["completed"]
                            and "{}|{}".format(sport, e["id"]) not in done]
                rows, missing = closing_rows(self.session, sport, finished, self.seen_at)
                store.append(self.path("closing.jsonl"), rows)
                self.runs.append(store.run_row(self.seen_at, "espn_core_odds", sport, True,
                                               len(finished), len(rows)))
                if missing:
                    print("collect: {} finished {} games had no closing price".format(missing, sport))
            except Exception as exc:  # noqa: BLE001
                self.runs.append(store.run_row(self.seen_at, "espn_core_odds", sport, False, error=exc))

    GROUPS = ("injuries", "rotations", "nfl", "odds", "inactives", "closing")

    def run(self, only=None):
        for group in self.GROUPS:
            if not only or group in only:
                getattr(self, group)()
        store.append(self.path(store.RUNS), self.runs)
        for r in self.runs:
            print("collect: {:18s} {:4s} {} listed {} changed {}{}".format(
                r["source"], r["scope"], "ok  " if r["ok"] else "FAIL", r["listed"], r["changed"],
                "" if r["ok"] else "  " + r["error"]))
        return self.runs


def closing_rows(session, sport, events, seen_at):
    """([row], how many had no price). One request a game, free."""
    family, league = LEAGUES[sport].split("/")

    def one(event):
        url = sources.CORE.format(family, league, event["id"], event["id"]) + "odds"
        books = sources.closing(sources.get_json(session, url, limit=50))
        comp = event["competitions"][0]
        clubs = {c["homeAway"]: c for c in comp["competitors"]}
        return books and {"key": "{}|{}".format(sport, event["id"]), "source": "espn_core_odds",
                          "scope": sport, "seen_at": seen_at, "event": "new", "fact": {
                              "sport": sport, "id": event["id"], "start": event["date"],
                              "home": clubs["home"]["team"]["abbreviation"],
                              "away": clubs["away"]["team"]["abbreviation"],
                              "home_score": int(clubs["home"]["score"]),
                              "away_score": int(clubs["away"]["score"]), "books": books}}
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        rows = list(pool.map(one, events))
    return [r for r in rows if r], sum(not r for r in rows)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--only", nargs="*", choices=Collector.GROUPS)
    args = p.parse_args(argv)
    runs = Collector(args.out).run(args.only)
    # Red only when nothing at all answered: one outage is a row, not a failure.
    return 0 if any(r["ok"] for r in runs) else 1


if __name__ == "__main__":
    sys.exit(main())
