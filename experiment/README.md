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
python3 -m experiment.report --out DIR
python3 -m experiment.parity nfl                   # do the frozen models still match the research?
```

| File in DIR | One row per | Never |
| --- | --- | --- |
| `predictions.jsonl` | game and slot, about 3 KB | edited, or written after the start |
| `reviews.jsonl` | prediction and forecaster (the ensemble, and production) | written after the start, or able to change a prediction |
| `results.jsonl` | finished or called-off game | joined back into a prediction |
| `closing.jsonl` | finished game's opening and closing prices | read by anything that predicts |
| `experiment_runs.jsonl` | run and sport: games seen, written, missed | |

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

`python3 -m experiment.review --out DIR --report` says whether each warning would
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
