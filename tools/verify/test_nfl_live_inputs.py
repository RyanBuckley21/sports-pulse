"""What the live NFL builder hands its models: last season's margin in every
week, and a starting quarterback's absence for as long as it lasts.

Run: python3 -m tools.verify.test_nfl_live_inputs   (from the repo root)

WHY THIS IS PINNED. Both defects below shipped green, and both were found by
comparing what the site SERVED with what the backtests GRADED (2026-12-21).

1. THE WIN MODEL LOST AN INPUT IN WEEK 2. nfl_winprob is fitted and graded on
   seven inputs, last season's margin among them. build_game_entities loaded
   that margin only for a cold start, so from week 2 on the live model read it
   as missing: null in 88 of 88 stored games, 2026-11-11 to 12-21. Walk-forward
   2015-2026, serving without it costs 0.0097 log loss [+0.0045, +0.0147] and
   names a different favourite in 14.2% of games.

2. THE QUARTERBACK RULE LASTED ONE GAME. It asked whether the LAST man to start
   was on this week's report. After one missed game the last man to start is
   the backup, who is healthy. It also never saw injured reserve, because a
   player on it leaves the weekly report. 2016-2026 it fired in 160 team-games;
   the rule here fires in 512, and 18 of those men started anyway against 8.
   (All 18 were errors in the schedule: section on men who did not play.)

Every quarterback case runs through build_game_entities on the club's own
season, so the test reads what the site would have printed and does not care
how the rule is written.

Fixture: nfl_live_inputs_fixture.json, REAL and unedited nflverse rows
(provenance inside). Edits are made in this file, each marked at its test,
where no capture exists: a traded quarterback hurt at his new club, a midweek
report (the final one with its game statuses blanked), a roster not yet
published, and the predicted game's own starter overwritten to prove it is
never read.

THE WIN MODEL IS A STORED FIT, nfl_model_fixture.json: the weights of 2026-12-15
the numbers here were written from, taken from data/nfl_winprob.json at 2b33e2b
(its walk_forward scorecard, which nothing here reads, left out). The suite first
read the live file. The weekly refit rewrites that one, and the refit of
2026-12-22 moved Dallas from 66.84% to 67.83% and failed 39 checks here and 7 in
the browser suite with nothing wrong.

Run against the code it replaced: 28 of the first 54 checks failed.
Sabotage-checked (2026-12-22, PYTHONDONTWRITEBYTECODE=1, sources
byte-identical afterwards), failures of 64:
  P1  last season's margin only for a cold slate      4
  P2  the season before last                          4
  Q1  the last man to start is the starter           27
  Q2  more than half the starts needed                2
  Q3  an absence never expires                        1
  Q4  a tie goes to the fill-in                       1
  Q5  a benching counts as an absence                 2
  Q6  resting in the final week costs the job         2
  Q7  reserve ignored                                 7
  Q8  an old roster row beats this week's report      1
  Q9  another club's rows read                        1
  Q10 last week's Out not carried                     4
  Q11 Questionable carried too                        1
  Q12 a full practice does not end the carry          1
  Q13 carried although he played                      1
  Q14 the predicted game's own starter read           6
  Q15 a failed roster file loses the slate            3
  Q16 rosters before 2016 read                        1
  Q17 the card names the absent man                   2
  Q18 an inactive past week read as a benching        2
  Q19 the note names a roster not yet published       1
  Q20 the fill-in's own note dropped                  1
  C1  the shadow model prices the starter as backup   1

The starters line and the notes' wording (added the same day), failures of 84
here / 17 in test_caution_notes / 25 in run.js's `nfl starters` group. An
unchanged copy fails 0 / 0 / 0:
  E1  the last man to start is always named        6 / 0 / 5
  E2  the backup's own Out not read                5 / 0 / 4
  E3  the backup's reserve not read                2 / 0 / 2
  E4  an absent starter always reads TBD           5 / 0 / 4
  E5  a projection called confirmed                6 / 0 / 7
  N1  last week's Out not marked carried forward   2 / 0 / 1
  N2  a practice line called official              0 / 1 / 0
  N3  a designation not called official            1 / 2 / 2
  N4  the backup's reserve not explained           1 / 0 / 1
  J1  the page ignores the state                   0 / 0 / 12
  J2  an unknown starter drawn as blank            0 / 0 / 8
  J3  the page never says projected                0 / 0 / 8
  J4  the team left off                            0 / 0 / 12
  J5  mixed states not told apart                  0 / 0 / 1

The schedule naming men who sat (added the same night), failures of 99:
  C1  the builder reads the schedule as it stands     7
  C2  the leading passer always wins                 12
  C3  anyone who threw counts as a quarterback        1
  C4  a man with no dropback counts                   1
  C5  the rows passed in are edited                   3
  C6  a failed player file loses the slate            2
  C7  a failed player file is silent                  1
  C8  the weekly refit reads the schedule as it is    1
  C9  the man who threw least is named                1
The tables above were run before it; four of their examples then moved to games
that still fit them once the starters were right.

Missing statistics and an unread roster (added 2026-12-22, after a reviewer took
week 15's player rows away and the schedule's Lawrence came back), failures of
156 here / 59 in run.js's `nfl starters` and `bets by day`. An unchanged copy
fails 0 / 0:
  D1  the schedule is believed                     34 / 16
  D2  half-published rows count as complete        10 / 5
  D3  a missing team row counts as complete         5 / 0
  D4  only the report counts, not the roster        2 / 0
  D5  Questionable is an absence                    1 / 0
  D6  Doubtful is not                               1 / 0
  D7  an unplayed game can conflict                 1 / 0
  D8  any week's report                             8 / 2
  D9  this week's report never settles it           5 / 0
  D10 in doubt, and still named                     6 / 5
  D11 the pick is not withheld                      1 / 0
  D12 no flag on the game                           9 / 4
  D13 his known absence dropped with the doubt      5 / 3
  D14 an unread roster read as an empty one         8 / 4
  D15 with it unread, a miss is a benching          8 / 4
  D16 the source times left out                     6 / 4
  D17 a held game stays on the board                3 / 0
  D18 the graded row not marked                     1 / 0
  D19 the paper trader does not say why             1 / 0
  D20 a failed player file loses the slate          8 / no page
  D21 the card section loses the flag               1 / 4
  J6  the page draws unverified as TBD              0 / 4
  J7  the page drops the warning                    0 / 4
  J8  the page drops the no-bet line                0 / 4
  J9  the Bets tab does not name it                 0 / 1
  J10 the two chances swapped                       0 / 3

A file that answers 404, or nothing (added 2026-12-22, phase four), failures of
200 here. An unchanged copy fails 0:
  F1  an empty file is believed                    25
  F2  a page of HTML is believed                    8
  F3  a file that stops short is believed          14
  F4  an outage costs the slate                    the suite stops (KeyError)
  F5  week 1 counts as missing                      1
  F6  a club that lists nobody is a broken report   5
  F7  a club missing from the roster not noticed    1
  F8  a missing report never matters for a man
      who played last week                         17
  F9  nor for one who sat                           3
  F10 held from the moment the file is gone         2
  F11 held only on the day itself                   1
  F12 a report that stopped updating is believed    2
  F13 statuses asked of a Thursday morning          1
  F14 asked the day before                          2
  F15 inactive last week not carried                2
  F16 all three gone: the schedule is believed      3
  F17 a lost report reads as a benching             1
  F18 the eligible card says nothing                7
  F19 missing team statistics not noticed           4
  F20 one week behind counts as missing             3
  F21 the log says nothing                         16
  F22 the statistics' own reason is lost            4
"""

import contextlib
import copy
import csv
import datetime
import io
import json
import os
import re
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _ROOT)

import requests  # noqa: E402
import yaml  # noqa: E402

import nfl_challenger  # noqa: E402
import nfl_signals  # noqa: E402
import nfl_winprob  # noqa: E402
from fetchers import nfl  # noqa: E402

with open(os.path.join(_ROOT, "config.yaml")) as fh:
    CONFIG = yaml.safe_load(fh)
with open(os.path.join(_ROOT, "tools", "verify", "nfl_live_inputs_fixture.json")) as fh:
    FIXTURE = json.load(fh)
# Never data/nfl_winprob.json (see the docstring). make_fixture builds the browser
# suite's quarterback cards through this module, so they use the same fit.
with open(os.path.join(_ROOT, "tools", "verify", "nfl_model_fixture.json")) as fh:
    MODEL = json.load(fh)
nfl_winprob.current_model = lambda path=None: MODEL

failures = []
checks = 0


def ok(name, cond, detail=""):
    global checks
    checks += 1
    if not cond:
        failures.append(name + ("  ({})".format(detail) if detail != "" else ""))


def rows(table):
    return [dict(zip(table["columns"], r)) for r in table["rows"]]


class Session:
    """nflverse from memory. An unknown URL is a dead network, as in CI."""

    def __init__(self, tables, fail=()):
        self.tables, self.fail, self.urls = tables, fail, []

    def get(self, url, **_):
        self.urls.append(url)
        for part, name in (("games.csv", "games"), ("stats_team", "stats"),
                           ("injuries_", "injuries"), ("roster_weekly", "rosters"),
                           ("stats_player", "players")):
            if part in url:
                if name in self.fail:
                    raise requests.ConnectionError(name + " unavailable")
                return Response(self.tables.get(name), LAST_MODIFIED.get(name))
        raise requests.ConnectionError("offline: " + url)


# As served on 2026-12-22. The schedule's host sends no such header.
LAST_MODIFIED = {"injuries": "Mon, 21 Dec 2026 17:01:24 GMT", "players": "Mon, 21 Dec 2026 10:02:36 GMT",
                 "rosters": "Mon, 21 Dec 2026 12:02:11 GMT"}


class Response:
    def __init__(self, data, modified=None):
        self.headers = {"Last-Modified": modified} if modified else {}
        self.status_code = 404 if data is None else 200
        self.text = ""
        if data:
            buf = io.StringIO()
            writer = csv.DictWriter(buf, fieldnames=list(data[0]))
            writer.writeheader()
            writer.writerows(data)
            self.text = buf.getvalue()

    def raise_for_status(self):
        if self.status_code != 200:
            raise requests.HTTPError(str(self.status_code))


def build(tables, gameday, fail=(), config=CONFIG, today=None):
    """(entities, printed text) from the live builder for `gameday`, run on that
    day unless `today` says otherwise. A game after the capture (2026-12-22) is
    built three days ahead: its injury report had not been written yet."""
    if today is None and gameday > "2026-12-22":
        today = (datetime.date.fromisoformat(gameday) - datetime.timedelta(days=3)).isoformat()
    session, real = Session(tables, fail), requests.Session
    log = io.StringIO()
    requests.Session = lambda: session
    try:
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            entities, _, _ = nfl.build_game_entities(config, today or gameday, {})
    except Exception as exc:  # noqa: BLE001 -- a lost slate is a failed check, not a crash
        return {}, "RAISED {}: {}".format(type(exc).__name__, exc)
    finally:
        requests.Session = real
    return entities, log.getvalue()


def case(key):
    """One club's season. EDIT: the capture is trimmed to that club, and a club
    missing from the roster, or a game nobody has a status for, is how a broken
    file looks. So every opponent gets one healthy quarterback on its roster and
    one lineman with a status, in the weeks it had none. The schedule names
    neither. The cases captured without team statistics get a row a week for a
    club that does not exist: the file is there, and says nothing about anyone."""
    tables = {k: rows(v) for k, v in FIXTURE["cases"][key].items()}
    man = {"rosters": dict(tables["rosters"][0], gsis_id="00-0000000", full_name="Trimmed Away", status="ACT"),
           "injuries": dict(tables["injuries"][0], gsis_id="00-0000001", full_name="Trimmed Lineman",
                            position="G", report_status="Questionable")}
    for name, row in man.items():
        have = {(r["team"], r["week"]) for r in tables[name]}
        tables[name] += [dict(row, team=t, week=g["week"]) for g in tables["games"]
                         for t in (g["home_team"], g["away_team"])
                         if g["home_score"] and t != key[5:] and (t, g["week"]) not in have]
    if "stats" not in tables:
        tables["stats"] = [{"season": g["season"], "week": g["week"], "team": "ZZZ", "attempts": "1"}
                           for g in tables["games"] if g["home_score"]]
    return tables


def starters(tables, team, week, **kw):
    """The card's starters block for `team`'s game in `week`, as {club: {...}}."""
    game = next(g for g in tables["games"]
                if g["week"] == str(week) and team in (g["home_team"], g["away_team"]))
    entity = build(tables, game["gameday"], **kw)[0].get(game["game_id"]) or {}
    block = entity.get("probables")
    return block and {game[s + "_team"]: block[s] for s in ("away", "home")}


def look(tables, team, week, **kw):
    """What the card and the models are told about `team`'s quarterback in
    `week`: (ruled out?, the starter named, the caution notes)."""
    game = next(g for g in tables["games"]
                if g["week"] == str(week) and team in (g["home_team"], g["away_team"]))
    entities, log = build(tables, game["gameday"], **kw)
    entity = entities.get(game["game_id"])
    if entity is None:
        return None, None, "no entity: " + log[-300:]
    side = "home" if game["home_team"] == team else "away"
    flags = entity["betting_signals"]["moneyline"]["flags"]
    named = ((entity.get("probables") or {}).get(side) or {}).get("name")
    out = side + "_qb_out" in flags
    # The two models must be told the same thing about the same man.
    if entity["win_prob"]["features"]["qb"] != (
            ("away_qb_out" in flags) - ("home_qb_out" in flags)):
        return None, named, "win_prob and Signal Score disagree"
    return out, named, " | ".join(entity.get("caution_notes") or [])


# ------------------------------------------------------- 1. last season's margin
def test_the_win_model_gets_every_input_it_was_graded_on():
    tables = {k: rows(v) for k, v in FIXTURE["parity"].items()}
    live, log = build(tables, "2026-12-10")
    ok("week 14 builds its two fixture games",
       sorted(live) == ["2026_14_IND_PHI", "2026_14_MIN_NE"], (sorted(live), log[-300:]))
    ok("every chance here comes from the stored fit, not from this week's",
       MODEL["fitted_at"] == "2026-12-15" and [e["win_prob"]["fitted_at"] for e in live.values()] == ["2026-12-15"] * 2,
       [e["win_prob"]["fitted_at"] for e in live.values()])
    prior = {k: v["win_prob"]["features"]["prior"] for k, v in live.items()}
    ok("LAST SEASON'S MARGIN REACHES THE WIN MODEL IN WEEK 14",
       prior and all(v is not None for v in prior.values()), prior)
    # By hand from the 2025 scores in the fixture, not from the function.
    margin = {}
    for g in tables["games"]:
        if g["season"] == "2025":
            diff = float(g["home_score"]) - float(g["away_score"])
            margin.setdefault(g["home_team"], []).append(diff)
            margin.setdefault(g["away_team"], []).append(-diff)
    mean = {t: sum(v) / len(v) for t, v in margin.items() if len(v) == 17}
    ok("  and it is home minus away from the 2025 results",
       all(abs(prior[k] - (mean[h] - mean[a])) < 0.002 for k, a, h in
           (("2026_14_IND_PHI", "IND", "PHI"), ("2026_14_MIN_NE", "MIN", "NE"))
           if prior.get(k) is not None) and all(v is not None for v in prior.values()), (prior, mean))

    # THE INVARIANT: served equals graded, for every feature of every game.
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        graded = nfl_winprob.collect([2026], session=Session(tables), config=CONFIG)
    graded = {"2026_{:02d}_{}_{}".format(r["week"], r["away"], r["home"]): r["features"] for r in graded}
    for key, entity in sorted(live.items()):
        ok("SERVED EQUALS GRADED: {}".format(key),
           entity["win_prob"]["features"] == graded.get(key),
           (entity["win_prob"]["features"], graded.get(key)))

    # The Signal Score must not move: this season's form still outranks it.
    ok("the card still shows this season's form, not last season's margin",
       all("Last season" not in s["label"] for e in live.values() for s in e["signals"]))
    for key, entity in live.items():
        c = entity["context"]
        names = ("off_epa", "def_epa_allowed", "turnover_diff", "scoring_margin", "rest", "season_margin")
        inputs = nfl_signals.build_inputs(
            c["away_team"], c["home_team"], **{s + "_" + n: c[s + "_" + n] for n in names for s in ("away", "home")})
        flags = {f: True for f in entity["betting_signals"]["moneyline"]["flags"]}
        ok("the Signal Score is the one it gives without that margin: {}".format(key),
           nfl_signals.score_game(CONFIG, "nfl", inputs, flags) == entity["betting_signals"])


# ------------------------------------------------- 2. a quarterback's absence
def test_an_absence_lasts_as_long_as_it_lasts():
    ne = case("2026_NE")
    ok("first missed game: NE without Maye, week 12", look(ne, "NE", 12)[0] is True)
    ok("SECOND and third, the backup having started: weeks 13 and 14",
       look(ne, "NE", 13)[0] is True and look(ne, "NE", 14)[0] is True)
    out, named, note = look(ne, "NE", 15)
    ok("FOURTH: NE at KC, 2026-12-21, the game that exposed it", out is True)
    ok("  the card says why, and names Maye", "Drake Maye: Out" in note, note)
    ok("  and names DeVito, who starts, not Maye", named == "Tommy DeVito", named)
    ok("  DeVito's own Questionable is still noted", "Tommy DeVito: Questionable" in note, note)

    dal = case("2020_DAL")
    ok("Prescott, 2020: never on a report, so nothing in it names him",
       not any(r["gsis_id"] == "00-0033077" and r["report_status"] for r in dal["injuries"]))
    out, _, note = look(dal, "DAL", 7)
    ok("INJURED RESERVE counts, though it leaves the weekly report", out is True)
    ok("  and the card says that is why", "Dak Prescott: on the reserve list (week 7 roster)" in note, note)

    phi = case("2026_PHI")
    ok("Hurts on reserve, week 11, four missed", look(phi, "PHI", 11)[0] is True)
    ok("  still out in week 12, at exactly half the starts", look(phi, "PHI", 12)[0] is True)
    out, named, _ = look(phi, "PHI", 13)
    ok("IT EXPIRES when the season's numbers are mostly the backups': week 13", out is False)
    ok("  and the backup is the starter", named == "Joe Milton III", named)


    # The shadow model prices the backup. It took "the last man to start" for
    # the injured one, so from the second missed game it had them reversed.
    # Its inputs here are invented, and lopsided so that it has a lean to give;
    # the schedule and the injury report are New England's.
    inputs = nfl_signals.build_inputs("MIN", "NE", -0.2, 0.2, 0.1, -0.1, -1, 1, -7, 7, 7, 7)
    status = nfl.qb_status(ne["games"], ne["injuries"], ne["rosters"], "NE", 14)
    shadow = nfl_challenger.forecast(CONFIG, inputs, {"home_qb_out": True}, {}, ne["games"],
                                     ne["injuries"], 14, starters={"home": status["id"]})
    ok("the backup shadow model finds DeVito, not nobody, in the second missed game",
       shadow["backup_proxy"] is not None, shadow)


def test_a_returning_starter():
    chi = case("2021_CHI")
    ok("Fields out, week 13", look(chi, "CHI", 13)[0] is True)
    dalton = next(r for r in chi["injuries"] if r["week"] == "14" and r["full_name"] == "Andy Dalton")
    ok("week 14: the FILL-IN is the one listed", dalton["report_status"] in ("Out", "Doubtful"), dalton)
    out, named, _ = look(chi, "CHI", 14)
    ok("FIELDS IS BACK, so CHI is not short a starter", out is False)
    ok("  and the card names Fields", named == "Justin Fields", named)

    no = case("2019_NO")
    ok("Brees and his fill-in level on starts: still an absence, week 5",
       look(no, "NO", 5)[0] is True)
    # KNOWN LIMIT, pinned so that changing it is a decision: past half, the
    # fill-in is the starter, and a man coming back is not named until he plays.
    ok("  two of five starts, week 6: the season is Bridgewater's now",
       look(no, "NO", 6)[:2] == (False, "Teddy Bridgewater"), look(no, "NO", 6))


def test_a_changed_quarterback_is_not_an_absence():
    nyj = case("2025_NYJ")
    listed = next(r for r in nyj["injuries"] if r["week"] == "14" and r["full_name"] == "Justin Fields")
    ok("Fields, 2025, is listed Out in week 14", listed["report_status"] == "Out", listed)
    out, named, _ = look(nyj, "NYJ", 14)
    ok("BENCHED while active, hurt later: the change came first", out is False)
    ok("  Taylor is the starter", named == "Tyrod Taylor", named)

    bal = case("2018_BAL")
    ok("Flacco hurt, week 12: an absence", look(bal, "BAL", 12)[0] is True)
    ok("  QUESTIONABLE IS NOT OUT: week 14", look(bal, "BAL", 14)[:2] == (False, "Joe Flacco"),
       look(bal, "BAL", 14))
    ok("  healthy again, week 16: he is the starter until someone starts over him",
       look(bal, "BAL", 16)[0] is False)
    ok("  week 17: Jackson started over a healthy Flacco and has the job",
       look(bal, "BAL", 17)[:2] == (False, "Lamar Jackson"), look(bal, "BAL", 17))

    # EDIT: Maye's reports moved to another club. No quarterback in 2016-2026
    # held half of one club's starts and was then listed out by another.
    ne = case("2026_NE")
    for r in ne["injuries"] + ne["rosters"]:
        if r["full_name"] == "Drake Maye" and int(r["week"]) > 12:
            r["team"] = "CHI"
    ok("another club's injury report is not NE's absence", look(ne, "NE", 14)[0] is False)


def test_the_playoffs():
    buf = case("2025_BUF")
    last = next(g for g in buf["games"] if g["week"] == "18")
    ok("BUF rested Allen in the final week of 2025", "Josh Allen" not in (last["home_qb_name"], last["away_qb_name"]))
    ok("THE RESTED STARTER is still the starter in the playoffs",
       look(buf, "BUF", 19)[:2] == (False, "Josh Allen"), look(buf, "BUF", 19))
    ok("  and in the second round", look(buf, "BUF", 20)[:2] == (False, "Josh Allen"))
    mia = case("2022_MIA")
    out, _, note = look(mia, "MIA", 19)
    ok("Tagovailoa, out since week 17, is out in the wild card", out is True)
    ok("  and the card says so", "Tua Tagovailoa: Out" in note, note)


def test_reports_that_conflict():
    mia = case("2026_MIA")
    row = next(r for r in mia["injuries"] if r["week"] == "14" and r["full_name"] == "Malik Willis")
    ok("Willis, week 14: Questionable on the report", row["report_status"] == "Questionable")
    ok("ON RESERVE THIS WEEK beats a Questionable", look(mia, "MIA", 14)[0] is True)

    # Cousins, 2021: reserve in week 17, on week 18's report with no status.
    minn = case("2021_MIN")
    ok("Cousins back: active on this week's roster", look(minn, "MIN", 18)[:2] == (False, "Kirk Cousins"))
    minn["rosters"] = [r for r in minn["rosters"] if r["week"] != "18"]
    ok("  before that roster is published, this week's report beats LAST week's roster",
       look(minn, "MIN", 18)[0] is False)
    phi = case("2026_PHI")
    phi["rosters"] = [r for r in phi["rosters"] if int(r["week"]) < 12]
    out, _, note = look(phi, "PHI", 12)
    ok("  but with no report either, last week's reserve still stands", out is True)
    ok("  and the note names the roster it read, and says it is carried forward",
       "on the reserve list in week 11, carried forward (no week 12 roster yet)" in note, note)

    # Lawrence, week 15: listed Out, and nflverse records him starting. Before
    # kickoff the report is all there is. 18 of 512 flagged men started.
    jax = case("2026_JAX")
    game = next(g for g in jax["games"] if g["week"] == "15")
    ok("Lawrence started a game he was listed Out of", "Trevor Lawrence" in (game["home_qb_name"], game["away_qb_name"]))
    ok("the builder believes the report", look(jax, "JAX", 15)[0] is True)


def test_before_this_weeks_statuses_are_out():
    """From Tuesday to Friday there is no game status for anyone. Taking that
    silence as health un-injured a man every Tuesday: on 2026-12-22 the first
    version of this fix named Maye as New England's starter for 12-27."""
    ne = case("2026_NE")
    out, named, note = look(ne, "NE", 16)
    ok("NO REPORT YET: last week's Out stands, NE at NYJ 2026-12-27", out is True)
    ok("  the card says which report it is reading",
       "Drake Maye: Out in week 15, carried forward (no official week 16 status yet)" in note, note)
    ok("  and names DeVito", named == "Tommy DeVito", named)
    # The midweek state of week 14, made from its real final report by
    # blanking every game status, which is all that is missing on a Wednesday.
    def midweek(tables, practice=None):
        t = copy.deepcopy(tables)
        for r in t["injuries"]:
            if r["week"] == "14":
                r["report_status"] = ""
                if practice and r["full_name"] == "Drake Maye":
                    r["practice_status"] = practice
        return t
    ok("  practice rows but no statuses, and he did not practice", look(midweek(ne), "NE", 14)[0] is True)
    ok("  FULL PRACTICE ends it: 39 of 47 such men started",
       look(midweek(ne, "Full Participation in Practice"), "NE", 14)[0] is False)
    # EDIT: Fields' own week-13 row removed; other Bears still have statuses.
    chi = case("2021_CHI")
    others = [r for r in chi["injuries"]
              if r["week"] == "13" and r["report_status"] and r["full_name"] != "Justin Fields"]
    chi["injuries"] = [r for r in chi["injuries"] if (r["full_name"], r["week"]) != ("Justin Fields", "13")]
    ok("  once statuses are published, a man missing from them is available",
       bool(others) and look(chi, "CHI", 13)[:2] == (False, "Justin Fields"), look(chi, "CHI", 13))
    mia = case("2026_MIA")
    ok("only Out carries, not Questionable: Willis, week 16", look(mia, "MIA", 16)[0] is False)


UNAVAILABLE = re.compile(r"QB (.+?): (?:Out|Doubtful|on the reserve list)")


def test_the_card_never_starts_a_man_it_rules_out():
    """Found by the owner on 2026-12-22, on two cards built from this fixture,
    after every check above had passed: "Starters: Josh Allen vs Drake Maye"
    over "NE QB Drake Maye: Out". 205 of 5,714 team-games since 2016 read that
    way. What the PAGE prints for these games is checked in run.js."""
    def tbd(name):
        return {"name": None, "status": "unknown"} == name

    ne, jax, sea = case("2026_NE"), case("2026_JAX"), case("2026_SEA")
    got = starters(sea, "SEA", 9)
    ok("FIRST MISSED GAME: ARI at SEA, week 9, Seattle's starter is unknown", tbd(got["SEA"]), got)
    ok("  and Arizona's is projected, not confirmed",
       got["ARI"] == {"name": "Jacoby Brissett", "status": "projected"}, got)
    got = starters(jax, "JAX", 15)
    ok("JAX at HOU, week 15: Jacksonville's starter is unknown", tbd(got["JAX"]), got)
    got = starters(ne, "NE", 13)
    ok("SECOND MISSED GAME: BUF at NE, week 13, the man who filled in is projected",
       got == {"BUF": {"name": "Josh Allen", "status": "projected"},
               "NE": {"name": "Tommy DeVito", "status": "projected"}}, got)
    ok("  carried forward from last week's Out, too",
       starters(ne, "NE", 16)["NE"] == {"name": "Tommy DeVito", "status": "projected"})
    ok("BACK FROM INJURY: Fields, 2021 week 14, is projected again",
       starters(case("2021_CHI"), "CHI", 14)["CHI"] == {"name": "Justin Fields", "status": "projected"})

    dal, pats = case("2020_DAL"), case("2022_NE")
    _, _, note = look(dal, "DAL", 8)
    ok("THE BACKUP IS OUT TOO: DAL, 2020 week 8, is unknown", tbd(starters(dal, "DAL", 8)["DAL"]))
    ok("  and the card says why for both men",
       "Dak Prescott: on the reserve list" in note and "Andy Dalton: Out" in note, note)
    _, _, note = look(pats, "NE", 5)
    ok("the backup ON RESERVE: NE, 2022 week 5, is unknown", tbd(starters(pats, "NE", 5)["NE"]))
    ok("  and the card says so, though his report row has no status",
       "Brian Hoyer: on the reserve list (week 5 roster)" in note, note)
    # Doubtful rules the backup out as it rules the starter out; Questionable
    # does not (DeVito, week 15). EDIT: that one status changed.
    doubt = copy.deepcopy(ne)
    for r in doubt["injuries"]:
        if (r["full_name"], r["week"]) == ("Tommy DeVito", "15"):
            r["report_status"] = "Doubtful"
    ok("a Questionable backup is still projected",
       starters(ne, "NE", 15)["NE"] == {"name": "Tommy DeVito", "status": "projected"})
    ok("  a Doubtful one is not", tbd(starters(doubt, "NE", 15)["NE"]))
    ok("week 1: nobody has started, so the card prints no starters line", starters(ne, "NE", 1) is None)

    # Every game of every case, both ways round.
    clashes, seen, kinds = [], 0, set()
    for key in FIXTURE["cases"]:
        tables, team = case(key), key.split("_")[1]
        for g in tables["games"]:
            block = starters(tables, team, int(g["week"]))
            if not block:
                continue
            seen += 1
            _, _, note = look(tables, team, int(g["week"]))
            out = set(UNAVAILABLE.findall(note))
            kinds |= {s["status"] for s in block.values()}
            clashes += [(key, g["week"], s["name"]) for s in block.values() if s["name"] in out]
    ok("SWEEP: no card in the fixture names a man its own notes rule out", not clashes, clashes)
    ok("  over every game after week 1", seen >= 200, seen)
    ok("  and nothing claims a confirmed starter, because no feed here confirms one",
       kinds == {"projected", "unknown"}, kinds)


def test_the_schedule_names_men_who_did_not_play():
    """games.csv's starter columns are wrong in 14 of 446 team-games of 2026 and
    37 of 544 of 2024. Found on 2026-12-22, when it named Trevor Lawrence for a
    game he was ruled out of and Quinn Ewers played."""
    jax, sea, ne, phi = (case("2026_" + t) for t in ("JAX", "SEA", "NE", "PHI"))

    def fixed(tables, club):
        games = nfl.correct_starters(tables["games"], nfl.get_qb_games(Session(tables), 2026, tables["stats"]))
        return {int(g["week"]): g[("home" if g["home_team"] == club else "away") + "_qb_name"] for g in games}
    ok("the schedule as captured names Lawrence for week 15",
       next(g for g in jax["games"] if g["week"] == "15")["away_qb_name"] == "Trevor Lawrence")
    ok("  EWERS TOOK EVERY SNAP, and is put in his place", fixed(jax, "JAX")[15] == "Quinn Ewers", fixed(jax, "JAX"))
    out, named, note = look(jax, "JAX", 16)
    ok("so week 16 still has Lawrence's Out standing, not a man who just played", out is True, note)
    ok("  the card projects Ewers", named == "Quinn Ewers", named)
    ok("  and says Lawrence's Out is carried forward", "Out in week 15, carried forward" in note, note)
    ok("Seattle, weeks 3 to 6: Darnold played, the schedule says Lock",
       [fixed(sea, "SEA")[w] for w in range(1, 11)] ==
       ["Sam Darnold", "Drew Lock"] + ["Sam Darnold"] * 6 + ["Drew Lock"] * 2, fixed(sea, "SEA"))
    ok("  so the week 7 card names Darnold", look(sea, "SEA", 7)[:2] == (False, "Sam Darnold"))
    passer = next(r for r in sea["players"] if r["position"] == "WR")
    ok("  a receiver's one pass does not make him a quarterback",
       passer["player_id"] not in nfl.get_qb_games(Session(sea), 2026, sea["stats"])[(int(passer["week"]), "SEA")])
    ok("BOTH MEN THREW: the schedule's word stands (PHI, weeks 3, 14, 15)",
       [fixed(phi, "PHI")[w] for w in (3, 14, 15)] == ["Jalen Hurts", "Joe Milton III", "Joe Milton III"])
    ok("  a backup who never dropped back is not a passer (Morton, NE, week 12)",
       [name for name, _ in nfl.get_qb_games(Session(ne), 2026, ne["stats"])[(12, "NE")].values()] == ["Tommy DeVito"])
    # EDIT: week 15's starter overwritten with Hurts, who was on reserve.
    swapped = copy.deepcopy(phi)
    next(g for g in swapped["games"] if g["week"] == "15")["home_qb_id"] = "00-0036389"
    ok("  of two who did, the one who threw most takes his place", fixed(swapped, "PHI")[15] == "Joe Milton III",
       fixed(swapped, "PHI")[15])
    fresh = case("2026_JAX")
    fixed(fresh, "JAX")
    ok("the rows passed in are left alone", fresh["games"] == case("2026_JAX")["games"])
    graded = {r["week"]: r["features"]["qb"] for r in
              nfl_winprob.collect([2026], session=Session(sea), config=CONFIG)}
    ok("the weekly refit is graded on the same starters: week 9, SEA without Darnold",
       graded.get(9) == -1, graded)
    out, named, _ = look(jax, "JAX", 15, fail=("players",))
    _, log = build(jax, "2026-12-20", fail=("players",))
    ok("NO PLAYER FILE: the slate still builds", (out, named) == (True, None), (out, named))
    ok("  and the log says the starters went unchecked", "unchecked" in log, log[-300:])


def without(tables, week):
    """EDIT: `week`'s player rows removed, as on a morning when nflverse has
    published the schedule and not the statistics."""
    return dict(tables, players=[r for r in tables["players"] if r["week"] != str(week)])


def halved(tables, week):
    """EDIT: `week`'s attempts cut to a third, a game published before it was
    all counted, and by a man who was not the passer in the end."""
    out = copy.deepcopy(tables)
    for r in out["players"]:
        if r["week"] == str(week):
            r["attempts"] = str(int(r["attempts"]) // 3)
    return out


def game_of(tables, team, week, **kw):
    game = next(g for g in tables["games"]
                if g["week"] == str(week) and team in (g["home_team"], g["away_team"]))
    entities, log = build(tables, game["gameday"], **kw)
    return entities.get(game["game_id"]) or {}, log


UNVERIFIED = {"name": None, "status": "unverified"}


def test_missing_statistics_are_not_evidence_that_he_played():
    """The reviewer's case, 2026-12-22: take away week 15's player statistics
    and the schedule's Lawrence came back, unwarned, moving Dallas from 66.84%
    to 55.76%.

    Those two are this FIXTURE's numbers: it is trimmed to Jacksonville's own
    games, so Dallas's season form is not in it. On that night's full files the
    same failure moved Dallas from 53.0% to 41.3%, which changes the pick."""
    jax = case("2026_JAX")
    whole, _ = game_of(jax, "JAX", 16)
    ok("with the statistics: Ewers, Dallas 66.84%, nothing in doubt",
       (starters(jax, "JAX", 16)["JAX"]["name"], whole["win_prob"]["home"], whole["reliability"])
       == ("Quinn Ewers", 0.6684, None), (whole["win_prob"], whole["reliability"]))
    for label, tables, kw in (
            ("DELAYED (week 15 not published)", without(jax, 15), {}),
            ("PARTIAL (rows short of the club's attempts)", halved(jax, 15), {}),
            ("PARTIAL (the club's own row not published)",
             dict(jax, stats=[r for r in jax["stats"] if r["week"] != "15"]), {}),
            ("UNAVAILABLE (no such file)", dict(jax, players=None), {}),
            ("UNAVAILABLE (outage)", jax, {"fail": ("players",)})):
        game, log = game_of(tables, "JAX", 16, **kw)
        block = (starters(tables, "JAX", 16, **kw) or {}).get("JAX")
        note = next((n for n in game.get("caution_notes") or [] if "unverified" in n), "")
        ok(label + ": the starter is unverified, and nobody is named", block == UNVERIFIED, block)
        ok("  the prediction does not move", (game.get("win_prob") or {}).get("home") == 0.6684,
           game.get("win_prob"))
        ok("  it is flagged as less reliable, with the model's own answer each way",
           game.get("reliability") == {"level": "reduced", "teams": ["JAX"],
                                       "why": ["JAX starting quarterback unverified"],
                                       "if_out": {"DAL": 0.6684, "JAX": 0.3316},
                                       "if_playing": {"DAL": 0.5576, "JAX": 0.4424}}, game.get("reliability"))
        ok("  the note gives both claims",
           "the schedule says Trevor Lawrence started week 15" in note
           and "he was Out on that week's injury report" in note, note)
        stats = "unavailable" if label.startswith("UNAV") else "updated Dec 21, 5:02 AM ET"
        ok("  and how old each source is",
           "injury report updated Dec 21, 12:01 PM ET; roster updated Dec 21, 7:02 AM ET; player statistics "
           + stats in note and "schedule read " in note, note)
        ok("  and no bet", (game.get("no_bet") or {}).get("reason") == "unverified_starter"
           and game.get("standout") is None, game.get("no_bet"))

    # WHAT SETTLES IT. EDIT: week 16's report, written for these two checks.
    def report(status):
        filler = next(r for r in jax["injuries"] if r["position"] != "QB" and r["report_status"])
        lawrence = next(r for r in jax["injuries"] if r["full_name"] == "Trevor Lawrence" and r["week"] == "15")
        new = [dict(filler, week="16")] + ([dict(lawrence, week="16", report_status=status)] if status else [])
        return dict(without(jax, 15), injuries=jax["injuries"] + new)
    game, _ = game_of(report("Out"), "JAX", 16)
    ok("THIS WEEK'S REPORT SETTLES IT: Out again is a known absence, not a doubt",
       game["reliability"] is None
       and starters(report("Out"), "JAX", 16)["JAX"] == {"name": None, "status": "unknown"}
       and game["win_prob"]["home"] == 0.6684, (game["reliability"], game["probables"]))
    game, _ = game_of(report(None), "JAX", 16)
    ok("  and a published report without him is the word that he is back",
       game["reliability"] is None and game["win_prob"]["home"] == 0.5576
       and starters(report(None), "JAX", 16)["JAX"]["name"] == "Trevor Lawrence", game["probables"])

    # WHAT IS NOT A CONFLICT.
    held, seen = [], 0
    for key in ("2026_NE", "2026_MIA", "2026_BAL"):
        tables, club = case(key), key[5:]
        weeks = sorted(int(g["week"]) for g in tables["games"] if g["game_type"] == "REG")
        for last, week in zip(weeks, weeks[1:]):
            seen += 1
            held += [(key, week)] * bool(game_of(without(tables, last), club, week)[0]["reliability"])
    ok("no statistics, but no documented absence either: the rest of these seasons is left alone",
       not held and seen >= 45, (held, seen))
    row = next(g for g in jax["games"] if g["week"] == "15")

    def settle(game=row, injuries=(), reserve=()):
        return nfl.correct_starters([game], {}, injuries, reserve)[0]
    law = next(r for r in jax["injuries"] if r["full_name"] == "Trevor Lawrence" and r["week"] == "15")
    man = {"season": "2026", "week": "15", "team": "JAX", "gsis_id": law["gsis_id"], "position": "QB",
           "full_name": "Trevor Lawrence"}
    for status, conflict in (("Out", True), ("Doubtful", True), ("Questionable", False), ("", False)):
        got = settle(injuries=[dict(law, report_status=status)])
        ok("  report status {!r}: conflict {}".format(status, conflict),
           bool(got.get("away_qb_conflict")) is conflict and bool(got["away_qb_id"]) is not conflict, got)
    for status, conflict in (("INA", True), ("RES", True), ("ACT", False)):
        ok("  roster status {}: conflict {}".format(status, conflict),
           bool(settle(reserve=[dict(man, status=status)]).get("away_qb_conflict")) is conflict)
    ok("  another week's Out says nothing about this one",
       not settle(injuries=[dict(law, week="14")]).get("away_qb_conflict"))
    ok("  a game not yet played is a forecast, never a conflict",
       not settle(dict(row, home_score="", away_score=""), [law]).get("away_qb_conflict"))
    ok("  and the row passed in is left alone", row["away_qb_name"] == "Trevor Lawrence")


def test_an_unread_roster_is_not_a_clean_bill_of_health():
    """Hurts was on reserve from week 6, 2026, and on no report. With the
    roster file down the rule read his absence as a benching."""
    phi = case("2026_PHI")
    down = {"fail": ("rosters",)}
    ok("with the roster: Hurts is out, and Milton is projected",
       starters(phi, "PHI", 11)["PHI"] == {"name": "Joe Milton III", "status": "projected"})
    game, log = game_of(phi, "PHI", 11, **down)
    ok("WITHOUT IT he is unverified, not benched", (starters(phi, "PHI", 11, **down) or {}).get("PHI") == UNVERIFIED,
       game.get("probables"))
    ok("  the note says which file is missing", any("roster unavailable" in n and "Jalen Hurts missed" in n
                                                    for n in game.get("caution_notes") or []), game.get("caution_notes"))
    ok("  no bet, and the log says so", (game.get("no_bet") or {}).get("reason") == "unverified_starter"
       and "roster" in log, log[-300:])
    ne = case("2026_NE")
    ok("  this week's report still settles it: NE, week 14, Maye Out",
       game_of(ne, "NE", 14, **down)[0]["reliability"] is None)
    ok("  and a club whose starter played last week is left alone", game_of(ne, "NE", 9, **down)[0]["reliability"] is None)


def test_a_file_that_is_not_there_is_not_good_news():
    """The reviewer's second case, 2026-12-22: a roster that failed to connect
    held its games back, but the same file answering 404 or 200 with nothing in
    it left them eligible, unwarned, on a changed prediction: NE 48.94% to
    60.52%, DAL 66.84% to 55.76%, and the same hole behind the injury report."""
    def short(tables, name, week):
        """The file is there and lacks the last week played."""
        last = max(int(g["week"]) for g in tables["games"] if g["home_score"] and int(g["week"]) < week)
        return [r for r in tables[name] if int(r["week"]) < last]

    html = [{"<!DOCTYPE html>": "<html><head>"}]
    states = (("404", None, "unavailable"), ("empty", [], "empty"), ("not the file", html, "unreadable"),
              ("stops short", short, "ends at week "), ("outage", "fail", "unavailable"))
    lost = (("injuries",), ("rosters",), ("injuries", "rosters"))
    word = {"injuries": "injury report ", "rosters": "roster "}
    for key, club, week, home, full in (("2026_NE", "NE", 13, "NE", 0.4894), ("2026_NE", "NE", 14, "NE", 0.4407),
                                        ("2026_NE", "NE", 12, "LAC", 0.625), ("2026_JAX", "JAX", 16, "DAL", 0.6684)):
        tables = case(key)
        whole, _ = game_of(tables, club, week)
        ok("{} week {}, every file read: {} {}, eligible".format(club, week, home, full),
           ((whole.get("win_prob") or {}).get("home"), whole.get("reliability")) == (full, None), whole.get("win_prob"))
        for names in lost:
            seen = set()
            for label, value, said in states:
                broken, fail = dict(tables), names if value == "fail" else ()
                for n in names if value != "fail" else ():
                    broken[n] = short(tables, n, week) if value is short else value
                game, log = game_of(broken, club, week, fail=fail)
                notes, prob = " ".join(game.get("caution_notes") or []), (game.get("win_prob") or {}).get("home")
                held = (game.get("no_bet") or {}).get("reason") == "unverified_starter"
                if prob != full and not (held and "Starter unverified" not in notes and "unverified" in notes):
                    ok("  {} {}: the prediction moved to {} WITHOUT a warning".format("+".join(names), label, prob),
                       False, notes)
                # get_qb_reserve keeps quarterbacks only, so a page of HTML is
                # already nobody by the time it is judged.
                named = {n: "empty" if (n, label) == ("rosters", "not the file") else said for n in names}
                seen.add((prob, held, all(word[n] + named[n] in notes or "({}".format(named[n]) in notes
                                          for n in names),
                          log.count("::warning::nfl: ") >= len(names)))
            # BUF at NE is held for Buffalo: its statistics are trimmed away, so
            # without a roster nothing shows that Allen played week 12.
            want_held = "injuries" in names or week == 13
            got = {x[1:] for x in seen}
            ok("  {} lost, five ways: one answer, {}, and the card and the log name the file".format(
                " and ".join(names), "held back" if want_held else "eligible on the report still in hand"),
               len(seen) == 1 and got == {(want_held, True, True)}, seen)
    held, seen = [], 0
    for key in FIXTURE["cases"]:
        tables = case(key)
        for g in tables["games"]:
            seen += 1
            game, _ = game_of(tables, key[5:], int(g["week"]))
            held += [(key, g["week"], game.get("reliability"))] * (game.get("reliability") is not None)
    ok("and with every file read, no game of these fifteen seasons is held back", not held and seen > 180, (seen, held))
    ne = case("2026_NE")

    # THE ROSTER IN HAND IS STILL READ: it had the man inactive last week, so the
    # prediction stays where it was, held back.
    for key, club, week, home, full in (("2026_NE", "NE", 14, "NE", 0.4407), ("2026_JAX", "JAX", 16, "DAL", 0.6684)):
        game, _ = game_of(dict(case(key), injuries=None), club, week)
        ok("no injury report, inactive last week by the roster: {} stays {}".format(home, full),
           (game.get("win_prob") or {}).get("home") == full and game.get("no_bet"), game.get("win_prob"))
    active = dict(ne, injuries=None, rosters=[dict(r, status="ACT") for r in ne["rosters"]])
    game, _ = game_of(active, "NE", 14, today="2026-12-07")
    ok("  a man the roster calls active who did not play may be benched or hurt: unverified, never 'replaced' "
       "(EDIT: every roster status set to ACT)",
       (game.get("probables") or {}).get("home") == UNVERIFIED and game.get("no_bet"), game.get("probables"))

    # HELD BACK ONLY WHERE SOMETHING IS HIDDEN.
    gone = dict(ne, injuries=None)
    for today, held in (("2026-11-05", False), ("2026-11-06", False), ("2026-11-07", True), ("2026-11-08", True)):
        game, _ = game_of(gone, "NE", 9, today=today)
        ok("no injury report, starter played last week, game on 11-08, run on {}: held {}".format(today[5:], held),
           bool(game.get("no_bet")) is held and (game.get("win_prob") or {}).get("home") == 0.5374, game.get("no_bet"))
        ok("  and the card says the report is missing either way",
           "injury report" in " ".join(game.get("caution_notes") or []), game.get("caution_notes"))
    game, _ = game_of(gone, "NE", 9, today="2026-11-08")
    ok("  held, it gives the model's answer each way and adjusts neither",
       ((game.get("reliability") or {}).get("if_playing") or {}).get("NE") == 0.5374 and ((game.get("reliability") or {}).get("if_out") or {}).get("NE") == 0.4207,
       game.get("reliability"))
    game, _ = game_of(dict(ne, rosters=[]), "NE", 9)
    ok("no roster, starter played last week: eligible, and the card says what would not show",
       game.get("no_bet") is None and "injured reserve this week would not show" in " ".join(game.get("caution_notes") or []),
       game.get("caution_notes"))
    only = [r for r in ne["rosters"] if r["team"] != "NE"]
    quiet = dict(ne, rosters=only, injuries=[r for r in ne["injuries"] if r["week"] != "16"])
    game, log = game_of(quiet, "NE", 14)
    ok("one club missing from the roster is that club's gap, and the log names it",
       "nothing for NE" in log and "No roster could be read (incomplete" in " ".join(game.get("caution_notes")),
       (game.get("caution_notes"), log[-200:]))

    # LEGITIMATELY EMPTY.
    def nobody(tables, week, teams=()):
        return dict(tables, injuries=[r for r in tables["injuries"]
                                      if not (r["week"] == str(week) and (not teams or r["team"] in teams))])
    game, log = game_of(nobody(ne, 9, ("NE",)), "NE", 9)
    ok("a club that lists nobody in a week others report has nobody hurt",
       (game.get("reliability"), game.get("caution_notes")) == (None, None) and "::warning::" not in log, game.get("caution_notes"))
    empty = dict(ne, injuries=None, rosters=None, players=None, stats=None)
    game, log = game_of(empty, "NE", 1)
    ok("week 1: nothing has been played, so nothing is missing",
       (game.get("reliability"), game.get("caution_notes"), game.get("no_bet")) == (None, None, None)
       and "::warning::" not in log, (game.get("caution_notes"), log[-200:]))

    # A REPORT THAT STOPPED UPDATING: last week's rows, none for this one.
    for week, day, held in ((9, "Sunday", True), (10, "Monday", True)):
        when = next(g for g in ne["games"] if g["week"] == str(week))
        weekday = datetime.date.fromisoformat(when["gameday"]).strftime("%A")
        game, _ = game_of(nobody(ne, week), "NE", week)
        ok("the day of a {} game with no status for either club: held".format(weekday),
           (game.get("no_bet") or {}).get("reason") == "unverified_starter", game.get("no_bet"))
        before = (datetime.date.fromisoformat(when["gameday"]) - datetime.timedelta(days=1)).isoformat()
        ok("  the day before, they are not due: eligible",
           game_of(nobody(ne, week), "NE", week, today=before)[0].get("no_bet") is None)
    thursday = dict(ne, games=[dict(g, gameday="2026-11-05") if g["week"] == "9" else g for g in ne["games"]])
    ok("  nor on the morning of a Thursday game (EDIT: week 9 moved to its Thursday)",
       game_of(nobody(thursday, 9), "NE", 9)[0].get("no_bet") is None)

    # ALL THREE GONE: nothing would show that the schedule names a man who sat.
    jax = case("2026_JAX")
    game, _ = game_of(dict(jax, injuries=None, rosters=None, players=None), "JAX", 16)
    note = " ".join(game.get("caution_notes") or [])
    ok("no statistics, no report, no roster: the schedule's Lawrence is not believed",
       (game.get("probables") or {}).get("away") == UNVERIFIED and game.get("no_bet") and "could not be read" in note, (game.get("probables"), note))
    ok("  and it says what the schedule claims", "the schedule says Trevor Lawrence started week 15" in note, note)


def test_missing_team_statistics_hold_every_game():
    """Season form is five of the model's seven inputs' worth of the score. With
    the file gone both models run on points margins alone, and said nothing."""
    ne = case("2026_NE")
    for label, tables, kw in (("404", dict(ne, stats=None), {}), ("empty", dict(ne, stats=[]), {}),
                              ("outage", ne, {"fail": ("stats",)}),
                              ("three weeks old", dict(ne, stats=[r for r in ne["stats"] if int(r["week"]) < 6]), {})):
        game, log = game_of(tables, "NE", 9, **kw)
        ok("team statistics {}: held back, and the reason is its own".format(label),
           ((game.get("no_bet") or {}).get("reason"), (game.get("reliability") or {}).get("why"))
           == ("missing_statistics", ["Team statistics unavailable"]) and "team statistics" in log,
           (game.get("no_bet"), log[-200:]))
    late = dict(ne, stats=[r for r in ne["stats"] if int(r["week"]) < 8])
    ok("  one week behind is what a Monday looks like: eligible", game_of(late, "NE", 9)[0].get("no_bet") is None)


def test_an_unverified_game_is_on_no_bet_list():
    """Every surface that recommends a bet, on a game with a strong lean: MIA @
    BUF, 2026 week 11, Willis on reserve and the roster that says so unread.
    EDIT: a price is added. The doubt is the same block whichever file caused it."""
    import bet_board
    import boost_log
    import generate_insights
    import roi_lab
    import signal_report
    mia, now = case("2026_MIA"), datetime.datetime(2026, 11, 20, 15, tzinfo=datetime.timezone.utc)
    mia["games"] += rows(FIXTURE["prior_2025"]["games"])
    got = {}
    for label, fail in (("known", ()), ("doubt", ("rosters",))):
        entity, _ = game_of(mia, "MIA", 11, fail=fail)
        entity = dict(entity, gamePk="g", sport="nfl", start_utc="2026-11-22T18:00:00Z",
                      odds={"home_ml": -205, "away_ml": 170, "provider": "DraftKings"})
        board = bet_board.build({"g": entity}, CONFIG, [])
        card = generate_insights._build_games_section({"g": entity}, {})[0]
        store = generate_insights._carry_forward_games_store({"g": entity}, {}, "2026-11-20T15:00:00Z", "2026-11-22")
        picks = signal_report.collect_picks(store, CONFIG, 0, False, "nfl")
        got[label] = dict(entity=entity, board=board, card=card, legs=boost_log.board_legs(board, now),
                          paper=next(roi_lab.paper(board, [dict(card, sport="nfl")], [], CONFIG, now)),
                          pick=picks[0] if picks else {"flags": None})
    known, doubt = got["known"], got["doubt"]
    ok("with every file read the game is a pick, a lean and two legs",
       known["card"]["best_angle"] and len(known["board"]["straight"] + known["board"]["parlay"]) == 1
       and len(known["legs"]) == 2 and not known["board"]["held"], known["board"])
    ok("IN DOUBT: no pick on the card", doubt["card"]["best_angle"] is None and doubt["card"]["no_bet"])
    ok("  the score is still shown: the lean is withheld, not hidden",
       doubt["entity"]["betting_signals"]["moneyline"]["score"] >= 50 and doubt["card"]["signal_scores"],
       doubt["entity"]["betting_signals"])
    ok("  no lean and no market leg, so no boosted ticket, single or price edge",
       [doubt["board"][k] for k in ("straight", "parlay", "legs")] == [[], [], []] and doubt["legs"] == [],
       doubt["board"])
    ok("  it is named as held back, with the reason",
       [(h["away"], h["home"], h["why"]) for h in doubt["board"]["held"]]
       == [("MIA", "BUF", ["MIA starting quarterback unverified"])], doubt["board"]["held"])
    ok("  not counted as a pick the book did not price", doubt["board"]["unpriced"] == 0)
    ok("  the paper trader passes, and says why",
       doubt["paper"]["selected"] is False and doubt["paper"]["reason"]
       == "Held back: MIA starting quarterback unverified", doubt["paper"]["reason"])
    ok("  the lean is still graded, and its row can be told apart",
       known["pick"]["flags"] == ["away_qb_out"] and doubt["pick"]["flags"] == ["unverified_starter"],
       (known["pick"]["flags"], doubt["pick"]["flags"]))


def test_which_word_is_the_official_one():
    """A designation for this week, a practice line, and last week's word are
    three different things, and the card must not blur them."""
    ne = case("2026_NE")
    ok("this week's designation is called official",
       "Drake Maye: Out" in look(ne, "NE", 13)[2]
       and "(official week 13 injury report)" in look(ne, "NE", 13)[2], look(ne, "NE", 13)[2])
    ok("  last week's is called carried forward, never official",
       "carried forward" in look(ne, "NE", 16)[2] and "(official week 15" not in look(ne, "NE", 16)[2],
       look(ne, "NE", 16)[2])
    ok("  and this week's never says carried forward", "carried forward" not in look(ne, "NE", 15)[2])


def test_empty_and_failed_inputs():
    ne, phi = case("2026_NE"), case("2026_PHI")
    out, _, note = look(ne, "NE", 15, fail=("rosters",))
    ok("NO ROSTER FILE: the slate still builds, on the injury report", out is True, note)
    _, log = build(ne, "2026-12-21", fail=("rosters",))
    ok("  and the log says so", "roster" in log.lower(), log[-300:])
    ok("  reserve is unknown then, not guessed", look(phi, "PHI", 13, fail=("rosters",))[0] is False)
    ok("  a season with no roster release yet builds too",
       look(dict(ne, rosters=None), "NE", 15)[0] is True)
    out, named, note = look(ne, "NE", 1)
    ok("week 1: nobody has started, so nobody is named or ruled out",
       (out, named, note) == (False, None, ""), (out, named, note))

    # The roster release before 2016 marks men on reserve in weeks they
    # started (47 of them in 2010), so it must not be read there.
    session = Session({"rosters": phi["rosters"]})
    getter = getattr(nfl, "get_qb_reserve", None)
    ok("rosters before 2016 are never read",
       getter is not None and getter(session, 2015) == [] and session.urls == [], session.urls)

    # EDIT: the starter of the game being predicted, overwritten. games.csv
    # holds the man who really started; reading him would be reading the answer.
    peek = copy.deepcopy(ne)
    for g in peek["games"]:
        if g["week"] == "14":
            for k in ("home_qb_id", "away_qb_id"):
                g[k] = "00-0039851"
    ok("the game's own starter column is never read", look(peek, "NE", 14) == look(ne, "NE", 14))


def main():
    for fn in (test_the_win_model_gets_every_input_it_was_graded_on,
               test_an_absence_lasts_as_long_as_it_lasts, test_a_returning_starter,
               test_a_changed_quarterback_is_not_an_absence, test_the_playoffs,
               test_reports_that_conflict, test_before_this_weeks_statuses_are_out,
               test_the_card_never_starts_a_man_it_rules_out,
               test_the_schedule_names_men_who_did_not_play,
               test_missing_statistics_are_not_evidence_that_he_played,
               test_an_unread_roster_is_not_a_clean_bill_of_health,
               test_a_file_that_is_not_there_is_not_good_news, test_missing_team_statistics_hold_every_game,
               test_an_unverified_game_is_on_no_bet_list, test_which_word_is_the_official_one,
               test_empty_and_failed_inputs):
        fn()
    if failures:
        print("FAILED ({} of {} checks)".format(len(failures), checks))
        for f in failures:
            print("  " + f[:400])
        return 1
    print("nfl live inputs: all {} checks pass".format(checks))
    return 0


if __name__ == "__main__":
    sys.exit(main())
