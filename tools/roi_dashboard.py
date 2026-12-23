"""Generate a standalone HTML review and the same dataset for the Bets tab."""

import json
from pathlib import Path

import line_shop
import roi_lab as lab


def dataset(history, config):
    replay = list(lab.replay(history, config))
    rows = [
        {
            k: r[k]
            for k in (
                "sport",
                "date",
                "matchup",
                "side",
                "score",
                "price",
                "fair",
                "p",
                "reason",
                "selected",
                "won",
                "baseline",
                "n",
                "phase",
                "minimum",
            )
        }
        | {"qb": any(f.endswith("qb_out") for f in r["flags"]), "net": round(lab.net(r), 6)}
        for r in replay
    ]
    archive = Path("docs/replays")

    def read(key):
        return json.loads((archive / (key + "-report.json")).read_text())

    entries = read("entry")
    quotes = line_shop.load()
    paper = lab.forward(history, quotes)
    # Every figure in here is a simulation at prices nobody confirmed
    # could be had: evidence.py. The label is on the data, so the page cannot lose it.
    return dict(
        evidence="hypothetical",
        rows=rows,
        paper=paper,
        reports={
            **{"Forward · " + k.upper(): v for k, v in paper["variants"].items()},
            **({"Boosts · forward": paper["promos"]} if paper["promos"] else {}),
            "CFB · first quote": entries["cfb_first"],
            "CFB · last quote": entries["cfb_last"],
            "NFL · closing line": read("nfl"),
            "NFL · movement": read("movement"),
            "NBA · 15 min": read("nba")["within_cap"],
            "NBA · 60 min": read("nba")["within_cap_60m"],
            "MLB · inactive": entries["mlb"]["priced"],
            "Boosts · per offer": read("boost")["strategies"],
            "Line shopping": line_shop.price_replay(quotes, config),
            "Confirmed pairs": read("paired"),
        },
    )


def build():
    data = dataset(lab.ledger(lab.signal_report.load_ledger()), lab.signal_report.load_config())
    script = Path("web/insights/evidence.js").read_text() + Path("web/insights/roi.js").read_text()
    css = Path("web/insights/roi.css").read_text()
    payload = json.dumps(data, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    out = Path("output")
    out.mkdir(exist_ok=True)
    (out / "roi.json").write_text(payload)
    (out / "sports-pulse.html").write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>Sports Pulse · Model comparison</title><style>body{background:#101419;margin:0 auto;max-width:1040px}"
        + css
        + '</style><main id="lab"></main><script>'
        + script
        + '\nwindow.renderROI(document.querySelector("#lab"),'
        + payload
        + ")</script></html>"
    )


if __name__ == "__main__":
    build()
