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
python3 -m experiment.seasons                      # which version is approved for which season, and is it what is here?
python3 -m experiment.refresh nba                  # what next season's file would be; --write makes it
python3 -m experiment.settle --out DIR --recheck 400             # ask about old results again, by hand
```

| File in DIR | One row per | Never |
| --- | --- | --- |
| `predictions.jsonl` | game and slot, about 3 KB | edited, or written after the start |
| `reviews.jsonl` | prediction and forecaster (the ensemble, and production) | written after the start, or able to change a prediction |
| `results.jsonl` | finished or called-off game, and one more per later correction (the last row counts) | joined back into a prediction, or edited |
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
played, waits for any that may still finish (ten days) or be corrected (seven, as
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

## A second requirement before promotion (2026-12-22, not switched on)

`PROMOTION.md`, fixed before any counted game had finished. A challenger that passes
its verdict must also have chances that are about right: as strong as the results,
and fair to home teams. It leaves the protocol and the verdict alone and is read
once, on the verdict's own games.

```
python3 -m experiment.promotion --out DIR          # where each sport stands; no figure before a verdict
python3 -m experiment.research.promotion_power     # how often it passes right and wrong chances, by sport
```

## More than one season (2026-12-22)

Every planned number takes more than one season. Four faults stood in the way,
each reproduced before it was fixed:

| Fault | What it did |
| --- | --- |
| Condition 5 asked for one set of frozen numbers | A challenger better in two seasons "did not pass", because of the refresh the plan itself calls for, and that was on file for good |
| `feeds.frozen` read `<sport>_v1.json` whatever the date | Next season would have started from this season's ratings, under the same fingerprint, and nothing would have said so |
| One wrong file for one game | "Did not pass", also final |
| A game was never looked at after its first result | A score corrected the next day stayed wrong |

**What is approved is `versions.json`**: for each sport and season the files by
fingerprint, the site settings, and the code that predicts, judges, refreshes and
reviews. `python3 -m experiment.seasons` prints the list and whether what is here
is that. The loader takes the season, checks the bytes it parsed, and puts their
fingerprint on the row, so a row cannot name a version that did not make it.

**A new season** (due before the first game: college in late August 2027, the NFL
in early September, the NBA in October):

1. `python3 -m experiment.refresh nba --write experiment/frozen/nba_v2.json`, once
   the season is over. It refuses before that.
2. `python3 -m experiment.seasons --check experiment/frozen/nba_v2.json`. It
   refuses a file that moved a weight, a cut-off, a penalty or an input.
3. The owner approves it as a line in `versions.json`, and the pin in
   `forward-test.yml` on `main` moves to that commit.

Without step 3 the first game day of the season fails and predicts nothing.

**An unexplained row suspends the verdict.** `seasons.py` says what ends that.

**The refresh is the recipe that made v1.** Given the numbers the research had one
season earlier and the season that followed, it makes the v1 file again:

| League | Compared with v1 | Differ | What differs |
| --- | --- | --- | --- |
| NFL | 884 ratings, 32 Elo, 3,806 weights and tree values, 55 selection numbers | 0 | 30 more passers kept, all men who had thrown before. 2 returning men start from their older numbers |
| NBA | 640 ratings, 64 recent ratings, 30 Elo, 1,164 player numbers, 5,049 weights and tree values, 55 selection numbers | 0 | Nothing |
| College | 3,336 ratings, 143 Elo, 3,804 weights and tree values, 55 selection numbers | 0 | 7 of 51,237 passer numbers, none a real passer: one play with no name, and two plays the feed credits to a man called "incomplete" |

"Differ" means by more than 0.000001. The season's home edge was worked out
again and matches; the two rating settings (`lam`, `rho`) stay as v1 has them, as
the plan fixes them, and were not searched for again.

It moves ratings only. The narrow reading of "the same recipe" is deliberate: the
research also refitted the models' weights each season, and a model refitted three
times before its verdict would not be the one that was frozen. The cost is that
NFL's would be judged, in about 2030, on weights fitted through 2025.

## Code

- `model.py`: ratings, regressions, trees, in the standard library. It fits nothing.
- `nfl.py`, `nba.py`, `cfb.py`: inputs, each from games before the one predicted.
- `feeds.py`: fetches the free files and runs the site's own builders for the
  production side. `capture.py`, `settle.py`, `report.py`, `parity.py`: as above.
- `seasons.py`, `versions.json`: which numbers belong to which season.
  `refresh.py`: a new season's ratings from the season before.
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
