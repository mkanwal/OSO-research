# A simpler score: average number of rungs passed

**Verdict.** Adopt with changes. The gain is real: about 49 runs per rung instead of about 175, or 2.4 times fewer once both tests get the same false-winner rate. But the trial's error is too small at 5 to 10 runs, and the sum can crown a setup that is worse on every hard rung.

**What the score means.** Give a setup one task at each of the eight rungs under the cap: the score is how many it finishes on average. It counts a 3-step task as much as a 40-step one, so it measures how much of this ladder a setup covers, not the hardest task it can do.

**1. The trial is right; the comparison is only partly fair.**
- My own code gives 49 runs per rung (trial: 49). For single against best_of_3 at 5 runs it gives 81% right (trial: 81%).
- On the same draws and level, `score.compare` needs about 175 and names 5.6% right.
- `compare` is very cautious: 0 to 1.5% false winners where 2.5% is allowed. Loosened to 2.5% on identical setups, it needs about 120. So about 2.4x is real gain and the rest is caution.
- One rung apart on 0.95^steps is only 0.76 in the sum, because the ladder cuts the curve off.
- The sum is not better everywhere. At 5 runs, slope 4, one rung apart, `compare` is right 26%, the trial 22%, and the sum with the safer error below 10%.

Runs per rung for an 80% chance (level 0.975, even runs; sum uses the safer error):

| Curve | Sum: 0.5 / 1 / 2 rungs | Crossing now: 0.5 / 1 / 2 |
|---|---|---|
| 0.95^steps | 187 / 49 / 14 | not reached (20% at 320) / ~175 / ~60 |
| slope 1 | 83 / 22 / 7 | over 160 (20% there) / ~80 / 20 |
| slope 2 | 43 / 13 / 5 | over 160 (70% there) / ~30 / ~9 |
| slope 4 | 26 / 10 / 5 | ~65 / ~12 / 5 |

Crossing figures: 400 repeats, read between grid points.

**2. Error.** The sum has no bias with even runs. I searched 500 pairs with equal sums, a quarter identical. Worst two-sided false winners, 2.5% allowed:

| Runs per rung | 5 | 10 | 20 | 40 | 100 |
|---|---|---|---|---|---|
| Trial's error | 4.0% | 3.4% | 2.9% | 3.0% | about 2.7% |
| Divided by runs - 1 | 2.2% | 2.5% | 2.7% | not extracted | 2.7% |

- One-sided (1.25% allowed), the trial's worst is 2.1% at 5 runs; the safer error's is 1.1%.
- The worst case is a curve flat near 50%. **The smallest fix is to divide by runs - 1 instead of runs.** It also holds at stricter levels (0.21% where 0.2% is allowed).
- The +0.5 must stay. Without it the worst was 6.1%.
- Rungs where all or no runs finish are safe but costly. On steep curves false winners are near 0% and power is lost.
- Optional: pool neighbouring rungs whose rates tie or rise, inside the error only. At 5 runs, slope 4, right winners go from 10% to 56%. Its worst was 2.0% two-sided, but 1.9% one-sided.

**3. Placed runs.**
- `next_rung` (5 + 40) shifts one setup's sum by at most 0.06 rung on the seven curves tried. With the safer error, false winners were about 2.7% on the two flattest.
- Placing each setup by its own variance is worse: bias up to +0.16 and false winners up to 4.9%.
- The best placing I tried uses one shared placement for both setups, at the largest summed p(1-p). Bias in the difference largely cancels (at most 0.03).
- It saves little: nothing at one rung, 4 to 14% at half a rung (up to about 20% with the pooled error). **Use even runs.**

**4. Where it misleads.** Finish rates at 3, 4, 6, 9, 13, 19, 28, 40 steps:

| Pair | Sum | 50% crossing | Sum names A at 40 runs |
|---|---|---|---|
| A 1, 1, 1, .95, .8, .45, .1, 0; B .7, .68, .66, .63, .6, .56, .52, .3 | 5.30 v 4.65 | 18 v 29 | 65% |
| Our practice world "hard to choose": A checker's pick; B manager | 5.01 v 4.57 | 16 v 22 | 40% |
| A 1, 1, 1, 1, 1, .98, .95, .9; B 1, 1, .98, .95, .9, .8, .7, .55 | 7.83 v 6.88 | both over 40 | 100% |
| A .45, .38, .3, .2, .1, .05, 0, 0; B .2, .15, .1, .05, 0, 0, 0, 0 | 1.48 v 0.50 | both under 3 | 100% |

- In the last two the sum is right and the crossing is blind.
- In the first two a customer wanting the hardest work would reject "A wins". A is reliable up to about 13 steps, and only B gets anywhere at 28. The honest verdict is "mixed".
- Fix: name a winner only if its sum over 13 to 40 steps is not below the rival's. In pair 1 at 40 runs, wrong wins fall from 65% to 0%. No power was lost on any 0.95^steps or slope 1 and 2 shift tried. The cost: a setup better only on easy tasks is named about half as often.
- Rung choice: "checker's pick" against single flips from -0.25 to +0.15 when the 40 is dropped. A flat-against-steep pair goes from +0.25 to -0.02 when a 60 is added. Among 1,500 random pairs, dropping 40 flipped 2.3% and adding 60 flipped 0.7%, none with a gap over 0.5. One rung can move a gap by up to 1.

**5. Repeats and matching.** Difficulty spread of 1 or 2 in log-odds, meaning same-task correlation 0.17 or 0.39.
- Five runs on each task, treated as independent: false winners 8 to 9% (spread 1) or 16 to 19% (spread 2). Keep one run per task, or take the error by task.
- `run_id_of` in `run.py` gives every setup the same task files, so runs are already matched. Both scores ignore this. That is safe but wasteful: false winners fall to 0.4 to 1.4%.
- Subtracting the matched covariance saves about 15% (spread 1) or 35% (spread 2) of runs. At 40 runs, right winners rise from 71% to 78% or 89%. False winners stayed at 2.8% or less.

**6. Recommendation: adopt with the changes listed.**

**Not checked:** real agents or real difficulty spread; void runs; a worst-case search for the matched or pooled errors; the mixed rule with placed runs; more than two setups beyond stricter levels.

## To fix

- In the error, divide each rung's (wins+.5)/(runs+1) variance by runs - 1, not runs. The trial's version gives up to 4.0% false winners at 5 runs where 2.5% is allowed; the fix gives 2.2%.
- Name an overall winner only if its sum over the hard rungs (13, 19, 28, 40) is not below the rival's; otherwise report 'mixed' and say which setup leads on easy and on hard rungs. Without this the sum names the setup that is worse on hard tasks 65% of the time at 40 runs in one pair, and 40% in our own practice world 'hard to choose'.
- Do not call the score 'hardest task achieved'. Say it is the number of these eight rungs finished on average, show the finish rate per rung beside it, and never compare scores across different ladders.
- Fix the rungs before any run. State the verdict without the 40 rung too, and treat a gap under 0.5 as depending on the ladder.
- Spread runs evenly. If extra runs are placed, use one shared placement for both setups; never place each setup by its own variance (false winners up to 4.9%).
- Keep one run per task per setup. If tasks are repeated, take the error by task, since treating repeats as independent gave 8 to 19% false winners.
- State the gain as about 49 against about 175 runs per rung, of which about 2.4 times is real and the rest is the present test's extra caution.
- Worth adding, not required: use the matching already in the design (same task files for every setup) by subtracting the covariance; it saves about 15 to 35% of runs if task difficulty varies.
