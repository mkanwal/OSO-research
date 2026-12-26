const test = require('node:test');
const assert = require('node:assert');
const Race = require('../js/core.js');
require('../js/state.js');
require('../js/draw.js');
require('../js/texts.js');

const { texts } = Race;
const LIST = [[10, 'a'], [20, 'b'], [30, 'a']];

test('the version standing at a time: before the first, at a change, between two, after the last', () => {
  assert.equal(texts.at(LIST, 0), null);
  assert.equal(texts.at(LIST, 9.99), null);
  assert.deepEqual(texts.at(LIST, 10), { key: 'a', count: 1 });
  assert.deepEqual(texts.at(LIST, 19.99), { key: 'a', count: 1 });
  assert.deepEqual(texts.at(LIST, 20), { key: 'b', count: 2 });
  assert.deepEqual(texts.at(LIST, 25), { key: 'b', count: 2 });
  assert.deepEqual(texts.at(LIST, 1e9), { key: 'a', count: 3 });
  assert.equal(texts.at([], 1e9), null);
});

test('of two versions with the same time the last holds', () => {
  assert.deepEqual(texts.at([[10, 'a'], [10, 'b']], 10), { key: 'b', count: 2 });
});

test("what stands in the text's place: nothing handed in needs no file, and a text without its file is on its way or failed", () => {
  const some = { key: 'a', count: 1 };
  for (const loaded of [false, true]) for (const failed of [false, true]) assert.equal(texts.stands(null, loaded, failed), 'none');
  assert.equal(texts.stands(some, false, false), 'loading');
  assert.equal(texts.stands(some, false, true), 'failed');
  assert.equal(texts.stands(some, true, false), 'text');
  assert.equal(texts.stands(some, true, true), 'text');         // it came after all
});

test('the version is said by its number alone', () => {
  assert.equal(texts.numbered(null), '');
  assert.equal(texts.numbered({ key: 'a', count: 3 }), 'Version 3');
});

const key = (name) => Race.marks.find((m) => m.name === name);

test("each state is said in the key's words", () => {
  assert.equal(texts.words(1, true), 'a step that is right');
  assert.ok(key("Disc in the team's colour").words.startsWith(texts.words(1, true)));
  assert.equal(texts.words(2, true), key('Disc with a thin red ring').words);
  assert.equal(texts.words(2, false), key('Disc with a thin red ring').unmarked);
  assert.equal(texts.words(5, true), key("Half disc in the team's colour").words);
  // the key has one line for both kinds of check; of one text it is known which it was
  assert.equal(key('Red cross on a step').words, 'wrong, caught by a check or the final check');
  assert.equal(texts.words(3, true), 'wrong, caught by a check');
  assert.equal(texts.words(4, true), 'wrong, caught by the final check');
});

test('a wrong version is never called right, nor a right one wrong', () => {
  for (const marked of [true, false]) {
    for (const s of [2, 3, 4]) assert.match(texts.words(s, marked), /wrong/);
    assert.doesNotMatch(texts.words(1, marked), /wrong/);
    assert.match(texts.words(5, marked), /^right by itself, but a step it builds on/);
  }
});

test('beside the words stands the mark that the map has for that state', () => {
  assert.deepEqual([0, 1, 2, 3, 4, 5].map((s) => texts.mark(s).name), ['Dim ring', "Disc in the team's colour", 'Disc with a thin red ring',
    'Dim ring', 'Red cross on a step', "Half disc in the team's colour"]);
});

const at = (props) => ({ over: false, picked: [], checker: null, agents: [], ...props });
const worker = (from, to, t = null) => ({ role: 'worker', try: t, from, to });

test('the step a lane is at: where its agent is, the first of several workers, the last step at the end', () => {
  const none = [[], [], [], []];
  assert.equal(texts.current(none, at({ agents: [worker(1, 2)] }), 5, 0), 2);
  assert.equal(texts.current(none, at({ agents: [worker(1, null)] }), 5, 0), 1);
  assert.equal(texts.current(none, at({ agents: [worker(null, 3), worker(null, 1)] }), 5, 0), 1);
  assert.equal(texts.current(none, at({ over: true, agents: [worker(1, 2)] }), 5, 0), 3);
});

test('with no agent on a step: the one handed in last, else the first', () => {
  const lists = [[[1, 'a'], [8, 'd']], [[4, 'b']], [[9, 'c']], []];
  const planning = at({ agents: [{ role: 'manager', try: null, from: null, to: null }] });
  assert.equal(texts.current(lists, planning, 5, 0), 1);
  assert.equal(texts.current(lists, planning, 8.5, 0), 0);
  assert.equal(texts.current(lists, planning, 0, 0), 0);
});

test('of three tries only the agents of the one shown count', () => {
  const s = at({ agents: [worker(null, 2, 0), worker(null, 1, 1)] });
  assert.equal(texts.current([[], [], []], s, 5, 1), 1);
  assert.equal(texts.current([[], [], []], s, 5, 2), 0);
});

test('the try to open on: the one handed in, the one outlined, else the first', () => {
  assert.equal(texts.firstTry(at({ picked: [2], checker: 1 })), 2);
  assert.equal(texts.firstTry(at({ checker: 1 })), 1);
  assert.equal(texts.firstTry(at({})), 0);
});

test('a tap finds the nearest step within reach, in its try, and none further off', () => {
  const layout = { copies: [{ points: [{ x: 10, y: 10 }, { x: 40, y: 10 }] }, { points: [{ x: 10, y: 40 }, { x: 40, y: 40 }] }] };
  assert.deepEqual(texts.hit(layout, 12, 9), { scope: 0, step: 0 });
  assert.deepEqual(texts.hit(layout, 28, 12), { scope: 0, step: 1 });
  assert.deepEqual(texts.hit(layout, 41, 60), { scope: 1, step: 1 });
  assert.equal(texts.hit(layout, 41, 64), null);
  assert.equal(texts.hit(null, 10, 10), null);
});
