# The race, stage 1: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A static page that replays recorded runs of `runs/practice-toy` as a race of three setups, and zooms out to all runs with the scoring's own numbers.

**Architecture:** A Python export step turns a run folder into small data files. A plain JavaScript page (Canvas, no framework, no build tool) loads them with `<script>` tags, so it works from a local file and as a multi-file claude.ai page. Everything that decides what is shown (state at a time, map layout, captions, field layout) is a pure function tested with `node --test`; drawing and wiring sit on top and are tested in a browser with Playwright.

**Tech Stack:** Python 3.13 standard library (exporter, pytest); browser JavaScript as classic scripts on one global `Race`; Canvas 2D; Node 22 `node --test`; Playwright (pre-installed, `require('playwright')`, never install it).

**Spec:** `specs/race-front-end.md`. Read it first; this plan argues from it.

## Global Constraints

- Our files live only in `orchestration-bench/`; everything else in the repo is a colleague's: never change it. Run commands from `orchestration-bench/`.
- No real models, no model money, no network at run time except the fonts link. No pull request. Push only via `bash scripts/backup-branch.sh race-front-end` (the PM pushes the working branch).
- No model names in files, commits or pages, other than the simulated ones in the data (`sim-strong`, `sim-cheap`), which are never shown on screen.
- Commit at each task's end and at least every 30 minutes; every commit message ends with the two attribution lines the PM gives in the brief.
- Never wait 4 minutes or more in one step: background and poll. No `sleep` of 5 minutes or more.
- Every view carries the badge text `Simulated agents`. No caption or label says a setup "is better", "wins" or "beats" another; only text copied from `scores.json` verdicts may.
- Outcome words, exactly: `Finished`, `Handed in a wrong answer`, `Out of money`. Setup labels, exactly: `Single agent`, `Manager + workers`, `Three separate tries`, `Manager + cheap workers`.
- Look: Night circuit. Tokens (CSS custom properties in `viewer/style.css`): `--bg:#070b16; --line:#243049; --ink:#e8eefc; --dim:#7d8aa8; --bad:#ff5c5c; --t1:#5ad1ff; --t2:#ffb347; --t3:#ff6fae; --t4:#a78bfa`. Labels `'Chakra Petch'`; captions and longer text `'IBM Plex Sans'` at 15 px or more; numbers `font-variant-numeric: tabular-nums`. One dark theme: set `color-scheme: dark` and every colour explicitly.
- Wrong or stopped is never colour alone: a cross glyph goes with `--bad`.
- Phone layout at widths under 900 px, big-screen layout from 900 px. No sideways page scroll at 390 px. Touch targets at least 44 px. Visible keyboard focus.
- `prefers-reduced-motion: reduce`: the race opens paused, no pulsing or flicker; play still works.
- Money in the logs is in units of 1e-12 dollars: dollars = value / 1e12.

## Review Focus

1. **A setup did not run the chosen task** (180 runs are on tasks another setup skipped): its lane shows `This setup did not run this task` and the other lanes still play. Test in Task 3 (`state` with a missing timeline) and Task 4 (browser).
2. **A run with no calls, or refused at once:** the timeline is valid, the lane shows its outcome at t = 0, nothing throws. Test in Task 1 and Task 3.
3. **A 40-step task on a 390 px screen:** every step is drawn inside the lane, none overlap. Test in Task 3 (`layoutMap`).
4. **An ending other than the three** (void, wall limit): outcome code 3, shown with the log's own `status`/`stop` words. Test in Task 1 and Task 3.
5. **A score with no middle value, or off the ladder** (`fit` null, `state` `below`/`above`): the field prints `below 3`, `above 40` or no score, never `NaN`. Test in Task 6.
6. **A piece whose name is not a step's name:** not drawn, counted in `unplaced`. Test in Task 1.

---

## File structure

| File | Responsibility |
|---|---|
| `orchbench/viewer.py` | Export: one run's timeline, the index, the shards, copying the page |
| `orchbench/__main__.py` | Add the `viewer` command |
| `tests/test_viewer.py` | Exporter tests, on runs made with `tests/toy_run.py` |
| `viewer/index.html` | Page shell: fonts, controls, containers, script tags |
| `viewer/style.css` | Tokens and both layouts |
| `viewer/js/core.js` | `Race` namespace, `Race.put/get/load` for data, small helpers |
| `viewer/js/state.js` | `Race.stateAt`: what a lane shows at a time |
| `viewer/js/layout.js` | `Race.layoutMap`: where each step is drawn |
| `viewer/js/captions.js` | `Race.captions`: lines tied to events |
| `viewer/js/draw.js` | Canvas drawing of a lane |
| `viewer/js/field.js` | `Race.fieldLayout` and drawing of all runs |
| `viewer/js/app.js` | Controls, playback clock, switching views |
| `viewer/test/*.test.js` | `node --test` for the pure functions |
| `viewer/test/browser.js` | Playwright checks at 390 and 1,200 px |

Each `viewer/js/*.js` is a classic script that adds to `globalThis.Race` and ends with `if (typeof module !== 'undefined') module.exports = Race;` so Node tests can `require` it (requiring `core.js` first).

## The data contract (Tasks 1 and 2 produce it; Tasks 3 to 6 consume it)

`data/index.js` calls `Race.put("index", INDEX)`; `data/race-<kind>-<budget>-<steps>.js` calls `Race.put("<kind>|<budget>|<steps>", SHARD)` (for example `data/race-loose-0.50-13.js`, key `loose|0.50|13`).

```
INDEX = {
  name: "practice-toy", simulated: true,                       // simulated: experiment.json client.kind == "sim"
  setups: [{id, kind}],                                        // kind: "single" | "manager" | "best_of"; order as experiment.json
  levels: [3,4,6,9,13,19,28,40], kinds: ["loose","tight"], budgets: ["0.50","2.00"],
  runs: [[setup, kind, budget, level, task, outcome, standing, spent, wall]],   // first four are indexes into the lists above
  races: {"loose|0.50|13": [task, ...]},                       // tasks that every setup of kind single, manager (first one) and best_of ran
  scores: {"loose|0.50": {setups: {id: {wins: [..8], runs: [..8], half: {steps, lo, hi, state} | null}},
                          verdicts: {id: text}}}               // copied from scores.json cells
}
SHARD = { tasks: { "<task>": { nodes: [[name, [dep names]]], runs: { "<setup id>": TIMELINE } } } }
TIMELINE = {
  run, cap, spent, wall, outcome, status, stop, standing, unplaced,
  agents: [{id, role, try}],        // every agent or context named in the log; role "manager"|"worker"|"solver"|"picker"|"ctx"; try 0..k-1 or null
  fuses: [dollars],                 // [cap], or for best_of k times floor(cap * (1 - pick_reserve) / k)
  handed: [try], checker: try|null, // best_of only, else [] and null
  ev: [ ["c", t0, t1, agent, cost, [node, ...]],               // a call; nodes it was working towards
        ["k", t, agent, scope, final, ok, [[node, state], ...]], // a check; only steps whose state changed in that scope
        ["r", t, agent, left] ]                                  // a refused call
}
```

- `task` is the integer at the end of the task id (`toy-loose-013-0004` → 4). `node` is an index into `nodes`. Times are simulated seconds. `ev` is sorted by `t0` or `t`.
- `outcome`: 0 `status` finished; 1 failed with `stop` done; 2 failed with `stop` money; 3 anything else.
- Step `state`: 1 right (piece status `ok` and the piece is a key of `matched`); 2 looks right (status `ok`, not in `matched`); 3 wrong (any other status). A piece is placed on the step with the same name; others add 1 to `unplaced`.
- `scope`: the try index for best_of contexts under `root/try<N>` (N from 1, so scope N-1); 0 otherwise. A best_of check by `root` itself concerns the handed-in answer: it is written once for each try in `handed` (with that try as scope), or once with scope 0 and no step changes when `handed` is empty.
- Call targets: if the agent's path has a part `r<digits>-<name>` and `<name>` is a step, that step. Otherwise the steps whose piece is new or has a new hash in the same context's next `check` or `propose`, compared with that context's pieces before. Calls of kind `plan` or `pick`: none.
- As built in Task 1: every `agent` in `ev` is an index into `agents`. `left` in an `"r"` event is dollars, or null for a refusal that was not about money. A `final` check by a worker's own context (below a try or the root) is written with no step changes, since it judges an answer that was not handed in.
- `handed`: tries whose last `propose` pieces equal the pieces of `root`'s `propose`; `[]` if `root` proposed nothing. `checker`: the lowest try with a `final`-level check that is `ok`; null if none.

---

### Task 1: Timeline of one run

**Files:**
- Create: `orchbench/viewer.py`
- Test: `tests/test_viewer.py`

**Interfaces:**
- Consumes: `tests/toy_run.py` (`run(setup, task, folder=..., budget=...) -> (result, events)`, `task(steps, tight)`, `SINGLE`, `MANAGER`, `BEST`, `events`, `of`); a `Task` has `.nodes` (each with `.name`, `.deps`).
- Produces: `timeline(events: list[dict], nodes: list[tuple[str, list[str]]], setup_args: dict) -> dict` returning TIMELINE as above. `nodes_of(task) -> list[tuple[str, list[str]]]` accepting a `Task` or the task file's dict.

- [ ] **Step 1: Write the failing tests** in `tests/test_viewer.py`, each making a run in `tmp_path` with `toy_run.run`:

```python
def test_money_steps_and_outcome_match_the_log(tmp_path):        # for SINGLE, MANAGER and BEST (parametrize)
    t = task(6); result, log = run(setup, t, folder=tmp_path, budget="0.50")
    tl = viewer.timeline(log, viewer.nodes_of(t), setup)
    assert abs(sum(e[4] for e in tl["ev"] if e[0] == "c") - result.spent / 1e12) < 1e-9
    assert abs(tl["spent"] - result.spent / 1e12) < 1e-9 and tl["wall"] == result.wall_s
    assert tl["outcome"] == {("finished", "done"): 0, ("failed", "done"): 1, ("failed", "money"): 2}.get((result.status, result.stop), 3)
    assert tl["standing"] == result.steps_standing
    if setup is not BEST or tl["handed"]:                       # replaying the "k" events gives the same count
        assert right_at_end(tl, scope=(tl["handed"] or [0])[0]) == result.steps_standing

def test_events_are_sorted_and_only_changes_are_kept(tmp_path)   # t never decreases; no "k" delta repeats that scope's current state
def test_a_step_that_passes_visible_checks_but_is_wrong_is_state_2(tmp_path)  # scripted Client handing in a broken "looks-right" text
def test_worker_calls_point_at_the_step_in_their_name(tmp_path)  # MANAGER on task(6): a call by root/r1-n02/worker has targets [index of n02]
def test_tries_have_their_own_fuse_and_scope(tmp_path)           # BEST: fuses == [cap*0.95/3]*3 (floored as the harness does), scopes within {0,1,2}
def test_a_run_refused_at_once_is_still_a_timeline(tmp_path)     # budget "0.0001": ev has an "r", no "c"; outcome 2
def test_other_endings_are_outcome_3(tmp_path)                   # wall_limit_s tiny: outcome 3, status and stop copied
def test_a_piece_with_no_step_of_its_name_is_unplaced()          # hand-made events: pieces {"zz": [sha, "ok"]} -> unplaced == 1, no delta
```

- [ ] **Step 2: Run** `python3 -m pytest -q tests/test_viewer.py -p no:cacheprovider`. Expected: fails, `orchbench.viewer` missing.
- [ ] **Step 3: Implement** `nodes_of` and `timeline` in `orchbench/viewer.py`, by the contract above. Standard library only; style of `orchbench/report.py` (short functions, one docstring line each).
- [ ] **Step 4: Run the tests.** Expected: pass. Then check against real data: for 200 logs of `runs/practice-toy` (if the folder exists), the same three equalities hold against `results.jsonl`; print the count.
- [ ] **Step 5: Commit** `orchbench/viewer.py tests/test_viewer.py`: "Viewer: one run's timeline from its log".

### Task 2: Index, shards, the command

**Files:**
- Modify: `orchbench/viewer.py`, `orchbench/__main__.py`
- Test: `tests/test_viewer.py`

**Interfaces:**
- Consumes: `timeline`, `nodes_of`; a run folder (`experiment.json`, `results.jsonl`, `scores.json`, `logs/<run_id>.jsonl`); task files at `tasks/<ladder stem>/<task id>.json` (the ladder paths are in `experiment.json`; see `orchbench.store.task_path`, `load_task`).
- Produces: `export(folder: Path, out: Path, page: Path = HERE / "viewer") -> dict` writing `out/data/index.js`, `out/data/race-*.js`, and copying `page/index.html`, `page/style.css`, `page/js/*.js` into `out/` when `page` exists; returns `{"runs": n, "files": n, "bytes": n}`. Command: `python3 -m orchbench viewer FOLDER --out DIR`.

- [ ] **Step 1: Failing tests:** make a small experiment folder with the `bench` fixture pattern of `tests/test_together.py` (toy domain, three setups, 2 levels), score it (`score.score_experiment` writes `scores.json` through `report.write`), then:

```python
def test_export_writes_the_index_and_one_shard_per_cell_and_level(folder, tmp_path)  # file names as in the contract; each parses after stripping the Race.put( wrapper
def test_every_run_is_in_the_index_once(...)        # len(index["runs"]) == lines of results.jsonl; outcomes agree
def test_races_list_only_tasks_all_three_kinds_ran(...)  # delete one setup's log+result for one task before exporting: that task leaves "races", its other runs stay in the shard
def test_scores_are_copied_not_recomputed(...)      # wins, runs and half equal scores.json; a setup with fit None gives half None
def test_the_command_prints_what_it_wrote(capsys)   # main(["viewer", str(folder), "--out", str(out)]) == 0
```

- [ ] **Step 2: Run, expect failures.**
- [ ] **Step 3: Implement.** JSON with `separators=(",", ":")`; times rounded to 0.01, dollars to 6 places.
- [ ] **Step 4: Run tests; then** `python3 -m orchbench viewer runs/practice-toy --out build/viewer`. Expected: 1,840 runs, 33 data files, total under 30 MB and no file over 4 MB (if over, report the sizes; do not drop data silently).
- [ ] **Step 5: Commit:** "Viewer: export a run folder as data files".

### Task 3: What a lane shows, and where (pure JavaScript)

**Files:**
- Create: `viewer/js/core.js`, `viewer/js/state.js`, `viewer/js/layout.js`
- Test: `viewer/test/state.test.js`, `viewer/test/layout.test.js`, `viewer/test/fixture.js` (a small hand-written TIMELINE and nodes, plus one real task copied from `build/viewer/data` by a helper that reads the shard when it exists)

**Interfaces:**
- Consumes: the data contract.
- Produces:
  - `Race.put(key, value)`, `Race.get(key)`, `Race.load(key) -> Promise` (adds a `<script src="data/…">`; resolves from cache if present).
  - `Race.stateAt(timeline | null, nodeCount, t) -> { missing, steps: [Uint8Array per scope], right, agents: [{i, role, try, from, to, p}], spent: [per fuse], spentAll, flicker: [per fuse bool], picked: [try], checker, over, outcome, words }`.
    - `missing` true when the timeline is null. Step values 0 to 3 as the contract, and 4 = broken: at a `final` check that is not `ok`, every step in state 2 in the scopes it concerns becomes 4.
    - `right` = the most steps in state 1 in any scope while the race runs; once `over`, `timeline.standing`.
    - An agent is listed while one of its calls spans `t`; `to` = first target or null, `from` = that agent's previous target or null, `p` = share of the call elapsed. Money burns linearly across each call.
    - `flicker[f]` is true for `0.02 * timeline.wall` simulated seconds after an `"r"` event of an agent on that fuse.
    - `over` = `t >= wall`; `picked` and `checker` are empty/null until `over`. `words` = the lane's outcome sentence once over: `Finished in M:SS for $X.XX`, `Handed in a wrong answer: R of N steps right`, `Out of money at R of N steps`, or `Ended: <status>, <stop>`.
  - `Race.layoutMap(nodes, width, height) -> { points: [{x, y}], rows, minGap }`: left to right by depth (longest path from a step with no deps); a chain too long for `width` at 22 px spacing snakes onto further rows; every point inside `[8, width-8] × [8, height-8]`.
  - `Race.clock(wallMax) -> seconds`: playback length at 1× = clamp(20 + 0.5 * sqrt(wallMax), 30, 40).

- [ ] **Step 1: Failing tests** (`node --test viewer/test/*.test.js`):

```js
test('money never exceeds the fuse and ends at spent', …)        // sample 200 times across [0, wall]; sum(spent) at wall ≈ timeline.spent (1e-6)
test('right counts state 1 while running and is standing once over', …)
test('a looks-right step breaks at a failing final check', …)     // state 2 before, 4 after
test('agents appear only during their calls, at most 4 at once in the real task', …)
test('a null timeline is missing and does not throw', …)
test('a timeline with no calls is over at t = 0 with its outcome words', …)
test('outcome 3 uses the log words', …)                           // "Ended: void, crash"
test('layout: 3 to 40 steps, chain and wide, at 360 and 1100 px: inside the box, pairwise distance >= 14', …)
test('layout: a dependency is never drawn to the right of its dependant on the same row', …)
```

- [ ] **Step 2: Run, expect failures. Step 3: Implement. Step 4: Run, expect pass.**
- [ ] **Step 5: Commit:** "Viewer: lane state and map layout".

### Task 4: The race view

**Files:**
- Create: `viewer/index.html`, `viewer/style.css`, `viewer/js/draw.js`, `viewer/js/app.js`, `viewer/test/browser.js`

**Interfaces:**
- Consumes: Task 3's functions; `build/viewer/data` from Task 2.
- Produces: `Race.drawLane(ctx, box, nodes, layout, state, team)`; `Race.app` with `open(kind, budget, steps, task)`, `play()`, `pause()`, `seek(u)` (u in 0..1), `speed(x)`, `state()` returning `{view, kind, budget, steps, task, u, playing, lanes: [{setup, right, words, missing}]}` for tests. DOM hooks: `#race`, `.lane[data-setup]`, `#play`, `#timeline` (an `<input type="range">`), `#speed`, `#levels button[data-steps]`, `#kinds button[data-kind]`, `#budgets button[data-budget]`, `#another`, `#badge`, `#caption`, `#captions-toggle`, `#see-all`.

- [ ] **Step 1: Write `viewer/test/browser.js`** (run as `node viewer/test/browser.js build/viewer`; exits non-zero on the first failed check; prints one line per check). Checks at 390×844 and 1200×800:
  - the page loads with no console errors, `#badge` reads `Simulated agents`, three `.lane` exist, opening race is `loose`;
  - `scrollWidth <= innerWidth`;
  - after `Race.app.seek(1)`: each lane's `words` starts with one of the three outcome words or `Ended:`; lane `right` equals the run's `standing` in the index;
  - clicking `#levels button[data-steps="40"]` then `seek(0.5)`: still no errors, canvases not blank (some non-background pixel);
  - `#another` changes `task`; a lane whose setup lacks the task (reach one with `Race.app.open` on a task outside `index.races`) shows `This setup did not run this task` and a button `Show a task all three ran`, which opens the nearest task number in `index.races` for that kind, budget and level;
  - keyboard: Space toggles `playing`; arrow keys move `u`;
  - with `reducedMotion: 'reduce'`: `playing` is false at load.
- [ ] **Step 2: Run, expect failure (no page).**
- [ ] **Step 3: Build the page.** Lanes stacked as tracks in both layouts; big screen adds a side column (`#side`) for captions and outcomes; on the phone, tapping a lane opens it full screen (`.lane.focus`) with a close button. Drawing: lines and dim steps first; lit steps and agents with additive glow (`globalCompositeOperation = 'lighter'`); state 2 gets a thin `--bad` ring; state 3 flashes; state 4 shows a cross. Fuse: a line that shortens, with a spark at its end; three short fuses for the tries. The swap for the fourth setup is a `<select>` in each lane header. Canvases sized for `devicePixelRatio`.
- [ ] **Step 4: Run the browser checks, then look once** at a screenshot at each width (mid-race) and fix what is visibly wrong.
- [ ] **Step 5: Commit:** "Viewer: the race view".

### Task 5: Captions

**Files:**
- Create: `viewer/js/captions.js`; Modify: `viewer/js/app.js`, `viewer/index.html`
- Test: `viewer/test/captions.test.js`

**Interfaces:**
- Produces: `Race.captions(lanes, nodeCount) -> [{t, at, lane, key, text}]`, `lanes` = `[{setup, label, timeline}]`. A caption is a dated record of something that happened (amended 2026-12-25, twice, after the build and its review showed captions that were no longer true while on screen): `at` is the event's time, `t` the moment it is shown (`t >= at`); the page shows `Race.mmss(at)` as a small stamp before the sentence, which is in the past tense, and the caption stays until the next one. `{team}` is the setup label.

| key | event (`at`) | text |
|---|---|---|
| `plan` | the end of the manager's first call | `{team}: the manager read the task and split it into pieces.` |
| `parallel` | the first moment two or more workers are on different steps ({n} counted then) | `{team}: {n} workers were on different steps at once.` |
| `caught` | the first wrong answer in a lane that is followed by a call | `{team}: a check caught a wrong answer. It cost another call.` |
| `looks` | the first step in a lane set to state 2 | `{team}: an answer passed the checks the agent can see, but it was wrong. The agent could not tell.` |
| `money` | the last refusal for money, outcome 2 (as built; the same moment as the lane's end in every out-of-money run of practice-toy) | `{team}: ran out of money at {r} of {n} steps.` |
| `wrong` | the lane's end, outcome 1 | `{team}: handed in an answer. It failed the hidden check.` |
| `done` | the lane's end, outcome 0 | `{team}: finished in {m:ss} for ${x}.` |
| (pick) | appended after one space to the tries lane's ending caption; no separate caption | with a pick call: `The tries picked one of their answers to hand in.` (one try holds the handed-in answer) or `The tries picked an answer that {k} of them shared.` ({k} ≥ 2), each plus ` The checker would have picked another.` when `checker` is not null and not in `handed`; with no pick call and {k} ≥ 2: `{k} tries ended with the same answer, so there was nothing to pick.`; otherwise nothing |

  Placement: `plan`, `parallel`, `caught`, `looks` are shown between `at` and 8% of the race after `at`; endings between `at` and the end of the race. Captions are placed in time order, each at the earliest free moment at least 8% of the race from those already placed, else dropped. Priority (`money`, `wrong`, `done`, `plan`, `parallel`, `looks`, `caught`: how a team organises its work comes before its slips) only evicts: a caption that cannot be placed because a lower one blocks it replaces that one. Times are written by one helper, `Race.mmss(seconds)`, which rounds down, in the clock, the captions and the outcome sentences alike.

- [ ] **Step 1: Failing tests:** each key fires on a hand-made timeline that should trigger it and not on one that should not; no two captions closer than 8% of the wall; no text contains `better`, `wins` or `beats`; texts hold no `undefined` or `NaN`.
- [ ] **Step 2 to 4: Run, implement, run.** Wire: `#caption` shows the latest caption at or before the current time (`aria-live="polite"`); `#captions-toggle` hides it and is remembered in `localStorage` (guarded with try/catch); ticks on `#timeline` at caption times. Add to `browser.js`: after `seek(1)` `#caption` is not empty; after the toggle it is hidden.
- [ ] **Step 5: Commit:** "Viewer: captions".

### Task 6: All runs

**Files:**
- Create: `viewer/js/field.js`; Modify: `viewer/js/app.js`, `viewer/index.html`, `viewer/style.css`
- Test: `viewer/test/field.test.js`

**Interfaces:**
- Produces: `Race.fieldLayout(index, kind, budget, setups, width, height) -> { lights: [{x, y, run, setup, level, outcome}], lines: [{setup, points: [{x, y, share, n}]}], counts: [[n per level] per setup], scores: [{setup, text, lo, hi}] , verdicts: [text] }`; `Race.app.field()`, `Race.app.back()`, and tapping a light calls `Race.app.open(kind, budget, steps, task)`. `scores[i].text` is `half.steps` to one decimal with `lo`–`hi` when `state` is `on`; `below 3` / `above 40` otherwise; `no score` when `half` is null. Heading of the score block: `Task length finished half the time (steps)`. DOM: `#field`, `#back`, `#field canvas`, `#verdicts`.

- [ ] **Step 1: Failing tests:** one light per run of that kind, budget and shown setups; lights of one level and setup never overlap (distance ≥ 5) at 360 and 1100 px; `share` = wins/runs from `index.scores`; counts equal `runs`; score text for `on`, `below`, `above` and null; verdict texts are exact copies.
- [ ] **Step 2 to 4: Run, implement, run.** Drawing: finished = bright light; wrong answer = ember with a small cross; out of money = ember. Legend with the three words. The move from race to field: the three lanes shrink to their three lights (skipped under reduced motion). On the phone the field scrolls sideways inside its own container, level by level. Add to `browser.js`: `#see-all` shows `#field` with the badge; the number of lights equals the index count; clicking a light returns to `#race` with that task; `#back` returns.
- [ ] **Step 5: Commit:** "Viewer: all runs".

### Task 7: Finish, check, hand over

**Files:**
- Modify: `viewer/*`, `specs/style.md`, `specs/design.md`, `CLAUDE.md` (section 5 only), `docs/index.md`

- [ ] **Step 1:** The badge is shown when `index.simulated` is true (otherwise it reads `Recorded runs` and has no note). It opens a note: `Every agent here is simulated, with an ability we chose. Nothing on this page says which setup is better with real models.` Under a map whose run hid the steps: `Agents are not shown these steps.`
- [ ] **Step 2:** Accessibility pass: contrast of all text on `--bg` at least 4.5:1 (compute it in `browser.js` for `--ink`, `--dim`, the four team colours and `--bad`); focus rings; `aria-label`s on controls; canvases have a text alternative that states each lane's step count and outcome.
- [ ] **Step 3:** The team colours are validated and recorded in `specs/style.md` (done by the PM, 2026-12-25): apply its tokens, of which only `--t4` changes, from `#9be37a` to `#a78bfa`, everywhere it is used (CSS, any colour written in JavaScript, tests), and retake the four pictures in `docs/race/`.
- [ ] **Step 4:** Whole check, and record the commands in `CLAUDE.md` section 5: `python3 -m pytest -q -m "not slow" tests/test_viewer.py -p no:cacheprovider`; `node --test viewer/test/*.test.js`; `python3 -m orchbench viewer runs/practice-toy --out build/viewer && node viewer/test/browser.js build/viewer`. All pass. `git diff --stat 5772b59 -- .. ':!.'` is empty.
- [ ] **Step 5:** Number check for the Lead: for 30 runs picked across setups and levels, the lane's final `right`, outcome and dollars on screen equal `results.jsonl`; the field's shares equal `scores.json`. Write the result into `specs/design.md` with what was not checked.
- [ ] **Step 6: Commit:** "Viewer: honesty note, accessibility, records". The PM then sends the page to the client as a private claude.ai page (`build/viewer` as its files) and links it in `docs/index.md`.
