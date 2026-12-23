"""What kind of number is it? The one standard every performance figure is held to.

WHY THIS EXISTS (2026-12-22). The learning reports stopped calling anything a return
unless somebody could have had the price: 0 of 401 graded picks qualified. The site
went on printing "ROI" for the same picks, and "+36% per $1" as the headline of a
record of tickets for promos nobody was offered. One word covered a bet, a
simulation and a share of winners guessed right.

    verified      a bet this site recommended, at a price two other sources backed
                  within 15 minutes and still good when the page went up. ONLY the
                  recorded BET answers of the Picks tab qualify (decision_log.py)
    hypothetical  what flat bets would have returned at a price nobody
                  confirmed could be had: the graded picks at the last listed price,
                  boost tickets for typical promos, every replay
    forecast      how often it was right, or whether 70% happened 70% of the time.
                  Being right is not making money
    market        wins beside what the prices expected, or how prices moved
    estimate      what today's price is worth IF a chance is right. Never a result

THE RULE. A figure with no kind is hypothetical, never better. Every return the
pipeline writes carries `evidence` on itself or on a block above it (`unlabelled`
finds one that does not), and the page draws the label from web/insights/evidence.js,
whose words are these (test_evidence compares them). run.js reads every tab for a
return that is not inside a label.

Nothing here changes a stored record. The ledgers keep raw facts, and only the words
beside them changed."""

import collections

KINDS = collections.OrderedDict((
    ("verified", ("Verified", "a bet Picks recommended, at a price two other sources backed within 15 minutes and still good when the page went up. The only results that are bets.")),
    ("hypothetical", ("Hypothetical", "what one unit on each would have returned at a price nobody confirmed could be had. Nobody was told to make these bets.")),
    ("forecast", ("Forecast accuracy", "how often a forecast was right. Being right is not making money: short prices are right often and pay little.")),
    ("market", ("Against the market", "how often picks won beside what their prices needed. A pick has to win more often than its price needs before it is worth anything.")),
    ("estimate", ("Estimate", "what a price is worth if the chance beside it is right. It is worked out before the game and is not a result.")),
))
# The names a return goes by in the payloads. A new one belongs in this list.
RETURNS = {"roi", "expected_roi", "unboosted_roi", "matched_configured_roi", "matched_best_roi", "boost_lift", "units", "net",
           "drawdown", "last_quote_clv", "paired_delta_ci"}


def label(kind):
    return KINDS.get(kind, KINDS["hypothetical"])[0]


def unlabelled(payload, path="", kind=None):
    """Where a return sits with no kind on it or above it: ["reports/nba/current/roi"]."""
    if isinstance(payload, dict):
        kind = payload.get("evidence", kind)
        found = [] if kind in KINDS else ["{}/{}".format(path, k).lstrip("/") for k in payload if k in RETURNS and payload[k] is not None]
        return found + [x for k, v in payload.items() for x in unlabelled(v, "{}/{}".format(path, k), kind)]
    if isinstance(payload, list):
        return [x for i, v in enumerate(payload) for x in unlabelled(v, "{}/{}".format(path, i), kind)]
    return []


def betting_record(rows):
    """The verified record: every BET the Picks tab gave, followed to its result, and
    counted by the weekly report's own functions so the two cannot disagree. The BET
    that counts is the first page that gave it, proven up before its prices ran out."""
    import decision_log
    games = decision_log.games(rows)
    t = decision_log.tally([g["side"] for g in games if g["status"] == "BET"])
    return {"evidence": "verified", "since": min((g["slate"] for g in games), default=None), "games": len(games), "bets": t["n"],
            "won": t["won"], "lost": t["lost"], "pushed": t["push"], "given_back": t["void"], "waiting": t["waiting"],
            "units": round(t["units"], 4), "roi": None if t["roi"] is None else round(t["roi"], 4)}


def attach(picks):
    """Put the verified record on the picks block. If the log cannot be read the page
    must say so: no record and an unread one are different answers."""
    import decision_log
    try:
        picks["betting_record"] = betting_record(decision_log.load())
    except Exception as exc:  # noqa: BLE001 -- a line of text, never the cards
        picks["betting_record"] = {"evidence": "verified", "unread": "{}: {}".format(type(exc).__name__, str(exc)[:120])}
        print("::warning title=Betting record not read::{}".format(picks["betting_record"]["unread"]))
    return picks
