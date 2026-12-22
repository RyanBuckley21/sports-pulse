# Where the frozen numbers came from

The scripts that measured the challengers and wrote `experiment/frozen/`, kept
as a record. Nothing imports them, no test runs them, and they are written for
one use: dense, and sharing files through a `work/` folder that is not in git.
They need pandas, scikit-learn, LightGBM and pyarrow, and about 1.6 GB of free
files from nflverse and sportsdataverse (2009 to 2026).

| Step | NFL | NBA | College |
| --- | --- | --- | --- |
| Features, each from earlier games only | `nflf`, `nfl_feat` | `nba_fetch`, `nba_ids`, `nba_box`, `nba_abs`, `nba_feat` | `cfbf`, `cfb_feat` |
| Models, fitted on earlier seasons only | `nfl_m`, `nfl_wf` | `nba_m`, `nba_wf` | `cfb_m`, `cfb_wf` |

`rate` is the opponent-adjusted rating, `p468` the site's own picks. `wfu` holds the shared walk-forward and bootstrap code. Then `state`, `coefs`
and `carry` fit everything on seasons before this one, `freeze` writes the
files, and `extra` adds the selection cut-offs.

Choosing games: `sel468` replays this season slate by slate, `selhist` and
`sweep3` do it for earlier seasons, `selopen` at opening prices.

`expected_*.csv` are this season's predictions as the research made them.
`python3 -m experiment.parity <sport>` rebuilds them with the frozen code.

`cfb_named` measured what the college feed's missing passer names cost: over
784 games of 2026, log loss 0.5512 reading the 1.3% it names, 0.5520 calling
them unknown (range -0.0001 to +0.0019), 5 picks changed. They are treated as
unknown because that is true, not because it scored better.
