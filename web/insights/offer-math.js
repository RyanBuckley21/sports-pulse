// The offer calculator's arithmetic (2026-12-24): one DraftKings profit boost, in
// dollars, with its own stake limit and caps. No DOM and no storage here, so
// tools/verify/run.js calls these functions directly.
//
// WHY NOT bets.js's `suggest`. That one ranks tickets per $1 and knows no stake and no
// cap, and it is pinned to parlay_boost.suggest and to the reference tickets logged
// every morning (boost_log.py), so it must not move. A cap changes which ticket is
// best: at $25 and 50% on the Dec 23 board three legs were worth $6.31 and two $5.92,
// and with the boost's extra capped at $25 three were worth $2.18 and two still $5.92.
// With no cap the two searches name the same ticket, and run.js holds them to that.
//
// NOTHING HERE RECOMMENDS. It returns numbers and one of five descriptions
// (READINGS). BET, NO BET and UNAVAILABLE belong to the Picks tab.
(function () {
  "use strict";
  var SP = (window.SP = window.SP || {});
  function rules() { return SP.bets.rules; }      // num, toDecimal, the +100 leg limit: Bets' own
  var EPS = 1e-9;

  // "$25", "25.50", "1,000". Null for anything else, and the form says so: a cap
  // that was typed and quietly dropped would be a wrong answer.
  function money(s) {
    var t = String(s == null ? "" : s).replace(/[$,\s]/g, "");
    return /^\d+(\.\d{1,2})?$/.test(t) || /^\.\d{1,2}$/.test(t) ? parseFloat(t) : null;
  }
  // American odds: +100 or longer, -100 or shorter. "-50" is a slip of the thumb.
  function odds(s) {
    var n = rules().num(s);
    return n == null || Math.abs(n) < 100 || Math.abs(n) > 100000 || /%/.test(String(s)) ? null : n;
  }

  // THE TERMS AS TYPED, READ. A blank field is not part of the offer. A field that is
  // not blank and cannot be read is an error, never ignored.
  function terms(raw) {
    var errors = [], out = { errors: errors, sports: (raw.sports || []).slice(), day: raw.day || null };
    function take(key, label, read, must) {
      var typed = String(raw[key] == null ? "" : raw[key]).trim();
      if (!typed) { if (must) errors.push(label + " is missing"); return null; }
      var v = read(typed);
      if (v == null || isNaN(v)) { errors.push(label + " could not be read"); return null; }
      return v;
    }
    function above(read) { return function (s) { var v = read(s); return v > 0 ? v : null; }; }
    function legs(s) { return /^\d{1,2}$/.test(s) && +s >= 1 ? +s : null; }
    var pct = take("boost", "Boost", above(rules().num), true);
    out.boost = pct == null ? null : pct / 100;
    out.stake = take("stake", "Your stake", above(money), true);
    out.min = take("min", "Fewest legs", legs) || 1;
    out.max = take("max", "Most legs", legs);
    out.floor = take("floor", "Shortest leg", odds);
    out.total = take("total", "Lowest total odds", odds);
    out.maxStake = take("maxStake", "Most you can stake", above(money));
    out.maxExtra = take("maxExtra", "Most the boost can add", above(money));
    out.maxWin = take("maxWin", "Most you can win in all", above(money));
    out.expires = take("expires", "Expires", function (s) { return new Date(s).getTime(); });
    if (out.max != null && out.max < out.min) errors.push("Most legs is fewer than fewest legs");
    return out;
  }

  // TWO OPPOSING PRICES GIVE A CHANCE, one alone gives none: nothing says how much of it
  // is the book's margin. The pair is refused when it cannot be one game's: under 100%
  // together (usually a wrong sign) or over 120%.
  function fair(own, other) {
    var a = rules().toDecimal(own), b = rules().toDecimal(other);
    if (!a || !b) return null;
    var sum = 1 / a + 1 / b;
    return sum < 1 - EPS || sum > 1.2 ? null : (1 / a) / sum;
  }

  // WHAT IT PAYS. Three limits, and they are three different things:
  //   maxStake  the most that can be staked with the offer
  //   maxExtra  the most the boost can add to the ticket's own profit
  //   maxWin    the most the whole ticket can win: own profit and boost, stake not
  //             counted. Read literally, so one below the ticket's own profit makes
  //             the offer cost money (`extra` is negative)
  // `slip` is what the bet slip shows: its odds before the boost, its payout with the
  // stake in it, and the stake. A payout from the slip beats anything worked out here.
  function price(dec, t, slip) {
    slip = slip || {};
    var wanted = slip.stake != null ? slip.stake : t.stake;
    var stake = t.maxStake != null ? Math.min(wanted, t.maxStake) : wanted;
    if (!(stake > 0) || !(dec > 1)) return null;    // a $0 stake divided by itself printed NaN (2026-12-24)
    var c = capped(stake * (dec - 1), t);
    var out = { dec: dec, stake: stake, wanted: wanted, base: c.base, full: c.full, limit: c.limit, extra: c.extra, worked: stake + c.base + c.extra };
    if (slip.payout != null) {
      var s = share(stake, dec, slip.payout, t);
      out.base = s.own; out.extra = s.extra; out.clash = s.clash; out.short = s.short; out.fromSlip = true;
    }
    out.profit = out.base + out.extra;
    out.payout = stake + out.profit;
    out.boosted = 1 + out.profit / stake;
    out.need = stake / out.payout;                 // the win rate it breaks even at
    return out;
  }

  // What the boost adds to a win of `base`, after both limits on winnings.
  function capped(base, t) {
    var full = base * t.boost, extra = full, limit = null;
    if (t.maxExtra != null && extra > t.maxExtra + EPS) { extra = t.maxExtra; limit = "extra"; }
    if (t.maxWin != null && base + extra > t.maxWin + EPS) { extra = t.maxWin - base; limit = "win"; }
    return { base: base, full: full, extra: extra, limit: limit };
  }

  // WHAT ROUNDING CAN DO, AND NOTHING ELSE (2026-12-24, the owner's reviewer). The allowance
  // was 3% or 50 cents, whichever was more: $80 passed for $78.08 and turned -$0.21 into
  // +$0.41, $3.60 passed for $3.12 on a $1 stake without a word, and +193.42 passed for the
  // +200 an offer asked for. DraftKings prints odds as whole numbers and money in cents.
  // Which way it rounds is not published anywhere found, so none is assumed: to the nearest,
  // down or up, a printed number is LESS THAN ONE away from the exact one. So:
  //   the total odds  less than a point from what the legs make (+193.42 is +193 or +194)
  //   the payout      what the terms pay at a point either side of the total shown, the
  //                   boosted odds taken on to the next whole number, and a cent. For $25 at
  //                   +193 that is up to $78.50 with 10% on top, and with 50% held to $5 too
  // `line` is American odds as one straight line, points from even money: +101 is 1, -101 is -1.
  var HALF_CENT = 0.005 + EPS, HAIR = 1e-6;
  function line(dec) { return dec >= 2 ? 100 * dec - 200 : 100 - 100 / (dec - 1); }
  function unline(n) { return n >= 0 ? 2 + n / 100 : 1 + 100 / (100 - n); }
  function apart(legs, dec) {
    return legs.length > 0 && Math.abs(line(dec) - line(legs.reduce(function (d, l) { return d * l.dec; }, 1))) > 1 - HAIR;
  }
  // The most (by 1) or least (by -1) the ticket can print, with the boost or without it.
  function reach(stake, dec, t, by, boosted) {
    var c = capped(stake * (unline(line(dec) + by) - 1), t), n = line(1 + (c.base + (boosted ? c.extra : Math.min(0, c.extra))) / stake);
    return stake * unline(by > 0 ? Math.ceil(n - HAIR) : Math.floor(n + HAIR)) + by * (0.01 - HAIR);
  }

  // A PAYOUT OFF A SLIP, SHARED BETWEEN THE TICKET AND THE BOOST, and whether the offer as
  // typed can have paid it. The one place a payout is divided: the page, the journal and
  // the question it asks before saving all read this. `clash` says why it cannot have:
  //   stake   more was staked than the offer takes, to half a cent
  //   win     it wins more than the limit on winnings. Exact too: a limit in the small print
  //           is not rounded away
  //   extra   over what rounding can do, and the boost would have added more than its limit
  //   payout  over what rounding can do
  //   under   less than the ticket pays with no boost at all, and no limit typed explains it
  // Between the ticket alone and the worked-out figure nothing is refused: a limit nobody
  // typed does that, and the smaller figure is the one used. `short` is when it is more than
  // rounding, and is always said. The boost is never given over its limit: cents over that
  // come from the odds' own rounding, and are the ticket's.
  function share(stake, dec, payout, t) {
    var c = capped(stake * (dec - 1), t), extra = payout - stake - c.base, most = t.maxExtra == null ? Infinity : t.maxExtra;
    var why = t.maxStake != null && stake > t.maxStake + HALF_CENT ? "stake" : t.maxWin != null && payout - stake > t.maxWin + HALF_CENT ? "win"
      : payout > reach(stake, dec, t, 1, true) ? (extra > most ? "extra" : "payout") : payout < reach(stake, dec, t, -1, false) ? "under" : null;
    var held = why ? extra : Math.min(most, Math.max(Math.min(0, c.extra), extra));
    return { extra: held, own: payout - stake - held, worked: stake + c.base + c.extra, clash: why, short: !why && payout < reach(stake, dec, t, -1, true) };
  }

  // A SLIP'S OWN FIGURES HAVE TO BELONG TOGETHER before anything is worked out from them
  // (2026-12-24, the owner's reviewer). The total and payout of a three-leg ticket left on a
  // two-leg one were worth $27.54 where the ticket was worth $5.97, and could be saved as
  // a bet. "odds" is a total these legs do not make; the rest are `share`'s.
  function clash(legs, paid, told, t) {
    if (told.dec != null && apart(legs, told.dec)) return "odds";
    return told.payout == null ? null : share(paid.stake, paid.dec, told.payout, t).clash;
  }

  // WINNINGS IN CENTS, SPLIT ONCE. The ticket's own part is rounded and the boost's is the
  // rest, so the two always add up to the total printed beside them. Rounded apart,
  // $140.45 read as $93.64 and $46.82.
  // A BET THE OFFER AS TYPED DOES NOT EXPLAIN IS NOT SPLIT: the money is real and whose it is
  // cannot be said. Not only a payout it cannot have paid. A receipt at +200 on an offer that
  // needs +300 credited the boost $25 (2026-12-24, the owner's reviewer). "terms" is that, for
  // the total and for whatever legs are known.
  function cents(x) { return Math.round(100 * x) / 100; }
  function split(stake, dec, payout, t, legs) {
    var s = share(stake, dec, payout, t), profit = cents(payout - stake), own = cents(s.own), promo = cents(profit - own);
    var known = (legs || []).map(function (l) { return Object.assign({ dec: rules().toDecimal(l.american) }, l); });
    var why = s.clash || (apart(known, dec) ? "odds" : misfit(known, dec, t).length ? "terms" : null);
    if (why) return { profit: profit, own: null, promo: null, clash: why };
    if (t.maxExtra != null && promo > t.maxExtra) { promo = cents(t.maxExtra); own = cents(profit - promo); }     // nor by a rounded cent
    return { profit: profit, own: own, promo: promo, clash: null };
  }

  function product(chances, off) {
    return chances.reduce(function (p, c) { return p * Math.max(0, c - (off || 0)); }, 1);
  }

  // WORTH MORE THAN ITS STAKE, never the same (2026-12-24, the owner's reviewer). A verified
  // answer said to skip a slip under +284, which returns -0.12%: the break-even price had been
  // rounded to the nearest whole number. An exact break-even is a skip too, so p = 0.5 needs
  // +101. HAIRLINE is so that a chance multiplied out to 0.30000000000000004 is still 0.3.
  //   beats       is this payout worth more than this stake at chance p
  //   leastBack   the smallest payout in cents that is. What the slip says he gets back is
  //               exact, so this one decides
  //   leastOdds   the shortest whole-number price that is, for a reader going by the odds. The
  //               two are not each other: $65.36 on $17 beats 0.260102766 and is +284.47,
  //               which no whole number says
  var HAIRLINE = 1 + 1e-9;
  function beats(p, payout, stake) { return p * payout / stake > HAIRLINE; }
  function leastBack(p, stake) { return (Math.floor(100 * stake / p * HAIRLINE) + 1) / 100; }
  function leastOdds(p) { return rules().toAmerican(unline(Math.floor(line(HAIRLINE / p)) + 1)); }

  // WHAT IT IS WORTH, if the legs' chances are right and the games are independent.
  //   ev = under + added   the ticket's own value (the vig, so usually below zero)
  //                        and what the boost adds to it
  //   evOff                the same after `allowance` comes off every leg. A test of
  //                        how much the answer leans on the chances: not an interval
  //   room                 how many points too high every leg could be before it is
  //                        worth nothing
  function worth(paid, chances, allowance) {
    if (!chances.length || chances.some(function (c) { return typeof c !== "number"; })) return null;
    function ev(off) { return product(chances, off) * paid.payout - paid.stake; }
    var p = product(chances), out = { p: p, lose: 1 - p, ev: ev(0), per: ev(0) / paid.stake };
    out.under = p * (paid.stake + paid.base) - paid.stake;
    out.added = p * paid.extra;
    out.allowance = allowance;
    out.pOff = product(chances, allowance);
    out.evOff = ev(allowance);
    out.room = null;
    if (out.ev > 0) {
      var lo = 0, hi = Math.min.apply(null, chances);
      for (var i = 0; i < 50; i++) { var mid = (lo + hi) / 2; if (ev(mid) > 0) lo = mid; else hi = mid; }
      out.room = lo;
    }
    out.reading = out.ev <= 0 ? "negative" : out.evOff <= 0 ? "fragile" : "positive";
    return out;
  }
  // Descriptions, not advice (owner, 2026-12-23: a DraftKings-only estimate is not
  // enough to call an offer worth using).
  var READINGS = {
    positive: "Positive estimated value",
    fragile: "Positive, but gone with the allowance",
    negative: "Negative estimated value",
    unfit: "Does not fit the offer",
    none: "Not enough information"
  };

  // WHY A TICKET DOES NOT FIT THE OFFER, in words. Empty when it does. With no legs known
  // only the total can be judged. The lowest total is met by the total DraftKings shows, so
  // one worked out here within a point below it is not enough, and says what would be.
  //
  // THE DAY IS A TERM LIKE THE REST (2026-12-24, the owner's reviewer). It was kept only by
  // not listing other days' games, so a ticket made by hand got round it: a boost for
  // December 24's games went on two Christmas games, was worth +$1.56 there, passed the slip
  // and was credited in the journal. Asked here, everything that asks whether a ticket fits
  // has it: the ticket, the slip, the question before a receipt is saved, and who gets the
  // winnings. `t.day` is null for an offer good on any day. A leg with no start time cannot
  // be shown to be on the day, so it is not taken to be.
  function eastern(iso) { var at = Date.parse(iso || ""); return isNaN(at) ? null : new Date(at).toLocaleDateString("en-CA", { timeZone: "America/New_York" }); }
  function date(d) { return new Date(d + "T12:00:00Z").toLocaleDateString("en-US", { timeZone: "UTC", weekday: "short", month: "short", day: "numeric" }); }
  function listed(names) { return names.length < 2 ? names.join("") : names.slice(0, -1).join(", ") + " and " + names[names.length - 1]; }
  function misfit(legs, dec, t) {
    var out = [], floor = t.floor == null ? null : rules().toDecimal(t.floor), total = t.total == null ? null : rules().toDecimal(t.total), games = {};
    if (legs.length && legs.length < t.min) out.push("needs " + t.min + " or more legs");
    if (t.max != null && legs.length > t.max) out.push("takes at most " + t.max + (t.max === 1 ? " leg" : " legs"));
    var off = t.day == null ? [] : legs.filter(function (l) { return eastern(l.start) !== t.day; }).map(function (l) { return l.name || l.side; });
    if (off.length) out.push(listed(off) + (off.length === 1 ? " is" : " are") + " not on " + date(t.day) + ", the only day it is for");
    legs.forEach(function (l) {
      if (floor != null && l.dec < floor - EPS) out.push((l.name || l.side) + " is shorter than " + rules().signed(t.floor));
      if (t.sports.length && t.sports.indexOf(l.sport) < 0) out.push((l.name || l.side) + " is not in a sport it covers");
      if (games[l.game]) out.push("two sides of one game");
      games[l.game] = true;
    });
    if (total != null && dec < total - EPS) out.push("pays under " + rules().signed(t.total) + " before the boost" + (line(total) - line(dec) < 1 - HAIR ? ", by less than a point: type the total DraftKings shows" : ""));
    return out;
  }

  // THE BEST TICKET IN DOLLARS OF THOSE TRIED, at the stake that can be used, after every
  // cap, and the best one with fewer legs. `legs` are {game, side, dec, p}. Legs stop at
  // +100, as on Bets. Three sizes from the fewest allowed, as there, and more only while
  // nothing reaches the lowest total odds.
  //
  // SO IT IS NOT THE BEST THERE IS (the owner's reviewer, 2026-12-24): $25 at 100% on up to
  // four legs names three worth $15.17, and four worth $15.30 were never tried. `tried` is
  // the sizes that were and `more` whether the offer allows others, and the page says both.
  var EXTRA_SIZES = 2;
  function search(legs, t) {
    var r = rules(), floor = t.floor == null ? null : r.toDecimal(t.floor), total = t.total == null ? null : r.toDecimal(t.total);
    var pool = legs.filter(function (l) {
      return typeof l.p === "number" && l.dec <= r.LEG_MAX_DEC + EPS && (floor == null || l.dec >= floor - EPS);
    }).sort(function (a, b) { return b.dec - a.dec || (a.key < b.key ? -1 : 1); });
    var out = { eligible: pool.length, qualifying: 0, skipped: [], best: null, simpler: null, tried: [], more: false }, bySize = {}, games = {}, chosen = [];
    function walk(size, start, left, dec, p) {
      if (!left) {
        if (total != null && dec < total - EPS) return;
        out.qualifying++;
        var ev = p * price(dec, t).payout, top = bySize[size];       // the stake is the same for all
        if (!top || ev > top.ev + EPS || (Math.abs(ev - top.ev) <= EPS && p > top.p + EPS)) bySize[size] = { ev: ev, p: p, dec: dec, legs: chosen.slice() };
        return;
      }
      for (var i = start; i <= pool.length - left; i++) {
        if (games[pool[i].game]) continue;                           // never two sides of a game
        games[pool[i].game] = true; chosen.push(pool[i]);
        walk(size, i + 1, left - 1, dec * pool[i].dec, p * pool[i].p);
        chosen.pop(); games[pool[i].game] = false;
      }
    }
    // Twelve legs is where an offer with no most stops, and never short of its fewest: "13 or
    // more" tried no size at all, and the page said no ticket fits (2026-12-30).
    var most = Math.min(pool.length, t.max == null ? Math.max(12, t.min) : t.max);
    for (var n = t.min; n <= most && (n <= t.min + EXTRA_SIZES || !out.qualifying); n++) {
      if (r.combos(pool.length, n) > r.MAX_COMBOS) { out.skipped.push(n); if (n > t.min + EXTRA_SIZES) break; continue; }
      out.tried.push(n);
      walk(n, 0, n, 1, 1);
    }
    var distinct = {}; pool.forEach(function (l) { distinct[l.game] = true; });
    out.more = !!out.tried.length && Object.keys(distinct).length > out.tried[out.tried.length - 1] && (t.max == null || t.max > out.tried[out.tried.length - 1]);
    var sizes = Object.keys(bySize).map(Number);
    sizes.forEach(function (n) { if (!out.best || bySize[n].ev > out.best.ev + EPS) out.best = bySize[n]; });
    sizes.forEach(function (n) {
      if (out.best && n < out.best.legs.length && (!out.simpler || bySize[n].ev > out.simpler.ev + EPS)) out.simpler = bySize[n];
    });
    return out;
  }

  SP.offerMath = { money: money, odds: odds, terms: terms, fair: fair, price: price, share: share, clash: clash, cents: cents, split: split, worth: worth, beats: beats, leastBack: leastBack, leastOdds: leastOdds, misfit: misfit, date: date, listed: listed, search: search, product: product, READINGS: READINGS };
})();
