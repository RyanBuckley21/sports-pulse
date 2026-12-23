"""Break claude/price-checks on purpose, one line at a time, and see that a test notices.

    python3 handoff/break.py <checkout of claude/price-checks> --dry            # do all still apply?
    python3 handoff/break.py <checkout> --kind quick --part 0/4                 # a quarter of them
    python3 handoff/break.py <checkout> --name "own page"

Works on copies in a temporary folder and never on the checkout. A line reading 0 was NOT
noticed, which is right for the CONTROL lines (a changed comment) and wrong for the rest.
`switch` breakages build a git world each: run them on their own (two at a time took the
machine to a load of 49 when more ran beside them). `web` needs Node and Chromium."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from queue import Queue

HERE = os.path.dirname(os.path.abspath(__file__))


def run(item, root, env):
    """What noticed it. Expected while the arithmetic is broken, and so not counted: the
    study saying its registered method has changed."""
    hits = []
    for suite in item["suites"]:
        if suite == "browser:picks":
            out = subprocess.run(["node", "tools/verify/run.js"], cwd=root, env=dict(env, VERIFY_GROUPS="picks"), capture_output=True, text=True, timeout=300).stdout
            hits += [l.strip()[5:95] for l in out.splitlines() if "FAIL" in l[:9]] or ([] if "passed" in out else ["CRASH"])
            continue
        got = subprocess.run([sys.executable, "-m", "tools.verify.test_" + suite], cwd=root, env=env, capture_output=True, text=True, timeout=300)
        said = [l.strip()[4:].strip() for l in got.stdout.splitlines() if l.strip().startswith("FAIL ")]
        said = [l for l in said if not l.startswith("the study is registered, and what") and "price_study passes with" not in l]
        if not said and got.returncode and not re.search(r"^\d+ FAILED", got.stdout, re.M):
            said = ["CRASH " + (got.stderr.strip().splitlines() or ["?"])[-1][:80]]
        hits += said
        if hits:
            break
    return hits


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("checkout")
    p.add_argument("--kind", choices=("quick", "switch", "web"))
    p.add_argument("--name", default="")
    p.add_argument("--part", default="0/1")
    p.add_argument("--dry", action="store_true")
    a = p.parse_args()
    with open(os.path.join(HERE, "breakages.json"), encoding="utf-8") as fh:
        items = [i for i in json.load(fh) if (not a.kind or i["kind"] == a.kind) and re.search(a.name, i["name"])]
    k, m = map(int, a.part.split("/"))
    items = items[k::m]

    def text(item, root):
        with open(os.path.join(root, item["file"]), encoding="utf-8") as fh:
            return fh.read()
    if a.dry:
        gone = [i["name"] for i in items if i["old"] not in text(i, a.checkout)]
        print("{} breakages, {} no longer apply {}".format(len(items), len(gone), gone or ""))
        return 1 if gone else 0
    slipped, workers = 0, 4 if a.kind == "quick" else 2
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    with tempfile.TemporaryDirectory(prefix="break-") as temp:
        copies = Queue()
        for n in range(min(workers, len(items))):
            root = os.path.join(temp, str(n))
            shutil.copytree(a.checkout, root, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            copies.put(root)

        def one(item):
            root = copies.get()
            whole = text(item, root)
            try:
                if item["old"] not in whole:
                    return item, None
                with open(os.path.join(root, item["file"]), "w", encoding="utf-8") as fh:
                    fh.write(whole.replace(item["old"], item["new"], 1))
                return item, run(item, root, env)
            finally:
                with open(os.path.join(root, item["file"]), "w", encoding="utf-8") as fh:
                    fh.write(whole)
                copies.put(root)
        with ThreadPoolExecutor(workers) as pool:
            for item, hits in pool.map(one, items):
                slipped += not hits and not item["name"].startswith("CONTROL")
                print("{:<52} {}  {}".format(item["name"], "NOT APPLIED" if hits is None else len(hits), " | ".join(h[:70] for h in (hits or [])[:2])), flush=True)
    print("{} of {} not noticed".format(slipped, len(items)))
    return 1 if slipped else 0


if __name__ == "__main__":
    sys.exit(main())
