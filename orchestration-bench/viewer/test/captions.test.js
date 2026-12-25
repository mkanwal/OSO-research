const test = require('node:test');
const assert = require('node:assert');
require('../js/core.js');
const Race = require('../js/captions.js');

// Hand-made timelines, in the shape of the data files. A lone lane of 100 s: captions may be 8 s apart.
const agent = (id, role, attempt = null) => ({ id, role, try: attempt });
const timeline = (over = {}) => ({
  wall: 100, spent: 0.31, standing: 4, outcome: 3, handed: [], checker: null, agents: [], ev: [], ...over,
});
const call = (t0, t1, who, ...nodes) => ['c', t0, t1, who, 0.01, nodes];
const check = (t, who, changed, final = false) => ['k', t, who, 0, final, false, changed];
const refused = (t, who, left = 0.001) => ['r', t, who, left];
const lane = (tl, label = 'Single agent', setup = 'single') => ({ setup, label, timeline: tl });
const run = (tl, label) => Race.captions([lane(tl, label)], 13);
const only = (tl, key, label) => run(tl, label).filter((c) => c.key === key);

const team = [agent('root/boss', 'manager'), agent('root/r1-a', 'worker'), agent('root/r1-b', 'worker')];
const solver = [agent('root/solver', 'solver')];
const tries = [agent('root/try1/solver', 'solver', 0), agent('root/try2/solver', 'solver', 1), agent('root/picker', 'picker')];

test('plan: the manager\'s first call, and only a manager\'s', () => {
  const tl = timeline({ agents: team, ev: [call(3, 9, 0), call(30, 40, 0)] });
  assert.deepStrictEqual(only(tl, 'plan', 'Manager + workers'), [
    { t: 3, lane: 0, key: 'plan', text: 'Manager + workers: the manager reads the task and splits it into pieces.' }]);
  assert.deepStrictEqual(only(timeline({ agents: solver, ev: [call(3, 9, 0)] }), 'plan'), []);
});

test('parallel: the first time workers are on different steps at once', () => {
  const tl = timeline({ agents: team, ev: [call(10, 30, 1, 0), call(12, 20, 2, 1), call(40, 50, 1, 2), call(40, 50, 2, 3)] });
  assert.deepStrictEqual(only(tl, 'parallel', 'Manager + workers'), [
    { t: 12, lane: 0, key: 'parallel', text: 'Manager + workers: 2 workers are on different steps at once.' }]);
});

test('parallel: not for one worker after another, the same step, or solvers', () => {
  assert.deepStrictEqual(only(timeline({ agents: team, ev: [call(10, 20, 1, 0), call(20, 30, 2, 1)] }), 'parallel'), []);
  assert.deepStrictEqual(only(timeline({ agents: team, ev: [call(10, 30, 1, 0), call(12, 20, 2, 0)] }), 'parallel'), []);
  assert.deepStrictEqual(only(timeline({ agents: tries, ev: [call(10, 30, 0, 0), call(12, 20, 1, 1)] }), 'parallel'), []);
});

test('caught: the first step a check calls wrong, with another call after it', () => {
  const tl = timeline({
    agents: solver,
    ev: [call(0, 5, 0, 0), check(6, 0, [[0, 3]]), call(6, 12, 0, 0), check(30, 0, [[1, 3]]), call(30, 40, 0, 1)],
  });
  assert.deepStrictEqual(only(tl, 'caught'), [
    { t: 6, lane: 0, key: 'caught', text: 'Single agent: a check caught a wrong answer. It costs another call.' }]);
});

test('caught: not for a right answer, the hidden check, or a wrong answer no call follows', () => {
  assert.deepStrictEqual(only(timeline({ agents: solver, ev: [call(0, 5, 0, 0), check(6, 0, [[0, 1]]), call(6, 12, 0, 1)] }), 'caught'), []);
  assert.deepStrictEqual(only(timeline({ agents: solver, ev: [call(0, 5, 0, 0), check(100, 0, [[0, 3]], true)] }), 'caught'), []);
  assert.deepStrictEqual(only(timeline({ agents: solver, ev: [call(0, 5, 0, 0), check(6, 0, [[0, 3]])] }), 'caught'), []);
});

test('caught: the call that follows may be another agent\'s, on the same step', () => {
  const ev = (step) => [call(10, 20, 1, 0), check(21, 1, [[0, 3]]), call(25, 30, 2, step)];
  assert.strictEqual(only(timeline({ agents: team, ev: ev(0) }), 'caught').length, 1);
  assert.strictEqual(only(timeline({ agents: team, ev: ev(5) }), 'caught').length, 0);
});

test('looks: the first step that only looks right, not by the hidden check', () => {
  const tl = timeline({ agents: solver, ev: [call(0, 5, 0, 0), check(6, 0, [[0, 2]]), call(6, 12, 0, 1), check(40, 0, [[1, 2]])] });
  assert.deepStrictEqual(only(tl, 'looks'), [{
    t: 6, lane: 0, key: 'looks',
    text: 'Single agent: this step passed the checks the agent can see, but it is wrong. The agent does not know.',
  }]);
  assert.deepStrictEqual(only(timeline({ agents: solver, ev: [check(6, 0, [[0, 1]]), check(100, 0, [[1, 2]], true)] }), 'looks'), []);
});

test('money: the last refusal of a lane that ran out of money', () => {
  const ev = [refused(50, 0), refused(60, 0), refused(70, 0, null)];
  assert.deepStrictEqual(only(timeline({ outcome: 2, standing: 6, agents: solver, ev }), 'money'), [
    { t: 60, lane: 0, key: 'money', text: 'Single agent is out of money at 6 of 13 steps.' }]);
  assert.deepStrictEqual(only(timeline({ outcome: 0, agents: solver, ev }), 'money'), []);
  assert.deepStrictEqual(only(timeline({ outcome: 2, agents: solver, ev: [] }), 'money'), []);
});

test('wrong and done: at the end of the lane, by its outcome', () => {
  assert.deepStrictEqual(run(timeline({ outcome: 1 })), [
    { t: 100, lane: 0, key: 'wrong', text: 'Single agent handed in an answer. It failed the hidden check.' }]);
  assert.deepStrictEqual(run(timeline({ outcome: 0, wall: 134.62, spent: 0.3 })), [
    { t: 134.62, lane: 0, key: 'done', text: 'Single agent finished in 2:15 for $0.30.' }]);
  assert.deepStrictEqual(run(timeline({ outcome: 3 })), []);
});

// The tries end at 50 s in a race of 100 s, so that the lane's end has room for what follows it.
const bestOf = (over, ev = []) => Race.captions([
  lane(timeline({ wall: 50, agents: tries, handed: [0], checker: 0, ev, ...over }), 'Three separate tries', 'best_of_3'),
  lane(timeline({ wall: 100 })),
], 13).filter((c) => c.key === 'pick');
const picked = [call(40, 45, 2)];

test('pick: how many tries the kept answer is from, and whether the checker agreed', () => {
  assert.deepStrictEqual(bestOf({ handed: [0, 2] }, picked), [
    { t: 50, lane: 0, key: 'pick', text: 'The tries kept the answer of 2 of them.' }]);
  assert.strictEqual(bestOf({ handed: [1], checker: 0 }, picked)[0].text,
    'The tries kept the answer of 1 of them. The checker would have picked another.');
  assert.strictEqual(bestOf({ handed: [1], checker: null }, picked)[0].text, 'The tries kept the answer of 1 of them.');
  assert.strictEqual(bestOf({ handed: [0, 1, 2] })[0].text, 'The tries kept the answer of 3 of them.');
});

test('pick: no pick was needed, and nothing for a lane that is not of tries or handed nothing in', () => {
  assert.strictEqual(bestOf({ handed: [1], checker: 1 })[0].text, 'Only one answer was left, so there was nothing to pick.');
  assert.deepStrictEqual(bestOf({ handed: [] }), []);
  assert.deepStrictEqual(only(timeline({ outcome: 0, handed: [] }), 'pick'), []);
});

test('a lane without a run, and a run without events, say nothing and do not throw', () => {
  assert.deepStrictEqual(Race.captions([lane(null)], 13), []);
  assert.deepStrictEqual(Race.captions([lane(timeline({ wall: 0 }))], 13), []);
});

test('captions that collide: the higher one stays, the other moves to the next free slot', () => {
  // looks at 10 s comes before caught at 12 s, and before the manager's plan at 9 s
  const tl = timeline({
    agents: team,
    ev: [call(9, 10, 0), check(10, 1, [[0, 2]]), check(12, 1, [[1, 3]]), call(13, 14, 1, 1)],
  });
  assert.deepStrictEqual(run(tl).map((c) => [c.key, c.t]), [['looks', 10], ['caught', 18], ['plan', 26]]);
});

test('captions that find no slot before the end are dropped', () => {
  const tl = timeline({ outcome: 1, agents: team, ev: [call(95, 99, 0)] });
  assert.deepStrictEqual(run(tl).map((c) => c.key), ['wrong']);
});

test('order, spacing and wording over a crowded race', () => {
  const crowded = (outcome) => timeline({
    outcome, agents: team,
    ev: [call(0, 4, 0), call(5, 20, 1, 0), call(5, 20, 2, 1), check(21, 1, [[0, 2], [1, 3]]), call(22, 30, 2, 1), refused(80, 1)],
  });
  const captions = Race.captions([
    lane(crowded(0), 'Manager + workers', 'manager'), lane(crowded(2), 'Manager + cheap workers', 'manager_cheap_workers'),
    lane(timeline({ outcome: 1, agents: tries, handed: [1], checker: 0, ev: picked }), 'Three separate tries', 'best_of_3'),
  ], 13);
  assert.ok(captions.length > 5);
  captions.slice(1).forEach((c, i) => assert.ok(c.t - captions[i].t >= 8 - 1e-6, `${captions[i].t} then ${c.t}`));
  for (const c of captions) {
    assert.ok(c.t >= 0 && c.t <= 100);
    assert.doesNotMatch(c.text, /better|wins|beats|undefined|NaN|null/i);
  }
});
