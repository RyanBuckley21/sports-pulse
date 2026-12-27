"""Offline checks for tools/nba_movement/, the arithmetic of docs/nba-movement-plan.md.

    python3 -m tools.verify.test_nba_movement     # from the repo root

Two kinds of data, on purpose:
  REAL and already public: every capture of game 401910129 (2026-12-16, whose tip came 17 minutes late), and
  the first lines of the NBA's 5:30 PM injury report that day. Both are from before the study can start.
  MADE UP: everything a slope is worked out from. Real rows would show the study's answer to whoever runs
  the suite, months before it may be read.

What it holds: a price is taken by a rule somebody could follow at the time; a missing capture is never
filled in; the games played are counted from the schedule, never from what a forecast needs; a report uploaded four seconds late is refused, cached or not; a name is never settled by a later
game; a model that knows nothing gets a slope of zero though the plain slope says otherwise; every finding at
its edge; and that it will not answer early or with changed files.

model.py needs numpy, which CI does not have: here it is only compiled. Its own test is the 356 reference
forecasts, which it reruns every time it is used.
"""

import contextlib
import datetime
import io
import json
import os
import random
import re
import sys
import tempfile

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _ROOT)

from tools.nba_movement import reports, study  # noqa: E402

checks = {"pass": 0, "fail": 0}


def check(name, ok, got=""):
    checks["pass" if ok else "fail"] += 1
    print("  {}  {}{}".format("ok  " if ok else "FAIL", name, "" if ok else "   got: {!r}".format(got)))


def near(a, b, by=1e-9):
    return a is not None and abs(a - b) <= by


T = study.instant
minute = lambda n: datetime.timedelta(minutes=n)

# (captured_at, provider, home, away), or no quote where the run saw the game and nothing had changed.
REAL_START = "2026-12-17T02:30Z"
REAL = [("2026-12-16T20:23:01Z", "Draft Kings", -154, 130), ("2026-12-16T21:23:47Z", "Draft Kings", -154, 130),
        ("2026-12-16T21:50:03Z",), ("2026-12-16T22:24:47Z",), ("2026-12-16T23:22:24Z", "DraftKings", -154, 130),
        ("2026-12-17T00:23:18Z", "Draft Kings", -130, 110), ("2026-12-17T01:24:15Z", "DraftKings", -107, -111),
        ("2026-12-17T02:24:50Z", "DraftKings", -103, -115), ("2026-12-17T02:33:27Z", "Draft Kings", -103, -115)]


def log(captures, start=REAL_START, event="401910129", **more):
    """Rows as nba_price_capture.py writes them. A capture is (when, book, home, away[, start]); (when,) saw
    the game unchanged; (when, None) ran and did not see it."""
    out = []
    for c in captures:
        saw = len(c) == 1 or c[1] is not None
        if len(c) > 2:
            out.append(json.dumps(dict({
                "type": "price", "captured_at": c[0], "event_id": event, "provider": c[1], "home_ml": c[2],
                "away_ml": c[3], "start": c[4] if len(c) > 4 else start, "counted": True, "season_type": 2,
                "season_year": 2027, "moneyline_off": c[2] is None or c[3] is None, "home": "OKC", "away": "SA"}, **more)))
        out.append(json.dumps({"type": "run", "captured_at": c[0], "priced_ids": [event] if saw else [], "failed_days": []}))
    return out


def one(captures, day="2026-12-16", **more):
    seen, _ = study.observations(log(captures, **more))
    return study.decide(seen.get("401910129", []), day)


def test_window():
    print("the window comes from the schedule alone")
    for tip, opens, closes in (("19:00", "17:30", "18:30"), ("19:30", "17:30", "19:00"), ("22:30", "17:30", "19:00"),
                               ("18:00", "16:30", "17:30"), ("13:00", "11:30", "12:30")):
        start = datetime.datetime.fromisoformat("2027-02-03T{}:00-05:00".format(tip))
        got = [w.astimezone(study.EASTERN).strftime("%H:%M") for w in study.window(start.astimezone(study.UTC))]
        check("a {} start is priced from {} to {} Eastern".format(tip, opens, closes), got == [opens, closes], got)
    summer = study.window(T("2027-03-20T23:00:00Z"))[0]
    check("5:30 PM Eastern is an hour earlier in UTC after the clocks change", summer == T("2027-03-20T21:30:00Z"), summer)


def test_decision():
    print("the real game whose tip came 17 minutes late")
    now, before, why = one(REAL)
    check("priced at the first capture in the window, 6:22 PM", now and now["at"] == T("2026-12-16T23:22:24Z"), now)
    check("the control price is the capture before it, seen unchanged at 5:24 PM",
          before and before["at"] == T("2026-12-16T22:24:47Z") and before["chance"] == now["chance"], before)
    check("DraftKings' home chance with the margin out", near(now["chance"], (154 / 254) / (154 / 254 + 100 / 230)), now["chance"])
    check("the delay changes nothing: the start is the one captured by then", now["start"] == T(REAL_START))
    for cut in range(len(REAL)):
        early, _, _ = one(REAL[:cut + 1])
        if T(REAL[cut][0]) >= T("2026-12-16T23:22:24Z"):
            check("the same decision with everything after {} unwritten".format(REAL[cut][0][11:16]),
                  early and (early["at"], early["chance"]) == (now["at"], now["chance"]))
        else:
            check("no decision yet at {}".format(REAL[cut][0][11:16]), early is None, early)

    print("missing is not unchanged")
    day = [("2026-12-16T22:24:00Z", "DraftKings", -150, 130)]
    check("a run that saw it unchanged counts, at that run's time",
          one(day + [("2026-12-16T23:20:00Z",)])[0]["at"] == T("2026-12-16T23:20:00Z"))
    got = one(day + [("2026-12-16T23:20:00Z", None)])
    check("a run that did not see it does not", got[0] is None and got[2] == "no capture in the window", got[2])
    check("no run in the window: no price, though one was on file", one(day)[2] == "no capture in the window")
    check("a price first seen after the window closed is too late",
          one([("2026-12-17T00:00:01Z", "DraftKings", -150, 130)])[2] == "no capture in the window")
    now, _, _ = one([("2026-12-16T22:40:00Z", "DraftKings", -150, 130), ("2026-12-16T23:40:00Z", "DraftKings", -200, 170)])
    check("two in the window: the first, since nobody could know the second was coming", now["at"] == T("2026-12-16T22:40:00Z"), now)

    print("which price counts")
    good = ("2026-12-16T23:50:00Z", "DraftKings", -150, 130)
    for name, bad in (("another book", ("2026-12-16T23:20:00Z", "FanDuel", -150, 130)),
                      ("DraftKings' live book", ("2026-12-16T23:20:00Z", "DraftKings - Live Odds", -150, 130)),
                      ("one side only", ("2026-12-16T23:20:00Z", "DraftKings", -150, None)),
                      ("no margin at all", ("2026-12-16T23:20:00Z", "DraftKings", -100, 100)),
                      ("a margin no book posts", ("2026-12-16T23:20:00Z", "DraftKings", -300, 100)),
                      ("a number under 100", ("2026-12-16T23:20:00Z", "DraftKings", -150, 50))):
        now, _, _ = one([bad, good])
        check(name + " is passed over for the next good price in the window", now and now["at"] == T(good[0]), now)
        check("  and alone it is no price", one([bad])[2] == "no valid two-sided DraftKings price in the window")
    check("ESPN's two spellings are one book", study.is_book("DraftKings") and study.is_book("Draft Kings"))
    for name, more in (("preseason", {"season_type": 1}), ("a game outside the 82", {"counted": False}), ("another season", {"season_year": 2026})):
        check(name + " is never seen", one(REAL, **more)[0] is None)

    print("moved games")
    early = ("2026-12-16T18:20:00Z", "DraftKings", -150, 130, "2026-12-17T00:00Z")
    later = ("2026-12-16T21:20:00Z", "DraftKings", -150, 130, "2026-12-17T02:30Z")
    now, _, _ = one([early, later, ("2026-12-16T22:40:00Z",)])
    check("moved before the window: the new start sets it", now and now["start"] == T("2026-12-17T02:30Z"), now)
    rows = study.decisions(study.observations(log([early, ("2026-12-16T22:40:00Z",),
           ("2026-12-16T23:20:00Z", "DraftKings", -140, 120, "2026-12-17T02:30Z")]))[0], "2026-12-16", "2026-12-16")
    check("moved after the price: the price stands, and is said to have moved",
          len(rows) == 1 and T(rows[0]["at"]) == T("2026-12-16T22:40:00Z") and rows[0]["start_moved_later"], rows)
    rows = study.decisions(study.observations(log([early, ("2026-12-16T22:40:00Z",),
           ("2026-12-17T02:00:00Z", "DraftKings", -140, 120, "2026-12-19T00:00Z"), ("2026-12-18T22:40:00Z",)]))[0],
           "2026-12-16", "2026-12-31")
    check("moved to another day: one row for each day", [r["day"] for r in rows] == ["2026-12-16", "2026-12-18"], rows)
    built = {(r["event_id"], r["day"]): {"at": r["at"], "chance": .5, "names_not_matched": [], "clubs_with_no_report": []} for r in rows}
    use, why = study.assemble(rows, built, {"401910129": .6}, [{"event_id": "401910129", "day": "2026-12-18"}])
    check("only the day it was played counts, and the other is said",
          [r["day"] for r in use] == ["2026-12-18"] and sum(why.values()) == 1, (use, why))


def test_reports():
    print("which injury report could have been read")
    at = T("2027-01-20T23:20:00Z")                                        # 6:20 PM Eastern
    names = [n for n, _ in reports.candidates(at)]
    check("the newest is 6:00, not 6:15", names[0] == "2027-01-20_06_00PM", names[0])
    check("the oldest is three hours back", names[-1] == "2027-01-20_03_30PM" and len(names) == 11, names)
    half, cut = T("2027-01-20T23:00:00Z"), at - reports.BUFFER
    check("ten minutes to the second is enough", reports.readable(at, half, half, cut))
    check("one second less is not", not reports.readable(at, half, half, cut + datetime.timedelta(seconds=1)))
    check("nor is a report printed later than its name", not reports.readable(at, half, cut + minute(1), half))
    check("nor one with no printed time", not reports.readable(at, half, None, half))
    ten = T("2027-01-20T23:10:00Z")                                       # 6:10: the 6:00 report's buffer ends to the second
    late = {"2027-01-20_06_00PM": {"printed": half, "uploaded": half + datetime.timedelta(seconds=4), "rows": []},
            "2027-01-20_05_45PM": {"printed": half - minute(15), "uploaded": half - minute(14), "rows": []}}
    check("a report uploaded four seconds after its time gets no allowance",
          reports.choose(ten, late.get)[0] == "2027-01-20_05_45PM", reports.choose(ten, late.get)[0])
    check("no readable report: none, not an old one", reports.choose(ten, {}.get) == (None, None))

    print("a file already on disk is asked again every time")
    words = '<page width="1" height="1">' + "".join('<word xMin="{}" yMin="1" xMax="1" yMax="1">{}</word>'.format(i, w)
                                                   for i, w in enumerate("Injury Report: 01/20/27 06:00 PM".split()))
    with tempfile.TemporaryDirectory() as folder:
        for name, stamp in (("2027-01-20_06_00PM", "2027-01-20T18:00:04-05:00"),):
            open(os.path.join(folder, name + ".pdf"), "wb").close()
            with open(os.path.join(folder, name + ".pdf.json"), "w") as out:
                json.dump({"uploaded": stamp}, out)
        kept, run = reports.Archive(folder), reports.subprocess.run
        kept.session = type("Offline", (), {"get": lambda *a, **k: type("R", (), {"status_code": 404})()})()
        reports.subprocess.run = lambda *a, **k: type("R", (), {"stdout": words})()
        try:
            check("chosen for a 6:20 price", reports.choose(at, kept.get)[0] == "2027-01-20_06_00PM")
            check("and then refused for a 6:10 one", reports.choose(ten, kept.get)[0] is None)
        finally:
            reports.subprocess.run = run

    print("the real 5:30 PM report of 2026-12-16")
    real = """289 38 Injury|355 38 Report:|438 38 12/16/26|539 38 05:30|602 38 PM|23.1 104.4 Game|52.9 104.4 Date|119.5 104.4 Game
149.4 104.4 Time|199.9 104.4 Matchup|264.2 104.4 Team|424.9 104.4 Player|456.8 104.4 Name|585.7 104.4 Current|624 104.4 Status
666 104.4 Reason|24.1 126.7 12/16/2026|120.5 126.7 07:00|145.7 126.7 (ET)|200.9 126.7 CLE@ORL|265.2 126.7 Cleveland
307.1 126.7 Cavaliers|425.9 126.7 Austin,|456.5 126.7 Zack|586.7 126.7 Out|667 126.7 G|675.6 126.7 League|425.9 177.8 Tomlin,
458.7 177.8 Nae&apos;Qwan|586.7 177.8 Out|667 170.8 Injury/Illness|667 184.8 Reaction|425.9 206.8 Udeh|450.1 206.8 Jr.,
464 206.8 Ernest|586.7 206.8 Out|425.9 236.9 Banchero,|469.4 236.9 Paolo|586.7 236.9 Out|667 229.9 Injury/Illness
200.9 404.2 GSW@IND|265.2 404.2 Golden|298 404.2 State|322 404.2 Warriors|425.9 404.2 Butler|453 404.2 III,|465.3 404.2 Jimmy
586.7 404.2 Out|425.9 476.4 Green,|455.7 476.4 Draymond|586.7 476.4 Questionable|265.2 236.9 Orlando|300.4 236.9 Magic"""
    text = "<page >" + "".join('<word xMin="{}" yMin="{}" xMax="0" yMax="0">{}</word>'.format(*w.split(" ", 2))
                               for w in re.split(r"[|\n]", real))
    got = reports.parse(text)
    check("printed 5:30 PM Eastern", got["printed"] == T("2026-12-16T22:30:00Z"), got["printed"])
    check("each man under his own club", got["rows"] == [
        ("12/16/2026", "CLE", "Austin, Zack", "Out"), ("12/16/2026", "CLE", "Tomlin, Nae'Qwan", "Out"),
        ("12/16/2026", "CLE", "Udeh Jr., Ernest", "Out"), ("12/16/2026", "ORL", "Banchero, Paolo", "Out"),
        ("12/16/2026", "GS", "Butler III, Jimmy", "Out"), ("12/16/2026", "GS", "Green, Draymond", "Questionable")], got["rows"])


def test_names():
    print("who a name is, from games already played")
    who = reports.Names([("2018-10-17", 2019, "MEM", 1, "Jaren Jackson Jr."), ("2018-10-17", 2019, "PHX", 2, "Josh Jackson"),
                         ("2020-01-05", 2020, "MEM", 2, "Josh Jackson"), ("2019-10-23", 2020, "MEM", 1, "Jaren Jackson Jr."),
                         ("2026-10-25", 2027, "BOS", 3, "Chris Cenac Jr."), ("2026-10-25", 2027, "HOU", 4, "KJ Martin"),
                         ("2026-10-25", 2027, "DAL", 5, "Jalen Williams"), ("2026-10-25", 2027, "OKC", 6, "Jalen Williams"),
                         ("2026-12-30", 2027, "UTAH", 7, "New Man")])
    find = who.find
    check("before Josh Jackson had played for Memphis he is still Josh", find(2020, "MEM", "Jackson, Josh", "2019-11-01") == 2)
    check("and Jaren is Jaren", find(2020, "MEM", "Jackson Jr., Jaren", "2019-11-01") == 1)
    check("a short first name at the club", find(2027, "BOS", "Cenac Jr., Christopher", "2026-11-04") == 3)
    check("a name on the fixed list", find(2027, "HOU", "Martin Jr., Kenyon", "2026-11-04") == 4)
    check("two men with one name: the club settles it", find(2027, "OKC", "Williams, Jalen", "2026-11-04") == 6)
    check("and at a third club nobody guesses", find(2027, "MIA", "Williams, Jalen", "2026-11-04") is None)
    check("a first game tomorrow says nothing today", find(2027, "UTAH", "Man, New", "2026-12-30") is None)
    check("and is known the day after", find(2027, "UTAH", "Man, New", "2026-12-31") == 7)


def made_up(rng, games, slope=0.0, kind="own", noise=.12, wobble=0.0):
    """Games whose close is a fair chance moved toward the model by `slope`. `wobble` is noise that is only
    in the starting price; `kind` says whether the model is its own guess or a rough copy of the market."""
    rows = []
    for i in range(games):
        fair = rng.gauss(0, .9)
        model = rng.gauss(0, .9) if kind == "own" else fair + rng.gauss(0, .4)
        price = fair + rng.gauss(0, wobble)
        close = fair + slope * (model - fair) + rng.gauss(0, noise)
        rows.append({"day": "d{:03d}".format(i // 7), "home": "H{}".format(i % 15), "away": "A{}".format(i % 14),
                     "price": study.expit(price), "model": study.expit(model), "close": study.expit(close),
                     "previous": study.expit(fair + rng.gauss(0, wobble))})
    return rows


def test_slope():
    print("the slope")
    rng = random.Random(5)
    rows = made_up(rng, 700, slope=.2)
    got = study.slope(rows, resamples=300)
    check("finds one that was put there", abs(got["b"] - .2) < .02 and got["low"] < .2 < got["high"], got)
    x, y = [study.columns(r) for r in rows], [study.logit(r["close"]) - study.logit(r["price"]) for r in rows]
    m, v = study.sums(rows)
    b = study.solve(m, v)
    left = [yy - sum(p * q for p, q in zip(b, xx)) for xx, yy in zip(x, y)]
    check("is least squares: nothing left over lines up with any column",
          all(near(sum(a[i] * e for a, e in zip(x, left)), 0, 1e-8) for i in range(3)))
    level = [study.logit(r["close"]) for r in rows]
    again = study.solve(m, [sum(a[i] * z for a, z in zip(x, level)) for i in range(3)])
    check("is the same number for the close itself as for close minus price", near(again[2], b[2], 1e-9), (again[2], b[2]))
    draw, days = random.Random(study.SEED), sorted({r["day"] for r in rows})
    slow = []
    for _ in range(300):
        slow.append(study.solve(*study.sums([r for d in [days[draw.randrange(len(days))] for _ in days]
                                             for r in rows if r["day"] == d]))[2])
    check("its range is whole days drawn again and refitted, done the slow way",
          near(study.percentile(sorted(slow), .025), got["low"], 1e-9) and near(study.percentile(sorted(slow), .975), got["high"], 1e-9))

    print("noise in the starting price is on both sides of a plain slope")
    rows = made_up(rng, 3000, wobble=.5)
    plain, main = study.plain_slope(rows, 200), study.slope(rows, resamples=200)
    check("a model that knows nothing gets a clearly positive plain slope", plain["low"] > .1, plain)
    check("and nothing from the registered one", main["low"] < 0 < main["high"] and abs(main["b"]) < .03, main)
    rows = made_up(rng, 3000, wobble=.5, kind="copy")
    main, control = study.slope(rows, resamples=200), study.slope(rows, True, 200)
    check("a rough copy of the market can still look useful", main["low"] > 0, main)
    check("the earlier price takes much of that away, which is what it is for", control["b"] < .8 * main["b"], (main, control))


def test_verdict():
    print("each finding at its edge")
    span = lambda low, high, b=None: {"b": (low + high) / 2 if b is None else b, "low": low, "high": high}
    say = lambda main, control=None, games=300, share=.95, ok=True: study.verdict(main, control or main, games, share, ok)[0]
    check("whole range above 0.10", say(span(.101, .2)) == study.MEANINGFUL_MOVEMENT)
    check("a range that touches it is not", say(span(.10, .2)) == study.INCONCLUSIVE)
    check("above 0 and below 0.10", say(span(.001, .099)) == study.TOO_SMALL)
    check("below 0.10 with 0 inside", say(span(-.05, .099)) == study.AGAINST)
    check("a range up to 0.10 excludes nothing", say(span(-.05, .10)) == study.INCONCLUSIVE)
    check("wholly below 0 is against, not something else", say(span(-.2, -.1)) == study.AGAINST)
    check("0 and 0.10 both inside", say(span(-.01, .15)) == study.INCONCLUSIVE)
    check("above 0, size open", say(span(.02, .15)) == study.INCONCLUSIVE)
    check("meaningful, but not beside the earlier price", say(span(.12, .3), span(-.01, .3)) == study.INCONCLUSIVE)
    check("nor when that takes it under 0.10", say(span(.12, .3), span(.01, .15, .08)) == study.INCONCLUSIVE)
    check("small, but not beside the earlier price", say(span(.01, .09), span(-.01, .09)) == study.AGAINST)
    check("no control: nothing positive", study.verdict(span(.12, .3), None, 300, .95)[0] == study.INCONCLUSIVE)
    check("no control: still able to say no", study.verdict(span(-.05, .05), None, 300, .95)[0] == study.AGAINST)
    for name, more in (("299 games", {"games": 299}), ("under 90% of games", {"share": .899}), ("forecasts not reproduced", {"ok": False})):
        check(name + " is incomplete whatever the slope", say(span(.2, .3), **more) == study.INCOMPLETE)
    check("300 games and 90% are enough", say(span(.2, .3), games=300, share=.9) == study.MEANINGFUL_MOVEMENT)


def test_count():
    print("every game played is in the count")
    row = {"event_id": "1", "day": "d", "home": "A", "away": "B", "why_not": None, "at": "t", "price": .5, "previous": .5}
    built = {"at": "t", "chance": .6, "names_not_matched": [], "clubs_with_no_report": []}
    played = [{"event_id": str(i), "day": "d"} for i in range(1, 6)]
    rows = [row, dict(row, event_id="2", why_not="no capture in the window"), dict(row, event_id="3"), dict(row, event_id="4")]
    use, why = study.assemble(rows, {("1", "d"): built, ("3", "d"): {"at": "t", "why_not": "no report"}, ("4", "d"): built}, {"1": .5}, played)
    check("one usable, and each other left out for its own reason", len(use) == 1 and sorted(why.values()) == [1, 1, 1, 1], why)
    try:
        study.assemble([row], {("1", "d"): dict(built, at="later")}, {"1": .5}, played)
        check("a forecast made for another price is refused", False)
    except ValueError:
        check("a forecast made for another price is refused", True)
    item = lambda name, home, away: {"provider": {"name": name}, "homeTeamOdds": {"close": {"moneyLine": {"american": home}}},
                                     "awayTeamOdds": {"close": {"moneyLine": {"american": away}}}}
    feed = {"1": {"items": [item("DraftKings - Live Odds", "-900", "+600"), item("Draft Kings", "EVEN", "-120")]},
            "2": {"items": [item("ESPN BET", "-110", "-110")]}, "3": None, "4": {"items": [item("DraftKings", "OFF", "-120")]}}
    got = study.closing_prices(feed, feed.get)
    check("only DraftKings' own two-sided close, never a stand-in", set(got) == {"1"} and near(got["1"], .5 / (.5 + 120 / 220)), got)


def season(late=334, drop=(), first="2027-01-10"):
    """A whole made-up season as ESPN lists it: 82 rounds of 15, everybody once a round. The last `late` games
    are on or after `first`. `drop` leaves out games by their place in the season."""
    clubs, out = ["C{:02d}".format(i) for i in range(30)], []
    begin, early = datetime.date(2026, 10, 20), study.SEASON_GAMES - late
    for r in range(82):
        ring = clubs[1:][r % 29:] + clubs[1:][:r % 29]
        pairs = [(clubs[0], ring[0])] + [(ring[i], ring[29 - i]) for i in range(1, 15)]
        for home, away in pairs:
            n = len(out)
            day = begin + datetime.timedelta(n // 15) if n < early else \
                datetime.date.fromisoformat(first) + datetime.timedelta((n - early) // 15)
            out.append({"id": str(n), "date": "{}T23:30Z".format(day), "season": {"type": 2, "year": 2027},
                        "competitions": [{"type": {"id": "1"}, "status": {"type": {"completed": True}},
                                          "competitors": [{"homeAway": "home", "team": {"abbreviation": home}},
                                                          {"homeAway": "away", "team": {"abbreviation": away}}]}]})
    return [e for i, e in enumerate(out) if i not in drop]


def judged(events, usable, slope=.2, previous=None, box=None):
    """The judge's own path from a schedule to a finding, with `usable` complete games among those played.
    `previous` is how many of them have an earlier price (all, unless said)."""
    first, last = "2027-01-10", "2027-04-30"
    made, late = made_up(random.Random(11), usable, slope=slope, wobble=.05), season()[-334:]
    rows, forecasts, closes = [], {}, {}
    for i, (event, m) in enumerate(zip(late, made)):
        day = study.eastern_day(T(event["date"]))
        at = "{}T21:00:00+00:00".format(event["date"][:10])
        rows.append({"event_id": event["id"], "day": day, "home": m["home"], "away": m["away"], "why_not": None, "at": at,
                     "start": T(event["date"]).isoformat(), "price": m["price"], "start_moved_later": False,
                     "previous": m["previous"] if previous is None or i < previous else None})
        forecasts[event["id"], day] = {"at": at, "chance": m["model"], "names_not_matched": [], "clubs_with_no_report": []}
        closes[event["id"]] = m["close"]
    count = study.count_played(events, first, last, box)
    good, why = study.assemble(rows, forecasts, closes, count["played"])
    return quick_report(good, why, count) + (count,)


def quick_report(rows, why, count):
    """study.report with 200 resamples in place of 10,000: enough for findings this far from an edge."""
    whole = study.slope
    study.slope = lambda rows, previous=False: whole(rows, previous, 200)
    try:
        return study.report(rows, why, count, True)
    finally:
        study.slope = whole


def test_denominator():
    print("games played come from the schedule, not from what a forecast needs")
    whole = season()
    count = study.count_played(whole, "2027-01-10", "2027-04-30")
    check("a whole season: 334 in the period, none absent, no problem",
          (len(count["played"]), count["absent"], count["problems"]) == (334, 0, []), count["problems"])
    finding, text, count = judged(whole, 300)
    check("300 usable of 334 played is 89.8%: incomplete", finding == study.INCOMPLETE and "89.8%" in text, text[:200])
    ids = [e["id"] for e in whole[-34:]]
    box = {e["id"]: study.eastern_day(T(e["date"])) for e in whole if e["id"] not in ids}
    again, text, count = judged(whole, 300, box=box)
    check("the box-score files losing those 34 changes nothing", again == study.INCOMPLETE and len(count["played"]) == 334, text[:200])
    check("  and says how many they lack", "not in the box-score files: 34" in text, text)
    finding, text, count = judged(season(drop=range(1196, 1230)), 300)
    check("the SCHEDULE losing them: each is counted as played and missed, and nothing is worked out",
          finding == study.INCOMPLETE and count["absent"] == 34 and "No slope was worked out" in text and "b, the" not in text, text[:300])
    finding, text, _ = judged(whole, 301)
    check("301 of 334 is 90.1%: a finding", finding == study.MEANINGFUL_MOVEMENT, text[:200])
    played = [{"event_id": str(i), "day": "d"} for i in range(340)]
    say = lambda usable, absent: study.unverified({"problems": [], "played": played[:340 - absent], "absent": absent}, usable)
    check("absent games: 306 of 340 is exactly 90% and enough, 305 is not", say(306, 10) is None and say(305, 10) is not None)
    edge = lambda usable: study.verdict({"b": .2, "low": .15, "high": .3}, {"b": .2, "low": .15, "high": .3}, usable, usable / 340)[0]
    check("the same edge in the verdict", (edge(306), edge(305)) == (study.MEANINGFUL_MOVEMENT, study.INCOMPLETE))
    strong = {"b": .2, "low": .15, "high": .3}
    check("a count that is not verified is incomplete whatever the slope",
          study.verdict(strong, strong, 900, None)[0] == study.INCOMPLETE)

    print("a schedule that cannot be trusted")
    count = lambda events, **more: study.count_played(events, "2027-01-10", "2027-04-30", **more)
    copy = lambda e, **more: dict(json.loads(json.dumps(e)), **more)
    moved = whole + [copy(whole[-1], date="2027-03-29T23:30Z")]
    check("one game on two days is a problem", "listed twice" in " ".join(count(moved)["problems"]))
    check("the same row twice is not, and counts once", not count(whole + [whole[-1]])["problems"] and len(count(whole + [whole[-1]])["played"]) == 334)
    for name, broken in (("no clubs", {"competitions": [dict(whole[-1]["competitions"][0], competitors=[])]}), ("no date", {"date": None}),
                         ("no word on whether it finished", {"competitions": [dict(whole[-1]["competitions"][0], status={})]}),
                         ("no season", {"season": {}})):
        got = count(whole[:-1] + [copy(whole[-1], **broken)])
        check("an event with {} is a problem, not a game fewer".format(name), "could not be read" in " ".join(got["problems"]), got["problems"])
        check("  and stops a finding", judged(whole[:-1] + [copy(whole[-1], **broken)], 330)[0] == study.INCOMPLETE)
    check("an 83rd game for a club is a problem", "more games than" in " ".join(count(whole + [copy(whole[-1], id="x")])["problems"]))
    shell = copy(whole[-1], id="shell")
    shell["competitions"][0]["status"]["type"]["completed"] = False
    check("a postponed game's shell is not a game", (len(count(whole + [shell])["played"]), count(whole + [shell])["problems"]) == (334, []))
    got = count(whole, box_days={whole[-1]["id"]: "2027-01-02"})
    check("the box-score files putting a game before the start does not shorten the count", len(got["played"]) == 334, got["notes"])
    late = whole[study.SEASON_GAMES - 335]
    check("  and putting one after it lengthens it", len(count(whole, box_days={late["id"]: "2027-01-10"})["played"]) == 335)
    got = count(whole, box_days={"stranger": "2027-02-01"})
    check("a game only the box-score files have is named and not counted", len(got["played"]) == 334 and "stranger" in " ".join(got["notes"]))
    check("a club's first five games are not in it", len(study.count_played(whole, "2026-10-20", "2027-04-30")["played"]) == 1230 - 5 * 15)

    print("the project's own rule, on real events")
    for name, year, want in (("nba_games_fixture.json", 2026, ["401809837", "401810002"]), ("nba_games_fixture.json", 2027, ["401909881", "401909882"]),
                             ("nba_postponed_fixture.json", 2026, ["401810547", "401850920"])):
        with open(os.path.join(_ROOT, "tools", "verify", name), encoding="utf-8") as handle:
            events = [e for k, e in json.load(handle).items() if k[0] != "_"]
        kept, study.MIN_PRIOR_GAMES = study.MIN_PRIOR_GAMES, 0
        try:
            got = study.count_played(events, "2025-10-01", "2027-06-30", whole=False, season=year)
        finally:
            study.MIN_PRIOR_GAMES = kept
        check("{} {}: no Cup final, All-Star game, preseason or postponed shell".format(name, year),
              (sorted(g["event_id"] for g in got["played"]), got["problems"]) == (want, []), got)

    print("fetching it")
    asked = []
    got = study.season_events(get=lambda month: asked.append(month) or {"events": [{"id": month}]})
    check("October to June, a month at a time", asked == ["202610", "202611", "202612"] + ["2027{:02d}".format(m) for m in range(1, 7)] and len(got) == 9, asked)
    for name, bad in (("no answer", None), ("an answer with no list", {}), ("a full page", {"events": [{}] * 500})):
        try:
            study.season_events(get=lambda month: bad if month == "202702" else {"events": []})
            check(name + " for one month stops it", False)
        except RuntimeError:
            check(name + " for one month stops it", True)


def test_control_coverage():
    print("the control needs an earlier price for 90% of usable games")
    whole = season()
    for usable, enough in ((310, 279), (330, 297)):
        finding, text, _ = judged(whole, usable, previous=enough)
        check("{} of {} is exactly 90%: it runs".format(enough, usable), finding == study.MEANINGFUL_MOVEMENT and "({} of {} usable".format(enough, usable) in text, text[:300])
        finding, text, _ = judged(whole, usable, previous=enough - 1)
        check("{} of {}: it does not, and nothing positive is claimed".format(enough - 1, usable),
              finding == study.INCONCLUSIVE and "could not be run" in text and "have one): not available" in text, text[:300])
    rows = made_up(random.Random(11), 300, slope=.2, wobble=.05)
    for r in rows:
        r.update(start="2027-01-11T00:00:00Z", at="2027-01-10T22:30:00Z", start_moved_later=False, unmatched=0, no_report=0)
    count = {"played": [{"event_id": str(i), "day": "d"} for i in range(300)], "absent": 0, "problems": [], "notes": []}
    say = lambda n: quick_report([dict(r, previous=r["previous"] if i < n else None) for i, r in enumerate(rows)], {}, count)[0]
    check("the reviewer's own case: 270, 271 and 300 of 300 agree", {say(270), say(271), say(300)} == {study.MEANINGFUL_MOVEMENT})
    check("  and 269 cannot be positive", say(269) == study.INCONCLUSIVE)
    finding, text, _ = judged(whole, 310, slope=0.0, previous=0)
    check("no control at all: a model that moves nothing is still evidence against", finding == study.AGAINST, text[:200])
    span = {"b": .05, "low": .02, "high": .08}
    got = study.verdict(span, None, 300, 1.0)
    check("small and above 0 without a control: against, never 'positive', and it says why", got[0] == study.AGAINST and "could not be run" in got[1], got)


def test_refusals():
    print("not early, and not with other files")
    check("the start is the day after the merge, on the Eastern calendar",
          study.first_full_day(T("2027-01-06T04:30:00Z")) == "2027-01-06" and study.first_full_day(T("2027-01-06T05:30:00Z")) == "2027-01-07")
    here = os.path.abspath(__file__)
    check("not on April 30", "2027-05-01" in (study.why_not_yet("2027-04-30", here, True) or ""))
    check("not before the other plan's answer is on file", "incremental-value" in (study.why_not_yet("2027-05-01", None, True) or ""))
    check("nor with a file that is not there", study.why_not_yet("2027-05-01", here + ".no", True) is not None)
    check("from May 1 with it", study.why_not_yet("2027-05-01", here, True) is None)
    kept, reading = (study.merged_commit, study.unchanged_since, study.observations), study.observations
    said = io.StringIO()
    try:
        study.observations = lambda *a, **k: (_ for _ in ()).throw(AssertionError("prices were read"))
        study.merged_commit = lambda: ("abc", T("2027-01-06T15:00:00Z"))
        study.unchanged_since = lambda c: []
        with contextlib.redirect_stdout(said):
            early = study.main(["--decisions", os.devnull], today="2027-04-30"), study.main(["--read", "--hint-answer", here], today="2027-04-30")
            study.unchanged_since = lambda c: ["model.py"]
            edited = study.main(["--decisions", os.devnull], today="2027-05-02")
            study.unchanged_since = lambda c: ["study.py"]
            judge = study.main(["--decisions", os.devnull, "--repair", "PR 999"], today="2027-05-02")
            study.merged_commit = lambda: (None, None)
            unmerged = study.main(["--decisions", os.devnull], today="2027-05-02")
        check("early: exit 3 before a price is opened", early == (3, 3), early)
        check("a changed file: exit 3", edited == 3)
        check("the judge itself can never be repaired", judge == 3)
        check("before the merge there is no study", unmerged == 3)
    finally:
        study.merged_commit, study.unchanged_since, study.observations = kept

    print("a schedule that is not whole stops the reading before a closing price or a slope")
    names = ("merged_commit", "unchanged_since", "season_events", "closing_prices", "slope", "PRICES")
    kept = {n: getattr(study, n) for n in names}
    never = lambda *a, **k: (_ for _ in ()).throw(AssertionError("went on"))
    said = io.StringIO()
    with tempfile.TemporaryDirectory() as folder:
        built = os.path.join(folder, "f.json")
        with open(built, "w") as out:
            json.dump({"first": "2027-01-06", "last": study.SEASON_ENDS, "frozen": study.fingerprints(), "rows": [], "box_days": {}, "reference_ok": True}, out)
        try:
            study.merged_commit, study.unchanged_since = lambda: ("abc", T("2027-01-05T15:00:00Z")), lambda c: []
            study.closing_prices = study.slope = never
            study.PRICES = built                  # opened and never read: a test does not touch data/
            study.observations = lambda *a, **k: ({}, 0)
            read = lambda: study.main(["--read", "--hint-answer", here, "--forecasts", built], today="2027-05-02")
            with contextlib.redirect_stdout(said):
                study.season_events = lambda last=None: (_ for _ in ()).throw(RuntimeError("February did not come"))
                failed = read()
                study.season_events = lambda last=None: season()[:-1] + [{"id": "bad", "season": {"type": 2, "year": 2027}}]
                unreadable = read()
            check("a month that failed: exit 3", failed == 3 and "February did not come" in said.getvalue(), said.getvalue())
            check("an event nobody can read: exit 3", unreadable == 3 and "could not be read" in said.getvalue(), said.getvalue())
        finally:
            for n in names:
                setattr(study, n, kept[n])
            study.observations = reading

    print("what a new environment is told to install")
    with open(os.path.join(_ROOT, "tools", "nba_movement", "requirements.txt"), encoding="utf-8") as handle:
        listed = {re.split(r"[=<>]", line)[0].strip() for line in handle if line.strip() and line[0] != "#"}
    used = set()
    for name in ("model.py", "study.py", "reports.py", "power.py"):
        with open(os.path.join(_ROOT, "tools", "nba_movement", name), encoding="utf-8") as handle:
            used |= set(re.findall(r"^\s*(?:import|from) (numpy|pandas|scipy|requests|pyarrow|yaml)\b", handle.read(), re.M))
    check("every package the study imports is in its own list", used <= listed and "requests" in used, (used, listed))

    print("the files are the ones the plan names")
    with open(os.path.join(_ROOT, study.PLAN), encoding="utf-8") as handle:
        plan = handle.read()
    for name, mark in study.fingerprints().items():
        check(name + " has the fingerprint in the plan", "`{}` | `{}`".format(name, mark) in plan, mark)
    folder = os.path.join(_ROOT, "tools", "nba_movement")
    with open(os.path.join(folder, "model.py"), encoding="utf-8") as handle:
        code = handle.read()
    compile(code, "model.py", "exec")
    body = code[code.index("def main("):]
    check("the forecasts ask the same question before anything is built", body.index("why_not_yet") < body.index("Rebuild("))
    kept = json.load(open(os.path.join(folder, "reference.json"), encoding="utf-8"))["games"]
    check("356 reference forecasts, none after December 21", len(kept) == 356 and max(g["day"] for g in kept.values()) == "2026-12-21")
    check("with no price and no result among them", {k for g in kept.values() for k in g} == {"day", "home", "away", "report", "chance"})
    everything = "".join(open(os.path.join(folder, f), encoding="utf-8").read() for f in os.listdir(folder) if f.endswith(".py"))
    check("nothing opens another study's records or the paid price feed",
          not re.search(r"the-odds-api|ODDS_API_KEY|forward-test-data|data/decisions|incremental_value|signal_report|insights\.games", everything))


def main():
    for test in (test_window, test_decision, test_reports, test_names, test_slope, test_verdict, test_count,
                 test_denominator, test_control_coverage, test_refusals):
        test()
    print("\n{pass} passed, {fail} failed".format(**checks))
    return 1 if checks["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
