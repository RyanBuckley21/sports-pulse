"""A finished verdict: read once, written down, and only printed after that.

    python3 -m experiment.report   --out DIR --write PAGE   # the weekly job: reads what is due, writes it down
    python3 -m experiment.verdicts --out DIR --reviewer     # the reviewer's page, with its verdicts as filed

WHY THIS FILE EXISTS. PROTOCOL.md says a verdict is read "once per sport, when
the primary comparison reaches its planned number". The report worked it out
again every Tuesday from every game so far, so past the planned number each week
was a new test. Simulated on 2026-12-22 (1,000 worlds each, NBA's 1,535 games
and then a year of weekly looks): a challenger NO better than production passed
2.5% of the time read once, and 10.2% of the time at one look or another. Of
those that passed at first, 96% failed a later look. The reviewer's warnings had
the same fault past 500 flagged picks. Found before any verdict was near.

WHAT A VERDICT READS. The first planned number of games, in the order they were
played (start, then id: the order report.conditions already split into halves),
with every row up to the last of them. Later games cannot reach it.

IT WAITS for an earlier game whose result can still come, or which games are the
first N would depend on the day it was read; and until the last of the N can no
longer be corrected. settle.py asks for ten days, a finished game for seven, and
never again, so the wait ends.

IT IS SUSPENDED while any of its rows, or the code that judges, carries a
fingerprint nobody approved (seasons.py). Nothing is read and nothing written.
A planned refresh for a new season is on the approved list, so it is neither a
suspension nor a failure: until 2026-12-22 the second season's numbers alone
would have failed every challenger for good.

WHAT KEEPS IT. verdicts.jsonl, one line a verdict, append-only like the rest of
the record: the job refuses to commit a run that changes or removes a line of
it. THE FIRST LINE STANDS, whatever is added after it. Every report rebuilds the
same games and compares. If a result was corrected since, or a line was edited,
the page says so beside the verdict and the verdict stays as it was: whether a
correction matters is the owner's question, and this never answers it quietly.

WHAT IS NOT CHANGED. The planned numbers, the conditions, the resamples and the
seed are read from report.py and review.py. review.py is not edited at all: every
review carries its fingerprint."""

import argparse
import collections
import datetime
import hashlib
import json
import os
import sys

from collect import store
from experiment import capture, settle

FILE = "verdicts.jsonl"

# id      whose verdict: a sport, or a sport, forecaster and warning
# needed  the planned number
# rows    [row], each with `start`, `id` and `result` (None while unknown)
# counts  row -> does it count toward the planned number?
# used    row -> everything the judgement reads from it, as plain JSON
# judge   rows -> {"text", ...figures}, or None when there is nothing to say
# doubts  rows -> [unexpected changes in words]; any at all suspends it
Question = collections.namedtuple("Question", "id needed rows counts used judge doubts")


def place(row):
    return [row["start"], row["id"]]


def can_still_change(row, now):
    days = settle.GIVE_UP_DAYS if row["result"] is None else settle.RECHECK_DAYS
    return now - store.instant(row["start"]) < datetime.timedelta(days=days)


def sample(q, now):
    """(rows through the game that completes the planned number, or None;
    how many count so far; how many of them may still finish or be corrected)."""
    rows, n = sorted(q.rows, key=place), 0
    for i, row in enumerate(rows):
        n += bool(q.counts(row))
        if n == q.needed:
            return rows[:i + 1], n, sum(can_still_change(r, now) for r in rows[:i + 1])
    return None, n, 0


def reading(q, rows):
    """What goes on file for these rows, or None."""
    said = q.judge(rows)
    return said and dict(said, games=sum(bool(q.counts(r)) for r in rows), rows=len(rows), until=place(rows[-1]),
                         sample=hashlib.sha256(json.dumps([q.used(r) for r in rows], sort_keys=True).encode()).hexdigest())


def problems(q, lines):
    """What is wrong with a verdict on file, in words. It is never corrected here."""
    line, out = lines[0], []
    if len(lines) > 1:
        out.append("{} later line{} on file for it. The first one stands.".format(len(lines) - 1, " is" if len(lines) == 2 else "s are"))
    rows = [r for r in sorted(q.rows, key=place) if place(r) <= line["until"]]
    n = sum(bool(q.counts(r)) for r in rows)
    again = reading(q, rows) if n > 1 else None
    if again is None:
        return out + ["Only {} of its {} games are on file now.".format(n, line["games"])]
    if again["sample"] != line["sample"]:
        out.append("The games behind it have changed since it was read ({} of {} still count). Read again they would say: {}".format(
            n, line["games"], "the same." if again["text"] == line["text"] else again["text"]))
    elif any(line.get(k) != json.loads(json.dumps(v)) for k, v in again.items()):
        out.append("What is on file is not what its games say. They say: " + again["text"])
    return out


def standing(q, filed, now=None):
    """Where one question is: `state` is counting, waiting, ready, suspended or
    filed. A suspension shows as soon as there is a reason, not at the end."""
    lines = [v for v in filed if v["id"] == q.id]
    if lines:
        return {"state": "filed", "line": lines[0], "problems": problems(q, lines)}
    rows, n, waiting = sample(q, now or datetime.datetime.now(store.UTC))
    strange = q.doubts(q.rows if rows is None else rows)
    if strange:
        return {"state": "suspended", "n": n, "doubts": strange}
    if rows is None:
        return {"state": "counting", "n": n}
    if waiting:
        return {"state": "waiting", "n": n, "waiting": waiting}
    line = reading(q, rows)
    return {"state": "ready", "line": line} if line else {"state": "counting", "n": n}


def load(out):
    """A damaged file raises. Reading a verdict afresh because its line could not
    be read is the fault this file is here to end."""
    return store.read(os.path.join(out, FILE))


def record(out, now=None):
    """Read whatever has become due and write it down. Returns the new lines."""
    from experiment import report, seasons
    now, filed, new = now or datetime.datetime.now(store.UTC), load(out), []
    rows = report.load(out)
    questions = [report.question(s, [r for r in rows if r["sport"] == s]) for s in report.PLAN] + [
        q for _, _, _, some in reviewer(out) for q in some.values()]
    code = capture.version()["code"]
    for q in questions:
        s = standing(q, filed, now)
        if s["state"] == "ready":
            new.append(dict(s["line"], type="verdict", id=q.id, read_at=store.stamp(now), code=code, evaluation=seasons.evaluation()))
        for word in s.get("doubts", ()):
            print("::warning title=Forward test verdict suspended::{}: {}".format(q.id, word))
        for word in s.get("problems", ()):
            print("::warning title=Forward test verdict::{}: {}".format(q.id, word))
    store.append(os.path.join(out, FILE), new)
    for v in new:
        print("experiment: verdict written down, {}: {}".format(v["id"], v["text"]))
    return new


# --------------------------------------------------------------- the reviewer

def reviewer(out):
    """[(sport, forecaster, picks, {warning: Question})]: review.joined's picks, and
    the games still to finish beside them, because a verdict has to know what it
    is waiting for."""
    from experiment import report, review, seasons
    reg = seasons.registry()
    finished = {p["review"]["key"]: p for p in review.joined(out)}
    results = {r["key"]: r for r in store.read(os.path.join(out, settle.FILE))}
    rows = {r["key"]: r for r in store.read(os.path.join(out, capture.FILE))}
    groups = {}
    for r in store.read(os.path.join(out, review.FILE)):
        row = rows.get(r["prediction"])
        if row and not r["pilot"] and r["slot"] == report.PRIMARY_SLOT and not seasons.set_aside(row, reg):
            groups.setdefault((r["sport"], r["forecaster"]), []).append(dict(
                finished.get(r["key"], {"review": r}), start=row["start"], id=row["id"], slate_date=row["slate_date"], row=row,
                result=results.get("{}|{}".format(row["sport"], row["id"]))))

    def ask(name, picks, code):
        def flagged(p):
            return any(o["code"] == code for o in p["review"]["objections"])

        def judge(some):
            w = review.worth([p for p in some if "won" in p], code)
            return w and {"text": w["word"], "said": round(w["said"], 6), "won": round(w["won"], 6),
                          "range": w["span"] and [round(v, 6) for v in w["span"]], "rest_short": round(w["short_kept"], 6)}
        return Question("{}|{}".format(name, code), review.PLAN_FLAGGED, picks, lambda p: "won" in p and flagged(p),
                        lambda p: [p["review"]["key"], p["slate_date"], p["review"]["side"], p["review"]["chance"], flagged(p),
                                   (p["result"] or {}).get("winner")], judge,
                        lambda some: seasons.doubts([p["row"] for p in some], reg) + seasons.other_rules([p["review"] for p in some], reg))
    out = []
    for sport in report.PLAN:
        for forecaster in review.names_of(sport):
            picks = groups.get((sport, forecaster), [])
            codes = sorted({o["code"] for p in picks for o in p["review"]["objections"]})
            out.append((sport, forecaster, picks, {c: ask("review|{}|{}".format(sport, forecaster), picks, c) for c in codes}))
    return out


def reviewer_page(out, now=None):
    """review.text's page, except its last column: a warning is judged on its first
    500 flagged picks and the answer is the one on file."""
    from experiment import report, review
    filed = load(out)
    lines = ["# Was any warning worth having?", "", "A warning earns its place only if flagged picks fall short of their stated "
             "chance, with a range below zero, on its first {} flagged picks. That is read once and kept. The other columns keep "
             "counting: progress, not a finding.".format(review.PLAN_FLAGGED), ""]
    for sport, forecaster, picks, some in reviewer(out):
        done, body, notes = [p for p in picks if "won" in p], [], []
        for code, q in some.items():
            w = review.worth(done, code)
            if not w:
                continue
            s = standing(q, filed, now)
            word = {"counting": "{} of {} needed".format(s.get("n"), q.needed), "waiting": "{} in, {} may still finish or be corrected".format(
                s.get("n"), s.get("waiting")), "suspended": "suspended"}.get(s["state"]) or s["line"]["text"] + (
                    ". Read once, " + s["line"]["read_at"][:10] if s["state"] == "filed" else " (not written down yet)")
            notes += ["**Suspended, {}:** {}.".format(code, x) for x in s.get("doubts", ())]
            notes += ["**Check the verdict on {}.** {} It has not been changed.".format(code, x) for x in s.get("problems", ())]
            body.append([code, w["flagged"], report.pct(w["said"]), report.pct(w["won"]), report.span(w["span"]),
                         "{} → {}".format(report.pct(w["accuracy_all"]), report.pct(w["accuracy_kept"])),
                         "{} / {}".format(report.pct(w["roi_flagged"], True), report.pct(w["roi_kept"], True)), word])
        if body:
            lines += ["## {}, {}: {} picks".format(sport.upper(), forecaster, len(done)), ""] + report.table(
                ["Warning", "Flagged", "Said", "Won", "95% range of the gap", "Share right, all → without them",
                 "Return, flagged / rest", "Verdict"], body)
            for note in notes:
                lines += [note, ""]
    if len(lines) == 4:
        lines += ["No counted, finished picks yet."]
    return "\n".join(lines).rstrip() + "\n"


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--reviewer", action="store_true", required=True)
    print(reviewer_page(p.parse_args(argv).out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
