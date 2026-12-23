"""Is the NFL win model still calibrated? Watched at every refit. DECIDES NOTHING.

    python3 nfl_winprob.py --fit --watch data/nfl_calibration.jsonl   # the weekly job: refit, then write a line here
    python3 nfl_calibration.py --report                               # every line so far, in words
    python3 -m tools.nfl_calibration_study                            # every number below, re-derived (needs numpy)

WHY THIS EXISTS. nfl_winprob.refusal asks two things of a new fit: does it beat
always-home, and did it find enough games. Neither is about calibration, which is
the one thing the site claims for this number ("the chance this team wins"). With
every chance stretched by half (a 70% said as 78%) the refit still beats
always-home and is accepted. Measured 2026-12-22 on the real 4,384 games.

OBSERVATION ONLY (the owner, 2026-12-22: "Build the proposed calibration
safeguards in observation mode first"). It runs after the refit has been written
or refused, it cannot reach that decision, and if it breaks the job says so and
goes on. Each run adds one line to data/nfl_calibration.jsonl saying what each
check would have done. Turning any of it on is a separate change, for the owner.

THE THREE CHECKS, AND WHAT EACH WOULD DO.

  JUMP     would REFUSE. This week's weights and last week's are asked about the
           same games (this season's and last's). A week adds about 16 games to
           4,384, so honest versions nearly agree, and no result is needed to see
           that two versions do not: there is no luck in it.
  RECORD   would WARN. The walk-forward record, all seasons since 2015: do
           favorites win as often as said, and does the result move one for one
           with the chance (slope 1; under 1 is too sure)?
  RUNNING  would WARN. Each new game once, at the chance the version on file gave
           it before it was played. Which fits the results better: the chances as
           said, or the same chances pulled in or pushed out? Flagged at 20 to 1.

WHY ONLY ONE OF THEM WOULD REFUSE. Refusing a refit keeps last week's weights.
When the long record looks bad, last week's version is the same recipe on all but
16 of the same games and has the same fault, so refusing would swap a version for
its twin and, since the record barely moves in a week (0.998 correlated), would go
on doing it for months. The first draft of this check did exactly that:

  PROPOSED FIRST: refuse when a 95% range misses, on the whole record, each week.
      on the 191 real weekly refits since 2015-16         8 refused, all by bad luck
      on simulated valid refits, any one week                 15% refused
      at least once in five seasons of weekly looks           31% (40-48% in two
                                                              less tidy worlds)
      once refused, weeks it stays refused                    34 (median)

  Two causes. The same games are read again every week, so one unlucky stretch is
  counted for years. And a valid fit is not perfect: learning from finite data
  makes it a touch too sure (its slope averages below 1), which a bare 95% range
  slowly learns to punish as games pile up.

HOW THE LINES WERE SET. Each world draws every result since 2010 from a known
truth on the real inputs and re-runs the real procedure: 12 season-ahead fits and
206 weekly refits. 1,000 worlds, and 400 each where the truth is the closing price
instead, and where home edge fades over the years.

      line                                  valid refits flagged
      JUMP    stretch outside 0.95-1.05     0 of 156,600 at today's sample size,
              or 1 point of average move    0 of 206 real ones, 0 of the 6 made in
                                            production (their largest: 1.022, 0.5)
      RECORD  3.0 standard errors           5% of five-season stretches (7%, 9%)
      RUNNING 20 to 1                       3% of five-season stretches (9%, 7%)

  RUNNING needs no correction for being read every week. If the chances are right,
  a bet against them at fair odds has no edge, and a bettor with no edge turns $1
  into $20 at any time at all no more than once in 20 tries (Ville). Each game
  enters once, so nothing overlaps either.

WHAT IT WOULD CATCH.

      every version's chances stretched     at the first refit
          x1.10 (70% said as 72%)           JUMP 100%    RECORD 18%
          x1.25 (70% said as 74%)           JUMP 100%    RECORD 76%
          x1.50 (70% said as 78%)           JUMP 100%    RECORD 100%
      the world changes and the model does  within one season / two / three
      not, so only new games are wrong
          x1.25                             RUNNING  5% / 26% / 43%
          x1.50                             RUNNING 36% / 80% / 94%
          x2.00 (70% said as 84%)           RUNNING 94% / 100% / 100%

  Real kinds of fault, put into the real games and the real fit. JUMP saw: this
  season's results reversed, EPA in other units, a result leaking into its own
  input, inputs on the wrong games, last season's margin known only in week 1 (the
  fault of 2026-12-22), a margin with its sign flipped, a heavier penalty. The gate
  in place today saw one of them (EPA times 100).

WHAT IT CANNOT SEE.
  * A slow change in the league. One season is 272 games. A model a quarter too
    sure goes a season unnoticed 19 times in 20, whatever is asked of it.
  * An input that goes missing, one bad week, a season counted twice: these barely
    move the chances. fetchers.nfl._believable and the starter rules watch inputs.
  * A fault that was already in the version on file on the day this began. The
    record is the only check on that one, and it reads 0.94 today.
  * What the page said. RUNNING uses the version on file and the inputs as they
    stand after the game, so a starter corrected afterwards is corrected here too.
  * A deliberate change (a new input, a repair) may be a jump, rightly. If JUMP is
    ever switched on it needs a way for the owner to say "yes, that was me".

THE PRICE IS NOT USED, though it would see a stretch sooner than results do. A
gate that reads the market decides which version is published by how well it
follows the line, which is invariant 1 broken by the back door.

A change to a line, a check or PULLS is a new VERSION: rows of different versions
are never read together, and a line is not moved because of what it flagged.
"""

import argparse
import datetime
import json
import math
import os
import sys

import nfl_winprob

FILE = "data/nfl_calibration.jsonl"
VERSION = 1
STRETCH = (.95, 1.05)
MOVE = .01
RECORD_LINE = 3.0
ODDS = 20
# The other stories RUNNING tells: the chances were said half too sure, a quarter
# too sure, a quarter too shy, half too shy. The average of the four is one bet.
PULLS = (1 / 1.5, 1 / 1.25, 1.25, 1.5)


def _logit(p):
    p = min(max(p, 1e-9), 1 - 1e-9)
    return math.log(p / (1 - p))


def jump(rows, new, old):
    """The two versions on the same games, or None when there is no old one. Each
    is asked with its own averages and scales: those are part of the version."""
    latest = max(r["season"] for r in rows)
    said = [(nfl_winprob.predict(old, r["features"]), nfl_winprob.predict(new, r["features"]))
            for r in rows if r["season"] >= latest - 1] if old else []
    if not said or any(p is None for pair in said for p in pair):
        return None
    x, y = [_logit(a) for a, _ in said], [_logit(b) for _, b in said]
    mx, my = sum(x) / len(x), sum(y) / len(y)
    stretch = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sum((a - mx) ** 2 for a in x)
    move = sum(abs(a - b) for a, b in said) / len(said)
    return {"games": len(said), "stretch": round(stretch, 4), "move": round(move, 5),
            "flag": not STRETCH[0] <= stretch <= STRETCH[1] or move > MOVE}


def record(tested):
    """`tested` is nfl_winprob.walk_forward: each season by a fit that had not seen
    it. Both numbers judged are in standard errors."""
    g0 = g1 = h0 = h1 = h2 = 0.0
    for r in tested:
        x = _logit(r["p_model"])
        p = nfl_winprob._sigmoid(x)
        v, off = p * (1 - p), r["home_won"] - p
        g0, g1, h0, h1, h2 = g0 + off, g1 + off * x, h0 + v, h1 + v * x, h2 + v * x * x
    # A score test: how surprising are these results if the chances are exactly as
    # said, whatever the home edge? The slope is one step from 1, near enough to read.
    pull, room = g1 - h1 / h0 * g0, h2 - h1 * h1 / h0
    surprise = pull / math.sqrt(room)
    said = [max(r["p_model"], 1 - r["p_model"]) for r in tested]
    won = [r["home_won"] if r["p_model"] >= .5 else 1 - r["home_won"] for r in tested]
    gap = (sum(won) - sum(said)) / math.sqrt(sum(p * (1 - p) for p in said))
    return {"games": len(tested), "slope": round(1 + pull / room, 3), "slope_errors": round(surprise, 2),
            "said": round(sum(said) / len(said), 4), "won": round(sum(won) / len(won), 4), "gap_errors": round(gap, 2),
            "flag": abs(surprise) > RECORD_LINE or abs(gap) > RECORD_LINE}


def running(graded):
    """`graded` is every new game so far, [id, home chance, home won]."""
    against = [0.0] * len(PULLS)
    peak, best = -math.inf, None
    for _, p, won in graded:
        x = _logit(p) * (1 if won else -1)
        for i, pull in enumerate(PULLS):
            against[i] += math.log(nfl_winprob._sigmoid(pull * x)) - math.log(nfl_winprob._sigmoid(x))
        top = max(against)
        now = top + math.log(sum(math.exp(a - top) for a in against) / len(PULLS))
        if now > peak:
            peak, best = now, PULLS[against.index(top)]
    if not graded:
        return {"games": 0, "odds": 1.0, "peak": 1.0, "fits": None, "flag": False}
    # Once past the line it stays flagged: the promise is about the whole path.
    return {"games": len(graded), "odds": float("%.4g" % math.exp(min(now, 50))), "peak": float("%.4g" % math.exp(min(peak, 50))),
            "fits": round(best, 3), "flag": peak >= math.log(ODDS)}


def read(path):
    """Every line on file, oldest first. A damaged file raises: starting the count
    again because a line could not be read would hide what it said."""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def fresh(rows, old, before):
    """(new games graded by the version that was on file, or why there are none).

    `through` is the last week that version had seen. It is taken from the line that
    was written beside it, and only when that line is about this very file: with a
    week's line missing, the file may already have learned from the games it would
    be graded on here."""
    mine = [r for r in before if r["version"] == VERSION]
    if not old or not mine:
        return [], "the first line: counting starts with the next refit"
    on_file = mine[-1]["on_file"]
    if (on_file["fitted_at"], on_file["games"]) != (old.get("fitted_at"), old.get("games")):
        return [], "the version on file is not the one the last line describes, so these games are not counted"
    done = {g[0] for r in mine for g in r["graded"]}
    out = []
    for r in sorted(rows, key=lambda r: (r["season"], r["week"], r["home"])):
        name = "{}_{:02d}_{}_{}".format(r["season"], r["week"], r["away"], r["home"])
        if [r["season"], r["week"]] > on_file["through"] and name not in done:
            out.append([name, round(nfl_winprob.predict(old, r["features"]), 5), r["home_won"]])
    return out, None


def line(rows, new, old, refused, before, now):
    """One refit, watched. `refused` is what nfl_winprob.refusal said, or None."""
    graded, note = fresh(rows, old, before)
    mine = [r for r in before if r["version"] == VERSION]
    on_file = {"fitted_at": new["fitted_at"], "games": new["games"], "through": max([r["season"], r["week"]] for r in rows)}
    if refused:                 # last week's version stays, and has still not seen these games
        on_file = mine[-1]["on_file"] if mine and note is None else {
            "fitted_at": (old or {}).get("fitted_at"), "games": (old or {}).get("games"), "through": on_file["through"]}
    checks = {"jump": jump(rows, new, old), "record": record(nfl_winprob.walk_forward(rows)),
              "running": running([g for r in mine for g in r["graded"]] + graded)}
    return {"version": VERSION, "mode": "observation", "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "refit": {"fitted_at": new["fitted_at"], "games": new["games"], "refused": refused}, "on_file": on_file,
            "graded": graded, "not_graded": note, "checks": checks,
            "would_refuse": bool(checks["jump"] and checks["jump"]["flag"]),
            "would_warn": [name for name in ("record", "running") if checks[name]["flag"]]}


def words(row):
    j, r, n = (row["checks"][k] for k in ("jump", "record", "running"))
    mark = lambda check: " FLAGGED" if check["flag"] else ""
    return ["{}: refit on {} games, {}. In observation: these checks would have {}{}.".format(
                row["at"][:10], row["refit"]["games"], "refused by the gate in place" if row["refit"]["refused"] else "published",
                "REFUSED it" if row["would_refuse"] else "let it through",
                " and warned about the " + " and the ".join({"record": "long record", "running": "new games"}[w] for w in row["would_warn"]) if row["would_warn"] else ""),
            "  jump     " + ("no earlier version to compare with" if j is None else
                             "stretch {:.3f} (allowed {} to {}), average move {:.2f} points (allowed {:.0f}), on {} games{}".format(
                                 j["stretch"], *STRETCH, 100 * j["move"], 100 * MOVE, j["games"], mark(j))),
            "  record   slope {:.2f} ({:+.1f} standard errors), favorites said {:.1f}% and won {:.1f}% ({:+.1f}), line {}, on {} games{}".format(
                r["slope"], r["slope_errors"], 100 * r["said"], 100 * r["won"], r["gap_errors"], RECORD_LINE, r["games"], mark(r)),
            "  running  {} new games, {:.3g} to 1 against the chances as said, at most {:.3g} so far (line {}){}{}".format(
                n["games"], n["odds"], n["peak"], ODDS, mark(n), "; " + row["not_graded"] if row["not_graded"] else "")]


def watch(path, rows, new, old, refused, now=None):
    """Called by nfl_winprob after its own decision is made and written."""
    row = line(rows, new, old, refused, read(path), now or datetime.datetime.now(datetime.timezone.utc))
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, sort_keys=True) + "\n")
    print("\n".join(words(row)))
    return row


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--report", action="store_true", required=True)
    parser.add_argument("--path", default=FILE)
    rows = read(parser.parse_args(argv).path)
    mine = [r for r in rows if r["version"] == VERSION]
    print("NFL calibration watch, in observation: it decides nothing. {} refits watched, {} it would have refused, {} with a warning.".format(
        len(mine), sum(r["would_refuse"] for r in mine), sum(bool(r["would_warn"]) for r in mine)))
    for row in mine:
        print("\n".join(words(row)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
