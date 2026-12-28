"""A CHANGED rehearsal of the registered last step on games to 2026-12-21, and the inspector's count beside it. Shows no slope.

    python rehearsal_check.py REPO D_REHEARSAL F_REHEARSAL      (REPO: a scratch copy whose price file stops at December 21)

The registered code runs, but not as an operator would run it:
  1. each slope is resampled 200 times, not the registered 10,000. No slope is shown or used;
  2. the schedule function is replaced. December is asked for a day at a time, to the 21st, so that nothing later is
     fetched. The registered code asks for the whole month in one request;
  3. each closing price is fetched once and then given again to the later runs;
  4. `study.main` is called from here, and its text is kept in memory. Only lines without a slope are shown.
Three more runs give it a broken schedule or a failing price feed, to see which of them would work out a slope."""
import contextlib, io, json, os, re, sys
repo, d, f = map(os.path.abspath, sys.argv[1:4])
sys.dont_write_bytecode = True
sys.path[:0] = [repo, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")]
import requests, espn_dates, report_inspector as tool
from tools.nba_movement import study
study.RESAMPLES, study.slope.__defaults__ = 200, (False, 200, 17)             # changed: the registered number is 10,000
session, whole, get0 = requests.Session(), study.season_events, requests.Session.get
ask = lambda dates: get0(session, study.SCHEDULE, params={"dates": dates, "limit": espn_dates.SCOREBOARD_LIMIT}, timeout=30).text
saved = {m: [ask(m)] if m != "202612" else [ask("202612%02d" % n) for n in range(1, 22)] for m in ("202610", "202611", "202612")}
months = lambda read: lambda month: {"events": [e for t in saved[month] for e in read(t)["events"]]}
odds, state = {}, {"asked": 0, "fail_after": None}

def get(self, url, **k):                                     # the price feed: real answers, each fetched once
    if "/odds" not in url:
        return get0(self, url, **k)
    if url not in odds:
        odds[url] = get0(self, url, **k)
    state["asked"] += 1
    if state["fail_after"] is not None and len(odds) and list(odds).index(url) >= state["fail_after"]:
        raise requests.ConnectionError("made up")
    return odds[url]
requests.Session.get = get

def read(name, events=None, fail_after=None):
    state.update(asked=0, fail_after=fail_after)
    study.season_events = events or (lambda last=None, get=None: whole(last, months(json.loads)))
    text = io.StringIO()
    with contextlib.redirect_stdout(text):
        code = study.main(["--read", "--forecasts", f, "--rehearsal"])
    lines = text.getvalue().splitlines()
    print("\n{}: exit {}, closing prices asked for {}, lines holding a slope {}".format(name, code, state["asked"], sum(bool(re.search(r"[+-]\d\.\d{4}|error \d", x)) for x in lines)))
    for line in lines:
        if line.startswith(("REHEARSAL", "forecasts file", "FINDING", "usable", "not read", "  season games", "  played by")):
            print("   ", line[:330])
    return text.getvalue()

text = read("REGISTERED CODE, 200 RESAMPLES, DECEMBER ASKED BY THE DAY")
def twice(last=None, get=None):
    events = whole(last, months(json.loads))
    return events + [dict(events[-1], date="2026-12-02T00:00Z")]
read("ONE GAME LISTED ON TWO DAYS (made up)", twice)
def down(last=None, get=None): raise RuntimeError("ESPN's schedule for 202611 did not come: made up")
read("THE SCHEDULE DOES NOT COME (made up)", down)
read("THE PRICE FEED FAILS AFTER 60 GAMES (made up)", fail_after=60)
study.season_events = whole

n, total = map(int, re.search(r"usable (\d+) of (\d+)", text).groups())
c = tool.coverage(tool.blind(d), tool.blind(f), study, months(tool.blind_schedule))
print("\nTHE INSPECTOR'S coverage ON THE SAME SCHEDULE")
tool.say_coverage(c)
print("same games played as the registered reading:", c["total"] == total, "| same usable games, no closing price being missing:", c["have"] == n)
