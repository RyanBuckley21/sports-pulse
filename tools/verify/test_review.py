"""The independent reviewer (experiment/review.py): it argues, it never edits.

    python3 -m tools.verify.test_review

Fixture: review_fixture.json, five rows written by the forward test's own
capture on 2026-12-22, unedited. Each edit below is made here and named.

SABOTAGE-CHECKED: see the table in tools/verify/README.md ("reviewer").
"""

import copy
import datetime
import json
import os
import sys
import tempfile

from collect import store
from experiment import capture, feeds, report, review, settle

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "review_fixture.json"), encoding="utf-8") as fh:
    ROWS = {(r["sport"], r["home"]): r for r in json.load(fh)["rows"]}
passed = failed = 0


def ok(name, cond, got=""):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
        print("FAIL  {}   {}".format(name, got))


def section(fn):
    try:
        fn()
    except Exception as exc:  # noqa: BLE001 -- a crash is one named failure
        ok("{} ran to the end".format(fn.__name__), False, "{}: {}".format(type(exc).__name__, exc))


def row(sport, home, **edit):
    return dict(copy.deepcopy(ROWS[sport, home]), **edit)


def codes(made, material=None):
    return [o["code"] for o in made["objections"] if material is None or o["material"] == material]


def one(made, code):
    return next((o for o in made["objections"] if o["code"] == code), None)


def priced(r, fair_home):
    """The row with DraftKings' no-vig chance set, and nothing else."""
    r["market"]["decision"]["fair_home"] = fair_home
    return r


def test_it_only_argues():
    for key, r in ROWS.items():
        before = copy.deepcopy(r)
        made = review.review(r, key[0] + "_ensemble")
        p = r["models"][key[0] + "_ensemble"]["prob"]
        ok("{}: reviewing leaves the prediction as it was".format(key), r == before)
        ok("{}: the chance and the side are the model's own".format(key),
           abs(made["chance"] - max(p, 1 - p)) < 1e-6 and made["pick"] == (r["home"] if p > .5 else r["away"]), made["chance"])
        ok("{}: asked again with nothing changed, the model says the same".format(key),
           abs(review.ask(key[0], r["inputs"]) - p) < 2e-4, (review.ask(key[0], r["inputs"]), p))
    r = priced(row("nfl", "DAL"), .44)
    for m in r["models"].values():
        m["prob"] = .44
    r["models"]["nfl_ensemble"].update(spread=0.0, members=[.44] * 3)
    made = review.review(r, "nfl_ensemble")
    ok("every model agreeing earns nothing: no objection, and no more confidence",
       made["verdict"] == "No material objection" and made["chance"] == .56 and "other_models" not in codes(made), made)
    r["models"]["nfl_ensemble"]["spread"] = 2.0
    ok("members far apart is not an objection either", review.review(r, "nfl_ensemble")["objections"] == made["objections"])
    ok("no pick, no review", review.review(row("cfb", "ORST", models={}), "cfb_ensemble") is None)


def test_the_market():
    base = row("nfl", "PIT")["models"]["nfl_ensemble"]["prob"]
    made = review.review(priced(row("nfl", "PIT"), base - .051), "nfl_ensemble")
    ok("five points above the market is material", codes(made, True) == ["market"] and one(made, "market")["points"] == 5.1, made["objections"])
    ok("  and it leads", made["strongest"]["code"] == "market" and made["verdict"] == "1 material objection")
    ok("  with its history", "In 700 past picks" in one(made, "market")["text"] and "won 52%" in one(made, "market")["text"])
    made = review.review(priced(row("nfl", "PIT"), base - .049), "nfl_ensemble")
    ok("just under five is listed and is not material", "market" in codes(made, False) and not codes(made, True), made["objections"])
    made = review.review(priced(row("nfl", "PIT"), base + .10), "nfl_ensemble")
    ok("a market that likes the side more is no objection, and no praise", "market" not in codes(made), made["objections"])
    ok("a market on the other side is said in words", "prefers the other side" in one(
        review.review(priced(row("nfl", "PIT"), .41), "nfl_ensemble"), "market")["text"])
    said = one(review.review(row("cfb", "ORST"), "cfb_ensemble"), "market")
    ok("  and is not said when it only likes the side less", said["material"] and "prefers" not in said["text"], said)
    made = review.review(row("nfl", "KC"), "nfl_ensemble")
    ok("no price: said, not material", "no_market" in codes(made, False), made["objections"])


def test_which_leads():
    r = row("nba", "OKC", games=2, availability={"home": [], "away": []})
    p = r["models"]["nba_ensemble"]["prob"]
    r["market"]["decision"] = {"fair_home": p - .08, "home": 100, "away": -120}
    made = review.review(r, "nba_ensemble")
    ok("of two material objections, the one with more at stake leads",
       codes(made, True) == ["market", "early"] and made["strongest"]["code"] == "market", made["objections"])
    r["market"]["decision"]["fair_home"] = p + .02
    squad = r["what_if"]["home"]
    r["availability"]["home"] = [[m["name"], "G", "Day-To-Day", "t", m["id"]] for m in squad if m["last"]]
    made = review.review(r, "nba_ensemble")
    ok("a material objection leads a bigger untested one",
       one(made, "doubtful")["points"] > 3.7 and made["strongest"]["code"] == "early", made["objections"])
    f = ROWS["nfl", "DAL"]["inputs"]
    ok("levelling rest leaves the running game alone", "repa_off" in f and
       {k for k, v in review.without(dict(f, rest=3.0), review.GROUPS["nfl"]["rest"]).items() if v != dict(f, rest=3.0)[k]} == {"rest"})


def test_season_and_inputs():
    r = row("nba", "OKC", games=4)
    made = review.review(r, "nba_ensemble")
    ok("NBA, fourth game: material, by the measured 3.7 points", one(made, "early")["material"] and one(made, "early")["points"] == 3.7, made["objections"])
    ok("NBA, fifth game: not", "early" not in codes(review.review(row("nba", "OKC", games=5), "nba_ensemble")))
    made = review.review(row("nfl", "DAL", games=1), "nfl_ensemble")
    ok("NFL, second game: listed, never material: past seasons show no shortfall", one(made, "early") and not one(made, "early")["material"], made["objections"])

    r = row("nfl", "DAL", why_not=["JAX starting quarterback unverified"])
    made = review.review(r, "nfl_ensemble")
    o = one(made, "starter_unverified")
    ok("an unverified starter is material and gives the model's answer both ways",
       o["material"] and "56%" in o["text"] and "65%" in o["text"] and o["points"] == round(100 * abs(
           r["models"]["nfl_ensemble"]["prob"] - r["what_if"]["away"]["prob_if_not"]), 1), o)
    made = review.review(row("cfb", "ORST", why_not=["plays of a finished STAN game"]), "cfb_ensemble")
    ok("a missing input is material, and leads whatever else is said", made["strongest"]["code"] == "missing_input"
       and "market" in codes(made, True), made["strongest"])
    made = review.review(row("nfl", "DAL"), "nfl_ensemble")
    ok("statistics that barely repeat: an objection worth under a point is dropped", "unrepeatable" not in codes(made), made["objections"])
    r = row("nfl", "PIT")
    r["inputs"]["torate_net"] = r["inputs"]["torate_off"] = -r["inputs"]["torate_off"] - .2
    level = review.ask("nfl", review.without(r["inputs"], review.NOISE["nfl"]))
    ok("levelling them removes them all, and nothing else", all(
        review.without(r["inputs"], review.NOISE["nfl"])[k] == (0.0 if k.split("_")[0] in ("st", "torate", "rz") else v)
        for k, v in r["inputs"].items()) and 0 < level < 1)
    ok("the NBA has no such statistic, so no such objection", "unrepeatable" not in codes(review.review(row("nba", "OKC"), "nba_ensemble")))


def test_who_is_out():
    r = row("nba", "OKC")
    star, r["availability"] = r["what_if"]["home"][0], {"home": [], "away": []}
    clean = review.review(r, "nba_ensemble")
    ok("nobody listed: no injury objection, and nothing called unknown about it",
       not {"ruled_out", "doubtful"} & set(codes(clean)) and not any("injury" in u for u in clean["unknown"]), clean["unknown"])
    r["availability"]["home"] = [[star["name"], "G", "Out", "t", star["id"]]]
    o = one(review.review(r, "nba_ensemble"), "ruled_out")
    feats = dict(r["inputs"], lst=r["inputs"]["lst"] - star["worth"])
    ok("a star ruled out: the model's own answer without him", o and "{:.0f}%, not".format(100 * review.ask("nba", feats)) in o["text"]
       and star["name"] in o["text"], o)
    man = r["what_if"]["home"][2]
    r["availability"]["home"] = [[man["name"], "C", "Out", "t", man["id"]]]
    o = one(review.review(r, "nba_ensemble"), "ruled_out")
    ok("a lesser man ruled out: said, but not material while the pick stands", o and not o["material"], o)
    r["availability"]["home"] = [[star["name"], "G", "Out", "t", star["id"]]]
    second = r["what_if"]["home"][1:4]
    r["availability"]["home"] += [[m["name"], "G", "Out", "t", m["id"]] for m in second]
    for m in r["what_if"]["home"][1:4]:
        m["last"] = True
    o = one(review.review(r, "nba_ensemble"), "ruled_out")
    ok("four regulars ruled out: the pick flips, and it is material", o["material"] and o["basis"] == "fact", o)
    r = row("nba", "OKC")
    r["what_if"]["home"][0]["last"] = False
    r["availability"] = {"home": [[star["name"], "G", "Out", "t", star["id"]]], "away": []}
    ok("a man already missing last time is already counted", "ruled_out" not in codes(review.review(r, "nba_ensemble")))
    r = row("nba", "OKC", availability={"home": [[star["name"], "G", "Day-To-Day", "t", star["id"]]], "away": []})
    o = one(review.review(r, "nba_ensemble"), "doubtful")
    ok("a doubtful star is a doubt, not an absence", o and not o["material"] and "If this side's all sit" in o["text"], o)
    r["availability"] = {"home": [], "away": [["Cade Cunningham", "G", "Out", "t", r["what_if"]["away"][0]["id"]]]}
    r["what_if"]["away"][0]["last"] = True
    ok("the other side's star out is no argument against this pick", "ruled_out" not in codes(review.review(r, "nba_ensemble")))
    ok("no answer from the injury list is unknown, not nobody hurt",
       any("No injury list has answered" in u for u in review.review(row("nba", "OKC", availability=None), "nba_ensemble")["unknown"]))

    r = row("nfl", "KC")
    side = "home" if r["models"]["nfl_ensemble"]["prob"] > .5 else "away"
    name = r["starters"][side]["name"]
    r["availability"] = {"home": [], "away": [], side: [[name, "QB", "Questionable", "t", "1"]]}
    o = one(review.review(r, "nfl_ensemble"), "starter_listed")
    ok("a questionable starter on the side picked: what if he sits", o and name in o["text"] and not o["material"], o)
    r["availability"] = {"home": [], "away": [], side: [["Somebody Else", "WR", "Questionable", "t", "1"]]}
    ok("  another man's listing is not his", "starter_listed" not in codes(review.review(r, "nfl_ensemble")))
    made = review.review(row("cfb", "ORST"), "cfb_ensemble")
    ok("college: opt-outs and quarterbacks are named as unknown", len([u for u in made["unknown"] if "opt-outs" in u or "quarterback" in u]) == 2, made["unknown"])


def test_what_would_change_it():
    made = review.review(row("nfl", "KC"), "nfl_ensemble")
    ok("NFL: each starter is a condition, with the model's answer", "Patrick Mahomes does not start for KC: the model would say 70%." in made["invalidated_by"], made["invalidated_by"])
    r = row("nfl", "KC")
    r["starters"]["home"]["name"] = None
    ok("  an unnamed starter is one too", "KC's starter is named, whoever he is." in review.review(r, "nfl_ensemble")["invalidated_by"])
    made = review.review(priced(row("nfl", "DAL"), .40), "nfl_ensemble")
    ok("the price beyond which it is no bet is the market's own chance, not the model's",
       any("shorter than -150" in c for c in made["invalidated_by"]), made["invalidated_by"])


def test_the_record():
    now = datetime.datetime(2026, 12, 27, 14, tzinfo=datetime.timezone.utc)
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, capture.FILE)
        store.append(path, [row("nfl", "DAL"), row("nfl", "PIT", start="2026-12-27T13:00:00Z"), row("nfl", "KC", pilot=False)])
        before = open(path, "rb").read()
        held, sys.stdout = sys.stdout, open(os.devnull, "w", encoding="utf-8")
        try:
            first = review.run(d, now)
            again = review.run(d, now)
        finally:
            sys.stdout.close()
            sys.stdout = held
        ok("both forecasters are reviewed, once", len(first) == 4 and again == [] and
           {r["forecaster"] for r in first} == {"nfl_ensemble", "production"}, [r["key"] for r in first])
        ok("nothing is reviewed after the start", not any("|401873" in r["key"] and r["pick"] in ("PIT", "CAR") for r in first))
        ok("the predictions file is untouched", open(path, "rb").read() == before)
        ok("a pilot's review is a pilot", {r["pilot"] for r in first if r["prediction"] == ROWS["nfl", "DAL"]["key"]} == {True})
        end = {r: "home" for r in ("DAL", "KC")}
        store.append(os.path.join(d, settle.FILE), [
            {"key": "nfl|" + ROWS["nfl", h]["id"], "status": "final", "winner": w} for h, w in end.items()])
        ok("only counted rows are judged", {p["review"]["prediction"] for p in review.joined(d)} == {ROWS["nfl", "KC"]["key"]})

    def pick(i, flagged, won, chance=.65):
        return {"review": {"objections": [{"code": "market"}] if flagged else []}, "won": won, "chance": chance,
                "slate_date": "2026-12-{:02d}".format(1 + i % 28), "profit": .5 if won else -1.0}
    few = [pick(i, i < 10, i >= 10 and i % 2 == 0) for i in range(40)]
    w = review.worth(few, "market")
    ok("the arithmetic of skipping flagged picks", 
       (w["flagged"], w["won"], w["accuracy_all"], w["accuracy_kept"], w["roi_flagged"], w["roi_kept"]) == (10, 0, .375, .5, -1.0, -.25), w)
    ok("ten flagged picks prove nothing", w["word"] == "10 of 500 needed", w["word"])
    bad = [pick(i, i < 560, (i // 28) % 20 < 10 if i < 560 else (i // 28) % 20 < 13) for i in range(1680)]
    ok("five hundred that fall short, beyond the rest: earns its place", review.worth(bad, "market")["word"] == "earns its place", review.worth(bad, "market"))
    fine = [pick(i, i < 560, (i // 28) % 20 < 13) for i in range(1680)]
    ok("five hundred that win what they said: has not helped", review.worth(fine, "market")["word"] == "has not helped", review.worth(fine, "market"))


def test_the_evidence_is_written_down():
    with open(os.path.join(feeds.HERE, "research", "README.md"), encoding="utf-8") as fh:
        page = fh.read()
    for sport, label in (("nfl", "NFL"), ("nba", "NBA"), ("cfb", "College")):
        said, won, n = review.MARKET_HISTORY[sport]
        ok("{}: the market history quoted is the one measured".format(label),
           "| {} | {:,} | {:.1f}% | {:.1f}% |".format(label, n, 100 * said, 100 * won) in page)
    ok("the plan for judging a warning is published", "{} flagged picks".format(review.PLAN_FLAGGED) in page)
    ok("the same two forecasters the forward test compares", review.names_of("nba") == (
        report.PLAN["nba"]["challenger"], report.PLAN["nba"]["production"]))


if __name__ == "__main__":
    for t in (test_it_only_argues, test_the_market, test_which_leads, test_season_and_inputs, test_who_is_out, test_what_would_change_it,
              test_the_record, test_the_evidence_is_written_down):
        section(t)
    print("{} checks pass, {} failed".format(passed, failed))
    sys.exit(1 if failed else 0)
