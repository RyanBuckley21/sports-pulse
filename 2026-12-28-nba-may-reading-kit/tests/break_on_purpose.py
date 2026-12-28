"""Breaks the inspector fourteen ways and checks that test_inspector.py notices each.   python break_on_purpose.py REPO ARCHIVE
Only a check that fails counts as noticing. A run that crashes, or an unbroken tool that does not pass, is an error here."""
import os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
here = os.path.dirname(os.path.abspath(__file__)); source = open(os.path.join(here, "..", "report_inspector.py")).read()
WAYS = {"numbers are read as numbers": ('parse_float=hidden, parse_int=hidden, parse_constant=hidden', ''),
        "every field is kept": ('elif key in KEEP or', 'elif True or'),
        "an error repeats its words": ('type(why).__name__, spot.tb_lineno', 'str(why) + getattr(why, "doc", ""), spot.tb_lineno'),
        "no player rows is not a fault": ('if not r["rows"]:', 'if False:'),
        "unread parts are ignored": ('if r["unread"]:', 'if False:'),
        "the second way of counting is ignored": ('if r["lines"] != r["rows"]:', 'if False:'),
        "a late report counts as readable": ('elif reports.readable(at, when, got["printed"], got["uploaded"]):', 'elif got["printed"]:'),
        "clubs of reference games are not looked at": ('if why and why[0] and folder.look(name)["rows"]:', 'if False:'),
        "90% must be passed, not reached": ('n / total >= study.MIN_COVERAGE', 'n / total > study.MIN_COVERAGE'),
        "an unverified count is only its listed problems": ('if c["doubt"]:', 'if c["count"]["problems"]:'),
        "the date is not checked": ('if today < READ_FROM and max(', 'if False and max('),
        "the forecasts file's dates are not checked": ('check_file("forecasts", built, today)', 'pass'),
        "only the period's dates are checked": ('max([*period, *days, *seen, *box])', 'max(period)'),
        "files from other decisions are let through": ('if priced != made:', 'if False:')}
def one(item):
    name, (old, new) = item
    assert source.count(old) == 1, name
    path = os.path.join(tempfile.mkdtemp(), "report_inspector.py"); open(path, "w").write(source.replace(old, new))
    got = subprocess.run([sys.executable, os.path.join(here, "test_inspector.py"), *sys.argv[1:3], path], capture_output=True, text=True)
    fails = [x.strip()[6:90] for x in got.stdout.splitlines() if x.startswith("  FAIL")]
    ended = got.stdout.rstrip().endswith("{} failed".format(len(fails)))        # its last line: it ran to the end
    return name, ended, fails, got.stderr.strip().splitlines()[-1:]
whole = subprocess.run([sys.executable, os.path.join(here, "test_inspector.py"), *sys.argv[1:3]], capture_output=True, text=True)
print("the tool as it is: exit {}, {}".format(whole.returncode, (whole.stdout.strip().splitlines() or ["nothing printed"])[-1]))
if whole.returncode:
    sys.exit("the unbroken tool must pass first")
with ThreadPoolExecutor(os.cpu_count() or 2) as pool: found = list(pool.map(one, WAYS.items()))
for name, ended, fails, error in found:
    print("{:<48} {}  {}".format(name, "caught by {}".format(len(fails)) if ended and fails else "MISSED" if ended else "CRASHED", "; ".join(fails or error)[:150]))
sys.exit(any(not (ended and fails) for _, ended, fails, _ in found))
