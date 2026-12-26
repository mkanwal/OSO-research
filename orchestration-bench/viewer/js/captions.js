// The captions of a race: one line at key moments, each a dated record of events of the lanes' timelines.
(() => {
  const APART = 0.08;                       // of the race's time: no two captions are closer than this
  const ORDER = ['money', 'wrong', 'done', 'plan', 'parallel', 'looks', 'caught'];    // who keeps a moment
  const ENDINGS = ['money', 'wrong', 'done'];
  const FINISHED = 0, WRONG_ANSWER = 1, OUT_OF_MONEY = 2;        // outcome codes
  const LOOKS_RIGHT = 2, WRONG = 3;                              // the state of a step

  const calls = (timeline, role) => timeline.ev.filter((e) => e[0] === 'c' && timeline.agents[e[3]].role === role);

  // The first check, other than the hidden one at the end, that put a step in this state and passes `more`.
  const firstCheck = (timeline, state, more = () => true) => timeline.ev.find(
    (e) => e[0] === 'k' && !e[4] && e[6].some(([, s]) => s === state) && more(e));

  // The first check an agent can see that an answer with a wrong step passed. Where the checks mark single steps, that is
  // one step's answer. Where they mark none, only a check that the whole answer passed says so (its state may be older).
  function firstPassed(timeline, marked) {
    if (marked) return firstCheck(timeline, LOOKS_RIGHT);
    const held = new Map();                   // scope -> the state of its steps
    return timeline.ev.find(([type, , , scope, final, ok, changed]) => {
      if (type !== 'k' || final) return false;
      const steps = held.get(scope) ?? new Map();
      held.set(scope, steps);
      for (const [node, state] of changed) steps.set(node, state);
      return ok && [...steps.values()].includes(LOOKS_RIGHT);
    });
  }

  // The call a check cost, if work went on after it: the first by the agent checked, or by one of its try on a step
  // it got wrong.
  const costsACall = ({ agents, ev }) => ([, t, agent, , , , changed]) => ev.find((e) => e[0] === 'c' && e[1] >= t
    && (e[3] === agent || agents[e[3]].try === agents[agent].try
      && changed.some(([node, s]) => s === WRONG && e[5].includes(node))));

  // The first moment at which workers are on two or more steps at once, and on how many they are then.
  function parallel(timeline) {
    const work = calls(timeline, 'worker');
    for (const [, t] of work) {                 // calls are in order of their start
      const on = work.filter((c) => c[1] <= t && t < c[2] && c[5].length);
      const n = Math.min(new Set(on.map((c) => c[5][0])).size, new Set(on.map((c) => c[3])).size);
      if (n >= 2) return { t, n };
    }
    return null;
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

  // Every caption one lane has to say: what happened, the time `at` of it, and `last`, the latest moment at which the
  // caption may come up: soon after for a moment of the race, any time later for how a lane ended.
  function moments({ label: team, timeline }, nodeCount, end, apart, marked) {
    const found = [];
    const say = (at, last, key, what) => found.push({ at, last: Math.min(last, end), key, text: `${team}: ${what}` });
    const moment = (at, key, what) => say(at, at + apart, key, what);
    const { outcome, wall, spent, standing } = timeline;

    const [plan] = calls(timeline, 'manager');
    if (plan) moment(plan[2], 'plan', 'the manager read the task and split it into pieces.');
    const together = parallel(timeline);
    if (together) moment(together.t, 'parallel', `${together.n} workers were on different steps at once.`);
    const caught = firstCheck(timeline, WRONG, costsACall(timeline));
    // dated when that call starts: until then the check had cost nothing
    if (caught) moment(costsACall(timeline)(caught)[1], 'caught', 'a check caught a wrong answer. It cost another call.');
    const looks = firstPassed(timeline, marked);
    if (looks) {
      moment(looks[1], 'looks', 'an answer passed the checks the agent can see, but it was wrong. The agent could not tell.');
    }
    // how a lane ended, followed by what there is to say about the pick of the tries
    const pick = pickText(timeline);
    const ending = (at, key, what) => say(at, end, key, [what, pick].filter(Boolean).join(' '));
    const refusal = timeline.ev.findLast((e) => e[0] === 'r' && e[3] !== null);
    if (outcome === OUT_OF_MONEY && refusal) {
      ending(refusal[1], 'money', `ran out of money at ${standing} of ${nodeCount} steps.`);
    }
    if (outcome === WRONG_ANSWER) ending(wall, 'wrong', 'handed in an answer. It failed the hidden check.');
    if (outcome === FINISHED) ending(wall, 'done', `finished in ${Race.mmss(wall)} for $${spent.toFixed(2)}.`);
    return found;
  }

  // lanes: [{setup, label, timeline}] -> [{t, at, lane, key, text}] in order of `t`, the moment each comes up; `at`,
  // never later, is the time of what it tells. Each is placed, in order of `at`, at its first free moment, or not at
  // all. One that has no free moment takes the place of lower ones, never of higher ones. `marked`: whether the checks of
  // the set mark single steps.
  Race.captions = (lanes, nodeCount, marked = true) => {
    const end = Math.max(0, ...lanes.map((l) => l.timeline?.wall ?? 0));
    const apart = APART * end;
    const near = (a, b) => Math.abs(a - b) < apart - 1e-9;       // the slack keeps sums of times from missing a slot
    const all = lanes.flatMap((l, lane) => (l.timeline
      ? moments(l, nodeCount, end, apart, marked).map((m) => ({ ...m, lane, rank: ORDER.indexOf(m.key) })) : []));
    all.sort((a, b) => a.at - b.at || a.rank - b.rank || a.lane - b.lane);

    let taken = [];
    const free = ({ at, last }, among) => [at, ...among.map((c) => c.t + apart)].sort((a, b) => a - b)
      .find((t) => t >= at && t <= last + 1e-9 && !among.some((c) => near(c.t, t)));
    for (const m of all) {
      const t = free(m, taken) ?? free(m, taken.filter((c) => c.rank <= m.rank));
      if (t === undefined) continue;
      taken = taken.filter((c) => !near(c.t, t));
      taken.push({ t: Math.min(t, end), at: m.at, lane: m.lane, key: m.key, text: m.text, rank: m.rank });
    }
    // An answer that passed and was handed in at the same moment: that it passed is told first, then how the lane ended.
    for (const passed of taken.filter((c) => c.key === 'looks')) {
      const ended = taken.find((c) => c.lane === passed.lane && c.at === passed.at && ENDINGS.includes(c.key));
      if (ended && ended.t < passed.t) [passed.t, ended.t] = [ended.t, passed.t];
    }
    return taken.sort((a, b) => a.t - b.t).map(({ rank, ...caption }) => caption);
  };
})();

if (typeof module !== 'undefined') module.exports = Race;
