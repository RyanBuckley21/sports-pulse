"""Append-only, change-only storage, and the reader that answers "what was
known at this instant?".

THE TWO RULES EVERYTHING HERE FOLLOWS

1. A FACT IS DATED BY WHEN WE SAW IT (`seen_at`), never by when it was true.
   The source's own date is kept beside it (`source_time`) and is not trusted
   for ordering: a feed can publish "Out, Dec 19" on December 21, and a model
   that read it as known on the 19th would be using the future.

2. NO REPORT IS NOT A CLEAN BILL. Rows are written only when something changes,
   so silence is ambiguous on its own. Every collection therefore also writes a
   run row saying whether each source answered. `known_at` returns None
   ("unknown") for a source that has not answered recently, and an empty dict
   ("it answered, and lists nobody") only when it has.
"""

import datetime
import json
import os

UTC = datetime.timezone.utc
RUNS = "runs.jsonl"


def stamp(when=None):
    when = when or datetime.datetime.now(UTC)
    return when.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def instant(text):
    """An aware datetime. Raises on a stamp with no zone: guessing one is how a
    fact gets dated to the wrong side of a kickoff."""
    when = datetime.datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    if when.tzinfo is None:
        raise ValueError("timestamp without a zone: {!r}".format(text))
    return when.astimezone(UTC)


def read(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def append(path, rows):
    """Add rows to the end. There is no function here that rewrites a file."""
    if not rows:
        return
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")


def latest(rows, source, scope, before=None):
    """{key: newest row} for one source and scope, in file order, up to and
    including `before`. Never keyed on `key` alone: ESPN numbers athletes per
    sport, so "ATL|2490149" can be a Hawk and a Falcon."""
    out = {}
    for row in rows:
        if (row["source"], row["scope"]) == (source, scope) and (
                before is None or instant(row["seen_at"]) <= before):
            out[row["key"]] = row
    return out


def changes(existing, facts, seen_at, source, scope):
    """The rows to append so the file reflects `facts`.

    existing  every row already on file
    facts     {key: {field: value}} the source lists right now
    scope     the part of the file this answer speaks for (a sport, a club). A
              key inside it that is no longer listed gets a "cleared" row; keys
              outside it are left alone, because this answer says nothing
              about them.

    Only `facts` fields are compared, so a new `source_time` alone (a feed
    re-stamping an unchanged status) is a change and is kept: it says the
    status was reaffirmed."""
    mine = latest(existing, source, scope)
    out = []
    for key, fact in sorted(facts.items()):
        old = mine.get(key)
        if old is None or old["event"] == "cleared":
            event = "new"
        elif old["fact"] != fact:
            event = "changed"
        else:
            continue
        out.append({"key": key, "source": source, "scope": scope, "seen_at": seen_at,
                    "event": event, "fact": fact})
    for key, old in sorted(mine.items()):
        if key not in facts and old["event"] != "cleared":
            out.append({"key": key, "source": source, "scope": scope, "seen_at": seen_at,
                        "event": "cleared", "fact": old["fact"]})
    return out


def run_row(seen_at, source, scope, ok, listed=0, changed=0, error=None, updated=None):
    """`updated` is the source file's own age, where its host gives one. It says
    how stale an answer was; it is never the time a fact became known."""
    return {"seen_at": seen_at, "source": source, "scope": scope, "ok": bool(ok),
            "listed": listed, "changed": changed, "error": None if ok else str(error)[:240],
            "source_updated": updated}


def known_at(rows, runs, source, scope, when, max_age_hours):
    """{key: fact} as known at `when`, or None when it was not known.

    None  the source has no successful answer in the `max_age_hours` before
          `when`. The caller must treat this as UNKNOWN, never as healthy.
    {}    the source answered and listed nothing for this scope."""
    oldest = when - datetime.timedelta(hours=max_age_hours)
    fresh = [r for r in runs if r["source"] == source and r["scope"] == scope and r["ok"]
             and oldest <= instant(r["seen_at"]) <= when]
    if not fresh:
        return None
    return {k: dict(r["fact"], seen_at=r["seen_at"])
            for k, r in latest(rows, source, scope, when).items() if r["event"] != "cleared"}
