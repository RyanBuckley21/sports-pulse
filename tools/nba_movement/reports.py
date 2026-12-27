"""The NBA's injury reports: which one could have been read, what it says, and who it names.

Three rules from docs/nba-movement-plan.md live here, because each has gone wrong before:

1. A report counts only if it was UPLOADED, and is PRINTED and NAMED, at least ten minutes before the
   price was seen. No tolerance the other way. The first study allowed two minutes after its cut-off, and
   7 in 10 of its reports had used some of that (a median 4 seconds, 74 at most).
2. The rule is applied each time a report is chosen, to the stored upload time. A file already on disk gets
   no pass: the first study's cache returned a file without asking.
3. A name is matched only with games ALREADY PLAYED. Nothing later in the season may say who it is.

Standard library only. `pdftotext` (poppler-utils) turns the PDF into words.
"""

import datetime
import email.utils
import json
import os
import re
import subprocess
import unicodedata
from collections import defaultdict
from html import unescape
from zoneinfo import ZoneInfo

EASTERN = ZoneInfo("America/New_York")
BASE = "https://ak-static.cms.nba.com/referee/injury/Injury-Report_"
BUFFER = datetime.timedelta(minutes=10)
OLDEST = datetime.timedelta(hours=3)          # the NBA posts one every 15 minutes this season
STEP = datetime.timedelta(minutes=15)

STATUSES = {"Out", "Doubtful", "Questionable", "Probable", "Available"}
CLUBS = {"Hawks": "ATL", "Celtics": "BOS", "Nets": "BKN", "Hornets": "CHA", "Bulls": "CHI", "Cavaliers": "CLE",
         "Mavericks": "DAL", "Nuggets": "DEN", "Pistons": "DET", "Warriors": "GS", "Rockets": "HOU",
         "Pacers": "IND", "Clippers": "LAC", "Lakers": "LAL", "Grizzlies": "MEM", "Heat": "MIA", "Bucks": "MIL",
         "Timberwolves": "MIN", "Pelicans": "NO", "Knicks": "NY", "Thunder": "OKC", "Magic": "ORL",
         "76ers": "PHI", "Suns": "PHX", "Blazers": "POR", "Kings": "SAC", "Spurs": "SA", "Raptors": "TOR",
         "Jazz": "UTAH", "Wizards": "WSH"}

# The same person under another name. Fixed here, before the start; it names nobody's club.
ALSO_KNOWN_AS = {"enes kanter": "enes freedom", "hansen yang": "yang hansen", "nene hilario": "nene",
                 "carlton carrington": "bub carrington", "kenyon martin": "kj martin"}


# ------------------------------------------------------------ which report

def name_at(when):
    return when.astimezone(EASTERN).strftime("%Y-%m-%d_%I_%M%p")


def candidates(price_at):
    """Report times from the newest that is allowed back to the oldest, as (name, instant)."""
    cut = (price_at - BUFFER).astimezone(EASTERN)
    when = cut.replace(minute=cut.minute - cut.minute % 15, second=0, microsecond=0)
    out = []
    while price_at - when <= OLDEST:
        out.append((name_at(when), when))
        when = (when.astimezone(datetime.timezone.utc) - STEP).astimezone(EASTERN)
    return out


def readable(price_at, named, printed, uploaded):
    """Could this report have been read ten minutes before the price? All three times must say so."""
    cut = price_at - BUFFER
    return all(t is not None and t <= cut for t in (named, printed, uploaded))


def choose(price_at, get):
    """(name, report) of the newest readable report, or (None, None). `get(name)` gives a parsed report
    with `uploaded` and `printed`, or None. It may come from a cache: the test is made here, every time."""
    for name, when in candidates(price_at):
        found = get(name)
        if found and readable(price_at, when, found["printed"], found["uploaded"]):
            return name, found
    return None, None


class Archive:
    """Reports kept in a folder, each with its upload time beside it."""

    def __init__(self, folder, session=None):
        self.folder, self.session, self.known = folder, session, {}
        os.makedirs(folder, exist_ok=True)

    def get(self, name):
        if name not in self.known:
            self.known[name] = self._load(name)
        return self.known[name]

    def _load(self, name):
        path = os.path.join(self.folder, name + ".pdf")
        if not os.path.exists(path + ".json"):
            answer = self.session.get(BASE + name + ".pdf", timeout=30)
            if answer.status_code in (403, 404):
                return None
            answer.raise_for_status()
            if answer.content[:4] != b"%PDF":
                return None
            uploaded = email.utils.parsedate_to_datetime(answer.headers["Last-Modified"])
            with open(path, "wb") as handle:
                handle.write(answer.content)
            with open(path + ".json", "w", encoding="utf-8") as handle:
                json.dump({"uploaded": uploaded.isoformat()}, handle)
        with open(path + ".json", encoding="utf-8") as handle:
            uploaded = datetime.datetime.fromisoformat(json.load(handle)["uploaded"])
        words = subprocess.run(["pdftotext", "-bbox", path, "-"], capture_output=True, text=True, check=True).stdout
        return dict(parse(words), uploaded=uploaded)


# ------------------------------------------------------------ what it says

WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="[\d.]+" yMax="[\d.]+">(.*?)</word>')
HEADS = {"Game": "date", "Matchup": "match", "Team": "team", "Player": "name", "Reason": "reason",
         "Current": "status", "Previous": "previous"}


def parse(text):
    """{"printed": instant, "rows": [(MM/DD/YYYY, club, "Last, First", status)]}. Words are placed by where
    they sit under the headings, so a cell that wraps onto two lines is still one cell."""
    printed, rows, unread, starts, day, club = None, [], 0, None, None, None
    for number, page in enumerate(text.split("<page ")[1:]):
        words = [(float(x), float(y), unescape(w)) for x, y, w in WORD.findall(page)]
        if number == 0:
            top = re.search(r"Report: *(\d\d/\d\d/\d\d) (\d\d:\d\d) ([AP]M)", " ".join(w[2] for w in words[:12]))
            if top:
                printed = datetime.datetime.strptime(" ".join(top.groups()), "%m/%d/%y %I:%M %p").replace(tzinfo=EASTERN)
        line = [w[1] for w in words if w[2] == "Matchup"]
        if line:
            heads, found = [w for w in words if abs(w[1] - line[0]) < 4], {}
            for i, (x, _, word) in enumerate(heads):
                following = heads[i + 1][2] if i + 1 < len(heads) else ""
                key = "time" if word == "Game" and following != "Date" else HEADS.get(word)
                if key and key not in found:
                    found[key] = x
            starts = sorted((x - 3, key) for key, x in found.items())
            words = [w for w in words if w[1] > line[0] + 4]
        if not starts:
            unread += 1
            continue
        cells = defaultdict(list)
        for x, y, word in words:
            under = [key for left, key in starts if left <= x + .01]
            cells[under[-1] if under else "date"].append((x, y, word))
        events = [(y, 0, "day", w) for _, y, w in cells["date"] if re.fullmatch(r"\d\d/\d\d/\d{4}", w)]
        for _, y, w in cells["team"]:
            if w in CLUBS:                    # a wrapped club name ends on the lower line: take it from the upper
                above = [q[1] for q in cells["team"] if 0 < y - q[1] < 12]
                events.append((min(above + [y]) - 1, 1, "club", CLUBS[w]))
        lines = sorted(y for _, y, w in cells["status"] if w in STATUSES)
        for _, y, w in cells["status"]:
            if w in STATUSES:
                near = [q for q in cells["name"] if abs(q[1] - y) <= 6.5 and min(lines, key=lambda r: abs(r - q[1])) == y]
                events.append((y, 2, "row", (" ".join(q[2] for q in sorted(near, key=lambda q: (round(q[1]), q[0]))), w)))
        for _, _, kind, value in sorted(events, key=lambda e: (e[0], e[1])):
            if kind == "day":
                day = value
            elif kind == "club":
                club = value
            elif value[0]:
                rows.append((day, club) + value)
            else:
                unread += 1
    return {"printed": printed, "rows": rows, "unread": unread}


# ------------------------------------------------------------ who it names

def plain(name):
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    name = name.replace(".", "").replace("'", "").replace("-", " ").replace(",", " ")
    return " ".join(re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", name).split())


def spoken(listed):
    """"Martin Jr., Kenyon" -> "kenyon martin"."""
    parts = [p.strip() for p in listed.split(",")]
    return plain(" ".join([parts[-1]] + parts[:-1]))


class Names:
    """Who a listed name is, from box scores of games before that day and nothing else.

    In order: that name at the club this season, in the league this season, in any earlier game, then the
    club's one man with that surname and the first three letters of that first name. Each must fit exactly
    one player. A full name comes before an initial on purpose: before Josh Jackson had played for Memphis,
    an initial alone would have made him Jaren Jackson."""

    def __init__(self, appearances):
        """appearances: (day, season, club, player id, name)."""
        self.first = {k: defaultdict(dict) for k in ("club", "league", "ever", "short")}
        for day, season, club, player, name in appearances:
            name = plain(name)
            if not name:
                continue
            for kind, key in self._keys(season, club, name):
                known = self.first[kind][key]
                known[player] = min(day, known.get(player, day))

    @staticmethod
    def _keys(season, club, name):
        first, last = name.split()[0], name.split()[-1]
        return (("club", (season, club, name)), ("league", (season, name)), ("ever", name),
                ("short", (season, club, last, first[:3])))

    def find(self, season, club, listed, day):
        name = spoken(listed)
        if not name:
            return None
        for spelling in (name, ALSO_KNOWN_AS.get(name)):
            for kind, key in self._keys(season, club, spelling) if spelling else ():
                fits = {p for p, since in self.first[kind].get(key, {}).items() if since < day}
                if len(fits) == 1:
                    return fits.pop()
        return None
