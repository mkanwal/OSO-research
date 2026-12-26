// All runs of one kind and budget: every run a light, the share finished as a line, the scores under them.
//   Race.fieldLayout(index, kind, budget, setups, width, height, room)   where everything goes, and what it says
//   Race.setUp(world, layout)               what we set a world up to show, with the scores where no verdict speaks of it
//   Race.spread(index)                      whether every level has as many runs, as a sentence
//   Race.nearestLight, Race.stepLight       which light a tap or an arrow key means
//   Race.runWords                           one run as a sentence
//   Race.fieldView(options)                 the view on the page: moves, picking, the table
(() => {
  const FINISHED = 0, WRONG = 1, MONEY = 2;
  const GUTTER = 50;                        // on the phone: the marks at the left edge, which the lights scroll under
  const PAD = 8;                            // from the edge of a row to where none, or all, of its runs are finished
  const GAP = 5;                            // from the line to the nearest light
  const CLEAR = 6.5;                        // lights closer than this are hard to tell apart

  // ---- where things go

  // Lays out a level's lights in columns shared by those over and under the line, so that they fill their room.
  // The rows next to the line are the full ones. `parts`: [lights, height of their room, +1 down or -1 up].
  function pack(parts, w) {
    const n = parts.reduce((sum, [lights]) => sum + lights.length, 0);
    let best = null;
    for (let c = 1; c <= n; c++) {
      const steps = parts.map(([lights, h]) => h / Math.max(1, Math.ceil(lights.length / c)));
      const apart = parts.map(([lights], i) => (lights.length > c ? Math.min(w / c, steps[i]) : w / c));   // one row has no rows to keep off
      const least = Math.min(...apart);
      const mean = parts.reduce((sum, [lights], i) => sum + lights.length * apart[i], 0) / n;
      const worth = least < CLEAR ? least : 1000 + mean;
      if (!best || worth > best.worth) best = { worth, c, steps };
    }
    parts.forEach(([lights, , way], i) => lights.forEach((l, k) => {
      l.x = w * (((k % best.c) + 0.5) / best.c - 0.5);
      l.y = way * (GAP + (Math.floor(k / best.c) + 0.5) * best.steps[i]);
    }));
  }

  // The axis has the levels evenly apart; between two of them equal ratios of steps are equal lengths.
  function place(levels, xs, steps) {
    let i = levels.findIndex((n) => n >= steps);
    if (i < 1) i = 1;
    const k = Math.log(steps / levels[i - 1]) / Math.log(levels[i] / levels[i - 1]);
    return xs[i - 1] + k * (xs[i] - xs[i - 1]);
  }

  // `height` is that of the lights alone, a row for each setup; `room.head` and `room.foot` keep space in each row
  // for its name and its counts, and `room.left` keeps space beside them all.
  Race.fieldLayout = (index, kind, budget, setups, width, height, room = {}) => {
    const { head = 0, foot = 0, left = 0 } = room, { levels } = index;
    const k = index.kinds.indexOf(kind), b = index.budgets.indexOf(budget), scored = index.scores[`${kind}|${budget}`];
    const ids = setups.map((id) => index.setups.findIndex((s) => s.id === id));
    const column = (width - left) / levels.length, cell = column * 0.8, rowH = height / setups.length;
    const xs = levels.map((_, i) => left + (i + 0.5) * column);
    const first = levels[0], last = levels[levels.length - 1];
    const groups = setups.map(() => levels.map(() => []));
    index.runs.forEach((r, run) => {
      const s = ids.indexOf(r[0]);
      if (s >= 0 && r[1] === k && r[2] === b) groups[s][r[3]].push({ x: 0, y: 0, run, setup: setups[s], level: r[3], outcome: r[5] });
    });

    const rows = setups.map((setup, i) => {
      const top = i * rowH + head, bottom = (i + 1) * rowH - foot;
      return { setup, top, bottom, all: top + PAD, none: bottom - PAD, half: (top + bottom) / 2 };
    });
    const lines = setups.map((setup, s) => {
      const of = scored?.setups[setup], { all, none } = rows[s];
      return {
        setup,
        points: levels.flatMap((_, i) => {
          if (!of?.runs[i]) return [];
          const share = of.wins[i] / of.runs[i];
          return [{ x: xs[i], y: none - share * (none - all), share, n: of.runs[i], wins: of.wins[i], level: i }];
        }),
      };
    });
    let size = Infinity;                    // the closest any two lights of a level come
    groups.forEach((byLevel, s) => byLevel.forEach((lights, i) => {
      if (!lights.length) return;
      lights.sort((x, y) => x.outcome - y.outcome || x.run - y.run);
      const done = lights.filter((l) => l.outcome === FINISHED), rest = lights.filter((l) => l.outcome !== FINISHED);
      const { all, none, top, bottom } = rows[s];
      const y = lines[s].points.find((p) => p.level === i)?.y ?? none - (done.length / lights.length) * (none - all);
      pack([[done, bottom - y - GAP, 1], [rest, y - top - GAP, -1]], cell);
      for (const l of lights) { l.x += xs[i]; l.y += y; }
      lights.forEach((p, n) => lights.slice(n + 1).forEach((q) => { size = Math.min(size, Math.hypot(p.x - q.x, p.y - q.y)); }));
    }));

    const words = (n) => (n < first ? `below ${first}` : n > last ? `above ${last}` : n.toFixed(1));
    const ends = [left + 3, width - 3];
    const text = (half) => {
      if (!half) return 'no score';
      const low = words(half.lo), high = words(half.hi), range = low === high ? low : `${low} to ${high}`;
      const middle = half.state === 'on' ? half.steps.toFixed(1) : `${half.state} ${half.state === 'below' ? first : last}`;
      // the scoring says whether the middle may be shown; where the range is wide it would look like a finding
      return !half.middle || low === high ? range : `${middle} (${range})`;
    };
    const scores = setups.map((setup) => {
      const of = scored?.setups[setup], half = of?.half;
      const said = { setup, text: text(half), ceiling: of?.ceiling ? text(of.ceiling.half) : null };       // of the tries: with the checker's pick
      if (!half) return { ...said, lo: null, hi: null, x: null, from: null, to: null };
      const at = (n) => (n < first ? ends[0] : n > last ? ends[1] : place(levels, xs, n));
      const on = half.state === 'on';
      return {
        ...said, lo: half.lo, hi: half.hi,
        x: on && half.middle ? at(half.steps) : null, from: at(half.lo), to: at(half.hi), openLeft: half.lo < first, openRight: half.hi > last,
      };
    });
    return {
      lights: groups.flat(2), lines, scores, rows, xs, cell, size,
      counts: groups.map((byLevel) => byLevel.map((lights) => lights.length)),
      // for each setup and level: how many finished, handed in a wrong answer, ran out of money, ended another way
      endings: groups.map((byLevel) => byLevel.map((lights) => {
        const n = [0, 0, 0, 0];
        for (const l of lights) n[Math.min(l.outcome, 3)] += 1;
        return n;
      })),
      tasks: scored?.tasks ? `${scored.tasks.state}: ${scored.tasks.why}.` : null,           // whether they are sound, as the report writes it
      warns: !!scored?.tasks?.warn,         // whether that is a warning, by the data and not by its words
      verdicts: setups.map((id) => scored?.verdicts[id] ?? null),
      notes: setups.map((id) => (scored?.notes[id]?.length ? `The scoring's note: ${scored.notes[id].join('; ')}.` : '')),
    };
  };

  // Each planted sentence of a world, and what stands under it. Where the scoring has `compared` the two setups of a
  // sentence, as the data says, the verdict stands with the scoring. Otherwise `scores` are the two setups' score texts, in the order of the
  // sentence. A score is a task length, so a sentence about short tasks has `short` in its place: how many of the runs
  // at those `steps` finished, as the data has them.
  Race.setUp = (world, { scores }) => {
    const row = ({ setup }) => scores.findIndex((s) => s.setup === setup);
    return world.planted.map((sentence, i) => {
      const { a, b, compared, short = null } = world.pairs[i];
      return {
        sentence, compared,
        scores: compared || short ? null : [a, b].map((side) => ({ ...side, text: scores[row(side)][side.ceiling ? 'ceiling' : 'text'] ?? 'no score' })),
        short: short && { steps: `${short.steps.slice(0, -1).join(', ')} and ${short.steps.at(-1)}`, counts: [{ setup: a.setup, ...short.a }, { setup: b.setup, ...short.b }] },
      };
    });
  };

  // How the runs are spread over the levels, in a sentence.
  Race.spread = ({ runs, setups, kinds, budgets, levels }) => {
    const cells = new Map();
    for (const r of runs) { const cell = r.slice(0, 4).join(); cells.set(cell, (cells.get(cell) ?? 0) + 1); }
    const [n] = cells.values(), full = cells.size === setups.length * kinds.length * budgets.length * levels.length;
    return full && [...cells.values()].every((x) => x === n) ? `Every level has ${n} run${n === 1 ? '' : 's'} of each setup.` : 'Levels have different numbers of runs.';
  };

  Race.nearestLight = (lights, x, y) => {
    let best = -1, least = Infinity;
    lights.forEach((l, i) => {
      const d = (l.x - x) ** 2 + (l.y - y) ** 2;
      if (d < least) { least = d; best = i; }
    });
    return best;
  };

  const UNIT = 'Task length finished half the time (steps)', PICKED = "With the checker's pick:";
  const WAYS = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

  // The light an arrow key leads to from light `i`: the nearest that way, sideways distance counting more.
  Race.stepLight = (lights, i, key) => {
    const [dx, dy] = WAYS[key], a = lights[i];
    let best = i, least = Infinity;
    lights.forEach((b, j) => {
      const on = (b.x - a.x) * dx + (b.y - a.y) * dy, off = Math.abs((b.x - a.x) * dy) + Math.abs((b.y - a.y) * dx);
      if (on > 0.5 && on + 2 * off < least) { least = on + 2 * off; best = j; }
    });
    return best;
  };

  const ending = (outcomes, code) => outcomes[code] ?? 'Ended another way';

  // Tasks count from 1 on the page, as in the race.
  Race.runWords = (index, run, label, outcomes) => {
    const [, , , level, task, outcome, , spent, wall] = index.runs[run];
    return `${label}, ${index.levels[level]} steps, task ${task + 1}: ${ending(outcomes, outcome)}, $${spent.toFixed(2)}, ${Race.mmss(wall)}`;
  };

  // ---- drawing

  const INK = '#e8eefc', DIM = '#7d8aa8', LINE = '#243049', BG = '#070b16', BAD = '#ff5c5c';
  const TAU = Math.PI * 2;
  const ease = (x) => (x < 0.5 ? 4 * x * x * x : 1 - (2 - 2 * x) ** 3 / 2);
  const settle = (x) => 1 - (1 - x) ** 3;
  const part = (t, from, to) => Race.clamp((t - from) / (to - from), 0, 1);
  const mix = (a, b, k) => a + (b - a) * k;

  // A colour part of the way to the background; laid flat, so that embers look alike wherever they lie.
  const faint = (hex, k) => `rgb(${[1, 3, 5].map((i) => Math.round(mix(parseInt(BG.slice(i, i + 2), 16), parseInt(hex.slice(i, i + 2), 16), k)))})`;

  function dot(ctx, x, y, r, colour) {
    ctx.beginPath();
    ctx.arc(x, y, r, 0, TAU);
    ctx.fillStyle = colour;
    ctx.fill();
  }

  // The glow of each colour is painted once and then stamped, as a frame of the move has hundreds of them.
  const stamps = new Map();
  function stamp(colour) {
    if (!stamps.has(colour)) {
      const c = document.createElement('canvas'), R = 64;
      c.width = c.height = 2 * R;
      const pen = c.getContext('2d'), g = pen.createRadialGradient(R, R, 0, R, R, R);
      const at = (a) => colour + Math.round(255 * a).toString(16).padStart(2, '0');
      g.addColorStop(0, at(0.55)); g.addColorStop(0.45, at(0.2)); g.addColorStop(1, at(0));
      pen.fillStyle = g;
      pen.fillRect(0, 0, 2 * R, 2 * R);
      stamps.set(colour, c);
    }
    return stamps.get(colour);
  }

  function glow(ctx, x, y, r, colour, strength) {
    const keep = ctx.globalAlpha;
    ctx.globalAlpha = keep * strength;
    ctx.drawImage(stamp(colour), x - r, y - r, 2 * r, 2 * r);
    ctx.globalAlpha = keep;
  }

  function stroke(ctx, points, colour, width) {
    ctx.beginPath();
    points.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])));
    ctx.strokeStyle = colour;
    ctx.lineWidth = width;
    ctx.stroke();
  }

  function drawLight(ctx, l, r, team) {
    if (l.outcome === FINISHED) {
      dot(ctx, l.x, l.y, r, team);
      dot(ctx, l.x, l.y, r * 0.45, INK);
    } else if (l.outcome === WRONG) {
      const s = r * 0.85;
      dot(ctx, l.x, l.y, r * 0.8, faint(team, 0.4));
      stroke(ctx, [[l.x - s, l.y - s], [l.x + s, l.y + s]], BAD, 1.2);
      stroke(ctx, [[l.x - s, l.y + s], [l.x + s, l.y - s]], BAD, 1.2);
    } else if (l.outcome === MONEY) dot(ctx, l.x, l.y, r * 0.8, faint(team, 0.62));
    else { ctx.beginPath(); ctx.arc(l.x, l.y, r * 0.8, 0, TAU); ctx.strokeStyle = faint(team, 0.6); ctx.lineWidth = 1.2; ctx.stroke(); }
  }

  // The line is level across each level's lights, where the share was counted, and slants only between levels.
  function linePath(line, cell) {
    return line.points.flatMap((p) => [[p.x - cell / 2, p.y], [p.x + cell / 2, p.y]]);
  }

  // `p` says how far each part has come, from 0 to 1: lights, lines, scores. `landed` are runs shown from the start.
  function drawField(ctx, f, size, teams, p, landed, bars) {
    const r = Race.clamp(f.size * 0.38, 2.6, 3.8);
    ctx.lineCap = ctx.lineJoin = 'round';
    for (const row of f.rows) {
      stroke(ctx, [[f.xs[0] - f.cell / 2, row.half], [f.xs[f.xs.length - 1] + f.cell / 2, row.half]], faint(LINE, 0.75), 1);
    }
    const shown = f.lights.map((l) => {
      const late = 0.62 * (l.x / size.w) + 0.13 * (((l.run * 0.618034) % 1));
      const k = landed.has(l.run) ? 1 : settle(part(p.lights, late, late + 0.25));
      return { ...l, y: l.y - 16 * (1 - k), k };
    }).filter((l) => l.k > 0);
    ctx.globalCompositeOperation = 'lighter';
    for (const l of shown) if (l.outcome === FINISHED) glow(ctx, l.x, l.y, r * 3.3, teams.get(l.setup), 0.75 * l.k);
    ctx.globalCompositeOperation = 'source-over';
    for (const l of shown) { ctx.globalAlpha = l.k; drawLight(ctx, l, r, teams.get(l.setup)); }
    ctx.globalAlpha = 1;

    if (p.lines > 0) {
      const upTo = f.xs[0] - f.cell / 2 + p.lines * (f.xs[f.xs.length - 1] - f.xs[0] + f.cell);
      for (const line of f.lines) {
        const team = teams.get(line.setup), path = [];
        for (const [x, y] of linePath(line, f.cell)) {
          const was = path[path.length - 1];
          if (x > upTo) { if (was) path.push([upTo, mix(was[1], y, (upTo - was[0]) / (x - was[0]))]); break; }
          path.push([x, y]);
        }
        if (path.length < 2) continue;
        stroke(ctx, path, faint(team, 0.28), 5);
        stroke(ctx, path, team, 2);
        const tip = path[path.length - 1];
        if (p.lines < 1) { glow(ctx, ...tip, 16, team, 1); dot(ctx, ...tip, 2.6, INK); }
      }
    }

    const { top, marks, end } = bars;
    ctx.globalAlpha = p.scores;
    for (const x of f.xs) stroke(ctx, [[x, top], [x, end]], faint(LINE, 0.75), 1);
    ctx.globalAlpha = 1;
    if (p.scores > 0) f.scores.forEach((s, i) => {
      if (s.from === null) return;
      const team = teams.get(s.setup), y = marks[i], k = settle(p.scores);
      const centre = s.x ?? (s.from + s.to) / 2, from = mix(centre, s.from, k), to = mix(centre, s.to, k);
      ctx.globalAlpha = k;
      stroke(ctx, [[from, y], [to, y]], faint(team, 0.6), 3);
      // an end on the axis is a short bar across; an end past the levels is an arrow that points on
      const cap = (x, open, way) => (open ? stroke(ctx, [[x - 5 * way, y - 5], [x, y], [x - 5 * way, y + 5]], faint(team, 0.75), 2)
        : stroke(ctx, [[x, y - 5], [x, y + 5]], faint(team, 0.75), 2));
      cap(from, s.openLeft, -1);
      cap(to, s.openRight, 1);
      if (s.x !== null) { dot(ctx, s.x, y, 6.5, BG); dot(ctx, s.x, y, 4.5, team); }
      ctx.globalAlpha = 1;
    });
  }

  function ring(ctx, l, r, colour, width) {
    ctx.beginPath();
    ctx.arc(l.x, l.y, r, 0, TAU);
    ctx.strokeStyle = colour;
    ctx.lineWidth = width;
    ctx.stroke();
  }

  // ---- the view

  // Seconds from the press to each part of the move. Without lanes to shrink it starts at FILL.
  const SHRUNK = 0.85, LANDED = 1.3, FILL = [1.15, 1.9], DRAW = [1.8, 2.4], SCORE = [2.35, 2.8], END = 2.8;

  // options: names (setup id -> label), teams (setup id -> colour), outcomes (words by code),
  // calm and phone (media queries), honest (the sentence that says what a world is), watch(run), back().
  // `use(index, world, info)` gives it the set of runs to show, before `show`; `world` is null where nothing was set up,
  // `info` where the runs are not on real tasks.
  Race.fieldView = ({ names, teams, outcomes, calm, phone, honest, watch, back }) => {
    const $ = (id) => document.getElementById(id);
    const make = (tag, props = {}, ...children) => {
      const e = Object.assign(document.createElement(tag), props);
      e.append(...children);
      return e;
    };
    let index = null, world = null, info = null, setups = [];
    const plot = $('plot'), sheet = $('sheet'), canvas = $('lights');
    let kind = '', budget = '', f = null, size = { w: 0, h: 0 }, bars = { top: 0, title: 0, marks: [], end: 0 }, axis = 0;
    let from = [], landed = new Set();        // the runs of the race that was open
    let open = false, picked = -1, over = -1, start = 0, frame = 0, clock = END, flight = null;

    // ---- the words around the lights

    const at = (x, y, className, text) => {
      const e = make('span', { className, textContent: text, ariaHidden: 'true' });
      e.style.cssText = `left:${x}px;top:${y}px`;
      return e;
    };
    const strip = (y, className, ...children) => {              // stays in view while the field scrolls sideways
      const e = make('div', { className: `strip ${className}` }, make('div', { className: 'stay' }, ...children));
      e.style.top = `${y}px`;
      return e;
    };
    const called = (id) => {
      const e = make('span', { className: 'name', textContent: names(id) });
      e.style.color = teams.get(id);
      return e;
    };

    function build() {
      const small = phone.matches, y = scrollY;
      sheet.style.height = 0;               // so that the plot shows the room it has, not the height it had
      const w = small ? Math.max(plot.clientWidth, GUTTER + 16 + index.levels.length * 80) : plot.clientWidth;
      if (!w) return;
      const head = small ? 27 : 6, foot = 21, left = small ? GUTTER : 214;
      axis = small ? 48 : 30;
      const beside = !small && w >= 720;    // room for the two texts over the scores in one line
      // The words under the lights come first, as they say how much room they take: each score as high as its words.
      f = Race.fieldLayout(index, kind, budget, setups, w, 100);              // for its texts
      const said = strip(0, beside ? 'title beside' : 'title', make('h2', { textContent: UNIT }),
        make('p', { textContent: 'Where the range is wide, only the range is shown.' }),
        ...(small && w > plot.clientWidth ? [make('p', { className: 'slide', textContent: 'Slide sideways to see every level.' })] : []),
        ...(f.scores.some((s) => s.ceiling !== null) ? [make('p', { className: 'whole', textContent: "The checker's pick is a ceiling: the best the tries could have done had they picked perfectly." })] : []));
      said.firstChild.style.maxWidth = `${plot.clientWidth - (small ? 32 : 56)}px`;
      const told = f.scores.map((s) => strip(0, 'score', make('div', { className: 'own' }, called(s.setup), ' ', make('span', { className: 'value', textContent: s.text })),
        ...(s.ceiling === null ? [] : [make('span', { className: 'ceiling', textContent: `${PICKED} ${s.ceiling}` })])));
      for (const e of told) e.firstChild.style.maxWidth = `${small ? plot.clientWidth - 32 : left - 34}px`;
      $('labels').replaceChildren(said, ...told);
      const high = (e) => Math.ceil(e.getBoundingClientRect().height);
      const title = 6 + high(said.firstChild) + (small ? 26 : 22);
      let below = title;                    // from the last row of lights
      const places = told.map((e) => {
        const own = high(e.querySelector('.own')), at = below;
        below += small ? Math.max(own + 22, high(e.firstChild)) + 6 : Math.max(36, high(e.firstChild)) + 4;
        return { at, mark: at + (small ? own + 10 : 19) };       // the bar is under a score's words on the phone, and beside them on the big screen
      });
      const least = head + foot + (small ? 86 : 58), under = below + 2;
      const rowH = Math.max(least, small ? 0 : Math.floor((plot.clientHeight - axis - under) / setups.length));
      const h = rowH * setups.length;
      f = Race.fieldLayout(index, kind, budget, setups, w - (small ? 16 : 18), h, { head, foot, left });
      size = { w, h: axis + h + under };
      bars = { top: h + title, title, marks: places.map((p) => h + p.mark), end: h + below };
      sheet.style.cssText = `width:${w}px;height:${size.h}px`;
      const labels = [Object.assign(strip(small ? 2 : 6, 'dim', 'Steps in the task', ...(small && w > plot.clientWidth ? [make('span', { className: 'slide', textContent: ', slide sideways for more' })] : [])), { ariaHidden: 'true' })];
      index.levels.forEach((n, i) => labels.push(at(f.xs[i], small ? 23 : 5, 'level', String(n))));
      const marks = [], rowNames = [];
      f.rows.forEach((row, i) => {
        rowNames.push(Object.assign(strip(axis + (small ? row.top - 25 : row.half), 'row-name', called(row.setup)), { ariaHidden: 'true' }));
        for (const [word, y] of [['all', row.all], ['half', row.half], ['none', row.none]]) marks.push([word, axis + y - 9]);
        f.counts[i].forEach((n, level) => labels.push(Object.assign(at(f.xs[level], axis + row.bottom + 1, 'n', `${n} runs`), { id: `n-${i}-${level}` })));
      });
      if (small) {
        const gutter = strip(22, 'gutter', ...marks.map(([word, y]) => at(0, y - 22, 'mark', word)));
        gutter.style.height = `${axis + h - 22}px`;
        for (const e of gutter.querySelectorAll('.mark')) e.style.left = '';
        labels.push(gutter);
      } else labels.push(...marks.map(([word, y]) => at(f.xs[0] - f.cell / 2 - 10, y, 'mark', word)));
      labels.push(...rowNames);
      index.levels.forEach((n, i) => labels.push(at(f.xs[i], axis + bars.top - 21, 'scale', String(n))));     // the axis again, at the lines under the scores
      said.style.top = `${axis + h + 6}px`;
      told.forEach((e, i) => { e.style.top = `${axis + h + places[i].at}px`; });
      labels.push(said, ...told);
      $('labels').replaceChildren(...labels);
      const [levels, scale] = $('plot-more').children;           // an arrow at each of the two axes
      levels.style.top = `${small ? 35 : 16}px`;
      scale.style.top = `${axis + bars.top - 11}px`;
      $('plot-more').style.height = `${size.h}px`;
      if (scrollY !== y) scrollTo(0, y);    // without its lights the page was too short to stay where it was
      more();
      point();
    }

    // Shows at the plot's right edge that it goes on that way.
    function more() { $('plot-more').hidden = plot.scrollWidth - plot.clientWidth - plot.scrollLeft < 4; }

    // What we set the world up to show: each sentence, and under one that the scoring has no verdict on, the two scores
    // or, of short tasks, the two counts.
    function setUp(tag) {
      return Race.setUp(world, f).map(({ sentence, compared, scores, short }) => make(tag, {}, make('span', { className: 'planted', textContent: sentence }),
        ...(!scores ? [] : [' ', make('span', { className: 'unit', textContent: `${UNIT}:` }),
          ...scores.flatMap((s) => [' ', make('span', { className: 'one' }, called(s.setup), ' ', make('span', { className: 'value', textContent: s.ceiling ? `${PICKED} ${s.text}` : s.text }))])]),
        ...(!short ? [] : [' ', make('span', { className: 'short' }, `On tasks of ${short.steps} steps: `,
          ...short.counts.flatMap(({ setup, wins, runs }, i) => [i ? ', ' : '', called(setup), ` finished ${wins} of ${runs}`]), '.')]),
        ...(compared ? [] : [' ', make('span', { className: 'none', textContent: 'The scoring makes no comparison of these two.' })])));
    }

    function verdicts() {
      $('set-up').hidden = $('field-first').hidden = !world;
      $('set-up').querySelector('ul').replaceChildren(...(world ? setUp('li') : []));
      $('set-up-honest').textContent = $('field-first').textContent = world ? honest : '';
      const beside = world?.beside ?? [], also = $('set-up-beside').firstElementChild.textContent;
      const besides = () => beside.map((textContent) => make('p', { textContent }));
      $('set-up-beside').hidden = !beside.length;
      $('set-up-beside').lastElementChild.replaceChildren(...besides());
      const [changed = ''] = world?.changed ?? [], heading = $('set-up-changed').firstElementChild.textContent;
      $('set-up-changed').hidden = !changed;
      $('set-up-changed').lastElementChild.textContent = changed;
      $('over-scores').textContent = info?.over_scores ?? '';
      $('over-scores').hidden = !info?.over_scores;
      for (const id of ['tasks-sound', 'tasks-sound-again']) {
        $(id).lastElementChild.textContent = f.tasks ?? '';
        $(id).classList.toggle('warned', f.warns);
      }
      $('tasks-sound').hidden = !f.tasks;
      $('tasks-sound-again').hidden = !f.tasks || index.kinds.length * index.budgets.length === 1;      // on the phone, beside the choices, which are far below the other
      $('before-scores').hidden = !info?.over_scores && !f.tasks;
      // the keyboard is put on the lights, past all this, so the lights carry what it must not miss: that we set the
      // world up, what was changed, and how far to trust the scores. Not the whole block, which is long to listen to each time
      const described = [world && 'set-up-honest', changed && 'set-up-changed', info?.over_scores && 'over-scores', f.tasks && 'tasks-sound'].filter(Boolean);
      if (described.length) canvas.setAttribute('aria-describedby', described.join(' ')); else canvas.removeAttribute('aria-describedby');

      // of each setup, what the scoring says: the verdict, then its note, which belongs to the verdict
      const said = f.verdicts.map((text, i) => [['verdict', text], ['note', f.notes[i]]].filter(([, words]) => words));
      $('verdicts').replaceChildren(...said.flatMap((parts, i) => (!parts.length ? []
        : [make('li', {}, called(setups[i]), ...parts.map(([className, textContent]) => make('span', { className, textContent })))])));
      $('no-verdicts').hidden = f.verdicts.some((v) => v !== null);
      $('not-resolved').hidden = !$('no-verdicts').hidden;
      const other = f.endings.some((byLevel) => byLevel.some((n) => n[3] > 0)), endings = [FINISHED, WRONG, MONEY, ...(other ? [3] : [])];
      $('key-other').hidden = !other;
      const table = make('table', {},
        make('caption', {}, `How the runs ended, ${kind} tasks, $${budget} for each team`, ...(world ? [make('strong', { textContent: 'What we set up' }), ...setUp('p'), make('p', { textContent: honest }),
          ...(beside.length ? [make('p', { textContent: also }), ...besides()] : []),
          ...(changed ? [make('p', { textContent: `${heading} ${changed}` })] : [])] : [])),
        make('thead', {}, make('tr', {}, make('th', { scope: 'col', textContent: 'Steps in the task' }),
          ...index.levels.map((n) => make('th', { scope: 'col', textContent: String(n) })))),
        ...f.lines.map((line, i) => make('tbody', {},
          make('tr', {}, make('th', { scope: 'rowgroup', colSpan: index.levels.length + 1, textContent: names(line.setup) })),
          ...endings.map((outcome) => make('tr', {}, make('th', { scope: 'row', textContent: ending(outcomes, outcome) }),
            ...index.levels.map((_, level) => {
              const p = line.points.find((x) => x.level === level);
              return make('td', { textContent: outcome !== FINISHED ? String(f.endings[i][level][outcome])
                : p ? `${p.wins} of ${p.n}` : `${f.counts[i][level]} runs` });
            }))),
          ...(said[i].length ? [make('tr', {}, make('th', { scope: 'row', textContent: 'What the scoring says' }),
            make('td', { className: 'said', colSpan: index.levels.length }, ...said[i].flatMap(([className, textContent]) => [make('span', { className, textContent }), ' '])))] : []))));
      $('field-table').replaceChildren(table);
    }

    // ---- drawing

    function pen(target, w, h) {
      const scale = Math.min(3, devicePixelRatio || 1), W = Math.round(w * scale), H = Math.round(h * scale);
      if (target.width !== W || target.height !== H) { target.width = W; target.height = H; }
      const ctx = target.getContext('2d');
      ctx.setTransform(scale, 0, 0, scale, 0, 0);
      ctx.clearRect(0, 0, w, h);
      return ctx;
    }

    function draw() {
      if (!f || !open) return;
      const ctx = pen(canvas, size.w, size.h);
      ctx.translate(0, axis);
      drawField(ctx, f, size, teams, { lights: part(clock, ...FILL), lines: part(clock, ...DRAW), scores: part(clock, ...SCORE) },
        clock >= LANDED ? landed : new Set(), bars);
      const r = Race.clamp(f.size * 0.38, 2.6, 3.8);
      if (clock >= LANDED) f.lights.filter((l) => landed.has(l.run)).forEach((l) => ring(ctx, l, r + 3, INK, 1.2));
      if (over >= 0 && over !== picked) ring(ctx, f.lights[over], r + 4, DIM, 1.5);
      if (picked >= 0) {
        const l = f.lights[picked];
        ring(ctx, l, r + 5, BG, 5);
        glow(ctx, l.x, l.y, 26, INK, 0.5);
        drawLight(ctx, l, r + 1.2, teams.get(l.setup));
        ring(ctx, l, r + 5, INK, 2.2);
      }
      $('field').dataset.part = clock >= SCORE[0] ? 'scores' : clock >= FILL[0] ? 'lights' : clock >= SHRUNK * 0.7 ? 'flight' : 'lanes';
    }

    // The lanes, as pictures, shrink into lights that fly to their places.
    function drawFlight() {
      if (clock >= LANDED) { flight?.remove(); flight = null; return; }
      const ctx = pen(flight, innerWidth, innerHeight), home = canvas.getBoundingClientRect();
      const r = Race.clamp(f.size * 0.38, 2.6, 3.8);
      for (const lane of from) {
        const l = f.lights.find((x) => x.run === lane.run);
        if (!l) continue;
        const box = lane.box, a = { x: box.left + box.width / 2, y: box.top + box.height / 2 };
        const b = { x: home.left + l.x, y: home.top + axis + l.y }, team = teams.get(l.setup);
        const spot = (t) => {
          const k = ease(part(t, 0.15, LANDED));
          return { x: mix(a.x, b.x, k), y: mix(a.y, b.y, k) - Math.sin(k * Math.PI) * 26 };
        };
        const k = ease(part(clock, 0.05, SHRUNK)), scale = mix(1, 0.015, k), p = spot(clock);
        if (k < 1) {
          ctx.globalAlpha = 1 - 0.35 * k;
          ctx.drawImage(lane.canvas, p.x - (box.width / 2) * scale, p.y - (box.height / 2) * scale, box.width * scale, box.height * scale);
          ctx.globalAlpha = 1;
        }
        const born = part(clock, 0.35, SHRUNK);
        if (!born) continue;
        const trail = [];
        for (let i = 0; i <= 10; i++) trail.push(spot(Math.max(0.35, clock - 0.016 * i)));
        for (let i = 1; i < trail.length; i++) {
          ctx.lineCap = 'round';
          stroke(ctx, [[trail[i - 1].x, trail[i - 1].y], [trail[i].x, trail[i].y]], faint(team, 0.8 * (1 - i / 11) * born), 3);
        }
        const near = part(clock, SHRUNK, LANDED);
        glow(ctx, p.x, p.y, mix(46, 16, near), team, born);
        dot(ctx, p.x, p.y, mix(8, r, near) * born, team);
        dot(ctx, p.x, p.y, mix(4, r * 0.45, near) * born, INK);
      }
    }

    function tick(time) {
      frame = 0;
      if (!open) return;
      clock = Math.min(END, (time - start) / 1000);
      draw();
      if (flight) drawFlight();
      if (clock < END) frame = requestAnimationFrame(tick);
    }

    function run(t0) {                      // plays the move from `t0` on, or shows its end at once
      cancelAnimationFrame(frame);
      frame = 0;
      clock = calm.matches ? END : t0;
      start = performance.now() - clock * 1000;
      draw();
      if (clock < END) frame = requestAnimationFrame(tick);
    }

    function stop() {
      cancelAnimationFrame(frame);
      frame = 0;
      clock = END;
      flight?.remove();
      flight = null;
    }

    // ---- picking a run

    function point() {                      // counts say "9 of 10" where a light is picked or pointed at
      sheet.querySelectorAll('.n.told').forEach((e) => {
        const [, i, level] = e.id.split('-');
        e.textContent = `${f.counts[i][level]} runs`;
        e.classList.remove('told');
      });
      for (const i of [picked, over]) {
        if (i < 0) continue;
        const l = f.lights[i], row = setups.indexOf(l.setup), p = f.lines[row].points.find((x) => x.level === l.level);
        const e = $(`n-${row}-${l.level}`);
        if (p) e.textContent = `${p.wins} of ${p.n}`;
        e.classList.add('told');
      }
    }

    function say() {
      const l = f?.lights[picked];
      const share = l && f.lines[setups.indexOf(l.setup)].points.find((p) => p.level === l.level);
      $('which-run').textContent = l ? Race.runWords(index, l.run, names(l.setup), outcomes)
        : `${phone.matches ? 'Tap' : 'Choose'} a light to see its run.`;
      $('share').textContent = share ? `${share.wins} of ${share.n} finished at this level` : '';
      $('watch').hidden = !l;
      $('picked').classList.toggle('some', !!l);
    }

    const edge = () => (phone.matches ? GUTTER : 0);      // how much of the plot's left the marks cover

    function pick(i) {
      if (clock < END) stop();
      picked = i;
      point();
      say();
      draw();
      if (i < 0) return;
      const x = f.lights[i].x, view = plot.clientWidth;          // keep it in view, with some of its surroundings
      if (x < plot.scrollLeft + edge() + 24 || x > plot.scrollLeft + view - 24) plot.scrollTo({ left: x - (view + edge()) / 2 });
      const y = canvas.getBoundingClientRect().top + axis + f.lights[i].y, floor = innerHeight - $(phone.matches ? 'picked' : 'field-bar').offsetHeight;
      if (y < 24 || y > floor - 24) scrollBy(0, y - floor / 2);
    }

    const lightAt = (e) => {
      if (e.clientX - plot.getBoundingClientRect().left < edge()) return -1;       // on the marks, not on a light under them
      const box = canvas.getBoundingClientRect(), x = e.clientX - box.left, y = e.clientY - box.top - axis;
      return y < 0 || y > bars.top - bars.title || x < f.xs[0] - f.cell ? -1 : Race.nearestLight(f.lights, x, y);
    };
    const watchPicked = () => {
      const l = f.lights[picked];
      if (!l) return;
      const r = index.runs[l.run];
      watch({ kind, budget, steps: index.levels[r[3]], task: r[4], setup: l.setup });
    };

    plot.addEventListener('click', (e) => {
      if (clock < END) { stop(); draw(); }
      const i = lightAt(e);
      if (i >= 0) pick(i);
    });
    plot.addEventListener('pointermove', (e) => {
      if (e.pointerType !== 'mouse' || clock < END) return;
      const i = lightAt(e);
      if (i !== over) { over = i; point(); draw(); }
    });
    plot.addEventListener('pointerleave', () => { if (over >= 0) { over = -1; point(); draw(); } });
    plot.addEventListener('keydown', (e) => {
      if (e.altKey || e.ctrlKey || e.metaKey || !f.lights.length) return;
      if (e.key === 'Enter') { e.preventDefault(); watchPicked(); }
      if (e.key === 'Escape') pick(-1);
      if (!WAYS[e.key]) return;
      e.preventDefault();
      const raced = f.lights.findIndex((l) => landed.has(l.run));
      pick(picked < 0 ? Math.max(0, raced) : Race.stepLight(f.lights, picked, e.key));
    });
    plot.addEventListener('scroll', more, { passive: true });
    $('watch').addEventListener('click', watchPicked);
    $('back').addEventListener('click', back);
    $('as-table').addEventListener('click', () => {
      const show = $('field-table').hidden;
      $('field-table').hidden = !show;
      $('as-table').setAttribute('aria-expanded', String(show));
      if (show) $('field-table').scrollIntoView({ block: 'nearest', behavior: calm.matches ? 'auto' : 'smooth' });
    });
    for (const [group, set] of [['field-kinds', (v) => { kind = v; }], ['field-budgets', (v) => { budget = v; }]]) {
      $(group).addEventListener('click', (e) => {
        const b = e.target.closest('button');
        if (!b || b.getAttribute('aria-pressed') === 'true') return;
        const place = b.getBoundingClientRect().top;
        set(b.value);
        stop();
        fill();
        scrollBy(0, b.getBoundingClientRect().top - place);      // the choice stays under the finger, whatever changed over it
        const under = $('tasks-sound-again').getBoundingClientRect().bottom - innerHeight;
        if (under > 0) scrollBy(0, under + 8);                       // and the line on the tasks for the new choice is whole
        run(FILL[0]);
      });
    }
    new ResizeObserver(() => { if (open) { build(); draw(); } }).observe(plot);
    phone.addEventListener('change', () => { if (open) { build(); say(); draw(); } });
    calm.addEventListener('change', () => { if (open && calm.matches) { stop(); draw(); } });

    function fill() {
      picked = over = -1;
      build();
      verdicts();
      say();
      $('key-watched').hidden = !f.lights.some((l) => landed.has(l.run));
      Race.press($('field-kinds'), kind);
      Race.press($('field-budgets'), budget);
      $('about').textContent = `${f.lights.length} runs, ${kind}, $${budget} each`;
    }

    return {
      use(value, of, about) {
        [index, world, info] = [value, of, about];
        setups = index.setups.map((s) => s.id);
        f = null;                           // laid out anew by `show`
        Race.choices($('field-kinds'), index.kinds, 'kind', Race.capital);
        Race.choices($('field-budgets'), index.budgets, 'budget', (b) => `$${b}`);
      },
      // `lanes`: the lanes of the race that was open, as [{setup, canvas, box}], each with a run of `task`.
      show(k, b, steps, task, lanes) {
        [kind, budget, open] = [k, b, true];
        const at = [index.kinds.indexOf(k), index.budgets.indexOf(b), index.levels.indexOf(steps)];
        from = lanes.map((lane) => ({
          ...lane,
          run: index.runs.findIndex((r) => index.setups[r[0]].id === lane.setup && at.every((x, i) => r[i + 1] === x) && r[4] === task),
        })).filter((lane) => lane.run >= 0);
        clock = END;                        // until the move begins
        landed = new Set(from.map((lane) => lane.run));
        fill();
        const column = f.xs[1] - f.xs[0];   // by whole columns, so that no level is cut at the marks
        plot.scrollLeft = Math.round((f.xs[at[2]] - (plot.clientWidth + edge()) / 2) / column) * column;
        if (from.length && !calm.matches) {
          flight = make('canvas', { id: 'flight' });
          flight.setAttribute('aria-hidden', 'true');
          document.body.append(flight);
        }
        run(from.length ? 0 : FILL[0]);
        if (flight) drawFlight();
        canvas.focus({ preventScroll: true });
      },
      hide() { stop(); open = false; },
      state: () => ({
        kind, budget, settled: clock >= END, lights: f.lights.length, watched: [...landed],
        selected: picked < 0 ? null : { i: picked, run: f.lights[picked].run, words: $('which-run').textContent },
        places: f.lights.map((l) => ({ ...l, y: l.y + axis })),      // on #sheet
        scores: f.scores.map((s) => s.text),
      }),
    };
  };
})();

if (typeof module !== 'undefined') module.exports = Race;
