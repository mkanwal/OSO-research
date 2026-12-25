const test = require('node:test');
const assert = require('node:assert');
const Race = require('../js/core.js');
require('../js/layout.js');
require('../js/draw.js');
const { realTask } = require('./fixture.js');

const chain = (n) => Array.from({ length: n }, (_, i) => [`n${i}`, i ? [`n${i - 1}`] : []]);

// Layers of the given sizes; each step builds on one or two of the layer before.
function layered(sizes) {
  const out = [];
  let before = [];
  for (const size of sizes) {
    const layer = Array.from({ length: size }, (_, i) => `n${out.length + i}`);
    layer.forEach((name, i) => out.push([name, before.filter((_, j) => j % size === i || j === i)]));
    before = layer;
  }
  return out;
}

// The shapes of the recorded loose tasks, and the chains of the tight ones.
const WIDE = [[2, 1], [3, 1], [3, 2, 1], [6, 2, 1], [9, 3, 1], [10, 5, 3, 1], [15, 9, 3, 1], [27, 9, 3, 1]];
const SHAPES = [
  ...[1, 3, 4, 6, 9, 13, 19, 28, 40].map((n) => [`chain of ${n}`, chain(n)]),
  ...WIDE.map((sizes) => [`layers ${sizes}`, layered(sizes)]),
  ['40 steps with no links', layered([40])],
];
const SIZES = [[360, 120], [390, 90], [1100, 120], [1100, 200]];

function check(nodes, width, height, label) {
  const { points, rows, minGap } = Race.layoutMap(nodes, width, height);
  assert.equal(points.length, nodes.length, label);
  let nearest = Infinity;
  points.forEach((p, i) => {
    assert.ok(p.x >= 8 && p.x <= width - 8 && p.y >= 8 && p.y <= height - 8, `${label}: step ${i} outside`);
    for (const q of points.slice(0, i)) nearest = Math.min(nearest, Math.hypot(p.x - q.x, p.y - q.y));
  });
  assert.ok(nearest >= 14, `${label}: steps ${nearest} apart`);
  assert.equal(minGap, nearest, label);
  assert.ok(rows >= 1, label);
}

test('layout: 3 to 40 steps, chain and wide, at 360 and 1100 px: inside the box, pairwise distance >= 14', () => {
  for (const [name, nodes] of SHAPES) {
    for (const [w, h] of SIZES) check(nodes, w, h, `${name} at ${w}x${h}`);
  }
});

test('layout: a dependency is never drawn to the right of its dependant on the same row', () => {
  for (const [name, nodes] of SHAPES) {
    for (const [w, h] of SIZES) {
      const { points, rows } = Race.layoutMap(nodes, w, h);
      const index = new Map(nodes.map(([n], i) => [n, i]));
      nodes.forEach(([, deps], i) => {
        for (const d of deps) {
          const from = points[index.get(d)];
          if (rows === 1 || from.y === points[i].y) assert.ok(from.x < points[i].x, `${name} at ${w}x${h}: ${d} before ${i}`);
        }
      });
    }
  }
});

test('layout: a chain that fits is one row; a longer one wraps, at least 22 px between steps', () => {
  const short = Race.layoutMap(chain(13), 1100, 120);
  assert.equal(short.rows, 1);
  assert.equal(new Set(short.points.map((p) => p.y)).size, 1);
  const long = Race.layoutMap(chain(40), 360, 120);
  assert.ok(long.rows > 1);
  assert.equal(new Set(long.points.map((p) => p.y)).size, long.rows);
  assert.ok(long.minGap >= 22);
});

test('layout: depth goes left to right by the longest path', () => {
  const { points } = Race.layoutMap([['a', []], ['b', ['a']], ['c', ['a', 'b']], ['d', []]], 360, 120);
  const [a, b, c, d] = points.map((p) => p.x);
  assert.ok(a < b && b < c);
  assert.equal(a, d);
});

test('layout: a box too low for the usual spacing still holds every step inside it', () => {
  const { points } = Race.layoutMap(layered([27, 9, 3, 1]), 200, 40);
  assert.equal(points.length, 40);
  for (const p of points) assert.ok(p.x >= 8 && p.x <= 192 && p.y >= 8 && p.y <= 32);
  assert.equal(new Set(points.map((p) => `${p.x},${p.y}`)).size, 40);
});

test("on a phone each try's name is over its own map, and nearer to it than to the map before", () => {
  for (const [name, nodes] of SHAPES) {
    for (const h of [150, 520]) {                             // a lane among three, and on the full screen
      const { copies } = Race.laneLayout('best_of', nodes, 358, h);
      const box = ({ points, r }) => [Math.min(...points.map((p) => p.y)) - r, Math.max(...points.map((p) => p.y)) + r];
      copies.forEach((copy, i) => {
        const [top] = box(copy), over = copy.label.y - 5, under = copy.label.y + 5, label = `${name}, ${h} px, try ${i + 1}`;
        assert.ok(under <= top, `${label}: ${under} is not over ${top}`);
        assert.ok(copy.fuse.y <= top, `${label}: the money too`);
        if (i) assert.ok(over - box(copies[i - 1])[1] > top - under, `${label}: ${over} after ${box(copies[i - 1])[1]}, ${under} before ${top}`);
        assert.ok(copy.y >= 0 && copy.y + copy.h <= h + 1e-9, label);
      });
    }
  }
});

test('layout: the real task', { skip: realTask() ? false : 'no exported data in build/' }, () => {
  for (const [w, h] of SIZES) check(realTask().nodes, w, h, `real at ${w}x${h}`);
});
