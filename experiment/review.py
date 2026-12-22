"""The independent reviewer: argues against each prediction, before the game.

    python3 -m experiment.review --out DIR            # review what has not started
    python3 -m experiment.review --out DIR --report   # was any warning worth having?

Rules, not a language model. It reads a prediction row and writes its own row in
reviews.jsonl. It never changes a prediction, a chance or a pick, and nothing on
the site reads it.

WHAT COUNTS AS MATERIAL. An objection is material for one of two reasons only:
  measured  picks like this one have fallen short of their stated chance on
            past seasons, with a range that excludes zero
  fact      an input is missing, or something known now contradicts what the
            model assumed, and the pick depends on it
Everything else is `untested`: listed, tracked, and never called material. "No
material objection" is a normal answer.

WHAT IT WILL NOT DO. It gives no bonus for a matchup, and it is never surer
because models agree: on 3,105 NFL, 10,479 NBA and 5,824 college games the
picks with the least disagreement were no more reliable than their stated
chance, and those with the most were no less (experiment/research/README.md)."""

import argparse
import datetime
import math
import os
import re
import sys

from collect import store
from experiment import capture, feeds, model, report, settle

FILE = "reviews.jsonl"
SCHEMA = 1

# When the model rated its side this far above the market's no-vig chance, it
# won far less often than it said, in every sport: said, won, games. The same
# picks won at the market's chance almost exactly, so the market was right.
# Walk-forward: NFL 2015-2026, NBA 2017-2027, college 2016-2026.
MARKET_GAP = .05
MARKET_HISTORY = {"nfl": (.630, .520, 700), "nba": (.643, .513, 2624), "cfb": (.680, .573, 1453)}

# The first games of a season. Only the NBA's were measurably overrated: said
# 64.5%, won 60.8%, short by 3.7 points [0.3, 7.0] on 783.
EARLY = {"nfl": (4, None), "nba": (5, .037), "cfb": (4, None)}

# Rates that barely repeat: the correlation between a club's odd and even games
# in one season. NFL 2021-25: special teams 0.06, turnovers 0.09, red-zone
# touchdowns 0.12, against 0.57 for points a play. College 2022-25: turnovers
# 0.17. NBA: nothing under 0.46, so it has no such group.
NOISE = {"nfl": ("st_", "torate_", "rz_"), "cfb": ("torate_",), "nba": ()}
NOISE_WORDS = {"nfl": "special teams, turnovers and red-zone finishing", "cfb": "turnovers"}

GROUPS = {
    "nfl": {"home field": ("nh",), "rest": ("rest", "bye", "short"), "quarterbacks": ("qbd", "qbout"),
            "other absences": ("ab_",)},
    "nba": {"home court": ("nh",), "schedule": ("b2b", "rest", "dn7", "trav"), "absences": ("lst",)},
    "cfb": {"home field": ("nh",), "rest": ("rest",), "quarterbacks": ("qbd", "qbchg", "qbret"),
            "conference strength": ("conf",)}}

# An untested objection worth less than this is dropped: chances are printed in
# whole points, and one that would not change the number is not an argument.
LEAST_POINTS = 1.0

PLAN_FLAGGED = 500         # flagged picks needed to see a six-point shortfall four times in five


def names_of(sport):
    """The two forecasters reviewed: the challenger under test, and production."""
    return report.PLAN[sport]["challenger"], report.PLAN[sport]["production"]


def side_chance(p_home, home):
    return p_home if home else 1 - p_home


def pct(p):
    return "{:.0f}%".format(100 * p)


def without(feats, names):
    """The features with one group set level between the clubs. A name ending in
    an underscore is a family (st_ is st_off, st_def, st_net)."""
    return {k: (0.0 if v is not None and any(k == n or (n.endswith("_") and k.startswith(n)) for n in names) else v)
            for k, v in feats.items()}


def ask(sport, feats):
    """The frozen ensemble's answer to altered features."""
    module = {"nfl": capture.feeds.nfl, "nba": capture.feeds.nba, "cfb": capture.feeds.cfb}[sport]
    return module.predict(feeds.frozen(sport), feats)[sport + "_ensemble"]["prob"]


def objection(code, basis, text, points=None, material=False):
    return {"code": code, "basis": basis, "material": bool(material), "text": text,
            "points": None if points is None else round(100 * points, 1)}


# ------------------------------------------------------------ the objections

def market(row, home, chance):
    price = row["market"]["decision"]
    if not price:
        return objection("no_market", "fact", "No two-sided price, so nothing outside the model checks it.")
    fair = side_chance(price["fair_home"], home)
    gap = chance - fair
    if gap <= 0:
        return None
    said, won, n = MARKET_HISTORY[row["sport"]]
    if gap < MARKET_GAP:
        return objection("market", "untested", "The market is a little lower, {}.".format(pct(fair)), gap)
    return objection("market", "measured", "The market says {}{}. In {:,} past picks this far above it, the model said "
                     "{} and won {}.".format(pct(fair), ", and prefers the other side" if fair < .5 else "", n, pct(said), pct(won)),
                     gap, True)


def early(row, chance):
    first, short = EARLY[row["sport"]]
    if row["games"] >= first:
        return None
    text = "Only {} game{} of this season behind one club.".format(row["games"], "" if row["games"] == 1 else "s")
    if short:
        return objection("early", "measured", text + " Such picks have won {:.1f} points less often than stated.".format(100 * short),
                         short, True)
    return objection("early", "untested", text + " Past seasons show no shortfall from that.")


def missing(row, home, chance):
    out = []
    for why in row["why_not"]:
        if why == "no two-sided moneyline":
            continue
        doubt = re.match(r"(\S+) starting quarterback unverified", why)
        if doubt:
            side = "home" if doubt.group(1) == row["home"] else "away"
            other = ((row.get("what_if") or {}).get(side) or {}).get("prob_if_not")
            swing = None if other is None else chance - side_chance(other, home)
            out.append(objection("starter_unverified", "fact", "Nobody can say who starts at quarterback for {}.{}".format(
                doubt.group(1), "" if swing is None else " The model says {} one way and {} the other.".format(
                    pct(chance), pct(chance - swing))), None if swing is None else abs(swing), True))
        else:
            out.append(objection("missing_input", "fact", "Missing: {}.".format(why), None, True))
    return out


def tonight(row, home, chance):
    """NBA only: the model's own answer once tonight's list is taken at its
    word. It assumed every regular who played last time plays again."""
    if row["sport"] != "nba" or not row.get("availability") or not row.get("what_if"):
        return [], {}
    lost, doubts = {"home": 0.0, "away": 0.0}, {"home": 0.0, "away": 0.0}
    named = {"out": [], "doubt": []}
    for side in ("home", "away"):
        listed = {str(r[4]): r[2] for r in row["availability"][side]}
        for man in row["what_if"][side]:
            status = listed.get(man["id"])
            if man["last"] and status:
                kind = "out" if status == "Out" else "doubt"
                (lost if kind == "out" else doubts)[side] += man["worth"]
                named[kind].append("{} ({})".format(man["name"], row[side]))

    def chance_if(home_loses, away_loses):
        feats = dict(row["inputs"])
        feats["lst"] = (feats.get("lst") or 0.0) - home_loses + away_loses
        return side_chance(ask("nba", feats), home)
    out, answers = [], {}
    base = side_chance(ask("nba", row["inputs"]), home)
    if named["out"]:
        now = chance_if(lost["home"], lost["away"])
        answers["tonight's list"] = round(now, 4)
        if now < base:
            out.append(objection("ruled_out", "fact", "The model expected {} to play. Without them it would say {}, not {}.".format(
                ", ".join(named["out"]), pct(now), pct(base)), base - now, now < .5 <= base))
    if named["doubt"]:
        mine, theirs = ("home", "away") if home else ("away", "home")
        worst = chance_if(*[lost[s] + (doubts[s] if s == mine else 0.0) for s in ("home", "away")])
        answers["and every doubtful regular on this side sits"] = round(worst, 4)
        if worst < base:
            out.append(objection("doubtful", "untested", "In doubt tonight: {}. If this side's all sit, the model would say {}.".format(
                ", ".join(named["doubt"]), pct(worst)), base - worst))
    return out, answers


def questionable(row, home, chance):
    """NFL only: a starter on the report short of Out, on the side picked."""
    side = "home" if home else "away"
    starter = ((row.get("starters") or {}).get(side) or {}).get("name")
    mine = (row.get("availability") or {}).get(side) or []
    if row["sport"] != "nfl" or not starter:
        return None
    listed = [r for r in mine if r[0] == starter and r[2] != "Out"]
    other = ((row.get("what_if") or {}).get(side) or {})
    if not listed or other.get("starter_now") != "in":
        return None
    sits = side_chance(other["prob_if_not"], home)
    if sits >= chance:
        return None
    # Listed Questionable, NFL starters have played 143 of 147 since 2016.
    return objection("starter_listed", "untested", "{} is listed {}. If he sits, the model would say {}.".format(
        starter, listed[0][2], pct(sits)), chance - sits)


def disagreement(row, home, forecaster):
    others = sorted(k for k, v in row["models"].items() if k != forecaster and (v["prob"] > .5) != home)
    if not others:
        return None
    return objection("other_models", "untested", "Picks the other side: {}. Past picks the models split on were no less "
                     "reliable than stated.".format(", ".join(others)))


# ------------------------------------------------------------------- a review

def review(row, forecaster):
    """The case against one forecaster's pick, or None when it has no pick.
    Pure: everything it says is in the row or in the constants above."""
    p = (row["models"].get(forecaster) or {}).get("prob")
    if p is None or p == .5:
        return None
    sport, home = row["sport"], p > .5
    chance = side_chance(p, home)
    found = [market(row, home, chance), early(row, chance)] + missing(row, home, chance)
    answers, unknown = {}, []
    if forecaster == sport + "_ensemble":
        base = side_chance(ask(sport, row["inputs"]), home)
        for group, names in GROUPS[sport].items():
            answers["without " + group] = round(side_chance(ask(sport, without(row["inputs"], names)), home), 4)
        if NOISE[sport]:
            level = side_chance(ask(sport, without(row["inputs"], NOISE[sport])), home)
            answers["without " + NOISE_WORDS[sport]] = round(level, 4)
            if level < base:
                found.append(objection("unrepeatable", "untested", "Part of the case is {}, which barely carry over from game "
                                       "to game. Level on those, the model would say {}.".format(NOISE_WORDS[sport], pct(level)), base - level))
        extra, more = tonight(row, home, chance)
        found += extra
        answers.update(more)
        found.append(questionable(row, home, chance))
    found.append(disagreement(row, home, forecaster))
    if row["availability"] is None:
        unknown.append("No free source lists college absences or bowl opt-outs." if sport == "cfb"
                       else "No injury list has answered in the last {} hours.".format(capture.INJURY_MAX_AGE_HOURS))
    if sport == "cfb" and row["inputs"].get("qbd") is None:
        unknown.append("Who has been playing quarterback: the free play file has stopped naming passers.")
    if not row["market"]["consensus"]:
        unknown.append("What the other books say: there is no snapshot from the last day.")
    found = [o for o in found if o and (o["material"] or o["points"] is None or o["points"] >= LEAST_POINTS)]
    material = [o for o in found if o["material"]]
    # The strongest case: a missing fact cannot be sized, so it leads; then by
    # the points of chance at stake.
    ranked = sorted(material or found, key=lambda o: (-math.inf if o["points"] is None and o["material"] else -(o["points"] or 0.0), o["code"]))
    return {"pick": row["home"] if home else row["away"], "side": "home" if home else "away", "chance": round(chance, 6),
            "verdict": "{} material objection{}".format(len(material), "" if len(material) == 1 else "s") if material
            else "No material objection", "strongest": ranked[0] if ranked else None, "objections": found,
            "unknown": unknown, "sensitivity": answers, "invalidated_by": invalidators(row, home, chance, forecaster)}


def invalidators(row, home, chance, forecaster):
    out, side = [], "home" if home else "away"
    if row["sport"] == "nfl":
        for s in ("home", "away"):
            man = ((row.get("starters") or {}).get(s) or {})
            other = (row.get("what_if") or {}).get(s) or {}
            if not man.get("name"):
                out.append("{}'s starter is named, whoever he is.".format(row[s]))
            elif forecaster == "nfl_ensemble" and other.get("starter_now") == "in":
                out.append("{} does not start for {}: the model would say {}.".format(
                    man["name"], row[s], pct(side_chance(other["prob_if_not"], home))))
            else:
                out.append("{} does not start for {}.".format(man["name"], row[s]))
    elif row["sport"] == "nba" and row.get("what_if"):
        out_now = {str(r[4]) for r in (row.get("availability") or {}).get(side, ()) if r[2] == "Out"}
        there = [m for m in row["what_if"][side] if m["last"] and m["id"] not in out_now]
        if there and forecaster == "nba_ensemble":
            man = there[0]
            feats = dict(row["inputs"], lst=(row["inputs"].get("lst") or 0.0) + (-man["worth"] if home else man["worth"]))
            out.append("{} is ruled out for {}: the model would say {}.".format(
                man["name"], row[side], pct(side_chance(ask("nba", feats), home))))
    else:
        out.append("The quarterback or several starters sit out. Nothing here would know.")
    price = row["market"]["decision"]
    if price:
        out.append("As a bet, any price shorter than {:+d}, the market's own chance for this side.".format(
            report.american(side_chance(price["fair_home"], home))))
    out.append("The game moves to another day or place.")
    return out


# ----------------------------------------------------------------------- run

def run(out, now=None):
    """Review every prediction whose game has not started and that has none."""
    now = now or datetime.datetime.now(store.UTC)
    path = os.path.join(out, FILE)
    done, rows, late = {r["key"] for r in store.read(path)}, [], 0
    for row in store.read(os.path.join(out, capture.FILE)):
        for forecaster in names_of(row["sport"]):
            key = row["key"] + "|" + forecaster
            if key in done:
                continue
            if store.instant(row["start"]) <= now:
                late += 1            # a review written after the start proves nothing
                continue
            made = review(row, forecaster)
            if made:
                rows.append(dict(made, type="review", schema=SCHEMA, key=key, prediction=row["key"], forecaster=forecaster,
                                 sport=row["sport"], pilot=row["pilot"], slot=row["slot"], reviewed_at=store.stamp(now),
                                 rules=capture.digest(os.path.abspath(__file__))))
    store.append(path, rows)
    print("experiment: reviewed {} predictions, {} with a material objection, {} already started".format(
        len(rows), sum(r["verdict"] != "No material objection" for r in rows), late))
    return rows


# ------------------------------------------------- was a warning worth having?

def joined(out):
    """[{review, won, profit, day, chance}] for finished, counted, morning games."""
    results = {r["key"]: r for r in store.read(os.path.join(out, settle.FILE))}
    rows = {r["key"]: r for r in store.read(os.path.join(out, capture.FILE))}
    got = []
    for r in store.read(os.path.join(out, FILE)):
        row = rows.get(r["prediction"])
        if r["pilot"] or r["slot"] != report.PRIMARY_SLOT or not row:
            continue
        end = results.get("{}|{}".format(row["sport"], row["id"]))
        if not end or end.get("winner") not in ("home", "away"):
            continue
        won, price = end["winner"] == r["side"], row["market"]["decision"]
        got.append({"review": r, "won": won, "slate_date": row["slate_date"], "chance": r["chance"], "sport": r["sport"],
                    "profit": None if not price else (report.espn_odds.american_to_decimal(price[r["side"]]) - 1 if won else -1.0)})
    return got


def worth(picks, code):
    """What skipping every pick with this warning would have done."""
    flagged = [p for p in picks if any(o["code"] == code for o in p["review"]["objections"])]
    kept = [p for p in picks if p not in flagged]
    if not flagged or not kept:
        return None

    def short(rows):
        return report.mean([p["won"] - p["chance"] for p in rows])

    def back(rows):
        priced = [p["profit"] for p in rows if p["profit"] is not None]
        return report.mean(priced) if priced else None
    span = report.interval(report.by_day(flagged, lambda p: p["won"] - p["chance"]), report.mean)
    if len(flagged) < PLAN_FLAGGED:
        word = "{} of {} needed".format(len(flagged), PLAN_FLAGGED)
    elif span and span[1] < 0 and short(flagged) < short(kept):
        word = "earns its place"
    else:
        word = "has not helped"
    return {"flagged": len(flagged), "said": report.mean([p["chance"] for p in flagged]), "won": report.mean([p["won"] for p in flagged]),
            "span": span, "accuracy_all": report.mean([p["won"] for p in picks]), "accuracy_kept": report.mean([p["won"] for p in kept]),
            "short_kept": short(kept), "roi_flagged": back(flagged), "roi_kept": back(kept), "word": word}


def text(out):
    picks = joined(out)
    lines = ["# Was any warning worth having?", "", "A warning earns its place only if flagged picks fall short of their stated "
             "chance, with a range below zero, on {} flagged picks. Until then the numbers are progress, not a finding.".format(PLAN_FLAGGED), ""]
    for sport in report.PLAN:
        for forecaster in names_of(sport):
            mine = [p for p in picks if p["review"]["forecaster"] == forecaster and p["sport"] == sport]
            codes = sorted({o["code"] for p in mine for o in p["review"]["objections"]})
            body = []
            for code in codes:
                w = worth(mine, code)
                if w:
                    body.append([code, w["flagged"], report.pct(w["said"]), report.pct(w["won"]), report.span(w["span"]),
                                 "{} → {}".format(report.pct(w["accuracy_all"]), report.pct(w["accuracy_kept"])),
                                 "{} / {}".format(report.pct(w["roi_flagged"], True), report.pct(w["roi_kept"], True)), w["word"]])
            if body:
                lines += ["## {}, {}: {} picks".format(sport.upper(), forecaster, len(mine)), ""] + report.table(
                    ["Warning", "Flagged", "Said", "Won", "95% range of the gap", "Share right, all → without them",
                     "Return, flagged / rest", "So far"], body)
    if len(lines) == 4:
        lines += ["No counted, finished picks yet."]
    return "\n".join(lines).rstrip() + "\n"


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--report", action="store_true")
    args = p.parse_args(argv)
    if args.report:
        print(text(args.out))
    else:
        run(args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
