# The forward test

Writes down what each model says about every NFL, NBA and college football game
**before it starts**, and later how it ended. `PROTOCOL.md` is the plan, fixed
before the first counted prediction. Nothing on the site reads any of this, and
no production model is changed by it.

```bash
pip install -r requirements.txt -r experiment/requirements.txt   # pyarrow, for two free files
python3 -m collect.run --out DIR                   # injuries, starters, prices (collect/README.md)
python3 -m experiment.capture --out DIR --slot morning           # or late; --pilot for a trial
python3 -m experiment.review --out DIR             # the case against each pick, before it starts
python3 -m experiment.settle --out DIR
python3 -m experiment.report --out DIR             # look; --write PAGE is the weekly job, and writes a verdict that is due
python3 -m experiment.verdicts --out DIR --reviewer              # was any warning worth having?
python3 -m experiment.parity nfl                   # do the frozen models still match the research?
```

| File in DIR | One row per | Never |
| --- | --- | --- |
| `predictions.jsonl` | game and slot, about 3 KB | edited, or written after the start |
| `reviews.jsonl` | prediction and forecaster (the ensemble, and production) | written after the start, or able to change a prediction |
| `results.jsonl` | finished or called-off game | joined back into a prediction |
| `closing.jsonl` | finished game's opening and closing prices | read by anything that predicts |
| `experiment_runs.jsonl` | run and sport: games seen, written, missed | |
| `verdicts.jsonl` | finished verdict: its words, figures, last game and a fingerprint of what it read | changed, removed or read a second time |

## A verdict is read once (2026-12-22)

The plan always said so. The code did not do it: past the planned number the
report judged every game so far, afresh, each week. In 1,000 simulated records
each, a challenger no better than production passed 2.5% of the time read once,
and 10.2% at one weekly look or another over the next year. 96% of those that
passed at first failed a later look. No verdict had been near when it was found.

`verdicts.py` reads the first planned number of games in the order they were
played, waits for any earlier one still to finish (ten days at most, which is as
long as `settle.py` asks), writes the answer down and prints that line from then
on. The reviewer's warnings had the same fault past 500 flagged picks and are
kept the same way.

If the record behind a verdict changes afterwards, or its line does, the report
says so next to it, gives the answer the changed record would give, and leaves
the verdict alone. The scheduled job refuses to commit a changed or removed line.
What the code cannot stop is a forced push to the data branch. Git keeps the old
commits for a while, and a verdict read again from the same games is the same.

`review.py` was not edited: every review carries its fingerprint, and a change to
how its page is printed would have looked like a change to its rules. Its own
`--report` still judges every pick so far. The job uses `verdicts.py` instead.

**Open, and the owner's to decide: as written, no challenger can pass.** Every
sport's planned number takes more than one season. Ratings are refitted each
season, which makes a second set of frozen numbers, and condition 5 as coded
(`report.conditions`) fails any sample with two. PROTOCOL.md says "no
*unexplained* change of version". Whether a refit by the same recipe is an
explained change has to be settled before the first season boundary, and before
anyone has seen which way it would go. Nothing here decides it.

## Code

- `model.py`: ratings, regressions, trees, in the standard library. It fits nothing.
- `nfl.py`, `nba.py`, `cfb.py`: inputs, each from games before the one predicted.
- `feeds.py`: fetches the free files and runs the site's own builders for the
  production side. `capture.py`, `settle.py`, `report.py`, `parity.py`: as above.
- `frozen/`: every weight, tree, rating and cut-off. A test pins their fingerprints.
- `research/`: how they were made.

## The reviewer

`review.py` argues against each pick. It is rules, not a language model. For
each it writes the strongest argument against, every other objection, what is
unknown, how the answer moves with one input group set level, and what would
change it. **It never edits a prediction and never makes one surer.**

An objection is called material for two reasons only: picks like it fell short
of their stated chance on past seasons, or an input is missing or contradicted
by something known now. On the evidence that means the model standing 5 or more
points above the market, an NBA club's first five games, an unverified starting
quarterback, a missing input, or tonight's NBA list turning the pick over. The
rest is listed as untested. `research/README.md` has the measurements.

`python3 -m experiment.verdicts --out DIR --reviewer` says whether each warning would
have improved accuracy, calibration or return. It gives no answer before 500
flagged picks.

## What it costs

No paid credit. It reads the odds snapshot the site already bought that morning
and the college form the daily job already committed, and it refuses to run where
a CollegeFootballData call could be spent. A run takes under a minute. A row is
about 3 KB: near 50 KB on a weeknight, 350 KB on a full college Saturday, 15 MB a year.

A row also carries `what_if`: the NFL ensemble's answer with each starting
quarterback the other way round, and every NBA regular's worth, so a later
reader can ask what an absence was worth without rebuilding the day.

## Things found while building it

- **The college feed stopped naming passers in 2026**: 1.3% of pass plays, after
  98 to 100% in every season since 2014. Nothing failed. The three quarterback
  inputs are now unknown for the season (`cfb.NAMED_FLOOR`). Every other input
  was compared with last season's and none had moved.
- The site prints "No clear lean" and drops the side. Production is asked for its
  side on every game here (`feeds.naming_every_side`), with `published` saying
  whether the site would have shown it. College scores match the committed store.
- `data/nfl_winprob.json` is refitted on `main` every week, so this test uses its
  own copy, frozen on 2026-12-15's fit. The site's number and the frozen one will
  drift apart.
