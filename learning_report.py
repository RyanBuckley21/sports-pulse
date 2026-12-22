"""The weekly and monthly learning reports.

WHY (owner, 2026-12-22): learn from every pick and every pass, "distinguish
persistent patterns from random variation", and change nothing because of a
streak. The grading already exists in five places, so this reads and adds up:
  signal_report's ledger   the model's graded picks, at their prices
  decision_log             what the Picks tab said, and what it passed on
  boost_log, line_shop     reference tickets and price edges
  claude/forward-test-data the frozen challengers and the reviewer (--forward)

IT CHANGES NOTHING. No other file reads what it writes, and a test keeps it that
way. It can say a pattern is worth testing. It can never say a weight, a price
limit or a rule should move in production: that needs a forward test and the
owner's approval, recorded in learning/register.json.

HOW A PATTERN IS JUDGED. Each group of picks is compared with the market's own
no-vig chance on the same picks, because a hit rate alone only says how short the
prices were (0.98 correlation, 2026-12-22). Ranges treat a day's games as one
draw. Looking at many groups turns something up by luck, so the bar rises with
the number looked at (Bonferroni), and the pattern has to point the same way in
both halves of its history. Below MIN_N picks or MIN_DAYS days nothing is judged:
at 100 picks a win rate is still only known to about ten points.

  python3 learning_report.py                          this week, to the screen
  python3 learning_report.py --monthly --write DIR    a file, for the scheduled job
"""

import argparse
import collections
import datetime
import json
import math
import os
import sys

import boost_log
import decision_log
import line_shop
import roi_lab
import signal_report
import slate_clock

ROOT = os.path.dirname(os.path.abspath(__file__))
REGISTER = os.path.join(ROOT, "learning", "register.json")
STATES = ("Insufficient evidence", "Continue monitoring", "Worth testing", "Forward test in progress",
          "Validated improvement", "Rejected hypothesis", "Recommended for production")
MIN_N, MIN_DAYS = 100, 20
NAMES = {"nfl": "NFL", "nba": "NBA", "cfb": "College"}
RULES = {
    "price_too_short": "The price needs more than the market's chance",
    "inside_allowance": "Worth less than the 2-point error in the chance",
    "outside_range": "Outside −250 to +100",
    "no_second_book": "No second book to check the price against",
    "pinnacle_disagrees": "Pinnacle does not agree",
    "price_not_confirmed": "Price not confirmed in the last 15 minutes",
    "expired_before_published": "Price ran out before the page went up",
    "unverified_starter": "Starting quarterback unverified",
    "missing_statistics": "Team statistics missing",
    "line_off": "The book took the line down",
    "no_price": "No two-sided price",
}


# ------------------------------------------------------------------ arithmetic

def spread(items, value):
    """(mean, low, high, p) with a day's picks moving together: the cluster-robust
    error of a mean. None with fewer than two days."""
    days = collections.defaultdict(list)
    for item in items:
        days[item["day"]].append(value(item))
    n = sum(map(len, days.values()))
    if len(days) < 2:
        return None
    mean = sum(map(sum, days.values())) / n
    square = sum(sum(v - mean for v in vals) ** 2 for vals in days.values()) * len(days) / (len(days) - 1)
    error = math.sqrt(square) / n
    if error == 0:
        return mean, mean, mean, 1.0
    return mean, mean - 1.96 * error, mean + 1.96 * error, math.erfc(abs(mean / error) / math.sqrt(2))


def gap(item):
    return item["won"] - item["fair"]


def back(item):
    return item["decimal"] - 1 if item["won"] else -1.0


def judge(items, looked):
    """The state of one pattern. `looked` is how many were examined with it."""
    days = sorted({i["day"] for i in items})
    if len(items) < MIN_N or len(days) < MIN_DAYS:
        return STATES[0]
    whole = spread(items, gap)
    if whole[3] * looked >= .05:
        return STATES[1]
    half = days[len(days) // 2]
    parts = [[gap(i) for i in items if (i["day"] < half) is first] for first in (True, False)]
    same = all(p and (sum(p) > 0) == (whole[0] > 0) for p in parts)
    return STATES[2] if same else STATES[1]


# ----------------------------------------------------------------- the records

def ledger_picks(rows):
    """The model's graded picks with a two-sided price, one a game. A push has
    neither won nor lost and is left out of both."""
    out = []
    for r in roi_lab.ledger(rows):
        if r["won"] is None:
            continue
        home = r["matchup"].split(" @ ")[1]
        out.append({"day": r["date"], "sport": r["sport"], "won": r["won"], "fair": r["fair"], "decimal": r["decimal"], "price": r["price"],
                    "tags": {"score": _score(r["score"]), "season": r["phase"], "side": "home" if r["side"] == home else "away",
                             "quarterback": "one is out" if r["flags"] else None}})
    return out


def page_picks(table, view):
    """The Picks tab's own picks in one view, from the primary decision."""
    out = []
    for g in table:
        p = g[view]
        if not p or p["outcome"] not in ("won", "lost") or p["market"] is None or not p["decimal"]:
            continue
        row, side = g["primary"], g["primary"]["sides"][p["key"]]
        read = decision_log.instant((row["price"] or {}).get("seen_at"))
        rest = (row["inputs"] or {}).get("rest")
        out.append({"day": g["slate"], "sport": g["sport"], "won": int(p["outcome"] == "won"), "fair": p["market"], "decimal": p["decimal"],
                    "price": p["american"], "tags": {
                        "score": _score(p["score"]) if p["score"] is not None else None, "season": row["phase"], "side": p["key"],
                        "quarterback": "unverified" if row["unverified"] else "listed" if row["warnings"] else "nothing listed" if g["sport"] == "nfl" else None,
                        "model against market": None if side["model"] is None else _band(100 * (side["model"] - side["market"]), (-5, 0, 5), " points"),
                        "stated value": None if p["value"] is None else _band(100 * p["value"], (-5, -2, 0, 3), "%"),
                        "hours to the start": _band(row["minutes_to_start"] / 60, (4, 8, 12), "h"),
                        "price age": None if not read else _band((decision_log.instant(row["seen_at"]) - read).total_seconds() / 3600, (1, 6), "h"),
                        "rest": None if rest is None else "more" if (rest > 0) == (p["key"] == "home") and rest else "less" if rest else "even",
                        "rule": p["code"], "win model fit": row["versions"]["win_model"] if g["sport"] == "nfl" else None}})
    return out


def _band(x, cuts, unit):
    if x < cuts[0]:
        return "under {}{}".format(cuts[0], unit)
    for low, high in zip(cuts, cuts[1:]):
        if x < high:
            return "{} to {}{}".format(low, high, unit)
    return "{}{} or more".format(cuts[-1], unit)


def _score(s):
    return "90–100" if s >= 90 else "{}–{}".format(int(s) // 10 * 10, int(s) // 10 * 10 + 9)


def groups(items):
    """Every group looked at: {(league, what): items}. Within each league, since a
    college score of 60 and an NBA one are different numbers. A group holding
    nearly the whole league repeats its line, so it is not a second look."""
    out = collections.OrderedDict()
    for i in items:
        league = NAMES[i["sport"]]
        cuts = dict(i["tags"], price=_band(i["price"], (-400, -200, -110, 100), ""), market="favorite" if i["fair"] > .5 else "underdog")
        out.setdefault((league, "all"), []).append(i)
        for what, which in cuts.items():
            if which is not None:
                out.setdefault((league, "{}: {}".format(what, which)), []).append(i)
    return {k: v for k, v in out.items() if k[1] == "all" or len(v) <= .95 * len(out[k[0], "all"])}


# --------------------------------------------------------------------- writing

def pct(x, sign=False):
    return "—" if x is None else "{:{}.1f}%".format(100 * x, "+" if sign else "").replace("-", "−")


def span(got):
    return "—" if not got else "{} to {}".format(pct(got[1], True), pct(got[2], True))


def table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + " --- |" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows] + [""]


def record(name, items):
    """name, picks, won, the market's expectation, units, return and its range."""
    if not items:
        return [name, 0, "—", "—", "—", "—", "—"]
    n = len(items)
    units = sum(map(back, items))
    return [name, n, pct(sum(i["won"] for i in items) / n), pct(sum(i["fair"] for i in items) / n),
            "{:+.1f}".format(units).replace("-", "−"), pct(units / n, True), span(spread(items, back))]


RECORD = ["", "Picks", "Won", "Market expected", "Units", "Return", "95% range"]


def closing(rows, since=None):
    """The move toward our picks from our first sighting to the last pre-game
    price, by league. The one baseline this repository trusts (odds_first_seen)."""
    out = []
    graded = [r for g in signal_report.latest_run_rows(rows).values() for r in g
              if r.get("clv_first_delta") is not None and r.get("sport") in NAMES and (not since or r["date"] >= since)]
    for sport in NAMES:
        got = [{"day": r["date"], "x": r["clv_first_delta"]} for r in graded if r["sport"] == sport]
        if got:
            s = spread(got, lambda i: i["x"])
            out.append([NAMES[sport], len(got), "{:+.2f} points".format(100 * sum(i["x"] for i in got) / len(got)).replace("-", "−"), span(s)])
    return out


def passes(tab):
    """How each reason for passing has done, on the side the page would have
    named. HYPOTHETICAL: nobody was told to bet these."""
    by = collections.defaultdict(list)
    for g in tab:
        side = g["side"]
        if g["status"] == "NO BET" and side["outcome"] in ("won", "lost"):
            by[side["code"]].append({"day": g["slate"], "won": int(side["outcome"] == "won"), "fair": side["market"], "decimal": side["decimal"]})
    out = []
    for code, items in sorted(by.items(), key=lambda kv: -len(kv[1])):
        got, days = spread(items, back), len({i["day"] for i in items})
        word = (STATES[0] if len(items) < MIN_N or days < MIN_DAYS else "Prevents losses" if got[2] < 0
                else "Shuts out winners: worth testing a looser rule" if got[1] > 0 else "No measurable effect yet")
        out.append([RULES.get(code, code), len(items), pct(sum(i["won"] for i in items) / len(items)),
                    pct(sum(map(back, items)) / len(items), True), span(got), word])
    return out


def calibration(items):
    out = []
    for low in (50, 60, 70, 80, 90):
        got = [i for i in items if low <= 100 * max(i["fair"], 1 - i["fair"]) < low + 10 + (low == 90)]
        got = [dict(i, fair=max(i["fair"], 1 - i["fair"]), won=i["won"] if i["fair"] >= .5 else 1 - i["won"]) for i in got]
        if got:
            out.append(["{}–{}%".format(low, low + 10), len(got), pct(sum(i["fair"] for i in got) / len(got)),
                        pct(sum(i["won"] for i in got) / len(got)), span(spread(got, gap))])
    return out


def forward(folder, plan):
    """(rows, reviewer rows) from the forward test's own record, or None."""
    def read(name):
        path = os.path.join(folder, "live", name)
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8") as fh:
            return [json.loads(line) for line in fh if line.strip()]
    if not folder or not os.path.isdir(os.path.join(folder, "live")):
        return None
    ends = {r["key"]: r["winner"] for r in read("results.jsonl") if r.get("winner") in ("home", "away")}
    counted = {r["key"]: r for r in read("predictions.jsonl") if not r["pilot"] and r["eligible"] and r["slot"] == "morning"}
    rows = [[NAMES[s], sum(r["sport"] == s for r in counted.values()),
             sum(r["sport"] == s and "{}|{}".format(s, r["id"]) in ends for r in counted.values()), "{:,}".format(plan[s])] for s in plan]
    warned, said = [], [r for r in read("reviews.jsonl") if not r["pilot"] and r["prediction"] in counted]
    for word, test in (("Serious objection", True), ("None", False)):
        got = [(int(ends[k] == r["side"]), r["chance"]) for r in said for k in ["|".join(r["prediction"].split("|")[:2])]
               if k in ends and any(o["material"] for o in r["objections"]) is test]
        warned.append([word, len(got), pct(sum(w for w, _ in got) / len(got)) if got else "—", pct(sum(c for _, c in got) / len(got)) if got else "—"])
    return rows, warned


def load_register(path=REGISTER):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def build(ledger, decisions, tickets, prices, register, config, now, monthly=False, folder=None):
    today = str(slate_clock.eastern_date(now))
    end = datetime.date.fromisoformat(today)
    if monthly:
        last = end.replace(day=1) - datetime.timedelta(days=1)
        since, until, name = str(last.replace(day=1)), str(last), last.strftime("%B %Y")
    else:
        since, until = str(end - datetime.timedelta(days=7)), str(end - datetime.timedelta(days=1))
        name = "{} to {}".format(since, until)

    def within(items):
        return [i for i in items if since <= i["day"] <= until]
    picks, tab = ledger_picks(ledger), decision_log.games(decisions)
    seen = {v: page_picks(tab, v) for v in ("likely", "model")}
    bets = [{"day": g["slate"], "sport": g["sport"], "won": int(g["side"]["outcome"] == "won"), "fair": g["side"]["market"], "decimal": g["side"]["decimal"]}
            for g in tab if g["status"] == "BET" and g["side"]["outcome"] in ("won", "lost")]
    problems = decision_log.audit(decisions, ledger, now)
    out = ["# {} learning report: {}".format("Monthly" if monthly else "Weekly", name), "",
           "Written {} by learning_report.py. One unit a pick, at the price recorded before the game. Nothing here changes "
           "a model, a weight or a rule.".format(now.strftime("%Y-%m-%d %H:%M UTC")), ""]

    out += ["## The model's published picks", ""]
    for title, items in ((name, within(picks)), ("All graded with a price", picks)):
        out += ["**{}**".format(title), ""] + table(RECORD, [record(NAMES[s], [i for i in items if i["sport"] == s]) for s in NAMES] + [record("All", items)])
    moved = closing(ledger)
    if moved:
        out += ["**Did prices move toward our picks after we first saw them?** (all graded)", ""] + table(["", "Picks", "Move", "95% range"], moved)

    out += ["## The Picks tab", ""]
    if not decisions:
        out += ["Nothing recorded yet: the tab is not live.", ""]
    else:
        status = collections.Counter(g["status"] for g in tab)
        out += ["{} games recorded: BET {}, NO BET {}, UNAVAILABLE {}.".format(len(tab), status["BET"], status["NO BET"], status["UNAVAILABLE"]), ""]
        out += table(RECORD, [record("Likely winners", seen["likely"]), record("Our model's picks", seen["model"]), record("Recommended bets", bets)])
        out += ["**What we passed on, by reason.** Hypothetical: nobody was told to bet these.", ""]
        rows = passes(tab)
        out += table(["Reason", "Passes", "Won", "Would have returned", "95% range", "So far"], rows) if rows else ["None settled.", ""]
        why = collections.Counter(g["side"]["code"] for g in tab if g["status"] == "UNAVAILABLE")
        out += ["**Could not answer:** " + (", ".join("{} {}".format(RULES.get(c, c).lower(), n) for c, n in why.most_common()) or "never") + ".", ""]
        done = [t for t in decision_log.tickets(decisions) if t["outcome"] in ("won", "lost")]
        if done:
            out += ["**Boost tickets on reference promos:** {} settled, {} cashed, {:+.1f} units.".format(
                len(done), sum(t["outcome"] == "won" for t in done), sum(t["profit"] for t in done)).replace("-", "−"), ""]

    out += ["## Tickets and price edges", "", "```", boost_log.report(tickets), "", line_shop.report(prices, config), "```", ""]

    bins = calibration(picks)
    out += ["## Is the market's number right on our picks?", "", "By how strong a favorite the game had.", ""] + (
        table(["Market said", "Games", "Average said", "Won", "95% range of the gap"], bins) if bins else ["None yet.", ""])

    tests = forward(folder, register["plan"])
    out += ["## Forward test", ""]
    if tests is None:
        out += ["Its record was not read in this run.", ""]
    else:
        out += table(["", "Counted predictions", "Finished", "Needed for a verdict"], tests[0])
        out += ["**The reviewer.** Did picks with a serious objection do worse than they said?", ""] + table(
            ["Reviewer said", "Finished", "Won", "Said"], tests[1])

    found = []
    sources = (("graded picks", picks), ("likely winners", seen["likely"]), ("our model's picks", seen["model"]))
    every = [(where, key, items) for where, base in sources for key, items in groups(base).items()]
    for where, key, items in every:
        found.append((where, key, items, judge(items, len(every)), spread(items, gap)))
    judged = [f for f in found if f[3] != STATES[0]]
    judged.sort(key=lambda f: f[4][3])
    out += ["## Patterns", "", "{} groups looked at, {} with enough picks to judge ({} picks over {} days). At that many, about {:.1f} would pass "
            "the usual 95% test by luck, so the bar is raised to match.".format(len(every), len(judged), MIN_N, MIN_DAYS, .05 * len(judged)), ""]
    rows = [["{} · {}".format(*key), where, len(items), pct(got[0], True), span(got), pct(sum(map(back, items)) / len(items), True), state]
            for where, key, items, state, got in (judged if monthly else judged[:6])]
    out += table(["Group", "From", "Picks", "Won against the market's number", "95% range", "Return", "State"], rows) if rows else ["Nothing to judge yet.", ""]

    if monthly:
        by = collections.OrderedDict()
        for i in sorted(picks, key=lambda i: i["day"]):
            by.setdefault((i["day"][:7], i["sport"]), []).append(i)
        out += ["## Month by month", ""] + table(RECORD, [record("{} {}".format(m, NAMES[s]), items) for (m, s), items in by.items()])

    out += ["## Changes in use", "", "Each one is dated, so it can be measured and undone.", ""]
    rows = []
    for c in register["changes"]:
        mine = [i for i in picks if i["sport"] == c["sport"]]
        old, new = [i for i in mine if i["day"] < c["adopted"]], [i for i in mine if i["day"] >= c["adopted"]]
        rows.append([c["title"], c["adopted"]] + ["{} on {}".format(pct(sum(map(gap, x)) / len(x), True), len(x)) if x else "none yet" for x in (old, new)] + [c["undo"]])
    out += table(["Change", "Since", "Against the market before", "After", "To undo"], rows)

    out += ["## Ideas on file", ""] + table(["Idea", "State", "What is known", "Next"], [
        [h["title"], h["state"], h["evidence"], h["next"]] for h in sorted(register["hypotheses"], key=lambda h: -STATES.index(h["state"]))])

    out += ["## Record problems", ""] + (["- {}".format(text) for _, text in problems[:40]] or ["None found."]) + [""]
    if len(problems) > 40:
        out += ["…and {} more.".format(len(problems) - 40), ""]
    return "\n".join(out).rstrip() + "\n", ("monthly-" + until[:7] if monthly else "weekly-" + today)


def main(argv=None):
    import yaml
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--monthly", action="store_true")
    parser.add_argument("--forward", help="a checkout of claude/forward-test-data")
    parser.add_argument("--write", metavar="DIR", help="write DIR/<name>.md and print the name")
    args = parser.parse_args(argv)
    with open(os.path.join(ROOT, "config.yaml"), encoding="utf-8") as fh:
        config = yaml.safe_load(fh)
    text, name = build(signal_report.load_ledger(), decision_log.load(), boost_log.load(), line_shop.load(), load_register(),
                       config, datetime.datetime.now(datetime.timezone.utc), args.monthly, args.forward)
    if not args.write:
        print(text)
        return 0
    os.makedirs(args.write, exist_ok=True)
    path = os.path.join(args.write, name + ".md")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("learning report: wrote " + path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
