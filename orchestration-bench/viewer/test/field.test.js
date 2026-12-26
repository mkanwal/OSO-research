const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const Race = require('../js/core.js');
require('../js/field.js');

const IDS = ['single', 'manager', 'manager_cheap_workers', 'best_of_3'];
const half = (steps, lo, hi, state, middle = true) => ({ steps, lo, hi, state, middle });

// Two setups on three levels: 2 of 5, 0 of 1 and 40 of 40 runs finished, then 1 of 40, 3 of 3 and 5 of 7.
function small(halves = [half(4.26, 3.04, 5.96, 'on'), null]) {
  const cells = [[[2, 5], [0, 1], [40, 40]], [[1, 40], [3, 3], [5, 7]]];
  const runs = [];
  cells.forEach((levels, s) => levels.forEach(([wins, n], level) => {
    for (let task = 0; task < n; task++) runs.push([s, 0, 0, level, task, task < wins ? 0 : 1 + (task % 2), 3, 0.1, 60]);
  }));
  runs.push([0, 1, 0, 0, 0, 0, 3, 0.1, 60], [0, 0, 1, 0, 0, 0, 3, 0.1, 60]);              // another kind, another budget
  const setups = {};
  ['a', 'b'].forEach((id, s) => { setups[id] = { wins: cells[s].map((c) => c[0]), runs: cells[s].map((c) => c[1]), half: halves[s] }; });
  return {
    setups: [{ id: 'a', kind: 'single' }, { id: 'b', kind: 'manager' }], levels: [3, 6, 40], kinds: ['loose', 'tight'],
    budgets: ['0.50', '2.00'], runs, races: {}, scores: { 'loose|0.50': { setups, verdicts: { b: 'beats neither; as stored' }, notes: { a: [], b: ['one thing', 'another'] } } },
  };
}

const INDEX = path.join(__dirname, '../../build/viewer/data/practice/index.js');
function real() {
  if (!fs.existsSync(INDEX)) return null;
  vm.runInThisContext(fs.readFileSync(INDEX, 'utf8'));
  return Race.get('practice|index');
}
const choices = (index) => index.kinds.flatMap((k) => index.budgets.map((b) => [k, b]));

function closest(lights) {
  let least = Infinity;
  lights.forEach((a, i) => lights.slice(i + 1).forEach((b) => { least = Math.min(least, Math.hypot(a.x - b.x, a.y - b.y)); }));
  return least;
}

test('one light for each run of that kind, budget and setup, and no other', () => {
  const index = small();
  const all = Race.fieldLayout(index, 'loose', '0.50', ['a', 'b'], 700, 300);
  assert.equal(all.lights.length, 96);
  assert.deepEqual(all.counts, [[5, 1, 40], [40, 3, 7]]);
  for (const l of all.lights) {
    const r = index.runs[l.run];
    assert.deepEqual([r[0], r[1], r[2], r[3], r[5]], [['a', 'b'].indexOf(l.setup), 0, 0, l.level, l.outcome]);
  }
  const one = Race.fieldLayout(index, 'loose', '0.50', ['b'], 700, 300);
  assert.equal(one.lights.length, 50);
  assert.ok(one.lights.every((l) => l.setup === 'b'));
});

test('lights keep clear of one another and stay inside, on a narrow and a wide field', () => {
  const index = real();
  for (const width of [360, 1100]) {
    const cases = [[small(), 'loose', '0.50', ['a', 'b']]];
    if (index) cases.push(...choices(index).map(([k, b]) => [index, k, b, IDS]));
    for (const [from, kind, budget, setups] of cases) {
      const { lights } = Race.fieldLayout(from, kind, budget, setups, width, 400);
      assert.ok(closest(lights) >= 5, `${width} px, ${kind} ${budget}: ${closest(lights)}`);
      assert.ok(lights.every((l) => l.x > 2 && l.x < width - 2 && l.y > 2 && l.y < 398));
    }
  }
});

test('the line is at the share finished, over the finished lights and under the others', () => {
  const f = Race.fieldLayout(small(), 'loose', '0.50', ['a', 'b'], 700, 300);
  assert.deepEqual(f.lines.map((l) => l.setup), ['a', 'b']);
  assert.deepEqual(f.lines[0].points.map((p) => [p.share, p.n]), [[2 / 5, 5], [0, 1], [1, 40]]);
  assert.deepEqual(f.lines[1].points.map((p) => [p.share, p.n]), [[1 / 40, 40], [1, 3], [5 / 7, 7]]);
  for (const line of f.lines) {
    line.points.forEach((p, level) => {
      for (const l of f.lights.filter((x) => x.setup === line.setup && x.level === level)) {
        assert.ok(l.outcome === 0 ? l.y >= p.y + 4 : l.y <= p.y - 4, `${line.setup} ${level}`);
        assert.ok(Math.abs(l.x - p.x) <= f.cell / 2);
      }
    });
    const by = [...line.points].sort((a, b) => a.share - b.share);
    const slope = (by[2].y - by[0].y) / (by[2].share - by[0].share);
    assert.ok(slope < 0 && Math.abs(by[0].y + slope * (by[1].share - by[0].share) - by[1].y) < 1e-6);      // one even scale
  }
});

test('shares and counts are those of the scoring', () => {
  const index = real();
  if (!index) return;
  for (const [kind, budget] of choices(index)) {
    const f = Race.fieldLayout(index, kind, budget, IDS, 700, 400), cell = index.scores[`${kind}|${budget}`];
    IDS.forEach((id, i) => {
      assert.deepEqual(f.counts[i], cell.setups[id].runs);
      assert.deepEqual(f.lines[i].points.map((p) => p.share), cell.setups[id].wins.map((w, k) => w / cell.setups[id].runs[k]));
      index.levels.forEach((_, k) => {
        const here = f.lights.filter((l) => l.setup === id && l.level === k);
        assert.equal(here.length, cell.setups[id].runs[k]);
        assert.equal(here.filter((l) => l.outcome === 0).length, cell.setups[id].wins[k]);
      });
    });
    assert.deepEqual(f.verdicts, IDS.map((id) => cell.verdicts[id] ?? null));
  }
});

test('how the runs of each setup and level ended, counted from the runs', () => {
  const index = small();
  index.runs.find((r) => r[0] === 1 && r[3] === 2 && r[5] === 1)[5] = 3;      // one that ended another way
  const f = Race.fieldLayout(index, 'loose', '0.50', ['a', 'b'], 700, 300);
  assert.deepEqual(f.endings, [[[2, 2, 1, 0], [0, 1, 0, 0], [40, 0, 0, 0]], [[1, 19, 20, 0], [3, 0, 0, 0], [5, 0, 1, 1]]]);
  const all = real();
  if (!all) return;
  for (const [kind, budget] of choices(all)) {
    const { endings } = Race.fieldLayout(all, kind, budget, IDS, 700, 400), cell = all.scores[`${kind}|${budget}`];
    IDS.forEach((id, i) => {
      assert.deepEqual(endings[i].map((e) => e[0]), cell.setups[id].wins);
      assert.deepEqual(endings[i].map((e) => e.reduce((a, b) => a + b)), cell.setups[id].runs);
    });
  }
});

test('the score in words: on the ladder, off it, or none', () => {
  const texts = (...halves) => Race.fieldLayout(small(halves), 'loose', '0.50', ['a', 'b'], 700, 300).scores.map((s) => s.text);
  assert.deepEqual(texts(half(16.2596, 10.028, 25.452, 'on'), null), ['16.3 (10.0 to 25.5)', 'no score']);
  assert.deepEqual(texts(half(0, 0, 4, 'below'), half(80, 30, 90, 'above')), ['below 3 (below 3 to 4.0)', 'above 40 (30.0 to above 40)']);
  assert.deepEqual(texts(half(0, 0, 0, 'below'), half(50, 45, 60, 'above')), ['below 3', 'above 40']);       // as the report: once
  // An end of the range off the ladder has no number: the scoring writes 0 there for "never finishes half".
  assert.deepEqual(texts(half(5.33, 0, 8.28, 'on'), half(30, 9, 61, 'on')), ['5.3 (below 3 to 8.3)', '30.0 (9.0 to above 40)']);
});

test('where the scoring gives no middle, only the range is shown, in words and as a mark', () => {
  const wide = (steps, lo, hi, state) => Race.fieldLayout(small([half(steps, lo, hi, state, false), null]), 'loose', '0.50', ['a', 'b'], 700, 300).scores[0];
  assert.equal(wide(16.2596, 10.028, 25.452, 'on').text, '10.0 to 25.5');
  assert.equal(wide(5.33, 0, 8.28, 'on').text, 'below 3 to 8.3');
  assert.equal(wide(50, 9, 61, 'above').text, '9.0 to above 40');
  assert.equal(wide(0, 0, 0, 'below').text, 'below 3');
  const s = wide(16.2596, 10.028, 25.452, 'on');
  assert.equal(s.x, null);
  assert.ok(s.from < s.to);
});

test('every score of the export says whether it has a middle, and the page follows it', () => {
  const index = real();
  if (!index) return;
  for (const [kind, budget] of choices(index)) {
    for (const s of Race.fieldLayout(index, kind, budget, IDS, 700, 400).scores) {
      const { middle } = index.scores[`${kind}|${budget}`].setups[s.setup].half;
      assert.equal(typeof middle, 'boolean');
      assert.equal(s.x !== null, middle);
      assert.equal(s.text.includes('('), middle);
    }
  }
});

test('a score lies on the axis of the levels, and never off it', () => {
  const at = (h) => Race.fieldLayout(small([h, null]), 'loose', '0.50', ['a', 'b'], 700, 300);
  const f = at(half(6, 3, 40, 'on')), [a, b, c] = f.lines[0].points.map((p) => p.x);
  assert.deepEqual([f.scores[0].x, f.scores[0].from, f.scores[0].to].map(Math.round), [b, a, c].map(Math.round));
  assert.deepEqual([f.scores[0].openLeft, f.scores[0].openRight], [false, false]);
  const mid = at(half(Math.sqrt(18), 3, 6, 'on')).scores[0];
  assert.ok(Math.abs(mid.x - (a + b) / 2) < 1e-6);                             // even steps are even ratios
  const off = at(half(5, 0, 70, 'on')).scores[0];
  assert.ok(off.from >= 0 && off.from < a && off.to > c && off.to <= 700 && off.openLeft && off.openRight);
  for (const h of [half(0, 0, 4, 'below'), half(90, 20, 95, 'above')]) assert.equal(at(h).scores[0].x, null);
  assert.deepEqual([f.scores[1].x, f.scores[1].from, f.scores[1].to], [null, null, null]);
});

test('a kind and budget without scores or runs gives an empty field', () => {
  const f = Race.fieldLayout(small(), 'tight', '2.00', ['a', 'b'], 700, 300);
  assert.equal(f.lights.length, 0);
  assert.deepEqual(f.counts, [[0, 0, 0], [0, 0, 0]]);
  assert.deepEqual(f.lines.map((l) => l.points.length), [0, 0]);
  assert.deepEqual(f.scores.map((s) => s.text), ['no score', 'no score']);
  assert.deepEqual(f.verdicts, [null, null]);
  assert.deepEqual(f.notes, ['', '']);
});

test("the scoring's notes on a setup are one sentence, or none", () => {
  const { notes, verdicts } = Race.fieldLayout(small(), 'loose', '0.50', ['a', 'b'], 700, 300);
  assert.deepEqual(notes, ['', "The scoring's note: one thing; another."]);
  assert.deepEqual(verdicts, [null, 'beats neither; as stored']);
});

test('a tap takes the nearest light', () => {
  const lights = [{ x: 10, y: 10 }, { x: 30, y: 10 }, { x: 30, y: 40 }];
  assert.equal(Race.nearestLight(lights, 22, 12), 1);
  assert.equal(Race.nearestLight(lights, 500, 500), 2);
  assert.equal(Race.nearestLight([], 1, 1), -1);
});

test('arrow keys go the way they point, and reach every light', () => {
  const index = real();
  const cases = [[small(), 'loose', '0.50', ['a', 'b'], 700]];
  if (index) for (const width of [670, 700]) cases.push(...choices(index).map(([k, b]) => [index, k, b, IDS, width]));
  for (const [from, kind, budget, setups, width] of cases) {
    const { lights } = Race.fieldLayout(from, kind, budget, setups, width, 400);
    const seen = new Set([0]), queue = [0];
    while (queue.length) {
      const i = queue.pop(), a = lights[i];
      for (const [key, dx, dy] of [['ArrowLeft', -1, 0], ['ArrowRight', 1, 0], ['ArrowUp', 0, -1], ['ArrowDown', 0, 1]]) {
        const j = Race.stepLight(lights, i, key), b = lights[j];
        assert.ok(j === i || (b.x - a.x) * dx + (b.y - a.y) * dy > 0, key);
        if (!seen.has(j)) { seen.add(j); queue.push(j); }
      }
    }
    assert.equal(seen.size, lights.length, `${kind} ${budget} ${width}`);
  }
});

test('a run in words', () => {
  const index = small();
  index.runs[0] = [0, 0, 0, 2, 4, 1, 3, 0.3456, 265.9];
  assert.equal(Race.runWords(index, 0, 'Single agent', ['Finished', 'Handed in a wrong answer', 'Out of money']),
    'Single agent, 40 steps, task 5: Handed in a wrong answer, $0.35, 4:25');
});

// Setups a, b, c ... on eight levels, 45 runs at one level of each and 5 to 15 at the others, as the worlds have them.
function many(n) {
  const levels = [3, 4, 6, 9, 13, 19, 28, 40], runs = [], setups = {}, ids = ['a', 'b', 'c', 'd', 'e'].slice(0, n);
  ids.forEach((id, s) => {
    const of = levels.map((_, i) => (i === 3 + (s % 4) ? 45 : 5 + 5 * ((i + s) % 3))), wins = of.map((x, i) => Math.round(x * (1 - i / 7)));
    of.forEach((x, level) => { for (let task = 0; task < x; task++) runs.push([s, 0, 0, level, task, task < wins[level] ? 0 : 1 + (task % 2), 3, 0.1, 60]); });
    setups[id] = { wins, runs: of, half: half(10, 5, 20, 'on') };
  });
  return { ids, index: { setups: ids.map((id) => ({ id, kind: 'manager' })), levels, kinds: ['loose'], budgets: ['1.00'], runs, races: {},
    scores: { 'loose|1.00': { setups, verdicts: {}, notes: {} } } } };
}

test('three and five setups: every run has a place in its own row, and no two lights overlap', () => {
  for (const n of [3, 5]) {
    const { ids, index } = many(n);
    for (const [width, rowH, room] of [[706, 134, { head: 27, foot: 21, left: 50 }], [858, 85, { head: 6, foot: 21, left: 214 }]]) {      // the least room on the phone and beside the key
      const f = Race.fieldLayout(index, 'loose', '1.00', ids, width, rowH * n, room);
      assert.deepEqual([...new Set(f.lights.map((l) => l.run))].sort((a, b) => a - b), index.runs.map((_, i) => i));
      assert.deepEqual([f.rows.length, f.scores.length, f.lines.length], [n, n, n]);
      assert.ok(closest(f.lights) >= 5, `${n} setups, ${width} px: ${closest(f.lights)}`);
      for (const l of f.lights) {
        const row = f.rows[ids.indexOf(l.setup)];
        assert.ok(l.x > room.left && l.x < width && l.y > row.top && l.y < row.bottom, `${n} setups, ${width} px: ${l.setup} ${l.x} ${l.y}`);
      }
      f.rows.slice(1).forEach((row, i) => assert.ok(row.top > f.rows[i].bottom));
    }
  }
});

test("the checker's pick is a second text of a best-of setup, by the same rules, and nothing else", () => {
  const index = small();
  const of = (value) => {
    index.scores['loose|0.50'].setups.b.ceiling = value;
    const f = Race.fieldLayout(index, 'loose', '0.50', ['a', 'b'], 700, 300);
    assert.equal(f.lights.length, 96);
    assert.deepEqual([f.rows.length, f.lines.length, f.scores.length, f.scores[0].ceiling], [2, 2, 2, null]);
    return f.scores[1].ceiling;
  };
  assert.equal(of(undefined), null);
  assert.equal(of({ wins: [], runs: [], half: null }), 'no score');
  assert.equal(of({ half: half(16.83, 14.91, 18.66, 'on') }), '16.8 (14.9 to 18.7)');
  assert.equal(of({ half: half(29.1, 15.29, 67.25, 'on', false) }), '15.3 to above 40');
  assert.equal(of({ half: half(5.87, 0, 18.06, 'on', false) }), 'below 3 to 18.1');
});

test('what we set up stands beside the scores where the scoring does not compare the two', () => {
  const index = small([half(4.26, 3.04, 5.96, 'on'), half(5, 0, 20, 'on', false)]);
  index.setups.push({ id: 'c', kind: 'best_of' });
  index.scores['loose|0.50'].setups.c = { wins: [1, 1, 1], runs: [5, 5, 5], half: half(6, 4, 8, 'on'), ceiling: { half: half(30, 9, 61, 'on') } };
  const f = Race.fieldLayout(index, 'loose', '0.50', ['a', 'b', 'c'], 700, 300), side = (setup, ceiling = false) => ({ setup, ceiling });
  const pair = (a, b, compared) => ({ a, b, relation: '>', compared });
  const said = Race.setUp({ planted: ['one', 'two', 'three', 'four'], pairs: [pair(side('b'), side('a'), true), pair(side('a'), side('b'), true), pair(side('c'), side('a'), false), pair(side('c', true), side('c'), false)] }, f);
  assert.deepEqual(said, [
    { sentence: 'one', compared: true, scores: null, short: null },                  // b has a verdict, against a and c
    { sentence: 'two', compared: true, scores: null, short: null },
    { sentence: 'three', compared: false, short: null, scores: [{ ...side('c'), text: '6.0 (4.0 to 8.0)' }, { ...side('a'), text: '4.3 (3.0 to 6.0)' }] },
    { sentence: 'four', compared: false, short: null, scores: [{ ...side('c', true), text: '30.0 (9.0 to above 40)' }, { ...side('c'), text: '6.0 (4.0 to 8.0)' }] },
  ]);
  // the data says what was compared, whichever of the two has a verdict
  index.scores['loose|0.50'].verdicts.c = 'as stored';
  const g = Race.fieldLayout(index, 'loose', '0.50', ['a', 'b', 'c'], 700, 300);
  assert.deepEqual(Race.setUp({ planted: ['x', 'y'], pairs: [pair(side('b'), side('a'), false), pair(side('b'), side('c'), true)] }, g).map((x) => [x.compared, x.scores !== null]), [[false, true], [true, false]]);
});

test('a sentence about short tasks has the counts of its data, not the scores, which are task lengths', () => {
  const index = small([half(4.26, 3.04, 5.96, 'on'), half(5, 0, 20, 'on', false)]);
  index.setups.push({ id: 'c', kind: 'best_of' });
  index.scores['loose|0.50'].setups.c = { wins: [1, 1, 1], runs: [5, 5, 5], half: half(6, 4, 8, 'on') };
  const f = Race.fieldLayout(index, 'loose', '0.50', ['a', 'b', 'c'], 700, 300), side = (setup, ceiling = false) => ({ setup, ceiling });
  const short = { steps: [3, 5, 8], a: { wins: 7, runs: 9 }, b: { wins: 2, runs: 11 } };
  const [one, two] = Race.setUp({ planted: ['x', 'y'], pairs: [{ a: side('c'), b: side('a'), relation: '> on short tasks', compared: false, short }, { a: side('b'), b: side('a'), relation: '> on short tasks', compared: true, short }] }, f);
  assert.deepEqual(one, { sentence: 'x', compared: false, scores: null, short: { steps: '3, 5 and 8', counts: [{ setup: 'c', wins: 7, runs: 9 }, { setup: 'a', wins: 2, runs: 11 }] } });
  assert.equal(two.compared, true);                     // so the page does not say that the scoring makes no comparison
  // the pick of a setup whose ceiling was not measured
  const [pick] = Race.setUp({ planted: ['z'], pairs: [{ a: side('c', true), b: side('c'), relation: '>', compared: false }] }, f);
  assert.equal(pick.scores[0].text, 'no score');
});

test('whether the tasks are sound is told in the words of the data, and not at all where it has none', () => {
  const index = small(), said = () => Race.fieldLayout(index, 'loose', '0.50', ['a', 'b'], 700, 300).tasks;
  assert.equal(said(), null);
  index.scores['loose|0.50'].tasks = { state: 'one state', why: 'do not trust: as stored (twice)' };
  assert.equal(said(), 'one state: do not trust: as stored (twice).');
  assert.equal(Race.fieldLayout(index, 'tight', '0.50', ['a', 'b'], 700, 300).tasks, null);
});

test('that line is a warning by the flag of the data alone, never by its words', () => {
  const index = small(), warns = () => Race.fieldLayout(index, 'loose', '0.50', ['a', 'b'], 700, 300).warns;
  assert.equal(warns(), false);
  index.scores['loose|0.50'].tasks = { state: 'does not fall', why: 'do not trust', warn: false };
  assert.equal(warns(), false);
  index.scores['loose|0.50'].tasks = { state: 'falls', why: 'as it should', warn: true };
  assert.equal(warns(), true);
});

test('the number of runs of a level is told as the runs have it', () => {
  const of = (runs) => ({ setups: ['a', 'b'], kinds: ['loose'], budgets: ['1'], levels: [3, 4], runs });
  const even = [[0, 0, 0, 0], [0, 0, 0, 1], [1, 0, 0, 0], [1, 0, 0, 1]];
  assert.equal(Race.spread(of(even)), 'Every level has 1 run of each setup.');
  assert.equal(Race.spread(of([...even, ...even])), 'Every level has 2 runs of each setup.');
  assert.equal(Race.spread(of([...even, even[0]])), 'Levels have different numbers of runs.');
  assert.equal(Race.spread(of(even.slice(1))), 'Levels have different numbers of runs.');
});
