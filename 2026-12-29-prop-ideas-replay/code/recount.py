"""A second, separate count of every card's three windows, straight from the logs. Knows nothing of player-logs.js or rule.js.
    python3 -I recount.py LOGS.json PICKS.jsonl        stops on the first disagreement"""
import bisect, json, sys
data = json.load(open(sys.argv[1])); F = data["fields"]; hist = {}
for g in sorted(data["games"], key=lambda g: g["d"]):
    for k, c in (("h", g["h"]), ("a", g["a"])):
        for r in g["rows"][k]:
            if r[0] and len(r) > 1: hist.setdefault(r[0], []).append((g["d"], c, dict(zip(F, r))))
dates = {p: [x[0] for x in v] for p, v in hist.items()}
def v(x, s):
    q = [x[k] for k in (("pts", "reb", "ast") if s == "pra" else (s,))]
    return None if None in q else sum(q)
n = 0
for line in open(sys.argv[2]):
    d = json.loads(line)
    for c in d["cards"]:
        past = hist[c["id"]][:bisect.bisect_left(dates[c["id"]], d["day"])]
        for key, k in (("l10", 10), ("l20", 20), ("season", 0)):
            q = [v(x[2], c["stat"]) for x in (past[-k:] if k else past)]; q = [y for y in q if y is not None]
            assert [sum(y >= c["n"] for y in q), len(q)] == c[key], (d["day"], c, key)
        assert past[-1][1] == c["club"] or c["why"], ("club", c)
        assert sum((x[2]["min"] or 0) >= 20 for x in past[-10:]) >= 7 and sum(x[1] == c["club"] for x in past) >= 15
        n += 1
print(json.dumps(dict(season=data["season"], cards_recounted=n, disagreements=0)))
