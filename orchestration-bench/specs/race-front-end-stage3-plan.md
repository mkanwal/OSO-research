# Race front end, stage 3 (coding and Lean runs): implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The race page can show, beside the toy practice run and the six practice worlds, the recorded practice runs on real coding tasks and real Lean proofs (3 to 9 steps), and on a tap it shows the piece of code or proof an agent handed in for a step.

**Architecture:** The exporter (`orchbench/viewer.py`) takes four more run folders (`runs/practice-code`, `runs/practice-code-given`, `runs/practice-lean`, `runs/practice-lean-given`) as four more sets of the same page. For these sets it also writes the texts of the pieces, one lazily loaded file per race group, and for every lane which text stood for which step at which time. The page groups the chooser, gives each new set a card that says what is real (tasks and checkers) and what is simulated (the agents and so the texts), and gains a panel that shows the text of a step at the race's current moment.

**Tech Stack:** As stages 1 and 2: Python 3 (`orchbench/`, pytest), a static page in `viewer/` (plain JavaScript classic scripts on the global `Race`, Canvas, no framework, no build step), `node --test viewer/test/*.test.js`, Playwright for `viewer/test/browser.js`, `numbers.js`, `mid.js` (pre-installed: `require('playwright')`, `chromium.launch()` with no options; never install anything).

**Spec:** `specs/race-front-end.md` (section 8 stage 3; sections 2, 5, 6 bind as before; sections 11 and 12 list what stages 1 and 2 decided and left). How the page is built: `specs/design.md`, `specs/style.md`, and the data contract in `specs/race-front-end-plan.md` and `specs/race-front-end-stage2-plan.md`.

## Global Constraints

- Everything of ours lives in `orchestration-bench/`. Nothing outside it changes. Work from that folder.
- No real models, no model money, no network at run time except the fonts link. No pull request. Publish nothing (the PM does). Push only via `bash scripts/backup-branch.sh race-front-end` (exactly this one word; the PM pushes the working branch).
- **The scoring, the harness and the recorded runs do not change:** no edits to `orchbench/score.py`, `report.py`, `run.py`, `setups.py`, `sim.py`, `toy.py`, `practice.py`, `orchbench/code/`, `orchbench/lean/`, or to anything under `runs/`. Stage 3 reads them. No run is re-recorded.
- Every number on screen is a recorded run or copied from the scoring output; nothing is recomputed in the page beyond counting runs. Every text about a set comes from the data files the exporter writes, never from words written into the page's code. Every piece of code or proof on screen is, byte for byte, a file of the run folder's `texts/` named by its hash in that run's log.
- **Honesty:** every view carries the badge `Simulated agents`. No label says a setup "is better", "wins" or "beats" another; only text copied from `scores.json` verdicts may. In the four new sets the tasks and the checkers are real and the agents are not, and the page must say both. Wherever a piece's text is shown, and on each new set's card, this stands, exactly: `No model wrote this. A simulated agent hands in the task's own answer for a step, or one of the wrong versions made with the task.` Each new set's card also says, in sentences each of which can be pointed to code, config or the run folder: what a task is; that the real checker judged every answer (which checker); that tasks have 3 to 9 steps only; how many runs there are per setup, budget and length; and, for the two "steps given" sets, that the agents were told the steps, which the benchmark's main runs hide, so this set is for diagnosis.
- Fixed words, exactly. Set names: `Coding tasks`, `Coding tasks, steps given`, `Lean proofs`, `Lean proofs, steps given` (the others keep theirs). The chooser's label becomes `Runs` (it was `World`); its list has two headed groups: `Recorded runs` (Practice run, then the four new sets in the order above) and `Practice worlds` (the six, as now). Card button for a new set: `About these runs`. Lane button: `What it wrote`. Panel heading: `What it wrote`. Panel lines: `Step {k} of {n}`; `Try {k} of 3` (only in the lane of the three separate tries); `Version {k}` (changed from `Version {k} of {n} so far` after Task 3's review: the panel always shows the newest version); `Nothing handed in for this step yet.`; `Loading the text.`; `The texts could not be loaded.` with the button `Try again`; `What this agent was first asked` (the heading of the task's text); buttons `Earlier step`, `Later step`, `Close`. The state of the shown piece is said in the words the key already uses for that mark, not in new words. Outcome words and setup labels as in stages 1 and 2.
- The look is `specs/style.md` (Night circuit), tokens unchanged. Code and proofs are set in `IBM Plex Mono` (added to the one fonts link), 14 px, not wrapped: the block scrolls sideways inside itself, the page never does. Text contrast at least 4.5:1, touch targets at least 44 px, visible focus, `prefers-reduced-motion`, two layouts (phone under 900 px, big screen).
- Everything the panel offers is reachable by keyboard and has a spoken name; a tap on a step of the map is a second way in, never the only one. Opening the panel pauses nothing by itself; the text follows the race's time.
- Commit at each meaningful step and at least every 30 minutes, with explicit paths, never `git add -A`. End every commit message with the attribution lines your own session gives you. Never wait 4 minutes or more in one step (start long runs in the background and check on them). No model names in code, pages, records or commit subjects. Plain words on screen, no dashes used as punctuation.
- All earlier checks keep passing on all eleven sets: the commands in `CLAUDE.md` section 5. The seven existing sets look and read as before, except the chooser's label and grouping.

## Review Focus

1. **Simulated texts read as a model's work.** A viewer opens a wrong proof and concludes "agents make this mistake". Expected: the fixed sentence stands in the panel, visible without scrolling the panel, and on the set's card. Test: Task 3 browser checks at 390×844 and 1200×800.
2. **A text that is not the one the log names.** A hash cut short collides, or the panel shows the final text while the race is at an earlier moment. Expected: the shown text equals the file `texts/<sha>` of the piece standing for that step in that lane at that time. Test: Task 1 fails the export on a collision; Task 5's check compares shown texts with the run folder at several moments of every race.
3. **Steps given.** Here checks name one step, workers are named by their step, and stage 1 drew a call only on the first check after it. Expected: every call and check is drawn on the step the log names. Test: Task 1 with a hand-made log; Task 5 on the two given sets.
4. **Long lines and long texts on a phone.** A piece has lines of 120 characters or 60 lines. Expected: the block scrolls inside itself, both ways; the page does not scroll sideways; the fixed sentence and `Close` stay reachable. Test: Task 4 browser checks.
5. **Changing set, race or lane with the panel open.** Expected: the panel closes or shows the new lane's text; never a text of another run. Test: Task 3 browser check.
6. **A set with texts in a page copy without them** (a texts file fails to load). Expected: the panel says so in words and offers to try again; the race keeps running. Test: Task 3 browser check with the file blocked.

## File structure

| File | Responsibility | Task |
|---|---|---|
| `orchbench/viewer.py`, `tests/test_viewer.py`, `configs/set-notes.json` (new) | four more sets, their notes, texts files, which text stood when, steps given | 1 |
| `viewer/js/core.js`, `app.js`, `state.js`, `index.html`, `style.css`, `viewer/test/*` | chooser groups, the new sets' card, races and all runs in them | 2 |
| `viewer/js/texts.js` (new), `app.js`, `draw.js`, `index.html`, `style.css`, `viewer/test/*` | the panel `What it wrote` | 3 |
| `viewer/*`, `configs/world-notes.json` (one sentence), `docs/race/*.png` | small screens; three weak points left by stage 2; pictures | 4 |
| `viewer/test/numbers.js`, `mid.js`, `texts.js` (new, under `viewer/test/`), `specs/design.md` | checks on every set, the record | 5 |

## The data contract added by stage 3 (Task 1 produces it; Tasks 2 to 5 consume it)

- `data/sets.js`: every entry gains `group` (`"runs"` or `"worlds"`) and `info`: `null`, or for a new set `{about: [sentence, …], made: sentence}` where `made` is the fixed honesty sentence. `world` stays as it is (`null` for the five sets of the group `runs`). Set ids: `practice`, `code`, `code-given`, `lean`, `lean-given`, `world-<slug>`; files of a set in `data/<id>/`.
- A race group's shard (`<id>|race|<kind>|<budget>|<steps>`) gains, per lane and per try, for each step the list of texts that stood for it in time order: `[[t, key], …]`, and `asked`: the key of the text of the lane's first prompt. Where exactly these sit in the shard is Task 1's choice, written into `specs/design.md` under "Texts".
- `data/<id>/texts-<kind>-<budget>-<steps>.js` calls `Race.put('<id>|texts|<kind>|<budget>|<steps>', {key: text, …})`. A key is the first 12 hex digits of the text's sha256; the export fails if two different texts of one file share a key. Loaded only when the panel first needs it.
- A set without texts (the toy set and the worlds, whose pieces are not texts a reader can read) has no such fields and no such files, and its lanes have no button `What it wrote`.

---

### Task 1: Four more sets in the page's data, with their texts

**Files:** Modify `orchbench/viewer.py`, `tests/test_viewer.py`. Create `configs/set-notes.json`.

**Interfaces:** Consumes the multi-set export of stage 2 (`python3 -m orchbench viewer <folders…> --out <dir>`). Produces the contract above, and a section "Texts" in `specs/design.md` with the exact shapes.

- [ ] Read `specs/design.md`, the four run folders (`experiment.json`, `results.jsonl`, one log of each setup, a few files of `texts/`), `orchbench/sim.py` (`solve`, `wrong`), `orchbench/code/`, `orchbench/lean/`, enough to say truly what a task is and where each text comes from.
- [ ] Tests first (`tests/test_viewer.py`, hand-made small folders as in stage 2): set id, name and group for each kind of folder (toy hidden, code/lean hidden, code/lean given, world); `info` present for the four new kinds only and its `made` equal to the fixed sentence; the texts file holds exactly the texts named by the shard and each equals its `texts/<sha>` file; a made-up collision of keys fails the export with a clear message; per step the list `[[t, key], …]` equals what the log's `propose` and `check` events say, in time order, a text counted once while it stands; `asked` is the lane's first call's prompt; in a steps-given log every call and check lands on the step the log names (the weak point of `specs/race-front-end.md` section 11, "For stage 3"); a set without texts is byte for byte what the stage 2 exporter wrote, apart from `group` and `info: null`.
- [ ] Write `configs/set-notes.json`: per new set, `about` sentences meeting the Honesty constraint. In the report list, per sentence, the code, config field or count it rests on.
- [ ] Implement. Print each set's size and each file over 1 MB.
- [ ] Run the eleven-set export; run every existing check command of `CLAUDE.md` section 5 that does not need a changed page (pytest, unit tests; `numbers.js` on the seven old sets must still report 0 mismatches). Report how the four folders can be re-made if lost (the command), for `CLAUDE.md`.
- [ ] Commit; back up.

### Task 2: Choosing the new sets; their card; races and all runs in them

**Files:** Modify `viewer/js/core.js`, `app.js`, `state.js` (as needed), `viewer/index.html`, `viewer/style.css`, `viewer/test/browser.js`, unit tests.

**Interfaces:** Consumes `group`, `info` of the contract. Produces: the chooser labelled `Runs` with two headed groups; for a set with `info`, the card (button `About these runs`) showing `about` and `made`; `Race.app.set(id)` working for the four new ids.

- [ ] Browser checks first, on all eleven sets at 390×844 and 1200×800: chooser label and groups, order of entries; each new set opens with its card, the `made` sentence visible on the first screen; a race of every length (3, 4, 6, 9), kind and budget plays to its end in each new set and its end state equals the index (as the existing check does for the old sets); all runs shows three setups, the scoring's verdicts and notes, and no block `What we set up`; the seven old sets pass their existing checks unchanged apart from the chooser.
- [ ] Implement. Controls with a single choice show it as text. No word about these sets is written into the page's code.
- [ ] Commit; back up.

### Task 3: The panel `What it wrote`

**Files:** Create `viewer/js/texts.js`. Modify `viewer/js/app.js`, `draw.js`, `viewer/index.html`, `viewer/style.css`, `viewer/test/browser.js`, unit tests.

**Interfaces:** Consumes the per-step lists, `asked` and the texts files. Produces `Race.texts` (opening, closing, choosing step and try, the version standing at a time: a pure function with unit tests), the lane button, the panel (a sheet from the bottom on the phone, a panel at the side on the big screen), a tap on a step of the map opening the panel on that step.

- [ ] Unit tests first: the version standing at time t for a step (before the first, between two, after the last, at exactly a change); `Version {k} of {n} so far` counts only versions up to t; the state words equal the key's for each mark.
- [ ] Browser checks first, both sizes, one coding and one Lean set, plus the three-tries lane: the button opens the panel on the lane's current step; the fixed sentence is visible without scrolling the panel; `Earlier step` and `Later step` move and stop at the ends; `Try {k} of 3` switches the try; scrubbing the race changes the version shown and its count; before anything is handed in the panel says `Nothing handed in for this step yet.`; `What this agent was first asked` shows the first prompt; the block scrolls inside itself and the page does not scroll sideways; keyboard alone can open, move, read and close, and focus returns to the lane's button; changing set, race or lane never leaves another run's text (Review Focus 5); a blocked texts file gives words and a way to try again (Review Focus 6); sets without texts have no button.
- [ ] Implement. No syntax colouring. The panel must not cover the play control on either size.
- [ ] Commit; back up.

### Task 4: Small screens, three weak points left by stage 2, pictures

**Files:** Modify `viewer/*` as needed, `configs/world-notes.json` (one sentence), `docs/race/`.

- [ ] Browser checks first, then fixes: at 360, 390 and 412 px wide and at 1200×690 and 900×690, in the four new sets: no sideways scroll with the card open, with the panel open, in all runs; no control covered by the panel, the card or the key; texts of 120-character lines and of 60 lines stay readable and the fixed sentence and `Close` stay reachable (Review Focus 4).
- [ ] Stage 2's weak points (`specs/race-front-end.md` section 12, "Left for later"): in Hard to choose, when an answer passes the visible checks and is handed in at the same moment, the caption that it passed comes before the ending's caption (`viewer/js/captions.js`); the sentence there on what a red ring means begins `In a race, a red ring on a step here means only …` (`configs/world-notes.json`; update the checks' expected side from the file, not by hand); at 1200×800 in Hard to choose more than the first row of lights shows above the bottom bar, or the scores are reachable without hunting (say which you chose and why).
- [ ] Pictures at 2x into `docs/race/`: `code-panel-phone.png`, `code-panel-wide.png`, `lean-panel-phone.png`, `runs-chooser-phone.png`.
- [ ] Commit; back up.

### Task 5: Checks on every set, the record

**Files:** Modify `viewer/test/numbers.js`, `mid.js`. Create `viewer/test/texts.js`. Modify `specs/design.md`.

- [ ] `numbers.js` and `mid.js` run on the four new sets too (expected side from the run folders and `configs/set-notes.json`, exact comparison): end-of-race values, lights, scores, verdicts, the card's whole visible text.
- [ ] `viewer/test/texts.js <page> <run folders…>`: for every race group of the four new sets, every lane and try, at five moments (start, three spread through, end) and every step: the panel's text, its state words, its version count and `asked` equal what the run folder's log and `texts/` say, computed in the script independently of the exporter. It prints values compared and mismatches, and exits 1 on any.
- [ ] Show each script failing on a broken copy of the page: a text file with one character changed, a per-step list with two entries swapped, the fixed sentence changed, a card sentence added.
- [ ] `specs/design.md`: the page as it is now (sets, groups, texts, the panel, what the checks cover and do not, known weak points).
- [ ] Run every check on all eleven sets; report totals. Commit; back up.
