// The page's one global, the data files it loads, and small helpers. Every other script adds to `Race`.
var Race = globalThis.Race || (globalThis.Race = {});

(() => {
  const data = new Map();         // key -> what a data file handed over
  const loading = new Map();      // key -> the promise of a file on its way

  Race.put = (key, value) => data.set(key, value);
  Race.get = (key) => data.get(key);

  // "index" -> data/index.js; "loose|0.50|13" -> data/race-loose-0.50-13.js
  const file = (key) => (key === 'index' ? 'data/index.js' : `data/race-${key.split('|').join('-')}.js`);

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
