// Checks the built page in a real browser, on a phone and a big screen: node viewer/test/browser.js build/viewer
// Prints one line per check and stops with exit code 1 at the first that fails.
// To run some parts only, name them after the folder: ... build/viewer planted,small
const fs = require('node:fs');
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
  await page.addInitScript(noteTexts);
  await page.route(/^https?:/, (route) => route.abort());     // the page must work with the fonts blocked
  await page.goto(page0);
  await ready(page);
  return { page, errors, context };
}

// Runs in the page before its own scripts: while window.written is a list, every text drawn in a canvas is added to it,
// with its colour and how solid it is, the styles of the canvas included. Also adds theIndex(), the index of the set shown.
function noteTexts() {
  window.theIndex = () => Race.get(`${Race.app.state().set}|index`);
  const pen = CanvasRenderingContext2D.prototype;
  for (const [draw, style] of [['fillText', 'fillStyle'], ['strokeText', 'strokeStyle']]) {
    const own = pen[draw];
    pen[draw] = function noted(text, ...rest) {
      if (window.written) {
        let solid = this.globalAlpha;
        for (let e = this.canvas; e; e = e.parentElement) solid *= e.isConnected ? +getComputedStyle(e).opacity : 1;
        window.written.push({ text, colour: this[style], solid, setup: this.canvas.closest?.('.lane')?.dataset.setup ?? null });
      }
      return own.call(this, text, ...rest);
    };
  }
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
  const opens = await page.locator('.lane .open').evaluateAll((all) => all.map((b) => b.disabled));
  check(phone ? 'lanes can be opened' : 'lanes are no stop for the keyboard', opens.every((off) => off === !phone), opens);
  check('the page says agents do not see the steps',
    (await page.locator('#map-note').textContent()) === 'Agents are not shown these steps.');
  const toggle = page.locator('#captions-toggle');
  const names = [];
  for (const shown of [false, true]) {
    await toggle.click();
    names.push([await toggle.textContent(), await toggle.getAttribute('aria-pressed'), await page.locator('#caption').isVisible() === shown]);
  }
  check('the captions button keeps its name', JSON.stringify(names) === '[["Captions","false",true],["Captions","true",true]]', names);

  const before = s.u;
  await page.waitForFunction((u) => Race.app.state().u > u, before, { timeout: 5000 });
  check('the race moves on by itself', true);

  // The end of a race agrees with the index, for the opening race and for every kind and budget.
  for (const [kind, budget, steps] of [['loose', '0.50', 13], ['tight', '0.50', 19], ['loose', '2.00', 28], ['tight', '2.00', 3]]) {
    const wrong = await page.evaluate(async ([k, b, n]) => {
      const index = theIndex();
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
  const cut = await page.evaluate(() => [...document.querySelectorAll('.lane .who')].filter((e) => {
    const css = getComputedStyle(e), pen = document.createElement('canvas').getContext('2d');
    pen.font = `${css.fontWeight} ${css.fontSize} ${css.fontFamily}`;
    return pen.measureText(e.selectedOptions[0].text).width > e.clientWidth - parseFloat(css.paddingLeft) - parseFloat(css.paddingRight) + 1;
  }).map((e) => `${e.value} beside ${e.closest('.lane').querySelector('.count').textContent}`));
  check('no setup label is cut', cut.length === 0, cut);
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
    const index = theIndex();
    const racers = ['single', 'manager', 'best_of_3'];
    for (const [key, shared] of Object.entries(index.races)) {
      const [kind, budget, n] = key.split('|');
      const shard = await Race.load(`${Race.app.state().set}|${key}`);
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

  const other = SCREENS.find((x) => x !== size);
  await page.setViewportSize(other);
  await page.waitForFunction((off) => [...document.querySelectorAll('.lane .open')].every((b) => b.disabled === off), phone, { timeout: 5000 });
  await page.setViewportSize(size);
  await page.waitForFunction((off) => [...document.querySelectorAll('.lane .open')].every((b) => b.disabled === off), !phone, { timeout: 5000 });
  check('opening lanes follows a change of screen size', true);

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

  await drawing(page);
  await outOfMoney(page);
  await fading(page);
  check('no errors', errors.length === 0, errors);
  await failedLoad(page);
  await context.close();

  const calm = await open(browser, size, { reducedMotion: 'reduce' });
  check('reduced motion opens paused', (await state(calm.page)).playing === false);
  // The same moments that have moving effects without it: calls, a refusal, a broken answer and a finish.
  const effects = async (p) => {
    const seen = new Set();
    for (const kind of ['loose', 'tight']) {
      await p.evaluate((k) => Race.app.open(k, '0.50', 13), kind);
      for (let i = 0; i <= 60; i++) {
        await p.evaluate((u) => { Race.app.pause(); Race.app.seek(u); }, i / 60);
        (await state(p)).lanes.forEach((l) => l.drawn.effects.forEach((x) => seen.add(x)));
      }
    }
    return [...seen];
  };
  let moving = await effects(calm.page);
  check('reduced motion draws no moving effects', moving.length === 0, moving);
  const lively = await open(browser, size);
  moving = await effects(lively.page);
  check('which are drawn otherwise', ['breath', 'sparks'].every((x) => moving.includes(x)), moving);
  await lively.context.close();
  await calm.page.evaluate(() => Race.app.seek(0));
  await calm.page.click('#play');
  await calm.page.waitForFunction(() => Race.app.state().u > 0);
  check('reduced motion can still play', (await state(calm.page)).playing === true);
  await failedLoad(calm.page);
  check('no errors with reduced motion', calm.errors.length === 0, calm.errors);
  await calm.context.close();
}

// Finds a race with a run that `fits`, given as the source of a function of (timeline, all runs of the task, the
// setups in the lanes), and opens it. -> what `fits` returned, with the lane's place and the length of the race
const find = (page, fits) => page.evaluate(async (source) => {
  const fits = eval(source), index = theIndex();
  const shown = Race.app.state().lanes.map((l) => l.setup);
  for (const key of Object.keys(index.races)) {
    const [kind, budget, n] = key.split('|');
    const shard = await Race.load(`${Race.app.state().set}|${key}`);
    for (const [task, { nodes, runs }] of Object.entries(shard.tasks)) {
      for (const [lane, setup] of shown.entries()) {
        const found = runs[setup] && fits(runs[setup], nodes.length);
        const wall = Math.max(...shown.map((x) => runs[x]?.wall ?? 0));
        if (!found || found.longest && runs[setup].wall < wall) continue;
        await Race.app.open(kind, budget, +n, +task);
        Race.app.pause();
        return { ...found, lane, wall };
      }
    }
  }
  return null;
}, `(${fits})`);

// What is on the canvas agrees with the state of the lane, at moments that hold each kind of mark.
async function drawing(page) {
  const lane = async (at) => {
    await page.evaluate((u) => Race.app.seek(u), at.t / at.wall);
    return (await state(page)).lanes[at.lane];
  };
  const same = (marks, steps, value) => JSON.stringify(marks) === JSON.stringify(
    steps.flatMap((of, copy) => of.flatMap((x, node) => (x === value ? [[copy, node]] : []))));

  let at = await find(page, (tl, n) => {
    const e = tl.ev.find((x) => x[0] === 'k' && !x[4] && x[6].some(([, to]) => to === 2));
    return e && { t: e[1] + 0.01 };
  });
  let l = await lane(at);
  check('steps that only look right have a red ring', l.drawn.redRings.length > 0 && same(l.drawn.redRings, l.steps, 2), l);
  at = await find(page, (tl, n) => Race.stateAt(tl, n, tl.wall).steps.some((s) => s.includes(4)) && { t: tl.wall });
  l = await lane(at);
  check('broken steps have a cross', l.drawn.crosses.length > 0 && same(l.drawn.crosses, l.steps, 4), l);
  at = await find(page, (tl) => tl.checker !== null && !tl.handed.includes(tl.checker) && { t: tl.wall, checker: tl.checker });
  l = await lane(at);
  check("the checker's pick has an outline", l.drawn.outlined === at.checker, l);
  l = await lane({ ...at, t: at.t * 0.99 });
  check('but not before the end', l.drawn.outlined === null, l);

  at = await find(page, (tl) => {
    const e = tl.ev.find((x, i) => x[0] === 'c' && !x[5].length && tl.agents[x[3]].role === 'solver' && x[2] - x[1] > 1
      && tl.ev.slice(0, i).some((y) => y[0] === 'c' && y[3] === x[3] && y[5].length));
    return e && { t: (e[1] + e[2]) / 2, i: e[3] };
  });
  l = await lane(at);
  let light = l.drawn.agents.find((a) => a.i === at.i);
  check('a call with no step has a light and no ring', light?.look === 'no step' && light.ring === false && light.charging === 0, l);
  at = await find(page, (tl) => {
    const e = tl.ev.find((x) => x[0] === 'c' && x[5].length && tl.agents[x[3]].role === 'solver'
      && tl.ev.some((y) => y[0] === 'k' && y[2] === x[3] && y[1] > x[2] + 0.9 && y[1] < x[2] + 1.1));
    return e && { t: e[2] + 0.5, end: e[2] - 0.05, i: e[3] };
  });
  l = await lane(at);
  light = l.drawn.agents.find((a) => a.i === at.i);
  check('an agent whose work is checked is hollow, with no ring', light?.look === 'checking' && light.ring === false, l);
  l = await lane({ ...at, t: at.end });
  light = l.drawn.agents.find((a) => a.i === at.i);
  check('and one at work on a step has a ring', light?.look === 'working' && light.ring === true, l);
}

// A run stopped by a refusal in the last moments of the longest lane: its fuse flickers, then goes out for good.
async function outOfMoney(page) {
  const at = await find(page, (tl) => tl.outcome === 2 && tl.fuses.length === 1
    && tl.ev.some((e) => e[0] === 'r' && e[3] !== null && e[1] > 0.985 * tl.wall) && { longest: true });
  const fuse = async () => (await state(page)).lanes[at.lane].drawn.fuses[0];
  await page.evaluate(() => { Race.app.seek(0.9); });
  let f = await fuse();
  check('the fuse burns before the end', f.lit && !f.flicker, f);
  await page.evaluate(() => { Race.app.seek(0.995); Race.app.play(); });
  await page.waitForFunction((lane) => { const x = Race.app.state(); return x.playing && x.lanes[lane].drawn.fuses[0].flicker; }, at.lane, { timeout: 5000 });
  check('it flickers when the money is refused', true);
  await page.waitForFunction(() => !Race.app.state().playing, null, { timeout: 5000 });
  f = await fuse();
  check('it is out and steady on the last frame', !f.lit && !f.flicker, f);
  await page.evaluate(() => { Race.app.seek(0.5); Race.app.seek(1); });
  f = await fuse();
  check('and after a jump to the end', !f.lit && !f.flicker, f);
}

// Tries that ended early are dim already; those not handed in only get dimmer as their lane ends.
async function fading(page) {
  const at = await find(page, (tl) => tl.fuses.length > 1 && tl.handed.length === 1 && { longest: true, handed: tl.handed[0] });
  const seen = await page.evaluate((lane) => new Promise((done) => {
    const all = [];
    Race.app.seek(0.998);
    Race.app.play();
    const look = () => {
      const s = Race.app.state();
      all.push(s.lanes[lane].drawn.bright);
      if (s.playing) requestAnimationFrame(look); else done(all);
    };
    look();
  }), at.lane);
  const rises = seen.filter((b, i) => i && b.some((x, k) => k !== at.handed && x > seen[i - 1][k] + 1e-9));
  check('tries not handed in never brighten at the end', seen.length > 10 && rises.length === 0, [at, rises.slice(0, 3)]);
}

// A race whose file does not load: the page says so, and nothing of the race before it is left.
async function failedLoad(page) {
  await page.evaluate(() => {
    const load = Race.load;
    Race.load = () => Promise.reject(new Error('gone'));
    Race.app.seek(0.5);
    return Race.app.open('loose', '0.50', 19).finally(() => { Race.load = load; });
  });
  check('a failed load is told', (await page.locator('#problem').innerText()) === 'These runs could not be loaded.');
  const seen = [await page.locator('#play').getAttribute('aria-label'), (await state(page)).playing, await lit(page),
    await page.locator('.lane .count, .lane .words, .lane .left, #board .money, #board .result').allTextContents()];
  check('the play button says Play', seen[0] === 'Play' && seen[1] === false, seen);
  check('the lanes are empty', seen[2].every((n) => n === 0) && seen[3].every((x) => x === ''), seen);
  await page.click('#play');
  await ready(page);
  check('Play loads it again and plays it', (await state(page)).playing === true && !(await page.locator('#problem').isVisible()));
}

const NOTE = 'Every agent here is simulated, with an ability we chose. Nothing on this page says which setup is better with real models.';

// The badge is a button that opens the note about simulated agents; it closes with its button and with Escape.
async function honesty(browser, size) {
  const { page, errors, context } = await open(browser, size);
  const phone = size.width < 900, note = page.locator('#badge-note');
  const focused = (selector) => page.evaluate((s) => document.activeElement.matches(s), selector);
  const opened = async (badge) => (await note.isVisible()) && (await badge.getAttribute('aria-expanded')) === 'true';
  const shut = async (badge) => !(await note.isVisible()) && (await badge.getAttribute('aria-expanded')) === 'false';
  const inView = () => page.evaluate(() => {
    const n = document.querySelector('#badge-note'), b = n.getBoundingClientRect();
    const on = (x, y) => n.contains(document.elementFromPoint(x, y));
    return b.left >= 0 && b.right <= innerWidth && b.bottom <= innerHeight && on(b.left + 5, b.top + 5) && on(b.right - 5, b.bottom - 5);
  });
  const badge = page.locator('#badge');
  check('the badge is a button, and its note is closed', (await badge.evaluate((e) => e.tagName)) === 'BUTTON' && await shut(badge));
  await badge.focus();
  await page.keyboard.press('Enter');
  check('it opens the note', await opened(badge) && await inView());
  check('which says what is simulated', (await note.locator('p').innerText()) === NOTE, await note.innerText());
  await page.keyboard.press('Tab');
  check('its button comes next for the keyboard', await focused('#badge-close'));
  await page.keyboard.press('Enter');
  check('and closes it, back to the badge', await shut(badge) && await focused('#badge'));
  await badge.click();
  await page.keyboard.press('Escape');
  check('Escape closes it too, back to the badge', await shut(badge) && await focused('#badge'));
  await badge.click();
  await badge.click();
  check('and so does the badge', await shut(badge));
  if (phone) {
    await page.locator('.lane .open').first().click();
    const sim = page.locator('.lane.focus .sim');
    await sim.click();
    check('a full screen lane has the badge and its note', (await sim.innerText()) === 'Simulated agents' && await opened(sim) && await inView());
    await page.keyboard.press('Escape');
    check('Escape closes the note and leaves the lane open', await shut(sim) && await focused('.lane.focus .sim'));
    await page.keyboard.press('Escape');
    check('the next Escape closes the lane', (await page.locator('.lane.focus').count()) === 0);
  }
  await badge.click();
  await page.click('#see-all');
  check('the note does not follow to another view', await shut(badge));
  await page.waitForFunction(() => Race.app.state().field?.settled, null, { timeout: 5000 });
  await page.focus('#lights');
  await page.keyboard.press('ArrowRight');
  await badge.click();
  check('all runs has the badge and its note', await opened(badge) && await inView());
  await page.keyboard.press('Escape');
  check('Escape there closes the note and keeps the chosen run', await shut(badge) && (await state(page)).field.selected !== null);
  check('no errors with the note', errors.length === 0, errors);
  await context.close();

  const real = await browser.newContext({ viewport: size });
  await real.route(/^https?:/, (route) => route.abort());
  await real.addInitScript(() => {         // the same data, as it would be had the agents not been simulated
    const race = {};
    let put;
    Object.defineProperty(race, 'put', { get: () => put, set: (f) => { put = (key, value) => f(key, key.endsWith('|index') ? { ...value, simulated: false } : value); } });
    window.Race = race;
  });
  const other = await real.newPage();
  await other.goto(page0);
  await ready(other);
  check('without simulated agents the badge says "Recorded runs" and opens nothing', await other.evaluate(() => {
    const all = [...document.querySelectorAll('.badge')];
    return all.length === 4 && all.every((b) => b.tagName === 'P' && b.textContent === 'Recorded runs') && !document.body.innerText.includes('simulated');
  }));
  await real.close();
}

// The marks of the race that specs/design.md explains, by their names there.
const MARKS = fs.readFileSync(path.join(__dirname, '../../specs/design.md'), 'utf8').split('### What each mark means')[1].split('###')[0]
  .split('\n').filter((l) => l.startsWith('| ')).map((l) => l.split('|')[1].trim()).filter((n) => n !== 'Mark' && !n.startsWith('All runs:'));

// Of these, the one that only some sets have, those of runs on real tasks where a race ends with such a step.
const RESTS = "Half disc in the team's colour", RESTS_WORDS = 'right by itself, but a step it builds on is wrong or missing';
const COMMON = MARKS.filter((n) => n !== RESTS);

// The key to the marks: a button in the race's controls opens it; its Close button and Escape shut it.
async function key(browser, size) {
  const { page, errors, context } = await open(browser, size);
  const phone = size.width < 900, button = page.locator('#marks'), note = page.locator('#marks-note');
  const focused = (selector) => page.evaluate((s) => document.activeElement.matches(s), selector);
  const opened = async () => (await note.isVisible()) && (await button.getAttribute('aria-expanded')) === 'true';
  const shut = async () => !(await note.isVisible()) && (await button.getAttribute('aria-expanded')) === 'false';
  check('the key to the marks has a button', (await button.count()) === 1 && (await button.evaluate((e) => e.tagName)) === 'BUTTON'
    && await shut());
  // the name a screen reader says and a voice user calls, as the browser works it out: it holds the words that are seen (WCAG 2.5.3)
  const name = size.width < 600 ? 'Key: what the marks mean' : 'What the marks mean';
  check(`whose spoken name is "${name}"`, (await page.getByRole('button', { name, exact: true }).and(button).count()) === 1, await button.ariaSnapshot());
  const box = await button.boundingBox();
  const bare = await button.evaluate((e) => { const b = e.getBoundingClientRect(); return [b.top + 2, b.bottom - 2].every((y) => document.elementFromPoint(b.left + 20, y) === e); });
  check('of at least 44 px, in view as the page opens', box.width >= 44 && box.height >= 44 && bare, box);
  await button.focus();
  await page.keyboard.press('Enter');
  check('it opens the key', await opened());
  await page.keyboard.press('Tab');
  check('whose Close button comes next for the keyboard', await focused('#marks-close'));
  const close = await page.locator('#marks-close').boundingBox();
  check('and is at least 44 px', close.width >= 44 && close.height >= 44, close);
  const at = await page.evaluate(() => {
    const n = document.querySelector('#marks-note'), b = n.getBoundingClientRect();
    const stages = [...document.querySelectorAll('.lane')].map((e) => e.getBoundingClientRect());
    return { inside: b.left >= 0 && b.right <= innerWidth && b.top >= 0 && b.bottom <= innerHeight, whole: n.scrollHeight <= n.clientHeight + 1,
      overLanes: stages.some((s) => s.right > b.left + 1 && s.left < b.right && s.bottom > b.top && s.top < b.bottom),
      overPlay: document.querySelector('#transport').getBoundingClientRect().top < b.bottom - 1, box: [b.left, b.top, b.right, b.bottom] };
  });
  check(`the key is all in view and leaves the play bar${phone ? '' : ' and the lanes'} free`, at.inside && at.whole && !at.overPlay && (phone || !at.overLanes), at);
  const entries = await page.evaluate(() => [...document.querySelectorAll('#marks-note li')].map((li) => {
    const c = li.querySelector('canvas'), { data } = c.getContext('2d').getImageData(0, 0, c.width, c.height);
    let lit = 0;
    for (let i = 0; i < data.length; i += 4) lit += data[i + 3] > 60 && Math.max(data[i], data[i + 1], data[i + 2]) > 60;
    return { name: c.getAttribute('aria-label'), role: c.getAttribute('role'), lit, picture: c.toDataURL(), words: li.innerText.trim(), wide: c.getBoundingClientRect().width };
  }));
  check(`it has one entry for each of the ${COMMON.length} marks of the design record that this set has`, COMMON.length > 10 && COMMON.length === MARKS.length - 1
    && JSON.stringify(entries.map((e) => e.name)) === JSON.stringify(COMMON), [entries.map((e) => e.name), COMMON]);
  check('each with a drawn sample and a few plain words', entries.every((e) => e.role === 'img' && e.lit > 15 && e.wide >= 20
    && e.words && e.words.split(/\s+/).length <= 10), entries.map((e) => [e.name, e.lit, e.words]));
  check('and no two samples look the same', new Set(entries.map((e) => e.picture)).size === entries.length);
  const playing = (await state(page)).playing;
  await page.click('#play');
  check('the race plays and pauses while the key is open', (await state(page)).playing === !playing && await opened());
  await page.keyboard.press('Escape');
  check('Escape closes it, back to its button', await shut() && await focused('#marks'));
  await button.click();
  await page.click('#marks-close');
  check('and so does Close', await shut() && await focused('#marks'));
  await button.click();
  await page.click('#badge');
  check('only one note is open at a time', await shut() && await page.locator('#badge-note').isVisible());
  await page.keyboard.press('Escape');
  await button.click();
  await page.evaluate(() => Race.app.field());
  await page.evaluate(() => Race.app.back());
  check('it does not wait for the way back from all runs', await shut());
  check('no errors with the key', errors.length === 0, errors);
  await context.close();
}

// Where the checks mark no single step, a red ring has passed nothing, and no words of the page may say that it did.
async function unmarked(browser, size) {
  const { page, errors, context } = await open(browser, size);
  const ringed = async () => {
    await page.click('#marks');
    const words = await page.locator('#marks-note li:has(canvas[aria-label="Disc with a thin red ring"])').innerText();
    await page.click('#marks-close');
    return words.trim();
  };
  check('in the practice run the key says that a ringed step passed the checks', (await ringed()) === 'passed the checks an agent sees, but wrong', await ringed());
  await page.evaluate(() => Race.app.set('world-hard-to-choose'));
  await ready(page);
  await page.click('#card-close');
  check('where no check marks a step it says that instead', (await ringed()) === 'wrong, but no check has marked it', await ringed());
  let rings = 0, said = 0;
  for (const u of [0.3, 0.6, 0.9]) {
    await page.evaluate((x) => Race.app.seek(x), u);
    const { lanes } = await state(page), stories = await page.locator('.story').allTextContents();
    rings += lanes.reduce((n, l) => n + l.steps.flat().filter((s) => s === 2).length, 0);
    said += stories.join(' ').split(/ (?:is|are) wrong, but no check has marked (?:it|them)/).length - 1;
    check('and a lane in words does not say that such a step looks right', !stories.join().includes('look right') && !stories.join().includes('looks right'), stories);
  }
  check('but tells of its red rings', rings > 0 && said > 0, [rings, said]);
  check('no errors there', errors.length === 0, errors);
  await context.close();
}

// A piece that is the task's own answer, over a step that is wrong or missing: a mark of its own, neither right nor
// broken, and its line in the key, only in the sets whose data has it. Needs the runs on coding tasks in the build.
async function rests(browser, size) {
  const { page, errors, context } = await open(browser, size);
  const sets = await page.evaluate(() => Race.get('sets').map((s) => s.id));
  if (!sets.includes('code')) {
    console.log(`skip ${screen}: a step right by itself over a wrong one: this build has no set of coding tasks`);
    await context.close();
    return;
  }
  const seek = async (u) => {
    await page.evaluate((x) => Race.app.seek(x), u);
    return { lane: (await state(page)).lanes[0], story: await page.locator('.lane .story').first().textContent() };
  };
  await page.evaluate(async () => { await Race.app.set('code'); await Race.app.open('loose', '0.15', 4, 1); Race.app.pause(); });
  const run = await page.evaluate(() => Race.get('code|loose|0.15|4').tasks['1'].runs.single);
  check('the race of single__0.15__code-loose-004-0001 is open', run.run === 'single__0.15__code-loose-004-0001' && (await state(page)).lanes[0].setup === 'single', run.run);
  const { lane, story } = await seek(1), at = lane.steps[0].flatMap((s, i) => (s === 5 ? [[0, i]] : []));
  check('at its end the last step has the mark for right by itself, and no cross', at.some(([, i]) => i === 3) && JSON.stringify(lane.drawn.halves) === JSON.stringify(at)
    && lane.drawn.crosses.every(([, i]) => lane.steps[0][i] === 4), lane);
  check('it is not counted as right', lane.right === lane.steps[0].filter((s) => s === 1).length && lane.right === 2 && story.includes('2 of 4 steps right'), [lane.right, story]);
  check('and the lane says it in words', story.includes(`1 step is ${RESTS_WORDS}.`), story);
  const whole = await page.evaluate(() => Math.max(...Race.app.state().lanes.map((l) => Race.get('code|loose|0.15|4').tasks['1'].runs[l.setup].wall)));
  const before = await seek((run.wall - 0.05) / whole);
  check('before the final check it is a right step like the others', before.lane.steps[0][3] === 1 && !before.lane.steps[0].includes(5) && !before.lane.drawn.halves.length
    && !before.story.includes('by itself'), [before.lane, before.story]);

  for (const id of sets) {
    const there = await page.evaluate(async (x) => {
      await Race.app.set(x);
      Race.app.pause();
      if (!document.querySelector('#card').hidden) document.querySelector('#card-close').click();
      const races = await Promise.all(Object.keys(theIndex().races).map((k) => Race.load(`${x}|${k}`)));
      return races.some((r) => Object.values(r.tasks).some((t) => Object.values(t.runs).some((tl) => tl.ev.some((e) => e[0] === 'k' && e[6].some(([, s]) => s === 5)))));
    }, id);
    await page.click('#marks');
    const lines = await page.locator('#marks-note li').evaluateAll((all) => all.map((li) => [li.querySelector('canvas').getAttribute('aria-label'), li.innerText.trim()]));
    const own = lines.find(([name]) => name === RESTS);
    check(`${id}: the key ${there ? 'says what that mark means' : 'has the marks it had, and no line for that one'}`, JSON.stringify(lines.map(([name]) => name)) === JSON.stringify(there ? MARKS : COMMON)
      && own?.[1] === (there ? RESTS_WORDS : undefined) && there === ['code', 'code-given', 'lean-given'].includes(id), lines);
    const box = await page.evaluate(() => { const n = document.querySelector('#marks-note'), b = n.getBoundingClientRect(); return [b.left >= 0, b.right <= innerWidth, b.top >= 0, b.bottom <= innerHeight, n.scrollWidth <= n.clientWidth, n.scrollHeight - n.clientHeight <= 1 || n.classList.contains('goes-on')]; });
    check(`${id}: and it is in view, or says that it goes on`, box.every(Boolean), box);
    await page.click('#marks-close');
  }
  const [wide, inner] = await noSideScroll(page);
  check('no sideways scroll, no errors there', wide <= inner && errors.length === 0, [wide, inner, errors]);
  await context.close();
}

// The index does not load: the page says so in words for a reader, and shows no empty badge.
async function noIndex(browser, size) {
  const context = await browser.newContext({ viewport: size }), page = await context.newPage();
  await page.route(/^https?:|data\/sets\.js/, (route) => route.abort());
  await page.goto(page0);
  await page.locator('#problem').waitFor({ state: 'visible', timeout: 5000 });
  check('without the index the page says what to do', (await page.locator('#problem').innerText()) === 'The recorded runs could not be loaded. Reload the page.',
    await page.locator('#problem').innerText());
  check('and offers no world', !(await page.locator('#where').isVisible()) && !(await page.locator('#about-world').isVisible()));
  check('and shows no empty badge', !(await page.locator('#badge').evaluate((e) => e.checkVisibility())));
  const on = await page.evaluate(() => [...document.querySelectorAll('button')].filter((e) => e.checkVisibility() && !e.disabled).map((e) => e.id));
  check('nor a button that does nothing', on.length === 0, on);
  await context.close();
}

// Contrast of text, names and focus rings of controls, and the text that stands for each canvas.
async function access(browser, size) {
  const { page, errors, context } = await open(browser, size);
  const phone = size.width < 900;
  const bright = (rgb) => rgb.map((v) => v / 255).map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
    .reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
  const contrast = (a, b) => { const [x, y] = [bright(a), bright(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  const tokens = await page.evaluate(() => {
    const css = getComputedStyle(document.documentElement);
    return Object.fromEntries(['bg', 'ink', 'dim', 't1', 't2', 't3', 't4', 'bad'].map((n) => {
      const hex = css.getPropertyValue(`--${n}`).trim();
      return [n, [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16))];
    }));
  });
  for (const [name, colour] of Object.entries(tokens)) {
    if (name === 'bg') continue;
    const ratio = contrast(colour, tokens.bg);
    check(`contrast of --${name} on --bg is ${ratio.toFixed(1)}, at least 4.5`, ratio >= 4.5);
  }
  // Every text on the page as it is styled, on the nearest ground behind it. A control that is off is exempt.
  const faint = async () => (await page.evaluate(() => {
    const rgba = (c) => { const n = c.match(/[\d.]+/g).map(Number); return n.length < 4 ? [...n, 1] : n; };
    const seen = [];
    const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let t = walk.nextNode(); t; t = walk.nextNode()) {
      const e = t.parentElement;
      if (!t.data.trim() || !e.checkVisibility() || e.closest('script, option, :disabled, .spoken')) continue;
      let ground = null;
      for (let p = e; p && !ground; p = p.parentElement) { const c = rgba(getComputedStyle(p).backgroundColor); if (c[3] === 1) ground = c; }
      let solid = 1;
      for (let p = e; p; p = p.parentElement) solid *= +getComputedStyle(p).opacity;
      const c = rgba(getComputedStyle(e).color), a = c[3] * solid;
      seen.push([t.data.trim(), c.slice(0, 3).map((v, i) => v * a + ground[i] * (1 - a)), ground.slice(0, 3)]);
    }
    return seen;
  })).map(([text, on, ground]) => [text, contrast(on, ground)]);
  const nameless = () => page.evaluate(() => [...document.querySelectorAll('button, select, input, [tabindex="0"]')].filter((e) => e.checkVisibility())
    .filter((e) => !(e.getAttribute('aria-label') || e.textContent).trim()).map((e) => e.outerHTML.slice(0, 80)));
  // Steps through the page with Tab: every control that can be reached shows a ring on it. A map that is only a place to tap is
  // hidden from the keyboard and from a screen reader; `fullScreen` checks the control that does the same.
  const ringless = async (inPanel) => {
    await page.evaluate(() => { document.activeElement.blur(); getSelection().removeAllRanges(); });
    const seen = [], none = [];
    for (let i = 0; i < 80; i++) {
      await page.keyboard.press('Tab');
      const at = await page.evaluate(() => {
        const e = document.activeElement;
        if (e === document.body) return null;
        window.tabbed ??= new Map();
        const again = tabbed.has(e), css = getComputedStyle(e);
        tabbed.set(e, true);
        return { again, what: e.id || e.textContent || e.className, ring: css.outlineStyle === 'solid' && parseFloat(css.outlineWidth) >= 2 && css.outlineColor === 'rgb(232, 238, 252)' };
      });
      if (!at) continue;
      if (at.again) break;
      seen.push(at.what);
      if (!at.ring) none.push(at.what);
    }
    const all = await page.evaluate(() => { const n = [...document.querySelectorAll('button, select, input, [tabindex="0"]')].filter((e) => e.checkVisibility() && !e.disabled && !e.closest('[inert], [aria-hidden="true"]') && !tabbed.has(e)).map((e) => e.id || e.textContent); tabbed.clear(); return n; });
    return { reached: seen.length, none, missed: [...all, ...inPanel.filter((x) => !seen.includes(x))] };
  };
  // `panel` is one that is open: Tab goes through it first, and it closes when the way leads under it, so what is in it is noted before.
  const look = async (where, panel) => {
    const inPanel = panel ? await page.locator(`${panel} button`).evaluateAll((all) => all.filter((e) => e.checkVisibility()).map((e) => e.id || e.textContent)) : [];
    if (panel) check(`there are controls in it, ${where}`, inPanel.length > 0);
    const texts = await faint(), low = texts.filter(([, r]) => r < 4.5);
    check(`every text has a contrast of at least 4.5, ${where} (${texts.length} texts, least ${Math.min(...texts.map((x) => x[1])).toFixed(1)})`, texts.length > 8 && low.length === 0, low);
    check(`every control has a name, ${where}`, (await nameless()).length === 0, await nameless());
    const rings = await ringless(inPanel);
    check(`Tab reaches every control and each shows a ring, ${where}`, rings.reached > 5 && !rings.none.length && !rings.missed.length, rings);
  };

  await page.evaluate(async () => { await Race.app.open('loose', '0.50', 13, 0); Race.app.pause(); Race.app.seek(0.5); });
  await look('in a race');
  await page.evaluate(() => Race.app.seek(1));
  await page.click('#badge');
  await look('at its end, with the note open', '#badge-note');
  await page.keyboard.press('Escape');
  check('the note is closed', !(await page.locator('#badge-note').isVisible()));
  await page.click('#marks');
  await look('at its end, with the key open', '#marks-note');
  await page.keyboard.press('Escape');
  check('the key is closed', !(await page.locator('#marks-note').isVisible()));

  await page.click('#world');
  await look('with the choice of runs open', '#worlds');
  await page.keyboard.press('Escape');
  for (const { id, name, world, info } of await page.evaluate(() => Race.get('sets'))) {
    if (!world && !info) continue;
    await page.evaluate((x) => Race.app.set(x), id);
    await page.click('#more-about');
    await look(`${name}, its card open to the end`);
    await page.click('#card-close');
    await page.evaluate(() => { const other = theIndex().setups[3]?.id, all = document.querySelectorAll('.lane select')[1]; if (other) { all.value = other; all.dispatchEvent(new Event('change')); } Race.app.seek(1); });
    await look(`${name}, at the end of a race`);
    if (info) {
      await page.locator('.lane .wrote').last().click();
      await page.click('#wrote-asked');
      await look(`${name}, with the panel of texts open`, '#wrote');
      await page.keyboard.press('Escape');
    }
    await page.click('#see-all');
    await page.waitForFunction(() => Race.app.state().field?.settled, null, { timeout: 5000 });
    if (await page.locator('#field-table').isHidden()) await page.click('#as-table');
    await page.click('#about-world');
    await look(`${name}, all runs, with the table and the card`);
  }
  await page.evaluate(() => Race.app.set('practice'));

  // Every text drawn in a canvas, on --bg: before, half way and at the end of a race of every kind, budget and level, in every set.
  const drawnTexts = async (where, texts) => {
    const seen = new Map();
    for (const { text, colour, solid } of texts) {
      const on = [1, 3, 5].map((i, k) => parseInt(colour.slice(i, i + 2), 16) * solid + tokens.bg[k] * (1 - solid));
      const ratio = contrast(on, tokens.bg);
      if (!(ratio >= seen.get(text))) seen.set(text, ratio);              // the least of each text; NaN stays, and fails
    }
    const low = [...seen].filter(([, r]) => !(r >= 4.5));
    check(`every text drawn in a canvas has a contrast of at least 4.5, ${where} (${texts.length} texts, ${seen.size} different`
      + `${seen.size ? `, least ${Math.min(...seen.values()).toFixed(1)}` : ''})`, low.length === 0, low);
    return seen;
  };
  const written = await page.evaluate(async () => {
    const found = [], ends = { finished: 0, not: 0 };
    const races = [];
    for (const { id } of Race.get('sets')) races.push(...Object.keys((await Race.load(`${id}|index`)).races).map((key) => [id, ...key.split('|')]));
    for (const [id, kind, budget, n] of races) {
      if (Race.app.state().set !== id) await Race.app.set(id);
      await Race.app.open(kind, budget, +n);
      Race.app.pause();
      for (const u of [0, 0.5, 1]) {
        window.written = [];
        Race.app.seek(u);
        found.push(...window.written);
      }
      const manager = Race.app.state().lanes.find((l) => l.setup === 'manager');
      if (window.written.some((w) => w.setup === 'manager')) ends[manager.words.startsWith('Finished') ? 'finished' : 'not'] += 1;
    }
    window.written = null;
    await Race.app.set('practice');
    return { found, ends };
  });
  const kinds = await drawnTexts('in the races of every set', written.found);
  check('among them the word manager at the end of finished and of unfinished lanes, and the words of the tries',
    written.ends.finished > 0 && written.ends.not > 0 && ['manager', 'Try 1', 'Try 1, handed in', 'Try 1, out of money'].every((t) => kinds.has(t)), [written.ends, [...kinds]]);

  // What is under a lane's map and what its canvas says of a try are in its words too, the warning about money included.
  const untold = [];
  let warnings = 0, stops = 0;
  for (const steps of [13, 28]) {
    const at = await page.evaluate(async (n) => {
      await Race.app.open('loose', '0.50', n);
      Race.app.pause();
      const seen = [];
      for (let i = 0; i <= 200; i++) {
        window.written = [];
        Race.app.seek(i / 200);
        seen.push(...[...document.querySelectorAll('.lane')].map((e) => ({
          u: i / 200, words: e.querySelector('.words').textContent, story: e.querySelector('.story').textContent,
          drawn: window.written.filter((w) => w.setup === e.dataset.setup).map((w) => w.text),
        })));
      }
      window.written = null;
      return seen;
    }, steps);
    for (const l of at) {
      const out = l.drawn.map((t) => t.match(/^Try (\d), out of money$/)?.[1]).filter(Boolean);
      warnings += l.words.includes('too little left');
      stops += out.length;
      if (!l.story.includes(l.words) || out.some((k) => !new RegExp(`Try ${k}: [^.]*, out of money\\.`).test(l.story))) untold.push([steps, l]);
    }
  }
  check(`a lane's words hold every message a lane shows (${warnings} warnings, ${stops} stopped tries)`, warnings > 0 && stops > 0 && untold.length === 0, untold.slice(0, 2));
  await page.evaluate(async () => { await Race.app.open('loose', '0.50', 13, 0); Race.app.pause(); });

  // Each lane in words, for the steps, the red ring and the outcome that its canvas shows.
  const stories = () => page.locator('.lane .story').allTextContents();
  const count = (steps, x) => steps.filter((v) => v === x).length;
  let rings = 0, crosses = 0;
  const tell = async (moments) => { for (let i = 0; i <= moments; i++) {
    await page.evaluate((u) => Race.app.seek(u), i / moments);
    const told = await stories(), { lanes, steps: n0 } = await state(page), marks = await page.evaluate(() => theIndex().marks);
    // where the checks mark no single step, such a step has passed nothing, and the words must not say that it looks right
    const [mine, others] = [/looks? right but (is|are) wrong/, /(is|are) wrong, but no check has marked (it|them)/][marks ? 'slice' : 'reverse']();
    const wrong = lanes.filter((l, n) => {
      const text = told[n], looks = l.steps.map((s) => count(s, 2)), broke = l.steps.map((s) => count(s, 4));
      rings += looks.some(Boolean); crosses += broke.some(Boolean);
      return !(text.startsWith(`${SETUPS[l.setup]}. `) && text.includes(`${l.right} of ${n0} steps`) && text.includes(l.words)
        && l.steps.every((s, k) => l.steps.length < 2 || text.includes(`Try ${k + 1}: ${count(s, 1)} step`))
        && looks.concat(broke).every((n1) => !n1 || text.includes(`${n1} step`))
        && l.steps.some((s) => s.includes(5)) === /by (itself|themselves), but/.test(text)
        && looks.some(Boolean) === mine.test(text) && !others.test(text) && broke.some(Boolean) === text.includes('broke at the final check'));
    });
    if (wrong.length) check('each lane is told in words', false, [told, wrong]);
  } };
  await tell(40);
  check('each lane is told in words: team, steps, each try, red rings, outcome', rings > 0, [rings, crosses]);
  check('they can be reached by a screen reader and are not read out by themselves', await page.evaluate(() => [...document.querySelectorAll('.story')].every((e) =>
    e.checkVisibility() && !e.closest('[aria-hidden="true"], [aria-live], [inert]'))));
  const paced = await page.evaluate(() => new Promise((done) => {
    const times = [], story = document.querySelector('.lane .story');
    Race.app.seek(0);
    Race.app.speed(4);
    const watch = new MutationObserver(() => times.push(performance.now()));
    document.querySelectorAll('.lane .story').forEach((e) => watch.observe(e, { childList: true }));
    Race.app.play();
    setTimeout(() => {
      const before = times.slice();
      Race.app.pause();
      const told = document.querySelectorAll('.lane .story')[0].textContent, right = Race.app.state().lanes[0].right;
      Race.app.speed(1);
      watch.disconnect();
      done({ before, now: told.includes(`${right} of 13 steps`), story: story.textContent });
    }, 3600);
  }));
  const moments = paced.before.filter((t, i) => !i || t - paced.before[i - 1] > 20);
  check('while playing they change at most about once a second, and at once on a pause', moments.length >= 1 && moments.length <= 4
    && moments.every((t, i) => !i || t - moments[i - 1] > 900) && paced.now, paced);

  // The same in every world and in the runs on real tasks, with the setup that only one of them has in the second lane.
  rings = crosses = 0;
  const own = [];
  for (const { id, name, world, info } of await page.evaluate(() => Race.get('sets'))) {
    if (!world && !info) continue;
    own.push(...await page.evaluate(async (x) => {
      await Race.app.set(x);
      const { kinds, budgets, setups, levels } = theIndex(), other = setups[3]?.id, second = document.querySelectorAll('.lane select')[1];
      await Race.app.open(kinds[0], budgets[0], levels.includes(13) ? 13 : levels.at(-1));
      Race.app.pause();
      if (other) { second.value = other; second.dispatchEvent(new Event('change')); }
      return other ? [other] : [];
    }, id));
    await tell(20);
    check(`${name}: each lane is told in words`, true);
  }
  check('with the fourth setup, and with steps that only look right, among them', JSON.stringify(own) === '["single_clears_memory"]' && rings > 0 && crosses > 0, [own, rings, crosses]);
  await page.evaluate(async () => { await Race.app.set('practice'); Race.app.pause(); });

  if (phone) {
    await page.locator('.lane .open').first().click();
    await look('in a full screen lane');
    await page.click('.lane.focus .close');
  }
  await page.evaluate(() => { window.written = []; });
  await page.click('#see-all');
  await page.waitForFunction(() => Race.app.state().field?.settled, null, { timeout: 5000 });
  await page.waitForTimeout(500);                                 // the labels fade in
  await page.focus('#lights');
  await page.keyboard.press('ArrowRight');
  await page.click('#as-table');
  await look('in all runs, with the table');
  await drawnTexts('on the way to all runs and there', await page.evaluate(() => window.written));
  check('no errors in the accessibility checks', errors.length === 0, errors);
  await context.close();
}

const INTRO = "Each moving light is an agent at work. A hollow light is an answer being checked. The burning line is the team's money.";

const mmss = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
const line = (c) => `At ${mmss(c.at)}, ${c.text}`;

async function captions(browser, size) {
  const { page, errors, context } = await open(browser, size);
  const caption = page.locator('#caption');
  await page.evaluate(async () => { await Race.app.open('loose', '0.50', 13, 0); Race.app.pause(); });
  const all = (await state(page)).captions;
  check('the race has captions, one after another', all.length > 3 && all.every((c, i) => !i || c.u - all[i - 1].u >= 0.0799), all);
  const stamp = await page.evaluate((u) => {
    Race.app.seek(u);
    const when = document.querySelector('#caption .when'), seen = (e) => getComputedStyle(e);
    const hidden = [...document.querySelectorAll('#caption .spoken')].map((e) => e.getBoundingClientRect().width);
    return [when?.textContent, when && seen(when).color !== seen(when.parentElement).color, hidden];
  }, Math.min(1, all.at(-1).u));
  check('the time of the event stands before the caption, dimmer; the rest of "At …," is only spoken',
    stamp[0] === mmss(all.at(-1).at) && stamp[1] && stamp[2].length === 2 && stamp[2].every((w) => w <= 1), stamp);
  const shown = [];
  for (const c of all) {
    await page.evaluate((u) => Race.app.seek(u), Math.min(1, c.u + 1e-6));
    shown.push((await caption.textContent()) === line(c));
  }
  check('each caption shows at its time', shown.every(Boolean), shown);
  await page.evaluate((u) => Race.app.seek(u), Math.max(0, all.find((c) => c.u > 0).u - 0.005));
  const first = all.filter((c) => c.u === 0).at(-1);
  const early = first ? line(first) : INTRO;
  check('a caption does not come before its moment', (await caption.textContent()) === early, await caption.textContent());
  await page.evaluate(async () => {
    const load = Race.load;
    Race.load = () => new Promise(() => {});
    Race.app.open('loose', '0.50', 19);
    Race.load = load;
  });
  check('with no race yet, the line says what is on the screen', (await caption.textContent()) === INTRO);
  // The manager's lane of this race ends at 113.68 s: the clock, the caption and its sentence write that moment alike.
  const at = await page.evaluate(async () => {
    await Race.app.open('loose', '0.50', 13, 0);
    const { captions: list } = Race.app.state();
    const done = list.find((c) => c.key === 'done' && c.lane === 1);
    Race.app.seek(done.u);
    const { u } = Race.app.state();
    return [document.querySelector('#now').textContent, document.querySelector('#caption').textContent,
      document.querySelectorAll('.lane .words')[1].textContent, done.at, u];
  });
  check('one way to write a time', at[3] === 113.68 && at[0] === '1:53'
    && at[1].startsWith('At 1:53, ') && at[1].includes(' in 1:53 ') && at[2].includes(' in 1:53 '), at);
  await page.evaluate(() => Race.app.seek(1));
  check('the caption at the end is not empty', (await caption.textContent()) === line(all.at(-1)) && await caption.isVisible());
  const marks = await page.locator('#ticks i').evaluateAll((ticks) => ticks.map((t) => parseFloat(t.style.left) / 100));
  check('one mark on the timeline for each caption',
    marks.length === all.length && marks.every((u, i) => Math.abs(u - all[i].u) < 1e-4), marks);
  check('the marks are decoration', (await page.locator('#ticks').getAttribute('aria-hidden')) === 'true'
    && (await page.locator('#caption').getAttribute('aria-live')) === 'polite');

  if (size.width < 900) {
    await page.locator('.lane .open').nth(1).click();
    const full = await page.evaluate(() => {
      const box = (s) => document.querySelector(s).getBoundingClientRect();
      const text = box('.lane.focus #caption'), map = box('.lane.focus .stage'), words = box('.lane.focus footer');
      const on = document.elementFromPoint(text.x + 20, text.y + 20);
      return { seen: !!on?.closest('#caption'), below: text.top >= map.bottom - 0.5, above: text.bottom <= words.top + 0.5 };
    });
    check('a full screen lane keeps the caption, clear of the map', full.seen && full.below && full.above, full);
    await page.click('.lane.focus .close');
    check('closing it puts the caption back', await page.evaluate(() => document.querySelector('#caption').parentElement.id === 'side'));
  }

  await page.click('#captions-toggle');
  check('switched off, the caption and the marks are hidden',
    !(await caption.isVisible()) && !(await page.locator('#ticks').isVisible()));
  await page.reload();
  await ready(page);
  check('the choice is remembered', !(await caption.isVisible())
    && (await page.locator('#captions-toggle').getAttribute('aria-pressed')) === 'false');
  await page.click('#captions-toggle');
  await page.reload();
  await ready(page);
  check('and so is switching them on again', await caption.isVisible());
  check('no errors', errors.length === 0, errors);
  await context.close();

  const shut = await open(browser, size);
  await shut.context.addInitScript(() => Object.defineProperty(window, 'localStorage', { get() { throw new Error('refused'); } }));
  await shut.page.reload();
  await ready(shut.page);
  await shut.page.click('#captions-toggle');
  check('where nothing can be kept, the button still works', !(await shut.page.locator('#caption').isVisible()) && !shut.errors.length, shut.errors);
  await shut.context.close();
}

// In every race of Hard to choose, as its captions come up on the screen: that an answer passed is never told after how that lane ended.
async function passedFirst(browser, size) {
  const { page, context } = await open(browser, size, { reducedMotion: 'reduce' });
  await page.evaluate(() => Race.app.set('world-hard-to-choose'));
  const { met, wrong } = await page.evaluate(async () => {
    const seen = { met: 0, wrong: [] }, PASSED = 'an answer passed the checks the agent can see, but it was wrong.', END = /^(ran out of money|handed in an answer|finished in)/;
    for (const [key, tasks] of Object.entries(theIndex().races)) for (const task of tasks) {
      const [kind, budget, n] = key.split('|');
      await Race.app.open(kind, budget, +n, task);
      const { captions } = Race.app.state(), ended = new Set();
      for (const c of captions) {
        Race.app.seek(Math.min(1, c.u + 1e-6));
        const [, , who, what] = document.querySelector('#caption').textContent.match(/^At ([^,]*), ([^:]*): (.*)$/);
        if (END.test(what)) ended.add(who);
        if (what.startsWith(PASSED)) { seen.met += 1; if (ended.has(who)) seen.wrong.push([key, task, who]); }
      }
    }
    return seen;
  });
  check(`Hard to choose: that an answer passed is told before how its lane ended (${met} times)`, met > 20 && wrong.length === 0, wrong);
  await context.close();
}

// All runs: the lights are the recorded runs, and picking one leads back to a race with it.
async function allRuns(browser, size) {
  const { page, errors, context } = await open(browser, size);
  const phone = size.width < 900;
  const field = async () => (await state(page)).field;
  const settled = () => page.waitForFunction(() => Race.app.state().field?.settled, null, { timeout: 5000 });
  const counted = (kind, budget) => page.evaluate(([k, b]) => {
    const index = theIndex();
    return index.runs.filter((r) => index.kinds[r[1]] === k && index.budgets[r[2]] === b).length;
  }, [kind, budget]);
  // Clicks where light `i` is, in the middle of the screen if it is not in view.
  const click = async (i) => {
    const at = await page.evaluate((n) => {
      const l = Race.app.state().field.places[n], plot = document.querySelector('#plot'), sheet = document.querySelector('#sheet');
      plot.scrollLeft = l.x - plot.clientWidth / 2;
      scrollTo(0, sheet.getBoundingClientRect().top + scrollY + l.y - innerHeight / 3);
      const box = sheet.getBoundingClientRect();
      return [box.left + l.x + 1, box.top + l.y + 1];
    }, i);
    await page.mouse.click(...at);
  };
  const words = (run, index) => {
    const names = { single: 'Single agent', manager: 'Manager + workers', best_of_3: 'Three separate tries', manager_cheap_workers: 'Manager + cheap workers' };
    const ends = ['Finished', 'Handed in a wrong answer', 'Out of money'];
    return `${names[index.setups[run[0]].id]}, ${index.levels[run[3]]} steps, task ${run[4] + 1}: ${ends[run[5]]}, $${run[7].toFixed(2)}, ${mmss(run[8])}`;
  };
  const index = await page.evaluate(() => { const { runs, levels, setups, scores } = theIndex(); return { runs, levels, setups, scores }; });

  await page.evaluate(async () => { await Race.app.open('loose', '0.50', 13, 2); Race.app.pause(); Race.app.seek(0.4); });
  const before = Date.now();
  await page.click('#see-all');
  check('"See all runs" opens the field with its badge', await page.locator('#field').isVisible() && !(await page.locator('#race').isVisible())
    && await page.locator('#badge').isVisible() && (await state(page)).view === 'field');
  check('the lanes are on their way', (await field()).settled === false && (await page.locator('#flight').count()) === 1);
  await settled();
  check('the move takes about three seconds at most', Date.now() - before < 3000, Date.now() - before);
  check('nothing of the move is left over the field', (await page.locator('#flight').count()) === 0);
  let f = await field();
  check('one light for each recorded run', f.lights === 460 && f.lights === await counted('loose', '0.50'), f.lights);
  const raced = f.watched.map((r) => index.runs[r]);
  check('the runs of the race are marked', raced.length === 3 && raced.every((r) => r[1] === 0 && r[2] === 0 && r[3] === 4 && r[4] === 2)
    && new Set(raced.map((r) => r[0])).size === 3 && !raced.some((r) => index.setups[r[0]].id === 'manager_cheap_workers'), raced);
  let [wide, inner] = await noSideScroll(page);
  check('no sideways page scroll in the field', wide <= inner, [wide, inner]);
  const scroll = await page.evaluate(() => { const p = document.querySelector('#plot'); return p.scrollWidth - p.clientWidth; });
  check(phone ? 'the field itself scrolls sideways' : 'the whole field is in view', phone ? scroll > 100 : scroll <= 0, scroll);
  const small = await page.evaluate(() => [...document.querySelectorAll('button, select, input')].filter((e) => e.offsetParent)
    .map((e) => [e.id || e.textContent, e.getBoundingClientRect()]).filter(([, b]) => b.width < 44 || b.height < 44).map(([n]) => n));
  check('every control of the field is at least 44 px', small.length === 0, small);

  const cell = index.scores['loose|0.50'];
  const told = await page.locator('#verdicts li').allInnerTexts();
  check('the verdicts are the scoring\'s own, beside their setups', told.length === Object.keys(cell.verdicts).length
    && told[0].startsWith('Manager + workers') && told[0].endsWith(cell.verdicts.manager)
    && told[1].startsWith('Manager + cheap workers') && told[1].includes(cell.verdicts.manager_cheap_workers), told);
  const NOTED = "The scoring's note: organisation and model choice together.";
  check('with its note on a setup, after the verdict', told[1].endsWith(NOTED) && !told[0].includes('note'), told);
  const text = (await page.locator('#field').innerText()).replace(/\s+/g, ' ');
  for (const words of ['Task length finished half the time (steps)', 'What the scoring says', 'Finished', 'Handed in a wrong answer', 'Out of money',
    'The line is the share that finished at each level. Finished runs lie under it, the others over it. Where a light sits within its group means nothing more.',
    'Each light is one recorded run of a simulated agent team. Levels have different numbers of runs.', 'Where the range is wide, only the range is shown.', '8.8 (7.5 to 10.8)',
    'What the scoring says "Not resolved" means these runs cannot tell, not that the two are equal.']) {
    check(`it says "${words}"`, text.includes(words), text);
  }
  const key = await page.evaluate(() => {
    const box = (q) => document.querySelector(q).getBoundingClientRect();
    return { inKey: !!document.querySelector('#key #key-line'), line: box('#key-line').bottom, plot: box('#plot').top, lights: box('#lights').top };
  });
  check('the line is explained in the key', key.inKey && (!phone || key.line <= key.plot), key);
  const marks = await page.evaluate(() => {
    const plot = document.querySelector('#plot'), out = [];
    for (const x of [0, 1e4]) {
      plot.scrollLeft = x;
      const box = plot.getBoundingClientRect(), all = [...document.querySelectorAll('#labels .mark')];
      out.push(...['all', 'none'].map((word) => all.filter((e) => e.textContent === word).map((e) => e.getBoundingClientRect())
        .filter((b) => b.left >= box.left && b.right <= box.right).length));
    }
    return out;
  });
  check('all and none are marked in every row, and stay in view', JSON.stringify(marks) === '[4,4,4,4]', marks);
  // The score block has its own numbers, each over its line, clear of the words above and the bars and names below.
  const scale = await page.evaluate(() => {
    const boxes = (q) => [...document.querySelectorAll(q)].map((e) => ({ text: e.textContent, box: e.getBoundingClientRect() }));
    const middle = ({ text, box }) => [text, Math.round((box.left + box.right) / 2)];
    const numbers = boxes('#labels .scale'), words = boxes('.title h2, .title p'), names = boxes('.score .stay');
    // the lines themselves: the column of the canvas that is lit just under each number
    const canvas = document.querySelector('#lights'), home = canvas.getBoundingClientRect(), k = canvas.width / home.width, pen = canvas.getContext('2d');
    const lines = numbers.map(({ box }) => {
      const x = (box.left + box.right) / 2 - home.left, y = Math.max(...numbers.map((n) => n.box.bottom)) - home.top + 5;
      const { data } = pen.getImageData(Math.round((x - 1) * k), Math.round(y * k), Math.ceil(2 * k), 1);
      return [...data].some((v, i) => i % 4 === 3 && v > 60);
    });
    return { top: boxes('#labels .level').map(middle), numbers: numbers.map(middle), lines,
      over: Math.max(...words.map((w) => w.box.bottom)), from: Math.min(...numbers.map((n) => n.box.top)),
      to: Math.max(...numbers.map((n) => n.box.bottom)), under: Math.min(...names.map((n) => n.box.top)) };
  });
  check('the level numbers are repeated at the lines of the score block', scale.numbers.length === 8 && scale.lines.every(Boolean)
    && JSON.stringify(scale.numbers) === JSON.stringify(scale.top) && JSON.stringify(scale.numbers.map((n) => +n[0])) === JSON.stringify(index.levels), scale);
  check('and touch neither the words over them nor the names and bars under them', scale.over <= scale.from + 1 && scale.to <= scale.under + 1, scale);
  check('a selection is told once: in the live line, not in the name of the lights too',
    (await page.locator('#lights').getAttribute('aria-describedby')) === 'tasks-sound' && (await page.locator('[aria-live] #which-run').count()) === 1);
  const scored = await page.locator('.score .value').allTextContents();
  check('a wide range stands alone', JSON.stringify(scored)
    === JSON.stringify(['10.0 to 25.5', '10.6 to 25.7', '8.8 (7.5 to 10.8)', 'below 3 to 8.3']), scored);
  const counts = await page.locator('#labels .n').allTextContents();
  check('the number of runs is printed for each setup and level', JSON.stringify(counts)
    === JSON.stringify(index.setups.flatMap((s) => cell.setups[s.id].runs.map((n) => `${n} runs`))), counts);
  const inPlace = await page.evaluate(async () => {
    const plot = document.querySelector('#plot'), out = [];
    for (const x of [0, 1e4]) {
      plot.scrollLeft = x;
      const box = plot.getBoundingClientRect();
      out.push(...[...document.querySelectorAll('#labels .name')].map((e) => e.getBoundingClientRect()).map((b) => b.left >= box.left && b.right <= box.right));
    }
    return out;
  });
  check('setup names stay in view', inPlace.length === 16 && inPlace.every(Boolean), inPlace);

  await page.click('#as-table');
  const rows = await page.locator('#field-table tbody tr').evaluateAll((all) => all.map((tr) => [...tr.children].map((e) => e.textContent.trim())));
  const ended = (setup, level, outcome) => index.runs.filter((r) => index.setups[r[0]].id === setup && r[1] === 0 && r[2] === 0 && r[3] === level && r[5] === outcome).length;
  const names = ['Single agent', 'Manager + workers', 'Three separate tries', 'Manager + cheap workers'];
  check('the table says how many finished, were wrong and ran out of money', JSON.stringify(rows) === JSON.stringify(index.setups.flatMap((s, i) => [
    [names[i]],
    ['Finished', ...cell.setups[s.id].runs.map((n, level) => `${cell.setups[s.id].wins[level]} of ${n}`)],
    ['Handed in a wrong answer', ...index.levels.map((_, level) => String(ended(s.id, level, 1)))],
    ['Out of money', ...index.levels.map((_, level) => String(ended(s.id, level, 2)))],
    ...(cell.verdicts[s.id] ? [['What the scoring says', `${cell.verdicts[s.id]}${s.id === 'manager_cheap_workers' ? ` ${NOTED}` : ''}`]] : []),
  ])), rows);
  [wide, inner] = await noSideScroll(page);
  check('the table does not widen the page', wide <= inner, [wide, inner]);
  await page.click('#as-table');
  check('and closes again', !(await page.locator('#field-table').isVisible()));

  // The keyboard: arrows move among the lights, Enter watches.
  await page.focus('#lights');
  await page.keyboard.press('ArrowRight');
  f = await field();
  check('the first arrow picks a run of the race', f.watched.includes(f.selected?.run), f.selected);
  const first = f.places[f.selected.i];
  await page.keyboard.press('ArrowRight');
  f = await field();
  check('the next moves on that way', f.places[f.selected.i].x > first.x, [first, f.selected]);
  const target = index.runs[f.selected.run];
  await page.keyboard.press('Enter');
  await ready(page);
  let s = await state(page);
  check('Enter watches that run', s.view === 'race' && s.steps === index.levels[target[3]] && s.task === target[4]
    && s.lanes.some((l) => l.setup === index.setups[target[0]].id && !l.missing), s);

  // Back leaves the race as it was.
  await page.evaluate(() => { Race.app.pause(); Race.app.seek(0.4); });
  s = await state(page);
  await page.click('#see-all');
  await page.click('#back');
  let now = await state(page);
  check('"Back to the race" returns to it as it was', now.view === 'race' && now.task === s.task && now.u === s.u && !now.playing
    && await page.locator('#race').isVisible() && !(await page.locator('#field').isVisible()) && (await page.locator('#flight').count()) === 0, now);
  check('its lanes are drawn', (await lit(page)).every((n) => n > 200));
  await page.evaluate(() => { Race.app.seek(0.999); Race.app.play(); });
  await page.waitForFunction(() => Race.app.state().u === 1);
  await page.evaluate(() => { Race.app.field(); Race.app.back(); });
  now = await state(page);
  check('a race left just after its end does not start again', now.u === 1 && !now.playing, [now.u, now.playing]);

  // Another kind and budget; then a light of the setup that is in no lane.
  await page.click('#see-all');
  await settled();
  await page.click('#field-kinds button[value="tight"]');
  await page.click('#field-budgets button[value="2.00"]');
  await settled();
  f = await field();
  check('kind and budget can be changed in the field', f.kind === 'tight' && f.budget === '2.00' && f.lights === await counted('tight', '2.00')
    && f.places.every((l) => index.runs[l.run][1] === 1 && index.runs[l.run][2] === 1), [f.kind, f.budget, f.lights]);
  for (const outcome of [0, 1, 2]) {
    const i = f.places.findLastIndex((l) => l.outcome === outcome);
    await click(i);
    const now1 = await field(), run = index.runs[f.places[i].run];
    check(`a click picks the light under it and says what it is (${outcome})`, now1.selected?.i === i
      && (await page.locator('#which-run').innerText()) === words(run, index), [now1.selected, words(run, index)]);
    const c = index.scores['tight|2.00'].setups[f.places[i].setup], level = f.places[i].level;
    check('and the count there says how many finished', (await page.locator('#labels .n.told').textContent()) === `${c.wins[level]} of ${c.runs[level]}`);
  }
  const cheap = f.places.findIndex((l) => l.setup === 'manager_cheap_workers' && l.outcome === 1);
  await click(cheap);
  const box = await page.locator('#watch').boundingBox();
  check('"Watch this run" is in view', box.height >= 44 && box.y >= 0 && box.y + box.height <= size.height, box);
  await page.click('#watch');
  await ready(page);
  s = await state(page);
  const run = index.runs[f.places[cheap].run];
  check('it opens that race, with the setup in a lane', s.view === 'race' && s.kind === 'tight' && s.budget === '2.00' && s.steps === index.levels[run[3]]
    && s.task === run[4] && s.lanes.some((l) => l.setup === 'manager_cheap_workers' && !l.missing) && await page.locator('#race').isVisible(), s);
  await page.keyboard.press('Space');
  check('Space still pauses', (await state(page)).playing === false);

  // An ending other than the three has its own entry in the key and row in the table, only where there is one.
  await page.click('#see-all');
  await settled();
  const other = () => page.evaluate(() => [document.querySelector('#key-other').offsetHeight > 0, document.querySelector('#field-table').textContent.includes('Ended another way')]);
  check('no "Ended another way" where no run did', JSON.stringify(await other()) === '[false,false]', await other());
  await page.evaluate(() => { theIndex().runs.find((r) => r[1] === 0 && r[2] === 1)[5] = 3; });
  await page.click('#field-kinds button[value="loose"]');
  await settled();
  check('"Ended another way" is in the key where one did', JSON.stringify(await other()) === '[true,true]'
    && (await page.locator('#key-other').innerText()).trim() === 'Ended another way', await other());
  await page.click('#field-kinds button[value="tight"]');
  await settled();
  check('and gone again elsewhere', JSON.stringify(await other()) === '[false,false]', await other());
  check('no errors in the field', errors.length === 0, errors);
  await context.close();

  const calm = await open(browser, size, { reducedMotion: 'reduce' });
  await calm.page.click('#see-all');
  const still = (await state(calm.page)).field;
  check('reduced motion shows the settled field at once', still.settled && (await calm.page.locator('#flight').count()) === 0);
  await calm.context.close();
}

// A score as the report words it, worked out here from the stored numbers.
function scoreText(half, levels) {
  if (!half) return 'no score';
  const first = levels[0], last = levels[levels.length - 1], word = (n) => (n < first ? `below ${first}` : n > last ? `above ${last}` : n.toFixed(1));
  const range = word(half.lo) === word(half.hi) ? word(half.lo) : `${word(half.lo)} to ${word(half.hi)}`;
  return half.middle && range.includes(' to ') ? `${half.state === 'on' ? half.steps.toFixed(1) : word(half.state === 'below' ? 0 : Infinity)} (${range})` : range;
}

const UNIT = 'Task length finished half the time (steps)';
const NO_COMPARISON = 'The scoring makes no comparison of these two.';
const CEILING = "The checker's pick is a ceiling: the best the tries could have done had they picked perfectly.";
const PICKED = "With the checker's pick:";
const ALSO = 'Also follows from our settings:';
const EXPLAINED = ['Agents get stuck', 'Hard to choose', 'Slips add up'];     // the worlds with sentences under it
const besides = (name) => { const own = NOTES[name[0].toLowerCase() + name.slice(1)]?.beside; return own ? [ALSO, ...own] : []; };
// The pairs of the config's `expect` that the scoring has a verdict on: a team against a baseline.
const compared = (a, b) => ['single', 'best_of_3'].includes(b) !== ['single', 'best_of_3'].includes(a) && ![a, b].some((x) => x.includes("checker's"));

// What the scoring says of the tasks of a cell, read from the run folder by this script and written as the report writes it.
const SOUND = 'Are the tasks sound?';
const RUNS = path.join(__dirname, '../../runs');
const scoredIn = new Map();
function soundOf(set, cell) {
  const { tasks, report } = tasksOf(set, cell), line = `${tasks.state}: ${tasks.why}.`;
  if (!report.includes(`**${SOUND}** ${line}`)) throw new Error(`${set.id}: the report does not say "${line}"`);
  return line;
}
// The one answer of the scoring that says not to trust a cell, which is the one its report opens with.
const warnedOf = (set, cell) => tasksOf(set, cell).tasks.state === 'does not fall';
function tasksOf({ id }, { kind, budget }) {
  if (!scoredIn.has(id)) {
    const folder = path.join(RUNS, id === 'practice' ? 'practice-toy' : id.startsWith('world-') ? id : `practice-${id}`);
    const read = (name) => fs.readFileSync(path.join(folder, name), 'utf8');
    scoredIn.set(id, { reveal: JSON.parse(read('experiment.json')).settings.reveal, cells: JSON.parse(read('scores.json')).cells, report: read('report.md') });
  }
  const { reveal, cells, report } = scoredIn.get(id), { tasks } = cells.find((c) => c.ladder.endsWith(` ${kind}`) && c.budget_usd === budget && c.reveal === reveal);
  return { tasks, report };
}

// In all runs, over the scores and the verdicts: whether the tasks are sound, and of runs with the steps given what they are for.
async function beforeScores(page, size, set) {
  const { field } = await state(page), where = `${set.name}, ${field.kind} $${field.budget}`;
  const seen = await page.evaluate(() => {
    const at = (q) => document.querySelector(q), top = (e) => e.getBoundingClientRect().top + scrollY;
    const look = (e) => {
      const css = getComputedStyle(e);
      let solid = 1;
      for (let x = e; x; x = x.parentElement) solid *= +getComputedStyle(x).opacity;
      return [parseFloat(css.fontSize), css.color, css.fontWeight, solid];
    };
    const said = (q) => { const e = at(q); return e.checkVisibility() ? e.innerText.replace(/\s+/g, ' ').trim() : null; };
    const line = at('#tasks-sound'), over = at('#over-scores'), verdict = at('#verdicts .verdict');
    return { line: said('#tasks-sound'), over: said('#over-scores'), looks: [line, line.lastElementChild, over].filter((e) => e.checkVisibility()).map(look), verdict: verdict && look(verdict),
      bottom: line.getBoundingClientRect().bottom + scrollY, below: Math.min(...['#labels .score', '#field-side h2'].map((q) => top(at(q)))) };
  });
  check(`${where}: whether the tasks are sound is said word for word as in the report, before the scores and the verdicts, on the first screen`, seen.line === `${SOUND} ${soundOf(set, field)}` && seen.bottom <= seen.below && seen.bottom < size.height, seen);
  const usual = seen.verdict ?? [15, 'rgb(232, 238, 252)', '400', 1], heavy = usual.with(2, '600'), own = warnedOf(set, field) ? heavy : usual;
  check(`${where}: as large and as bright as the verdicts, and as heavy, or heavier where it is a warning`, seen.looks.every((x, i) => JSON.stringify(x) === JSON.stringify(i < 2 ? own : usual)), seen);
  const diagnosis = set.info?.about.find((x) => x.includes('for diagnosis only')) ?? null;
  check(`${where}: ${diagnosis ? 'and that these runs are for diagnosis, in the words of the card, with nothing opened' : 'nothing is said of diagnosis'}`, seen.over === diagnosis && !!diagnosis === set.name.endsWith('steps given'), seen.over);
}

// All runs of one set, which is open: its scores, and in a world what we set up beside what the scoring says.
async function setField(page, size, set) {
  const phone = size.width < 900, tidy = (x) => x.replace(/\s+/g, ' ').trim();
  const index = await page.evaluate(() => { const { runs, scores, levels, setups } = theIndex(); return { runs, scores, levels, setups: setups.map((x) => x.id) }; });
  const { field } = await state(page), cell = index.scores[`${field.kind}|${field.budget}`];
  const value = (id, ceiling) => scoreText(ceiling ? cell.setups[id].ceiling.half : cell.setups[id].half, index.levels);
  const see = (q) => page.locator(q).isVisible();

  const scores = await page.locator('#labels .score').evaluateAll((all) => all.map((e) => ['.name', '.value', '.ceiling'].map((q) => e.querySelector(q)?.textContent.replace(/\s+/g, ' ').trim() ?? null)));
  if (!set.world) check(`${set.name}: the lights carry only how far to trust the scores`, (await page.locator('#lights').getAttribute('aria-describedby')) === `${set.info?.over_scores ? 'over-scores ' : ''}tasks-sound`);
  await beforeScores(page, size, set);
  check(`${set.name}: a score for each setup, and the checker's pick under the tries' own`, JSON.stringify(scores) === JSON.stringify(index.setups.map((id) => [SETUPS[id], value(id),
    cell.setups[id].ceiling ? `${PICKED} ${value(id, true)}` : null])) && scores.filter((x) => x[2]).length === 1, scores);
  check(`${set.name}: the checker's pick is said to be a ceiling`, (await page.locator('.title').innerText()).includes(CEILING));
  const laid = await page.evaluate(() => {
    const box = (e) => e.getBoundingClientRect(), all = [...document.querySelectorAll('#labels .score')], axis = box(document.querySelector('#labels .scale'));
    const plot = box(document.querySelector('#plot'));
    const parts = all.map((e) => [...e.querySelectorAll('.name, .value, .ceiling')].map(box));
    return { below: parts[0][0].top >= axis.bottom - 1, apart: parts.slice(1).every((p, i) => p[0].top >= Math.max(...parts[i].map((b) => b.bottom)) - 1),
      inside: Math.max(...parts[parts.length - 1].map((b) => b.bottom)) <= box(document.querySelector('#sheet')).bottom,
      across: parts.flat().every((b) => b.left >= plot.left && b.right <= Math.min(plot.right, innerWidth)),
      clear: innerWidth < 900 || parts.flat().every((b) => b.right <= box(document.querySelector('#lights')).left + 214) };
  });
  check(`${set.name}: the scores touch neither one another nor the axis, and are whole`, Object.values(laid).every(Boolean), laid);

  if (!set.world) {
    const title = set.info ? `All runs: ${set.name}` : 'All runs', words = await page.locator('#field').innerText();
    check(`${set.name}: nothing is said to be set up`, !(await see('#set-up')) && !(await see('#field-first')) && (await see('#about-world')) === !!set.info
      && tidy(await page.locator('#title').innerText()) === title && !words.includes('We set this') && !words.includes('What we set up'), title);
    if (!set.info) return;
    for (const [i, kind] of ['loose', 'tight'].entries()) for (const [j, budget] of ['0.15', '0.50'].entries()) {
      await page.click(`#field-kinds button[value="${kind}"]`);
      await page.click(`#field-budgets button[value="${budget}"]`);
      await page.waitForFunction(() => Race.app.state().field.settled, null, { timeout: 5000 });
      const now = (await state(page)).field, own = index.scores[`${kind}|${budget}`], where = `${set.name}, ${kind} $${budget}`;
      check(`${where}: it is what all runs shows`, now.kind === kind && now.budget === budget && now.lights === index.runs.filter((r) => r[1] === i && r[2] === j).length, now);
      const said = (await page.locator('#verdicts li').evaluateAll((all) => all.map((e) => e.innerText))).map(tidy), some = Object.keys(own.verdicts).length > 0;
      check(`${where}: the verdicts and notes are the scoring's own, or it says that there are none`, JSON.stringify(said) === JSON.stringify(index.setups.filter((id) => own.verdicts[id] || own.notes[id].length)
        .map((id) => [SETUPS[id], own.verdicts[id], own.notes[id].length && `The scoring's note: ${own.notes[id].join('; ')}.`].filter(Boolean).join(' '))) && await see('#no-verdicts') === !some, said);
      check(`${where}: what "not resolved" means is said only where there are verdicts`, await see('#not-resolved') === some);
      await beforeScores(page, size, set);
    }
    check(`${set.name}: the words under the lights are true of the number of runs`, (await page.locator('#field-note').innerText()) === 'Each light is one recorded run of a simulated agent team. Every level has 5 runs of each setup.'
      && cell.setups.single.runs.every((n) => n === 5), await page.locator('#field-note').innerText());
    const [w0, i0] = await noSideScroll(page);
    check(`${set.name}: no sideways scroll in all runs`, w0 <= i0, [w0, i0]);
    await fromField(page, size, set);
    return;
  }
  check(`${set.name}: the heading names the world`, tidy(await page.locator('#title').innerText()) === `All runs: ${set.name}`, await page.locator('#title').innerText());
  check(`${set.name}: its one kind and budget are text`, tidy(await page.locator('#field-choose').innerText()) === `Kind of task Loose Money for each team $${field.budget}`
    && (await page.locator('#field-choose button').count()) === 0);
  const { expect } = CONFIG.worlds[set.name[0].toLowerCase() + set.name.slice(1)];
  // On short tasks the counts of the runs at the first three levels stand there, not the scores, which are task lengths.
  const short = (id) => { const own = index.runs.filter((x) => index.setups[x[0]] === id && x[3] < 3); return `${SETUPS[id]} finished ${own.filter((x) => x[5] === 0).length} of ${own.length}`; };
  const under = ([a, relation, b]) => (relation.includes('short') ? [`On tasks of ${index.levels[0]}, ${index.levels[1]} and ${index.levels[2]} steps: ${short(a)}, ${short(b)}.`, NO_COMPARISON] : compared(a, b) ? [] : [`${UNIT}:`, ...[a, b].map((x) => {
    const id = x.split(' ')[0], ceiling = x.includes("checker's");
    return `${SETUPS[id]} ${ceiling ? `${PICKED} ` : ''}${value(id, ceiling)}`;
  }), NO_COMPARISON]);
  const wanted = set.world.planted.map((x, i) => [x, ...under(expect[i])].join(' '));
  const items = (await page.locator('#set-up li').evaluateAll((all) => all.map((e) => e.innerText))).map(tidy);
  check(`${set.name}: what we set up, with the two scores where the scoring compares nothing`, JSON.stringify(items) === JSON.stringify(wanted)
    && (await page.locator('#set-up h2').innerText()) === 'What we set up' && (await page.locator('#set-up > p').innerText()) === PLANTED, items);
  const [own] = NOTES[set.name[0].toLowerCase() + set.name.slice(1)].changed, block = tidy(await page.locator('#set-up').innerText());
  check(`${set.name}: after that, what was changed after a first look`, block === ['What we set up', ...wanted, PLANTED, ...besides(set.name), 'Changed after a first look:', own].join(' '), block);
  const also = EXPLAINED.includes(set.name);
  check(`${set.name}: ${also ? 'what also follows from our settings stands in the block' : 'nothing is said to follow from our settings as well'}`, besides(set.name).length > 1 === also
    && await see('#set-up-beside') === also && block.includes(ALSO) === also && (await page.locator('#set-up-beside p').evaluateAll((all) => all.map((e) => e.innerText))).join() === besides(set.name).slice(1).join(), block);
  const order = await page.evaluate(() => {
    const at = (q) => document.querySelector(q), before = (a, b) => !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
    const tidyWords = (x) => x.replace(/\s+/g, ' ').trim();
    const told = (e) => e.checkVisibility() && !e.closest('[aria-hidden="true"], [inert]'), lights = at('#lights');
    return { told: told(at('#set-up > p')) && told(at('#set-up li')), first: ['#lights', '#labels', '#field-side', '#field-table'].every((q) => before(at('#set-up'), at(q))),
      focus: document.activeElement === lights, described: tidyWords((lights.getAttribute('aria-describedby') ?? '').split(' ').map((id) => document.getElementById(id)?.textContent ?? `no #${id}`).join(' ')) };
  });
  check(`${set.name}: a screen reader meets it before any light or score, and hears with the lights, where it is put, that we set it up, what was changed and whether the tasks are sound`,
    order.told && order.first && order.focus && order.described.replace('look:', 'look: ').replace(/ +/g, ' ') === `${PLANTED} Changed after a first look: ${own} ${SOUND} ${soundOf(set, field)}`, order);
  const verdicts = (await page.locator('#verdicts li').evaluateAll((all) => all.map((e) => e.innerText))).map(tidy);
  check(`${set.name}: the verdicts are the scoring's own and no more`, JSON.stringify(verdicts) === JSON.stringify(index.setups.filter((id) => cell.verdicts[id])
    .map((id) => `${SETUPS[id]} ${cell.verdicts[id]}`)), verdicts);
  const at = await page.evaluate(() => {
    const box = (q) => { const { left, right, top, bottom } = document.querySelector(q).getBoundingClientRect(); return { left, right, top: top + scrollY, bottom: bottom + scrollY }; };
    const small = [...document.querySelectorAll('#set-up :is(li, p, span, h3), #field-first, .title p, #labels .ceiling')].filter((e) => e.checkVisibility() && parseFloat(getComputedStyle(e).fontSize) < 15);
    return { setUp: box('#set-up'), side: box('#field-side'), plot: box('#plot'), key: box('#key'), first: box('#field-first'), note: box('#set-up > p'), small: small.length };
  });
  check(`${set.name}: it stands ${phone ? 'directly above' : 'beside'} what the scoring says`, at.small === 0 && (phone ? at.setUp.bottom <= at.side.top + 1 && at.side.top - at.setUp.bottom < 24
    : at.setUp.right <= at.side.left + 1 && at.setUp.top < at.side.bottom && at.side.top < at.setUp.bottom), at);
  check(`${set.name}: that we set it up is said before the lights, on the first screen`, phone
    ? (await page.locator('#field-first').innerText()) === PLANTED && at.first.bottom <= at.key.top + 1 && at.first.bottom < size.height
    : !(await see('#field-first')) && at.note.bottom <= at.plot.top && at.note.bottom < size.height, at);
  const [wide, inner] = await noSideScroll(page);
  check(`${set.name}: no sideways scroll in all runs`, wide <= inner, [wide, inner]);

  await page.click('#as-table');
  const caption = tidy(await page.locator('#field-table caption').innerText()), table = tidy(await page.locator('#field-table').innerText());
  check(`${set.name}: the table has both, what we set up first`, caption.includes(['What we set up', ...wanted, PLANTED, ...besides(set.name), 'Changed after a first look:', own].join(' '))
    && Object.values(cell.verdicts).every((x) => table.includes(`What the scoring says ${x}`)), caption);
  await page.click('#as-table');

  await fromField(page, size, set);
}

// From all runs of a set with a card: the card, a light, its run, and the way back.
async function fromField(page, size, set) {
  const about = page.locator('#about-world'), card = page.locator('#card');
  await about.click();
  check(`${set.name}: "${set.info ? 'About these runs' : 'About this world'}" opens its card in all runs, in view`, await card.isVisible() && (await state(page)).view === 'field'
    && (await card.innerText()).includes(set.info ? set.info.made : set.world.changed[0]) && await page.evaluate(() => { const b = document.querySelector('#card').getBoundingClientRect(); return b.top >= 0 && b.top < innerHeight / 2; }));
  const [w2, i2] = await noSideScroll(page);
  check(`${set.name}: and no sideways scroll with it`, w2 <= i2, [w2, i2]);
  await page.click('#card-close');
  check(`${set.name}: and closes, back to its button`, !(await card.isVisible()) && await about.evaluate((e) => document.activeElement === e) && (await state(page)).view === 'field');

  // A light, its run, and the way back.
  await page.focus('#lights');
  for (const k of ['ArrowRight', 'ArrowRight', 'ArrowDown']) await page.keyboard.press(k);
  const { selected } = (await state(page)).field;
  const run = await page.evaluate((r) => { const ix = theIndex(), x = ix.runs[r]; return { setup: ix.setups[x[0]].id, steps: ix.levels[x[3]], task: x[4] }; }, selected.run);
  const watch = await page.locator('#watch').boundingBox();
  check(`${set.name}: "Watch this run" is in view`, watch && watch.y >= 0 && watch.y + watch.height <= size.height, watch);
  await page.click('#watch');
  await ready(page);
  let s = await state(page);
  check(`${set.name}: it opens that run in the same set`, s.set === set.id && s.view === 'race' && s.steps === run.steps && s.task === run.task && s.lanes.some((l) => l.setup === run.setup && !l.missing)
    && (await page.locator('#world').innerText()).includes(set.name) && !(await card.isVisible()), [s, run]);
  await page.click('#see-all');
  await page.waitForFunction(() => Race.app.state().field?.settled, null, { timeout: 5000 });
  await about.click();
  await page.click('#back');
  s = await state(page);
  check(`${set.name}: "Back to the race" returns to it, in the same set`, s.set === set.id && s.view === 'race' && s.task === run.task && s.steps === run.steps && !(await card.isVisible())
    && (await page.locator('#title').innerText()) === 'The race' && await about.isVisible());
  await page.click('#see-all');
  await about.click();
  await page.click('#card-watch');
  s = await state(page);
  check(`${set.name}: "Watch the race" on the card there plays the race`, s.view === 'race' && s.playing && s.set === set.id && !(await card.isVisible()));
  await page.click('#see-all');
}

const REAL = ['Coding tasks', 'Coding tasks, steps given', 'Lean proofs', 'Lean proofs, steps given'];
const SET_NAMES = ['Practice run', ...REAL, 'Plain', 'Long conversations tire', 'Agents get stuck', 'Shared blind spots', 'Hard to choose', 'Slips add up'];
const PLANTED = 'We set this world up to produce this pattern. It shows what the benchmark can see, not how real agents behave.';
const SETUPS = {
  single: 'Single agent', manager: 'Manager + workers', best_of_3: 'Three separate tries', manager_cheap_workers: 'Manager + cheap workers',
  single_clears_memory: 'Single agent, clears its memory',
};
const NOTES = JSON.parse(fs.readFileSync(path.join(__dirname, '../../configs/world-notes.json'), 'utf8'));
const CONFIG = JSON.parse(fs.readFileSync(path.join(__dirname, '../../configs/practice-worlds.json'), 'utf8'));

// Choosing a world: its control, its card, and a race in every set.
async function worlds(browser, size) {
  const { page, errors, context } = await open(browser, size);
  const phone = size.width < 900, world = page.locator('#world'), card = page.locator('#card'), about = page.locator('#about-world');
  const focused = (selector) => page.evaluate((s) => document.activeElement.matches(s), selector);
  const shown = (id) => page.waitForFunction((x) => Race.app.state().set === x && Race.app.state().lanes.length === 3, id, { timeout: 5000 });
  const choose = async (name) => {
    await world.click();
    await page.locator('#worlds').getByRole('button', { name, exact: true }).click();
    await shown(await page.evaluate((n) => Race.get('sets').find((x) => x.name === n).id, name));
  };
  const lines = async (locator) => (await locator.innerText()).split('\n').map((x) => x.trim()).filter(Boolean);
  const sets = await page.evaluate(() => Race.get('sets'));

  let s = await state(page);
  check('the page opens with the practice run, which has no card', s.set === 'practice' && (await world.innerText()).replace(/\s+/g, ' ') === 'Runs Practice run'
    && !(await card.isVisible()) && !(await about.isVisible()), [s.set, await world.innerText()]);
  await world.focus();
  await page.keyboard.press('Enter');
  check('the Runs button opens the choice', (await world.getAttribute('aria-expanded')) === 'true' && await page.locator('#worlds').isVisible());
  check('of the five recorded sets and the six worlds, in order', JSON.stringify(await page.locator('#worlds button').allInnerTexts()) === JSON.stringify(SET_NAMES),
    await page.locator('#worlds button').allInnerTexts());
  const groups = await page.locator('#worlds').getByRole('group').evaluateAll((all) => all.map((e) => [e.querySelector('h2').innerText, [...e.querySelectorAll('button')].map((b) => b.innerText)]));
  check('under two headings', JSON.stringify(groups) === JSON.stringify([['Recorded runs', SET_NAMES.slice(0, 5)], ['Practice worlds', SET_NAMES.slice(5)]]), groups);
  check('which name their groups for a screen reader, in a list named as its button', (await page.getByRole('group', { name: 'Recorded runs', exact: true }).getByRole('button').count()) === 5
    && (await page.getByRole('group', { name: 'Practice worlds', exact: true }).getByRole('button').count()) === 6 && (await page.getByRole('group', { name: 'Runs', exact: true }).getByRole('button').count()) === 11);
  const boxes = await page.locator('#worlds button').evaluateAll((all) => all.map((e) => {
    const b = e.getBoundingClientRect();
    return b.width >= 44 && b.height >= 44 && b.left >= 0 && b.right <= innerWidth && b.bottom <= innerHeight && document.elementFromPoint(b.left + 9, b.top + 22) === e;
  }));
  check('each at least 44 px and in view', boxes.length === SET_NAMES.length && boxes.every(Boolean), boxes);
  check('the one shown is marked', JSON.stringify(await page.locator('#worlds [aria-current="true"]').allInnerTexts()) === '["Practice run"]');
  await page.keyboard.press('Escape');
  check('Escape closes it, back to its button', !(await page.locator('#worlds').isVisible()) && await focused('#world'));

  // In the middle of a race of the practice run, with a setup that no world has, by the keyboard.
  await page.locator('.lane select').nth(1).selectOption('manager_cheap_workers');
  await page.locator('.lane .sim').first().evaluate((e) => { e.click(); e.click(); });       // the note now lies in a lane, which goes with the set
  await page.evaluate(() => { Race.app.seek(0.6); Race.app.play(); });
  await world.focus();
  await page.keyboard.press('Enter');
  await page.keyboard.press('Tab');
  await page.keyboard.press('ArrowDown');
  check('the arrows move among the sets', await focused('#worlds button[value="code"]'));
  for (let i = 0; i < 4; i++) await page.keyboard.press('ArrowDown');
  check('and from one group into the next', await focused('#worlds button[value="world-plain"]'));
  const between = await page.evaluate(() => {
    document.activeElement.click();                 // what a press of Enter does; then the page as it is before the world's file has come
    const text = (q) => [...document.querySelectorAll(q)].map((e) => e.textContent).join('');
    const { playing, lanes, captions, u } = Race.app.state();
    return { playing, lanes: lanes.length, captions: captions.length, u, words: text('.lane .count, .lane .words, .lane .left, .lane .story, #board .money, #board .result, #about, #which, #ticks'),
      names: text('.lane select, .lane option, #board .name') + document.querySelector('#lanes').outerHTML, caption: text('#caption'), ticks: document.querySelectorAll('#ticks i').length };
  });
  const dark = await lit(page);
  check('choosing a world stops the race and takes all of it off the screen at once', !between.playing && !between.lanes && !between.captions && between.u === 0
    && between.words === '' && between.ticks === 0 && between.caption === INTRO, between);
  const old = Object.values(SETUPS).filter((x) => between.names.includes(x));
  check("and no old lane name stands under the new world's name", old.length === 0, old);
  await shown('world-plain');
  s = await state(page);
  check("the world's first race is there, at its start", s.set === 'world-plain' && s.kind === 'loose' && s.budget === '0.40' && s.steps === 13 && s.u === 0
    && s.lanes.every((l) => l.right === 0), s);
  check('it waits while the card is read', !s.playing);
  check("the keyboard is put on the card's name, so that a screen reader reads the card", await focused('#card-name') && (await page.locator('#card-name').getAttribute('tabindex')) === '-1'
    && (await page.locator('#card-name').innerText()) === 'Plain', await page.evaluate(() => document.activeElement.id));
  await page.keyboard.press('Space');
  check('Space plays from there, closes the card and goes to the play button', (await state(page)).playing && !(await card.isVisible()) && await focused('#play'));
  await page.evaluate(() => { Race.app.pause(); Race.app.seek(0); });
  await about.click();
  check('the header names the world', (await page.locator('#top').innerText()).includes('Plain') && (await page.locator('#about').innerText()) === '13 steps, loose, $0.40 each');
  check('nothing of the old set is left', dark.length === 3 && !(await page.evaluate(() => document.body.textContent)).includes('Manager + cheap workers')
    && JSON.stringify(s.lanes.map((l) => l.setup)) === '["single","manager","best_of_3"]' && s.captions.length > 0
    && (await page.locator('.lane').count()) === 3 && (await page.locator('#board li').count()) === 3);
  await page.click('#badge');
  check('the badge still opens its note', await page.locator('#badge-note').isVisible() && (await page.locator('#badge-note p').innerText()) === NOTE);
  await page.click('#badge-close');

  // The card, for every world, as it opens by itself the first time.
  for (const set of sets) {
    if (!set.world) continue;
    if (set.name !== 'Plain') await choose(set.name);         // which is open
    const own = NOTES[set.name[0].toLowerCase() + set.name.slice(1)], { note = null, expect } = CONFIG.worlds[set.name[0].toLowerCase() + set.name.slice(1)];
    check(`${set.name}: the card opens by itself`, await card.isVisible() && (await about.getAttribute('aria-expanded')) === 'true');
    const all = await lines(card), first = all.at(-1) === 'More below' && EXPLAINED.includes(set.name) ? all.slice(0, -1) : all, { planted } = set.world;        // the cue of a card that goes on
    check(`${set.name}: it says what is different, what we set up, and that it is no finding`, planted.length === expect.length
      && planted.every((x) => x.startsWith('We set this up so that ') && x.includes('should')) && JSON.stringify(first) === JSON.stringify([set.name, 'Close', own.about[0],
        ...planted, PLANTED, ...besides(set.name), 'Changed after a first look:', own.changed[0], 'Watch the race', 'More about this world']), first);
    const also = EXPLAINED.includes(set.name), [has, words] = [await page.locator('#card-beside').isVisible(), await card.innerText()];
    check(`${set.name}: the card ${also ? 'says' : 'has nothing on'} what also follows from our settings`, has === also && words.includes(ALSO) === also && besides(set.name).length > 1 === also, words);
    if (also) check(`${set.name}: right after the fixed sentence`, words.replace(/\s+/g, ' ').includes(`${PLANTED} ${besides(set.name).join(' ')} Changed after a first look:`), words);
    const at = await page.evaluate(() => {
      const box = (q) => document.querySelector(q).getBoundingClientRect();
      const seen = (q) => { const b = box(q), e = document.querySelector(q); return b.top >= 0 && b.bottom <= innerHeight && e.contains(document.elementFromPoint(b.left + 3, b.bottom - 3)); };
      const small = [...document.querySelectorAll('#card p, #card li')].filter((e) => e.checkVisibility() && (parseFloat(getComputedStyle(e).fontSize) < 15 || !getComputedStyle(e).fontFamily.includes('Plex Sans')));
      return { y: scrollY, card: box('#card').top, note: box('#card-note').bottom, all: ['#card-name', '#card-about', '#card-planted', '#card-note', '#card-changed', '#more-about', '#card-watch'].map(seen), small: small.length };
    });
    // With more to say the card goes on below: then all to the fixed sentence is in view, and the card says that it goes on.
    const goes = also && await card.evaluate((e) => e.scrollHeight - e.clientHeight > 8);
    check(`${set.name}: ${phone ? 'it starts, and its fixed sentence ends, on the first screen' : `all of that ${goes ? 'to the fixed sentence ' : ''}is in view without scrolling`}`,
      at.y === 0 && at.small === 0 && (phone ? at.card < size.height && at.note < size.height : (goes ? at.all.slice(0, 4) : at.all).every(Boolean)
        && (!goes || await card.evaluate((e) => e.classList.contains('goes-on')))), at);
    const more = page.locator('#more-about');
    await more.focus();
    await page.keyboard.press('Enter');
    const rest = await lines(page.locator('#card-rest'));
    check(`${set.name}: "More about this world" opens the rest, the recorded note word for word`, (await more.getAttribute('aria-expanded')) === 'true'
      && JSON.stringify(rest) === JSON.stringify([...own.about.slice(1), ...(own.changed.length > 1 ? ['Changed after a first look:', ...own.changed.slice(1)] : []),
        ...(note ? ['As recorded in the settings:', note] : [])]), rest);
    const [wide, inner] = await noSideScroll(page);
    check(`${set.name}: no sideways scroll`, wide <= inner, [wide, inner]);
    await more.click();
    check(`${set.name}: and closes it`, (await more.getAttribute('aria-expanded')) === 'false' && !(await page.locator('#card-rest').isVisible()));
  }

  await page.click('#card-close');
  check('the card can be closed, back to its button', !(await card.isVisible()) && (await about.getAttribute('aria-expanded')) === 'false' && await focused('#about-world'));
  check('which is a button of at least 44 px', (await about.evaluate((e) => e.tagName)) === 'BUTTON' && (await about.boundingBox()).height >= 44 && (await about.innerText()) === 'About this world');
  await page.click('#play');
  await about.click();
  check('it opens the card again, and the race waits', await card.isVisible() && !(await state(page)).playing);
  await page.click('#card-watch');
  check('"Watch the race" closes it and plays', !(await card.isVisible()) && (await state(page)).playing && await focused('#play'));
  if (phone) check('with the lanes in view', await page.evaluate(() => document.querySelector('#lanes').getBoundingClientRect().top < innerHeight / 3));
  await choose('Plain');
  s = await state(page);
  check('a world chosen again opens with its card closed, and plays', !(await card.isVisible()) && s.playing && await about.isVisible(), s.playing);
  await choose('Practice run');
  check('the practice run has no card', !(await card.isVisible()) && !(await about.isVisible()) && (await state(page)).budget === '0.50');

  // Every set: its choices, its lanes, and its races to their end.
  for (const set of sets) {
    await page.evaluate((id) => Race.app.set(id), set.id);
    const index = await page.evaluate(() => { const { kinds, budgets, levels, setups } = theIndex(); return { kinds, budgets, levels, setups: setups.map((x) => x.id) }; });
    const controls = await page.evaluate(() => ['kinds', 'budgets', 'levels'].map((id) => {
      const group = document.getElementById(id);
      return { text: group.innerText.trim(), buttons: group.querySelectorAll('button').length, label: group.parentElement.innerText.replace(/\s+/g, ' ').trim() };
    }));
    check(`${set.name}: a single kind or budget is text with its label, not a button`, [index.kinds, index.budgets, index.levels].every((values, i) => (values.length > 1
      ? controls[i].buttons === values.length : controls[i].buttons === 0)) && (index.kinds.length > 1 || controls[0].label === 'Kind of task Loose')
      && (index.budgets.length > 1 || controls[1].label === `Money for each team $${index.budgets[0]}`), controls);
    s = await state(page);
    check(`${set.name}: the three lanes first`, JSON.stringify(s.lanes.map((l) => l.setup)) === '["single","manager","best_of_3"]', s.lanes.map((l) => l.setup));
    const offered = await page.locator('.lane select').evaluateAll((all) => all.map((e) => [...e.options].map((o) => o.text)));
    check(`${set.name}: every setup can be chosen in every lane`, offered.length === 3 && offered.every((o) => JSON.stringify(o) === JSON.stringify(index.setups.map((x) => SETUPS[x]))), offered);
    const wrong = await page.evaluate(async () => {
      const ix = theIndex(), off = [];
      for (const key of Object.keys(ix.races)) {
        const [k, b, n] = key.split('|');
        await Race.app.open(k, b, +n);
        for (const u of [0.3, 0.7, 1]) Race.app.seek(u);
        const end = Race.app.state();
        for (const l of end.lanes) {
          const run = ix.runs.find((r) => ix.setups[r[0]].id === l.setup && ix.kinds[r[1]] === k && ix.budgets[r[2]] === b && ix.levels[r[3]] === +n && r[4] === end.task);
          if (l.missing ? run : l.right !== run[6]) off.push([key, l.setup, l.right, run]);
        }
      }
      return off;
    });
    check(`${set.name}: at the end of a race of every level the right steps equal the index`, wrong.length === 0, wrong);
    await page.evaluate(() => { Race.app.speed(4); Race.app.seek(0.8); Race.app.play(); });
    await page.waitForFunction(() => !Race.app.state().playing && Race.app.state().u === 1, null, { timeout: 8000 });
    s = await state(page);
    check(`${set.name}: it plays to the end`, s.lanes.every((l) => ENDINGS.test(l.words)) && errors.length === 0, [s.lanes.map((l) => l.words), errors]);
    await page.click('#badge');
    check(`${set.name}: the badge and its note`, (await page.locator('#badge').innerText()) === 'Simulated agents' && (await page.locator('#badge-note p').innerText()) === NOTE);
    await page.keyboard.press('Escape');
    await page.click('#see-all');
    await page.waitForFunction(() => Race.app.state().field?.settled, null, { timeout: 5000 });
    const field = await page.evaluate(() => {
      const { field: f, kind, budget, steps, task } = Race.app.state(), ix = theIndex();
      return { lights: f.lights, runs: ix.runs.length / ix.kinds.length / ix.budgets.length, names: document.querySelectorAll('.row-name').length, dead: document.querySelectorAll('.pick button:only-child').length,
        own: f.watched.length === 3 && f.watched.every((r) => { const x = ix.runs[r]; return ix.kinds[x[1]] === kind && ix.budgets[x[2]] === budget && ix.levels[x[3]] === steps && x[4] === task; }) };
    });
    check(`${set.name}: all runs shows its runs, a row for each setup, and marks the race just watched`, (set.world || set.info ? field.lights === field.runs : field.lights > 0)
      && field.names === index.setups.length && field.own && field.dead === 0, field);
    await setField(page, size, set);
    await page.click('#back');
  }
  await page.click('#see-all');
  await choose('Hard to choose');
  check('a world chosen in all runs opens its race', (await state(page)).view === 'race' && await page.locator('#race').isVisible() && !(await page.locator('#flight').count()));

  // The setup that only one world has: a lane, a colour and a label of its own.
  await choose('Long conversations tire');
  await page.locator('.lane select').nth(1).selectOption('single_clears_memory');
  await page.evaluate(() => Race.app.seek(0.5));
  const own = await page.evaluate(() => [...document.querySelectorAll('.lane')].map((e) => {
    const who = e.querySelector('.who'), count = e.querySelector('.count'), a = who.getBoundingClientRect(), b = count.getBoundingClientRect(), css = getComputedStyle(who);
    const pen = document.createElement('canvas').getContext('2d');
    pen.font = `${css.fontWeight} ${css.fontSize} ${css.fontFamily}`;
    return { setup: e.dataset.setup, label: who.selectedOptions[0].text, colour: css.color, apart: b.left >= a.right && b.right <= innerWidth && b.height <= 44,
      whole: pen.measureText(who.selectedOptions[0].text).width <= who.clientWidth - parseFloat(css.paddingRight) + 1 };
  }));
  check('"Single agent, clears its memory" is a setup of its own', own[1].setup === 'single_clears_memory' && own[1].label === SETUPS.single_clears_memory
    && new Set(own.map((l) => l.colour)).size === 3 && own.every((l) => l.apart && l.whole), own);
  check('and is drawn', (await lit(page)).every((n) => n > 200) && (await state(page)).lanes[1].drawn.agents.every((a) => a.i >= 0));
  if (phone) {
    await page.locator('.lane .open').nth(1).click();
    await page.evaluate(() => Race.app.set('world-plain'));
    check('a change of world leaves the full screen lane, and keeps the caption', (await page.locator('.lane.focus').count()) === 0
      && await page.evaluate(() => document.querySelector('#caption').parentElement.id === 'side' && !document.querySelector('#top').inert && !document.querySelector('#choose').inert));
  }

  // Two worlds chosen in a row: the later one stays. One whose file does not come: the page says so, and Play tries again.
  await page.evaluate(() => Promise.all([Race.app.set('world-hard-to-choose'), Race.app.set('world-shared-blind-spots')]));
  s = await state(page);
  check('of two worlds chosen at once the last is shown', s.set === 'world-shared-blind-spots' && s.lanes.length === 3 && (await world.innerText()).includes('Shared blind spots'), s.set);
  await page.evaluate(() => {
    const load = Race.load;
    Race.load = () => Promise.reject(new Error('gone'));
    return Race.app.set('world-plain').finally(() => { Race.load = load; });
  });
  check('a world that does not load is told, with nothing of the one before', (await page.locator('#problem').innerText()) === 'These runs could not be loaded.'
    && (await page.locator('.lane').count()) === 0 && (await world.innerText()).includes('Plain') && !(await state(page)).playing);
  await page.click('#play');
  await shown('world-plain');
  check('Play loads it again', !(await page.locator('#problem').isVisible()) && (await page.locator('.lane').count()) === 3);
  check('no errors in the worlds', errors.length === 0, errors);
  await context.close();
}

const MADE = "No model wrote this. A simulated agent hands in the task's own answer for a step, or one of the wrong versions made with the task.";

// The sets of runs on real tasks: how each opens, its card, and a race of every kind, budget and length played to its end.
async function realTasks(browser, size) {
  const { page, errors, context } = await open(browser, size);
  const phone = size.width < 900, card = page.locator('#card'), about = page.locator('#about-world');
  const focused = (selector) => page.evaluate((s) => document.activeElement.matches(s), selector);
  const lines = async (q) => (await page.locator(q).innerText()).split('\n').map((x) => x.trim()).filter(Boolean);
  const choose = async (name) => {
    await page.click('#world');
    await page.locator('#worlds').getByRole('button', { name, exact: true }).click();
    await page.waitForFunction((n) => document.querySelector('#world b').textContent === n && Race.app.state().lanes.length === 3, name, { timeout: 5000 });
  };
  const sets = (await page.evaluate(() => Race.get('sets'))).filter((s) => s.info);
  check('there are four sets of runs on real tasks, by name', JSON.stringify(sets.map((s) => s.name)) === JSON.stringify(REAL), sets.map((s) => s.name));
  const code = ['index.html', 'js/core.js', 'js/app.js', 'js/state.js', 'js/draw.js', 'js/field.js', 'js/captions.js', 'js/texts.js'].map((f) => fs.readFileSync(path.join(__dirname, '..', f), 'utf8')).join();
  const copied = sets.flatMap((s) => [s.name, s.info.made, ...s.info.about, ...s.info.more]).filter((x) => code.includes(x));
  check("nothing about them is written into the page's code", copied.length === 0, copied);

  for (const set of sets) {
    await choose(set.name);
    let s = await state(page);
    check(`${set.name}: it opens with its card, and the race waits at its start`, await card.isVisible() && s.set === set.id && !s.playing && s.u === 0 && s.lanes.length === 3);
    check(`${set.name}: the keyboard is on the card's name`, await focused('#card-name') && (await page.locator('#card-name').innerText()) === set.name);
    check(`${set.name}: its button is "About these runs", at least 44 px`, (await about.innerText()) === 'About these runs' && (await about.getAttribute('aria-expanded')) === 'true' && (await about.boundingBox()).height >= 44);
    const first = (await lines('#card')).filter((x) => x !== 'More below'), lead = set.info.about;
    check(`${set.name}: the card says what the tasks are, then who made the texts, word for word`, set.info.made === MADE
      && JSON.stringify(first) === JSON.stringify([set.name, 'Close', ...lead, MADE, 'Watch the race', 'More about these runs']), first);
    check(`${set.name}: and at once that tasks and checkers are real and the agents are not`, lead.some((x) => /^The tasks and the checkers? are real; the agents are simulated/.test(x)), lead);
    const inView = await page.evaluate(() => [...document.querySelectorAll('#card-about p')].filter((e) => {
      const b = e.getBoundingClientRect();
      return e.checkVisibility() && [[b.left + 2, b.top + 3], [b.left + 2, b.bottom - 3]].every(([x, y]) => e.contains(document.elementFromPoint(x, y)));
    }).map((e) => e.innerText));
    const given = ['The agents were told the steps: ', 'so these runs are for diagnosis only.'].map((x) => inView.some((y) => y.includes(x)));
    check(`${set.name}: ${set.name.endsWith('steps given') ? 'that the agents were told the steps, and that it is for diagnosis, is in view as the card opens' : 'it does not say that the agents were told the steps'}`,
      given.every((x) => x === set.name.endsWith('steps given')) && !set.info.more.some((x) => /told the steps|diagnosis/.test(x)), inView);
    const at = await page.evaluate(() => {
      const made = document.querySelector('#card-made'), b = made.getBoundingClientRect(), css = getComputedStyle(made);
      return { y: scrollY, dashed: css.borderTopStyle, size: parseFloat(css.fontSize), top: b.top, bottom: b.bottom,
        seen: [[b.left + 3, b.top + 3], [b.right - 3, b.bottom - 3], [b.left + 3, b.bottom - 3]].every(([x, y]) => made.contains(document.elementFromPoint(x, y))) };
    });
    check(`${set.name}: that sentence is whole on the first screen, set apart by the dashed frame`, at.y === 0 && at.seen && at.dashed === 'dashed' && at.size >= 15 && at.bottom <= size.height, at);
    const names = await page.evaluate(() => [...document.querySelectorAll('#top *, #race *')].filter((e) => e.checkVisibility() && !e.closest('#worlds')).map((e) => e.getAttribute('aria-label') ?? '').join() + document.querySelector('#race').innerText);
    check(`${set.name}: nothing on the page calls it a world, or says that we set up a pattern`, !/world|We set|settings:/i.test(names), names);
    const way = [];
    for (let i = 0; i < 3; i++) { await page.keyboard.press('Tab'); way.push(await page.evaluate(() => document.activeElement.id)); }
    check(`${set.name}: Tab goes through the card`, way.join(' ') === 'card-close card-watch more-about', way);
    await page.keyboard.press('Enter');
    check(`${set.name}: "More about these runs" opens the other sentences`, (await page.locator('#more-about').getAttribute('aria-expanded')) === 'true'
      && JSON.stringify(await lines('#card-rest')) === JSON.stringify(set.info.more), await lines('#card-rest'));
    const [wide, inner] = await noSideScroll(page);
    check(`${set.name}: no sideways scroll`, wide <= inner, [wide, inner]);
    await page.click('#card-close');
    check(`${set.name}: the card closes, back to its button`, !(await card.isVisible()) && await focused('#about-world'));
    const small = await page.evaluate(() => [...document.querySelectorAll('button, select, input')].filter((e) => e.checkVisibility()).map((e) => [e.id || e.textContent, e.getBoundingClientRect()])
      .filter(([, b]) => b.width < 44 || b.height < 44 || b.left < 0 || b.right > innerWidth).map(([n]) => n));
    check(`${set.name}: every control is whole and at least 44 px`, small.length === 0, small);

    const races = await page.evaluate(() => Object.keys(theIndex().races)), off = [];
    check(`${set.name}: it has races of 3, 4, 6 and 9 steps for two kinds and two budgets`, JSON.stringify(races) === JSON.stringify(['loose', 'tight'].flatMap((k) => ['0.15', '0.50'].flatMap((b) => [3, 4, 6, 9].map((n) => `${k}|${b}|${n}`)))), races);
    for (const key of races) {
      await page.evaluate(async (x) => {
        const [k, b, n] = x.split('|');
        await Race.app.open(k, b, +n);
        Race.app.speed(4);
        Race.app.seek(0.97);
        Race.app.play();
      }, key);
      await page.waitForFunction(() => !Race.app.state().playing && Race.app.state().u === 1, null, { timeout: 8000 });
      off.push(...await page.evaluate((x) => {
        const [k, b, n] = x.split('|'), ix = theIndex(), end = Race.app.state(), ends = [/^Finished/, /^Handed in a wrong answer/, /^Out of money/];
        return end.lanes.flatMap((l) => {
          const run = ix.runs.find((r) => ix.setups[r[0]].id === l.setup && ix.kinds[r[1]] === k && ix.budgets[r[2]] === b && ix.levels[r[3]] === +n && r[4] === end.task);
          return run && !l.missing && l.right === run[6] && ends[run[5]].test(l.words) ? [] : [[x, l.setup, l.right, l.words, run]];
        });
      }, key));
    }
    check(`${set.name}: each of these ${races.length} races plays to its end, as the index has it`, races.length === 16 && off.length === 0, off);
    await page.evaluate(() => Race.app.speed(1));
  }

  // Between the two kinds of card nothing is left of the other.
  await choose('Plain');
  check('the card of a world after that has nothing of these runs', !(await card.innerText()).includes('No model wrote') && (await about.innerText()) === 'About this world' && (await card.innerText()).includes(PLANTED)
    && (await page.locator('#more-about').innerText()) === 'More about this world');
  await choose(REAL[0]);
  check('a set chosen again opens with its card closed, and plays', !(await card.isVisible()) && (await state(page)).playing);
  await about.click();
  check('its button opens the card, and the race waits', await card.isVisible() && !(await state(page)).playing && !(await card.innerText()).includes(PLANTED));
  await page.click('#card-watch');
  check('"Watch the race" closes it and plays', !(await card.isVisible()) && (await state(page)).playing && await focused('#play'));
  if (phone) check('with the lanes in view', await page.evaluate(() => document.querySelector('#lanes').getBoundingClientRect().top < innerHeight / 3));
  if (!phone) {
    await page.setViewportSize({ width: 950, height: 800 });
    const look = () => page.evaluate(() => [getComputedStyle(document.querySelector('#world')).fontSize, getComputedStyle(document.querySelector('#about-world')).paddingLeft]);
    const of = await look();
    await choose('Plain');
    check('at 950 px only these sets have a smaller name and a tighter button, not the worlds', JSON.stringify([of, await look()]) === '[["16px","8px"],["17px","10px"]]', [of, await look()]);
    await page.setViewportSize(size);
  }
  await choose('Practice run');
  check('the practice run still has no card', !(await card.isVisible()) && !(await about.isVisible()));
  check('no errors in these sets', errors.length === 0, errors);
  await context.close();
}

// The panel `What it wrote`: the text that stood for a step at the race's moment. What it must show is worked out here from
// the data files; that those hold the run folder's texts is for the exporter's tests.
async function wrote(browser, size) {
  const { page, errors, context } = await open(browser, size, { reducedMotion: 'reduce' });
  const phone = size.width < 900, panel = page.locator('#wrote'), button = (i) => page.locator('.lane .wrote').nth(i);
  const text = (id) => page.locator(`#wrote-${id}`).textContent();
  const press = (id) => page.locator(`#wrote-${id}`).evaluate((e) => e.click());         // the tests' own click waits for a button at its end
  const focused = (selector) => page.evaluate((s) => document.activeElement.matches(s), selector);
  const seek = (u) => page.evaluate((x) => Race.app.seek(x), u);
  const race = async (set, kind, budget, steps, task) => {
    await page.evaluate(async (a) => {
      if (Race.app.state().set !== a[0]) await Race.app.set(a[0]);
      if (!document.querySelector('#card').hidden) document.querySelector('#card-close').click();
      await Race.app.open(...a.slice(1));
      Race.app.pause();
    }, [set, kind, budget, steps, task]);
  };
  const here = () => page.evaluate(() => {
    const s = Race.app.state(), id = `${s.kind}|${s.budget}|${s.steps}`, { runs } = Race.get(`${s.set}|${id}`).tasks[s.task], { setup, scope, step } = s.wrote;
    const t = s.u * Math.max(...s.lanes.map((l) => runs[l.setup]?.wall ?? 0)), so = runs[setup].texts[scope][step].filter(([when]) => when <= t);
    const show = (q) => { const e = document.querySelector(`#wrote-${q}`); return e.checkVisibility() ? e.textContent : null; };
    return { ...s.wrote, is: s.lanes.find((l) => l.setup === setup).steps[scope][step], count: so.length, due: so.length ? Race.get(`${s.set}|texts|${id}`)?.[so.at(-1)[1]] : null,
      text: show('text'), version: show('version'), state: show('state'), none: show('none'), loading: show('loading'), failed: show('failed'), line: show('step'), over: s.lanes.find((l) => l.setup === setup).words !== '', heading: show('asked'), role: runs[setup].agents[runs[setup].ev.find((e) => e[0] === 'c')[3]].role, asked: Race.get(`${s.set}|texts|${id}`)?.[runs[setup].asked], marks: theIndex().marks };
  });
  const SAYS = { 1: 'A step that is right', 3: 'Wrong, caught by a check', 4: 'Wrong, caught by the final check', 5: 'Right by itself, but a step it builds on is wrong or missing' };
  const good = (h) => h.line.startsWith(`Step ${h.step + 1} of `) && h.loading === null && h.failed === null && (h.count === 0 ? h.none === (h.over ? 'Nothing was handed in for this step.' : 'Nothing handed in for this step yet.') && h.text === null && h.version === null && h.state === null
    : h.none === null && h.due.length > 0 && h.text === h.due && h.version === `Version ${h.count}`
      && h.state === (SAYS[h.is] ?? (h.marks ? 'Passed the checks an agent sees, but wrong' : 'Wrong, but no check has marked it')));

  // Goes on with Tab or Shift+Tab until the page ends; what it reached, and which of that something else lies over.
  const walk = async (keys) => {
    const stops = [], under = [];
    for (let i = 0; i < 60; i++) {
      await page.keyboard.press(keys);
      const at = await page.evaluate(async () => {
        await new Promise((done) => { requestAnimationFrame(() => requestAnimationFrame(done)); });
        const e = document.activeElement, b = e.getBoundingClientRect(), y = (Math.max(b.top, 0) + Math.min(b.bottom, innerHeight)) / 2;
        return e === document.body ? null : { name: e.id || e.value || e.className, clear: e.contains(document.elementFromPoint((b.left + b.right) / 2, y)) };
      });
      if (!at) break;
      stops.push(at.name);
      if (!at.clear) under.push(at.name);
    }
    return { stops, under };
  };

  await page.evaluate(() => Race.app.pause());
  check('the practice run has no button for texts', (await page.locator('.lane .wrote:visible').count()) === 0);
  for (const [set, task] of [['code', 2], ['lean', 0]]) {
    await race(set, 'loose', '0.50', 9, task);
    await seek(0.35);
    const u = (await state(page)).u;
    check(`${set}: each lane has the button`, (await page.locator('.lane .wrote:visible').count()) === 3);
    for (let i = 0; i < 3; i++) {
      await button(i).click();
      await page.waitForFunction(() => document.querySelector('#wrote-prompt').textContent !== '');
      const at = await here(), setup = (await state(page)).lanes[i].setup;
      check(`${set}, lane ${i + 1}: it opens on the lane's own text, on its heading, and leaves the race where it was`, await panel.isVisible() && at.setup === setup && good(at) && await focused('#wrote-title')
        && (await button(i).getAttribute('aria-expanded')) === 'true' && (await state(page)).u === u, at);
      const fits = await page.evaluate(() => {
        const box = (q) => document.querySelector(q).getBoundingClientRect(), made = document.querySelector('#wrote-made'), m = box('#wrote-made'), p = box('#wrote'), bar = box('#play'), pre = document.querySelector('#wrote-text');
        const seen = (e, b) => [[b.left + 3, b.top + 3], [b.right - 3, b.bottom - 3]].every(([x, y]) => e.contains(document.elementFromPoint(x, y)));
        return { made: seen(made, m) && document.querySelector('#wrote').scrollTop === 0, words: made.textContent === Race.get('sets').find((s) => s.id === Race.app.state().set).info.made, play: seen(document.querySelector('#play'), bar) || document.querySelector('#play').contains(document.elementFromPoint(bar.left + bar.width / 2, bar.top + bar.height / 2)),
          top: p.top >= box('#top').bottom - 1 && box('#top').top >= 0, wide: [document.documentElement.scrollWidth, innerWidth], size: getComputedStyle(pre).fontSize, wrap: getComputedStyle(pre).whiteSpace, font: getComputedStyle(pre).fontFamily, inside: p.left >= 0 && p.right <= innerWidth && p.bottom <= innerHeight };
      });
      check(`${set}, lane ${i + 1}: the fixed sentence is in view, the top bar and Play are clear, and nothing scrolls sideways`, fits.made && fits.words && fits.play && fits.top && fits.inside && fits.wide[0] <= fits.wide[1] && fits.size === '14px' && fits.wrap === 'pre' && fits.font.includes('IBM Plex Mono'), fits);
      const small = await page.evaluate(() => [...document.querySelectorAll('#wrote button')].filter((e) => e.checkVisibility()).map((e) => [e.id, e.getBoundingClientRect()]).filter(([, b]) => b.width < 44 || b.height < 44).map(([n]) => n));
      check(`${set}, lane ${i + 1}: its controls are at least 44 px`, small.length === 0, small);
      const tries = await page.locator('#wrote-tries button:visible').allTextContents();
      check(`${set}, lane ${i + 1}: ${i === 2 ? 'the tries can be chosen' : 'there is no choice of a try'}`, JSON.stringify(tries) === JSON.stringify(i === 2 ? ['Try 1 of 3', 'Try 2 of 3', 'Try 3 of 3'] : []), tries);

      for (let n = 0; n < 9; n++) await press('earlier');
      const first = await text('step'), off = await page.locator('#wrote-earlier').getAttribute('aria-disabled'), way = [];
      for (let n = 0; n < 9; n++) { way.push(await text('step')); await press('later'); }
      check(`${set}, lane ${i + 1}: the steps go from the first to the last and stop there`, first === 'Step 1 of 9' && off === 'true' && way.join() === Array.from({ length: 9 }, (_, n) => `Step ${n + 1} of 9`).join()
        && (await text('step')) === 'Step 9 of 9' && (await page.locator('#wrote-later').getAttribute('aria-disabled')) === 'true', [first, off, way]);
      const wrong = [], counts = new Set(), states = new Set();
      for (const k of i === 2 ? [0, 1, 2] : [0]) {
        if (i === 2) await page.locator('#wrote-tries button').nth(k).click();
        for (let n = 0; n < 9; n++) await press('earlier');
        for (let n = 0; n < 9; n++) {
          for (const x of [0, 0.2, 0.4, 0.6, 0.8, 1]) {
            await seek(x);
            const h = await here();
            counts.add(h.count); states.add(h.is);
            if (!good(h) || h.scope !== k || h.step !== n) wrong.push([x, h]);
          }
          await press('later');
        }
      }
      const heading = await here();
      check(`${set}, lane ${i + 1}: the heading of the first prompt names who was asked`, heading.heading === `What ${i === 1 ? 'the manager' : 'this agent'} was first asked` && (heading.role === 'manager') === (i === 1), heading.heading);
      check(`${set}, lane ${i + 1}: at every step and moment the text, its count and its state are those of that moment`, wrong.length === 0 && counts.has(0) && counts.has(1), wrong.slice(0, 2));
      await press('asked');
      const asked = await here(), blocks = await page.evaluate(() => {
        const pre = document.querySelector('#wrote-prompt');
        pre.scrollTo(1e5, 1e5);
        return { open: document.querySelector('#wrote-asked').getAttribute('aria-expanded'), side: pre.scrollLeft > 0, down: pre.scrollTop > 0, text: pre.textContent, high: pre.clientHeight, page: [document.documentElement.scrollWidth, innerWidth], size: getComputedStyle(pre).fontSize };
      });
      check(`${set}, lane ${i + 1}: what the agent was first asked opens, and scrolls inside itself`, blocks.open === 'true' && blocks.side && blocks.down && blocks.high >= 100 && blocks.text === asked.asked && blocks.text.length > 500
        && blocks.page[0] <= blocks.page[1] && blocks.size === '14px', { ...blocks, text: blocks.text.slice(0, 50) });
      await page.click('#wrote-close');
      check(`${set}, lane ${i + 1}: Close closes it, back to the lane's button`, !(await panel.isVisible()) && await button(i).evaluate((e) => e === document.activeElement) && (await button(i).getAttribute('aria-expanded')) === 'false'
        && (await page.locator('[inert]').count()) === 0);
      await seek(0.35);
    }
  }

  // Where it opens: with the agent, at the end on the last step, and in the try that was handed in.
  await race('code', 'loose', '0.15', 4, 1);
  await button(0).click();
  let h = await here();
  check('at the start it is on the step the agent works on, with nothing handed in', h.step === (await page.evaluate(() => Race.get('code|loose|0.15|4').tasks['1'].runs.single.ev.find((e) => e[0] === 'c')[5][0])) && h.count === 0 && good(h), h);
  await page.keyboard.press('Escape');
  await seek(1);
  await button(0).click();
  h = await here();
  check('at the end it is on the last step, here right by itself over a wrong one', h.step === 3 && h.is === 5 && good(h) && !/wrong version|not right/.test(h.state), h);
  await page.keyboard.press('Escape');
  check('Escape closes it, back to the button', !(await panel.isVisible()) && await button(0).evaluate((e) => e === document.activeElement));
  await button(2).click();
  h = await here();
  const handed = await page.evaluate(() => { const r = Race.get('code|loose|0.15|4').tasks['1'].runs.best_of_3; return r.handed[0] ?? r.checker ?? 0; });
  check('of the three tries it opens on the one the lane sets apart', h.scope === handed && (await page.locator('#wrote-tries [aria-pressed="true"]').textContent()) === `Try ${handed + 1} of 3`, [h, handed]);
  await page.keyboard.press('Escape');

  // A tap on a step, and a tap beside all steps.
  await seek(0.6);
  const spot = await page.evaluate(() => {
    const e = document.querySelectorAll('.lane')[2].querySelector('.stage'), b = e.getBoundingClientRect(), edge = parseFloat(getComputedStyle(e.nextElementSibling).paddingLeft), s = Race.app.state();
    const { copies } = Race.laneLayout('best_of', Race.get('code|loose|0.15|4').tasks['1'].nodes, b.width - 2 * edge, b.height), p = copies[1].points[2];
    return { x: b.left + edge + p.x + 3, y: b.top + p.y + 3, far: [b.left + edge + (p.x + copies[1].points[3].x) / 2, b.top + p.y], setup: s.lanes[2].setup };
  });
  await page.mouse.click(spot.x, spot.y);
  h = await page.evaluate(() => Race.app.state().wrote);
  check('a tap on a step of the map opens the panel on it', JSON.stringify(h) === JSON.stringify({ setup: spot.setup, scope: 1, step: 2 }), h);
  await page.keyboard.press('Escape');
  await page.mouse.click(...spot.far);
  check(phone ? 'a tap beside the steps opens the lane on the full screen, as before' : 'a click beside the steps does nothing', !(await panel.isVisible()) && (await page.locator('.lane.focus').count()) === (phone ? 1 : 0));
  if (phone) {
    await page.locator('.lane.focus .wrote').click();
    check('from the full screen it opens over the lane, clear of the play bar', await panel.isVisible() && (await page.locator('.lane.focus').count()) === 0
      && await page.evaluate(() => document.querySelector('#wrote').getBoundingClientRect().bottom <= document.querySelector('#transport').getBoundingClientRect().top + 1));
    await page.keyboard.press('Escape');
    check('and closes back to it', (await page.locator('.lane.focus').count()) === 1 && await page.evaluate(() => document.activeElement.matches('.lane.focus .wrote')));
    await page.keyboard.press('Escape');
    check('the next Escape leaves the full screen', (await page.locator('.lane.focus').count()) === 0);
  }

  // On the phone the map and the control beside its name stay in reach above the panel, and still open the lane on the full screen: the panel closes for it.
  if (phone) {
    for (const [set, task] of [['code', 2], ['lean', 0]]) {
      await race(set, 'loose', '0.50', 9, task);
      await seek(1);
      for (const i of [0, 1]) {
        for (const way of ['a tap between the steps', 'Enter on its control']) {
          await button(i).click();
          if (way.startsWith('Enter')) {
            await page.locator('.lane .enlarge').nth(i).focus();
            await page.keyboard.press('Enter');
          } else {
            const free = await page.evaluate(([n]) => {
              const s = Race.app.state(), e = document.querySelectorAll('.lane')[n].querySelector('.stage'), b = e.getBoundingClientRect(), edge = parseFloat(getComputedStyle(e.nextElementSibling).paddingLeft);
              const layout = Race.laneLayout(theIndex().setups.find((x) => x.id === s.lanes[n].setup).kind, Race.get(`${s.set}|${s.kind}|${s.budget}|${s.steps}`).tasks[s.task].nodes, b.width - 2 * edge, b.height);
              for (let y = 4; y < b.height; y += 4) for (let x = 4; x < b.width - 2 * edge; x += 4) {
                const at = [b.left + edge + x, b.top + y];
                if (!Race.texts.hit(layout, x, y) && document.elementFromPoint(...at)?.closest('.open')) return at;
              }
              return null;
            }, [i]);
            await page.mouse.click(...free);
          }
          const what = `${set}, lane ${i + 1}, ${way} with the panel open`;
          const s = await page.evaluate((n) => ({ wrote: Race.app.state().wrote, full: [...document.querySelectorAll('.lane')].findIndex((l) => l.classList.contains('focus')) === n, said: document.querySelectorAll('.lane .wrote')[n].ariaExpanded, on: document.activeElement.className }), i);
          check(`${what}: the panel closes and the lane is on the full screen`, !(await panel.isVisible()) && s.wrote === null && s.full && s.said === 'false' && s.on === 'close', s);
          await page.locator('.lane.focus .close').click();
          const on = await walk('Tab');
          await page.locator('.lane .enlarge').nth(i).focus();
          const off = await walk('Shift+Tab');
          check(`${what}: once that closes, Tab reaches the rest of the page both ways, nothing covered`, on.under.length === 0 && off.under.length === 0 && on.stops.includes('another') && off.stops.includes('badge')
            && (await page.locator('[inert], .lane.focus, .lane.read').count()) === 0, [on, off]);
        }
      }
    }
    await race('code', 'loose', '0.15', 4, 1);
  }

  // By keyboard alone; the way goes on to the controls of the race, and nothing reached is covered.
  await seek(1);
  await button(0).focus();
  await page.keyboard.press('Enter');
  const ring = await page.evaluate(() => {
    const e = document.querySelector('#wrote-title'), s = getComputedStyle(e), of = (x) => { const r = document.createRange(); r.selectNodeContents(x); return r.getBoundingClientRect(); };
    return { shown: s.outlineStyle, gap: document.querySelector('#wrote-who').getBoundingClientRect().top - e.getBoundingClientRect().bottom - parseFloat(s.outlineOffset) - parseFloat(s.outlineWidth), name: of(document.querySelector('#wrote-who')).height > 0 };
  });
  check("the ring around the panel's heading stands clear of the setup's name", ring.shown === 'solid' && ring.gap >= 2 && ring.name, ring);
  const { stops, under } = await walk('Tab');
  check('Tab goes through the panel and on to Play', stops.slice(0, 5).join(' ') === 'wrote-close wrote-earlier wrote-later wrote-text wrote-asked' && stops.includes('play') && stops.includes('timeline'), stops);
  check('nothing that Tab reaches is under the panel', under.length === 0, under);
  await page.focus('#wrote-title');
  const back = await walk('Shift+Tab');
  check('Shift+Tab goes from the panel to its lane and on to the top bar', back.stops.includes('single') && back.stops.includes('badge'), back.stops);
  check('nor is anything that Shift+Tab reaches', back.under.length === 0, back);
  await page.focus('#wrote-later');
  await page.keyboard.press('Shift+Tab');
  await page.keyboard.press('Enter');
  check('Enter moves a step', (await text('step')) === 'Step 3 of 4' && good(await here()) && await focused('#wrote-earlier'));
  await page.focus('#wrote-text');
  const before = (await state(page)).u;
  await page.keyboard.press('ArrowRight');
  await page.waitForTimeout(200);
  check('in the text the arrows move the text, not the race', (await state(page)).u === before);

  // It never keeps the text of another run.
  await page.keyboard.press('Escape');
  await button(0).click();
  const [mine, other] = await page.evaluate(() => Race.app.state().lanes.map((l) => l.setup));
  await page.evaluate((x) => { const e = document.querySelector('.lane .who'); e.value = x; e.dispatchEvent(new Event('change')); }, other);
  h = await here();
  check('another setup in the lane: its text and its name', h.setup === other && other !== mine && good(h) && (await text('who')) === SETUPS[other], h);
  await page.evaluate(() => Race.app.open('loose', '0.15', 6));
  check('another race closes it', !(await panel.isVisible()) && (await state(page)).wrote === null && (await page.locator('[inert]').count()) === 0);
  await button(0).click();
  await page.evaluate(() => Race.app.set('practice'));
  check('another set closes it, and has no button', !(await panel.isVisible()) && (await page.locator('.lane .wrote:visible').count()) === 0);
  for (const id of await page.evaluate(() => Race.get('sets').filter((s) => !s.info).map((s) => s.id))) {
    await page.evaluate((x) => Race.app.set(x), id);
    if ((await page.locator('.lane .wrote:visible').count()) !== 0) check(`${id}: no button for texts`, false);
  }
  check('no set without texts has the button', true);
  check('no errors around the panel', errors.length === 0, errors);

  // The texts file does not load.
  await race('lean', 'tight', '0.15', 4);
  await seek(1);
  let blocked = true, answer = null;                                 // answer: lets the file that is waited for come, or fail
  await page.route(/texts-tight-0\.15-4\.js/, async (route) => {
    await new Promise((done) => { answer = done; });
    await (blocked ? route.abort() : route.continue());
  });
  const loading = (x) => x.count > 0 && x.loading === 'Loading the text.' && x.version === `Version ${x.count}` && x.state !== null && x.text === null && x.none === null && x.failed === null && x.line === `Step ${x.step + 1} of 4`;
  const nothing = (x) => x.count === 0 && good(x);
  const about = page.locator('#wrote-asked');
  await button(0).click();
  h = await here();
  check('while the texts file is on its way the panel says so in the place of the text', loading(h) && !(await about.isVisible()), h);
  await seek(0);
  h = await here();
  check('and where nothing is handed in yet, only that', nothing(h), h);
  await seek(1);
  answer();
  await page.locator('#wrote-failed').waitFor({ state: 'visible' });
  h = await here();
  check('a text whose file did not load: only that is said, with "Try again"', h.count > 0 && h.failed === 'The texts could not be loaded.Try again' && [h.loading, h.none, h.version, h.state, h.text].every((x) => x === null) && !(await about.isVisible()), h);
  check('a texts file that does not load is told in words', (await page.locator('#wrote-failed p').innerText()) === 'The texts could not be loaded.' && !(await page.locator('#wrote-text').isVisible()) && !(await page.locator('#problem').isVisible()));
  await seek(0);
  h = await here();
  check('a step with nothing handed in says only that, whether the file came or not', nothing(h), h);
  await page.click('#play');
  await page.waitForFunction(() => Race.app.state().u > 0.01);
  check('and the race goes on', (await state(page)).playing);
  await page.evaluate(() => { Race.app.pause(); Race.app.seek(1); });
  blocked = false;
  answer = null;
  await page.click('#wrote-again');
  h = await here();
  check('"Try again" says that it is loading, also while the race stands still', loading(h), h);
  while (!answer) await page.waitForTimeout(20);
  answer();
  await page.locator('#wrote-loading').waitFor({ state: 'hidden' });
  await page.locator('#wrote-failed').waitFor({ state: 'hidden' });
  h = await here();
  check('"Try again" brings them', good(h) && h.text.length > 0 && await focused('#wrote-title'), h);
  await context.close();
}

// The way of the keyboard through what a world adds: the choice, the card, the key; and a world with reduced motion.
async function keyboard(browser, size) {
  const { page, errors, context } = await open(browser, size, { reducedMotion: 'reduce' });
  const phone = size.width < 900;
  const walk = async (stops) => {
    const seen = [];
    for (let i = 0; i < stops; i++) {
      await page.keyboard.press('Tab');
      seen.push(await page.evaluate(() => { const e = document.activeElement; return e.id || e.value || e.className; }));
    }
    return seen.join(' ');
  };
  const lanes = phone ? 'single open manager open best_of_3 open' : 'single manager best_of_3', play = 'play timeline speed', levels = '3 4 6 9 13 19 28 40';
  const same = async (what, expected) => { const seen = await walk(expected.split(' ').length); check(what, seen === expected, seen); };

  const start = 'badge world';
  await page.evaluate(() => document.activeElement.blur());
  await same('Tab goes from the badge to the choice of worlds and on to the lanes', `${start} ${phone ? 'single open' : 'single'}`);
  await page.focus('#world');
  await page.keyboard.press('Enter');
  await same('from the open choice through the eleven sets', 'practice code code-given lean lean-given world-plain world-long-conversations-tire world-agents-get-stuck world-shared-blind-spots world-hard-to-choose world-slips-add-up');
  await page.focus('#worlds button[value="world-long-conversations-tire"]');
  await page.keyboard.press('Enter');
  const shown = () => page.waitForFunction(() => Race.app.state().set === 'world-long-conversations-tire' && Race.app.state().lanes.length === 3, null, { timeout: 5000 });
  await shown();

  // With reduced motion a world comes as it is, and stands still, whether its card opens or not.
  const still = () => page.evaluate(async () => {
    const look = () => [...document.querySelectorAll('.lane canvas')].map((c) => c.toDataURL()).join(), before = look();
    const moving = document.getAnimations().length;
    await new Promise((done) => { setTimeout(done, 600); });
    const { u, playing, lanes } = Race.app.state();
    return { same: before === look(), moving: moving + document.getAnimations().length, u, playing, effects: lanes.flatMap((l) => l.drawn.effects) };
  });
  const quiet = (s) => s.same && !s.moving && s.u === 0 && !s.playing && !s.effects.length;
  let s = await still();
  check('with reduced motion a world just chosen stands still', quiet(s) && await page.locator('#card').isVisible(), s);

  await same("from the card's name through the card, then the lanes, in the order they are read", phone
    ? `card-close card-watch more-about ${lanes} ${play} marks ${levels} another` : `card-close card-watch more-about ${lanes} marks ${play} ${levels} another`);
  await page.focus('#about-world');
  await same('the button of the card comes right before it', 'card-close');
  await page.keyboard.press('Enter');
  await page.focus('#marks');
  await page.keyboard.press('Enter');
  await same('the key to the marks comes right after its button, in a world too', phone ? 'marks-close 3' : 'marks-close play');
  await page.keyboard.press('Escape');
  await page.click('#world');
  await page.click('#worlds button[value="world-long-conversations-tire"]');
  await shown();
  s = await still();
  check('and so does one chosen again, whose card stays closed', quiet(s) && !(await page.locator('#card').isVisible()), s);
  const effects = await page.evaluate(() => { const seen = new Set(); for (let i = 0; i <= 60; i++) { Race.app.seek(i / 60); Race.app.state().lanes.forEach((l) => l.drawn.effects.forEach((x) => seen.add(x))); } return [...seen]; });
  check('a race of a world has no moving effects then', effects.length === 0, effects);

  await page.click('#see-all');
  s = await page.evaluate(() => ({ settled: Race.app.state().field.settled, flight: !!document.querySelector('#flight'), on: document.activeElement.id }));
  check('all runs of a world is there at once, with the keyboard on its lights', s.settled && !s.flight && s.on === 'lights', s);
  await same('and Tab goes on to its table and back to the race', 'as-table back');
  check('no errors on the way of the keyboard', errors.length === 0, errors);
  await context.close();
}

// What can go wrong between two sets: a first index that does not load, a file that comes late, a world without a ceiling.
async function planted(browser, size) {
  const context = await browser.newContext({ viewport: size }), page = await context.newPage();
  await page.addInitScript(noteTexts);
  await page.route(/^https?:|data\/practice\/index\.js/, (route) => route.abort());
  await page.goto(page0);
  await page.locator('#problem').waitFor({ state: 'visible', timeout: 5000 });
  check('a first index that does not load is told', (await page.locator('#problem').innerText()) === 'These runs could not be loaded.');
  const left = await page.evaluate(() => {
    const seen = (e) => e.checkVisibility({ visibilityProperty: true });
    return { controls: [...document.querySelectorAll('button, select, input')].filter(seen).map((e) => e.id), labels: [...document.querySelectorAll('.pick > span, #clock, #map-note, #caption, .badge')].filter(seen).map((e) => e.id) };
  });
  check('with no empty labels and no control that does nothing', JSON.stringify(left) === '{"controls":["world","play"],"labels":[]}', left);
  await page.click('#world');
  await page.locator('#worlds button', { hasText: 'Agents get stuck' }).click();
  await ready(page);
  const whole = async () => page.evaluate(() => ['#lanes', '#choose', '#timeline', '#speed', '#marks', '#clock', '#badge', '#see-all'].filter((q) => { const e = document.querySelector(q); return !e.checkVisibility() || e.closest('[inert]') || e.disabled; }));
  check('another set brings all of the page back', (await whole()).length === 0 && !(await page.locator('#problem').isVisible()), await whole());
  await page.unroute(/^https?:|data\/practice\/index\.js/);
  await page.route(/^https?:/, (route) => route.abort());
  await page.evaluate(() => Race.app.set('practice'));
  check('and so does the set itself, once it loads', (await state(page)).lanes.length === 3 && (await whole()).length === 0, await whole());

  const late = await page.evaluate(async () => {
    const load = Race.load, shard = await load('practice|loose|0.50|19');
    let come;
    Race.load = (key) => (key === 'practice|loose|0.50|19' ? new Promise((done) => { come = () => done(shard); }) : load(key));
    const waiting = Race.app.open('loose', '0.50', 19);
    await Race.app.set('world-plain');
    Race.app.pause();
    const text = () => JSON.stringify([Race.app.state(), document.querySelector('#top').innerText, document.querySelector('#race').innerText]), before = text();
    come();
    await waiting;
    Race.load = load;
    return [before === text(), Race.app.state().set, Race.app.state().steps, Race.app.state().lanes.length];
  });
  check('a race file that comes after a switch of set is ignored', JSON.stringify(late) === '[true,"world-plain",13,3]', late);

  await page.evaluate(async () => {
    await Race.app.set('world-hard-to-choose');
    Object.values(theIndex().scores).forEach((x) => { delete x.setups.best_of_3.ceiling; });
    Race.app.field();
  });
  const said = await page.locator('#set-up li').innerText();
  check("a checker's pick that was not scored reads \"no score\"", said.includes("With the checker's pick: no score") && !/null|undefined/.test(await page.locator('#field').innerText()), said);
  await context.close();
}

// A first index that does not load leaves the choice of worlds as the way out: every world in it can be read and clicked.
async function wayOut(browser) {
  for (const [width, height] of [[360, 640], [390, 844], [412, 915], [900, 700], [1200, 800], [1440, 900]]) {
    screen = `${width} x ${height}`;
    const context = await browser.newContext({ viewport: { width, height } }), page = await context.newPage();
    await page.route(/^https?:|data\/practice\/index\.js/, (route) => route.abort());
    await page.goto(page0);
    await page.locator('#problem').waitFor({ state: 'visible', timeout: 5000 });
    await page.click('#world');
    const [wide, inner] = await noSideScroll(page);
    check('after a first index that does not load, the open list of worlds does not scroll the page sideways', wide <= inner, [wide, inner]);
    const list = await page.locator('#worlds').evaluate((e) => { const b = e.getBoundingClientRect(); return [b.top >= 0, b.bottom <= innerHeight, e.scrollHeight - e.clientHeight <= 1 || (e.classList.contains('goes-on') && e.querySelector('.cue').checkVisibility({ visibilityProperty: true }))]; });
    check('the list is in view, whole or with a sign that it goes on', list.every(Boolean), list);
    const hidden = await page.locator('#worlds button').evaluateAll((all) => all.filter((e) => {
      e.focus();                                 // as the keyboard does, which brings it into view in a list that scrolls
      document.querySelector('#worlds').dispatchEvent(new Event('scroll'));
      const b = e.getBoundingClientRect(), words = document.createRange();
      words.selectNodeContents(e);
      const w = words.getBoundingClientRect(), y = (b.top + b.bottom) / 2;
      return b.left < 0 || b.right > innerWidth || b.bottom > innerHeight || [w.left + 2, (w.left + w.right) / 2, w.right - 2, (b.left + b.right) / 2].some((x) => document.elementFromPoint(x, y) !== e);
    }).map((e) => e.textContent));
    check('and nothing lies over a world in it', hidden.length === 0 && (await page.locator('#worlds button').count()) === SET_NAMES.length, hidden);
    await page.locator('#worlds button', { hasText: 'Plain' }).click();
    await ready(page);
    const apart = await page.evaluate(() => { const a = document.querySelector('#worlds').getBoundingClientRect(), b = document.querySelector('#problem').getBoundingClientRect(); return [a.bottom, b.top, b.bottom, innerHeight]; });
    check('nor over the message, which is whole beside it', apart[0] <= apart[1] && apart[2] <= apart[3], apart);
    check('a click on Plain brings its race', (await state(page)).set === 'world-plain' && !(await page.locator('#problem').isVisible()));
    await context.close();
  }
}

// What has the keyboard is never under a panel that was left open: Tab through the page, both ways, from each open panel.
async function uncovered(browser) {
  for (const [width, height] of [[390, 844], [360, 640], [900, 690]]) {
    screen = `${width} x ${height}`;
    const { page, errors, context } = await open(browser, { width, height }, { reducedMotion: 'reduce' });
    // from the button on, to the end or the start of the page: how many stops there were, and those whose middle is under something else
    const walk = async (button, key) => {
      await page.focus(button);
      if ((await page.getAttribute(button, 'aria-expanded')) !== 'true') await page.keyboard.press('Enter');
      const under = [], stops = [];
      for (let i = 0; i < 60; i++) {
        await page.keyboard.press(key);
        const at = await page.evaluate(async () => {
          await new Promise((done) => { requestAnimationFrame(() => requestAnimationFrame(done)); });
          const e = document.activeElement;
          if (e === document.body) return null;
          const b = e.getBoundingClientRect(), x = (Math.max(b.left, 0) + Math.min(b.right, innerWidth)) / 2, y = (Math.max(b.top, 0) + Math.min(b.bottom, innerHeight)) / 2, top = document.elementFromPoint(x, y);
          return { name: e.id || e.value || `${e.className} ${e.closest('.lane')?.dataset.setup}`, by: e.contains(top) ? null : top?.closest('[id]')?.id ?? 'out of view' };
        });
        if (!at) break;
        stops.push(at.name);
        if (at.by) under.push([at.name, at.by]);
      }
      await page.evaluate(() => { document.activeElement.blur(); scrollTo(0, 0); });
      return { stops: stops.length, under };
    };
    for (const where of ['Practice run', 'Agents get stuck', 'Agents get stuck, all runs']) {
      if (where.startsWith('Agents')) await page.evaluate(() => Race.app.set('world-agents-get-stuck'));
      if (where.startsWith('Agents')) await page.evaluate(() => { if (document.querySelector('#card').hidden) document.querySelector('#about-world').click(); });
      if (where.endsWith('all runs')) { await page.evaluate(() => Race.app.field()); await page.waitForFunction(() => Race.app.state().field?.settled); }
      for (const [button, panel] of [['#world', 'the list of worlds'], ['#marks', 'the key'], ['#badge', 'the note of the badge']]) {
        if (!(await page.locator(button).isVisible())) continue;
        for (const [key, way] of [['Tab', 'on'], ['Shift+Tab', 'back']]) {
          const seen = await walk(button, key);
          check(`${where}: with ${panel} opened, nothing lies over what Tab reaches, ${way}`, (way === 'back' || seen.stops > 5) && seen.under.length === 0, seen);
          if (panel === 'the list of worlds') check(`${where}: the list of worlds closes when the keyboard leaves it, ${way}`, !(await page.locator('#worlds').isVisible()) && (await page.getAttribute('#world', 'aria-expanded')) === 'false');
          await page.keyboard.press('Escape');
        }
      }
    }
    check('no errors on these ways', errors.length === 0, errors);
    await context.close();
  }
}

// The page on small phones and short screens, each with the web fonts and with those of the device.
async function small(browser) {
  const settled = (page) => page.waitForFunction(() => Race.app.state().field?.settled, null, { timeout: 5000 });
  const inScreen = (page, q) => page.locator(q).evaluate((e) => { const b = e.getBoundingClientRect(); return b.width >= 44 && b.height >= 44 && b.left >= 0 && b.right <= innerWidth
    && [b.top + 2, b.bottom - 2].every((y) => e.contains(document.elementFromPoint((b.left + b.right) / 2, y))); });
  // A panel is whole, or says that it goes on, until its end is reached.
  const goesOn = (page, q) => page.locator(q).evaluate(async (e) => {
    const cue = () => { const c = e.querySelector('.cue'); if (!c?.checkVisibility({ visibilityProperty: true })) return false; const b = c.getBoundingClientRect(), p = e.getBoundingClientRect(); return b.bottom <= p.bottom + 1 && b.bottom > p.bottom - 2 && b.height > 20 && c.innerText !== ''; };
    const seen = { over: e.scrollHeight - e.clientHeight, start: cue() };
    e.scrollTop = 1e5;
    await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
    return { ...seen, end: cue(), ok: seen.start === seen.over > 8 && !cue() };
  });
  for (const fonts of [true, false]) {
    for (const [width, height] of [[360, 640], [390, 664], [900, 690], [900, 700], [1200, 690], [1200, 800]]) {
      screen = `${width} x ${height}${fonts ? '' : ', fonts of the device'}`;
      const context = await browser.newContext({ viewport: { width, height }, ignoreHTTPSErrors: true }), page = await context.newPage(), phone = width < 900;
      await page.addInitScript(noteTexts);
      if (!fonts) await page.route(/^https?:/, (route) => route.abort());
      await page.goto(page0);
      await ready(page);
      await page.evaluate(() => document.fonts.ready);
      const fits = async (where) => { const [wide, inner] = await noSideScroll(page); check(`no sideways scroll, ${where}`, wide <= inner, [wide, inner]); };
      for (const id of ['practice', 'world-long-conversations-tire']) {
        const where = id === 'practice' ? 'Practice run' : 'Long conversations tire';
        await page.evaluate((x) => Race.app.set(x), id);
        await page.evaluate(() => { Race.app.pause(); Race.app.seek(0.6); });
        await fits(`in the race, ${where}`);
        const tight = await page.evaluate(() => [...document.querySelectorAll('button, select, input')].filter((e) => e.checkVisibility()).map((e) => [e.id || e.textContent, e.getBoundingClientRect()])
          .filter(([, b]) => b.width < 44 || b.height < 44 || b.left < 0 || b.right > innerWidth).map(([n, b]) => [n, b.left, b.width, b.height]));
        check(`every control is whole and at least 44 px, ${where}`, tight.length === 0, tight);
        if (id !== 'practice') {
          check('"About this world" is on the first screen', await inScreen(page, '#about-world'));
          if (!phone) {
            const card = await goesOn(page, '#card');
            check("the world's card is whole, or shows that it goes on", card.ok, card);
            const clear = await page.evaluate(() => { const c = document.querySelector('#card'), e = document.querySelector('#card-changed').getBoundingClientRect(); c.scrollTop = 0; const now = document.querySelector('#card-changed').getBoundingClientRect(), q = c.querySelector('.cue'), over = c.scrollHeight - c.clientHeight > 8; return [now.bottom, over ? q.getBoundingClientRect().top + 14 : c.getBoundingClientRect().bottom, e.height]; });
            check('what we set up and what was changed are in view before it scrolls', clear[0] <= clear[1], clear);
          }
          await page.click('#card-close');
        }
        check(`"What the marks mean" is on the first screen, ${where}`, await inScreen(page, '#marks') && (await page.evaluate(() => scrollY)) === 0);
        if (phone) {
          const word = await page.evaluate(() => { const e = document.querySelector('#marks'), seen = [...e.querySelectorAll('span')].filter((s) => s.checkVisibility() && getComputedStyle(s).fontSize !== '0px'), css = getComputedStyle(seen[0]), pen = document.createElement('canvas').getContext('2d'); pen.font = `${css.fontWeight} ${css.fontSize} ${css.fontFamily}`; return [seen.map((s) => s.firstChild.data).join(), css.fontSize, pen.measureText('Key').width < e.clientWidth, getComputedStyle(document.querySelector('#about')).fontSize]; });
          check(`its button says "Key", whole, and the line under the title is no smaller than 15 px, ${where}`, JSON.stringify(word) === '["Key","15px",true,"15px"]', word);
          check(`and its spoken name starts with that word, ${where}`, (await page.getByRole('button', { name: 'Key: what the marks mean', exact: true }).and(page.locator('#marks')).count()) === 1);
        }
        await page.click('#marks');
        const key = await goesOn(page, '#marks-note');
        check(`the key is whole, or shows that it goes on, ${where}`, key.ok, key);
        await page.keyboard.press('Escape');
        if (phone) {
          await page.evaluate(() => scrollTo(0, 1e5));
          await page.click('#marks');
          const over = await page.evaluate(() => { const n = document.querySelector('#marks-note').getBoundingClientRect(), t = document.querySelector('#transport').getBoundingClientRect(); return [n.top, n.bottom, t.top, t.bottom, innerHeight]; });
          check('from the end of the page too the key lies on the play bar', over[0] >= 0 && over[1] <= over[2] + 1 && over[3] <= over[4] + 1, over);
          await page.keyboard.press('Escape');
          await page.locator('.lane .open').nth(2).click();
          await page.click('#marks');
          const full = await page.evaluate(() => { const n = document.querySelector('#marks-note'), b = n.getBoundingClientRect(); return [n.checkVisibility(), n.contains(document.elementFromPoint(b.left + 9, b.top + 9)), n.contains(document.elementFromPoint(b.right - 9, b.bottom - 4)), b.top >= 0, document.querySelector('#play').getBoundingClientRect().top - b.bottom]; });
          check('the key opens from a full screen lane, over it and off the play bar', full.slice(0, 4).every(Boolean) && full[4] >= 0 && (await page.locator('.lane.focus').count()) === 1, full);
          await page.keyboard.press('Escape');
          check('and closes back to it', !(await page.locator('#marks-note').isVisible()) && (await page.locator('.lane.focus').count()) === 1);
          await page.keyboard.press('Escape');
          await page.evaluate(() => scrollTo(0, 0));
        } else {
          // the names of the tries and the steps under or beside them, at every level
          const touch = await page.evaluate(async () => {
            const off = [], pen = document.createElement('canvas').getContext('2d');
            for (const key of Object.keys(theIndex().races)) {
              const [kind, budget, n] = key.split('|');
              await Race.app.open(kind, budget, +n);
              Race.app.pause();
              const { task } = Race.app.state(), { nodes } = (await Race.load(`${Race.app.state().set}|${key}`)).tasks[task], stage = document.querySelector('.lane[data-setup="best_of_3"] .stage');
              const edge = parseFloat(getComputedStyle(stage.nextElementSibling).paddingLeft), { copies } = Race.laneLayout('best_of', nodes, stage.clientWidth - 2 * edge, stage.clientHeight);
              pen.font = "500 12px 'Chakra Petch', ui-sans-serif, system-ui, sans-serif";
              const wide = pen.measureText('Try 1, out of money').width;
              copies.forEach((c, i) => c.points.forEach((p) => { if (p.x - c.r < c.label.x + wide + 1 && p.y - c.r < c.label.y + 6 && p.y + c.r > c.label.y - 6) off.push([key, i]); }));
            }
            return off;
          });
          check(`the tries' names do not touch their maps, ${where}`, touch.length === 0, [touch.length, touch.slice(0, 4)]);
        }
        await page.click('#see-all');
        await settled(page);
        await fits(`in all runs, ${where}`);
        if (phone) {
          const side = () => page.evaluate(() => {
            const plot = document.querySelector('#plot'), fade = document.querySelector('#plot-more'), b = fade?.getBoundingClientRect(), p = plot.getBoundingClientRect();
            return { more: plot.scrollWidth - plot.clientWidth - plot.scrollLeft > 4, cue: !!fade?.checkVisibility() && Math.abs(b.right - p.right) < 1 && b.height > p.height - 20 && b.width >= 20,
              words: [...document.querySelectorAll('#labels .slide')].filter((e) => { const x = e.getBoundingClientRect(); return e.innerText.includes('sideways') && x.left >= 0 && x.right <= innerWidth; }).length };
          });
          const start = await side();
          await page.evaluate(() => { document.querySelector('#plot').scrollLeft = 1e5; });
          await page.waitForTimeout(100);
          const end = await side();
          check(`the lights and the scores show that they go on to the side, ${where}`, start.more && start.cue && start.words === 2 && !end.more && !end.cue && end.words === 2, [start, end]);
        } else if (width === 1200 && height === 800 && id === 'practice') {
          for (const [kind, budget] of [['loose', '0.50'], ['loose', '2.00'], ['tight', '0.50'], ['tight', '2.00']]) {
            await page.click(`#field-kinds button[value="${kind}"]`);
            await page.click(`#field-budgets button[value="${budget}"]`);
            await settled(page);
            await page.focus('#lights');
            await page.keyboard.press('ArrowRight');
            const bar = await page.evaluate(() => { scrollTo(0, 0); return [document.querySelector('#field-bar').getBoundingClientRect().top, Math.max(...[...document.querySelectorAll('#labels .score > .stay > *')].map((e) => e.getBoundingClientRect().bottom)), document.querySelector('#watch').checkVisibility()]; });
            check(`the bar with "Watch this run" covers no score, ${kind} $${budget}`, bar[2] && bar[1] <= bar[0], bar);
          }
        }
        await page.click('#back');
      }
      if (!phone) {
        // The card of every set that has one: whole with the web fonts, and where it goes on its buttons can be read and the arrow seen.
        const cards = await page.evaluate(async () => {
          const web = [...document.fonts].some((f) => f.status === 'loaded'), over = [], unread = [], unmade = [], card = document.querySelector('#card'), sign = card.querySelector('.cue');
          sign.style.pointerEvents = 'auto';              // so that a point finds the fade, where it lies over something
          for (const { id, name, world, info } of Race.get('sets')) {
            if (!world && !info) continue;
            await Race.app.set(id);
            if (card.hidden) document.querySelector('#about-world').click();
            card.scrollTop = 0;
            if (info && document.querySelector('#card-made').getBoundingClientRect().bottom > card.getBoundingClientRect().bottom) unmade.push(name);
            for (const more of [false, true]) {
              if (more) document.querySelector('#more-about').click();
              else if (!world?.beside && card.scrollHeight - card.clientHeight > 1) over.push(name);
              for (let y = 0; y <= card.scrollHeight - card.clientHeight; y += 6) {
                card.scrollTop = y;
                await new Promise((done) => { requestAnimationFrame(() => requestAnimationFrame(done)); });
                const end = card.getBoundingClientRect().bottom, cue = sign.checkVisibility({ visibilityProperty: true }) && sign.getBoundingClientRect();
                for (const b of card.querySelectorAll('#card-buttons button')) {
                  const words = document.createRange();
                  words.selectNodeContents(b);
                  const w = words.getBoundingClientRect();
                  if (w.top < card.getBoundingClientRect().top || w.bottom > end) continue;
                  const free = [w.left + 1, w.right - 1].every((x) => document.elementFromPoint(x, (w.top + w.bottom) / 2) === b);
                  if (!free || (cue && b.getBoundingClientRect().right > cue.right - 14)) unread.push([name, more, y, b.id]);
                }
              }
            }
          }
          return { web, over, unread, unmade };
        });
        check('who made the texts is said on every card of runs on real tasks before it scrolls', cards.unmade.length === 0, cards.unmade);
        check('every card with nothing more to say of our settings is whole with the web fonts', !cards.web || cards.over.length === 0, cards.over);
        check('where a card goes on, its fade covers no words of a button, nor a button the arrow', cards.unread.length === 0, cards.unread.slice(0, 6));
      }
      await context.close();
    }
  }
}

// ---- small and low screens, and the ways that the panel and the lanes share

const PHONES = [[360, 640], [390, 664], [390, 844], [412, 915]], WIDE = [[900, 690], [1200, 690], [1200, 800]];

// Runs `body` on each size, on a page of its own, with the fonts of the device.
async function onSizes(browser, sizes, body, options = { reducedMotion: 'reduce' }) {
  for (const [width, height] of sizes) {
    screen = `${width} x ${height}`;
    const { page, errors, context } = await open(browser, { width, height }, options);
    await body(page, { width, height, phone: width < 900, upright: height > width });
    check('no errors on this size', errors.length === 0, errors);
    await context.close();
  }
}

// Opens a race that stands still, with the card of its set closed.
const still = (page, set, kind, budget, steps, task, u = 0) => page.evaluate(async (a) => {
  if (Race.app.state().set !== a[0]) await Race.app.set(a[0]);
  if (!document.querySelector('#card').hidden) document.querySelector('#card-close').click();
  await Race.app.open(...a.slice(1, 5));
  Race.app.pause();
  Race.app.seek(a[5]);
}, [set, kind, budget, steps, task, u]);

// The controls that something else lies over, or that are out of view, once each has the keyboard.
const covered = (page, within = 'body') => page.evaluate(async (q) => {
  const off = [], was = [document.activeElement, scrollX, scrollY];
  for (const e of document.querySelectorAll(`${q} :is(button, select, input, [tabindex="0"])`)) {
    if (!e.checkVisibility({ visibilityProperty: true }) || e.disabled || e.closest('[inert], [aria-hidden="true"]')) continue;
    e.focus();
    await new Promise((done) => { requestAnimationFrame(() => requestAnimationFrame(done)); });
    if (!e.checkVisibility()) continue;                  // a list that closes as the keyboard leaves it
    const b = e.getBoundingClientRect(), x = (Math.max(b.left, 0) + Math.min(b.right, innerWidth)) / 2, y = (Math.max(b.top, 0) + Math.min(b.bottom, innerHeight)) / 2;
    if (!e.contains(document.elementFromPoint(x, y)) || e.id !== 'lights' && (b.left < -0.5 || b.right > innerWidth + 0.5)) off.push([e.id || e.className || e.value, Math.round(b.top), Math.round(b.bottom), document.elementFromPoint(x, y)?.id]);
  }
  was[0].focus({ preventScroll: true });
  scrollTo(was[1], was[2]);
  return off;
}, within);

// Whether something is whole in view, with nothing over its corners.
const clearOf = (page, selector) => page.evaluate((q) => {
  const e = document.querySelector(q), b = e.getBoundingClientRect();
  const round = parseFloat(getComputedStyle(e).borderRadius) > 10 ? 14 : 3;       // the badge has no corners
  return e.checkVisibility() && b.width > 0 && [[b.left + round, b.top + 3], [b.right - round, b.top + 3], [b.left + round, b.bottom - 3], [b.right - round, b.bottom - 3], [(b.left + b.right) / 2, (b.top + b.bottom) / 2]]
    .every(([x, y]) => x >= 0 && y >= 0 && x <= innerWidth && y <= innerHeight && (e.contains(document.elementFromPoint(x, y)) || q === '#play' && document.elementFromPoint(x, y)?.id === 'transport'));
}, selector);

// The control named "Show ... on the full screen" does that wherever it is touched; a tap on a step is for the panel.
async function fullScreen(browser) {
  await onSizes(browser, PHONES, async (page) => {
    for (const set of ['code', 'code-given', 'lean', 'lean-given', 'practice', 'world-plain']) {
      const real = !set.startsWith('world') && set !== 'practice', off = [];
      let tried = 0;
      for (const steps of real ? [3, 9] : [13]) {
        for (const setup of [null, 'manager_cheap_workers']) {
          await still(page, set, 'loose', set === 'world-plain' ? '0.40' : '0.50', steps, undefined, 0.6);
          if (setup && !(await page.evaluate((x) => theIndex().setups.some((s) => s.id === x), setup))) continue;
          if (setup) await page.locator('.lane .who').nth(1).selectOption(setup);
          for (const { setup: id, missing } of (await state(page)).lanes) {
            if (missing) continue;
            tried += 1;
            const way = page.getByRole('button', { name: `Show ${SETUPS[id]} on the full screen`, exact: true }), count = await way.count();
            const box = await way.first().boundingBox();
            const own = await way.first().evaluate((e) => e.className);
            await way.first().focus();                    // which brings it clear of the play bar
            await way.first().click();                    // at its middle, as a touch screen reader does
            const s = await page.evaluate(() => ({ full: document.querySelector('.lane.focus')?.dataset.setup ?? null, wrote: Race.app.state().wrote }));
            if (s.full) await page.locator('.lane.focus .close').click();
            const back = await way.first().evaluate((e) => e === document.activeElement && getComputedStyle(e).outlineStyle !== 'none');
            const title = await way.first().getAttribute('title');
            const rung = await way.first().evaluate((e) => { const b = e.getBoundingClientRect(), css = getComputedStyle(e); return b.right + parseFloat(css.outlineOffset) + parseFloat(css.outlineWidth) <= innerWidth; });      // the ring is not cut
            if (await page.locator('#wrote').isVisible()) await page.keyboard.press('Escape');
            if (count !== 1 || s.full !== id || s.wrote || !back || box.width < 44 || box.height < 44 || box.x < 0 || box.x + box.width > page.viewportSize().width || (own === 'enlarge') !== real || real && (title !== `Show ${SETUPS[id]} on the full screen` || !rung)) off.push([steps, id, count, s, back, box, own, title, rung]);
          }
        }
      }
      check(`${set}: the control named for it opens each lane on the full screen, and has the keyboard again after (${tried} lanes)`, tried >= 3 && off.length === 0, off.sort((a, b) => !!a[3].full - !!b[3].full).slice(0, 3));
      const cut = await page.evaluate(() => [...document.querySelectorAll('.lane header')].filter((h) => {
        const of = (e) => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect(); };
        const who = h.querySelector('.who'), css = getComputedStyle(who), pen = document.createElement('canvas').getContext('2d'), count = h.querySelector('.count');
        pen.font = `${css.fontWeight} ${css.fontSize} ${css.fontFamily}`;
        return h.scrollWidth > h.clientWidth || pen.measureText(who.selectedOptions[0].text).width > who.clientWidth - parseFloat(css.paddingRight) + 1 || of(count).left < who.getBoundingClientRect().right || of(count).height > 44;
      }).map((h) => h.innerText));
      check(`${set}: the lane's name and count are whole beside it`, cut.length === 0, cut);
      if (!real) check(`${set}: the map itself is that control, as before`, (await page.locator('.lane .enlarge:visible').count()) === 0 && (await page.getByRole('button', { name: /on the full screen$/ }).and(page.locator('.lane .open')).count()) === 3);
    }
    // from under the open panel too
    if (page.viewportSize().height < 800) return;
    await still(page, 'code', 'loose', '0.50', 9, 2, 0.6);
    for (const i of [0, 1, 2]) {
      await page.locator('.lane .wrote').nth(i).click();
      await page.locator('.lane .enlarge').nth(i).click();
      const s = await page.evaluate((n) => ({ full: document.querySelectorAll('.lane')[n].classList.contains('focus'), wrote: Race.app.state().wrote }), i);
      check(`lane ${i + 1}: with the panel open it closes that and opens the lane`, s.full && s.wrote === null, s);
      await page.locator('.lane.focus .close').click();
    }
  });
}

// On the phone every step of the map that can be seen over the open panel can be tapped, in every lane.
async function stepsInSight(browser) {
  await onSizes(browser, [[390, 844], [412, 915]], async (page) => {
    for (const [set, task] of [['code', 2], ['lean-given', 0]]) {
      await still(page, set, 'loose', '0.50', 9, task, 0.6);
      for (const i of [0, 1, 2]) {
        await page.locator('.lane .wrote').nth(i).click();
        const spots = await page.evaluate((n) => {
          const s = Race.app.state(), e = document.querySelectorAll('.lane')[n].querySelector('.stage'), b = e.getBoundingClientRect(), edge = parseFloat(getComputedStyle(e.nextElementSibling).paddingLeft), top = document.querySelector('#wrote').getBoundingClientRect().top;
          const { nodes } = Race.get(`${s.set}|${s.kind}|${s.budget}|${s.steps}`).tasks[s.task], { copies } = Race.laneLayout(theIndex().setups.find((x) => x.id === s.lanes[n].setup).kind, nodes, b.width - 2 * edge, b.height);
          const head = document.querySelectorAll('.lane')[n].querySelector('header').getBoundingClientRect().bottom;
          return copies.flatMap((c, scope) => c.points.map((p, step) => ({ scope, step, x: b.left + edge + p.x, y: b.top + p.y }))).filter((p) => p.y < top - 2 && p.y > head + 2);
        }, i);
        const off = [], start = await page.evaluate(() => document.querySelector('#lanes').scrollTop);
        for (const { scope, step, x, y } of spots) {
          await page.evaluate((s) => { document.querySelector('#lanes').scrollTop = s; }, start);       // a try half in sight comes into it when tapped
          await page.mouse.click(x, y);
          const { wrote } = await state(page);
          if (wrote?.scope !== scope || wrote.step !== step) off.push([scope, step, wrote]);
          if (!wrote) await page.evaluate((n) => { document.querySelector('.lane.focus .close')?.click(); document.querySelectorAll('.lane .wrote')[n].click(); }, i);
        }
        check(`${set}, lane ${i + 1}: a tap on each step in sight (${spots.length}) shows its text`, spots.length >= 9 && off.length === 0, off.slice(0, 3));
        const hidden = await page.evaluate((n) => [...document.querySelectorAll('.lane')[n].querySelectorAll('button, select')].filter((e) => e.checkVisibility() && !e.closest('[inert]') && e.tabIndex >= 0 && e.getBoundingClientRect().bottom > document.querySelector('#wrote').getBoundingClientRect().top + 1).map((e) => e.className), i);
        check(`${set}, lane ${i + 1}: nothing under the panel can have the keyboard`, hidden.length === 0, hidden);
        // Nor does the panel's edge, or that of the strip over it, cut a control of the lane or the ring around it.
        await page.keyboard.press('Tab');                 // from here on the ring shows
        const cut = await page.evaluate((n) => {
          const strip = document.querySelector('#lanes').getBoundingClientRect(), on = document.activeElement;
          const off = [...document.querySelectorAll('.lane')[n].querySelectorAll('header > *, footer > *')].filter((e) => {
            if (!e.checkVisibility({ visibilityProperty: true })) return false;
            const b = e.getBoundingClientRect(), whole = b.top >= strip.top - 1 && b.bottom <= strip.bottom + 1;
            if (!e.matches('button, select')) return !whole;
            e.focus({ preventScroll: true });
            const css = getComputedStyle(e), out = parseFloat(css.outlineOffset) + parseFloat(css.outlineWidth);
            return !whole || css.outlineStyle === 'none' || b.top - out < strip.top - 0.5 || b.bottom + out > strip.bottom + 0.5;
          }).map((e) => e.className);
          on.focus({ preventScroll: true });
          return off;
        }, i);
        check(`${set}, lane ${i + 1}: no control of the lane, nor the ring around it, is cut at the edge of the panel`, cut.length === 0, cut);
        await page.click('#wrote-close');
      }
    }
  });
}

// "Try again" that fails again leaves the keyboard on itself.
async function tryAgain(browser) {
  await onSizes(browser, SCREENS.map((s) => [s.width, s.height]), async (page) => {
    let blocked = true;
    await page.route(/texts-loose-0\.50-9\.js/, (route) => (blocked ? route.fulfill({ body: '' }) : route.continue()));      // the file comes, and holds nothing
    await still(page, 'code', 'loose', '0.50', 9, 2, 1);
    await page.locator('.lane .wrote').first().focus();
    await page.keyboard.press('Enter');
    await page.locator('#wrote-failed').waitFor();
    const on = () => page.evaluate(() => document.activeElement.id);
    check('a first load that fails leaves the keyboard on the heading', (await on()) === 'wrote-title', await on());
    for (const time of ['once', 'twice']) {
      await page.focus('#wrote-again');
      await page.keyboard.press('Enter');
      await page.waitForFunction(() => document.querySelector('#wrote-loading').hidden && !document.querySelector('#wrote-failed').hidden);
      await page.waitForTimeout(60);
      check(`after it failed again, ${time}, the keyboard is on "Try again"`, (await on()) === 'wrote-again', await on());
    }
    // who went on meanwhile is not called back
    let go = null;
    await page.unroute(/texts-loose-0\.50-9\.js/);
    await page.route(/texts-loose-0\.50-9\.js/, async (route) => { await new Promise((done) => { go = done; }); await (blocked ? route.fulfill({ body: '' }) : route.continue()); });
    await page.keyboard.press('Enter');
    while (!go) await page.waitForTimeout(20);
    await page.focus('#play');
    go();
    await page.locator('#wrote-failed').waitFor();
    await page.waitForTimeout(60);
    check('who went to Play meanwhile stays there', (await on()) === 'play', await on());
    blocked = false;
    go = null;
    await page.focus('#wrote-again');
    await page.keyboard.press('Enter');
    while (!go) await page.waitForTimeout(20);
    go();
    await page.locator('#wrote-text').waitFor();
    check('once it loads the keyboard is on the heading, over the text', (await on()) === 'wrote-title', await on());
  });
}

// The message that runs did not load is in view, and lies over no control: not over Play, which tries again.
async function messageClear(browser) {
  const sees = (page) => page.evaluate(() => {
    const m = document.querySelector('#problem'), b = m.getBoundingClientRect();
    const over = [...document.querySelectorAll('button, select, input')].filter((e) => {
      if (!e.checkVisibility() || e.closest('[inert]')) return false;
      const c = e.getBoundingClientRect();
      return ['play', 'timeline', 'speed', 'marks'].includes(e.id) && c.left < b.right && c.right > b.left && c.top < b.bottom && c.bottom > b.top;
    }).map((e) => e.id);
    return { shown: m.checkVisibility() && b.top >= 0 && b.bottom <= innerHeight && m.contains(document.elementFromPoint(b.left + 5, b.top + 5)) && m.contains(document.elementFromPoint(b.right - 5, b.bottom - 5)), over, box: [b.top, b.bottom], text: m.innerText };
  });
  const good = (s) => s.shown && s.over.length === 0 && s.text === 'These runs could not be loaded.';
  await onSizes(browser, [...PHONES, ...WIDE], async (page, { phone }) => {
    for (const set of ['world-plain', 'world-agents-get-stuck', 'code', 'lean-given']) {
      await page.evaluate((id) => { const load = Race.load; Race.load = (key) => (key === `${id}|index` ? Promise.reject(new Error('gone')) : load(key)); return Race.app.set(id).finally(() => { Race.load = load; }); }, set);
      let s = await sees(page);
      check(`${set}: a set that does not load, its card open: the message is in view and over no control of the race`, good(s) && await page.locator('#card').isVisible() && await clearOf(page, '#play'), s);
      const under = await covered(page, '#card');
      check(`${set}: and no control of the card stays under it`, under.length === 0, under);
      await page.click('#card-close');
      s = await sees(page);
      check(`${set}: its card closed: the same`, good(s) && await clearOf(page, '#play'), s);
      await page.click('#world');
      const list = await page.evaluate(() => [document.querySelector('#worlds').getBoundingClientRect().bottom, document.querySelector('#problem').getBoundingClientRect().top]);
      check(`${set}: nor does the open list of runs lie over it`, list[0] <= list[1], list);
      await page.keyboard.press('Escape');
      await page.click('#play');
      await ready(page);
      check(`${set}: Play loads it`, !(await page.locator('#problem').isVisible()) && (await state(page)).set === set);
      // then one race of it, asked for from the top of the page and from its end
      for (const where of ['the top', 'the end']) {
        await page.evaluate((end) => { Race.app.pause(); scrollTo(0, end ? 1e5 : 0); const load = Race.load; Race.load = () => Promise.reject(new Error('gone')); const s = Race.app.state(); return Race.app.open(s.kind, s.budget, s.steps, s.task).finally(() => { Race.load = load; }); }, where === 'the end');
        s = await sees(page);
        const choices = await page.evaluate(() => { const b = document.querySelector('#problem').getBoundingClientRect(); return [...document.querySelectorAll('#choose button')].filter((e) => { const c = e.getBoundingClientRect(); return c.left < b.right && c.right > b.left && c.top < b.bottom && c.bottom > b.top; }).map((e) => e.textContent); });
        check(`${set}: a race that does not load, from ${where} of the page: the same, and over none of the choices`, good(s) && choices.length === 0 && (phone ? await clearOf(page, '#play') : true), [s, choices]);
        await page.evaluate(() => { const s2 = Race.app.state(); return Race.app.open(s2.kind, s2.budget, s2.steps, s2.task); });
      }
    }
  }, {});
}

// All runs on the big screen: what lies under the bar at the bottom is said to be there, and can be scrolled to.
async function underTheBar(browser) {
  await onSizes(browser, WIDE, async (page, { width, height }) => {
    const last = () => page.evaluate(() => {
      const bar = document.querySelector('#field-bar').getBoundingClientRect().top, sign = document.querySelector('#field-more');
      const low = (q) => Math.max(...[...document.querySelectorAll(q)].filter((e) => e.checkVisibility()).map((e) => e.getBoundingClientRect().bottom));
      return { bar, verdicts: low('#field-side :is(li, p)'), scores: low('#labels .score > .stay > *'), more: document.documentElement.scrollHeight - innerHeight - scrollY,
        sign: !!sign?.checkVisibility() && sign.innerText === 'More below' && (() => { const b = sign.getBoundingClientRect(); return b.bottom <= bar + 1 && b.top >= 0 && b.height >= 20; })() };
    });
    for (const { id } of await page.evaluate(() => Race.get('sets'))) {
      await page.evaluate((x) => Race.app.set(x), id);
      if (await page.locator('#card').isVisible()) await page.click('#card-close');
      await page.evaluate(() => Race.app.field());
      for (const [kind, budget] of await page.evaluate(() => theIndex().kinds.flatMap((k) => theIndex().budgets.map((b) => [k, b])))) {
        if ((await page.locator('#field-kinds button').count()) > 0) { await page.click(`#field-kinds button[value="${kind}"]`); await page.click(`#field-budgets button[value="${budget}"]`); }
        await page.evaluate(() => scrollTo(0, 0));
        await page.waitForFunction(() => Race.app.state().field.settled);
        await page.waitForTimeout(60);
        const a = await last(), whole = a.verdicts <= a.bar && a.scores <= a.bar;
        await page.evaluate(() => scrollTo(0, 1e5));
        await page.waitForTimeout(60);
        const z = await last();
        check(`${id}, ${kind} $${budget}: all scores and verdicts are over the bar, or "More below" says so, and scrolling brings them there`, (whole || a.sign) && a.sign === a.more > 8 && z.verdicts <= z.bar && z.scores <= z.bar && !z.sign, [a, z]);
        if (id === 'practice' && width === 1200 && height === 800) check(`${id}, ${kind} $${budget}: there the verdicts and notes are whole without scrolling`, a.verdicts <= a.bar, a);
      }
      await page.evaluate(() => Race.app.back());
    }
  });
}

// On the phone the kind and the money are chosen at the end of all runs. Whether the tasks are sound, for what was just chosen, stands there too.
async function soundBeside(browser) {
  await onSizes(browser, PHONES, async (page) => {
    for (const { id, world } of await page.evaluate(() => Race.get('sets'))) {
      await page.evaluate((x) => Race.app.set(x), id);
      if (await page.locator('#card').isVisible()) await page.click('#card-close');
      await page.evaluate(() => Race.app.field());
      await page.waitForFunction(() => Race.app.state().field.settled);
      const again = page.locator('#tasks-sound-again');
      if (world) {
        check(`${id}: with nothing to choose the line is not said twice`, !(await again.isVisible()));
        continue;
      }
      const off = [], said = new Set();
      for (const [kind, budget] of await page.evaluate(() => theIndex().kinds.flatMap((k) => theIndex().budgets.map((b) => [k, b])))) {
        await page.click(`#field-kinds button[value="${kind}"]`);
        await page.locator(`#field-budgets button[value="${budget}"]`).scrollIntoViewIfNeeded();
        await page.click(`#field-budgets button[value="${budget}"]`);
        await page.waitForFunction(() => Race.app.state().field.settled);
        const text = await again.innerText(), wanted = `${SOUND} ${soundOf({ id }, { kind, budget })}`;
        said.add(text);
        const pressed = await clearOf(page, `#field-budgets button[value="${budget}"]`), clear = await clearOf(page, '#tasks-sound-again');
        if (text.replace(/\s+/g, ' ') !== wanted || !clear || !pressed || (await page.locator('#tasks-sound').innerText()).replace(/\s+/g, ' ') !== wanted) off.push([kind, budget, text, clear, pressed]);
      }
      check(`${id}: after each choice its line is in view beside the choices, word for word`, off.length === 0 && said.size >= 1, off);
      const [wide, inner] = await noSideScroll(page);
      check(`${id}: no sideways scroll there`, wide <= inner, [wide, inner]);
    }
  });
  await onSizes(browser, [[1200, 800]], async (page) => {
    await page.evaluate(() => Race.app.field());
    check('on the big screen it is said once, beside the lights', !(await page.locator('#tasks-sound-again').isVisible()) && await page.locator('#tasks-sound').isVisible());
  });
}

// The line on the tasks looks like a warning in exactly the cells of which the scoring says not to trust them, in all sets, at both its places.
async function warned(browser) {
  await onSizes(browser, [[390, 844], [844, 390], [1200, 800]], async (page, { phone }) => {
    const found = [], due = [], off = [];
    for (const { id } of await page.evaluate(() => Race.get('sets'))) {
      await page.evaluate((x) => Race.app.set(x), id);
      if (await page.locator('#card').isVisible()) await page.click('#card-close');
      await page.evaluate(() => Race.app.field());
      for (const [kind, budget] of await page.evaluate(() => theIndex().kinds.flatMap((k) => theIndex().budgets.map((b) => [k, b])))) {
        if ((await page.locator('#field-kinds button').count()) > 0) { await page.click(`#field-kinds button[value="${kind}"]`); await page.click(`#field-budgets button[value="${budget}"]`); }
        const cell = `${id} ${kind} $${budget}`, warns = warnedOf({ id }, { kind, budget });
        if (warns) due.push(cell);
        for (const at of ['#tasks-sound', '#tasks-sound-again']) {
          const line = page.locator(at);
          if (!(await line.isVisible())) { if (at === '#tasks-sound' || warns && phone) off.push([cell, at, 'not shown']); continue; }
          const seen = await line.evaluate((e) => {
            const sign = e.querySelector('.sign'), css = getComputedStyle(e), box = sign.getBoundingClientRect(), last = getComputedStyle(e.lastElementChild);
            return { sign: sign.checkVisibility() && box.width >= 16 && box.left >= e.getBoundingClientRect().left && getComputedStyle(sign).stroke === 'rgb(255, 92, 92)', rule: css.borderLeftStyle === 'solid' && parseFloat(css.borderLeftWidth) >= 3 && css.borderLeftColor === 'rgb(255, 92, 92)', heavy: +last.fontWeight >= 600, ink: last.color, hidden: sign.ariaHidden };
          });
          const all = seen.sign && seen.rule && seen.heavy, none = !seen.sign && !seen.rule && !seen.heavy;
          if (all) found.push(`${cell} ${at}`);
          if ((warns ? !all : !none) || seen.ink !== 'rgb(232, 238, 252)' || seen.hidden !== 'true') off.push([cell, at, seen]);
        }
      }
      await page.evaluate(() => Race.app.back());
    }
    check(`the warning look is in the cells that scores.json says not to trust and in no other (${due.join(', ')})`, off.length === 0 && due.length > 0 && found.length === due.length * (phone ? 2 : 1), [off.slice(0, 3), found]);
  });
}

// The step that the panel shows has a ring on the lane's map, which goes with every way to another step, and with the panel.
// On the phone the map of that step's try is over the panel, where the screen has room for it.
async function chosen(browser) {
  await onSizes(browser, [[390, 664], [390, 844], [412, 915], [1200, 800]], async (page, { phone }) => {
    const seen = () => page.evaluate(() => { const s = Race.app.state(); return { wrote: s.wrote, rings: s.lanes.map((l) => l.drawn.chosen), setups: s.lanes.map((l) => l.setup) }; });
    // The ring as drawn: white pixels all around at its distance from the step, which no lane has without the panel.
    const white = (i, x, y, r) => page.evaluate(([n, ...at]) => {
      const c = document.querySelectorAll('.lane canvas')[n], scale = c.width / c.clientWidth, ctx = c.getContext('2d');
      let on = 0;
      for (let k = 0; k < 24; k++) {
        const a = (k / 24) * 2 * Math.PI;
        on += [-0.7, 0, 0.7].some((out) => {              // the line is not much wider than a pixel
          const d = ctx.getImageData(Math.floor((at[0] + (at[2] + out) * Math.cos(a)) * scale), Math.floor((at[1] + (at[2] + out) * Math.sin(a)) * scale), 1, 1).data;
          return Math.min(d[0], d[1], d[2]) > 130 && d[3] > 130;
        });
      }
      return on;
    }, [i, x, y, r]);
    const place = (i) => page.evaluate((n) => {
      const s = Race.app.state(), lane = document.querySelectorAll('.lane')[n], e = lane.querySelector('.stage'), b = e.getBoundingClientRect(), edge = parseFloat(getComputedStyle(e.nextElementSibling).paddingLeft);
      const { nodes } = Race.get(`${s.set}|${s.kind}|${s.budget}|${s.steps}`).tasks[s.task], kind = theIndex().setups.find((x) => x.id === s.lanes[n].setup).kind, { copies } = Race.laneLayout(kind, nodes, b.width - 2 * edge, b.height);
      const { scope, step } = s.wrote, c = copies[scope], p = c.points[step], head = lane.querySelector('header'), h = head.getBoundingClientRect();
      const frame = c.frame ?? { y: p.y - 12, h: 24 }, ring = c.r + 10.2;
      return { x: edge + p.x, y: p.y + b.top - lane.querySelector('canvas').getBoundingClientRect().top, r: c.r + 9.5, top: b.top + Math.max(0, frame.y), bottom: b.top + frame.y + frame.h, ring: [b.top + p.y - ring, b.top + p.y + ring], under: head.inert ? document.querySelector('#top').getBoundingClientRect().bottom : h.bottom, over: document.querySelector('#wrote').getBoundingClientRect().top,
        spots: c.points.map((q) => [b.left + edge + q.x, b.top + q.y]) };
    }, i);
    for (const [set, task] of [['code', 2], ['lean-given', 0]]) {
      await still(page, set, 'loose', '0.50', 9, task, 0.6);
      check(`${set}: no ring while the panel is closed`, (await seen()).rings.every((x) => x === null));
      for (const i of [0, 1, 2]) {
        const off = [], ways = [];
        const look = async (way) => {
          await page.waitForTimeout(30);
          const s = await seen(), own = s.wrote && JSON.stringify([s.wrote.scope, s.wrote.step]), at = await place(i), drawn = await white(i, at.x, at.y, at.r);
          ways.push(way);
          if (!s.wrote || s.rings.some((x, n) => (n === i ? JSON.stringify(x) !== own : x !== null)) || drawn < 22) off.push([way, s, drawn]);
          if (phone && (at.ring[0] < at.under - 1 || at.ring[1] > at.over + 1)) off.push([`${way}: the ring is cut`, s.wrote, at]);
          if (phone && (at.top < at.under - 6 || at.bottom > at.over + 6)) off.push([`${way}: the map is not in sight`, s.wrote, at]);      // but for what the ring needs beyond it
          return at;
        };
        await page.locator('.lane .wrote').nth(i).click();
        await look('opening');
        for (const id of ['earlier', 'earlier', 'later']) { await page.locator(`#wrote-${id}`).evaluate((e) => e.click()); await look(`${id} step`); }
        if (i === 2) for (const k of [2, 1, 0, 2]) { await page.locator('#wrote-tries button').nth(k).click(); await look(`try ${k + 1}`); }
        const at = await look('again');
        const free = at.spots.findIndex(([, y], n) => n !== 0 && !phone || y > at.under + 2 && y < at.over - 2);
        if (free < 0) off.unshift(['no step of the map is in sight', at]); else await page.mouse.click(...at.spots[free]);
        await look('a tap on a step');
        const tapped = (await seen()).wrote.step === free;
        await page.evaluate(() => Race.app.seek(1));
        await look('the end of the race, where the lane is dim');
        await page.evaluate(() => Race.app.seek(0.6));
        const [other] = (await seen()).setups.filter((_, n) => n !== i);
        await page.evaluate(([n, x]) => { const e = document.querySelectorAll('.lane .who')[n]; e.value = x; e.dispatchEvent(new Event('change')); }, [i, other]);
        await look('another setup in the lane');
        check(`${set}, lane ${i + 1}: the step shown has the ring, it alone${phone ? ', and its map is over the panel' : ''}, after ${ways.join(', ')}`, off.length === 0 && tapped, off.slice(0, 2));
        const last = await place(i);
        await page.click('#wrote-close');
        await page.waitForTimeout(60);
        const s = await seen(), left = await white(i, last.x, last.y, last.r);
        check(`${set}, lane ${i + 1}: closing the panel takes the ring away and puts the lanes back`, s.rings.every((x) => x === null) && left < 12 && (await page.evaluate(() => document.querySelector('#lanes').scrollTop === 0 && !document.querySelector('.nameless, [inert]'))), [s, left]);
      }
    }
  });
}

// Of what the panel shows, the viewer's own moves are said to a screen reader, once each; the race as it goes on is not.
async function told(browser) {
  await onSizes(browser, SCREENS.map((s) => [s.width, s.height]), async (page) => {
    await still(page, 'code', 'loose', '0.50', 9, 2, 0.35);
    await page.evaluate(() => { window.said = []; new MutationObserver(() => window.said.push(document.querySelector('#wrote-told').textContent)).observe(document.querySelector('#wrote-told'), { childList: true, characterData: true, subtree: true }); });
    const says = async (what, act, wanted) => {
      await page.evaluate(() => { window.said.length = 0; });
      await act();
      await page.waitForTimeout(400);
      const now = await page.evaluate(() => {
        const show = (q) => { const e = document.querySelector(`#wrote-${q}`); return e.checkVisibility() ? e.textContent.replace(/\.$/, '') : null; }, t = document.querySelector('#wrote-tries [aria-pressed="true"]');
        return { said: window.said.filter(Boolean), due: `${[t.checkVisibility() ? t.textContent : null, ...['step', 'none', 'version', 'state'].map(show)].filter(Boolean).join('. ')}.` };
      });
      check(`${what}: ${wanted ? 'the step and how it stands are said, once' : 'nothing is said'}`, wanted ? now.said.length === 1 && now.said[0] === now.due && /Step \d of 9\. (Version \d+\. |Nothing )/.test(now.due) : now.said.length === 0, now);
    };
    const click = (q) => () => page.locator(q).evaluate((e) => e.click());
    await says('the panel opened', click('.lane:nth-child(3) .wrote'), true);
    await says('"Earlier step"', click('#wrote-earlier'), true);
    await says('"Later step"', click('#wrote-later'), true);
    await says('another try', click('#wrote-tries button:nth-child(3)'), true);
    await says('the time moved back to the start', () => page.evaluate(() => { for (const x of [300, 200, 0]) { const e = document.querySelector('#timeline'); e.value = String(x); e.dispatchEvent(new Event('input', { bubbles: true })); } }), true);
    await page.evaluate(() => Race.app.speed(4));
    await says('the race goes on', () => page.evaluate(() => { document.querySelector('#play').click(); return new Promise((done) => { setTimeout(done, 4000); }); }), false);
    const moved = await page.evaluate(() => { Race.app.pause(); return [document.querySelector('#wrote-version').textContent, Race.app.state().u]; });
    check('though meanwhile the race came to another text of the step', moved[0] !== '' && moved[1] > 0.1, moved);
    const live = await page.evaluate(() => [[...document.querySelectorAll('#wrote [aria-live]')].length, document.querySelector('#wrote-told').ariaLive, document.querySelector('#wrote-told').closest('[inert], [aria-hidden]') === null]);
    check('one place says it, and it is in reach', JSON.stringify(live) === '[0,"polite",true]', live);
    await says('the panel closed', click('#wrote-close'), false);
  });
}

// The four sets of runs on real tasks on small, low and sideways screens: the card, the panel with a text of 60 lines of 120 characters, the key and all runs.
async function realSmall(browser) {
  await onSizes(browser, [...PHONES, [844, 390], [667, 375], [640, 360], [600, 400], [900, 690], [1200, 690]], async (page, { phone, upright, width }) => {
    const side = async (where) => { const [wide, inner] = await noSideScroll(page); check(`${where}: no sideways scroll`, wide <= inner, [wide, inner]); };
    const bare = async (where, within) => { const off = await covered(page, within); check(`${where}: nothing lies over a control that the keyboard reaches`, off.length === 0, off); };
    for (const set of ['code', 'code-given', 'lean', 'lean-given']) {
      await page.evaluate((x) => Race.app.set(x), set);
      await side(`${set}, its card open`);
      if (upright || !phone) check(`${set}: who made the texts is whole on the first screen of the card, clear of the play bar`, (await page.evaluate(() => scrollY)) === 0 && await clearOf(page, '#card-made'), await page.locator('#card-made').boundingBox());
      else {
        await page.evaluate(() => document.querySelector('#card-made').scrollIntoView({ block: 'nearest' }));
        check(`${set}: who made the texts is reached by scrolling, clear of the play bar`, await clearOf(page, '#card-made'));
      }
      await bare(`${set}, its card open`);
      await page.evaluate(() => { document.querySelector('#card-close').click(); scrollTo(0, 0); });
      await still(page, set, 'loose', '0.50', 9, undefined, 0.6);
      await side(`${set}, 9 steps`);
      await bare(`${set}, 9 steps`);
      await page.evaluate(() => scrollTo(0, 0));
      await page.click('#marks');
      await bare(`${set}, the key open`, '#marks-note');
      await side(`${set}, the key open`);
      await page.keyboard.press('Escape');

      // the longest texts there may be, in place of those of this race
      await page.evaluate(async () => {
        const s = Race.app.state(), file = await Race.load(`${s.set}|texts|${s.kind}|${s.budget}|${s.steps}`);
        for (const key of Object.keys(file)) file[key] = Array.from({ length: 60 }, (_, i) => `${String(i + 1).padStart(3, '0')} ${'x'.repeat(115)}E`).join('\n');
      });
      for (const i of [0, 2]) {
        const where = `${set}, lane ${i + 1}, the panel open`;
        await page.locator('.lane .wrote').nth(i).click();
        for (let n = 0; n < 9 && !(await page.locator('#wrote-text').isVisible()); n++) { await page.locator('#wrote-earlier').evaluate((e) => e.click()); await page.waitForTimeout(30); }      // to a step that has one
        await side(where);
        const first = await page.evaluate(() => {
          const box = (q) => document.querySelector(q).getBoundingClientRect(), panel = box('#wrote'), bar = box('#transport'), text = box('#wrote-text');
          return { panel: [panel.top, panel.bottom, bar.top], lines: (Math.min(text.bottom, panel.bottom) - Math.max(text.top, panel.top) - 9) / 20.3 };
        });
        check(`${where}: who made the text, the lane's name, Close, the time, Play and the badge are in view, ${width === 844 || upright || !phone ? 'and 3 lines of the text' : 'and the text by scrolling'}`, (await Promise.all(['#wrote-made', '#wrote-title', '#wrote-who', '#wrote-close', '#now', '#play', '#badge'].map((q) => clearOf(page, q)))).every(Boolean) && (first.lines >= 3 || phone && !upright && width < 844), first);
        // the text of the step scrolled to, by the keyboard and to the panel's end
        const under = () => page.evaluate(() => {
          const e = document.querySelector('#wrote-text').getBoundingClientRect(), head = document.querySelector('#wrote header').getBoundingClientRect().bottom, end = document.querySelector('#wrote').getBoundingClientRect().bottom;
          return (Math.min(e.bottom, end) - Math.max(e.top, head) - 9) / 20.3;
        });
        const kept = async () => (await Promise.all(['#wrote-made', '#wrote-title', '#wrote-close'].map((q) => clearOf(page, q)))).every(Boolean);
        await page.focus('#wrote-text');
        await page.waitForTimeout(30);
        check(`${where}, the text reached: 3 lines of it or more are under the header, which keeps who made it, the heading and Close in view`, (await under()) >= 3 && await kept(), await under());
        await page.evaluate(() => document.querySelector('#wrote').scrollTo(0, 1e5));
        check(`${where}, scrolled to its end: who made the text, the heading and Close are in view`, await kept());
        await page.evaluate(() => document.querySelector('#wrote').scrollTo(0, 0));
        const read = await page.evaluate(async () => {
          const e = document.querySelector('#wrote-text'), p = document.querySelector('#wrote'), b0 = e.getBoundingClientRect();
          e.scrollTo(1e5, 1e5);
          await new Promise((done) => requestAnimationFrame(done));
          return { side: e.scrollLeft > 0 && e.scrollLeft + e.clientWidth >= e.scrollWidth - 1, down: e.scrollTop + e.clientHeight >= e.scrollHeight - 1, wide: [e.scrollWidth > 900, b0.left >= p.getBoundingClientRect().left && b0.right <= p.getBoundingClientRect().right], size: getComputedStyle(e).fontSize, page: scrollY };
        });
        check(`${where}: lines of 120 characters and 60 lines scroll inside the text, both ways to their end`, read.side && read.down && read.wide.every(Boolean) && read.size === '14px' && read.page === 0, read);
        await bare(where);
        await page.evaluate(() => document.querySelector('#wrote').scrollTo(0, 0));
        await page.locator('#wrote-asked').click();
        await page.waitForTimeout(60);
        const open = await page.evaluate(() => {
          const e = document.querySelector('#wrote-prompt').getBoundingClientRect(), p = document.querySelector('#wrote').getBoundingClientRect(), head = document.querySelector('#wrote header').getBoundingClientRect().bottom, button = document.querySelector('#wrote-asked').getBoundingClientRect();
          return { lines: (Math.min(e.bottom, p.bottom) - Math.max(e.top, head) - 9) / 20.3, whole: e.bottom <= p.bottom + 1, button: button.top >= head - 1 };
        });
        check(`${where}: what the agent was first asked opens in view under its button, with 3 lines of it or more`, open.lines >= 3 && open.whole && open.button, open);
        check(`${where}, the first prompt open: who made the text, the heading and Close are in view, with nothing over them`, await kept());
        await page.evaluate(() => document.querySelector('#wrote').scrollTo(0, 1e5));
        check(`${where}, the first prompt open and scrolled to the end: they still are`, await kept());
        check(`${where}, the first prompt open: Play, the time and the badge are still in view`, (await Promise.all(['#now', '#play', '#badge'].map((q) => clearOf(page, q)))).every(Boolean));
        await page.evaluate(() => document.querySelector('#wrote').scrollTo(0, 0));
        check(`${where}, the first prompt open: at its top who made the text and Close are in view`, await clearOf(page, '#wrote-made') && await clearOf(page, '#wrote-close'));
        await bare(`${where}, the first prompt open`);
        await page.evaluate(() => document.querySelector('#wrote-close').click());
      }
      await page.evaluate(() => Race.app.field());
      await page.waitForFunction(() => Race.app.state().field.settled);
      await side(`${set}, all runs`);
      await bare(`${set}, all runs`);
      await page.evaluate(() => Race.app.back());
    }
  });
}

(async () => {
  const parts = process.argv[3]?.split(',');
  const browser = await chromium.launch();
  try {
    for (const size of SCREENS) {
      screen = `${size.width} px`;
      for (const part of [race, honesty, key, unmarked, rests, noIndex, access, captions, passedFirst, allRuns, planted, worlds, realTasks, wrote, keyboard]) if (!parts || parts.includes(part.name)) await part(browser, size);
    }
    for (const part of [wayOut, uncovered, small, fullScreen, stepsInSight, tryAgain, messageClear, underTheBar, soundBeside, warned, chosen, told, realSmall]) if (!parts || parts.includes(part.name)) await part(browser);
    console.log(parts ? `the checks of ${parts.join(', ')} passed` : 'all checks passed');
  } catch (e) {
    console.error(e.message);
    process.exitCode = 1;
  } finally {
    await browser.close();
  }
})();
