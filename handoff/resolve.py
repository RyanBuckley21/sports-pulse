"""How each conflict of the combination is settled (handoff/combine.sh). BOTH SIDES ARE
KEPT: the evidence labels and the later price data on both ways a page is built, the
betting record and the price controls on Picks. A conflict in any other file stops here,
because nobody has looked at it."""
import re
import sys


def both(a, b):
    return a.rstrip("\n") + "\n\n" + b


def labelled(a, b):
    """Theirs, with the evidence labels of price-transparency put round the cards."""
    out, n = re.subn(r"= prediction_cards\.build\((.*)\)\n", r"= evidence.attach(prediction_cards.build(\1))\n", b, count=1)
    if n != 1 or "evidence.attach(" not in a:
        sys.exit("the page's build has changed: settle this one by hand")
    return out


HOW = {
    ("price-transparency", "CLAUDE.md"): both,
    ("price-checks", "tools/verify/README.md"): both,
    ("price-checks", "README.md"): lambda a, b: "".join(l + "\n" for l in a.splitlines() if l.startswith("evidence.py")) + b,
    ("price-checks", "generate_insights.py"): labelled,
    ("price-checks", "line_shop.py"): labelled,
    ("price-checks", "web/insights/picks.js"): lambda a, b: a + "  }\n\n" + b,
}
branch, paths = sys.argv[1], sys.argv[2:]
for path in paths:
    if (branch, path) not in HOW:
        sys.exit("a new conflict, {} in {}: settle it by hand".format(branch, path))
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    text, n = re.subn(r"<<<<<<< [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n", lambda m: HOW[branch, path](m[1], m[2]), text, flags=re.S)
    if n != 1:
        sys.exit("{} conflicts in {}, where one was expected: settle them by hand".format(n, path))
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("  settled", path)
