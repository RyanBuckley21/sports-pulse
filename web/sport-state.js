(function () {
  "use strict";

  // The selected league, and the control that changes it.
  //
  // WHY THIS IS ITS OWN FILE. The picker was built inside app.js because Who's
  // Hot was the only section that had boards to switch between. The Players
  // view has the same need -- data.insights.players spans every active sport --
  // and it lives in insights.js, a module that by design never reaches into
  // app.js's internals. Two sections, one choice: leaving the state in either
  // one would make that section a dependency of the other, so it sits here,
  // below both, and neither imports the other.
  //
  // ONE SELECTION, NOT ONE PER SECTION. Switching to Premier League on Who's
  // Hot and finding MLB players on the Players tab would be the same class of
  // confusion this whole change is fixing -- a list that does not agree with
  // the league you picked. Both sections read and write the same value, so
  // whichever control you touch, the other agrees when you get there.
  //
  // IN MEMORY ONLY, deliberately. It matches what the choice already did: a
  // reload has always landed on the first sport in data.json. Persisting it
  // across launches is a separate decision about what "open the app" should
  // mean, not a consequence of sharing it between two views.

  var SP = window.SP || (window.SP = {});

  var selected = null;

  function esc(s) {
    var div = document.createElement("div");
    div.textContent = s == null ? "" : String(s);
    return div.innerHTML;
  }

  // Keep the visible league name short and preserve its full accessible label.
  var MONOGRAMS = {
    // Keys that are not already their own abbreviation. "WORLDCUP" does not
    // fit and "WOR" is not a name anybody uses.
    worldcup: "WC",
  };

  function monogram(key) {
    if (MONOGRAMS[key]) return MONOGRAMS[key];
    var k = String(key || "").toUpperCase();
    return k.length <= 4 ? k : k.slice(0, 3);
  }

  // Keep the league order stable across changes and all four views.
  function render(keys, active, labels) {
    if (!keys || keys.length <= 1) return "";
    return '<div class="sport-picker" role="group" aria-label="League">' +
      keys.map(function (key) {
        var label = esc((labels && labels[key]) || key);
        return '<button type="button" class="sport-opt' + (key === active ? " active" : "") +
          '" data-sport="' + esc(key) + '" aria-pressed="' + (key === active) +
          '" aria-label="' + label + '" title="' + label + '">' + esc(monogram(key)) + '</button>';
      }).join("") + '</div>';
  }

  function activate(btn) {
    var key = btn.getAttribute("data-sport");
    if (key === selected) return false;
    selected = key;
    return true;
  }

  // The leagues a payload carries, and what to call them -- ONE definition,
  // read by every section that renders the picker.
  //
  // data.sports is not the whole list. It holds only leagues that publish
  // LEADERBOARDS, and a league can be fully active without them: cfb ships
  // games and teams and no player boards at all, deliberately (there are no
  // player props to bet). Building the picker from data.sports alone made such
  // a league UNREACHABLE -- its games and teams were in the payload, scoped and
  // ready, with no control anywhere in the app that could select it. So the
  // keys are the union of the leaderboard leagues and the ones the pipeline
  // named in insights.ui.sport_labels (generate_insights emits one entry per
  // active GAME sport, from generate_stats.SPORT_LABELS, so the app never
  // invents a name for a league the pipeline already named).
  //
  // ORDER: leaderboard leagues first, in data.json's own order (config.yaml's
  // active_sports), then the game-only ones. That keeps the default selection
  // -- keys[0], via ensure() -- exactly what it was before this existed.
  //
  // The last fallback covers a payload with NO sports block at all (the
  // committed mock behind the dev views): the rows themselves declare their
  // league, so the picker is derived from those, in first-seen order.
  function options(data) {
    var d = data || {};
    var sports = d.sports || {};
    var ins = d.insights || {};
    var named = (ins.ui && ins.ui.sport_labels) || {};
    var keys = [], labels = {};
    function add(key, label) {
      if (!key) return;
      if (keys.indexOf(key) < 0) keys.push(key);
      if (!labels[key] && label) labels[key] = label;
    }
    Object.keys(sports).forEach(function (k) { add(k, (sports[k] || {}).label); });
    Object.keys(named).forEach(function (k) { add(k, named[k]); });
    // A league whose boards FAILED this build stays reachable (2026-12-04).
    // data.sports drops it, and on a day it has no games it would leave the
    // picker entirely, so the outage would read as the league being switched
    // off. generate_stats.boards_failed_payload names it and its label.
    var failed = d.boards_failed || {};
    Object.keys(failed).forEach(function (k) { add(k, (failed[k] || {}).label); });
    if (!keys.length) {
      [].concat(ins.players || [], ins.games || [], ins.teams || []).forEach(function (r) {
        add(r && r.sport, null);
      });
    }
    keys.forEach(function (k) { if (!labels[k]) labels[k] = k; });
    return { keys: keys, labels: labels };
  }

  // Reuse local artwork from the slate and leaderboards. Clubs without
  // a published logo keep their abbreviation without a broken image request.
  function teamMarks(data) {
    var marks = new Map(Object.entries(data.matchup_logos || {}));
    var sports = data.sports || {};
    Object.keys(sports).forEach(function (sport) {
      (sports[sport].categories || []).forEach(function (cat) {
        (cat.players || []).forEach(function (p) {
          if (p.team_abbr && p.logo_path) {
            marks.set(sport + ":" + p.team_abbr, p.logo_path);
          }
        });
      });
    });
    return function (sport, abbr) {
      var path = marks.get(sport + ":" + abbr);
      return /^assets\/logos\/[a-z0-9_-]+\/[\w.-]+\.png$/i.test(path) ? '<img class="club-mark" alt="" loading="lazy" src="' + path + '">' : "";
    };
  }

  SP.sport = {
    teamMarks: teamMarks,
    get: function () { return selected; },
    set: function (key) { selected = key; },
    // Settle on a valid selection given the leagues actually available, and
    // return it. Keeps a still-valid choice; otherwise falls to the first key,
    // which is data.json's own order (config.yaml's active_sports order).
    // Called by every renderer, so no section has to know whether it is the
    // first one to run.
    ensure: function (keys) {
      if (!selected || !keys || keys.indexOf(selected) < 0) {
        selected = (keys && keys[0]) || null;
      }
      return selected;
    },
    options: options,
    monogram: monogram,
    render: render,
    activate: activate,
  };
})();
