// What a lane shows at a moment of a run: a timeline of the data files and a time -> steps, agents, money.
(() => {
  const RIGHT = 1, LOOKS_RIGHT = 2, WRONG = 3, BROKEN = 4;       // the state of a step; 0 is not yet touched
  const RESTS = 5;               // right by itself, but a step it builds on is wrong or missing; no right step
  const FINISHED = 0, WRONG_ANSWER = 1, OUT_OF_MONEY = 2;        // outcome codes; 3 is anything else
  const FLICKER = 0.02;                                          // of the run's wall time
  const HANDS_IN = /^root(\/try\d+)?$/;                          // whose final check judges an answer handed in

  // Whose wait for its own next check is that check. A manager's is mostly its workers' time.
  const CHECKED = new Set(['solver', 'worker']);

  // The fuse an agent draws on, or null: best_of's picker and root draw on no try's share.
  const fuseOf = (timeline, agent) => (timeline.fuses.length > 1 ? agent.try : 0);

  function outcomeWords(timeline, nodeCount) {
    const { outcome, wall, spent, standing, status, stop } = timeline;
    if (outcome === FINISHED) return `Finished in ${Race.mmss(wall)} for $${spent.toFixed(2)}`;
    if (outcome === WRONG_ANSWER) return `Handed in a wrong answer: ${standing} of ${nodeCount} steps right`;
    if (outcome === OUT_OF_MONEY) return `Out of money at ${standing} of ${nodeCount} steps`;
    return `Ended: ${status}, ${stop}`;
  }

  // Applies a check to the steps of its scope. A final check of a handed-in answer that fails breaks every step
  // that only looked right; the check itself usually calls those steps wrong, so the state before it counts too.
  function check(steps, timeline, [, , agent, , final, ok, changed]) {
    const by = timeline.agents[agent].id;
    const nothingHanded = by === 'root' && timeline.fuses.length > 1 && !timeline.handed.length;
    const breaks = final && !ok && HANDS_IN.test(by) && !nothingHanded;
    const looked = [];
    if (breaks) steps.forEach((s, node) => { if (s === LOOKS_RIGHT) looked.push(node); });
    for (const [node, state] of changed) {
      if (!(breaks && steps[node] === BROKEN && state === WRONG)) steps[node] = state;
    }
    if (breaks) {
      for (const node of looked) if (steps[node] !== RESTS) steps[node] = BROKEN;
      // steps this check itself set to looks right
      steps.forEach((s, node) => { if (s === LOOKS_RIGHT) steps[node] = BROKEN; });
    }
  }

  // A run the setup never made: nothing to draw and nothing left to play.
  const missing = (nodeCount) => ({
    missing: true, steps: [new Uint8Array(nodeCount)], right: 0, agents: [], spent: [], spentAll: 0,
    flicker: [], picked: [], checker: null, over: true, outcome: null, words: 'This setup did not run this task',
  });

  Race.stateAt = (timeline, nodeCount, t) => {
    if (!timeline) return missing(nodeCount);
    const over = t >= timeline.wall;
    const steps = timeline.fuses.map(() => new Uint8Array(nodeCount));
    const spent = timeline.fuses.map(() => 0);
    const flicker = timeline.fuses.map(() => false);
    const agents = [];
    const at = new Map();           // agent -> the step of its latest call that had one
    const ended = new Map();        // solver or worker -> its latest call, if that is over and nothing of its own came after
    let spentAll = 0;

    for (const e of timeline.ev) {
      const who = e[0] === 'c' ? e[3] : e[2];
      if (e[1] > t) {               // events are sorted by time, so the rest only tells who waits for a check
        if (!ended.size) break;
        if (e[0] === 'k' && ended.has(who)) agents.push({ ...ended.get(who).light, p: 1, checking: true });
        ended.delete(who);
        continue;
      }
      if (e[0] === 'c' || e[1] >= ended.get(who)?.until) ended.delete(who);     // a refusal may fall within a call
      if (e[0] === 'k') {
        check(steps[e[3]], timeline, e);
      } else if (e[0] === 'r') {
        const [, when, i, left] = e;
        const fuse = fuseOf(timeline, timeline.agents[i]);
        // left is null for a refusal that was not about money
        if (left !== null && fuse !== null && t < when + FLICKER * timeline.wall) flicker[fuse] = true;
      } else {
        const [, from, until, i, cost, targets] = e;
        const agent = timeline.agents[i];
        const p = until > from ? Math.min(1, (t - from) / (until - from)) : 1;
        const fuse = fuseOf(timeline, agent);
        if (fuse !== null) spent[fuse] += cost * p;
        spentAll += cost * p;
        const to = targets.length ? targets[0] : null;
        const light = { i, role: agent.role, try: agent.try, from: at.get(i) ?? null, to };
        if (t < until) agents.push({ ...light, p, checking: false });
        else if (CHECKED.has(agent.role)) ended.set(i, { light, until });
        if (to !== null) at.set(i, to);
      }
    }

    const counted = steps.map((s) => s.reduce((n, state) => n + (state === RIGHT), 0));
    return {
      missing: false,
      steps,
      right: over ? timeline.standing : Math.max(...counted),
      agents,
      // the file holds money to 6 places, so sums of calls can miss the run's own total by a few millionths
      spent: spent.map((x, f) => Math.min(x, timeline.fuses[f])),
      spentAll: over ? timeline.spent : Math.min(spentAll, timeline.spent),
      flicker,
      picked: over ? [...timeline.handed] : [],
      checker: over ? timeline.checker : null,
      over,
      outcome: over ? timeline.outcome : null,
      words: over ? outcomeWords(timeline, nodeCount) : '',
    };
  };

  const number = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;

  // The warning under a lane's map just after a call was refused for lack of money, or ''. `fx` is from Race.effects.
  Race.warning = ({ warned }) => (warned ? `${warned.try === null ? 'Too' : `Try ${warned.try + 1}: too`} little left for the next call` : '');

  // A lane in words, for those who cannot see its map: `state` is what Race.stateAt gave, `fx` what Race.effects gave.
  // `marked` is false in a set whose checks mark no single step: there a step with a red ring has passed nothing.
  Race.laneText = (label, state, nodeCount, fx, marked = true) => {
    if (state.missing) return `${label}. ${state.words}.`;
    const several = state.steps.length > 1;
    const marks = (steps) => {                                  // what a red ring, a cross and a half disc say on the map
      const count = (which) => steps.reduce((n, s) => n + (s === which), 0);
      const looks = count(LOOKS_RIGHT), broke = count(BROKEN), rests = count(RESTS);
      const ringed = marked ? `${looks === 1 ? 'looks right but is' : 'look right but are'} wrong`
        : `${looks === 1 ? 'is' : 'are'} wrong, but no check has marked ${looks === 1 ? 'it' : 'them'}`;
      return [looks && `${number(looks, 'step')} ${ringed}`,
        broke && `${number(broke, 'step')} broke at the final check`,
        rests && `${number(rests, 'step')} ${rests === 1 ? 'is right by itself, but a step it builds on is' : 'are right by themselves, but each builds on a step that is'} wrong or missing`].filter(Boolean);
    };
    const say = [label], count = `${state.right} of ${nodeCount} steps`;
    if (!state.words.includes(count)) say.push(`${several && !state.over ? 'Best try: ' : ''}${count} right`);
    if (state.over) say.push(state.words);
    if (several) {
      state.steps.forEach((steps, i) => {
        const right = steps.reduce((n, s) => n + (s === RIGHT), 0);
        const stopped = fx.tries[i].ended && fx.tries[i].refused;
        say.push(`Try ${i + 1}: ${[`${number(right, 'step')} right`, ...marks(steps), stopped && 'out of money'].filter(Boolean).join(', ')}`);
      });
      const handed = state.picked.map((i) => `try ${i + 1}`);
      if (handed.length) say.push(`Handed in: ${handed.join(' and ')}${handed.length > 1 ? ', the same answer' : ''}`);
      if (state.checker !== null && !state.picked.includes(state.checker)) say.push(`The checker's pick: try ${state.checker + 1}`);
    } else say.push(...marks(state.steps[0]));
    if (fx.warned) say.push(Race.warning(fx));
    return `${say.join('. ')}.`;
  };
})();

if (typeof module !== 'undefined') module.exports = Race;
