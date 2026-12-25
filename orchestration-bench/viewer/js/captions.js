// The captions of a race: one line at key moments, each tied to events of the lanes' timelines.
(() => {
  const APART = 0.08;                       // of the race's time: no two captions are closer than this
  const ORDER = ['money', 'wrong', 'done', 'looks', 'caught', 'pick', 'parallel', 'plan'];    // who keeps a moment
  const FINISHED = 0, WRONG_ANSWER = 1, OUT_OF_MONEY = 2;        // outcome codes
  const LOOKS_RIGHT = 2, WRONG = 3;                              // the state of a step
  const HANDS_IN = /^root(\/try\d+)?$/;                          // whose final check judges an answer handed in
  const JUST_BEFORE = 1e-6;                                      // seconds: the last moment before something is over

  const minutes = (seconds) => {
    const s = Math.round(seconds);
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
  };

  const calls = (timeline, role) => timeline.ev.filter((e) => e[0] === 'c' && timeline.agents[e[3]].role === role);

  // The first check, other than the hidden one at the end, that put a step in this state and passes `more`.
  const firstCheck = (timeline, state, more = () => true) => timeline.ev.find(
    (e) => e[0] === 'k' && !e[4] && e[6].some(([, s]) => s === state) && more(e));

  // Whether work went on after a check: a call by the agent checked, or by one of its try on a step it got wrong.
  const costsACall = ({ agents, ev }) => ([, t, agent, , , , changed]) => ev.some((e) => e[0] === 'c' && e[1] >= t
    && (e[3] === agent || agents[e[3]].try === agents[agent].try
      && changed.some(([node, s]) => s === WRONG && e[5].includes(node))));

  // The first stretch in which workers are on two or more steps at once: its start, its end, and how many there are
  // at a moment of it.
  function parallel(timeline) {
    const work = calls(timeline, 'worker');
    const busy = (t) => {
      const on = work.filter((c) => c[1] <= t && t < c[2] && c[5].length);
      return Math.min(new Set(on.map((c) => c[5][0])).size, new Set(on.map((c) => c[3])).size);
    };
    const changes = work.flatMap((c) => [c[1], c[2]]).sort((a, b) => a - b);
    const from = changes.find((t) => busy(t) >= 2);
    return from === undefined ? null : { from, to: changes.find((t) => t > from && busy(t) < 2), busy };
  }

  // When the step that a check found only looking right stops doing so in its scope: by a later check of it, or by a
  // failed check of the answer handed in, which breaks all such steps. Undefined if it never does.
  function looksUntil({ agents, ev, fuses, handed }, found) {
    const [node] = found[6].find(([, s]) => s === LOOKS_RIGHT);
    const breaks = ([, , agent, , final, ok]) => {
      const by = agents[agent].id;
      return final && !ok && HANDS_IN.test(by) && !(by === 'root' && fuses?.length > 1 && !handed.length);
    };
    return ev.slice(ev.indexOf(found) + 1).find((e) => e[0] === 'k' && e[3] === found[3]
      && (breaks(e) || e[6].some(([n, s]) => n === node && s !== LOOKS_RIGHT)))?.[1];
  }

  function pickText(timeline) {
    const { handed, checker } = timeline;
    const k = handed.length;                      // the tries that hold the answer handed in; none for other setups
    if (!calls(timeline, 'picker').length) {
      return k > 1 ? `${k} tries ended with the same answer, so there was nothing to pick.` : '';
    }
    if (!k) return '';
    const what = k === 1 ? 'one of their answers to hand in' : `an answer that ${k} of them shared`;
    const other = checker !== null && !handed.includes(checker) ? ' The checker would have picked another.' : '';
    return `The tries picked ${what}.${other}`;
  }

  // Every caption one lane has to say: from the time `t` of what it is about to `last`, the latest moment at which it
  // is still true. `text` takes the moment at which it is shown.
  function moments({ label: team, timeline }, nodeCount, end, apart) {
    const found = [];
    const say = (t, last, key, text) => found.push({ t, last: Math.min(last, end), key, text });
    const { outcome, wall, spent, standing } = timeline;

    const [plan] = calls(timeline, 'manager');
    if (plan) say(plan[1], plan[2], 'plan', () => `${team}: the manager reads the task and splits it into pieces.`);
    const together = parallel(timeline);
    if (together) {
      say(together.from, together.to - JUST_BEFORE, 'parallel',
        (at) => `${team}: ${together.busy(at)} workers are on different steps at once.`);
    }
    const caught = firstCheck(timeline, WRONG, costsACall(timeline));
    if (caught) say(caught[1], caught[1] + apart, 'caught', () => `${team}: a check caught a wrong answer. It costs another call.`);
    const looks = firstCheck(timeline, LOOKS_RIGHT);
    if (looks) {
      say(looks[1], (looksUntil(timeline, looks) ?? Infinity) - JUST_BEFORE, 'looks',
        () => `${team}: this step passed the checks the agent can see, but it is wrong. The agent does not know.`);
    }
    const refusal = timeline.ev.findLast((e) => e[0] === 'r' && e[3] !== null);
    if (outcome === OUT_OF_MONEY && refusal) {
      say(refusal[1], end, 'money', () => `${team} is out of money at ${standing} of ${nodeCount} steps.`);
    }
    if (outcome === WRONG_ANSWER) say(wall, end, 'wrong', () => `${team} handed in an answer. It failed the hidden check.`);
    if (outcome === FINISHED) say(wall, end, 'done', () => `${team} finished in ${minutes(wall)} for $${spent.toFixed(2)}.`);
    const pick = pickText(timeline);
    if (pick) say(wall, end, 'pick', () => pick);
    return found;
  }

  // lanes: [{setup, label, timeline}] -> [{t, lane, key, text}] in order of time. No caption is shown after it has
  // stopped being true: each is placed, in order of time, at its first free moment, or not at all. One that has no
  // free moment takes the place of lower ones, never of higher ones.
  Race.captions = (lanes, nodeCount) => {
    const end = Math.max(0, ...lanes.map((l) => l.timeline?.wall ?? 0));
    const apart = APART * end;
    const near = (a, b) => Math.abs(a - b) < apart - 1e-9;       // the slack keeps sums of times from missing a slot
    const all = lanes.flatMap((l, lane) => (l.timeline
      ? moments(l, nodeCount, end, apart).map((m) => ({ ...m, lane, rank: ORDER.indexOf(m.key) })) : []));
    all.sort((a, b) => a.t - b.t || a.rank - b.rank || a.lane - b.lane);

    let taken = [];
    const free = ({ t, last }, among) => [t, ...among.map((c) => c.t + apart)].sort((a, b) => a - b)
      .find((at) => at >= t && at <= last + 1e-9 && !among.some((c) => near(c.t, at)));
    for (const m of all) {
      const at = free(m, taken) ?? free(m, taken.filter((c) => c.rank <= m.rank));
      if (at === undefined) continue;
      const shown = Math.min(at, end);
      taken = taken.filter((c) => !near(c.t, at));
      taken.push({ t: shown, lane: m.lane, key: m.key, text: m.text(shown), rank: m.rank });
    }
    return taken.sort((a, b) => a.t - b.t).map(({ rank, ...caption }) => caption);
  };
})();

if (typeof module !== 'undefined') module.exports = Race;
