# How a change earns its way in

`learning_report.py` writes a weekly report and a fuller monthly one. They say
what worked, what did not, and which ideas are worth testing. **They change
nothing.** No file in the pipeline reads this folder, and
`test_learning_report` keeps it that way.

`register.json` holds every idea and every change in use. Each idea has one state:

| State | Means |
| --- | --- |
| Insufficient evidence | Under 100 picks or 20 days. Not judged |
| Continue monitoring | Enough picks, and no effect larger than luck explains |
| Worth testing | Clears a bar raised for the number of groups looked at, and points the same way in both halves of its history |
| Forward test in progress | Frozen and written down before the games, in `experiment/` |
| Validated improvement | A finished forward test met the conditions fixed before it began |
| Rejected hypothesis | Tested and failed. Kept, so nobody tries it again by accident |
| Recommended for production | Validated, and waiting for the owner |

## The steps

1. **Name the problem**, with how often it happens and what it costs.
2. **Check there is enough to judge.** One loss, one bad week or one odd game is never enough.
3. **Say why the fix should work** before looking at whether it does.
4. **Compare it with what runs now**, on the same games at the same prices.
5. **Count the alternatives tried.** The report raises its bar for this. A person has to as well.
6. **Freeze it and test it on games not yet played**, as its own version. Never edit a running test.
7. **Judge it on accuracy, calibration, return, closing-line movement, how many games it covers and how far it swings.**
8. **Ask the owner.** Betting rules, price limits, eligibility and model design change only with approval.
9. **Ship it dated and reversible**: a new `RULE` in `prediction_cards.py` or a dated entry under `changes`, with how to undo it. The report then compares before and after.

The weekly refit of the NFL win model is already approved and is not a change of
this kind: it refuses a worse fit, and every record carries the date of the fit
that made it.
