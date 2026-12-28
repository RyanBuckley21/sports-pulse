"""Made-up games and reports only, read by the real pdftotext and the registered parser.   python test_inspector.py REPO ARCHIVE [TOOL]
ARCHIVE is the folder of the 83 saved reference reports: used once, for the reference half of the output."""
import contextlib, copy, csv, datetime, importlib.util, io, json, os, re, sys, tempfile
from email.utils import parsedate_to_datetime
sys.dont_write_bytecode = True
repo, archive = map(os.path.abspath, sys.argv[1:3])
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("report_inspector", os.path.abspath(sys.argv[3]) if len(sys.argv) > 3 else os.path.join(here, "..", "report_inspector.py"))
tool = importlib.util.module_from_spec(spec); spec.loader.exec_module(tool)
sys.path.insert(0, repo)
from tools.nba_movement import reports, study
import tools.verify.test_nba_movement as suite
failed, done = [], [0]
def check(name, ok, got=""):
    done[0] += 1
    print(("  ok    " if ok else "  FAIL  ") + name + ("" if ok else "   got: " + str(got)[:300]))
    if not ok: failed.append(name)

def pdf(pages):
    """A real PDF from [[(x, y from the top, text)]]."""
    out, at, n = [b"%PDF-1.4\n"], [], 3 + 2 * len(pages)
    body = ["<</Type/Catalog/Pages 2 0 R>>", "<</Type/Pages/Count {}/Kids[{}]>>".format(len(pages), " ".join("{} 0 R".format(4 + 2 * i) for i in range(len(pages)))),
            "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    for i, words in enumerate(pages):
        flow = "BT /F1 8 Tf " + " ".join("1 0 0 1 {} {} Tm ({}) Tj".format(x, 780 - y, t.replace("(", "\\(").replace(")", "\\)")) for x, y, t in words) + " ET"
        body += ["<</Type/Page/Parent 2 0 R/MediaBox[0 0 700 800]/Resources<</Font<</F1 3 0 R>>>>/Contents {} 0 R>>".format(5 + 2 * i), "<</Length {}>>stream\n{}\nendstream".format(len(flow), flow)]
    for i, b in enumerate(body):
        at.append(sum(map(len, out))); out.append("{} 0 obj\n{}\nendobj\n".format(i + 1, b).encode())
    x = sum(map(len, out))
    out.append("xref\n0 {}\n0000000000 65535 f \n{}trailer\n<</Size {}/Root 1 0 R>>\nstartxref\n{}\n%%EOF".format(n + 1, "".join("{:010d} 00000 n \n".format(a) for a in at), n + 1, x).encode())
    return b"".join(out)
HEAD = [(20, 40, "Game Date"), (90, 40, "Game Time"), (150, 40, "Matchup"), (215, 40, "Team"), (330, 40, "Player Name"), (430, 40, "Current Status"), (520, 40, "Reason")]
def top(name, printed=True):
    t = datetime.datetime.strptime(name, "%Y-%m-%d_%I_%M%p")
    return [(250, 20, "Injury Report: " + (t.strftime("%m/%d/%y %I:%M %p") if printed else ""))] + HEAD
GAME = [(20, 60, "01/20/2027"), (90, 60, "07:30 (ET)"), (150, 60, "BOS@NYK")]
BOS = [(215, 60, "Boston Celtics"), (330, 60, "Player, Made Up"), (430, 60, "Out"), (520, 60, "Illness")]
NYK = [(215, 80, "New York Knicks"), (330, 80, "Person, Another"), (430, 80, "Questionable"), (520, 80, "Ankle")]
good = lambda name: pdf([top(name) + GAME + BOS + NYK])

N, B = "2027-01-20_06_15PM", "2027-01-20_06_00PM"
AT = "2027-01-20T23:33:10+00:00"
def when(name): return datetime.datetime.strptime(name, "%Y-%m-%d_%I_%M%p").replace(tzinfo=reports.EASTERN)
def folder(files):
    """files: {name: (bytes, seconds after its name that it was uploaded)}"""
    d = tempfile.mkdtemp(); os.mkdir(d + "/reports")
    for name, (data, late) in files.items():
        open(d + "/reports/" + name + ".pdf", "wb").write(data)
        json.dump({"uploaded": (when(name) + datetime.timedelta(seconds=late)).isoformat()}, open(d + "/reports/" + name + ".pdf.json", "w"))
    return d
decided = {"first": "2026-12-28", "last": "2027-04-30", "rehearsal": False, "rows": [
    {"event_id": "9001", "day": "2027-01-20", "home": "NY", "away": "BOS", "why_not": None, "at": AT, "start": AT, "price": .7315926, "previous": .7415926, "previous_at": AT, "start_moved_later": False},
    {"event_id": "9002", "day": "2027-01-20", "home": "LAL", "away": "SA", "why_not": "no capture in the window"}]}
made = lambda used: {"first": "2026-12-28", "last": "2027-04-30", "reference_ok": True, "reference": [.0000001, .0000002], "changed_seasons": [], "frozen": {}, "box_days": {"9001": "2027-01-20"},
    "rows": [{"event_id": "9001", "day": "2027-01-20", "at": AT, "report": used, "chance": .6180339, "names_not_matched": ["Zebra, Quagga (BOS, Out)"], "clubs_with_no_report": [], "uploaded": AT, "slope": .1234567}]}
def disk(x):
    p = tempfile.mktemp(suffix=".json"); json.dump(x, open(p, "w")); return p
def row(files, used):
    built = tool.blind(disk(made(used))) if used is not None else None
    return tool.inspect(tool.blind(disk(decided)), tool.Folder(folder(files) + "/reports", reports), reports, built)[0]

print("reports: each failure, one at a time")
r = row({N: (good(N), 4), B: (good(B), 4)}, N)
check("a good report: used, two rows, nothing to say", (r["used"], r["minutes_older"], r["player_rows"], r["look_into"], r["note"], r["forecast_made"]) == (N, 0, 2, "", "", "yes"), r)
r = row({B: (good(B), 4)}, B)
check("newest missing: an older one used, and named", (r["used"], r["minutes_older"], r["look_into"]) == (B, 15, N + " missing"), r)
r = row({N: (good(N)[:400], 4), B: (good(B), 4)}, None)
check("newest cut short: damaged", r["look_into"] == N + " damaged: pdftotext cannot open it: the program stops here" and r["used"] == "", r)
d = folder({N: (good(N), 4)}); open(d + "/reports/" + N + ".pdf.json", "w").write("{")
r = tool.inspect(tool.blind(disk(decided)), tool.Folder(d + "/reports", reports), reports)[0]
check("a time file that cannot be read: damaged", "time file cannot be read" in r["look_into"], r)
r = row({N: (pdf([top(N, printed=False) + GAME + BOS + NYK]), 4), B: (good(B), 4)}, B)
check("newest without a printed time: passed over, and somebody must look", N + " no printed time" in r["look_into"] and r["used"] == B, r)
r = row({N: (pdf([top(N)]), 4), B: (good(B), 4)}, N)
check("good printed time and no player rows: it IS used, and said loudly", r["used"] == N and "NO PLAYER ROWS" in r["look_into"] and r["player_rows"] == 0, r)
r = row({N: (pdf([top(N) + GAME + BOS + NYK, [(20, 60, "stray page without headings")]]), 4)}, N)
check("a later page without headings is read with the first page's", r["look_into"] == "", r)
r = row({N: (pdf([top(N) + GAME + BOS + NYK + [(430, 100, "Out")]]), 4)}, N)
check("a status with no name beside it: partly read", "partly read: 1 parts unread" in r["look_into"], r)
r = row({N: (pdf([top(N) + GAME + BOS + [(215, 80, "New York Knicks"), (330, 80, "Person, Another"), (412, 80, "Out"), (520, 80, "Ankle")]]), 4)}, N)
check("a row the parser misses because its column moved: partly read, and the club is named", "by a second way of counting" in r["look_into"] and "NY: IN THE PDF AND NOT READ" in r["look_into"], r)
r = row({N: (pdf([top(N) + GAME + BOS + [(215, 80, "New York Knicks"), (520, 80, "NOT YET SUBMITTED")]]), 4)}, N)
check("NOT YET SUBMITTED is said and is no fault", (r["look_into"], r["note"]) == ("", "NY: NOT YET SUBMITTED"), r)
r = row({N: (pdf([top(N) + GAME + BOS]), 4)}, N)
check("a club the league left out is said and is no fault", (r["look_into"], r["note"]) == ("", "NY: the league has no entry for it"), r)
r = row({N: (pdf([top(N) + [(20, 60, "01/21/2027"), (90, 60, "07:30 (ET)"), (150, 60, "BOS@NYK")] + BOS + NYK]), 4)}, N)
check("the same two clubs on another day are not this game", r["look_into"].count("its game is not in the report") == 2, r)
r = row({N: (good(N), 86400), B: (good(B), 4)}, B)
check("newest uploaded too late: rightly passed over, nothing to look into", r["look_into"] == "" and "up too late" in r["note"] and r["minutes_older"] == 15, r)
r = row({}, None)
check("nothing saved and no forecasts file yet: not a fault, and counted", (r["look_into"], r["note"], r["used"]) == ("", "nothing saved yet", ""), r)
none = made(None); none["rows"][0].pop("chance"); none["rows"][0]["why_not"] = "no injury report readable ten minutes before the price"
r = tool.inspect(tool.blind(disk(decided)), tool.Folder(folder({}) + "/reports", reports), reports, tool.blind(disk(none)))[0]
check("the program found nothing: every allowed report is named as missing", r["look_into"].count("missing") == len(reports.candidates(datetime.datetime.fromisoformat(AT))) and "no report can be used" in r["look_into"] and r["forecast_made"] == "no", r)
box = made(N); box["rows"][0] = {"event_id": "9001", "day": "2027-01-20", "at": AT, "why_not": "not in the box-score files"}
r = tool.inspect(tool.blind(disk(decided)), tool.Folder(folder({}) + "/reports", reports), reports, tool.blind(disk(box)))[0]
check("a game the program gave up on before any report: its reason, and no fault", (r["look_into"], r["note"]) == ("", "no forecast: not in the box-score files"), r)
r = row({N: (good(N), 4), B: (good(B), 4)}, B)
check("the program used another report than the folder gives", "the program used " + B in r["look_into"], r)
for case, files in (("missing", {B: (good(B), 4)}), ("late", {N: (good(N), 86400), B: (good(B), 4)}), ("empty", {N: (pdf([top(N)]), 4)}), ("good", {N: (good(N), 4)})):
    d = folder(files); a = reports.Archive(d + "/reports", type("Gone", (), {"get": lambda s, u, timeout: type("A", (), {"status_code": 403})()})())
    check("same choice as the registered program, " + case, (reports.choose(study.instant(AT), a.get)[0] or "") == row(files, None)["used"])

print("reports named only by the reference games: each club of each game")
GAMES = [{"report": N, "day": "2027-01-20", "home": "NY", "away": "BOS"}]
def ref(files): return tool.reference_faults(GAMES, tool.Folder(folder(files) + "/reports", reports))
check("a good one: nothing to say", ref({N: (good(N), 4)}) == ({}, {}))
bad, said = ref({N: (pdf([top(N) + GAME + BOS + [(215, 80, "New York Knicks"), (330, 80, "Person, Another"), (412, 80, "Out"), (520, 80, "Ankle")]]), 4)})
check("a club in the PDF and not read is named", "NY: IN THE PDF AND NOT READ" in bad.get(N, []), bad)
bad, said = ref({N: (pdf([top(N) + GAME + BOS]), 4)})
check("a club the league left out is only said", (bad, dict(said)) == ({}, {"the league has no entry for it": 1}), (bad, said))
bad, said = ref({N: (pdf([top(N) + [(20, 60, "01/21/2027"), (90, 60, "07:30 (ET)"), (150, 60, "BOS@NYK")] + BOS + NYK]), 4)})
check("a reference game that is not in its report: both clubs named", sum("its game is not in the report" in x for x in bad.get(N, [])) == 2, bad)
check("a missing one is said once, as missing", ref({})[0] == {N: ["missing"]})

print("blindness")
secrets = ["7315926", "7415926", "6180339", "1234567", "0000002", "Zebra", "Quagga"]
seen = repr(tool.blind(disk(decided))) + repr({k: v for k, v in tool.blind(disk(made(N))).items()})
check("no number from either file is ever held", not any(s in seen for s in secrets[:5]), seen)
check("fields that are not needed are dropped", not {"price", "previous", "slope", "reference", "chance", "start"} & (set(tool.blind(disk(decided))["rows"][0]) | set(tool.blind(disk(made(N)))["rows"][0]) | set(tool.blind(disk(made(N))))))
check("and a number in a field that is kept is still not read", tool.blind(disk({"rows": [{"event_id": .7315926, "day": 7}]}))["rows"][0] == {"event_id": "hidden", "day": "hidden"})
check("only that a forecast exists", tool.blind(disk(made(N)))["rows"][0].get("has_forecast") is True and "chance" not in tool.blind(disk(made(N)))["rows"][0])
none = made(N); none["rows"][0]["chance"] = None
check("and an empty one is not a forecast", tool.blind(disk(none))["rows"][0]["has_forecast"] is False)
work = folder({N: (good(N), 4), B: (good(B), 4)})
for a in csv.DictReader(open(archive + "/MANIFEST.csv")):
    open(work + "/reports/" + a["report"] + ".pdf", "wb").write(open(archive + "/" + a["file"], "rb").read())
    json.dump({"uploaded": parsedate_to_datetime(a["server_last_modified"]).isoformat()}, open(work + "/reports/" + a["report"] + ".pdf.json", "w"))
def run(*argv, today="2027-05-02", get=None):
    text = io.StringIO()
    with contextlib.redirect_stdout(text), contextlib.redirect_stderr(text):
        code = tool.main(list(argv), today=today, get=get)
    return code, text.getvalue()
D, F, out = disk(decided), disk(made(N)), tempfile.mktemp(suffix=".csv")
before = sorted((p, os.stat(p).st_mtime_ns) for q, _, fs in os.walk(work) for p in [os.path.join(q, x) for x in fs])
code, text = run("reports", "--repo", repo, "--decisions", D, "--forecasts", F, "--work", work, "--out", out)
check("the whole command: exit 0, 83 reference reports, none to look into", code == 0 and "83 named, for 356 games" in text and "to look into: none" in text and "GAMES to look into: none" in text, text)
check("nothing planted in the files is in its text or its CSV", not any(s in text + open(out).read() for s in secrets), text)
check("the work folder is left as it was", before == sorted((p, os.stat(p).st_mtime_ns) for q, _, fs in os.walk(work) for p in [os.path.join(q, x) for x in fs]))
gone = sorted(x for x in os.listdir(work + "/reports") if x.startswith("2026-11") and x.endswith(".json"))[0]; os.remove(work + "/reports/" + gone)
code, text = run("reports", "--repo", repo, "--decisions", D, "--work", work)
check("a missing reference report: exit 1, named, and it works without a forecasts file", code == 1 and gone[:18] + ": missing" in text, text)
bad = tempfile.mktemp(); open(bad, "w").write('{"rows": [{"chance": 0.6180339, "Zebra": }')
code, text = run("reports", "--repo", repo, "--decisions", D, "--forecasts", bad, "--work", work)
check("a broken file: exit 2, and the error repeats none of it", code == 2 and not any(s in text for s in secrets) and "JSONDecodeError" in text, text)
source = open(tool.__file__).read()
check("the code never asks for closing prices, the price file or model.py", not re.search(r"closing_prices|nba_prices|import model|\"model\.py|core\.api|/odds", source.split('"""', 2)[2]))

print("refusals")
check("study games before May 1", run("reports", "--repo", repo, "--decisions", D, "--work", work, today="2027-04-30")[0] == 3)
check("an --out inside the work folder", run("reports", "--repo", repo, "--decisions", D, "--work", work, "--out", work + "/x.csv")[0] == 3)
check("an --out that exists", run("reports", "--repo", repo, "--decisions", D, "--work", work, "--out", out)[0] == 3)
fake = tempfile.mkdtemp(); os.makedirs(fake + "/tools/nba_movement")
open(fake + "/tools/nba_movement/reports.py", "w").write(open(repo + "/tools/nba_movement/reports.py").read() + "\n# edited")
check("a parser that is not the registered one", run("reports", "--repo", fake, "--decisions", D, "--work", work)[0] == 3)

print("the two input files, each by itself and then together")
REHEARSED = ("2026-11-01", "2026-12-21")
def files(period=REHEARSED, rehearsal=True, day="2026-12-10", d_row=None, f_row=None, d_top=None, f_top=None, d_more=(), f_more=()):
    """A made-up pair that belongs together, and then whatever a test changes in one of them."""
    line = {"event_id": "8001", "day": day, "at": day + "T22:35:00+00:00"}
    d = {"first": period[0], "last": period[1], "rehearsal": rehearsal, "rows": [dict(line, home="NY", away="BOS", why_not=None, price=.7315926, **(d_row or {})), *d_more], **(d_top or {})}
    f = {"first": period[0], "last": period[1], "reference_ok": True, "box_days": {"8001": day}, "rows": [dict(dict(line, report=N, chance=.6180339), **(f_row or {})), *f_more], **(f_top or {})}
    return d, f
def ask(pair, today):
    """Both commands on the pair. A refusal must be one line, from both, before anything is looked at."""
    d, f = map(disk, pair); inside = []
    kept = tool.inspect, tool.coverage, tool.registered
    tool.inspect = tool.coverage = tool.registered = lambda *a, **k: inside.append(1) or (_ for _ in ()).throw(ValueError)
    try:
        got = [run(c, "--repo", repo, "--decisions", d, "--forecasts", f, *(("--work", work) if c == "reports" else ()), today=today) for c in ("reports", "coverage")]
    finally:
        tool.inspect, tool.coverage, tool.registered = kept
    if all(code == 3 and text.startswith("refused: ") and text.count("\n") == 1 for code, text in got) and not inside and got[0] == got[1]:
        return got[0][1][9:].strip()
    return "let through" if len(inside) == 2 else repr(got)
STUDY = dict(period=("2026-12-28", "2027-04-30"), rehearsal=False, day="2027-01-20")
NOW, MAY = "2026-12-28", "2027-05-02"
check("the periods here are the registered ones", tool.PERIODS == {True: ("2026-11-01", study.OPEN_DATA_ENDS), False: (study.first_full_day(study.merged_commit()[1]), study.SEASON_ENDS)}
      and '"2026-11-01", OPEN_DATA_ENDS' in open(study.__file__).read() and tool.READ_FROM == study.READ_FROM)
check("a rehearsal pair is let through today and in May", ask(files(), NOW) == ask(files(), MAY) == "let through")
check("a study pair is let through in May", ask(files(**STUDY), MAY) == "let through", ask(files(**STUDY), MAY))
check("and refused before May", "the decisions file has games after" in ask(files(**STUDY), "2027-04-30"))
d, f = files()[0], files(**STUDY)[1]
check("rehearsal decisions with study forecasts, before May: the FORECASTS file is refused for its dates", "the forecasts file has games after" in ask((d, f), NOW), ask((d, f), NOW))
check("and in May they are refused as a mixed pair", "one file is a rehearsal's" in ask((d, f), MAY), ask((d, f), MAY))
d, f = files(**STUDY)[0], files()[1]
check("study decisions with rehearsal forecasts: refused before May and in May", "the decisions file has games after" in ask((d, f), NOW) and "one file is a rehearsal's" in ask((d, f), MAY))
LATER = {"event_id": "8002", "day": "2027-01-20", "at": "2027-01-20T22:35:00+00:00"}
for name, pair in {"one January row among a rehearsal's forecasts": files(f_more=[dict(LATER, chance=.5)]), "a price time in January on a rehearsal forecast": files(f_row={"at": LATER["at"]}),
                   "a January day in the forecasts file's box-score list": files(f_top={"box_days": {"8001": "2026-12-10", "8002": "2027-01-20"}}), "only the forecasts file's last day": files(f_top={"last": "2027-04-30"})}.items():
    check(name + ", before May", "the forecasts file has games after" in ask(pair, NOW), ask(pair, NOW))
for name, pair in {"one January row among a rehearsal's decisions": files(d_more=[dict(LATER, home="LAL", away="SA", why_not=None)]), "and one that was never priced": files(d_more=[{"event_id": "8002", "day": "2027-01-20", "home": "LAL", "away": "SA", "why_not": "no capture in the window"}]),
                   "a price time in January on a rehearsal decision": files(d_row={"at": LATER["at"]})}.items():
    check(name + ", before May", "the decisions file has games after" in ask(pair, NOW), ask(pair, NOW))
OLD = {"event_id": "8002", "day": "2026-12-10", "at": "2026-12-10T22:35:00+00:00"}
for name, pair, words in (("study decisions that call themselves a rehearsal", files(**dict(STUDY, rehearsal=True)), "says rehearsal and has the study's period"),
                          ("rehearsal decisions that do not say so", files(rehearsal=False), "says rehearsal and has the study's period"),
                          ("a period that is neither", files(period=("2026-12-28", "2027-03-31"), rehearsal=False, day="2027-01-20"), "neither the study's period nor the rehearsal's"),
                          ("a December 10 row in the study's forecasts", (files(**STUDY)[0], files(**STUDY, f_more=[OLD])[1]), "the forecasts file has rows outside its own period"),
                          ("a December 10 row in the study's decisions", files(**STUDY, d_more=[dict(OLD, home="LAL", away="SA", why_not=None)]), "the decisions file has rows outside its own period"),
                          ("a price time on another day than the game's", files(f_row={"at": "2026-12-09T22:35:00+00:00"}), "priced on another day"),
                          ("a forecast for a game nobody priced", files(f_more=[OLD]), "0 priced games have no line, 1 lines have no priced game"),
                          ("a priced game with no line", files(d_more=[dict(OLD, home="LAL", away="SA", why_not=None)]), "1 priced games have no line"),
                          ("a forecast for another price time", files(f_row={"at": "2026-12-10T22:50:00+00:00"}), "1 are for another price time"),
                          ("the same game and day twice", files(f_more=[{"event_id": "8001", "day": "2026-12-10", "at": "2026-12-10T22:35:00+00:00"}]), "same game and day twice"),
                          ("a day that is a number", files(f_row={"day": 20261210}), "a date in the forecasts file"),
                          ("a price time without a zone", files(d_row={"at": "2026-12-10T22:35:00"}), "a date in the decisions file"),
                          ("a forecasts file given as the decisions", (files()[1], files()[1]), "the decisions file is missing or cannot be read")):
    check(name, words in ask(pair, MAY), ask(pair, MAY))

print("coverage, against the registered functions")
first, FULL = "2026-12-28", suite.season(late=334, first="2026-12-28")
def disks(total, n, shift=None, box=None):
    """Made-up files with `n` forecasts among the last `total` games of a season. The study's own tests make the schedule."""
    ds, fs = [], []
    for i, e in enumerate(suite.season(late=total, first=first)[-total:]):
        day = (shift or {}).get(i) or study.eastern_day(suite.T(e["date"])); at = day + "T21:00:00+00:00"
        ds.append({"event_id": e["id"], "day": day, "home": "A", "away": "B", "why_not": None, "at": at, "price": .7315926, "previous": .5})
        fs.append({"event_id": e["id"], "day": day, "at": at, **({"chance": .6180339, "names_not_matched": [], "clubs_with_no_report": []} if i < n else {"why_not": "not in the box-score files"})})
    top_ = {"first": first, "last": "2027-04-30"}
    return disk(dict(top_, rehearsal=False, rows=ds)), disk(dict(top_, box_days=box or {}, rows=fs))
MONTHS = ["202610", "202611", "202612"] + ["2027%02d" % m for m in range(1, 7)]
def cover(n, total=334, absent=0, events=None, get=None, **k):
    """(exit code, text) of the whole command. `absent` leaves the last games of the season out of the schedule."""
    d, f = disks(total, n, **k)
    events = copy.deepcopy(events or suite.season(late=total, first=first, drop=range(1230 - absent, 1230)))
    for e in events:                                             # scores and a winner, as ESPN sends them
        for c in e["competitions"][0].get("competitors", []): c.update(score="7777", winner=True)
    code, text = run("coverage", "--repo", repo, "--decisions", d, "--forecasts", f, get=get or (lambda month: tool.blind_schedule(json.dumps({"events": events[150 * MONTHS.index(month):][:150]}))))
    texts.append(text)
    return code, text
texts = []
def registered(n, total, absent):
    """What the registered functions say of the same numbers: the exit that the tool should give."""
    count = {"played": [None] * (total - absent), "absent": absent, "problems": []}
    if study.unverified(count, n): return 4
    sure = {"b": .2, "low": .15, "high": .3}
    return int(study.verdict(sure, sure, n, n / total)[0] == study.INCOMPLETE)
FIRST_WORDS = {0: "ENOUGH SO FAR", 1: "NOT ENOUGH", 4: "SCHEDULE NOT VERIFIED"}
for n, total, absent, want in ((300, 334, 34, 4), (300, 334, 0, 1), (301, 334, 33, 0), (301, 334, 0, 0), (299, 330, 0, 1), (300, 330, 0, 0),
                               (720, 800, 0, 0), (720, 800, 20, 0), (719, 800, 0, 1), (719, 800, 20, 4)):
    code, text = cover(n, total, absent)
    check("{} of {}, {} absent from the schedule: {}, as the registered functions have it".format(n, total, absent, FIRST_WORDS[want]),
          code == want == registered(n, total, absent) and text.startswith(FIRST_WORDS[want]) and "{} on the schedule + {} absent from it = {}".format(total - absent, absent, total) in text, text)
code, text = cover(300, 334, 34)
check("not verified: it says wait, and never NOT ENOUGH or that a slope would be shown", "try again on another day" in text and "do not file one" in text and "NOT ENOUGH" not in text and "WOULD SHOW" not in text, text)
check("not enough on a verified schedule: it warns that a slope would be shown", "WOULD SHOW A SLOPE" in cover(719, 800)[1])
check("exactly 720 of 800: no closing price could be missing", "up to 0 closing prices" in cover(720, 800)[1])
check("320 of 334: 19 closing prices could be missing", "up to 19 closing prices" in cover(320)[1])
code, text = cover(290, 320, 20)
check("too few games and some absent: verified, not enough, and try again before anything is filed", code == 1 == registered(290, 320, 20) and "before anything is filed" in text, text)
code, text = cover(330, events=FULL + [dict(copy.deepcopy(FULL[-1]), date="2027-03-29T23:30Z")])
check("one game on two days: not verified, although 330 of 334 would be enough", code == 4 and "listed twice" in text.splitlines()[0], text)
broken = copy.deepcopy(FULL); broken[-1]["competitions"][0]["status"] = {}
code, text = cover(330, events=broken)
check("an event nobody can read: not verified", code == 4 and "could not be read" in text.splitlines()[0], text)
code, text = cover(330, get=lambda month: {"events": FULL[:500]})
check("a full page for one month: not verified", code == 4 and text.startswith("SCHEDULE NOT VERIFIED") and "truncated" in text, text)
code, text = cover(330, get=lambda month: {})
check("a month with no list of games: not verified", code == 4 and "has no list of games" in text, text)
import requests
get0, requests.Session.get = requests.Session.get, lambda *a, **k: (_ for _ in ()).throw(requests.ConnectionError("made up"))
try: code, text = run("coverage", "--repo", repo, "--decisions", disks(334, 330)[0], "--forecasts", disks(334, 330)[1])
finally: requests.Session.get = get0
check("ESPN does not answer: not verified, and try again", code == 4 and "202610 did not come" in text and "try again on another day" in text, text)
code, text = cover(334, shift={5: "2027-03-30"})
check("a forecast for another day than the schedule's does not count", ": 333 (" in text and "= 334" in text, text)
code, text = cover(334, box={FULL[study.SEASON_GAMES - 335]["id"]: first})
check("a game the box-score files put inside the period adds one to the games played", ": 334 (" in text and "= 335" in text, text)
code, text = cover(334, box={FULL[-1]["id"]: "2026-12-20"})
check("and putting one before the period takes none away", "= 334" in text, text)
check("scores and winners are dropped as the schedule is read", "7777" not in json.dumps(tool.blind_schedule(json.dumps({"events": [{"id": "1", "competitions": [{"competitors": [{"score": "7777", "winner": True, "homeAway": "home"}]}]}]}))))
check("no planted number is in any coverage text", not any(x in t for x in secrets + ["7777"] for t in texts))
print("\n{} checks, {} failed".format(done[0], len(failed)))
sys.exit(bool(failed))
