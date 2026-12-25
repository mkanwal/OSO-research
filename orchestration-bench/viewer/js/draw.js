// Draws one lane on a canvas: the map as a circuit, agents as moving lights, money as a burning fuse.
//   Race.laneLayout(kind, nodes, w, h)      where the copies of the map, the traces and the fuses go
//   Race.effects(timeline, t, rate, after)  what has just happened at time t, and how long ago
//   Race.drawLane(ctx, box, nodes, layout, state, team)
// Every light stands for something in the log. All motion follows the playback time, so a paused race is still.
(() => {
  const INK = '#e8eefc', DIM = '#7d8aa8', LINE = '#243049', BG = '#070b16', BAD = '#ff5c5c', WHITE = '#ffffff';
  const TAU = Math.PI * 2;
  const RIGHT = 1, LOOKS_RIGHT = 2, WRONG = 3, BROKEN = 4;
  const FLIGHT = 0.42;                                     // share of a call spent travelling to its step
  const LIT_FOR = 0.9, WRONG_FOR = 0.75, BREAK_FOR = 1.3;  // seconds of playback that an event stays visible
  const PULSE_FOR = 1.1, REST_FOR = 0.45, WARN_FOR = 2.5, SURGE_FOR = 1.5;

  const ease = (x) => (x < 0.5 ? 4 * x * x * x : 1 - (2 - 2 * x) ** 3 / 2);
  const between = (a, b, k) => ({ x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k });
  const far = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);

  // ---- paths: lists of points, walked by a share of their length

  function measured(points) {
    const at = [0];
    for (let i = 1; i < points.length; i++) at.push(at[i - 1] + far(points[i - 1], points[i]));
    return { points, at, length: at[at.length - 1] };
  }

  // The points of a path between two shares of its length.
  function stretch(path, from, to) {
    const a = from * path.length, b = to * path.length, out = [];
    for (let i = 1; i < path.points.length; i++) {
      const s = path.at[i - 1], e = path.at[i], span = e - s || 1;
      if (e < a || s > b) continue;
      if (!out.length) out.push(between(path.points[i - 1], path.points[i], Math.max(0, (a - s) / span)));
      out.push(between(path.points[i - 1], path.points[i], Math.min(1, (b - s) / span)));
    }
    return out.length ? out : [path.points[0]];
  }

  const along = (path, share) => stretch(path, share, share)[0];

  // A light hop between two places that no trace joins.
  function hop(a, b) {
    const reach = far(a, b), lift = Math.min(26, reach * 0.18);
    const bend = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 - lift };
    const points = [];
    for (let i = 0; i <= 14; i++) points.push(between(between(a, bend, i / 14), between(bend, b, i / 14), i / 14));
    return measured(points);
  }

  // How close a trace comes to steps it does not join.
  function clearance(points, others) {
    let near = 12;
    for (let i = 1; i < points.length; i++) {
      const a = points[i - 1], b = points[i], dx = b.x - a.x, dy = b.y - a.y, size = dx * dx + dy * dy;
      if (!size) continue;
      for (const o of others) {
        const k = Race.clamp(((o.x - a.x) * dx + (o.y - a.y) * dy) / size, 0, 1);
        near = Math.min(near, Math.hypot(a.x + k * dx - o.x, a.y + k * dy - o.y));
      }
    }
    return near;
  }

  // A trace like on a circuit board: level, then a slant, then level, set where it passes other steps best.
  // Between rows it runs through the gap and comes back in from the left. It stays between `top` and `bottom`.
  function route(a, b, others, top, bottom) {
    const tries = [];
    const dx = b.x - a.x, dy = b.y - a.y;
    if (dx > 2) {
      const slant = Math.min(Math.abs(dy), dx * 0.8), free = dx - slant;
      for (const k of [0.5, 0.75, 0.25, 0.95, 0.05]) {
        tries.push([a, { x: a.x + free * k, y: a.y }, { x: a.x + free * k + slant, y: b.y }, b]);
      }
      if (Math.abs(dy) < 1) {                               // a link that skips steps on one line goes around them
        for (const off of [9, -9, 14, -14]) {
          if (a.y + off < top || a.y + off > bottom) continue;
          const s = Math.min(Math.abs(off), dx / 3);
          tries.push([a, { x: a.x + s, y: a.y + off }, { x: b.x - s, y: b.y + off }, b]);
        }
      }
    } else {
      const down = Math.sign(dy) || 1, bevel = Math.min(4, Math.abs(dy) / 4);
      for (const k of [0.5, 0.35, 0.65, 0.2, 0.8]) {
        const gap = a.y + dy * k, r = a.x + 9, l = b.x - 9;
        tries.push([a, { x: r - bevel, y: a.y }, { x: r, y: a.y + down * bevel }, { x: r, y: gap - down * bevel },
          { x: r - bevel, y: gap }, { x: l + bevel, y: gap }, { x: l, y: gap + down * bevel },
          { x: l, y: b.y - down * bevel }, { x: l + bevel, y: b.y }, b]);
      }
    }
    let best = tries[0], most = -1;
    for (const t of tries) {
      const c = clearance(t, others);
      if (c > most + 0.5) [best, most] = [t, c];
    }
    return measured(best);
  }

  // ---- layout of a lane

  Race.laneLayout = (kind, nodes, w, h) => {
    const index = new Map(nodes.map(([name], i) => [name, i]));
    const edges = nodes.flatMap(([, deps], b) => deps.map((d) => [index.get(d), b]));
    const copy = (x, y, cw, ch, fuse, label, thin) => {
      const map = Race.layoutMap(nodes, cw, ch);
      const points = map.points.map((p) => ({ x: x + p.x, y: y + p.y }));
      return {
        x, y, w: cw, h: ch, points, fuse, label,
        r: Race.clamp(map.minGap * 0.26, 2.6, thin ? 4.4 : 6),
        traces: edges.map(([a, b]) => {
          const others = points.filter((_, i) => i !== a && i !== b);
          return { a, b, path: route(points[a], points[b], others, y + 2, y + ch - 2) };
        }),
      };
    };
    if (kind === 'best_of') {
      if (w >= 620) {                                       // side by side, each fuse as long as its share of the money
        const gap = 28, cw = (w - 2 * gap) / 3;
        return { copies: [0, 1, 2].map((i) => {
          const x = i * (cw + gap);
          return copy(x - 3, 18, cw + 6, h - 34, { x, y: h - 7, w: cw }, { x, y: 7 }, true);
        }) };
      }
      const each = h / 3;                                   // one above another, with room for words beside the short fuse
      return { copies: [0, 1, 2].map((i) => {
        const y = i * each;
        return copy(-3, y, w + 6, each - 15, { x: 0, y: y + each - 9, w: w * 0.317 }, { x: w * 0.317 + 12, y: y + each - 9 }, true);
      }) };
    }
    const side = kind === 'manager' ? 58 : 0;               // the manager sits beside the map
    return {
      home: side ? { x: 21, y: (h - 20) / 2 - 6 } : null,
      copies: [copy(side - 3, 0, w - side + 6, h - 16, { x: 0, y: h - 7, w }, null, false)],
    };
  };

  // ---- what has just happened

  // `rate` is seconds of playback for one simulated second; `after` is playback time since the race ended.
  Race.effects = (timeline, t, rate, after = 0) => {
    const fx = { lit: [], wrong: [], broke: [], rest: [], pulses: [], warned: null, ended: null, tries: [] };
    if (!timeline) return fx;
    const age = (when) => (t - when) * rate + after;
    const last = new Map();                                 // agent -> its latest call that has ended, and its step
    const busy = new Set();
    const tried = timeline.fuses.map(() => ({ until: 0, refused: false }));
    for (const e of timeline.ev) {
      if (e[0] === 'c') {
        const agent = timeline.agents[e[3]];
        if (timeline.fuses.length > 1 && agent.try !== null) {
          tried[agent.try].until = Math.max(tried[agent.try].until, e[2]);
          tried[agent.try].refused = false;
        }
      }
      if (e[0] === 'r' && timeline.fuses.length > 1 && e[3] !== null) {
        const own = timeline.agents[e[2]].try;
        if (own !== null) tried[own].refused = true;
      }
      if (e[1] > t) continue;
      if (e[0] === 'c') {
        const [, , until, i, , targets] = e;
        const at = targets.length ? targets[0] : last.get(i)?.at ?? null;
        if (until > t) { busy.add(i); continue; }
        last.set(i, { at, until });
        if (timeline.agents[i].role === 'manager' && !targets.length && age(until) < PULSE_FOR) fx.pulses.push(age(until));
      } else if (e[0] === 'k') {
        const [, when, , scope, final, ok, changed] = e;
        if (final && !ok && age(when) < BREAK_FOR) fx.broke.push({ scope, age: age(when) });
        for (const [node, to] of changed) {
          if (to === WRONG && !final && age(when) < WRONG_FOR) fx.wrong.push({ scope, node, age: age(when) });
          if ((to === RIGHT || to === LOOKS_RIGHT) && age(when) < LIT_FOR) fx.lit.push({ scope, node, age: age(when) });
        }
      } else if (e[3] !== null && t < timeline.wall && age(e[1]) < WARN_FOR) {
        fx.warned = { try: timeline.agents[e[2]].try };
      }
    }
    // An agent whose call has just ended waits at its step while its work is checked.
    for (const [i, { at, until }] of last) {
      const { role, try: own } = timeline.agents[i];
      if (!busy.has(i) && at !== null && age(until) < REST_FOR) fx.rest.push({ i, role, try: own, at, age: age(until) });
    }
    fx.tries = tried.map((x) => ({ ended: t >= x.until, refused: x.refused }));
    if (t >= timeline.wall) fx.ended = age(timeline.wall);
    return fx;
  };

  // ---- brushes

  const sprites = new Map();
  function sprite(colour) {
    if (!sprites.has(colour)) {
      const c = document.createElement('canvas');
      c.width = c.height = 128;
      const g = c.getContext('2d');
      const light = g.createRadialGradient(64, 64, 0, 64, 64, 64);
      light.addColorStop(0, colour);
      light.addColorStop(0.18, `${colour}b0`);
      light.addColorStop(0.45, `${colour}38`);
      light.addColorStop(1, `${colour}00`);
      g.fillStyle = light;
      g.fillRect(0, 0, 128, 128);
      sprites.set(colour, c);
    }
    return sprites.get(colour);
  }

  function glow(ctx, { x, y }, r, colour, alpha) {
    if (alpha <= 0) return;
    const keep = ctx.globalAlpha;
    ctx.globalAlpha = keep * Math.min(1, alpha);
    ctx.drawImage(sprite(colour), x - r, y - r, 2 * r, 2 * r);
    ctx.globalAlpha = keep;
  }

  function line(ctx, points, colour, width, alpha = 1) {
    if (alpha <= 0) return;
    const keep = ctx.globalAlpha;
    ctx.globalAlpha = keep * alpha;
    ctx.strokeStyle = colour;
    ctx.lineWidth = width;
    ctx.beginPath();
    points.forEach((p, i) => (i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)));
    ctx.stroke();
    ctx.globalAlpha = keep;
  }

  function live(ctx, points, colour, alpha, width = 1.7) {    // a line with a glow around it
    line(ctx, points, colour, width * 5.5, alpha * 0.1);
    line(ctx, points, colour, width * 2.8, alpha * 0.2);
    const mode = ctx.globalCompositeOperation;             // the core is laid flat, so crossing lines keep their colour
    ctx.globalCompositeOperation = 'source-over';
    line(ctx, points, colour, width, alpha);
    ctx.globalCompositeOperation = mode;
  }

  function dot(ctx, { x, y }, r, colour, alpha = 1) {
    const keep = ctx.globalAlpha;
    ctx.globalAlpha = keep * alpha;
    ctx.fillStyle = colour;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, TAU);
    ctx.fill();
    ctx.globalAlpha = keep;
  }

  function ring(ctx, { x, y }, r, colour, width, alpha = 1, share = 1) {
    if (r <= 0 || share <= 0 || alpha <= 0) return;
    const keep = ctx.globalAlpha;
    ctx.globalAlpha = keep * alpha;
    ctx.strokeStyle = colour;
    ctx.lineWidth = width;
    ctx.beginPath();
    ctx.arc(x, y, r, -Math.PI / 2, -Math.PI / 2 + TAU * share);
    ctx.stroke();
    ctx.globalAlpha = keep;
  }

  function cross(ctx, { x, y }, r, alpha = 1) {
    for (const [colour, width] of [[BG, 5], [BAD, 2]]) {
      line(ctx, [{ x: x - r, y: y - r }, { x: x + r, y: y + r }], colour, width, alpha);
      line(ctx, [{ x: x + r, y: y - r }, { x: x - r, y: y + r }], colour, width, alpha);
    }
  }

  const add = (ctx, draw) => {
    ctx.globalCompositeOperation = 'lighter';
    draw();
    ctx.globalCompositeOperation = 'source-over';
  };

  // ---- parts of a lane

  const lit = (s) => s === RIGHT || s === LOOKS_RIGHT;

  function drawMap(ctx, copy, steps, last, colour, fx, scope) {
    const { points, traces, r } = copy;
    for (const { a, b, path } of traces) if (!(lit(steps[a]) && lit(steps[b]))) line(ctx, path.points, LINE, 1.3);
    points.forEach((p, i) => {
      if (lit(steps[i])) return;
      dot(ctx, p, r + 1.5, BG);
      ring(ctx, p, r, DIM, 1.2, 0.8);
    });
    add(ctx, () => {
      for (const { a, b, path } of traces) if (lit(steps[a]) && lit(steps[b])) live(ctx, path.points, colour, 0.85);
      points.forEach((p, i) => { if (lit(steps[i])) glow(ctx, p, r * 4, colour, 0.75); });
    });
    points.forEach((p, i) => {
      if (lit(steps[i])) dot(ctx, p, r, colour);
      if (i === last) ring(ctx, p, r + 3.4, lit(steps[i]) ? colour : DIM, 1, 0.8);         // the whole answer
      if (steps[i] === LOOKS_RIGHT) ring(ctx, p, r + (i === last ? 6 : 3), BAD, 1.5);
      if (steps[i] === BROKEN) cross(ctx, p, r + 0.5);
    });
    add(ctx, () => {
      for (const { scope: s, node, age } of fx.lit) {
        if (s !== scope || !lit(steps[node])) continue;
        const k = age / LIT_FOR, p = points[node];
        glow(ctx, p, r * (4 + 5 * k), WHITE, 0.8 * (1 - k) ** 2);
        if (fx.motion) ring(ctx, p, r + 22 * (1 - (1 - k) ** 3), colour, 1.6, 1 - k);
      }
    });
    for (const { scope: s, age } of fx.broke) {
      if (s !== scope || !fx.motion) continue;
      add(ctx, () => points.forEach((p, i) => { if (steps[i] === BROKEN) glow(ctx, p, r * 8, BAD, (1 - age / BREAK_FOR) ** 2); }));
    }
  }

  // A wrong answer caught by a check: a red flash with a cross, above the agent that is already trying again.
  function drawCaught(ctx, copy, steps, fx, scope) {
    for (const { scope: s, node, age } of fx.wrong) {
      if (s !== scope || steps[node] !== WRONG) continue;
      const fade = fx.motion ? 1 - (age / WRONG_FOR) ** 3 : 1;
      add(ctx, () => glow(ctx, copy.points[node], copy.r * 8, BAD, fade));
      cross(ctx, copy.points[node], copy.r + 2, fade);
    }
  }

  // The finish: one sweep of light through the finished circuit.
  function surge(ctx, copy, colour, age) {
    const k = age / SURGE_FOR, front = copy.x - 80 + (copy.w + 160) * k;
    add(ctx, () => copy.points.forEach((p) => {
      const near = Math.max(0, 1 - Math.abs(p.x - front) / 80);
      glow(ctx, p, copy.r * 8, colour, near);
      glow(ctx, p, copy.r * 4, WHITE, near * 0.8);
    }));
  }

  function traceTo(copy, from, to) {
    return copy.traces.find((x) => x.a === from && x.b === to)?.path ?? hop(copy.points[from], copy.points[to]);
  }

  function light(ctx, at, r, colour, alpha, phase) {        // an agent
    const breath = 1 + 0.16 * Math.sin(phase * 7);
    add(ctx, () => {
      glow(ctx, at, r * 7 * breath, colour, 0.75 * alpha);
      glow(ctx, at, r * 3, WHITE, 0.8 * alpha);
    });
    dot(ctx, at, Math.max(2.4, r * 0.62), WHITE, alpha);
  }

  function drawAgent(ctx, copy, home, steps, agent, colour, fx) {
    const { points, traces } = copy, r = Math.max(3.4, copy.r);
    const phase = fx.motion ? fx.phase + agent.i * 0.9 : 0;
    const to = agent.to ?? agent.from;
    if (to === null || agent.role === 'manager') return;    // at home, drawn there
    const start = agent.from !== null ? points[agent.from] : home;
    const flies = start && (agent.from === null || agent.from !== to);
    const flown = flies ? Math.min(1, agent.p / FLIGHT) : 1;
    const work = flies ? Math.max(0, (agent.p - FLIGHT) / (1 - FLIGHT)) : agent.p;
    if (flown < 1) {
      const path = agent.from === null ? hop(home, points[to]) : traceTo(copy, agent.from, to);
      const k = ease(flown), tail = Math.max(0, k - 0.4 * Math.sin(Math.PI * flown));
      add(ctx, () => {
        for (let i = 0; i < 6; i++) {
          const a = tail + ((k - tail) * i) / 6, b = tail + ((k - tail) * (i + 1)) / 6;
          line(ctx, stretch(path, a, b), colour, 1 + i * 0.55, ((i + 1) / 6) ** 1.6);
        }
      });
      light(ctx, along(path, k), r, colour, 1, phase);
      return;
    }
    // The traces from the steps it builds on charge up as the call runs, and a ring closes around the step.
    add(ctx, () => {
      for (const x of traces) if (x.b === to && lit(steps[x.a]) && !lit(steps[to])) live(ctx, stretch(x.path, 0, work), colour, 0.7, 1.4);
    });
    ring(ctx, points[to], r + 5, colour, 1.6, 0.95, work);
    light(ctx, points[to], r, colour, Math.min(1, 0.35 + agent.p * 6), phase);
  }

  function drawManager(ctx, home, agents, colour, fx) {
    const call = agents.find((a) => a.role === 'manager');
    for (const age of fx.pulses) {
      if (!fx.motion) break;
      const k = age / PULSE_FOR;
      add(ctx, () => { for (const lag of [0, 14, 28]) ring(ctx, home, 10 + 74 * (1 - (1 - k) ** 2) - lag, colour, 1.6, (1 - k) * 0.8); });
    }
    ring(ctx, home, 11, call ? colour : DIM, 1.2, 0.9);
    if (call) {
      ring(ctx, home, 15, colour, 1.8, 1, call.p);
      light(ctx, home, 5.2, colour, 1, fx.motion ? fx.phase : 0);
    } else dot(ctx, home, 4, colour, 0.75);
    ctx.fillStyle = DIM;
    ctx.font = '500 12px "Chakra Petch", ui-sans-serif, system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('manager', home.x + 2, home.y + 31);
  }

  const chance = (n) => { const x = Math.sin(n * 127.1) * 43758.5453; return x - Math.floor(x); };

  function drawFuse(ctx, fuse, share, burning, flicker, colour, fx, seed) {
    const { x, y, w } = fuse, end = { x: x + w * share, y };
    ctx.setLineDash([1.5, 5]);
    line(ctx, [{ x: x + w * share, y }, { x: x + w, y }], DIM, 1.4, 0.55);                  // what has burnt away
    ctx.setLineDash([]);
    if (share <= 0.002) return;
    const beat = Math.floor(fx.phase * 16);
    const dip = flicker ? (fx.motion ? 0.25 + 0.6 * (beat % 2) : 0.55) : 1;
    add(ctx, () => live(ctx, [{ x, y }, end], colour, dip, 2.6));
    if (fx.ended !== null) return;
    add(ctx, () => {
      glow(ctx, end, burning ? 17 : 9, colour, 0.9 * dip);
      glow(ctx, end, burning ? 9 : 5, WHITE, dip);
      if (!burning || !fx.motion) return;
      for (let i = 0; i < 9; i++) {                         // sparks thrown while a call is being paid for
        // each spark flies off, slows, drops a little and fades
        const life = fx.phase * (1.6 + chance(i + seed)) + i / 7, n = Math.floor(life) * 7 + i + seed * 100, k = life % 1;
        const turn = (chance(n) - 0.5) * 2.6 - 0.25, out = (7 + 16 * chance(n + 0.5)) * (1 - (1 - k) ** 2);
        const tip = { x: end.x + Math.cos(turn) * out, y: end.y + Math.sin(turn) * out + 7 * k * k };
        glow(ctx, tip, 3.6, i % 2 ? colour : WHITE, 1.6 * (1 - k));
      }
    });
  }

  function words(ctx, label, i, state, fx) {
    const { ended, refused } = fx.tries[i] || {};
    const handed = state.over && state.picked.includes(i);
    const checkers = state.over && state.checker === i && !state.picked.includes(i);
    const note = handed ? 'handed in' : checkers ? "the checker's pick" : ended && refused ? 'out of money' : '';
    ctx.textAlign = 'left';
    ctx.font = '500 12px "Chakra Petch", ui-sans-serif, system-ui, sans-serif';
    ctx.fillStyle = handed || checkers ? INK : DIM;
    ctx.fillText(note ? `Try ${i + 1}, ${note}` : `Try ${i + 1}`, label.x, label.y + 4);
  }

  // ---- the lane

  // `layout` is from Race.laneLayout; `state` is from Race.stateAt, with `fuses` (dollars) and `fx` added.
  Race.drawLane = (ctx, box, nodes, layout, state, team) => {
    const fx = state.fx;
    ctx.save();
    ctx.translate(box.x, box.y);
    ctx.lineCap = ctx.lineJoin = 'round';
    ctx.textBaseline = 'alphabetic';
    const settled = fx.ended === null ? 0 : fx.motion ? Math.min(1, fx.ended / 0.8) : 1;    // the lane dims as it ends
    layout.copies.forEach((copy, i) => {
      if (state.missing) {
        ctx.globalAlpha = 0.4;
        drawMap(ctx, copy, state.steps[0], nodes.length - 1, team, fx, i);
        ctx.globalAlpha = 1;
        return;
      }
      const several = layout.copies.length > 1;
      const mine = several ? state.agents.filter((a) => a.try === i) : state.agents;
      const resting = fx.rest.filter((a) => !several || a.try === i);
      const picked = several && state.picked.includes(i);
      let bright = 1 - settled * (picked ? 0 : several ? 0.62 : state.outcome === 0 ? 0.25 : 0.45);
      if (several && !state.over && fx.tries[i].ended) bright = 0.5;
      ctx.globalAlpha = bright;
      drawMap(ctx, copy, state.steps[i], nodes.length - 1, team, fx, i);
      if (state.outcome === 0 && (!several || picked) && fx.motion && fx.ended < SURGE_FOR) surge(ctx, copy, team, fx.ended);
      if (layout.home) drawManager(ctx, layout.home, state.agents, team, fx);
      for (const a of resting) {
        const at = copy.points[a.at];
        light(ctx, at, Math.max(3.4, copy.r), team, 1 - a.age / REST_FOR, 0);
      }
      for (const a of mine) drawAgent(ctx, copy, layout.home, state.steps[i], a, team, fx);
      drawCaught(ctx, copy, state.steps[i], fx, i);
      const share = Math.max(0, 1 - state.spent[i] / state.fuses[i]);
      drawFuse(ctx, copy.fuse, share, mine.length > 0, state.flicker[i], team, fx, i);
      ctx.globalAlpha = 1;
      if (copy.label) words(ctx, copy.label, i, state, fx);
      if (several && state.over && state.checker === i && !picked) {
        ctx.setLineDash([5, 4]);
        ctx.strokeStyle = INK;
        ctx.lineWidth = 1.2;
        ctx.strokeRect(copy.x - 4, copy.y, copy.w + 8, copy.h - 1);
        ctx.setLineDash([]);
      }
    });
    ctx.restore();
  };
})();

if (typeof module !== 'undefined') module.exports = Race;
