const test = require('node:test');
const assert = require('node:assert');
const Race = require('../js/core.js');
require('../js/state.js');
require('../js/draw.js');
const { nodes, timeline, realTask } = require('./fixture.js');

const N = nodes.length;
const at = (t, tl = timeline()) => Race.stateAt(tl, N, t);
const sum = (xs) => xs.reduce((a, x) => a + x, 0);
const close = (a, b, eps = 1e-6) => assert.ok(Math.abs(a - b) <= eps, `${a} is not ${b}`);
const real = realTask();
const skip = real ? false : 'no exported data in build/';
const moments = (tl) => Array.from({ length: 201 }, (_, i) => (tl.wall * i) / 200);

test('money never exceeds the fuse and ends at spent', () => {
  const tl = timeline();
  let before = 0;
  for (const t of moments(tl)) {
    const s = at(t, tl);
    s.spent.forEach((x, f) => assert.ok(x <= tl.fuses[f] + 1e-9));
    assert.ok(s.spentAll >= before && s.spentAll <= tl.spent + 1e-9);
    before = s.spentAll;
  }
  close(at(tl.wall).spentAll, tl.spent);
});

test('money burns evenly across a call, on the fuse of its try; the picker draws on none', () => {
  close(at(5).spent[0], 0.04);
  close(at(5).spent[1], 0.02);
  close(at(5).spentAll, 0.06);
  close(sum(at(100).spent), 0.22);
  close(at(100).spentAll, 0.29);
});

test('rounded costs never overfill a fuse', () => {
  const tl = { ...timeline(), fuses: [0.079999, 0.158333, 0.158333] };
  assert.equal(at(100, { ...tl, ev: tl.ev.slice(0, 1) }).spent[0], 0.079999);
});

test('money in the real task never exceeds a fuse and ends at spent', { skip }, () => {
  for (const [setup, tl] of Object.entries(real.runs)) {
    for (const t of moments(tl)) {
      Race.stateAt(tl, real.nodes.length, t).spent.forEach((x, f) => assert.ok(x <= tl.fuses[f] + 1e-9, setup));
    }
    const end = Race.stateAt(tl, real.nodes.length, tl.wall);
    close(end.spentAll, tl.spent);
    // the file holds costs to 6 places, so their sum may be a few millionths off
    if (tl.fuses.length === 1) close(sum(end.spent), tl.spent, 5e-5);
  }
});

test('right counts state 1 while running and is standing once over', () => {
  assert.equal(at(10).right, 0);
  assert.equal(at(11).right, 1);
  assert.equal(at(99).right, 1);
  assert.equal(at(100, { ...timeline(), standing: 3 }).right, 3);
  assert.equal(at(99, { ...timeline(), standing: 3 }).right, 1);
});

test('steps are kept for each try', () => {
  const s = at(50);
  assert.equal(s.steps.length, 3);
  assert.deepEqual([...s.steps[0]], [1, 2, 0]);
  assert.deepEqual([...s.steps[1]], [0, 0, 0]);
});

test('a looks-right step breaks at a failing final check', () => {
  assert.equal(at(99.9).steps[0][1], 2);
  assert.equal(at(100).steps[0][1], 4);
  assert.equal(at(100).steps[0][0], 1);
});

test('a looks-right step the final check says nothing new about breaks too', () => {
  const tl = timeline();
  tl.ev.at(-1)[6] = [];
  assert.equal(at(100, tl).steps[0][1], 4);
});

test('a broken step stays broken when a later final check calls it wrong again', () => {
  const tl = timeline();
  tl.ev.splice(-1, 0, ['k', 90, 4, 0, true, false, [[1, 3]]]);
  assert.equal(at(90, tl).steps[0][1], 4);
  assert.equal(at(100, tl).steps[0][1], 4);
});

test('a step right by itself over a wrong or missing one is no broken step and no right one', () => {
  const tl = timeline();
  tl.standing = 0;
  tl.ev.at(-1)[6] = [[0, 5], [1, 5]];                    // the second only looked right before
  assert.deepEqual([...at(100, tl).steps[0]], [5, 5, 0]);
  assert.equal(at(100, tl).right, 0);
  tl.ev.splice(-1, 0, ['k', 90, 4, 0, true, false, [[0, 5], [1, 3]]]);
  tl.ev.at(-1)[6] = [];
  assert.equal(at(95, tl).right, 0);
  assert.deepEqual([...at(100, tl).steps[0]], [5, 4, 0]);
});

test('a failing final check breaks nothing when it judges no answer of that try', () => {
  const byWorker = timeline();
  byWorker.ev.splice(-1, 1, ['k', 100, 0, 0, true, false, []]);
  assert.equal(at(100, byWorker).steps[0][1], 2);
  const nothingHanded = { ...timeline(), handed: [] };
  nothingHanded.ev.at(-1)[6] = [];
  assert.equal(at(100, nothingHanded).steps[0][1], 2);
});

test('agents at work appear during their calls, with where they come from and go to', () => {
  assert.deepEqual(at(5).agents, [
    { i: 0, role: 'solver', try: 0, from: null, to: 0, p: 0.5, checking: false },
    { i: 1, role: 'solver', try: 1, from: null, to: 0, p: 0.25, checking: false },
  ]);
  assert.deepEqual(at(50).agents, [{ i: 0, role: 'solver', try: 0, from: 1, to: null, p: 0.5, checking: false }]);
  assert.deepEqual(at(70).agents, [{ i: 0, role: 'solver', try: 0, from: 1, to: 2, p: 0.5, checking: false }]);
  assert.deepEqual(at(82).agents, []);
});

test('an agent is checking from the end of its call to its own check, when that is its next event', () => {
  const checking = (t, tl) => at(t, tl).agents.filter((a) => a.checking);
  const first = { i: 0, role: 'solver', try: 0, from: null, to: 0, p: 1, checking: true };
  assert.deepEqual(checking(9.99), []);
  assert.deepEqual(checking(10), [first]);
  assert.deepEqual(checking(10.99), [first]);
  assert.deepEqual(checking(11), []);                               // the check has come, and the next call has begun
  assert.deepEqual(checking(30.5), [{ i: 0, role: 'solver', try: 0, from: 0, to: 1, p: 1, checking: true }]);
  assert.deepEqual(at(31).agents, []);
});

test('an agent is not checking when its next event is a call or a refusal, or there is none', () => {
  assert.deepEqual(at(22).agents.map((a) => a.i), [0]);             // agent 1 is refused at 25
  assert.deepEqual(at(60).agents.map((a) => a.checking), [false]);  // the next call begins as this one ends
  const tl = timeline();
  tl.ev.splice(-1, 0, ['k', 99, 0, 0, false, false, []]);
  assert.deepEqual(at(82, tl).agents.map((a) => [a.i, a.checking]), [[0, true]]);
  tl.ev.splice(-2, 0, ['c', 96, 97, 0, 0, []]);                     // a call of its own in between
  assert.deepEqual(at(82, tl).agents, []);
});

test('a manager or a picker is never checking: what it waits for is not a check', () => {
  for (const role of ['manager', 'picker']) {
    const tl = {
      ...timeline(), fuses: [0.5], agents: [{ id: 'root/boss', role, try: null }, { id: 'root/r1-n01/worker', role: 'worker', try: null }],
      ev: [
        ['c', 0, 10, 0, 0.01, []], ['c', 10, 50, 1, 0.01, [0]], ['k', 51, 1, 0, false, true, [[0, 1]]],
        ['k', 52, 0, 0, false, false, []],
      ],
    };
    assert.deepEqual(at(5, tl).agents.map((a) => [a.i, a.checking]), [[0, false]]);
    assert.deepEqual(at(30, tl).agents.map((a) => [a.i, a.checking]), [[1, false]]);
    assert.deepEqual(at(50.5, tl).agents.map((a) => [a.i, a.checking]), [[1, true]]);
    assert.deepEqual(at(51.5, tl).agents, []);
  }
});

test('a call that named no step keeps that while it is checked', () => {
  const tl = timeline();
  tl.ev.splice(8, 1, ['k', 62, 0, 0, false, false, []]);
  assert.deepEqual(at(61, tl).agents, [{ i: 0, role: 'solver', try: 0, from: 1, to: null, p: 1, checking: true }]);
});

test('agents appear only while a call or its check is on, at most 4 at work at once in the real task', { skip }, () => {
  const most = { single: 1, manager: 4, manager_cheap_workers: 4, best_of_3: 3 };
  for (const [setup, tl] of Object.entries(real.runs)) {
    const calls = tl.ev.filter((e) => e[0] === 'c');
    for (const t of [...moments(tl), ...calls.map((e) => e[1])]) {
      const agents = Race.stateAt(tl, real.nodes.length, t).agents;
      const working = agents.filter((a) => !a.checking);
      assert.ok(working.length <= most[setup], `${setup} has ${working.length} at ${t}`);
      for (const a of working) assert.ok(calls.some((e) => e[3] === a.i && e[1] <= t && t < e[2]));
      for (const a of agents.filter((x) => x.checking)) {
        const own = tl.ev.filter((e) => (e[0] === 'c' ? e[3] : e[2]) === a.i);
        const next = own.findIndex((e) => e[1] > t);
        assert.ok(own[next][0] === 'k' && own[next - 1][0] === 'c' && own[next - 1][2] <= t);
      }
    }
  }
});

test('a fuse flickers for a while after its agent is refused money', () => {
  assert.deepEqual(at(24.9).flicker, [false, false, false]);
  assert.deepEqual(at(25).flicker, [false, true, false]);
  assert.deepEqual(at(26.9).flicker, [false, true, false]);
  assert.deepEqual(at(27).flicker, [false, false, false]);
  assert.deepEqual(at(28).flicker, [false, false, false]);       // a refusal that was not about money
});

test('a refusal at the very end of the run still flickers', () => {
  const tl = timeline();
  tl.ev.push(['r', tl.wall, 1, 0.01]);
  assert.deepEqual(at(tl.wall, tl).flicker, [false, true, false]);
  assert.deepEqual(at(tl.wall + 0.01 * tl.wall, tl).flicker, [false, true, false]);
  assert.deepEqual(at(tl.wall + 0.021 * tl.wall, tl).flicker, [false, false, false]);
});

test('the tries picked and the checker show only once over', () => {
  assert.deepEqual([at(99).over, at(99).picked, at(99).checker, at(99).outcome, at(99).words],
    [false, [], null, null, '']);
  assert.deepEqual([at(100).over, at(100).picked, at(100).checker, at(100).outcome], [true, [0], 1, 1]);
});

test('each outcome has its words', () => {
  const words = (more) => at(200, { ...timeline(), ...more }).words;
  assert.equal(words({ outcome: 0, wall: 191.6, spent: 0.308123 }), 'Finished in 3:11 for $0.31');
  // the clock at the end of a lane reads the same as its sentence
  assert.equal(words({ outcome: 0, wall: 113.68, spent: 0.331769 }), `Finished in ${Race.mmss(113.68)} for $0.33`);
  assert.equal(Race.mmss(113.68), '1:53');
  assert.equal(words({}), 'Handed in a wrong answer: 1 of 3 steps right');
  assert.equal(words({ outcome: 2 }), 'Out of money at 1 of 3 steps');
});

test('a null timeline is missing and does not throw', () => {
  const s = Race.stateAt(null, N, 12);
  assert.equal(s.missing, true);
  assert.equal(s.over, true);
  assert.deepEqual([...s.steps[0]], [0, 0, 0]);
  assert.deepEqual([s.right, s.agents, s.spent, s.spentAll, s.picked, s.checker, s.outcome],
    [0, [], [], 0, [], null, null]);
  assert.equal(s.words, 'This setup did not run this task');
  assert.equal(at(1).missing, false);
});

test('a timeline with no calls is over at t = 0 with its outcome words', () => {
  const tl = {
    ...timeline(), agents: [], fuses: [0.5], handed: [], checker: null, ev: [], spent: 0, wall: 0, standing: 0,
    outcome: 2,
  };
  const s = at(0, tl);
  assert.equal(s.over, true);
  assert.deepEqual([s.spent, s.spentAll, s.flicker], [[0], 0, [false]]);
  assert.equal(s.words, 'Out of money at 0 of 3 steps');
});

test('outcome 3 uses the log words', () => {
  assert.equal(at(100, { ...timeline(), outcome: 3, status: 'void', stop: 'crash' }).words, 'Ended: void, crash');
});

// ---- a lane told in words

const RATE = 0.3;                   // seconds of playback for one simulated second
const tell = (t, tl = timeline(), label = 'Three separate tries') => Race.laneText(label, Race.stateAt(tl, N, t), N, Race.effects(tl, t, RATE));

test('a lane in words: each try with its count, and the red ring', () => {
  assert.strictEqual(tell(5), 'Three separate tries. Best try: 0 of 3 steps right. Try 1: 0 steps right. Try 2: 0 steps right. Try 3: 0 steps right.');
  assert.strictEqual(tell(31), 'Three separate tries. Best try: 1 of 3 steps right. Try 1: 1 step right, 1 step looks right but is wrong. '
    + 'Try 2: 0 steps right, out of money. Try 3: 0 steps right. Try 2: too little left for the next call.');
});

test('a lane in words says what the warning under the map says, for as long as it is there', () => {
  assert.ok(!tell(24).includes('too little left'));
  assert.ok(tell(26).endsWith(' Try 2: too little left for the next call.'));
  assert.ok(!tell(40).includes('too little left'));
  const one = { ...timeline(), fuses: [0.5], handed: [], checker: null, agents: timeline().agents.map((a) => ({ ...a, try: null })) };
  assert.ok(tell(26, one, 'Single agent').endsWith(' Too little left for the next call.'));
});

test('a lane in words says of each try that stopped for lack of money that it did', () => {
  const stopped = (t, tl) => [1, 2, 3].filter((k) => new RegExp(`Try ${k}: [^.]*, out of money\\.`).test(tell(t, tl)));
  assert.deepEqual(stopped(5), []);
  assert.deepEqual(stopped(40), [2]);
  assert.deepEqual(stopped(100), [2]);
  const both = { ...timeline(), ev: [...timeline().ev.slice(0, -1), ['r', 97, 0, 0.001], timeline().ev.at(-1)] };
  assert.deepEqual(stopped(100, both), [1, 2]);          // try 1 too, though the map only says that it was handed in
});

test('a lane in words once over: the outcome, what broke, what was handed in and what the checker would pick', () => {
  assert.strictEqual(tell(100), 'Three separate tries. Handed in a wrong answer: 1 of 3 steps right. Try 1: 1 step right, 1 step broke at the final check. '
    + "Try 2: 0 steps right, out of money. Try 3: 0 steps right. Handed in: try 1. The checker's pick: try 2.");
  const same = { ...timeline(), handed: [0, 2], checker: 0 };
  assert.ok(tell(100, same).endsWith(' Handed in: try 1 and try 3, the same answer.'));
});

test('a lane in words says of a step that is right by itself that one it builds on is not', () => {
  const said = (changed, setup = {}) => {
    const tl = { ...timeline(), standing: 0, ...setup };
    tl.ev.at(-1)[6] = changed;
    return tell(100, tl, 'Single agent');
  };
  const one = { fuses: [0.5], handed: [], checker: null, agents: timeline().agents.map((a) => ({ ...a, try: null })) };
  assert.strictEqual(said([[0, 5], [1, 3]], one), 'Single agent. Handed in a wrong answer: 0 of 3 steps right. 1 step broke at the final check. '
    + '1 step is right by itself, but a step it builds on is wrong or missing.');
  assert.ok(said([[0, 5], [1, 5]], one).endsWith('. 2 steps are right by themselves, but each builds on a step that is wrong or missing.'));
  assert.ok(said([[0, 5], [1, 3]]).includes('Try 1: 0 steps right, 1 step broke at the final check, 1 step is right by itself, but a step it builds on is wrong or missing. Try 2'));
});

test('the key names that state in words, for the sets that have it alone', () => {
  assert.deepEqual(Race.marks.filter((m) => m.only).map((m) => [m.only, m.words]),
    [['rests', 'right by itself, but a step it builds on is wrong or missing']]);
});

test('a lane in words with one map', () => {
  const one = { ...timeline(), fuses: [0.5], handed: [], checker: null, agents: timeline().agents.map((a) => ({ ...a, try: null })) };
  assert.strictEqual(tell(31, one, 'Single agent'), 'Single agent. 1 of 3 steps right. 1 step looks right but is wrong. Too little left for the next call.');
  const done = { ...one, outcome: 0, standing: 3, ev: [['k', 90, 0, 0, true, true, [[0, 1], [1, 1], [2, 1]]]] };
  assert.strictEqual(tell(100, done, 'Single agent'), 'Single agent. 3 of 3 steps right. Finished in 1:40 for $0.29.');
  // where the checks mark no single step, a red ring has passed nothing
  assert.strictEqual(Race.laneText('Single agent', Race.stateAt(one, N, 31), N, Race.effects(one, 31, RATE), false),
    'Single agent. 1 of 3 steps right. 1 step is wrong, but no check has marked it. Too little left for the next call.');
  assert.strictEqual(Race.laneText('Single agent', Race.stateAt(null, N, 5), N), 'Single agent. This setup did not run this task.');
});
