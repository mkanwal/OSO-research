const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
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
    { t: 60, lane: 0, key: 'money', text: 'Single agent: out of money at 6 of 13 steps.' }]);
  assert.deepStrictEqual(only(timeline({ outcome: 0, agents: solver, ev }), 'money'), []);
  assert.deepStrictEqual(only(timeline({ outcome: 2, agents: solver, ev: [] }), 'money'), []);
});

test('wrong and done: at the end of the lane, by its outcome', () => {
  assert.deepStrictEqual(run(timeline({ outcome: 1 })), [
    { t: 100, lane: 0, key: 'wrong', text: 'Single agent: handed in an answer. It failed the hidden check.' }]);
  assert.deepStrictEqual(run(timeline({ outcome: 0, wall: 134.62, spent: 0.3 })), [
    { t: 134.62, lane: 0, key: 'done', text: 'Single agent: finished in 2:14 for $0.30.' }]);
  assert.deepStrictEqual(run(timeline({ outcome: 3 })), []);
});

const ending = (over, ev = []) => run(timeline({ outcome: 0, agents: tries, handed: [0], checker: 0, ev, ...over }),
  'Three separate tries').map((c) => [c.key, c.text]);
const DONE = 'Three separate tries: finished in 1:40 for $0.31.';
// What the ending says after its own sentence.
const after = (over, ev) => ending(over, ev)[0][1].slice(DONE.length);
const picked = [call(40, 45, 2)];

test('pick: a pick call was made, and the tries\' ending says so', () => {
  assert.deepStrictEqual(ending({ handed: [0] }, picked), [['done', `${DONE} The tries picked one of their answers to hand in.`]]);
  assert.strictEqual(after({ handed: [0, 2] }, picked), ' The tries picked an answer that 2 of them shared.');
  assert.strictEqual(after({ handed: [1], checker: 0 }, picked),
    ' The tries picked one of their answers to hand in. The checker would have picked another.');
  assert.strictEqual(after({ handed: [1, 2], checker: 0 }, picked),
    ' The tries picked an answer that 2 of them shared. The checker would have picked another.');
  assert.strictEqual(after({ handed: [1], checker: null }, picked), ' The tries picked one of their answers to hand in.');
});

test('pick: without a pick call, only tries that ended alike have something to say', () => {
  assert.strictEqual(after({ handed: [0, 1, 2] }), ' 3 tries ended with the same answer, so there was nothing to pick.');
  assert.strictEqual(after({ handed: [1], checker: 1 }), '');
  assert.strictEqual(after({ handed: [] }), '');
  assert.strictEqual(after({ handed: [] }, picked), '');
});

test('pick: said with every kind of ending, and never on its own', () => {
  const alike = ' 2 tries ended with the same answer, so there was nothing to pick.';
  assert.deepStrictEqual(ending({ outcome: 1, handed: [0, 1] }),
    [['wrong', `Three separate tries: handed in an answer. It failed the hidden check.${alike}`]]);
  assert.deepStrictEqual(ending({ outcome: 2, standing: 6, handed: [0, 1] }, [refused(60, 0)]),
    [['money', `Three separate tries: out of money at 6 of 13 steps.${alike}`]]);
  assert.deepStrictEqual(ending({ outcome: 3, handed: [0, 1] }, picked), []);
});

test('a time is rounded down, as on the clock', () => {
  assert.strictEqual(run(timeline({ outcome: 0, wall: 113.68 }))[0].text, 'Single agent: finished in 1:53 for $0.31.');
});

test('a lane without a run, and a run without events, say nothing and do not throw', () => {
  assert.deepStrictEqual(Race.captions([lane(null)], 13), []);
  assert.deepStrictEqual(Race.captions([lane(timeline({ wall: 0 }))], 13), []);
});

// What one lane says, as [key, time]. The race is 100 s, so captions are 8 s apart.
const said = (ev, over = {}, agents = team) => run(timeline({ agents, ev, ...over })).map((c) => [c.key, c.t]);

test('the plan at the start stays when what is higher can be said later', () => {
  assert.deepStrictEqual(said([call(0, 4, 0), check(6, 1, [[0, 2]])]), [['plan', 0], ['looks', 8]]);
});

test('a higher caption with no room in its window evicts a lower one', () => {
  // the step looks right only from 10 to 12 s
  assert.deepStrictEqual(said([call(9, 11, 0), check(10, 1, [[0, 2]]), check(12, 1, [[0, 1]])]), [['looks', 10]]);
});

test('a lower caption never evicts a higher one', () => {
  assert.deepStrictEqual(said([check(6, 1, [[0, 2]]), call(9, 12, 0)]), [['looks', 6]]);
});

test('caught: said within 8% of its event, or not at all', () => {
  const caught = [check(6, 1, [[1, 3]]), call(7, 8, 1, 1)];
  assert.deepStrictEqual(said([call(0, 1, 0), ...caught]), [['plan', 0], ['caught', 8]]);
  // the step looks right only from 9 to 11 s: looks is the higher of the two and takes the moment
  assert.deepStrictEqual(said([...caught, check(9, 2, [[0, 2]]), check(11, 2, [[0, 1]])]), [['looks', 9]]);
  const alike = lane(timeline({ agents: team, ev: caught }));
  assert.deepStrictEqual(Race.captions([alike, alike, alike], 13).map((c) => [c.lane, c.t]), [[0, 6], [1, 14]]);
});

test('looks: said only while the step still looks right in its scope', () => {
  const later = (...ev) => said([call(0, 1, 0), check(2, 1, [[0, 2]]), ...ev]).map(([key]) => key);
  assert.deepStrictEqual(later(), ['plan', 'looks']);
  assert.deepStrictEqual(later(check(7, 1, [[0, 1]])), ['looks']);             // the plan gives way: no room after it
  assert.deepStrictEqual(later(check(9, 1, [[0, 1]])), ['plan', 'looks']);
  assert.deepStrictEqual(later(['k', 7, 1, 1, false, true, [[0, 1]]]), ['plan', 'looks']);    // another scope
  // a failed check of the answer handed in breaks the step, whether or not it names it
  const boss = [...team, agent('root', 'ctx')];
  assert.deepStrictEqual(said([call(0, 1, 0), check(2, 1, [[0, 2]]), ['k', 7, 3, 0, true, false, []]], {}, boss)
    .map(([key]) => key), ['looks']);
});

test('parallel: said only while workers overlap, with the number at that moment', () => {
  const three = [...team, agent('root/r1-c', 'worker')];
  const overlap = (end) => [check(10, 1, [[5, 2]]), call(12, end, 1, 0), call(12, end, 2, 1), call(12, 17, 3, 2)];
  const shown = run(timeline({ agents: three, ev: overlap(30) })).find((c) => c.key === 'parallel');
  assert.deepStrictEqual([shown.t, shown.text], [18, 'Single agent: 2 workers are on different steps at once.']);
  assert.deepStrictEqual(said(overlap(18), {}, three), [['looks', 10]]);
  // workers who overlap again later do not count: the first stretch is over
  assert.deepStrictEqual(said([...overlap(18), call(40, 60, 1, 3), call(40, 60, 2, 4)], {}, three), [['looks', 10]]);
});

test('captions that find no room before the end are dropped', () => {
  assert.deepStrictEqual(said([call(95, 99, 0)], { outcome: 1 }), [['wrong', 100]]);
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
  assert.ok(captions.length > 4);
  captions.slice(1).forEach((c, i) => assert.ok(c.t - captions[i].t >= 8 - 1e-6, `${captions[i].t} then ${c.t}`));
  for (const c of captions) {
    assert.ok(c.t >= 0 && c.t <= 100);
    assert.doesNotMatch(c.text, /better|wins|beats|undefined|NaN|null/i);
  }
});

// Every race of the built data, when there is a build: each caption is still true when it is shown.
const built = path.join(__dirname, '../../build/viewer/data');

test('on the real races no caption is shown outside its window', { skip: !fs.existsSync(built) && 'no build/viewer' }, () => {
  require('../js/state.js');
  const data = {};
  const put = Race.put;
  Race.put = (key, value) => { data[key] = value; };
  for (const file of fs.readdirSync(built)) require(path.join(built, file));
  Race.put = put;
  const counts = {};
  for (const [key, shard] of Object.entries(data)) {
    if (key === 'index') continue;
    for (const [task, { nodes, runs }] of Object.entries(shard.tasks)) {
      const lanes = ['single', 'manager', 'best_of_3'].map((setup) => lane(runs[setup] ?? null, setup, setup));
      const end = Math.max(...lanes.map((l) => l.timeline?.wall ?? 0));
      const captions = Race.captions(lanes, nodes.length);
      captions.forEach((c, i) => {
        const where = `${key} task ${task}: ${c.key} at ${c.t}`;
        const { timeline: tl } = lanes[c.lane];
        counts[c.key] = (counts[c.key] ?? 0) + 1;
        if (i) assert.ok(c.t - captions[i - 1].t >= 0.08 * end - 1e-6, `too close, ${where}`);
        assert.ok(c.t <= end, where);
        const role = (e) => tl.agents[e[3]].role;
        const workers = (t) => new Set(tl.ev.filter((e) => e[0] === 'c' && role(e) === 'worker' && e[1] <= t && t < e[2])
          .map((e) => e[5][0]).filter((n) => n !== undefined)).size;
        const checks = (state) => tl.ev.filter((e) => e[0] === 'k' && !e[4] && e[6].some(([, s]) => s === state));
        if (c.key === 'plan') {
          const first = tl.ev.find((e) => e[0] === 'c' && role(e) === 'manager');
          assert.ok(first[1] <= c.t && c.t <= first[2], where);
        } else if (c.key === 'parallel') {
          const moments = tl.ev.filter((e) => e[0] === 'c').flatMap((e) => [e[1], e[2]]).sort((a, b) => a - b);
          const start = moments.find((t) => workers(t) >= 2);
          assert.ok(start <= c.t && [...moments.filter((t) => t >= start && t <= c.t), c.t].every((t) => workers(t) >= 2), where);
          assert.match(c.text, new RegExp(`: ${workers(c.t)} workers `), where);
        } else if (c.key === 'caught') {
          assert.ok(checks(3).some((e) => e[1] <= c.t && c.t <= e[1] + 0.08 * end + 1e-6), where);
        } else if (c.key === 'looks') {
          const first = checks(2)[0];
          const [node] = first[6].find(([, s]) => s === 2);
          assert.ok(first[1] <= c.t && Race.stateAt(tl, nodes.length, c.t).steps[first[3]][node] === 2, where);
        } else if (c.key === 'money') {
          assert.ok(tl.outcome === 2 && tl.ev.some((e) => e[0] === 'r' && e[1] <= c.t), where);
        } else {
          assert.ok(c.t >= tl.wall, where);
        }
        // the ending of the tries says what there is to say about the pick
        if (c.lane === 2 && ['money', 'wrong', 'done'].includes(c.key)) {
          const k = tl.handed.length;
          const has = k > 1 || k === 1 && tl.ev.some((e) => e[0] === 'c' && role(e) === 'picker');
          assert.strictEqual(/\. (The tries picked|\d tries ended)/.test(c.text), has, `${where}: ${c.text}`);
          if (has) counts.picks = (counts.picks ?? 0) + 1;
        }
      });
    }
  }
  assert.deepStrictEqual(Object.keys(counts).sort(),
    ['caught', 'done', 'looks', 'money', 'parallel', 'picks', 'plan', 'wrong']);
});
