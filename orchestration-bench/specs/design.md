# OSO experiment: design record

**Owner:** UI/UX Engineer (reports to the Implementation Lead). How the Designer's look (`specs/style.md`) is applied to screens: on-screen wording, interaction and accessibility (WCAG 2.2 AA). Mockups go to the client as decision cards before significant builds.

## The race front end (`viewer/`), stages 1 to 3

Built 2026-12-25 from `specs/race-front-end.md`, in the Night circuit look of `specs/style.md`. Pictures: `docs/race/`. Two views: **The race** (one task, three setups) and **All runs** (every run of one kind and budget). Stage 2, the same day, added six practice worlds to the same page: see "The worlds". Stage 3 added four sets of runs on real tasks: see "Runs on real tasks".

### Layouts

| | Phone, under 900 px | Big screen, from 900 px |
|---|---|---|
| The race | Three lanes above one another, then the caption, a play bar that stays at the bottom, then the choices. A tap opens a lane on the full screen, with its own Close, badge, caption and play bar | Three lanes above one another, all in view. Beside them the caption and a list of each setup's result, dollars and time |
| All runs | Key, then the lights, which scroll sideways inside their own box while setup names and the marks all, half, none stay; a fade with arrows and the words `slide sideways for more` say so. Whether the tasks are sound stands above the key. Below: scores, verdicts, choices, and beside the choices once more whether the tasks are sound | Lights and scores on one axis of levels. Whether the tasks are sound, the key and the verdicts beside them, in this order; in a world the first is across the top. The bar with the choices, the chosen run and the way back stays at the bottom of the window. While the page goes on under it, a tab on its upper edge says `More below` |

The page itself never scrolls sideways. Every control is at least 44 px.

In the lane of the three tries each try's name is over its own map. On a phone its money is on the line of the name, at the right, and the outline of the checker's pick goes around the name too.

### The worlds (stage 2)

A **set** is one run folder on the page: `Practice run` (stage 1's runs), a set of runs on real tasks (stage 3), or a practice world, a simulated world in which we planted a pattern. The page opens on `Practice run`.

- **The chooser.** The button `Runs <name>` in the header (until stage 3 `World <name>`) opens a list of the eleven sets, 44 px each, the one shown marked. They stand under two headings, `Recorded runs` (`Practice run` and the four on real tasks) and `Practice worlds`, by the `group` of each set in `data/sets.js` (`Race.grouped`). Each heading names its group for a screen reader. On the phone one group is over the other; where the screen is too low for them the list scrolls, says `More below`, and opens with the set shown in view. On the big screen they are beside one another. Tab, Enter, the up and down arrows and Escape work in it. Choosing a set stops the race and takes everything of the old set off the screen before the new one comes. A world opens at 13 steps.
- **A single choice** of kind or money stands as text with its label, not as a button.
- **The card of a world.** On the big screen it is beside the lanes, on the phone above them. It opens by itself the first time a world is chosen, and later from `About this world` in the header. Opening it pauses the race; playing closes it.

| Part of the card | Always shown | Behind `More about this world` |
|---|---|---|
| What is different here (`about`) | the first sentence | the others |
| What we planted, and the fixed sentence, in one dashed frame | all of it | |
| `Also follows from our settings:` (`beside`), last in the same frame, in the three worlds that have it | all of it, a paragraph for each sentence | |
| `Changed after a first look:` | the first sentence | the others, under the same words |
| `As recorded in the settings:` | | the recorded note, word for word, where the world has one |

- **All runs in a world.** The heading names the world. A block `What we set up`, in the dashed frame, holds the planted sentences, the fixed sentence, what also follows from our settings where the world has it, and the first sentence of what was changed. On the big screen it is over the lights, with `What the scoring says` on its right. On the phone it is above `What the scoring says`, under the lights and scores, so there the fixed sentence also stands by itself above the lights. On both it is read before the lights by a screen reader, and the table opens with it. On the big screen the card leaves out its own dashed frame in all runs, as the block is there.
- **What also follows from our settings.** A world can show a pattern that we did not plant in so many words, or a verdict that rests on a setting. The sentences that explain it are the optional key `beside` of the world in `configs/world-notes.json`; the exporter passes them on as `world.beside`, null without them. They stand under the fixed words `Also follows from our settings:` where the pattern is seen: on the card, in the block and in the table's caption, each time right after the fixed sentence. Agents get stuck (why the manager's lead rests on fresh conversations), Hard to choose (why the manager runs out of money, and what a red ring means there) and Slips add up (why the separate tries are ahead) have them; the other worlds and `Practice run` show no such words. Each is worded as what our settings do or what we expect of them, never as a finding.
- **How it fits.** At 390×844 the fixed sentence ends on the first screen of the card and of all runs in every world; in the three worlds the card then goes on below, with the page. At 1200×800 the card of those three is taller than its place and scrolls, with `More below`: everything to the fixed sentence is in view, what was changed and the buttons come after scrolling. The other three cards are whole. In all runs there the block takes about 350 to 520 px, so in Hard to choose only the first row of lights is over the bottom bar until scrolled; `More below` on the bar says that the page goes on.
- **Where the checks mark no single step** (Hard to choose; `marks` is false in the set's index, worked out from its logs): a step that is wrong and unmarked still has the red ring, but it has passed nothing. There the key says `wrong, but no check has marked it`, a lane in words says `1 step is wrong, but no check has marked it`, and the caption `an answer passed the checks the agent can see, but it was wrong. The agent could not tell.` comes only when the whole answer has passed those checks. Until 2026-12-25 the caption came at the first such step, which was false in nearly every race of that world: in `single__1.00__toy-quiet-loose-013-0000` it was dated 0:28, at a check that the answer failed; the answer first passed at 4:09.
- **What stands under a planted sentence.** Nothing, where the scoring compares the two setups (`compared` of the pair, which the exporter takes from the contrasts in `scores.json`): its verdict stands with the scoring. Otherwise the two score texts under `Task length finished half the time (steps):`, or for a pattern about short tasks the counts at the first three levels, and then `The scoring makes no comparison of these two.` The page never says whether a planted pattern was found.
- **The checker's pick.** Under the score of the three tries, in every set: `With the checker's pick: <score>`. It has no bar and no lights.
- **Dashes mean "made by us":** the badge, the card's frame and the block share them.
- **An answer that passed and was handed in at the same moment.** The caption that it passed the checks the agent can see comes first, then how the lane ended, in every set (`viewer/js/captions.js`). Both have the same time. Until 2026-12-26 they came the other way round 9 of 51 times in Hard to choose, and a few times in `Practice run`, Slips add up and both sets of coding tasks.
- Pictures: `docs/race/world-card-wide.png`, `world-card-phone.png`, `world-all-runs-wide.png`, `world-all-runs-phone.png`, all of Long conversations tire.

### Runs on real tasks (stage 3)

`Coding tasks`, `Coding tasks, steps given`, `Lean proofs`, `Lean proofs, steps given`: tasks and checkers are real, the agents are simulated. A set is one of these when it has `info` in `data/sets.js`; what is said of the four sets comes from the data (the page's own sentence on the number of runs is worded in the page, for every set: see Fixed words).

- **The card.** The same card as a world's, with the same ways to open and close it; its button is `About these runs`. It shows every sentence of `about`, then the sentence `made` in the dashed frame, then `Watch the race` and, where `more` is not empty, `More about these runs`, which opens the sentences of `more`. The data decides which sentence leads (`configs/set-notes.json`), not the page: what a task and a step are, that tasks and checkers are real and the agents are not, and with the steps given that the agents were told them and that such runs are for diagnosis only. The parts of a world's card (what we set up, what was changed) are hidden. In all runs the card keeps the sentence `made`, as no block below repeats it.
- **How it fits.** At 390×844 and at 1200×800 the card is whole on the first screen, `made` and both buttons included. On the big screen from 690 px high `made` is in view without scrolling. On phones lower than 700 px the card has closer lines, 15 px instead of 16, so that `made` is whole on the first screen, clear of the play bar, in all four sets at 360×640 and 390×664; the buttons under it may be cut there. On a phone on its side (844×390) the card scrolls with the page and `made` is reached by that.
- **The race** opens at 3 steps, $0.50, as these sets have no 13 steps. `Agents are not shown these steps.` stands by the map only where the run hid them.
- **All runs.** The heading names the set. There is no block `What we set up`. With the steps given, the sentence that these runs are for diagnosis stands over the scores (`over_scores`, the same words as on the card), `scores.json` has no verdicts, and the page says `The scoring gives no verdict here.` The sentence on what "not resolved" means is then left out, in any set. All four levels fit on a phone without sliding.
- **How many runs.** The note under the lights says which of two fixed sentences is true, in every set, from the counts in the index (`Race.spread`) and not from which set it is: here `Every level has 5 runs of each setup.`, in the seven older sets `Levels have different numbers of runs.`

### Whether the tasks are sound (all runs, every set)

The scoring asks of each cell whether the single agent gets worse as steps rise, and the report opens the cell with the answer. All runs shows that line for the kind and money on screen, word for word as the report writes it: `Are the tasks sound?` and then `{state}: {why}.`, both from `scores.json` (`scores[<cell>].tasks` of the index).

- **Where.** Above the scores and the verdicts, on the first screen at both sizes. On the phone, and in a world on the big screen, it is a row over everything. Elsewhere on the big screen it opens the column beside the lights: a row of its own pushed the last score of `Practice run` under the bottom bar at 1200×800. In a set with the steps given the sentence on diagnosis stands right above it. Both are part of what the lights are described with, as the keyboard is put on the lights, past them.
- **Beside the choices, on the phone.** There the kind and the money are chosen at the end of the page, about a screen and a half below that line. After a press the line for the new choice, which may say `do not trust`, has to be seen. So it stands under the choices a second time, in the sets that have a choice, and is read out when it changes. Bringing the upper line into view would have taken the choice from under the finger, and its next press with it. The choice pressed also stays where it was on the screen; until 2026-12-26 the page jumped up by some 500 px.
- **How it looks.** As a verdict does, in size and ink. Where the scoring answers `does not fall` it looks like a warning, at both places: a triangle with an exclamation mark in front, the words at weight 600, and a 3 px rule in `--bad` at the left. The words stay the scoring's own and stay in `--ink` (16.9 to 1); the sign's shape and the weight say it without the colour, and the sign is hidden from a screen reader, which hears the words. Only the exporter decides it: `warn` in `scores[<cell>].tasks` of the index is true exactly where the state in `scores.json` is `does not fall`, the rule by which the report opens with a warning of the cell. The page never reads it from the words. Today that is tight $0.50 in `Coding tasks` and in `Coding tasks, steps given`, and no cell of the other nine sets. The table does not repeat it, as the line stays above.
- **What it says today.** `falls: the single agent finishes less often as steps rise.` in `Practice run`, in five of the six worlds and in 7 of the 16 cells of the sets on real tasks. `cannot tell: too few runs.` in Hard to choose, in both loose cells of Coding tasks and in loose $0.50 with their steps given. `cannot tell: the budget or ladder range does not test this: nearly all runs pass.` at $0.50 in both sets of Lean proofs. `does not fall: do not trust: more steps is not harder here (the finish rate hardly drops).` in tight $0.50 of both sets of coding tasks.

### Texts (stage 3, the data)

Four more sets, of runs on real tasks with real checkers, carry the texts of their pieces: `code`, `code-given`, `lean`, `lean-given`, from `runs/practice-<id>`. Written by `orchbench/viewer.py`; shown by the panel `What it wrote` (next section).

- **`data/sets.js`.** Every set is `{id, name, world, group, info}`. `group` is `"runs"` (`practice` and the four) or `"worlds"`. `info` is null but for the four: `{about: [sentence, …], more: [sentence, …], made: sentence, over_scores: sentence or null}`. `about` is shown as the card opens, `more` after a press, `over_scores` in all runs over the scores; all three come from `configs/set-notes.json`, and in the three sets where a step can end right by itself `more` says that the count of right steps can fall at the end; the exporter fills in the task lengths, the number of runs and the budgets, counted from the run folder. `made` is the fixed sentence on who wrote the texts (`MADE` in the exporter). The order is `practice`, `code`, `code-given`, `lean`, `lean-given`, then the worlds.
- **A TIMELINE of the four sets has three more fields,** at `tasks[<task>].runs[<setup>]` of the race file:
  - `texts[scope][step] = [[t, key], …]`: which text stood for the step from which moment on, in time order. `scope` is the same number as in the timeline's `k` events: one per entry of `fuses`, so the try, or 0. `step` is the index in `nodes`. An empty list: nothing was ever handed in for it.
  - `asked`: the key of the text the lane's first call was asked with, or null for a run without a call. The three tries are asked the same.
  - `asker`: the index in the timeline's `agents` of the agent that was asked it, or null without a call. Its role words the heading over the prompt. In all 320 runs of the manager's setups the first call is the manager's own, and in all 320 runs of three tries every try's first call has the same text.
  - Example, `lean/race-loose-0.15-4.js`, task 1, `best_of_3`, first try: `[[[6.92, "1877ccc71ff8"]], [[15.02, "a96b8277f7cc"], [23.35, "42ef61f59908"]], [[31.62, "7d55a9fd3965"]], []]`, and `"asked": "d5289a7b9478"`.
- **`data/<id>/texts-<kind>-<budget>-<steps>.js`** calls `Race.put('<id>|texts|<kind>|<budget>|<steps>', {key: text, …})`, for example `lean|texts|loose|0.15|4` with `"1877ccc71ff8": "theorem uv : ∀ n, T.u4 n = T.v4 n := by\n  intro n; …"`. It holds the texts its race file names and no others. A key is the first 12 hex digits of the text's sha256, the name of its file in the run's `texts/`; the export fails if two texts of one file share a key.
- **What "stands" means.** The last text for the step in a `check` or `propose` event of that try. The state of the step comes from the checks; in these runs no `propose` names a text that the step's last check did not, so the text shown and the state shown belong together. A text that a check turned down stands until the log names another. A text that comes back is listed again. Two entries may have the same `t` (a visible check, then the final one): the last holds. Not counted: a final check of a worker's own answer, and what the root of the tries held before it chose.
- **When a step is right (state 1).** The checkers of code never say before the final check which pieces are the right ones (`matched` is empty), nor does Lean's with the steps hidden, except for the last step. Taken as stage 1 does, right pieces would have been called wrong 14,982 times in checks an agent can see. In these sets a piece that such a check calls `ok` is therefore right if its text is the task's own answer, which is what the toy checker's `matched` means. At the final check a step is right only if that check matches it. The checkers of code match a piece only if all that it builds on is right too, in every try judged; Lean's nearly always does, but not always: in one run with the steps given (`manager__0.15__lean-tight-009-0004`) it matches n05 and n06 although n04, which they build on, is not matched. The page follows the checker there. So the number of right steps is the scoring's own at the end, and can fall there (in `code` 74 of 240 runs, `code-given` 38, `lean-given` 12, `lean` none).
- **When a step is right by itself (state 5).** Two ways to it. Where a final check judged the answer handed in, or a try's: a piece in that check that is the task's own answer and that the check does not match. Something it builds on, directly or further down, is then wrong or was never handed in. Where no final check judged a try: see the next point. It is not a right step and is counted nowhere as one, but it is not wrong either, so it gets a mark of its own and no cross. A made wrong version still gets state 2 or 3. The cross comes only if the step looked right until then; a step that a visible check had already turned down keeps the dim ring. It is on 357 steps of 147 runs: `code` 268 in 95, `code-given` 72 in 40, `lean-given` 17 in 12, `lean` none. (The number 4 is the page's own, for a step that broke at the final check; the data never holds it.) The index of each of the four sets has `rests`: whether any of its runs has such a step, worked out from the logs. The key has its line only where `rests` is true. The other sets have neither. The lane's own count at the end is the scoring's all the same.
- **A try that no final check judged.** Only the answer handed in gets a final check, and a try that passed one of its own; the other tries end with the states of their last visible checks. There a piece that is the task's own answer but builds, directly or through other steps, on a step that is wrong or was never handed in gets state 5 too, and the try's count of right steps leaves it out. (Decided by the plan owner on 2026-12-26: until then two tries of one lane in the same position were told differently, and such a try's count could be higher than a final check would have given.)
  - *When.* At the moment the lane ends. A judged try gets state 5 when its final check comes, which in every recorded run is the end of the lane; an unjudged try has no such moment, and the same one keeps the tries of a lane consistent at all times: before it, in every lane, a piece reads as the visible checks left it. An earlier moment (the try's own last call) would have marked one try by a rule that the others were not yet held to.
  - *In the data.* One more `k` event at the lane's `wall`, not final and not passed, by the try itself (`root/try{k}`), whose changes are those steps with state 5. It stands for no check in the log. Nothing breaks with it and no caption comes of it. The rule is in `resting` and `timeline` of `orchbench/viewer.py`, and holds for the four sets with texts only, for a single lane too if one could end unjudged (none does).
  - *How many.* `code`: 84 tries of the 240 were not judged, and 21 pieces in 14 of them, in 12 runs, changed. `code-given`: 89, and 2 pieces in 2 tries of 2 runs. `lean` and `lean-given`: 90 each, and none. The seven other sets have no texts and did not change by a byte.
- **Steps given.** A check names its step, so a call is drawn on the steps of all checks between it and the same agent's next call, also where the text did not change. A call cut short by the money, with no check after it, names no step. The `ok` of a visible `k` event there may be of one step, not of the whole answer.
- `marks` is false in `code` (its checks call every piece `ok` and tell only whether the whole passes) and true in the other three.
- A set without texts has no such fields and no such files.

### The panel `What it wrote` (stage 3)

Shows, for one lane, the text that stands for a step at the race's moment. In `viewer/js/texts.js`; `app.js` only gives it the lane and makes room. A lane has the button `What it wrote` only where its run has `texts`, so the seven other sets have none.

- **Ways in.** The button of the lane: beside the lane's name on the big screen, under the map on the phone. Or a tap or click on a step of the map, up to 22 px from its middle, which opens the panel on that step (and try). A tap elsewhere on the map still opens the lane on the full screen on a phone. The panel offers all that the tap does.
- **The way to the full screen (phone).** In a lane with texts it is a button of its own at the right of the lane's name, four corners of a frame, named `Show {setup} on the full screen`. It never opens the panel, wherever it is touched. The map, where a tap may mean either, is then only a place to tap: it has no name, and the keyboard and a screen reader do not meet it. In the seven sets without texts the map is that control, as before, and there is no such button.
- **Where it opens.** On the step the lane's agent is at: the one its call works towards, else the one before it. With several workers at work, the first of their steps in the task's order. While no one is on a step (the manager plans), the step handed in last, or the first step. At the end of the run, the last step. Of three tries, the one handed in or outlined at the end, else the first. After that it stays on the step chosen, and the text follows the race's time.
- **From top to bottom:** heading, the setup's name, `Close`; the fixed sentence on who made the text, from the set's `info.made`, in the dashed frame; `Try {k} of 3`; `Earlier step`, `Step {k} of {n}`, `Later step`; the version, the state and its mark; the text; `What this agent was first asked`, folded, which is the text of `asked`. Where the agent asked first is a manager, by its role in the data, it reads `What the manager was first asked`.
- **Versions.** `Version {k}`: {k} counts the entries of `texts` up to the moment. The panel shows the one that stands, which is always the newest; earlier ones can be read only by moving the race back. A text that comes back counts again.
- **In the place of the text.** Nothing handed in at the moment: only `Nothing handed in for this step yet.`, or once the lane has ended `Nothing was handed in for this step.`, for which no file is needed. The texts file on its way: `Loading the text.` under the version and the state. It did not load: only `The texts could not be loaded.` and `Try again`, without the version and the state. The step line stays in all of these, and `What this agent was first asked` comes with the file.
- **The state in words** comes from the state of the step, not from the mark drawn. Each is the key's phrase for that state, with a capital:

| State | Words |
|---|---|
| 1 | `A step that is right` |
| 2 | `Passed the checks an agent sees, but wrong`; where the checks mark no step `Wrong, but no check has marked it` |
| 3 | `Wrong, caught by a check` |
| 4 | `Wrong, caught by the final check` |
| 5 | `Right by itself, but a step it builds on is wrong or missing` |

  The key has one line for 3 and 4, `wrong, caught by a check or the final check`; of one text it is known which. A step in state 3 has a dim ring on the map, and the sample beside the words is that ring; the words say more than the mark. Over all 960 runs, at and between all events, a text in state 1 or 5 is the task's own answer and one in state 2, 3 or 4 is not.
- **Phone.** A sheet of at most 500 px on the play bar. The page goes to its top, the other two lanes step aside, and the lane read stands between the top bar and the sheet, as far as there is room. With the first prompt open the sheet reaches up to the top bar. The map of the step shown, of the try chosen among three, is brought into that strip at once, never by a glide, and the ring around the step is never cut. The lane's name stays over it where both fit. Where the screen leaves less than 50 px (390×664), the sheet gives up as much of its own height, to no less than 420 px, and the map stands there without the name. Every step of the map that can be seen over the sheet can be tapped, in each lane. What else of the lane lies under the sheet, even in part, is out of reach, and a control that the edge would cut is not shown. A lane on the full screen gives that up and gets it back on closing. The panel and a full screen lane are never open together: a tap beside the steps, or the button beside the lane's name, closes the panel and then opens the lane on the full screen. **Big screen:** beside the lanes, 42% of the width (370 to 560 px), over the captions and results, as the card is. Captions are not in view then, and on a phone are not read out either.
- **What stays in view with the panel open.** On every phone tried, 360×640 to 412×915 and, on their side, 844×390, 667×375, 640×360 and 600×400, also with the first prompt open: the time of the race, the badge, Play and the timeline with the marks of the captions. The heading, the lane's name, the fixed sentence and `Close` are at the top of the panel, which stays while the rest scrolls, at every height. What is hidden on a phone: the captions, the lane's outcome words, its money, and the maps of the two tries not chosen; at 360×640, on a phone on its side, or with the first prompt open, the whole lane. This is on purpose. A caption takes up to four lines, almost half of what the text has at 390×844, and most captions are of another lane; its mark under the timeline shows that there was one, and closing the panel brings it back. The panel says of the step itself how it stands.
- **Low screens.** `What this agent was first asked` opens in view: where the panel is too low for all of it, it scrolls until the button of the prompt is right under the top of the panel, with 3 lines of the prompt or more below it; the text is above. Under 560 px of height the top of the panel is closer: heading, lane's name and `Close` on one row, the fixed sentence under it, some 92 px, and the browser keeps clear of it when it scrolls to a control. On a phone on its side the top bar is one row, or two with the longest names, and the state stands beside the step (and the try). At 844×390 3 lines of the text are then in view as the panel opens. At 667×375, 640×360 and 600×400 there are fewer, in the lane of the three tries down to none, and one scroll, or the keyboard on the text, brings 3 lines or more under the top of the panel.
- **It pauses nothing.** Another setup in the lane: the panel shows that one. Another race, another set, all runs or a card opened: it closes. It also goes on while the texts file loads, and if it does not load.
- **Keyboard and screen readers.** A named region, not a dialog: the race goes on and its controls must stay in reach, so Tab leaves the panel for the play bar and the top bar. On a phone what lies under the sheet is out of reach until it closes. The focus goes to the heading on opening and back to the lane's button on `Close` or Escape; after a `Try again` that fails again it is on `Try again`, unless the reader went on meanwhile, and after one that brings the text on the heading; Escape closes an open note first, then the panel, then a full screen lane. Both blocks can be focused, and there the left and right arrows move the text instead of the race. At the first and last step the button stays focusable and says that it is off. When the reader opens the panel, goes to another step or try, moves the time or changes the lane's setup, one sentence is read out, once, a quarter of a second after the last move: the try, the step, the version and the state in words, as they stand in the panel, for example `Try 3 of 3. Step 9 of 9. Version 1. Wrong, but no check has marked it.` What the race changes as it goes on is not read out. Beside it only `Loading the text.` and `The texts could not be loaded.` are status messages. Nothing in the panel is animated.

- Pictures: `docs/race/code-panel-phone.png`, `code-panel-wide.png`, `lean-panel-phone.png`, and the list of runs, `runs-chooser-phone.png`.

### What each mark means

| Mark | Meaning |
|---|---|
| Dim ring | a step not yet right |
| Disc in the team's colour | a step that is right |
| Disc with a thin red ring | it passed the checks an agent can see, but is wrong; where the checks mark no single step, only that it is wrong and unmarked |
| Red cross on a step | a check caught it, or it broke at the final check |
| Half disc in the team's colour | the step's answer is right by itself, but at the end a step it builds on is wrong or missing. It does not count as right. Only in sets of runs on real tasks |
| Second ring around the last step | the last step is the whole answer |
| Bright light, with a ring that closes | an agent at work on that step; the ring is how far its call has come |
| Hollow light | its answer is being checked |
| Bright light without a ring | an agent on its way to the step its call named (the first part of the call, drawn with a tail), or a call that named no step |
| Ring beside the map | the manager |
| Burning line | the money left; the tries have one each. It flickers when a call is refused for lack of money |
| Outline around a try | the try the checker would have picked, when another was handed in |
| Small marks under the timeline | the moments of the captions, in their team's colour |
| All runs: bright light, light with a red cross, faint light | finished, handed in a wrong answer, out of money |
| All runs: line through a row | the share that finished at each level |
| All runs: bar under the rows | the range of the score; a dot is its middle, shown only where the range is narrow; an arrow means it goes on past the levels |

One mark more is on the map only while the panel `What it wrote` is open: a thin white ring, 1.4 px, 9.5 px outside the disc of the step whose text the panel shows. It follows a tap on a step, `Earlier step`, `Later step`, another try and another setup, and goes with the panel. It is told from the others by its place and its colour: the red ring is close to the disc (at most 6.75 px outside, around the last step), and both can be on one step; the ring of an agent at work closes as its call goes on and lies closer in; the second ring of the last step is thin, dim and closer in. The ring of the keyboard goes around a control, never around a step, as the map cannot have the keyboard while the panel is open. It is drawn at full strength in a lane that has dimmed too. It is not in the key: it says nothing about the run, only which step the panel beside it names (`Step {k} of {n}`), and moves as that does.

The race has a key to these marks: the button `What the marks mean`, beside the play bar on the big screen and in the play bar on a phone. Under 600 px wide it shows only the word `Key`, and its spoken name is `Key: what the marks mean`, so that a person who uses the page by voice can call it by what they see (WCAG 2.5.3). `viewer/test/browser.js` checks both names as the browser works them out. The half disc differs from the disc and from the cross by its shape, not by its colour alone, and it is not red: a whole ring with its right half filled. The empty half is on the side of the steps it builds on. The key has one entry for each mark of the race in the table above that the set can show (all but the half disc in every set), with a sample drawn by the lanes' own brushes and a few words (`Race.marks` in `viewer/js/draw.js`). `viewer/test/browser.js` reads the table above and fails if the key and the table name different marks. On the big screen the key lies over the captions and results beside the lanes, never over a lane; on a phone it lies over the lower lanes, on the play bar, and in a full screen lane too. The race goes on under it. Where it does not fit it scrolls, and says `More below`, as the card of a world does; where the card's buttons are at its lower edge, an arrow alone stands beside them, so that nothing lies over their words.

The log holds a call's cost once, at its end. While a call is running, the dollars shown, in the lane, in the list and as the burning line, are that cost spread evenly over the call.

"Out of money" with money left: a call is refused when the money left could not pay for its question and the shortest reply a call must allow for, so a little usually remains. In the three tries the rest is the 5% kept for picking a try, plus what each try had left. Of the 94 such runs in `runs/practice-toy`, all hold the 5% untouched ($0.025 of $0.50, $0.10 of $2.00) and up to $0.020 more, so the lane does not say that all of it was kept for the pick.

### Fixed words

- Badge, on both views and in a full screen lane: `Simulated agents`. Its note: `Every agent here is simulated, with an ability we chose. Nothing on this page says which setup is better with real models.` If the data is not from simulated agents, the badge reads `Recorded runs` and opens nothing. The data decides this, not the page.
- Outcomes: `Finished`, `Handed in a wrong answer`, `Out of money`. Setups: `Single agent`, `Manager + workers`, `Three separate tries`, `Manager + cheap workers`, and in one world `Single agent, clears its memory`. Kinds of task, where they are chosen: `Loose`, `Tight`.
- Worlds, as named on screen: `Plain`, `Long conversations tire`, `Agents get stuck`, `Shared blind spots`, `Hard to choose`, `Slips add up`.
- The chooser: `Runs`; its headings `Recorded runs`, `Practice worlds`. Sets of runs on real tasks: `Coding tasks`, `Coding tasks, steps given`, `Lean proofs`, `Lean proofs, steps given`. The buttons of a card: `About these runs`, `More about these runs`; of a world `About this world`, `More about this world`.
- The panel of texts: `What it wrote` (button and heading), `Step {k} of {n}`, `Try {k} of 3`, `Version {k}`, `Nothing handed in for this step yet.`, after the lane's end `Nothing was handed in for this step.`, `What this agent was first asked`, in a manager's lane `What the manager was first asked`, `Earlier step`, `Later step`, `Close`, `Loading the text.`, `The texts could not be loaded.`, `Try again`. Its state words are in the table above; two are its own, as it speaks of one step at one moment: `Wrong, caught by a check` and `Wrong, caught by the final check`. Spoken names: `Show {setup} on the full screen` (the button beside the lane's name, on the phone; the same words show when a pointer rests on it), `Close this panel` (`Close`), `Try` (the choice of a try), `What it wrote: {setup}` (the lane's button).
- On the card of runs on real tasks and in the panel, from the data: `No model wrote this. A simulated agent hands in the task's own answer for a step, or one of the wrong versions made with the task.`
- Behind `More about these runs`, from `configs/set-notes.json`, in both sets of coding tasks: `During a race a step shows as right when its text is the task's own answer. When a team's run ends, a step that builds on a wrong or missing step no longer counts, so the count of right steps can fall.` In `Lean proofs, steps given` it says `usually no longer counts`, for the one run in which Lean's checker counts such steps. `Lean proofs` has no such run and no such sentence.
- Every world, on its card and in all runs: `We set this world up to produce this pattern. It shows what the benchmark can see, not how real agents behave.`
- Over the sentences of `beside`: `Also follows from our settings:`
- What we planted always starts with `We set this up so that` and says `should`:

| `expect` in `configs/practice-worlds.json` | Sentence |
|---|---|
| `>` | `We set this up so that {A} should finish longer tasks than {B}.` |
| `not above` | `We set this up so that {A} should not finish longer tasks than {B}.` |
| `close to` | `We set this up so that {A} and {B} should finish tasks of about the same length.` |
| `> on short tasks` | `We set this up so that {A} should finish more of the short tasks than {B}.` |

- Counts on short tasks: `On tasks of 3, 4 and 6 steps: {A} finished {wins} of {runs}, {B} finished {wins} of {runs}.`
- Over the scores, where there is a checker's pick: `The checker's pick is a ceiling: the best the tries could have done had they picked perfectly.`
- The other texts about a world come from `configs/world-notes.json` (plain words) and `configs/practice-worlds.json` (the recorded note), never from the page's code.
- In all runs, over the scores: `Are the tasks sound?`, followed by the scoring's own words.
- Under the lights, in every set: `Each light is one recorded run of a simulated agent team.` and then `Every level has {n} runs of each setup.` where the counts are equal over all levels, setups, kinds and budgets (`1 run` where it is one), else `Levels have different numbers of runs.`
- Under `What the scoring says`, where there are verdicts, in the report's own words: `"Not resolved" means these runs cannot tell, not that the two are equal.` Where `scores.json` has notes on a setup, they follow its verdict, there and in the table: `The scoring's note: organisation and model choice together.`
- If the index does not load: `The recorded runs could not be loaded. Reload the page.` The badge and the empty race are then hidden.
- If the runs of one set do not load: `These runs could not be loaded.` Without its index only this, `Runs` and Play (which tries again) stay. On a phone the message stands right over the play bar, wherever that is, and never on it, as Play tries again. Without a set the play bar is at the bottom of the screen, and the message clear of the open list of runs too; elsewhere the open list lies over it.
- Of a step that is right by itself, in the key: `right by itself, but a step it builds on is wrong or missing`. In a lane's words: `1 step is right by itself, but a step it builds on is wrong or missing`, and of several `2 steps are right by themselves, but each builds on a step that is wrong or missing`, as they need not share that step.
- Where the page goes on under the bar of all runs on the big screen: `More below`, the words that a card and the key use.
- By the map, when the run hid the steps: `Agents are not shown these steps.`
- Only the scoring's own verdict text may say that a setup is better or worse. No caption or label does.

### Keyboard and screen readers

- Space plays and pauses; the left and right arrows move the time by 2%. In all runs the arrows move among the lights, Enter watches the chosen run, Escape lets it go.
- The note is a small panel after its badge. Its button, the badge or Escape closes it, and the focus returns to the badge. The key to the marks works the same way, from its own button, and only one of the two is open at a time. Escape closes the note first, then a full screen lane.
- No open panel covers what has the keyboard (WCAG 2.2, 2.4.11). The choice of runs closes as soon as the keyboard leaves it. The note and the key stay open while the keyboard is on something beside them, such as Play, and close when it reaches something they lie over.
- When a card opens by itself the keyboard is put on its name, so that a screen reader reads it. From there Tab goes through the card, then the lanes. In all runs the keyboard is put on the lights, which carry the fixed sentence, the first sentence of what was changed, the sentence on diagnosis where there is one, and whether the tasks are sound as their description, not the whole block, which is long to listen to each time.
- Every control has a name and shows a 2 px ring in `--ink` when reached by keyboard.
- The maps are pictures, so each lane also has a text: the team, the steps right (for the tries, each try's too), red rings, the crosses of a failed final check and the half discs in words (`1 step looks right but is wrong`), each try that stopped as `out of money`, the warning under the map (`Try 1: too little left for the next call`) while it shows, and once over the outcome, the try handed in and the checker's pick. The brief cross for a wrong answer caught during the race is not in this text; a caption may tell of one in a lane, not of each. The text changes at most once a second while playing, so at 4 times the speed it can miss a warning, and at once on a pause or a jump. It is not read out by itself; the captions are.
- All runs has a table of how the runs ended, with the scoring's verdicts and notes (`Show as a table`).
- Contrast on `--bg`: ink 16.9, dim 5.7, the teams 11.2, 11.0, 7.6 and 7.2, red 6.5. The target is 4.5. `viewer/test/browser.js` measures two kinds of text, on both screens, and the lowest of each is 5.7. Page text: as styled, in a race, at its end with the note open and with the key open, with the choice of runs open, in a phone's full screen lane, in all runs with the table, and for each of the six worlds and the four sets of runs on real tasks with its card open to the end, at the end of a race, and in all runs with the table and the card. Words drawn in the maps (`manager`, `Try 1, handed in`): colour and transparency as drawn, against `--bg`, at the start, half way and the end of one race of every kind, budget and level of all eleven sets, finished and unfinished lanes included. All runs draws no words in its picture. Not measured: words against a light or line that may pass behind them, and text while it fades in.
- The same script checks the order of Tab through the choice of runs, the card and the key, and in each world and each set of runs on real tasks that every control can be reached and shows its ring and that each lane is told in words. It goes through the page with Tab, both ways, from the open choice of worlds, key and note, at 390x844, 360x640 and 900x690, and requires that nothing lies over the middle of what is reached (its part `uncovered`).
- That part covers a fault of 2026-12-25, mended the same day: on a phone the open choice of worlds and the open key stayed open when Tab went on past them, and hid the lane controls that had the keyboard. No check had shown it: it was found by a separate script, not kept with the project, that went through the page with Tab. With the mend taken out of a copy of the page, `uncovered` fails.
- Its parts `fullScreen`, `stepsInSight`, `tryAgain`, `messageClear`, `underTheBar`, `soundBeside`, `passedFirst`, `warned`, `chosen`, `told` and `realSmall` check the behaviour of 2026-12-26. `warned`: the warning look in exactly the cells that `scores.json` says do not fall, in all eleven sets. `chosen`: the ring around the step shown, after every way to another step, as drawn, whole and over the panel. `told`: what is read out, once for each move. `realSmall` goes through the four sets of runs on real tasks at 360×640, 390×664, 390×844, 412×915, 844×390, 667×375, 640×360, 600×400, 900×690 and 1200×690, with a text of 60 lines of 120 characters in the panel (the longest of the data have 27 lines and 109 characters). Each was seen to fail on the page without its fix.
- On a phone what the keyboard reaches also stops clear of the play bar. When the card of Agents get stuck grew, `uncovered` found the choice of the third lane under that bar; the page now keeps room for the bar when the browser scrolls to a control, as all runs did already.

### Reduced motion

The race opens paused and plays only when asked. Nothing pulses, flickers or sparks, and all runs shows its settled state at once. A world just chosen stands still at its start, whether its card opens or not.

### Speed

Script time per frame at 40 steps in Slips add up, which has the largest 40 step races (257 kB; in all, Long conversations tire is the largest world), on the phone size at 2 pixels per point with the processor slowed 4 times: half the frames under 1.4 ms, 95 in 100 under 8.7 ms, the longest 19.3 ms (one of 1,105 over 16.7 ms). `Practice run` is alike: 1.8, 11.7 and 20.3 ms. This is the script alone. In the test browser, which draws without a graphics chip, the frames came about 67 ms apart, some 15 a second. How smooth it is on a real phone has not been measured.

### Number check

Three scripts compare what the built page shows with the run folders, a set of the page for each folder. What they share is `viewer/test/folder.js`. None takes an expected value from the page's code, the exporter or the page's data files. Each takes one folder or several and gives a result for each; a folder that cannot be read counts as a mismatch, and the others are still checked. The exit code is 1 on any mismatch. The task of a run is read from `tasks/`, and only if its hash is the one in the run's log; a text only if its hash is its name.

| Set | Ends of races and all runs, `numbers.js` | During a race, `mid.js` | The panel `What it wrote`, `texts.js` |
|---|---|---|---|
| `Practice run`, 1,840 runs | 36,049 | 152,181 | no texts |
| `Coding tasks`, 240 runs | 4,410 | 15,656 | 122,028 |
| `Coding tasks, steps given`, 240 runs | 4,414 | 15,679 | 124,222 |
| `Lean proofs`, 240 runs | 4,396 | 15,627 | 124,174 |
| `Lean proofs, steps given`, 240 runs | 4,420 | 15,646 | 123,942 |
| `Plain`, 240 runs | 4,026 | 7,835 | no texts |
| `Long conversations tire`, 320 runs | 6,772 | 15,625 | no texts |
| `Agents get stuck`, 240 runs | 4,180 | 7,837 | no texts |
| `Shared blind spots`, 240 runs | 3,798 | 14,675 | no texts |
| `Hard to choose`, 240 runs | 3,872 | 13,785 | no texts |
| `Slips add up`, 240 runs | 3,892 | 10,856 | no texts |
| **All: values compared, mismatches** | **80,229, 0** | **285,402, 0** | **494,366, 0** |

A value is one comparison. In `texts.js` each reading of the panel counts nine, one of them all its text once more, so 494,366 values are some 54,000 readings.

The commands, from this folder, for a page built into `build/viewer` with all eleven sets. Sets can be run as separate commands at the same time.

| Command | Measured time |
|---|---|
| `node viewer/test/numbers.js build/viewer runs/practice-toy` | 192 s |
| `node viewer/test/numbers.js build/viewer runs/world-*` | 189 s |
| `node viewer/test/numbers.js build/viewer runs/practice-code runs/practice-code-given runs/practice-lean runs/practice-lean-given` | 95 s |
| `node viewer/test/mid.js build/viewer runs/practice-toy` | 72 s |
| `node viewer/test/mid.js build/viewer runs/world-*` | 48 s |
| `node viewer/test/mid.js build/viewer runs/practice-code runs/practice-code-given runs/practice-lean runs/practice-lean-given` | 46 s |
| `node viewer/test/texts.js build/viewer runs/practice-code runs/practice-code-given` | 155 s |
| `node viewer/test/texts.js build/viewer runs/practice-lean runs/practice-lean-given` | 152 s |
| `node viewer/test/browser.js build/viewer` (not a number check) | 17 min |

Measured on 2026-12-26 on four processors, before the last changes of that day (the scripts have grown by a few checks since), each group of one script at the same time, `browser.js` by itself. `texts.js` without folders takes the four sets on real tasks.

#### Ends of races and all runs

The script works out every expected value itself from `results.jsonl`, `scores.json`, `report.md` and, for the count of each try, the run's own log; what is said of a world, from `configs/practice-worlds.json`, `configs/world-notes.json` and the templates above, written out again in the script; what is said of runs on real tasks, from `configs/set-notes.json`, with the steps, budgets and numbers of runs counted from the run folder by the script. It uses the built page by its controls, and reads the screen. In all runs it knows a row by the name on it, not by its place, so a row with the wrong name is a mismatch.

One thing comes from the page's own state: where the lights of all runs lie, and how many there are. The script clicks every one, reads which run it is, and requires that every run of `results.jsonl` is met exactly once, which backs the count up.

Compared, in every set:
- Every run at the end of a race, on the big screen: steps right, outcome sentence, outcome, dollars and time in the list, dollars left, and the screen reader text. Those that the race's own buttons do not reach are opened through their light in all runs. On the phone, one task for each kind, budget and level: steps, outcome sentence, screen reader text.
- The caption of how a lane ended, in every race above, on both screens: the time in front of it; time and dollars of a finished run, steps right and step count of a run out of money, and for a wrong answer that the caption says so (it has no number). Some lane ends have no caption, because the page keeps captions apart (193 in `Practice run`, 83 in the worlds, 62 in the sets on real tasks); every race showed at least one. The time in front is compared with the run folder: for `finished` and `handed in an answer` it is the end of the run, `wall_s` in `results.jsonl`, which is also when the final check of the answer handed in is logged; for `ran out of money` it is the log's last `refused` line that names the money left. In all 952 such runs of the eleven sets that refusal is at the very end of the run too.
- Three separate tries: the final count of each try. The page gives it as a number only in the text for a screen reader; on the map it is the number of lit steps. The expected count is the pieces of the try's last proposal that the log's `result` lines match with a step. In runs on real tasks such a line does not say it of a try (a piece is matched only with all it builds on, so one that is right in one try can be unmatched in another), and there it is what the final check of the try's answer matched, or for a try without one the pieces its last check called `ok` that are the task's own answer and build, all the way down by the `deps` of the task file, on such pieces only.
- What each lane says to a screen reader of steps that look right but are wrong, that broke at the final check and that are right by themselves: how many, for each try, from the log.
- Every light: each run has exactly one, and its sentence gives the right outcome, dollars, time and share finished.
- Every kind and budget in all runs, on both screens: runs, finished, wrong answers and out of money for each setup and level, the score texts, the line of the checker's pick, the verdict texts, the scoring's notes on setups (beside the verdicts and in the table), the headings of the scores and of the verdicts, and the sentence on "not resolved", which must also be in `report.md`.
- The kind and money chosen, in the race and in all runs, exactly as shown, capitals included.
- In all runs, for every kind and budget, that the sign of a warning is shown at each place of that line exactly where the state in `scores.json` is `does not fall`, and that `report.md` opens with a warning of the same cells.
- That a card says the count of right steps can fall only where, by the logs, a run of the set ends with a step right by itself.
- In all runs, for every kind and budget: whether the tasks are sound, against `scores.json` and against the line of that cell in `report.md`, and on the phone its second place beside the choices; the sentence on diagnosis over the scores, or that there is none; `The scoring gives no verdict here.`, or that it is not there; both sentences under the lights, with the runs counted from `results.jsonl`; what a screen reader says of the lights after their name, whole, as the browser works it out.
- The heading of all runs, the names in the chooser and their order, the name of the set shown and the badge.
- In the key, that the line of the half disc is there exactly where a run of the set ends with such a step.

Of runs on real tasks, on both screens: the card, every text in order as it opens and with more, in the race and in all runs, then all the text it shows, buttons included, as of a world's card.

And of the worlds, on both screens:
- That `Practice run` has no card and no block.
- The card: every text, in order, as it opens and with more, in the race and in all runs. Then all the text the card shows, its buttons' words included, whatever it stands in, so that there is no other text on it. Only the words `More below` at its end may be there or not.
- The block `What we set up` and the caption of the table: every sentence, what also follows from our settings with its heading (from `configs/world-notes.json`, or that there is none), the scores or the counts under a planted sentence, and `The scoring makes no comparison of these two.` exactly where `scores.json` holds no contrast of the two.
- That each folder's `world.json` agrees with the config on name, pattern, note and money.

Two faults were the script's, not the page's. Its very first run reported 78 mismatches (77 runs met twice as a light, and so 77 not met): it clicked where the lights had been before the rows were laid out again. It now asks for the places again. When stage 2 changed the order of the setups it reported 508: it read the rows by their place, in the order of `scores.json`. It now reads the name of each row.

#### During a race

`mid.js` opens every task that the three main setups all ran, for every kind, budget and level, then again with the set's fourth setup in the second lane where it ran the task: 2,575 of the 3,360 runs of the seven older sets, and all 960 on real tasks. (In stage 1 it opened the first three tasks of each, 384 runs.) It moves the timeline to 12 moments of each race and reads the big screen.

Compared:
- the kind and money chosen, exactly as shown
- steps right: the pieces that, when last checked before that moment, were `ok` and matched the step, or in runs on real tasks were `ok` and the task's own answer; of the three tries, the best one's
- what each lane says to a screen reader of its steps: the count of each try, and how many look right but are wrong, broke at the final check, or are right by themselves, each worked out from the log
- that the end of a lane is the last caption told of it, and which of the three ends it is, by `results.jsonl`
- where by the log a lane's wrong answer passed the checks an agent can see at the very moment the lane ended (49 lanes): that both are told, first that it passed, then the end. The first may be missing only where it has no room, which is so in 28 of them: no moment up to 8% of the race after it lies 8% from every other caption. Whether there is room is worked out from the places of the marks under the timeline, so from the page
- dollars spent and dollars left: the cost of every call in the log up to that moment, that of a call under way spread evenly over it, as the page does
- the clock and the time beside the dollars
- the number in `{n} workers were on different steps at once` and the time in front of that caption, against the first moment at which workers' calls on different steps overlap in the log. In 234 more lanes workers overlapped and the page has no such caption, because it keeps captions apart.
- the caption that a wrong answer passed the checks an agent can see: its words and the time in front of it, against the first check in the log that such an answer passed. Where no check of the set's logs ever marks a single step, only a check of the whole answer counts

The page's data holds times to 0.01 s and dollars to 6 places. So a moment is moved to the nearest place on the timeline that is at least 0.02 s from every call, check and full second, and an amount within $0.00005 of half a cent may be rounded either way.

#### The panel `What it wrote`

`texts.js` opens the panel by the lane's button in every race of the four sets on real tasks, in every lane, and goes through every try and step. It reads each at five moments (the start, three spread through, the end) and once more for every text that stood for the step in between, while it stood. So every text that the logs name for a step, at every place it stood, is read from the screen. On the phone it does the same for the first race of each kind, budget and level. A text that stood too briefly for any place on the timeline would be a mismatch; there is none.

The text expected is the file `texts/<sha256>` named by the last `check` or `propose` event of that try at or before the moment. Compared at each reading:
- the text, to the last character, and that what is on the screen is that text
- the step, the try chosen, the version (how many texts have stood so far), the state in words, or `Nothing handed in for this step yet.`, from the lane's end by `results.jsonl` on `Nothing was handed in for this step.`
- the fixed sentence on who wrote the texts, and the text under `What this agent was first asked`, against the prompt of the run's first call; its heading, against the role that the log gives with that call; and that every try's own first call had the same prompt
- all the text of the panel, in order, so that nothing else can stand in it

And once for each lane: the spoken names of its button and of the panel, that the panel closes, and that the steps called right at the end are as many as `steps_standing` in `results.jsonl` (of the tries, in those that ended with the answer handed in).

The state is worked out in `folder.js` from the checks in the log by the rules under "Texts", written out again there and not taken from the exporter. The rules themselves are our reading of the log: that a piece which a visible check calls `ok` is right if it is the task's own answer is not something the log says. In a try that no final check judged, the script finds the steps right by themselves from the texts that stand at the end, the task's own answers and the `deps` of the task file: it starts from the steps without an answer of the task's own and takes with each all that builds on it. `numbers.js` counts the right steps of such a try a second way, from each piece down.

#### What no script checks

- the state of single steps in the sets without texts: only how many of each try are in each state, and never which. In the four sets on real tasks each step's state is compared, in the words of the panel
- the marks as drawn on the maps and in the panel, for all sets, and where the agents are
- a tap on a step of the map, the step and try on which the panel opens, the white ring around it, and what is read out (`viewer/test/browser.js` and the unit tests do)
- during a race: the runs of tasks that not all three main setups ran, the phone (but for the panel), and the fuses of single tries
- in the sets without texts, a step that a visible check turned down and that still has the dim ring: no lane says it in words
- the captions of the other moments before a lane's end (the plan, a caught answer) and the time in front of them, and what a caption says of the pick of the tries
- whether a caption that is missing had room, but for an answer that passed as it was handed in; those of ends and of workers at once are only counted
- the seven sets without texts between the last of the 12 moments of `mid.js` (about 97% of the race) and the end
- the marks for the try handed in and the checker's pick, and the same in a lane's words for a screen reader, with `out of money` of a try and the warning of too little money
- where lines, bars and lights are drawn (only the numbers in words)
- fixed words with no number in them: the badge's note, the key (but for whether it has the half disc), `Agents are not shown these steps.`, `slide sideways for more`
- text that should not be there, anywhere but on a card, in the block `What we set up`, in the caption of the table and in the panel: a sentence added elsewhere would not be reported
- on the card, words that are not text of the page: those drawn by its style sheet, and names given only to a screen reader
- whether the sentences of `configs/world-notes.json` and `configs/set-notes.json` are true of the settings, the tasks and the checkers: only that the page shows them unchanged, and that the numbers filled in are those of the run folder
- the recorded data itself: a mistake in `results.jsonl` or `scores.json` would show on the page unchanged

The marks, the agents, the fuses and the captions are covered by the exporter's and the page's own tests, not by an independent reading of the logs.

#### The checks themselves

Each script was tried on copies of the page with one thing wrong, and reported every one. In stage 1, `numbers.js`: wrong dollars, steps right, a score, a finished count, a verdict, a step of one try, the caption's count of steps, a word of a note. `mid.js`: money 3% too high, checks and calls counted 3 s late, one worker too many in the caption. In stage 2, in the worlds:

| Wrong on the copy | Script | Mismatches |
|---|---|---|
| One run's dollars, $0.05 for $0.04 (Hard to choose) | `numbers.js` | 1 |
| A few words of a card's first sentence (Plain) | `numbers.js` | 16 |
| `should not` made `should` in a planted sentence (Plain) | `numbers.js` | 18 |
| A count on short tasks, 24 for 23 (Agents get stuck) | `numbers.js` | 6 |
| The score with the checker's pick, 17.8 for 16.8 (Hard to choose) | `numbers.js` | 8 |
| The names of the rows of lights in the reverse order (Plain) | `numbers.js` | 10 |
| "Makes no comparison" under the wrong sentence (Plain) | `numbers.js` | 8 |
| The cost of one call, 2 cents more (Slips add up) | `mid.js` | 24 |
| A sentence added to the card in a `div` (Plain) | `numbers.js` | 8 |
| The same in a `span` beside the card's name (Plain) | `numbers.js` | 8 |
| The words of a button on the card (Plain) | `numbers.js` | 8 |
| The heading `What the scoring says` (Plain) | `numbers.js` | 2 |
| The heading of the scores (Plain) | `numbers.js` | 2 |
| `loose` for `Loose` where the kind is chosen (Plain) | `numbers.js`, `mid.js` | 4, 8 |
| `Tight` shown for loose tasks (Plain) | `mid.js` | 8 |
| `$0.400` shown for $0.40 (Plain) | `mid.js` | 8 |
| A folder that cannot be read, between two good ones | both | 1 each, the others checked |
| One sentence of `beside` changed, `more tasks` for `longer tasks` (Slips add up) | `numbers.js` | 18 |
| One sentence of `beside` removed (Agents get stuck) | `numbers.js` | 48 |
| A pair the scoring compared said not to be compared (Slips add up) | `numbers.js` | 6 |
| The set said to have checks that mark steps, so the caption comes too early (Hard to choose) | `mid.js` | 95 |

The nine before the last four passed, or in the case of the folder ended the whole run, before a review of 2026-12-25; the scripts were then mended. Until then an added sentence on a card was not reported, though this record said it was.

In stage 3, in the sets on real tasks:

| Wrong on the copy | Script | Mismatches |
|---|---|---|
| One character of one text (Coding tasks) | `texts.js` | 8 |
| The two texts of one step in each other's place (Coding tasks) | `texts.js` | 16 |
| The first two of three texts of one step likewise (Lean proofs) | `texts.js` | 4 |
| Another text as what one agent was first asked (Lean proofs) | `texts.js` | 128 |
| `A model wrote this` for `No model wrote this` (Coding tasks) | `texts.js`, `numbers.js` | 26,644, 16 |
| One step right by itself said to be right (Coding tasks) | `texts.js`, `numbers.js` | 6, 2 |
| One right step said to look right but be wrong (Lean proofs) | `mid.js` | 21 |
| A sentence added to the card (Coding tasks) | `numbers.js` | 48 |
| A sentence of the card moved behind `More about these runs` (Coding tasks) | `numbers.js` | 28 |
| Whether the tasks are sound, one cell with the line of another (Coding tasks) | `numbers.js` | 7 |
| The sentence on diagnosis over the scores removed (Coding tasks, steps given) | `numbers.js` | 24 |
| The steps right at the end of one run, one fewer (Coding tasks) | `numbers.js`, `mid.js` | 4, 8 |
| The half disc left out of the key (Coding tasks) | `numbers.js` | 2 |
| One run left out of the index (Coding tasks) | `numbers.js` | 17 |
| The end of a lane told before the answer that passed at the same moment (Coding tasks) | `mid.js` | 2 |

`mid.js` does not report the step right by itself said to be right: that lane is the last to end, and the last of the 12 moments is before the end of the race. `numbers.js` reads the end.

Added in the fix round of 2026-12-26, after a review found the first and the third not reported:

| Wrong on the copy | Script | Mismatches |
|---|---|---|
| The caption of every end 20 s early (Coding tasks) | `numbers.js` | 288 |
| Only the time in front of it 20 s early (Coding tasks) | `numbers.js` | 276 |
| That an answer passed left out where it was handed in at that moment (Coding tasks, Hard to choose) | `mid.js` | 2, 9 |
| One step of a try that no final check judged said to be right, not right by itself (Coding tasks) | `numbers.js`, `mid.js`, `texts.js` | 2, 8, 6 |

After the review of the whole of stage 3, on 2026-12-26 (all in Coding tasks):

| Wrong on the copy | Script | Mismatches |
|---|---|---|
| The warning look taken from the cell that does not fall | `numbers.js` | 3 |
| The warning look put on another cell | `numbers.js` | 3 |
| The sentence that the count of right steps can fall removed from the card | `numbers.js` | 20 |
| `Nothing handed in for this step yet.` also after the lane's end | `texts.js` | 3,522 |
| `What this agent was first asked` in one manager's lane | `texts.js` | 32 |

What the first run of `numbers.js` on these sets found. It reported 62 mismatches, 58 in `Coding tasks` and 4 with the steps given, all in the count of each try: 51 runs, 11 of them read again on the phone. They were of two kinds.
- The script was wrong and the page right, in tries that a final check judged and in tries without one where every right piece stood on right ones. The script took a `result` line of the log as true of every try. In `best_of_3__0.50__code-tight-004-0003` the third try's own n01 is wrong, so its final check matches none of its four steps and the page says 0; the `result` lines, written for the first try's answer, match three of the same pieces.
- The page was too high, in 10 tries without a final check, in 8 runs of `Coding tasks`: it counted pieces that build on a wrong or missing step. In `best_of_3__0.50__code-tight-009-0004` the third try has n01 and n02 wrong and the page said 4 right; all four build on those two, so it is 0. The script's rule was at first changed to the page's own and hid this. 6 more tries (4 in `Coding tasks`, 2 with the steps given) were too high and neither rule showed it. The page's data has been changed for all 16 (see "A try that no final check judged"), and the script now works the count out from the task's dependencies. Before that change it reported 36 mismatches, `mid.js` 88 and `texts.js` 148.

### Known to be weak

- Tested only in Chromium. Never tried with real touch or with a real screen reader.
- Maps of 40 steps are dense on a phone, most of all the three tries; the full screen helps.
- "Loose" and "tight" are not explained on the page.
- On a phone the scores, the whole block `What we set up` and the verdicts of all runs are below the first screen, and some levels are off to the side until scrolled.
- In all runs on a phone the badge is shown after the `Runs` button and reached before it; a screen reader hears the fixed sentence twice there.
- With all runs and the card open on the big screen, what was changed is shown twice.
- The recorded notes show setup ids and settings' names, as they are word for word.
- `--t4` stands for a different setup in `Practice run` and in Long conversations tire (`specs/style.md`). A set with five setups would need a fifth colour.
- The team colours are lighter than the chart validator's band for dark screens; kept on purpose (`specs/style.md`).
- With no network the page uses the device's own fonts. They are a little wider: at 1200 px the clock then goes to a second line in `Coding tasks, steps given`. Around 1120 px it does so in the sets with long names with the web fonts too.
- At 1200×800 in a world the scores of all runs begin under the bottom bar, as the block `What we set up` takes the upper part; in Hard to choose the second and third rows of lights do too. `More below` on the bar says that the page goes on; making the block shorter would hide what must always be shown.
- On the phone with the panel open the captions, the lane's outcome words and money, and the maps of the two tries not chosen are hidden; at 360×640, on a phone on its side, or with the first prompt open, the whole lane, so the ring around the step shown is not seen there (see "What stays in view with the panel open").
- On a phone on its side narrower than 844 px the text of a step is reached by one scroll, not in view as the panel opens (see "Low screens").
- The button to the full screen beside a lane's name is a sign without words on the screen.
- The tab `More below` in all runs lies over a small part of the lights or of the axis until the page is scrolled to its end. It is not said to a screen reader, which goes by the headings.
- On a phone all runs opens with `We set this world up to produce this pattern` and no pattern in sight: the planted sentences, and what also follows from our settings, come after the lights and scores.
- The plain world's recorded note covers Agents get stuck, Shared blind spots, Hard to choose and Slips add up, and is not shown there word for word, only in plain words.
- An open panel may stay over the control that has the keyboard after a resize or a rotation, until the keyboard next moves.
- The lights' spoken description has the fixed sentence, what was changed and whether the tasks are sound, not what also follows from our settings; a screen reader meets that in the block before the lights and in the table.
- In a try that no final check judged, that a step is right only by itself is worked out from the task's dependencies, not said by a checker. For code this agrees with the final check in every try that had one. Lean's checker can match a piece although a step it builds on is not right (one judged run, `manager__0.15__lean-tight-009-0004`), so of an unjudged try in the Lean sets the page could say `right by itself` of a piece the checker would have counted. No such try exists today: of the 90 unjudged tries in each of the two Lean sets none has a right piece over a wrong or missing one.
- In Hard to choose a failed check of the whole answer is not shown as an event of its own; the card and the block say so in words.
