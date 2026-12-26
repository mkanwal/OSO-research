// The Lead's number check: what the built page shows against the run folders it was made from, a set of the page for each.
//   node viewer/test/numbers.js build/viewer runs/practice-toy [runs/world-plain ...]
// Everything expected is worked out here from results.jsonl, scores.json, report.md and, for the count of each try, the run's
// own log; what is said of a world, from configs/practice-worlds.json and configs/world-notes.json, and of runs on real tasks from
// configs/set-notes.json, with the facts counted from the run folder (folder.js). Nothing is taken from the
// page's own code or data files. The page is used as a person would, by its buttons, and read from the screen: a row is known
// by the name it carries. The one help the page gives is where a light lies (Race.app.state().field.places x and y), so that
// it can be clicked. Lists every mismatch; exit code 1 if any.
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright');
const { LABEL, KIND, RACERS, REAL, json, read, BY_ITSELF, spread, spoken, spokenOf, choose, loaded, pick, each } = require('./folder.js');

const [built = 'build/viewer', ...given] = process.argv.slice(2);
const MEANING = '"Not resolved" means these runs cannot tell, not that the two are equal.';     // on the page, and in the report's own words
const setupOf = (label) => Object.keys(LABEL).find((s) => LABEL[s] === label);

// The set being checked, and what is found of it; `take` puts a folder here.
let set, folder, results, report, cells, KINDS, BUDGETS, LEVELS, OTHERS;
let rests, untoldEnds, compared, wrong, lanesSeen, lightsSeen;
function take(at) {
  [compared, wrong, lanesSeen, lightsSeen] = [{}, [], new Set(), new Set()];      // first, so that a folder that cannot be read has its own result
  untoldEnds = 0;                         // ends of lanes that no caption of their race tells: the page keeps captions apart
  set = read(folder = at);
  ({ results, kinds: KINDS, budgets: BUDGETS, levels: LEVELS } = set);
  OTHERS = set.setups.filter((s) => !RACERS.includes(s));
  report = fs.readFileSync(path.join(folder, 'report.md'), 'utf8');
  ({ cells } = json(folder, 'scores.json'));
  // whether any run ends with a step that is right by itself, but builds on one that is wrong or missing
  rests = !!set.info && results.some((r) => set.at(r, Infinity).flat().some((s) => s.state === BY_ITSELF));
}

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
// The moment it is dated: the end of the run; of a run out of money, the last call refused for lack of it, by the run's log.
const endedAt = (r) => (ending(r) === 'Out of money' ? set.log(r).findLast((e) => e.e === 'refused' && 'left' in e).t : r.wall_s);
const TELLS_AN_END = /^(finished in|handed in an answer|ran out of money)/;
// Of each of the three tries, the final check of its answer, or undefined where none judged it.
const finals = (r) => [1, 2, 3].map((k) => set.log(r).find((e) => e.e === 'check' && e.level === 'final' && (e.by === `root/try${k}` || (e.by === 'root' && set.handed(r).includes(k - 1)))));
// The right steps of each of the three tries at the end, from the run's log: the pieces of the try's last proposal that a
// `result` line of the log matches with a step. In runs on real tasks such a line does not say it of a try: a piece is matched there
// only with all it builds on, so a piece right in one try is unmatched in another. So there it is what the final check of that
// try's answer matched. A try whose answer had none is counted as such a check would have: the pieces its last check called `ok`
// that are the task's own, and stand on nothing but such pieces, all the way down by the task's `deps`.
function rightOfTries(r) {
  const log = set.log(r);
  if (set.info) {
    return finals(r).map((final, i) => {
      const mine = `root/try${i + 1}`;
      if (final) return Object.keys(final.matched).length;
      const last = new Map(log.filter((e) => e.e === 'check' && e.by.startsWith(`${mine}/`)).flatMap((e) => Object.entries(e.pieces)));
      const good = (name) => last.get(name)?.[1] === 'ok' && last.get(name)[0] === set.answer(r, name) && set.task(r).nodes.find((n) => n.name === name).deps.every(good);
      return set.task(r).nodes.filter((n) => good(n.name)).length;
    });
  }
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

// ---- what should be said of a world

const HONEST = 'We set this world up to produce this pattern. It shows what the benchmark can see, not how real agents behave.';
const ALSO = 'Also follows from our settings:', FIRST_LOOK = 'Changed after a first look:', RECORDED = 'As recorded in the settings:';
const WATCH = 'Watch the race', CLOSE = 'Close', GOES_ON = 'More below';       // the card's buttons, and its cue
const SCORING = 'What the scoring says';
const UNIT = 'Task length finished half the time (steps)', PICKED = "With the checker's pick:";
const CEILING = "The checker's pick is a ceiling: the best the tries could have done had they picked perfectly.";
const NO_COMPARISON = 'The scoring makes no comparison of these two.';
const PICK = " (checker's pick)";         // how the config names that side of a pair
// The words of the plan, Task 2, for the two sides of `expect` and for how they relate.
const SIDE = {
  single: 'the single agent', manager: 'the manager with workers', best_of_3: 'the three separate tries',
  single_clears_memory: 'the single agent that clears its memory', [`best_of_3${PICK}`]: "the checker's pick among the three tries",
};
const PLANTED = {
  '>': (a, b) => `${a} should finish longer tasks than ${b}`, 'not above': (a, b) => `${a} should not finish longer tasks than ${b}`,
  'close to': (a, b) => `${a} and ${b} should finish tasks of about the same length`,
  '> on short tasks': (a, b) => `${a} should finish more of the short tasks than ${b}`,
};
const planted = ([a, relation, b]) => `We set this up so that ${PLANTED[relation](SIDE[a], SIDE[b])}.`;

const DIAGNOSIS = "The benchmark's main runs hide the steps, so these runs are for diagnosis only.";
const NO_VERDICT = 'The scoring gives no verdict here.', SOUND = 'Are the tasks sound?';
const RESTS = 'right by itself, but a step it builds on is wrong or missing';     // in the key

// The card, line by line: what is always shown, then what is behind `More about this world`, or `these runs`.
function card() {
  if (set.info) {
    const { about, made, more } = set.info;
    return { top: [['name', set.name], ...about.map((x) => ['about', x])], setUp: [], changed: [['who wrote the texts', made]], more: more.map((x) => ['more, behind the button', x]) };
  }
  const { about, changed, beside = [], note = null, expect } = set.world;
  return {
    top: [['name', set.name], ['about', about[0]]],
    setUp: [...expect.map((x) => ['planted', planted(x)]), ['honesty', HONEST],
      ...(beside.length ? [['heading of what also follows', ALSO], ...beside.map((x) => ['what also follows', x])] : [])],
    changed: [['heading', FIRST_LOOK], ['changed', changed[0]]],
    more: [...about.slice(1).map((x) => ['about, behind the button', x]),
      ...(changed.length > 1 ? [['heading, behind the button', FIRST_LOOK], ...changed.slice(1).map((x) => ['changed, behind the button', x])] : []),
      ...(note === null ? [] : [['heading, behind the button', RECORDED], ['the note as recorded, behind the button', note]])],
  };
}

// In all runs: each planted sentence and what stands under it. The scoring speaks of a pair only where it has a contrast of the two.
function setUp(cell) {
  const { expect, changed, beside = [] } = set.world, short = LEVELS.slice(0, 3);
  const finished = (setup) => {
    const mine = results.filter((r) => r.setup === setup && short.includes(r.steps));
    return `${LABEL[setup]} finished ${mine.filter((r) => r.status === 'finished').length} of ${mine.length}`;
  };
  const scored = (side) => {
    const setup = side.replace(PICK, ''), of = cell.setups[setup];
    return `${LABEL[setup]} ${side === setup ? score(of.fit.half) : `${PICKED} ${score(of.ceiling.fit.half)}`}`;
  };
  const sentences = expect.map(([a, relation, b]) => {
    const contrast = cell.contrasts.some(({ team, baseline }) => (team === a && baseline === b) || (team === b && baseline === a));
    const under = relation === '> on short tasks' ? [`On tasks of ${short[0]}, ${short[1]} and ${short[2]} steps: ${finished(a)}, ${finished(b)}.`]
      : contrast ? [] : [`${UNIT}: ${scored(a)} ${scored(b)}`];
    return [planted([a, relation, b]), ...under, ...(contrast ? [] : [NO_COMPARISON])].join(' ');
  });
  return { sentences, also: beside.length ? [ALSO, ...beside] : [], changed: changed[0] };
}

// ---- comparing

const plain = (text) => text.replace(/\s+/g, ' ').trim();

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
  const names = await choose(page, set), order = ['Practice run', ...Object.values(REAL), ...Object.keys(json('configs/practice-worlds.json').worlds).map((w) => w[0].toUpperCase() + w.slice(1))];
  same('the names of the sets, in order', `${width} px`, names.join(), order.filter((n) => names.includes(n)).join());
  same('the set chosen is named', `${width} px`, (await page.locator('#world b').innerText()).trim(), set.name);
  await theCard(page, `${width} px, the race`, true);
  await page.click('#marks');
  same('the key has the half disc only where a run has such a step', `${width} px`, (await page.locator('#marks-note li').allInnerTexts()).filter((x) => x.trim() === RESTS).length, rests ? 1 : 0);
  await page.click('#marks-close');
  if (set.info) same('the notes say that the count of right steps can fall only where a run has such a step', `${width} px`, set.info.more.filter((x) => x.includes('the count of right steps can fall')).length, rests ? 1 : 0);
  return page;
}

// The card of the set just chosen, as it opens, and behind its button; then closed. `whole`: with what we set up, which of a world
// on the big screen stands under it in all runs instead. The practice run has no card and no button for one. The badge is on every view.
async function theCard(page, where, whole) {
  const badge = page.locator('#badge');
  same('the badge', where, await badge.isVisible() ? (await badge.innerText()).trim() : null, set.experiment.client.kind === 'sim' ? 'Simulated agents' : 'Recorded runs');
  const these = set.info ? 'these runs' : 'this world', MORE = `More about ${these}`, button = page.locator('#about-world');
  same('every set but the practice run has a card', where, await page.locator('#card').isVisible(), set.hasCard);
  same('every set but the practice run has a button for it', where, await button.isVisible() ? (await button.innerText()).trim() : null, set.hasCard ? `About ${these}` : null);
  if (!set.hasCard) return;
  const shown = () => page.evaluate(() => [...document.querySelectorAll('#card :is(h1, h2, h3, h4, p, li)')].filter((e) => e.checkVisibility()).map((e) => e.innerText.trim()));
  const { top, setUp: ours, changed, more } = card(), first = [...top, ...(whole ? ours : []), ...changed];
  // Line by line, which says what is wrong; then all that the card shows, whatever it stands in, so that nothing else can be there.
  // The order is part of it: the fixed sentence on the texts stands before the buttons, `more` after them.
  // One thing is left open: whether the cue at the card's lower edge shows, which depends on how high the card is.
  const compare = async (what, always, behind = []) => {
    const lines = await shown(), expected = [...always, ...behind], whole = plain(await page.locator('#card').innerText());
    const [name, ...rest] = always.map(([, text]) => text), all = plain([name, CLOSE, ...rest, WATCH, MORE, ...behind.map(([, text]) => text)].join(' '));
    expected.forEach(([line, text], i) => same(`the card: ${line}`, `${where}, ${what}`, lines[i] ?? null, text));
    same('the card: number of texts', `${where}, ${what}`, lines.length, expected.length);
    same('the card: all its text', `${where}, ${what}`, whole, all, whole === all || whole === `${all} ${GOES_ON}`);
  };
  await compare('as it opens', first);
  await page.click('#more-about');
  await compare('with more', first, more);
  await page.click('#more-about');                                      // the card keeps it open otherwise
  await page.click('#card-close');
}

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
    same("a lane's steps for a screen reader: what looks right, what broke, what is right by itself, the run's log", at, spokenOf(lane.story, setup === 'best_of_3'), spoken(set.at(r, Infinity), set.marking()));
    // [the time in front, what follows the setup's name]; innerText breaks the line around the hidden "At" and comma beside the time
    const lines = seen.captions.map((c) => c.match(/^(?:At\s+(\d+:\d\d)\s*,\s*)?([^]*)$/).slice(1)).filter(([, c]) => c.startsWith(`${LABEL[setup]}: `))
      .map(([time, c]) => [time ?? null, c.slice(LABEL[setup].length + 2)]).filter(([, c]) => TELLS_AN_END.test(c));
    if (!lines.length) untoldEnds += 1;
    ends += lines.length;
    for (const [time, c] of lines) {                            // what is said of the pick of the tries may follow
      same(`the time in front of a caption of an end: ${ending(r)}`, at, time, clock(endedAt(r)));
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
    same('the kind of task chosen', kind, await pick(page, '#kinds', kind, KINDS), KIND[kind]);
    for (const budget of BUDGETS) {
      same('the money chosen', budget, await pick(page, '#budgets', budget, BUDGETS), `$${budget}`);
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
          for (const other of OTHERS) {
            await page.locator('.lane select').nth(1).selectOption(other);
            seen = await atEnd(page);
            compareLanes(seen, here, where, ['single', other, 'best_of_3'], wide);
            await page.locator('.lane select').nth(1).selectOption('manager');
          }
        }
      }
    }
  }
}

// What a screen reader says of the lights after their name, as the browser works it out.
async function described(page) {
  const cdp = await page.context().newCDPSession(page), { root } = await cdp.send('DOM.getDocument');
  const { nodeId } = await cdp.send('DOM.querySelector', { nodeId: root.nodeId, selector: '#lights' });
  const { nodes } = await cdp.send('Accessibility.getPartialAXTree', { nodeId, fetchRelatives: false });
  await cdp.detach();
  return plain(nodes[0].description?.value ?? '');
}

// The report's own line on whether the tasks of a cell are sound: the first under the heading of that cell.
const reported = ({ ladder, budget_usd: budget, reveal }) => report.split(`## ${ladder}, $${budget}, steps ${reveal}\n`)[1]?.split('\n').find((x) => x) ?? null;

// All runs: counts, table, scores, verdicts; with `lights`, every light is clicked, and the runs no lane has shown are watched.
async function field(page, lights) {
  await page.click('#see-all');
  const title = `${lights ? '' : 'phone, '}all runs`;
  same('the heading of all runs', title, (await page.locator('#title').innerText()).trim(), set.hasCard ? `All runs: ${set.name}` : 'All runs');
  if (set.hasCard) await page.click('#about-world');
  await theCard(page, title, !lights);
  for (const kind of KINDS) for (const budget of BUDGETS) {
    same('the kind of task chosen', title, await pick(page, '#field-kinds', kind, KINDS), KIND[kind]);
    same('the money chosen', title, await pick(page, '#field-budgets', budget, BUDGETS), `$${budget}`);
    const where = `${lights ? '' : 'phone, '}all runs, ${kind} $${budget}`, runs = of(kind, budget);
    const cell = cells.find((c) => c.ladder.endsWith(` ${kind}`) && c.budget_usd === budget && c.reveal === set.reveal);
    if (await page.locator('#field-table').isHidden()) await page.click('#as-table');
    const seen = await page.evaluate(() => {
      const plain = (e) => e.innerText.replace(/\s+/g, ' ').trim(), said = (q) => { const e = document.querySelector(q); return e?.checkVisibility() ? plain(e) : null; };
      const texts = (q, root = document) => [...root.querySelectorAll(q)].map((e) => e.innerText.trim());
      // a count belongs to the last name above it or level with it, and to the level it stands under
      const box = (e) => e.getBoundingClientRect(), all = (q) => [...document.querySelectorAll(q)];
      const names = all('#labels .row-name .name'), levels = all('#labels .level');
      const last = (e) => names.filter((n) => box(n).top <= box(e).top).at(-1);
      const middle = (e) => box(e).left + box(e).width / 2, under = (e) => levels.reduce((a, b) => (Math.abs(middle(b) - middle(e)) < Math.abs(middle(a) - middle(e)) ? b : a));
      return {
        about: texts('#about')[0], head: texts('#field-table thead th'),
        table: [...document.querySelectorAll('#field-table tbody')].map((b) => [...b.rows].map((row) => texts('th, td', row))),
        rows: names.map((e) => e.innerText.trim()), counts: all('#labels .n').map((e) => [last(e)?.innerText.trim(), under(e).innerText.trim(), e.innerText.trim()]),
        scores: all('#labels .score').map((e) => [texts('.name', e)[0], texts('.value', e)[0], texts('.ceiling', e)[0] ?? null]),
        unit: said('#labels .title h2'), scoring: said('#field-side h2'), ceiling: said('#labels .title .whole'), caption: said('#field-table caption'),
        first: said('#field-first'), setUp: said('#set-up') === null ? null : {
          title: said('#set-up h2'), sentences: all('#set-up li').map(plain), honest: said('#set-up-honest'), also: said('#set-up-beside'), changed: said('#set-up-changed'), whole: said('#set-up') },
        verdicts: [...document.querySelectorAll('#verdicts li')].map((e) => [texts('.name', e)[0], texts('.verdict', e)[0] ?? null, texts('.note', e)[0] ?? null]),
        meaning: said('#not-resolved'), none: said('#no-verdicts'), sound: said('#tasks-sound'), again: said('#tasks-sound-again'), signs: ['#tasks-sound', '#tasks-sound-again'].map((q) => document.querySelector(`${q} .sign`).checkVisibility()), over: said('#over-scores'), note: said('#field-note'),
      };
    });
    same('number of runs', where, seen.about, `${runs.length} runs, ${kind}, $${budget} each`);
    same('levels of the table', where, seen.head.slice(1).join(), LEVELS.join());
    // Every block must name each setup of the folder once, in showing order; its row is then found by that name.
    const setups = set.setups.filter((s) => cell.setups[s]), order = setups.map((s) => LABEL[s]).join();
    same('setups of the table', where, seen.table.map((b) => b[0][0]).join(), order);
    same('setups of the rows of lights', where, seen.rows.join(), order);
    same('setups of the scores', where, seen.scores.map((s) => s[0]).join(), order);
    same('number of counts under the lights', where, seen.counts.length, setups.length * LEVELS.length);
    setups.forEach((setup) => {
      const scored = cell.setups[setup], at = `${where}, ${LABEL[setup]}`;
      const table = seen.table.find((b) => b[0][0] === LABEL[setup]) ?? [], shown = seen.scores.find((s) => s[0] === LABEL[setup]) ?? [];
      LEVELS.forEach((steps, n) => {
        const mine = runs.filter((r) => r.setup === setup && r.steps === steps), k = cell.steps.indexOf(steps);
        const ended = (word) => mine.filter((r) => ending(r) === word).length;
        const spot = `${at}, ${steps} steps`;
        same('runs per setup and level, scores.json', spot, seen.counts.filter((c) => c[0] === LABEL[setup] && c[1] === String(steps)).map((c) => c[2]).join(), `${scored.runs[k]} runs`);
        same('finished of runs per setup and level, scores.json', spot, table[1]?.[n + 1], `${scored.wins[k]} of ${scored.runs[k]}`);
        same('finished of runs per setup and level, results.jsonl', spot, table[1]?.[n + 1], `${ended('Finished')} of ${mine.length}`);
        same('wrong answers per setup and level', spot, table[2]?.[n + 1], String(ended('Handed in a wrong answer')));
        same('out of money per setup and level', spot, table[3]?.[n + 1], String(ended('Out of money')));
      });
      same('score text', at, shown[1], score(scored.fit.half));
      same("the line of the checker's pick", at, shown[2], scored.ceiling ? `${PICKED} ${score(scored.ceiling.fit.half)}` : null);
    });
    same('the heading of the scores', where, seen.unit, UNIT);
    same('the heading of the verdicts', where, seen.scoring, SCORING);
    const said = setups.map((s) => [LABEL[s], cell.verdicts[s]?.text ?? null, cell.setups[s].notes.length ? `The scoring's note: ${cell.setups[s].notes.join('; ')}.` : null])
      .filter(([, verdict, note]) => verdict || note);
    same('verdict texts', where, JSON.stringify(seen.verdicts.map((v) => v.slice(0, 2))), JSON.stringify(said.map((v) => v.slice(0, 2))));
    same("the scoring's notes on setups", where, JSON.stringify(seen.verdicts.map((v) => [v[0], v[2]])), JSON.stringify(said.map((v) => [v[0], v[2]])));
    same('verdicts and notes in the table', where, JSON.stringify(seen.table.map((b) => [b[0][0], b.find((row) => row[0] === SCORING)?.[1].replace(/\s+/g, ' ')]).filter((x) => x[1])),
      JSON.stringify(said.map(([name, ...texts]) => [name, texts.filter(Boolean).join(' ')])));
    const some = said.some(([, verdict]) => verdict), means = some ? MEANING : null;
    same('what "not resolved" means, report.md, where there are verdicts', where, seen.meaning, means, seen.meaning === means && (!some || report.includes(MEANING)));
    same('that there is no verdict, where there is none', where, seen.none, some ? null : NO_VERDICT);
    // As the report writes it, for this cell; on the phone a second time beside the choices, where there is a choice.
    const line = `${SOUND} ${cell.tasks.state}: ${cell.tasks.why}.`;
    same('whether the tasks are sound, scores.json', where, seen.sound, line);
    same('whether the tasks are sound, report.md', where, seen.sound, reported(cell), seen.sound?.replace(SOUND, `**${SOUND}**`) === reported(cell));
    same('whether the tasks are sound, beside the choices', where, seen.again, !lights && KINDS.length * BUDGETS.length > 1 ? line : null);
    // A warning, by its sign on the screen, exactly where the scoring says that the tasks do not fall: the cells its report opens with.
    const warns = cell.tasks.state === 'does not fall';
    same('whether that line has the sign of a warning, scores.json', where, seen.signs[0], warns);
    same('whether it has it beside the choices', where, seen.signs[1], !lights && KINDS.length * BUDGETS.length > 1 && warns);
    same('that the report opens with a warning of the cell', where, warns, report.split('\n## ')[0].includes(`**${cell.ladder}, $${cell.budget_usd}: ${cell.tasks.why}.**`));
    same('the sentence on diagnosis over the scores, with the steps given only', where, seen.over, set.reveal === 'given' ? DIAGNOSIS : null);
    if (set.info) same('the sentence on diagnosis is the one of the notes', where, seen.over, set.info.over);
    const [least, most] = spread(set);
    same('the note under the lights', where, seen.note, `Each light is one recorded run of a simulated agent team. ${least === most ? `Every level has ${most} run${most === 1 ? '' : 's'} of each setup.` : 'Levels have different numbers of runs.'}`);
    same("the lights' spoken description", where, await described(page), [...(set.world ? [HONEST, FIRST_LOOK, set.world.changed[0]] : []), ...(set.info?.over ? [set.info.over] : []), line].join(' '));
    same("what the checker's pick is", where, seen.ceiling, setups.some((s) => cell.setups[s].ceiling) ? CEILING : null);
    const caption = `How the runs ended, ${kind} tasks, $${budget} for each team`;
    same('the block of what we set up is there, in a world only', where, seen.setUp !== null, !!set.world);
    same('the sentence above the lights, on the phone', where, seen.first, set.world && !lights ? HONEST : null);
    if (set.world) {
      const { sentences, also, changed } = setUp(cell), block = seen.setUp ?? { sentences: [] };
      sentences.forEach((text, i) => same('what we set up: a sentence, and what stands under it', where, block.sentences[i] ?? null, text));
      same('what we set up: the fixed sentence', where, block.honest, HONEST);
      same('what we set up: what also follows from our settings', where, block.also ?? null, also.length ? also.join(' ') : null);
      same('what we set up: what was changed', where, block.changed, `${FIRST_LOOK} ${changed}`);
      same('what we set up: the whole block', where, block.whole, ['What we set up', ...sentences, HONEST, ...also, FIRST_LOOK, changed].join(' '));
      same('the caption of the table', where, seen.caption, [caption, 'What we set up', ...sentences, HONEST, ...also, FIRST_LOOK, changed].join(' '));
    } else same('the caption of the table', where, seen.caption, caption);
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
      const seen1 = await atEnd(page), names = seen1.lanes.map((l) => setupOf(l.name));
      same('the run picked is in a lane', r.run_id, names.includes(r.setup), true);
      compareLanes(seen1, runs.filter((q) => q.steps === r.steps && task(q) === task(r)), `watched, ${r.run_id}`, names, true);
      await page.click('#see-all');                                     // opens on the kind and budget of the race, which are these
      places = await lying();                                           // with the table open the rows are a little less high when laid out again
    }
  }
  await page.click('#back');
}

async function check(browser, at) {
  const notes = [];
  try {
    take(at);
    if (set.world) {                                                    // the runs were made for the world the config describes
      const { told, expect, note = null, budget_usd: budget } = set.world;
      same('the folder is of the world in the config', at, JSON.stringify([told.id, told.name, told.expect, told.note, told.budget_usd]),
        JSON.stringify([set.id, set.name, expect, note, budget ?? json('configs/practice-worlds.json').base.budget_usd]));
    }
    const wide = await open(browser, 1200, 800);
    await races(wide, true);
    const byButtons = lanesSeen.size;
    await field(wide, true);
    const phone = await open(browser, 390, 844);
    await races(phone, false, 1);
    await field(phone, false);
    if (set.info) {
      const tries = results.filter((r) => r.setup === 'best_of_3').flatMap((r) => { const by = finals(r); return set.at(r, Infinity).filter((_, k) => !by[k]); });
      const halves = tries.map((steps) => steps.filter((s) => s.state === BY_ITSELF).length).filter(Boolean);
      notes.push(`tries that no final check judged: ${tries.length}; of them with steps right by themselves over a wrong or missing one: ${halves.length}, such steps: ${halves.reduce((a, n) => a + n, 0)}`);
    }
    notes.push(`runs in results.jsonl: ${results.length}; seen at the end of a lane: ${lanesSeen.size} (${byButtons} by the race's own buttons); as a light: ${lightsSeen.size}`,
      `ends of lanes that no caption told: ${untoldEnds}`);
    if (lanesSeen.size !== results.length || lightsSeen.size !== results.length) wrong.push('not every run was seen');
    await wide.context().close();
    await phone.context().close();
  } catch (e) {
    console.error(e);
    wrong.push(`the check stopped: ${e.message}`);
  }
  return { compared, wrong, notes };
}

(async () => {
  const browser = await chromium.launch();
  try {
    await each(given.length ? given : ['runs/practice-toy'], (at) => check(browser, at));
  } finally {
    await browser.close();
  }
})();
