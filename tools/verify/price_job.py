"""The real workflow files, run on this machine against a made-up GitHub (test_price_switch).

WHY. The price checks are five workflows, three commits and a switch, and every suite
tested the functions inside them. Nothing had run the YAML: with the switch on, both of
the new suites failed, and a morning bet started the price follower with it off (owner's
reviewer, 2026-12-22).

WHAT IS REAL. The YAML and its conditions, each step's shell exactly as written, git (a
bare repository stands in for GitHub's), every command line, and all the code behind it:
buying, publishing, recording, settling, grading and reporting.

WHAT IS NOT. The clock, which moves only when something waits. The provider, ESPN and the
Pages site (tools/verify/price_day.py). Actions this repository does not own, and the
site's build, which writes price_day's board instead. A dispatched run starts at once.

AS A PROGRAM it is the `python3` and the `gh` those steps find on their PATH."""

import datetime
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
UTC = datetime.timezone.utc
SKIP = {".git", "data", "assets", "output", "site", "reports", "__pycache__", "node_modules", "fixture", "shots"}
OWNER = "ryanbuckley21"


def copy_repo(to, active):
    """This checkout as it would be deployed with the switch in that position, and none
    of its records but the registrations, which are part of the code they seal."""
    shutil.copytree(REPO, to, ignore=lambda folder, names: {n for n in names if n in SKIP or n.endswith(".pyc")} if folder == REPO else {n for n in names if n == "__pycache__"})
    path = os.path.join(to, "config.yaml")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    text, n = re.subn(r"(?m)^(  extra_checks:\n(?:    .*\n|\s*#.*\n)*?    active: )(true|false)", r"\g<1>" + str(active).lower(), text)
    if n != 1:
        raise AssertionError("line_shop.extra_checks.active was not found once in config.yaml")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    for name in (os.path.join("data", "price_study.jsonl"), os.path.join("reports", "learning", "registrations.jsonl")):
        os.makedirs(os.path.dirname(os.path.join(to, name)))
        if os.path.exists(os.path.join(REPO, name)):
            shutil.copy(os.path.join(REPO, name), os.path.join(to, name))
    return to


# ------------------------------------------------------------------------ the world

class World:
    """Everything outside the code, in one folder, so that every process sees the same."""

    def __init__(self, root):
        self.root = root

    def get(self):
        with open(os.path.join(self.root, "world.json"), encoding="utf-8") as fh:
            return json.load(fh)

    def set(self, **new):
        state = dict(self.get(), **new)
        temp = os.path.join(self.root, "world.tmp")
        with open(temp, "w", encoding="utf-8") as fh:
            json.dump(state, fh)
        os.replace(temp, os.path.join(self.root, "world.json"))

    def add(self, name, item):
        self.set(**{name: self.get()[name] + [item]})

    def now(self):
        return datetime.datetime.fromisoformat(self.get()["now"])

    def wait(self, seconds):
        self.set(now=(self.now() + datetime.timedelta(seconds=seconds)).isoformat())

    @classmethod
    def make(cls, root, active, now):
        os.makedirs(root, exist_ok=True)
        world = cls(root)
        with open(os.path.join(root, "world.json"), "w", encoding="utf-8") as fh:
            json.dump({"now": now.isoformat(), "moves": {}, "left": 430, "fail": [], "drop": [], "unloaded": [], "asked": [], "runs": [], "queue": [], "steps": [], "results": {}, "closings": {},
                       "said": [], "builds": 0}, fh)
        first = copy_repo(os.path.join(root, "first"), active)
        for name in ("insights.games.json", "insights.json", "boxscores.json", "boost_tickets.jsonl", "line_prices.jsonl"):
            with open(os.path.join(first, "data", name), "w", encoding="utf-8") as fh:
                fh.write("{}\n" if name.endswith(".json") else "")
        world.bin = os.path.join(root, "bin")
        os.makedirs(world.bin)
        for name in ("python3", "gh", "sleep"):
            path = os.path.join(world.bin, name)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write('#!/bin/sh\nexec "{}" -B "{}" {} "$@"\n'.format(sys.executable, os.path.abspath(__file__), name))
            os.chmod(path, 0o755)
        with open(os.path.join(first, ".gitignore"), "a", encoding="utf-8") as fh:
            fh.write("\noutput/\nsite/\nforward-data/\n")
        for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "as deployed"]):
            subprocess.run(["git"] + args, cwd=first, check=True, capture_output=True)
        subprocess.run(["git", "clone", "-q", "--bare", first, world.origin], check=True, capture_output=True)
        shutil.rmtree(first)
        return world

    @property
    def origin(self):
        return os.path.join(self.root, "origin.git")

    def checkout(self):
        n = len(os.listdir(self.root))
        path = os.path.join(self.root, "job{}".format(n))
        while os.path.exists(path):
            n += 1
            path = os.path.join(self.root, "job{}".format(n))
        subprocess.run(["git", "clone", "-q", self.origin, path], check=True, capture_output=True)
        return path

    def rows(self, name):
        """A committed record, as it is on `main` now."""
        got = subprocess.run(["git", "show", "main:" + name], cwd=self.origin, capture_output=True, text=True)
        return [json.loads(line) for line in got.stdout.splitlines() if line.strip()] if got.returncode == 0 else []

    def text(self, name):
        got = subprocess.run(["git", "show", "main:" + name], cwd=self.origin, capture_output=True, text=True)
        return got.stdout if got.returncode == 0 else None

    def decisions(self):
        got = subprocess.run(["git", "ls-tree", "-r", "--name-only", "main", "data/decisions"], cwd=self.origin, capture_output=True, text=True).stdout.split()
        return [r for name in sorted(got) for r in self.rows(name)]

    def page(self):
        with open(os.path.join(self.root, "page.json"), encoding="utf-8") as fh:
            return json.load(fh)

    # -------------------------------------------------------------------- running it
    def env(self, folder, more):
        out = {k: v for k, v in os.environ.items() if k in ("HOME", "LANG", "PYTHONPATH", "TMPDIR")}
        return dict(out, PATH=os.path.join(self.root, "bin") + os.pathsep + os.environ["PATH"], PRICE_JOB=self.root, GITHUB_REPOSITORY=OWNER + "/sports-pulse", GITHUB_REF_NAME="main",
                    GITHUB_RUN_ID="7", GITHUB_OUTPUT=os.path.join(folder, ".outputs"), GITHUB_STEP_SUMMARY=os.path.join(folder, ".summary"), GIT_TERMINAL_PROMPT="0", PYTHONDONTWRITEBYTECODE="1", **more)

    def run(self, workflow, event="workflow_dispatch", actor="github-actions[bot]", only=None, inputs=None, secrets=None, given=None):
        """One run of a workflow file as it is on `main`. True if it went green. What each
        step did is in `steps`: (workflow, step, outcome)."""
        import yaml
        created = self.now()
        self.wait(2)
        if workflow == "deploy-pages.yml" and only is None:
            green = self.deploy()
        else:
            jobs, green = yaml.safe_load(self.text(".github/workflows/" + workflow))["jobs"], True
            for job in jobs.values():
                names = {"github": {"event_name": event, "actor": actor, "triggering_actor": actor, "repository_owner": OWNER, "token": "token-of-this-job"}, "inputs": inputs or {},
                         "secrets": secrets if secrets is not None else {"ODDS_API_KEY": "a-key"}, "steps": dict(given or {})}
                if "if" in job and not says(job["if"], names):
                    self.add("steps", [workflow, "job", "skipped"])
                    continue
                if "uses" in job:
                    green &= self.run(job["uses"].split("/")[-1], event, actor, inputs=job.get("with"), secrets={k: fill(v, names) for k, v in job["secrets"].items()})
                    continue
                green &= self.job(workflow, job, names, only)
        self.add("runs", {"workflow": workflow, "created_at": created.isoformat(), "status": "completed", "conclusion": "success" if green else "failure"})
        return green

    def job(self, workflow, job, names, only):
        folder, fine = self.checkout(), True
        for step in job["steps"]:
            label = step.get("name") or step.get("run") or step.get("uses")
            if only is not None and label not in only:
                continue
            condition = str(step.get("if", "success()"))
            wanted = says(condition, dict(names, fine=fine)) and (fine or "cancelled()" in condition)
            if not wanted:
                self.add("steps", [workflow, label, "skipped"])
                names["steps"].setdefault(step.get("id"), {"outcome": "skipped", "outputs": {}})
                continue
            if "uses" in step:
                if (step.get("with") or {}).get("path"):
                    os.makedirs(os.path.join(folder, step["with"]["path"], "live"), exist_ok=True)
                continue
            if step["run"].startswith("pip install"):
                continue
            for name in (".outputs", ".summary"):
                open(os.path.join(folder, name), "w").close()
            self.wait(1)
            ran = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", fill(step["run"], names)], cwd=folder, capture_output=True, text=True, timeout=300,
                                 env=self.env(folder, {k: str(fill(v, names)) for k, v in {**(job.get("env") or {}), **(step.get("env") or {})}.items()}))
            with open(os.path.join(folder, ".outputs"), encoding="utf-8") as fh:
                outputs = dict(line.rstrip("\n").split("=", 1) for line in fh if "=" in line)
            outcome = "success" if ran.returncode == 0 else "failure"
            names["steps"][step.get("id")] = {"outcome": outcome, "outputs": outputs}
            self.add("steps", [workflow, label, outcome])
            self.add("said", [workflow, label, ran.stdout + ran.stderr])
            fine = fine and (outcome == "success" or bool(step.get("continue-on-error")))
        shutil.rmtree(folder)
        return fine

    def deploy(self):
        """The packaging step of the deploy, on a board built now. `drop` takes cards off
        that many builds: [[key, builds], ...]."""
        folder = self.checkout()
        with open(os.path.join(folder, ".github", "workflows", "deploy-pages.yml"), encoding="utf-8") as fh:
            if "python3 line_shop.py --publish site/data.json" not in fh.read():
                raise AssertionError("the deploy no longer publishes the way this stands in for")
        os.makedirs(os.path.join(folder, "site"))
        ran = subprocess.run(["bash", "-ec", "python3 generate_stats.py && python3 line_shop.py --publish site/data.json"], cwd=folder, env=self.env(folder, {}), capture_output=True, text=True, timeout=300)
        self.add("said", ["deploy-pages.yml", "publish", ran.stdout + ran.stderr])
        if ran.returncode:
            return False
        with open(os.path.join(folder, "site", "data.json"), encoding="utf-8") as fh:
            data = json.load(fh)
        state = self.get()
        gone = {key for key, builds in state["drop"] if builds > 0}
        data["insights"]["picks"]["cards"] = [c for c in data["insights"]["picks"]["cards"] if "{}|{}".format(c["sport"], c["id"]) not in gone]
        self.wait(20)
        self.set(drop=[[key, builds - 1] for key, builds in state["drop"]], builds=state["builds"] + 1)
        with open(os.path.join(self.root, "page.json"), "w", encoding="utf-8") as fh:
            json.dump({"published": self.now().strftime("%Y-%m-%dT%H:%M:%SZ"), "data": data}, fh)
        shutil.rmtree(folder)
        return True

    def drain(self):
        """The runs a step asked for with `gh`, which GitHub starts apart. Their names."""
        done = []
        while self.get()["queue"]:
            queue = self.get()["queue"]
            self.set(queue=queue[1:])
            done.append(queue[0])
            self.run(queue[0])
        return done


def fill(text, names):
    """`${{ … }}` filled in."""
    return re.sub(r"\$\{\{(.+?)\}\}", lambda m: str(_value(m.group(1), names)), text) if isinstance(text, str) else text


def says(condition, names):
    return bool(_value(re.sub(r"^\$\{\{(.*)\}\}$", r"\1", condition.strip(), flags=re.S), names))


def _value(text, names):
    """The part of GitHub's expression language these files use."""
    def look(m):
        at = names
        for part in m.group(0).split("."):
            at = (at or {}).get(part) if isinstance(at, dict) else None
        return repr("" if at is None else at)
    parts = re.split(r"('(?:[^']|'')*')", text)
    for n in range(0, len(parts), 2):
        p = re.sub(r"\b(?:steps|github|inputs|secrets)(?:\.[\w-]+)+", look, parts[n].replace("cancelled()", "False").replace("success()", str(names.get("fine", True))))
        parts[n] = re.sub(r"!(?!=)", " not ", p.replace("&&", " and ").replace("||", " or "))
    return eval("".join(parts).strip(), {"__builtins__": {}}, {"true": True, "false": False})  # noqa: S307 -- this repository's own workflow files


# ------------------------------------------------------- the commands the steps find

def command(name, argv):
    world = World(os.environ["PRICE_JOB"])
    if name == "sleep":
        world.wait(float(argv[0]))
        return 0
    if name == "gh":
        asked = re.search(r"actions/workflows/([\w-]+\.yml)/dispatches", " ".join(argv))
        if argv[:3] != ["api", "-X", "POST"] or not asked or not os.environ.get("GH_TOKEN"):
            print("gh: not a dispatch: " + " ".join(argv))
            return 1
        world.add("queue", asked.group(1))
        return 0
    return python(world, argv)


def python(world, argv):
    """`python3 <script> …` with the outside world put in place of the real one."""
    import time

    class Clock(datetime.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls.fromisoformat(world.now().isoformat()).astimezone(tz)
    real = datetime.datetime
    datetime.datetime, time.sleep = Clock, world.wait
    sys.path.insert(0, os.getcwd())
    from tools.verify import price_day
    import closing_prices
    import decision_log
    import espn_odds
    import line_shop
    import price_checks
    import signal_report
    import workflow_clock
    state = world.get()
    signal_report.load_ledger = lambda *a, **k: price_day.FX["ledger"]

    class Provider(price_day.Feed):
        def __init__(self, session, key):
            if key != "a-key":
                raise AssertionError("the provider was called without the key")
            super().__init__(world.now(), state["moves"], state["left"])
            self.spent = 0

        def odds(self, sport_key, books):
            sport, failing = next(s for s, k in line_shop.SPORT_KEYS.items() if k == sport_key), world.get()["fail"]
            world.add("asked", [world.now().isoformat(), sport])
            if sport in failing:
                failing.remove(sport)
                world.set(fail=failing)
                raise IOError("503 from the provider")
            self.when = world.now()
            out = super().odds(sport_key, books)
            self.spent += out[1]
            world.set(left=self.left)
            return out

    class GitHub:
        def __init__(self, *a):
            pass

        def dispatch(self, workflow, ref="main"):
            world.run(workflow)

        def runs(self, workflow):
            return [r for r in world.get()["runs"] if r["workflow"] == workflow]

    def page(session, now, url=None):
        got = world.page()
        return got["data"], got["published"]

    def read(bet):
        return next((l["american"] for l in price_day.board(world.now(), world.get()["moves"])["insights"]["bets"]["legs"] if str(l["id"]) == bet["id"] and l["at_home"] == (bet["key"] == "home")), None)
    line_shop.OddsClient, workflow_clock.GitHub, decision_log.fetch = Provider, GitHub, page
    line_shop.settle = lambda *a, **k: []
    decision_log.reader = lambda *a: lambda sport, slate, gid: (lambda got: tuple(got) if got else None)(world.get()["results"].get("{}|{}".format(sport, gid)))
    price_checks.espn_reader = lambda *a: read
    closing_prices.reread = lambda session, games, now, left=None: ([dict(g, type="close", schema=1, home_close=c[0], away_close=c[1], source="espn_core_odds", read_at=price_day.stamp(now)) for g in games
                                                          for c in [state["closings"].get("{}|{}".format(g["sport"], g["id"]))] if c], [])
    espn_odds._fetch_events = lambda *a: []
    if argv[0] == "generate_stats.py":
        os.makedirs("output", exist_ok=True)
        data, dark = price_day.board(world.now(), state["moves"]), [sport for sport, builds in state["unloaded"] if builds > 0]
        for part in (data["insights"], data["insights"]["bets"]):       # a league that fails to load is not in the file, and is named (generate_insights)
            for name in ("games", "legs"):
                if name in part:
                    part[name] = [g for g in part[name] if g["sport"] not in dark]
        data["insights"]["games_failed"] = dark
        world.set(unloaded=[[sport, builds - 1] for sport, builds in state["unloaded"]])
        with open(os.path.join("output", "data.json"), "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        return 0
    module = {m.__name__ + ".py": m for m in (line_shop, price_checks, decision_log)}.get(argv[0])
    if module is None:
        module = __import__(argv[0][:-3])
    try:
        return module.main(argv[1:])
    finally:
        datetime.datetime = real


if __name__ == "__main__":
    sys.exit(command(sys.argv[1], sys.argv[2:]))
