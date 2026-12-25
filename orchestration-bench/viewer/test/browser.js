// Checks the built page in a real browser, on a phone and a big screen: node viewer/test/browser.js build/viewer
// Prints one line per check and stops with exit code 1 at the first that fails.
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright');

const page0 = pathToFileURL(path.resolve(process.argv[2] || 'build/viewer', 'index.html')).href;
const SCREENS = [{ width: 390, height: 844 }, { width: 1200, height: 800 }];
const ENDINGS = /^(Finished|Handed in a wrong answer|Out of money|Ended:)/;

let screen = '';
function check(what, ok, seen) {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${screen}: ${what}${ok || seen === undefined ? '' : `, got ${JSON.stringify(seen)}`}`);
  if (!ok) throw new Error('a check failed');
}

const state = (page) => page.evaluate(() => Race.app.state());
const ready = (page) => page.waitForFunction(() => window.Race?.app?.state().lanes.length === 3, null, { timeout: 10000 });

// Fonts may be out of reach of the test machine, so a file that fails to load counts only if it is one of ours.
async function open(browser, size, options = {}) {
  const context = await browser.newContext({ viewport: size, ...options });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => {
    if (m.type() === 'error' && !/^https?:/.test(m.location().url || '')) errors.push(m.text());
  });
  page.on('requestfailed', (r) => { if (r.url().startsWith('file:')) errors.push(`did not load: ${r.url()}`); });
  await page.route(/^https?:/, (route) => route.abort());     // the page must work with the fonts blocked
  await page.goto(page0);
  await ready(page);
  return { page, errors, context };
}

// For each lane, how many pixels of its canvas are clearly lit.
const lit = (page) => page.evaluate(() => [...document.querySelectorAll('.lane canvas')].map((c) => {
  const { data } = c.getContext('2d').getImageData(0, 0, c.width, c.height);
  let n = 0;
  for (let i = 0; i < data.length; i += 4) n += data[i + 3] > 60 && Math.max(data[i], data[i + 1], data[i + 2]) > 60;
  return n;
}));

const noSideScroll = (page) => page.evaluate(() => [document.documentElement.scrollWidth, innerWidth]);

async function race(browser, size) {
  const { page, errors, context } = await open(browser, size);
  const phone = size.width < 900;

  let s = await state(page);
  check('three lanes', (await page.locator('.lane[data-setup]').count()) === 3);
  check('the badge', (await page.locator('#badge').innerText()).trim() === 'Simulated agents');
  check('the opening race', s.kind === 'loose' && s.budget === '0.50' && s.steps === 13, s);
  check('it opens playing', s.playing === true);
  for (const id of ['race', 'play', 'timeline', 'speed', 'another', 'caption', 'captions-toggle', 'see-all']) {
    check(`#${id} is there`, (await page.locator(`#${id}`).count()) === 1);
  }
  let [wide, inner] = await noSideScroll(page);
  check('no sideways scroll', wide <= inner, [wide, inner]);
  const small = await page.evaluate(() => [...document.querySelectorAll('button, select, input')]
    .filter((e) => e.offsetParent && !e.closest('[hidden]'))
    .map((e) => [e.id || e.textContent.trim() || e.className, e.getBoundingClientRect()])
    .filter(([, r]) => r.width < 44 || r.height < 44).map(([n, r]) => [n, r.width, r.height]));
  check('every control is at least 44 px', small.length === 0, small);

  const before = s.u;
  await page.waitForFunction((u) => Race.app.state().u > u, before, { timeout: 5000 });
  check('the race moves on by itself', true);

  // The end of a race agrees with the index, for the opening race and for every kind and budget.
  for (const [kind, budget, steps] of [['loose', '0.50', 13], ['tight', '0.50', 19], ['loose', '2.00', 28], ['tight', '2.00', 3]]) {
    const wrong = await page.evaluate(async ([k, b, n]) => {
      const index = Race.get('index');
      await Race.app.open(k, b, n, index.races[`${k}|${b}|${n}`][0]);
      Race.app.seek(1);
      const end = Race.app.state();
      return end.lanes.map((lane) => {
        const run = index.runs.find((r) => index.setups[r[0]].id === lane.setup && index.kinds[r[1]] === k
          && index.budgets[r[2]] === b && index.levels[r[3]] === n && r[4] === end.task);
        return { ...lane, standing: run && run[6], shown: document.querySelector(`.lane[data-setup="${lane.setup}"] .words`).textContent };
      });
    }, [kind, budget, steps]);
    check(`outcomes in words at the end, ${kind} $${budget} ${steps} steps`,
      wrong.every((l) => ENDINGS.test(l.words) && l.shown.includes(l.words)), wrong);
    check(`right steps equal the index, ${kind} $${budget} ${steps} steps`, wrong.every((l) => l.right === l.standing), wrong);
  }

  await page.click('#levels button[data-steps="40"]');
  await page.evaluate(() => Race.app.seek(0.5));
  await page.waitForFunction(() => { const x = Race.app.state(); return x.steps === 40 && x.lanes.length === 3; });
  await page.waitForTimeout(150);
  s = await state(page);
  check('a 40 step race, half way', s.steps === 40 && s.u >= 0.5 && s.u < 0.7, s);
  const pixels = await lit(page);
  check('no lane is blank', pixels.every((n) => n > 200), pixels);
  [wide, inner] = await noSideScroll(page);
  check('no sideways scroll at 40 steps', wide <= inner, [wide, inner]);

  await page.click('#kinds button[data-kind="tight"]');
  await page.waitForFunction(() => Race.app.state().kind === 'tight' && Race.app.state().lanes.length === 3);
  await page.click('#budgets button[data-budget="2.00"]');
  await page.waitForFunction(() => Race.app.state().budget === '2.00' && Race.app.state().lanes.length === 3);
  check('kind and budget can be changed', true);
  await page.keyboard.press('Space');
  check('Space pauses straight after a click on a choice', (await state(page)).playing === false);

  s = await state(page);
  await page.click('#another');
  await page.waitForFunction((t) => Race.app.state().task !== t, s.task, { timeout: 5000 });
  check('another task changes the task', true);

  // A task that not every setup ran: its lane says so, the others still play, and the button leads back.
  const extra = await page.evaluate(async () => {
    const index = Race.get('index');
    const racers = ['single', 'manager', 'best_of_3'];
    for (const [key, shared] of Object.entries(index.races)) {
      const [kind, budget, n] = key.split('|');
      const shard = await Race.load(key);
      for (const [task, t] of Object.entries(shard.tasks)) {
        const absent = racers.filter((r) => !t.runs[r]);
        if (absent.length && absent.length < 3 && !shared.includes(+task)) {
          await Race.app.open(kind, budget, +n, +task);
          Race.app.seek(0.5);
          const near = Math.min(...shared.map((x) => Math.abs(x - task)));
          return { absent, near, task: +task, shared };
        }
      }
    }
    return null;
  });
  s = await state(page);
  check('a lane without a run is marked missing', s.lanes.every((l) => l.missing === extra.absent.includes(l.setup)), s.lanes);
  const empty = page.locator(`.lane[data-setup="${extra.absent[0]}"]`);
  check('it says so', (await empty.innerText()).includes('This setup did not run this task'));
  await empty.getByRole('button', { name: 'Show a task all three ran' }).click();
  await page.waitForFunction((t) => Race.app.state().task !== t && Race.app.state().lanes.every((l) => !l.missing), extra.task);
  s = await state(page);
  check('the button opens the nearest shared task',
    extra.shared.includes(s.task) && Math.abs(s.task - extra.task) === extra.near, [s.task, extra]);

  // Any lane can show the fourth setup; a setup is never in two lanes.
  await page.locator('.lane select').first().selectOption('manager_cheap_workers');
  s = await state(page);
  check('the fourth setup can be swapped in', s.lanes[0].setup === 'manager_cheap_workers', s.lanes);
  await page.locator('.lane select').first().selectOption('best_of_3');
  s = await state(page);
  check('no setup is in two lanes', new Set(s.lanes.map((l) => l.setup)).size === 3, s.lanes);

  await page.evaluate(() => { document.activeElement.blur(); Race.app.pause(); Race.app.seek(0.3); });
  await page.keyboard.press('Space');
  check('Space plays', (await state(page)).playing === true);
  await page.keyboard.press('Space');
  check('Space pauses', (await state(page)).playing === false);
  const u = (await state(page)).u;
  await page.keyboard.press('ArrowRight');
  const on = (await state(page)).u;
  await page.keyboard.press('ArrowLeft');
  const back = (await state(page)).u;
  check('arrows move the time', on > u && back < on, [u, on, back]);
  await page.focus('#timeline');
  await page.keyboard.press('ArrowRight');
  const step = (await state(page)).u - back;
  check('arrows move it once from the timeline too', Math.abs(step - (on - u)) < 1e-6, [step, on - u]);

  if (phone) {
    await page.locator('.lane .open').nth(1).click();
    const full = await page.locator('.lane.focus').boundingBox();
    check('a tapped lane fills the screen', full && full.width >= size.width && full.height >= size.height, full);
    check('it keeps the play button', await page.locator('#play').isVisible());
    await page.click('#play');
    check('which still works', (await state(page)).playing === true);
    await page.locator('.lane.focus .close').click();
    check('and closes again', (await page.locator('.lane.focus').count()) === 0);
  }

  check('no errors', errors.length === 0, errors);
  await context.close();

  const calm = await open(browser, size, { reducedMotion: 'reduce' });
  check('reduced motion opens paused', (await state(calm.page)).playing === false);
  await calm.page.click('#play');
  await calm.page.waitForFunction(() => Race.app.state().u > 0);
  check('reduced motion can still play', (await state(calm.page)).playing === true);
  check('no errors with reduced motion', calm.errors.length === 0, calm.errors);
  await calm.context.close();
}

(async () => {
  const browser = await chromium.launch();
  try {
    for (const size of SCREENS) {
      screen = `${size.width} px`;
      await race(browser, size);
    }
    console.log('all checks passed');
  } catch (e) {
    console.error(e.message);
    process.exitCode = 1;
  } finally {
    await browser.close();
  }
})();
