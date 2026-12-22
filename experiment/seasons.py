"""Which frozen numbers belong to which season, and what happens when a row has others.

    python3 -m experiment.seasons                                   # what is approved, and is it what is here?
    python3 -m experiment.seasons --check experiment/frozen/nba_v2.json    # may this file be proposed?

WHY THIS FILE EXISTS. PROTOCOL.md plans each verdict over more than one season
and says a season boundary needs new ratings, "refitted by the same recipe".
Three things stood in the way (all found and reproduced on 2026-12-22, before
any season had ended):

  * NO CHALLENGER COULD EVER PASS. The fifth condition asked for one set of
    frozen numbers. The plan says "no UNEXPLAINED change of version", and a
    planned refresh is explained.
  * NOTHING CHECKED THE SEASON. feeds.frozen("nba") read nba_v1.json whatever
    the date, so 2027-28 would have started from ratings two summers old, and
    every row would have carried the same fingerprint as before.
  * ONE WRONG FILE FOR ONE DAY WOULD HAVE ENDED THE TEST. It read as "did not
    pass", and since a verdict is read once, that would have been final.

WHAT A SEASON MAY CHANGE (REFRESH). Only what last season's games say about the
clubs and players: ratings, Elo, passers, player values, and the league's own
average and home edge. The models' weights, trees, inputs, penalties and carry
shares, the cut-offs and the calibration are the same bytes in every version.
That is the narrow reading of the plan, chosen on purpose: the ensemble that is
judged at the end is the one that started. refresh.py makes such a file from
finished games only, and check() refuses any other.

WHAT IS APPROVED is versions.json, and nothing else: each season's files by
fingerprint, the code that turns them into a chance (METHOD), the code that
judges (evaluation) and the code that refreshes. An entry there is the owner's
approval, so it is added in a change the owner reviews and never by a job.

WHAT HAPPENS OTHERWISE. A season with no approved version is not predicted: the
run fails and says so. A row whose numbers, settings or code are not on the list
SUSPENDS that sport's verdict (verdicts.py). That is neither a pass nor a fail,
and nothing is written down. It ends when the owner has looked and one of these
is on file in versions.json, with the reason:

  * approved: the code changed and the numbers did not (a feed moved, say);
  * set_aside: the numbers were wrong. EVERY row with that fingerprint is out,
    and each counts as a game not covered. A fingerprint and never a game, so
    nobody can drop the ones that lost;
  * neither, because the method changed. That is a new experiment."""

import argparse
import datetime
import hashlib
import json
import os
import sys

from fetchers import cfb as site_cfb
from fetchers import nba as site_nba
from fetchers import nfl as site_nfl

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REGISTRY = os.path.join(HERE, "versions.json")
FROZEN = os.path.join(HERE, "frozen")
# Everything between a source's answer and a prediction row: each module of this
# repository that a capture loads (test_forward_seasons runs one and compares).
# A row carries one fingerprint for all of it.
METHOD = tuple("experiment/{}.py".format(n) for n in ("capture", "cfb", "feeds", "model", "nba", "nfl", "seasons")) + tuple(
    "collect/{}.py".format(n) for n in ("run", "sources", "store")) + tuple("fetchers/{}.py".format(n) for n in ("cfb", "nba", "nfl")) + (
    "cfb_signals.py", "espn_dates.py", "espn_odds.py", "line_shop.py", "nba_signals.py", "nfl_signals.py",
    "nfl_winprob.py", "parlay_boost.py", "pulse.py", "signal_core.py", "slate_clock.py", "team_meta.py")
# Everything that turns rows into an answer.
JUDGE = tuple("experiment/{}.py".format(n) for n in ("report", "review", "settle", "verdicts"))
# What a new season may bring, by sport. Inside "ratings" and "qb" some numbers
# are choices the research made and stay (KEPT).
REFRESH = {"nfl": ("ratings", "elo", "qb"), "nba": ("ratings", "ratings_recent", "elo", "players", "league_gs_per_min"),
           "cfb": ("ratings", "elo", "passers")}
KEPT = {"ratings": ("lam", "rho"), "ratings_recent": ("lam", "rho"), "qb": ("K0", "half", "repl")}
LABELS = ("version", "season", "frozen_on", "refreshed_from", "home_edges")


class NotApproved(RuntimeError):
    """No approved numbers for this sport and season, or not the approved ones."""


def digest(blob):
    return hashlib.sha256(blob).hexdigest()[:16]


def file_digest(path):
    with open(path, "rb") as fh:
        return digest(fh.read())


# ------------------------------------------------------------- the list

def registry():
    with open(REGISTRY, encoding="utf-8") as fh:
        reg = json.load(fh)
    seen = [(v["sport"], v["season"]) for v in reg["versions"]]
    if len(set(seen)) != len(seen):
        raise NotApproved("versions.json names two versions for one season: {}".format(sorted(seen)))
    for sport in {s for s, _ in seen}:
        # The benchmark is part of the method: one set of the site's settings,
        # and one win model, for as long as the experiment runs.
        fixed = {(v["config"], v["files"].get("nfl_winprob", {}).get("fingerprint")) for v in reg["versions"] if v["sport"] == sport}
        if len(fixed) != 1:
            raise NotApproved("the versions of {} do not share one benchmark. That is a new experiment".format(sport))
    return reg


def season_of(sport, day):
    """The season an Eastern date belongs to, as the site's own fetchers name it
    (the NBA and ESPN name a season for the year it ends)."""
    if sport == "nfl":
        return site_nfl.season_for_date(day)
    if sport == "cfb":
        return site_cfb.season_for_date(day)
    return site_nba.season_year_for_date(datetime.date.fromisoformat(day))


def approved(sport, season, reg=None):
    return next((v for v in (reg or registry())["versions"] if (v["sport"], v["season"]) == (sport, season)), None)


def load(sport, season, reg=None):
    """(the frozen numbers, {id, season, frozen, nfl_winprob?}). The fingerprint
    is of the very bytes that were parsed, so what a row names is what made it."""
    v = approved(sport, season, reg)
    if v is None:
        raise NotApproved("no approved version of {} for season {} (experiment/versions.json)".format(sport, season))
    out = None
    stamp = {"id": v["id"], "season": season}
    for role, item in v["files"].items():
        with open(os.path.join(FROZEN, item["name"]), "rb") as fh:
            blob = fh.read()
        if digest(blob) != item["fingerprint"]:
            raise NotApproved("{} is {}, and versions.json approved {}".format(item["name"], digest(blob), item["fingerprint"]))
        stamp[role] = item["fingerprint"]
        if role == "frozen":
            out = json.loads(blob)
    if (out["sport"], out["season"], out["version"]) != (sport, season, v["id"]):
        raise NotApproved("{} says it is {} {} {}, not {} {} {}".format(
            v["files"]["frozen"]["name"], out["sport"], out["season"], out["version"], sport, season, v["id"]))
    return out, stamp


def shared(sport, reg=None):
    """What every version of a sport has in common: the models and the cut-offs.
    No rating is in it, so a caller that does not say which season it means
    (review.py) cannot be handed the wrong season's."""
    whole, _ = load(sport, max(v["season"] for v in (reg or registry())["versions"] if v["sport"] == sport), reg)
    return {k: whole[k] for k in ("models", "selection")}


# -------------------------------------------------------- the fingerprints

def _code(paths):
    return digest("\n".join("{} {}".format(p, file_digest(os.path.join(ROOT, p))) for p in paths).encode())


def method():
    """One fingerprint for the code that makes a prediction."""
    return _code(METHOD)


def evaluation():
    """One for the code, conditions and planned numbers that judge."""
    return _code(JUDGE)


def refresher():
    return _code(("experiment/refresh.py",))


def listed(reg, what):
    return {a["fingerprint"] for a in reg["approved"][what]}


# ------------------------------------------------------------- the question

def unexplained(row, reg):
    """Why this prediction row does not belong to the approved experiment, in
    words, or None."""
    got, season = row["version"], season_of(row["sport"], row["slate_date"])
    v = approved(row["sport"], season, reg)
    if v is None:
        return "season {} has no approved version".format(season)
    if row["slate_date"] < v["from"]:
        return "{} was used before it was approved, on {}".format(v["id"], v["from"])
    for role, item in v["files"].items():
        if got.get(role) != item["fingerprint"]:
            return "its {} numbers are {}, and season {} is approved on {}".format(
                "win model's" if role == "nfl_winprob" else "frozen", got.get(role) or "not named", season, item["fingerprint"])
    if got.get("config") != v["config"]:
        return "the site's settings were {}, not {}".format(got.get("config") or "not named", v["config"])
    if "method" in got:
        if got["method"] not in listed(reg, "method"):
            return "the code that made it ({}) is not approved".format(got["method"])
        if (got.get("id"), got.get("season")) != (v["id"], season):
            return "it names itself {} {}, not {} {}".format(got.get("id"), got.get("season"), v["id"], season)
    elif got.get("code") not in reg["code_before_method"]:
        return "the commit that made it ({}) is not approved".format(got.get("code") or "not named")
    return None


def set_aside(row, reg=None):
    """The owner looked and ruled these numbers out, whole fingerprint at a time."""
    out = {a["fingerprint"] for a in (reg or registry())["set_aside"]}
    return bool(out & {row["version"].get(k) for k in ("frozen", "nfl_winprob", "config", "method", "code")})


def doubts(rows, reg=None):
    """[words]: every kind of unexpected change among these rows, with how many
    games and the first day, and a change to the judge itself. [] is the only
    answer that lets a verdict be read."""
    reg = reg or registry()
    out = [] if evaluation() in listed(reg, "evaluation") else [
        "the code or the numbers that judge have changed ({} is not approved)".format(evaluation())]
    found = {}
    for r in rows:
        why = None if set_aside(r, reg) else unexplained(r, reg)
        if why:
            found.setdefault(why, []).append(r["slate_date"])
    return out + ["{} game{} from {}: {}".format(len(days), "" if len(days) == 1 else "s", min(days), why) for why, days in found.items()]


def other_rules(reviews, reg=None):
    """[words] when the reviewer's own rules changed among these reviews."""
    good = listed(reg or registry(), "review")
    odd = sorted({r.get("rules") or "not named" for r in reviews} - good)
    return ["the reviewer's rules were {} in some of them, which is not approved".format(", ".join(odd))] if odd else []


# ------------------------------------------------------ a file for a new season

def check(new, reg=None):
    """[what is wrong] with a proposed season's file. It may differ from the
    approved version before it only where REFRESH says."""
    reg, sport = reg or registry(), new.get("sport")
    before = [v for v in reg["versions"] if v["sport"] == sport and v["season"] < new.get("season", 0)]
    if not before:
        return ["no approved version of {} comes before season {}".format(sport, new.get("season"))]
    last = max(before, key=lambda v: v["season"])
    old, out = load(sport, last["season"], reg)[0], []
    if new["season"] != last["season"] + 1:
        out.append("season {} does not follow {}".format(new["season"], last["season"]))
    made = new.get("refreshed_from") or {}
    if (made.get("version"), made.get("season"), made.get("refresh")) != (last["id"], last["season"], refresher()):
        out.append("it was not made by the approved refresh of {}: {}".format(last["id"], made))
    if not made.get("through") or season_of(sport, made["through"]) != last["season"] or made["through"] >= new.get("frozen_on", ""):
        out.append("it reads games through {}, which is not the end of season {}".format(made.get("through"), last["season"]))
    if refresher() not in listed(reg, "refresh"):
        out.append("refresh.py itself is not the approved one ({})".format(refresher()))
    for k in sorted(set(old) | set(new)):
        if k in LABELS or k in REFRESH[sport]:
            continue
        if old.get(k) != new.get(k):
            out.append("{} changed. That is a new method, which needs a new experiment".format(k))
    for k in REFRESH[sport]:
        if type(new.get(k)) is not type(old[k]) or (isinstance(old[k], dict) and not new[k]):
            out.append("{} is missing or empty".format(k))
            continue
        for fixed in KEPT.get(k, ()):
            pairs = [(old[k], new[k])] if k == "qb" else [(old[k].get(m) or {}, new[k].get(m) or {}) for m in set(old[k]) | set(new[k])]
            if any(a.get(fixed) != b.get(fixed) for a, b in pairs):
                out.append("{}: {} changed. That is a new method, which needs a new experiment".format(k, fixed))
        if old[k] == new[k]:
            out.append("{} did not change: these are still last season's".format(k))
    return out


def status(reg=None):
    """Lines saying what is approved and whether the files here are that."""
    reg, out = reg or registry(), []
    for v in sorted(reg["versions"], key=lambda v: (v["sport"], v["season"])):
        try:
            load(v["sport"], v["season"], reg)
            word = "the file here is the approved one"
        except (NotApproved, OSError) as exc:
            word = "WRONG: {}".format(exc)
        out.append("{} season {}: {}, from {}. {}".format(v["sport"], v["season"], v["id"], v["from"], word))
    for name, now in (("method", method()), ("evaluation", evaluation()), ("refresh", refresher())):
        out.append("{}: {} {}".format(name, now, "approved" if now in listed(reg, name) else "NOT APPROVED"))
    return out


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--check", metavar="FILE", help="a file refresh.py made for a new season")
    args = p.parse_args(argv)
    if not args.check:
        lines = status()
        print("\n".join(lines))
        return 1 if any("WRONG" in x or "NOT APPROVED" in x for x in lines) else 0
    with open(args.check, "rb") as fh:
        blob = fh.read()
    wrong = check(json.loads(blob))
    print("\n".join("NO: " + w for w in wrong) or "It may be proposed. Fingerprint {}. The owner approves it by adding it to "
          "experiment/versions.json.".format(digest(blob)))
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
