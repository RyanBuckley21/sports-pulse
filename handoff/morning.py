"""Did the 5 AM page go up before its prices ran out? Read only, no network, no credits.

    git fetch origin main && python3 handoff/morning.py            # every day on record

Reads data/line_prices.jsonl and data/decisions/ from origin/main. `first page` is the
first one the recorder read that was published after that morning's purchase, so it is the
latest the page can have gone up: if it says "too late", look at the deploy runs of that
morning before believing it. December 22 was launch day and is not a measurement."""
import collections
import datetime
import json
import subprocess

GOOD_FOR = datetime.timedelta(minutes=15)
EASTERN = datetime.timezone(datetime.timedelta(hours=-5))       # winter only


def rows(path):
    out = subprocess.run(["git", "show", "origin/main:" + path], capture_output=True, text=True, check=True).stdout
    return [json.loads(l) for l in out.splitlines() if l.strip()]


def at(stamp):
    return datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00"))


bought = {}
for r in rows("data/line_prices.jsonl"):
    if r["type"] == "run" and not r.get("failed"):
        bought.setdefault(r["capture_date"], []).append(at(r["captured_at"]))
listing = subprocess.run(["git", "ls-tree", "-r", "--name-only", "origin/main", "data/decisions"], capture_output=True, text=True, check=True).stdout.split()
said = [r for p in sorted(listing) if p.endswith(".jsonl") for r in rows(p) if r["type"] == "decision" and r.get("published_at")]
for day in sorted(bought):
    paid = max(bought[day])
    mine = [r for r in said if at(r["published_at"]) >= paid and at(r["published_at"]).astimezone(EASTERN).date().isoformat() == day]
    if not mine:
        if day >= "2026-12-22":
            print(day, "bought", paid.astimezone(EASTERN).strftime("%H:%M:%S"), "ET, no page recorded after it")
        continue
    up = min(at(r["published_at"]) for r in mine)
    first = [r for r in mine if at(r["published_at"]) == up]
    left = GOOD_FOR - (up - paid)
    print("{} bought {} ET, first page {} ET, {:.1f} min later: {}{}. {} cards: {}".format(
        day, paid.astimezone(EASTERN).strftime("%H:%M:%S"), up.astimezone(EASTERN).strftime("%H:%M:%S"), (up - paid).total_seconds() / 60,
        "{:.1f} min left".format(left.total_seconds() / 60) if left.total_seconds() > 0 else "TOO LATE", " (launch day, not a measurement)" if day == "2026-12-22" else "",
        len(first), dict(collections.Counter(s["status"] for r in first for s in r["sides"].values()))))
