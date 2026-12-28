"""The reviewer's 14 scenarios on the two committed fixtures (prices only, no result is read).
The reviewer's list of 14 was not given, so this counts the same thing over a stated grid and shows every line."""
import json, os
import core
from core import Board, dec, novig

V = os.path.join(core.REPO, "tools", "verify")


def dec23():
    d = json.load(open(os.path.join(V, "offer_fixture.json")))
    by = {}
    for l in d["legs"]:
        by.setdefault((l["sport"], l["id"]), {})[l["at_home"]] = l
    out = []
    for (s, i), t in by.items():
        h, a = t[True], t[False]
        if not (h.get("shop") and a.get("shop")):
            continue
        out.append(dict(sport=s, id=i, day=core.when(h["start_utc"]).astimezone(core.dt.timezone(core.dt.timedelta(hours=-5))).date().isoformat(),
                        d=(dec(h["american"]), dec(a["american"])), american=(h["american"], a["american"]),
                        DK=novig(h["american"], a["american"]), PIN=h["shop"]["fair"]))
    return out


def dec24():
    return [g for g in map(core.game, json.load(open(os.path.join(V, "christmas_eve_fixture.json")))["snapshots"]) if g]


def main():
    boards = {"Dec 23": [g for g in dec23() if g["day"] == "2026-12-23"], "Dec 23, all": dec23(),
              "Dec 24, all": dec24(), "Dec 24": [g for g in dec24() if g["day"] == "2026-12-24"],
              "Dec 25 (on Dec 24)": [g for g in dec24() if g["day"] == "2026-12-25"]}
    capped = [dict(o, id=o["id"] + ", adds at most $25 on $25", cap=1.0) for o in core.REFERENCE]
    for title, offers in (("reference offers", core.REFERENCE), ("reference offers and the same with a $25 limit", core.REFERENCE + capped)):
        print("==", title)
        for name, games in boards.items():
            b, n, ch, pos, orig, gain = Board(games), 0, 0, 0, 0, []
            seen = set()
            for o in offers:
                x, y = b.rank(o, "DK"), b.rank(o, "PIN")
                if not x or not y:
                    continue
                x, y = x[0], y[0]
                n += 1
                off = lambda t, s: b.value(t, s, .02) > 0
                ch += b.names(x) != b.names(y)
                pos += off(x, "DK") != off(y, "PIN")
                orig += off(x, "DK") != off(x, "PIN")
                gain.append(b.value(y, "PIN") - b.value(x, "PIN"))
                seen |= {b.names(x)}
            print("{:<20} games {:>2} offers {:>2} | ticket changed {:>2} | after-allowance sign, new ticket vs old {} | old ticket re-judged by PIN flips {} | distinct DK tickets {} | PIN's own estimate of the gain {}".format(
                name, len(games), n, ch, pos, orig, len(seen), "{:+.1%}".format(sum(gain) / n) if n else "-"))

    print("== the reviewer's 14, as they appear to have been built: each morning's own games, five offers with and without the limit")
    tot = [0] * 6
    for name in ("Dec 23", "Dec 24"):
        b = Board(boards[name])
        for o in core.REFERENCE + capped:
            x, y = b.rank(o, "DK"), b.rank(o, "PIN")
            if x and y:
                x, y = x[0], y[0]
                off = lambda t, s: b.value(t, s, .02) > 0
                a, c = off(x, "DK") != off(y, "PIN"), off(x, "DK") != off(x, "PIN")
                for i, v in enumerate((1, b.names(x) != b.names(y), a, c, a and "cap" in o, c and "cap" in o)):
                    tot[i] += bool(v)
    print("offers {}, ticket changed {}, after-allowance sign changed {}, DK's own ticket changed sign {}; of those sign changes, under the $25 limit {} and {}".format(*tot))


if __name__ == "__main__":
    main()
