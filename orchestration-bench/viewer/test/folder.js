// What numbers.js and mid.js share: a run folder as it lies on disk, and the way to its set on the page by the page's own
// buttons. Nothing here is taken from the page's code, the exporter or the page's data files.
const fs = require('node:fs');
const path = require('node:path');

// The words the page must use for a setup, from the plan's fixed labels.
const LABEL = {
  single: 'Single agent', manager: 'Manager + workers', best_of_3: 'Three separate tries', manager_cheap_workers: 'Manager + cheap workers',
  single_clears_memory: 'Single agent, clears its memory',
};
const KIND = { loose: 'Loose', tight: 'Tight' };                        // and for a kind of task, where it is chosen
const RACERS = ['single', 'manager', 'best_of_3'];                       // every set has them, shown in this order before any other setup

const json = (...at) => JSON.parse(fs.readFileSync(path.join(...at), 'utf8'));
const lines = (...at) => fs.readFileSync(path.join(...at), 'utf8').trim().split('\n').map((l) => JSON.parse(l));

// A folder with `world.json` is the world it names; its texts are those of the config, not of that file. Without it: the practice run.
function read(folder) {
  const experiment = json(folder, 'experiment.json');
  const last = new Map();                                                // of a run done again, the last attempt counts
  for (const r of lines(folder, 'results.jsonl')) last.set([r.setup, r.budget_usd, r.task_id].join(), r);
  const results = [...last.values()], levels = [...new Set(results.map((r) => r.steps))].sort((a, b) => a - b);
  const told = fs.existsSync(path.join(folder, 'world.json')) ? json(folder, 'world.json') : null;
  let id = 'practice', name = 'Practice run', world = null;
  if (told) {
    const key = told.name.toLowerCase();
    id = `world-${key.replaceAll(' ', '-')}`;
    name = key[0].toUpperCase() + key.slice(1);
    world = { ...json('configs/practice-worlds.json').worlds[key], ...json('configs/world-notes.json')[key], told };
  }
  return {
    folder, id, name, world, experiment, results, levels, kinds: [...new Set(results.map((r) => r.kind))], budgets: experiment.budgets_usd,
    setups: [...RACERS, ...Object.keys(experiment.setups).filter((s) => !RACERS.includes(s))],
  };
}

// The names in the page's chooser of worlds, then this set chosen. A world opens on its card, over the big screen's list.
async function choose(page, { id }) {
  await page.click('#world');
  const names = await page.locator('#worlds button').allInnerTexts();
  await page.click(`#worlds button[value="${id}"]`);
  await loaded(page);
  return names.map((n) => n.trim());
}

const loaded = (page) => page.waitForFunction(() => document.querySelectorAll('.lane').length === 3
  && [...document.querySelectorAll('.lane .story')].every((e) => e.textContent), null, { timeout: 10000 });

// Presses the choice of a group; where a set has one value only, the page must say it as text. Returns the words shown for it,
// as they stand, for the caller to compare.
async function pick(page, group, value, values) {
  if (values.length > 1) await page.click(`${group} button[value="${value}"]`);
  return (await page.locator(values.length > 1 ? `${group} button[aria-pressed="true"]` : group).innerText()).trim();
}

// Runs `check(folder)` for each folder in turn. It returns {compared, wrong, ...}: how many values of each sort, and the mismatches.
async function each(folders, check) {
  let all = 0, bad = 0;
  for (const folder of folders) {
    const start = Date.now();
    console.log(`\n== ${folder}`);
    const { compared, wrong, notes } = await check(folder);
    for (const [what, n] of Object.entries(compared)) console.log(`${String(n).padStart(6)}  ${what}`);
    notes.forEach((n) => console.log(n));
    wrong.forEach((w) => console.log(`MISMATCH  ${w}`));
    const values = Object.values(compared).reduce((a, n) => a + n, 0);
    console.log(`${folder}: ${values} values compared, ${wrong.length} mismatches, ${Math.round((Date.now() - start) / 1000)} s`);
    all += values;
    bad += wrong.length;
  }
  if (folders.length > 1) console.log(`\nall ${folders.length} sets: ${all} values compared, ${bad} mismatches`);
  process.exitCode = bad ? 1 : 0;
}

module.exports = { LABEL, KIND, RACERS, json, lines, read, choose, loaded, pick, each };
