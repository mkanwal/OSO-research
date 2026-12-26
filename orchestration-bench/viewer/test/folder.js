// What numbers.js, mid.js and texts.js share: a run folder as it lies on disk, what a run's log says of its steps at a moment,
// and the way to its set on the page by the page's own buttons. Nothing here is taken from the page's code, the exporter or
// the page's data files.
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

// The words the page must use for a setup, from the plan's fixed labels.
const LABEL = {
  single: 'Single agent', manager: 'Manager + workers', best_of_3: 'Three separate tries', manager_cheap_workers: 'Manager + cheap workers',
  single_clears_memory: 'Single agent, clears its memory',
};
const KIND = { loose: 'Loose', tight: 'Tight' };                        // and for a kind of task, where it is chosen
const RACERS = ['single', 'manager', 'best_of_3'];                       // every set has them, shown in this order before any other setup

// The runs on real tasks, by the key of their notes in configs/set-notes.json; the folder is runs/practice-<key>. Fixed words of the plan.
const REAL = { code: 'Coding tasks', 'code-given': 'Coding tasks, steps given', lean: 'Lean proofs', 'lean-given': 'Lean proofs, steps given' };
const MADE = "No model wrote this. A simulated agent hands in the task's own answer for a step, or one of the wrong versions made with the task.";
const COUNTED = { 1: 'one setup', 2: 'the two setups', 3: 'the three setups', 4: 'the four setups' };

const json = (...at) => JSON.parse(fs.readFileSync(path.join(...at), 'utf8'));
const lines = (...at) => fs.readFileSync(path.join(...at), 'utf8').trim().split('\n').map((l) => JSON.parse(l));

// "3, 4, 6 or 9"
const listed = (items, last) => (items.length < 2 ? items.join() : `${items.slice(0, -1).join(', ')} ${last} ${items.at(-1)}`);

// How many runs each setup has of each kind, budget and level: the least and the most, none included.
function spread({ results, setups, kinds, budgets, levels }) {
  const counts = setups.flatMap((s) => kinds.flatMap((k) => budgets.flatMap((b) => levels.map((n) => results.filter((r) => r.setup === s && r.kind === k && r.budget_usd === b && r.steps === n).length))));
  return [Math.min(...counts), Math.max(...counts)];
}

// What is said of runs on real tasks: the sentences of configs/set-notes.json, with the facts counted here from the folder.
function noted(key, set) {
  const { about, more, over_scores: over } = json('configs/set-notes.json')[key], [least, most] = spread(set);
  const facts = {
    steps: listed(set.levels, 'or'), budgets: listed(set.budgets.map((b) => `$${b}`), 'and'), all: String(set.results.length),
    runs: `${least === most ? most : `${least} to ${most}`} run${most === 1 ? '' : 's'}`, setups: COUNTED[set.setups.length],
  };
  const filled = (list) => list.map((text) => text.replace(/\{(\w+)\}/g, (_, fact) => facts[fact]));
  return { about: filled(about), more: filled(more), made: MADE, over };
}

// A folder with `world.json` is the world it names; its texts are those of the config, not of that file. Without it the name of
// the experiment says which it is: the practice run, or runs on real tasks (`info`).
function read(folder) {
  const experiment = json(folder, 'experiment.json');
  const last = new Map();                                                // of a run done again, the last attempt counts
  for (const r of lines(folder, 'results.jsonl')) last.set([r.setup, r.budget_usd, r.task_id].join(), r);
  const results = [...last.values()], levels = [...new Set(results.map((r) => r.steps))].sort((a, b) => a - b);
  const set = {
    folder, id: 'practice', name: 'Practice run', world: null, info: null, experiment, results, levels,
    kinds: [...new Set(results.map((r) => r.kind))], budgets: experiment.budgets_usd, reveal: experiment.settings.reveal,
    setups: [...RACERS, ...Object.keys(experiment.setups).filter((s) => !RACERS.includes(s))],
  };
  if (fs.existsSync(path.join(folder, 'world.json'))) {
    const told = json(folder, 'world.json'), key = told.name.toLowerCase();
    set.id = `world-${key.replaceAll(' ', '-')}`;
    set.name = key[0].toUpperCase() + key.slice(1);
    set.world = { ...json('configs/practice-worlds.json').worlds[key], ...json('configs/world-notes.json')[key], told };
  } else if (experiment.name !== 'practice-toy') {
    const key = experiment.name.replace(/^practice-/, '');
    if (!REAL[key]) throw new Error(`${folder}: the page has no set of the runs ${experiment.name}`);
    Object.assign(set, { id: key, name: REAL[key], info: noted(key, set) });
  }
  set.hasCard = !!(set.world || set.info);
  return Object.assign(set, reader(set));
}

// ---- what the logs say

const hash = (file) => crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');

// The logs and the tasks of a set's runs, each read once.
function reader(set) {
  const logs = new Map(), tasks = new Map();
  const log = (r) => { if (!logs.has(r)) logs.set(r, lines(set.folder, 'logs', `${r.run_id}.jsonl`)); return logs.get(r); };
  // The task of a run, which must be the very file that its log names by hash.
  const task = (r) => {
    if (!tasks.has(r.task_id)) {
      const file = set.experiment.ladders.map((l) => path.join('tasks', path.basename(l, '.json'), `${r.task_id}.json`)).find((f) => fs.existsSync(f));
      if (!file || hash(file) !== log(r)[0].task_sha) throw new Error(`${r.run_id}: the task its log names is not under tasks/`);
      tasks.set(r.task_id, json(file));
    }
    return tasks.get(r.task_id);
  };
  // The hash of the task's own answer for each step.
  const answers = new Map();
  const answer = (r, step) => {
    if (!answers.has(r.task_id)) answers.set(r.task_id, Object.fromEntries(Object.entries(task(r).reference).map(([name, text]) => [name, crypto.createHash('sha256').update(text).digest('hex')])));
    return answers.get(r.task_id)[step];
  };
  // Whether a piece that a check an agent can see calls `ok` is right. The checkers of the real tasks do not say so in `matched`:
  // there it is if its text is the task's own.
  const right = (r, check, piece) => { const [sha, status] = check.pieces[piece]; return status === 'ok' && (piece in check.matched || (!!set.info && sha === answer(r, piece))); };
  // Whether any check an agent can see ever turned a single step down.
  let marks = null;
  const marking = () => (marks ??= set.results.some((r) => log(r).some((e) => e.e === 'check' && e.level === 'visible' && Object.values(e.pieces).some(([, status]) => status !== 'ok'))));
  // Of the three tries, those that ended with the answer the run handed in, counted from 0; none where nothing was handed in.
  const handed = (r) => {
    const ended = (ctx) => JSON.stringify(Object.entries(log(r).findLast((e) => e.e === 'propose' && e.ctx === ctx)?.pieces ?? {}).sort());
    return ended('root') === '[]' ? [] : [0, 1, 2].filter((k) => ended(`root/try${k + 1}`) === ended('root'));
  };
  return { log, task, answer, right, marking, handed, at: (r, t) => stepsAt({ set, log, task, answer, right, handed }, r, t) };
}

// The state of a step, in the words of specs/design.md, "Texts".
const [UNTOUCHED, RIGHT, LOOKS_RIGHT, CAUGHT, BROKE, BY_ITSELF] = [0, 1, 2, 3, 4, 5];
const TRY = /^root\/try(\d+)/;

// Each try of a run at time t (of a run without tries there is one), and in it each step in the task's order: its state, and
// the hashes of the texts that have stood for it, in turn. From the log alone.
function stepsAt({ set, log, task, answer, right, handed }, r, t) {
  const separate = r.setup === 'best_of_3', names = task(r).nodes.map((n) => n.name), events = log(r);
  const tries = Array.from({ length: separate ? 3 : 1 }, () => new Map(names.map((name) => [name, { state: UNTOUCHED, texts: [] }])));
  const judged = new Set();                                              // the tries whose answer a final check looked at
  const holds = (step, sha) => { if (step && step.texts.at(-1) !== sha) step.texts.push(sha); };
  for (const e of events) {
    if (e.t > t || (e.e !== 'propose' && e.e !== 'check')) continue;
    const by = e.e === 'propose' ? e.ctx : e.by, own = by.match(TRY)?.[1];
    if (e.e === 'propose') {
      if (separate && !own) continue;                                   // the choice among the tries is no try's own step
      for (const [name, sha] of Object.entries(e.pieces)) holds(tries[separate ? own - 1 : 0].get(name), sha);
      continue;
    }
    // Which tries a check is of: a final check of the answer handed in is of every try that ended with that answer.
    const final = e.level === 'final';
    let of = [separate ? own - 1 : 0];
    if (separate && !own) of = handed(r);
    if (final && !/^root(\/try\d+)?$/.test(by)) of = [];                 // a worker's answer by itself
    for (const k of of) {
      if (final) judged.add(k);
      for (const [name, [sha, status]] of Object.entries(e.pieces)) {
        const step = tries[k].get(name);
        if (!step) continue;
        holds(step, sha);
        if (!final) { step.state = right(r, e, name) ? RIGHT : status === 'ok' ? LOOKS_RIGHT : CAUGHT; continue; }
        // At the end: right if the check matches it; the task's own answer unmatched is right by itself. Of the wrong ones,
        // one that had passed until then broke here; one turned down before stays so.
        const looked = step.state === LOOKS_RIGHT || step.state === BROKE || status === 'ok';
        step.state = status === 'ok' && name in e.matched ? RIGHT : set.info && sha === answer(r, name) ? BY_ITSELF : e.ok ? LOOKS_RIGHT : looked ? BROKE : CAUGHT;
      }
      if (final && !e.ok) for (const step of tries[k].values()) if (step.state === LOOKS_RIGHT) step.state = BROKE;
    }
  }
  if (set.info && t >= r.wall_s) tries.forEach((steps, k) => { if (!judged.has(k)) unfounded(r, steps, { task, answer }).forEach((name) => { steps.get(name).state = BY_ITSELF; }); });
  return tries.map((steps) => [...steps.values()]);
}

// In a try that no final check judged: the steps whose text at the end is the task's own answer, though something they build on,
// directly or through other steps, is not or was never handed in. A step without an answer of the task's own takes with it
// every step that builds on it, and those take with them what builds on them.
function unfounded(r, steps, { task, answer }) {
  const own = (name) => steps.get(name).texts.length > 0 && steps.get(name).texts.at(-1) === answer(r, name);
  const lost = [...steps.keys()].filter((name) => !own(name));
  for (const gone of lost) for (const { name, deps } of task(r).nodes) if (deps.includes(gone) && !lost.includes(name)) lost.push(name);
  return lost.filter(own);
}

// What a lane says to a screen reader of the steps of one try that are not plainly right or wrong, in the order it says it.
function toldOf(steps, marks) {
  const n = (state) => steps.filter((s) => s.state === state).length, some = (k) => `${k} step${k === 1 ? '' : 's'}`;
  const looks = n(LOOKS_RIGHT), broke = n(BROKE), alone = n(BY_ITSELF);
  return [
    looks && (marks ? `${some(looks)} ${looks === 1 ? 'looks right but is' : 'look right but are'} wrong` : `${some(looks)} ${looks === 1 ? 'is wrong, but no check has marked it' : 'are wrong, but no check has marked them'}`),
    broke && `${some(broke)} broke at the final check`,
    alone && (alone === 1 ? '1 step is right by itself, but a step it builds on is wrong or missing' : `${alone} steps are right by themselves, but each builds on a step that is wrong or missing`),
  ].filter(Boolean);
}

// The same as a lane's text for a screen reader says it, for all tries: `1: 3 steps right, 1 step looks right but is wrong`.
const TOLD = /look(s)? right but|no check has marked|broke at the final check|by itself|by themselves/;
const spokenOf = (story, tries) => (tries ? [...story.matchAll(/Try (\d): ([^.]*\d+ steps? right[^.]*)\./g)].map(([, k, text]) => `${k}: ${text.replace(/, out of money$/, '')}`)
  : story.split(/\.(?= |$)/).map((x) => x.trim()).filter((x) => TOLD.test(x))).join('; ');
const spoken = (tries, marks) => (tries.length > 1
  ? tries.map((steps, k) => { const n = steps.filter((s) => s.state === RIGHT).length; return `${k + 1}: ${[`${n} step${n === 1 ? '' : 's'} right`, ...toldOf(steps, marks)].join(', ')}`; })
  : toldOf(tries[0], marks)).join('; ');

// The place on the timeline (1 to 999) nearest to `near`, from `from` to `to`, whose time is `clear`; null without one.
function clearPlace(near, wall, clear, from = 1, to = 999) {
  for (let d = 0; d <= to - from; d++) for (const place of [near + d, near - d]) if (place >= from && place <= to && clear((place / 1000) * wall)) return place;
  return null;
}

// The names in the page's chooser of runs, then this set chosen. A set that has a card opens on it, over the big screen's list.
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

module.exports = { LABEL, KIND, RACERS, REAL, RIGHT, BY_ITSELF, json, hash, read, spread, spoken, spokenOf, clearPlace, choose, loaded, pick, each };
