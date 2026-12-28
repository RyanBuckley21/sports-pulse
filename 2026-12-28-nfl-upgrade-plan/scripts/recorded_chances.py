"""Can a recorded NFL chance be rebuilt from its own stored inputs and the model
file its version names? Read-only. Run from a sports-pulse checkout with history:
  python3 <this file>
Reads data/decisions (public record of the page) and past copies of data/nfl_winprob.json."""
import collections, glob, json, subprocess, sys
sys.path.insert(0, ".")
import nfl_winprob
git = lambda *a: subprocess.run(("git",) + a, capture_output=True, text=True, check=True).stdout
models = {}
for c in git("log", "origin/main", "--format=%H", "--", "data/nfl_winprob.json").split():
    m = json.loads(git("show", c + ":data/nfl_winprob.json"))
    models.setdefault(m.get("fitted_at"), []).append(m)
print("model files by fit date:", {k: len(v) for k, v in models.items()})
n, bad, games, worst = collections.Counter(), 0, set(), 0
for path in sorted(glob.glob("data/decisions/*.jsonl")):
    for line in open(path):
        r = json.loads(line)
        if r.get("type") != "decision" or r.get("sport") != "nfl":
            continue
        n["rows"] += 1
        said, v = r["sides"]["home"]["model"], r["versions"]["win_model"]
        if not r["inputs"] or said is None:
            n["no inputs or chance"] += 1; continue
        if v not in models:
            n["version not found"] += 1; continue
        gap = min(abs(nfl_winprob.predict(m, r["inputs"]) - said) for m in models[v])
        worst = max(worst, gap); n["checked under " + v] += 1; games.add(r["id"])
        n["differs by more than 0.0002"] += gap > .0002
        n["primary"] += r["primary"]
print(dict(n), "games", len(games), "largest gap %.6f" % worst)
