"""Does the last step rebuild the decisions the forecasts were made for?  Price rows to 2026-12-21, altered in a scratch copy.
    python decisions_check.py REPO      (REPO: a scratch copy whose price file stops at December 21). Prints yes and no, never a price."""
import contextlib, io, json, os, shutil, sys, tempfile
sys.dont_write_bytecode = True
repo = os.path.abspath(sys.argv[1]); sys.path.insert(0, repo)
from tools.nba_movement import study
box = tempfile.mkdtemp(); os.makedirs(box + "/data"); study.ROOT = box
original = open(os.path.join(repo, study.PRICES), encoding="utf-8").read().splitlines(True)
def decisions(lines):
    open(os.path.join(box, study.PRICES), "w", encoding="utf-8").writelines(lines)
    out = tempfile.mktemp()
    with contextlib.redirect_stdout(io.StringIO()): code = study.main(["--decisions", out, "--rehearsal"])
    assert code == 0
    return open(out, "rb").read()
def reading(rows, first):
    """What the registered `assemble` does when today's decisions meet forecasts made for `first`."""
    forecasts = {(r["event_id"], r["day"]): {"at": r["at"], "chance": .5, "names_not_matched": [], "clubs_with_no_report": []} for r in first if not r["why_not"]}
    try:
        use, why = study.assemble(rows, forecasts, {r["event_id"]: .5 for r in rows}, [{"event_id": r["event_id"], "day": r["day"]} for r in rows])
        return "goes on with {} games, {} without a forecast".format(len(use), sum(n for k, n in why.items() if k.startswith("no forecast")))
    except ValueError:
        return "stops: a forecast was built for another price"
base = decisions(original); before = json.loads(base)["rows"]
say = lambda name, got: print("{:<76} same file: {:<4} registered reading {}".format(name, "yes" if got == base else "NO", reading(json.loads(got)["rows"], before)))
print(len(base), "bytes;", sum(not r["why_not"] for r in before), "games with a price")
say("made again from the same price file", decisions(original))
later = [json.dumps(dict(json.loads(x), captured_at="2027-05-03T21:00:00Z")) + "\n" for x in original[-40:]]
say("rows added after the period", decisions(original + later))
target = next(r for r in before if not r["why_not"] and r["previous"] is not None)
def alter(change):
    out, done = [], False
    for line in reversed(original):                    # the price row in force at the decision
        row = json.loads(line)
        if not done and row.get("type") == "price" and str(row.get("event_id")) == target["event_id"] and study.instant(row["captured_at"]) <= study.instant(target["at"]):
            row, done = change(row), True
            line = json.dumps(row) + "\n" if row else ""
        out.append(line)
    assert done
    return [x for x in reversed(out) if x]
say("one price in force altered, its time unchanged", decisions(alter(lambda r: dict(r, home_ml=-135, away_ml=115))))
runs = [i for i, x in enumerate(original) if json.loads(x).get("type") == "run" and study.instant(json.loads(x)["captured_at"]) == study.instant(target["at"])]
say("the run that saw one game's price removed", decisions([x for i, x in enumerate(original) if i not in runs]))
day = [x for x in original if study.eastern_day(study.instant(json.loads(x)["captured_at"])) != target["day"]]
say("a whole day removed", decisions(day))
