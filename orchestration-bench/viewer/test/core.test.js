const test = require('node:test');
const assert = require('node:assert');
const Race = require('../js/core.js');

// Stands in for the page: a script "loads" by running what its file would.
function page(files) {
  const added = [];
  globalThis.document = {
    createElement: () => ({ remove() {} }),
    head: {
      append(script) {
        added.push(script.src);
        queueMicrotask(() => {
          if (!files[script.src]) return script.onerror();
          files[script.src]();
          script.onload();
        });
      },
    },
  };
  return added;
}

test('load adds the data file once and then answers from the cache', async () => {
  const added = page({
    'data/sets.js': () => Race.put('sets', [{ id: 'x' }]),
    'data/x/index.js': () => Race.put('x|index', { name: 'x' }),
    'data/x/race-loose-0.50-13.js': () => Race.put('x|loose|0.50|13', { tasks: {} }),
    'data/x/texts-loose-0.50-13.js': () => Race.put('x|texts|loose|0.50|13', { a1: 'def f' }),
  });
  assert.deepEqual(await Race.load('sets'), [{ id: 'x' }]);
  const [a, b] = await Promise.all([Race.load('x|index'), Race.load('x|index')]);
  assert.equal(a, b);
  assert.deepEqual(await Race.load('x|index'), { name: 'x' });
  assert.deepEqual(await Race.load('x|loose|0.50|13'), { tasks: {} });
  assert.deepEqual(await Race.load('x|texts|loose|0.50|13'), { a1: 'def f' });
  assert.deepEqual(added, ['data/sets.js', 'data/x/index.js', 'data/x/race-loose-0.50-13.js', 'data/x/texts-loose-0.50-13.js']);
});

test('a data file that does not load rejects, and is tried again next time', async () => {
  const added = page({});
  await assert.rejects(Race.load('world-x|tight|2.00|3'), /world-x\/race-tight-2.00-3\.js/);
  await assert.rejects(Race.load('world-x|tight|2.00|3'));
  assert.equal(added.length, 2);
});

test('playback takes 30 to 40 seconds, longer for longer runs', () => {
  assert.equal(Race.clock(0), 30);
  assert.equal(Race.clock(625), 32.5);
  assert.equal(Race.clock(1e6), 40);
});

test('a word with a capital letter', () => {
  assert.deepEqual(['loose', 'a b', ''].map(Race.capital), ['Loose', 'A b', '']);
});

test('the sets under their headings, in the order of the data; a heading without sets is left out', () => {
  const sets = [{ id: 'a', group: 'runs' }, { id: 'w', group: 'worlds' }, { id: 'b', group: 'runs' }];
  assert.deepEqual(Race.grouped(sets), [
    { title: 'Recorded runs', sets: [sets[0], sets[2]] }, { title: 'Practice worlds', sets: [sets[1]] }]);
  assert.deepEqual(Race.grouped([sets[0]]).map((g) => g.title), ['Recorded runs']);
});
