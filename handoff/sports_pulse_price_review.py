"""Sports Pulse | Independent checks for the 30-day price study

Reviewed revision 81f79bfff5833f159f939a527f4a7536a316dcea on claude/price-checks.
Run from the repository root with the project's Python environment.
    python3 -B /path/to/sports_pulse_price_review.py

The branch's own recorded Sunday and fake odds client drive the checks.
Prices, check times, credit balances and missing inputs are staged. This file
makes no requests, runs no workflows and changes no repository files. The
activation test uses fresh temporary copies and runs two offline suites.
Use --skip-activation if the two configurations are tested separately.

FAIL marks an observed discrepancy. POLICY marks a proposed safeguard where
the owner must decide the rule. The tests of study wording assume the current
report interfaces. A clear alternative presentation may need a new assertion.
Keep the first registration intact. Append any corrected registration before
the study begins. Preserve no-allowance-2 and all historical rows.
"""
import sys
sys.dont_write_bytecode = True

import argparse
import datetime as dt
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path.cwd()
if not (ROOT / "price_study.py").is_file():
    raise SystemExit("Run from the root of a checkout containing the price-checks branch.")

sys.path.insert(0, str(ROOT))

def offline(event, args):
    if event in ("socket.connect", "socket.getaddrinfo"):
        raise RuntimeError("Network access is disabled for this review.")

sys.addaudithook(offline)
import yaml
from tools.verify.price_day import Day, ON, GAME, OKC, LAG, CAUGHT, at, begun, stamp
import price_checks as pc
import price_study as ps
import decision_log as dl
import learning_report as lr

FILED = begun()
SPAN = ps.days(FILED)
END = str(SPAN[1])
PLAN = ps.load_plan()
SHUT = {("nba", OKC): (.42, .58)}
THREE = dict(LAG, **{"2026_15_CIN_CAR": {"others": (190, -230)},
                     "2026_15_CLE_NYG": {"others": (-200, 165)}})
failures, policies = [], []

def check(label, ok, detail, *, policy=False):
    if not ok:
        (policies if policy else failures).append(label)
    tag = "PASS" if ok else ("POLICY" if policy else "FAIL")
    print(f"{tag:6}  {label}  |  {detail}")

def index(day):
    return {(c["sport"], c["captured_at"]): c for c in pc.checks(day.morning, day.extra)}

def compare(day, closes):
    looks = {r["check"]: r for r in day.decisions if r["type"] == "look"}
    return ps.compared(dl.games(day.decisions), index(day), looks, closes, SPAN, END)

def control():
    d = Day(FILED)
    d.check(at(5, 5))
    d.check(at(12, 3), LAG)
    d.read(at(12, 7), at(12, 5))
    d.check(at(18, 3), CAUGHT)
    d.settle()
    row = next(g for g in compare(d, SHUT) if g["key"] == GAME)
    kept = next(g for g in dl.games(lr.one_look(d.decisions)) if g["key"] == GAME)
    w = row["new"]
    check("Noon bet survives a repeat read and evening pass",
          w and w["window"] == "noon" and w["american"] == -112 and
          row["old"] is None and w["outcome"] == "won" and d.game()["status"] == "BET",
          (w["window"], w["american"], w["outcome"]) if w else "Missing")
    check("No later bet enters the morning rule test", kept["status"] == "NO BET", kept["status"])
    jan = begun("2027-01-01", "2027-01-30")
    money = pc.budget(500, at(5, 30).replace(year=2027, month=1, day=1), ON, [], [], jan)
    check("January budget protects 31 mornings and 30 days of extra checks",
          money["spare"] == 77 and money["reserve"] == 150,
          f'{money["scheduled"]} scheduled, {money["spare"]} spare')

def check_timing():
    d = Day(FILED)
    d.check(at(5, 5))
    hand = d.check(at(11, 54), trigger="manual")
    noon = d.check(at(12, 1))
    duplicate = set(hand.asked) & set(noon.asked)
    check("Protect the scheduled check from overlapping manual spending",
          not duplicate and bool(noon.asked),
          f"Same sports charged again after seven minutes = {sorted(duplicate)}", policy=True)

def follow(bet, quote):
    clock = [at(12, 6)]
    def advance(seconds):
        clock[0] += dt.timedelta(seconds=seconds)
    return pc.follow([bet], lambda b: quote, lambda: clock[0], advance)

def check_duration():
    for home, away in [(-110, -112), (-110, -110), (130, -150), (160, -185)]:
        d = Day(FILED)
        d.check(at(5, 5))
        d.check(at(12, 2), {OKC: {"others": (235, -285), "draftkings": (home, away)}})
        bets = [b for b in pc.to_follow(d.decisions, [], at(12, 6)) if str(b["id"]) == OKC]
        if len(bets) != 1 or bets[0]["american"] != away:
            raise ValueError(f"Expected a staged recommendation at {away}")
        b = bets[0]
        last = follow(b, away)[-1]
        check(f"Unchanged {away} lasts the hour", last["ended"] != "worse" and last["held"] >= 60,
              f'{last["ended"]} after {last["minutes"]} min, stored decimal {b["decimal"]}')
        if away == -112:
            worse = follow(b, -118)[-1]
            check("An actual deterioration is detected", worse["ended"] == "worse", worse["ended"])
            missing = follow(b, None)
            words = ps._lasted([b], missing)
            check("No quote ever returned cannot confirm continued availability",
                  "1 still good" not in words, words)

def check_recording():
    d = Day(FILED)
    d.check(at(5, 5))
    d.check(at(12, 3), LAG, record=False)
    cards = d.data["insights"]["picks"]["cards"]
    removed = [c for c in cards if c["sport"] == "nba"]
    if not any(str(c["id"]) == OKC for c in removed):
        raise ValueError("Missing the staged NBA card before the deliberate removal.")
    d.data["insights"]["picks"]["cards"] = [c for c in cards if c["sport"] != "nba"]
    d.read(at(12, 6), at(12, 5))
    absent = pc.unrecorded(d.extra, d.decisions, at(12, 7))
    check("Missing NBA cards trip the recorder's completion check",
          any("nba" in str(s).lower() for s in absent),
          f"{len(removed)} removed before reading, missing checks returned = {absent}")

def month():
    return {(sport, window): dict(days=30, answered=30, bought=20, recorded=20, credits=20)
            for sport in PLAN["sports"] for window in ("morning", "noon", "evening")}

def check_evidence():
    d = Day(FILED)
    d.check(at(5, 5))
    d.check(at(12, 3), THREE)
    d.check(at(18, 3), CAUGHT)
    d.settle()
    for closes in (SHUT, {}):
        games = compare(d, closes)
        bets = [g["new"] for g in games if g["new"] and not g["old"]]
        n = sum(b["close"] is not None for b in bets)
        if (len(bets), n) != (3, len(closes)):
            raise ValueError(f"Unexpected staged data. Bets = {len(bets)}, known = {n}")
        state, note = ps.verdict(month(), games, [], PLAN, SPAN, END)
        if n:
            check("Headline identifies the one closing price behind the three bets",
                  "1 of 3" in note or "1 known" in note or "incomplete" in (state + note).lower(),
                  f"{n} known. {state} | {note}")
        else:
            check("A complete closing-feed outage leaves the quality verdict unresolved",
                  "NOT BETTER DECISIONS" not in state and "OWNER'S REVIEW" not in state,
                  f"{n} known. {state} | {note}")
    # A bought feed and a price verified on the public card are distinct.
    mismatch = Day(FILED)
    mismatch.check(at(5, 5))
    mismatch.check(at(12, 3), LAG, espn=CAUGHT)
    looks = [r for r in mismatch.decisions if r["type"] == "look"
             and r["window"] == "noon" and r["sport"] == "nba"]
    words = {v[0] for v in looks[-1]["answers"][OKC].values()}
    snap = [s for s in mismatch.morning + mismatch.extra if s["type"] == "snapshot"]
    q = ps.quality(index(mismatch), snap, SHUT, SPAN, END)
    check("Separate raw quote research from verified comparisons",
          "UNAVAILABLE" not in words or not q,
          f"Card = {sorted(words)}, raw comparisons = {len(q)}. A separately labeled raw table is acceptable.",
          policy=True)

def check_coverage():
    # All morning checks operated. All 180 later sport slots had an explicit
    # credit refusal. No usable later price was ever collected.
    morning = {}
    skips = []
    for i in range(30):
        day = str(SPAN[0] + dt.timedelta(days=i))
        for sport in PLAN["sports"]:
            when = day + "T10:00:00Z"
            morning[sport, when] = dict(day=day, captured_at=when, id=sport+"|"+when,
                                        window="morning", trigger="schedule", sport=sport,
                                        credits=1, games=set())
            for window in ("noon", "evening"):
                skips.append(dict(type="run", sport=sport, trigger="schedule", window=window,
                                  capture_date=day, credits_used=0,
                                  skipped="150 credits left, 150 in reserve and 3 promised to the mornings"))
    looks = {c["id"]: dict(missed=False, answers={}) for c in morning.values()}
    windows = ps.window_rows([], morning, looks, [], skips, [], {}, PLAN, SPAN, END)
    state, message = ps.verdict(windows, [], [], PLAN, SPAN, END)
    check("Zero extra price observations means insufficient coverage",
          "NO MEANINGFUL IMPROVEMENT" not in state and "OWNER'S REVIEW" not in state,
          state + " | " + message)

def activation():
    # Build an offline copy containing the modules and fixtures used by the
    # two new suites. Its config is the only config this script ever writes.
    with tempfile.TemporaryDirectory(prefix="sp-review-") as temp:
        root = Path(temp)
        for name in ["tools", "fetchers", ".github/workflows", "learning"]:
            shutil.copytree(ROOT / name, root / name, symlinks=True,
                            ignore=shutil.ignore_patterns("__pycache__", ".venv", "node_modules", ".git"))
        for source in list(ROOT.glob("*.py")) + [ROOT / s for s in (
                "data/price_study.jsonl", "reports/learning/registrations.jsonl",
                "web/insights/picks.js", "web/insights/insights.css")]:
            if source.is_file():
                target = root / source.relative_to(ROOT)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
        guard = root / "tools/verify/offline"
        if not (guard / "sitecustomize.py").is_file():
            raise RuntimeError("The checkout is missing the project's offline guard.")
        env = dict(PATH=os.environ.get("PATH", ""), PYTHONPATH=os.pathsep.join([str(guard), str(root)]),
                   PYTHONDONTWRITEBYTECODE="1", HOME=str(root), LC_ALL="C.UTF-8")
        for flag in (False, True):
            config = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
            config["line_shop"]["extra_checks"]["active"] = flag
            (root / "config.yaml").write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
            for suite in ("price_checks", "price_study"):
                proc = subprocess.run([sys.executable, "-B", "-m", "tools.verify.test_" + suite],
                                      cwd=root, env=env, capture_output=True, text=True, timeout=180)
                lines = (proc.stdout + proc.stderr).splitlines()
                label = next((s for s in lines if s.startswith("FAIL")), lines[-1] if lines else "no output")
                check(f"{suite} suite with active = {flag}", proc.returncode == 0, label[:240])

if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--skip-activation", action="store_true")
    options = args.parse_args()
    for group in (control, check_timing, check_duration, check_recording, check_evidence, check_coverage,
                  *(() if options.skip_activation else (activation,))):
        try:
            group()
        except Exception as exc:
            failures.append("Incomplete " + group.__name__)
            print("ERROR ", group.__name__, type(exc).__name__, str(exc))
    print(f"\n{len(failures)} failed or incomplete, {len(policies)} policy choices to review.")
    raise SystemExit(1 if failures else 0)
