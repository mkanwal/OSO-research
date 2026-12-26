// The page's one global, the data files it loads, and small helpers. Every other script adds to `Race`.
var Race = globalThis.Race || (globalThis.Race = {});

(() => {
  const data = new Map();         // key -> what a data file handed over
  const loading = new Map();      // key -> the promise of a file on its way

  Race.put = (key, value) => data.set(key, value);
  Race.get = (key) => data.get(key);

  // "sets" -> data/sets.js; "practice|index" -> data/practice/index.js;
  // "practice|loose|0.50|13" -> data/practice/race-loose-0.50-13.js; "lean|texts|loose|0.50|3" -> data/lean/texts-loose-0.50-3.js
  const file = (key) => {
    const [set, ...rest] = key.split('|');
    if (!rest.length) return `data/${set}.js`;
    return `data/${set}/${rest.length === 3 ? 'race-' : ''}${rest.join('-')}.js`;
  };

  // A script tag, not fetch, so that the page also works from a local file.
  Race.load = (key) => {
    if (data.has(key)) return Promise.resolve(data.get(key));
    if (!loading.has(key)) {
      loading.set(key, new Promise((resolve, reject) => {
        const script = document.createElement('script');
        const fail = () => {
          loading.delete(key);
          script.remove();
          reject(new Error(`could not load ${file(key)}`));
        };
        script.src = file(key);
        script.onload = () => (data.has(key) ? resolve(data.get(key)) : fail());
        script.onerror = fail;
        document.head.append(script);
      }));
    }
    return loading.get(key);
  };

  // Fills a group of choices with a button for each value; a single value is no choice, and stands there as text.
  Race.choices = (group, values, attribute, label) => group.replaceChildren(...values.map((v) => {
    const e = document.createElement(values.length > 1 ? 'button' : 'span');
    e.textContent = label(v);
    if (values.length > 1) Object.assign(e, { type: 'button', value: String(v) }).dataset[attribute] = v;
    else e.className = 'only';
    return e;
  }));

  // Marks the choice in force.
  Race.press = (group, value) => {
    for (const b of group.querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.value === String(value)));
  };

  // The sets of runs under the headings of their groups, in the order of the data; a group without sets has no heading.
  Race.grouped = (sets) => [['runs', 'Recorded runs'], ['worlds', 'Practice worlds']]
    .map(([group, title]) => ({ title, sets: sets.filter((s) => s.group === group) })).filter((g) => g.sets.length);

  Race.capital = (word) => word.slice(0, 1).toUpperCase() + word.slice(1);

  Race.clamp = (x, low, high) => Math.min(high, Math.max(low, x));

  // A time as m:ss, rounded down: the one way the page writes a time. The slack is for a share of a run times its
  // length, which can fall a hair short of the second it stands for.
  Race.mmss = (seconds) => {
    const s = Math.floor(seconds + 1e-6);
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
  };

  // Seconds a race takes to play at 1x, from the wall time of its longest run.
  Race.clock = (wallMax) => Race.clamp(20 + 0.5 * Math.sqrt(wallMax), 30, 40);
})();

if (typeof module !== 'undefined') module.exports = Race;
