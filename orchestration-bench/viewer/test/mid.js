// The number check during a race: what the built page shows at moments before the end, against the raw logs of the runs.
//   node viewer/test/mid.js build/viewer runs/practice-toy
// Everything expected is worked out here from results.jsonl, the tasks and the logs alone. The page is used by its buttons and its
// timeline, and read from the screen. Lists every mismatch; exit code 1 if any.
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright');

const [built = 'build/viewer', folder = 'runs/practice-toy'] = process.argv.slice(2);
const lines = (file) => fs.readFileSync(path.join(folder, file), 'utf8').trim().split('\n').map((l) => JSON.parse(l));
const results = lines('results.jsonl');
const ladders = JSON.parse(fs.readFileSync(path.join(folder, 'experiment.json'), 'utf8')).ladders.map((p) => path.basename(p, '.json'));

const LABEL = {
  single: 'Single agent', manager: 'Manager + workers', best_of_3: 'Three separate tries', manager_cheap_workers: 'Manager + cheap workers',
};
const KINDS = ['loose', 'tight'], BUDGETS = ['0.50', '2.00'], LEVELS = [3, 4, 6, 9, 13, 19, 28, 40];
const LANES = [['single', 'manager', 'best_of_3'], ['single', 'manager_cheap_workers', 'best_of_3']];
const TASKS = 3;                          // of each kind, budget and level: the first ones that the three main setups ran
const MOMENTS = [0.04, 0.11, 0.19, 0.27, 0.36, 0.45, 0.54, 0.63, 0.72, 0.81, 0.9, 0.97];       // shares of the race
const NEAR = 0.02;                        // s: the page's data holds times to 0.01 s, so a moment keeps this far from every check
const PENNY = 5e-5;                       // $: the same rounding, in the money of a call under way

const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s) % 60).padStart(2, '0')}`;
const number = (r) => Number(r.task_id.split('-').at(-1));

// ---- what the logs say

const logs = new Map();
const logOf = (r) => { if (!logs.has(r)) logs.set(r, lines(`logs/${r.run_id}.jsonl`)); return logs.get(r); };
const stepsOf = (r) => new Set(JSON.parse(fs.readFileSync(path.join('tasks', ladders.find((l) => l.includes(`-${r.kind}-`)), `${r.task_id}.json`), 'utf8'))
  .nodes.map((n) => n.name));

// Dollars spent by time t: each call's cost, that of a call under way spread evenly over it.
const spentAt = (r, t) => (t >= r.wall_s ? r.spent : logOf(r).filter((e) => e.e === 'call' && e.t0 < t)
  .reduce((sum, e) => sum + e.cost * Math.min(1, (t - e.t0) / (e.t1 - e.t0)), 0)) / 1e12;

// Steps right at time t: those whose piece, when last checked, was `ok` and matched the step. Of three tries, the best one's.
function rightAt(r, t, names) {
  if (t >= r.wall_s) return r.steps_standing;
  const found = new Map();
  for (const e of logOf(r)) {
    if (e.e !== 'check' || e.t > t || e.level !== 'visible') continue;       // the final checks come at the end of a run
    const own = e.by.match(/^root\/try\d+/)?.[0] ?? 'root';
    if (!found.has(own)) found.set(own, new Map());
    for (const [piece, [, status]] of Object.entries(e.pieces)) if (names.has(piece)) found.get(own).set(piece, status === 'ok' && piece in e.matched);
  }
  return Math.max(0, ...[...found.values()].map((state) => [...state.values()].filter(Boolean).length));
}

// The first moment at which calls of workers on different steps overlap, and on how many steps they are. A worker's name says its step.
function together(r) {
  const work = logOf(r).filter((e) => e.e === 'call' && e.role === 'worker').map((e) => ({ ...e, step: e.agent.match(/\/r\d+-([^/]+)\/worker$/)[1] }));
  for (const t of work.map((e) => e.t0).sort((a, b) => a - b)) {
    const n = new Set(work.filter((e) => e.t0 <= t && t < e.t1).map((e) => e.step)).size;
    if (n > 1) return { t, n };
  }
  return null;
}

// ---- the page

const compared = {}, wrong = [], runsSeen = new Set(), setupsSeen = {};
let running = 0, parallelUntold = 0;
function same(what, where, shown, expected, agree = shown === expected) {
  compared[what] = (compared[what] ?? 0) + 1;
  if (!agree) wrong.push(`${what}, ${where}: the page shows ${JSON.stringify(shown)}, the logs say ${JSON.stringify(expected)}`);
}

const loaded = (page) => page.waitForFunction(() => [...document.querySelectorAll('.lane .story')].filter((e) => e.textContent).length === 3, null, { timeout: 10000 });

// Moves the timeline to each of `at` (0 to 1000) and reads the screen; also reads the caption just after each mark under the timeline.
const read = (page, at) => page.evaluate((places) => {
  const bar = document.querySelector('#timeline'), text = (e) => (e.checkVisibility() ? e.innerText.trim() : null);
  const go = (value) => { bar.value = String(value); bar.dispatchEvent(new Event('input', { bubbles: true })); };
  const moments = places.map((value) => {
    go(value);
    const board = [...document.querySelectorAll('#board li')];
    return { now: text(document.querySelector('#now')), lanes: [...document.querySelectorAll('.lane')].map((lane, i) => ({
      name: lane.querySelector('.who').selectedOptions[0].textContent, count: text(lane.querySelector('.count')),
      left: text(lane.querySelector('.left')), money: text(board[i].querySelector('.money')) })) };
  });
  const captions = [...document.querySelectorAll('#ticks i')].map((tick) => {
    go(Math.min(1000, Math.floor(parseFloat(tick.style.left) * 10) + 1));
    return text(document.querySelector('#caption')).replace(/\s+/g, ' ');
  });
  return { moments, captions };
}, at);

// The places on the timeline nearest the moments that lie clear of every check, call and full second in the logs.
function clear(runs, wall) {
  const edges = runs.flatMap((r) => [r.wall_s, ...logOf(r).flatMap((e) => (e.e === 'check' ? [e.t] : e.e === 'call' ? [e.t0, e.t1] : []))]);
  const free = (t) => Math.abs(t - Math.round(t)) > NEAR && edges.every((x) => Math.abs(x - t) > NEAR);
  return MOMENTS.map((u) => {
    for (let d = 0; d < 40; d++) for (const at of [Math.round(u * 1000) + d, Math.round(u * 1000) - d]) if (at > 0 && at < 1000 && free((at / 1000) * wall)) return at;
    throw new Error(`no clear moment near ${u}`);
  });
}

async function race(page, runs, setups, where) {
  await loaded(page);
  const mine = setups.map((s) => runs.find((r) => r.setup === s)), wall = Math.max(...mine.map((r) => r.wall_s)), names = stepsOf(mine[0]);
  const places = clear(mine, wall), { moments, captions } = await read(page, places);
  moments.forEach((seen, k) => {
    const t = (places[k] / 1000) * wall, when = `${where}, at ${t.toFixed(2)} s`;
    same('clock', when, seen.now, clock(t));
    mine.forEach((r, i) => {
      const lane = seen.lanes[i], at = `${when}, ${LABEL[r.setup]}`, over = t >= r.wall_s, spent = spentAt(r, t), cap = Number(r.budget_usd);
      running += !over;
      runsSeen.add(r.run_id);
      (setupsSeen[r.setup] ??= new Set()).add(r.run_id);
      const tries = r.setup === 'best_of_3' && !over;
      same('setup of a lane', at, lane.name, LABEL[r.setup]);
      same('steps right', at, lane.count, `${tries ? 'Best try: ' : ''}${rightAt(r, t, names)} of ${r.steps}${tries ? '' : ' steps'}`);
      const cents = (x) => [x - PENNY, x, x + PENNY].map((v) => `$${Math.max(0, v).toFixed(2)}`);           // either side of half a cent
      same('dollars spent, and the time', at, lane.money, `${cents(spent)[1]} in ${clock(over ? r.wall_s : t)}`,
        cents(spent).some((c) => lane.money === `${c} in ${clock(over ? r.wall_s : t)}`));
      same('dollars left', at, lane.left, `${cents(cap - spent)[1]} left`, cents(cap - spent).some((c) => lane.left === `${c} left`));
    });
  });
  for (const r of mine) {
    const told = captions.map((c) => c.match(/^At (\d+:\d\d) ?, (.*): (\d+) workers were on different steps at once\.$/)).filter((m) => m?.[2] === LABEL[r.setup]);
    const first = r.setup.startsWith('manager') ? together(r) : null;
    if (first && !told.length) parallelUntold += 1;
    for (const m of told) same('workers on different steps at once, and when', `${where}, ${LABEL[r.setup]}`, `${m[3]} at ${m[1]}`, first ? `${first.n} at ${clock(first.t)}` : 'never');
  }
}

(async () => {
  const browser = await chromium.launch();
  try {
    const context = await browser.newContext({ viewport: { width: 1200, height: 800 }, reducedMotion: 'reduce' });     // opens paused
    await context.route(/^https?:/, (route) => route.abort());
    const page = await context.newPage();
    await page.goto(pathToFileURL(path.resolve(built, 'index.html')).href);
    await loaded(page);
    for (const kind of KINDS) for (const budget of BUDGETS) for (const steps of LEVELS) {
      await page.click(`#kinds button[value="${kind}"]`);
      await page.click(`#budgets button[value="${budget}"]`);
      await page.click(`#levels button[value="${steps}"]`);
      const cell = results.filter((r) => r.kind === kind && r.budget_usd === budget && r.steps === steps);
      const ran = (setup) => cell.filter((r) => r.setup === setup).map(number), shared = ran('single').filter((t) => ran('manager').includes(t) && ran('best_of_3').includes(t));
      for (const [i, task] of shared.sort((a, b) => a - b).slice(0, TASKS).entries()) {
        if (i) await page.click('#another');
        const runs = cell.filter((r) => number(r) === task);
        for (const setups of LANES) {
          if (!setups.every((s) => runs.some((r) => r.setup === s))) continue;
          await page.locator('.lane select').nth(1).selectOption(setups[1]);
          await race(page, runs, setups, `${kind} $${budget} ${steps} steps, task ${task}`);
        }
        await page.locator('.lane select').nth(1).selectOption('manager');
      }
    }
    for (const [what, n] of Object.entries(compared)) console.log(`${String(n).padStart(6)}  ${what}`);
    console.log(`runs looked at: ${runsSeen.size} (${Object.entries(setupsSeen).map(([s, r]) => `${LABEL[s]} ${r.size}`).join(', ')}); lanes still running when read: ${running}`);
    console.log(`races where workers overlapped and no caption tells it: ${parallelUntold}`);
    if (Object.keys(setupsSeen).length < 4 || !compared['workers on different steps at once, and when'] || !running) wrong.push('the check did not reach everything it is for');
    wrong.forEach((w) => console.log(`MISMATCH  ${w}`));
    console.log(`${Object.values(compared).reduce((a, n) => a + n, 0)} values compared, ${wrong.length} mismatches`);
  } catch (e) {
    console.error(e);
    wrong.push(e.message);
  } finally {
    await browser.close();
  }
  process.exitCode = wrong.length ? 1 : 0;
})();
