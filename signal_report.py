#!/usr/bin/env python3
"""How did yesterday's top Signal Score picks actually do?

A standalone reporting CLI. It reads the picks that `betting_signals.py` already
generated (out of the committed data/insights.games.json store) and grades them
against real outcomes from the MLB StatsAPI. It does NOT change, re-run, or
re-derive how picks are made: betting_signals and implied_total are imported
read-only (only for ranking) or not at all, and nothing this script writes is
ever read back by the generator.

    python3 signal_report.py                      # yesterday (US/Eastern)
    python3 signal_report.py --date 2026-07-22
    python3 signal_report.py --date 2026-07-21 --rev f27b478

The all-time record
-------------------
Each report appends to data/signal_report_history.jsonl and prints the standing
record across every date reported so far.

ONE ROW PER PICK, not per-date totals. A row carries the pick (matchup, gamePk,
market, side, Signal Score, flags) and an `observed` block: the raw box-score
numbers every grading rule reads. That grain is what keeps later questions
answerable -- how moneyline picks have done, whether 90+ scores outperform 60s --
and, because the raw numbers are stored rather than only the verdict, a CHANGED
grading rule can be re-applied to old rows for free. Storing verdicts alone
would have frozen every row at whatever rule was in force the day it was
written; the estimate-tie rule has already changed once. Aggregates are computed
on every read and never stored as truth.

Append-only JSONL, like data/training/*.jsonl: rows are added, never rewritten,
so two machines reporting different dates merge cleanly. Re-reporting a date
appends a new run rather than editing the old one, and reads take only each
date's most recent run_id -- so a day reported early with picks still PENDING
and reported again once they finish counts once. A LATER RUN MAY ADD TO A DATE AND
NOT TAKE BACK FROM IT: one that would is refused whole (compare_runs) unless a
person says why (--supersede), and one that says nothing new is not written. A run
goes on file whole or not at all (append_ledger), and only when what is on file for
its date could be read (history_of).

A date with nothing to grade is written down explicitly rather than left as an
absence: `no_picks` (a store, but no market cleared the bar) and `no_store` (no
committed store covers that date -- the common case, since the generator only
runs when someone runs it). Both are reported as gaps, never as losses. A date
with no row at all means the report was simply never run for it. A gap is
written down ONCE: a later run that rediscovers a date already answered -- by
picks or by a status row -- reports that and exits clean rather than appending a
duplicate and failing again.

Only a canonical run is recorded: `--all-markets` or a moved `--min-score`
change the pick set, and `--store` points at a fixture rather than the project's
own store, so any of those would mix incomparable denominators into one number.
Such runs still DISPLAY the all-time record, with a note saying why they were
not added to it. `--no-record` opts out explicitly. Assumed-line results are
never recorded at all.

The pick set
------------
One pick per game: the game's `standout` market -- the highest Signal Score that
clears `betting_signals.mlb.standout_threshold` (17) -- ranked by score. This is
the same selection `betting_signals.top_market()` makes and the same one the UI
ranks games by, so the report and the site never disagree about what the pick
was. `--all-markets` widens to every market carrying a lean at or above
`--min-score` instead (noisier, but no longer duplicative: run_line once carried
byte-identical weights to moneyline, and nrfi_yrfi to first_five_total, so each
repeated the other's row verbatim. run_line has its own split now, and
first_five_total has been retired outright, so nothing doubles up).

Rows are keyed by gamePk, never by matchup string: split doubleheaders put the
same matchup on the slate twice (PIT@NYY and BAL@BOS both appear twice on
2026-07-22), and a matchup key would collide.

Two records, never one number
-----------------------------
There are no betting lines anywhere in this project -- an explicit, documented
deferral (docs/mlb-availability-field-map.md, docs/sports-pulse-schema.md). What
a pick can be graded against therefore differs by market, and the report keeps
the resulting records SEPARATE rather than blending them into one percentage:

  * OUTCOME-GRADED -- moneyline, first-five moneyline, first-inning runs. These
    resolve from the box score against what actually happened in the world.

  * ESTIMATE-GRADED -- game total and team total, when the store carries the run
    estimate. First-five total was a third until it was retired as a scored
    market (see the timeline below). Rows already in the ledger stay gradeable,
    and every grading path for it further down is deliberately kept for that
    reason, but no NEW first_five_total pick is produced.

    `_attach_estimates` (fetchers/mlb.py) mutates the standout in place with
    implied_total's `point`/`low`/`high`, and generate_insights writes that
    standout to the store, so the number displayed beside the pick is
    recoverable. Grading a total against it asks "did the lean
    agree with the model's own point estimate, against reality" -- a calibration
    check on our own number, NOT evidence of a predictive edge against a market.
    That is a weaker claim than an outcome-graded row makes, so it gets its own
    tally.

    AND IT IS NOT A TUNING TARGET. The estimate-graded record is real and stays,
    but it must never be used as ground truth for fitting weights, because it is
    measurably skewed against the direction the model itself leans: as of
    2026-08-02 its Over picks are 1-10 (9%) while its Under picks are 7-12 (37%),
    on the same rows. The two halves of that comparison are not independent.
    betting_signals' total lean is a deviation from a fixed league-average
    constant, while the `point` it is graded against comes from implied_total's
    matchup-specific model (each team scored against the SPECIFIC opponent's
    blended staff) -- so the same input that pushes a lean Over has frequently
    already raised the number that lean has to clear. Fitting weights to this
    record would therefore optimise for agreeing with implied_total, and bake in
    the exact skew the record is currently reporting. It can tell you whether our
    own number tracks reality; it cannot tell you which way to lean against it.

    AND IT SPANS SEVERAL MODELS. The inputs feeding both the lean and the `point`
    changed twice on 2026-08-02. The ledger has no `schema_version` -- unlike
    data/training/*.jsonl, which carries one for exactly this reason -- so its rows
    cannot be told apart after the fact except by date:

      PR #22  c31d426   team OPS: home/road split -> combined 14-day window.
                        Moved the standout on 52 of the 96 games checked.
      PR #24            every rate input shrunk toward a baseline by its own
                        sample size, with each k measured against this repo's own
                        data (OPS k=1855 PA, starter ERA k=141 IP, bullpen k=289
                        IP toward the team's own season-to-date value); bet-type
                        weights made reliability-proportional; standout_threshold
                        50 -> 20 to hold the slate size steady across the change.
      PR #26            season_series measured and DROPPED from the weighted set
                        (r=-0.02 against real results, incremental p=0.291, absent
                        in 29% of games). moneyline, run_line and
                        first_five_moneyline reweighted across the remaining three
                        families; standout_threshold 20 -> 15.
      PR #27            first_five_total RETIRED as a scored market. Its lean and
                        the `point` it was graded against are different functions
                        of the same four raw inputs, so the lean correlates +0.78
                        with its own target's bar: a stronger lean raises the
                        number it must clear. Measured r=-0.0199, 95% CI
                        [-0.077, +0.037] over 1,199 games. That circularity sits
                        in the target definition, so no reweighting could fix it.
                        nrfi_yrfi reduced to combined_starter_era alone (its OPS
                        term measured r=+0.0169, CI spanning zero, and the blend
                        scored WORSE than starter ERA by itself);
                        standout_threshold 15 -> 17.

    (An interim PR #23 shipped the same shrinkage with borrowed player-level
    constants and was closed unmerged, superseded by #24's measured ones. No
    ledger row was ever written under it.)

    So a row's verdict is only comparable to another row's if both sit on the same
    side of both changes. Read any span crossing 2026-08-02 as several records
    rather than one, and treat the Over/Under figures above as describing the rows
    they were actually measured on, which predate all of it.

A total whose store predates the estimate work (data/insights.games.json at
73615c8, the 2026-07-22 slate, was committed ten commits before it) carries no
number and stays UNPRICED, listed with its actual runs but in neither record.
Run lines are UNPRICED permanently: implied_total produces totals, and a run line
is a margin. `--all-markets` rows other than the standout are UNPRICED too, since
the store keeps `betting_signals` and `standout` but not `signal_scores`.

`--assume-lines` additionally grades what is left against conventional round
numbers (8.5 / 4.5 / 4.5 / -1.5). Those are invented, so they form a THIRD tally
and never touch the other two. It is opt-in and labeled in the header.
"""

import argparse
import datetime
import json
import os
import random
import re
import subprocess
import sys

import requests
import yaml

import espn_odds
import slate_clock      # the shared slate-date definition -- see yesterday_et
import betting_signals  # read-only: ranking (list_markets / top_market)
import cfb_grading      # the same, for CFB -- see SPORT_ADAPTERS
import nfl_grading      # the same, for NFL -- see SPORT_ADAPTERS
import epl_grading      # the same, for EPL -- see SPORT_ADAPTERS
import nba_grading      # the same, for NBA -- see SPORT_ADAPTERS
import nba_signals      # read-only: NBA's ranking (list_markets / top_market)
import parlay_boost     # read-only: fair_prob, the Bets tab's de-vig, for market_band_lines

CONFIG_PATH = "config.yaml"
STORE_PATH = "data/insights.games.json"
LEDGER_PATH = "data/signal_report_history.jsonl"
# The sport to grade, resolved per invocation via --sport (see parse_args) --
# NOT a fixed-at-import global. DEFAULT_SPORT_KEY only supplies the CLI default,
# so a bare `python3 signal_report.py` still grades MLB exactly as it always has.
#
# A SECOND SPORT NOW SHIPS. This comment used to say rows carried no sport tag
# and that this was "a real gap for whenever a second sport's grading actually
# ships" -- both halves are settled: build_pick_rows and build_status_row stamp
# `sport` on every row they write, and _row_sport reads a row written before
# that field existed as mlb, which it was. EPL grades through SPORT_ADAPTERS
# and writes rows tagged "epl" into the same ledger.
DEFAULT_SPORT_KEY = "mlb"

# Reference lines used ONLY under --assume-lines. These are conventional round
# numbers, not real market lines, and not derived from anything in this repo.
ASSUMED_LINES = {"game_total": 8.5, "team_total": 4.5, "first_five_total": 4.5}
ASSUMED_RUN_LINE = 1.5  # picked side assumed to be laying it (win by 2+)

# Markets that cannot resolve without a line (see module docstring).
UNPRICED_MARKETS = ("game_total", "first_five_total", "team_total", "run_line")

# Narrower labels than insights_ui's, to keep a row inside a terminal width.
SHORT_LABELS = {"first_five_moneyline": "First Five ML", "nrfi_yrfi": "First-Inning Runs"}

# Verdicts that count toward a record. Everything else is listed and explained,
# but never folded into a hit rate.
GRADED = ("HIT", "MISS")
# Verdicts that a later re-run could still turn into a real result.
RERUNNABLE = ("PENDING",)
# Verdicts read off a final score. UNPRICED is one: the game is over and there is
# no number to grade it against.
FINISHED = GRADED + ("PUSH", "UNPRICED")

# WHAT MAKES A LATER ROW THE SAME PICK as the one on file for that game. All of it
# comes from the store, so one store read twice cannot differ, and in the ledger to
# 2026-12-27 no re-grade from the same build ever did. A row written before a field
# existed is not held to it. `flags` is here because the reports sort picks by it.
PICK_TERMS = ("away", "home", "bet_type", "side", "point", "score", "flags", "price", "odds", "clv_first")
# What `observed` holds besides numbers off the scoreboard. ESPN rewords "Final" to
# "Final/OT" with the score unchanged, and that is not a corrected score.
NOT_SCORES = ("state", "neutral_site")
# The phase of a game its feed did not classify. Not None, which reads as regular.
PHASE_UNKNOWN = "unknown"

# What a graded row was measured against. These are kept in separate records:
# "beat reality" and "agreed with our own estimate" are different claims, and one
# blended percentage would quietly average them. Order = display order.
BASES = ("outcome", "estimate", "assumed")
BASIS_LABEL = {"outcome": "Outcome-graded", "estimate": "Estimate-graded",
               "assumed": "Assumed-line-graded"}
BASIS_SUFFIX = {"outcome": "", "estimate": " (est)", "assumed": " (asm)"}

EXIT_OK, EXIT_PENDING, EXIT_USAGE, EXIT_REFUSED = 0, 1, 2, 3


# --------------------------------------------------------------------------- #
# inputs: config, store, schedule
# --------------------------------------------------------------------------- #

def load_config(path=CONFIG_PATH):
    with open(path) as f:
        return yaml.safe_load(f)


def configured_game_sports(config):
    """The sports config.yaml asks to build scored picks for, as written, or
    None when it names none (then every registered builder is meant).

    THE ONE DEFINITION OF THE PICKS GATE. generate_insights._active_game_sports
    calls this and filters the result to its GAME_BUILDERS; it lives here,
    rather than there, because generate_insights imports this module and the
    grader cannot import it back. Until 2026-10-25 the grader read neither
    gate at all (0 occurrences of either key in this file), which was harmless
    while every graded sport was also active and stopped being harmless the
    day MLB was stood down -- see is_game_sport_active.

    Resolution, unchanged from when it lived only in generate_insights:
    `active_game_sports` when the key is PRESENT, an empty list included (the
    explicit kill switch -- hence `is None`, not `or`); else `active_sports`,
    with its pre-existing `or` semantics (an empty one widens to everything).
    """
    cfg = config or {}
    configured = cfg.get("active_game_sports")
    if configured is None:
        configured = cfg.get("active_sports") or None
    return None if configured is None else list(configured)


def is_game_sport_active(config, sport_key):
    """Whether `sport_key`'s scored picks are switched on. A sport left out of
    the gate is STOOD DOWN, not deleted: its ledger rows stay in the record
    and its last committed partition is left frozen (generate_insights only
    touches the partitions of sports it attempts), so a pick it shipped before
    the flip is still on disk to be graded. See main()."""
    configured = configured_game_sports(config)
    return configured is None or sport_key in configured


def load_store(path, rev=None):
    """The insights game store, from the working tree or from a git revision.

    `--rev` matters because the store is pruned to a single slate on every
    generate_insights run and the deploy workflow never commits it (it holds
    `permissions: contents: read`), so any date but the most recently committed
    one lives only in git history.
    """
    if rev:
        spec = "{}:{}".format(rev, path)
        try:
            raw = subprocess.run(["git", "show", spec], check=True,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout
        except subprocess.CalledProcessError as e:
            lines = e.stderr.decode().strip().splitlines()
            die("cannot read {} ({})".format(spec, lines[-1] if lines else "git show failed"))
        return json.loads(raw)
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        die("no store at {}".format(path))


def _sport_partition(raw_store, sport_key):
    """One sport's flat {gamePk: entry} partition out of the committed games
    store, which is sport-keyed on disk ({sport: {gamePk: entry}}, matching
    data.json's own `sports` dict -- see generate_insights.GAME_BUILDERS).

    A `--rev` pointed at a commit before the sport-keyed migration still
    returns the store's OLD flat shape (git history does not rewrite itself
    retroactively), so this detects that case -- a top-level value that is
    itself a per-game entry (carries "away"/"home") rather than a
    further-nested {gamePk: entry} map -- and treats the whole thing as an
    implicit "mlb" partition, the only sport that ever wrote to this store
    before the migration. A store that is already nested reads normally.
    """
    if not raw_store:
        return {}
    sample = next(iter(raw_store.values()))
    if isinstance(sample, dict) and ("away" in sample or "home" in sample):
        return raw_store if sport_key == "mlb" else {}
    return raw_store.get(sport_key, {})


# 3 (2026-09-24): pick rows carry `season_phase` -- see build_pick_rows. Rows
# without it are all regular season (read via _row_phase); nothing checks this
# number, it labels which rows can answer the question.
# 4 (2026-10-29): pick rows carry `clv_first`/`clv_first_delta`, movement from
# the store's `odds_first_seen` rather than the book's open. Rows below 4 have
# none; their `clv` is book-open only and is NOT a model result -- see
# clv_record_lines.
SCHEMA_VERSION = 4

# Per-date outcomes the ledger distinguishes. A date with no entry at all means
# the report was never run for it -- which is why "the store had nothing" and
# "no market cleared the bar" are written down as facts rather than left as the
# same silence.
STATUS_RECORDED, STATUS_NO_PICKS, STATUS_NO_STORE = "recorded", "no_picks", "no_store"


def _now_iso():
    return (datetime.datetime.now(datetime.timezone.utc)
            .replace(microsecond=0).isoformat().replace("+00:00", "Z"))


def _warn_unreadable(path, bad):
    """Say so, loudly and every run, when rows are being dropped.

    A skipped line is silently missing picks from the all-time record -- the
    exact shape of masked failure the capture workflow's exit-code handling
    exists to prevent. A truncated append (crash mid-write, full disk) looks
    identical to a clean file unless something says otherwise, so this warns on
    stderr with the line number and enough of the content to find it, and keeps
    warning until the file is fixed. It does not fail the run: the rest of the
    history is still worth reporting.
    """
    sys.stderr.write(
        "signal_report: WARNING: {} unreadable line{} in {} — those picks are "
        "MISSING from the all-time record below\n".format(
            len(bad), "" if len(bad) == 1 else "s", path))
    for lineno, why, content in bad:
        excerpt = content if len(content) <= 60 else content[:59] + "…"
        sys.stderr.write("signal_report:   line {}: {}: {}\n".format(lineno, why, excerpt))


class LedgerFault(Exception):
    """The ledger cannot be read in full, or a run cannot be written to it whole.
    Nothing may be recorded: main() refuses the run, and nothing was written."""


def _read_ledger(path):
    """(rows in file order, [(line number, why, text)] for the lines that are not
    rows). OSError is the caller's to deal with: no file and a file nobody can
    read are different answers. Read as bytes, so that one bad byte costs its own
    line and not the whole history."""
    rows, bad = [], []
    with open(path, "rb") as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                bad.append((lineno, "unparseable JSON", line.decode("utf-8", "replace")))
                continue
            # A row with no date cannot be attributed to a day, so every read
            # would drop it. Same failure, same warning.
            if not isinstance(row, dict) or not row.get("date"):
                bad.append((lineno, "no date field", line.decode("utf-8", "replace")))
                continue
            rows.append(row)
    return rows, bad


def load_ledger(path=LEDGER_PATH):
    """Every row ever appended, in file order, FOR SHOWING. A missing file means "no
    history yet"; a corrupt line is skipped rather than discarding the whole history
    -- but never silently, see _warn_unreadable. A file that cannot be read shows no
    record and says so, because a page or a report without its record is still worth
    having. A run that is about to ADD to the ledger needs more: see history_of."""
    try:
        rows, bad = _read_ledger(path)
    except FileNotFoundError:
        return []
    except OSError as e:
        sys.stderr.write("signal_report: WARNING: cannot read {} ({}); showing no record\n".format(path, e))
        return []
    if bad:
        _warn_unreadable(path, bad)
    return rows


def history_of(date, sport_key, path=LEDGER_PATH):
    """Every row on file for a date and a league, or LedgerFault when that cannot be
    known. What a run is held to before it may be recorded.

    WHY NOT load_ledger (2026-12-27). It answers [] for a file it cannot open, and
    compare_runs, handed no history, lets anything in: in a rehearsal two games
    replaced six settled ones with exit 0.

    A DAMAGED LINE stops only a day it could belong to. One that still names another
    date is that day's trouble. One that names this date, or none, may be a result
    of this day, and nothing here can tell. The cure is to put the line back from
    git history, which restores a record and rewrites none."""
    try:
        rows, bad = _read_ledger(path)
    except FileNotFoundError:
        return []
    except OSError as e:
        raise LedgerFault("{} is there and cannot be read ({}), so what is on file for this day "
                          "is not known".format(path, e))
    if bad:
        _warn_unreadable(path, bad)
    doubtful = []
    for lineno, _why, text in bad:
        named = re.findall(r'"date":\s*"(\d{4}-\d\d-\d\d)"', text)
        if not named or date in named:
            doubtful.append(str(lineno))
    if doubtful:
        raise LedgerFault("line {} of {} cannot be read and may be a result of this day. Put it back from "
                          "git history first".format(", ".join(doubtful), path))
    return [r for r in rows if r.get("date") == date and _row_sport(r) == sport_key]


def _has_pick(row):
    """Whether a ledger row is an actual graded pick, as opposed to a status row
    (`no_picks` / `no_store`) recording that a date had nothing to grade."""
    return row.get("status") == STATUS_RECORDED and bool(row.get("bet_type"))


def _row_sport(row):
    """The sport a ledger row belongs to. Rows written before NFL's ledger
    tagging carry no `sport` field at all -- mlb was the only sport that
    ever wrote to this ledger, so a missing tag defaults to "mlb" here
    (read-time only; existing rows are never rewritten to add the field --
    see build_pick_rows/build_status_row)."""
    return row.get("sport") or "mlb"


def latest_run_rows(all_rows):
    """The rows that currently describe each (date, sport) slate: those from
    that slate's most recent run THAT RECORDED PICKS, falling back to its
    most recent run overall only when no run for that slate ever recorded
    one.

    Keyed by (date, sport) rather than bare date -- once a second sport's
    grading writes to this same ledger file, a calendar date can carry BOTH
    an mlb slate and an nfl slate as two independent entries. Keying by date
    alone would let one sport's later run "supersede" (and, in
    ledger_totals, silently drop) the OTHER sport's already-recorded rows
    for that same date, which is exactly the kind of silent cross-sport
    corruption this file must not produce. With only mlb ever writing here
    so far, every date maps to exactly one sport and this is unobservable --
    it matters the moment a second sport's rows start arriving.

    The ledger is append-only (it merges cleanly across machines, unlike a single
    mutated object), so re-reporting a date does not erase the earlier attempt --
    it appends a newer run and this read supersedes the old one. That is what
    makes a day reported early with picks still PENDING, then reported again once
    they finish, count once rather than twice.

    Newest-overall is NOT the right rule on its own, because a later run can be a
    no-op that knows strictly LESS about the date than the run it would supersede.
    The store holds one slate at a time, so anything that reads it after it has
    rolled forward finds no gamePk overlap and writes a `no_store` row -- and that
    row is newer than the run that actually graded the day. Two routine paths hit
    this: daily-stats-and-grade.yml grades twice a day with a regenerate in
    between (the second pass always reads the pruned store), and a manual --rev
    replay pointed at a revision that no longer covers the date does the same
    thing. Under newest-overall, either one silently erases a completed day from
    the all-time record.

    Preferring the newest run WITH picks makes both cases no-ops, which is what
    they are. A genuine gap still records normally: `no_picks` and `no_store` days
    have no pick-bearing run to prefer, so the fallback carries them through, and
    a later real regrade (which does record picks) still supersedes an earlier
    one. Nothing here rewrites the ledger -- this is a read-time rule only.
    """
    picked, newest = {}, {}
    for row in all_rows:
        date, run = row.get("date"), row.get("run_id") or ""
        if not date:
            continue
        key = (date, _row_sport(row))
        if key not in newest or run > newest[key]:
            newest[key] = run
        if _has_pick(row) and (key not in picked or run > picked[key]):
            picked[key] = run
    # Per (date, sport): the newest pick-bearing run when there is one, else
    # newest overall.
    chosen = dict(newest)
    chosen.update(picked)
    out = {}
    for row in all_rows:
        date = row.get("date")
        key = (date, _row_sport(row)) if date else None
        if key and (row.get("run_id") or "") == chosen.get(key):
            out.setdefault(key, []).append(row)
    return out


def observed_facts(game):
    """The raw numbers every grading rule reads, stored per pick so a verdict can
    be RE-DERIVED later instead of being frozen at whatever rule was in force the
    day it was written. (The estimate-tie rule changed once already; without
    this, every row recorded before that change would still carry the old
    verdict with no way to re-apply the new one.)"""
    if game is None or not is_final(game):
        return None
    f5_away, f5_home, n_inn = innings_runs(game, 5)
    i1_away, i1_home, n_first = innings_runs(game, 1)
    teams = game.get("teams") or {}
    return {
        "away_score": (teams.get("away") or {}).get("score"),
        "home_score": (teams.get("home") or {}).get("score"),
        "f5_away": f5_away, "f5_home": f5_home,
        "first_inning_runs": (i1_away + i1_home) if n_first else None,
        "innings_played": n_inn,
        "state": (game.get("status") or {}).get("detailedState"),
    }


# MLB StatsAPI `gameType` -> season phase. The authoritative list is
# /api/v1/gameTypes (fetched 2026-09-24): S Spring Training, R Regular Season,
# F Wild Card, D Division Series, L League Championship Series, W World Series,
# C Championship, P Postseason, A All-Star Game, I Intrasquad, E Exhibition.
# Verified on real slates: 2026-09-23 is all R, 2025-10-01 is all F ("AL Wild
# Card Series"). Anything not listed maps to None -- an unknown code is not
# silently promoted into the regular-season record.
_MLB_PHASES = {"R": "regular", "S": "preseason",
               "F": "postseason", "D": "postseason", "L": "postseason",
               "W": "postseason", "C": "postseason", "P": "postseason",
               "A": "exhibition", "I": "exhibition", "E": "exhibition"}


def season_phase(game):
    """MLB's season phase for a slate game: "regular", "postseason",
    "preseason", "exhibition", or None when the game or its code is unknown.

    WHY PICKS ARE TAGGED. The pipeline has no gameType filter, so the playoffs
    (from 2026-09-30) and spring training are scored and graded like any other
    slate. That is deliberate -- they are real games and the record should say
    how the model does on them -- but they are a different population (short
    series, aces on extra rest, bullpens used differently, split-squad spring
    lineups), and folding them into the regular-season record would quietly
    change what that number means. So every pick row names its phase and the
    all-time report keeps each phase's record apart. Read off the GRADER's own
    schedule fetch, not the pre-game store, so a `--rev` replay of an old store
    is tagged too."""
    if not game:
        return None
    return _MLB_PHASES.get(game.get("gameType"))


def _row_phase(row):
    """The season phase a ledger row belongs to. Rows written before
    SCHEMA_VERSION 3 carry no `season_phase`, and every one of them is regular
    season -- the ledger's first date is 2026-07-23 and its last pre-v3 date
    2026-09-23, inside every graded league's regular season (EPL has no other
    phase) -- so a missing tag reads as "regular", read-time only, the same
    convention _row_sport uses. A row that HAS the field with None in it had no
    slate game, so it is UNRESOLVED and carries no HIT/MISS/PUSH to misplace. A
    game that was there and could not be classified is PHASE_UNKNOWN since
    2026-12-27 and reads as itself: before that it was None too, so one playoff
    answer without `season.type` counted as regular season."""
    return row.get("season_phase") or "regular"


def _known_phase(row):
    """A row's phase, or None when it does not say. As _row_phase reads it, a row
    from before the field is regular."""
    phase = row.get("season_phase", "regular")
    return None if phase == PHASE_UNKNOWN else phase


def build_pick_rows(date, rows, source, run_id, sport_key=DEFAULT_SPORT_KEY, sport=None):
    """One ledger row per pick -- the grain that makes "how have moneyline picks
    done" and "do 90+ scores outperform 60s" answerable later. Aggregates are
    computed on read; none are stored as truth.

    `sport_key` is stamped onto every new row going forward (see _row_sport
    for how a reader treats a row written before this field existed).

    `sport` is the adapter (SPORT_ADAPTERS[sport_key]); it supplies
    observed_facts, whose contents are sport-shaped -- MLB stores innings and
    first-five splits, EPL stores the three-way result. Defaults to MLB's so an
    existing caller that passes only sport_key keeps working."""
    sport = sport or SPORT_ADAPTERS[DEFAULT_SPORT_KEY]
    out = []
    for pick, game, result, verdict, basis in rows:
        out.append({
            "schema_version": SCHEMA_VERSION,
            "date": date, "status": STATUS_RECORDED, "run_id": run_id, "source": source,
            "sport": sport_key,
            "gamePk": pick["gamePk"],
            "away": pick["away_abbr"], "home": pick["home_abbr"],
            "game_number": (game or {}).get("gameNumber"),
            # Which part of the season this game belongs to, from the grader's
            # own slate fetch -- see season_phase. Kept apart in the all-time
            # record, never blended into the regular-season number. None only
            # when there is no game (see _row_phase).
            "season_phase": sport["season_phase"](game) or (PHASE_UNKNOWN if game else None),
            "start": pick["start"],
            "bet_type": pick["bet_type"], "market": pick["market"], "side": pick["side"],
            "score": pick["score"], "flags": pick["flags"], "point": pick.get("point"),
            "result": result, "verdict": verdict, "basis": basis,
            "observed": sport["observed_facts"](game),
            # PRICE AND BREAK-EVEN, so the standing record can answer "did this
            # make money" and not only "was it right". A hit rate without a
            # price is not an edge -- 48% of the CFB rows above this one were
            # games decided by 21+ points, where the model is 20-1 at prices
            # around -3000. None for a pick the feed never priced; that row
            # still grades normally and is simply excluded from any ROI.
            "price": pick.get("price"),
            "break_even": (None if pick.get("price") is None
                           else round(espn_odds.break_even(pick["price"]), 4)),
            "odds": pick.get("odds"),
            # Flattened alongside the full block so a reader can aggregate
            # without unpacking: `clv_delta` is in probability points, positive
            # when the market moved toward the pick.
            "clv": pick.get("clv"),
            "clv_delta": (pick.get("clv") or {}).get("delta"),
            # From OUR FIRST CAPTURE, not the book's open -- the headline CLV.
            # Kept as its own pair rather than replacing `clv`, so every row
            # names its baseline and the two can never be pooled by accident.
            "clv_first": pick.get("clv_first"),
            "clv_first_delta": (pick.get("clv_first") or {}).get("delta"),
        })
    return out


def build_status_row(date, status, source, run_id, note=None, sport_key=DEFAULT_SPORT_KEY):
    """A date with no picks to record, written down explicitly so the gap reads
    as a known fact rather than an absence indistinguishable from never having
    run the report. `sport_key` is stamped the same way build_pick_rows does."""
    row = {"schema_version": SCHEMA_VERSION, "date": date, "status": status,
           "run_id": run_id, "source": source, "sport": sport_key}
    if note:
        row["note"] = note
    return row


def append_ledger(new_rows, path=LEDGER_PATH):
    """Append-only: rows are added, never rewritten. Two machines reporting
    different dates produce files that merge cleanly, which a single mutated JSON
    object would not.

    ALL OF A RUN OR NONE OF IT (2026-12-27). Rows used to be written one at a time,
    and a disk that filled on the third was a warning and exit 0: a two-row run was
    left on file, newest, speaking for a day of six, for the workflow to commit. So
    the old bytes and the new rows go to a file beside the ledger, which takes its
    place only once all of it is on disk. Any failure before that leaves the ledger
    as it was, and raises LedgerFault.

    That file is opened to be CREATED, so a second run at the same moment is refused
    too, instead of writing over what the first one added. One left behind by a
    killed run has to be deleted by hand; a workflow's checkout never has one."""
    if not new_rows:
        return
    added = "".join(json.dumps(row, sort_keys=True) + "\n" for row in new_rows).encode("utf-8")
    beside, made, placed = path + ".writing", False, False
    try:
        with open(beside, "xb") as out:
            made = True
            try:
                with open(path, "rb") as f:
                    held = f.read()
            except FileNotFoundError:
                held = b""
            # A last line with no end would run into the first new row, and lose both.
            out.write(held + (b"\n" if held and not held.endswith(b"\n") else b"") + added)
            out.flush()
            os.fsync(out.fileno())
        os.replace(beside, path)
        placed = True
    except FileExistsError:
        raise LedgerFault("{} exists: another run is writing, or one was killed while it did. If none is "
                          "running, delete that file".format(beside))
    except OSError as e:
        raise LedgerFault("{} could not be written ({})".format(path, e))
    finally:
        # Also when somebody stops the run by hand. Never another run's file.
        if made and not placed:
            try:
                os.unlink(beside)
            except OSError:
                pass


def _differs(old, new):
    """What makes `new` another pick than `old`, or a game of another kind: names,
    empty when nothing does.

    A KNOWN SEASON PHASE STAYS KNOWN (2026-12-27). It decides which record a result
    counts in, and it comes from the feed: six playoff picks graded again from an
    answer with no `season.type` all became regular-season results. One that was
    not known may be learned. A row with no game says nothing about a phase."""
    names = [k for k in PICK_TERMS if k in old and old[k] != new.get(k)]
    was, now = _known_phase(old), new.get("season_phase")
    if was and now and now != was:
        names.append("season phase ({} to {})".format(was, now))
    return names


def _same_score(old, new):
    was, now = old.get("observed") or {}, new.get("observed") or {}
    return bool(was) == bool(now) and all(now.get(k) == v for k, v in was.items() if k not in NOT_SCORES)


def _no_game(row):
    """A sport with one date to a store keeps a pick whose game the feed did not
    list, as UNRESOLVED with nothing observed."""
    return row.get("verdict") == "UNRESOLVED" and not row.get("observed")


def compare_runs(before, after, earlier=()):
    """(undone, changes): what a new run would take back from the run that speaks
    for its date now, and what it would add. Two lists of sentences. `earlier` is
    every row on file for that date and league, whichever run it came from.

    WHY A LATER RUN IS COMPARED AT ALL (backlog 78, 2026-12-27). latest_run_rows
    lets the newest run with picks speak for a date, so whatever is appended last
    wins, better or worse. On 2026-07-28 and 09-22 MLB's second run of the day read
    the next day's store and replaced 17 settled picks with 24 UNRESOLVED ones.
    The store check in main() stops that cause. This is for the effect, whatever
    the cause: a builder that fails leaves its store frozen, the same day is graded
    again (college, 2026-10-17), and one short or half-finished answer from the feed
    would have replaced the whole day.

    A run with anything in `undone` is refused WHOLE. Rows are never picked out of
    two runs: a day made of the best of each is one nobody graded. The rule never
    asks whether a pick won.

      * A finished or PENDING pick must still be there. A PENDING one that is gone
        may have been moved to another day, and may be a short answer: this cannot
        tell, so a person does. An UNRESOLVED pick whose game reported a score (a
        7-7 college tie, which is a bad feed) counts the same: it was played.
      * EVERY pick must be the pick that was on file, whatever its verdict, and also
        when it left the day and came back. A bad answer in between used to
        wipe the slate: PENDING, then that 7-7, then a win for the other side.
      * A finished pick must stay finished. Its verdict may change with its score,
        which is a correction. A new verdict, or one measured against something else
        (`basis`), on the SAME score means the grading rule changed, and that is a
        person's decision too.
      * POSTPONED, and UNRESOLVED with no game, hold no result, so they may become
        anything or go. That is how a rainout leaves the day it was called off.
      * New picks are welcome. NOT "nothing is PENDING, so stop": when a feed lists
        2 of 6 finished games nothing is PENDING either, and the full answer an
        hour later is the only thing that can bring back the other four."""
    was, now = ({str(r.get("gamePk")): r for r in rows if _has_pick(r)} for rows in (before, after))
    last = {str(r.get("gamePk")): r for r in sorted(earlier, key=lambda r: r.get("run_id") or "") if _has_pick(r)}
    undone, changes = [], []

    def name(row):
        return "{} @ {} ({})".format(row.get("away"), row.get("home"), row.get("side"))

    for pk, old in was.items():
        new, had = now.get(pk), old.get("verdict")
        held = had in FINISHED + RERUNNABLE or (had == "UNRESOLVED" and not _no_game(old))
        if new is None or (held and _no_game(new)):
            if held:
                undone.append("{} is {} and this run has no such game that day".format(name(old), had))
            continue
        other, got, same = _differs(old, new), new.get("verdict"), _same_score(old, new)
        if other:
            undone.append("{} is {} and is another pick here: {} changed".format(name(old), had, ", ".join(other)))
        elif had in FINISHED and got not in FINISHED:
            undone.append("{} is {} and would go back to {}".format(name(old), had, got))
        elif had in FINISHED and same and (got, new.get("basis")) != (had, old.get("basis")):
            undone.append("{} is {}{} and would be {}{} on the same score".format(
                name(old), had, BASIS_SUFFIX.get(old.get("basis"), ""), got, BASIS_SUFFIX.get(new.get("basis"), "")))
        elif _no_game(new):
            continue
        elif got != had or not same:
            changes.append("{}: {} to {}".format(name(old), had, got if got != had else got + " on a corrected score"))
        elif _known_phase(new) != _known_phase(old):
            changes.append("{}: {}, now known to be {}".format(name(old), had, _known_phase(new)))
    for pk, new in now.items():
        if pk in was:
            continue
        other = _differs(last[pk], new) if pk in last else []
        if other:
            undone.append("{} was on file at {} and is another pick here: {} changed".format(
                name(last[pk]), last[pk].get("run_id"), ", ".join(other)))
        else:
            changes.append("{}: {}, new".format(name(new), new.get("verdict")))
    if not was and not now and [r.get("status") for r in before] != [r.get("status") for r in after]:
        changes.append("{} to {}".format(before[0].get("status") if before else "nothing", after[0].get("status")))
    return undone, changes


def ledger_totals(all_rows, phase=None):
    """Records and date counts derived from the ledger on every read.

    Returns (per-basis records, {status: date count}). Nothing here is cached to
    disk: the JSONL rows are the only source of truth, so a change to how a
    verdict is counted takes effect on the next read rather than needing a
    stored aggregate to be rebuilt.

    `phase`, when given, restricts the RECORDS to pick rows of that season
    phase (see _row_phase). The date counts are deliberately left unfiltered:
    a no_picks / no_store status row has no slate game to take a phase from,
    and the gaps it records are gaps in the whole ledger either way.
    """
    latest = latest_run_rows(all_rows)
    records = {b: {"HIT": 0, "MISS": 0, "PUSH": 0} for b in BASES}
    counts = {STATUS_RECORDED: 0, STATUS_NO_PICKS: 0, STATUS_NO_STORE: 0}
    for date_rows in latest.values():
        status = date_rows[0].get("status", STATUS_RECORDED)
        has_pick = any(r.get("status") == STATUS_RECORDED and r.get("bet_type") for r in date_rows)
        counts[status if not has_pick else STATUS_RECORDED] = \
            counts.get(status if not has_pick else STATUS_RECORDED, 0) + 1
        for row in date_rows:
            if phase is not None and _row_phase(row) != phase:
                continue
            basis, verdict = row.get("basis"), row.get("verdict")
            if basis in records and verdict in records[basis]:
                records[basis][verdict] += 1
    return records, counts


def is_recordable(args, min_score, threshold):
    """Whether this run represents the canonical picks for its date.

    Only a default-shaped run may enter the standing record. `--all-markets` or a
    moved `--min-score` change the pick set, and `--store` points at something
    other than the project's own store (a fixture, a reconstruction) -- letting
    any of those accumulate would silently mix incomparable denominators into one
    all-time number. `--rev` IS allowed: it reads the real committed store for an
    older date. `--assume-lines` is allowed too, since it only affects rows that
    would otherwise go ungraded, and its results are never recorded anyway.

    Returns (recordable, reason_when_not).
    """
    if args.no_record:
        return False, "--no-record"
    if args.all_markets:
        return False, "--all-markets changes the pick set"
    if min_score != threshold:
        return False, "--min-score {} is not the standout threshold".format(min_score)
    if args.store != STORE_PATH:
        return False, "--store points outside the project store"
    return True, None


def store_slate_dates(store):
    """The slate date(s) this store's rows were built for. A hint, always
    verified against the schedule before anything is graded.

    Reads `slate_date`, which generate_insights stamps fresh on every build, and
    falls back to the `generated_at` DAY for rows written before that field
    existed.

    THE FALLBACK IS ONLY A FALLBACK, and the reason is a message this function
    actually printed: "store covers 2026-08-27/2026-08-28 (9 games), not
    2026-08-28". Both halves are true and they look like a contradiction --
    `generated_at` is preserved per row across runs, so for a store spanning a
    fixture window it reports when rows were WRITTEN, while the sentence around
    it claims that is which slate they hold. On a one-slate-per-run store (MLB)
    the two coincide; on EPL's three-day and CFB's seven-day windows they do
    not, and the operator reading that line has been handed a riddle instead of
    a diagnosis."""
    dates = {e.get("slate_date") or (e.get("generated_at") or "")[:10] or None
             for e in store.values()}
    return sorted(d for d in dates if d)


def built_after(entry, date):
    """Whether this stored game comes from a build made on a LATER day than `date`,
    and so cannot be what the site showed before that day's games.

    An EARLIER build is fine: a week's store built on Thursday holds Sunday's games,
    and a failed builder leaves the last one standing.

    ONLY `slate_date` CAN SAY. `generated_at` is carried forward per game, so in
    the store that mis-graded 2026-09-22 the one game that let it through still
    read 09-22 while the store was 09-23's. A row with no `slate_date` (written
    before 2026-08-31) gets no answer rather than that one, and main() says so."""
    return (entry.get("slate_date") or "") > date


def fetch_slate(session, base_url, date):
    """{gamePk: game} for one date, with linescores (per-inning runs)."""
    r = session.get("{}/schedule".format(base_url),
                    params={"sportId": 1, "date": date, "hydrate": "linescore"}, timeout=30)
    r.raise_for_status()
    out = {}
    for day in r.json().get("dates", []):
        for g in day.get("games", []):
            out[str(g.get("gamePk"))] = g
    return out


def fetch_replay_dates(session, base_url, pks):
    """{gamePk: date} for the completed version of a postponed game, which keeps
    its gamePk and reappears on the date it was actually played."""
    if not pks:
        return {}
    r = session.get("{}/schedule".format(base_url),
                    params={"sportId": 1, "gamePks": ",".join(sorted(pks)), "hydrate": "linescore"},
                    timeout=30)
    r.raise_for_status()
    out = {}
    for day in r.json().get("dates", []):
        for g in day.get("games", []):
            if is_final(g):
                out[str(g.get("gamePk"))] = day.get("date")
    return out


# --------------------------------------------------------------------------- #
# status
# --------------------------------------------------------------------------- #

def is_final(g):
    """A game that actually finished.

    Deliberately NOT `abstractGameState == "Final"`: a POSTPONED game also
    reports abstract state "Final" (codedGameState "D", detailedState
    "Postponed") with null scores, so the abstract state alone would grade a
    rainout as a played game. "O" is Game Over -- final, pre-official.
    """
    st = g.get("status") or {}
    if st.get("codedGameState") not in ("F", "O"):
        return False
    teams = g.get("teams") or {}
    return all((teams.get(s) or {}).get("score") is not None for s in ("away", "home"))


def is_called_off(g):
    """Postponed or cancelled -- never played on this date."""
    st = g.get("status") or {}
    return st.get("codedGameState") in ("D", "C") or \
        (st.get("detailedState") or "") in ("Postponed", "Cancelled")


def live_state(g):
    """A short human status for a game that has not finished."""
    st = g.get("status") or {}
    detailed = st.get("detailedState") or "Unknown"
    ls = g.get("linescore") or {}
    if st.get("abstractGameState") == "Live" and ls.get("currentInningOrdinal"):
        return "{} — {} {}".format(detailed, (ls.get("inningState") or "").strip(),
                                   ls.get("currentInningOrdinal")).replace("  ", " ")
    if detailed == "Scheduled" and g.get("gameDate"):
        return "Scheduled (first pitch {}Z)".format(g["gameDate"][11:16])
    return detailed


# --------------------------------------------------------------------------- #
# grading
# --------------------------------------------------------------------------- #

def innings_runs(g, upto=None):
    """(away, home) runs summed over the first `upto` innings (all if None), and
    how many innings of linescore data were actually available."""
    inn = ((g.get("linescore") or {}).get("innings") or [])
    window = inn if upto is None else inn[:upto]
    away = sum((i.get("away") or {}).get("runs") or 0 for i in window)
    home = sum((i.get("home") or {}).get("runs") or 0 for i in window)
    return away, home, len(inn)


def _side_verdict(pick, winner):
    if winner is None:
        return "PUSH"
    return "HIT" if pick == winner else "MISS"


def grade(pick, game, assume_lines):
    """(result_text, verdict, basis) for one pick against one game record.

    Verdicts: HIT / MISS (count toward a record) · PUSH (no side landed) ·
    UNPRICED (needs a number that does not exist) · PENDING (not resolved yet, a
    re-run can settle it) · POSTPONED (not played on this date) · UNRESOLVED
    (final, but this market cannot be read off it -- e.g. a game called before
    the 5th for a first-five pick).

    `basis` is what a graded row was measured against -- "outcome", "estimate",
    or "assumed" -- and None for everything else. Callers tally the three
    separately; see BASES.
    """
    bt, side = pick["bet_type"], pick["side"]
    away, home = pick["away_abbr"], pick["home_abbr"]

    if game is None:
        return "not on this date's schedule", "UNRESOLVED", None
    if is_called_off(game):
        st = game.get("status") or {}
        reason = st.get("reason") or st.get("detailedState") or "Postponed"
        text = "{} ({})".format(st.get("detailedState") or "Postponed", reason) \
            if reason != st.get("detailedState") else (st.get("detailedState") or "Postponed")
        if pick.get("replayed_on"):
            # Month-day only: the year is already in the report header, and the
            # full ISO date pushes this row past the RESULT column.
            text += " → played {}".format(pick["replayed_on"][5:])
        return text, "POSTPONED", None
    if not is_final(game):
        return live_state(game), "PENDING", None

    # A pick's side must name something this game can be read against. If it does
    # not, say so -- never fall through to a comparison that would score a
    # malformed side as a clean MISS.
    if bt in ("moneyline", "first_five_moneyline", "run_line") and side not in (away, home):
        return "side {!r} is neither team".format(side), "UNRESOLVED", None
    if bt == "nrfi_yrfi" and side not in ("NRFI", "YRFI"):
        return "side {!r} is not NRFI/YRFI".format(side), "UNRESOLVED", None
    if bt == "team_total" and side.split(" ")[0] not in (away, home):
        return "side {!r} names no team".format(side), "UNRESOLVED", None
    if bt in ("game_total", "first_five_total", "team_total") and side.split(" ")[-1] not in ("Over", "Under"):
        return "side {!r} is neither Over nor Under".format(side), "UNRESOLVED", None

    teams = game.get("teams") or {}
    a_score = (teams.get("away") or {}).get("score")
    h_score = (teams.get("home") or {}).get("score")
    final = "{} {} - {} {}".format(away, a_score, home, h_score)

    # ---- outcome-graded: settled by what happened, no number needed ----------
    if bt == "moneyline":
        winner = away if a_score > h_score else home if h_score > a_score else None
        return ((final + " (tie)") if winner is None else final,
                _side_verdict(side, winner), "outcome")

    if bt == "first_five_moneyline":
        f_away, f_home, n_inn = innings_runs(game, 5)
        if n_inn < 5:
            return "only {} inning(s) played".format(n_inn), "UNRESOLVED", None
        text = "{} {} - {} {} thru 5".format(away, f_away, home, f_home)
        if f_away == f_home:
            return text + " (tie)", "PUSH", "outcome"
        return text, _side_verdict(side, away if f_away > f_home else home), "outcome"

    if bt == "nrfi_yrfi":
        f_away, f_home, n_inn = innings_runs(game, 1)
        if n_inn < 1:
            return "no linescore data", "UNRESOLVED", None
        runs = f_away + f_home
        text = "{} run{} in the 1st".format(runs, "" if runs == 1 else "s")
        return text, ("HIT" if (side == "YRFI") == (runs > 0) else "MISS"), "outcome"

    # ---- needs a number -----------------------------------------------------
    # Run lines never get one: implied_total produces totals, and a run line is a
    # margin. Only --assume-lines can grade it, on an invented number.
    if bt == "run_line":
        margin = (a_score - h_score) if side == away else (h_score - a_score)
        if not assume_lines:
            return "{} (margin {:+d})".format(final, margin), "UNPRICED", None
        # Which margin covers depends on which SIDE of the line the pick is on,
        # so it cannot be hardcoded: laying -1.5 needs a win by 2+, getting +1.5
        # covers on a loss by 1 or any win. `laying` is derived per pick in
        # collect_picks from the same game's moneyline lean -- see
        # _run_line_laying. Defaulting to True keeps the old reading for any pick
        # built without it.
        laying = pick.get("laying", True)
        covered = margin >= 2 if laying else margin >= -1
        # Compact form: the full score plus "(margin +3)" plus the line runs past
        # the RESULT column and would be truncated mid-number.
        return ("{} · {:+d} vs {}{}".format(
                    final, margin, "-" if laying else "+", ASSUMED_RUN_LINE),
                ("HIT" if covered else "MISS"), "assumed")

    if bt in ("game_total", "first_five_total", "team_total"):
        if bt == "game_total":
            actual, text = a_score + h_score, "{} total runs".format(a_score + h_score)
        elif bt == "first_five_total":
            f_away, f_home, n_inn = innings_runs(game, 5)
            if n_inn < 5:
                return "only {} inning(s) played".format(n_inn), "UNRESOLVED", None
            actual, text = f_away + f_home, "{} runs thru 5".format(f_away + f_home)
        else:
            abbr = side.split(" ")[0]
            actual = a_score if abbr == away else h_score
            text = "{} scored {}".format(abbr, actual)
        over = side.split(" ")[-1] == "Over"

        # The run estimate the pick was actually displayed with, carried on the
        # stored standout by _attach_estimates. It is a whole number, so landing
        # exactly on it is a genuine tie -- a PUSH, not a silent win for Under.
        point = pick.get("point")
        if point is not None:
            text = "{} vs est {}".format(text, point)
            # Landing exactly on the estimate is a no-result, not a loss: the
            # pick's Over/Under claim is neither confirmed nor refuted when the
            # actual finishes ON the number, so there is no side to be right or
            # wrong about. That is the same reading first_five_moneyline already
            # applies to a 0-0-through-5 tie a few lines above, and grading the
            # model's most accurate possible outcome -- reality landing exactly on
            # its own estimate -- as a failure was inconsistent with it.
            #
            # This changes how OLD rows read if a past date is ever re-graded:
            # rows carrying "(tie)" in their result text were written as MISS and
            # will come back as PUSH. That is by design -- verdicts are not stored
            # as frozen truth (see "the estimate-tie rule has already changed
            # once" in the module docstring), and `observed` keeps the raw numbers
            # precisely so a changed rule can be re-applied. Rows already in the
            # ledger keep their recorded verdict until their date is re-graded;
            # ledger_totals counts what each row stored.
            if actual == point:
                return text + " (tie)", "PUSH", "estimate"
            return text, ("HIT" if (actual > point) == over else "MISS"), "estimate"

        if not assume_lines:
            return text, "UNPRICED", None
        line = ASSUMED_LINES[bt]
        return ("{} vs {}".format(text, line),
                ("HIT" if (actual > line) == over else "MISS"), "assumed")

    return "unknown market", "UNRESOLVED", None


# --------------------------------------------------------------------------- #
# sport adapters
# --------------------------------------------------------------------------- #

def _mlb_fetch_slate(session, config, date):
    """base_url adapter over fetch_slate. The existing function takes a base_url
    because MLB was the only thing it ever served; the registry hands every
    adapter the whole config instead, since EPL needs a scoreboard_url and a
    third sport will need something else again."""
    return fetch_slate(session, config["mlb"]["base_url"], date)


def _mlb_fetch_replay_dates(session, config, pks):
    return fetch_replay_dates(session, config["mlb"]["base_url"], pks)


# Everything in this module that reads a SPORT'S OWN SHAPE, in one table.
#
# signal_report was written entirely around MLB's StatsAPI: codedGameState,
# linescore innings, per-inning run splits. None of that is a shape an ESPN
# soccer event answers to, so a second sport could not be added by widening the
# rules -- it needed its own implementations of the handful of functions that
# touch a raw game record. Those live in epl_grading.py.
#
# MLB'S ENTRIES ARE ITS EXISTING FUNCTIONS, unmoved and unedited, and that is
# the property worth protecting: this is an append-only accuracy ledger holding
# real history, and no refactor may change what an MLB row grades to. The two
# _mlb_* wrappers above adapt a signature and nothing else. Verified by replaying
# real graded dates through both the old and new code on one shared slate fetch
# -- picks, verdicts, observed facts and full ledger rows all byte-identical.
#
# A sport joins by adding an entry, the same mechanism generate_stats.
# SPORT_FETCHERS and generate_insights.GAME_BUILDERS use. `list_markets` is
# reached only under --all-markets and `top_market` only when a store entry has
# no usable `standout`.
SPORT_ADAPTERS = {
    "mlb": {
        "fetch_slate": _mlb_fetch_slate,
        "fetch_replay_dates": _mlb_fetch_replay_dates,
        "is_final": is_final,
        "is_called_off": is_called_off,
        "live_state": live_state,
        "observed_facts": observed_facts,
        "grade": grade,
        "season_phase": season_phase,
        "list_markets": lambda scored: betting_signals.list_markets(scored),
        "top_market": lambda scored, t: betting_signals.top_market(scored, t),
        # MLB's store holds exactly one date's games, so a stored pk missing
        # from the slate is a genuine store/date mismatch and must surface as
        # UNRESOLVED rather than be quietly dropped. See store_spans_dates.
        "store_spans_dates": False,
    },
    "epl": {
        "fetch_slate": epl_grading.fetch_slate,
        "fetch_replay_dates": epl_grading.fetch_replay_dates,
        "is_final": epl_grading.is_final,
        "is_called_off": epl_grading.is_called_off,
        "live_state": epl_grading.live_state,
        "observed_facts": epl_grading.observed_facts,
        "grade": epl_grading.grade,
        "season_phase": epl_grading.season_phase,
        "list_markets": epl_grading.list_markets,
        "top_market": epl_grading.top_market,
        # EPL'S STORE SPANS SEVERAL DATES, and this flag is what stops that
        # becoming a ledger full of nonsense.
        #
        # fetchers/epl.build_game_entities looks three days ahead, because a
        # soccer round sprawls Friday to Monday and a one-date slate would leave
        # the Games tab empty midweek. signal_report was built on MLB's
        # assumption that a store IS one date, so without this every stored
        # fixture kicking off after the graded date would be handed to grade()
        # as "not on this date's schedule" and recorded UNRESOLVED -- a verdict
        # meaning "this cannot be settled" for matches that simply had not
        # kicked off yet. Measured on four real matchdays before the fix: 7 of
        # 15 picks.
        #
        # With it, a pick whose match is not on the graded date is DEFERRED --
        # not graded, not recorded, left for the run that grades its own date.
        "store_spans_dates": True,
    },
    "cfb": {
        "fetch_slate": cfb_grading.fetch_slate,
        "fetch_replay_dates": cfb_grading.fetch_replay_dates,
        "is_final": cfb_grading.is_final,
        "is_called_off": cfb_grading.is_called_off,
        "live_state": cfb_grading.live_state,
        "observed_facts": cfb_grading.observed_facts,
        "grade": cfb_grading.grade,
        "season_phase": cfb_grading.season_phase,
        "list_markets": cfb_grading.list_markets,
        "top_market": cfb_grading.top_market,
        # SEVEN DAYS OF FIXTURES IN ONE STORE, for the same reason EPL has
        # three: college football is a Saturday sport and a one-date slate
        # leaves the Games tab empty most of the week (measured on the real
        # 2026 opener: Thu 0, Fri 0, Sat 6, Sun 0, Tue 0). Without this, every
        # stored game kicking off after the graded date would be handed to
        # grade() as "not on this date's schedule" and recorded UNRESOLVED --
        # a verdict meaning "this cannot be settled" for games that simply had
        # not kicked off yet, and on a seven-day window that is most of them.
        "store_spans_dates": True,
    },
    "nfl": {
        "fetch_slate": nfl_grading.fetch_slate,
        "fetch_replay_dates": nfl_grading.fetch_replay_dates,
        "is_final": nfl_grading.is_final,
        "is_called_off": nfl_grading.is_called_off,
        "live_state": nfl_grading.live_state,
        "observed_facts": nfl_grading.observed_facts,
        "grade": nfl_grading.grade,
        "season_phase": nfl_grading.season_phase,
        "list_markets": nfl_grading.list_markets,
        "top_market": nfl_grading.top_market,
        # Seven days of fixtures in one store, same as CFB and for the same
        # reason: the NFL week runs Thursday to Monday, so a one-date slate
        # leaves the Games tab empty most days and the store has to span the
        # week. Without this every stored game kicking off after the graded
        # date would be recorded UNRESOLVED -- "cannot be settled" for games
        # that had not kicked off.
        "store_spans_dates": True,
    },
    "nba": {
        "fetch_slate": nba_grading.fetch_slate,
        "fetch_replay_dates": nba_grading.fetch_replay_dates,
        "is_final": nba_grading.is_final,
        "is_called_off": nba_grading.is_called_off,
        "live_state": nba_grading.live_state,
        "observed_facts": nba_grading.observed_facts,
        "grade": nba_grading.grade,
        "season_phase": nba_grading.season_phase,
        "list_markets": nba_signals.list_markets,
        "top_market": nba_signals.top_market,
        # ONE DATE PER STORE, like MLB -- but True here, unlike MLB, for the
        # day the league does not play. fetchers.nba.build_game_entities then
        # serves the NEXT slate (Thanksgiving eve, the All-Star break), so the
        # store can hold games dated after the date being graded. With False
        # each of those would be handed to grade() as "not on this date's
        # schedule" and recorded UNRESOLVED -- "cannot be settled" for games
        # that had not tipped. Deferred instead: left for the run that grades
        # their own date.
        "store_spans_dates": True,
    },
}


def adapter_for(sport_key):
    """The sport's adapter, or None when it has no grading rules yet. main()
    die()s on None rather than falling through to MLB's -- grading a soccer
    match by codedGameState and innings would produce a confident wrong verdict
    and write it to an append-only ledger."""
    return SPORT_ADAPTERS.get(sport_key)


# --------------------------------------------------------------------------- #
# pick selection
# --------------------------------------------------------------------------- #

def _stored_standout(entry, min_score):
    """The store's own `standout`, when it is the pick we are being asked for.

    Preferred over recomputing from `betting_signals`, for two reasons. It is
    what the site actually displayed -- if a store was written by a different
    build of the generator, that record wins over anything we would re-derive
    now. And it is the ONLY place the run estimate survives: _attach_estimates
    mutates this dict with point/low/high, while the `betting_signals` block it
    was derived from never carries them, so recomputing silently drops the number
    a total needs to be gradeable.

    `standout` is the highest-scoring market that cleared the generation-time
    threshold, so it answers `--min-score` too -- unless the floor was raised
    above its score, in which case nothing on this game qualifies.
    """
    sd = entry.get("standout")
    if not sd or not sd.get("bet_type") or sd.get("score") is None:
        return None
    return sd if sd["score"] >= min_score else None


def _run_line_laying(scored, side):
    """Whether a run_line pick is LAYING the line (favourite: must win by 2+) or
    GETTING it (underdog: covers by losing 1 or winning outright).

    There are no prices anywhere in this project, so favourite/underdog is derived
    from the same game's moneyline lean instead: a moneyline leaning the SAME way
    says this is the side we think wins outright, which is the side laying the
    line; a moneyline leaning the other way says this is the side we think loses,
    so it is getting the line. No moneyline lean leaves nothing to derive from and
    falls back to laying -- the assumption grade() previously made unconditionally
    for every run_line pick.

    Still dormant today, though no longer for the reason it once was. run_line
    stopped sharing moneyline's exact weights in PR #24 and no longer shares its
    signal set either (neither carries season_series as of PR #26), yet across
    1,388 real 2026 games the two never once disagree on side: reweighting the
    same signals changes the magnitude of the net lean without flipping its sign.
    So every pick still resolves to laying. Giving run_line its own weights was
    predicted to end the dormancy and did not -- it would take run_line reading a
    genuinely different SIGNAL, not a different weighting of the same ones.
    """
    ml = (scored.get("moneyline") or {}).get("side")
    if not ml or ml == "No clear lean":
        return True
    return ml == side


def collect_picks(store, config, min_score, all_markets, sport_key=DEFAULT_SPORT_KEY, sport=None):
    """The day's picks, ranked by Signal Score desc (gamePk as a deterministic
    tiebreak). Ranking comes from betting_signals so this never diverges from
    what the site showed.

    `sport` DEFAULTS TO THE ADAPTER FOR `sport_key`, like build_pick_rows' does.
    It did not, from the EPL grading change (92d717e, 2026-08-27) until
    2026-09-24: main() always passes it, so live grading never noticed, but
    backtest_season.py calls this with no adapter, and every date died on
    `sport["list_markets"]` with a TypeError that its per-date `except
    Exception` logged and skipped. The script still exited 0 -- "0 dates
    graded, 7 skipped" -- so the MLB season backtest had silently stopped
    producing results for four weeks. Keyed on `sport_key` rather than
    hardcoded to MLB so the two arguments cannot disagree."""
    sport = sport or SPORT_ADAPTERS[sport_key]
    labels = dict((config.get("insights_ui") or {}).get(sport_key, {}).get("market_labels") or {})
    labels.update(SHORT_LABELS)
    picks = []
    for pk, entry in store.items():
        scored = entry.get("betting_signals") or {}
        stored = _stored_standout(entry, min_score)
        if all_markets:
            markets = [m for m in sport["list_markets"](scored) if m["score"] >= min_score]
            # Only the standout carries an estimate (the store keeps no
            # signal_scores), so merge it onto its own row and leave the rest
            # unpriced rather than pretending every row has a number.
            if stored:
                for m in markets:
                    if m["bet_type"] == stored["bet_type"] and m["side"] == stored["side"]:
                        m.update({k: stored[k] for k in ("point", "low", "high", "unit")
                                  if k in stored})
        elif stored:
            markets = [stored]
        else:
            top = sport["top_market"](scored, min_score)
            markets = [top] if top else []
        for m in markets:
            pick = {
                "point": m.get("point"),
                "gamePk": pk,
                "away_abbr": (entry.get("away") or {}).get("abbr"),
                "home_abbr": (entry.get("home") or {}).get("abbr"),
                "start": entry.get("start"),
                "bet_type": m["bet_type"],
                "market": labels.get(m["bet_type"], m["bet_type"]),
                "side": m["side"],
                "score": m["score"],
                # "unverified_starter": the site showed this lean and withheld
                # the bet (fetchers.nfl._reliability). It is graded like a
                # past-cap lean, because dropping the games the model was least
                # sure of would flatter the record; the flag is what lets them
                # be read apart.
                "flags": (m.get("flags") or []) + (
                    [entry["reliability"].get("reason", "unverified_starter")]
                    if (entry.get("reliability") or {}).get("level") == "reduced"
                    else []),
                # THE PRICE THIS PICK WOULD HAVE BEEN TAKEN AT, carried from the
                # store's sticky `odds` block (see generate_insights) rather than
                # fetched here -- by grading time ESPN has dropped the line, so a
                # fetch at this point would return nothing for every settled game.
                # Both sides are stored; the side actually picked is resolved now.
                "odds": entry.get("odds"),
                "price": espn_odds.for_side(entry.get("odds"), m["side"],
                                            (entry.get("home") or {}).get("abbr"),
                                            (entry.get("away") or {}).get("abbr"),
                                            bet_type=m["bet_type"]),
                # DID THE MARKET MOVE TOWARD THIS PICK. Read from the same
                # stored block, which carries the book's own opening number
                # alongside its last published one. This converges far faster
                # than ROI does -- weeks rather than a season -- which is the
                # whole reason it is recorded. See espn_odds.clv.
                "clv": espn_odds.clv(entry.get("odds"), m["side"],
                                     (entry.get("home") or {}).get("abbr"),
                                     (entry.get("away") or {}).get("abbr"),
                                     bet_type=m["bet_type"]),
                # THE SAME MOVEMENT FROM OUR FIRST CAPTURE, which is the one that
                # can say anything about the model. `clv` above is measured from
                # the book's own open and was shown on 2026-10-22 to credit the
                # model with moves that finished before it had an opinion (NFL
                # +7.90pp from the open, -0.50pp from first capture). None for a
                # store row written before `odds_first_seen` existed, or a game
                # never priced while it carried a pick. See espn_odds.clv_first_seen.
                "clv_first": espn_odds.clv_first_seen(
                    entry.get("odds_first_seen"), entry.get("odds"), m["side"],
                    (entry.get("home") or {}).get("abbr"),
                    (entry.get("away") or {}).get("abbr"),
                    bet_type=m["bet_type"]),
            }
            # Resolved here rather than in grade(), which sees one pick at a time
            # and has no access to the game's other markets. `scored` is the full
            # per-game betting_signals dict, moneyline included, whether or not
            # moneyline is itself among the picks being reported.
            # MLB-only market; _run_line_laying reads a `moneyline` entry no
            # other sport's scored dict has.
            if sport_key == "mlb" and m["bet_type"] == "run_line":
                pick["laying"] = _run_line_laying(scored, m["side"])
            picks.append(pick)
    picks.sort(key=lambda p: (-p["score"], p["gamePk"]))
    return picks


# --------------------------------------------------------------------------- #
# rendering
# --------------------------------------------------------------------------- #

# Picks render as stacked blocks, not a fixed-width table: the report is read as
# often in a chat client on a phone as in a terminal, and a wide monospace block
# is unreadable on a narrow screen no matter how wide the terminal is. Every line
# is written to fit a ~40-character code block, indent included.
INDENT = "    "
RESULT_WIDTH = 36


def short_start(start):
    return (start or "").replace(" PM ET", "p").replace(" AM ET", "a")


def fit(text, width=RESULT_WIDTH):
    """Keep a long status string on one line at phone width. Every result string
    is written to fit; this is the backstop for an unanticipated one (a novel
    detailedState, a long postponement reason)."""
    text = text or ""
    return text if len(text) <= width else text[:width - 1] + "…"


def matchup(pick, game):
    label = "{} @ {}".format(pick["away_abbr"], pick["home_abbr"])
    if game and game.get("doubleHeader") in ("S", "Y") and game.get("gameNumber"):
        label += " (g{})".format(game["gameNumber"])
    return label


def priced_record_lines(all_rows):
    """The standing record AT THE LAST PRICE LISTED FOR EACH PICK.

    THE RETURN IS HYPOTHETICAL AND THE LINE SAYS SO (2026-12-22, evidence.py). It
    used to read "ROI -7.9%", under a heading here that called these "the prices the
    picks were available at". Nobody knows that: the price is the last one the feed
    listed, no other book was asked, and 0 of 401 graded picks had one anybody
    confirmed could be had. What the ledger can say is how often the picks
    won beside what those prices needed, so that comes first.

    THE LINE ABOVE THIS ONE IS NOT AN EDGE and never was. A hit rate answers
    "was the pick right"; only this answers "did it make money", and for a
    model with no price input the two come apart badly. Measured on CFB's first
    44 graded picks: 77.3% right, but 48% of them were games decided by 21+
    points where the model went 20-1 at prices around -3000, and on games
    decided by a touchdown or less it was 7-5. nfl_odds_backtest.py made the
    same point retrospectively for NFL -- 67.3% at an average price of 1.55,
    which needs 64.7% just to break even.

    FLAT ONE-UNIT STAKES, which is a choice and not the only one: it answers
    "what would betting every pick the same have returned", the only staking
    plan that does not smuggle in a second model. A push returns the stake. A
    row with no price sits out entirely rather than being counted as a loss --
    it was a real pick, just not one this record can price.

    Says nothing at all when nothing is priced yet, rather than printing a
    zero: the capture only started once espn_odds shipped, and an empty ROI
    dressed up as 0.0% would read as a measurement."""
    priced = [r for r in all_rows
              if r.get("price") is not None and r.get("verdict") in ("HIT", "MISS", "PUSH")]
    if not priced:
        return []
    hits, decided, staked, roi, need = _priced_sums(priced)
    unpriced = sum(1 for r in all_rows
                   if r.get("verdict") in ("HIT", "MISS") and r.get("price") is None)
    out = ["Against the market: {}-{} on {} priced pick{}  ·  hit {:.1%}  ·  prices needed {:.1%}".format(
               hits, decided - hits, staked, "" if staked == 1 else "s", (hits / decided) if decided else 0.0, need),
           "Hypothetical:      one unit on each at the last listed price would have returned {:+.1%} (nobody "
           "confirmed those prices could be had)".format(roi)]
    if unpriced:
        out.append("         ({} graded pick{} carry no price and are excluded)".format(
            unpriced, "" if unpriced == 1 else "s"))
    # PICKS PAST THE BETTABILITY CAP ARE IN THIS RECORD, AND THE LINE SAYS SO
    # (2026-12-06). espn_odds.apply_bettability blanks a past-cap pick's
    # `standout`, and its docstring promised that the pick "stops reaching the
    # ledger". It never did: collect_picks falls back to the game's top market
    # when the standout is blank, so since 2026-09-24 the grader recorded 41
    # CFB (34-7), 21 NBA (16-5) and 2 NFL (2-0) past-cap leans. They are kept,
    # deliberately: the Bets tab lists those games as PARLAY PIECES (the
    # owner's request), and their graded record at that price is the only
    # evidence beside them (bet_board.record_for). But a lean priced past what
    # the model has ever cleared is not a bet, so the bettable record is
    # printed beside the whole one rather than left for the reader to work out.
    cap = _bettability_cap(priced)
    if cap:
        over = [r for r in priced if (r.get("break_even") or 0.0) > cap + 1e-9]
        under = [r for r in priced if (r.get("break_even") or 0.0) <= cap + 1e-9]
        if over and under:
            oh, od, os_, oroi, _ = _priced_sums(over)
            uh, ud, us, uroi, _ = _priced_sums(under)
            out.append("         past the bettability cap (needs over {:.1%}; parlay pieces, never bets): "
                       "{}-{} on {}  ·  would have returned {:+.1%}".format(cap, oh, od - oh, os_, oroi))
            out.append("         bettable picks alone: {}-{} on {}  ·  hit {:.1%}  ·  would have returned {:+.1%}".format(
                uh, ud - uh, us, (uh / ud) if ud else 0.0, uroi))
    return out


def _priced_sums(priced):
    """(hits, decided, staked, roi, mean break-even) at flat one-unit stakes;
    a push returns the stake."""
    staked = len(priced)
    ret = 0.0
    for row in priced:
        if row["verdict"] == "PUSH":
            ret += 1.0
        elif row["verdict"] == "HIT":
            ret += espn_odds.american_to_decimal(row["price"]) or 1.0
    hits = sum(1 for r in priced if r["verdict"] == "HIT")
    decided = sum(1 for r in priced if r["verdict"] in ("HIT", "MISS"))
    need = sum(r.get("break_even") or 0.0 for r in priced) / staked
    return hits, decided, staked, (ret - staked) / staked, need


def _bettability_cap(rows):
    """The sport's max_break_even when every row is one sport's (the report
    is per sport), else None."""
    sports = {_row_sport(r) for r in rows}
    if len(sports) != 1:
        return None
    try:
        cfg = load_config()
    except Exception:        # noqa: BLE001 -- no config, no split line
        return None
    return (((cfg.get("betting_signals") or {}).get(sports.pop()) or {}).get("max_break_even"))


CLV_BOOT, CLV_SEED = 4000, 17   # the 2026-10-22 measurement's exact procedure


def _clv_interval(values):
    """95% bootstrap interval of the mean, by the exact procedure behind the
    2026-10-22 table (tools/clv_first_seen_backfill: 4,000 resamples, seed 17,
    one randrange per draw), so a figure printed here and a figure in that
    table are the same quantity. Deterministic: a fixed seed, so a report run
    twice on the same ledger prints the same interval. None below 2 values,
    where a resampled mean has nothing to vary."""
    n = len(values)
    if n < 2:
        return None
    rng = random.Random(CLV_SEED)
    means = sorted(sum(values[rng.randrange(n)] for _ in range(n)) / n
                   for _ in range(CLV_BOOT))
    return means[int(0.025 * CLV_BOOT)], means[int(0.975 * CLV_BOOT)]


def _clv_line(label, moved, verdict=True):
    n = len(moved)
    mean = sum(moved) / n
    toward = sum(1 for d in moved if d > 0)
    flat = sum(1 for d in moved if d == 0)
    ci = _clv_interval(moved)
    if not verdict:
        # The book-open baseline. Its interval is printed so the size of the
        # drift is visible, but it gets NO verdict: "clears zero" there is a
        # statement about the market's drift since a number we never saw, and
        # printed beside our picks it reads as a finding about the model --
        # exactly the misreading this function was rewritten to stop.
        read = "says nothing about the model"
    elif ci is None:
        read = "n=1, no interval"
    elif ci[0] > 0:
        read = "interval clears zero"
    elif ci[1] < 0:
        read = "interval is below zero"
    else:
        read = "interval spans zero: no evidence either way"
    ci_txt = "" if ci is None else " [{:+.2f}, {:+.2f}]".format(100.0 * ci[0], 100.0 * ci[1])
    return ["{}".format(label),
            "    mean {:+.2f}pp{}  ·  moved toward {} of {} ({:.0%})  ·  {} unmoved  ·  {}"
            .format(100.0 * mean, ci_txt, toward, n, toward / n, flat, read)]


def clv_record_lines(all_rows):
    """Did the market move toward these picks? The fastest honest read on edge
    -- once it is measured from the right place.

    WHY THIS AND NOT ROI. Three walk-forward tests over 2010-2025 NFL said the
    signals here cannot out-predict a closing line -- jointly they explain
    R2=0.0027 of its residual -- so the interesting question is no longer
    "is our number better" but "does the market come toward us at all". That
    is answerable in weeks; an ROI with a usable confidence interval on a few
    dozen picks a week is not answerable until next season.

    TWO BASELINES, AND EVERY LINE NAMES ITS OWN. Until 2026-10-29 this printed
    one unlabelled "Line movement" mean, measured from the BOOK'S OPEN -- and on
    2026-10-22 that baseline was shown to be the whole signal: over 116 priced
    picks, +2.96pp [+1.56, +4.41] from the open became +0.35pp [-0.31, +0.99]
    from the price when the pick existed (NFL +7.90pp -> -0.50pp). The open
    can predate our first sighting of a game by days. So:
      * FROM OUR FIRST CAPTURE (`clv_first_delta`, schema 4+) is the headline,
        and is the only line that can say anything about the model.
      * FROM THE BOOK'S OPEN (`clv_delta`) is still printed, because it is the
        only figure with history behind it, but it is ALWAYS labelled as market
        drift and not a model result, whatever its n. A row is never moved from
        one pool to the other.

    AN INTERVAL, NOT AN n THRESHOLD. The old caveat was `n < 100`, and it is what
    let the overstated figure through: on 2026-10-29 CFB reached 133
    book-open picks and printed "+1.87pp" with nothing under it, while MLB's 7
    still got a warning. A sample size says nothing about whether a mean is
    distinguishable from the null; its interval does. So every mean prints with
    its 95% bootstrap interval and says plainly whether that clears zero.

    MEAN MOVEMENT IN PROBABILITY POINTS, plus the share of picks the market
    moved toward. Both are reported because they fail differently: a single
    steamed longshot can carry the mean while most picks drifted the wrong
    way, and a 51% share can sit on movement too small to mean anything.

    THE NULL IS 0.0pp, not 50%. With no edge the market is as likely to move
    away as toward. Picks the feed could not measure (unpriced, a pulled market,
    or a row from before `odds_first_seen`) are EXCLUDED from that baseline's
    pool rather than counted as no movement, which would drag the mean toward
    zero by construction.

    Silent until either baseline is measurable, rather than printing a 0.0pp
    that would read as a finding."""
    graded = [r for r in all_rows if r.get("verdict") in ("HIT", "MISS", "PUSH")]
    first = [r["clv_first_delta"] for r in graded if r.get("clv_first_delta") is not None]
    book = [r["clv_delta"] for r in graded if r.get("clv_delta") is not None]
    if not first and not book:
        return []
    out = []
    if first:
        out += _clv_line("Line movement from OUR FIRST CAPTURE (the price when the pick "
                         "existed; null 0.0pp):", first)
    else:
        out.append("Line movement from OUR FIRST CAPTURE: none measured yet "
                   "(recorded from schema 4, 2026-10-29; null 0.0pp)")
    if book:
        out += _clv_line("Book open -> close, MARKET DRIFT, NOT A MODEL RESULT (the open can "
                         "predate our first sighting by days; overstated the model on "
                         "2026-10-22):", book, verdict=False)
    return out


# Which sports print market_band_lines under their all-time record. NBA only,
# because that is where the question came from (2026-12-03): its live picks
# hit 66.7% on 87 against the backtest's 77.3% over the same weeks of three
# seasons, and the 70-79 band went 13-13. The function is sport-agnostic; add a
# sport here when someone needs the same read for it, and say why.
MARKET_BAND_SPORTS = ("nba",)
# Score bands, 10 wide from NBA's standout threshold (70). Anything a later
# config lets through below 70 lands in "under 70" rather than vanishing.
MARKET_BANDS = ((90, 101, "90-100"), (80, 90, "80-89"), (70, 80, "70-79"), (0, 70, "under 70"))


def market_band_lines(all_rows):
    """Per score band: did the picks win more or less often than THE MARKET
    said they would, on the same games?

    WHY THE MARKET AND NOT THE BACKTEST. On 2026-12-03 NBA's live picks were
    66.7% (58-29) against a backtest of 77.3% over the same calendar weeks of
    2023-26, which reads as the model breaking. But the market's own no-vig
    chance on those exact 87 picks was 73.1%: favourites as a whole lost more
    than usual that month, and the model's part of the gap was -6.4pp
    [-16.2, +2.9]. A backtest-vs-live comparison mixes the model with the luck
    of the games; hit rate minus the market's chance for the SAME side on the
    SAME game takes the games' luck out, and is the number a threshold or
    weight change would have to move. Nothing here is fed back into scoring
    (invariant 1): it is read-only, after the fact.

    THE MARKET'S CHANCE is the row's stored `odds` block (sticky, so the last
    pre-game price the store held, usually close to tip) with the vig removed
    proportionally by parlay_boost.fair_prob -- the Bets tab's own method,
    measured on 5,788 NFL sides (tools/devig_calibration.py). A row needs BOTH
    moneylines; one side alone cannot say how much of it is margin. Rows
    without them are counted and excluded, never treated as a coin flip.

    LATEST RUN PER SLATE (latest_run_rows), like ledger_totals: a date graded
    twice must count once. Pushes and ungraded verdicts sit out (an NBA game
    cannot tie, and a push has no hit/miss to compare).

    THE INTERVAL is the mean of (hit - market chance) per pick, by
    _clv_interval's exact procedure (4,000 resamples, seed 17), so a run twice
    on the same ledger prints the same numbers. The null is 0.0pp: a model
    with no information beyond the price wins exactly as often as priced.
    Bands are reported, not acted on -- splitting 87 picks four ways is how a
    13-13 band gets mistaken for a finding; the line says so when it spans
    zero.

    Silent when no row is measurable, rather than printing a 0.0pp."""
    usable, missing = [], 0
    for date_rows in latest_run_rows(all_rows).values():
        for row in date_rows:
            if row.get("verdict") not in ("HIT", "MISS") or row.get("score") is None:
                continue
            side = row.get("side")
            if side not in (row.get("home"), row.get("away")):
                missing += 1
                continue
            fair = parlay_boost.fair_prob(row.get("odds"), side == row.get("home"))
            if fair is None:
                missing += 1
                continue
            usable.append((row["score"], row["verdict"] == "HIT", fair))
    if not usable:
        return []

    def line(label, picks):
        n = len(picks)
        hits = sum(1 for _, h, _ in picks if h)
        fair = sum(f for _, _, f in picks) / n
        diffs = [(1.0 if h else 0.0) - f for _, h, f in picks]
        ci = _clv_interval(diffs)
        if ci is None:
            read, ci_txt = "n=1, no interval", ""
        else:
            ci_txt = " [{:+.1f}, {:+.1f}]".format(100.0 * ci[0], 100.0 * ci[1])
            read = ("interval clears zero" if ci[0] > 0 else
                    "interval is below zero" if ci[1] < 0 else
                    "interval spans zero: no evidence either way")
        return "    {:<9} {:>3}-{:<3} hit {:5.1%}  ·  market {:5.1%}  ·  {:+.1f}pp{}  ·  {}".format(
            label, hits, n - hits, hits / n, fair, 100.0 * (hits / n - fair), ci_txt, read)

    out = ["Against the market, by score (hit minus the no-vig chance of the same side; "
           "null 0.0pp):", line("all", usable)]
    for lo, hi, label in MARKET_BANDS:
        band = [p for p in usable if lo <= p[0] < hi]
        if band:
            out.append(line(label, band))
    if missing:
        out.append("    ({} graded pick{} lack a two-sided price and are excluded)".format(
            missing, "" if missing == 1 else "s"))
    return out


def render(date, picks, rows, store_size, assume_lines, ledger_rows=None,
           not_recorded=None, out=sys.stdout):
    def w(line=""):
        out.write(line.rstrip() + "\n")

    w()
    w("Signal Score picks — {}   ({} pick{} from {} game{})".format(
        date, len(picks), "" if len(picks) == 1 else "s",
        store_size, "" if store_size == 1 else "s"))
    if any(r[4] == "estimate" for r in rows):
        w("Rows marked (est) are graded against the run estimate shown beside the pick, not a market line:")
        w("that is a calibration check on our own number, so it is tallied separately from outcome-graded rows.")
    if assume_lines:
        w("--assume-lines ON: rows marked (asm) use ASSUMED reference numbers "
          "(game {} / team {} / F5 {} / run line ±{}).".format(
              ASSUMED_LINES["game_total"], ASSUMED_LINES["team_total"],
              ASSUMED_LINES["first_five_total"], ASSUMED_RUN_LINE))
        w("Those are conventional round numbers, NOT real market lines — no line data exists in this project.")
    for pick, game, result, verdict, basis in rows:
        flags = "  ⚑ " + ",".join(pick["flags"]) if pick["flags"] else ""
        w()
        w("{:<3} {}  {}".format(pick["score"], matchup(pick, game),
                                short_start(pick["start"])))
        w("{}{}: {}".format(INDENT, pick["market"], pick["side"]))
        w("{}{}".format(INDENT, fit(result)))
        w("{}{}{}".format(INDENT, verdict + BASIS_SUFFIX.get(basis, ""), flags))
    w()
    for line in summary_lines(date, rows):
        w(line)
    for line in alltime_lines(ledger_rows, not_recorded):
        w(line)


def summary_lines(date, rows):
    """The day's records -- one per grading basis, never combined.

    An outcome-graded row says the pick matched what happened; an estimate-graded
    row says it matched our own point estimate. Averaging those into a single
    percentage would state a stronger claim than the estimate rows support, so
    each basis keeps its own record and the non-graded verdicts are counted
    beside them.
    """
    records = {b: {"HIT": 0, "MISS": 0, "PUSH": 0} for b in BASES}
    other = {}
    for _, _, _, verdict, basis in rows:
        if basis in records and verdict in records[basis]:
            records[basis][verdict] += 1
        else:
            other[verdict] = other.get(verdict, 0) + 1

    parts = []
    for basis in BASES:
        rec = records[basis]
        n = rec["HIT"] + rec["MISS"]
        if not n and not rec["PUSH"]:
            continue
        # A basis can hold nothing but pushes (an estimate landed exactly on the
        # actual). Report the pushes without an empty 0-0 (n/a) record.
        seg = "{} {}-{}{} on {} pick{}".format(
            BASIS_LABEL[basis], rec["HIT"], rec["MISS"],
            " ({:.0f}%)".format(100.0 * rec["HIT"] / n) if n else "",
            n, "" if n == 1 else "s")
        if rec["PUSH"]:
            seg += " [{} push]".format(rec["PUSH"])
        parts.append(seg)
    parts.extend("{} {}".format(v, k.lower()) for k, v in sorted(other.items()))
    parts.append("{} total".format(len(rows)))

    lines = ["Summary  {}:  {}".format(date, "  ·  ".join(parts))] if parts else []
    pending = sum(1 for r in rows if r[3] in RERUNNABLE)
    if pending:
        lines.append("         {} pick{} unresolved — re-run after they finish.".format(
            pending, "" if pending == 1 else "s"))
    return lines


# Report order for the non-regular phases, each on its own line under the
# regular-season headline. Explicit rather than sorted so the playoffs always
# read directly below the season they follow.
_PHASE_ORDER = ("regular", "postseason", "preseason", "exhibition", PHASE_UNKNOWN)


def _label(text):
    """A report label padded to the column the record starts in, with at least
    one space after it. A plain 19-wide pad was used first and printed
    "All-time (regular):Outcome-graded" -- that label is exactly 19 characters,
    so the pad added nothing. "All-time:" still comes out byte-identical."""
    return text.ljust(18) + " "


def _phase_dates(all_rows, phase):
    """How many slates' latest runs recorded at least one pick of `phase`."""
    return sum(1 for rows in latest_run_rows(all_rows).values()
               if any(r.get("status") == STATUS_RECORDED and r.get("bet_type")
                      and _row_phase(r) == phase for r in rows))


def _record_parts(records):
    """The per-basis "Outcome-graded 12-8 (60%) on 20 picks [1 push]" segments,
    shared by the all-time headline and each phase line so the two can never
    format a record differently."""
    parts = []
    for basis in BASES:
        rec = records[basis]
        n = rec["HIT"] + rec["MISS"]
        if not n and not rec["PUSH"]:
            continue
        seg = "{} {}-{}{} on {} pick{}".format(
            BASIS_LABEL[basis], rec["HIT"], rec["MISS"],
            " ({:.0f}%)".format(100.0 * rec["HIT"] / n) if n else "",
            n, "" if n == 1 else "s")
        if rec["PUSH"]:
            seg += " [{} push]".format(rec["PUSH"])
        parts.append(seg)
    return parts


def alltime_lines(all_rows, not_recorded=None):
    """The standing record across every date in the ledger, computed from the
    rows on each read. Same two-basis split as the day's summary -- an all-time
    number that blended them would make the same overstated claim.

    Dates with nothing to grade are reported as their own counts rather than
    folded in silently: a day the generator never ran is a gap in the record, and
    a gap that looks like an absence is indistinguishable from never having asked.
    """
    lines = []
    if all_rows:
        # THE HEADLINE IS REGULAR SEASON ONLY once any other phase has picks.
        # Until then every row is regular (see _row_phase) and this block prints
        # exactly what it always did -- checked byte-for-byte against the real
        # ledger for all four sports when the split was added. After, each other
        # phase gets its own line below and is never summed into this one.
        pick_phases = {_row_phase(r) for r in all_rows
                       if r.get("status") == STATUS_RECORDED and r.get("bet_type")}
        split = bool(pick_phases - {"regular"})
        records, counts = ledger_totals(all_rows, phase="regular" if split else None)
        parts = _record_parts(records)
        # Dates counted per phase from each slate's LATEST run -- the same rows
        # the records come from -- so a line's date count and its record always
        # describe the same slates. Unsplit, this is exactly the old count.
        graded = (_phase_dates(all_rows, "regular") if split
                  else counts.get(STATUS_RECORDED, 0))
        parts.append("{} date{}".format(graded, "" if graded == 1 else "s"))
        lines.append(_label("All-time (regular):" if split else "All-time:") + "  ·  ".join(parts))
        lines.append("         (forecast accuracy: how often the picks were right, not whether they would have paid)")
        gaps = []
        if counts.get(STATUS_NO_PICKS):
            gaps.append("{} with no pick over the bar".format(counts[STATUS_NO_PICKS]))
        if counts.get(STATUS_NO_STORE):
            gaps.append("{} with no store committed".format(counts[STATUS_NO_STORE]))
        if gaps:
            lines.append("         gaps: {} — recorded as such, not counted as losses".format(
                ", ".join(gaps)))
        # THE PRICED AND CLV LINES READ EACH SLATE'S LATEST RUN, like the
        # record above them (2026-12-06). They used to read every run, so a
        # date graded twice counted twice: CFB's 2026-10-17 was graded by two
        # runs on 10-18, 25 priced picks each, and "At the price" read 203-75
        # on 278 (ROI -8.1%) where the slates the headline counts give 186-67
        # on 253 (-7.4%); its "carry no price" count was inflated the same
        # way (159 against 119). The headline and the market bands already
        # used latest_run_rows; now every line of this block describes the
        # same picks. The book-open drift line moved with it (+1.83pp on 278
        # to +1.70pp on 253); the first-capture line already read latest runs.
        latest = [r for rows in latest_run_rows(all_rows).values() for r in rows]
        regular = [r for r in latest if _row_phase(r) == "regular"] if split else latest
        lines.extend(priced_record_lines(regular))
        lines.extend(clv_record_lines(regular))
        # One sport's ledger at a time (main filters by sport), so this asks
        # "is this report for a MARKET_BAND_SPORTS sport". Other sports' output
        # is byte-for-byte what it was.
        if {_row_sport(r) for r in regular} <= set(MARKET_BAND_SPORTS):
            lines.extend(market_band_lines(regular))
        for phase in _PHASE_ORDER:
            if phase == "regular" or phase not in pick_phases:
                continue
            p_records, _ = ledger_totals(all_rows, phase=phase)
            p_rows = [r for r in latest if _row_phase(r) == phase]
            p_dates = _phase_dates(all_rows, phase)
            parts = _record_parts(p_records)
            parts.append("{} date{}".format(p_dates, "" if p_dates == 1 else "s"))
            label = "Phase unknown:" if phase == PHASE_UNKNOWN else phase.capitalize() + ":"
            lines.append(_label(label) + "  ·  ".join(parts))
            lines.extend("  " + line for line in priced_record_lines(p_rows))
            lines.extend("  " + line for line in clv_record_lines(p_rows))
    if not_recorded:
        lines.append("         (this run not added to the all-time record: {})".format(not_recorded))
    return lines


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #

def die(msg, code=EXIT_USAGE):
    sys.stderr.write("signal_report: {}\n".format(msg))
    sys.exit(code)


def refuse(sport_key, date, why, advice=""):
    """Say that a run was not recorded, where it will be seen. Returns the exit code.

    THE EXIT CODE IS NOT ENOUGH: every grading step but MLB's is continue-on-error,
    so a refusal alone leaves the job green. The annotation names what happened,
    and the `refused` output lets the workflow's last step fail the job once every
    other step has had its turn."""
    said = "{} {} was not recorded: {}.".format(sport_key, date, why)
    sys.stderr.write("signal_report: REFUSED. {}\n  Nothing was written, and what is on file stands.\n{}".format(
        said, "  {}\n".format(advice) if advice else ""))
    if os.environ.get("GITHUB_ACTIONS"):
        print("::error title=Grading run refused::" + " ".join(said.split()))
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write("refused=true\n")
    return EXIT_REFUSED


def warn_unknown_phase(sport_key, date, new_rows):
    """Name the picks recorded without a season phase. They are kept, on their own
    line of the report and out of the regular-season record, because refusing them
    would cost the day: the store rolls next. A later run that knows may say so."""
    odd = ["{} @ {}".format(r["away"], r["home"]) for r in new_rows if r.get("season_phase") == PHASE_UNKNOWN]
    if odd:
        said = ("{} {}: the feed did not say whether {} was regular season or playoffs. Recorded as phase unknown, "
                "in neither record".format(sport_key, date, ", ".join(odd)))
        sys.stderr.write("signal_report: warning: {}\n".format(said))
        if os.environ.get("GITHUB_ACTIONS"):
            print("::warning title=Season phase unknown::" + said)


def nothing_to_record(args):
    """The exit code of a run that found nothing to add and has said why. Clean for a
    scheduled run. Not for a person who asked for something on file to be replaced:
    exit 0 there would read as done."""
    if args.supersede is None:
        return EXIT_OK
    sys.stderr.write("signal_report: NOT SUPERSEDED. Nothing was recorded, for the reason above.\n")
    return EXIT_REFUSED


def yesterday_et():
    """Yesterday in US/Eastern -- the slate boundary that matches the site's
    displayed start times.

    Delegates to slate_clock, which generate_insights now uses to stamp the
    store. That shared definition is the point: the two used to compute the
    slate date independently, in different zones, and the disagreement cost two
    days of MLB grading. See that module."""
    return slate_clock.yesterday()


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description="Report how a date's top Signal Score picks actually did (read-only).")
    p.add_argument("--date", default=None, metavar="YYYY-MM-DD",
                   help="slate date to report on (default: yesterday, US/Eastern)")
    p.add_argument("--sport", default=DEFAULT_SPORT_KEY, metavar="SPORT",
                   help="sport key to grade, resolved against config's sport-keyed "
                        "blocks and the store's sport partition (default: {})"
                        .format(DEFAULT_SPORT_KEY))
    p.add_argument("--store", default=STORE_PATH, help="insights game store path")
    p.add_argument("--rev", default=None, metavar="GIT_REV",
                   help="read the store from a git revision (the store only ever holds one slate)")
    p.add_argument("--min-score", type=int, default=None, metavar="N",
                   help="Signal Score floor (default: betting_signals.<sport>.standout_threshold)")
    p.add_argument("--all-markets", action="store_true",
                   help="every market with a lean at/above the floor, not one standout per game")
    p.add_argument("--assume-lines", action="store_true",
                   help="grade totals/run lines against ASSUMED reference numbers (opt-in, labeled)")
    p.add_argument("--no-record", action="store_true",
                   help="report without adding this date to the all-time record ({})".format(LEDGER_PATH))
    p.add_argument("--supersede", default=None, metavar="WHY",
                   help="record a run that takes back or changes what is on file for its date "
                        "(refused without this). By hand only, once Ryan has asked for it: the reason "
                        "is written on every row")
    args = p.parse_args(argv)
    if args.supersede is not None and not args.supersede.strip():
        die("--supersede needs the reason in words")
    if args.date:
        try:
            datetime.date.fromisoformat(args.date)
        except ValueError:
            die("--date must be YYYY-MM-DD, got {!r}".format(args.date))
    else:
        args.date = yesterday_et()
    return args


def main(argv=None):
    args = parse_args(argv)
    try:
        return report(args)
    except LedgerFault as e:
        return refuse(args.sport, args.date, str(e))


def report(args):
    config = load_config()
    sport_key = args.sport
    if sport_key not in config:
        die("--sport {!r} is not configured (config.yaml has no {!r} block)"
            .format(sport_key, sport_key))
    sport = adapter_for(sport_key)
    if sport is None:
        # Refusing beats falling through to MLB's rules: grading a soccer match
        # by codedGameState and innings would produce a confident wrong verdict
        # and write it to an append-only ledger.
        die("--sport {!r} has no grading adapter (SPORT_ADAPTERS knows: {})"
            .format(sport_key, ", ".join(sorted(SPORT_ADAPTERS))))
    threshold = (config.get("betting_signals") or {}).get(sport_key, {}).get("standout_threshold", 50)
    min_score = args.min_score if args.min_score is not None else threshold

    run_id, source = _now_iso(), (
        "{}@{}".format(args.store, args.rev) if args.rev else args.store)
    recordable, why_not = is_recordable(args, min_score, threshold)
    if args.supersede is not None and not recordable:
        die("--supersede records a run, and this one is not recorded: {}".format(why_not))

    # AN EMPTY PARTITION IS NOT FATAL ON ITS OWN. It used to die here, before
    # the two checks below that can tell what it means, and on 2026-09-28 it
    # red-lined the daily run: the MLB regular season ended 09-27, that date was
    # graded (12 picks) by the 18:00 UTC run, whose regenerate then cleared
    # MLB's partition for a day with no games -- so the 19:02 UTC run found
    # nothing and exited 2 from the one strict grading step. The same would
    # happen on every postseason off day and every day of the offseason.
    # An empty store now goes through the same questions as a rolled-forward
    # one: no games that day -> clean; date already graded -> clean; games were
    # played and nothing covers them -> the recorded gap and failure below.
    store = _sport_partition(load_store(args.store, args.rev), sport_key)

    # A STOOD-DOWN SPORT GRADES WHAT IT HOLDS, AND NOTHING ELSE.
    #
    # Taking a sport out of `active_game_sports` stops generate_insights from
    # building, clearing or rolling its partition forward, so that partition
    # stays exactly as the last pre-flip run committed it. Two consequences,
    # and this branch exists for both:
    #
    #   * THE LAST SHIPPED PICK IS STILL ON DISK, and it is a real pick the site
    #     showed. MLB was stood down mid-World Series (Brewers lead the Rays 2-0
    #     on 2026-10-25, Game 3 on 10-26, Game 7 if needed on 10-31): the
    #     partition held a live pick (TB @ MIL, NRFI, slate 2026-10-24) on the
    #     day this was written. When the store covers the date being graded,
    #     grading proceeds EXACTLY as for an active sport -- same overlap check,
    #     same rows, same failure on a genuine gap -- so nothing shipped before
    #     the flip is stranded. That path is the load-bearing one; it is
    #     pinned in test_stand_down.
    #
    #   * EVERY OTHER DAY IS NOT A GAP. Before this, the strict MLB step would
    #     have asked StatsAPI for yesterday's slate every morning, found World
    #     Series games the frozen store does not cover, written a `no_store` row
    #     saying the record has a hole and redded the workflow -- for a sport
    #     nobody asked to pick. And once the Series ended it would have gone
    #     quiet on the empty-slate path all winter, then redded on Opening Day
    #     2027. So a stood-down sport whose store does not cover the date exits
    #     clean, writes NO row (an absence by design is not a gap, and a
    #     no_store row would claim one), and makes no network call at all.
    #
    # A date already graded is also done: the frozen store keeps covering that
    # date for every later cron entry the same day (there are four), where an
    # active sport's store would have rolled forward and hit the already-graded
    # branch below. Re-grading it would append the same rows under a new
    # run_id, four times.
    #
    # Only for a run that could record. A --no-record look at a stood-down sport
    # asked a specific question and still gets its answer. A --rev run without it is
    # one that records, so it stops here too when the date is graded: looking again at
    # an MLB date needs both flags.
    if recordable and not is_game_sport_active(config, sport_key):
        stamps = store_slate_dates(store)
        if args.date not in stamps:
            print("signal_report: {} is stood down (not in active_game_sports) and its "
                  "frozen store covers {}, not {} -- nothing it shipped is due. No row "
                  "written: a stood-down sport's quiet day is not a gap.".format(
                      sport_key, "/".join(stamps) or "nothing", args.date))
            return nothing_to_record(args)
        graded = [row for row in history_of(args.date, sport_key) if _has_pick(row)]
        if graded:
            print("signal_report: {} is stood down and {} is already graded ({} pick{} "
                  "at {}); its frozen store still covers that date, so nothing to do."
                  .format(sport_key, args.date, len(graded), "" if len(graded) == 1 else "s",
                          max(row.get("run_id") or "" for row in graded)))
            return nothing_to_record(args)
        print("signal_report: {} is stood down, but its frozen store holds {} game{} for "
              "{} -- grading what it shipped before the flip.".format(
                  sport_key, len(store), "" if len(store) == 1 else "s", args.date))

    session = requests.Session()
    try:
        slate = sport["fetch_slate"](session, config, args.date)
    except requests.RequestException as e:
        die("schedule fetch failed for {}: {}".format(args.date, e))

    # A LEAGUE THAT DID NOT PLAY IS NOT A GAP IN OUR RECORD.
    #
    # An empty slate means the schedule itself is empty for this date, and the
    # overlap check below cannot tell that apart from a store that has rolled
    # forward -- both produce zero overlap. Before this, the two were treated
    # identically: die, and write a `no_store` row saying the record has a hole
    # in it. CFB alone would do that four days most weeks and every day from
    # February to August; the real 2026-08-26..28 run wrote three such rows for
    # CFB and two for EPL on dates neither league had a single fixture.
    #
    # The ledger describes days there were picks to grade. A day the league did
    # not play has no row, and that absence is correct rather than missing.
    #
    # ACCEPTED LIMIT: an upstream returning an empty payload on a real game day
    # would read as "no games" here. A fetch that FAILS still raises above, so
    # this only covers a 200 with nothing in it. The alternative -- a warning on
    # every genuinely empty day -- is the alarm fatigue this repo keeps refusing,
    # and it would fire hundreds of times a year to catch something that has not
    # happened yet.
    if not slate:
        print("signal_report: no {} games scheduled for {} -- nothing to grade. "
              "(Not a gap: the league did not play.)".format(sport_key, args.date))
        return nothing_to_record(args)

    # Verify the store actually covers the requested date before grading anything
    # against it. Sharing a game with the slate is NOT ENOUGH by itself: MLB lists a
    # postponed game on the day it was called off AND the day it is played, under one
    # gamePk, so on 2026-07-28 and 09-22 one rainout let the next day's store
    # through and its picks were recorded here as UNRESOLVED (backlog 78). A game
    # from a later build is not this day's pick, whatever its id: see built_after.
    usable = {pk: e for pk, e in store.items() if not built_after(e, args.date)}
    overlap = [pk for pk in usable if pk in slate]
    if not overlap:
        stamps = store_slate_dates(store) or ["unknown"]
        # A run whose date is ALREADY graded has learned nothing, and neither the
        # ledger nor the exit code should suggest otherwise. The store holds one
        # slate at a time, so anything reading it after it has rolled forward finds
        # no overlap for a date that was graded correctly hours earlier --
        # daily-stats-and-grade.yml does exactly this twice a day (grade,
        # regenerate, grade again), and a --rev replay pointed past the date does
        # the same. Writing a no_store row there buries real gaps in noise; dying
        # there is worse, because it reds the whole workflow run and fires its
        # "grading failed" annotation for a day whose picks are already in the
        # record -- which trains everyone to ignore the one signal that marks a
        # genuine gap. Report it on stdout and exit clean instead.
        #
        # Only for a run that could have recorded this date, though: a fixture or
        # --no-record run asked to read one specific store, and "that store does
        # not cover this date" remains the answer it needs.
        if recordable:
            dated = history_of(args.date, sport_key)
            graded = [row for row in dated if _has_pick(row)]
            if graded:
                print("signal_report: {} is already graded -- {} pick{} recorded at {}. "
                      "This store covers {}; nothing to do.".format(
                          args.date, len(graded), "" if len(graded) == 1 else "s",
                          max(row.get("run_id") or "" for row in graded), "/".join(stamps)))
                return nothing_to_record(args)
            # A gap that is ALREADY WRITTEN DOWN is equally not news. The two
            # reasons above -- the ledger and the exit code should not claim a
            # discovery a run did not make -- apply verbatim to a date whose
            # absence some earlier run already recorded, and the trigger is not
            # hypothetical: this workflow runs on TWO cron entries a day
            # (scheduler-outage insurance, see daily-stats-and-grade.yml), and
            # a store that has rolled past the date is still rolled past it two
            # hours later. Without this branch the second entry re-derives the
            # same gap, appends a second no_store row for it, and reds a second
            # workflow run -- so one real outage produces N rows and N failures,
            # N being however many entries happen to fire that day. That is the
            # same "trains everyone to ignore the failure" problem, arriving by
            # repetition rather than by mis-attribution. One gap, one row, one
            # failed run: the FIRST run to find it records it and dies loudly,
            # and every later rediscovery of that same recorded fact exits clean.
            #
            # Any status row counts, not just no_store: a `no_picks` date has a
            # recorded answer too, so a later store-less run has nothing to add
            # to it (and overwriting that answer with a vaguer no_store one would
            # actively lose information).
            recorded_gap = [row for row in dated
                            if row.get("status") in (STATUS_NO_STORE, STATUS_NO_PICKS)]
            if recorded_gap:
                newest = max(recorded_gap, key=lambda row: row.get("run_id") or "")
                print("signal_report: {} is already recorded as {} at {}. "
                      "This store covers {}; nothing to do.".format(
                          args.date, newest.get("status"), newest.get("run_id") or "unknown",
                          "/".join(stamps)))
                return nothing_to_record(args)
        # Write the gap down before exiting. A date with no store is a fact about
        # the record -- left unwritten it is indistinguishable from a date nobody
        # ever asked about, and these accumulate every day the generator is not run.
        # A genuinely first-seen gap has neither a pick-bearing run nor a status row
        # above to find, so it lands here and is recorded, and fails loudly, exactly
        # as it always has.
        if recordable:
            append_ledger([build_status_row(args.date, STATUS_NO_STORE, source, run_id,
                                            note="store covers {}".format("/".join(stamps)),
                                            sport_key=sport_key)])
        die("store {}{} covers {} ({} games), not {} — no gamePk overlap.\n"
            "  Try: --date {}   or   --rev <commit whose store covers {}>\n"
            "  (the store is pruned to one slate per run; past slates live in git history)".format(
                args.store, " @ " + args.rev if args.rev else "",
                "/".join(stamps), len(store), args.date, stamps[0], args.date))

    store = usable
    undated = sum(1 for pk in overlap if not store[pk].get("slate_date"))
    if undated:
        print("signal_report: {} of the {} stored games on {}'s schedule do not say which day they were "
              "built, so nothing here shows this store was made before those games. Matched on the "
              "schedule alone.".format(undated, len(overlap), args.date))
    picks = collect_picks(store, config, min_score, args.all_markets,
                          sport_key=sport_key, sport=sport)
    # A store covering several dates carries picks that belong to other days'
    # runs; grading them here would record a verdict for a match that has not
    # been played. Dropped rather than graded, and counted out loud so a thin
    # slate reads as "deferred" rather than as picks going missing.
    if sport.get("store_spans_dates"):
        due = [p for p in picks if p["gamePk"] in slate]
        deferred = len(picks) - len(due)
        if deferred:
            print("signal_report: {} pick{} deferred -- their fixtures are not on {} "
                  "(this sport's store spans several dates)"
                  .format(deferred, "" if deferred == 1 else "s", args.date))
        picks = due
    if len(overlap) < len(store):
        # Not a warning for a sport whose store legitimately spans several
        # dates -- there the off-date fixtures are DEFERRED (reported above),
        # not listed as UNRESOLVED, and calling that a warning every single run
        # would be crying wolf about the design working.
        if not sport.get("store_spans_dates"):
            sys.stderr.write("signal_report: warning: {} of {} stored games are not on the {} "
                             "schedule; their picks are listed as UNRESOLVED\n".format(
                                 len(store) - len(overlap), len(store), args.date))

    # Postponed picks: find where (if anywhere) the game was actually played, so
    # the row can say so instead of just "Postponed".
    called_off = {p["gamePk"] for p in picks
                  if p["gamePk"] in slate and sport["is_called_off"](slate[p["gamePk"]])}
    replays = {}
    if called_off:
        try:
            replays = sport["fetch_replay_dates"](session, config, called_off)
        except requests.RequestException:
            replays = {}  # best-effort; the row still reports the postponement

    rows = []
    for pick in picks:
        game = slate.get(pick["gamePk"])
        pick["replayed_on"] = replays.get(pick["gamePk"])
        result, verdict, basis = sport["grade"](pick, game, args.assume_lines)
        rows.append((pick, game, result, verdict, basis))

    # The standing record. Only a canonical run may add to it; every run still
    # displays it, so the all-time number is visible even from a fixture run.
    refused = False
    if recordable:
        new_rows = (build_pick_rows(args.date, rows, source, run_id, sport_key=sport_key, sport=sport) if rows
                    else [build_status_row(args.date, STATUS_NO_PICKS, source, run_id, sport_key=sport_key)])
        history = history_of(args.date, sport_key)
        on_file = latest_run_rows(history).get((args.date, sport_key), [])
        undone, changes = compare_runs(on_file, new_rows, history)
        # The reader has the last word on which run speaks for a date. A run it would
        # not pick, or would pick together with another, must not go on file with a
        # sentence saying that it does.
        speaks = latest_run_rows(history + new_rows).get((args.date, sport_key)) == new_rows
        if undone and args.supersede is None:
            refused, why_not = True, "it would undo results on file; see REFUSED"
            refuse(sport_key, args.date, "it would undo run {}: {}".format(on_file[0].get("run_id"), "; ".join(undone)),
                   "The likeliest cause is a short or unfinished answer from the feed. If this run is the right one, "
                   "a person records it with --supersede \"why\".")
        elif on_file and not undone and not changes:
            why_not = "{} already says this, at {}".format(args.date, on_file[0].get("run_id"))
        elif not speaks:
            refused, why_not = True, "it could not take effect; see REFUSED"
            refuse(sport_key, args.date, "it could not take effect: " + (
                "it has no picks, and the run at {} has. A day with picks is spoken for by its newest run with "
                "picks, so this would sit on file unread".format(on_file[0].get("run_id"))
                if not rows and _has_pick(on_file[0]) else
                "its time, {}, is not later than that of the run on file, {}. Run it again, and check the "
                "clock".format(run_id, on_file[0].get("run_id"))))
        else:
            if undone:
                for row in new_rows:
                    row["note"] = "supersedes {}: {}".format(on_file[0].get("run_id"), args.supersede.strip())
            elif args.supersede is not None:
                print("signal_report: --supersede was not needed, since nothing on file is undone. Its reason is not kept.")
            append_ledger(new_rows)
            if on_file:
                print("signal_report: this run now speaks for {} {}, in place of {}. {}.".format(
                    sport_key, args.date, on_file[0].get("run_id"), "; ".join(undone + changes)))
            warn_unknown_phase(sport_key, args.date, new_rows)

    # SCOPED TO THIS SPORT. The all-time record is rendered from these rows, and
    # handing an EPL run the whole ledger would print MLB's 180-pick history
    # under an EPL header -- a number that looks like EPL's record and is not.
    # _row_sport reads a row written before the field existed as mlb, which it
    # was, so MLB's own totals are unchanged.
    ledger_rows = [r for r in load_ledger() if _row_sport(r) == sport_key]
    render(args.date, picks, rows, len(store), args.assume_lines, ledger_rows, why_not)
    if refused:
        return EXIT_REFUSED
    return EXIT_PENDING if any(r[3] in RERUNNABLE for r in rows) else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
