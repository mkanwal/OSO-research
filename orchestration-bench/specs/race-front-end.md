# The race: a front end for watching recorded runs

**Status:** approved by the client 2026-12-25 ("yes, approve the design and start stage 1"). Stage 1 is built and with the client (section 11). Stage 2, the practice worlds, is built after his "Yes" of the same day (section 12). Stage 3, the coding and Lean runs, is built after his "Yes" of 2026-12-25 to "Should I start stage 3 now?" (section 13).
**Owners once approved:** Designer (look), UI/UX Engineer (screens), Storyteller (captions), Implementation Lead (data, checks every claim on screen).
**Sources:** chat 2026-12-25 (idea, approach), cards `race-look-1` (look, screen, captions).

## 1. Intent

The client wants to be visually drawn in by how teams of agents work through a task, and to learn the benchmark's results while watching. It is first for him, to get a feel for what the benchmark does, and probably later to show others (the second part is the PM's reading, not his words).

## 2. Goals, non-goals, anti-goals

**Goals**
- Watch one recorded task being worked by the three setups at once: single agent, manager with parallel workers, three separate tries.
- See why a run ends as it does: steps solved, wrong answers caught, money running out.
- Zoom out from that one race to every recorded run, and see the results form from them.
- Everything on screen is a recorded event or a number from our scoring. Nothing is staged.

**Non-goals**
- Starting new runs from the page.
- A general tool for debugging logs.
- The project's progress dashboard.
- A guided, scripted story (may be added on top later).

**Anti-goals** (it has failed if any of these is true, even if it works)
- It reads as a finding about real agents. All agents so far are simulated, with abilities we chose.
- A light, line or number that stands for nothing recorded.
- It cannot be read or operated on a phone.
- Motion that cannot be paused.

## 3. Decided by the client

| What | Decision | Source |
|---|---|---|
| Approach | The race, with a zoom-out to all runs | chat 2026-12-25 |
| Look | A, "Night circuit": dark screen, glowing lines, agents as moving lights, money burning down like a fuse | cards `race-look-1`, look |
| Screens | Phone and big screen, each laid out for itself | cards `race-look-1`, screen |
| Explaining | Short captions at key moments, which can be switched off | cards `race-look-1`, explain |

## 4. Approaches considered

1. **The race** (chosen, with 2 as its zoom-out): the same task, three setups in parallel lanes, replayed from the logs. Shows orchestration itself. Says little about results by itself.
2. **The field** (chosen as the zoom-out): every run a light on the eight difficulty levels; the success curves draw themselves from the lights. Shows results; shows little of how agents work.
3. **The guided story**: a scripted scroll from one run to the race to the field. Teaches best and suits an audience, but is the most work and the least free to explore. Not now.

## 5. What the client sees

### 5.1 The race

The page opens on a race already loaded and playing (paused if the device asks for reduced motion). The opening race is a loose task, where the manager's workers really run side by side; on tight tasks the recorded manager never ran two at once.

```
 THE RACE   [simulated agents]          13 steps · tight · $0.50     0:41 ▶ 1×
 ─────────────────────────────────────────────────────────────────────────────
 SINGLE AGENT                                             4 of 13 steps
   ●━━●━━●━━●━━◐──○──○──○──○──○──○──○──○
   ▓▓▓▓▓▓▓▓▓░░░░░░░░░░  $0.23 left
 MANAGER + WORKERS                                        6 of 13 steps
   ●━━●━━●━━●━━●━━●━━◐──○──○ …        ◉ manager
   ▓▓▓▓▓░░░░░░░░░░░░░░  $0.14 left
 THREE SEPARATE TRIES                                     best try 5
   three thin copies of the map, one per try
   ░░░░░░░░░░░░░░░░░░░  OUT OF MONEY
 ─────────────────────────────────────────────────────────────────────────────
 "The three tries split the money three ways. Each ran out before step 6."
 ◀◀  ▶  ▶▶   ──●───────────  timeline with a tick at each key moment
 Difficulty  3 4 6 9 [13] 19 28 40     Kind  loose|tight    Budget $0.50|$2.00
 Another task ↻                                   See all runs ⤢
```

- **Lanes.** One per setup, always in the same order and colour. A fourth recorded setup (manager with cheap workers) can be swapped in for any lane; it is off at the start.
- **The map.** Each task is drawn as its steps and the links between them, from our reference solution. Tight tasks are a chain; loose tasks are wider. A line under the map says "agents are not shown these steps" when the run hid them.
- **Steps.** A step has three states, because agents can be wrong without knowing it (in half the recorded runs some step passed the checks an agent can see and was not right):
  - dim: not yet passing;
  - lit in the team's colour: it passes the checks the agent can see, and it is right (it matches our reference, `matched` in the log);
  - lit with a thin red ring: it passes the checks the agent can see, but it is not right. The viewer sees the ring from that moment; the agent does not know. At the final check it breaks, with a cross.
  A wrong answer that a check does catch flashes red and the light falls back. The step counter in a lane counts steps that are right.
- **Agents.** One light per agent, at the step it is working on. The manager sits beside the map; when it plans, a pulse goes out, and each worker flies from it to its step. Up to four agents move at once, as recorded.
- **Three tries.** Three thin copies of the map, one per try. At the end every try whose answer is the one handed in brightens (often two or three tries hold the same answer, and the log names no single one). If the checker would have picked another, that one gets a marked outline ("the checker's pick"), read from each try's own final check.
- **Money.** A fuse per lane that burns with each recorded call. The tries lane has three short fuses, one per try, since each try has its own share of the money (the budget less 5% kept for picking, split three ways), and a try can be out while the lane is not. A refused call makes the fuse flicker, with "too little left for the next call"; agents may go on with smaller calls, as recorded. The lane dims only when the run ends.
- **Time.** Simulated wall-clock time, shown as a clock. One race plays in about 30 to 40 seconds at 1×, whatever its real length; speeds 0.5×, 1×, 2×, 4×; pause; drag the timeline.
- **End of a race.** Each lane states its outcome in words, one of three: "Finished in 3:12 for $0.31"; "Handed in a wrong answer: 8 of 13 steps right" (the answer failed the hidden check; 38% of the recorded toy runs); "Out of money at 8 of 13 steps" (9%). Any other recorded ending is shown in the log's own word.
- **Controls.** Difficulty (the eight levels), kind (loose or tight), budget, "another task", captions on or off.

### 5.2 Captions

One line at a time, under the lanes, tied to recorded events. Each trigger has one or two fixed wordings with the numbers filled in from the log. First set:

1. the manager's first plan
2. workers starting in parallel
3. a wrong answer caught by a check
4. an answer that passed the checks an agent can see and failed the hidden one
5. money running out
6. a team finishing
7. the tries picking their best, and whether the checker agreed; when no pick was needed (one answer, or all alike), it says that instead
8. the race over: who finished, in what time, for how much

The Storyteller writes them; the Lead checks each against the log fields it uses. Each caption is a dated record: it shows the clock time of its event and is written in the past tense, so it stays true while it is on screen (amended 2026-12-25 after review). A caption never says a setup "is better": only the scoring's verdict may, in the field (5.3).

### 5.3 The zoom-out: all runs

"See all runs" shrinks the three lanes into three lights, which drop into place among every recorded run with the same kind and budget.

```
 ALL RUNS · tight · $0.50   [simulated agents]
 finished ●   stopped ·                         share finished, per level
 steps    3     4     6     9     13    19    28    40
 single  ●●●●· ●●●●● ●●●●… ●●●●· ●●●·· ●●··· ····· ·····   ╲__ line draws through
 manager ●●●●● ●●●●· ●●●●… ●●●·· ●●●·· ●●··· ····· ·····
 tries   ●●●●● ●●●●● ●●●●… ●●··· ····· ····· ····· ·····
 runs      10    10    40    10    15    15    10     5
 Score, with its range · Verdict: "manager against single agent: not resolved"
```

- Each light is one run: bright if it finished; a faint ember with a red cross if it handed in a wrong answer; a faint ember if it ran out of money. The number of runs is printed for each setup on each level, since they differ (5 to 40).
- A line per setup then draws the share finished at each level, and the score appears with its range, read from our scoring output. The verdict is shown in the scoring's own words, "not resolved" included.
- Tap a light to replay that run, with the other setups' runs on the same task beside it. Where a setup did not run that task (the extra runs were placed per setup), its lane says so and offers the nearest task all three ran.
- **Depends on an open decision:** which headline score (average levels passed, or the task length finished half the time). The share finished per level is shown either way; the headline shows whatever the scoring output holds.

### 5.4 Honesty on screen

- A "simulated agents" badge on every view, which opens a two-line note: abilities were chosen by us; nothing here says which setup is better with real models.
- No real model names anywhere.
- When real-model runs exist, the same page replays them, and the badge changes with the data, not by hand.

### 5.5 Two layouts

- **Big screen (about 900 px and up):** three full-width tracks stacked like lanes of a running track, all in view; captions and outcomes in a side column. (The card said "side by side"; stacked tracks keep a 40-step map readable. PM's call.)
- **Phone:** three compact tracks; tap one to open it full screen with its own controls; captions below; the field scrolls level by level.
- Both: no sideways page scroll, 44 px touch targets, keyboard play/pause and scrub, visible focus, text contrast to WCAG 2.2 AA.

## 6. The look (to become `specs/style.md`)

Night circuit, as in the mockup (`docs/cards/race-look-1.mockups.py`, `night()`): near-black blue ground with a faint dot grid; thin lines; team colours cyan, amber and pink, plus violet for the fourth setup (see `specs/style.md`); glow only on things that are lit or moving; red with a cross for wrong or stopped, never colour alone. Labels in Chakra Petch; captions and longer text in a plainer face at 15 px or more, because the card noted small text is harder to read in this look. One dark theme by choice. The Designer validates the colours for colour-blind separation against the dark ground before the build (`dataviz` skill).

## 7. How it is made (PM's calls; the client handed over the how)

- **A static page, no server.** Plain JavaScript and Canvas, no framework. Source in `viewer/`. Sent to the client as a private claude.ai page; also opens from a local file.
- **An export step** `python3 -m orchbench viewer RUN_FOLDER --out build/viewer` turns a run folder (logs, task files, `results.jsonl`, `scores.json`) into compact data files: one index of all runs, and race timelines loaded when asked for, packed into at most about 200 files in all.
- **Data for stage 1:** `runs/practice-toy`: 1,840 recorded runs, four setups, loose and tight, $0.50 and $2.00, all eight levels. Setups share task files, and every level, kind and budget has at least 5 tasks that all three main setups ran; the race picker draws from those. (180 of the 1,380 main-setup runs are on a task another setup did not run at that budget.) `scores.json` holds the half-the-time task length with its range, and no "average levels passed" yet.
- **Checks:** exporter tests (money at the end equals the log's `spent`; lit steps equal `steps_standing`; outcome equals `status` and `stop`); a browser test at 390 px and 1,200 px (loads, plays, zooms out, replays a tapped run, no errors); reduced motion.
- **Limits kept:** no real models, no model money, colleague's files untouched, no pull request, fork only.

## 8. Stages

1. **The race and the field on the recorded toy runs.** Everything in section 5.
2. **Scenarios.** The six practice worlds (plain, long conversations tire, agents get stuck, shared blind spots, hard to choose, slips add up), each needing a few hundred new recorded simulated runs (free). Each carries the note that we set the world up to produce its pattern.
3. **Coding and Lean runs,** with the piece of code or proof an agent wrote shown on tap. These exist for 3 to 9 steps only.

Each stage is shown to the client before the next starts.

## 9. Left to the builder

- How an agent's position is read from the log where it is not explicit (worker names carry their step; otherwise the next step its checks show).
- Map layout for 3 to 40 steps on both screens; how the three tries share a lane.
- File packing, playback timing curve, glow technique, the fourth colour.
- Exact caption wording (Storyteller), within the rule in 5.2.

## 10. Done when

On his phone the client can: watch a race end to end in under a minute; change difficulty, kind and budget; switch captions off; zoom out to all runs; tap a light and watch that run. The same on a big screen. Every screen says the agents are simulated, and the Lead has checked each number shown against the run folder.

## 11. As built: stage 1 (2026-12-25)

The page: https://claude.ai/artifact/4e7AigzPPNzfVdDjU1QtXd (private to the client). Built from `runs/practice-toy` with `python3 -m orchbench viewer runs/practice-toy --out build/viewer`. How the look is applied, what each mark means, and what was checked: `specs/design.md`. The build plan: `specs/race-front-end-plan.md`.

### Decisions the PM took during the build, on the client's behalf

In the order taken. Each can be reversed; the cost if it is wrong is given.

1. **Built by separate builders, one task at a time, each reviewed.** The client said "start stage 1" and the firm runs roles as subagents. Cost if wrong: more tokens than one builder would have used.
2. **A label comes from the data, never from a folder name.** The line "Agents are not shown these steps" is read from the runs' settings. Cost: none.
3. **An agent's light stays on, hollow and dimmer, while its answer is checked.** The check is a recorded event, so the wait is in the data. A light held for a fixed moment after each call (the first build) was not. Cost if wrong: lights would blink off between calls.
4. **A caption is a dated, past-tense record.** It carries its event's clock time and says only what had happened by then. The plan's first rule (show each caption in the next free slot) made some captions untrue of the moment they were shown at. Cost: captions read as a log, not as live commentary.
5. **Which caption wins when two fall together:** out of money, wrong answer, finished, plan, working in parallel, looks right but wrong, caught by a check. How a team is organised is what the client asked to see. Cost: "caught" is told in 70 of 85 sampled races, not 80; "looks right" in 52, not 59.
6. **The pick among three tries is told in the tries' last caption,** not in one of its own, and not at all when no pick took place. Cost: a longer last line.
7. **One way of writing a time (rounded down)** for the clock, captions and outcome sentences. The same moment had read 1:53 in one place and 1:54 in another.
8. **"A check caught a wrong answer. It cost another call." is dated at the start of that extra call,** so the sentence is true at its time.
9. **The page gives a middle score only where the report does** (range at most 1.5 levels wide), by the report's own rule. A middle the report hides would look like a finding. Cost: none.
10. **The fourth team's colour is violet `#a78bfa`, not green.** The green failed colour-blind separation from the manager's amber. The three colours of the chosen mockup stay, though lighter than the chart validator's band for dark screens (`specs/style.md`). Cost if wrong: glare; open to the client.
11. **Number check:** end-of-race values, lights, scores, verdicts, ending captions and each try's count are compared with the run folder (`viewer/test/numbers.js`); money and steps during a race likewise (`viewer/test/mid.js`, added after the whole-build review). Still not compared independently: the times in front of captions and the pick wording.
12. **A verdict carries the scoring's own note,** and the report's sentence on what "not resolved" means stands above the verdicts. The page must not say less than the report where it says a setup is worse. Cost: none.
13. **The race has a key to its marks behind a button.** The design did not ask for one; seeing why a run ends as it does depends on reading the marks. Cost: one more button.
14. **One line of that key was corrected by the PM after the last review** (a light without a ring is an agent on its way, or with no step), because the build allows one fix wave only. The checks were re-run; this one edit had no reviewer of its own.

Working choices with no effect on the product (which builder ran when, how briefs were written) are in the board log.

### Left for later

- **Before stage 2 exports new runs:** a run that was redone gets one row per attempt in the index while the page keeps only the last attempt (`orchbench/viewer.py`); `practice-toy` has none.
- **For stage 3 (steps given):** which step a call is drawn on takes only the first check that follows it.
- **Phone:** on screens shorter than about 750 px the key's button and the caption start below the first screen; there is no key inside a full screen lane; at 360 px wide the page scrolls sideways by a few pixels (390 px is fine).
- **Big screen:** at 1200 by 690 the key scrolls inside its panel; at 900 px wide the page scrolls sideways slightly.
- **Checks:** the number check counts lanes whose end no caption told (193 today) without an expected value, so a mis-worded ending would be counted there and not fail.
- **Code:** colour constants, canvas helpers and outcome codes are repeated between `draw.js`, `field.js` and others; `timeline` in `orchbench/viewer.py` is long; a manager inside a best-of setup (none recorded) could set the checker's pick wrongly.
- **Not tried at all:** real touch, a real screen reader, browsers other than Chromium, frame rate on a real phone.

## 12. As built: stage 2, the practice worlds (2026-12-25)

The page: https://claude.ai/artifact/4e7AigzPPNzfVdDjU1QtXd (private to the client; updated 2026-12-25, 97 files, about 10 MB). The same page as stage 1, now with seven sets of runs chosen with `World`: `Practice run` (stage 1's set) and the six worlds `Plain`, `Long conversations tire`, `Agents get stuck`, `Shared blind spots`, `Hard to choose`, `Slips add up`. Each world is a recorded and scored run folder of simulated agents (240 runs; 320 for Long conversations tire; 1,520 in all), made by `python3 -m orchbench worlds --jobs 4` from `configs/practice-worlds.json`. The plan with its amendments: `specs/race-front-end-stage2-plan.md`. How the page shows a world, the fixed words, and what the checks cover: `specs/design.md`. Commands: `CLAUDE.md` section 5.

### What a world shows

- **A card** (`About this world`): the world's name; what is different in it; what we set it up to show, each worded "We set this up so that … should …"; the fixed sentence `We set this world up to produce this pattern. It shows what the benchmark can see, not how real agents behave.`; under `Also follows from our settings:` the sentences that explain a pattern a viewer will see and that we did not plant in so many words; under `Changed after a first look:` what we changed after seeing first results. `More about this world` opens the rest, with the settings' own note word for word.
- **All runs:** the block `What we set up` (the same sentences) beside `What the scoring says` (the scoring's verdicts, word for word). Under each planted sentence stand the two setups' scores, or `The scoring makes no comparison of these two.` where the scoring has none. The page words no verdict of its own and marks no agreement between the two blocks.
- **What the worlds show at this number of runs** (first recording, not topped up): Plain and Long conversations tire show their planted order; Agents get stuck shows it, the short-task pattern as plain counts; Shared blind spots cannot tell; Hard to choose points the planted way without resolving; Slips add up does not show "about the same" (not resolved) and shows a gap we did not plant, which the card explains.

### Decisions the PM took during the build, on the client's behalf

In the order taken. Each can be reversed; the cost if it is wrong is given.

1. **Built by separate builders, one task at a time, each reviewed,** as stage 1. Cost if wrong: more tokens than one builder.
2. **The details of the stage were decided in the plan, without cards:** a `World` chooser, a card per world, `What we set up` beside `What the scoring says`. The design's section 8 fixes the scope and section 9 leaves details to the builder; the client sees the stage before the next starts. Cost if wrong: rework where he wants it another way.
3. **Stage 1's gaps on small screens were closed in this stage.** The client reads on a phone. Cost: a little more work.
4. **The number of runs per world was fixed before looking** (the benchmark's own design: 5 per level plus 40 placed where they tell most) **and not topped up** after seeing which planted patterns showed. Adding runs until a pattern appears would be choosing the size by the result. Cost: several worlds read "not resolved", which is the truth at this size; the practice run's study with far more runs found the planted patterns.
5. **Where the scoring makes no comparison of a planted pair** (it compares a team with the two baselines only: 4 of the 10 planted pairs), the page says so in fixed words and invents no verdict. Cost: none.
6. **Costs are left out of the worlds' experiments.** The page shows none. Cost: none.
7. **What we changed after a first look is told in plain words,** with the settings' note word for word behind `More about this world`; the plain world's note (agents made more able) is carried by every world it applies to. The recorded notes use field names a reader cannot follow. Cost: more text on the card.
8. **The checker's pick among the three tries is shown as a second line under the tries' score** (`With the checker's pick: …`) with the sentence `The checker's pick is a ceiling: the best the tries could have done had they picked perfectly.`, never as a row of lights or a competitor. This follows the client's decision of 2026-12-24 (the checker's pick is a ceiling). It is new in `Practice run` too. Cost: none.
9. **The card shows a short part always and the rest behind a button.** The texts are too long for a phone card at once. Amended after the final review: a sentence that explains a visible pattern is always shown (decision 16). Cost if wrong: a reader misses detail one tap away.
10. **Every world opens at 13 steps; opening the card pauses the race, playing closes it; the card has a `Watch the race` button.** The builder's defaults where the plan was silent. Cost: small page changes.
11. **The data says which two setups each planted sentence is about,** so the page never reads a sentence's words to find out. Cost: none.
12. **A planted pattern about short tasks shows counts on the short tasks** (the first three levels, as the practice run's own check takes them) in place of task-length scores, which do not test it. Counts, no range, no verdict. Cost if wrong: one line in Agents get stuck.
13. **On the phone, the fixed honesty sentence stands above the lights in all runs;** the block `What we set up` follows the lights and scores. Cost: on a phone the planted sentences are a scroll away from the top.
14. **In all runs the `Changed after a first look:` line stands in the block too,** so that in Long conversations tire "seeing that order here confirms nothing" is in the same view as the scoring's verdict. Cost: none.
15. **On phones under 600 px the key's button is the word `Key` in the play bar** (spoken name `Key: what the marks mean`). It keeps the lanes and the honesty texts higher on a small screen. Cost if wrong: a less clear button than the full words.
16. **A new heading, `Also follows from our settings:`,** on the card's always-shown part and in the block `What we set up`, for sentences that explain something a viewer will see and that follows from our settings (final review, findings 1 to 4): why the manager leads in Agents get stuck, why the manager runs out of money on long tasks in Hard to choose and what a red ring means there, why the three tries are far ahead in Slips add up. Cost: a longer card.
17. **In a world whose checks mark no single step (Hard to choose), the caption "an answer passed the checks the agent can see, but it was wrong" is shown only once the whole answer has passed those checks.** The final fix round found the caption false there (in 207 of 210 runs the checks had failed the answer at that moment). The key and the lane's words there now say `wrong, but no check has marked it`. The other six sets are unchanged. Cost: none; it was a fault.
18. **Number checks on every set:** the two scripts of stage 1 now take every run folder, find rows by their on-screen names, and also compare every text a world shows with the settings and the notes file. Cost: about ten minutes of machine time per full check.

Working choices with no effect on the product (which builder ran when, how briefs were written) are in the board log.

### What changed in `Practice run`, which the client has already seen

- The header holds `World`.
- In all runs the fourth setup, `Manager + cheap workers`, is now the last row (it was third).
- The line `With the checker's pick: …` under `Three separate tries`, and its sentence, are new.
- On small phones the key is the word `Key` in the play bar.
- The bar with `Watch this run` stays at the bottom of the window on the big screen.

### Left for later

- **Captions:** in Hard to choose, when an answer passes the visible checks and is handed in at the same moment, the ending's caption comes before the "passed the checks" caption, both with the same time (9 of 51 such captions). Both are true; the order reads backwards. Found by the last re-check, after the one fix round.
- **Words:** in Hard to choose the sentence on what a red ring means also stands in all runs, where no step is ringed.
- **Not shown:** a failed check of the whole answer in Hard to choose is explained in words, not shown as an event of its own.
- **Not shown:** the scoring's line on whether the tasks are sound (`cannot tell: too few runs` in Hard to choose). The page shows the single agent's range there (below 3 to above 40), which tells a careful reader as much.
- **Not tried:** the page inside claude.ai on a real phone, real touch, a screen reader, browsers other than Chromium.
- **Layout:** at 1200×800 in a world the scores begin under the bottom bar until scrolled; at 900×690 with the device's own fonts two cards scroll a little inside their panel; an open panel may stay over the focused control after a rotation until focus moves.
- **Words:** the plain world's recorded note is not shown word for word in the other worlds it covers (the plain words are).
- **Code:** four small points in `orchbench/worlds.py` (a refused re-recording ends in a traceback and overwrites its experiment files first; two missing tests); helpers and colour constants written twice in the page's scripts.
- **Stage 1's list** (section 11) still holds for the redone `.r2` runs and the call targets under steps-given (stage 3).

### Checks on the page as sent (2026-12-25, PM's own run after the last fix)

- Exporter's and worlds' tests: 63 passed. Page unit tests: 80 passed. Page in a browser, phone and big screen, every set: all 1,427 checks passed.
- Numbers and texts against the run folders and settings, all seven sets: at the end of every race and in all runs, 53,301 values, 0 mismatches, all 3,360 runs seen; during races, 178,716 values, 0 mismatches. Each script was shown to fail on copies of the page with one thing changed (a number, a card sentence, a short-task count, a checker's pick line, an added sentence, a heading, a shown choice).
- Reviews: one per task (two tasks after one fix round each, one after a text fix), a review of the whole branch on the most capable model (no Critical; four Important, all fixed in one round), and a re-check of that round (all addressed). The whole-branch reviewer's own comparison of three worlds with `scores.json` and `results.jsonl`: 568 values, 0 differences.
- Nothing outside `orchestration-bench/` changed; the scoring and harness files are untouched; no real model was used.

## 13. As built: stage 3, the coding and Lean runs (2026-12-26)

The page: https://claude.ai/artifact/4e7AigzPPNzfVdDjU1QtXd (private to the client; the same page as stages 1 and 2; updated 2026-12-26 04:37 UTC, version `1798259860-341b`). It now holds eleven sets of runs, chosen with `Runs` in two groups: `Recorded runs` (`Practice run`, `Coding tasks`, `Coding tasks, steps given`, `Lean proofs`, `Lean proofs, steps given`) and `Practice worlds` (the six worlds). 4,320 runs, 230 files, about 16 MB.

### What the four new sets show

- **What they are.** 240 runs each (three setups, budgets $0.15 and $0.50, loose and tight, 3 to 9 steps, five tasks per level) on real tasks with real checkers: Python run in a sandbox on shown examples and hidden inputs; Lean 4 with our checker and a second kernel. The agents are simulated: a simulated agent hands in the task's own answer for a step, or one of the wrong versions made with the task. No model wrote anything.
- **A card** (`About these runs`): what the set is, how its runs were made, the fixed sentence `No model wrote this. A simulated agent hands in the task's own answer for a step, or one of the wrong versions made with the task.`, more behind `More about these runs`. In the two steps-given sets the card's first view says that the agents were told the steps and that the set is for diagnosis; the same sentence stands above the scores in all runs.
- **The panel `What it wrote`** (a button on each lane, or a tap on a step): the text that stood for one step of that lane at the race's moment, with `Step {k} of {n}`, `Try {k} of 3` in the three tries, `Version {k}`, what state the step is in, and what the agent (in a manager's lane: the manager) was first asked. The step shown has a thin white ring on the lane's map. The fixed sentence stands in the panel at all times.
- **A new mark:** a piece that is the task's own answer but that the final check does not count, because a step it builds on is wrong or missing (`right by itself, but a step it builds on is wrong or missing`). 357 steps in 147 runs end this way (Coding tasks 268 in 95, steps given 72 in 40, Lean proofs none, Lean steps given 17 in 12).
- **In all runs, in all eleven sets:** the scoring's own line `Are the tasks sound?` with its answer word for word. Where the scoring says `does not fall: do not trust: …` (tight, $0.50, in both coding sets) the line carries a warning sign.

### Decisions the PM took during the build, on the client's behalf

In the order taken. Each can be reversed; the cost if it is wrong is given.

1. **Code and proofs are set in IBM Plex Mono at 14 px,** an exception to the 15 px rule for reading text; the block scrolls sideways inside itself. A piece's lines are long and a phone is 390 px wide. Cost if wrong: small code on a phone.
2. **The chooser's label is `Runs`, with two headed groups** (was `World`). Coding and Lean runs are not worlds. Cost: a label the client saw in stage 2 changes.
3. **The two steps-given folders are sets of their own.** The client kept the diagnosis set (chat 2026-12-24). Cost: two more entries in the chooser.
4. **The panel shows the version standing at the race's time; there are no buttons to page through versions.** Moving the race's time does that. Cost if wrong: one more control later.
5. **The panel shows the lane's first prompt.** A piece cannot be read without the task. Cost: one more block in the panel.
6. **No syntax colouring.** No library, no build step. Cost: plainer code.
7. **In the four new sets a piece that a visible check passes counts as right during the race when its text is the task's own answer.** The checkers there do not say which pieces are right in the checks an agent can see; stage 1's rule would have shown right pieces as wrong 14,982 times. Cost if wrong: the count of right steps can fall when a team's run ends (in Coding tasks in 77 of 240 lanes, by up to 8 of 9), which a sentence behind `More about these runs` explains. The rule holds for simulated agents only; real models will need another.
8. **The new mark and its words** (above), so that a correct piece is never called wrong and the count of right steps stays the scoring's. Cost: one more line in the key of the sets that can show it.
9. **The scoring's line on whether the tasks are sound is shown in all runs of every set, word for word.** The page must not say less than the report where the report warns. Cost: the seven older sets gain a line.
10. **Which sentence of a set's card stands where** (first view, behind More, above the scores) **is set in `configs/set-notes.json`,** never in the page's code. Cost: none.
11. **`Every level has {n} runs of each setup.` / `Levels have different numbers of runs.`** is a sentence of the page, chosen from the counts in the data. Cost: one sentence in page code.
12. **The version line reads `Version {k}`** (the plan had `Version {k} of {n} so far`; k always equals n, and "of n" suggests earlier versions can be opened). Cost: none seen.
13. **New fixed words for states the plan did not name:** `Loading the text.`, `The texts could not be loaded.`, `Try again`, `Wrong, caught by a check`, `Wrong, caught by the final check`, `Nothing was handed in for this step.` (once the lane has ended; before that `Nothing handed in for this step yet.`), `What the manager was first asked` (in a manager's lane). Cost: words to change.
14. **In a try that no final check judged, a piece that builds on a wrong or missing step gets the new mark when the lane ends, and the try's count leaves it out.** Task 5's checks found that such tries kept their last marks: in 10 tries in 8 coding runs the try's count was too high (for example "4 steps right" where the true count was 0). It changes 23 pieces in 16 tries (Coding tasks 21, steps given 2). For these tries the mark is our own derivation from the task's dependencies, not a checker's word; on the coding tasks it agrees with every recorded final check. Cost if wrong: in Lean, steps given, the real checker counted a piece over a wrong step in one judged run, so the rule could undercount an unjudged Lean try; none exists today.
15. **The `do not trust` line has a warning look** (a sign, heavier weight, a red rule; never colour alone), set by a flag from the scoring output by the scoring's own rule. Cost: a look to tone down.
16. **The step the panel shows has a thin white ring on the map.** Cost: one more mark; the panel's step line explains it, the key does not.
17. **On a low screen (a phone on its side) the panel's heading, `Close` and the fixed sentence stay in place while the rest scrolls.** The plan requires the sentence in view wherever a piece's text is shown. Cost: less room for the text there.
18. **Stage 2's three weak points were closed in this stage:** in every set the caption that an answer passed now comes before the caption of how the lane ended (16 captions read backwards before); the red ring sentence begins `In a race, a red ring on a step here means only …`; Hard to choose at 1200×800 has a `More below` tab.
19. **The full screen lane has its own button in the four new sets** (a tap on the map opens the panel there). Cost: a sign without visible words (it has a title and a spoken name).
20. **The independent checks were extended to every set and to every text the panel can show,** with a new script for the texts. Cost: about 25 minutes of machine time per full check.

Working choices with no effect on the product are in the board log.

### What changed in the seven sets the client has already seen

- The header's control is `Runs`, with the groups `Recorded runs` and `Practice worlds`.
- In all runs: the line `Are the tasks sound?` with the scoring's answer, and under the lights `Every level has {n} runs of each setup.` or `Levels have different numbers of runs.`
- In every set the caption that an answer passed comes before the caption of how the lane ended, where both fall at the same moment.
- The red ring sentence on the Hard to choose card is plainer.
- On the phone a failed load's message no longer covers Play; in `Practice run`, loose, $0.50 at 1200×800 the last verdict no longer sits under the bar; after a choice of kind or money in all runs the page no longer jumps.

### Left for later

- **Sideways phones under 844 px wide:** in the three tries the panel opens with about one line of the text in view, and a swipe that starts on the code moves it only inside its small window. Everything is reachable. The browser check for "3 lines on opening" skips those sizes for every lane, not only the three tries.
- **Where no map fits above the panel** (360×640, a phone on its side, the first prompt open on a phone) the white ring is not seen.
- **On the phone the open panel hides** the captions, the outcome words and the money.
- **A texts file that fails to load at the race's start is silent** until a step has a text; reopening the panel tries again.
- **In the sets with hidden steps the first prompt says the split is up to the agent,** while the pieces shown are the task's own steps; the reason is behind `More about these runs` and in the fixed sentence.
- **`No model wrote this.` on a card** has nothing to point at there (the words were fixed by the plan).
- **In Hard to choose at 1200×800** the `More below` tab covers a small part of the one visible row of lights and looks pressable.
- **The checks during a race** read 12 moments per lane from what the page reports it drew; whether there was room for a "passed" caption is judged from the page's marks; in the seven older sets states between the last moment read and the end go unread there (the end-of-race check reads the end).
- **Code:** `orchbench/viewer.py`'s timeline function is long and nested; a call with no check takes the step of the next call's check (does not occur in the recorded runs); `viewer/js/core.js:16` picks a file's prefix by the number of key parts.
- **Not tried at all:** the page inside claude.ai on a real phone, real touch, a screen reader, browsers other than Chromium.

### Checks on the page as sent (2026-12-26, PM's own run on commit `10efa42` after the last fix)

The page was built from commit `10efa42` with the eleven-set command of `CLAUDE.md` section 5 (4,320 runs, 230 files, 16,249,592 bytes, no file over 1 MB) and every check of that section was run on that build:

| Check | Result |
|---|---|
| Exporter's and worlds' tests | 84 passed |
| The page's unit tests | 103 passed |
| The page in a browser, phone and big screen, every set (`browser.js`) | 4,256 checks, all passed |
| End of race and all runs against the run folders (`numbers.js`) | 80,229 values (practice run 36,049; worlds 26,540; the four new sets 17,640), 0 mismatches |
| During races against the logs (`mid.js`) | 285,402 values (seven older sets 222,794; the four new sets 62,608), 0 mismatches |
| Every text the panel shows against the logs and `texts/` (`texts.js`) | 494,366 values (coding sets 246,250; Lean sets 248,116), 0 mismatches |

- A value in `texts.js` is one part of one reading of the panel (about nine parts per reading), so the 494,366 values are about 55,000 readings.
- The builders showed each new check failing on a copy of the page with the thing it guards broken (17 broken copies in Task 5, more in each fix round); the reviewers made broken copies of their own. These were not repeated in the PM's run.
- Nothing outside `orchestration-bench/` changed in this stage.
- The whole-stage review (most capable model) found nothing critical and nothing false on screen; its three important findings and six of its small ones were fixed in one wave and re-checked on the page; two small points found by that re-check are under "Left for later" (sideways phones).

