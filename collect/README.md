# Collected facts

Timestamped, free, append-only. Nothing on the site or in any model reads these
files yet; they exist because none of it can be rebuilt after the fact.

```bash
python3 -m collect.run --out DIR            # everything, once (about 8 seconds)
python3 -m collect.backfill --out DIR --sport nfl --from 2026-09-01 --to 2026-12-21
python3 -m collect.promos --out DIR --book draftkings --boost 50 --min-legs 3 --min-odds 300
```

## The two rules

1. **A fact is dated by when we saw it** (`seen_at`). The source's own date is
   kept as `source_time` and never used for ordering.
2. **No report is not a clean bill.** Files hold changes only, so
   `runs.jsonl` records whether each source answered. `store.known_at` returns
   `None` (unknown) when a source has been silent, and `{}` only when it
   answered and listed nobody. Where the host says how old its file is, the run
   row keeps that as `source_updated`.

Rows: `new`, `changed`, or `cleared` (no longer listed). Nothing is edited.

## What is collected

| File | Source | What it says | How far to trust it |
| --- | --- | --- | --- |
| `injuries.jsonl` | ESPN injuries, NBA and NFL | Out, Day-To-Day, Doubtful, Questionable, IR, with injury and expected return | Written by ESPN's desk, not the league. For the NBA it knows only Out and Day-To-Day; the league's report also says Probable, Questionable and Doubtful. |
| `rotations.jsonl` | ESPN NBA depth charts | Order at each position, 30 clubs | An editor's opinion. Lists injured players. Expected minutes are not published free anywhere we can reach. |
| `nfl_starters.jsonl` | nflverse schedule, ESPN depth charts | Who each expects to start at quarterback | Neither is an announcement. How often each is right is unmeasured, which is why they are logged. |
| `nfl_designations.jsonl` | nflverse, from the league | The official report: status, injury, practice | Official. Statuses appear two days before a game. |
| `nfl_reserve.jsonl` | nflverse weekly rosters | Injured reserve, PUP, suspended | Official, by week. |
| `nfl_statistics.jsonl` | nflverse player and team statistics | For each finished game, whether its player file is complete, partial or missing | Complete means the players' attempts add up to the club's. Logged because a missing file once made the site name a quarterback who had not played. |
| `nfl_inactives.jsonl` | ESPN game rosters | Game-day inactives | Held all 74 league-listed inactives in 12 club-games on 2026-12-20, plus 41 practice-squad and reserve names. Only useful if a run lands in the last 90 minutes before kickoff. |
| `odds.jsonl` | ESPN scoreboard | DraftKings moneylines for NFL and college, pregame | One book. NBA is already captured hourly in `data/nba_prices.jsonl`. |
| `closing.jsonl` | ESPN core odds | Opening and closing moneylines of finished games | Kept by ESPN after the scoreboard drops them. `basis` says "close" or "last quoted" (older college rows). |
| `promos.jsonl` | The owner | Real promotional terms | A term not given is stored as unknown, never as "no limit". |

## What has no reliable source

- **College injuries.** ESPN's college feed held three rows on 2026-12-22, dated
  2020 to 2022. Conferences that publish availability reports do so on their own
  pages, in their own formats.
- **Bowl opt-outs.** No structured free source found. Not collected, and nothing
  downstream may read that silence as "everyone is playing".
- **The NBA's own injury report** (official.nba.com, ak-static.cms.nba.com) is
  blocked from the build sandbox. It is a PDF, updated through the day, and it
  is the better source.

## Cost and size

No key and no paid credit: ESPN and nflverse only. No Odds API or CFBD call. A
first run writes about 360 KB; later runs write only changes. About 90 requests
a run, 30 of them NBA depth charts.

`promos.jsonl` would show the owner's own offers to anyone who can read this
public repository. Keep it out of any pushed branch unless that is wanted.
