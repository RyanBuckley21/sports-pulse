"""The later price checks, switched off and switched on, through the real workflow files.

Run: python3 -m tools.verify.test_price_switch   (from the repo root)

WHY THIS IS PINNED. Turning the checks on is one word in config.yaml, and until the owner's
reviewer turned it (2026-12-22) nobody had: both new suites failed, and with it off a
morning bet still started the hour-long price follower. The functions were tested. The
switch, the workflows and the file that would be deployed were not.

  * BOTH POSITIONS, SAME FILE. config.yaml as committed, with that one word changed. The
    suites that read it pass either way.
  * OFF MEANS OFF. Noon, 6 PM, the owner's button and a morning bet: nothing is bought,
    published, followed or written down by the study.
  * ON, THE WHOLE CHAIN RUNS: bought, committed, published, read back, followed. What the
    recorder could not find is published again once, and is then an error in red.
  * THE THIRD ADDED BET ASKS FOR THE OWNER THE SAME HOUR, not at the end of its week.
  * ONE BET, FOLLOWED TO THE END: shown, recorded, settled, its score corrected, graded
    again, and in the weekly report and the study's with its closing price or without.

How it runs them is in price_job.py. The day is price_day's: real games, prices and final
scores of 2026-12-20. MADE UP, and marked: the later prices, one wrong first score and the
closing prices.

SABOTAGE: see tools/verify/README.md, "The switch"."""

import concurrent.futures
import difflib
import os
import subprocess
import sys
import tempfile

from tools.verify import price_day as D
from tools.verify import price_job as J

at = D.at
_passed, _failed = 0, []


def ok(name, cond, detail=""):
    global _passed
    if cond:
        _passed += 1
        print("ok   " + name)
    else:
        _failed.append(name)
        print("FAIL " + name + (" -- {}".format(detail) if detail != "" else ""))


DAILY = dict(only=("Regenerate stats and signals", "Capture and settle line prices", "Commit stats and signals"), given={"hold": {"outcome": "success", "outputs": {"hold": "false"}}})
CIN, NYG, OKC = "2026_15_CIN_CAR", "2026_15_CLE_NYG", D.OKC
# MADE UP: at noon nine books moved on two NFL games and DraftKings had not, and at 6 PM on a third.
NOON = {CIN: {"others": (205, -250)}, NYG: {"others": (-200, 170)}}
EVENING = dict(NOON, **D.LAG)


def morning(world, when=at(5, 3), moves=None):
    world.set(now=when.isoformat(), moves=moves or {})
    return world.run("daily-stats-and-grade.yml", **DAILY) and world.run("deploy-pages.yml") and world.run("record-picks.yml"), world.drain()


def cron(world, when, moves=None):
    world.set(now=when.isoformat(), **({} if moves is None else {"moves": moves}))
    return world.run("check-prices.yml"), world.drain()


def tap(world, when, who=J.OWNER):
    world.set(now=when.isoformat())
    return world.run("check-prices-now.yml", actor=who), world.drain()


def did(world, workflow):
    return {step: outcome for name, step, outcome in world.get()["steps"] if name == workflow}


def bets(world):
    return [(r["id"], k) for r in world.decisions() if r["type"] == "decision" for k, s in r["sides"].items() if s["status"] == "BET"]


def registered(world):
    """The study filed as its owner would have it: by its own command, committed."""
    folder = world.checkout()
    for line in ("rm -f data/price_study.jsonl", "python3 price_study.py --register", "git add data/price_study.jsonl",
                 "git -c user.name=t -c user.email=t@example.com commit -qm registered", "git push -q origin main"):
        subprocess.run(["bash", "-ec", line], cwd=folder, env=world.env(folder, {}), check=True, capture_output=True)
    return world


def off(root):
    w, out = J.World.make(root, False, at(5)), {}
    out["morning"] = morning(w, moves=D.LAG)            # a bet, at 5 AM
    out["asked"] = len(w.get()["asked"])
    out["noon"], out["evening"] = cron(w, at(12, 1)), cron(w, at(18, 1))
    out["tap"] = tap(w, at(15, 0))
    return w, out


def on(root):
    w, out = registered(J.World.make(root, True, at(5, day=19))), {}
    out["first"] = cron(w, at(12, 1, day=19))
    out["began"] = w.rows("data/price_study.jsonl")
    out["asked first"] = list(w.get()["asked"])
    out["morning"] = morning(w)
    out["noon"] = cron(w, at(12, 1), NOON)
    out["steps at noon"] = did(w, "price-check.yml")
    out["bets at noon"], out["reviews at noon"] = bets(w), w.text("reports/price-checks/review.md")
    out["stranger"] = tap(w, at(15, 0), "somebody-else")
    # Five: three sports at 5 AM, and at noon the two that still had a game in range.
    out["asked before six"] = len(w.get()["asked"])
    out["evening"] = cron(w, at(18, 1), EVENING)
    out["review"], out["page"] = w.text("reports/price-checks/review.md"), w.page()["data"]["insights"]["price_checks"]
    out["twice"], out["asked"] = cron(w, at(18, 40)), len(w.get()["asked"])
    final = {k: v for k, v in D.FINAL.items() if v}
    wrong = dict(final, **{"nfl|" + NYG: ["final", dict(final["nfl|" + NYG][1], home_score=13, away_score=21, result="A")]})     # MADE UP: posted the wrong way round
    w.set(now=at(9, day=21).isoformat(), results=wrong)
    w.run("record-picks.yml")
    out["settled"] = [r for r in w.decisions() if r["type"] == "result"]
    w.set(now=at(9, day=22).isoformat(), results=final, closings={"nba|" + OKC: [130, -155]})
    w.run("record-picks.yml")
    out["corrected"] = [r for r in w.decisions() if r["type"] == "correction"]
    out["weekly"] = w.text("reports/learning/weekly-2026-12-22.md")
    w.set(now=at(9, day=27).isoformat())
    w.run("record-picks.yml")
    names = subprocess.run(["git", "ls-tree", "-r", "--name-only", "main", "reports/price-checks"], cwd=w.origin, capture_output=True, text=True).stdout.split()
    out["reports"], out["study"] = names, [w.text(n) for n in names if "review" not in n]
    return w, out


def gap(builds):
    """A noon check whose page lost its three NBA cards, for that many builds."""
    def go(root):
        w = registered(J.World.make(root, True, at(5, day=19)))
        cron(w, at(12, 1, day=19))
        morning(w)
        w.set(drop=[["nba|" + g, builds] for g in ("401910150", "401910153", "401910154")])
        before = w.get()["builds"]
        out = {"noon": cron(w, at(12, 1), NOON), "asked": len(w.get()["asked"])}
        return w, dict(out, builds=w.get()["builds"] - before)
    return go


def outage(root):
    """The provider refuses the NFL at noon, once. And, at 5 AM, the NBA."""
    w = registered(J.World.make(root, True, at(5, day=19)))
    cron(w, at(12, 1, day=19))
    w.set(fail=["nba"])
    out = {"morning": morning(w), "kept": {r["sport"] for r in w.rows("data/line_prices.jsonl") if r["type"] == "snapshot"}}
    out["later"] = morning(w, at(7, 3))
    out["morning asks"] = [s for _, s in w.get()["asked"]]
    w.set(fail=["nfl"])
    return w, dict(out, noon=cron(w, at(12, 1), NOON), asks=[s for _, s in w.get()["asked"]][len(out["morning asks"]):])


def unloaded(builds):
    """At noon the NBA's own list of games fails to load, for that many builds of it."""
    def go(root):
        w = registered(J.World.make(root, True, at(5, day=19)))
        cron(w, at(12, 1, day=19))
        morning(w)
        w.set(unloaded=[["nba", builds]])
        return w, {"noon": cron(w, at(12, 1), NOON), "asks": [s for _, s in w.get()["asked"]][3:], "why": {r["sport"]: r.get("code") for r in w.rows("data/price_checks.jsonl") if r["type"] == "run"}}
    return go


READS_IT = ("price_checks", "price_study", "line_shop", "decision_log", "learning_report", "prediction_cards", "workflow_clock")


def suite(folder, name):
    ran = subprocess.run([sys.executable, "-B", "-m", "tools.verify.test_" + name], cwd=folder, capture_output=True, text=True, timeout=600)
    return name, ran.returncode, "; ".join(l for l in ran.stdout.splitlines() if l.startswith("FAIL"))[:600] or ran.stderr[-300:]


with tempfile.TemporaryDirectory() as tmp, concurrent.futures.ThreadPoolExecutor(8) as pool:
    shipped = D.SHIPPED["line_shop"]["extra_checks"]["active"]
    copies = {position: J.copy_repo(os.path.join(tmp, "copy-{}".format(position)), position) for position in (False, True)}
    with open(os.path.join(J.REPO, "config.yaml"), encoding="utf-8") as fh:
        text = fh.read()
    for position, folder in copies.items():
        with open(os.path.join(folder, "config.yaml"), encoding="utf-8") as fh:
            changed = [l for l in difflib.ndiff(text.splitlines(), fh.read().splitlines()) if l[:1] in "+-"]
        ok("the file tested {} is the one that would be deployed, with one word changed".format("on" if position else "off"),
           changed == ([] if position == shipped else ["-     active: {}".format(str(shipped).lower()), "+     active: {}".format(str(position).lower())]), changed)
    # The position that is committed is what every other run of these suites tests.
    others = [pool.submit(suite, copies[not shipped], name) for name in READS_IT]
    worlds = {name: pool.submit(go, os.path.join(tmp, name)) for name, go in (("off", off), ("on", on), ("once", gap(1)), ("always", gap(9)), ("outage", outage), ("late", unloaded(1)), ("never", unloaded(99)))}
    worlds = {name: f.result() for name, f in worlds.items()}
    for f in others:
        name, code, words = f.result()
        ok("{} passes with the switch {} too".format(name, "off" if shipped else "on"), code == 0, words)

    # ------------------------------------------------------------------- off
    w, got = worlds["off"]
    ok("OFF: the morning is as it was, three sports for three credits and a bet on record", got["morning"][0] and got["asked"] == 3 and w.get()["left"] == 427 and (OKC, "away") in bets(w), (got["morning"], w.get()["asked"], bets(w)))
    ok("OFF: A BET AT 5 AM STARTS NO FOLLOWER", got["morning"][1] == [] and did(w, "record-picks.yml")["Is there a bet to follow?"] == "success" and did(w, "record-picks.yml")["Follow it"] == "skipped"
       and w.rows("data/price_follow.jsonl") == [], (got["morning"][1], did(w, "record-picks.yml")))
    ok("OFF: noon, 6 PM and the owner's button all go green and do nothing", [got[k] for k in ("noon", "evening", "tap")] == [(True, [])] * 3 and len(w.get()["asked"]) == 3
       and {k: v for k, v in did(w, "price-check.yml").items() if v != "skipped"} == {"Is one due?": "success"}, (got, did(w, "price-check.yml")))
    ok("OFF: and nothing of theirs is written down", w.rows("data/price_checks.jsonl") == [] and not [r for r in w.rows("data/price_study.jsonl") if r["type"] == "begin"] and w.text("reports/price-checks/review.md") is None)
    ok("OFF: the page has no button", w.page()["data"]["insights"]["price_checks"]["active"] is False and w.page()["data"]["insights"]["price_checks"]["url"] is None, w.page()["data"]["insights"]["price_checks"])

    # -------------------------------------------------------------------- on
    w, got = worlds["on"]
    ok("ON: the day it is switched on only the first day is written down, and it is tomorrow", got["first"] == (True, []) and got["asked first"] == [] and [r["from"] for r in got["began"] if r["type"] == "begin"] == ["2026-12-20"], got["began"][-1])
    ok("ON: noon is bought, saved, published and read back, and the job says so by going green", got["noon"][0] and set(got["steps at noon"].values()) == {"success"} and {(CIN, "away"), (NYG, "home")} == set(got["bets at noon"]), (got["noon"], got["steps at noon"], got["bets at noon"]))
    ok("ON: ...and each new bet's price is followed", "follow-bets.yml" in got["noon"][1] and {n for n in (CIN, NYG) for r in w.rows("data/price_follow.jsonl") if n in str(r["bet"])} == {CIN, NYG}, (got["noon"][1], w.rows("data/price_follow.jsonl")))
    ok("ON: somebody else's run of the owner's button never reaches the key", got["stranger"] == (True, []) and got["asked before six"] == 5 and ["check-prices-now.yml", "job", "skipped"] in w.get()["steps"], (got["stranger"], got["asked before six"]))
    ok("ON: a second run at 6 PM buys nothing", got["twice"] == (True, []) and got["asked"] == len(w.get()["asked"]) and got["asked"] <= 9, (got["twice"], got["asked"]))
    ok("TWO ADDED BETS ASK FOR NOBODY", got["reviews at noon"] is None)
    ok("THE THIRD ASKS FOR THE OWNER WITHIN THE HOUR: the list is written, the run says so, and the page is published again with a link to it", got["review"] and all(n in got["review"] for n in ("OKC", "CIN", "NYG"))
       and "deploy-pages.yml" in got["evening"][1] and got["page"]["review"] and any("Price checks: your review" in s for _, _, s in w.get()["said"]), (got["evening"][1], got["page"], (got["review"] or "")[:300]))
    ok("...and it says that three bets show no profit", "cannot show a profit" in got["review"] and "does not justify a subscription" in got["review"], got["review"][:700])

    # ------------------------------------------------- one bet, to the end
    row = next(r for r in w.decisions() if r["type"] == "decision" and r["id"] == NYG and r["sides"]["home"]["status"] == "BET")
    ok("FOLLOWED TO THE END, 1: the bet is on record before its game, with the page it came from", row["seen_at"] < row["start"] and row["published_at"] <= row["seen_at"] and row["sides"]["home"]["american"] == -147, row["seen_at"])
    first = next(r for r in got["settled"] if r["id"] == NYG)
    ok("2: it is settled the morning after, on the score the feed gave", first["winner"] == "away" and len(got["settled"]) >= 9, first)
    fixed = got["corrected"]
    ok("3: a corrected score is a new row, and the first one stays", [(r["id"], r["winner"], r["was"]["winner"]) for r in fixed] == [(NYG, "home", "away")] and first in w.decisions(), fixed)
    graded = {g["key"]: g for g in D.decision_log.games(w.decisions())}
    ok("4: and the bet is graded on the corrected one", graded["nfl|" + NYG]["status"] == "BET" and graded["nfl|" + NYG]["side"]["outcome"] == "won" and abs(graded["nfl|" + NYG]["side"]["profit"] - 100 / 147) < 1e-3, graded["nfl|" + NYG]["side"])
    told = got["weekly"] or ""
    ok("5: the weekly report has all three bets, one known closing price in three, and no verdict from either", "Closing prices are known for 1 of 3 (33%)" in told and "Nothing is known of the other 2." in told and "5. **Were our recommended bets worth their original prices?** Too early to say." in told
       and "3 recommended, 3 finished" in told, told[told.find("5. **"):][:700])
    ok("...with the closing price that was read again on file, once", [(r["id"], r["home_close"]) for r in w.rows("data/closing_prices.jsonl")] == [(OKC, 130)], w.rows("data/closing_prices.jsonl"))
    ok("6: the study's own report on its seventh day says the same, asks for the owner, and draws no conclusion", len(got["study"]) == 1 and "1 of 3 known (33%)" in got["study"][0] and "**REVIEW REQUESTED.** Day 7 of 30." in got["study"][0] and "3 bets cannot show a profit" in got["study"][0], (got["reports"], (got["study"] or [""])[0][:900]))
    ok("every line these runs wrote only added to a record", not any("would be changed or removed" in s for _, _, s in w.get()["said"]))

    # ------------------------------------------------- what could not be read
    w, got = worlds["once"]
    ok("A PAGE THAT LOST ITS THREE NBA CARDS IS BUILT AGAIN, without another credit, and then it is on record", got["noon"][0] and got["builds"] == 2 and got["asked"] == 5 and any("INCOMPLETE" in s for _, _, s in w.get()["said"]), (got, w.get()["steps"][-3:]))
    w, got = worlds["always"]
    said = [s for name, step, s in w.get()["said"] if name == "price-check.yml" and step.startswith("Put them")][-1]
    ok("...AND IF THEY ARE STILL MISSING THE CHECK IS RED AND CALLED INCOMPLETE, naming each game", not got["noon"][0] and got["builds"] == 2 and "::error title=Price check::INCOMPLETE" in said and all(g in said for g in ("401910150", "401910153", "401910154")), said[-900:])
    ok("...and nothing in the record says it was looked at in full", not [r for r in w.decisions() if r["type"] == "look" and r["window"] == "noon" and r["sport"] == "nba" and r.get("complete")], [r for r in w.decisions() if r["type"] == "look"][-3:])
    w, got = worlds["outage"]
    ok("5 AM with the NBA refused: what the other two sports cost is kept, and only the NBA is asked for again", got["kept"] == {"nfl", "cfb"} and sorted(got["morning asks"]) == ["cfb", "nba", "nba", "nfl"], (got["kept"], got["morning asks"]))
    ok("noon with the NFL refused once: it is asked for again in the same run, and the check goes green", got["noon"][0] and got["asks"].count("nfl") == 2 and got["asks"].count("nba") == 1, got["asks"])

    w, got = worlds["late"]
    ok("THE NBA'S LIST OF GAMES FAILS TO LOAD ONCE: it is built again before anything is bought, and all is well", got["noon"][0] and sorted(got["asks"]) == ["nba", "nfl"] and any("its games did not load" in s for _, _, s in w.get()["said"]), got)
    w, got = worlds["never"]
    ok("...AND FOR GOOD: the NFL is checked, and the job is red for the NBA, WHICH IS NOT WRITTEN DOWN AS HAVING NO GAME", not got["noon"][0] and got["asks"] == ["nfl"] and got["why"]["nba"] == "not_loaded" and got["why"]["cfb"] == "no_game", got)

print("\nthe switch: {} checks pass".format(_passed) if not _failed else "\n{} FAILED: {}".format(len(_failed), "; ".join(_failed)))
sys.exit(1 if _failed else 0)
