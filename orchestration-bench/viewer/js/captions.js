// The captions of a race: one line at key moments, each tied to events of the lanes' timelines.
(() => {
  const APART = 0.08;                       // of the race's time: no two captions are closer than this
  const ORDER = ['money', 'wrong', 'done', 'looks', 'caught', 'pick', 'parallel', 'plan'];    // who keeps a moment
  const FINISHED = 0, WRONG_ANSWER = 1, OUT_OF_MONEY = 2;        // outcome codes
  const LOOKS_RIGHT = 2, WRONG = 3;                              // the state of a step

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

  // When workers were first on two or more steps at once, and on how many.
  function parallel(timeline) {
    const work = calls(timeline, 'worker');
    for (const [, t] of work) {
      const busy = work.filter((c) => c[1] <= t && t < c[2] && c[5].length);
      const n = Math.min(new Set(busy.map((c) => c[5][0])).size, new Set(busy.map((c) => c[3])).size);
      if (n >= 2) return { t, n };
    }
    return null;
  }

  function pickText(timeline) {
    const { handed, checker } = timeline;
    if (!handed.length) return '';
    if (handed.length === 1 && !calls(timeline, 'picker').length) return 'Only one answer was left, so there was nothing to pick.';
    const other = checker !== null && !handed.includes(checker) ? ' The checker would have picked another.' : '';
    return `The tries kept the answer of ${handed.length} of them.${other}`;
  }

  // Every caption one lane has to say, at the time of what it is about.
  function moments({ label: team, timeline }, nodeCount) {
    const found = [];
    const say = (t, key, text) => found.push({ t, key, text });
    const { outcome, wall, spent, standing } = timeline;

    const [plan] = calls(timeline, 'manager');
    if (plan) say(plan[1], 'plan', `${team}: the manager reads the task and splits it into pieces.`);
    const together = parallel(timeline);
    if (together) say(together.t, 'parallel', `${team}: ${together.n} workers are on different steps at once.`);
    const caught = firstCheck(timeline, WRONG, costsACall(timeline));
    if (caught) say(caught[1], 'caught', `${team}: a check caught a wrong answer. It costs another call.`);
    const looks = firstCheck(timeline, LOOKS_RIGHT);
    if (looks) say(looks[1], 'looks', `${team}: this step passed the checks the agent can see, but it is wrong. The agent does not know.`);
    const refusal = timeline.ev.findLast((e) => e[0] === 'r' && e[3] !== null);
    if (outcome === OUT_OF_MONEY && refusal) say(refusal[1], 'money', `${team} is out of money at ${standing} of ${nodeCount} steps.`);
    if (outcome === WRONG_ANSWER) say(wall, 'wrong', `${team} handed in an answer. It failed the hidden check.`);
    if (outcome === FINISHED) say(wall, 'done', `${team} finished in ${minutes(wall)} for $${spent.toFixed(2)}.`);
    const pick = pickText(timeline);       // handed is empty for every setup but the tries
    if (pick) say(wall, 'pick', pick);
    return found;
  }

  // lanes: [{setup, label, timeline}] -> [{t, lane, key, text}] in order of time.
  Race.captions = (lanes, nodeCount) => {
    const end = Math.max(0, ...lanes.map((l) => l.timeline?.wall ?? 0));
    const apart = APART * end - 1e-9;                  // the slack keeps sums of times from missing their own slot
    const all = lanes.flatMap((l, lane) => (l.timeline ? moments(l, nodeCount).map((c) => ({ ...c, lane })) : []));
    all.sort((a, b) => ORDER.indexOf(a.key) - ORDER.indexOf(b.key) || a.t - b.t || a.lane - b.lane);
    const taken = [];
    for (const { t, lane, key, text } of all) {
      let at = t, near;
      while ((near = taken.find((c) => Math.abs(c.t - at) < apart))) at = near.t + APART * end;
      if (at <= end + 1e-9) taken.push({ t: Math.min(at, end), lane, key, text });
    }
    return taken.sort((a, b) => a.t - b.t);
  };
})();

if (typeof module !== 'undefined') module.exports = Race;
