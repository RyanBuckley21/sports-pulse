"""The boost-ticket log: what the Bets tab would have named each morning, and
what happened to it.

    python3 boost_log.py --settle --capture     # the daily workflow, after regenerate
    python3 boost_log.py --report               # read-only

WHY THIS EXISTS (2026-11-12). The Bets tab names tickets "worth +24.6% per $1".
That figure is arithmetic on the book's prices: each leg's chance is its
two-sided price with the vig removed, and the legs are multiplied as if
independent. Neither step has ever been checked against results on tickets the
page would actually name, and CLAUDE.md has carried "predicted vs realised is
not tracked" since the tray shipped. This is the record that lets it be
checked: a ticket's stated chance against how often such tickets cash, and its
stated value against what they returned.

WHAT IS LOGGED. The reader's own promo lives in his browser and never reaches
the pipeline, so the log cannot record what he saw. It records REFERENCE
tickets instead: once a day, for each promo in REFERENCE_PROMOS, the two
tickets `parlay_boost.suggest` names from that morning's board (best value,
best Kelly growth). The promos are the owner's own description of the terms he
is offered (2026-11-10): three or more legs at +300, sometimes +400, sometimes
with a per-leg floor of -200 or -250, sometimes only +100 on two legs -- all
at a 50% boost. They are a measurement grid. They are NOT a default promo and
nothing on the page is pre-filled from them.

  * The boost size chooses which ticket is named, but the thing measured --
    did it cash as often as the market's chance said -- does not depend on it.
  * A ticket's value is reported at its own promo's boost.

THE FILE, data/boost_tickets.jsonl, is APPEND-ONLY (invariant 6):

  ticket rows  written ONCE per (slate_date, promo, kind): the first capture
               of the day wins, the repo's rule for every pre-game snapshot.
               Only legs whose start is a known instant still in the future
               can be on one, so a ticket is never logged after any of its
               games began. Since schema 2 (2026-12-06), only legs whose game
               is ON the capture's Eastern date: the Bets tab now opens on the
               day's games and builds its tickets from them, and the log
               records what the page names. Schema-1 rows (2026-11-12 to
               12-06) drew on the whole board, so one Saturday CFB leg sat on
               tickets logged all week (Louisville on 54 of 200); they stay as
               written, and the record below is built to survive that overlap.
               Since schema 3 (2026-12-07, `pool: "market"`), the legs are
               EVERY priced side of the day's games (bet_board's `legs`), not
               the model's leans: the page builds its tickets that way now
               (the evidence is in bet_board's docstring). Schemas 1 and 2
               are the lean rule. The record is kept PER RULE (`rule`): the
               page reports the rule it uses, and the lean rule's tickets,
               which cannot speak for the other, get a line of their own.
  result rows  written once per ticket, when every leg's game is decided.
               won / lost, or "reduced" when a leg was called off or tied: a
               book drops that leg and re-prices the rest, the boost may no
               longer qualify, and the stated chance was for a different
               ticket. Reduced tickets are counted and kept out of both
               comparisons.

Nothing here reaches a Signal Score, a weight or the graded ledger, and no
price reaches a model (invariant 1): it reads the display board and public
results.
"""

import argparse
import datetime
import json
import os
import random
import sys

import parlay_boost
import slate_clock

LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "boost_tickets.jsonl")
DATA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", "data.json")
SCHEMA = 3

# The measurement grid: the owner's words, 2026-11-10 ("3+ legs +300 odds
# minimum ... sometimes +400 ... minimum -200 per leg sometimes -250 ...
# sometimes minimum +100 odds total parlay"), at the 50% boost he gave as the
# example. Ids are part of the write-once key: never reuse one for new terms.
REFERENCE_PROMOS = [
    ("b50-3leg-300", {"boost_pct": 50, "min_legs": 3, "min_total_american": 300}),
    ("b50-3leg-400", {"boost_pct": 50, "min_legs": 3, "min_total_american": 400}),
    ("b50-3leg-300-floor200", {"boost_pct": 50, "min_legs": 3, "min_total_american": 300,
                               "leg_floor_american": -200}),
    ("b50-3leg-300-floor250", {"boost_pct": 50, "min_legs": 3, "min_total_american": 300,
                               "leg_floor_american": -250}),
    ("b50-2leg-100", {"boost_pct": 50, "min_legs": 2, "min_total_american": 100}),
]
KINDS = ("value", "growth")
BOOTSTRAP_ITERS = 4000
BOOTSTRAP_SEED = 17      # the repo's seed, so a re-run prints the same interval


# ------------------------------------------------------------------ the file
def load(path=LOG_PATH):
    if not os.path.exists(path):
        return []
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def append(rows, path=LOG_PATH):
    """Append rows; never rewrites what is there."""
    if not rows:
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a") as fh:
        for row in rows:
            fh.write(json.dumps(row, sort_keys=True) + "\n")


def ticket_key(row):
    return (row["slate_date"], row["promo_id"], row["kind"])


# ------------------------------------------------------------------- capture
def ticket_rule(row):
    """Which leg pool a ticket row was named from: "market" (every priced
    side, schema 3) or "lean" (the model's leans, schemas 1 and 2)."""
    return "market" if row.get("pool") == "market" else "lean"


def board_legs(board, now):
    """The board's legs as suggest() legs: priced both ways, and starting at a
    KNOWN instant still in the future. A row with no start instant is left
    out here (the page keeps it, because hiding an undated bet would blank the
    board; a log cannot, because it could not say the ticket was pre-game).
    The board's `legs` (every priced side) since 2026-12-07; a board from
    before that has only its leans."""
    legs = []
    rows = board.get("legs")
    if rows is None:
        rows = (board.get("straight") or []) + (board.get("parlay") or [])
    for row in rows:
        start = row.get("start_utc")
        if not start or row.get("fair") is None or row.get("decimal") is None:
            continue
        when = datetime.datetime.fromisoformat(start.replace("Z", "+00:00"))
        if when <= now:
            continue
        # Which side of the game the leg is on decides how it settles, so a
        # row whose side is neither of its two clubs (never observed) is left
        # out rather than settled on a guess.
        if row.get("side") not in (row.get("home"), row.get("away")) or row.get("home") == row.get("away"):
            continue
        home = row.get("home")
        legs.append({
            "game": "{}:{}".format(row.get("sport"), row.get("id")),
            "label": "{} {}".format(row.get("side"), row.get("display")),
            "decimal": row["decimal"], "fair": row["fair"],
            "sport": row.get("sport"), "id": str(row.get("id")), "side": row.get("side"),
            "side_is_home": row.get("side") == home,
            "american": row.get("american"), "start_utc": start,
            "game_date": slate_clock.eastern_date(when),
        })
    return legs


def day_legs(board, now, slate):
    """board_legs whose game is on `slate`, the capture's Eastern date: the
    legs the Bets tab builds its tickets from when it opens on today."""
    return [leg for leg in board_legs(board or {}, now) if leg["game_date"] == slate]


def capture(board, existing, now=None, slate_date=None):
    """New ticket rows for today's games: for each reference promo, the value
    and growth tickets, unless that (day, promo, kind) is already logged."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    slate = slate_date or str(slate_clock.eastern_date(now))
    have = {ticket_key(r) for r in existing if r.get("type") == "ticket"}
    legs = day_legs(board, now, slate)
    rows = []
    for promo_id, promo in REFERENCE_PROMOS:
        named = parlay_boost.suggest(legs, promo)
        for kind in KINDS:
            ticket = named.get(kind)
            # A ticket not worth its stake is not one the page recommends, so
            # it is not one whose promise needs checking.
            if not ticket or ticket["ev_boosted"] <= 0:
                continue
            if (slate, promo_id, kind) in have:
                continue
            rows.append({
                "type": "ticket", "schema": SCHEMA, "pool": "market",
                "captured_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "slate_date": slate, "promo_id": promo_id, "promo": promo, "kind": kind,
                "legs": [{k: leg[k] for k in ("sport", "id", "side", "side_is_home", "american",
                                               "decimal", "fair", "start_utc", "game_date")}
                         for leg in ticket["legs"]],
                "win_prob": ticket["win_prob"], "decimal": ticket["decimal"],
                "boosted_american": ticket["boosted_american"],
                "ev_boosted": ticket["ev_boosted"], "kelly": ticket["kelly"],
            })
    return rows


# -------------------------------------------------------------------- settle
def leg_result(leg, facts, called_off):
    """won / lost / void for one leg from its game's observed facts, or None
    while the game is undecided. A tie voids the leg (a moneyline push)."""
    if called_off:
        return "void"
    if not facts:
        return None
    result = facts.get("result")
    if result == "T":
        return "void"
    if result not in ("H", "A"):
        return None
    return "won" if (result == "H") == bool(leg["side_is_home"]) else "lost"


def adapter_resolver(session, config):
    """resolve(leg) -> won / lost / void / None, reading each (sport, Eastern
    date) slate once through the same adapters the grader uses, so a leg is
    settled by exactly the rule its sport's picks are.

    ONE SLATE THAT CANNOT BE READ LEAVES ITS OWN GAMES OPEN AND NOTHING ELSE
    (2026-12-22, invariant 5). The error used to escape, and all three callers
    (this log, line_shop, tools/paper_tracking) save only after their whole
    loop, so a college outage also threw away the NBA results already read --
    on every run for as long as it lasted. None is the answer for "not decided
    yet", so the game is asked about again next run. The failure is named once
    per slate, as an Actions warning, and the slate is not requested again."""
    import signal_report
    slates = {}

    def resolve(leg):
        adapter = signal_report.SPORT_ADAPTERS.get(leg["sport"])
        if adapter is None:
            return None
        key = (leg["sport"], leg["game_date"])
        if key not in slates:
            try:
                slates[key] = adapter["fetch_slate"](session, config, leg["game_date"])
            except Exception as exc:  # noqa: BLE001 -- see the docstring
                slates[key] = {}
                print("{}{} results for {} unreadable ({}: {}); its games stay open and are retried "
                      "next run".format("::warning title=Results not read::" if os.environ.get("GITHUB_ACTIONS")
                                        else "", leg["sport"], leg["game_date"], type(exc).__name__,
                                        " ".join(str(exc).split())[:160]))
        event = slates[key].get(str(leg["id"]))
        if event is None:
            return None
        return leg_result(leg, adapter["observed_facts"](event), adapter["is_called_off"](event))

    return resolve


def settle(rows, resolve, today=None, now=None):
    """Result rows for every logged ticket not yet settled whose legs are all
    decided. `resolve(leg)` gives won / lost / void / None.

    A ticket is looked at only once its last game's Eastern date is before
    `today`: the daily run is in the morning, and asking about tonight's games
    would be a request per sport for an answer that cannot exist yet. One
    undecided leg leaves the whole ticket for the next run -- EXCEPT that a
    lost leg settles it at once, since no later result can change a loss."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    today = today or str(slate_clock.eastern_date(now))
    done = {tuple(r["key"]) for r in rows if r.get("type") == "result"}
    out = []
    for row in rows:
        if row.get("type") != "ticket" or ticket_key(row) in done:
            continue
        if max(leg["game_date"] for leg in row["legs"]) >= today:
            continue
        results = [resolve(leg) for leg in row["legs"]]
        if "lost" in results:
            outcome = "lost"
        elif None in results:
            continue
        elif "void" in results:
            outcome = "reduced"
        else:
            outcome = "won"
        boost = float(row["promo"]["boost_pct"]) / 100.0
        out.append({
            "type": "result", "schema": SCHEMA, "key": list(ticket_key(row)),
            "settled_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "outcome": outcome,
            "legs": [{"sport": leg["sport"], "id": leg["id"], "result": res}
                     for leg, res in zip(row["legs"], results)],
            # Profit per $1 staked at this ticket's own boost; None when the
            # ticket was re-priced by a void leg and this log does not know how.
            "return_per_dollar": ((row["decimal"] - 1.0) * (1.0 + boost) if outcome == "won"
                                  else -1.0 if outcome == "lost" else None),
        })
    return out


# -------------------------------------------------------------------- report
#
# WHY THE RECORD IS BUILT THIS WAY (2026-12-06). The first version gave each
# ticket's realised-minus-stated gap a bootstrap interval, as if tickets were
# independent draws. They are not: of 95 promo-days with two tickets, 88 shared
# a leg, and schema-1 tickets reused one leg across a whole week. One lost leg
# sinks every ticket it is on, so tickets cash together or not at all, and
# an interval that resamples tickets is far too narrow. The record now asks
# the two questions it can answer honestly:
#
#   LEGS. Every distinct leg (sport, game, side) on a settled ticket, with the
#   market chance it was logged at and its result. Did they win as often as
#   their prices said? Even opposing legs share a result. The interval
#   resamples whole game days.
#
#   TICKETS, against what the prices imply. If every distinct leg won exactly
#   as often as its no-vig price said, independently, how often would THESE
#   tickets -- with their real overlap -- have cashed, and what would they have
#   returned? Simulated: each distinct game drawn once per world, every ticket
#   settled from those draws, 4,000 worlds. The realised figure is then read
#   against that range. Overlap widens the range, which is the point: on the
#   log of 2026-12-06 the range for the cash rate was several times wider than
#   the old interval claimed.
#
# A leg logged on two days (schema 1) is drawn once, at the chance of its
# first logging; its result is the same game either way.


def _interval(values, iters=BOOTSTRAP_ITERS, seed=BOOTSTRAP_SEED):
    rng = random.Random(seed)
    n = len(values)
    means = sorted(sum(values[rng.randrange(n)] for _ in range(n)) / n for _ in range(iters))
    return means[int(0.025 * iters)], means[int(0.975 * iters)]


def _leg_key(leg):
    return (leg["sport"], str(leg["id"]), leg["side"])


def _graded(rows, kind=None, rule=None):
    """(distinct tickets logged, [(ticket, result)] for every settled one,
    reduced count). THE SAME TICKET IS COUNTED ONCE: five promos and two kinds
    read one board, and the best-value ticket is usually the same three legs
    under several of them (all five on 2026-11-12), so tickets are
    de-duplicated by day and leg set; the first row logged stands for it."""
    tickets, seen = {}, set()
    for r in rows:
        if r.get("type") != "ticket" or (kind is not None and r["kind"] != kind):
            continue
        if rule is not None and ticket_rule(r) != rule:
            continue
        same = (r["slate_date"], tuple(sorted(_leg_key(l) for l in r["legs"])))
        if same in seen:
            continue
        seen.add(same)
        tickets[ticket_key(r)] = r
    results = {tuple(r["key"]): r for r in rows if r.get("type") == "result"}
    pairs = [(tickets[k], results[k]) for k in tickets if k in results]
    graded = [(t, r) for t, r in pairs if r["outcome"] in ("won", "lost")]
    reduced = sum(1 for _, r in pairs if r["outcome"] == "reduced")
    return tickets, graded, reduced


def leg_record(rows, kind=None, rule=None):
    """{leg key: {"fair", "game_date", "result"}} over every leg of every
    settled ticket. `fair` is the chance at the leg's FIRST logging; `result`
    is won / lost / void, or None where no settled ticket learned it (a ticket
    lost on another leg settles without waiting for the rest)."""
    _, graded, _ = _graded(rows, kind, rule)
    legs = {}
    for t, r in sorted(graded, key=lambda tr: tr[0]["captured_at"]):
        for leg, res in zip(t["legs"], r["legs"]):
            rec = legs.setdefault(_leg_key(leg), {"fair": leg["fair"], "game_date": leg["game_date"],
                                                   "result": None})
            if res.get("result") in ("won", "lost", "void"):
                rec["result"] = res["result"]
    return legs


def leg_summary(rows, kind=None, rule=None):
    """Distinct decided legs against their market chance: {"n", "won", "rate",
    "fair", "gap", "gap_ci", "days"}; the interval resamples game days."""
    decided = [v for v in leg_record(rows, kind, rule).values() if v["result"] in ("won", "lost")]
    out = {"n": len(decided), "won": sum(1 for v in decided if v["result"] == "won"),
           "rate": None, "fair": None, "gap": None, "gap_ci": None,
           "days": len({v["game_date"] for v in decided})}
    if not decided:
        return out
    n = len(decided)
    out["rate"] = out["won"] / n
    out["fair"] = sum(v["fair"] for v in decided) / n
    out["gap"] = out["rate"] - out["fair"]
    by_day = {}
    for v in decided:
        by_day.setdefault(v["game_date"], []).append((1.0 if v["result"] == "won" else 0.0) - v["fair"])
    days = sorted(by_day)
    if len(days) >= 2:
        rng = random.Random(BOOTSTRAP_SEED)
        gaps = []
        for _ in range(BOOTSTRAP_ITERS):
            pick = [by_day[days[rng.randrange(len(days))]] for _ in days]
            flat = [g for day in pick for g in day]
            gaps.append(sum(flat) / len(flat))
        gaps.sort()
        out["gap_ci"] = [gaps[int(0.025 * BOOTSTRAP_ITERS)], gaps[int(0.975 * BOOTSTRAP_ITERS)]]
    return out


def ticket_null(rows, kind=None, iters=BOOTSTRAP_ITERS, seed=BOOTSTRAP_SEED, _worlds=None, rule=None):
    """What the settled tickets would have done with independent games at
    their first logged probabilities, conditional on decisions: {"cash": [lo, hi],
    "roi": [lo, hi], "cash_p", "roi_p"} -- the 95% range over `iters` worlds,
    and the two-sided share of worlds at least as far out as what happened.
    None with no settled ticket."""
    _, graded, _ = _graded(rows, kind, rule)
    if not graded:
        return None
    # leg_record is in first-capture order. Anchor the two-way moneyline to
    # that side and probability, even if the other side appeared a day later
    # at a different price. A later observation cannot revise the first draw.
    first = {}
    for (sport, game, side), record in leg_record(rows, kind, rule).items():
        first.setdefault((sport, game), (side, record["fair"]))
    index = {k: i for i, k in enumerate(sorted(first))}
    probabilities = [first[key][1] for key in index]

    def draw_key(leg):
        sport, game, side = _leg_key(leg)
        key = (sport, game)
        return index[key], side == first[key][0]

    tickets = [([draw_key(l) for l in t["legs"]],
                (t["decimal"] - 1.0) * (1.0 + float(t["promo"]["boost_pct"]) / 100.0))
               for t, _ in graded]
    n = len(tickets)
    cash_obs = sum(1 for _, r in graded if r["outcome"] == "won") / n
    roi_obs = sum(r["return_per_dollar"] for _, r in graded) / n
    rng = random.Random(seed)
    cash, roi = [], []
    for _ in range(iters):
        won = [rng.random() < p for p in probabilities]
        hits = [all(won[i] == first_side for i, first_side in legs) for legs, _ in tickets]
        cash.append(sum(hits) / n)
        roi.append(sum(pay if h else -1.0 for h, (_, pay) in zip(hits, tickets)) / n)
    if _worlds is not None:          # the test reads the worlds themselves
        _worlds.extend(cash)

    def rng95(xs):
        xs = sorted(xs)
        return [xs[int(0.025 * iters)], xs[int(0.975 * iters)]]

    def two_sided(xs, obs):
        lo = sum(1 for x in xs if x <= obs + 1e-12) / iters
        hi = sum(1 for x in xs if x >= obs - 1e-12) / iters
        return min(1.0, 2 * min(lo, hi))

    return {"cash": rng95(cash), "roi": rng95(roi),
            "cash_p": two_sided(cash, cash_obs), "roi_p": two_sided(roi, roi_obs)}


def summary(rows, kind=None, rule=None):
    """Predicted against realised over settled won/lost tickets.

    {"logged", "settled", "reduced", "cashed", "cash_rate", "expected_rate",
     "roi", "expected_roi", "null", "legs"} with None for every figure there
    is no settled ticket behind. `null` is ticket_null (the range the tickets
    would land in if the prices were right, overlap included), `legs` is
    leg_summary. There is deliberately no per-ticket interval: tickets share
    legs, and one resampled as though they did not claimed a precision the
    log does not have (see the block above). `rule` keeps one leg pool's
    tickets (ticket_rule); None is every ticket."""
    tickets, graded, reduced = _graded(rows, kind, rule)
    out = {"evidence": "hypothetical", "logged": len(tickets), "settled": len(graded), "reduced": reduced,
           "cashed": sum(1 for _, r in graded if r["outcome"] == "won"),
           "cash_rate": None, "expected_rate": None, "roi": None, "expected_roi": None,
           "unboosted_roi": None, "boost_lift": None, "games": 0,
           "shared_games": 0, "opposed_games": 0, "max_tickets_per_game": 0,
           "null": None, "legs": leg_summary(rows, kind, rule)}
    if not graded:
        return out
    n = len(graded)
    usage = {}
    for ticket, _ in graded:
        for leg in ticket["legs"]:
            sport, game, side = _leg_key(leg)
            usage.setdefault((sport, game), []).append(side)
    base = sum(t["decimal"] - 1 if r["outcome"] == "won" else -1 for t, r in graded) / n
    out.update({
        "games": len(usage),
        "shared_games": sum(len(v) > 1 for v in usage.values()),
        "opposed_games": sum(len(set(v)) > 1 for v in usage.values()),
        "max_tickets_per_game": max(map(len, usage.values())),
        "unboosted_roi": base,
        "cash_rate": out["cashed"] / n,
        "expected_rate": sum(t["win_prob"] for t, _ in graded) / n,
        "roi": sum(r["return_per_dollar"] for _, r in graded) / n,
        "expected_roi": sum(t["ev_boosted"] for t, _ in graded) / n,
        "null": ticket_null(rows, kind, rule=rule),
    })
    out["boost_lift"] = out["roi"] - base
    return out


RULES = (("market", "EVERY PRICED SIDE (the page's rule since 2026-12-07)"),
         ("lean", "THE MODEL'S LEANS ONLY (the rule to 2026-12-06)"))


def report(rows):
    lines = ["HYPOTHETICAL. These are tickets for typical promos. Nobody was offered them, and nobody confirmed these prices could be had."]
    for rule, title in RULES:
        if lines:
            lines.append("")
        lines.append("Tickets from " + title + ":")
        lines.extend(_rule_lines(rows, rule))
    lines.append("")
    lines.append("Each distinct ticket is counted once. Tickets share legs, so their range is simulated "
                 "from the legs (one two-way draw per game at the first market chance). The legs' interval resamples "
                 "game days. A boosted ticket cashes rarely: the return needs hundreds of them.")
    return "\n".join(lines)


def _rule_lines(rows, rule):
    lines = []
    for label, kind in (("all tickets", None), ("best value", "value"), ("best growth", "growth")):
        s = summary(rows, kind, rule)
        if not s["settled"]:
            lines.append("{:<12} {} logged, none settled yet".format(label, s["logged"]))
            continue
        nl = s["null"]
        lines.append(
            "{:<12} {} settled of {} logged ({} reduced): cashed {:.1%} against {:.1%} stated "
            "(if the prices were right: {:.1%} to {:.1%}, p {:.2f}); would have returned {:+.1%} per $1 against "
            "{:+.1%} stated ({:+.1%} to {:+.1%}, p {:.2f})".format(
                label, s["settled"], s["logged"], s["reduced"], s["cash_rate"], s["expected_rate"],
                nl["cash"][0], nl["cash"][1], nl["cash_p"],
                s["roi"], s["expected_roi"], nl["roi"][0], nl["roi"][1], nl["roi_p"]))
        lines.append("             same tickets without boost {unboosted_roi:+.1%}, "
                     "lift {lift:+.1f} pp. {shared_games}/{games} games shared, "
                     "{opposed_games} with opposing sides, up to {max_tickets_per_game} "
                     "tickets per game.".format(lift=s["boost_lift"] * 100, **s))
    lg = leg_summary(rows, rule=rule)
    if lg["n"]:
        ci = lg["gap_ci"]
        lines.append("{:<12} {} distinct legs over {} game days won {:.1%} against {:.1%} by their prices, "
                     "{:+.1f} points{}".format(
                         "legs", lg["n"], lg["days"], lg["rate"], lg["fair"], 100 * lg["gap"],
                         " [{:+.1f}, {:+.1f}]".format(100 * ci[0], 100 * ci[1]) if ci else ""))
    return lines


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--settle", action="store_true")
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--data", default=DATA_PATH, help="the built payload (output/data.json)")
    args = parser.parse_args(argv)
    rows = load()
    if args.settle:
        import requests
        import yaml
        with open(os.path.join(os.path.dirname(LOG_PATH), "..", "config.yaml")) as fh:
            config = yaml.safe_load(fh)
        # A feed that is down must not cost today's capture: settling can wait
        # a day, the morning board cannot be captured tomorrow.
        try:
            new = settle(rows, adapter_resolver(requests.Session(), config))
        except Exception as exc:  # noqa: BLE001 -- reported, retried next run
            print("boost log: settling FAILED ({}: {}); tickets stay open and are retried "
                  "next run".format(type(exc).__name__, str(exc)[:200]))
            if os.environ.get("GITHUB_ACTIONS"):
                print("::warning title=Boost tickets not settled::{}".format(str(exc)[:200]))
        else:
            append(new)
            rows += new
            print("boost log: settled {} ticket{}".format(len(new), "" if len(new) == 1 else "s"))
    if args.capture:
        with open(args.data) as fh:
            board = ((json.load(fh).get("insights") or {}).get("bets")) or {}
        new = capture(board, rows)
        append(new)
        rows += new
        now = datetime.datetime.now(datetime.timezone.utc)
        print("boost log: captured {} ticket{} from {} priced legs on today's games ({} dated on the board)".format(
            len(new), "" if len(new) == 1 else "s",
            len(day_legs(board, now, str(slate_clock.eastern_date(now)))), len(board_legs(board, now))))
    if args.report or not (args.capture or args.settle):
        print(report(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
