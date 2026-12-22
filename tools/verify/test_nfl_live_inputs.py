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

Every quarterback case runs through build_game_entities on the club's own
season, so the test reads what the site would have printed and does not care
how the rule is written.

Fixture: nfl_live_inputs_fixture.json, REAL and unedited nflverse rows
(provenance inside). Edits are made in this file, each marked at its test,
where no capture exists: a traded quarterback hurt at his new club, a midweek
report (the final one with its game statuses blanked), a roster not yet
published, and the predicted game's own starter overwritten to prove it is
never read.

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
"""

import contextlib
import copy
import csv
import io
import json
import os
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
                           ("injuries_", "injuries"), ("roster_weekly", "rosters")):
            if part in url:
                if name in self.fail:
                    raise requests.ConnectionError("roster release unavailable")
                return Response(self.tables.get(name))
        raise requests.ConnectionError("offline: " + url)


class Response:
    def __init__(self, data):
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


def build(tables, gameday, fail=()):
    """(entities, printed text) from the live builder on `gameday`."""
    session, real = Session(tables, fail), requests.Session
    log = io.StringIO()
    requests.Session = lambda: session
    try:
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            entities, _, _ = nfl.build_game_entities(CONFIG, gameday, {})
    except Exception as exc:  # noqa: BLE001 -- a lost slate is a failed check, not a crash
        return {}, "RAISED {}: {}".format(type(exc).__name__, exc)
    finally:
        requests.Session = real
    return entities, log.getvalue()


def case(key):
    return {k: rows(v) for k, v in FIXTURE["cases"][key].items()}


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
    ok("first missed game: NE without Maye, week 13", look(ne, "NE", 13)[0] is True)
    ok("SECOND missed game, the backup having started: week 14", look(ne, "NE", 14)[0] is True)
    out, named, note = look(ne, "NE", 15)
    ok("THIRD: NE at KC, 2026-12-21, the game that exposed it", out is True)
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
    ok("Hurts on reserve, week 13, four missed", look(phi, "PHI", 13)[0] is True)
    ok("  still out in week 14, at exactly half the starts", look(phi, "PHI", 14)[0] is True)
    out, named, _ = look(phi, "PHI", 15)
    ok("IT EXPIRES when the season's numbers are mostly the backup's: week 15", out is False)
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
    ok("  and the note names the roster it read, not this week's", "(week 11 roster)" in note, note)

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
       "Drake Maye: Out last game, no week 16 game status yet" in note, note)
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
    jax = case("2026_JAX")
    ok("a man who PLAYED through his Out is not carried: Lawrence, week 16",
       look(jax, "JAX", 16)[:2] == (False, "Trevor Lawrence"), look(jax, "JAX", 16))
    mia = case("2026_MIA")
    ok("only Out carries, not Questionable: Willis, week 16", look(mia, "MIA", 16)[0] is False)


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
               test_reports_that_conflict, test_before_this_weeks_statuses_are_out, test_empty_and_failed_inputs):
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
