"""What each exit of the registered last step proves. A made-up season, made-up prices and forecasts: nothing real is read.

    python exit_codes_check.py REPO

Each case runs the registered `study.main` in a process of its own, with its output sent to a file as in the checklist. In
that process only the date guards, the price file, the schedule and the closing prices are replaced, and the resamples are 200.
Every time a slope has been worked out, a mark is written to another file. No slope is shown."""
import json, os, signal, subprocess, sys, tempfile
sys.dont_write_bytecode = True
here, CASES = os.path.abspath(__file__), {
    "the reading goes through": "none", "one game listed on two days": "twice", "81 games absent from the schedule, 719 of 800 usable": "absent",
    "error before any slope: a forecast for another price": "at", "error after both slopes, before the report returns": "late",
    "killed after both slopes": "kill", "disk full, or the output cannot be written": "full", "a mistyped option": "usage"}

def child(repo, case, marks, f):
    sys.path.insert(0, repo)
    import random
    from tools.nba_movement import study
    import tools.verify.test_nba_movement as suite
    first, events = "2026-12-28", suite.season(late=800, first="2026-12-28")
    rows, forecasts, closes = [], [], {}
    for e, m in zip(events[-800:], suite.made_up(random.Random(11), 720, slope=.2, wobble=.05)):
        at = e["date"][:10] + "T21:00:00+00:00"; day = study.eastern_day(suite.T(e["date"]))
        rows.append({"event_id": e["id"], "day": day, "home": m["home"], "away": m["away"], "why_not": None, "at": at, "start": suite.T(e["date"]).isoformat(),
                     "price": m["price"], "previous": m["previous"], "start_moved_later": False})
        forecasts.append({"event_id": e["id"], "day": day, "at": at, "chance": m["model"], "names_not_matched": [], "clubs_with_no_report": []})
        closes[e["id"]] = m["close"]
    if case == "twice": events.append(dict(events[-1], date="2027-04-01T23:30Z"))
    if case == "absent": events = events[:-81]
    if case == "at": forecasts[0]["at"] = "2026-12-28T21:15:00+00:00"
    json.dump({"first": first, "last": study.SEASON_ENDS, "frozen": study.fingerprints(), "reference_ok": True, "box_days": {}, "rows": forecasts}, open(f, "w"))
    study.merged_commit, study.why_not_yet, study.unchanged_since = lambda: ("made up", study.instant("2026-12-27T17:00Z")), lambda *a: None, lambda c: []
    study.observations, study.decisions = lambda *a, **k: ({}, 0), lambda *a: rows
    study.season_events, study.closing_prices = lambda last=None: events, lambda ids: closes
    work_out = study.slope
    def slope(rows, previous=False):
        got = work_out(rows, previous, 200)
        with open(marks, "a") as handle: handle.write("a slope was worked out\n")
        return got
    study.slope = slope
    def stop(rows, resamples=2000):                         # the first thing the report does after both slopes and the finding
        if case == "kill": os.kill(os.getpid(), signal.SIGKILL)
        raise ValueError("made up")
    if case in ("late", "kill"): study.plain_slope = stop
    sys.exit(study.main(["--read", "--forecasts", f, "--hint-answer", f] + (["--rehearse"] if case == "usage" else [])))

if __name__ == "__main__" and len(sys.argv) == 5:
    child(*sys.argv[1:])
repo, seen = os.path.abspath(sys.argv[1]), {}
plain = {k: v for k, v in os.environ.items() if k != "PYTHONUNBUFFERED"}           # as in an ordinary terminal
print("{:<54} {:>5}  {:<13} {}".format("case", "exit", "slopes worked", "what reading.txt holds"))
for name, case in CASES.items():
    box = tempfile.mkdtemp(); marks, out = box + "/marks", "/dev/full" if case == "full" else box + "/reading.txt"
    with open(out, "w") as text, open(box + "/reading_errors.txt", "w") as errors:
        code = subprocess.run([sys.executable, here, repo, case, marks, box + "/f.json"], stdout=text, stderr=errors, env=plain).returncode
    done = len(open(marks).readlines()) if os.path.exists(marks) else 0
    held = "" if case == "full" else open(out).read()
    what = "nothing" if not held else "a finding and slopes" if "b, the later move" in held else "only the forecasts file's fingerprint" if held.startswith("forecasts file") and held.count("\n") == 1 else \
           "the words 'FINDING: Record incomplete', and 'No slope was worked out'" if "FINDING: Record incomplete" in held and "No slope was worked out" in held else "'not read, and no slope was worked out'" if held.startswith("not read") else "something else"
    seen[case] = (code, done, what)
    print("{:<54} {:>5}  {:<13} {}".format(name, code if code >= 0 else 128 - code, done, what))
    if case in ("at", "late"):                              # the checklist's own command for finding the place, and nothing else
        place = subprocess.run(["sed", "-nE", r"s/^(  File .*|[A-Za-z_.]*(Error|Exception|Interrupt|Exit)).*/\1/p", box + "/reading_errors.txt"], capture_output=True, text=True).stdout.splitlines()
        inside = [x.split(" in ")[-1] for x in place if "nba_movement/study.py" in x]
        print("    the place, by the checklist's command: study.py {}, then {}".format(" > ".join(inside), place[-1]))
right = (seen["none"][:2] == (0, 2) and seen["twice"][:2] == seen["absent"][:2] == (3, 0) and seen["at"][:2] == (1, 0) and seen["late"][:2] == (1, 2)
         and seen["kill"][1:] == (2, "nothing") and seen["full"][1] == 2 and seen["full"][0] not in (0, 3) and seen["usage"][:2] == (2, 0))
print("\nexit 3 never followed a slope; exit 1 came both with and without one; an empty file came after two: {}".format("yes" if right else "NO"))
sys.exit(not right)
