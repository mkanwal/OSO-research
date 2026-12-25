# Race front end, stage 2 (the practice worlds): implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The race page can show, beside the recorded toy runs of stage 1, six practice worlds: simulated worlds in which we planted a pattern (for example "long conversations tire"), each with a few hundred newly recorded runs, each saying plainly that we set it up.

**Architecture:** A new command turns each world of `configs/practice-worlds.json` into an ordinary scored run folder, using the existing `run` and `score` code unchanged. The exporter takes several run folders and writes one page with several **sets** of data (the stage 1 set plus one per world). The page gains a chooser for the set, a short card per world (what is different, what we set it up to show, the honesty note), and shows what we set up beside what the scoring found.

**Tech Stack:** As stage 1: Python 3 (`orchbench/`, pytest), a static page in `viewer/` (plain JavaScript classic scripts on the global `Race`, Canvas, no framework, no build step; `viewer/package.json` marks CommonJS), `node --test viewer/test/*.test.js`, Playwright for `viewer/test/browser.js`, `numbers.js`, `mid.js` (pre-installed: `require('playwright')`, `chromium.launch()` with no options; never install anything).

**Spec:** `specs/race-front-end.md` (section 8 stage 2; sections 2, 5.3, 5.4, 5.5, 6 bind as in stage 1; section 11 lists what stage 1 left). How stage 1 is built: `specs/design.md`, `specs/race-front-end-plan.md` ("The data contract"), `specs/style.md`.

## Global Constraints

- Everything of ours lives in `orchestration-bench/`. Nothing outside it changes. Work from that folder.
- No real models, no model money, no network at run time except the fonts link. No pull request. Publish nothing (the PM does). Push only via `bash scripts/backup-branch.sh race-front-end` (exactly this one word; the PM pushes the working branch).
- **The scoring and the harness do not change:** no edits to `orchbench/score.py`, `report.py`, `run.py`, `setups.py`, `sim.py`, `toy.py`, `practice.py`, or to `configs/practice-worlds.json`. Stage 2 reads them.
- Every number on screen is a recorded run or copied from the scoring output; nothing is recomputed in the page beyond counting runs. Every text about a world comes from the data files the exporter writes, never from words written into the page's code.
- **Honesty:** every view carries the badge `Simulated agents`. No label says a setup "is better", "wins" or "beats" another; only text copied from `scores.json` verdicts may. What we planted in a world is always worded as our setup, with "should" (the templates in Task 2), never as a finding. Every world shows, exactly: `We set this world up to produce this pattern. It shows what the benchmark can see, not how real agents behave.` A world that was changed after a first look says so: under the words `Changed after a first look:` it shows the change in plain words (`changed` in the data contract), and beneath it the note of `configs/practice-worlds.json` word for word under `As recorded in the settings:`. The plain world's note covers every world but `long conversations tire`.
- Outcome words, exactly: `Finished`, `Handed in a wrong answer`, `Out of money`. Setup labels, exactly: `Single agent`, `Manager + workers`, `Three separate tries`, `Manager + cheap workers`, and new in stage 2: `Single agent, clears its memory` (setup id `single_clears_memory`). Any other setup id a world has gets a label in Task 2, in the same plain style, listed in the task's report.
- World names on screen, exactly (from the config's keys, first letter capital): `Plain`, `Long conversations tire`, `Agents get stuck`, `Shared blind spots`, `Hard to choose`, `Slips add up`. The stage 1 set is named `Practice run`.
- The look is `specs/style.md` (Night circuit): tokens `--bg:#070b16; --line:#243049; --ink:#e8eefc; --dim:#7d8aa8; --bad:#ff5c5c; --t1:#5ad1ff; --t2:#ffb347; --t3:#ff6fae; --t4:#a78bfa`; a fifth setup in one view, if any world has one, needs a fifth colour validated with the `dataviz` validator (`--mode dark --surface "#070b16" --pairs all`) and reported, not picked by eye. Text contrast at least 4.5:1, touch targets at least 44 px, visible focus, `prefers-reduced-motion`, two layouts (phone under 900 px, big screen), the page never scrolls sideways.
- Commit at each meaningful step and at least every 30 minutes, with explicit paths, never `git add -A`. End every commit message with the attribution lines your own session gives you. Never wait 4 minutes or more in one step (start long runs in the background and check on them). No model names in code, pages, records or commit subjects. Plain words on screen, no dashes used as punctuation.
- All stage 1 checks keep passing: `python3 -m pytest -q -m "not slow" tests/test_viewer.py -p no:cacheprovider`; `node --test viewer/test/*.test.js`; `node viewer/test/browser.js build/viewer`; `node viewer/test/numbers.js …`; `node viewer/test/mid.js …`.

## Review Focus

1. **A world's pattern read as a finding.** A viewer lands in "Long conversations tire", sees the manager finish and the single agent fail, and takes it as a result about managers. Expected: the world's card and the all-runs view say we set it up, before or beside the first thing that could be read as a result. Test: Task 3 and 4 browser checks that the note is visible without scrolling on the big screen and within the first screen and a half on the phone.
2. **Texts drifting from the config.** A world's description says what the settings do not do (for example "agents forget" where the setting is a loss of skill with conversation length). Expected: each sentence of `configs/world-notes.json` can be pointed to a field of `orchbench/sim.py` `Profile` or of the world's settings. Test: Task 2's report lists, per sentence, the field it rests on; the reviewer checks it against `sim.py`.
3. **A set with one kind and one budget, or with four or five setups.** Stage 1's page assumed two kinds, two budgets and four setups. Expected: controls with a single choice show it as text, not as a dead button; lanes and rows work for 3, 4 and 5 setups. Test: Task 3 and 4 browser checks on every set.
4. **Changing set mid-race.** Expected: the race stops, the new set loads, nothing of the old set stays on screen (captions, lights, scores, the "from the race you watched" ring). Test: Task 3 browser check.
5. **A world whose runs are large.** "Slips add up" has a budget of $20.00, so runs may hold many calls. Expected: the export reports each set's size; a single data file over 1 MB is reported, not hidden; the page stays responsive at 40 steps. Test: Task 2 prints sizes; Task 6 measures a frame's script time on that world.
6. **A run that was redone.** (Left from stage 1.) Expected: one index row per run, for its last attempt, matching the timeline kept. Test: Task 2 with a hand-made folder.

## File structure

| File | Responsibility | Task |
|---|---|---|
| `orchbench/worlds.py` (new), `orchbench/__main__.py` | worlds → experiment files → scored run folders; command `worlds` | 1 |
| `tests/test_worlds.py` (new) | its tests | 1 |
| `configs/world-notes.json` (new) | per world: what is different, in plain words | 2 |
| `orchbench/viewer.py`, `tests/test_viewer.py` | export of several sets; `data/sets.js`; redone runs | 2 |
| `viewer/js/core.js`, `app.js`, `index.html`, `style.css`, `viewer/test/browser.js` | the chooser, loading a set, the world's card, labels | 3 |
| `viewer/js/field.js`, `app.js`, `viewer/test/*` | all runs in a world: what we set up beside what the scoring says | 4 |
| `viewer/*` | phone gaps left by stage 1 | 5 |
| `viewer/test/numbers.js`, `mid.js`, `specs/design.md`, `docs/race/*.png` | checks on every set, records, pictures | 6 |

## The data contract for sets (Task 2 produces it; Tasks 3 to 6 consume it)

- `build/viewer/data/sets.js` calls `Race.put('sets', SETS)`. `SETS` is a list, the stage 1 set first, then the worlds in the config's order:
  `{id, name, world: null | {about: [sentence, …], planted: [sentence, …], changed: [sentence, …] | null, note: text | null, beside: [sentence, …] | null}}`.
  `id` is `practice` or `world-<slug>` (slug: the world's name in lower case with hyphens). `about` are the sentences of `configs/world-notes.json`; `planted` are built from the world's `expect` by the templates in Task 2; `note` is the config's `note`, word for word, or null. `changed` (added by the PM after Task 1) is that note in plain words, from `configs/world-notes.json`, for every world a note bears on: the plain world's note says its change of skill was made "here and in all worlds but `long conversations tire`", so the worlds with no note of their own carry that change too. The page shows `changed` under the words `Changed after a first look:` and the recorded `note` beneath it under `As recorded in the settings:`.
- Each set's own files are under `build/viewer/data/<id>/`: `index.js` and `race-<kind>-<budget>-<steps>.js`, with the INDEX, SHARD and TIMELINE shapes of stage 1 unchanged, registered under keys that carry the set's id so two sets never collide.
- A set's INDEX `setups` lists that set's setups in the order to show them: `single`, `manager`, `best_of_3` first where present, then the others in the config's order.

As built in Task 2:

| File in `build/viewer/data/` | Key in `Race.put` | Holds |
|---|---|---|
| `sets.js` | `sets` | SETS |
| `<id>/index.js` | `<id>\|index`, for example `practice\|index` | INDEX |
| `<id>/race-<kind>-<budget>-<steps>.js` | `<id>\|<kind>\|<budget>\|<steps>`, for example `world-plain\|loose\|0.40\|13` | SHARD |

- Inside an INDEX nothing carries the set's id: the keys of `races` are still `<kind>|<budget>|<steps>` and those of `scores` `<kind>|<budget>`. To load a race, put `<id>|` before its key in `races`.
- The files of stage 1's layout (`data/index.js`, `data/race-*.js`) are gone; an export removes any that are left, and the files of sets it is not given.
- The order of SETS does not depend on the order of the folders given. The worlds come in the order of `configs/world-notes.json`, which a test holds equal to the config's.
- One change inside a set: INDEX `setups` is now in showing order, so in `practice` it reads `single`, `manager`, `best_of_3`, `manager_cheap_workers`. The setup numbers in `runs` follow it.
- INDEX `scores["<kind>|<budget>"].setups[id]` has one more key, `ceiling`, for a best-of setup only: the checker's pick among its tries, `{wins, runs, half: {steps, lo, hi, state, middle} | null}`, copied from `scores.json` as the setup's own `wins`, `runs` and `half` are. It is a ceiling, not a competitor. `scores.json` holds no `runs` of its own for it: they are the setup's. Other setups lack the key, and so does a best-of setup whose tries stop at the first success (its ceiling is not measured).
- INDEX `runs` holds one row per run. A run done again after being void has the row of its last attempt, the one whose TIMELINE is kept.
- `races` lists tasks that `single`, `manager` and `best_of_3` all ran. A setup beyond those may lack a listed task.
- `changed` is null only for a world with no change after a first look; today all six have it. `note` is null for three worlds.
- SETS `world.beside` (added after the final review): the sentences of the optional key `beside` in `configs/world-notes.json`, word for word, or null for a world without it. They explain a pattern a viewer sees that follows from our settings and is not in `planted`. The page shows them under the fixed words `Also follows from our settings:`, after the fixed honesty sentence, on the card, in the block `What we set up` and in the table's caption.
- INDEX `marks` (added after the final review): true if a check that an agent can see ever called a single step wrong in the set's logs. False in Hard to choose, whose checks call every step `ok` and tell only whether the whole answer passes. State 2 of a step (`ok`, but wrong) then says no more than that no check marked it, and the page words it so.
- SETS `world.pairs` is aligned one to one with `planted` (same length and order): `{a: {setup, ceiling}, b: {setup, ceiling}, relation, compared}`. `setup` is one of the set's setup ids, `ceiling` is true where the side is that setup's checker's pick, and `relation` is the string from `expect`, unchanged. `compared` (added after the final review) is whether `scores.json` holds a contrast of the two; a checker's pick is in none.
- A pair whose `relation` is `> on short tasks` has one more key, `short`: `{steps, a: {wins, runs}, b: {wins, runs}}`. `steps` are the set's first three task lengths, ascending (three, as `practice.expected` compares them). `runs` is the number of that setup's rows in INDEX `runs` at those lengths, `wins` how many of them finished. The rows do not hold the checker's pick, so the export fails for such a pair with a `ceiling` side. It also fails for a set with more than one kind or budget, whose counts would be pooled. Other pairs lack the key.

---

### Task 1: The worlds as recorded run folders

**Files:** Create `orchbench/worlds.py`, `tests/test_worlds.py`; modify `orchbench/__main__.py`.

**Interfaces:**
- Consumes: `configs/practice-worlds.json` (`base` merged with each entry of `worlds`: `domain`, `budget_usd`, `prices`, `seed`, `profile`, `settings`, `setups`, `expect`, `note`), `orchbench.run.run_experiment(path, jobs)`, `orchbench.score.score_experiment(folder)`, `orchbench.report.write(folder, scores)`, the loose toy ladder `ladders/toy-loose.json` (its rungs 3, 4, 6, 9, 13, 19, 28, 40), `configs/practice-toy.json` as the model of an experiment file.
- Produces: `python3 -m orchbench worlds [--only <slug>] [--jobs N] [--min-runs N] [--extra-runs N]` and `worlds.record(only=None, jobs=1, min_runs=5, extra_runs=40) -> list[Path]`. For each world it writes an experiment file under `build/worlds/` (name `world-<slug>`, purpose `ranking`, the world's one budget, the loose ladder with the world's `domain`, the world's settings and setups, baselines `single` and `best_of_3`, a profiles file giving **every** model of the price sheet the world's merged profile, as `practice.play_all` does), runs it, scores it, writes its report, and writes `runs/world-<slug>/world.json`: `{"id": "world-<slug>", "name": "<Name>", "note": <text or null>, "expect": [...], "profile": {merged}, "changed": {the world's own profile entries}, "budget_usd": "...", "domain": "..."}`. Returns the run folders.

- [ ] **Step 1: Failing tests** in `tests/test_worlds.py` (use `--min-runs 1 --extra-runs 0` sizes and a temporary runs folder, as `tests/test_viewer.py` does for its folders):
  - `test_every_world_becomes_an_experiment`: six experiment files; each has the world's budget as its only budget, the world's setups (for `long conversations tire` including `single_clears_memory`, and `single` with `fresh_after` null), `reveal` hidden, and a profiles file in which every model has the merged profile (for `agents get stuck`: `stuck == 0.15`, `skill == 3.4`).
  - `test_a_world_is_recorded_scored_and_described`: for `plain` at the tiny size, `runs/world-plain/` holds `results.jsonl`, `scores.json`, `report.md`, logs, and `world.json` with `name == "Plain"`, the note copied, `expect` copied.
  - `test_recording_twice_gives_the_same_results`: two recordings of one world into two folders give equal `results.jsonl` apart from fields that hold clock time of the machine, if any (name them).
  - `test_only_names_a_world_and_an_unknown_name_fails_plainly`.
- [ ] **Step 2:** Run them: fail (no module).
- [ ] **Step 3:** Implement. Reuse the harness; do not copy its logic. Where a world of the practice run and an experiment folder cannot be made the same (the practice run draws a fresh task per run and can use any number of steps; an experiment uses the ladder's tasks), keep the world's profile, setups, budget, settings, domain and prices exactly and say in the report what differs.
- [ ] **Step 4:** Tests pass. Then record all six for real in the background: `python3 -m orchbench worlds --jobs 4`, checking on it with quick commands. Report per world: runs, wall time, folder size, and the half-the-time task lengths of `scores.json` beside the world's `expect`, saying plainly where the planted pattern does or does not show at this number of runs (it need not: a few hundred runs are far fewer than the practice run used).
- [ ] **Step 5: Commit** `git add orchbench/worlds.py orchbench/__main__.py tests/test_worlds.py` — "Worlds: each practice world as a recorded run folder". (`runs/` and `build/` are not in git.)

### Task 2: Several sets in one page's data

**Files:** Create `configs/world-notes.json`; modify `orchbench/viewer.py`, `orchbench/__main__.py`, `tests/test_viewer.py`.

**Interfaces:**
- Consumes: Task 1's run folders and `world.json`; stage 1's `export`.
- Produces: `python3 -m orchbench viewer <folder> [<folder> …] --out build/viewer` and `export(folders, out, page=…) -> dict` (a single `Path` still accepted). Output as "The data contract for sets". A folder without `world.json` is the set `practice`, named `Practice run`. The returned dict and the printed line give runs, files and bytes per set and in all, and name any data file over 1 MB.
- `configs/world-notes.json`: `{"<world name as in the config>": {"about": ["…", "…"]}}`: for each of the six worlds two or three plain sentences on what is different in this world, each resting on a named field of `Profile` in `orchbench/sim.py` or of the world's settings or setups. Written for a reader who has never seen the code; no field names, no numbers that are not in the config. Example of the register (check it against the code before using it): `Here an agent gets worse the longer its conversation grows.`
- `planted` sentences, built in the exporter from `expect` (`[a, relation, b]`, labels from the page's label table, the baseline curve `best_of_3 (checker's pick)` worded as `the checker's pick among the three tries`):
  - `">"`: `We set this up so that {A} should finish longer tasks than {B}.`
  - `"not above"`: `We set this up so that {A} should not finish longer tasks than {B}.`
  - `"close to"`: `We set this up so that {A} and {B} should finish tasks of about the same length.`
  - `"> on short tasks"`: `We set this up so that {A} should finish more of the short tasks than {B}.`
  - any other relation: the export fails, naming it.
  Names inside a sentence are lower case except at its start (`the manager with workers`, `the single agent`, `the three separate tries`, `the single agent that clears its memory`): give the exporter this small table.

- [ ] **Step 1: Failing tests** in `tests/test_viewer.py`:
  - `test_two_folders_become_two_sets` (ids, names, order, each set's files in its own folder, keys do not collide, stage 1's shapes unchanged inside a set).
  - `test_a_world_carries_its_card` (`about` from the notes file, `planted` from `expect` by the templates, `note` copied or null; a world missing from the notes file fails the export, naming it).
  - `test_an_unknown_relation_fails`.
  - `test_setups_come_in_showing_order` (`single`, `manager`, `best_of_3`, then the rest).
  - `test_a_redone_run_has_one_row_for_its_last_attempt` (hand-made folder with a `.r2` attempt: one index row, equal to the kept timeline's outcome and money).
  - `test_one_folder_still_exports` and `test_old_set_folders_are_cleared` (a set folder left from an earlier export of a set no longer given is removed; nothing else in `--out` is).
- [ ] **Step 2 to 4:** Run (fail), implement, run (pass). Then the real export of `runs/practice-toy` and the six world folders; report sizes per set.
- [ ] **Step 5:** Write the exact keys and any change of shape into "The data contract for sets" above. The page (Task 3) is not yet changed, so `build/viewer` will not load until Task 3: say so in the report, and keep `node --test viewer/test/*.test.js` and pytest passing.
- [ ] **Step 6: Commit** `git add configs/world-notes.json orchbench/viewer.py orchbench/__main__.py tests/test_viewer.py specs/race-front-end-stage2-plan.md` — "Viewer: several sets of runs in one page's data".

### Task 3: Choosing a world, and the race in it

**Files:** Modify `viewer/index.html`, `viewer/style.css`, `viewer/js/core.js`, `viewer/js/app.js` (and `state.js`, `draw.js`, `captions.js` only where a set with other setups needs it), `viewer/test/browser.js`, unit tests.

**Interfaces:**
- Consumes: the data contract for sets.
- Produces: `Race.app.set(id)` (returns a promise that settles when the set is shown), `Race.app.state().set` (the id), and the label table extended with the new setup labels.

- [ ] **Step 1: Failing browser checks** (both sizes, on the real export):
  - a control labelled `World` lists `Practice run` and the six worlds in order; each choice is at least 44 px; it works by keyboard.
  - choosing a world: the race stops and the world's first race loads; the header's line names the world; nothing of the old set stays (captions, counts, lights).
  - the world's card (amended by the PM after Task 2: the texts are longer than a phone card should show at once) always shows: the world's name; the first `about` sentence; the `planted` sentences; the fixed sentence `We set this world up to produce this pattern. It shows what the benchmark can see, not how real agents behave.`; and, where `changed` is not null, the words `Changed after a first look:` with the first `changed` sentence. A button `More about this world` (a real button with `aria-expanded`) opens the rest: the other `about` sentences, the other `changed` sentences and, where `note` is not null, `As recorded in the settings:` with the note word for word. On the big screen the always-shown part is visible without scrolling when a world is chosen; on the phone it starts within the first screen and a half. The card can be closed and opened again (`About this world`, a real button with `aria-expanded`); it opens by itself the first time a world is chosen.
  - a set with one kind or one budget shows that value as text with its label, not as a button.
  - lanes: the three shown first are `single`, `manager`, `best_of_3` where present; every other setup of the set can be chosen in a lane; `Single agent, clears its memory` is drawn and coloured as a setup of its own.
  - every set: play to the end with no console error; the badge and its note are present.
  - `Practice run` behaves as in stage 1 (all earlier checks still pass, against the new data layout).
- [ ] **Step 2 to 4:** Run (fail), implement, run (pass). Look at it: screenshots at 390×844 and 1200×800 of a world just chosen, mid-race and at the end; fix what is visibly wrong.
- [ ] **Step 5: Commit** `git add viewer` — "Viewer: choose a world and watch a race in it".

### Task 4: All runs in a world

**Files:** Modify `viewer/js/field.js`, `viewer/js/app.js`, `viewer/index.html`, `viewer/style.css`, tests.

- [ ] **Step 1: Failing checks:**
  - in a world, all runs shows rows for that set's setups (3, 4 or 5), the set's one kind and budget as text, and the heading names the world.
  - a block `What we set up`, with the `planted` sentences and the fixed honesty sentence, stands beside (big screen) or directly above (phone) `What the scoring says`, so the two can be compared; the table alternative carries both.
  - (ruled by the PM after Task 1) the scoring compares only a team with the two baselines, so some planted sentences have no verdict in `scores.json` (a baseline against a baseline, the checker's pick against the tries' own pick). For those, `What the scoring says` shows no verdict; under the planted sentence stand the two setups' score texts as the score block gives them and, exactly: `The scoring makes no comparison of these two.` No verdict is ever worded by the page.
  - (ruled by the PM after Task 2) the score block shows, under a best-of setup's own score, its `ceiling` as a second line: `With the checker's pick: {score text}` (same rules for the middle and for `below 3` / `above 40`), and one line in the block's heading area, exactly: `The checker's pick is a ceiling: the best the tries could have done had they picked perfectly.` It is not a row of lights and not a competitor.
  - `Practice run` has no `What we set up` block.
  - picking a light and `Watch this run` opens that run in the same world; `Back to the race` returns to the same world.
  - unit: `Race.fieldLayout` with 3 and with 5 setups (no overlap, all runs placed).
- [ ] **Step 2 to 4:** Run (fail), implement, run (pass); screenshots of two worlds at both sizes, read them.
- [ ] **Step 5: Commit** `git add viewer` — "Viewer: all runs in a world, with what we set up beside what the scoring says".

### Task 5: Small screens, and what the reviews of Tasks 3 and 4 carried forward

**Files:** Modify `viewer/*`.

- [ ] **Step 1: Failing browser checks:**
  - **A planted pattern about short tasks** (ruled by the PM after Task 4). For a pair with `short` in the data (`pairs[i].short = {steps, a: {wins, runs}, b: {wins, runs}}`), the block `What we set up` shows under that sentence, in place of the two task-length score texts: `On tasks of {steps, as "3, 4 and 6"} steps: {A's label} finished {wins} of {runs}, {B's label} finished {wins} of {runs}.` and then `The scoring makes no comparison of these two.` The labels are the on-screen setup labels; the numbers come from the data.
  - **What was changed, in all runs too** (ruled by the PM after Task 4's review). In a world whose `changed` is not null, the block `What we set up` shows, after the fixed honesty sentence, `Changed after a first look:` and the first `changed` sentence, exactly as the world's card does. (In "Long conversations tire" that sentence says the expected order confirms nothing; it must stand in the same view as the scoring's verdicts.)
  - **Reading order.** In all runs, a screen reader meets the fixed honesty sentence and the block `What we set up` before any score or light, on both screens (in the document's order, or by `aria` means that a test can check; an element removed with `display: none` does not count).
  - **The card is announced.** When a world is chosen with the keyboard and its card opens by itself, focus moves to the card's name (`tabindex="-1"`), so a screen reader reads the card.
  - **A first index that fails to load** shows its message and no empty labels or inert controls; choosing another set recovers. **A race file arriving after a switch of set** is ignored (a check for each: both behaviours exist or nearly, neither is tested).
  - **No old lane names under a new world's name** while the next set's index loads.
  - **The bar with `Watch this run`** never covers a score on the first screen in `Practice run` at 1200×800.
  - **A pair naming the checker's pick of a setup that has no `ceiling`** shows `no score`, never `null`.
  - at 360×640 and at 900×700 the page does not scroll sideways (`document.documentElement.scrollWidth <= innerWidth`), in the race and in all runs, on `Practice run` and one world, with the web fonts replaced by the fallback fonts as well.
  - at 390×664 the buttons `What the marks mean` and `About this world` can be reached without scrolling past the play bar (for example in the header or the controls row that is on screen).
  - the key can be opened from a full screen lane on the phone.
  - at 1200×690 and at 900×690 the key and the world's card do not need scrolling inside their panels, or scroll with a visible cue; at 900×690 the tries' names do not touch their maps.
  - on the phone, in all runs, a viewer can tell that scores past the first screen's width exist (a visible cue that the plot scrolls sideways), in a world with four setups.
- [ ] **Step 2 to 4:** Run (fail), implement, run (pass); screenshots at those sizes, read them.
- [ ] **Step 5: Commit** `git add viewer`, in two or three commits by theme — "Viewer: what we set up, complete in all runs", "Viewer: small phones and short screens".

### Task 6: Checks on every set, records, pictures

**Files:** Modify `viewer/test/numbers.js`, `viewer/test/mid.js`, `viewer/test/browser.js`, `specs/design.md`; add `docs/race/world-wide.png`, `docs/race/world-phone.png`, `docs/race/world-field-wide.png`.

- [ ] **Step 1:** `numbers.js` and `mid.js` take the built page and one or more run folders (`node viewer/test/numbers.js build/viewer runs/practice-toy runs/world-plain …`), choose each folder's set on the page by its id, and check it as they check stage 1's set, with the expected side still worked out only from the run folder. Add: the world's card texts against `configs/practice-worlds.json`, `configs/world-notes.json` and the templates (re-implemented in the script). Each must fail on a broken copy (show it for one changed number in a world and one changed card sentence).
- [ ] **Step 2:** Run both on all seven sets in the background (they may take several minutes per set: run sets in parallel processes where the machine allows, never waiting 4 minutes in one step). 0 mismatches, or each mismatch explained as the page's or the script's fault and fixed at its cause.
- [ ] **Step 3:** Accessibility of what stage 2 added: contrast of every new text (the canvas text check covers the worlds), focus order through `World`, the card and the key, the lanes' spoken text in a world, reduced motion on choosing a world.
- [ ] **Step 4:** Script time per frame at 40 steps in the largest world, at 4 times CPU slowdown, on the phone size; report it.
- [ ] **Step 5:** `specs/design.md`: the chooser, the card, the block `What we set up`, the fixed words, what the number checks now cover per set and what they still do not, known weak points. Pictures as named above, at `deviceScaleFactor: 2`, read them.
- [ ] **Step 6: Commit** `git add viewer specs/design.md docs/race` — "Viewer: the worlds checked against their run folders, records, pictures".
