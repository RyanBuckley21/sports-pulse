# Private wager journal

Run locally from the project root. The SQLite journal lives in ~/.sports-pulse/wagers.sqlite3. It never goes into the public dashboard. All amounts entered are dollars. The report stores money as integer cents. These commands illustrate the syntax with fictional records. They write to the journal.

```sh
python3 -m tools.wager_log offer promo1 --book DK --pct 25 --cap 10 --min-legs 2 --min-total-american 100
python3 -m tools.wager_log pass promo1 --reason "No qualifying ticket"
python3 -m tools.wager_log accept ticket1 --book DK --stake 5 --odds 110 --leg game1:AAA:110
python3 -m tools.wager_log settle ticket1 --result won --payout 10.50 --close 100:-115 --source "book and timestamp"
python3 -m tools.wager_log report --history
```

For boosts include --offer and --base on acceptance, and enter the actual boosted American odds with --odds. Repeat --leg for each distinct game. Offers can be used or passed once. Review extra terms and expiry manually. Enter gross payouts including returned stake. Optional --close values list chosen and opposing odds in leg order. Closing value for parlays assumes independent games. Void tickets are excluded from stake. Settlements cannot be overwritten. Omit --history for only exposure, offer counts, ROI and closing value. Never commit the database.
