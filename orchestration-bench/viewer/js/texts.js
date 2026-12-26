// What an agent handed in for a step: which text stood at a moment, how its state is said, and the panel `What it wrote`.
//   Race.texts.at(list, t)                  the version that stands at time t, of one step's [[t, key], ...]
//   Race.texts.words, .mark                 the state of a step: its words, and its mark on the map
//   Race.texts.current, .firstTry, .hit     the step and the try to open on, and the step under a tap
//   Race.texts.panel(page)                  the panel: open, close, show, state
// Only the runs on real tasks have texts. The data files name them (specs/design.md, "Texts"), and nothing here changes one.
(() => {
  const REACH = 22;                         // px around the middle of a step that a tap may land
  // On the phone, px: the play bar; the panel at its full height, and the least that it can do with; the map of one try.
  const BAR = 56, FULL = 500, LEAST = 420, MAP = 50;
  const SETTLED = 250;                      // ms after the viewer's last move until what the panel shows is said
  // What the key says of each state (Race.marks in draw.js). It has one line for a step that any check caught; of one
  // text it is known which check that was. A state that a check gave stands even where the map still shows a dim ring.
  const MARKS = ['Dim ring', "Disc in the team's colour", 'Disc with a thin red ring', 'Dim ring', 'Red cross on a step', "Half disc in the team's colour"];
  const WORDS = { 1: 'a step that is right', 3: 'wrong, caught by a check', 4: 'wrong, caught by the final check' };

  const mark = (state) => Race.marks.find((m) => m.name === MARKS[state]);

  // `marked` is false in a set whose checks mark no single step: there a wrong step has passed nothing.
  const words = (state, marked) => WORDS[state] ?? (marked ? mark(state).words : mark(state).unmarked ?? mark(state).words);

  // `count` is how many there have been so far, this one included; a text that comes back counts again.
  function at(list, t) {
    const count = list.filter(([when]) => when <= t).length;
    return count ? { key: list[count - 1][1], count } : null;
  }

  // The step the agents of a try are at, the first of them if there are several; between calls the one handed in last;
  // at the end of the run the last step. `lists` are those of the try, `state` is from Race.stateAt.
  function current(lists, state, t, scope) {
    if (state.over) return lists.length - 1;
    const on = state.agents.filter((a) => a.try === null || a.try === scope).map((a) => a.to ?? a.from).filter((step) => step !== null);
    if (on.length) return Math.min(...on);
    const since = lists.map((list) => list.findLast(([when]) => when <= t)?.[0] ?? -1), last = Math.max(...since);
    return last < 0 ? 0 : since.lastIndexOf(last);
  }

  // The try the lane sets apart at its end: the one handed in, or the one it outlines.
  const firstTry = (state) => state.picked[0] ?? state.checker ?? 0;

  // The step nearest to a place on a lane's map, or null. `layout` is from Race.laneLayout.
  function hit(layout, x, y) {
    let found = null, least = REACH;
    layout?.copies.forEach((copy, scope) => copy.points.forEach((p, step) => {
      const far = Math.hypot(p.x - x, p.y - y);
      if (far <= least) [found, least] = [{ scope, step }, far];
    }));
    return found;
  }

  // What stands in the place of the text. That nothing was handed in is known without the file of the texts.
  const stands = (version, loaded, failed) => (!version ? 'none' : loaded ? 'text' : failed ? 'failed' : 'loading');

  // What is said where nothing was handed in: `over` is whether the run has ended.
  const nothing = (over) => (over ? 'Nothing was handed in for this step.' : 'Nothing handed in for this step yet.');

  // The heading of the first prompt, by whose it was: the timeline names the agent that was asked it.
  const askedOf = ({ agents, asker }) => `What ${agents[asker]?.role === 'manager' ? 'the manager' : 'this agent'} was first asked`;

  const numbered = (version) => (version ? `Version ${version.count}` : '');

  // The panel is a region beside the race, not a dialog: the race goes on, and its controls stay in reach.
  // `page.look(lane)` -> what the lane shows now {name, team, timeline, state, t, marks, made, file}, or null without texts;
  // `page.enter(lane)` makes room for the panel and returns what undoes that; `page.placed(lane, room)` is told how high the
  // strip over the panel is on the phone, for the lane's map; `page.changed(lane)` that another step is shown there, or none.
  function panel({ look, enter, placed, changed, phone }) {
    const $ = (id) => document.getElementById(`wrote${id && `-${id}`}`);
    const root = $('');
    let lane = null, setup = '', step = 0, scope = 0;       // what is shown; lane is null while the panel is closed
    let leave = null, broken = '', drawn = '', telling = 0;              // broken: the texts file that did not load

    const set = (el, text) => { if (el.textContent !== text) el.textContent = text; };

    // Shows or hides a part. The keyboard does not get lost with it.
    function part(el, on) {
      if (el.hidden === !on) return;
      const had = !on && el.contains(document.activeElement);
      el.hidden = !on;
      if (had) $('title').focus({ preventScroll: true });
    }

    function sample(state, team) {
      const scale = Math.min(3, devicePixelRatio || 1), now = `${state} ${team} ${scale}`;
      if (now === drawn) return;
      drawn = now;
      Race.drawMark($('mark'), mark(state), [team, team, team], 32, 32, scale);
    }

    // `again`: asked for with "Try again", which has the keyboard once more if it fails, unless the reader went on meanwhile.
    async function load(file, again = false) {
      broken = '';
      show();
      try { await Race.load(file); } catch { broken = file; }
      show();
      if (again && lane && !$('failed').hidden && document.activeElement === $('title')) $('again').focus({ preventScroll: true });
    }

    // Brings the panel in step with the race. Called with every frame, so it touches only what has changed.
    function show() {
      if (!lane) return;
      const seen = look(lane);
      if (!seen) { close(); return; }
      const { timeline, state, t, file } = seen, tries = timeline.texts.length;
      if (lane.setup !== setup) {           // another setup came into the lane
        setup = lane.setup;
        scope = tries > 1 ? firstTry(state) : 0;
        rewind();
      }
      const steps = timeline.texts[scope].length, version = at(timeline.texts[scope][step], t), all = Race.get(file), shows = stands(version, !!all, broken === file);
      set($('who'), seen.name);
      $('who').style.color = seen.team;
      set($('made'), seen.made);
      part($('tries'), tries > 1);
      if ($('tries').children.length !== tries) {
        Race.choices($('tries'), timeline.texts.map((_, i) => i), 'try', (i) => `Try ${i + 1} of ${tries}`);
      }
      Race.press($('tries'), scope);
      set($('step'), `Step ${step + 1} of ${steps}`);
      $('earlier').setAttribute('aria-disabled', String(step === 0));
      $('later').setAttribute('aria-disabled', String(step === steps - 1));
      set($('none'), nothing(state.over));
      part($('none'), shows === 'none');
      part($('about'), shows === 'text' || shows === 'loading');
      const is = state.steps[scope][step];
      set($('version'), numbered(version));
      set($('state'), version ? Race.capital(words(is, seen.marks)) : '');
      if (version) sample(is, seen.team);
      set($('text'), (version && all?.[version.key]) ?? '');
      part($('text'), shows === 'text');
      part($('loading'), shows === 'loading');
      part($('failed'), shows === 'failed');
      set($('asked'), askedOf(timeline));
      part($('first'), timeline.asked !== null && !!all);
      set($('prompt'), all?.[timeline.asked] ?? '');
    }

    // Says in words what the viewer has just brought up: the step, and how it stands. Once they have come to rest, and only
    // what is not said yet. The race itself, as it goes on, says nothing here.
    function tell() {
      clearTimeout(telling);
      telling = setTimeout(() => {
        const shown = (...ids) => ids.map($).filter((el) => el.textContent && el.checkVisibility()).map((el) => el.textContent.replace(/\.$/, ''));
        const tried = $('tries').querySelector('[aria-pressed="true"]');
        if (lane) set($('told'), `${[...(tried?.checkVisibility() ? [tried.textContent] : []), ...shown('step', 'none', 'version', 'state')].join('. ')}.`);
      }, SETTLED);
    }

    function rewind() {                     // another text is read from its start
      $('text').scrollTo(0, 0);
    }

    function unfold(on) {
      $('asked').setAttribute('aria-expanded', String(on));
      $('prompt').hidden = !on;
      root.classList.toggle('unfolded', on);
      place();
      // where the panel is too low for all of it, the prompt with its button comes right under the header, which stays
      if (on) root.scrollTop += $('first').getBoundingClientRect().top - root.querySelector('header').getBoundingClientRect().bottom;
    }

    // On the phone the panel stands on the play bar and leaves the top bar in view, and over it a strip for the lane: what is
    // left over its own full height, or else the height of one map where the panel can spare that.
    function place() {
      if (!lane) return;
      root.style.setProperty('--head', `${root.querySelector('header').offsetHeight}px`);
      if (!phone.matches) return;
      const top = Math.ceil(document.getElementById('top').getBoundingClientRect().bottom), high = innerHeight - BAR - top;
      const room = root.classList.contains('unfolded') ? 0 : high - FULL >= MAP ? high - FULL : high - LEAST >= MAP ? MAP : 0;
      root.style.setProperty('--top', `${top + room}px`);
      placed(lane, room);
    }

    // `spot` is a step of the map, {scope, step}; without one the panel opens where the lane now is.
    function open(where, spot) {
      const seen = look(where);
      if (!seen) return;
      let opened = false;
      if (lane !== where) {
        close();
        leave = enter(where);
        lane = where;
        setup = lane.setup;
        lane.wrote.setAttribute('aria-expanded', 'true');
        root.hidden = false;
        root.scrollTop = 0;
        opened = true;
      }
      const { timeline, state, t, file } = look(lane);
      scope = spot?.scope ?? (timeline.texts.length > 1 ? firstTry(state) : 0);
      step = spot?.step ?? current(timeline.texts[scope], state, t, scope);
      rewind();
      $('prompt').scrollTo(0, 0);
      show();
      if (opened) unfold(false);
      changed(lane);
      tell();
      $('title').focus({ preventScroll: true });
      if (!Race.get(file)) load(file);
    }

    // `back`: the keyboard goes back to the lane's button. Returns whether the panel was open.
    function close(back = false) {
      if (!lane) return false;
      const was = lane;
      lane = null;
      root.hidden = true;
      for (const e of was.el.children) e.inert = false;
      was.wrote.setAttribute('aria-expanded', 'false');
      clearTimeout(telling);
      set($('told'), '');
      leave(back);
      changed(was);
      if (back) was.wrote.focus({ preventScroll: true });
      return true;
    }

    function go(by) {
      step = Race.clamp(step + by, 0, look(lane).timeline.texts[scope].length - 1);
      rewind();
      show();
      changed(lane);
      tell();
    }

    $('close').addEventListener('click', () => close(true));
    $('earlier').addEventListener('click', () => go(-1));
    $('later').addEventListener('click', () => go(1));
    $('asked').addEventListener('click', () => unfold($('prompt').hidden));
    $('again').addEventListener('click', () => load(look(lane).file, true));
    $('tries').addEventListener('click', (e) => {
      const b = e.target.closest('button');
      if (!b) return;
      scope = Number(b.value);
      go(0);
    });
    new ResizeObserver(place).observe(document.getElementById('top'));
    addEventListener('resize', place);

    return { open, close, show, tell, state: () => (lane ? { setup: lane.setup, scope, step } : null), on: (which) => which === lane };
  }

  Race.texts = { at, words, mark, current, firstTry, hit, stands, nothing, askedOf, numbered, panel };
})();

if (typeof module !== 'undefined') module.exports = Race;
