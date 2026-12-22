"""After a verdict is passed: are the challenger's chances good enough to publish?

    python3 -m experiment.promotion --out DIR            # where each sport stands; writes nothing
    python3 -m experiment.promotion --out DIR --record   # and writes down what has become due, once
    python3 -m experiment.research.promotion_power       # the pass rates in PROMOTION.md, re-derived

PROMOTION.md is the plan; this is its arithmetic. It is a SECOND door behind
PROTOCOL.md's verdict, and leaves the first alone: the protocol, its five
conditions, report.py and verdicts.py are not edited and not judged again here. A
challenger that fails its verdict never reaches this file.

WHY A SECOND DOOR. The verdict asks whether the challenger beats production. The
site would print its number as "the chance this team wins". Condition 3 is the only
one about that, and it looks at one band of chances at a time: a challenger a
quarter too sure in every band passes it 62% of the time in the NFL, 43% in the
NBA and 36% in college. Added up over all bands, the same fault is plain.

WHAT IT READS. The verdict's own games and no others, once, after the verdict is
on file. Until then it prints no figure at all, so nobody can watch it and stop at
a good moment. The answer goes in promotion.jsonl, one line a sport, append-only;
the first line stands, and a record that changed afterwards is said and not
re-read, exactly as verdicts.py does.

TWO NUMBERS, each in standard errors, zero if the chances are right:

  strength   Do results follow the chances as strongly as they were said? Above the
             line one way they were too sure, the other way too shy. It weighs a
             game by how far from even it was said to be.
  home       Did home teams win as often as said, all told?

The second is there because the first cannot see it: a home edge set six points too
high passes `strength` 33 to 62% of the time."""

import argparse
import datetime
import json
import math
import os
import sys

from collect import store
from experiment import report, verdicts

FILE = "promotion.jsonl"
# Fixed 2026-12-22 with no counted game finished in any sport. Change one and it is
# another plan: see PROMOTION.md, "Changing this".
PLAN = "2026-12-22"
STRENGTH, HOME = 1.96, 2.58


def figures(pairs):
    """`pairs` is [(chance the home team wins, did it)]. The whole requirement."""
    pull = room = off = spread = 0.0
    for p, won in pairs:
        x, v = math.log(p / (1 - p)), p * (1 - p)
        pull, room = pull + x * (won - p), room + v * x * x
        off, spread = off + won - p, spread + v
    strength, home, n = pull / math.sqrt(room), off / math.sqrt(spread), len(pairs)
    failed = []
    if abs(strength) > STRENGTH:
        failed.append("the chances were too {}".format("sure" if strength < 0 else "shy"))
    if abs(home) > HOME:
        failed.append("home teams won {} often than said".format("less" if home < 0 else "more"))
    return {"games": n, "strength": round(strength, 3), "follows": round(1 + pull / room, 3), "home": round(home, 3),
            "home_said": round(sum(p for p, _ in pairs) / n, 4), "home_won": round(sum(w for _, w in pairs) / n, 4),
            "met": not failed, "failed": failed}


def reading(q, line):
    """The figures on exactly the games the verdict in `line` read."""
    games = [r for r in q.rows if verdicts.place(r) <= line["until"] and q.counts(r)]
    return figures([(report.chances(r)[line["challenger"]], int(r["result"]["winner"] == "home")) for r in sorted(games, key=verdicts.place)])


def standing(out, sport, now=None):
    """{state, ...}: `waiting` for a verdict, `not asked`, `held`, `ready` or `filed`."""
    q = report.question(sport, [r for r in report.load(out) if r["sport"] == sport])
    s = verdicts.standing(q, verdicts.load(out), now)
    if s["state"] != "filed":
        return {"state": "waiting", "verdict": s["state"]}
    line = s["line"]
    if line["failed"]:
        return {"state": "not asked"}
    mine = [r for r in store.read(os.path.join(out, FILE)) if r["id"] == sport]
    if mine:
        first, notes = mine[0], ["{} later line(s) on file. The first stands.".format(len(mine) - 1)] if len(mine) > 1 else []
        if s["problems"] or first["figures"] != reading(q, line):
            notes.append("Its games have changed since it was read. It stays as it was; whether that matters is the owner's question.")
        return {"state": "filed", "line": first, "notes": notes}
    if s["problems"]:
        return {"state": "held", "why": s["problems"]}
    return {"state": "ready", "figures": reading(q, line), "verdict": {"read_at": line["read_at"], "sample": line["sample"]}}


def words(f):
    return "{} On {} games: strength {:+.1f} (allowed {}), home teams said {:.1f}% and won {:.1f}%, {:+.1f} (allowed {}).".format(
        "**Met.** Its chances may be proposed for the site; only the owner can approve it." if f["met"] else
        "**Not met: {}.** It is not promoted on this record, and rescaling it by what was found here is a new version with a new record.".format("; ".join(f["failed"])),
        f["games"], f["strength"], STRENGTH, 100 * f["home_said"], 100 * f["home_won"], f["home"], HOME)


def page(out, now=None):
    lines = ["# May a challenger's chances go on the site?", "", "A second requirement, asked only after the verdict (experiment/PROMOTION.md). It changes no verdict.", ""]
    for sport in report.PLAN:
        s = standing(out, sport, now)
        lines += ["## " + sport.upper(), "", {
            "waiting": lambda: "Not asked yet: the verdict is not on file ({}). No figure is shown before then.".format(s.get("verdict")),
            "not asked": lambda: "Not asked: the challenger did not pass its verdict. Production stays.",
            "held": lambda: "**Held.** The games behind the verdict changed before this was read, so the owner looks first. " + " ".join(s["why"]),
            "ready": lambda: words(s["figures"]) + " (Not written down yet.)",
            "filed": lambda: words(s["line"]["figures"]) + " Read once, {}.".format(s["line"]["read_at"][:10])}[s["state"]](), ""]
        for note in s.get("notes", ()):
            lines += ["**Check this.** " + note, ""]
    return "\n".join(lines)


def record(out, now=None):
    now, new = now or datetime.datetime.now(store.UTC), []
    for sport in report.PLAN:
        s = standing(out, sport, now)
        if s["state"] == "ready":
            new.append({"type": "promotion", "id": sport, "plan": PLAN, "lines": {"strength": STRENGTH, "home": HOME},
                        "figures": s["figures"], "verdict": s["verdict"], "read_at": store.stamp(now)})
    store.append(os.path.join(out, FILE), new)
    return new


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", required=True)
    p.add_argument("--record", action="store_true")
    args = p.parse_args(argv)
    if args.record:
        for line in record(args.out):
            print("experiment: promotion requirement written down, {}: {}".format(line["id"], json.dumps(line["figures"], sort_keys=True)))
    print(page(args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
