// The check of the panel `What it wrote`: the text shown for every step of every run on real tasks, against the raw logs and texts.
//   node viewer/test/texts.js build/viewer runs/practice-code [runs/practice-lean ...]
// Of every race, lane, try and step it reads the panel at five moments of the race, and besides once for every text that ever
// stood for the step, while it stood. Everything expected is worked out from the run folder (results.jsonl, logs/, texts/) and
// tasks/ by folder.js, and from the plan's fixed words below; nothing comes from the page's code, the exporter or the page's
// data files. The page is used by its buttons and its timeline, and read from the screen. Lists every mismatch; exit code 1 if any.
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright');
const { LABEL, KIND, RACERS, REAL, RIGHT, hash, read: readFolder, clearPlace, choose, loaded, pick, each } = require('./folder.js');

const [built = 'build/viewer', ...given] = process.argv.slice(2);
const FOLDERS = Object.keys(REAL).map((key) => `runs/practice-${key}`);
const SPREAD = [250, 500, 750];           // places on the timeline (0 to 1000), besides its start and its end
const NEAR = 0.02;                        // s: the page's data holds times to 0.01 s, so a moment keeps this far from every check
const STATE = {
  1: 'A step that is right', 2: 'Passed the checks an agent sees, but wrong', 3: 'Wrong, caught by a check', 4: 'Wrong, caught by the final check',
  5: 'Right by itself, but a step it builds on is wrong or missing',
};
const UNMARKED = 'Wrong, but no check has marked it';                   // of state 2, where the checks mark no single step
const NOTHING = 'Nothing handed in for this step yet.', NEVER = 'Nothing was handed in for this step.';      // before the lane's end, and from then on
const askedOf = (call) => `What ${call.role === 'manager' ? 'the manager' : 'this agent'} was first asked`;     // by the role that the log gives with the call

let set, texts, compared, wrong, runsSeen, textsSeen, textsNamed, missed, states;
function take(folder) {
  [compared, wrong, runsSeen, textsSeen, textsNamed, missed, states] = [{}, [], new Set(), new Set(), new Set(), [], {}];
  set = readFolder(folder);
  if (!set.info) throw new Error('these runs have no texts to read');
  texts = new Map();
}

// A text of the folder, which must be what its name says.
function textOf(sha) {
  if (!texts.has(sha)) {
    const file = path.join(set.folder, 'texts', sha);
    if (hash(file) !== sha) throw new Error(`${file} is not the text its name says`);
    texts.set(sha, fs.readFileSync(file, 'utf8'));
  }
  return texts.get(sha);
}

const plain = (text) => text.replace(/\s+/g, ' ').trim();
const short = (x) => { const s = JSON.stringify(x) ?? 'nothing'; return s.length > 400 ? `${s.slice(0, 400)}... (${s.length})` : s; };
function same(what, where, shown, expected) {
  compared[what] = (compared[what] ?? 0) + 1;
  if (shown === expected) return;
  let at = 0;                             // of a long text, from a little before the first difference
  if (typeof shown === 'string' && typeof expected === 'string') while (shown[at] === expected[at]) at += 1;
  const from = at > 200 ? at - 40 : 0, cut = (x) => (typeof x === 'string' ? x.slice(from) : x);
  wrong.push(`${what}, ${where}: the page shows ${short(cut(shown))}, the folder says ${short(cut(expected))}${from ? ` (from character ${from})` : ''}`);
}

// Goes through the open panel by its buttons as `plan` says, [{k, step, places}], and reads all it shows at each place.
const read = (page, plan) => page.evaluate((visits) => {
  const $ = (q) => document.querySelector(q), bar = $('#timeline'), text = (e) => (e?.checkVisibility() ? e.innerText : null);
  // a block's text to the last character; innerText must agree, which is what is on the screen
  const block = (e) => (!e.checkVisibility() ? null : e.innerText === e.textContent ? e.textContent : `ON THE SCREEN: ${e.innerText}`);
  return visits.map(({ k, step, places }) => {
    const tries = [...document.querySelectorAll('#wrote-tries button')];
    if (k !== null) tries[k]?.click();
    for (let i = 0; i < 60 && $('#wrote-earlier').getAttribute('aria-disabled') !== 'true'; i++) $('#wrote-earlier').click();
    for (let i = 0; i < step; i++) $('#wrote-later').click();
    return places.map((place) => {
      bar.value = String(place);
      bar.dispatchEvent(new Event('input', { bubbles: true }));
      return {
        tried: $('#wrote-tries').checkVisibility() ? [...document.querySelectorAll('#wrote-tries button[aria-pressed="true"]')].map((e) => e.innerText).join() : null,
        step: text($('#wrote-step')), version: text($('#wrote-version')), state: text($('#wrote-state')), text: block($('#wrote-text')), none: text($('#wrote-none')),
        made: text($('#wrote-made')), asked: block($('#wrote-prompt')), whole: $('#wrote').innerText,
      };
    });
  });
}, plan);

// The times at which a run's log says anything of a step.
const checksOf = (r) => [...new Set(set.log(r).filter((e) => e.e === 'check' || e.e === 'propose').map((e) => e.t))].sort((a, b) => a - b);

// One lane of the race that is open: its panel, by its button, through every try and step.
async function lane(page, r, wall, where) {
  const name = LABEL[r.setup], tries = r.setup === 'best_of_3', edges = checksOf(r), clear = (t) => [...edges, r.wall_s].every((x) => Math.abs(x - t) > NEAR);
  const timed = (place) => (place === 1000 ? Infinity : (place / 1000) * wall), held = new Map();
  const at = (place) => { if (!held.has(place)) held.set(place, set.at(r, timed(place))); return held.get(place); };
  const five = [0, ...SPREAD.map((place) => clearPlace(place, wall, clear)), 1000];
  if (five.includes(null)) throw new Error(`${where}: no moment clear of the checks`);
  // For every text that stood for a step a place while it stood: between two changes the text is that of the first.
  const extra = new Map(), last = at(1000);
  const visit = (k, step, place) => { const key = `${k} ${step}`; if (!extra.has(key)) extra.set(key, new Set(five)); extra.get(key).add(place); };
  const stood = edges.map((t) => set.at(r, t));
  last.forEach((steps, k) => steps.forEach(({ texts: all }, step) => {
    for (let v = 0; v < all.length; v++) {
      const from = edges[stood.findIndex((s) => s[k][step].texts.length > v)], until = edges[stood.findIndex((s) => s[k][step].texts.length > v + 1)] ?? null;
      textsNamed.add(all[v]);
      if (until === null) continue;                                     // it stands at the end
      if (five.some((place) => at(place)[k][step].texts.length === v + 1)) continue;
      const lo = Math.ceil((from / wall) * 1000), hi = Math.floor((until / wall) * 1000);
      const place = lo <= hi ? clearPlace(Math.round((lo + hi) / 2), wall, clear, Math.max(1, lo), Math.min(999, hi)) : null;
      if (place === null) missed.push(`${where}, ${name}, ${k + 1}, step ${step + 1}, version ${v + 1}`); else visit(k, step, place);
    }
  }));

  const button = page.getByRole('button', { name: `What it wrote: ${name}`, exact: true });
  same("the lane's button, by its spoken name", `${where}, ${name}`, await button.count(), 1);
  await button.click();
  await page.waitForFunction(() => document.querySelector('#wrote-first').checkVisibility() || document.querySelector('#wrote-failed').checkVisibility(), null, { timeout: 10000 });
  same('the panel, by its spoken name', `${where}, ${name}`, await page.getByRole('region', { name: `What it wrote ${name}`, exact: true }).count(), 1);
  // The first call of the lane is the one numbered first; the tries start at one moment and are asked the same.
  const calls = set.log(r).filter((e) => e.e === 'call'), firstOf = (some) => some.reduce((a, b) => (b.call < a.call ? b : a));
  const first = firstOf(calls), prompt = textOf(first.prompt_sha), ASKED = askedOf(first);
  same('that a manager, and only one, was asked first in its lane, by the log', `${where}, ${name}`, first.role === 'manager', r.setup.startsWith('manager'));
  if (tries) for (const k of [1, 2, 3]) {                               // so the prompt shown is that of whichever try is chosen
    const own = calls.filter((e) => e.agent.startsWith(`root/try${k}/`));
    if (own.length) same('that each try was first asked what is shown', `${where}, try ${k}`, firstOf(own).prompt_sha, first.prompt_sha);
  }
  const asks = page.getByRole('button', { name: ASKED, exact: true });
  same('the heading of the first prompt, by whom the log says was asked', `${where}, ${name}`, await asks.count(), 1);
  await page.click('#wrote-asked');                                     // also where its words are wrong, so that the rest is still read
  textsNamed.add(first.prompt_sha);
  const plan = last.flatMap((steps, k) => steps.map((_, step) => ({ k: tries ? k : null, step, places: [...(extra.get(`${k} ${step}`) ?? five)] })));
  const seen = await read(page, plan), rights = last.map(() => 0);
  plan.forEach(({ k, step, places }, i) => places.forEach((place, j) => {
    const shown = seen[i][j], { state, texts: all } = at(place)[k ?? 0][step], sha = all.at(-1), some = all.length > 0;
    const spot = `${where}, ${name}${tries ? `, try ${k + 1}` : ''}, step ${step + 1}, ${place === 1000 ? 'the end' : `at ${timed(place).toFixed(2)} s`} (${r.run_id})`;
    const line = `Step ${step + 1} of ${r.steps}`, nothing = timed(place) >= r.wall_s ? NEVER : NOTHING, version = some ? `Version ${all.length}` : null, words = !some ? null : state === 2 && !set.marking() ? UNMARKED : STATE[state];
    same('the try chosen', spot, shown.tried, tries ? `Try ${k + 1} of 3` : null);
    same('the step', spot, shown.step, line);
    same('the version', spot, shown.version, version);
    same('the state in words', spot, shown.state, words);
    same('the text', spot, shown.text, some ? textOf(sha) : null);
    same('that nothing was handed in, yet or at all', spot, shown.none, some ? null : nothing);
    same('who wrote it, the fixed sentence', spot, shown.made, set.info.made);
    same('what the agent was first asked', spot, shown.asked, prompt);
    // all that the panel shows, in order, so that nothing else can stand in it
    same('all the text of the panel', spot, plain(shown.whole), plain(['What it wrote', name, 'Close', set.info.made, ...(tries ? ['Try 1 of 3 Try 2 of 3 Try 3 of 3'] : []),
      'Earlier step', line, 'Later step', ...(some ? [version, words, textOf(sha)] : [nothing]), ASKED, prompt].join(' ')));
    if (some && shown.text === textOf(sha)) textsSeen.add(sha);
    if (some) { states[state] = (states[state] ?? 0) + 1; }
    if (shown.asked === prompt) textsSeen.add(first.prompt_sha);
    if (place === 1000 && shown.state === STATE[RIGHT]) rights[k ?? 0] += 1;
  }));
  // The steps the panel calls right at the end are as many as the scoring counted: of the tries, in one that ended with the answer handed in.
  for (const k of tries ? set.handed(r) : [0]) same('steps called right at the end, results.jsonl', `${where}, ${name} (${r.run_id})`, rights[k], r.steps_standing);
  await page.getByRole('button', { name: 'Close this panel', exact: true }).click();
  same('the panel closes', `${where}, ${name}`, await page.locator('#wrote').isVisible(), false);
  runsSeen.add(r.run_id);
}

// Every race of the set, or the first of each kind, budget and level.
async function races(browser, width, height, most = Infinity) {
  const context = await browser.newContext({ viewport: { width, height }, reducedMotion: 'reduce' });     // opens paused
  await context.route(/^https?:/, (route) => route.abort());
  const page = await context.newPage();
  await page.goto(pathToFileURL(path.resolve(built, 'index.html')).href);
  await loaded(page);
  await choose(page, set);
  await page.click('#card-close');
  for (const kind of set.kinds) for (const budget of set.budgets) for (const steps of set.levels) {
    const chosen = `${width} px, ${kind} $${budget} ${steps} steps`;
    same('the kind of task chosen', chosen, await pick(page, '#kinds', kind, set.kinds), KIND[kind]);
    same('the money chosen', chosen, await pick(page, '#budgets', budget, set.budgets), `$${budget}`);
    await page.click(`#levels button[value="${steps}"]`);
    const cell = set.results.filter((r) => r.kind === kind && r.budget_usd === budget && r.steps === steps);
    const ids = [...new Set(cell.map((r) => r.task_id))].sort().filter((id) => RACERS.every((s) => cell.some((r) => r.task_id === id && r.setup === s)));
    for (const [i, id] of ids.slice(0, most).entries()) {
      if (i) await page.click('#another');
      await loaded(page);
      const runs = RACERS.map((s) => cell.find((r) => r.task_id === id && r.setup === s)), wall = Math.max(...runs.map((r) => r.wall_s));
      for (const r of runs) await lane(page, r, wall, `${width} px, ${id} $${budget}`);
    }
  }
  await context.close();
}

async function check(browser, folder) {
  const notes = [];
  try {
    take(folder);
    await races(browser, 1200, 800);
    if (runsSeen.size !== set.results.length) wrong.push(`not every run was seen: ${runsSeen.size} of ${set.results.length}`);
    await races(browser, 390, 844, 1);
    wrong.push(...missed.map((m) => `a text that stood too briefly for any place on the timeline, so it was not read there: ${m}`));
    notes.push(`runs: ${runsSeen.size} of ${set.results.length}; texts named by the logs for a step or as the first question: ${textsNamed.size}, seen on the page: ${textsSeen.size}`,
      `states read: ${Object.entries(states).map(([s, n]) => `${STATE[s]} ${n}`).join('; ')}`);
  } catch (e) {
    console.error(e);
    wrong.push(`the check stopped: ${e.message}`);
  }
  return { compared, wrong, notes };
}

(async () => {
  const browser = await chromium.launch();
  try {
    await each(given.length ? given : FOLDERS, (folder) => check(browser, folder));
  } finally {
    await browser.close();
  }
})();
