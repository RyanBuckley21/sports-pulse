"""NFL's fallback tiers and its grading rules, offline and deterministic.

Two groups, both covering things that fail silently rather than throwing.

FALLBACK TIERS. Before them, every week-1 game scored 0 / "No clear lean" --
nflverse publishes a season's stats_team release only once that season has
games, so the opening weekend has no EPA at all, every year. Two schedule-
derived margin tiers fill it. The property under test is that a calibrated lean
never contains one, and a fallback lean never contains more than one.

THE BUG THAT MADE THIS FILE NECESSARY, and the assertion that pins it: tier 0
is "the signals this bet type WEIGHTS", not "every declared spec". NFL declares
two specs carrying no weight -- `scoring_margin` (excluded for collinearity
with off_epa) and `rest_diff` (dropped by the calibration) -- and games.csv
publishes home_rest/away_rest for FUTURE games. So a week-1 matchup with no
play data of any kind still had a non-None rest_diff; reading that as "tier 0
has something" suppressed both fallbacks, and rest carries no weight so it
contributed nothing in their place. Every opening-weekend game scored 0, which
is the exact state the fallbacks exist to end. It was caught by building the
real 2026 opener, not by reasoning.

GRADING. A TIE IS A PUSH. NFL overtime need not produce a winner and about one
game a season ends level; every book returns the stake. cfb_grading returns
UNRESOLVED for the same score line, because college football abolished ties in
1996 and there it means the feed is broken -- same shape, opposite meaning.
Grading a tie MISS is a quiet once-a-season wrong verdict in an append-only
ledger. And THE STORE'S KEY IS NOT THE FEED'S KEY: the store is keyed by
nflverse's game_id ("2026_01_DAL_PHI"), which ESPN has never heard of, so
fetch_slate checks each event's own Eastern day against the one it asked for, and
re-keys the scoreboard through games.csv's `espn` column.

`nfl_games_fixture.json` is REAL ESPN data captured from live responses across
five dates -- 11 games including overtime finals and the genuine 40-40
GB-at-DAL tie of 2025-09-28, found by scanning games.csv for result=0 rather
than hoping one turned up. Real rather than hand-written because the shape of
an overtime and a tied final is exactly what is being parsed. PENDING and
POSTPONED are built by editing a real event's status block; no postponed game
appeared on any date sampled, and the edit touches only the field those
branches read.
"""

import copy
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import yaml  # noqa: E402

import nfl_grading  # noqa: E402
import nfl_signals  # noqa: E402
import signal_report as sr  # noqa: E402
import slate_clock  # noqa: E402
from fetchers import nfl as nfl_fetcher  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
with open(os.path.join(REPO, "config.yaml")) as f:
    CONFIG = yaml.safe_load(f)
with open(os.path.join(HERE, "nfl_games_fixture.json")) as f:
    EV = {str(e["id"]): e for e in json.load(f)}

checks = {"pass": 0, "fail": 0}
failures = []


def ok(name, cond, detail=""):
    if cond:
        checks["pass"] += 1
    else:
        checks["fail"] += 1
        failures.append(name + (": " + str(detail) if detail else ""))


# ========================================================= fallback tiers
def score(**kw):
    base = dict(away_abbr="AWY", home_abbr="HME",
                away_off_epa=None, home_off_epa=None,
                away_def_epa_allowed=None, home_def_epa_allowed=None,
                away_turnover_diff=None, home_turnover_diff=None,
                away_scoring_margin=None, home_scoring_margin=None,
                away_rest=None, home_rest=None,
                away_season_margin=None, home_season_margin=None,
                away_prior_margin=None, home_prior_margin=None)
    base.update(kw)
    return nfl_signals.score_game(CONFIG, "nfl", nfl_signals.build_inputs(**base))["moneyline"]


EPA = dict(away_off_epa=-0.05, home_off_epa=0.15,
           away_def_epa_allowed=0.10, home_def_epa_allowed=-0.05,
           away_turnover_diff=-0.5, home_turnover_diff=0.6)

plain = score(**EPA)
ok("a calibrated lean is unchanged by an attached season margin",
   score(away_season_margin=-20.0, home_season_margin=20.0, **EPA) == plain, plain)
ok("  ...by an attached prior margin",
   score(away_prior_margin=-20.0, home_prior_margin=20.0, **EPA) == plain, plain)
ok("  ...even with both pointing the other way at full strength",
   score(away_season_margin=25.0, home_season_margin=-25.0,
         away_prior_margin=25.0, home_prior_margin=-25.0, **EPA) == plain, plain)

# THE REGRESSION. rest_diff and scoring_margin are declared specs with NO
# weight; neither may look like in-season evidence.
rest_only = score(away_rest=7.0, home_rest=10.0,
                  away_prior_margin=-12.0, home_prior_margin=12.0)
ok("an unweighted rest_diff does NOT suppress the fallbacks",
   rest_only["side"] == "HME" and rest_only["score"] > 0, rest_only)
ok("  and matches the same game with no rest at all",
   rest_only == score(away_prior_margin=-12.0, home_prior_margin=12.0), rest_only)
marg_only = score(away_scoring_margin=-3.0, home_scoring_margin=3.0,
                  away_prior_margin=-12.0, home_prior_margin=12.0)
ok("an unweighted scoring_margin does NOT suppress them either",
   marg_only == score(away_prior_margin=-12.0, home_prior_margin=12.0), marg_only)

# A single WEIGHTED signal still means tier 0.
ok("one surviving weighted signal DOES suppress the fallbacks",
   score(away_off_epa=-0.05, home_off_epa=0.15,
         away_prior_margin=25.0, home_prior_margin=-25.0)
   == score(away_off_epa=-0.05, home_off_epa=0.15))

both = score(away_season_margin=-4.0, home_season_margin=4.0,
             away_prior_margin=25.0, home_prior_margin=-25.0)
season_only = score(away_season_margin=-4.0, home_season_margin=4.0)
ok("season margin beats prior margin when both exist", both == season_only, both)
ok("  and prior really would have said otherwise",
   score(away_prior_margin=25.0, home_prior_margin=-25.0)["side"] == "AWY")
ok("prior margin is used when nothing else is",
   score(away_prior_margin=-15.0, home_prior_margin=8.0)["side"] == "HME")

blank = score()
ok("no signals at all is still 'No clear lean'", blank["side"] == "No clear lean", blank)
ok("  scoring 0", blank["score"] == 0, blank)

# AT A NEUTRAL SITE. At a real home game the home-field adjustment breaks this
# symmetry on purpose -- see the home_field section below. Asserting it
# unconditionally, as this used to, would now pass only if the adjustment had
# quietly stopped being applied.
ok("equal and opposite gaps score equally at a neutral site",
   score(away_season_margin=-6.0, home_season_margin=6.0, neutral_site=True)["score"]
   == score(away_season_margin=6.0, home_season_margin=-6.0, neutral_site=True)["score"])
scores = [score(away_season_margin=0.0, home_season_margin=g)["score"]
          for g in (0, 2, 5, 10, 18, 30, 60)]
ok("score is monotone in the gap", scores == sorted(scores), scores)
ok("  and saturates at 100", max(scores) <= 100, scores)
ok("a one-sided season margin is not a signal",
   score(home_season_margin=15.0)["side"] == "No clear lean")
ok("a one-sided prior margin is not a signal",
   score(away_prior_margin=15.0)["side"] == "No clear lean")

# The QB-out override must not be able to force a cold start.
qb = nfl_signals.score_game(
    CONFIG, "nfl",
    nfl_signals.build_inputs(
        away_abbr="AWY", home_abbr="HME",
        away_off_epa=-0.05, home_off_epa=0.15,
        away_def_epa_allowed=0.10, home_def_epa_allowed=-0.05,
        away_turnover_diff=-0.5, home_turnover_diff=0.6,
        away_scoring_margin=None, home_scoring_margin=None,
        away_rest=None, home_rest=None,
        away_prior_margin=25.0, home_prior_margin=-25.0),
    availability={"home_qb_out": True})["moneyline"]
no_prior = nfl_signals.score_game(
    CONFIG, "nfl",
    nfl_signals.build_inputs(
        away_abbr="AWY", home_abbr="HME",
        away_off_epa=-0.05, home_off_epa=0.15,
        away_def_epa_allowed=0.10, home_def_epa_allowed=-0.05,
        away_turnover_diff=-0.5, home_turnover_diff=0.6,
        away_scoring_margin=None, home_scoring_margin=None,
        away_rest=None, home_rest=None),
    availability={"home_qb_out": True})["moneyline"]
ok("a QB-out game with real EPA does NOT fall back to last season",
   qb == no_prior, "{} vs {}".format(qb, no_prior))

cfg = CONFIG["betting_signals"]["nfl"]
for key in ("season_margin_gap", "prior_margin_gap"):
    ok("config carries the {} scale".format(key), key in cfg["scales"])
    ok("  and it is a real dispersion", cfg["scales"][key] > 1)
ok("every SIGNAL_SPECS entry has a configured scale",
   all(v["scale_key"] in cfg["scales"] for v in nfl_signals.SIGNAL_SPECS.values()))
ok("every fallback signal is a declared spec",
   all(k in nfl_signals.SIGNAL_SPECS for k in nfl_signals._FALLBACK_SIGNALS))

# Existing callers (nfl_backtest) pass no margins and must be unaffected.
legacy = nfl_signals.build_inputs(
    away_abbr="AWY", home_abbr="HME",
    away_off_epa=-0.05, home_off_epa=0.15,
    away_def_epa_allowed=0.10, home_def_epa_allowed=-0.05,
    away_turnover_diff=-0.5, home_turnover_diff=0.6,
    away_scoring_margin=None, home_scoring_margin=None,
    away_rest=None, home_rest=None)
ok("a caller passing no margins gets the calibrated lean unchanged",
   nfl_signals.score_game(CONFIG, "nfl", legacy)["moneyline"] == plain)
ok("  and its inputs read as a normal home game, not a neutral one",
   legacy["neutral_site"] is False, legacy["neutral_site"])


# ------------------------------------------------------- home-field adjustment
# THE PROPERTY: a points-margin gap carries no venue term, so the fallback
# tiers scored a club identically home or away -- and the same Signal Score
# meant two different things. Measured over 2002-2025, an NFL road lean hit
# 11.7-13.0pp worse than a home lean at the same score. The fix (config.
# betting_signals.nfl.home_field, evidence in that block's comments) shifts the
# HOME side's margin input, and only at a real home game -- games.csv marks the
# international series "Neutral".
hf = cfg.get("home_field") or {}
ok("config carries a home_field block", bool(hf), hf)
for key in ("season_margin", "prior_margin"):
    ok("  with a {} shift".format(key), (hf.get(key) or 0) > 0, hf)
ok("  and no shift on any calibrated EPA signal -- never measured, never asserted",
   not any(k in hf for k in ("off_epa", "def_epa_allowed", "turnover_diff", "rest_diff")), hf)

# A DEAD-EVEN MATCHUP is where this bites: with no venue term it scores 0 by
# construction, so anything it scores at all is home field and nothing else.
# Delete the home_field lookup from nfl_signals._base_signals and the first of
# these flips straight back to 0.
even_home = score(away_season_margin=0.0, home_season_margin=0.0)
even_neutral = score(away_season_margin=0.0, home_season_margin=0.0, neutral_site=True)
ok("an even matchup at home scores toward HOME on the venue alone",
   even_home["score"] > 0, even_home)
ok("  and the same matchup at a neutral site scores nothing at all",
   even_neutral["score"] == 0, even_neutral)

# Worth exactly what config says, in the signal's own units.
offset = score(away_season_margin=0.0, home_season_margin=-hf["season_margin"])
ok("the applied shift equals the configured one",
   offset == even_neutral, "{} vs {}".format(offset, even_neutral))
prior_offset = score(away_prior_margin=0.0, home_prior_margin=-hf["prior_margin"])
ok("the prior tier uses its own shift, not the season tier's",
   prior_offset["score"] == 0, prior_offset)
ok("  the two shifts are genuinely different numbers",
   hf["season_margin"] != hf["prior_margin"], hf)

# DIRECTION: only ever toward the home side.
road = score(away_season_margin=8.0, home_season_margin=0.0)
road_neutral = score(away_season_margin=8.0, home_season_margin=0.0, neutral_site=True)
ok("playing at home cuts the road side's score, never the home side's",
   road["score"] < road_neutral["score"], "{} vs {}".format(road, road_neutral))

# THE CALIBRATED TIER IS UNTOUCHED, at either venue.
ok("the calibrated EPA lean is unchanged by venue",
   score(neutral_site=True, **EPA) == plain and score(**EPA) == plain, plain)


# ================================================================ grading
def sides_of(e):
    return nfl_grading._sides(e)


def pick_for(e, side, bet_type="moneyline"):
    s = sides_of(e)
    return {"bet_type": bet_type, "side": side,
            "away_abbr": s["away"]["abbr"], "home_abbr": s["home"]["abbr"]}


finals = [e for e in EV.values() if nfl_grading.is_final(e)]
ok("the fixture carries finals", len(finals) >= 8, len(finals))

for e in finals:
    s = sides_of(e)
    hs, aws = s["home"]["score"], s["away"]["score"]
    if hs == aws:
        continue
    winner = s["home"]["abbr"] if hs > aws else s["away"]["abbr"]
    loser = s["away"]["abbr"] if hs > aws else s["home"]["abbr"]
    _t, v, b = nfl_grading.grade(pick_for(e, winner), e, False)
    ok("winner HITs ({} {}-{} {})".format(s["away"]["abbr"], aws, hs, s["home"]["abbr"]),
       v == "HIT" and b == "outcome", v)
    _t, v, _b = nfl_grading.grade(pick_for(e, loser), e, False)
    ok("  loser MISSes", v == "MISS", v)

ot = [e for e in EV.values()
      if "OT" in ((e["competitions"][0]["status"]["type"].get("detail")) or "")]
ok("the fixture carries real overtime finals", len(ot) >= 2, len(ot))
for e in ot:
    ok("  ESPN keeps name=STATUS_FINAL for OT",
       e["competitions"][0]["status"]["type"].get("name") == "STATUS_FINAL")
    ok("  is_final() accepts it anyway", nfl_grading.is_final(e) is True)

# A REAL TIE, not a constructed one.
ties = [e for e in finals if sides_of(e)["home"]["score"] == sides_of(e)["away"]["score"]]
ok("the fixture carries a REAL tied game", len(ties) == 1, len(ties))
for e in ties:
    s = sides_of(e)
    for who in (s["home"]["abbr"], s["away"]["abbr"]):
        text, v, b = nfl_grading.grade(pick_for(e, who), e, False)
        ok("a tie is a PUSH for {}".format(who), v == "PUSH", v)
        ok("  graded on the outcome, not left unresolved", b == "outcome", b)
        ok("  and says so in the text", "tie" in text.lower(), text)

# Unsettled paths.
sched = copy.deepcopy(finals[0])
sched["competitions"][0]["status"]["type"] = {
    "name": "STATUS_SCHEDULED", "completed": False, "description": "Scheduled",
    "shortDetail": "Sun, 1:00 PM ET"}
s = sides_of(sched)
text, v, _b = nfl_grading.grade(pick_for(sched, s["home"]["abbr"]), sched, False)
ok("an unplayed game is PENDING", v == "PENDING", v)
ok("  carrying ESPN's own status text", text == "Sun, 1:00 PM ET", text)
for name in ("STATUS_POSTPONED", "STATUS_CANCELED", "STATUS_SUSPENDED"):
    off = copy.deepcopy(sched)
    off["competitions"][0]["status"]["type"] = {
        "name": name, "completed": False, "description": name.split("_")[1].title()}
    _t, v, _b = nfl_grading.grade(pick_for(off, sides_of(off)["home"]["abbr"]), off, False)
    ok("{} is POSTPONED".format(name), v == "POSTPONED", v)

# Malformed.
f = finals[0]
_t, v, _b = nfl_grading.grade(pick_for(f, "ZZZ"), f, False)
ok("a side naming neither club is UNRESOLVED, not MISS", v == "UNRESOLVED", v)
_t, v, _b = nfl_grading.grade(
    pick_for(f, sides_of(f)["home"]["abbr"], bet_type="spread"), f, False)
ok("a market with no NFL rule is UNRESOLVED, not MISS", v == "UNRESOLVED", v)
_t, v, _b = nfl_grading.grade(pick_for(f, sides_of(f)["home"]["abbr"]), None, False)
ok("a game absent from the slate is UNRESOLVED", v == "UNRESOLVED", v)

# Adapter boundary and endpoint agreement.
import cfb_grading  # noqa: E402
import epl_grading  # noqa: E402
ok("nfl has an adapter", sr.adapter_for("nfl") is not None)
ok("  its grade is nfl_grading's", sr.SPORT_ADAPTERS["nfl"]["grade"] is nfl_grading.grade)
ok("  its store spans dates", sr.SPORT_ADAPTERS["nfl"]["store_spans_dates"] is True)
ok("MLB's grade is still MLB's own", sr.SPORT_ADAPTERS["mlb"]["grade"] is sr.grade)
ok("EPL's is still EPL's own", sr.SPORT_ADAPTERS["epl"]["grade"] is epl_grading.grade)
ok("CFB's is still CFB's own", sr.SPORT_ADAPTERS["cfb"]["grade"] is cfb_grading.grade)
ok("CFB still treats a tie as UNRESOLVED, not PUSH -- opposite rule, same shape",
   "UNRESOLVED" in open(os.path.join(REPO, "cfb_grading.py")).read().split("result == \"T\"")[1][:200])

ok("config.yaml has an nfl scoreboard_url", bool((CONFIG.get("nfl") or {}).get("scoreboard_url")))
ok("  and it equals the module constant",
   CONFIG["nfl"]["scoreboard_url"] == nfl_grading.ESPN_NFL_SCOREBOARD)
ok("  the grader reads config", nfl_grading._scoreboard_url(CONFIG) == nfl_grading.ESPN_NFL_SCOREBOARD)
ok("  and falls back without it", nfl_grading._scoreboard_url(None) == nfl_grading.ESPN_NFL_SCOREBOARD)

ok("the fetcher's window is a week", nfl_fetcher.FIXTURE_WINDOW_DAYS == 7)
ok("the season-margin floor is 5, not CFB's 3",
   nfl_fetcher.SEASON_MARGIN_MIN_GAMES == 5, nfl_fetcher.SEASON_MARGIN_MIN_GAMES)

# ============================================== the cold-start gate is PER GAME
# It used to be `if not team_stats` -- "has nflverse published this season's
# release yet". That reads the release EXISTING as the data being there, and it
# is not: nflverse publishes stats_team INCREMENTALLY as games complete. On
# 2026-09-10, the Thursday of week 2, that release held TWO rows (the two clubs
# from Wednesday's opener), so thirty clubs had no form, the fallback never
# fired because the file was non-empty, and all sixteen games on the tab scored
# 0 with no signals at all.
FORM = {"KC": {"off_epa": 0.1}, "BAL": {"off_epa": -0.05}}

ok("a matchup with both clubs' form is NOT cold",
   nfl_fetcher.matchup_is_cold(FORM, "KC", "BAL") is False)
ok("neither club having form is cold",
   nfl_fetcher.matchup_is_cold(FORM, "NYJ", "MIA") is True)
ok("ONE club missing is still cold -- every weighted signal is a pair",
   nfl_fetcher.matchup_is_cold(FORM, "KC", "MIA") is True)
ok("  and the same the other way round",
   nfl_fetcher.matchup_is_cold(FORM, "MIA", "KC") is True)
ok("an empty form table makes everything cold",
   nfl_fetcher.matchup_is_cold({}, "KC", "BAL") is True)
ok("a club present but with no usable form counts as cold",
   nfl_fetcher.matchup_is_cold({"KC": {}, "BAL": {"off_epa": 0.1}}, "KC", "BAL") is True)

# The regression in one line: a NON-EMPTY stats table must not, by itself,
# suppress the fallback.
ok("a partially-published release does not make an unlisted matchup warm",
   nfl_fetcher.matchup_is_cold(FORM, "CHI", "CAR") is True)
src_nfl = open(os.path.join(REPO, "fetchers", "nfl.py")).read()
ok("  and the slate-wide `if not team_stats` gate is gone",
   "if not team_stats:" not in src_nfl)


# =========================================================== dated kickoffs
# NFL's window spans Thursday to Monday, so a bare "1:00 PM ET" cannot say
# which day -- and these cards refresh on the pipeline's schedule, not per
# fixture, so it could not distinguish a current card from a stale one either.
ok("the kickoff label carries the day",
   slate_clock.kickoff_label("1:00 PM ET", "2026-09-13") == "Sun Sep 13 \u00b7 1:00 PM ET",
   slate_clock.kickoff_label("1:00 PM ET", "2026-09-13"))
ok("  and nfl emits it through that helper",
   "slate_clock.kickoff_label(" in src_nfl)

# ================================================ the graded day (2026-12-27)
# ESPN's scoreboard is asked for a day and may answer another: college's did in bowl
# season, and four picks were graded on the wrong day. The games here are made up;
# the real one is GB at DAL, kicked off at 00:20Z on the day after the one it was
# played on.
#
# No import of the names the fix added: this block runs against the grader as it was,
# so what it caught could be measured (the counts are in the pull request).
import contextlib  # noqa: E402
import io  # noqa: E402

import espn_dates  # noqa: E402

DAY = "2030-01-13"                                # a playoff Sunday, so season 2029
_real_schedule = nfl_fetcher.get_schedule


def on_sheet(n, day=DAY, espn=None):
    return {"season": "2029", "game_id": "2029_19_A%d_H%d" % (n, n), "gameday": day, "espn": "9%d" % n if espn is None else espn}


def event_at(n, stamp, status="STATUS_FINAL"):
    return {"id": "9%d" % n, "date": stamp, "competitions": [{
        "status": {"type": {"name": status, "completed": status == "STATUS_FINAL", "description": status}},
        "competitors": [{"homeAway": "home", "score": "24", "team": {"abbreviation": "H%d" % n}},
                        {"homeAway": "away", "score": "17", "team": {"abbreviation": "A%d" % n}}]}]}


def ask(events, sheet, day=DAY):
    """(the games it found, sorted, or the kind of error; what it printed)."""
    class Session:
        def get(self, url, params=None, timeout=None):
            class Reply:
                raise_for_status = staticmethod(lambda: None)
                json = staticmethod(lambda: {"events": events})
            return Reply()
    said = io.StringIO()
    nfl_fetcher.get_schedule = lambda session, season=None: list(sheet)
    try:
        with contextlib.redirect_stderr(said), contextlib.redirect_stdout(said):
            return sorted(nfl_grading.fetch_slate(Session(), CONFIG, day)), said.getvalue()
    except Exception as e:  # noqa: BLE001 -- which kind is the check
        return type(e).__name__, str(e)
    finally:
        nfl_fetcher.get_schedule = _real_schedule


def ids(*ns):
    return ["2029_19_A%d_H%d" % (n, n) for n in ns]


SAT, SUN, LATE = "2030-01-12T21:30Z", "2030-01-13T18:00Z", "2030-01-14T01:15Z"
sheet = [on_sheet(1), on_sheet(2), on_sheet(3, "2030-01-12"), on_sheet(4, "2030-01-20")]
got, said = ask([event_at(1, SUN), event_at(2, LATE)], sheet)
ok("the day's games: both, the 8:15 PM ET one included", got == ids(1, 2), got)
ok("  with nothing to warn about", said == "", said)
got, said = ask([event_at(3, SAT), event_at(1, SUN), event_at(2, LATE), event_at(4, "2030-01-20T18:00Z")], sheet)
ok("an answer that mixes days: only the day asked for", got == ids(1, 2), got)
got, said = ask([event_at(4, "2030-01-20T18:00Z")], sheet)
ok("an answer from another day is an error, not a day off", got == "OffDateSlate", got)
ok("  that names the day, what came back and what was due", all(x in said for x in (DAY, "2030-01-20", ids(1)[0])), said)
got, said = ask([event_at(4, "2030-01-20T18:00Z")], sheet, "2030-01-16")
ok("  and so on a day nflverse has nothing either: it was asked one day and answered another", got == "OffDateSlate", got)
import requests  # noqa: E402
ok("  signal_report reads it as a failed fetch",
   issubclass(getattr(nfl_grading, "OffDateSlate", type(None)), requests.RequestException))
ok("a Wednesday with no games is no games", ask([], sheet, "2030-01-16")[0] == [])
ok("  also when ESPN sends the whole week around it", ask([event_at(1, SUN), event_at(4, "2030-01-20T18:00Z")], sheet, "2030-01-16")[0] == [])
ok("an empty answer on a day nflverse has games is an error", ask([], sheet)[0] == "OffDateSlate", ask([], sheet)[0])
ok("games from ESPN and no season from nflverse is an error, not a day off", ask([event_at(1, SUN)], [])[0] == "OffDateSlate")
ok("  and nothing from either, in the summer, is no games", ask([], [], "2030-06-12")[0] == [])

got, said = ask([event_at(1, SUN)], sheet)
ok("one of the day's games is missing: the other is graded", got == ids(1), got)
ok("  and the missing one is named", ids(2)[0] in said and ids(1)[0] not in said, said)

# WHERE THE TWO SCHEDULES DISAGREE (independent review, 2026-12-27). ESPN says Sunday
# for game 4 and nflverse says the 20th. Counted into the six that were due, it made an
# answer with none of them read as a short one.
stray = event_at(4, SUN)
got, said = ask([stray], sheet)
ok("none of the day's games and one from another day: an error, not a short answer", got == "OffDateSlate", got)
ok("  that says which were due", all(g in said for g in ids(1, 2)) and ids(4)[0] not in said, said)
ok("  the same with events nflverse does not know beside it", ask([stray, event_at(8, SUN)], sheet)[0] == "OffDateSlate")
got, said = ask([stray, event_at(1, SUN)], sheet)
ok("one of the day's games and one from another day: both, on ESPN's day", got == ids(1, 4), got)
ok("  1 of the 2 that were due, the missing one named", "has 1 of the 2 games" in said and "Not in it: {}.".format(ids(2)[0]) in said, said)
ok("  and the other day's game named with nflverse's day", "{} (nflverse: 2030-01-20)".format(ids(4)[0]) in said, said)
got, said = ask([stray, event_at(1, SUN), event_at(2, SUN)], sheet)
ok("all of the day's games and one more: nothing is called missing", got == ids(1, 2, 4) and "Not in it" not in said and ids(4)[0] in said, (got, said))
got, said = ask([event_at(4, "2030-01-16T01:00Z")], sheet, "2030-01-15")
ok("a game moved to a day nflverse has empty: graded there, and named", got == ids(4) and ids(4)[0] in said and "of the 0" not in said, (got, said))

# Midnight in New York is 05:00Z in winter and 04:00Z in summer time.
for stamp, day, want in (("2030-01-14T04:59Z", DAY, True), ("2030-01-14T05:00Z", DAY, False),
                         ("2029-09-10T03:59Z", "2029-09-09", True), ("2029-09-10T04:00Z", "2029-09-09", False),
                         ("2030-01-13T04:59Z", DAY, False), ("2030-01-13T05:00Z", DAY, True)):
    got, said = ask([event_at(1, stamp), event_at(2, day + "T18:00Z")], [on_sheet(1, day), on_sheet(2, day)], day)
    ok("a kickoff at {} is {} {}".format(stamp, "on" if want else "not on", day), got == (ids(1, 2) if want else ids(2)), got)
real = {"season": "2025", "game_id": "2025_04_GB_DAL", "gameday": "2025-09-28", "espn": "401772921"}
ok("  the real one: GB at DAL is on Sunday the 28th", ask([EV["401772921"]], [real], "2025-09-28")[0] == ["2025_04_GB_DAL"])
ok("  and not on Monday the 29th, its UTC day", ask([EV["401772921"]], [real], "2025-09-29")[0] == "OffDateSlate")

for text, stamp in (("no time", None), ("an empty time", ""), ("a time that is not one", "TBD"), ("a time with no zone", "2030-01-13T18:00")):
    got, said = ask([event_at(1, stamp), event_at(2, SUN)], sheet)
    ok("an event with {} is on no day, and is named as missing".format(text), got == ids(2) and ids(1)[0] in said, (got, said))
    ok("  and alone it is an error", ask([event_at(1, stamp)], sheet)[0] == "OffDateSlate")

off = event_at(1, SUN, "STATUS_POSTPONED")
ok("a postponed game still listed on the day is kept", ask([off, event_at(2, SUN)], sheet)[0] == ids(1, 2))
ok("  and one given a new day is not on this one",
   ask([event_at(1, "2030-01-15T00:00Z", "STATUS_SCHEDULED"), event_at(2, SUN)], sheet)[0] == ids(2))

got, said = ask([event_at(8, SUN), event_at(1, SUN), event_at(2, SUN)], sheet)
ok("an event nflverse does not know (preseason, Pro Bowl) is dropped, as before", got == ids(1, 2) and said == "", (got, said))
ok("  and alone on its day it is no games", ask([event_at(8, "2030-02-03T20:00Z")], sheet, "2030-02-03")[0] == [])
ok("the join ignores spaces around nflverse's id", ask([event_at(1, SUN)], [on_sheet(1, espn=" 91 ")])[0] == ids(1))
got, said = ask([event_at(1, SUN), event_at(2, SUN)], [on_sheet(1), on_sheet(2, espn="")])
ok("a game with no ESPN id in nflverse cannot be joined, and is named", got == ids(1) and ids(2)[0] in said, (got, said))
page = [event_at(1, SUN)] * espn_dates.SCOREBOARD_LIMIT
ok("a full page may be a cut one: refused (invariant 11)", ask(page, sheet)[0] == "RuntimeError", ask(page, sheet)[0])


print("nfl: {} checks pass".format(checks["pass"]) if not checks["fail"]
      else "nfl: {} PASS, {} FAIL".format(checks["pass"], checks["fail"]))
for f_ in failures:
    print("  FAIL " + f_)
sys.exit(1 if checks["fail"] else 0)
