// The race view: controls, the playback clock, and keeping the page in step with Race.stateAt; the way between the
// race and all runs (field.js); the way into the panel of texts (texts.js); and the choice of the set of runs shown, with the card of a world or of runs on real tasks.
(() => {
  const NAMES = {
    single: 'Single agent', manager: 'Manager + workers', best_of_3: 'Three separate tries',
    manager_cheap_workers: 'Manager + cheap workers', single_clears_memory: 'Single agent, clears its memory',
  };
  const RESULT = ['Finished', 'Handed in a wrong answer', 'Out of money'];
  const OPENING = { kind: 'loose', budget: '0.50', steps: 13 };     // of a set; where it lacks one of these, its first
  const TEAMS = ['--t1', '--t2', '--t3', '--t4'];
  const AFTERGLOW = 1.6;                    // seconds that playback runs on, so that the last finish can be seen
  const NUDGE = 0.02;                       // share of the race that an arrow key moves
  const SPILL = 48;                         // a lane's canvas reaches this far above and below its box, for the glow
  const RETELL = 1000;                      // ms between the texts a screen reader finds in a lane, while playing
  const CUE = 42;                           // px at the lower edge of a panel that its cue takes, as in style.css
  const REMEMBERED = 'race-captions';       // where this browser keeps whether captions are off
  // shown until the first caption of a race
  const INTRO = "Each moving light is an agent at work. A hollow light is an answer being checked. The burning line is the team's money.";

  const $ = (id) => document.getElementById(id);
  const make = (tag, props = {}, ...children) => {
    const e = Object.assign(document.createElement(tag), props);
    e.append(...children);
    return e;
  };
  const key = () => `${now.kind}|${now.budget}|${now.steps}`;      // of the race within its set

  const now = { set: '', kind: '', budget: '', steps: 0, task: null, u: 0, playing: false, speed: 1 };
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const phone = matchMedia('(max-width: 899.98px)');
  let sets = [];                            // every set of runs there is, in the order to offer them
  let index = null, race = null;            // of the set shown, and the open task's nodes and runs; null while they load
  let failed = false;                       // the open task could not be shown
  let wall = 1, seconds = 30, after = AFTERGLOW;
  let lanes = [], asked = 0, frame = 0, before = 0;
  let all = null;                           // the view of all runs
  let texts = null;                         // the panel `What it wrote`
  let view = 'race', left = null;           // left: how the race was when all runs were opened
  let captions = [];                        // of the lanes and the task now shown
  let told = -Infinity;                     // when the lanes were last put in words
  let opener = null, note = null;           // the note that is open, and the badge or button it was opened from
  const colours = new Map();                // setup id -> its team colour, for the setups of the set shown
  const met = new Set();                    // the sets whose card has been shown

  // ---- lanes

  // The three main setups come first, each with its own colour in every set; the other setups of a set take the next.
  function buildLanes() {
    dropLanes();
    const main = ['single', 'manager', 'best_of'].map((kind) => index.setups.find((s) => s.kind === kind));
    const inOrder = [...main, ...index.setups.filter((s) => !main.includes(s))], setups = inOrder.filter(Boolean);
    const root = getComputedStyle(document.documentElement);
    colours.clear();
    inOrder.forEach((s, i) => { if (s) colours.set(s.id, root.getPropertyValue(TEAMS[i % TEAMS.length]).trim()); });
    lanes = setups.slice(0, 3).map((setup, i) => {
      const choice = make('select', { className: 'who' }, ...setups.map((s) => make('option', { value: s.id }, NAMES[s.id] ?? s.id)));
      choice.setAttribute('aria-label', `Setup in lane ${i + 1}`);
      const close = make('button', { type: 'button', className: 'close', textContent: 'Close' });
      const canvas = make('canvas');
      canvas.setAttribute('aria-hidden', 'true');
      Object.assign(canvas.style, { top: `${-SPILL}px`, height: `calc(100% + ${2 * SPILL}px)` });
      const open = make('button', { type: 'button', className: 'open', disabled: !phone.matches }, canvas);
      // the way to the full screen where a tap on the map may also open the panel: a control of its own, which never does that
      const enlarge = make('button', { type: 'button', className: 'enlarge', hidden: true, innerHTML: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M1 5.5V1h4.5M10.5 1H15v4.5M15 10.5V15h-4.5M5.5 15H1v-4.5"/></svg>' });
      const wrote = make('button', { type: 'button', className: 'wrote', textContent: 'What it wrote', hidden: true, ariaExpanded: 'false' });
      wrote.setAttribute('aria-controls', 'wrote');
      const show = make('button', { type: 'button', className: 'nearest', textContent: 'Show a task all three ran' });
      const lane = {
        followed: '',                       // of which step, in how much room, the map was last brought over the panel
        setup: setup.id, choice, close, canvas, open, enlarge, show, wrote,
        // the count, the outcome and the warning are part of `story`, the lane in words for a screen reader
        count: make('p', { className: 'count', ariaHidden: 'true' }), words: make('p', { className: 'words', ariaHidden: 'true' }),
        story: make('p', { className: 'spoken story' }), left: make('p', { className: 'left' }),
        layout: null, drawn: null, fx: null, w: 0, h: 0,
      };
      lane.missing = make('div', { className: 'missing', hidden: true }, make('p', { ariaHidden: 'true', textContent: 'This setup did not run this task' }), show);
      lane.stage = make('div', { className: 'stage' }, open, lane.missing);
      lane.el = make('section', { className: 'lane' },
        make('header', {}, choice, close, lane.count, enlarge, badge({ className: 'badge sim' })), lane.story, lane.stage, make('footer', {}, lane.words, lane.left));
      lane.row = {
        name: make('span', { className: 'name' }), result: make('span', { className: 'result' }), money: make('span', { className: 'money' }),
      };
      $('board').append(make('li', {}, lane.row.name, lane.row.money, lane.row.result));
      choice.addEventListener('change', () => swap(lane, choice.value));
      for (const e of [open, enlarge]) e.addEventListener('click', () => focusLane(lane));
      close.addEventListener('click', () => focusLane(null));
      wrote.addEventListener('click', () => (texts.on(lane) ? texts.close(true) : texts.open(lane)));
      // before the button that opens the lane on the full screen hears of a tap; a press of a key has no place
      lane.stage.addEventListener('click', (e) => {
        const step = e.detail > 0 && stepUnder(lane, e);
        if (step) { e.stopPropagation(); texts.open(lane, step); }
      }, true);
      lane.stage.addEventListener('pointermove', (e) => { lane.stage.style.cursor = stepUnder(lane, e) ? 'pointer' : ''; });
      show.addEventListener('click', () => { focusLane(null); app.open(now.kind, now.budget, now.steps, nearest()); });
      lane.watcher = new ResizeObserver(() => { measure(lane); draw(); });
      lane.watcher.observe(lane.stage);
      $('lanes').append(lane.el);
      placeWrote(lane);
      return lane;
    });
    lanes.forEach(name);
  }

  // The button of the panel: beside the lane's name, or on the phone, which has no room there, under the map.
  function placeWrote({ wrote, choice, left }) { (phone.matches ? left : choice).after(wrote); }

  // The step whose text a tap on a lane's map opens, or null: only where the run has texts.
  function stepUnder(lane, { clientX, clientY }) {
    if (!race?.runs[lane.setup]?.texts) return null;
    const box = lane.stage.getBoundingClientRect();
    return Race.texts.hit(lane.layout, clientX - box.left - lane.edge, clientY - box.top);
  }

  // What the panel shows of a lane, or null.
  function readable(lane) {
    const timeline = race?.runs[lane.setup];
    return timeline?.texts ? {
      name: NAMES[lane.setup] ?? lane.setup, team: lane.team, timeline, state: stateOf(lane), t: now.u * wall,
      marks: index.marks, made: shown().info.made, file: `${now.set}|texts|${key()}`,
    } : null;
  }

  // Makes room for the panel. On the phone it takes the place of all but the top bar, this lane and the play bar; a lane
  // on the full screen gives that up until the panel closes. Returns what puts it all back.
  function enterTexts(lane) {
    const small = phone.matches, full = lane.el.classList.contains('focus');
    closeNote();
    if (!$('card').hidden) showCard(false);
    focusLane(null);
    const y = scrollY, under = ['side', 'reading', 'choose'];
    if (small) {
      lane.el.classList.add('read');
      document.body.classList.add('reading-text');
      for (const id of under) $(id).inert = true;
      scrollTo(0, 0);
    }
    return (back) => {
      if (!small) return;
      lane.el.classList.remove('read', 'nameless');
      lane.followed = '';
      $('lanes').scrollTop = 0;
      document.body.classList.remove('reading-text');
      for (const id of under) $(id).inert = false;
      scrollTo(0, y);
      if (full && back) focusLane(lane);
    };
  }

  // On the phone, with the panel open: brings the map of the step it shows into the strip over the panel, `room` px high, by
  // as little as that takes and at once. The lane's name stays over it where there is room for both. What then is not whole
  // in sight is out of reach until the panel closes; but not the map, whose steps in sight can be tapped.
  let room = 0;
  function follow(lane) {
    const at = texts.on(lane) && phone.matches && lane.layout ? texts.state() : null;
    const now = at && `${at.scope} ${at.step} ${room} ${lane.w} ${lane.h}`;
    if (!at || now === lane.followed) return;
    lane.followed = now;
    const strip = $('lanes'), head = lane.el.querySelector('header'), copy = lane.layout.copies[at.scope];
    const named = room - head.offsetHeight >= Math.min(lane.h, copy.frame?.h ?? Infinity, 50);
    lane.el.classList.toggle('nameless', !named);
    const high = room - (named ? head.offsetHeight : 0), top = lane.stage.offsetTop - (named ? head.offsetHeight : 0);
    let { y: from, h } = copy.frame ?? { y: 0, h: lane.h };
    if (h > high) [from, h] = [copy.points[at.step].y - high / 2, high];           // not all of it: the step in the middle
    strip.scrollTop = Race.clamp(strip.scrollTop, Math.ceil(top + from + h - high), Math.floor(top + from));
    const ring = top + copy.points[at.step].y, reach = copy.r + 11;                  // the ring around the step is never cut
    strip.scrollTop = Race.clamp(strip.scrollTop, Math.ceil(ring + reach - high), Math.floor(ring - reach));
    const end = strip.getBoundingClientRect().top + room;
    for (const e of lane.el.children) if (e !== lane.stage) e.inert = e === head ? !named : e.getBoundingClientRect().bottom > end + 0.5;
  }

  function dropLanes() {
    texts.close();
    $('badge').after($('badge-note'));      // it may lie in a lane, after that lane's badge
    lanes.forEach((l) => l.watcher.disconnect());
    lanes = [];
    $('lanes').replaceChildren();
    $('board').replaceChildren();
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
    for (const e of [lane.open, lane.enlarge]) e.setAttribute('aria-label', `Show ${lane.row.name.textContent} on the full screen`);
    lane.enlarge.title = lane.enlarge.getAttribute('aria-label');
    lane.wrote.setAttribute('aria-label', `What it wrote: ${lane.row.name.textContent}`);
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
    texts.tell();
  }

  // Shows a lane on the full screen, or with null none. It and the panel are never open together, as each says what of the
  // page is out of reach: the panel closes first, and with no lane on the full screen there is nothing to put back.
  function focusLane(lane) {
    const was = lanes.find((l) => l.el.classList.contains('focus'));
    if (lane ? !phone.matches : !was) return;
    closeNote();
    if (lane) texts.close();
    lanes.forEach((l) => { l.el.classList.toggle('focus', l === lane); l.el.inert = !!lane && l !== lane; });
    for (const id of ['top', 'side', 'reading', 'choose']) $(id).inert = !!lane;
    // the caption goes where the eyes are: between the full screen lane's map and its words
    if (lane) lane.el.insertBefore($('caption'), lane.stage.nextSibling);
    else $('side').prepend($('caption'));
    document.body.classList.toggle('focusing', !!lane);
    if (lane) lane.close.focus();
    else (was.enlarge.hidden ? was.open : was.enlarge).focus({ preventScroll: true });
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
    })), race.nodes.length, index.marks) : [];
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
    for (const [group, value] of [['levels', now.steps], ['kinds', now.kind], ['budgets', now.budget]]) Race.press($(group), value);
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
        { ...state, fuses: timeline?.fuses ?? [], fx, chosen: texts?.on(lane) ? texts.state() : null }, lane.team);
      if (texts) follow(lane);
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
    offer(lane, !!timeline?.texts);
    lane.show.hidden = nearest() === null || nearest() === now.task;
    set(lane.count, state.missing ? '' : `${tries && !state.over ? 'Best try: ' : ''}${state.right} of ${steps}${tries && !state.over ? '' : ' steps'}`);
    set(lane.words, state.missing ? '' : state.words || Race.warning(fx));
    const left = timeline ? `$${Math.max(0, timeline.cap - state.spentAll).toFixed(2)} left` : '';
    set(lane.left, left);
    set(lane.row.result, state.missing ? 'Did not run this task' : !state.over ? 'Working' : RESULT[state.outcome] ?? state.words);
    set(lane.row.money, timeline ? `$${state.spentAll.toFixed(2)} in ${state.over ? Race.mmss(timeline.wall) : Race.mmss(t)}` : '');
    lane.row.result.classList.toggle('bad', bad);
  }

  // Where the run has texts a tap on a step of the map is for the panel, so the map is then no control by name, only a place to tap.
  function offer(lane, texts) {
    if (lane.wrote.hidden === !texts) return;
    lane.wrote.hidden = lane.enlarge.hidden = !texts;
    lane.open.tabIndex = texts ? -1 : 0;
    lane.open.ariaHidden = texts ? 'true' : null;
  }

  // Not live: a reader finds it, and is not told of every change. The captions are what is read out.
  function tell() {
    const time = performance.now();
    if (now.playing && time - told < RETELL) return;
    told = time;
    for (const lane of lanes) set(lane.story, race ? Race.laneText(NAMES[lane.setup] ?? lane.setup, stateOf(lane), race.nodes.length, lane.fx, index.marks) : '');
    $('timeline').setAttribute('aria-valuetext', race ? `${$('now').textContent} of ${Race.mmss(wall)}` : 'No race');
  }

  function clear(lane) {                    // no race: nothing of the one before may stay
    if (lane.w > 0 && lane.h > 0) fitCanvas(lane);
    lane.drawn = null;
    lane.el.classList.remove('over', 'bad', 'no-run');
    lane.missing.hidden = true;
    offer(lane, false);
    lane.row.result.classList.remove('bad');
    for (const el of [lane.count, lane.words, lane.left, lane.row.result, lane.row.money]) set(el, '');
  }

  function draw() {
    texts?.show();                          // before the lanes, which mark the step that it shows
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
    texts.close();
    if (!$('card').hidden && view !== which) showCard(false);
    view = which;
    const field = view === 'field';
    $('race').hidden = field;
    $('field').hidden = !field;
    $('clock').hidden = field;
    $('about-world').hidden = !hasCard(shown());
    $(which).prepend($('card'));            // a card is read in both
    $('title').textContent = !field ? 'The race' : hasCard(shown()) ? `All runs: ${shown().name}` : 'All runs';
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

  // ---- the set of runs shown, and the card of a world or of runs on real tasks

  const shown = () => sets.find((s) => s.id === now.set);
  const hasCard = (of) => !!(of.world || of.info);

  // All that the page takes from a set's index: lanes, choices, badges and all runs.
  function useIndex(value) {
    index = value;
    buildLanes();
    $('badge').replaceWith(badge({ id: 'badge', className: 'badge' }));
    Race.choices($('levels'), index.levels, 'steps', String);
    Race.choices($('kinds'), index.kinds, 'kind', Race.capital);
    Race.choices($('budgets'), index.budgets, 'budget', (b) => `$${b}`);
    $('field-note').textContent = `Each light is one recorded run of ${index.simulated ? 'a simulated' : 'an'} agent team. ${Race.spread(index)}`;
    $('map-note').textContent = index.reveal === 'hidden' ? 'Agents are not shown these steps.' : '';
    all.use(index, shown().world, shown().info);
    $('see-all').disabled = false;
    $('lanes').inert = $('choose').inert = false;
    document.body.classList.remove('no-set');
  }

  // Takes the set shown so far off the screen, before the next one has come.
  function leaveSet() {
    if (view === 'field') show('race');
    texts.close();
    focusLane(null);
    closeNote();
    index = race = null;
    failed = false;
    Object.assign(now, { u: 0, task: null });
    after = 0;
    told = -Infinity;
    $('problem').hidden = true;
    $('lanes').inert = $('choose').inert = true;           // the lanes stay, empty and without names, so that nothing jumps
    for (const l of lanes) {
      l.choice.replaceChildren();
      l.row.name.textContent = '';
      for (const e of [l.el, l.open, l.enlarge, l.wrote]) e.removeAttribute('aria-label');
      l.enlarge.title = '';
    }
    $('about').textContent = $('which').textContent = '';
    caption();
    app.pause();
  }

  const sentences = (list) => list.map((textContent) => make('p', { textContent }));

  // A world and a set of runs on real tasks have the same card, with other parts filled. All its texts are the data's.
  function fillCard({ name: title, world: of, info }) {
    $('card-name').textContent = title;
    $('about-world').textContent = `About ${info ? 'these runs' : 'this world'}`;
    $('more-about').textContent = `More about ${info ? 'these runs' : 'this world'}`;
    $('card-made').hidden = !info;
    $('card-made').textContent = info?.made ?? '';
    $('card-setup').hidden = !of;
    if (info) {
      $('card-about').replaceChildren(...sentences(info.about));
      $('card-changed').hidden = true;
      $('card-rest').replaceChildren(...sentences(info.more));
    } else fillWorld(of);
    $('more-about').hidden = !$('card-rest').children.length;
    showRest(false);
    $('card').scrollTop = 0;
  }

  function fillWorld(of) {
    const changed = of.changed ?? [], under = (heading, list) => (list.length ? [make('h3', { textContent: heading }), ...sentences(list)] : []);
    $('card-about').replaceChildren(...sentences(of.about.slice(0, 1)));
    $('card-planted').replaceChildren(...of.planted.map((textContent) => make('li', { textContent })));
    $('card-beside').hidden = !of.beside;
    $('card-beside').lastElementChild.replaceChildren(...sentences(of.beside ?? []));
    $('card-changed').hidden = !changed.length;
    $('card-changed').lastElementChild.textContent = changed[0] ?? '';
    $('card-rest').replaceChildren(...sentences(of.about.slice(1)), ...under($('card-changed').firstElementChild.textContent, changed.slice(1)),
      ...under('As recorded in the settings:', of.note === null ? [] : [of.note]));
  }

  function showRest(on) {
    $('card-rest').hidden = !on;
    $('more-about').setAttribute('aria-expanded', String(on));
    cue($('card'));
  }

  // The card is read before a race, not over it: opening it pauses the race, and playing closes it.
  function showCard(on) {
    if (on) { closeNote(); texts.close(); app.pause(); }
    $('card').hidden = !on;
    $('about-world').setAttribute('aria-expanded', String(on));
  }

  async function start(kind, budget, steps, task, plays) {
    if (!index) return;                     // its set is still on its way
    const turn = ++asked;
    texts.close();
    if (view === 'field') { show('race'); scrollTo(0, 0); }
    const first = index.races[`${kind}|${budget}|${steps}`]?.[0] ?? 0;
    Object.assign(now, { kind, budget, steps: Number(steps), task: task ?? first, u: 0 });
    race = null;
    told = -Infinity;
    caption();
    failed = false;
    after = 0;
    press();
    app[plays && !calm.matches ? 'play' : 'pause']();
    let shard;
    try {
      shard = await Race.load(`${now.set}|${key()}`);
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
  }

  // ---- what other scripts and the tests use

  const app = Race.app = {
    // Shows a set of runs with its first race. The first time a set that has a card is chosen the card
    // opens, with the keyboard on its name, and the race waits at its start. Settles when the race is there, or the page has said that it is not.
    async set(id) {
      const chosen = sets.find((s) => s.id === id);
      if (!chosen) throw new Error(`no set ${id}`);
      const turn = ++asked;
      leaveSet();
      now.set = id;
      $('world').lastElementChild.textContent = chosen.name;
      for (const b of $('worlds').querySelectorAll('button')) b.setAttribute('aria-current', String(b.value === id));
      $('about-world').hidden = !hasCard(chosen);
      document.body.classList.toggle('real-tasks', !!chosen.info);
      if (hasCard(chosen)) fillCard(chosen);
      showCard(hasCard(chosen) && !met.has(id));
      met.add(id);
      if (!$('card').hidden) $('card-name').focus({ preventScroll: true });
      scrollTo(0, 0);
      let value;
      try {
        value = await Race.load(`${id}|index`);
      } catch {
        if (turn !== asked) return;
        dropLanes();
        document.body.classList.add('no-set');
        fail('These runs could not be loaded.');
        return;
      }
      if (turn !== asked) return;           // another set was chosen meanwhile
      useIndex(value);
      const pick = (values, wanted) => (values.includes(wanted) ? wanted : values[0]);
      await start(pick(index.kinds, OPENING.kind), pick(index.budgets, OPENING.budget), pick(index.levels, OPENING.steps), undefined, $('card').hidden);
    },
    // Opens a task of the set at its start. It plays from there, unless the device asks for reduced motion.
    open: (kind, budget, steps, task) => start(kind, budget, steps, task, true),
    play() {
      if (failed && !index) { app.set(now.set); return; }                          // try once more, and play it
      if (failed) app.open(now.kind, now.budget, now.steps, now.task);
      if (!$('card').hidden) {
        const reading = $('card').contains(document.activeElement);
        showCard(false);
        if (reading) $('play').focus({ preventScroll: true });      // the keyboard was on what is now gone
      }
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
      texts?.tell();
    },
    // Shows all runs of the open race's kind and budget: its lanes shrink into their three lights.
    field() {
      if (view === 'field' || !index) return;
      texts.close();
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
    // `wrote` is null while the panel is closed. `lanes` is empty while a race loads. `drawn` is what Race.drawLane last put on the lane's canvas.
    state() {
      const { set: id, kind, budget, steps, task, u, playing } = now;
      return {
        view, set: id, kind, budget, steps, task, u, playing, field: view === 'field' ? all.state() : null,
        wrote: texts.state(),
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

  // All runs on the big screen: whether the page goes on under the bar at the bottom.
  function goesOn() {
    $('field-more').hidden = view !== 'field' || document.documentElement.scrollHeight - innerHeight - scrollY <= 8;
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
    if (note === $('worlds')) {             // where it scrolls, with the set shown in view
      const shows = note.querySelector('[aria-current="true"]');       // not scrollIntoView, from which Tab would then go on
      note.scrollTop = 0;
      if (shows) note.scrollTop = Math.max(0, shows.getBoundingClientRect().bottom - note.getBoundingClientRect().bottom + CUE);
      cue(note);
    }
    if (note !== $('marks-note')) return;
    drawKey();
    // On the phone the key stands on the play bar, which may have gone up with the page: back, as far as there is page.
    const bar = $('transport').getBoundingClientRect();
    if (phone.matches && bar.bottom < innerHeight) scrollBy(0, bar.bottom - innerHeight);
    note.scrollTop = 0;
    cue(note);
  }

  function closeNote(back = false) {
    if (!opener) return;
    note.hidden = true;
    opener.setAttribute('aria-expanded', 'false');
    if (back) opener.focus({ preventScroll: true });
    opener = note = null;
  }

  // What has the keyboard is never under an open panel: one that lies over it closes, and the choice of runs, as a list
  // of choices does, as soon as the keyboard leaves it.
  function uncover() {
    const on = document.activeElement;
    if (!opener || on === opener || on === document.body || note.contains(on)) return;
    const a = on.getBoundingClientRect(), b = note.getBoundingClientRect();
    if (note === $('worlds') || (a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top)) closeNote();
  }

  function drawKey() {                      // each time it opens, as the screen may have changed
    $('marks-note').querySelector('ul').replaceChildren(...Race.marks.filter((mark) => !mark.only || index?.[mark.only]).map((mark) => {
      const sample = make('canvas', { role: 'img', ariaLabel: mark.name });
      Race.drawMark(sample, mark, [...colours.values()], 66, 66, Math.min(3, devicePixelRatio || 1));
      return make('li', {}, sample, make('span', { textContent: index?.marks === false ? mark.unmarked ?? mark.words : mark.words }));
    }));
  }

  // A panel that is taller than its place says so at its lower edge, until its end is in view. Beside the card's buttons
  // there is room for the arrow alone.
  function cue(panel) {
    const buttons = panel.querySelector('#card-buttons')?.getBoundingClientRect(), end = panel.getBoundingClientRect().bottom;
    panel.classList.toggle('buttons-at-edge', !!buttons && buttons.top < end && buttons.bottom > end - CUE);
    panel.classList.toggle('goes-on', panel.scrollHeight - panel.clientHeight - panel.scrollTop > 8);
  }

  // The button of the key and the key: on the phone in the play bar, which is always in reach, under a full screen lane too.
  function placeKey() {
    if (phone.matches) $('transport').append($('marks'), $('marks-note')); else $('map-note').after($('marks'), $('marks-note'));
  }

  // ---- controls

  function wireWorlds(release) {
    $('worlds').append(...Race.grouped(sets).map((g, i) => {
      const group = make('section', { role: 'group' }, make('h2', { id: `group-${i}`, textContent: g.title }),
        make('ul', {}, ...g.sets.map((s) => make('li', {}, make('button', { type: 'button', value: s.id, textContent: s.name })))));
      group.setAttribute('aria-labelledby', `group-${i}`);
      return group;
    }), make('span', { className: 'cue', ariaHidden: 'true', textContent: 'More below' }));
    $('world').addEventListener('click', (e) => (opener === e.currentTarget ? closeNote(true) : openNote(e.currentTarget, $('worlds'))));
    $('worlds').addEventListener('click', (e) => {
      const b = e.target.closest('button');
      if (!b) return;
      closeNote(true);
      release(e, $('world'));
      if (b.value !== now.set || failed) app.set(b.value);
    });
    $('worlds').addEventListener('keydown', (e) => {
      const way = { ArrowDown: 1, ArrowUp: -1 }[e.key], choices = [...$('worlds').querySelectorAll('button')];
      if (!way) return;
      e.preventDefault();
      choices[Race.clamp(choices.indexOf(document.activeElement) + way, 0, choices.length - 1)].focus();
    });
    $('about-world').addEventListener('click', () => {
      showCard($('card').hidden);
      if (!$('card').hidden && view === 'field') scrollTo(0, 0);
    });
    $('card-close').addEventListener('click', () => { showCard(false); $('about-world').focus({ preventScroll: true }); });
    $('more-about').addEventListener('click', () => showRest($('card-rest').hidden));
    $('card-watch').addEventListener('click', () => {
      if (view === 'field') app.back();
      app.play();                           // which closes the card
      if (phone.matches) scrollTo(0, 0);    // where the lanes now are
      $('play').focus({ preventScroll: true });
    });
  }

  function wire() {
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
    wireWorlds(release);
    placeKey();
    for (const id of ['card', 'marks-note', 'worlds']) {
      $(id).addEventListener('scroll', () => cue($(id)), { passive: true });
      new ResizeObserver(() => cue($(id))).observe($(id));
    }
    for (const name of ['scroll', 'resize']) addEventListener(name, goesOn, { passive: true });
    new ResizeObserver(goesOn).observe($('field'));
    $('marks').addEventListener('click', (e) => (opener === e.currentTarget ? closeNote(true) : openNote(e.currentTarget, $('marks-note'))));
    for (const id of ['badge-close', 'marks-close']) $(id).addEventListener('click', () => closeNote(true));
    // at once, and again when the browser has scrolled to what the keyboard reached
    document.addEventListener('focusin', () => { uncover(); requestAnimationFrame(uncover); });
    // before anything else on the page hears of the key, which would act on it too
    document.addEventListener('keydown', (e) => {
      if (e.key !== 'Escape' || !opener) return;
      e.stopPropagation();
      closeNote(true);
    }, true);
    document.addEventListener('keydown', (e) => {
      if (view === 'field' || e.altKey || e.ctrlKey || e.metaKey) return;
      const on = e.target.closest?.('button, select');
      if (e.key === 'Escape') { if (!texts.close(true)) focusLane(null); return; }
      if (e.key === ' ' && !on) {
        e.preventDefault();
        if (!e.repeat) app[now.playing ? 'pause' : 'play']();
      } else if ((e.key === 'ArrowLeft' || e.key === 'ArrowRight') && on?.tagName !== 'SELECT' && !e.target.closest?.('pre')) {       // there they move a long line
        e.preventDefault();
        app.seek(now.u + (e.key === 'ArrowRight' ? NUDGE : -NUDGE));
      }
    });
    calm.addEventListener('change', () => { if (calm.matches) app.pause(); });
    phone.addEventListener('change', () => {
      closeNote();
      texts.close();
      focusLane(null);
      placeKey();
      lanes.forEach(placeWrote);
      lanes.forEach((l) => { l.open.disabled = !phone.matches; });      // only the phone has a full screen for a lane
    });
    document.fonts?.ready.then(() => { draw(); cue($('card')); });
  }

  Race.load('sets').then((value) => {
    sets = value;
    all = Race.fieldView({ names: (id) => NAMES[id] ?? id, teams: colours, outcomes: RESULT, calm, phone, honest: $('card-note').textContent, watch, back: () => app.back() });
    texts = Race.texts.panel({
      look: readable, enter: enterTexts, phone,
      placed: (lane, high) => { room = high; $('lanes').style.setProperty('--room', `${high}px`); follow(lane); },
      changed: (lane) => { if (race) drawLane(lane); },
    });
    wire();
    return app.set(sets[0].id);
  }).catch((e) => {
    if (!sets.length) {
      $('badge').hidden = $('where').hidden = $('race').hidden = true;      // none has anything to show, and no button would work
      document.body.append($('problem'));   // out of the race, which is hidden
    }
    fail('The recorded runs could not be loaded. Reload the page.');
    throw e;
  });
})();

if (typeof module !== 'undefined') module.exports = Race;
