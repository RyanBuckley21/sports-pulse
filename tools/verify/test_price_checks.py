"""Regression tests for the later price checks (price_checks.py) and the recorder's
reading of them.

Run: python3 -m tools.verify.test_price_checks   (from the repo root)

WHY THIS IS PINNED. A mistake here spends the owner's credits, or loses a bet nobody can
get back, while every run stays green:

  1. OFF MEANS OFF, and on means only at noon and 6 PM Eastern, summer and winter, and
     only while the registered study runs.
  2. A CREDIT IS SPENT ONLY WHERE A BET COULD COME OF IT.
  3. THE RESERVE, THEN THE MORNINGS, THEN THE SCHEDULE, THEN THE OWNER'S BUTTON.
  4. NOBODY BUYS THE SAME PRICES TWICE, and what one sport's failure cost is not lost.
  5. THE MORNING'S FILE IS NOT TOUCHED: the forward test reads it from `main`.
  6. THE KEY NEVER REACHES THE PAGE, and only the owner can press the button.
  7. EVERY CHECK THAT REACHES THE PAGE IS READ BY THE RECORDER, a BET between two
     NO BETs is kept and counted once, and a check whose page was lost is said to be.
  8. HOW LONG A PRICE LASTED is measured free, and ends when it is worse.

The day is the real Sunday of 2026-12-20 (tools/verify/price_day.py, which says what is
recorded and what is changed). No request is made and nothing under data/ is read.

SABOTAGE: see tools/verify/README.md, "The later price checks".
"""

import contextlib
import copy
import datetime
import glob
import io
import json
import os
import re
import tempfile

import yaml

import decision_log as dl
import line_shop
import price_checks as pc
import workflow_clock
from tools.verify.price_day import CAUGHT, GAME, LAG, OFF, OKC, ON, UTC, Day, Feed, at, begun, board, page, stamp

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


def text(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as fh:
        return fh.read()


def workflow(name):
    return yaml.safe_load(text(".github", "workflows", name))


STUDY = begun()
Y2027 = begun("2027-06-01", "2027-06-30")
DAY = datetime.timedelta(days=1)

# ------------------------------------------------------------ 1. when one is due
ok("as shipped, the later checks are off", pc.settings(OFF) == {"active": False, "windows": {"noon": 12, "evening": 18}})
ok("  off, neither a scheduled check nor the owner's is due", all("switched off" in pc.due(t, at(12, 3), OFF, [], STUDY)[1] for t in ("schedule", "manual")))
ok("  only the word true switches them on", not pc.settings({"line_shop": {"extra_checks": {"active": "yes"}}})["active"] and not pc.settings({})["active"])
ok("on, and with no registered study, nothing is bought", "not registered" in pc.due("schedule", at(12, 3), ON, [], [])[1])
ok("  nor before its first day", "begins on 2026-12-20" in pc.due("schedule", at(12, 3, day=19), ON, [], STUDY)[1])
ok("  scheduled checks stop by themselves after its last day, and the owner's do not",
   "ended on 2027-01-18" in pc.due("schedule", at(12, 3) + 30 * DAY, ON, [], STUDY)[1] and pc.due("manual", at(15) + 30 * DAY, ON, [], STUDY) == ("manual", None))
ok("a window opens on the hour and closes an hour later",
   [pc.window_now(at(*t), ON) for t in ((11, 59), (12, 0), (12, 59), (13, 0), (17, 59), (18, 0), (18, 59), (19, 0), (5, 0))]
   == [None, "noon", "noon", None, None, "evening", "evening", None, None])

CRONS = [e["cron"] for e in workflow("check-prices.yml")[True]["schedule"]]


def opened(day, config=ON):
    """What each cron line finds open on that UTC date, run three minutes late."""
    found = []
    for line in CRONS:
        cron = workflow_clock.Cron(line)
        for minute in range(1440):
            t = day + datetime.timedelta(minutes=minute)
            if cron.matches(t):
                found.append(pc.window_now(t + datetime.timedelta(minutes=3), config))
    return sorted(f for f in found if f)


ok("the cron lines open each window once a day, in winter and in summer",
   all(opened(datetime.datetime(*d, tzinfo=UTC)) == ["evening", "noon"] for d in ((2026, 12, 23), (2027, 6, 15), (2027, 3, 13), (2027, 3, 14), (2027, 11, 7), (2027, 11, 8))), CRONS)
ok("the clock drives the scheduled file, and never the owner's button, the shared job or the follower",
   "check-prices.yml" in workflow_clock.driven_workflows() and not {"check-prices-now.yml", "price-check.yml", "follow-bets.yml"} & set(workflow_clock.driven_workflows()))
slot = datetime.datetime(2026, 12, 23, 17, tzinfo=UTC)
ran = {"created_at": "2026-12-23T17:01:00Z", "conclusion": "skipped"}
ok("a run that skipped itself (a person started the scheduled file) does not stand for the noon check",
   workflow_clock.owed([workflow_clock.Cron("0 17 * * *")], [ran], slot + datetime.timedelta(minutes=5)) == slot
   and workflow_clock.owed([workflow_clock.Cron("0 17 * * *")], [dict(ran, conclusion="success")], slot + datetime.timedelta(minutes=5)) is None)

# ---------------------------------------------- 2. only where a bet could come of it
noon, evening = at(12, 3), at(18, 3)
D = board(noon)
ok("a sport with a game still to start today is bought", pc.eligible(D, "nba", noon, "schedule")[0] and pc.eligible(D, "nfl", noon, "schedule")[0])
ok("  one whose next game is another day is not", pc.eligible(D, "cfb", noon, "schedule") == (None, "no game left today"))


def bowl(when):
    """College's next game is Monday 2:30 PM at -500. Its price is put in range here."""
    data = board(when)
    for leg in data["insights"]["bets"]["legs"]:
        if leg["sport"] == "cfb":
            leg["american"] = -180 if leg["at_home"] else 150
    return pc.eligible(data, "cfb", when, "manual")


ok("  asked for by the owner, any time in the next 24 hours will do, and no later",
   bowl(at(20)) == (line_shop._instant("2026-12-21T19:30:00Z"), None) and bowl(at(14)) == (None, "no game left in the next 24 hours"))
near = board(at(18, 51))
ok("  a game about to start is too late to act on: ten minutes", pc.eligible(near, "nba", at(18, 51), "schedule")[0] is None and pc.eligible(board(at(18, 49)), "nba", at(18, 49), "schedule")[0])


def changed(edit):
    data = board(noon)
    for leg in data["insights"]["bets"]["legs"]:
        if leg["sport"] == "nba":
            edit(leg)
    return pc.eligible(data, "nba", noon, "schedule")


ok("  with every price outside -250 to +100 there is no bet to find", changed(lambda l: l.update(american=-400 if l["at_home"] else 320))[1].startswith("no price from -250 to +100"))
ok("  and with no current DraftKings price nothing could be confirmed", "no current DraftKings price" in changed(lambda l: l.update(price_captured_at=stamp(noon - datetime.timedelta(minutes=16))))[1])
day = Day(STUDY)
day.check(at(5, 5))
got = day.check(noon)
ok("noon buys the two leagues with a game left and passes over college, soonest game first", got.asked == ["americanfootball_nfl", "basketball_nba"], got.asked)
ok("  and says why on the record", [(r["sport"], r["skipped"], r["credits_used"]) for r in day.extra if r.get("skipped")] == [("cfb", "no game left today", 0)])
empty = Day(STUDY)
none = empty.check(at(18, 3, day=22))
ok("with nothing left to buy even the balance is not asked for", none.asked == [] and none.balances == 0, none.balances)

# --------------------------------------------------------------------- 3. the credits
first = datetime.datetime(2027, 1, 1, 10, 30, tzinfo=UTC)      # 5:30 AM, nothing bought yet
JAN = begun("2027-01-01", "2027-01-30")
money = pc.budget(500, first, ON, [], [], JAN)
ok("on the 1st: 31 mornings and 30 days of two later checks, three sports each, are set aside before the owner's",
   money == {"left": 500, "reserve": 150, "mornings": 93, "scheduled": 93 + 180, "through": "2027-01-31", "spare": 500 - 150 - 273}, money)
ok("  switched off, only the mornings are", pc.budget(500, first, OFF, [], [], JAN)["scheduled"] == 93)
half = pc.budget(300, datetime.datetime(2027, 1, 16, 20, tzinfo=UTC), ON, [{"type": "run", "sport": s, "capture_date": "2027-01-16"} for s in ("nba", "nfl", "cfb")], [], JAN)
ok("  it is worked out again each time: at 3 PM on the 16th this morning and noon are gone and 6 PM is not",
   half["mornings"] == 45 and half["scheduled"] == 45 + 3 + 14 * 6, half)
late = pc.budget(300, datetime.datetime(2027, 1, 30, 20, tzinfo=UTC), ON, [], [], begun("2027-01-10", "2027-02-08"))
ok("  near the end of the month a week is held back all the same: nobody publishes the day the credits return",
   late["through"] == "2027-02-05" and late["mornings"] == 21, late)
ok("  an evening already recorded is not counted twice", pc.budget(300, at(18, 30), ON, [], [], STUDY)["scheduled"] - pc.budget(300, at(18, 30), ON, [], [
    {"type": "run", "trigger": "schedule", "window": "evening", "sport": s, "capture_date": "2026-12-20"} for s in ("nba", "nfl", "cfb")], STUDY)["scheduled"] == 3)
cost = pc.budget(0, at(11), ON, [], [], STUDY)["scheduled"]


def ask(left, when=None, **feed):
    client = Feed(when or at(11), left=left, **feed)
    return client, pc.check(board(when or at(11)), "manual", "manual", client, ON, when or at(11), [], [], STUDY)


client, (rows, notes, errors) = ask(150 + cost + 1)
ok("the owner's check is refused whole when it would eat into a scheduled one, and says the numbers",
   client.asked == [] and rows == [] and "{} promised to scheduled checks".format(cost) in notes[-1] and "leave 1, and this check needs 2" in notes[-1] and not errors, notes)
client, (rows, notes, errors) = ask(150 + cost + 2)
ok("  and made when exactly enough is spare", len(client.asked) == 2 and sum(r.get("credits_used") or 0 for r in rows) == 2, notes)
mornings = pc.budget(0, noon, ON, [], [], STUDY)["mornings"]


def scheduled(left, **feed):
    client = Feed(noon, left=left, **feed)
    return client, pc.check(board(noon), "schedule", "noon", client, ON, noon, [], [], STUDY)


client, (rows, notes, _) = scheduled(150 + mornings + 1)
ok("a scheduled check gives way to the mornings still to come: one credit free buys one sport, the soonest",
   client.asked == ["americanfootball_nfl"] and "promised to the mornings" in next(r["skipped"] for r in rows if r["sport"] == "nba"), notes)
client, (rows, notes, _) = scheduled(150)
ok("  at the reserve nothing is bought", client.asked == [])
client, (rows, notes, errors) = scheduled(None)
ok("  a balance that cannot be read buys nothing, and is an error", client.asked == [] and errors and not [r for r in rows if r["sport"] in ("nba", "nfl")])


class Down(Feed):
    def credits_left(self):
        raise IOError("502 from the provider")


client = Down(noon)
rows, notes, errors = pc.check(board(noon), "schedule", "noon", client, ON, noon, [], [], STUDY)
ok("  nor does a provider that does not answer, and why college was passed over is still kept",
   client.asked == [] and errors == ["the balance could not be read"] and [r["sport"] for r in rows] == ["cfb"] and any("502" in n for n in notes), (rows, notes, errors))
low = copy.deepcopy(ON)
low["line_shop"]["reserve_credits"] = 429
client = Feed(noon, left=430)
pc.check(board(noon), "schedule", "noon", client, low, noon, [{"type": "run", "sport": s, "capture_date": str(pc._day(noon) + n * DAY)} for s in ("nba", "nfl", "cfb") for n in range(40)], [], STUDY)
ok("  and one that reaches the reserve halfway stops there", client.asked == ["americanfootball_nfl"], client.asked)


class Shared(Feed):
    """The same key used elsewhere at the same minute: the balance falls to 150 by itself."""

    def odds(self, sport_key, books):
        events, used, _ = super().odds(sport_key, books)
        return events, used, 150


client = Shared(noon)
pc.check(board(noon), "schedule", "noon", client, ON, noon, [], [], STUDY)
ok("  by the provider's own count, not by ours", client.asked == ["americanfootball_nfl"], client.asked)
ok("the balance is read before every purchase, never assumed", Feed(noon).balances == 0 and ask(430)[0].balances == 1)

# ----------------------------------------------------------- 4. never twice, never lost
again = day.check(at(12, 40))
ok("noon again, forty minutes later: nothing is asked for", again.asked == [] and again.balances == 0 and "already recorded" in day.notes[0], day.notes)
tap = Day(STUDY)
tap.check(at(10, 0), trigger="manual")
two = tap.check(at(10, 4), trigger="manual")
ok("a second tap within a quarter of an hour buys nothing", two.asked == [] and "4 minutes ago and are still good" in " ".join(tap.notes), tap.notes)
ok("  and leaves no row, so taps alone never fill the record", len([r for r in tap.extra if r["type"] == "run"]) == 2)
ok("  after it, one does", tap.check(at(10, 16), trigger="manual").asked != [])
ok("a tap beside a scheduled check waits for that one", [bool(pc.due("manual", at(*t), ON, [], STUDY)[0]) for t in ((11, 54), (11, 55), (12, 3), (12, 10), (17, 58), (18, 9), (18, 10))]
   == [True, False, False, True, False, False, True])
ok("  unless that one is already in", pc.due("manual", at(12, 6), ON, [{"type": "run", "trigger": "schedule", "window": "noon", "sport": s, "capture_date": "2026-12-20"} for s in ("nba", "nfl", "cfb")], STUDY)[0] == "manual")
part = Day(STUDY)
part.check(at(5, 5))
client, rows0 = Feed(noon, fail=("nfl",)), None
rows0, notes, errors = pc.check(board(noon), "schedule", "noon", client, ON, noon, part.morning, [], STUDY)
ok("one league's failure keeps the other's prices and is an error", errors == ["NFL: OSError: 503 from the provider"] and {r["sport"] for r in rows0 if r["type"] == "snapshot"} == {"nba"}, errors)
ok("  and that league is still owed: a second run in the window buys it alone",
   pc.due("schedule", at(12, 20), ON, rows0, STUDY)[0] == "noon" and (lambda c: (pc.check(board(at(12, 20)), "schedule", "noon", c, ON, at(12, 20), part.morning, rows0, STUDY), c.asked)[1])(Feed(at(12, 20))) == ["americanfootball_nfl"])
free = Feed(at(11), empty=("nba", "nfl"))
rows1, _, _ = pc.check(board(at(11)), "manual", "manual", free, ON, at(11), [], [], STUDY)
ok("an answer with no games costs nothing, and does not count as prices still good", [r["credits_used"] for r in rows1] == [0, 0] and pc._still_good("nba", at(11, 1), rows1) is None)
job = workflow("price-check.yml")["jobs"]["check"]
ok("runs queue, whoever started them, and each reads what the last one committed",
   job["concurrency"] == {"group": "price-check", "cancel-in-progress": False} and job["steps"][0]["with"] == {"ref": "main"}, job["concurrency"])

# --------------------------------------------------------- 5. the morning's file, alone
ok("the later checks have a file of their own", pc.LOG_PATH.endswith("data/price_checks.jsonl") and pc.LOG_PATH != line_shop.LOG_PATH)
readers = {os.path.relpath(p, REPO) for p in glob.glob(os.path.join(REPO, "**", "*.py"), recursive=True)
           if re.search(r"price_checks\.(for_page|load|page)\(|price_checks\.jsonl", open(p, encoding="utf-8").read())}
ok("  read by the page's build and by the study, and by no model, record or experiment",
   readers <= {"price_checks.py", "generate_insights.py", "line_shop.py", "price_study.py", "tools/verify/test_price_checks.py", "tools/verify/test_price_study.py", "tools/verify/price_day.py"}, readers)
src = text("line_shop.py")
ok("  line_shop reads it only to publish", src.count("price_checks.for_page(") == src[src.index("    if args.publish:"):src.index("    if args.settle:")].count("price_checks.for_page(") == 1
   and len(re.findall(r"price_checks\.\w+\(", src)) == 2)
alone, both = Day(STUDY), Day(STUDY)
alone.check(at(5, 5)), alone.check(at(5, 5, day=21))
both.check(at(5, 5)), both.check(noon, LAG), both.check(evening, CAUGHT), both.check(at(5, 5, day=21))
ok("the morning's rows are the same whether or not a later check was made", [{k: v for k, v in r.items() if k != "credits_left"} for r in alone.morning]
   == [{k: v for k, v in r.items() if k != "credits_left"} for r in both.morning] and len(both.morning) > 12)
ok("nothing but the two files of its own is committed by the check's job",
   re.findall(r"data/\w+\.\w+", next(s for s in job["steps"] if s.get("id") == "commit")["run"]) == ["data/price_checks.jsonl", "data/price_study.jsonl"]
   and "git checkout -- data" in next(s for s in job["steps"] if s.get("name") == "Read the board")["run"])

# ------------------------------------------------------- 6. the key, and whose button
files = {os.path.basename(p): text(".github", "workflows", os.path.basename(p)) for p in glob.glob(os.path.join(REPO, ".github", "workflows", "*.yml"))}
bare = {n: "\n".join(l for l in t.splitlines() if not l.lstrip().startswith("#")) for n, t in files.items()}
ok("the key is named in the morning's job and in the three that make a later check, and nowhere else",
   {n for n, t in bare.items() if "ODDS_API_KEY" in t} == {"daily-stats-and-grade.yml", "price-check.yml", "check-prices.yml", "check-prices-now.yml"})
ok("  and given to one step of that job", bare["price-check.yml"].count("secrets.ODDS_API_KEY") == 1 and [s.get("name") for s in job["steps"] if "ODDS_API_KEY" in json.dumps(s)] == ["Check prices"])
owner = workflow("check-prices-now.yml")
ok("the button's job starts for the repository's owner alone, and not for somebody re-running the owner's",
   [j["if"] for j in owner["jobs"].values()] == ["github.actor == github.repository_owner && github.triggering_actor == github.repository_owner"]
   and list(owner[True]) == ["workflow_dispatch"])
ok("the scheduled job starts for the scheduler and the clock alone", workflow("check-prices.yml")["jobs"]["scheduled"]["if"]
   == "github.event_name == 'schedule' || (github.event_name == 'workflow_dispatch' && github.actor == 'github-actions[bot]' && github.triggering_actor == 'github-actions[bot]')")
ok("  each says which it is, and nothing else can start the shared job",
   workflow("check-prices.yml")["jobs"]["scheduled"]["with"] == {"trigger": "schedule"} and owner["jobs"]["owner"]["with"] == {"trigger": "manual"}
   and list(workflow("price-check.yml")[True]) == ["workflow_call"] and {n for n, t in bare.items() if "workflows/price-check.yml" in t} == {"check-prices.yml", "check-prices-now.yml"})
site = "".join(open(p, encoding="utf-8", errors="ignore").read() for p in glob.glob(os.path.join(REPO, "web", "**", "*.*"), recursive=True) if p.endswith((".js", ".html", ".css")))
ok("no script on the page names the key, the provider's address, or a way to start a job",
   not re.search(r"ODDS_API_KEY|the-odds-api\.com|api\.github\.com|x-api-key|/dispatches|gh[pousr]_[A-Za-z0-9]", site))
block = both.data["insights"]["price_checks"]
ok("the page is told when, what and how much is left, and no more", set(block) == {"active", "url", "next", "spare", "most", "checks"}
   and all(set(c) == {"id", "sport", "window", "trigger", "captured_at", "day", "credits"} for c in block["checks"]) and block["url"].startswith("https://github.com/"))
off = pc.page_block(OFF, noon, both.morning, both.extra, STUDY)
ok("  switched off there is no button to draw", (off["active"], off["url"], off["spare"]) == (False, None, None) and off["next"] == "2026-12-21T10:00:00Z", off)
ok("  the next check it names is the next one that will run", [pc.page_block(ON, t, [], [], STUDY)["next"] for t in (at(6), at(12, 30), at(19))]
   == ["2026-12-20T17:00:00Z", "2026-12-20T23:00:00Z", "2026-12-21T10:00:00Z"])

# ------------------------------------------------------------------- 7. the recorder
sun = Day(STUDY)
sun.check(at(5, 5)), sun.check(noon, LAG), sun.check(evening, CAUGHT)
sun.settle()
g = sun.game()
said = [(r["seen_at"][11:16], dl.reading(r, "away")[0], r["sides"]["away"]["american"]) for r in g["pages"]]
ok("NO BET at 5 AM, BET at noon, NO BET at 6 PM: all three are on record, each with its price and time",
   said == [("10:08", "NO BET", -112), ("17:06", "BET", -112), ("23:06", "NO BET", -150)], said)
ok("  it is one bet, at noon's price, and won at it", (g["status"], g["side"]["side"], g["side"]["american"], g["side"]["outcome"], round(g["side"]["profit"], 3)) == ("BET", "OKC", -112, "won", 0.893))
ok("  and is counted as neither of the two passes", dl.tally([x["side"] for x in dl.games(sun.decisions) if x["status"] == "BET"])["n"] == 1
   and GAME not in {x["key"] for x in dl.games(sun.decisions) if x["status"] == "NO BET"})
ok("  the day's own decision is still the 5 AM page's", g["primary"]["seen_at"] == "2026-12-20T10:08:00Z" and sum(r["primary"] for r in g["pages"]) == 1)
looks = [r for r in sun.decisions if r["type"] == "look"]
ok("every check that bought prices has one row saying what the page then said of every game",
   sorted(r["check"] for r in looks) == sorted(c["id"] for c in pc.checks(sun.morning, sun.extra)) and [r["answers"][OKC]["away"][0] for r in looks if r["sport"] == "nba"] == ["NO BET", "BET", "NO BET"])
blind = Day(STUDY)
blind.check(at(5, 5)), blind.check(noon, LAG, record=False), blind.check(evening, CAUGHT)
lost = [r for r in blind.decisions if r["type"] == "look" and r["missed"]]
ok("IF THE NOON PAGE IS NEVER READ THE BET IS GONE, and the record says a check was lost", blind.game()["status"] == "NO BET" and [r["window"] for r in lost] == ["noon"]
   and any(code == "check_lost" for code, _ in dl.audit(blind.decisions, [], at(9, day=21))), lost)
ok("  which the check's own job would have failed on", pc.unrecorded([r for r in blind.extra if r["captured_at"] < "2026-12-20T20"], [r for r in blind.decisions if r["seen_at"] < "2026-12-20T20"], at(12, 10))
   == ["nba|2026-12-20T17:03:00Z", "nfl|2026-12-20T17:03:00Z"] and pc.unrecorded(sun.extra, sun.decisions, at(18, 10)) == [])
ok("  a lost check still fails it afterwards", "nba|2026-12-20T17:03:00Z" in pc.unrecorded(blind.extra, blind.decisions, at(18, 10)))
ok("nothing from before the first reading is called lost", not any(r["missed"] for r in dl.capture(sun.data, [], at(18, 6), stamp(at(18, 5)))[0] if r["type"] == "look"))
rep = Day(STUDY)
rep.check(at(5, 5)), rep.check(noon, LAG), rep.check(at(14, 30), LAG, trigger="manual"), rep.check(evening, LAG)
rep.settle()
r = rep.game()
ok("THE SAME BET AT THREE CHECKS IS ONE BET, and each check that showed it is on record with its time",
   len(r["pages"]) == 4 and [p["sides"]["away"]["shop"]["captured_at"][11:16] for p in r["pages"]] == ["10:05", "17:03", "19:30", "23:03"]
   and dl.tally([x["side"] for x in dl.games(rep.decisions) if x["status"] == "BET"])["n"] == 1 and r["side"]["at"] == "2026-12-20T17:06:00Z")
n = len(rep.decisions)
rep.read(at(18, 9), at(18, 5))
ok("  the same page read again adds nothing", len(rep.decisions) == n)
MOVED = {OKC: {"others": (126, -150), "draftkings": (102, -122)}}
mv = Day(STUDY)
mv.check(at(5, 5)), mv.check(noon, LAG), mv.check(evening, MOVED)
ok("a price that moved between checks is another row, and the bet keeps the first price", [p["sides"]["away"]["american"] for p in mv.game()["pages"]] == [-112, -112, -122]
   and mv.game()["side"]["american"] == -112)
MIA, OTHER = "nba|401910153", {"401910153": {"draftkings": (-600, 440)}}
mix = Day(STUDY)
mix.check(at(5, 5), OTHER, espn={}), mix.check(noon, dict(LAG, **OTHER), espn=LAG)
mix.settle()
kinds = {x["key"]: (x["status"], (x["side"] or {}).get("outcome")) for x in dl.games(mix.decisions)}
ok("the kinds stay apart: a bet, a pass whose result is hypothetical, and no answer, which is never graded",
   (kinds[GAME], kinds["nfl|2026_15_ATL_WAS"], kinds[MIA]) == (("BET", "won"), ("NO BET", "lost"), ("UNAVAILABLE", None)), kinds)
steps = [s.get("name") for s in job["steps"]]
ok("the job publishes, and then sees that it was recorded, and fails if not", steps[-2:] == ["Put them on the page", "See that it was recorded"]
   and all(s in job["steps"][-1]["run"] for s in ("price_checks.py --record", "price_checks.py --recorded", "exit 1")) and "continue-on-error" not in job["steps"][-1])


class GitHub:
    """Runs of one workflow, as the API would list them at each look."""

    def __init__(self, looks):
        self.looks, self.sent = list(looks), []

    def dispatch(self, name):
        self.sent.append(name)

    def runs(self, name):
        return self.looks.pop(0) if len(self.looks) > 1 else self.looks[0]


def waited(looks):
    clock = [noon]
    hub = GitHub(looks)
    return pc.start(hub, "deploy-pages.yml", lambda: clock[0], lambda s: clock.__setitem__(0, clock[0] + datetime.timedelta(seconds=s))), hub.sent, clock[0] - noon


def run_(created, status, conclusion=None):
    return {"created_at": stamp(created), "status": status, "conclusion": conclusion}


SOON = noon + datetime.timedelta(seconds=2)
ok("it waits for its own deploy and no earlier one", waited([[run_(noon - DAY, "completed", "success")], [run_(SOON, "in_progress")], [run_(SOON, "completed", "success")]])[0] is True
   and waited([[run_(noon - DAY, "completed", "success")]])[0] is False)
ok("  a newer deploy that replaced it carries the same prices", waited([[run_(SOON, "completed", "cancelled"), run_(SOON, "in_progress")], [run_(SOON, "completed", "cancelled"), run_(SOON, "completed", "success")]])[0] is True)
ok("  also before the newer one is listed", waited([[run_(SOON, "completed", "cancelled")], [run_(SOON, "completed", "cancelled"), run_(SOON, "completed", "success")]])[0] is True)
ok("  a failed one is said at once, and a silent one after six minutes", waited([[run_(SOON, "completed", "failure")]])[::2] == (False, datetime.timedelta(0)) and waited([[]])[2] == datetime.timedelta(minutes=6))

# ----------------------------------------------------------- 8. how long it lasted
bets = pc.to_follow(sun.decisions, [], at(12, 7))
ok("a new BET is followed once, from the minute its page went up", [(b["bet"], b["american"], b["since"]) for b in bets] == [(GAME + "|2026-12-20|OKC", -112, "2026-12-20T17:05:00Z")]
   and pc.to_follow(sun.decisions, [{"bet": bets[0]["bet"]}], at(12, 7)) == [] and pc.to_follow(sun.decisions, [], at(13, 6)) == [])


def followed(prices, start=at(12, 7), bet=bets[0]):
    clock, left = [start], list(prices)
    return pc.follow([bet], lambda b: left.pop(0) if len(left) > 1 else left[0], lambda: clock[0], lambda s: clock.__setitem__(0, clock[0] + datetime.timedelta(seconds=s)))


gone = followed([-112, -112, -110, -112, -118])
ok("it ends when the price is worse than the one recommended: last seen good, first seen gone",
   [(r["american"], r["held"], r["minutes"], r["ended"]) for r in gone] == [(-110, 6.0, 6.0, None), (-112, 8.0, 8.0, None), (-118, 8.0, 10.0, "worse")], gone)
ok("  a price already gone at the first look was never seen good", [(r["held"], r["ended"]) for r in followed([-130])] == [(0, "worse")])
ok("  an hour is as long as anybody watches", [(r["minutes"], r["ended"]) for r in followed([-112])] == [(60.0, "hour_up")])
ok("  the start ends it too, and a price nobody could read is not a worse one", followed([-112], bet=dict(bets[0], start=stamp(at(12, 15))))[-1]["ended"] == "started"
   and [r["ended"] for r in followed([None, None, -112])] == [None, None, "hour_up"])
nfl = {"bet": "x", "sport": "nfl", "id": "2026_15_ATL_WAS", "key": "home", "slate": "2026-12-20"}


class Scoreboard:
    def get(self, url, params=None, timeout=None):
        self.params = params
        teams = [{"homeAway": "home", "team": {"displayName": "Washington Commanders"}}, {"homeAway": "away", "team": {"displayName": "Atlanta Falcons"}}]
        odds = [{"provider": {"name": "DraftKings"}, "moneyline": {"home": {"close": {"odds": "-245"}}, "away": {"close": {"odds": "+200"}}}}]
        body = {"events": [{"id": "401772900", "date": "2026-12-20T18:00Z", "competitions": [{"competitors": teams, "odds": odds}]}]}
        return type("R", (), {"raise_for_status": lambda s: None, "json": lambda s: body})()


snaps = [r for r in sun.morning if r["type"] == "snapshot"]
ok("an NFL game is found on ESPN by its clubs' names, and another game is not taken for it",
   pc.espn_reader(Scoreboard(), snaps)(nfl) == -245 and pc.espn_reader(Scoreboard(), snaps)(dict(nfl, id="2026_15_MIA_GB")) is None)

# ----------------------------------------------------------- the page is built from both
build = text("generate_insights.py")
ok("the page's build prices the Bets rows and the cards from the morning's file and this one, and writes the block",
   all(s in build for s in ('line_shop.attach(data["insights"]["bets"], price_checks.for_page(), config)', "prediction_cards.build(data, price_checks.for_page(),", "= price_checks.page()"))
   and "line_shop.load()" not in build)


def published(page_block):
    """line_shop.py --publish on the noon board, with both files' rows given to it."""
    kept, asked = (pc.for_page, pc.page), []
    pc.for_page, pc.page = lambda: asked.append(1) or sun.morning + sun.extra, page_block
    try:
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            old, new = os.path.join(folder, "in.json"), os.path.join(folder, "out.json")
            with open(old, "w", encoding="utf-8") as fh:
                json.dump(board(noon), fh)
            code = line_shop.main(["--publish", new, "--data", old])
            with open(new, encoding="utf-8") as fh:
                return code, asked, json.load(fh)["insights"]
    finally:
        pc.for_page, pc.page = kept


code, asked, out = published(lambda: {"active": True, "checks": []})
ok("  and so does the deploy's repricing of a stored page", (code, asked) == (0, [1]) and out["price_checks"]["active"] and len(out["picks"]["cards"]) == 12, out.keys())
code, asked, out = published(lambda: 1 / 0)
ok("  a fault in the block costs the button, never the cards", code == 0 and "price_checks" not in out and len(out["picks"]["cards"]) == 12, out.keys())

# ------------------------------------------------------------------ the command line


def ran(when, moves=None, study=STUDY, had=(), **feed):
    """main(["--check"]) as the job runs it, with the provider, the clock and the files
    replaced: (exit code, rows added, what it told the next steps)."""
    kept, added, told = {n: getattr(pc, n) for n in ("load", "append", "_now", "_output", "settings")}, [], {}
    client, active = Feed(when, moves, **feed), pc.settings(ON)
    saved, real = os.environ.get("ODDS_API_KEY"), (line_shop.OddsClient, line_shop.load, pc.price_study.load, pc.price_study.broken, pc.price_study.append)
    pc.load, pc.append, pc._now, pc.settings = lambda *a: list(had), lambda rows, *a: added.extend(rows), lambda: when, lambda config: active
    pc._output = lambda name, value: told.__setitem__(name, value)
    line_shop.OddsClient, line_shop.load = lambda session, key: client, lambda *a: []
    pc.price_study.load, pc.price_study.broken, pc.price_study.append = lambda *a: study, lambda filed: None, lambda rows: added.extend(rows)
    os.environ["ODDS_API_KEY"] = "a-test-has-no-key"
    try:
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            path = os.path.join(folder, "data.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(board(when, moves), fh)
            code = pc.main(["--check", "--data", path])
    finally:
        for n, f in kept.items():
            setattr(pc, n, f)
        line_shop.OddsClient, line_shop.load, pc.price_study.load, pc.price_study.broken, pc.price_study.append = real
        os.environ.pop("ODDS_API_KEY")
        if saved is not None:
            os.environ["ODDS_API_KEY"] = saved
    return code, added, told


code, added, told = ran(noon)
ok("the job's own command buys, keeps the rows and tells the next step to publish", code == 0 and told["bought"] == "true" and {r["type"] for r in added} == {"run", "snapshot"}, (code, told, [(r["type"], r["sport"], r.get("skipped")) for r in added]))
code, added, told = ran(noon, fail=("nfl",))
ok("  one league failing is an error, and the other is still saved and published", code == 1 and told["bought"] == "true" and "nba" in {r["sport"] for r in added})
code, added, told = ran(noon, empty=("nba", "nfl"))
ok("  an answer with no games is a check too: published, so that the recorder is not asked for a page that never was", code == 0 and told["bought"] == "true" and len(pc.checks([], added)) == 2, told)
code, added, told = ran(at(12, 3, day=22))
ok("  nothing bought is nothing published, and why is kept", told["bought"] == "false" and len(added) == 3 and all(r["skipped"] for r in added), told)
code, added, told = ran(noon, study=[{"type": "registration", "id": "price-checks", "plan": {"days": 30}}])
ok("  the day it is switched on it writes down the first day, and buys nothing", code == 0 and [r["type"] for r in added] == ["begin"] and added[0]["from"] == "2026-12-21" and "bought" not in told, added)

saved = {k: os.environ.pop(k, None) for k in ("ODDS_API_KEY", "GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY")}
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    codes = [pc.main(["--due", "--trigger", t]) for t in ("schedule", "manual")] + [pc.main(["--check"])]
os.environ.update({k: v for k, v in saved.items() if v is not None})
ok("run as shipped it ends quietly, having bought nothing", codes == [0, 0, 0] and buf.getvalue().count("switched off") == 3, buf.getvalue())

print()
if _failed:
    print("{} FAILED: {}".format(len(_failed), "; ".join(_failed)))
    raise SystemExit(1)
print("later price checks: {} checks pass".format(_passed))
