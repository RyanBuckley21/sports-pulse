"""The forward test's report: what PROTOCOL.md said would be measured, and
nothing it did not.

    python3 -m experiment.report --out DIR                 # look; writes nothing
    python3 -m experiment.report --out DIR --write PAGE    # the weekly job

Every figure here is DESCRIPTIVE until a sport reaches its planned number of
games (PLAN). Reading a result early and stopping when it looks good is how a
coin gets called biased, so the report prints how far along each sport is and
gives no verdict before then.

READING IT AGAIN AFTERWARDS IS THE SAME MISTAKE. The verdict is read once, on the
first planned number of games, and written down (verdicts.py). Until 2026-12-22
it was worked out afresh every week from every game so far."""

import argparse
import math
import os
import random
import sys

import espn_odds
import parlay_boost
from collect import store
from experiment import capture, seasons, settle, verdicts

PRIMARY_SLOT = "morning"
SEED, RESAMPLES = 17, 2000
# Fixed 2026-12-22, before the first counted prediction. `games` is the number
# that gives an 80% chance of seeing the log-loss gap the back-test measured.
PLAN = {
    "nfl": {"production": "production", "challenger": "nfl_ensemble",
            "also": ["nfl_elo_qb"], "games": 1070},
    "nba": {"production": "production_score", "challenger": "nba_ensemble",
            "also": ["nba_strength_absence", "nba_elo"], "games": 1535},
    "cfb": {"production": "production_score", "challenger": "cfb_ensemble",
            "also": ["cfb_adj_points", "cfb_elo"], "games": 1090}}
CAPS = (None, -300, -150)          # shortest price a rule may take; -150 is the owner's singles line
MIN_BETS = 300                     # no word about betting value on fewer
BANDS = (.5, .6, .7, .8, .9, 1.01)
BAND_GAMES, BAND_ERRORS = 100, 2.6
MIN_COVERED = .95
LIVE = "live site"                 # what the page said, refits and all


def american(break_even):
    """The moneyline whose break-even is this chance."""
    if break_even >= .5:
        return -round(100 * break_even / (1 - break_even))
    return round(100 * (1 - break_even) / break_even)


def interval(groups, stat):
    """95% bootstrap over game days: games on one day share a slate, a set of
    prices and often an injury, so they are not independent."""
    keys = sorted(groups)
    if len(keys) < 5:
        return None
    rng, out = random.Random(SEED), []
    for _ in range(RESAMPLES):
        rows = []
        for _ in keys:
            rows += groups[keys[rng.randrange(len(keys))]]
        out.append(stat(rows))
    out.sort()
    return out[int(.025 * RESAMPLES)], out[int(.975 * RESAMPLES) - 1]


def by_day(rows, value):
    out = {}
    for r in rows:
        out.setdefault(r["slate_date"], []).append(value(r))
    return out


def mean(values):
    return sum(values) / len(values)


def log_loss(p, won):
    return -math.log(capture.clip(p if won else 1 - p))


# --------------------------------------------------------------- the record

def closing_fair(rows):
    """{sport|id: home's no-vig chance at DraftKings' closing price}."""
    out = {}
    for r in rows:
        for book in r["fact"]["books"]:
            if book.get("basis") == "close" and "draft" in book["provider"].lower():
                fair = parlay_boost.no_vig(book.get("home_close"), book.get("away_close"))
                if fair:
                    out[r["key"]] = fair[0]
    return out


def load(out, slot=PRIMARY_SLOT, pilot=False):
    """Every counted prediction of one slot, joined to its result and closing
    price. Pilot rows are never mixed in."""
    results = {r["key"]: r for r in store.read(os.path.join(out, settle.FILE))}
    closing = closing_fair(store.read(os.path.join(out, "closing.jsonl")))
    rows = []
    for r in store.read(os.path.join(out, capture.FILE)):
        if r["slot"] == slot and r["pilot"] == pilot:
            key = "{}|{}".format(r["sport"], r["id"])
            rows.append(dict(r, result=results.get(key), closing=closing.get(key)))
    return rows


def chances(row):
    """{name: P(home)} for every model and both market readings."""
    out = {k: v["prob"] for k, v in row["models"].items()}
    if row["market"]["decision"]:
        out["market now"] = row["market"]["decision"]["fair_home"]
    if row["market"]["consensus"]:
        out["market, all books"] = row["market"]["consensus"]["fair_home"]
    if row["closing"] is not None:
        out["market at close"] = row["closing"]
    if (row.get("live") or {}).get("prob") is not None:
        out[LIVE] = row["live"]["prob"]
    return out


def decided(rows):
    return [r for r in rows if r["result"] and r["result"].get("winner") in ("home", "away")]


# ------------------------------------------------------------- the accuracy

def scores(rows, name):
    """How one forecaster did on `rows`, each of which has its number."""
    p = [(chances(r)[name], r["result"]["winner"] == "home") for r in rows]
    return {"n": len(p), "accuracy": mean([(q > .5) == won for q, won in p]),
            "log_loss": mean([log_loss(q, won) for q, won in p]),
            "brier": mean([(q - won) ** 2 for q, won in p])}


def bands(rows, name):
    """Stated against won, by how sure the forecaster was of its own side."""
    out = []
    for low, high in zip(BANDS, BANDS[1:]):
        mine = []
        for r in rows:
            q, won = chances(r)[name], r["result"]["winner"] == "home"
            if low <= max(q, 1 - q) < high:
                mine.append((max(q, 1 - q), (q > .5) == won))
        if mine:
            said, won = mean([m[0] for m in mine]), mean([m[1] for m in mine])
            error = math.sqrt(sum(p * (1 - p) for p, _ in mine)) / len(mine)
            out.append((low, min(high, 1.0), len(mine), said, won, (won - said) / error))
    return out


def paired(rows, a, b):
    """a's log loss minus b's on the games both forecast; below 0 favours a."""
    both = [r for r in rows if a in chances(r) and b in chances(r)]
    if not both:
        return None

    def gap(r):
        c, won = chances(r), r["result"]["winner"] == "home"
        return log_loss(c[a], won) - log_loss(c[b], won)
    days = by_day(both, gap)
    return {"n": len(both), "gap": mean([gap(r) for r in both]), "interval": interval(days, mean),
            "accuracy": mean([(chances(r)[a] > .5) == (r["result"]["winner"] == "home") for r in both])
            - mean([(chances(r)[b] > .5) == (r["result"]["winner"] == "home") for r in both])}


# ----------------------------------------------------------- the selections

def bets(rows, rule, coverage, cap=None):
    """[bet] a rule would have placed at the price it saw, flat one unit."""
    out = []
    for r in rows:
        chosen = (r["rules"] or {}).get(rule) or {}
        price = r["market"]["decision"]
        if coverage not in chosen.get("coverages", ()) or not price:
            continue
        side, home = chosen["side"], chosen["side"] == "home"
        ml = price[side]
        if cap is not None and ml < 0 and ml < cap:
            continue
        end = r["result"]
        if end and end["status"] == "void":
            continue
        profit = won = None
        if end:
            won = None if end["winner"] == "tie" else end["winner"] == side
            profit = 0.0 if won is None else (espn_odds.american_to_decimal(ml) - 1 if won else -1.0)
        fair = price["fair_home"] if home else 1 - price["fair_home"]
        close = None if r["closing"] is None else (r["closing"] if home else 1 - r["closing"])
        out.append({"slate_date": r["slate_date"], "ml": ml, "break_even": price["break_even_" + side],
                    "fair": fair, "moved": None if close is None else close - fair, "won": won, "profit": profit})
    return out


def record(rows, rule, coverage, cap=None):
    mine = [b for b in bets(rows, rule, coverage, cap) if b["profit"] is not None]
    if not mine:
        return None
    called = [b for b in mine if b["won"] is not None]
    moved = [b for b in mine if b["moved"] is not None]
    eligible = [r for r in rows if r["eligible"] and r["result"] and r["result"]["status"] == "final"]
    return {"n": len(mine), "coverage": len(mine) / len(eligible), "days": len({b["slate_date"] for b in mine}),
            "of_days": len({r["slate_date"] for r in eligible}),
            "accuracy": mean([b["won"] for b in called]) if called else None,
            "priced_at": mean([b["fair"] for b in mine]), "price": american(mean([b["break_even"] for b in mine])),
            "roi": mean([b["profit"] for b in mine]),
            "roi_interval": interval(by_day(mine, lambda b: b["profit"]), mean),
            "moved": mean([b["moved"] for b in moved]) if moved else None,
            "moved_interval": interval(by_day(moved, lambda b: b["moved"]), mean) if moved else None}


# ----------------------------------------------------------------- the page

def pct(x, sign=False):
    return "n/a" if x is None else ("{:+.1f}%" if sign else "{:.1f}%").format(100 * x)


def span(i, fmt=lambda v: pct(v, True)):
    return "too few days" if i is None else "{} to {}".format(fmt(i[0]), fmt(i[1]))


def table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + " --- |" * len(head)] + [
        "| " + " | ".join(str(c) for c in r) + " |" for r in rows] + [""]


def conditions(rows, challenger, production):
    """PROTOCOL.md's five promotion conditions, in its order: [(what, met)]."""
    done, reg = sorted(decided(rows), key=lambda r: (r["start"], r["id"])), seasons.registry()
    both = [r for r in done if challenger in chances(r) and production in chances(r) and not seasons.set_aside(r, reg)]
    gap, half = paired(both, challenger, production), len(both) // 2
    halves = [paired(h, challenger, production)["gap"] for h in (both[:half], both[half:])]
    off = [b for b in bands(both, challenger) if b[2] >= BAND_GAMES and abs(b[5]) > BAND_ERRORS]
    return [("log loss is better, whole range", bool(gap["interval"]) and gap["interval"][1] < 0),
            ("accuracy is no more than a point worse", gap["accuracy"] >= -.01),
            ("no stated-chance band is far off", not off),
            ("better in both halves", max(halves) < 0),
            # The plan's words are "no unexplained change of version". Until
            # 2026-12-22 this asked for ONE version, so the refresh the plan
            # itself calls for between seasons would have failed every challenger.
            ("enough games covered, no unexplained change of version",
             len(both) >= MIN_COVERED * len(done) and not seasons.doubts(rows, reg))]


def judge(rows, challenger, production):
    """The answer on exactly these rows, and the figures behind it. Words, not a
    recommendation. Nothing here changes a model."""
    failed = [what for what, met in conditions(rows, challenger, production) if not met]
    gap = paired([r for r in decided(rows) if not seasons.set_aside(r)], challenger, production)
    text = "The planned sample is in and the challenger did not pass ({}). Production stays.".format("; ".join(failed)) if failed else (
        "The planned sample is in and the challenger met every condition in PROTOCOL.md. "
        "It can be proposed; only the owner can approve it.")
    return {"text": text, "failed": failed, "challenger": challenger, "production": production, "gap": round(gap["gap"], 6),
            "range": gap["interval"] and [round(v, 6) for v in gap["interval"]], "accuracy_gap": round(gap["accuracy"], 6),
            "seasons": [{k: s[k] for k in ("season", "version", "games", "gap", "accuracy_gap")} for s in by_season(rows, challenger, production)]}


def by_season(rows, challenger, production):
    """[figures], one per season: the parts of the combined result, on the same
    games. Shown beside it so one strong season cannot hide a weak one. No
    condition reads them: the plan sets its five on the whole sample."""
    groups, reg = {}, seasons.registry()
    for r in rows:
        if not seasons.set_aside(r, reg):
            groups.setdefault(seasons.season_of(r["sport"], r["slate_date"]), []).append(r)
    out = []
    for season, mine in sorted(groups.items()):
        done = [r for r in decided(mine) if challenger in chances(r) and production in chances(r)]
        g = paired(done, challenger, production)
        v = seasons.approved(mine[0]["sport"], season, reg)
        out.append({"season": season, "version": v and v["id"], "predicted": len(mine), "games": len(done),
                    "gap": g and round(g["gap"], 6), "interval": g and g["interval"], "accuracy_gap": g and round(g["accuracy"], 6)})
    return out


def question(sport, rows):
    """The sport's one verdict, for verdicts.py to read once. `used` is all the
    five conditions look at, so a change to any of it is noticed."""
    a, b = PLAN[sport]["challenger"], PLAN[sport]["production"]
    reg = seasons.registry()
    return verdicts.Question(
        sport, PLAN[sport]["games"], rows,
        lambda r: bool(decided([r])) and a in r["models"] and b in r["models"] and not seasons.set_aside(r, reg),
        lambda r: [r["id"], r["start"], r["slate_date"], [(r["models"].get(m) or {}).get("prob") for m in (a, b)],
                   (r["result"] or {}).get("winner"),
                   {k: v for k, v in r["version"].items() if k != "code"}],
        lambda some: judge(some, a, b), lambda some: seasons.doubts(some, reg))


def verdict(sport, rows, filed=(), now=None):
    """What the page says at the top of a sport."""
    s, needed = verdicts.standing(question(sport, rows), filed, now), PLAN[sport]["games"]
    if s["state"] == "counting":
        return "{} of {} planned games. No verdict before then.".format(s["n"], needed)
    if s["state"] == "suspended":
        return "**The verdict is suspended.** Something changed that nobody approved: {}. It has to be looked into before anything is read. {} of {} planned games are in, and predictions go on being written.".format(
            "; ".join(s["doubts"]), s["n"], needed)
    if s["state"] == "waiting":
        return "The planned {} games are in. {} of them may still finish or be corrected, so the verdict waits.".format(needed, s["waiting"])
    if s["state"] == "ready":
        return s["line"]["text"] + " (Not written down yet. The weekly report does that.)"
    line = s["line"]
    return "\n\n".join([line["text"], "Read once, on {}, from the first {:,} games, through {}. It is final: no later game "
                        "changes it. The tables below keep counting and are not a second reading.".format(
                            line["read_at"][:10], line["games"], line["until"][0][:10])] + [
                                "**Check this verdict.** {} It has not been changed.".format(p) for p in s["problems"]])


def live_section(plan, rows, done):
    """Both the challenger and the frozen copy against the site as it changes.
    Added 2026-12-22, before the first counted prediction, and secondary: the
    promotion conditions read the frozen copy alone, because a benchmark that
    is refitted weekly cannot hold a five-condition test still."""
    seen = [r for r in rows if (r.get("live") or {}).get("prob") is not None]
    if not seen:
        return []
    body = []
    for a, b in ((plan["challenger"], LIVE), (plan["production"], LIVE), (LIVE, "market now")):
        g = paired(done, a, b)
        if g:
            body.append(["{} against {}".format(a, b), g["n"], "{:+.4f}".format(g["gap"]),
                         span(g["interval"], lambda v: "{:+.4f}".format(v)), pct(g["accuracy"], True)])
    versions = {}
    for r in seen:
        key = r["live"].get("fitted_at") or "settings " + r["live"]["config"][:8]
        versions.setdefault(key, []).append(r)
    out = ["### Against the site as it changes", "", "Production here is the frozen copy. The live site is refitted "
           "weekly; this is what its page said when each row was written. {} of {} games were on it.".format(
               len(seen), len(rows)), ""]
    out += table(["Same games", "Games", "Log loss gap (below 0 is better)", "95% range", "Accuracy gap"], body) if body else []
    return out + table(["Live version", "Games", "Finished", "Right"], [
        [v, len(m), len(decided(m)), pct(mean([(r["live"]["prob"] > .5) == (r["result"]["winner"] == "home")
                                               for r in decided(m)]) if decided(m) else None)]
        for v, m in sorted(versions.items())])


def corrected_section(rows):
    """Results the league changed after we wrote them down (settle.correction)."""
    changed = [r for r in rows if r["result"] and r["result"].get("was")]
    if not changed:
        return []
    material = [r for r in changed if r["result"]["material"]]
    return ["### Results corrected since", "", "{} result{} changed after being recorded, and {} of those changed who won. The tables here use "
            "the latest one. A verdict already on file does not move: it is marked for a look above.".format(
                len(changed), "" if len(changed) == 1 else "s", len(material)), ""] + table(
        ["Game", "Was", "Now", "Seen", "Changes the outcome"],
        [["{} at {}, {}".format(r["away"], r["home"], r["slate_date"]) if "home" in r else r["id"], settle.ending(r["result"]["was"]),
          settle.ending(r["result"]), r["result"]["settled_at"][:10], "yes" if r["result"]["material"] else "no"] for r in changed])


def sport_section(sport, rows, filed=(), now=None):
    plan, done = PLAN[sport], decided(rows)
    out = ["## " + sport.upper(), "", verdict(sport, rows, filed, now), ""]
    out += ["{} games predicted, {} finished, {} called off or moved, {} could be selected from.".format(
        len(rows), len(done), sum(bool(r["result"]) and r["result"]["status"] == "void" for r in rows),
        sum(r["eligible"] for r in rows)), ""]
    held = {}
    for r in rows:
        for why in r["why_not"]:
            held[why] = held.get(why, 0) + 1
    if held:
        out += ["Held out of selection: " + "; ".join("{} ({})".format(k, v) for k, v in sorted(held.items())) + ".", ""]
    parts = by_season(rows, plan["challenger"], plan["production"])
    if parts:
        whole = paired([r for r in done if not seasons.set_aside(r)], plan["challenger"], plan["production"])
        four = lambda v: "{:+.4f}".format(v)                                  # noqa: E731
        out += ["### Season by season", "", "Each season runs on the version approved for it: the same models, with ratings "
                "refreshed from the season before. The conditions read the combined line.", ""]
        out += table(["Season", "Version", "Predicted", "Finished", "Log loss gap, challenger less production", "95% range", "Accuracy gap"], [
            [p["season"], p["version"] or "none approved", p["predicted"], p["games"], "n/a" if p["gap"] is None else four(p["gap"]),
             "n/a" if p["gap"] is None else span(p["interval"], four), pct(p["accuracy_gap"], True)] for p in parts] + [
            ["**Combined**", "", sum(p["predicted"] for p in parts), whole["n"] if whole else 0, four(whole["gap"]) if whole else "n/a",
             span(whole["interval"], four) if whole else "n/a", pct(whole and whole["accuracy"], True)]])
    out += corrected_section(rows)
    names = [plan["production"], plan["challenger"]] + plan["also"] + ["market now", "market, all books",
                                                                       "market at close"]
    core = [r for r in done if all(n in chances(r) for n in names[:2] + ["market now"])]
    if core:
        body = []
        for n in names:
            mine = [r for r in core if n in chances(r)]
            if mine:
                s = scores(mine, n)
                body.append([n, s["n"], pct(s["accuracy"]), "{:.4f}".format(s["log_loss"]), "{:.4f}".format(s["brier"])])
        out += ["### Picking winners", ""] + table(["Forecaster", "Games", "Right", "Log loss", "Brier"], body)
        body = []
        for a, b in [(plan["challenger"], plan["production"])] + [(x, plan["production"]) for x in plan["also"]] + [
                (plan["challenger"], "market now"), (plan["challenger"], "market at close"),
                (plan["production"], "market now")]:
            g = paired(done, a, b)
            if g:
                body.append(["{} against {}".format(a, b), g["n"], "{:+.4f}".format(g["gap"]),
                             span(g["interval"], lambda v: "{:+.4f}".format(v)), pct(g["accuracy"], True)])
        out += table(["Same games", "Games", "Log loss gap (below 0 is better)", "95% range", "Accuracy gap"], body)
        body = [[n, "{:.0%} to {:.0%}".format(lo, hi), k, pct(said), pct(won), "{:+.1f}".format(off)]
                for n in names[:2] + ["market now"] for lo, hi, k, said, won, off in bands(core, n)]
        out += ["### Did the stated chance hold?", ""] + table(
            ["Forecaster", "Sure of its side", "Games", "Said", "Won", "Standard errors off"], body)
    out += live_section(plan, rows, done)
    body = []
    for rule in capture.STRATEGIES:
        for cap in CAPS:
            for coverage in (("0.1", "0.3", "0.5") if cap is None else (capture.PRIMARY,)):
                s = record(rows, rule, coverage, cap)
                if s:
                    body.append([rule, "top {:.0%}".format(float(coverage)), "any" if cap is None else "{} or longer".format(cap),
                                 s["n"], "{} of {}".format(s["days"], s["of_days"]), "{:+d}".format(s["price"]),
                                 pct(s["priced_at"]), pct(s["accuracy"]), pct(s["roi"], True), span(s["roi_interval"]),
                                 pct(s["moved"], True)])
    if body:
        out += ["### Choosing games", "", "Flat one unit at the price seen when the prediction was made. "
                "\"Priced at\" is the market's own chance for the same picks: accuracy above it, not accuracy "
                "alone, is skill. No line here is evidence of value under {} bets.".format(MIN_BETS), ""]
        out += table(["Rule", "Coverage", "Prices", "Bets", "Days", "Average price", "Priced at", "Won",
                      "Return", "95% range", "Closing move toward pick"], body)
    return out


def report(out, now=None):
    everything = store.read(os.path.join(out, capture.FILE))
    runs = [r for r in store.read(os.path.join(out, capture.RUNS)) if not r["pilot"]]
    lines = ["# Forward test: progress", "", "Descriptive until each sport reaches its planned sample "
             "(experiment/PROTOCOL.md). No model is promoted by this report.", "",
             "{} pilot rows are on file and are not counted.".format(sum(r["pilot"] for r in everything)), ""]
    late = [i for r in runs for i in r.get("started", ())]
    failed = [r for r in runs if not r["ok"]]
    lines += ["{} capture runs, {} failed. {} games had already started when a run looked and are missing "
              "from that slot.".format(len(runs), len(failed), len(set(late))), ""]
    lines += ["## Approved versions", "", "A season is predicted only on numbers approved for it (experiment/versions.json).", ""]
    counted = [r for r in everything if not r["pilot"]]
    lines += table(["Sport", "Season", "Version", "Frozen numbers", "Rows on it"], [
        [v["sport"].upper(), v["season"], v["id"], v["files"]["frozen"]["fingerprint"],
         sum(r["sport"] == v["sport"] and r["version"].get("frozen") == v["files"]["frozen"]["fingerprint"] for r in counted)]
        for v in seasons.registry()["versions"]])
    lines += ["**Not approved:** {}.\n".format(w) for w in seasons.doubts(counted)]
    rows, filed = load(out), verdicts.load(out)
    for sport in PLAN:
        mine = [r for r in rows if r["sport"] == sport]
        if mine:
            lines += sport_section(sport, mine, filed, now)
    return "\n".join(lines).rstrip() + "\n"


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--write", help="also write the report to this file, and any verdict that is due to verdicts.jsonl")
    args = p.parse_args(argv)
    if args.write:
        verdicts.record(args.out)       # first, so the page prints what is on file
    text = report(args.out)
    print(text)
    if args.write:
        with open(args.write, "w", encoding="utf-8") as fh:
            fh.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
