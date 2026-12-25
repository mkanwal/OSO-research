// The Lead's number check: what the built page shows against the run folder it was made from.
//   node viewer/test/numbers.js build/viewer runs/practice-toy
// Everything expected is worked out here from results.jsonl, scores.json, report.md and, for the count of each try, the run's own log; nothing is taken from the page's own code or
// data files. The page is used as a person would, by its buttons, and read from the screen. The one help it gives is where a
// light lies (Race.app.state().field.places x and y), so that it can be clicked. Lists every mismatch; exit code 1 if any.
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright');

const [built = 'build/viewer', folder = 'runs/practice-toy'] = process.argv.slice(2);
const results = fs.readFileSync(path.join(folder, 'results.jsonl'), 'utf8').trim().split('\n').map((l) => JSON.parse(l));
const report = fs.readFileSync(path.join(folder, 'report.md'), 'utf8');
const MEANING = '"Not resolved" means these runs cannot tell, not that the two are equal.';     // on the page, and in the report's own words
const { cells } = JSON.parse(fs.readFileSync(path.join(folder, 'scores.json'), 'utf8'));

const LABEL = {
  single: 'Single agent', manager: 'Manager + workers', best_of_3: 'Three separate tries', manager_cheap_workers: 'Manager + cheap workers',
};
const RACERS = ['single', 'manager', 'best_of_3'], CHEAP = 'manager_cheap_workers';
const KINDS = ['loose', 'tight'], BUDGETS = ['0.50', '2.00'], LEVELS = [3, 4, 6, 9, 13, 19, 28, 40];

// ---- what should be on the screen

const E12 = 10n ** 12n;
// Money in the files is whole units of 1e-12 dollars; to cents in whole numbers, half a cent up.
const cents = (units) => {
  const c = (BigInt(units) * 100n + E12 / 2n) / E12;
  return `$${c / 100n}.${String(c % 100n).padStart(2, '0')}`;
};
const units = (dollars) => { const [d, c] = dollars.split('.'); return BigInt(d + c) * E12 / 100n; };
const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s) % 60).padStart(2, '0')}`;
const ending = (r) => (r.status === 'finished' ? 'Finished' : r.stop === 'done' ? 'Handed in a wrong answer' : r.stop === 'money' ? 'Out of money' : `Ended: ${r.status}, ${r.stop}`);
const sentence = (r) => ({
  Finished: `Finished in ${clock(r.wall_s)} for ${cents(r.spent)}`,
  'Handed in a wrong answer': `Handed in a wrong answer: ${r.steps_standing} of ${r.steps} steps right`,
  'Out of money': `Out of money at ${r.steps_standing} of ${r.steps} steps`,
}[ending(r)] ?? ending(r));
// The same end as a caption tells it, after the name of the setup.
const told = (r) => ({
  Finished: `finished in ${clock(r.wall_s)} for ${cents(r.spent)}.`,
  'Handed in a wrong answer': 'handed in an answer. It failed the hidden check.',
  'Out of money': `ran out of money at ${r.steps_standing} of ${r.steps} steps.`,
}[ending(r)]);
const TELLS_AN_END = /^(finished in|handed in an answer|ran out of money)/;
// The right steps of each of the three tries at the end, from the run's log: the pieces of the try's last proposal that a
// `result` line of the log matches with a step.
function rightOfTries(r) {
  const log = fs.readFileSync(path.join(folder, 'logs', `${r.run_id}.jsonl`), 'utf8').trim().split('\n').map((l) => JSON.parse(l));
  const matched = new Set(log.filter((e) => e.e === 'result' && e.matched !== null).map((e) => `${e.piece} ${e.sha}`));
  return [1, 2, 3].map((k) => {
    const last = log.findLast((e) => e.e === 'propose' && e.ctx === `root/try${k}`);
    return Object.entries(last?.pieces ?? {}).filter(([piece, sha]) => matched.has(`${piece} ${sha}`)).length;
  });
}
const task = (r) => Number(r.task_id.split('-').at(-1));
const of = (kind, budget) => results.filter((r) => r.kind === kind && r.budget_usd === budget);

// The score as a range, with the middle only where the range is at most a rung and a half wide: the report's rule.
function score({ steps, lo, hi }) {
  const word = (n) => (n < LEVELS[0] ? `below ${LEVELS[0]}` : n > LEVELS.at(-1) ? `above ${LEVELS.at(-1)}` : n.toFixed(1));
  if (word(lo) === word(hi)) return word(lo);
  const rung = Math.log(LEVELS.at(-1) / LEVELS[0]) / (LEVELS.length - 1);
  const range = `${word(lo)} to ${word(hi)}`;
  return Math.log(hi / Math.max(lo, 0.1)) / rung <= 1.5 ? `${word(steps)} (${range})` : range;
}

// ---- comparing

let untoldEnds = 0;                       // ends of lanes that no caption of their race tells: the page keeps captions apart
const compared = {}, wrong = [], lanesSeen = new Set(), lightsSeen = new Set();
function same(what, where, shown, expected, agree = shown === expected) {
  compared[what] = (compared[what] ?? 0) + 1;
  if (!agree) wrong.push(`${what}, ${where}: the page shows ${JSON.stringify(shown)}, the files say ${JSON.stringify(expected)}`);
}

async function open(browser, width, height) {
  const context = await browser.newContext({ viewport: { width, height }, reducedMotion: 'reduce' });     // opens paused, no moves to wait for
  await context.route(/^https?:/, (route) => route.abort());
  const page = await context.newPage();
  await page.goto(pathToFileURL(path.resolve(built, 'index.html')).href);
  await loaded(page);
  return page;
}
const loaded = (page) => page.waitForFunction(() => document.querySelectorAll('.lane').length === 3
  && [...document.querySelectorAll('.lane .story')].every((e) => e.textContent), null, { timeout: 10000 });

// The captions of a race, each read from the screen just after its mark under the timeline.
const captionsOf = (page) => page.evaluate(() => {
  const bar = document.querySelector('#timeline'), caption = document.querySelector('#caption');
  return [...document.querySelectorAll('#ticks i')].map((tick) => {
    bar.value = String(Math.min(1000, Math.floor(parseFloat(tick.style.left) * 10) + 1));
    bar.dispatchEvent(new Event('input', { bubbles: true }));
    return caption.checkVisibility() ? caption.innerText.trim() : '';
  });
});

// Reads the captions, goes to the end of the race with the End key, and reads the lanes and the list beside them.
async function atEnd(page) {
  await loaded(page);
  const captions = await captionsOf(page);
  await page.focus('#timeline');
  await page.keyboard.press('End');
  const seen = await page.evaluate(() => {
    const text = (e) => (e && e.checkVisibility() ? e.innerText.trim() : null);
    const board = [...document.querySelectorAll('#board li')];
    return {
      about: text(document.querySelector('#about')), which: text(document.querySelector('#which')),
      lanes: [...document.querySelectorAll('.lane')].map((lane, i) => ({
        name: lane.querySelector('.who').selectedOptions[0].textContent, count: text(lane.querySelector('.count')), words: text(lane.querySelector('.words')),
        left: text(lane.querySelector('.left')), missing: text(lane.querySelector('.missing')), story: lane.querySelector('.story').textContent,
        board: text(board[i]) && ['name', 'result', 'money'].map((c) => text(board[i].querySelector(`.${c}`))),
      })),
    };
  });
  return { ...seen, captions };
}

// Compares the lanes with the runs of one task. `wide`: the big screen, which also has the list and the money left.
function compareLanes(seen, runs, where, setups, wide) {
  same('lane names', where, seen.lanes.map((l) => l.name).join(), setups.map((s) => LABEL[s]).join());
  let ends = 0;
  setups.forEach((setup, i) => {
    const lane = seen.lanes[i], r = runs.find((x) => x.setup === setup), at = `${where}, ${LABEL[setup]}`;
    if (!r) {
      same('a setup without a run says so', at, !!lane.missing?.includes('This setup did not run this task'), true);
      return;
    }
    lanesSeen.add(r.run_id);
    same('right steps in a lane', at, lane.count, `${r.steps_standing} of ${r.steps} steps`);
    same('outcome sentence in a lane', at, lane.words, sentence(r));
    same('the lane for a screen reader has the sentence', at, lane.story, `${sentence(r)}. (and "${r.steps_standing} of ${r.steps} steps")`,
      lane.story.includes(`${sentence(r)}.`) && lane.story.includes(`${r.steps_standing} of ${r.steps} steps`));
    if (setup === 'best_of_3') {
      same('right steps of each try, for a screen reader, the run\'s log', at,
        [...lane.story.matchAll(/Try (\d): (\d+) steps? right/g)].map((m) => `try ${m[1]}: ${m[2]}`).join(', '),
        rightOfTries(r).map((n, k) => `try ${k + 1}: ${n}`).join(', '));
    }
    // innerText breaks the line around the hidden "At" and comma beside the time
    const lines = seen.captions.map((c) => c.replace(/^At\s+\d+:\d\d\s*,\s*/, '')).filter((c) => c.startsWith(`${LABEL[setup]}: `))
      .map((c) => c.slice(LABEL[setup].length + 2)).filter((c) => TELLS_AN_END.test(c));
    if (!lines.length) untoldEnds += 1;
    ends += lines.length;
    for (const c of lines) {                                    // what is said of the pick of the tries may follow
      same(`caption of an end: ${ending(r)}`, at, c, told(r), c === told(r) || c.startsWith(`${told(r)} `));
    }
    if (!wide) return;
    same('outcome beside the lanes', at, lane.board[1], ending(r));
    same('dollars and time beside the lanes', at, lane.board[2], `${cents(r.spent)} in ${clock(r.wall_s)}`);
    same('dollars left in a lane', at, lane.left, `${cents(units(r.budget_usd) - BigInt(r.spent))} left`);
  });
  same('the captions of a race tell an end', where, ends, 'at least 1', ends > 0);
}

// Every task that all three main setups ran, by the buttons; `most` limits how many for each choice.
async function races(page, wide, most = Infinity) {
  for (const kind of KINDS) {
    await page.click(`#kinds button[value="${kind}"]`);
    for (const budget of BUDGETS) {
      await page.click(`#budgets button[value="${budget}"]`);
      for (const steps of LEVELS) {
        await page.click(`#levels button[value="${steps}"]`);
        const runs = of(kind, budget).filter((r) => r.steps === steps);
        const shared = [...new Set(runs.map(task))].filter((t) => RACERS.every((s) => runs.some((r) => r.setup === s && task(r) === t))).sort((a, b) => a - b);
        for (const [i, t] of shared.slice(0, most).entries()) {
          if (i) await page.click('#another');
          const where = `${wide ? '' : 'phone, '}${kind} $${budget} ${steps} steps, task ${t}`, here = runs.filter((r) => task(r) === t);
          let seen = await atEnd(page);
          same('task and choices named', where, `${seen.about}; ${seen.which}`, `${steps} steps, ${kind}, $${budget} each; Task ${i + 1} of ${shared.length}`);
          compareLanes(seen, here, where, RACERS, wide);
          await page.locator('.lane select').nth(1).selectOption(CHEAP);
          seen = await atEnd(page);
          compareLanes(seen, here, where, ['single', CHEAP, 'best_of_3'], wide);
          await page.locator('.lane select').nth(1).selectOption('manager');
        }
      }
    }
  }
}

// All runs: counts, table, scores, verdicts; with `lights`, every light is clicked, and the runs no lane has shown are watched.
async function field(page, lights) {
  await page.click('#see-all');
  for (const kind of KINDS) for (const budget of BUDGETS) {
    await page.click(`#field-kinds button[value="${kind}"]`);
    await page.click(`#field-budgets button[value="${budget}"]`);
    const where = `${lights ? '' : 'phone, '}all runs, ${kind} $${budget}`, runs = of(kind, budget);
    const cell = cells.find((c) => c.ladder === `toy ${kind}` && c.budget_usd === budget && c.reveal === 'hidden');
    if (await page.locator('#field-table').isHidden()) await page.click('#as-table');
    const seen = await page.evaluate(() => {
      const texts = (q, root = document) => [...root.querySelectorAll(q)].map((e) => e.innerText.trim());
      return {
        about: texts('#about')[0], counts: texts('#labels .n'), head: texts('#field-table thead th'),
        table: [...document.querySelectorAll('#field-table tbody')].map((b) => [...b.rows].map((row) => texts('th, td', row))),
        scores: [...document.querySelectorAll('#labels .score')].map((e) => [texts('.name', e)[0], texts('.value', e)[0]]),
        verdicts: [...document.querySelectorAll('#verdicts li')].map((e) => [texts('.name', e)[0], texts('.verdict', e)[0] ?? null, texts('.note', e)[0] ?? null]),
        meaning: texts('#not-resolved')[0],
      };
    });
    same('number of runs', where, seen.about, `${runs.length} runs, ${kind}, $${budget} each`);
    same('levels of the table', where, seen.head.slice(1).join(), LEVELS.join());
    const setups = Object.keys(cell.setups);
    same('setups of the table', where, seen.table.map((b) => b[0][0]).join(), setups.map((s) => LABEL[s]).join());
    setups.forEach((setup, i) => {
      const scored = cell.setups[setup], at = `${where}, ${LABEL[setup]}`;
      LEVELS.forEach((steps, n) => {
        const mine = runs.filter((r) => r.setup === setup && r.steps === steps), k = cell.steps.indexOf(steps);
        const ended = (word) => mine.filter((r) => ending(r) === word).length;
        const spot = `${at}, ${steps} steps`;
        same('runs per setup and level, scores.json', spot, seen.counts[i * LEVELS.length + n], `${scored.runs[k]} runs`);
        same('finished of runs per setup and level, scores.json', spot, seen.table[i][1][n + 1], `${scored.wins[k]} of ${scored.runs[k]}`);
        same('finished of runs per setup and level, results.jsonl', spot, seen.table[i][1][n + 1], `${ended('Finished')} of ${mine.length}`);
        same('wrong answers per setup and level', spot, seen.table[i][2][n + 1], String(ended('Handed in a wrong answer')));
        same('out of money per setup and level', spot, seen.table[i][3][n + 1], String(ended('Out of money')));
      });
      same('score text', at, seen.scores[i].join(': '), `${LABEL[setup]}: ${score(scored.fit.half)}`);
    });
    const said = setups.map((s) => [LABEL[s], cell.verdicts[s]?.text ?? null, cell.setups[s].notes.length ? `The scoring's note: ${cell.setups[s].notes.join('; ')}.` : null])
      .filter(([, verdict, note]) => verdict || note);
    same('verdict texts', where, JSON.stringify(seen.verdicts.map((v) => v.slice(0, 2))), JSON.stringify(said.map((v) => v.slice(0, 2))));
    same("the scoring's notes on setups", where, JSON.stringify(seen.verdicts.map((v) => [v[0], v[2]])), JSON.stringify(said.map((v) => [v[0], v[2]])));
    same('verdicts and notes in the table', where, JSON.stringify(seen.table.map((b) => [b[0][0], b.find((row) => row[0] === 'What the scoring says')?.[1].replace(/\s+/g, ' ')]).filter((x) => x[1])),
      JSON.stringify(said.map(([name, ...texts]) => [name, texts.filter(Boolean).join(' ')])));
    same('what "not resolved" means, report.md', where, seen.meaning, MEANING, seen.meaning === MEANING && report.includes(MEANING));
    if (!lights) continue;

    const lying = () => page.evaluate(() => Race.app.state().field.places.map(({ x, y }) => ({ x, y })));
    let places = await lying();
    same('number of lights', where, places.length, runs.length);
    const byWords = new Map(runs.map((r) => [`${LABEL[r.setup]}, ${r.steps} steps, task ${task(r) + 1}`, r]));
    for (let i = 0; i < runs.length; i++) {
      await page.locator('#lights').click({ position: places[i] });
      const words = await page.locator('#which-run').innerText(), r = byWords.get(words.split(':')[0]);
      if (!r) { same('the run of a light', where, words, 'a run in results.jsonl'); continue; }
      same('each run has one light', words, lightsSeen.has(r.run_id), false);
      lightsSeen.add(r.run_id);
      same('the run of a light: outcome, dollars, time', r.run_id, words.slice(words.indexOf(':') + 2), `${ending(r)}, ${cents(r.spent)}, ${clock(r.wall_s)}`);
      const k = cell.steps.indexOf(r.steps), { wins, runs: n } = cell.setups[r.setup];
      same('the share told with a light', r.run_id, await page.locator('#share').innerText(), `${wins[k]} of ${n[k]} finished at this level`);
      if (lanesSeen.has(r.run_id)) continue;
      await page.click('#watch');
      const seen1 = await atEnd(page), names = seen1.lanes.map((l) => Object.keys(LABEL).find((s) => LABEL[s] === l.name));
      same('the run picked is in a lane', r.run_id, names.includes(r.setup), true);
      compareLanes(seen1, runs.filter((q) => q.steps === r.steps && task(q) === task(r)), `watched, ${r.run_id}`, names, true);
      await page.click('#see-all');                                     // opens on the kind and budget of the race, which are these
      places = await lying();                                           // with the table open the rows are a little less high when laid out again
    }
  }
  await page.click('#back');
}

(async () => {
  const browser = await chromium.launch();
  try {
    const wide = await open(browser, 1200, 800);
    await races(wide, true);
    const byButtons = lanesSeen.size;
    await field(wide, true);
    const phone = await open(browser, 390, 844);
    await races(phone, false, 1);
    await field(phone, false);
    for (const [what, n] of Object.entries(compared)) console.log(`${String(n).padStart(6)}  ${what}`);
    console.log(`runs in results.jsonl: ${results.length}; seen at the end of a lane: ${lanesSeen.size} (${byButtons} by the race's own buttons); as a light: ${lightsSeen.size}`);
    console.log(`ends of lanes that no caption told: ${untoldEnds}`);
    if (lanesSeen.size !== results.length || lightsSeen.size !== results.length) wrong.push('not every run was seen');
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
