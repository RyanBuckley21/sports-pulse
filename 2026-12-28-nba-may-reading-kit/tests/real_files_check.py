"""The inspector on the real files of the rehearsal to 2026-12-21. Offline. Shows no price or forecast.

    python real_files_check.py REPO D_REHEARSAL F_REHEARSAL WORK

First the genuine pair, with every real price and forecast looked for in what is shown. Then the same pair with one thing
changed in a scratch copy, which must be refused before anything is looked at."""
import contextlib, io, json, os, sys, tempfile
sys.dont_write_bytecode = True
repo, d, f, work = map(os.path.abspath, sys.argv[1:5])
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import report_inspector as tool

def look(d, f, *more):
    text = io.StringIO()
    with contextlib.redirect_stdout(text):
        code = tool.main(["reports", "--repo", repo, "--decisions", d, "--forecasts", f, "--work", work, *more])
    return code, text.getvalue()

out = tempfile.mktemp(suffix=".csv")
code, text = look(d, f, "--out", out)
print(text + "exit", code)
numbers = set()
def walk(x):
    if isinstance(x, dict): [walk(v) for v in x.values()]
    elif isinstance(x, list): [walk(v) for v in x]
    elif isinstance(x, float): numbers.add("%.4f" % x); numbers.add(repr(x)[:6])
walk(json.load(open(d))); walk(json.load(open(f)))
found = sum(x in text + open(out).read() for x in numbers)
print("prices and forecasts in the two real files, {} numbers; found in what the inspector shows: {}\n".format(len(numbers), found))

def changed(path, change):
    data = json.load(open(path)); change(data)
    new = tempfile.mktemp(suffix=".json"); json.dump(data, open(new, "w")); return new
def january(data): data["rows"][-1].update(day="2027-01-20", at="2027-01-20T22:35:00+00:00")
def study_period(data): data.update(first="2026-12-28", last="2027-04-30")
def no_flag(data): data.update(rehearsal=False)
def one_less(data): data["rows"].pop()
bad = 0
for name, pair in (("one forecast moved to January", (d, changed(f, january))), ("one decision moved to January", (changed(d, january), f)),
                   ("the forecasts file given the study's period", (d, changed(f, study_period))), ("the decisions no longer say rehearsal", (changed(d, no_flag), f)),
                   ("one forecast line taken out", (d, changed(f, one_less)))):
    code, text = look(*pair)
    bad += code != 3 or text.count("\n") != 1
    print("{}: exit {}  {}".format(name, code, text.strip()))
sys.exit(bool(found or bad))
