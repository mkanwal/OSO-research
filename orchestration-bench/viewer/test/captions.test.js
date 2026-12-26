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

test('plan: the end of the manager\'s first call, and only a manager\'s', () => {
  const tl = timeline({ agents: team, ev: [call(3, 9, 0), call(30, 40, 0)] });
  assert.deepStrictEqual(only(tl, 'plan', 'Manager + workers'), [
    { t: 9, at: 9, lane: 0, key: 'plan', text: 'Manager + workers: the manager read the task and split it into pieces.' }]);
  assert.deepStrictEqual(only(timeline({ agents: solver, ev: [call(3, 9, 0)] }), 'plan'), []);
});

test('parallel: the first time workers are on different steps at once', () => {
  const tl = timeline({ agents: team, ev: [call(10, 30, 1, 0), call(12, 20, 2, 1), call(40, 50, 1, 2), call(40, 50, 2, 3)] });
  assert.deepStrictEqual(only(tl, 'parallel', 'Manager + workers'), [
    { t: 12, at: 12, lane: 0, key: 'parallel', text: 'Manager + workers: 2 workers were on different steps at once.' }]);
});

test('parallel: not for one worker after another, the same step, or solvers', () => {
  assert.deepStrictEqual(only(timeline({ agents: team, ev: [call(10, 20, 1, 0), call(20, 30, 2, 1)] }), 'parallel'), []);
  assert.deepStrictEqual(only(timeline({ agents: team, ev: [call(10, 30, 1, 0), call(12, 20, 2, 0)] }), 'parallel'), []);
  assert.deepStrictEqual(only(timeline({ agents: tries, ev: [call(10, 30, 0, 0), call(12, 20, 1, 1)] }), 'parallel'), []);
});

// Whether the events up to a `caught` caption's time make it true: a check had called a step wrong, and `at` is the
// start of a later call by the agent checked, or by one of its try on a step the check called wrong.
function assertCaught({ agents, ev }, { at }, where) {
  const until = ev.filter((e) => e[1] <= at);
  const follows = ([, t, agent, , , , changed], c) => c[0] === 'c' && c[1] >= t && (c[3] === agent
    || agents[c[3]].try === agents[agent].try && changed.some(([node, s]) => s === 3 && c[5].includes(node)));
  assert.ok(until.some((k) => k[0] === 'k' && !k[4] && k[6].some(([, s]) => s === 3)
    && until.some((c) => c[1] === at && follows(k, c))), `no follow-up call has started by ${at}, ${where}`);
}

test('caught: the first step a check calls wrong, with another call after it', () => {
  const tl = timeline({
    agents: solver,
    ev: [call(0, 5, 0, 0), check(6, 0, [[0, 3]]), call(6, 12, 0, 0), check(30, 0, [[1, 3]]), call(30, 40, 0, 1)],
  });
  assert.deepStrictEqual(only(tl, 'caught'), [
    { t: 6, at: 6, lane: 0, key: 'caught', text: 'Single agent: a check caught a wrong answer. It cost another call.' }]);
  assertCaught(tl, only(tl, 'caught')[0], 'hand-made');
});

test('caught: dated at the start of the call it cost, not at the check', () => {
  const tl = timeline({ agents: solver, ev: [call(0, 5, 0, 0), check(6, 0, [[0, 3]]), call(9, 12, 0, 0), call(20, 25, 0, 0)] });
  const [caption] = only(tl, 'caught');
  assert.deepStrictEqual([caption.at, caption.t], [9, 9]);
  assertCaught(tl, caption, 'hand-made');
});

test('caught: not for a right answer, the hidden check, or a wrong answer no call follows', () => {
  assert.deepStrictEqual(only(timeline({ agents: solver, ev: [call(0, 5, 0, 0), check(6, 0, [[0, 1]]), call(6, 12, 0, 1)] }), 'caught'), []);
  assert.deepStrictEqual(only(timeline({ agents: solver, ev: [call(0, 5, 0, 0), check(100, 0, [[0, 3]], true)] }), 'caught'), []);
  assert.deepStrictEqual(only(timeline({ agents: solver, ev: [call(0, 5, 0, 0), check(6, 0, [[0, 3]])] }), 'caught'), []);
});

test('caught: the call that follows may be another agent\'s, on the same step', () => {
  const ev = (step) => [call(10, 20, 1, 0), check(21, 1, [[0, 3]]), call(25, 30, 2, step)];
  const tl = timeline({ agents: team, ev: ev(0) });
  assert.deepStrictEqual(only(tl, 'caught').map((c) => [c.at, c.t]), [[25, 25]]);
  assertCaught(tl, only(tl, 'caught')[0], 'hand-made');
  assert.strictEqual(only(timeline({ agents: team, ev: ev(5) }), 'caught').length, 0);
});

test('looks: the first step that only looks right, not by the hidden check', () => {
  const tl = timeline({ agents: solver, ev: [call(0, 5, 0, 0), check(6, 0, [[0, 2]]), call(6, 12, 0, 1), check(40, 0, [[1, 2]])] });
  assert.deepStrictEqual(only(tl, 'looks'), [{
    t: 6, at: 6, lane: 0, key: 'looks',
    text: 'Single agent: an answer passed the checks the agent can see, but it was wrong. The agent could not tell.',
  }]);
  assert.deepStrictEqual(only(timeline({ agents: solver, ev: [check(6, 0, [[0, 1]]), check(100, 0, [[1, 2]], true)] }), 'looks'), []);
});

test('looks, where the checks mark no single step: only once the whole answer passed with a wrong step in it', () => {
  const passes = (t, changed) => ['k', t, 0, 0, false, true, changed];
  const looks = (...ev) => Race.captions([lane(timeline({ agents: solver, ev }))], 13, false).filter((c) => c.key === 'looks').map((c) => c.at);
  assert.deepStrictEqual(looks(check(6, 0, [[0, 2]]), check(40, 0, [[1, 1]])), []);                          // the whole answer failed each time
  assert.deepStrictEqual(looks(check(6, 0, [[0, 2]]), check(40, 0, [[1, 1]]), passes(60, [])), [60]);        // its wrong step is older than the check
  assert.deepStrictEqual(looks(check(6, 0, [[0, 2]]), passes(60, [[0, 1]])), []);                            // mended by then
  assert.deepStrictEqual(looks(check(6, 0, [[0, 2]]), ['k', 100, 0, 0, true, true, []]), []);                // the hidden check
  assert.deepStrictEqual(looks(['k', 6, 0, 1, false, false, [[0, 2]]], passes(60, [[0, 1]])), []);           // another try's
});

test('money: the last refusal of a lane that ran out of money', () => {
  const ev = [refused(50, 0), refused(60, 0), refused(70, 0, null)];
  assert.deepStrictEqual(only(timeline({ outcome: 2, standing: 6, agents: solver, ev }), 'money'), [
    { t: 60, at: 60, lane: 0, key: 'money', text: 'Single agent: ran out of money at 6 of 13 steps.' }]);
  assert.deepStrictEqual(only(timeline({ outcome: 0, agents: solver, ev }), 'money'), []);
  assert.deepStrictEqual(only(timeline({ outcome: 2, agents: solver, ev: [] }), 'money'), []);
});

test('wrong and done: at the end of the lane, by its outcome', () => {
  assert.deepStrictEqual(run(timeline({ outcome: 1 })), [
    { t: 100, at: 100, lane: 0, key: 'wrong', text: 'Single agent: handed in an answer. It failed the hidden check.' }]);
  assert.deepStrictEqual(run(timeline({ outcome: 0, wall: 134.62, spent: 0.3 })), [
    { t: 134.62, at: 134.62, lane: 0, key: 'done', text: 'Single agent: finished in 2:14 for $0.30.' }]);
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
    [['money', `Three separate tries: ran out of money at 6 of 13 steps.${alike}`]]);
  assert.deepStrictEqual(ending({ outcome: 3, handed: [0, 1] }, picked), []);
});

test('a time is rounded down, as on the clock', () => {
  assert.strictEqual(run(timeline({ outcome: 0, wall: 113.68 }))[0].text, 'Single agent: finished in 1:53 for $0.31.');
});

test('a lane without a run, and a run without events, say nothing and do not throw', () => {
  assert.deepStrictEqual(Race.captions([lane(null)], 13), []);
  assert.deepStrictEqual(Race.captions([lane(timeline({ wall: 0 }))], 13), []);
});

// What one lane says, as [key, time of its event, time shown]. The race is 100 s, so captions are 8 s apart.
const said = (ev, over = {}, agents = team) => run(timeline({ agents, ev, ...over })).map((c) => [c.key, c.at, c.t]);
const alike = (n, ev) => Race.captions(Array(n).fill(lane(timeline({ agents: team, ev }))), 13).map((c) => [c.lane, c.at, c.t]);
const caught = [check(6, 1, [[1, 3]]), call(6, 8, 1, 1)];

test('a moment caption waits for room, up to 8% of the race after its event', () => {
  assert.deepStrictEqual(said([call(0, 4, 0), check(6, 1, [[0, 2]])]), [['plan', 4, 4], ['looks', 6, 12]]);
  assert.deepStrictEqual(alike(3, caught), [[0, 6, 6], [1, 6, 14]]);        // the third finds no room by 14 s
});

// One lane for each list of events, and what they say together, as [key, time shown].
const together = (...lanes) => Race.captions(lanes.map((ev) => lane(timeline({ agents: team, ev }))), 13)
  .map((c) => [c.key, c.t]);
const looking = (t) => [check(t, 1, [[0, 2]])];
const planned = (t) => [call(t - 1, t, 0)];                              // the manager's first call ends at t
const working = (t) => [call(t, t + 1, 1, 0), call(t, t + 1, 2, 1)];     // two workers on two steps from t

test('a higher caption with no room evicts a lower one', () => {
  // the second looks would come up at 10 s, and the plan of 3 s may wait only until 11 s
  assert.deepStrictEqual(together(looking(2), looking(2), planned(3)), [['plan', 3]]);
  assert.deepStrictEqual(together(caught, caught, planned(7)), [['plan', 7]]);
  assert.deepStrictEqual(said([call(90, 95, 0)], { outcome: 1 }), [['wrong', 100, 100]]);
});

test('the order of priority: the plan and the workers before the moments of checks', () => {
  assert.deepStrictEqual(together(caught, looking(6), working(6), planned(6)), [['plan', 6], ['parallel', 14]]);
  assert.deepStrictEqual(together(caught, looking(6), working(6)), [['parallel', 6], ['looks', 14]]);
  assert.deepStrictEqual(together(caught, looking(6)), [['looks', 6], ['caught', 14]]);
});

test('a lower caption never evicts a higher one', () => {
  const lanes = [[check(6, 1, [[0, 2]])], [check(6, 1, [[0, 2]])], caught]
    .map((ev) => lane(timeline({ agents: team, ev })));
  assert.deepStrictEqual(Race.captions(lanes, 13).map((c) => [c.lane, c.key, c.t]), [[0, 'looks', 6], [1, 'looks', 14]]);
});

test('a later event leaves the record as it was: it says what had happened by then', () => {
  assert.deepStrictEqual(said([check(2, 1, [[0, 2]]), check(3, 1, [[0, 1]])]), [['looks', 2, 2]]);
  const three = [...team, agent('root/r1-c', 'worker')];
  const overlap = [check(10, 1, [[5, 2]]), call(12, 17, 1, 0), call(12, 17, 2, 1), call(12, 13, 3, 2)];
  const shown = run(timeline({ agents: three, ev: overlap })).find((c) => c.key === 'parallel');
  assert.deepStrictEqual([shown.at, shown.t, shown.text], [12, 18, 'Single agent: 3 workers were on different steps at once.']);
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

// Every race of the built data, when there is a build, and the sentences checked against the events up to their time.
const built = path.join(__dirname, '../../build/viewer/data/practice');

test('on the real races every caption is true of the events up to its time', { skip: !fs.existsSync(built) && 'no build/viewer' }, () => {
  require('../js/state.js');
  const data = {};
  const put = Race.put;
  Race.put = (key, value) => { data[key] = value; };
  for (const file of fs.readdirSync(built)) require(path.join(built, file));
  Race.put = put;
  const counts = {};
  for (const [key, shard] of Object.entries(data)) {
    if (key === 'practice|index') continue;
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
        const until = tl.ev.filter((e) => e[1] <= c.at);             // nothing later may be needed to make it true
        const workers = (t) => new Set(until.filter((e) => e[0] === 'c' && role(e) === 'worker' && e[1] <= t && t < e[2])
          .map((e) => e[5][0]).filter((n) => n !== undefined)).size;
        const checks = (state) => until.filter((e) => e[0] === 'k' && !e[4] && e[6].some(([, s]) => s === state));
        if (['plan', 'parallel', 'caught', 'looks'].includes(c.key)) {
          assert.ok(c.at <= c.t && c.t <= c.at + 0.08 * end + 1e-6, `shown too late or early, ${where}`);
        } else {
          assert.ok(c.at <= c.t, where);
        }
        if (c.key === 'plan') {
          const first = until.find((e) => e[0] === 'c' && role(e) === 'manager');
          assert.strictEqual(first[2], c.at, where);
        } else if (c.key === 'parallel') {
          assert.ok(workers(c.at) >= 2 && until.every((e) => e[1] === c.at || workers(e[1]) < 2), where);
          assert.match(c.text, new RegExp(`: ${workers(c.at)} workers were `), where);
        } else if (c.key === 'caught') {
          assertCaught(tl, c, where);
        } else if (c.key === 'looks') {
          const found = checks(2).find((e) => e[1] === c.at);
          const [node] = found[6].find(([, s]) => s === 2);
          // as that check left it: the hidden check at the end may fall in the same hundredth of a second
          const upTo = { ...tl, ev: tl.ev.slice(0, tl.ev.indexOf(found) + 1) };
          assert.strictEqual(Race.stateAt(upTo, nodes.length, c.at).steps[found[3]][node], 2, where);
        } else if (c.key === 'money') {
          assert.ok(tl.outcome === 2 && until.some((e) => e[0] === 'r' && e[1] === c.at), where);
        } else {
          assert.ok(c.at === tl.wall && tl.outcome === (c.key === 'done' ? 0 : 1), where);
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

test('an answer that passed and was handed in at the same moment: that it passed comes first', () => {
  const passed = (t) => ['k', t, 0, 0, false, true, [[0, 2]]];
  const short = (outcome, ...ev) => timeline({ agents: solver, wall: 50, outcome, ev });
  const keys = (tl, marked) => Race.captions([lane(tl), lane(timeline(), 'Other', 'other')], 13, marked).map((c) => [c.key, c.t, c.at]);
  for (const marked of [true, false]) {
    assert.deepStrictEqual(keys(short(1, passed(50)), marked), [['looks', 50, 50], ['wrong', 58, 50]]);
    assert.deepStrictEqual(keys(short(1, passed(30)), marked), [['looks', 30, 30], ['wrong', 50, 50]]);         // earlier: as before
  }
  // in the lane that ends the race there is no later moment, and how it ended keeps the one there is
  assert.deepStrictEqual(Race.captions([lane(timeline({ agents: solver, outcome: 1, ev: [passed(100)] }))], 13).map((c) => c.key), ['wrong']);
  // the end of another lane at that moment is no concern of it
  const two = Race.captions([lane(short(0)), lane(timeline({ agents: solver, ev: [passed(50)] }), 'B', 'b')], 13);
  assert.deepStrictEqual(two.map((c) => [c.lane, c.key]), [[0, 'done'], [1, 'looks']]);
});
