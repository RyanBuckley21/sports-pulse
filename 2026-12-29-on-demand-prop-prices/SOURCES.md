# Sources

Read December 29, 2026. Pages are not republished.

## The Odds API, documentation site only (read directly)

SHA-256 of each page as downloaded:

| Page | SHA-256 |
| --- | --- |
| [liveapi/guides/v4/](https://the-odds-api.com/liveapi/guides/v4/) | `eecf75086fbe42738cea143b2c1287d7d9b624009809c23b86e3edafdeb4a019` |
| [api-reference/v4/schema.yml](https://the-odds-api.com/api-reference/v4/schema.yml) | `1c95986fb6f12f54faec5e8ffe5b06d4befb4a88a00f10d30e90494cef300d21` |
| [sports-odds-data/betting-markets.html](https://the-odds-api.com/sports-odds-data/betting-markets.html) | `d2a5489008fbe429a3015d119f33b6975303779a0bb83fff3c43b0729569f419` |
| [sports-odds-data/bookmaker-apis.html](https://the-odds-api.com/sports-odds-data/bookmaker-apis.html) | `c0733b6f8908b900799dcdffa3f6f63d100519122a2d6ca3010ee11836b7d7e4` |
| [sports-odds-data/update-intervals.html](https://the-odds-api.com/sports-odds-data/update-intervals.html) | `82f91f2c25c3af5b7d36522a5955bc38c617a1f96483c1e2d4ad7c177b9371a1` |
| [sports/nba-odds.html](https://the-odds-api.com/sports/nba-odds.html) | `b129524670787c193415db1e104505361f4614ce20182c70c87a7664ebcf9df1` |
| [releases/deep-links.html](https://the-odds-api.com/releases/deep-links.html) | `4335f929b8e17a56a7234869a2627c8ebe2b85f95ec0a9b38506f235960d37eb` |
| [manage/cors.html](https://the-odds-api.com/manage/cors.html) | `faf6efd465b2e4b5569d11189c34c5fa62be75c3cc3c8f808919c8ad21c6ea4a` |
| [manage/faqs.html](https://the-odds-api.com/manage/faqs.html) | `9b46ceb9ba383a91c7255c2fe0af9f4dbce25dcae4f500923de597d258839527` |
| [manage/troubleshoot-unexpected-usage.html](https://the-odds-api.com/manage/troubleshoot-unexpected-usage.html) | `fad5dbb02ac309de14d177ea7e8bfecd1d940047e523a5bff8dc4833ec8cc1a5` |
| [guide/rate-limit.html](https://the-odds-api.com/guide/rate-limit.html) | `cc8fa0a411bee41dd1e96c408fe6b92141e2f8dbdfda589b699a76395ca12619` |
| [terms-and-conditions.html](https://the-odds-api.com/terms-and-conditions.html) | `887c153e755b78f540cd76cf097e03fd138c76efd14c67e7ce220a842a0bbde5` |
| [home page, plans](https://the-odds-api.com/) | `794b5b4bf991f2bbf770f27e4c99eb2bd0e6b27904244a2552d37c39474b7abc` |

## SportsGameOdds

- [Pricing](https://sportsgameodds.com/pricing): read directly in a browser. Plans, allowance, refresh, books, leagues, features, one object a game, what happens at the limit.
- **Through search results only, not opened:** [setup](https://sportsgameodds.com/docs/basics/setup), [FAQ](https://sportsgameodds.com/docs/faq), [terms](https://sportsgameodds.com/terms), [best practices](https://sportsgameodds.com/docs/info/best-practices), [alternate lines setting](https://sportsgameodds.com/docs/info/v1-to-v2).
- On the card: the setup guide says one may be required at checkout. The search results showed other pages of the site saying both "no credit card required" and "card required, never charged".

## Safari storage

- [WebKit bug 237350](https://bugs.webkit.org/show_bug.cgi?id=237350), through search results. The newest statement seen is from 2022.

## This repository, at main b2dc9da

- Credits: `config.yaml` (`line_shop`), `line_shop.py` (`capture`, `Purse`, `cost_of_failure`), `price_checks.py` (`budget`), `docs/price-availability.md`, `CLAUDE.md` rule 14.
- Studies: `learning/price_checks.json`, `.github/workflows/forward-test.yml` header, `docs/nba-movement-plan.md`. Plans and rules only.
- Pages: `web/insights/player-logs.js`, `web/index.html`, `tools/verify/test_price_checks.py`.
- About 220 NBA games a month: `data/nba_player_logs.json` holds 215 for November 2026.
- ESPN: earlier reports in this branch. Nothing was requested from it.

## Arithmetic

    spare = 500 - 150 - 3 x days                  31: 257   30: 260   28: 266
    study on = spare - 2 x 3 x min(days, 30)      31: 77    30: 80    28: 98
    March, NBA only = 500 - 150 - 31 = 319
    floor on January 10 = 150 + 3 x 22 = 216
    loads = floor(257 / cost)                     1: 257  2: 128  4: 64  8: 32  12: 21
    every game = 220 x 8 = 1,760
    SportsGameOdds = 2,500 / 220 = 11.4 loads a game
