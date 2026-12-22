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

## What the reviewer's warnings are based on

`warnings_history` and `warnings_other_side`, walk-forward: NFL 2015 to 2026
(3,105 games), NBA 2017 to 2027 (10,479), college 2016 to 2026 (5,824), against
closing prices (NFL) or the last price on file. Ranges are 95%, over slates.

**The model rates its side 5 or more points above the market:**

| | Picks | Said | Won | Won less said | Market said |
| --- | --- | --- | --- | --- | --- |
| NFL | 700 | 63.0% | 52.0% | -11.0 [-14.7, -7.4] | 51.8% |
| NBA | 2,624 | 64.3% | 51.3% | -13.1 [-15.0, -11.2] | 52.5% |
| College | 1,453 | 68.0% | 57.3% | -10.7 [-13.2, -8.2] | 56.1% |

It is the only warning that held in every sport. The picks won what the market
said, not what the model said.

| Warning | NFL | NBA | College | So |
| --- | --- | --- | --- | --- |
| First games of a season | +0.5 [-2.8, +3.9] | -3.7 [-7.0, -0.3] | +0.7 [-1.5, +2.7] | Material in the NBA only |
| Members furthest apart (top 10%) | +2.7 [-2.1, +7.4] | -0.5 [-3.2, +2.2] | +2.2 [-0.7, +5.1] | Not an objection |
| Members closest together | +2.2 [-3.2, +7.3] | 0.0 [-2.9, +2.8] | +0.7 [-2.8, +4.2] | No extra confidence |
| Site's pick is the other side | +5.5 [-3.0, +13.9] | -1.3 [-4.3, +1.5] | -5.1 [-16.0, +4.9] | Listed, never material |

(Won less said, in points.)

`repeatability`: the correlation between a club's odd and even games within one
season. NFL: special teams 0.06, turnovers 0.09, red-zone touchdowns 0.12, then
nothing until 0.34. College: turnovers 0.17, then 0.34. NBA: lowest is
three-point accuracy at 0.46, so nothing is called luck there.

A warning is judged on 500 flagged picks: enough to see a six-point shortfall
four times in five.
