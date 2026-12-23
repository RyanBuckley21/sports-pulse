// What kind of number is it? The words of evidence.py, which holds the reasons;
// tools/verify/test_evidence.py compares the two. Every result a tab prints sits in an
// element with data-evidence, under the label tag() draws. A kind nobody named is
// drawn as Hypothetical: a figure must never look better than it is.
(function () {
  "use strict";
  var SP = window.SP = window.SP || {};
  var KINDS = {
    verified: ["Verified", "a bet Picks recommended, at a price two other sources backed within 15 minutes and still good when the page went up. The only results that are bets."],
    hypothetical: ["Hypothetical", "what one unit on each would have returned at a price nobody confirmed could be had. Nobody was told to make these bets."],
    forecast: ["Forecast accuracy", "how often a forecast was right. Being right is not making money: short prices are right often and pay little."],
    market: ["Against the market", "how often picks won beside what their prices needed. A pick has to win more often than its price needs before it is worth anything."],
    estimate: ["Estimate", "what a price is worth if the chance beside it is right. It is worked out before the game and is not a result."]
  };
  function known(kind) { return Object.prototype.hasOwnProperty.call(KINDS, kind) ? kind : "hypothetical"; }
  SP.evidence = {
    KINDS: KINDS,
    known: known,
    tag: function (kind) { return '<span class="ev" data-kind="' + known(kind) + '">' + KINDS[known(kind)][0] + "</span>"; }
  };
})();
