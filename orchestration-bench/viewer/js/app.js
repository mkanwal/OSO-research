// The race view: controls, the playback clock, and keeping the page in step with Race.stateAt; and the way between
// the race and all runs (field.js).
(() => {
  const NAMES = {
    single: 'Single agent', manager: 'Manager + workers', best_of_3: 'Three separate tries',
    manager_cheap_workers: 'Manager + cheap workers',
  };
  const RESULT = ['Finished', 'Handed in a wrong answer', 'Out of money'];
  const OPENING = { kind: 'loose', budget: '0.50', steps: 13 };
  const TEAMS = ['--t1', '--t2', '--t3', '--t4'];
  const AFTERGLOW = 1.6;                    // seconds that playback runs on, so that the last finish can be seen
  const NUDGE = 0.02;                       // share of the race that an arrow key moves
  const SPILL = 48;                         // a lane's canvas reaches this far above and below its box, for the glow
  const RETELL = 1000;                      // ms between the texts a screen reader finds in a lane, while playing
  const REMEMBERED = 'race-captions';       // where this browser keeps whether captions are off
  // shown until the first caption of a race
  const INTRO = "Each moving light is an agent at work. A hollow light is an answer being checked. The burning line is the team's money.";

  const $ = (id) => document.getElementById(id);
  const make = (tag, props = {}, ...children) => {
    const e = Object.assign(document.createElement(tag), props);
    e.append(...children);
    return e;
  };
  const key = () => `${now.kind}|${now.budget}|${now.steps}`;

  const now = { kind: '', budget: '', steps: 0, task: null, u: 0, playing: false, speed: 1 };
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const phone = matchMedia('(max-width: 899.98px)');
  let index = null, race = null;            // race: the open task's nodes and runs; null while it loads
  let failed = false;                       // the open task could not be shown
  let wall = 1, seconds = 30, after = AFTERGLOW;
  let lanes = [], asked = 0, frame = 0, before = 0;
  let all = null;                           // the view of all runs
  let view = 'race', left = null;           // left: how the race was when all runs were opened
  let captions = [];                        // of the lanes and the task now shown
  let told = -Infinity;                     // when the lanes were last put in words
  let opener = null, note = null;           // the note that is open, and the badge or button it was opened from
  const colours = new Map();                // setup id -> its team colour, the same in every lane

  // ---- lanes

  function buildLanes() {
    const main = ['single', 'manager', 'best_of'].map((kind) => index.setups.find((s) => s.kind === kind));
    const others = index.setups.filter((s) => !main.includes(s));
    const root = getComputedStyle(document.documentElement);
    [...main, ...others].forEach((s, i) => colours.set(s.id, root.getPropertyValue(TEAMS[i % TEAMS.length]).trim()));
    lanes = main.map((setup, i) => {
      const choice = make('select', { className: 'who' }, ...[...main, ...others].map((s) => make('option', { value: s.id }, NAMES[s.id] ?? s.id)));
      choice.setAttribute('aria-label', `Setup in lane ${i + 1}`);
      const close = make('button', { type: 'button', className: 'close', textContent: 'Close' });
      const canvas = make('canvas');
      canvas.setAttribute('aria-hidden', 'true');
      Object.assign(canvas.style, { top: `${-SPILL}px`, height: `calc(100% + ${2 * SPILL}px)` });
      const open = make('button', { type: 'button', className: 'open', disabled: !phone.matches }, canvas);
      const show = make('button', { type: 'button', className: 'nearest', textContent: 'Show a task all three ran' });
      const lane = {
        setup: setup.id, choice, close, canvas, open, show,
        // the count, the outcome and the warning are part of `story`, the lane in words for a screen reader
        count: make('p', { className: 'count', ariaHidden: 'true' }), words: make('p', { className: 'words', ariaHidden: 'true' }),
        story: make('p', { className: 'spoken story' }), left: make('p', { className: 'left' }),
        layout: null, drawn: null, fx: null, w: 0, h: 0,
      };
      lane.missing = make('div', { className: 'missing', hidden: true }, make('p', { ariaHidden: 'true', textContent: 'This setup did not run this task' }), show);
      lane.stage = make('div', { className: 'stage' }, open, lane.missing);
      lane.el = make('section', { className: 'lane' },
        make('header', {}, choice, close, lane.count, badge({ className: 'badge sim' })), lane.story, lane.stage, make('footer', {}, lane.words, lane.left));
      lane.row = {
        name: make('span', { className: 'name' }), result: make('span', { className: 'result' }), money: make('span', { className: 'money' }),
      };
      $('board').append(make('li', {}, lane.row.name, lane.row.money, lane.row.result));
      choice.addEventListener('change', () => swap(lane, choice.value));
      open.addEventListener('click', () => focusLane(lane));
      close.addEventListener('click', () => focusLane(null));
      show.addEventListener('click', () => { focusLane(null); app.open(now.kind, now.budget, now.steps, nearest()); });
      new ResizeObserver(() => { measure(lane); draw(); }).observe(lane.stage);
      $('lanes').append(lane.el);
      return lane;
    });
    lanes.forEach(name);
  }

  function name(lane) {
    lane.el.dataset.setup = lane.setup;
    lane.choice.value = lane.setup;
    lane.team = colours.get(lane.setup);
    lane.el.style.setProperty('--team', lane.team);
    lane.row.name.textContent = NAMES[lane.setup] ?? lane.setup;
    lane.row.name.style.color = lane.team;
    lane.el.setAttribute('aria-label', lane.row.name.textContent);
    told = -Infinity;
    lane.open.setAttribute('aria-label', `Show ${lane.row.name.textContent} on the full screen`);
    lane.layout = null;
  }

  // Puts a setup in a lane; if another lane has it, the two change places.
  function swap(lane, setup) {
    const other = lanes.find((l) => l !== lane && l.setup === setup);
    if (other) { other.setup = lane.setup; name(other); }
    lane.setup = setup;
    name(lane);
    pace();
    draw();
  }

  function focusLane(lane) {
    const was = lanes.find((l) => l.el.classList.contains('focus'));
    if (lane && !phone.matches) return;
    if (lane || was) closeNote();
    lanes.forEach((l) => { l.el.classList.toggle('focus', l === lane); l.el.inert = !!lane && l !== lane; });
    for (const id of ['top', 'side', 'reading', 'choose']) $(id).inert = !!lane;
    // the caption goes where the eyes are: between the full screen lane's map and its words
    if (lane) lane.el.insertBefore($('caption'), lane.stage.nextSibling);
    else if (was) $('side').prepend($('caption'));
    document.body.classList.toggle('focusing', !!lane);
    if (lane) lane.close.focus();
    else if (was) was.open.focus({ preventScroll: true });
  }

  // ---- the race that is open

  function pace() {                         // the lanes share one clock, which runs to the end of the longest
    const walls = lanes.map((l) => race?.runs[l.setup]?.wall ?? 0);
    wall = Math.max(...walls) || 1;
    seconds = Race.clock(wall);
    caption();
  }

  function caption() {                      // the captions of the open race, and their marks under the timeline
    captions = race ? Race.captions(lanes.map((l) => ({
      setup: l.setup, label: NAMES[l.setup] ?? l.setup, timeline: race.runs[l.setup] ?? null,
    })), race.nodes.length) : [];
    $('ticks').replaceChildren(...captions.map((c) => {
      const tick = make('i');
      tick.style.left = `${(c.t / wall) * 100}%`;
      tick.style.background = lanes[c.lane].team;
      return tick;
    }));
  }

  const latest = () => captions.findLast((c) => c.t <= now.u * wall + 1e-9);

  // The caption, after the time of what it tells; read out as "At 0:21, ...". Without one, the opening line.
  function say(found) {
    const stamp = found ? Race.mmss(found.at) : '';
    const whole = found ? `At ${stamp}, ${found.text}` : INTRO;
    if ($('caption').textContent === whole) return;             // unchanged, so not read out again
    const spoken = (text) => make('span', { className: 'spoken', textContent: text });
    $('caption').replaceChildren(...(found
      ? [spoken('At '), make('span', { className: 'when', textContent: stamp }), spoken(', '), found.text] : [INTRO]));
  }

  function showCaptions(on) {
    $('captions-toggle').setAttribute('aria-pressed', String(on));
    $('caption').hidden = !on;
    $('ticks').hidden = !on;
  }

  const shared = () => index.races[key()] ?? [];
  const nearest = () => shared().reduce((best, t) => (best === null || Math.abs(t - now.task) < Math.abs(best - now.task) ? t : best), null);

  function another() {
    const all = shared();
    if (all.length) app.open(now.kind, now.budget, now.steps, all.find((t) => t > now.task) ?? all[0]);
  }

  function press() {                        // which choices are the current ones
    for (const [group, value] of [['levels', now.steps], ['kinds', now.kind], ['budgets', now.budget]]) {
      for (const b of $(group).children) b.setAttribute('aria-pressed', String(b.value === String(value)));
    }
    const at = shared().indexOf(now.task);
    $('about').textContent = `${now.steps} steps, ${now.kind}, $${now.budget} each`;
    $('which').textContent = at < 0 ? 'An extra task' : `Task ${at + 1} of ${shared().length}`;
    $('another').disabled = shared().length < 2 && at >= 0;
  }

  // ---- drawing

  function measure(lane) {
    lane.w = lane.stage.clientWidth;
    lane.h = lane.stage.clientHeight;
    lane.edge = parseFloat(getComputedStyle(lane.words.parentElement).paddingLeft);      // in line with the words
    lane.layout = null;
  }

  function fitCanvas(lane) {
    const scale = Math.min(3, devicePixelRatio || 1);
    const w = Math.round(lane.w * scale), h = Math.round((lane.h + 2 * SPILL) * scale);
    if (lane.canvas.width !== w || lane.canvas.height !== h) { lane.canvas.width = w; lane.canvas.height = h; }
    const ctx = lane.canvas.getContext('2d');
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    ctx.clearRect(0, 0, lane.w, lane.h + 2 * SPILL);
    return ctx;
  }

  const stateOf = (lane) => Race.stateAt(race.runs[lane.setup] ?? null, race.nodes.length, now.u * wall);
  const set = (el, text) => { if (el.textContent !== text) el.textContent = text; };

  function drawLane(lane) {
    const timeline = race.runs[lane.setup] ?? null, t = now.u * wall, rate = seconds / wall;
    const state = stateOf(lane), fx = Race.effects(timeline, t, rate, after);
    Object.assign(fx, { phase: now.u * seconds + after, motion: !calm.matches });
    // On the last frame there is nothing left to flicker; until then a refusal at the very end still does.
    if (now.u >= 1 && !now.playing) state.flicker.fill(false);
    if (lane.w > 0 && lane.h > 0) {
      const box = { x: lane.edge, y: SPILL, w: lane.w - 2 * lane.edge, h: lane.h };
      const kind = index.setups.find((s) => s.id === lane.setup).kind;
      lane.layout ??= Race.laneLayout(state.missing ? 'single' : kind, race.nodes, box.w, box.h);
      lane.drawn = Race.drawLane(fitCanvas(lane), box, race.nodes, lane.layout,
        { ...state, fuses: timeline?.fuses ?? [], fx }, lane.team);
    }
    lane.fx = fx;
    write(lane, state, timeline, fx, t);
  }

  function write(lane, state, timeline, fx, t) {
    const steps = race.nodes.length, tries = timeline?.fuses.length > 1;
    const bad = state.over && !state.missing && state.outcome !== 0;
    lane.el.classList.toggle('over', state.over && !state.missing);
    lane.el.classList.toggle('bad', bad);
    lane.el.classList.toggle('no-run', state.missing);
    lane.missing.hidden = !state.missing;
    lane.show.hidden = nearest() === null || nearest() === now.task;
    set(lane.count, state.missing ? '' : `${tries && !state.over ? 'Best try: ' : ''}${state.right} of ${steps}${tries && !state.over ? '' : ' steps'}`);
    set(lane.words, state.missing ? '' : state.words || Race.warning(fx));
    const left = timeline ? `$${Math.max(0, timeline.cap - state.spentAll).toFixed(2)} left` : '';
    set(lane.left, left);
    set(lane.row.result, state.missing ? 'Did not run this task' : !state.over ? 'Working' : RESULT[state.outcome] ?? state.words);
    set(lane.row.money, timeline ? `$${state.spentAll.toFixed(2)} in ${state.over ? Race.mmss(timeline.wall) : Race.mmss(t)}` : '');
    lane.row.result.classList.toggle('bad', bad);
  }

  // Not live: a reader finds it, and is not told of every change. The captions are what is read out.
  function tell() {
    const time = performance.now();
    if (now.playing && time - told < RETELL) return;
    told = time;
    for (const lane of lanes) set(lane.story, race ? Race.laneText(NAMES[lane.setup] ?? lane.setup, stateOf(lane), race.nodes.length, lane.fx) : '');
    $('timeline').setAttribute('aria-valuetext', race ? `${$('now').textContent} of ${Race.mmss(wall)}` : 'No race');
  }

  function clear(lane) {                    // no race: nothing of the one before may stay
    if (lane.w > 0 && lane.h > 0) fitCanvas(lane);
    lane.drawn = null;
    lane.el.classList.remove('over', 'bad', 'no-run');
    lane.missing.hidden = true;
    lane.row.result.classList.remove('bad');
    for (const el of [lane.count, lane.words, lane.left, lane.row.result, lane.row.money]) set(el, '');
  }

  function draw() {
    lanes.forEach(race ? drawLane : clear);
    say(race ? latest() : undefined);
    const at = !race ? 0 : now.u;
    set($('now'), at < 1 ? Race.mmss(at * wall) : Race.mmss(wall));
    set($('whole'), race ? `of ${Race.mmss(wall)}` : '');
    const bar = $('timeline');
    bar.value = String(Math.round(now.u * 1000));
    bar.style.setProperty('--u', now.u);
    tell();
    const ended = now.u >= 1 && !now.playing;
    $('play').dataset.shows = now.playing ? 'pause' : ended ? 'again' : 'play';
    $('play').setAttribute('aria-label', now.playing ? 'Pause' : ended ? 'Play again' : 'Play');
  }

  function tick(time) {
    frame = 0;
    if (!now.playing) return;
    const passed = Math.min(0.1, (time - before) / 1000) * now.speed;
    before = time;
    if (race) {
      if (now.u < 1) {
        now.u = Math.min(1, now.u + passed / seconds);
        after = 0;
      } else if ((after += passed) >= AFTERGLOW || calm.matches) now.playing = false;
      draw();
    }
    if (now.playing) frame = requestAnimationFrame(tick);
  }

  // ---- between the race and all runs

  function show(which) {
    closeNote();
    view = which;
    const field = view === 'field';
    $('race').hidden = field;
    $('field').hidden = !field;
    $('clock').hidden = field;
    $('title').textContent = field ? 'All runs' : 'The race';
    $('problem').hidden = field || !failed;
    document.body.classList.toggle('field', field);
    if (field) return;
    all.hide();
    press();
  }

  // Opens the race of a run picked among all runs. A setup that no lane shows takes the lane of its kind.
  function watch({ kind, budget, steps, task, setup }) {
    const sort = (id) => index.setups.find((s) => s.id === id).kind;
    if (!lanes.some((l) => l.setup === setup)) swap(lanes.find((l) => sort(l.setup) === sort(setup)) ?? lanes[lanes.length - 1], setup);
    app.open(kind, budget, steps, task);
    $('play').focus({ preventScroll: true });
  }

  // ---- what other scripts and the tests use

  const app = Race.app = {
    // Opens a task at its start. It plays from there, unless the device asks for reduced motion.
    async open(kind, budget, steps, task) {
      const turn = ++asked;
      if (view === 'field') { show('race'); scrollTo(0, 0); }
      const first = index.races[`${kind}|${budget}|${steps}`]?.[0] ?? 0;
      Object.assign(now, { kind, budget, steps: Number(steps), task: task ?? first, u: 0 });
      race = null;
      told = -Infinity;
      caption();
      failed = false;
      after = 0;
      press();
      app[calm.matches ? 'pause' : 'play']();
      let shard;
      try {
        shard = await Race.load(key());
      } catch {
        if (turn === asked) fail('These runs could not be loaded.');
        return;
      }
      if (turn !== asked) return;           // something else was opened meanwhile
      const found = shard.tasks[now.task];
      if (!found) { fail('No setup ran this task. Choose another task.'); return; }
      $('problem').hidden = true;
      race = found;
      lanes.forEach((l) => { l.layout = null; });
      told = -Infinity;
      pace();
      draw();
    },
    play() {
      if (failed && index) app.open(now.kind, now.budget, now.steps, now.task);    // try once more, and play it
      if (now.u >= 1) { now.u = 0; after = 0; }
      now.playing = true;
      before = performance.now();
      if (!frame) frame = requestAnimationFrame(tick);
      draw();
    },
    pause() { now.playing = false; draw(); },
    seek(u) {
      now.u = Race.clamp(Number(u) || 0, 0, 1);
      after = now.u >= 1 ? AFTERGLOW : 0;
      told = -Infinity;
      if (now.u >= 1) now.playing = false;
      draw();
    },
    // Shows all runs of the open race's kind and budget: its lanes shrink into their three lights.
    field() {
      if (view === 'field' || !index) return;
      focusLane(null);
      left = { playing: now.playing, scroll: scrollY };
      app.pause();
      const from = race ? lanes.filter((l) => race.runs[l.setup]).map((l) => {
        const box = l.canvas.getBoundingClientRect();       // where it is with the page at its top, as all runs open
        return { setup: l.setup, canvas: l.canvas, box: { left: box.left, top: box.top + scrollY, width: box.width, height: box.height } };
      }) : [];
      show('field');
      scrollTo(0, 0);
      all.show(now.kind, now.budget, now.steps, now.task, from);
    },
    // Back to the race as it was left.
    back() {
      if (view !== 'field') return;
      show('race');
      scrollTo(0, left.scroll);
      if (left.playing && !failed && now.u < 1) app.play(); else draw();
      $('see-all').focus({ preventScroll: true });
    },
    speed(x) { now.speed = Number(x) || 1; $('speed').value = String(now.speed); },
    // `field` is null in the race; while it shows, the rest still tells of the race it was opened from.
    // `lanes` is empty while a race loads. `drawn` is what Race.drawLane last put on the lane's canvas.
    state() {
      const { kind, budget, steps, task, u, playing } = now;
      return {
        view, kind, budget, steps, task, u, playing, field: view === 'field' ? all.state() : null,
        captions: captions.map((c) => ({ ...c, u: c.t / wall })),
        lanes: race ? lanes.map((l) => {
          const s = stateOf(l);
          return { setup: l.setup, right: s.right, words: s.words, missing: s.missing, steps: s.steps.map((x) => [...x]), drawn: l.drawn };
        }) : [],
      };
    },
  };

  function fail(text) {
    failed = true;
    app.pause();
    $('problem').textContent = text;
    $('problem').hidden = view === 'field';
  }

  // ---- the badge and the key to the marks, and the note that each opens

  // With simulated agents the badge is a button that opens the note; otherwise it only says what the runs are.
  function badge(props) {
    if (!index.simulated) return make('p', { ...props, textContent: 'Recorded runs' });
    const b = make('button', { ...props, type: 'button', textContent: 'Simulated agents', ariaExpanded: 'false' });
    b.setAttribute('aria-controls', 'badge-note');
    b.addEventListener('click', () => (opener === b ? closeNote(true) : openNote(b, $('badge-note'))));
    return b;
  }

  function openNote(from, panel) {
    closeNote();
    [opener, note] = [from, panel];
    from.after(note);                       // next in line for the keyboard
    from.setAttribute('aria-expanded', 'true');
    note.hidden = false;
    if (note === $('marks-note')) drawKey();
  }

  function closeNote(back = false) {
    if (!opener) return;
    note.hidden = true;
    opener.setAttribute('aria-expanded', 'false');
    if (back) opener.focus({ preventScroll: true });
    opener = note = null;
  }

  function drawKey() {                      // each time it opens, as the screen may have changed
    $('marks-note').querySelector('ul').replaceChildren(...Race.marks.map((mark) => {
      const sample = make('canvas', { role: 'img', ariaLabel: mark.name });
      Race.drawMark(sample, mark, [...colours.values()], 66, 66, Math.min(3, devicePixelRatio || 1));
      return make('li', {}, sample, make('span', { textContent: mark.words }));
    }));
  }

  // ---- controls

  function wire() {
    const buttons = (group, attribute, values, label) => values.forEach((v) => {
      const b = make('button', { type: 'button', value: String(v), textContent: label(v) });
      b.dataset[attribute] = v;
      $(group).append(b);
    });
    buttons('levels', 'steps', index.levels, String);
    buttons('kinds', 'kind', index.kinds, (k) => k[0].toUpperCase() + k.slice(1));
    buttons('budgets', 'budget', index.budgets, (b) => `$${b}`);
    // After a tap or a click the button lets go of the keyboard, so that Space plays and pauses the race.
    const release = (e, button) => { if (e.detail > 0) button.blur(); };
    const choose = (group, pick) => $(group).addEventListener('click', (e) => {
      const b = e.target.closest('button');
      if (b) { app.open(...pick(b.value)); release(e, b); }
    });
    choose('levels', (v) => [now.kind, now.budget, Number(v)]);
    choose('kinds', (v) => [v, now.budget, now.steps]);
    choose('budgets', (v) => [now.kind, v, now.steps]);
    $('another').addEventListener('click', (e) => { another(); release(e, e.currentTarget); });
    $('see-all').addEventListener('click', () => app.field());
    $('play').addEventListener('click', () => app[now.playing ? 'pause' : 'play']());
    $('timeline').addEventListener('input', (e) => app.seek(e.target.value / 1000));
    $('speed').addEventListener('change', (e) => app.speed(e.target.value));
    // a browser may refuse to keep anything for a page; the button then works until the page is closed
    $('captions-toggle').addEventListener('click', (e) => {
      const on = e.currentTarget.getAttribute('aria-pressed') !== 'true';
      showCaptions(on);
      try { localStorage.setItem(REMEMBERED, on ? 'on' : 'off'); } catch { /* not kept */ }
    });
    try { showCaptions(localStorage.getItem(REMEMBERED) !== 'off'); } catch { /* shown */ }
    $('badge').replaceWith(badge({ id: 'badge', className: 'badge' }));
    $('marks').addEventListener('click', (e) => (opener === e.currentTarget ? closeNote(true) : openNote(e.currentTarget, $('marks-note'))));
    for (const id of ['badge-close', 'marks-close']) $(id).addEventListener('click', () => closeNote(true));
    // before anything else on the page hears of the key, which would act on it too
    document.addEventListener('keydown', (e) => {
      if (e.key !== 'Escape' || !opener) return;
      e.stopPropagation();
      closeNote(true);
    }, true);
    $('field-note').textContent = `Each light is one recorded run of ${index.simulated ? 'a simulated' : 'an'} agent team. Levels have different numbers of runs.`;
    $('map-note').textContent = index.reveal === 'hidden' ? 'Agents are not shown these steps.' : '';

    document.addEventListener('keydown', (e) => {
      if (view === 'field' || e.altKey || e.ctrlKey || e.metaKey) return;
      const on = e.target.closest?.('button, select');
      if (e.key === 'Escape') { focusLane(null); return; }
      if (e.key === ' ' && !on) {
        e.preventDefault();
        if (!e.repeat) app[now.playing ? 'pause' : 'play']();
      } else if ((e.key === 'ArrowLeft' || e.key === 'ArrowRight') && on?.tagName !== 'SELECT') {
        e.preventDefault();
        app.seek(now.u + (e.key === 'ArrowRight' ? NUDGE : -NUDGE));
      }
    });
    calm.addEventListener('change', () => { if (calm.matches) app.pause(); });
    phone.addEventListener('change', () => {
      focusLane(null);
      lanes.forEach((l) => { l.open.disabled = !phone.matches; });      // only the phone has a full screen for a lane
    });
    document.fonts?.ready.then(draw);
  }

  Race.load('index').then((value) => {
    index = value;
    wire();
    buildLanes();
    all = Race.fieldView({
      index, names: (id) => NAMES[id] ?? id, teams: colours, outcomes: RESULT, calm, phone, watch, back: () => app.back(),
    });
    $('see-all').disabled = false;
    return app.open(OPENING.kind, OPENING.budget, OPENING.steps);
  }).catch((e) => {
    if (!index) $('badge').hidden = $('race').hidden = true;      // neither has anything to show, and no button would work
    fail('The recorded runs could not be loaded. Reload the page.');
    throw e;
  });
})();

if (typeof module !== 'undefined') module.exports = Race;
