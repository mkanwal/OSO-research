// The number check during a race: what the built page shows at moments before the end, against the raw logs of the runs.
//   node viewer/test/mid.js build/viewer runs/practice-toy [runs/world-plain ...]
// Everything expected is worked out here from results.jsonl, the tasks and the logs alone (folder.js), for the set of the page that each
// folder belongs to. The page is used by its buttons and its timeline, and read from the screen. Lists every mismatch; exit code 1 if any.
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright');

const { LABEL, KIND, RACERS, read: readFolder, spoken, spokenOf, clearPlace, choose, loaded, pick, each } = require('./folder.js');

const [built = 'build/viewer', ...given] = process.argv.slice(2);
const MOMENTS = [0.04, 0.11, 0.19, 0.27, 0.36, 0.45, 0.54, 0.63, 0.72, 0.81, 0.9, 0.97];       // shares of the race
const NEAR = 0.02;                        // s: the page's data holds times to 0.01 s, so a moment keeps this far from every check
const PENNY = 5e-5;                       // $: the same rounding, in the money of a call under way

const ENDS = /: (finished in|handed in an answer|ran out of money) ?/;
const APART = 0.08;                       // of the race: the page keeps captions this far apart (specs/race-front-end-plan.md, Placement)

const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s) % 60).padStart(2, '0')}`;
const number = (r) => Number(r.task_id.split('-').at(-1));

// ---- what the logs say

// The set being checked, and what is found of it; `take` puts a folder here.
let set, logOf, compared, wrong, runsSeen, setupsSeen, running, parallelUntold, atOnce, noRoom;
function take(folder) {
  [compared, wrong, runsSeen, setupsSeen] = [{}, [], new Set(), {}];              // first, so that a folder that cannot be read has its own result
  running = parallelUntold = atOnce = noRoom = 0;
  set = readFolder(folder);
  logOf = set.log;
  set.marks = set.marking();
}

const stepsOf = (r) => new Set(set.task(r).nodes.map((n) => n.name));

// Dollars spent by time t: each call's cost, that of a call under way spread evenly over it.
const spentAt = (r, t) => (t >= r.wall_s ? r.spent : logOf(r).filter((e) => e.e === 'call' && e.t0 < t)
  .reduce((sum, e) => sum + e.cost * Math.min(1, (t - e.t0) / (e.t1 - e.t0)), 0)) / 1e12;

// Steps right at time t: those whose piece, when last checked, was `ok` and matched the step, or in runs on real tasks was `ok` and
// the task's own answer. Of three tries, the best one's.
function rightAt(r, t, names) {
  if (t >= r.wall_s) return r.steps_standing;
  const found = new Map();
  for (const e of logOf(r)) {
    if (e.e !== 'check' || e.t > t || e.level !== 'visible') continue;       // the final checks come at the end of a run
    const own = e.by.match(/^root\/try\d+/)?.[0] ?? 'root';
    if (!found.has(own)) found.set(own, new Map());
    for (const piece of Object.keys(e.pieces)) if (names.has(piece)) found.get(own).set(piece, set.right(r, e, piece));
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

// How a run ended and when: at its end, or for money at the last call refused for lack of it.
const endOf = (r) => (r.status === 'finished' ? { words: 'finished in', t: r.wall_s } : r.stop === 'done' ? { words: 'handed in an answer', t: r.wall_s }
  : { words: 'ran out of money', t: logOf(r).findLast((e) => e.e === 'refused' && 'left' in e)?.t });

// The times at which an answer with a wrong step passed the checks an agent can see. Where the checks of the set mark single
// steps, such a step was called `ok`. Where they never do, `ok` says nothing of a step: the whole answer must have passed.
function passedWrong(r, names) {
  return logOf(r).filter((e) => e.e === 'check' && e.level === 'visible' && (e.ok || set.marks)
    && Object.entries(e.pieces).some(([piece, [, status]]) => names.has(piece) && status === 'ok' && !set.right(r, e, piece))).map((e) => e.t);
}

// ---- the page

function same(what, where, shown, expected, agree = shown === expected) {
  compared[what] = (compared[what] ?? 0) + 1;
  if (!agree) wrong.push(`${what}, ${where}: the page shows ${JSON.stringify(shown)}, the logs say ${JSON.stringify(expected)}`);
}

// Moves the timeline to each of `at` (0 to 1000) and reads the screen; also reads the caption just after each mark under the timeline.
const read = (page, at) => page.evaluate((places) => {
  const bar = document.querySelector('#timeline'), text = (e) => (e.checkVisibility() ? e.innerText.trim() : null);
  const go = (value) => { bar.value = String(value); bar.dispatchEvent(new Event('input', { bubbles: true })); };
  const moments = places.map((value) => {
    go(value);
    const board = [...document.querySelectorAll('#board li')];
    return { now: text(document.querySelector('#now')), lanes: [...document.querySelectorAll('.lane')].map((lane, i) => ({
      name: lane.querySelector('.who').selectedOptions[0].textContent, count: text(lane.querySelector('.count')),
      left: text(lane.querySelector('.left')), story: lane.querySelector('.story').textContent, money: text(board[i].querySelector('.money')) })) };
  });
  const captions = [...document.querySelectorAll('#ticks i')].map((tick) => {
    go(Math.min(1000, Math.floor(parseFloat(tick.style.left) * 10) + 1));
    return text(document.querySelector('#caption')).replace(/\s+/g, ' ');
  });
  return { moments, captions, ticks: [...document.querySelectorAll('#ticks i')].map((tick) => parseFloat(tick.style.left) / 100) };
}, at);

// The places on the timeline nearest the moments that lie clear of every check, call and full second in the logs.
function clear(runs, wall) {
  const edges = runs.flatMap((r) => [r.wall_s, ...logOf(r).flatMap((e) => (e.e === 'check' ? [e.t] : e.e === 'call' ? [e.t0, e.t1] : []))]);
  const free = (t) => Math.abs(t - Math.round(t)) > NEAR && edges.every((x) => Math.abs(x - t) > NEAR);
  return MOMENTS.map((u) => {
    const near = Math.round(u * 1000), at = clearPlace(near, wall, free, Math.max(1, near - 39), Math.min(999, near + 39));
    if (at === null) throw new Error(`no clear moment near ${u}`);
    return at;
  });
}

async function race(page, runs, setups, where) {
  await loaded(page);
  const mine = setups.map((s) => runs.find((r) => r.setup === s)), wall = Math.max(...mine.map((r) => r.wall_s)), names = stepsOf(mine[0]);
  const places = clear(mine, wall), { moments, captions, ticks } = await read(page, places);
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
      same("a lane's steps for a screen reader: the count of each try, what looks right, what broke, what is right by itself", at, spokenOf(lane.story, r.setup === 'best_of_3'), spoken(set.at(r, over ? Infinity : t), set.marks));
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
    // every caption of a wrong answer that passed is true of the log, and is there only if there was one
    const passed = passedWrong(r, names), LOOKS = 'an answer passed the checks the agent can see, but it was wrong. The agent could not tell.';
    for (const c of captions) {
      const m = c.match(/^At (\d+:\d\d) ?, (.*?): (.*)$/);
      if (m?.[2] === LABEL[r.setup] && m[3].includes('passed the checks')) same('a wrong answer passed the checks, and when', `${where}, ${LABEL[r.setup]}`, `${m[3]} ${m[1]}`, passed.length ? `${LOOKS} ${clock(passed[0])}` : 'never');
    }
    // How the captions tell the end of the lane, against how and when the log ends it. Of a lane whose answer passed the checks and
    // was handed in at one moment, by the log, the captions tell first that it passed, then the end. The page may leave out the first
    // only where it has no room: no moment, up to APART after it, that lies APART from every other caption of the race.
    const lane = `${where}, ${LABEL[r.setup]}`, own = captions.filter((c) => c.match(/^At \d+:\d\d ?, (.*?): /)?.[1] === LABEL[r.setup]);
    const [ended, tells] = [own.some((c) => ENDS.test(c)), own.some((c) => c.includes(LOOKS))];
    if (ended) same('the end of a lane is its last caption, and which end', lane, own.at(-1).match(ENDS)?.[1] ?? own.at(-1), endOf(r).words);
    if (passed[0] === endOf(r).t) {
      const start = passed[0] / wall, slack = NEAR / wall + 1e-5;            // the page's times are to 0.01 s
      const room = [start, ...ticks.map((u) => u + APART)].some((u) => u > start - slack && u < Math.min(1, start + APART) + slack && ticks.every((x) => Math.abs(x - u) > APART - slack));
      if (tells) atOnce += 1; else if (!room) noRoom += 1;
      const both = 'that it passed, then the end', order = own.filter((c) => ENDS.test(c) || c.includes(LOOKS)).map((c) => (ENDS.test(c) ? 'the end' : 'that it passed')).join(', then ');
      same('an answer passed and was handed in at one moment: both told, in that order, where there is room', lane, order, both, order === both || (!tells && !room));
    }
    for (const m of told) same('workers on different steps at once, and when', `${where}, ${LABEL[r.setup]}`, `${m[3]} at ${m[1]}`, first ? `${first.n} at ${clock(first.t)}` : 'never');
  }
}

async function check(browser, folder) {
  const notes = [];
  try {
    take(folder);
    const { results, kinds, budgets, levels } = set;
    // the three main setups, then each other setup of the set in the manager's place
    const pairs = [RACERS, ...set.setups.filter((s) => !RACERS.includes(s)).map((other) => ['single', other, 'best_of_3'])];
    const context = await browser.newContext({ viewport: { width: 1200, height: 800 }, reducedMotion: 'reduce' });     // opens paused
    await context.route(/^https?:/, (route) => route.abort());
    const page = await context.newPage();
    await page.goto(pathToFileURL(path.resolve(built, 'index.html')).href);
    await loaded(page);
    await choose(page, set);
    if (set.hasCard) await page.click('#card-close');                     // it lies over the list beside the lanes
    for (const kind of kinds) for (const budget of budgets) for (const steps of levels) {
      const chosen = `${kind} $${budget} ${steps} steps`;
      same('the kind of task chosen', chosen, await pick(page, '#kinds', kind, kinds), KIND[kind]);
      same('the money chosen', chosen, await pick(page, '#budgets', budget, budgets), `$${budget}`);
      await page.click(`#levels button[value="${steps}"]`);
      const cell = results.filter((r) => r.kind === kind && r.budget_usd === budget && r.steps === steps);
      const ran = (setup) => cell.filter((r) => r.setup === setup).map(number), shared = ran('single').filter((t) => ran('manager').includes(t) && ran('best_of_3').includes(t));
      for (const [i, task] of shared.sort((a, b) => a - b).entries()) {
        if (i) await page.click('#another');
        const runs = cell.filter((r) => number(r) === task);
        for (const setups of pairs) {
          if (!setups.every((s) => runs.some((r) => r.setup === s))) continue;
          await page.locator('.lane select').nth(1).selectOption(setups[1]);
          await race(page, runs, setups, `${kind} $${budget} ${steps} steps, task ${task}`);
        }
        await page.locator('.lane select').nth(1).selectOption('manager');
      }
    }
    notes.push(`runs looked at: ${runsSeen.size} (${Object.entries(setupsSeen).map(([s, r]) => `${LABEL[s]} ${r.size}`).join(', ')}); lanes still running when read: ${running}`,
      `races where workers overlapped and no caption tells it: ${parallelUntold}`,
      `lanes whose answer passed the checks and was handed in at the same moment, both told: ${atOnce}; the first left out for want of room: ${noRoom}`);
    if (Object.keys(setupsSeen).length < set.setups.length || !compared['workers on different steps at once, and when'] || !running) wrong.push('the check did not reach everything it is for');
    await context.close();
  } catch (e) {
    console.error(e);
    wrong.push(`the check stopped: ${e.message}`);
  }
  return { compared, wrong, notes };
}

(async () => {
  const browser = await chromium.launch();
  try {
    await each(given.length ? given : ['runs/practice-toy'], (folder) => check(browser, folder));
  } finally {
    await browser.close();
  }
})();
