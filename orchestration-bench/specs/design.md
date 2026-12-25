# OSO experiment: design record

**Owner:** UI/UX Engineer (reports to the Implementation Lead). How the Designer's look (`specs/style.md`) is applied to screens: on-screen wording, interaction and accessibility (WCAG 2.2 AA). Mockups go to the client as decision cards before significant builds.

## The race front end (`viewer/`), stage 1

Built 2026-12-25 from `specs/race-front-end.md`, in the Night circuit look of `specs/style.md`. Pictures: `docs/race/`. Two views: **The race** (one task, three setups) and **All runs** (every run of one kind and budget).

### Layouts

| | Phone, under 900 px | Big screen, from 900 px |
|---|---|---|
| The race | Three lanes above one another, then the caption, a play bar that stays at the bottom, then the choices. A tap opens a lane on the full screen, with its own Close, badge, caption and play bar | Three lanes above one another, all in view. Beside them the caption and a list of each setup's result, dollars and time |
| All runs | Key, then the lights, which scroll sideways inside their own box while setup names and the marks all, half, none stay. Below: scores, verdicts, choices | Lights and scores on one axis of levels. Key and verdicts beside them, choices below |

The page itself never scrolls sideways. Every control is at least 44 px.

### What each mark means

| Mark | Meaning |
|---|---|
| Dim ring | a step not yet right |
| Disc in the team's colour | a step that is right |
| Disc with a thin red ring | it passed the checks an agent can see, but is wrong |
| Red cross on a step | a check caught it, or it broke at the final check |
| Bright light, with a ring that closes | an agent at work on that step; the ring is how far its call has come |
| Hollow light | its answer is being checked |
| Bright light without a ring | a call that named no step |
| Ring beside the map | the manager |
| Burning line | the money left; the tries have one each. It flickers when a call is refused for lack of money |
| Outline around a try | the try the checker would have picked, when another was handed in |
| Small marks under the timeline | the moments of the captions, in their team's colour |
| All runs: bright light, light with a red cross, faint light | finished, handed in a wrong answer, out of money |
| All runs: line through a row | the share that finished at each level |
| All runs: bar under the rows | the range of the score; a dot is its middle, shown only where the range is narrow; an arrow means it goes on past the levels |

### Fixed words

- Badge, on both views and in a full screen lane: `Simulated agents`. Its note: `Every agent here is simulated, with an ability we chose. Nothing on this page says which setup is better with real models.` If the data is not from simulated agents, the badge reads `Recorded runs` and opens nothing. The data decides this, not the page.
- Outcomes: `Finished`, `Handed in a wrong answer`, `Out of money`. Setups: `Single agent`, `Manager + workers`, `Three separate tries`, `Manager + cheap workers`.
- By the map, when the run hid the steps: `Agents are not shown these steps.`
- Only the scoring's own verdict text may say that a setup is better or worse. No caption or label does.

### Keyboard and screen readers

- Space plays and pauses; the left and right arrows move the time by 2%. In all runs the arrows move among the lights, Enter watches the chosen run, Escape lets it go.
- The note is a small panel after its badge. Its button, the badge or Escape closes it, and the focus returns to the badge. Escape closes the note first, then a full screen lane.
- Every control has a name and shows a 2 px ring in `--ink` when reached by keyboard.
- The maps are pictures, so each lane also has a text: the team, the steps right (for the tries, each try's too), red rings and crosses in words (`1 step looks right but is wrong`), and once over the outcome, the try handed in and the checker's pick. It changes at most once a second while playing, and at once on a pause or a jump. It is not read out by itself; the captions are.
- All runs has a table of how the runs ended (`Show as a table`).
- Contrast on `--bg`: ink 16.9, dim 5.7, the teams 11.2, 11.0, 7.6 and 7.2, red 6.5. The lowest of any text on the page is 5.7; the target is 4.5.

### Reduced motion

The race opens paused and plays only when asked. Nothing pulses, flickers or sparks, and all runs shows its settled state at once.

### Number check

2026-12-25, `node viewer/test/numbers.js build/viewer runs/practice-toy`: **25,515 values compared, 0 mismatches.** The script works out every expected value itself from `results.jsonl` and `scores.json`, uses the built page by its buttons, and reads the screen.

Compared:
- All 1,840 runs at the end of a race, on the big screen: steps right, outcome sentence, outcome, dollars and time in the list, dollars left, and the screen reader text. 1,575 were reached by the race's own buttons, the rest through their light in all runs. On the phone, one task for each kind, budget and level: steps, outcome sentence, screen reader text.
- All 1,840 lights: each run has exactly one, and its sentence gives the right outcome, dollars, time and share finished.
- All four fields, on both screens: runs, finished, wrong answers and out of money for each setup and level, the score texts and the verdict texts.

The first run reported 78 mismatches (77 runs met twice as a light, and so 77 not met). They came from the script, not the page: it clicked where the lights had been before the rows were laid out again. It now asks for the places again; nothing on the page was changed.

Not checked against the run folder by this script:
- anything during a race: steps right, money and clock before the end, the state of single steps, where the agents are
- the captions and their numbers, the marks for the try handed in and the checker's pick, and the count of each try
- where lines, bars and lights are drawn (only the numbers in words)
- the recorded data itself: a mistake in `results.jsonl` or `scores.json` would show on the page unchanged

The first two are covered by the exporter's and the page's own tests, not by an independent reading of the logs.

The script itself was tried on a copy of the page with five wrong numbers put in (dollars, steps right, a score, a finished count, a verdict): it reported all five.

### Known to be weak

- Tested only in Chromium. Never tried with real touch or with a real screen reader.
- Maps of 40 steps are dense on a phone, most of all the three tries; the full screen helps.
- "Loose" and "tight" are not explained on the page.
- On a phone the scores and verdicts of all runs are below the first screen, and some levels are off to the side until scrolled.
- The team colours are lighter than the chart validator's band for dark screens; kept on purpose (`specs/style.md`).
- With no network the page uses the device's own fonts.
