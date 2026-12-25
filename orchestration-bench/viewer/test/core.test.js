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
    'data/index.js': () => Race.put('index', { name: 'x' }),
    'data/race-loose-0.50-13.js': () => Race.put('loose|0.50|13', { tasks: {} }),
  });
  const [a, b] = await Promise.all([Race.load('index'), Race.load('index')]);
  assert.equal(a, b);
  assert.deepEqual(await Race.load('index'), { name: 'x' });
  assert.deepEqual(await Race.load('loose|0.50|13'), { tasks: {} });
  assert.deepEqual(added, ['data/index.js', 'data/race-loose-0.50-13.js']);
});

test('a data file that does not load rejects, and is tried again next time', async () => {
  const added = page({});
  await assert.rejects(Race.load('tight|2.00|3'), /race-tight-2.00-3\.js/);
  await assert.rejects(Race.load('tight|2.00|3'));
  assert.equal(added.length, 2);
});

test('playback takes 30 to 40 seconds, longer for longer runs', () => {
  assert.equal(Race.clock(0), 30);
  assert.equal(Race.clock(625), 32.5);
  assert.equal(Race.clock(1e6), 40);
});
