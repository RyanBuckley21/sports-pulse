"""Regression tests for the Picks tab's record (decision_log.py).

Run: python3 -m tools.verify.test_decision_log   (from the repo root)

WHY THIS IS PINNED. Each failure here would flatter or ruin a record months
later while every run stayed green:

  * WRITTEN BEFORE THE GAME, NEVER AFTER, and never changed.
  * LOOKING TWICE IS NOT TWO DECISIONS. One primary decision a game.
  * A BET COUNTS WHEREVER IT WAS SHOWN, once, at the price it was shown at, and
    not at all if its price ran out before the page went up.
  * A PASS IS NOT A BET. Its result is hypothetical and kept apart.
  * A MISSING RESULT IS LISTED until it comes, and a changed one is a new row.

Cards are built by the real prediction_cards.build from the real games of
2026-12-20; final scores are the real ones (decision_log_fixture.json). Changes
are made on copies, in the line that says so.

SABOTAGE: see tools/verify/README.md, "The Picks tab's record".
"""

import copy
import datetime
import json
import os
import sys
import tempfile

import yaml

import boost_log
import decision_log as dl
import nfl_winprob
import prediction_cards as pc
import signal_report

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
_passed, _failed = 0, []


def ok(name, cond, detail=""):
    global _passed
    if cond:
        _passed += 1
        print("ok   " + name)
    else:
        _failed.append(name)
        print("FAIL " + name + (" -- {}".format(detail) if detail != "" else ""))


with open(os.path.join(HERE, "prediction_cards_fixture.json"), encoding="utf-8") as fh:
    FX = json.load(fh)
with open(os.path.join(HERE, "decision_log_fixture.json"), encoding="utf-8") as fh:
    FINAL = json.load(fh)["results"]
with open(os.path.join(REPO, "config.yaml"), encoding="utf-8") as fh:
    CONFIG = yaml.safe_load(fh)
nfl_winprob.current_model = lambda path=None: FX["model"]
NOW = datetime.datetime.fromisoformat(FX["morning"]["now"])          # 5:08 AM Eastern, Sunday Dec 20
WAS, STAN = "nfl|2026_15_ATL_WAS", next(k for k, v in FINAL.items() if v is None)


def later(**kw):
    return NOW + datetime.timedelta(**kw)


def page(was=None, at=None, change=None):
    """data.json as the deploy would publish it. `was`: DraftKings has WAS at
    this price everywhere it is stored. `at`: when it was built."""
    src = copy.deepcopy(FX["morning"])
    when = at or NOW
    for g in src["games"]:
        g["factors"] = pc.factors(dict(src["entities"][str(g["id"])], caution_notes=g.get("caution_notes")), CONFIG)
        if was and g["home"]["abbr"] == "WAS":
            g["odds"]["home_ml"] = was
    if was:
        next(s for s in src["snapshots"] if s["prices"]["draftkings"]["home"] == -249)["prices"]["draftkings"]["home"] = was
        leg = next(l for l in src["legs"] if l["side"] == "WAS")
        leg["shop"]["draftkings"] = was
        leg["american"], leg["decimal"] = was, 1 + 100 / -was
    data = {"generated_at": when.isoformat(), "insights": {"games": src["games"], "bets": {"legs": src["legs"]}}}
    if change:
        change(data)
    data["insights"]["picks"] = pc.build(data, src["snapshots"], FX["ledger"], CONFIG, when)
    return data


def answer(results=None):
    """read() from the real finals, with `results` laid over them."""
    table = dict(FINAL, **(results or {}))
    return lambda sport, slate, gid: tuple(table[sport + "|" + gid]) if table.get(sport + "|" + gid) else None


def by_key(rows):
    return {g["key"]: g for g in dl.games(rows)}


def score(home, away):
    return ["final", {"home_score": home, "away_score": away, "result": "H" if home > away else "A" if away > home else "T"}]


# ------------------------------------------------------ 1. what is written down
first, notes = dl.capture(page(), [], NOW, "2026-12-20T10:11:40Z")
D = {r["key"]: r for r in first if r["type"] == "decision"}
R = D[WAS]
ok("the first look writes a row for every game", len(D) == 12 and notes[0].startswith("12 cards, 17 rows added"), notes)
ok("a row carries when, which versions, and how long before the start",
   R["seen_at"] == "2026-12-20T10:08:00Z" and R["built_at"] and R["published_at"] == "2026-12-20T10:11:40Z" and R["minutes_to_start"] == 472
   and R["versions"] == {"rule": pc.RULE, "win_model": "2026-12-15", "signals": pc.versions(CONFIG)["signals"]}, R["versions"])
H = R["sides"]["home"]
ok("...the price, what it needs, the market's chance, ours, the score, the value and the reason",
   (H["american"], H["break_even"], H["market"], H["model"], H["score"], H["value"], H["status"], H["code"])
   == (-249, .7135, .6986, .7129, 91, -.0209, "NO BET", "price_too_short") and H["why"].startswith("The price needs"), H)
ok("...the side every view featured, who disagreed, the inputs and the injury lines",
   R["views"] == {"likely": "home", "model": "home", "value": "home"} and len(R["votes"]) == 3 and R["inputs"]["qb"] == 1
   and R["warnings"] and R["starters"]["home"]["name"] == "Jayden Daniels" and R["factors"])
ok("...and a straight bet names no promo", all(r["promo"] is None for r in D.values()))
ok("what it says is the card's own words", all(
    r["sides"][k]["why"] == c["sides"][k]["bet"]["why"] and r["sides"][k]["against"] == c["sides"][k]["against"]
    for c in page()["insights"]["picks"]["cards"] for r in [D[c["sport"] + "|" + str(c["id"])]] for k in dl.KEYS))
ok("only a game played that day gets its primary decision", {r["slate"] for r in D.values() if r["primary"]} == {"2026-12-20"}
   and sum(r["primary"] for r in D.values()) == 9 and not D[STAN]["primary"])

# ------------------------------------------------- 2. looking twice is one decision
ok("the same page again adds nothing", dl.capture(page(), first, later(minutes=20))[0] == [])
ok("a new page that says the same adds nothing", dl.capture(page(at=later(hours=2)), first, later(hours=2, minutes=5))[0] == [])
moved, _ = dl.capture(page(was=-260, at=later(hours=2)), first, later(hours=2, minutes=5))
ok("a moved price adds one row for that game, and it is not a second primary",
   [(r["key"], r["primary"], r["sides"]["home"]["american"]) for r in moved] == [(WAS, False, -260)], moved)
ok("...the first row is still there, unchanged, and still the one that counts",
   by_key(first + moved)[WAS]["primary"] is R and by_key(first + moved)[WAS]["versions_seen"] == 2)
ok("an older copy of the page, out of a cache, is ignored", dl.capture(page(), first + moved, later(hours=3))[0] == [])
new_rule = page(at=later(hours=2))
new_rule["insights"]["picks"]["versions"]["rule"] = "2027-01-01"
ok("the same words under a new rule are a new decision", len(dl.capture(new_rule, first, later(hours=2))[0]) == 12)

night = NOW - datetime.timedelta(hours=8)                             # 9:08 PM Saturday
early, _ = dl.capture(page(at=night), [], night)
early = [r for r in early if r["type"] == "decision"]
ok("Saturday night's page is logged and is nobody's primary decision", len(early) == 12 and not any(r["primary"] for r in early))
small = NOW - datetime.timedelta(hours=4)                             # 1:08 AM Sunday
ok("nor is a page built after midnight, before the day's prices", not any(
    r.get("primary") or r["type"] == "boost" for r in dl.capture(page(at=small), early, small)[0]))
again, _ = dl.capture(page(), early, NOW)
ok("the day's page is written even when nothing changed overnight, because that is the one that counts",
   sum(r["type"] == "decision" and r["primary"] for r in again) == 9)

# ------------------------------------------------------------ 3. before the game only
kick = dl.instant(R["start"])
late = dl.capture(page(at=kick), [], kick)[0]
ok("a game that has started is not written down", late and all(r["start"] > r["seen_at"] for r in late if r["type"] == "decision") and WAS not in {r.get("key") for r in late})


def undated(data):
    next(g for g in data["insights"]["games"] if g["home"]["abbr"] == "WAS")["start_utc"] = None


rows, notes = dl.capture(page(change=undated), [], NOW)
ok("a game with no start time cannot be proved pregame: left out, and said", WAS not in {r.get("key") for r in rows} and WAS in notes[1], notes)
try:
    dl.capture({"insights": {}}, [], NOW)
    ok("a page without picks is an error, not an empty day", False)
except ValueError as exc:
    ok("a page without picks is an error, not an empty day", "no picks" in str(exc))

# ---------------------------------------------------------------- 4. the results
day2, day3 = later(days=1), later(days=2)
done = dl.settle(first, answer(), day2)
ok("nine games settle the next morning; tomorrow's and later ones wait", len(done) == 9 and {r["status"] for r in done} == {"final"}
   and not dl.settle(first, answer(), NOW))
rows = first + done
ok("settling twice adds nothing", dl.settle(rows, answer(), day2) == [])
T = by_key(rows)
G = T[WAS]
ok("ATL 22, WAS 21: the winner we named lost, and the pass on it saved a unit, hypothetically",
   G["likely"]["outcome"] == "lost" and G["model"]["outcome"] == "lost" and G["status"] == "NO BET"
   and (G["side"]["outcome"], G["side"]["profit"], G["side"]["code"]) == ("lost", -1.0, "price_too_short"), G["side"])
GB = next(g for g in T.values() if g["home"] == "GB")
ok("GB won: the winner is right, at the price on the page", GB["likely"]["outcome"] == "won"
   and abs(GB["likely"]["profit"] - 100 / 930) < 1e-5, GB["likely"])
ok("a game with no result yet has no outcome", T[STAN]["result"] is None and T[STAN]["status"] is None)
ok("passes never reach the bets", "Recommended bets: none settled" in dl.report(rows) and "BET 0, NO BET 9" in dl.report(rows), dl.report(rows))

# ------------------------------------------------------------------- 5. a bet
BUILT = "2026-12-20T10:09:00Z"
one, _ = dl.capture(page(was=-185), [], NOW, BUILT)
gone, _ = dl.capture(page(was=-240, at=later(hours=2)), one, later(hours=2), "2026-12-20T12:09:00Z")
G = by_key(one + gone + dl.settle(one, answer(), day2))[WAS]
ok("fixture: WAS at -185 is a BET", next(r for r in one if r.get("key") == WAS)["sides"]["home"]["status"] == "BET")
ok("a bet stays a bet, at the price it was shown at, after the page changes its mind",
   (G["status"], G["side"]["american"], G["side"]["profit"], G["last"]["sides"]["home"]["american"]) == ("BET", -185, -1.0, -240), G["side"])
G = by_key(first + dl.capture(page(was=-185, at=later(hours=2)), first, later(hours=2))[0])[WAS]
ok("a bet first shown after the primary decision counts too, once", G["status"] == "BET" and G["primary"]["sides"]["home"]["status"] == "NO BET")
lapsed, _ = dl.capture(page(was=-185), [], NOW, "2026-12-20T10:17:04Z")
G = by_key(lapsed)[WAS]
ok("a bet whose price ran out before the page went up was never offered",
   (G["status"], G["side"]["code"]) == ("UNAVAILABLE", "expired_before_published"), G["status"])


def reconfirmed(data):           # EDIT: the same price, confirmed again at 10:20 UTC
    next(l for l in data["insights"]["bets"]["legs"] if l["side"] == "WAS")["shop"]["expires_at"] = "2026-12-20T10:35:00+00:00"


again = page(was=-185, at=later(minutes=12), change=reconfirmed)
ok("...and the next page, with the price confirmed again, is the one that offered it", by_key(
    lapsed + dl.capture(again, lapsed, later(minutes=14), "2026-12-20T10:22:00Z")[0])[WAS]["status"] == "BET")
ok("a bet confirmed again is not a second decision", dl.capture(again, one, later(minutes=14), "2026-12-20T10:22:00Z")[0] == [])
G = by_key(one + dl.settle(one, answer({WAS: score(24, 20)}), day2))[WAS]
ok("a win pays the price", G["side"]["outcome"] == "won" and abs(G["side"]["profit"] - 100 / 185) < 1e-6)
G = by_key(one + dl.settle(one, answer({WAS: score(20, 20)}), day2))[WAS]
ok("an NFL tie gives the stake back and is not a right pick", (G["side"]["outcome"], G["side"]["profit"], G["likely"]["outcome"]) == ("push", 0.0, "push"))
ok("a college tie is a bad feed and settles nothing", dl.profit("home", 1.9, {"status": "final", "winner": "tie", "sport": "cfb"}) == (None, None))

# ------------------------------------------------- 6. called off, moved, missing
off = dl.settle(one, answer({WAS: ["called_off", None]}), day2)
G = by_key(one + off)[WAS]
ok("a game called off voids the bet, and it is in no return", (G["side"]["outcome"], G["side"]["profit"]) == ("void", 0.0)
   and "none settled" in dl.report(one + off))


def tuesday(data):
    next(g for g in data["insights"]["games"] if g["home"]["abbr"] == "WAS")["start_utc"] = "2026-12-22T18:00:00Z"


tue = dl.instant("2026-12-22T11:00:00Z")
replay, _ = dl.capture(page(at=tue, change=tuesday), one + off, tue)
# The feed answers for the day it is asked about: nothing on Sunday any more.
only_tuesday = lambda sport, slate, gid: answer()(sport, slate, gid) if slate == "2026-12-22" else None     # noqa: E731
G = by_key(one + off + replay + dl.settle(one + off + replay, only_tuesday, later(days=3)))[WAS]
ok("played on Tuesday instead: its own primary decision and result, and the old bet stays void",
   G["slate"] == "2026-12-22" and G["primary"]["slate"] == "2026-12-22" and G["likely"]["outcome"] == "lost" and G["side"]["outcome"] == "void", G["side"])
flexed, _ = dl.capture(page(at=later(hours=2), change=tuesday), first, later(hours=2))
ok("a game moved before it was played is waited for on the new day only",
   WAS not in {r["key"] for r in dl.waiting(first + flexed, "2026-12-21")} and WAS in {r["key"] for r in dl.waiting(first + flexed, "2026-12-23")})
part = first + dl.settle(first, answer({WAS: None}), day2)
ok("a result nobody has is asked for again, and settles when it comes",
   WAS in {r["key"] for r in dl.waiting(part, "2026-12-21")} and [r["key"] for r in dl.settle(part, answer({"cfb|x": None}), day2)] == [WAS])
codes = lambda rows, ledger, when: [c for c, _ in dl.audit(rows, ledger, when)]     # noqa: E731
ok("...and is listed as a problem after two days, for as long as it takes",
   "no_result" not in codes(part, [], day3) and codes(part, [], later(days=3)).count("no_result") >= 1 and "no_result" in codes(part, [], later(days=60)))

# --------------------------------------------------------------- 7. corrections
fixed = dl.settle(rows, answer({WAS: score(23, 22)}), later(days=3))
C = [r for r in fixed if r["type"] == "correction"]
ok("a changed final adds a row that keeps the old one", len(C) == 1 and C[0]["was"] == {"status": "final", "home_score": 21, "away_score": 22, "winner": "away"}
   and C[0]["winner"] == "home" and rows == first + done, fixed)
ok("...the grade follows it, and the audit shows it", by_key(rows + fixed)[WAS]["likely"]["outcome"] == "won" and "corrected" in codes(rows + fixed, [], later(days=3)))
ok("...once", not [r for r in dl.settle(rows + fixed, answer({WAS: score(23, 22)}), later(days=3)) if r["type"] == "correction"])
ok("an unchanged final adds nothing", not [r for r in dl.settle(rows, answer(), later(days=3)) if r["type"] == "correction"])

# ----------------------------------------------------------------- 8. the audit
PICK = {"sport": "nfl", "gamePk": WAS.split("|")[1], "date": "2026-12-20", "observed": {"home_score": 21, "away_score": 22}}
before = [dict(copy.deepcopy(R), key="nfl|earlier", slate="2026-12-19", start="2026-12-19T18:00:00Z", seen_at="2026-12-19T15:00:00Z")]
log = before + rows
ok("a clean day has nothing to report", [c for c in codes(log, [PICK], day2)] == [], dl.audit(log, [PICK], day2))
ok("a score that disagrees with the graded ledger is reported",
   codes(log, [dict(PICK, observed={"home_score": 28, "away_score": 22})], day2) == ["contradiction"])
ok("a graded pick with no decision here is reported", codes(log, [dict(PICK, gamePk="2026_15_XX_YY")], day2) == ["not_logged"])
ok("...but not from before the log began", codes(log, [dict(PICK, gamePk="2026_14_XX_YY", date="2026-12-13")], day2) == [])
ok("a duplicate is reported", codes(log + [copy.deepcopy(R)], [], day2) == ["duplicate"])
ok("a game whose day had no page is reported", codes(before + early + dl.settle(early, answer(), day2), [], day2).count("no_primary") == 9)
ok("a row written after the start is reported", "after_start" in codes(log + [dict(R, primary=False, seen_at=R["start"])], [], day2))

# --------------------------------------------------------------- 9. boost tickets
B = [r for r in first if r["type"] == "boost"]
ok("one answer for each reference promo, marked as a reference", [r["promo_id"] for r in B] == [p for p, _ in boost_log.REFERENCE_PROMOS]
   and {r["basis"] for r in B} == {"reference promo"})
ok("...once a day", not [r for r in dl.capture(page(was=-260, at=later(hours=2)), first, later(hours=2))[0] if r["type"] == "boost"])
sides = {(c["sport"], str(c["id"]), c["sides"][k]["abbr"]): c["sides"][k] for c in page()["insights"]["picks"]["cards"] for k in dl.KEYS}
raw = {(l["sport"], str(l["id"]), l["side"]): l for l in FX["morning"]["legs"]}
ok("...each leg at the lowest of three chances, less the allowance", all(
    abs(l["fair"] - (min(sides[k]["market"], raw[k]["shop"]["fair"], raw[k]["fair"]) - pc.ALLOWANCE)) < 1e-9
    for r in B for l in r["legs"] for k in [(l["sport"], l["id"], l["side"])]) and any(r["legs"] for r in B))


def unsure(data):
    for g in data["insights"]["games"]:
        g["reliability"] = {"level": "reduced", "reason": "unverified_starter", "why": ["x"]}


ok("...never a leg from a game with an unverified starter",
   all(r["status"] == "NO BET" and r["legs_allowed"] == 0 for r in dl.capture(page(change=unsure), [], NOW)[0] if r["type"] == "boost"))
TK = [r for r in dl.tickets(rows) if r["legs"]]
ok("a ticket settles from its legs' own games", TK and all(
    t["outcome"] == ("lost" if "lost" in t["leg_outcomes"] else "won" if set(t["leg_outcomes"]) == {"won"} else None) for t in TK), [t["leg_outcomes"] for t in TK])
t = TK[0]
win = first + [dl._result("result", D[l["sport"] + "|" + l["id"]], *score(*((9, 1) if l["side_is_home"] else (1, 9))), day2) for l in t["legs"]]
got = next(x for x in dl.tickets(win) if x["promo_id"] == t["promo_id"])
ok("...a winner pays the boosted price", got["outcome"] == "won" and abs(got["profit"] - (t["decimal"] - 1) * (1 + t["promo"]["boost_pct"] / 100)) < 1e-9)
leg = t["legs"][0]
void = [dict(r, status="called_off", winner=None) if r["type"] == "result" and r["id"] == leg["id"] else r for r in win]
got = next(x for x in dl.tickets(void) if x["promo_id"] == t["promo_id"])
ok("...and one with a leg given back is reduced, with no made-up payout", (got["outcome"], got["profit"]) == ("reduced", None))

# ------------------------------------------------------- 10. the files and the feeds
with tempfile.TemporaryDirectory() as tmp:
    dl.append(first, NOW, tmp)
    path = os.path.join(tmp, "2026-12.jsonl")
    with open(path, "rb") as fh:
        old = fh.read()
    dl.append(done, day2, tmp)
    dl.append(moved, dl.instant("2027-01-01T03:00:00Z"), tmp)
    with open(path, "rb") as fh:
        ok("the file only grows, one a month", fh.read().startswith(old) and sorted(os.listdir(tmp)) == ["2026-12.jsonl", "2027-01.jsonl"])
    ok("...and reads back as it was written", dl.load(tmp) == json.loads(json.dumps(first + done + moved)))


def broken(session, config, slate):
    raise OSError("feed down")


real, said = signal_report.SPORT_ADAPTERS, []
signal_report.SPORT_ADAPTERS = {
    "nfl": dict(real["nfl"], fetch_slate=broken),
    "nba": dict(real["nba"], fetch_slate=lambda s, c, d: {k.split("|")[1]: v for k, v in FINAL.items() if k.startswith("nba") and v},
                is_called_off=lambda e: False, observed_facts=lambda e: e[1])}
try:
    read = dl.reader(None, {}, said)
    got = dl.settle([r for r in first if r["sport" if "sport" in r else "type"] in ("nfl", "nba")], read, day2)
finally:
    signal_report.SPORT_ADAPTERS = real
ok("one league's outage settles the others, is said once, and leaves its games open",
   {r["sport"] for r in got} == {"nba"} and len(got) == 3 and len(said) == 1 and "nfl" in said[0], said)


class Page:
    headers = {"Last-Modified": "Sun, 20 Dec 2026 10:11:40 GMT"}

    def get(self, url, params, timeout):
        self.asked = (url, params)
        return self

    def raise_for_status(self):
        pass

    def json(self):
        return {"x": 1}


P = Page()
ok("the page is read past its cache, with the moment it went up",
   dl.fetch(P, NOW) == ({"x": 1}, "2026-12-20T10:11:40Z") and P.asked[1]["t"] == int(NOW.timestamp()))

# test_learning_report imports this module for its rows, so the verdict is only
# printed when it is run itself.
if __name__ == "__main__":
    print("\ndecision log: {} checks pass".format(_passed) if not _failed else "\n{} FAILED: {}".format(len(_failed), "; ".join(_failed)))
    sys.exit(1 if _failed else 0)
