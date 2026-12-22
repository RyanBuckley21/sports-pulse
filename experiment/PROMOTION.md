# Promotion: a second requirement, about calibration

Fixed 2026-12-22. On that day six counted predictions were on file and no counted
game had finished in any sport, so nothing below was chosen after seeing a result
of this experiment.

**`PROTOCOL.md` is unchanged, and so are its five conditions, its planned numbers
and its verdict.** This is asked afterwards, of a challenger that has passed, before
its chances may go on the site. It can stop a promotion. It cannot change a verdict,
rescue a challenger that failed one, or approve anything: only the owner does that.

## Why

The verdict asks whether the challenger is better than production. The site prints
the number as "the chance this team wins". A model can beat production and still say
75% when it means 70%. Condition 3 is the only one that looks, one band of chances
at a time with a wide allowance, and a fault spread over every band slips through.

## The requirement

On the verdict's own games, at the chance written down before each game, both:

| | Asks | Must be within |
| --- | --- | --- |
| **Strength** | Do results follow the chances as strongly as they were said? Too sure one way, too shy the other | 1.96 standard errors |
| **Home edge** | Did home teams win as often as said? | 2.58 standard errors |

`promotion.py` is the arithmetic, and a test holds these two numbers to it.

- **Same games, once.** The first planned number of games, as the verdict read them.
  It is read once, when the verdict is on file, and written to `promotion.jsonl`.
- **Nothing is shown before that.** The page says "not asked yet" and gives no figure.
- **If the games behind the verdict changed before this was read,** it is held until
  the owner has looked. If they change afterwards, that is said and the answer stays.
- **The primary challenger only**, as in the protocol.

## If it is not met

The challenger is not promoted on this record. Measuring how far off it was on these
games, correcting by that much and promoting the result would be grading it on its own
answers. A corrected model is a new version with a new name, and starts from no games.

## What it does, by sport

How often each kind of challenger gets past condition 3 alone, and then past this too.
Each sport is measured on its own past chances from the same recipe (4,000 simulated
samples of the planned size; `python3 -m experiment.research.promotion_power`):

| The challenger's chances are | NFL, 1,070 | NBA, 1,535 | College, 1,090 |
| --- | --- | --- | --- |
| right | 97% → 93% | 96% → 91% | 96% → 92% |
| a tenth too sure (70% said as 72%) | 90% → 76% | 88% → 68% | 85% → 66% |
| a quarter too sure (70% said as 74%) | 62% → 23% | 43% → 9% | 36% → 8% |
| half too sure (70% said as 78%) | 8% → 0% | 0% → 0% | 0% → 0% |
| a fifth too shy (70% said as 66%) | 80% → 40% | 66% → 19% | 67% → 17% |
| noisy | 25% → 2% | 17% → 1% | 57% → 19% |
| 6 points too kind to home teams | 74% → 9% | 71% → 2% | 84% → 12% |
| 2 points too kind to home teams | 95% → 77% | 94% → 68% | 95% → 78% |
| as they have really been, with the results that happened | 90% → 77% | 96% → 89% | 89% → 81% |

**The cost.** An honest challenger is stopped by luck about one time in twenty more than
before. A passing verdict is hard to come by, so that is a real price, and it is the
reason the lines are not tighter.

**The limit.** The planned samples were sized for the verdict and not for this. They
cannot show that a model is right to within a tenth, and in the NFL a model a quarter
too sure still gets through one time in four. Meeting the requirement means "not found
to be wrong", and that is how a proposal must put it.

**The last row is a warning.** The NFL ensemble's past chances gave home teams 55.8% and
they won 53.8% (2,340 games, 2.0 standard errors). If that goes on, it is the likeliest
way for the NFL challenger to be stopped here, and rightly.

An earlier version of these figures gave all three sports the NFL model's chances.
College and NBA chances are spread wider, so there a fault shows in fewer games than
that version said.

## Considered and not used

- **Favorites' wins against what was said, and the slope of results on chances**, both
  at 1.96. That was the first proposal. It catches what `strength` catches (within a point
  on every fault above but noise) and stops one or two more honest challengers in
  a hundred, because it takes two chances to be unlucky at one question.
- **Proving the chances right to within a set margin.** It puts the burden on the
  challenger, where it belongs, but with these samples an honest NFL model would fail
  it more often than it passed.
- **Comparing with the market's chances.** Faster, and wrong here: the models are meant
  to be price-blind, and "agrees with the market" is not what is being claimed.

## Changing this

Any change to a line or a question is a new plan with a new date, written here above the
old one, and only for a sport in which no verdict has been read. `promotion.jsonl` keeps
the plan's date and lines on every row.

## Not yet switched on

The scheduled forward test runs a pinned commit that does not contain this. The first
verdict is more than a year away, so nothing is waiting on it. To switch it on, the pin
in `forward-test.yml` moves to a commit that has it, and the weekly step gains
`python3 -m experiment.promotion --out ../data/live --record` after the report. Both are
the owner's to approve.
