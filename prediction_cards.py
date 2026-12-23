"""The Picks tab: one card per game, saying who should win, how sure anyone can
honestly be, and -- separately -- whether the price is worth paying.

WHY IT EXISTS (owner, 2026-12-22). The Games card leads with a Signal Score,
which reads like a chance and is not one, and the Bets tab lists prices. Neither
says "this side probably wins and is still not a bet". A card here always does.

WHOSE NUMBER IS IT. Every chance is labelled with its owner:
  model   Sports Pulse's own, price-blind. NFL only (nfl_winprob).
  market  the betting prices with the bookmakers' margin removed. For the NBA
          and college there is no validated chance of our own, so the market's
          is shown AS the market's.
The Signal Score is printed as a strength rating, never as a percentage.

THREE VIEWS (web/insights/picks.js). Most likely winners rank on the market's
chance, because on every season tested it was the most accurate forecast there
is: NFL 66.4% against the win model's 63.2%, and more so in the NBA and college.
Independent picks rank on the model. Best value lists only what clears the rule
below, and is empty most days.

WHAT EARNS "BET". A model disagreeing with the market is never a reason: where
the NFL model stood five or more points above it, it said 63.6% and won 48.2%
(930 games). A boost is never assumed. A single has to pass all of these:
  1. a two-sided DraftKings price, confirmed in the last 15 minutes
     (line_shop's own test, `shop`), on a game that has not started;
  2. a side priced -250 to +100, the range the allowance was measured on;
  3. positive value against BOTH Pinnacle and the average of the other books,
     after ALLOWANCE is taken off each one's chance;
  4. no starter nobody can vouch for.

WHAT THE THREE WORDS MEAN (owner, 2026-12-22). One definition, for singles,
boosts, the page, the record and the reports:
  BET          everything the rule needs is verified, and it is all satisfied
  NO BET       everything the rule needs is verified, and it was not enough
  UNAVAILABLE  something it needs is missing, expired, contradictory or unverified
"Verified" is the 15 minutes above, for the passes too. Until that day a pass
needed no current price: all 76 sides recorded first were NO BET, and not one had
been checked. 44 stood on other books' prices three hours old, and for 32
DraftKings had moved since those were read. The day's one paid price check is
about 5 AM Eastern, so a verified answer lasts about ten minutes and the card then
says when it was last checked and what the answer was.

DISPLAY ONLY. It reads finished scores and prices. Nothing here reaches a score,
the ledger or grading, and no AI is called."""

import datetime
import hashlib
import json
import zoneinfo

import bet_board
import espn_odds
import line_shop
import nfl_winprob
import parlay_boost

# Every number in this block is printed by experiment/research/card_history.py.
# THE ALLOWANCE, measured 2026-12-22: how far the no-vig chance may overstate a
# side priced -250..+100. Won less stated, 95% interval over slates:
#   NFL 2010-26      2,937 sides  -0.3 pts [-1.9, +1.3]
#   NBA 2013-27      9,457 sides  -0.5 pts [-1.4, +0.4]
#   college 2013-26  4,027 sides  -0.7 pts [-2.0, +0.6]
# The worst lower end, rounded to a tenth. Re-measure before changing it.
ALLOWANCE = 0.02

# HOW OFTEN FAVORITES AT EACH MARKET CHANCE WON: (floor, games, stated, won).
# The same three histories, every game with a two-sided price.
MARKET_HISTORY = {
    "nfl": ("2010", ((.5, 1350, .555, .557), (.6, 1471, .647, .637), (.7, 1097, .747, .762),
                     (.8, 404, .842, .854), (.9, 34, .915, .971))),
    "nba": ("2013", ((.5, 4258, .554, .550), (.6, 4451, .648, .643), (.7, 3512, .747, .749),
                     (.8, 2467, .846, .834), (.9, 510, .922, .949))),
    "cfb": ("2013", ((.5, 1791, .556, .528), (.6, 1961, .649, .651), (.7, 2193, .749, .742),
                     (.8, 1969, .847, .878), (.9, 1273, .941, .955))),
}
# The NFL win model on games it had not seen, 2015 to week 15 of 2026.
MODEL_HISTORY = {
    "nfl": ("2015", ((.5, 1374, .549, .554), (.6, 1034, .647, .653), (.7, 593, .745, .715), (.8, 238, .842, .803))),
}
# When that model stood nfl_winprob.DISAGREE_MIN or more above the market.
ABOVE_MARKET = {"nfl": (.636, .482, 930)}
# When it picked the side the market made the underdog: how often it was right.
OTHER_SIDE = {"nfl": (.412, 531)}

# THE RULES ABOVE, BY DATE. Written on every logged decision, so a record made
# under one rule is never read as the record of another. Change it with ANY
# change to what earns a BET, or to ALLOWANCE.
RULE = "2026-12-22"
# HOW EVERYTHING ELSE IS NAMED. 1 is the first day's rows, which carry no number:
# NO BET there needed no current price. 2 is the definitions at the top. Apart
# from RULE because not one BET differs between them (test_prediction_cards runs
# both on every kind of card), so a rule on trial keeps its count.
LABELS = 2

CONSENSUS_MAX_AGE = datetime.timedelta(hours=30)
MINUTES = int(line_shop.QUOTE_TTL.total_seconds() // 60)
EASTERN = zoneinfo.ZoneInfo("America/New_York")
UTC = datetime.timezone.utc
SPORT_WORDS = {"nfl": "NFL", "nba": "NBA", "cfb": "college"}


# ------------------------------------------------------------------- factors

def _signed(v, digits):
    return "{:+.{}f}".format(v, digits).replace("-", "−")


# The input's name in build_inputs, what the better club has, decimals, whether
# more is better, and the unit.
_MARGIN = ("has the better points margin", 1, 1, "a game")
_LAST = ("had the better points margin last season", 1, 1, "a game")
_OFFENSE = ("has the better offense", 2, 1, "expected points a play")
_DEFENSE = ("has the better defense", 2, -1, "expected points allowed a play")
_TURNOVERS = ("has the better turnover margin", 1, 1, "a game")
WORDS = {
    "nfl": {"margin": ("scoring_margin",) + _MARGIN, "off": ("off_epa",) + _OFFENSE, "deff": ("def_epa_allowed",) + _DEFENSE,
            "to": ("turnover_diff",) + _TURNOVERS, "prior": ("prior_margin",) + _LAST},
    "nba": {"season_margin": ("season_margin",) + _MARGIN, "prior_margin": ("prior_margin",) + _LAST},
    "cfb": {"off_ppa": ("off_ppa",) + _OFFENSE, "def_ppa_allowed": ("def_ppa_allowed",) + _DEFENSE,
            "turnover_diff": ("turnover_diff",) + _TURNOVERS, "season_margin": ("season_margin",) + _MARGIN,
            "prior_margin": ("prior_margin",) + _LAST}}
LEAST_POINTS = .01      # an NFL input worth under a point of chance is not a reason


def factors(ent, config):
    """[{text, favors, size}], biggest first: what moves this game's own model
    or score, and toward whom. `size` orders them and is never printed.
      NFL              the change in the win model's chance with that input level
      NBA and college  the input's gap over its scale, times its weight

    A FACTOR HAS TO READ THE WAY IT POINTS. In a fitted model a weight can take
    the opposite sign to its input's plain meaning (today's NFL fit gives the
    defense a small positive one). A line saying a worse defense favors its own
    club would be true of the arithmetic and false to any reader, so it is left
    out rather than explained."""
    inp, sport = ent.get("inputs") or {}, ent.get("sport")
    home, away = inp.get("home_abbr"), inp.get("away_abbr")
    if not home or not away or sport not in WORDS:
        return []
    neutral, out = bool(inp.get("neutral_site")), []

    def add(text, toward_home, least=0.0):
        if abs(toward_home) > least:
            out.append({"text": text, "favors": "home" if toward_home > 0 else "away", "size": round(abs(toward_home), 4)})

    def compare(name, toward_home, least=0.0):
        key, has, digits, good, unit = WORDS[sport][name]
        h, a = inp.get("home_" + key), inp.get("away_" + key)
        if h is None or a is None or toward_home * (h - a) * good <= 0:
            return
        better, worse = (h, a) if toward_home > 0 else (a, h)
        if _signed(better, digits) != _signed(worse, digits):   # "+0.16 to +0.16" is no reason
            add("{} {}: {} to {} {}".format(home if toward_home > 0 else away, has, _signed(better, digits),
                                            _signed(worse, digits), unit), toward_home, least)

    if sport == "nfl":
        feats, model = (ent.get("win_prob") or {}).get("features") or {}, nfl_winprob.current_model()
        base = nfl_winprob.predict(model, feats) if model and feats else None
        if base is None:
            return []

        def without(**level):
            return base - nfl_winprob.predict(model, dict(feats, **level))
        for name in WORDS["nfl"]:
            if feats.get(name) is not None:
                compare(name, without(**{name: 0.0}), LEAST_POINTS)
        if feats.get("rest"):
            n = abs(int(feats["rest"]))
            if without(rest=0.0) * feats["rest"] > 0:
                add("{} has {} more day{} of rest".format(home if feats["rest"] > 0 else away, n, "" if n == 1 else "s"),
                    without(rest=0.0), LEAST_POINTS)
        # NOT ON A GAME WHOSE STARTER IS UNVERIFIED. The model scored him as out;
        # that is one of two readings, and printing it as a reason states it as
        # a fact on the card that says nobody knows (JAX at DAL, 2026-12-22).
        if feats.get("qb") and (ent.get("reliability") or {}).get("level") != "reduced":
            # NOR IS LAST WEEK'S WORD THIS WEEK'S. Until a status is published the
            # model carries the old one forward (fetchers.nfl marks the note), and
            # the first cut printed that as "is out" too (NE at NYJ, 2026-12-22).
            club_out = away if feats["qb"] > 0 else home
            carried = any(n.startswith(club_out + " QB ") and "carried forward" in n for n in ent.get("caution_notes") or [])
            add("{}’s starting quarterback {}".format(club_out, "was out last time, with no official status yet" if carried else "is out"),
                without(qb=0), LEAST_POINTS)
        if not neutral:
            add("{} is at home".format(home), without(neutral=True), LEAST_POINTS)
    else:
        cfg = (config.get("betting_signals") or {}).get(sport) or {}
        shift, weights = cfg.get("home_field") or {}, (cfg.get("bet_types") or {}).get("moneyline") or {}
        if sport == "nba":
            import nba_signals as module
            used = module.active_tier(module.base_signals(inp, cfg["scales"], shift))
        else:
            import cfb_signals as module
            tiered = module._apply_fallback_tiers(module._base_signals(inp, cfg["scales"], shift), weights)
            used = [k for k in weights if tiered.get(k) is not None]
        for name in used:
            spec = module.SIGNAL_SPECS[name]
            size = weights.get(name, 0) / cfg["scales"][spec["scale_key"]]
            h, a = inp.get(spec["home_key"]), inp.get(spec["away_key"])
            if h is None or a is None:
                continue
            compare(name, (h - a) * size * (1 if spec["favors"] == "higher" else -1))
            # Home advantage is added to the margin before it is scored. Told
            # apart here, so "at home" never hides inside "better margin".
            if shift.get(name) and not neutral:
                add("{} is at home".format(home), shift[name] * size)
    return sorted(out, key=lambda f: (-f["size"], f["text"]))


def club(sport, team):
    """The name a headline uses. "NO to win" is New Orleans and reads as a
    refusal, so a pro club goes by its nickname and a college by its school."""
    full = (line_shop.FULL_NAMES.get(sport) or {}).get(team.get("abbr"))
    if not full:
        return team.get("name") or team.get("abbr")
    words = full.split()
    return " ".join(words[-2:]) if words[-2:] == ["Trail", "Blazers"] else words[-1]


# --------------------------------------------------------------------- chances

def _recent(snapshot, now):
    seen = line_shop._instant((snapshot or {}).get("captured_at"))
    return bool(seen and datetime.timedelta(0) <= now - seen <= CONSENSUS_MAX_AGE)


def gap(snapshot, odds, now):
    """Why there is no average to compare with, as a code. The three have
    different cures: a check, a new check, and another book."""
    if not _recent(snapshot, now):
        return "no_comparison"
    dk = (snapshot.get("prices") or {}).get("draftkings") or {}
    return "prices_disagree" if (dk.get("home"), dk.get("away")) != (odds.get("home_ml"), odds.get("away_ml")) else "one_other_book"


def missing(snapshot, odds, now):
    """`gap`, with a price that was never there told apart from one that has moved since.
    Out here because `gap` is part of the dated betting rule, and this changes no rule."""
    why, dk = gap(snapshot, odds, now), ((snapshot or {}).get("prices") or {}).get("draftkings") or {}
    return "no_draftkings" if why == "prices_disagree" and None in (dk.get("home"), dk.get("away")) else why


def consensus(snapshot, odds, now):
    """The average no-vig chance over the books in the day's paid snapshot, or
    None (`gap` says why). ONLY WHILE DRAFTKINGS' OWN PRICE HAS NOT MOVED SINCE: a chance from
    before a quarterback was ruled out, set against the price from after it,
    would print a large value that is not there."""
    if not snapshot or not odds:
        return None
    prices = snapshot.get("prices") or {}
    dk = prices.get("draftkings") or {}
    if not _recent(snapshot, now):
        return None
    if (dk.get("home"), dk.get("away")) != (odds.get("home_ml"), odds.get("away_ml")):
        return None
    fair = [f[0] for f in (parlay_boost.no_vig(p.get("home"), p.get("away"))
                           for book, p in prices.items() if book != "draftkings") if f]
    if len(fair) < 2:
        return None
    pinnacle = prices.get("pinnacle") or {}
    return {"home": sum(fair) / len(fair), "books": len(fair), "seen_at": snapshot["captured_at"],
            "pinnacle": (parlay_boost.no_vig(pinnacle.get("home"), pinnacle.get("away")) or (None,))[0]}


def stands(snapshot, many, now):
    """Whether the comparison could still be acted on: Pinnacle is in it, and its oldest
    price is under 15 minutes old. That is line_shop's own test of the bought prices, so
    a side it still did not vouch for is one whose DraftKings price the page could not
    confirm, and `bet` says so.

    IT USED TO BE THE HOUR OF PURCHASE ALONE, and `bet` said the same of any reason at
    all. On 2026-12-23 Pinnacle had no price on six NBA games, and all six cards blamed
    DraftKings, whose price was there and matched. Corrected here and not in `bet`: the
    tests on file are judged by it and fingerprinted on it, and would be suspended. It
    moves no answer: without line_shop's word each of these is UNAVAILABLE already."""
    ages = [snapshot["captured_at"]] + [snapshot["prices"][b].get("last_update") for b in ("draftkings", "pinnacle") if b in snapshot["prices"]]
    return many["pinnacle"] is not None and now < min(filter(None, map(line_shop._instant, ages))) + line_shop.QUOTE_TTL


def history(table, sport, chance):
    """(since, games, stated, won) for the band this chance falls in."""
    since, bands = table.get(sport) or (None, ())
    row = next((b for b in reversed(bands) if chance >= b[0]), None)
    return (since,) + row[1:] if row else None


def _pct(p):
    return "{:.0f}%".format(100 * p)


def _record(sport, chance):
    row = history(MARKET_HISTORY, sport, chance)
    if not row:
        return None
    since, n, _, won = row
    low = int(chance * 10) * 10
    return "Favorites the market put at {}–{}% have won {} ({:,} {} games since {}).".format(
        low, low + 10, _pct(won), n, SPORT_WORDS[sport], since)


def _model_record(sport, chance):
    row = history(MODEL_HISTORY, sport, chance)
    if not row:
        return None
    since, n, _, won = row
    low = min(int(chance * 10), 8) * 10
    # REPLAYED, and it says so (2026-12-22): the model has been live since November
    # 2026. "It won 64% (1,012 games since 2015)" read as eleven years of calls.
    return "On past seasons it had not seen, when the Win Model said {}, it won {} ({:,} games since {}, replayed).".format(
        "{}–{}%".format(low, low + 10) if low < 80 else "80% or more", _pct(won), n, since)


# --------------------------------------------------------------------- the bet

def verdict(status, code, why):
    """`code` names the rule that decided. The words can be edited; the code is
    what decision_log.py groups a record by, so never reuse one for a new rule."""
    return {"status": status, "code": code, "why": why}


def _worth(chance, decimal):
    return chance * decimal - 1


# The rule in use. The learning report runs the same function with one of these
# changed, on the same rows, to see what another rule would have done. Nothing
# that builds the page passes a rule, and a test holds it to that.
PRODUCTION = {"allowance": ALLOWANCE, "band": tuple(line_shop.EDGE_BAND), "pinnacle": True}


def when(iso):
    at = line_shop._instant(iso).astimezone(EASTERN)
    return "{} {}, {}:{:02d} {} ET".format(at.strftime("%b"), at.day, at.hour % 12 or 12, at.minute, "AM" if at.hour < 12 else "PM")


def judged(side, chance, pinnacle, rule):
    """BET or NO BET, on numbers the caller vouches for."""
    allowance, need = rule["allowance"], side["break_even"]
    raw, worth = _worth(chance, side["decimal"]), _worth(chance - allowance, side["decimal"])
    if raw <= 0:
        return verdict("NO BET", "price_too_short", "The price needs {:.1f}% and the market says {:.1f}%.".format(100 * need, 100 * chance))
    if worth <= 0:
        return verdict("NO BET", "inside_allowance", "Worth {:+.1f}%, which is inside the {:.0f}-point error in the market’s number.".format(100 * raw, 100 * allowance))
    if not rule["band"][0] <= side["american"] <= rule["band"][1]:
        return verdict("NO BET", "outside_range", "Outside −250 to +100, where the market’s number has been checked.")
    if rule["pinnacle"] and _worth(pinnacle - allowance, side["decimal"]) <= 0:
        return verdict("NO BET", "pinnacle_disagrees", "The average of the books says yes and Pinnacle does not.")
    return dict(verdict("BET", "bet", "Worth {:+.1f}% after a {:.0f}-point allowance.".format(100 * worth, 100 * allowance)),
                after_allowance=round(worth, 4))


GAPS = {
    "no_comparison": "No other book’s price has been checked in the last day.",
    "no_draftkings": "DraftKings had no price when the other books were checked ({}).",
    "prices_disagree": "DraftKings’ price is not the one the other books were checked against ({}).",
    "one_other_book": "Fewer than two other books had a price to compare ({}).",
}


def lapsed(seen_at, then):
    """What a checked answer becomes once its prices are too old. `then` is that
    answer, kept as history and never as today's."""
    return dict(verdict("UNAVAILABLE", "comparison_expired", "Prices were last compared {}. A comparison is good for {} minutes from its oldest price.".format(when(seen_at), MINUTES)),
                then=dict(then, at=seen_at))


def bet(card, key, shop, rule=None):
    """BET, NO BET or UNAVAILABLE for one side, and the reason in one line.
    Everything it reads is kept on the decision row, so the same call on the row
    gives the same answer later.

    EVERY INPUT IS VOUCHED FOR BEFORE ANY OF THEM IS JUDGED, so a pass is held to
    a bet's standard. `shop` is line_shop's proof: DraftKings' price here is the
    one checked beside the others, all within 15 minutes. `expires_at` is when the
    answer stops being one, whichever it was, and `lapsed` what it then becomes."""
    rule = dict(PRODUCTION, **(rule or {}))
    side, market = card["sides"][key], card["market"]
    if card["unverified"]:
        return verdict("UNAVAILABLE", card["unverified"]["reason"], card["unverified"]["why"][0])
    if side["american"] is None or market is None:
        return (verdict("UNAVAILABLE", "line_off", "The book has taken the line down.") if card["line_off"]
                else verdict("UNAVAILABLE", "no_price", "No two-sided price yet."))
    if market["source"] == "book":
        code = market.get("gap") or "no_second_book"
        return verdict("UNAVAILABLE", code, GAPS.get(code, "No current price from another book to compare this one with.").format(
            when(market["compared_at"]) if market.get("compared_at") else ""))
    if not shop and market.get("current"):
        return verdict("UNAVAILABLE", "price_not_confirmed", "The other books were just checked and DraftKings’ price could not be confirmed beside them.")
    if not shop:
        pinnacle = market.get("pinnacle")
        if pinnacle is None and rule["pinnacle"]:
            return verdict("UNAVAILABLE", "no_pinnacle", "No current price from Pinnacle, which has to agree.")
        return lapsed(market["seen_at"], judged(side, side["market"], pinnacle if key == "home" or pinnacle is None else 1 - pinnacle, rule))
    if shop.get("draftkings") != side["american"]:
        return verdict("UNAVAILABLE", "price_not_confirmed", "DraftKings’ price here is not the one just confirmed.")
    if rule["pinnacle"] and shop.get("fair") is None:
        return verdict("UNAVAILABLE", "no_pinnacle", "No current price from Pinnacle, which has to agree.")
    if not shop.get("expires_at"):
        return verdict("UNAVAILABLE", "price_not_confirmed", "Nothing says when this price was confirmed.")
    answer = judged(side, side["market"], shop.get("fair"), rule)
    return dict(answer, expires_at=shop["expires_at"], lapsed=lapsed(market["seen_at"], answer))


# ------------------------------------------------------------------- the cases

def against(card, key):
    """The strongest argument against this side winning or against trusting its
    number, in the order the evidence supports. None is a real answer."""
    side, model, sport = card["sides"][key], card["model"], card["sport"]
    abbr, other = side["abbr"], card["sides"]["away" if key == "home" else "home"]["abbr"]
    if card["unverified"]:
        return "{} Every chance here depends on it.".format(card["unverified"]["why"][0] + ".")
    if side["model"] is not None and side["market"] is not None:
        gap = side["model"] - side["market"]
        if side["model"] > .5 and gap >= nfl_winprob.DISAGREE_MIN - 1e-9 and sport in ABOVE_MARKET:
            said, won, n = ABOVE_MARKET[sport]
            return "The market says {}. On past seasons, when the Win Model stood this far above it, it said {} and won {} ({:,} games, replayed).".format(
                _pct(side["market"]), _pct(said), _pct(won), n)
        if side["model"] < .5 <= side["market"]:
            right, n = OTHER_SIDE[sport]
            return "Our Win Model picks {}, at {}. It has been right {} of the time against the market’s favorite ({:,} games).".format(
                other, _pct(1 - side["model"]), _pct(right), n)
    if side["out"]:
        return side["out"]
    # A source nobody could read, on a game that is still allowed (fetchers.nfl:
    # "No injury report could be read ..."). Said on the face of the card.
    unread = next((n for n in card["warnings"] if "could be read" in n), None)
    if unread:
        return unread
    if model and side["market"] is not None and side["market"] < .5 and model["side"] == key:
        return "The market makes {} the underdog, at {}.".format(abbr, _pct(side["market"]))
    if model and model["side"] != key and model.get("score") is not None:
        return "Our Signal Score leans to {}.".format(other)
    against_it = [f["text"] for f in card["factors"] if f["favors"] != key]
    return against_it[0] + "." if against_it else None


def card_for(game, snapshot, shops, table, config, now, built_at=None):
    """One game's card, from the payload's own game row."""
    sport, odds = game["sport"], game.get("odds") or {}
    odds = {} if odds.get("moneyline_off") else odds
    home, away = game["home"], game["away"]
    ml = {"home": odds.get("home_ml"), "away": odds.get("away_ml")}
    fair = parlay_boost.no_vig(ml["home"], ml["away"])
    many = consensus(snapshot, odds, now) if fair else None
    market = None
    if many:
        market = {"source": "books", "books": many["books"], "seen_at": many["seen_at"], "pinnacle": many["pinnacle"],
                  "current": stands(snapshot, many, now)}
    elif fair:
        why = missing(snapshot, odds, now)
        market = {"source": "book", "books": 1, "seen_at": odds.get("captured_at"), "gap": why,
                  "compared_at": None if why == "no_comparison" else snapshot["captured_at"]}
    home_fair = many["home"] if many else fair[0] if fair else None

    block = game.get("win_prob") or {}
    lean = (game.get("betting_signals") or {}).get("moneyline") or {}
    score_side = {home.get("abbr"): "home", away.get("abbr"): "away"}.get(lean.get("side"))
    bar = ((config.get("betting_signals") or {}).get(sport) or {}).get("standout_threshold", 0)
    score = lean.get("score") if score_side else None
    model = None
    if block.get("home") is not None:
        pick = "home" if block["home"] >= .5 else "away"
        model = {"side": pick, "chance": block[pick], "score": score if score_side == pick else None}
    elif score_side and score is not None and score >= bar:
        model = {"side": score_side, "chance": None, "score": score}

    reliability = game.get("reliability") or {}
    unverified = None
    if reliability.get("level") == "reduced":
        unverified = {"reason": reliability.get("reason") or "unverified_starter", "why": reliability["why"], "if_out": reliability.get("if_out"), "if_playing": reliability.get("if_playing")}
    notes = list(game.get("caution_notes") or [])
    card = {
        "id": game["id"], "sport": sport, "sport_label": bet_board.SPORT_LABELS.get(sport, sport.upper()),
        "home": home, "away": away, "start": game.get("start"), "start_utc": game.get("start_utc"), "venue": game.get("venue"),
        "probables": game.get("probables"), "factors": game.get("factors") or [], "market": market,
        "line_off": bool((game.get("odds") or {}).get("moneyline_off")), "unverified": unverified, "warnings": notes,
        "injuries": "official report" if sport == "nfl" else None, "model": model, "sides": {},
        "price": {"provider": "DraftKings" if "draft" in str(odds.get("provider")).lower() else odds.get("provider"), "seen_at": odds.get("captured_at")} if fair else None, "built_at": built_at}
    for key, team in (("home", home), ("away", away)):
        chance = None if home_fair is None else home_fair if key == "home" else 1 - home_fair
        need, decimal = espn_odds.break_even(ml[key]) if fair else None, espn_odds.american_to_decimal(ml[key]) if fair else None
        out = next((n for n in notes if n.startswith(str(team.get("abbr")) + " ")
                    and any(word in n for word in (": Out", ": Doubtful", "on the reserve list"))), None)
        card["sides"][key] = {
            "abbr": team.get("abbr"), "name": club(sport, team), "american": int(ml[key]) if fair else None,
            "break_even": None if need is None else round(need, 4), "decimal": None if decimal is None else round(decimal, 6),
            "market": None if chance is None else round(chance, 4), "model": block.get(key),
            "score": score if score_side == key else None, "out": out,
            "value": None if chance is None or decimal is None else round(_worth(chance, decimal), 4)}
    for key in ("home", "away"):
        side = card["sides"][key]
        side["bet"] = bet(card, key, shops.get((sport, str(game["id"]), side["abbr"])))
        side["against"] = against(card, key)
        side["record"] = _record(sport, side["market"]) if side["market"] is not None and side["market"] >= .5 else None
        if side["model"] is not None and side["model"] >= .5:
            side["model_record"] = _model_record(sport, side["model"])
        elif model and model["side"] == key and side["break_even"] is not None:
            rec = bet_board.record_for(table, sport, side["break_even"])
            side["model_record"] = ("Our {} picks whose price needed {}: {} of {} won.".format(card["sport_label"], rec["band"], rec["hits"], rec["n"])
                                    if rec["proven"] else "Too few graded picks at this price to judge ({}).".format(rec["n"]))
    # THE SIDE EACH VIEW FEATURES, decided here once: the page draws it and
    # decision_log.py grades it. Likely: the market's favorite, the most accurate
    # forecast tested. Model: our own pick. Value: whichever side is priced better.
    own, value = model["side"] if model else None, [card["sides"][k]["value"] for k in ("home", "away")]
    card["views"] = {"likely": own if home_fair is None else "home" if home_fair >= .5 else "away", "model": own,
                     "value": None if None in value else "home" if value[0] >= value[1] else "away"}
    # A VIEW THAT NAMES NO WINNER. With the quarterback unverified the win model
    # gives two answers, and when they fall either side of 50% the page prints
    # "Winner unclear". Decided here with the views, for the same reason: the
    # first record graded that card as a pick.
    both = [u.get(home.get("abbr")) for u in (unverified["if_out"], unverified["if_playing"]) if u] if unverified else []
    split = len(both) == 2 and min(both) < .5 < max(both)
    card["unclear"] = [v for v in ("likely", "model") if split and card["views"][v] and (v == "model" or home_fair is None)]
    # Every voice beside the others. Shown because they differ, and never as
    # extra confidence when they do not: agreement was measured to add none.
    votes = []
    if block.get("home") is not None:
        text, both = _pct(model["chance"]), unverified and unverified["if_out"]
        if both:       # the served chance is one of the two readings: say which
            as_out = abs(both.get(home.get("abbr"), -1) - block["home"]) < 1e-3
            text += ", counting that quarterback as {}".format("out" if as_out else "playing")
        votes.append({"who": "Win Model", "side": model["side"], "text": text})
    if score_side:
        votes.append({"who": "Signal Score", "side": score_side, "text": "{:.0f}/100".format(score)})
    if home_fair is not None and home_fair != .5:
        key = "home" if home_fair > .5 else "away"
        votes.append({"who": "Market", "side": key, "text": _pct(max(home_fair, 1 - home_fair))})
    card["votes"] = votes
    # OUR TWO MODELS ARE TWO MODELS (owner, 2026-12-22). They named different clubs
    # in NE at NYJ and CIN at IND that day, and three tabs each printed one of them
    # as "our model". Said in one sentence, the same on every tab. Not when the Win
    # Model itself has two answers: that card already says the winner is unclear.
    by = {v["who"]: v for v in votes}
    win, lean = by.get("Win Model"), by.get("Signal Score")
    card["split"] = None
    if win and lean and win["side"] != lean["side"] and "model" not in card["unclear"]:
        card["split"] = "Our two models disagree. Win Model: {}, {}. Signal Score: {}, {}.".format(
            card["sides"][win["side"]]["abbr"], _pct(model["chance"]), card["sides"][lean["side"]]["abbr"], lean["text"])
    return card


def versions(config):
    """What made these cards, so a record is never read under the wrong rules:
    the betting rule, what its words mean, the win model's fit, and a digest of
    the score's settings."""
    settings = json.dumps(config.get("betting_signals") or {}, sort_keys=True, default=str)
    return {"rule": RULE, "labels": LABELS, "win_model": (nfl_winprob.current_model() or {}).get("fitted_at"),
            "signals": hashlib.sha256(settings.encode()).hexdigest()[:12]}


def build(data, rows, ledger, config, now=None):
    """Every card for the payload's games, from the payload itself, so the
    deploy can rebuild them with the day's prices without refetching anything.
    A game nobody has a view of (no price, no model) still gets a card."""
    now = now or datetime.datetime.now(UTC)
    insights = data.get("insights") or {}
    snaps, table = line_shop.latest_snapshots(rows), bet_board.record_table(ledger)
    shops = {(l.get("sport"), str(l.get("id")), l.get("side")): l["shop"]
             for l in (insights.get("bets") or {}).get("legs") or [] if l.get("shop")}
    cards = [card_for(g, snaps.get((g["sport"], str(g["id"]))), shops, table, config, now, data.get("generated_at"))
             for g in insights.get("games") or [] if g.get("sport") in MARKET_HISTORY]
    return {"cards": sorted(cards, key=lambda c: (c["start_utc"] or "~", c["sport"], str(c["id"]))),
            "allowance": ALLOWANCE, "versions": versions(config), "built_at": data.get("generated_at")}
