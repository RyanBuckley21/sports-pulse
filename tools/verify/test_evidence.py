"""What kind of number is it? The one standard for every performance figure
(evidence.py, web/insights/evidence.js).

    python3 -m tools.verify.test_evidence

WHAT IS PINNED, and why each would fail in silence:
  * ONE SET OF WORDS. The page and the pipeline define the kinds the same way.
  * EVERY RETURN WRITTEN CARRIES A KIND. The board, the ticket record, the comparison
    data and the verified record are built from fixtures and searched for one without.
  * ONLY A BET CAN BE VERIFIED. The record counts what the Picks tab told people to
    bet and nothing else, and agrees with the weekly report's own table.
  * THE REPORTS SAY IT TOO. No printed return without the word, in any of them.
  * NO RECORD AND AN UNREAD ONE ARE DIFFERENT, and neither stops the page.

What a reader sees is run.js's `evidence` group: it opens every fold on every tab.
No network.

SABOTAGE-CHECKED: see the table in tools/verify/README.md ("evidence").
"""

import contextlib
import copy
import datetime
import io
import json
import os
import re
import sys
from unittest import mock

import bet_board
import boost_log
import decision_log
import evidence
import line_shop
import roi_lab
import signal_report
from tools import roi_dashboard
from tools.verify import make_fixture

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.join(ROOT, "tools", "verify")
passed = failed = 0


def ok(name, cond, got=""):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
        print("FAIL  {}   {}".format(name, str(got)[:900]))


def section(fn):
    try:
        fn()
    except Exception as exc:  # noqa: BLE001 -- a crash is one named failure
        ok("{} ran to the end".format(fn.__name__), False, "{}: {}".format(type(exc).__name__, exc))


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as fh:
        return fh.read()


LEDGER = json.load(open(os.path.join(HERE, "market_band_fixture.json")))["rows"]
REGRADE = json.load(open(os.path.join(HERE, "regrade_fixture.json")))["rows"]


def test_one_set_of_words():
    script = read("web", "insights", "evidence.js")
    page = {k: tuple(json.loads("[" + v + "]")) for k, v in re.findall(r'^    (\w+): \[(".*")\]', script, re.M)}
    ok("the page and the pipeline define the five kinds in the same words", page == dict(evidence.KINDS) and len(page) == 5, page)
    ok("a kind nobody defined is hypothetical, never better", evidence.label("certain") == "Hypothetical" == evidence.label(None))
    deploy = read(".github", "workflows", "deploy-pages.yml")
    ok("the script is loaded before the pages that use it, and cache-busted", read("web", "index.html").index("evidence.js") < read("web", "index.html").index("roi.js") and
       re.search(r"for ref in [^;]*\bevidence\.js\b", deploy) is not None)


def test_every_return_carries_a_kind():
    find = evidence.unlabelled
    ok("the search finds a bare return, wherever it sits", find({"a": {"roi": .1, "n": 3}, "b": [{"units": 2}]}) == ["a/roi", "b/0/units"], find({"a": {"roi": .1, "n": 3}, "b": [{"units": 2}]}))
    ok("  is satisfied by a kind on it or above it", find({"evidence": "hypothetical", "a": {"roi": .1}}) == [] and find({"a": {"evidence": "verified", "roi": .1}}) == [])
    ok("  not by a word that is no kind", find({"evidence": "certain", "roi": .1}) == ["roi"])
    ok("  and an empty figure claims nothing", find({"roi": None}) == [])
    table = bet_board.record_table(REGRADE)
    lean = bet_board.lean_record(table)
    ok("the graded picks", lean and find(lean) == [] and all(r.get("evidence") == "hypothetical" for r in lean.values()), lean)
    r = lean["cfb"]
    ok("  carry what their prices needed, to set the wins beside", abs(r["needed"] - sum(b for b, _ in table["cfb"]) / len(table["cfb"])) < 1e-4 and .5 < r["needed"] < 1, r)
    ok("the ticket record", find(boost_log.summary([])) == [] and boost_log.summary([]).get("evidence") == "hypothetical")
    config = signal_report.load_config()
    with contextlib.redirect_stdout(io.StringIO()), mock.patch.object(roi_lab, "forward", lambda history, quotes: {
            "variants": {"nba": {"current": {"n": 1, "roi": .5}}}, "promos": {}, "roi": .1, "observations": 1, "n": 1, "pending": 0, "last_quote_clv": None, "clv_n": 0}), \
            mock.patch.object(line_shop, "load", lambda: []):
        data = roi_dashboard.dataset(roi_lab.ledger(REGRADE), config)
    ok("the comparison data, archive and all", len(data["reports"]) > 8 and find(data) == [], find(data)[:5])
    ok("  whole and hypothetical", data["evidence"] == "hypothetical" and "verified" not in json.dumps(data))
    bare = {k: v for k, v in data.items() if k != "evidence"}
    ok("  and without its one label the search finds hundreds, so it is reading them", len(find(bare)) > 200, len(find(bare)))
    ok("each arm of the forward replay says what its prices needed", roi_lab.metrics([{"date": "d", "decimal": 1.5, "won": 1}, {"date": "d", "decimal": 2.0, "won": 0}])["needed"] == .583333)
    ok("  and none is claimed for an empty one", roi_lab.metrics([])["needed"] is None)


def test_only_a_bet_is_verified():
    logs = {}
    sets = make_fixture._picks(logs)
    for name, bets in (("morning", 0), ("bet", 1)):
        rows = logs[name]
        got = evidence.betting_record(rows)
        games = decision_log.games(rows)
        ok("{}: {} games recorded, {} bets".format(name, len(games), bets), got["games"] == len(games) > 5 and got["bets"] == bets and got["evidence"] == "verified", got)
        passes = [g for g in games if g["status"] == "NO BET"]
        ok("  and none of its {} passes is in it".format(len(passes)), passes and got["won"] + got["lost"] + got["pushed"] + got["given_back"] + got["waiting"] == bets, got)
    ok("the one bet lost: one unit, and nothing else", (got["won"], got["lost"], got["units"], got["roi"]) == (0, 1, -1.0, -1.0), got)
    line = re.search(r"\| Recommended bets \| All time \| (\d+) \| (\d+)–(\d+)–(\d+) \| (\d+) / (\d+) \| (\S+) \|", sets["bet"]["report"])
    ok("  as the weekly report counts it", line and [int(x) for x in line.groups()[:6]] == [got["bets"], got["won"], got["lost"], got["pushed"], got["given_back"], got["waiting"]] and
       float(line.group(7).replace("−", "-")) == got["units"], line and line.groups())
    none = evidence.betting_record([])
    ok("nothing recorded: no date, no bets and no return, not a zero", none["since"] is None and none["bets"] == 0 and none["roi"] is None, none)


def test_an_unread_record_is_said():
    block = {"cards": [1]}
    out = io.StringIO()
    with contextlib.redirect_stdout(out), mock.patch.object(decision_log, "load", side_effect=OSError("gone")):
        try:
            got = evidence.attach(copy.deepcopy(block))
        except OSError:
            got = {"cards": None, "betting_record": {}}
    ok("a log that cannot be read: the cards stay, the record says so, the run warns", got["cards"] == [1] and "gone" in got["betting_record"].get("unread", "") and
       "bets" not in got["betting_record"] and "::warning" in out.getvalue(), (got, out.getvalue()))
    with mock.patch.object(decision_log, "load", lambda: []):
        ok("  and one that can: the count", evidence.attach(copy.deepcopy(block))["betting_record"]["bets"] == 0)
    for name in ("generate_insights.py", "line_shop.py"):
        built, attached = (len(re.findall(p, read(name))) for p in (r"prediction_cards\.build\(", r"evidence\.attach\(prediction_cards\.build\("))
        ok("  {} builds the cards with it every time".format(name), built == attached == 1, (built, attached))


def test_the_reports_say_it():
    config = signal_report.load_config()
    graded = signal_report.alltime_lines(LEDGER) + signal_report.alltime_lines(REGRADE)
    tickets = boost_log.report([]).splitlines()
    shop = line_shop.report([], config).splitlines()
    ok("no report prints ROI", not [l for l in graded + tickets + shop if re.search(r"\bROI\b", l)])
    paid = [i for i, l in enumerate(graded) if "would have returned" in l]
    ok("the grading report's returns are would-have-beens, the first of each block labelled", len(paid) >= 4 and any(graded[i].startswith("Hypothetical:") for i in paid) and
       not [l for l in graded if re.search(r"(?<!have )returned [+-]", l)], [graded[i] for i in paid])
    first = next(l for l in graded if l.startswith("Against the market: "))
    ok("  wins beside what the prices needed, with no return on that line", "prices needed" in first and "return" not in first, first)
    ok("  and the share right is called forecast accuracy", graded[1].strip().startswith("(forecast accuracy:"), graded[:2])
    ok("the ticket report opens with the word", tickets[0].startswith("HYPOTHETICAL."), tickets[0])
    record = line_shop._record([(True, .6, .7, .01), (False, .5, -1.0, .01)])
    ok("a price edge would have returned, it did not return", "would have returned -15.0%" in record, record)


def test_the_words_a_page_may_not_use():
    pages = {n: read("web", "insights", n) for n in ("bets.js", "picks.js", "roi.js", "insights.js")}
    # Quoted text only: the comments record what the page used to say.
    code = {n: "\n".join(re.sub(r"(^|\s)//.*", "", l) for l in s.splitlines()) for n, s in pages.items()}
    said = {n: " ".join(a or b for a, b in re.findall(r'"([^"\n]*)"|\'([^\'\n]*)\'', s)) for n, s in code.items()}
    bad = {n: re.findall(r"[^.]{0,40}(?:\bROI\b|lost money|\bunproven\b|guarantee|profitable)[^.]{0,20}", t) for n, t in said.items()}
    ok("no page calls a simulation ROI, a loss of money, or proven", not any(bad.values()), bad)


if __name__ == "__main__":
    for t in (test_one_set_of_words, test_every_return_carries_a_kind, test_only_a_bet_is_verified, test_an_unread_record_is_said, test_the_reports_say_it, test_the_words_a_page_may_not_use):
        section(t)
    print("{} checks pass".format(passed) if not failed else "{} pass, {} FAIL".format(passed, failed))
    sys.exit(1 if failed else 0)
