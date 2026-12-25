# Independent check of the repaired scoring

**Verdict.** SOUND WITH LIMITS. I found no bug in the code, and the 50% scoring holds on most of 41 unfamiliar curves. "Wrong winners near 0" is not general: a success rate that jumps between two rungs gets a false winner 5% of the time at 20 runs per rung and 10% at 100, against 3% allowed. FEW_RUNS could honestly be 1.0 up to about 20 runs per rung for curves without such a jump, but not at 100. That recovers only 3 to 7 points of power.

**What I ran**
- 41 curves of my own: heavy tails, budget run-out, whole and fractional retries, ceilings, single jumps, mixed task types, best-of-k, start-up costs that rise then fall, and staircases.
- 300 repeats per curve at 5, 20 and 100 runs per rung.
- Pairs: 12 of those shapes at one crossing (66 unlike pairs), and shifted by 0.25, 1 and 2 rungs. 200 repeats, re-paired four ways, at the 0.975 level.
- 5 + 40 placed: 100 repeats on the 12 shapes, each at two places.
- My batch code agreed with `Fit.crossing` and `compare` in all 60 trial experiments.

**1. Code and claims**

No bug found in the diff. Rounding in `compare` cannot create a winner; it can only hide one under 0.05 rung.

The plan's "Now" and "First fit" columns, the 13 of 16 marks and the "needed" runs I checked all match the summary files. Four things do not hold up:
- **The reason given for FEW_RUNS is backwards.** The code and plan say the extra quarter "is for few" runs. In my tests 1.0 is enough at 5 runs, and the extra is needed most at 100, where no considered curve is quite true.
- **There is a second widening the over-caution discussion leaves out.** The "rungs off any smooth curve" guard also fires on smooth truths. It cut trust in 34% of experiments at 5 runs, 38% at 20 and 51% at 100. Removing it lowers average coverage by 0.7 to 1.4 points.
- **Some plan figures have no code or data in the repo that I could find:** the 30 random curves, the "From the weights" column, and the lower bounds on scatter (1.5, 1.1 and 7 rungs).
- **One figure disagrees with the plan's own study.** The plan says a half-rung gap at a fall of 1 per rung is resolved "7 to 17% at 100 to 400 runs". Study E has 20% at 100.

**2. Does the 95% interval of the 50% crossing hold the truth?** (FEW_RUNS 1.25)

| Runs per rung | Average | Lowest | Curves under 90% | False winner, equal crossings: average / worst pair | Pairs over 3% |
|---|---|---|---|---|---|
| 5 | 98.5% | 94.0% | 0 of 41 | 0.2 / 1.1% | 0 of 66 |
| 5 + 40 | 97.9% | 92% | 0 of 24 | 0.35 / 2.2% | 0 of 66 |
| 20 | 97.3% | 83.0% | 2 of 41 | 0.7 / 5.1% | 2 of 66 |
| 100 | 96.8% | 56.3% | 2 of 41 | 0.4 / 9.9% | 1 of 66 |

- **The two failing curves** jump between rungs: 0.95 to 0.3 at 14 steps, and whole retries under a cap. Most misses are tiny: median 0.03 to 0.07 rung, largest 0.63.
- **The worst pair** is a 0.8 ceiling against that jump. I repeated it with the real `compare` and fresh draws: 14 of 300 false winners at 20 runs, 30 of 300 at 100.
- **Setups 0.25 rung apart:** the wrong one was named at most 0.8%, 1.8% and 0.8% of the time at 5, 20 and 100 runs.
- **The 80% crossing is much weaker.** Coverage averages 96.8, 93.9 and 90.7% at 5, 20 and 100 runs, and the lowest curve falls to 82, 51 and 6%. The report still prints a "Better at 80%" winner. I did not measure how often that is wrong.

**3. What the caution costs**

Chance of naming the right winner, average of 11 shapes (jump curve left out):

| FEW_RUNS | 5 runs: 1 / 2 rungs apart | 5 + 40: 1 rung | 20 runs: 1 / 2 | 100 runs: 1 / 2 |
|---|---|---|---|---|
| 1.25 (now) | 4 / 22% | 24% | 27 / 54% | 56 / 81% |
| 1.1 | 6 / 26% | 27% | 31 / 58% | 60 / 84% |
| 1.0 | 7 / 28% | 29% | 34 / 60% | 62 / 86% |
| 0.8 | 10 / 34% | 33% | 40 / 67% | 68 / 89% |

What a lower value does to the marks (all 41 curves and 66 pairs; for 5 + 40, 24 curve placements):

| FEW_RUNS | Average coverage at 5 / 5 + 40 / 20 / 100 | Pairs over 3% at 5 / 5 + 40 / 20 / 100 | Worst pair at 20 / 100 |
|---|---|---|---|
| 1.25 | 98.5 / 97.9 / 97.3 / 96.8% | 0 / 0 / 2 / 1 | 5 / 10% |
| 1.0 | 97.1 / 95.8 / 95.3 / 94.2% | 0 / 2 / 9 / 9 | 10 / 24% |
| 0.8 | 94.7 / 93.4 / 91.8 / 90.1% | 0 / 22 / 23 / 18 | 17 / 41% |

- **1.0 is defensible up to about 20 runs per rung, 5 + 40 included, only if jumps are accepted as a known miss.** Every pair over 3% there involves the jump curve. On the author's own 14 hostile and uneven curves (200 repeats), 1.0 averages 95.7% at 5 runs and 95.3% at 20, lowest 90%.
- **Not at 100 runs.** Three pairs without a jump also exceed 3%, and the author's "uneven, shallow" curve falls to 87.5%. Even 1.1 gives 89.5% there.
- **0.8 is not honest** beyond 5 runs.
- **The gain is small.** Going to 1.0 saves about 20% of runs. That is by scaling the threshold, not simulated. Most of the lost power comes from refusing to assume a curve shape: on a fall of 1 per rung, the plan's own need went from 26 to 84 runs per rung, and 1.0 would bring that only to about 67.
- **I would keep 1.25.** If it is lowered, the choice needs fresh curves, since mine have now been used to judge it.
- **A better use of effort is a margin.** Naming a winner only when the interval clears 0.25 rung cuts the worst false winner from 10% to 0.5% at 100 runs, and from 6% to 2.5% at 20 (one-sided). One-rung power then falls from 53 to 41% and from 26 to 13% (12 shapes).

**4. Existing run folders** (copied first)
- `practice-code-given`, `practice-lean` and `practice-toy` (1,840 runs with placed extras) pass the audit, and their scores match the stored `scores.json` exactly.
- The replay catches wrong placement. The toy folder placed by the older fit gives 6 problems, and a deliberately wrong chooser gives 16.
- Old folders without extra runs still score, as the plan implies.

**Not checked**
- The test suite, which I did not run.
- Wrong winners at the 80% crossing.
- Cost intervals, except that stored scores reproduce.
- `falls_with_steps` and the "firm" level.
- Ladders other than the 8-rung one, in simulation.
- Studies A, B, D and E, which I did not rerun.

Worst-pair figures carry about 1 to 2 points of error. I changed nothing in the repo.

## To fix

- Plan 1.9, known misses: add that a success rate which jumps between two rungs gets a false winner about 5% of the time at 20 runs per rung and 10% at 100 (mark: 3%), and that its 50% interval held the truth only 83% and 79% of the time. Alternatively, require the interval to clear about 0.25 rung before naming a winner; that brought the worst case to 2.5% and 0.5%, but cuts one-rung power from 26 to 13% and from 53 to 41%.
- score.py FEW_RUNS comment and plan 1.9: the stated reason ('the quarter more is for few' runs) is contradicted by the tests. 1.0 suffices at 5 runs; the extra is needed most at 100 runs, where no considered curve is quite true. Correct the reason, and mention that the misfit guard also widens intervals in 34 to 51% of experiments.
- report.py 'Better at 80%' column names a winner although 80% intervals held the truth as rarely as 51% of the time at 20 runs per rung and 6% at 100 on my worst curve. Show the ratio without a winner, or measure wrong winners at 80% first.
- Plan 1.9: the 30-random-curves table, the 'From the weights' column and the scatter lower bounds (1.5, 1.1, 7 rungs) have no code or data in the repo that I could find. Commit the script and results, or mark them as not reproducible.
- Plan 1.11: '7 to 17% at 100 to 400 runs' for a half-rung gap at a fall of 1 per rung disagrees with study E's own 20% at 100 runs. Correct it or explain the difference.
