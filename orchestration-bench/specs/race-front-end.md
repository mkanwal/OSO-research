# The race: a front end for watching recorded runs

**Status:** design, waiting for the client's approval. Nothing is built. A builder check read it against the run folder on 2026-12-25; its five questions are answered in 5.1, 5.3 and 7 as the PM's calls.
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
