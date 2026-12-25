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

In the lane of the three tries each try's name is over its own map. On a phone its money is on the line of the name, at the right, and the outline of the checker's pick goes around the name too.

### What each mark means

| Mark | Meaning |
|---|---|
| Dim ring | a step not yet right |
| Disc in the team's colour | a step that is right |
| Disc with a thin red ring | it passed the checks an agent can see, but is wrong |
| Red cross on a step | a check caught it, or it broke at the final check |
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

The race has a key to these marks: the button `What the marks mean`, beside the play bar on the big screen and just above it on a phone. The key has one entry for each mark of the race in the table above, with a sample drawn by the lanes' own brushes and a few words (`Race.marks` in `viewer/js/draw.js`). `viewer/test/browser.js` reads the table above and fails if the key and the table name different marks. On the big screen the key lies over the captions and results beside the lanes, never over a lane; on a phone it lies over the lower lanes, on the play bar. The race goes on under it. It is not offered inside a phone's full screen lane.

The log holds a call's cost once, at its end. While a call is running, the dollars shown, in the lane, in the list and as the burning line, are that cost spread evenly over the call.

"Out of money" with money left: a call is refused when the money left could not pay for its question and the shortest reply a call must allow for, so a little usually remains. In the three tries the rest is the 5% kept for picking a try, plus what each try had left. Of the 94 such runs in `runs/practice-toy`, all hold the 5% untouched ($0.025 of $0.50, $0.10 of $2.00) and up to $0.020 more, so the lane does not say that all of it was kept for the pick.

### Fixed words

- Badge, on both views and in a full screen lane: `Simulated agents`. Its note: `Every agent here is simulated, with an ability we chose. Nothing on this page says which setup is better with real models.` If the data is not from simulated agents, the badge reads `Recorded runs` and opens nothing. The data decides this, not the page.
- Outcomes: `Finished`, `Handed in a wrong answer`, `Out of money`. Setups: `Single agent`, `Manager + workers`, `Three separate tries`, `Manager + cheap workers`.
- Under `What the scoring says`, in the report's own words: `"Not resolved" means these runs cannot tell, not that the two are equal.` Where `scores.json` has notes on a setup, they follow its verdict, there and in the table: `The scoring's note: organisation and model choice together.`
- If the index does not load: `The recorded runs could not be loaded. Reload the page.` The badge and the empty race are then hidden.
- By the map, when the run hid the steps: `Agents are not shown these steps.`
- Only the scoring's own verdict text may say that a setup is better or worse. No caption or label does.

### Keyboard and screen readers

- Space plays and pauses; the left and right arrows move the time by 2%. In all runs the arrows move among the lights, Enter watches the chosen run, Escape lets it go.
- The note is a small panel after its badge. Its button, the badge or Escape closes it, and the focus returns to the badge. The key to the marks works the same way, from its own button, and only one of the two is open at a time. Escape closes the note first, then a full screen lane.
- Every control has a name and shows a 2 px ring in `--ink` when reached by keyboard.
- The maps are pictures, so each lane also has a text: the team, the steps right (for the tries, each try's too), red rings and the crosses of a failed final check in words (`1 step looks right but is wrong`), each try that stopped as `out of money`, the warning under the map (`Try 1: too little left for the next call`) while it shows, and once over the outcome, the try handed in and the checker's pick. The brief cross for a wrong answer caught during the race is not in this text; a caption may tell of one in a lane, not of each. The text changes at most once a second while playing, so at 4 times the speed it can miss a warning, and at once on a pause or a jump. It is not read out by itself; the captions are.
- All runs has a table of how the runs ended, with the scoring's verdicts and notes (`Show as a table`).
- Contrast on `--bg`: ink 16.9, dim 5.7, the teams 11.2, 11.0, 7.6 and 7.2, red 6.5. The target is 4.5. `viewer/test/browser.js` measures two kinds of text, on both screens, and the lowest of each is 5.7. Page text: as styled, in a race, at its end with the note open and with the key open, in a phone's full screen lane, and in all runs with the table. Words drawn in the maps (`manager`, `Try 1, handed in`): colour and transparency as drawn, against `--bg`, at the start, half way and the end of one race of every kind, budget and level, finished and unfinished lanes included. All runs draws no words in its picture. Not measured: words against a light or line that may pass behind them, and text while it fades in.

### Reduced motion

The race opens paused and plays only when asked. Nothing pulses, flickers or sparks, and all runs shows its settled state at once.

### Number check

Two scripts, both of 2026-12-25, compare what the built page shows with the run folder. Neither takes an expected value from the page's code or data files.

- **Ends of races and all runs:** `node viewer/test/numbers.js build/viewer runs/practice-toy` (about 3 minutes): **30,201 values compared, 0 mismatches.**
- **During a race:** `node viewer/test/mid.js build/viewer runs/practice-toy` (about 20 seconds): **30,007 values compared, 0 mismatches.**

#### Ends of races and all runs

The script works out every expected value itself from `results.jsonl`, `scores.json`, `report.md` and, for the count of each try, the run's own log; it uses the built page by its controls, and reads the screen.

One thing comes from the page's own state: where the lights of all runs lie, and how many there are. The script clicks every one, reads which run it is, and requires that every run of `results.jsonl` is met exactly once, which backs the count up.

Compared:
- All 1,840 runs at the end of a race, on the big screen: steps right, outcome sentence, outcome, dollars and time in the list, dollars left, and the screen reader text. 1,575 were reached by the race's own buttons, the rest through their light in all runs. On the phone, one task for each kind, budget and level: steps, outcome sentence, screen reader text.
- The caption of how a lane ended, in every race above, on both screens: time and dollars of a finished run, steps right and step count of a run out of money, and for a wrong answer that the caption says so (it has no number). 2,674 captions compared. For 193 more lane ends the page shows no caption, because it keeps captions apart; every race showed at least one.
- Three separate tries: the final count of each try, 924 lanes. The page gives it as a number only in the text for a screen reader; on the map it is the number of lit steps. The expected count is the pieces of the try's last proposal that the log's `result` lines match with a step.
- All 1,840 lights: each run has exactly one, and its sentence gives the right outcome, dollars, time and share finished.
- All four fields, on both screens: runs, finished, wrong answers and out of money for each setup and level, the score texts, the verdict texts, the scoring's notes on setups (beside the verdicts and in the table), and the sentence on "not resolved", which must also be in `report.md`.

The very first run of `numbers.js` reported 78 mismatches (77 runs met twice as a light, and so 77 not met). They came from the script, not the page: it clicked where the lights had been before the rows were laid out again. It now asks for the places again; nothing on the page was changed.

#### During a race

`mid.js` opens the first three tasks of every kind, budget and level that the three main setups ran, once with each kind of manager in the second lane: 384 runs, 96 of each setup. It moves the timeline to 12 moments of each race and reads the big screen. 5,085 of the lane readings are of a lane still running, the others of one already over beside it.

Compared:
- steps right: the pieces that, when last checked before that moment, were `ok` and matched the step; of the three tries, the best one's
- dollars spent and dollars left: the cost of every call in the log up to that moment, that of a call under way spread evenly over it, as the page does
- the clock and the time beside the dollars
- the number in `{n} workers were on different steps at once` and the time in front of that caption, against the first moment at which workers' calls on different steps overlap in the log: 55 captions. In 40 more lanes workers overlapped and the page has no such caption, because it keeps captions apart.

The page's data holds times to 0.01 s and dollars to 6 places. So a moment is moved to the nearest place on the timeline that is at least 0.02 s from every call, check and full second, and an amount within $0.00005 of half a cent may be rounded either way.

It was tried on three broken copies of the page, and reported each: money 3% too high (4,710 mismatches), checks and calls counted 3 s late (1,468), one worker too many in the caption (55).

#### What neither script checks

- the state of single steps during a race (only how many are right), and where the agents are
- during a race: the runs not among the 384, the phone, each try's own count, and the fuses of single tries
- the captions of other moments before a lane's end and the time in front of them, and what a caption says of the pick of the tries
- the marks for the try handed in and the checker's pick
- where lines, bars and lights are drawn (only the numbers in words)
- the recorded data itself: a mistake in `results.jsonl` or `scores.json` would show on the page unchanged

The first four are covered by the exporter's and the page's own tests, not by an independent reading of the logs.

#### The checks themselves

`numbers.js` was tried on a copy of the page with five wrong numbers put in (dollars, steps right, a score, a finished count, a verdict): it reported all five. After the check was widened it was tried on two more copies. In one, a run's dollars and one step of one try were changed in the data: it reported both, the dollars in the caption too. In the other only the caption's count of steps was made wrong: it reported all 288 captions of runs out of money. With the notes came one more copy, with a word of the note changed: it reported the note beside the verdict and in the table, for all four fields on both screens (16).

### Known to be weak

- Tested only in Chromium. Never tried with real touch or with a real screen reader.
- Maps of 40 steps are dense on a phone, most of all the three tries; the full screen helps.
- "Loose" and "tight" are not explained on the page.
- On a phone the scores and verdicts of all runs are below the first screen, and some levels are off to the side until scrolled.
- The team colours are lighter than the chart validator's band for dark screens; kept on purpose (`specs/style.md`).
- With no network the page uses the device's own fonts.
