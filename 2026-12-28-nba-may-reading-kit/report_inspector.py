#!/usr/bin/env python3
"""Looks at the injury reports behind the NBA movement study's forecasts, without showing a forecast.

    python3 report_inspector.py reports  --repo REPO --decisions d.json --work FOLDER [--forecasts f.json] [--out new.csv]
    python3 report_inspector.py coverage --repo REPO --decisions d.json --forecasts f.json

`reports` says, for each game with a starting price, which report was used, whether a newer one should have been, and
whether the reports can be read. It checks the reference reports the same way, down to each club of the 356 reference
games. It makes no request to anything. Without --forecasts it says what the folder would give, which is all there is
when the forecast step has crashed.

`coverage` counts the games played with the registered study.py, and how many of them have a forecast. It asks ESPN's
free schedule, as the last step does, and nothing else. If the registered `unverified` gives any reason, that comes
first and is the whole answer: SCHEDULE NOT VERIFIED, wait and try again.

Before either looks at anything, each input file is checked by itself (its period, and every date in every row), and then
the two are checked against each other. Files that do not belong together are refused.

WHAT KEEPS IT BLIND
- d.json, f.json and reference.json are read through `blind`. No number in them is ever turned into a value, and every
  field not on the list KEEP is dropped as it is read. Of a forecast it knows only that there is one.
- Scores, winners and prices in ESPN's schedule are dropped the same way (KEEP_SCHEDULE).
- It never opens the price file, asks for a closing price, or imports model.py.
- An error prints its kind and line, never the data.

It is not part of the registered study and decides nothing. docs/nba-movement-plan.md is the authority. It writes
nothing but the file named with --out, which must be new and outside the repository and the work folder.

Exit code: 0 nothing to look into, 1 something to look into, 2 it could not run, 3 refused, 4 schedule not verified.
"""
import argparse, collections, csv, datetime, hashlib, json, os, re, subprocess, sys
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
FINGERPRINTS = {"reports.py": "eb826a8d6a5cfd07fd1480dce0fc1f8a28ead6563173e20dd9dd02b2cf6468f6",
                "study.py": "5125deba5defed37cb0c3d15c754b221e6945582ce0f769dfa4d8d00520671dc",
                "reference.json": "ad868f1efb64b2b82f7be9cf3ce130011b936f848313fe229c2f234c8751fee5"}
READ_FROM, OPEN_DATA_ENDS = "2027-05-01", "2026-12-21"            # as in study.py
PERIODS = {True: ("2026-11-01", OPEN_DATA_ENDS), False: ("2026-12-28", "2027-04-30")}      # a rehearsal, and the study
EASTERN = ZoneInfo("America/New_York")

KEEP = {"first", "last", "rehearsal", "rows", "event_id", "day", "home", "away", "at", "why_not", "report", "reference_ok",
        "changed_seasons", "box_days", "games", "clubs_with_no_report", "names_not_matched"}
KEEP_SCHEDULE = {"events", "id", "date", "season", "type", "year", "competitions", "status", "completed", "competitors",
                 "homeAway", "team", "abbreviation"}


class Refused(Exception):
    """Its words are safe to print: they are written here and hold no data."""


class NotVerified(Refused):
    """The registered plan's own case: nothing is used up, and it may be tried again when ESPN answers in full."""


# ------------------------------------------------------------------ reading without seeing

def _keep(pairs):
    out = {}
    for key, value in pairs:
        if key == "chance":
            out["has_forecast"] = value is not None
        elif key in KEEP or key.isdigit():         # the digits are game numbers
            out[key] = value
    return out


def blind(path):
    """A file with every number replaced by a word, and every field not in KEEP dropped."""
    hidden = lambda text: "hidden"
    with open(path, encoding="utf-8") as handle:
        return json.load(handle, object_pairs_hook=_keep, parse_float=hidden, parse_int=hidden, parse_constant=hidden)


def blind_schedule(text):
    return json.loads(text, object_pairs_hook=lambda pairs: {k: v for k, v in pairs if k in KEEP_SCHEDULE},
                      parse_float=lambda t: "hidden")


def registered(repo, name, repair=None):
    """A module of the study, only if it is the registered one, or a repair the plan allows and somebody named."""
    path = os.path.join(repo, "tools", "nba_movement", name)
    with open(path, "rb") as handle:
        same = hashlib.sha256(handle.read()).hexdigest() == FINGERPRINTS[name]
    if not same and not (repair and name == "reports.py"):
        raise Refused("{} is not the registered file".format(name))
    if not name.endswith(".py"):
        return path
    if repo not in sys.path:
        sys.path.insert(0, repo)
    import importlib
    module = importlib.import_module("tools.nba_movement." + name[:-3])
    if os.path.realpath(module.__file__) != os.path.realpath(path):
        raise Refused("another copy of {} was loaded".format(name))
    return module


# ------------------------------------------------------------------ do the files belong here, and together

def check_file(name, data, today):
    """One input file by itself, whatever the other one says. The date protection covers every date in it."""
    rows = data.get("rows") if isinstance(data, dict) else None
    if not isinstance(rows, list) or not all(isinstance(r, dict) and isinstance(r.get("event_id"), str) for r in rows):
        raise Refused("the {} file is not one the study writes".format(name))
    try:
        period = tuple(datetime.date.fromisoformat(data[k]).isoformat() for k in ("first", "last"))
        days = [datetime.date.fromisoformat(r["day"]).isoformat() for r in rows]
        priced = [r for r in rows if name == "forecasts" or not r["why_not"]]
        seen = [datetime.datetime.fromisoformat(r["at"].replace("Z", "+00:00")) for r in priced]
        if any(at.tzinfo is None for at in seen):
            raise ValueError
        seen = [at.astimezone(EASTERN).date().isoformat() for at in seen]
        box = [datetime.date.fromisoformat(d).isoformat() for d in data["box_days"].values()] if name == "forecasts" else []
    except (KeyError, TypeError, ValueError, AttributeError):
        raise Refused("a date in the {} file is missing or cannot be read".format(name))
    if today < READ_FROM and max([*period, *days, *seen, *box]) > OPEN_DATA_ENDS:
        raise Refused("the {} file has games after {}, which are not looked at before {}".format(name, OPEN_DATA_ENDS, READ_FROM))
    if period not in PERIODS.values():
        raise Refused("the {} file is for neither the study's period nor the rehearsal's".format(name))
    if name == "decisions" and (not isinstance(data.get("rehearsal"), bool) or period != PERIODS[data["rehearsal"]]):
        raise Refused("the decisions file says rehearsal and has the study's period, or the other way round")
    outside = sum(not period[0] <= d <= period[1] for d in days)
    if outside or any(at != r["day"] for at, r in zip(seen, priced)):
        raise Refused("the {} file has rows outside its own period, or priced on another day than the game's".format(name))
    if len({(r["event_id"], r["day"]) for r in rows}) != len(rows):
        raise Refused("the {} file has the same game and day twice".format(name))


def check_pair(asked, built):
    """The forecast program writes one line for each game with a starting price, with that price's time."""
    if (built["first"], built["last"]) != (asked["first"], asked["last"]):
        raise Refused("one file is a rehearsal's and the other is the study's")
    priced = {(r["event_id"], r["day"]): r["at"] for r in asked["rows"] if not r["why_not"]}
    made = {(r["event_id"], r["day"]): r["at"] for r in built["rows"]}
    if priced != made:
        raise Refused("the forecasts were made from other decisions: {} priced games have no line, {} lines have no priced game, "
                      "{} are for another price time".format(len(priced.keys() - made.keys()), len(made.keys() - priced.keys()),
                                                             sum(priced[k] != made[k] for k in priced.keys() & made.keys())))


# ------------------------------------------------------------------ one report

LINE = re.compile(r",.*?\s{2,}(Out|Doubtful|Questionable|Probable|Available)(\s|$)")
LEAGUE_CODE = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}


def pdf_words(path, how):
    done = subprocess.run(["pdftotext", how, path, "-"], capture_output=True, text=True, errors="replace")
    return None if done.returncode else done.stdout


class Folder:
    """What the program saved. Nothing is fetched."""

    def __init__(self, folder, reports):
        self.folder, self.reports, self.known = folder, reports, {}

    def look(self, name):
        if name not in self.known:
            self.known[name] = self._look(name)
        return self.known[name]

    def _look(self, name):
        path = os.path.join(self.folder, name + ".pdf")
        if not os.path.exists(path + ".json"):
            return {"state": "missing"}
        try:
            with open(path + ".json", encoding="utf-8") as handle:
                uploaded = datetime.datetime.fromisoformat(json.load(handle)["uploaded"])
            if uploaded.tzinfo is None:
                raise ValueError
        except (OSError, ValueError, KeyError, TypeError):
            return {"state": "damaged", "why": "its time file cannot be read"}
        words = pdf_words(path, "-bbox") if os.path.exists(path) else None
        if words is None:
            return {"state": "damaged", "why": "pdftotext cannot open it"}
        got, page = self.reports.parse(words), pdf_words(path, "-layout") or ""
        return {"state": "saved", "uploaded": uploaded, "printed": got["printed"], "rows": len(got["rows"]), "unread": got["unread"],
                "lines": sum(bool(LINE.search(x)) for x in page.splitlines()), "listed": {(r[0], r[1]) for r in got["rows"]}, "text": page}

    def faults(self, name):
        """What is wrong with the reading of a saved report, whatever game it is for."""
        r = self.look(name)
        if r["state"] != "saved":
            return [r["state"] + (": " + r["why"] if "why" in r else "")]
        out = []
        if r["printed"] is None:
            out.append("no printed time")
        if not r["rows"]:
            out.append("NO PLAYER ROWS")
        if r["unread"]:
            out.append("partly read: {} parts unread".format(r["unread"]))
        if r["lines"] != r["rows"]:
            out.append("partly read: {} player rows, and {} by a second way of counting".format(r["rows"], r["lines"]))
        return out

    def club(self, name, day, club, other):
        """Why a club has no rows for its game: (needs a look, words). None if it has rows."""
        r, nick = self.look(name), {v: k for k, v in self.reports.CLUBS.items()}
        listed = datetime.date.fromisoformat(day).strftime("%m/%d/%Y")
        if (listed, club) in r["listed"]:
            return None
        if club not in nick or other not in nick:
            return True, "{}: not a club name this knows".format(club)
        at, found = None, []
        marks = list(re.finditer(r"\b\d\d/\d\d/\d{4}\b|\b[A-Z]{3}@[A-Z]{3}\b", r["text"]))
        for i, mark in enumerate(marks):
            if "/" in mark.group():
                at = mark.group()
            elif at == listed and set(mark.group().split("@")) == {LEAGUE_CODE.get(c, c) for c in (club, other)}:
                following = [m.start() for m in marks[i + 1:]]
                found.append(r["text"][mark.end():following[0] if following else None])
        if not found:
            return True, "{}: its game is not in the report".format(club)
        text = " ".join(found)
        if not re.search(r"\b" + nick[club] + r"\b", text):
            return False, "{}: the league has no entry for it".format(club)
        if re.search(nick[club] + r"\s+NOT YET SUBMITTED", text):
            return False, "{}: NOT YET SUBMITTED".format(club)
        return True, "{}: IN THE PDF AND NOT READ".format(club)


# ------------------------------------------------------------------ the two commands

def inspect(asked, folder, reports, built=None):
    """(one row a game with a starting price). `look` is what somebody must look into, `note` is only said."""
    made = {(r["event_id"], r["day"]): r for r in built["rows"]} if built else {}
    out = []
    for r in asked["rows"]:
        if r["why_not"]:
            continue
        look, note, at = [], [], datetime.datetime.fromisoformat(r["at"].replace("Z", "+00:00"))
        names, use = reports.candidates(at), None
        for name, when in names:
            got = folder.look(name)
            if got["state"] == "damaged":
                look.append("{} {}: the program stops here".format(name, folder.faults(name)[0]))
                break                              # it never asks for an older one
            if got["state"] == "missing":
                look.append(name + " missing")
            elif reports.readable(at, when, got["printed"], got["uploaded"]):
                use = name
                break
            elif got["printed"] is None:
                look.append(name + " no printed time")
            else:
                note.append(name + " was up too late: rightly passed over")
        mine = made.get((r["event_id"], r["day"]))     # check_pair has seen to it that there is one
        if built:
            if mine.get("why_not") and "report" not in mine:
                note.append("no forecast: " + mine["why_not"])         # said by the program before it reached a report
                look = []
                use = None
            elif mine.get("report") != use:
                look.append("the program used {}, and the folder now gives {}".format(mine.get("report"), use))
                use = mine.get("report")
        if use and folder.look(use)["state"] == "saved":
            look += [use + " " + f for f in folder.faults(use)]
            for club, other in ((r["home"], r["away"]), (r["away"], r["home"])):
                said = folder.club(use, r["day"], club, other)
                if said:
                    (look if said[0] and folder.look(use)["rows"] else note).append(said[1])
        elif built and mine and "report" in mine and use is None:
            look.append("no report can be used")
        elif not built and look and all(x.endswith(" missing") for x in look) and use is None:
            look, note = [], ["nothing saved yet"]  # the program has not reached this game, or every report was refused
        place = [n for n, _ in names]
        out.append({"event_id": r["event_id"], "day": r["day"], "clubs": r["away"] + "@" + r["home"], "newest_allowed": place[0],
                    "used": use or "", "minutes_older": 15 * place.index(use) if use in place else "",
                    "player_rows": folder.look(use).get("rows", "") if use else "",
                    "forecast_made": "" if not built else "yes" if mine and mine.get("has_forecast") else "no",
                    "look_into": "; ".join(look), "note": "; ".join(note)})
    return out


def reference_faults(games, folder):
    """({report: what to look into}, how often each harmless thing was said). `games` are the frozen reference games, and
    each club of each one is looked for in its report, as for a game of the study."""
    bad, said = {}, collections.Counter()
    for name in sorted({g["report"] for g in games}):
        found = folder.faults(name)
        if folder.look(name)["state"] == "saved":
            for g in (g for g in games if g["report"] == name):
                for club, other in ((g["home"], g["away"]), (g["away"], g["home"])):
                    why = folder.club(name, g["day"], club, other)
                    if why and why[0] and folder.look(name)["rows"]:
                        found.append(why[1])
                    elif why:
                        said[why[1].split(": ", 1)[1]] += 1
        if found:
            bad[name] = found
    return bad, said


def say_reports(asked, rows, folder, reference, built):
    print("period {} to {}{}; games with a starting price {}".format(asked["first"], asked["last"],
          " (REHEARSAL)" if asked.get("rehearsal") else "", len(rows)))
    ages = collections.Counter(r["minutes_older"] for r in rows)
    print("used the newest allowed report {}; an older one {}; none {}".format(
        ages[0], sum(n for a, n in ages.items() if a not in (0, "")), ages[""]))
    for a in sorted(a for a in ages if a not in (0, "")):
        print("  {} minutes older: {}".format(a, ages[a]))
    if built:
        print("reference forecasts: {}; earlier seasons changed: {}".format(
            "pass" if built.get("reference_ok") is True else "FAIL", ", ".join(built.get("changed_seasons") or []) or "none"))
    print("\nREFERENCE REPORTS: {} named, for {} games".format(len({g["report"] for g in reference}), len(reference)))
    bad, quiet = reference_faults(reference, folder)
    for n, why in bad.items():
        print("  {}: {}".format(n, "; ".join(why)))
    print("  to look into: {}".format(len(bad) or "none"))
    print("  said of a club, and nothing to do: " + ("; ".join("{} ({})".format(k, n) for k, n in quiet.most_common()) or "nothing"))
    games = [r for r in rows if r["look_into"]]
    print("\nGAMES to look into: {}{}".format(len(games) or "none", " (each one is in the --out file)" if games else ""))
    why = collections.defaultdict(list)
    for r in games:
        for x in r["look_into"].split("; "):
            why[x].append(r)
    for x, these in sorted(why.items()):
        print("  {}: {} game{}, first {} {}".format(x, len(these), "s" if len(these) > 1 else "", these[0]["day"], these[0]["clubs"]))
    if not built and games:
        print("  (no forecasts file yet, so missing can also mean that the program has not asked for it)")
    fetch = sorted({n for r in rows for n in re.findall(r"(\d{4}-\d\d-\d\d_\d\d_\d\d[AP]M) missing", r["look_into"])} | {n for n, w in bad.items() if w == ["missing"]})
    print("\nReports a new run would ask for again: {}".format(len(fetch) or "none"))
    said = collections.Counter(re.sub(r"^(\d{4}-\S+ |[A-Z]{2,4}: )", "", x) for r in rows for x in r["note"].split("; ") if x)
    print("Said, and nothing to do: " + ("; ".join("{} ({})".format(k, n) for k, n in said.most_common()) or "nothing"))
    return bool(games or bad)


def coverage(asked, built, study, get=None):
    """The registered count of games played, set beside the forecasts that exist. No closing price is asked for: every
    one is taken as there, so this is the most that the last step can find."""
    rehearsal = asked.get("rehearsal") is True
    if get is None:
        import espn_dates, requests
        session = requests.Session()

        def get(month):
            for attempt in range(3):
                try:
                    answer = session.get(study.SCHEDULE, params={"dates": month, "limit": espn_dates.SCOREBOARD_LIMIT}, timeout=30)
                    answer.raise_for_status()
                    return blind_schedule(answer.text)
                except (requests.RequestException, ValueError):
                    if attempt == 2:
                        raise NotVerified("ESPN's schedule for {} did not come".format(month))
    try:
        events = study.season_events(asked["last"] if rehearsal else None, get)
    except RuntimeError as why:                    # the registered function's own words: a month and a count
        raise NotVerified(str(why))
    count = study.count_played(events, asked["first"], asked["last"], built["box_days"], whole=not rehearsal)
    forecasts = {(r["event_id"], r["day"]): dict(r, chance=.5 if r.get("has_forecast") else None) for r in built["rows"]}
    usable, why = study.assemble(asked["rows"], forecasts, collections.defaultdict(lambda: .5, {r["event_id"]: .5 for r in asked["rows"]}), count["played"])
    total = len(count["played"]) + count["absent"]
    need = next((n for n in range(study.MIN_GAMES, total + 1) if n / total >= study.MIN_COVERAGE), None)
    return {"count": count, "have": len(usable), "why": why, "total": total, "need": need, "doubt": study.unverified(count, len(usable)), "rehearsal": rehearsal}


def say_not_verified(why):
    print("SCHEDULE NOT VERIFIED: {}".format(why))
    print("Wait, and try again on another day, as the registered plan allows. The last step would stop too, before any slope,")
    print("so nothing is used up. This is NOT the ending Record incomplete: do not file one.")
    return 4


def say_coverage(c):
    """The answer first. The registered `unverified` goes before every number, because a count that cannot be relied on
    can be neither enough nor too few."""
    if c["doubt"]:
        code = say_not_verified(c["doubt"])
    elif c["rehearsal"]:
        code = 0
        print("REHEARSAL: the share below says nothing about the reading, because most old games had no price in the window")
    elif c["need"] is None or c["have"] < c["need"]:
        code = 1
        print("NOT ENOUGH: {} are needed. The last step WOULD SHOW A SLOPE and the finding would be Record incomplete".format(
            c["need"] or "300 of at least 300 played"))
        if c["count"]["absent"]:
            print("The schedule also lacks {} finished games: try again on another day before anything is filed".format(c["count"]["absent"]))
    else:
        code = 0
        print("ENOUGH SO FAR: {} are needed, so up to {} closing prices could be missing".format(c["need"], c["have"] - c["need"]))
    print("games played by the registered count: {} on the schedule + {} absent from it = {}".format(len(c["count"]["played"]), c["count"]["absent"], c["total"]))
    print("  " + "; ".join(c["count"]["notes"]))
    print("with a forecast, on the day the schedule gives: {} ({:.1%})".format(c["have"], c["have"] / c["total"] if c["total"] else 0))
    for reason, n in sorted(c["why"].items(), key=lambda x: -x[1]):
        print("  left out, {}: {}".format(reason, n))
    return code


def main(argv=None, today=None, get=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("reports", "coverage"))
    parser.add_argument("--repo", required=True)
    parser.add_argument("--decisions", required=True)
    parser.add_argument("--forecasts")
    parser.add_argument("--work", help="the forecast program's work folder (reports)")
    parser.add_argument("--out", help="a new CSV with a line a game (reports)")
    parser.add_argument("--repair", metavar="PR", help="the approved pull request that repaired reports.py")
    args = parser.parse_args(argv)
    today = today or datetime.datetime.now(EASTERN).date().isoformat()
    try:
        repo = os.path.realpath(args.repo)
        asked, built = blind(args.decisions), blind(args.forecasts) if args.forecasts else None
        check_file("decisions", asked, today)
        if args.forecasts:
            check_file("forecasts", built, today)
            check_pair(asked, built)
        if args.command == "coverage":
            if not built:
                raise Refused("coverage needs --forecasts")
            return say_coverage(coverage(asked, built, registered(repo, "study.py"), get))
        if not args.work or not os.path.isdir(args.work):
            raise Refused("reports needs --work, the forecast program's folder")
        if args.out:
            place = os.path.realpath(args.out)
            if os.path.exists(place) or any(os.path.commonpath([place, os.path.realpath(x)]) == os.path.realpath(x) for x in (repo, args.work)):
                raise Refused("--out must be a new file outside the repository and the work folder")
        reports = registered(repo, "reports.py", args.repair)
        reference = list(blind(registered(repo, "reference.json"))["games"].values())
        folder = Folder(os.path.join(args.work, "reports"), reports)
        rows = inspect(asked, folder, reports, built)
        found = say_reports(asked, rows, folder, reference, built)
        if args.out:
            with open(args.out, "x", newline="", encoding="utf-8") as handle:
                table = csv.DictWriter(handle, ["event_id", "day", "clubs", "newest_allowed", "used", "minutes_older", "player_rows", "forecast_made", "look_into", "note"])
                table.writeheader()
                table.writerows(rows)
        return int(found)
    except NotVerified as why:
        return say_not_verified(why)
    except Refused as why:
        print("refused: {}".format(why))
        return 3
    except Exception as why:                       # its words could hold data, so only its kind and place are said
        spot = why.__traceback__
        while spot.tb_next and spot.tb_next.tb_frame.f_code.co_filename == __file__:
            spot = spot.tb_next
        print("could not run: {} at line {}".format(type(why).__name__, spot.tb_lineno))
        return 2


if __name__ == "__main__":
    sys.exit(main())
