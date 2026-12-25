// A small hand-written run of three tries, and a real task from the exported data when it is there.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const Race = require('../js/core.js');

const nodes = [['n01', []], ['n02', ['n01']], ['n03', ['n02']]];

// Try 0 gets n01 right and n02 only looking right, and is handed in; try 1 is refused money and stops.
function timeline() {
  return {
    run: 'hand', cap: 0.5, spent: 0.29, wall: 100, outcome: 1, status: 'failed', stop: 'done', standing: 1,
    unplaced: 0,
    agents: [
      { id: 'root/try1/solver', role: 'solver', try: 0 },
      { id: 'root/try2/solver', role: 'solver', try: 1 },
      { id: 'root/picker', role: 'picker', try: null },
      { id: 'root', role: 'ctx', try: null },
      { id: 'root/try1', role: 'ctx', try: 0 },
    ],
    fuses: [0.158333, 0.158333, 0.158333],
    handed: [0], checker: 1,
    ev: [
      ['c', 0, 10, 0, 0.08, [0]],
      ['c', 0, 20, 1, 0.08, [0]],
      ['k', 11, 0, 0, false, false, [[0, 1]]],
      ['c', 11, 30, 0, 0.05, [1]],
      ['r', 25, 1, 0.01],
      ['r', 28, 0, null],
      ['k', 31, 0, 0, false, false, [[1, 2]]],
      ['c', 40, 60, 0, 0.004, []],
      ['c', 60, 80, 0, 0.006, [2]],
      ['c', 85, 95, 2, 0.07, []],
      ['k', 100, 3, 0, true, false, [[1, 3]]],
    ],
  };
}

const SHARD = path.join(__dirname, '../../build/viewer/data/practice/race-loose-0.50-13.js');

// Of the stage 1 set: {nodes, runs: {setup id: timeline}} of task 0 of that shard, or null without the exported data.
function realTask() {
  if (!fs.existsSync(SHARD)) return null;
  vm.runInThisContext(fs.readFileSync(SHARD, 'utf8'));          // a classic script, as the page runs it
  return Race.get('practice|loose|0.50|13').tasks['0'];
}

module.exports = { nodes, timeline, realTask };
