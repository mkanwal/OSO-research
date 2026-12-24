# Practice run with simulated agents

It tests the measuring, not the setups. **It cannot show which way of organising agents is better**: every agent here is simulated, with an ability we chose. A simulated manager's good plan is also exact and complete, which a real one's will not be. The money is invented too.

## Marks: 10 of 16 met

| Study | Mark | Got | Met |
|---|---|---|---|
| B | toy runs match the exact formulas within 3 standard errors | 64 of 64 comparisons | yes |
| A | practice-toy: audit clean, no voids, verdicts and piece statuses as sent | 1840 runs, 0 problems, 0 voids, 0 wrong among 45605 verdicts and 307450 statuses | yes |
| A | practice-code: audit clean, no voids, verdicts and piece statuses as sent | 240 runs, 0 problems, 0 voids, 0 wrong among 2954 verdicts and 5981 statuses | yes |
| A | practice-code-given: audit clean, no voids, verdicts and piece statuses as sent | 240 runs, 0 problems, 0 voids, 0 wrong among 2696 verdicts and 3762 statuses | yes |
| A | practice-lean: audit clean, no voids, verdicts and piece statuses as sent | 240 runs, 0 problems, 0 voids, 0 wrong among 2774 verdicts and 7840 statuses | yes |
| A | practice-lean-given: audit clean, no voids, verdicts and piece statuses as sent | 240 runs, 0 problems, 0 voids, 0 wrong among 2871 verdicts and 4221 statuses | yes |
| C | 95% interval of the crossing holds the truth at least 90% of the time on every curve | lowest 53.9% (hard to choose, manager, 100 per rung, 80%) | NO |
| C | ... and at least 93% on average | 92.9% | NO |
| C | bias of the 50% crossing at most 0.2 rung, 5 per rung | largest -0.96 (hard to choose, manager) | NO |
| C | bias of the 50% crossing at most 0.15 rung, 5 per rung + 40 placed | largest -0.84 (hard to choose, manager) | NO |
| C | bias of the 50% crossing at most 0.15 rung, 100 per rung | largest -0.46 (hard to choose, single) | NO |
| C | wrong winner at most 1% where the true gap is at least 0.5 rung | highest 0.1% (hard to choose, manager against single, 5 per rung + 40 placed) | yes |
| C | wrong winner at most 3% where the true gap is under 0.5 rung | highest 4.5% (shared blind spots, manager against best_of_3, 5 per rung + 40 placed) | NO |
| C | cost interval holds the truth at least 90% of the time | lowest 91.3% (long conversations tire, manager, 6 steps, dollars, finish rate 1.00) | yes |
| D | finish rate and mean spend of the two copies agree on every rung, within 3 standard errors | 8 of 8 rungs | yes |
| D | a winner named between two copies at most 7% of the time | highest 0.8% (cost at 13 steps, 40 runs) | yes |

## A. Real tasks, real checkers

Runs that finished, by setup, kind of ladder, budget and steps.

### practice-toy

| Setup | Ladder | Budget $ | Steps | Finished | Runs |
|---|---|---|---|---|---|
| best_of_3 | loose | 0.50 | 3 | 5 | 5 |
| best_of_3 | loose | 0.50 | 4 | 4 | 5 |
| best_of_3 | loose | 0.50 | 6 | 33 | 40 |
| best_of_3 | loose | 0.50 | 9 | 19 | 40 |
| best_of_3 | loose | 0.50 | 13 | 0 | 10 |
| best_of_3 | loose | 0.50 | 19 | 0 | 5 |
| best_of_3 | loose | 0.50 | 28 | 0 | 5 |
| best_of_3 | loose | 0.50 | 40 | 0 | 5 |
| best_of_3 | loose | 2.00 | 3 | 10 | 10 |
| best_of_3 | loose | 2.00 | 4 | 9 | 10 |
| best_of_3 | loose | 2.00 | 6 | 26 | 40 |
| best_of_3 | loose | 2.00 | 9 | 7 | 10 |
| best_of_3 | loose | 2.00 | 13 | 7 | 15 |
| best_of_3 | loose | 2.00 | 19 | 6 | 10 |
| best_of_3 | loose | 2.00 | 28 | 3 | 10 |
| best_of_3 | loose | 2.00 | 40 | 0 | 10 |
| best_of_3 | tight | 0.50 | 3 | 5 | 5 |
| best_of_3 | tight | 0.50 | 4 | 4 | 5 |
| best_of_3 | tight | 0.50 | 6 | 32 | 40 |
| best_of_3 | tight | 0.50 | 9 | 16 | 25 |
| best_of_3 | tight | 0.50 | 13 | 1 | 25 |
| best_of_3 | tight | 0.50 | 19 | 0 | 5 |
| best_of_3 | tight | 0.50 | 28 | 0 | 5 |
| best_of_3 | tight | 0.50 | 40 | 0 | 5 |
| best_of_3 | tight | 2.00 | 3 | 7 | 10 |
| best_of_3 | tight | 2.00 | 4 | 10 | 10 |
| best_of_3 | tight | 2.00 | 6 | 31 | 40 |
| best_of_3 | tight | 2.00 | 9 | 7 | 10 |
| best_of_3 | tight | 2.00 | 13 | 7 | 15 |
| best_of_3 | tight | 2.00 | 19 | 4 | 10 |
| best_of_3 | tight | 2.00 | 28 | 4 | 10 |
| best_of_3 | tight | 2.00 | 40 | 0 | 10 |
| manager | loose | 0.50 | 3 | 10 | 10 |
| manager | loose | 0.50 | 4 | 7 | 10 |
| manager | loose | 0.50 | 6 | 33 | 40 |
| manager | loose | 0.50 | 9 | 7 | 10 |
| manager | loose | 0.50 | 13 | 9 | 15 |
| manager | loose | 0.50 | 19 | 8 | 15 |
| manager | loose | 0.50 | 28 | 0 | 10 |
| manager | loose | 0.50 | 40 | 0 | 5 |
| manager | loose | 2.00 | 3 | 8 | 10 |
| manager | loose | 2.00 | 4 | 7 | 10 |
| manager | loose | 2.00 | 6 | 29 | 40 |
| manager | loose | 2.00 | 9 | 6 | 10 |
| manager | loose | 2.00 | 13 | 9 | 15 |
| manager | loose | 2.00 | 19 | 3 | 10 |
| manager | loose | 2.00 | 28 | 3 | 10 |
| manager | loose | 2.00 | 40 | 2 | 10 |
| manager | tight | 0.50 | 3 | 9 | 10 |
| manager | tight | 0.50 | 4 | 8 | 10 |
| manager | tight | 0.50 | 6 | 30 | 40 |
| manager | tight | 0.50 | 9 | 10 | 15 |
| manager | tight | 0.50 | 13 | 5 | 15 |
| manager | tight | 0.50 | 19 | 5 | 15 |
| manager | tight | 0.50 | 28 | 0 | 5 |
| manager | tight | 0.50 | 40 | 0 | 5 |
| manager | tight | 2.00 | 3 | 7 | 10 |
| manager | tight | 2.00 | 4 | 8 | 10 |
| manager | tight | 2.00 | 6 | 29 | 40 |
| manager | tight | 2.00 | 9 | 5 | 15 |
| manager | tight | 2.00 | 13 | 10 | 15 |
| manager | tight | 2.00 | 19 | 3 | 10 |
| manager | tight | 2.00 | 28 | 0 | 10 |
| manager | tight | 2.00 | 40 | 0 | 5 |
| manager_cheap_workers | loose | 0.50 | 3 | 10 | 15 |
| manager_cheap_workers | loose | 0.50 | 4 | 10 | 15 |
| manager_cheap_workers | loose | 0.50 | 6 | 18 | 40 |
| manager_cheap_workers | loose | 0.50 | 9 | 4 | 15 |
| manager_cheap_workers | loose | 0.50 | 13 | 1 | 15 |
| manager_cheap_workers | loose | 0.50 | 19 | 0 | 5 |
| manager_cheap_workers | loose | 0.50 | 28 | 0 | 5 |
| manager_cheap_workers | loose | 0.50 | 40 | 0 | 5 |
| manager_cheap_workers | loose | 2.00 | 3 | 10 | 15 |
| manager_cheap_workers | loose | 2.00 | 4 | 7 | 15 |
| manager_cheap_workers | loose | 2.00 | 6 | 17 | 40 |
| manager_cheap_workers | loose | 2.00 | 9 | 4 | 15 |
| manager_cheap_workers | loose | 2.00 | 13 | 3 | 15 |
| manager_cheap_workers | loose | 2.00 | 19 | 0 | 5 |
| manager_cheap_workers | loose | 2.00 | 28 | 0 | 5 |
| manager_cheap_workers | loose | 2.00 | 40 | 0 | 5 |
| manager_cheap_workers | tight | 0.50 | 3 | 10 | 15 |
| manager_cheap_workers | tight | 0.50 | 4 | 9 | 15 |
| manager_cheap_workers | tight | 0.50 | 6 | 16 | 40 |
| manager_cheap_workers | tight | 0.50 | 9 | 6 | 15 |
| manager_cheap_workers | tight | 0.50 | 13 | 0 | 15 |
| manager_cheap_workers | tight | 0.50 | 19 | 1 | 5 |
| manager_cheap_workers | tight | 0.50 | 28 | 0 | 5 |
| manager_cheap_workers | tight | 0.50 | 40 | 0 | 5 |
| manager_cheap_workers | tight | 2.00 | 3 | 8 | 15 |
| manager_cheap_workers | tight | 2.00 | 4 | 9 | 15 |
| manager_cheap_workers | tight | 2.00 | 6 | 21 | 40 |
| manager_cheap_workers | tight | 2.00 | 9 | 4 | 15 |
| manager_cheap_workers | tight | 2.00 | 13 | 3 | 15 |
| manager_cheap_workers | tight | 2.00 | 19 | 0 | 5 |
| manager_cheap_workers | tight | 2.00 | 28 | 0 | 5 |
| manager_cheap_workers | tight | 2.00 | 40 | 0 | 5 |
| single | loose | 0.50 | 3 | 9 | 10 |
| single | loose | 0.50 | 4 | 9 | 10 |
| single | loose | 0.50 | 6 | 31 | 40 |
| single | loose | 0.50 | 9 | 8 | 10 |
| single | loose | 0.50 | 13 | 9 | 15 |
| single | loose | 0.50 | 19 | 6 | 15 |
| single | loose | 0.50 | 28 | 0 | 10 |
| single | loose | 0.50 | 40 | 0 | 5 |
| single | loose | 2.00 | 3 | 8 | 10 |
| single | loose | 2.00 | 4 | 8 | 10 |
| single | loose | 2.00 | 6 | 30 | 40 |
| single | loose | 2.00 | 9 | 9 | 10 |
| single | loose | 2.00 | 13 | 8 | 10 |
| single | loose | 2.00 | 19 | 9 | 15 |
| single | loose | 2.00 | 28 | 1 | 10 |
| single | loose | 2.00 | 40 | 1 | 10 |
| single | tight | 0.50 | 3 | 8 | 10 |
| single | tight | 0.50 | 4 | 5 | 10 |
| single | tight | 0.50 | 6 | 26 | 40 |
| single | tight | 0.50 | 9 | 12 | 15 |
| single | tight | 0.50 | 13 | 6 | 15 |
| single | tight | 0.50 | 19 | 2 | 10 |
| single | tight | 0.50 | 28 | 0 | 10 |
| single | tight | 0.50 | 40 | 0 | 5 |
| single | tight | 2.00 | 3 | 7 | 10 |
| single | tight | 2.00 | 4 | 6 | 10 |
| single | tight | 2.00 | 6 | 31 | 40 |
| single | tight | 2.00 | 9 | 6 | 10 |
| single | tight | 2.00 | 13 | 6 | 15 |
| single | tight | 2.00 | 19 | 2 | 10 |
| single | tight | 2.00 | 28 | 3 | 10 |
| single | tight | 2.00 | 40 | 1 | 10 |


### practice-code

| Setup | Ladder | Budget $ | Steps | Finished | Runs |
|---|---|---|---|---|---|
| best_of_3 | loose | 0.15 | 3 | 3 | 5 |
| best_of_3 | loose | 0.15 | 4 | 1 | 5 |
| best_of_3 | loose | 0.15 | 6 | 0 | 5 |
| best_of_3 | loose | 0.15 | 9 | 0 | 5 |
| best_of_3 | loose | 0.50 | 3 | 4 | 5 |
| best_of_3 | loose | 0.50 | 4 | 5 | 5 |
| best_of_3 | loose | 0.50 | 6 | 4 | 5 |
| best_of_3 | loose | 0.50 | 9 | 1 | 5 |
| best_of_3 | tight | 0.15 | 3 | 4 | 5 |
| best_of_3 | tight | 0.15 | 4 | 0 | 5 |
| best_of_3 | tight | 0.15 | 6 | 0 | 5 |
| best_of_3 | tight | 0.15 | 9 | 0 | 5 |
| best_of_3 | tight | 0.50 | 3 | 5 | 5 |
| best_of_3 | tight | 0.50 | 4 | 3 | 5 |
| best_of_3 | tight | 0.50 | 6 | 5 | 5 |
| best_of_3 | tight | 0.50 | 9 | 1 | 5 |
| manager | loose | 0.15 | 3 | 4 | 5 |
| manager | loose | 0.15 | 4 | 2 | 5 |
| manager | loose | 0.15 | 6 | 1 | 5 |
| manager | loose | 0.15 | 9 | 0 | 5 |
| manager | loose | 0.50 | 3 | 5 | 5 |
| manager | loose | 0.50 | 4 | 4 | 5 |
| manager | loose | 0.50 | 6 | 2 | 5 |
| manager | loose | 0.50 | 9 | 1 | 5 |
| manager | tight | 0.15 | 3 | 3 | 5 |
| manager | tight | 0.15 | 4 | 2 | 5 |
| manager | tight | 0.15 | 6 | 0 | 5 |
| manager | tight | 0.15 | 9 | 0 | 5 |
| manager | tight | 0.50 | 3 | 5 | 5 |
| manager | tight | 0.50 | 4 | 3 | 5 |
| manager | tight | 0.50 | 6 | 3 | 5 |
| manager | tight | 0.50 | 9 | 0 | 5 |
| single | loose | 0.15 | 3 | 4 | 5 |
| single | loose | 0.15 | 4 | 2 | 5 |
| single | loose | 0.15 | 6 | 1 | 5 |
| single | loose | 0.15 | 9 | 2 | 5 |
| single | loose | 0.50 | 3 | 5 | 5 |
| single | loose | 0.50 | 4 | 4 | 5 |
| single | loose | 0.50 | 6 | 4 | 5 |
| single | loose | 0.50 | 9 | 4 | 5 |
| single | tight | 0.15 | 3 | 5 | 5 |
| single | tight | 0.15 | 4 | 4 | 5 |
| single | tight | 0.15 | 6 | 1 | 5 |
| single | tight | 0.15 | 9 | 0 | 5 |
| single | tight | 0.50 | 3 | 4 | 5 |
| single | tight | 0.50 | 4 | 4 | 5 |
| single | tight | 0.50 | 6 | 5 | 5 |
| single | tight | 0.50 | 9 | 4 | 5 |


### practice-code-given

| Setup | Ladder | Budget $ | Steps | Finished | Runs |
|---|---|---|---|---|---|
| best_of_3 | loose | 0.15 | 3 | 1 | 5 |
| best_of_3 | loose | 0.15 | 4 | 0 | 5 |
| best_of_3 | loose | 0.15 | 6 | 0 | 5 |
| best_of_3 | loose | 0.15 | 9 | 0 | 5 |
| best_of_3 | loose | 0.50 | 3 | 5 | 5 |
| best_of_3 | loose | 0.50 | 4 | 5 | 5 |
| best_of_3 | loose | 0.50 | 6 | 3 | 5 |
| best_of_3 | loose | 0.50 | 9 | 0 | 5 |
| best_of_3 | tight | 0.15 | 3 | 2 | 5 |
| best_of_3 | tight | 0.15 | 4 | 0 | 5 |
| best_of_3 | tight | 0.15 | 6 | 0 | 5 |
| best_of_3 | tight | 0.15 | 9 | 0 | 5 |
| best_of_3 | tight | 0.50 | 3 | 5 | 5 |
| best_of_3 | tight | 0.50 | 4 | 3 | 5 |
| best_of_3 | tight | 0.50 | 6 | 5 | 5 |
| best_of_3 | tight | 0.50 | 9 | 0 | 5 |
| manager | loose | 0.15 | 3 | 5 | 5 |
| manager | loose | 0.15 | 4 | 4 | 5 |
| manager | loose | 0.15 | 6 | 0 | 5 |
| manager | loose | 0.15 | 9 | 0 | 5 |
| manager | loose | 0.50 | 3 | 5 | 5 |
| manager | loose | 0.50 | 4 | 5 | 5 |
| manager | loose | 0.50 | 6 | 3 | 5 |
| manager | loose | 0.50 | 9 | 3 | 5 |
| manager | tight | 0.15 | 3 | 4 | 5 |
| manager | tight | 0.15 | 4 | 2 | 5 |
| manager | tight | 0.15 | 6 | 0 | 5 |
| manager | tight | 0.15 | 9 | 0 | 5 |
| manager | tight | 0.50 | 3 | 5 | 5 |
| manager | tight | 0.50 | 4 | 4 | 5 |
| manager | tight | 0.50 | 6 | 3 | 5 |
| manager | tight | 0.50 | 9 | 3 | 5 |
| single | loose | 0.15 | 3 | 4 | 5 |
| single | loose | 0.15 | 4 | 3 | 5 |
| single | loose | 0.15 | 6 | 1 | 5 |
| single | loose | 0.15 | 9 | 0 | 5 |
| single | loose | 0.50 | 3 | 5 | 5 |
| single | loose | 0.50 | 4 | 4 | 5 |
| single | loose | 0.50 | 6 | 4 | 5 |
| single | loose | 0.50 | 9 | 2 | 5 |
| single | tight | 0.15 | 3 | 5 | 5 |
| single | tight | 0.15 | 4 | 5 | 5 |
| single | tight | 0.15 | 6 | 2 | 5 |
| single | tight | 0.15 | 9 | 0 | 5 |
| single | tight | 0.50 | 3 | 4 | 5 |
| single | tight | 0.50 | 4 | 4 | 5 |
| single | tight | 0.50 | 6 | 5 | 5 |
| single | tight | 0.50 | 9 | 4 | 5 |


### practice-lean

| Setup | Ladder | Budget $ | Steps | Finished | Runs |
|---|---|---|---|---|---|
| best_of_3 | loose | 0.15 | 3 | 3 | 5 |
| best_of_3 | loose | 0.15 | 4 | 0 | 5 |
| best_of_3 | loose | 0.15 | 6 | 0 | 5 |
| best_of_3 | loose | 0.15 | 9 | 0 | 5 |
| best_of_3 | loose | 0.50 | 3 | 5 | 5 |
| best_of_3 | loose | 0.50 | 4 | 5 | 5 |
| best_of_3 | loose | 0.50 | 6 | 5 | 5 |
| best_of_3 | loose | 0.50 | 9 | 1 | 5 |
| best_of_3 | tight | 0.15 | 3 | 4 | 5 |
| best_of_3 | tight | 0.15 | 4 | 0 | 5 |
| best_of_3 | tight | 0.15 | 6 | 0 | 5 |
| best_of_3 | tight | 0.15 | 9 | 0 | 5 |
| best_of_3 | tight | 0.50 | 3 | 5 | 5 |
| best_of_3 | tight | 0.50 | 4 | 5 | 5 |
| best_of_3 | tight | 0.50 | 6 | 5 | 5 |
| best_of_3 | tight | 0.50 | 9 | 0 | 5 |
| manager | loose | 0.15 | 3 | 4 | 5 |
| manager | loose | 0.15 | 4 | 5 | 5 |
| manager | loose | 0.15 | 6 | 2 | 5 |
| manager | loose | 0.15 | 9 | 0 | 5 |
| manager | loose | 0.50 | 3 | 5 | 5 |
| manager | loose | 0.50 | 4 | 5 | 5 |
| manager | loose | 0.50 | 6 | 5 | 5 |
| manager | loose | 0.50 | 9 | 5 | 5 |
| manager | tight | 0.15 | 3 | 5 | 5 |
| manager | tight | 0.15 | 4 | 3 | 5 |
| manager | tight | 0.15 | 6 | 1 | 5 |
| manager | tight | 0.15 | 9 | 0 | 5 |
| manager | tight | 0.50 | 3 | 5 | 5 |
| manager | tight | 0.50 | 4 | 5 | 5 |
| manager | tight | 0.50 | 6 | 5 | 5 |
| manager | tight | 0.50 | 9 | 5 | 5 |
| single | loose | 0.15 | 3 | 5 | 5 |
| single | loose | 0.15 | 4 | 5 | 5 |
| single | loose | 0.15 | 6 | 3 | 5 |
| single | loose | 0.15 | 9 | 0 | 5 |
| single | loose | 0.50 | 3 | 5 | 5 |
| single | loose | 0.50 | 4 | 5 | 5 |
| single | loose | 0.50 | 6 | 5 | 5 |
| single | loose | 0.50 | 9 | 5 | 5 |
| single | tight | 0.15 | 3 | 5 | 5 |
| single | tight | 0.15 | 4 | 5 | 5 |
| single | tight | 0.15 | 6 | 3 | 5 |
| single | tight | 0.15 | 9 | 0 | 5 |
| single | tight | 0.50 | 3 | 5 | 5 |
| single | tight | 0.50 | 4 | 5 | 5 |
| single | tight | 0.50 | 6 | 5 | 5 |
| single | tight | 0.50 | 9 | 5 | 5 |


### practice-lean-given

| Setup | Ladder | Budget $ | Steps | Finished | Runs |
|---|---|---|---|---|---|
| best_of_3 | loose | 0.15 | 3 | 3 | 5 |
| best_of_3 | loose | 0.15 | 4 | 0 | 5 |
| best_of_3 | loose | 0.15 | 6 | 0 | 5 |
| best_of_3 | loose | 0.15 | 9 | 0 | 5 |
| best_of_3 | loose | 0.50 | 3 | 5 | 5 |
| best_of_3 | loose | 0.50 | 4 | 5 | 5 |
| best_of_3 | loose | 0.50 | 6 | 5 | 5 |
| best_of_3 | loose | 0.50 | 9 | 1 | 5 |
| best_of_3 | tight | 0.15 | 3 | 3 | 5 |
| best_of_3 | tight | 0.15 | 4 | 0 | 5 |
| best_of_3 | tight | 0.15 | 6 | 0 | 5 |
| best_of_3 | tight | 0.15 | 9 | 0 | 5 |
| best_of_3 | tight | 0.50 | 3 | 5 | 5 |
| best_of_3 | tight | 0.50 | 4 | 5 | 5 |
| best_of_3 | tight | 0.50 | 6 | 5 | 5 |
| best_of_3 | tight | 0.50 | 9 | 0 | 5 |
| manager | loose | 0.15 | 3 | 3 | 5 |
| manager | loose | 0.15 | 4 | 5 | 5 |
| manager | loose | 0.15 | 6 | 2 | 5 |
| manager | loose | 0.15 | 9 | 0 | 5 |
| manager | loose | 0.50 | 3 | 5 | 5 |
| manager | loose | 0.50 | 4 | 5 | 5 |
| manager | loose | 0.50 | 6 | 5 | 5 |
| manager | loose | 0.50 | 9 | 5 | 5 |
| manager | tight | 0.15 | 3 | 4 | 5 |
| manager | tight | 0.15 | 4 | 3 | 5 |
| manager | tight | 0.15 | 6 | 0 | 5 |
| manager | tight | 0.15 | 9 | 0 | 5 |
| manager | tight | 0.50 | 3 | 5 | 5 |
| manager | tight | 0.50 | 4 | 5 | 5 |
| manager | tight | 0.50 | 6 | 5 | 5 |
| manager | tight | 0.50 | 9 | 5 | 5 |
| single | loose | 0.15 | 3 | 5 | 5 |
| single | loose | 0.15 | 4 | 5 | 5 |
| single | loose | 0.15 | 6 | 2 | 5 |
| single | loose | 0.15 | 9 | 0 | 5 |
| single | loose | 0.50 | 3 | 5 | 5 |
| single | loose | 0.50 | 4 | 5 | 5 |
| single | loose | 0.50 | 6 | 5 | 5 |
| single | loose | 0.50 | 9 | 5 | 5 |
| single | tight | 0.15 | 3 | 5 | 5 |
| single | tight | 0.15 | 4 | 5 | 5 |
| single | tight | 0.15 | 6 | 3 | 5 |
| single | tight | 0.15 | 9 | 0 | 5 |
| single | tight | 0.50 | 3 | 5 | 5 |
| single | tight | 0.50 | 4 | 5 | 5 |
| single | tight | 0.50 | 6 | 5 | 5 |
| single | tight | 0.50 | 9 | 5 | 5 |


## B. Against exact formulas

| What | Steps | Expected | Got | Agrees |
|---|---|---|---|---|
| single: finish rate | 3 | 1 | 1 | yes |
| single: dollars per finished task | 3 | 0.3 | 0.301 | yes |
| single: seconds per finished task | 3 | 155 | 155 | yes |
| manager: finish rate | 3 | 1 | 1 | yes |
| best of k, own pick: finish rate | 3 | 1 | 1 | yes |
| best of k, checker's pick: finish rate | 3 | 1 | 1 | yes |
| single, slips: finish rate | 3 | 0.824 | 0.829 | yes |
| manager, slips: finish rate | 3 | 0.824 | 0.829 | yes |
| single: finish rate | 4 | 1 | 1 | yes |
| single: dollars per finished task | 4 | 0.4 | 0.403 | yes |
| single: seconds per finished task | 4 | 207 | 208 | yes |
| manager: finish rate | 4 | 1 | 1 | yes |
| best of k, own pick: finish rate | 4 | 1 | 1 | yes |
| best of k, checker's pick: finish rate | 4 | 1 | 1 | yes |
| single, slips: finish rate | 4 | 0.772 | 0.774 | yes |
| manager, slips: finish rate | 4 | 0.772 | 0.768 | yes |
| single: finish rate | 6 | 1 | 1 | yes |
| single: dollars per finished task | 6 | 0.6 | 0.597 | yes |
| single: seconds per finished task | 6 | 310 | 308 | yes |
| manager: finish rate | 6 | 1 | 1 | yes |
| best of k, own pick: finish rate | 6 | 1 | 1 | yes |
| best of k, checker's pick: finish rate | 6 | 1 | 1 | yes |
| single, slips: finish rate | 6 | 0.679 | 0.664 | yes |
| manager, slips: finish rate | 6 | 0.679 | 0.677 | yes |
| single: finish rate | 9 | 1 | 1 | yes |
| single: dollars per finished task | 9 | 0.9 | 0.902 | yes |
| single: seconds per finished task | 9 | 465 | 466 | yes |
| manager: finish rate | 9 | 1 | 1 | yes |
| best of k, own pick: finish rate | 9 | 1 | 1 | yes |
| best of k, checker's pick: finish rate | 9 | 1 | 1 | yes |
| single, slips: finish rate | 9 | 0.559 | 0.556 | yes |
| manager, slips: finish rate | 9 | 0.559 | 0.555 | yes |
| single: finish rate | 13 | 1 | 1 | yes |
| single: dollars per finished task | 13 | 1.3 | 1.31 | yes |
| single: seconds per finished task | 13 | 672 | 676 | yes |
| manager: finish rate | 13 | 1 | 1 | yes |
| best of k, own pick: finish rate | 13 | 0.801 | 0.793 | yes |
| best of k, checker's pick: finish rate | 13 | 0.801 | 0.793 | yes |
| single, slips: finish rate | 13 | 0.432 | 0.425 | yes |
| manager, slips: finish rate | 13 | 0.432 | 0.436 | yes |
| single: finish rate | 19 | 1 | 1 | yes |
| single: dollars per finished task | 19 | 1.9 | 1.9 | yes |
| single: seconds per finished task | 19 | 982 | 982 | yes |
| manager: finish rate | 19 | 1 | 1 | yes |
| best of k, own pick: finish rate | 19 | 0.00157 | 0.0015 | yes |
| best of k, checker's pick: finish rate | 19 | 0.00157 | 0.0015 | yes |
| single, slips: finish rate | 19 | 0.293 | 0.288 | yes |
| manager, slips: finish rate | 19 | 0.293 | 0.296 | yes |
| single: finish rate | 28 | 0.987 | 0.987 | yes |
| single: dollars per finished task | 28 | 2.84 | 2.84 | yes |
| single: seconds per finished task | 28 | 1.46e+03 | 1.47e+03 | yes |
| manager: finish rate | 28 | 0.981 | 0.982 | yes |
| best of k, own pick: finish rate | 28 | 0 | 0 | yes |
| best of k, checker's pick: finish rate | 28 | 0 | 0 | yes |
| single, slips: finish rate | 28 | 0.164 | 0.165 | yes |
| manager, slips: finish rate | 28 | 0.164 | 0.167 | yes |
| single: finish rate | 40 | 0.179 | 0.181 | yes |
| single: dollars per finished task | 40 | 20 | 19.7 | yes |
| single: seconds per finished task | 40 | 1.03e+04 | 1.02e+04 | yes |
| manager: finish rate | 40 | 0.137 | 0.142 | yes |
| best of k, own pick: finish rate | 40 | 0 | 0 | yes |
| best of k, checker's pick: finish rate | 40 | 0 | 0 | yes |
| single, slips: finish rate | 40 | 0.0757 | 0.074 | yes |
| manager, slips: finish rate | 40 | 0.0757 | 0.0715 | yes |

## C. Worlds whose winner is known

The truth is measured with many runs at every number of steps, not taken from what we expected.

### plain

Changed after a first look: skill, here and in all worlds but `long conversations tire`, from 2.4 to 3.4.

| Curve | True 50% crossing | True 80% crossing | Fall per rung | 3 steps | 4 steps | 6 steps | 9 steps | 13 steps | 19 steps | 28 steps | 40 steps |
|---|---|---|---|---|---|---|---|---|---|---|---|
| single | 21.8 | 19.4 | 4.72 | 1 | 1 | 1 | 1 | 0.999 | 0.834 | 0.012 | 0 |
| manager | 19.8 | 17.7 | 4.96 | 1 | 1 | 1 | 1 | 0.997 | 0.624 | 0 | 0 |
| best_of_3 | 8.52 | 7.45 | 3.19 | 1 | 1 | 0.99 | 0.349 | 0.00075 | 0 | 0 | 0 |
| best_of_3 (checker's pick) | 8.52 | 7.45 | 3.19 | 1 | 1 | 0.99 | 0.349 | 0.00075 | 0 | 0 | 0 |

- single > best_of_3 (gap +2.54 rungs): as expected
- manager not above single (gap -0.26 rungs): as expected

### long conversations tire

Changed after a first look, until the expected order appeared: drag from 3 to 6, skill from 2.4 to 2.0, and the memory clearing of the single agent and of the separate tries switched off. With the first settings no conversation grew long enough to tire. So an order that is as expected confirms nothing here. The manager's win rests on the memory clearing being off: `single_clears_memory` is the single agent as it is set in the plain world and in the experiment files.

| Curve | True 50% crossing | True 80% crossing | Fall per rung | 3 steps | 4 steps | 6 steps | 9 steps | 13 steps | 19 steps | 28 steps | 40 steps |
|---|---|---|---|---|---|---|---|---|---|---|---|
| single | 23.9 | 21.5 | 4.91 | 1 | 1 | 1 | 1 | 1 | 0.957 | 0.0848 | 0 |
| manager | 30.4 | 27.2 | 5.04 | 1 | 1 | 1 | 1 | 1 | 0.999 | 0.746 | 0.00525 |
| best_of_3 | 13.2 | 11.6 | 4.02 | 1 | 1 | 1 | 0.991 | 0.551 | 0.0035 | 0 | 0 |
| best_of_3 (checker's pick) | 13.2 | 11.6 | 4.02 | 1 | 1 | 1 | 0.991 | 0.551 | 0.0035 | 0 | 0 |
| single_clears_memory | 32.4 | 29.3 | 5.06 | 1 | 1 | 1 | 1 | 1 | 1 | 0.886 | 0.0248 |

- manager > single (gap +0.65 rungs): as expected
- manager > best_of_3 (gap +2.25 rungs): as expected

### agents get stuck

| Curve | True 50% crossing | True 80% crossing | Fall per rung | 3 steps | 4 steps | 6 steps | 9 steps | 13 steps | 19 steps | 28 steps | 40 steps |
|---|---|---|---|---|---|---|---|---|---|---|---|
| single | 5.12 | below the ladder | 0.596 | 0.705 | 0.611 | 0.438 | 0.287 | 0.142 | 0.0578 | 0.0103 | 0.00175 |
| manager | 30.4 | 26.1 | 3.64 | 1 | 1 | 1 | 1 | 1 | 0.988 | 0.685 | 0.019 |
| best_of_3 | 9.84 | 5.56 | 0.952 | 0.949 | 0.9 | 0.773 | 0.559 | 0.328 | 0.0362 | 0 | 0 |
| best_of_3 (checker's pick) | 9.84 | 5.56 | 0.952 | 0.949 | 0.9 | 0.773 | 0.559 | 0.328 | 0.0362 | 0 | 0 |

- manager > single (gap +4.81 rungs): as expected
- best_of_3 finishes 3 to 6 steps more often than single (0.87 against 0.58): as expected

### shared blind spots

| Curve | True 50% crossing | True 80% crossing | Fall per rung | 3 steps | 4 steps | 6 steps | 9 steps | 13 steps | 19 steps | 28 steps | 40 steps |
|---|---|---|---|---|---|---|---|---|---|---|---|
| single | 9.89 | below the ladder | 0.511 | 0.798 | 0.747 | 0.654 | 0.506 | 0.398 | 0.256 | 0.13 | 0.0575 |
| manager | 9.89 | below the ladder | 0.511 | 0.798 | 0.747 | 0.654 | 0.506 | 0.398 | 0.256 | 0.13 | 0.054 |
| best_of_3 | 9.89 | below the ladder | 0.561 | 0.798 | 0.747 | 0.654 | 0.506 | 0.398 | 0.148 | 0 | 0 |
| best_of_3 (checker's pick) | 9.89 | below the ladder | 0.561 | 0.798 | 0.747 | 0.654 | 0.506 | 0.398 | 0.148 | 0 | 0 |

- best_of_3 not above single (gap +0.00 rungs): as expected
- manager close to single (gap +0.00 rungs): as expected

### hard to choose

Changed after a first look: slip from 0.5 to 0.3, to bring the crossings onto the ladder.

| Curve | True 50% crossing | True 80% crossing | Fall per rung | 3 steps | 4 steps | 6 steps | 9 steps | 13 steps | 19 steps | 28 steps | 40 steps |
|---|---|---|---|---|---|---|---|---|---|---|---|
| single | 36.4 | 3.43 | - | 0.818 | 0.776 | 0.722 | 0.672 | 0.651 | 0.624 | 0.6 | 0.399 |
| manager | 23.1 | 3.62 | 0.469 | 0.823 | 0.785 | 0.74 | 0.668 | 0.623 | 0.583 | 0.331 | 0.019 |
| best_of_3 | 6.25 | below the ladder | - | 0.657 | 0.586 | 0.511 | 0.443 | 0.434 | 0.194 | 0 | 0 |
| best_of_3 (checker's pick) | 16.9 | 14 | 3.23 | 0.995 | 0.99 | 0.977 | 0.959 | 0.861 | 0.229 | 0 | 0 |

- best_of_3 (checker's pick) > best_of_3 (gap +2.68 rungs): as expected

### slips add up

| Curve | True 50% crossing | True 80% crossing | Fall per rung | 3 steps | 4 steps | 6 steps | 9 steps | 13 steps | 19 steps | 28 steps | 40 steps |
|---|---|---|---|---|---|---|---|---|---|---|---|
| single | 13.4 | 4.43 | 0.506 | 0.861 | 0.822 | 0.732 | 0.626 | 0.518 | 0.364 | 0.244 | 0.135 |
| manager | 13.7 | 4.52 | 0.501 | 0.852 | 0.82 | 0.727 | 0.641 | 0.512 | 0.386 | 0.239 | 0.128 |
| best_of_3 | 30.5 | 17.6 | - | 0.998 | 0.992 | 0.98 | 0.953 | 0.888 | 0.773 | 0.558 | 0.353 |
| best_of_3 (checker's pick) | 30.5 | 17.6 | - | 0.998 | 0.992 | 0.98 | 0.953 | 0.888 | 0.773 | 0.558 | 0.353 |

- manager close to single (gap +0.06 rungs): as expected

### exact curves

| Curve | True 50% crossing | True 80% crossing | Fall per rung | 3 steps | 4 steps | 6 steps | 9 steps | 13 steps | 19 steps | 28 steps | 40 steps |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.9^steps | 6.59 | below the ladder | 0.517 | 0.729 | 0.656 | 0.531 | 0.387 | 0.254 | 0.135 | 0.0523 | 0.0148 |
| 0.95^steps | 13.5 | 4.36 | 0.515 | 0.857 | 0.815 | 0.735 | 0.63 | 0.513 | 0.377 | 0.238 | 0.129 |


### Crossings: how often the 95% interval holds the truth

Over 98% means cautious: wider than needed, not wrong.

| World | Curve | Design | Crossing | Truth | Holds it | Bias, rungs | Width, rungs |  |
|---|---|---|---|---|---|---|---|---|
| plain | single | 5 per rung | 50% | 21.8 | 99.6% | +0.01 | 1.0 | cautious |
| plain | single | 5 per rung | 80% | 19.4 | 97.6% | -0.10 | 1.4 |  |
| plain | manager | 5 per rung | 50% | 19.8 | 98.7% | +0.04 | 1.1 | cautious |
| plain | manager | 5 per rung | 80% | 17.7 | 98.3% | -0.12 | 1.4 | cautious |
| plain | best_of_3 | 5 per rung | 50% | 8.52 | 98.9% | -0.01 | 1.1 | cautious |
| plain | best_of_3 | 5 per rung | 80% | 7.45 | 99.4% | -0.14 | 1.5 | cautious |
| plain | best_of_3 (checker's pick) | 5 per rung | 50% | 8.52 | 99.1% | +0.00 | 1.1 | cautious |
| plain | best_of_3 (checker's pick) | 5 per rung | 80% | 7.45 | 99.3% | -0.12 | 1.5 | cautious |
| plain | single | 5 per rung + 40 placed | 50% | 21.8 | 99.9% | +0.03 | 0.6 | cautious |
| plain | single | 5 per rung + 40 placed | 80% | 19.4 | 97.0% | -0.02 | 0.5 |  |
| plain | manager | 5 per rung + 40 placed | 50% | 19.8 | 96.4% | +0.05 | 0.5 |  |
| plain | manager | 5 per rung + 40 placed | 80% | 17.7 | 99.8% | -0.13 | 0.8 | cautious |
| plain | best_of_3 | 5 per rung + 40 placed | 50% | 8.52 | 99.3% | -0.00 | 0.5 | cautious |
| plain | best_of_3 | 5 per rung + 40 placed | 80% | 7.45 | 99.9% | -0.09 | 1.1 | cautious |
| plain | best_of_3 (checker's pick) | 5 per rung + 40 placed | 50% | 8.52 | 98.5% | -0.01 | 0.5 | cautious |
| plain | best_of_3 (checker's pick) | 5 per rung + 40 placed | 80% | 7.45 | 99.9% | -0.09 | 1.1 | cautious |
| plain | single | 100 per rung | 50% | 21.8 | 98.8% | -0.03 | 0.3 | cautious |
| plain | single | 100 per rung | 80% | 19.4 | 95.6% | -0.01 | 0.2 |  |
| plain | manager | 100 per rung | 50% | 19.8 | 96.3% | -0.01 | 0.2 |  |
| plain | manager | 100 per rung | 80% | 17.7 | 96.9% | +0.03 | 0.2 |  |
| plain | best_of_3 | 100 per rung | 50% | 8.52 | 86.5% | +0.04 | 0.2 |  |
| plain | best_of_3 | 100 per rung | 80% | 7.45 | 79.7% | +0.11 | 0.3 |  |
| plain | best_of_3 (checker's pick) | 100 per rung | 50% | 8.52 | 86.6% | +0.04 | 0.2 |  |
| plain | best_of_3 (checker's pick) | 100 per rung | 80% | 7.45 | 81.2% | +0.11 | 0.3 |  |
| long conversations tire | single | 5 per rung | 50% | 23.9 | 99.7% | -0.04 | 0.9 | cautious |
| long conversations tire | single | 5 per rung | 80% | 21.5 | 98.8% | -0.15 | 1.3 | cautious |
| long conversations tire | manager | 5 per rung | 50% | 30.4 | 100.0% | +0.04 | 1.1 | cautious |
| long conversations tire | manager | 5 per rung | 80% | 27.2 | 98.2% | -0.10 | 1.4 | cautious |
| long conversations tire | best_of_3 | 5 per rung | 50% | 13.2 | 93.4% | +0.03 | 1.1 |  |
| long conversations tire | best_of_3 | 5 per rung | 80% | 11.6 | 98.1% | -0.08 | 1.5 | cautious |
| long conversations tire | best_of_3 (checker's pick) | 5 per rung | 50% | 13.2 | 92.6% | +0.02 | 1.1 |  |
| long conversations tire | best_of_3 (checker's pick) | 5 per rung | 80% | 11.6 | 97.8% | -0.08 | 1.5 |  |
| long conversations tire | single_clears_memory | 5 per rung | 50% | 32.4 | 99.7% | +0.02 | 1.1 | cautious |
| long conversations tire | single_clears_memory | 5 per rung | 80% | 29.3 | 98.8% | -0.11 | 1.4 | cautious |
| long conversations tire | single | 5 per rung + 40 placed | 50% | 23.9 | 100.0% | -0.01 | 0.6 | cautious |
| long conversations tire | single | 5 per rung + 40 placed | 80% | 21.5 | 99.4% | -0.01 | 0.7 | cautious |
| long conversations tire | manager | 5 per rung + 40 placed | 50% | 30.4 | 99.7% | +0.04 | 0.5 | cautious |
| long conversations tire | manager | 5 per rung + 40 placed | 80% | 27.2 | 96.7% | -0.02 | 0.6 |  |
| long conversations tire | best_of_3 | 5 per rung + 40 placed | 50% | 13.2 | 95.2% | +0.03 | 0.5 |  |
| long conversations tire | best_of_3 | 5 per rung + 40 placed | 80% | 11.6 | 99.8% | -0.09 | 0.9 | cautious |
| long conversations tire | best_of_3 (checker's pick) | 5 per rung + 40 placed | 50% | 13.2 | 96.2% | +0.02 | 0.5 |  |
| long conversations tire | best_of_3 (checker's pick) | 5 per rung + 40 placed | 80% | 11.6 | 99.6% | -0.09 | 0.9 | cautious |
| long conversations tire | single_clears_memory | 5 per rung + 40 placed | 50% | 32.4 | 99.4% | +0.04 | 0.5 | cautious |
| long conversations tire | single_clears_memory | 5 per rung + 40 placed | 80% | 29.3 | 98.1% | +0.01 | 0.5 | cautious |
| long conversations tire | single | 100 per rung | 50% | 23.9 | 98.7% | +0.02 | 0.3 | cautious |
| long conversations tire | single | 100 per rung | 80% | 21.5 | 96.2% | +0.03 | 0.3 |  |
| long conversations tire | manager | 100 per rung | 50% | 30.4 | 98.5% | -0.02 | 0.3 | cautious |
| long conversations tire | manager | 100 per rung | 80% | 27.2 | 95.0% | +0.02 | 0.2 |  |
| long conversations tire | best_of_3 | 100 per rung | 50% | 13.2 | 94.8% | -0.00 | 0.2 |  |
| long conversations tire | best_of_3 | 100 per rung | 80% | 11.6 | 85.5% | +0.07 | 0.2 |  |
| long conversations tire | best_of_3 (checker's pick) | 100 per rung | 50% | 13.2 | 93.3% | -0.00 | 0.2 |  |
| long conversations tire | best_of_3 (checker's pick) | 100 per rung | 80% | 11.6 | 84.5% | +0.07 | 0.2 |  |
| long conversations tire | single_clears_memory | 100 per rung | 50% | 32.4 | 99.8% | +0.00 | 0.3 | cautious |
| long conversations tire | single_clears_memory | 100 per rung | 80% | 29.3 | 98.3% | +0.01 | 0.3 | cautious |
| agents get stuck | single | 5 per rung | 50% | 5.12 | 94.6% | +0.08 | 2.9 |  |
| agents get stuck | manager | 5 per rung | 50% | 30.4 | 97.7% | -0.00 | 1.1 |  |
| agents get stuck | manager | 5 per rung | 80% | 26.1 | 98.5% | -0.08 | 1.5 | cautious |
| agents get stuck | best_of_3 | 5 per rung | 50% | 9.84 | 94.4% | -0.04 | 1.7 |  |
| agents get stuck | best_of_3 | 5 per rung | 80% | 5.56 | 94.5% | +0.26 | 2.8 |  |
| agents get stuck | best_of_3 (checker's pick) | 5 per rung | 50% | 9.84 | 94.4% | -0.04 | 1.8 |  |
| agents get stuck | best_of_3 (checker's pick) | 5 per rung | 80% | 5.56 | 94.9% | +0.25 | 2.9 |  |
| agents get stuck | single | 5 per rung + 40 placed | 50% | 5.12 | 94.8% | +0.04 | 1.8 |  |
| agents get stuck | manager | 5 per rung + 40 placed | 50% | 30.4 | 98.8% | -0.01 | 0.5 | cautious |
| agents get stuck | manager | 5 per rung + 40 placed | 80% | 26.1 | 97.6% | -0.02 | 0.7 |  |
| agents get stuck | best_of_3 | 5 per rung + 40 placed | 50% | 9.84 | 93.1% | -0.03 | 1.1 |  |
| agents get stuck | best_of_3 | 5 per rung + 40 placed | 80% | 5.56 | 93.6% | +0.18 | 1.9 |  |
| agents get stuck | best_of_3 (checker's pick) | 5 per rung + 40 placed | 50% | 9.84 | 92.8% | -0.02 | 1.1 |  |
| agents get stuck | best_of_3 (checker's pick) | 5 per rung + 40 placed | 80% | 5.56 | 92.8% | +0.18 | 1.9 |  |
| agents get stuck | single | 100 per rung | 50% | 5.12 | 90.0% | +0.11 | 0.7 |  |
| agents get stuck | manager | 100 per rung | 50% | 30.4 | 94.3% | -0.02 | 0.2 |  |
| agents get stuck | manager | 100 per rung | 80% | 26.1 | 92.7% | +0.03 | 0.3 |  |
| agents get stuck | best_of_3 | 100 per rung | 50% | 9.84 | 95.8% | +0.03 | 0.4 |  |
| agents get stuck | best_of_3 | 100 per rung | 80% | 5.56 | 83.2% | +0.17 | 0.6 |  |
| agents get stuck | best_of_3 (checker's pick) | 100 per rung | 50% | 9.84 | 94.5% | +0.02 | 0.4 |  |
| agents get stuck | best_of_3 (checker's pick) | 100 per rung | 80% | 5.56 | 82.6% | +0.17 | 0.6 |  |
| shared blind spots | single | 5 per rung | 50% | 9.89 | 93.4% | -0.14 | 2.9 |  |
| shared blind spots | manager | 5 per rung | 50% | 9.89 | 94.0% | -0.11 | 2.9 |  |
| shared blind spots | best_of_3 | 5 per rung | 50% | 9.89 | 89.4% | -0.37 | 2.5 |  |
| shared blind spots | best_of_3 (checker's pick) | 5 per rung | 50% | 9.89 | 89.9% | -0.37 | 2.5 |  |
| shared blind spots | single | 5 per rung + 40 placed | 50% | 9.89 | 94.1% | -0.17 | 2.0 |  |
| shared blind spots | manager | 5 per rung + 40 placed | 50% | 9.89 | 92.3% | -0.17 | 2.0 |  |
| shared blind spots | best_of_3 | 5 per rung + 40 placed | 50% | 9.89 | 86.7% | -0.32 | 1.7 |  |
| shared blind spots | best_of_3 (checker's pick) | 5 per rung + 40 placed | 50% | 9.89 | 88.8% | -0.30 | 1.7 |  |
| shared blind spots | single | 100 per rung | 50% | 9.89 | 91.2% | -0.13 | 0.7 |  |
| shared blind spots | manager | 100 per rung | 50% | 9.89 | 91.7% | -0.13 | 0.7 |  |
| shared blind spots | best_of_3 | 100 per rung | 50% | 9.89 | 88.1% | -0.10 | 0.8 |  |
| shared blind spots | best_of_3 (checker's pick) | 100 per rung | 50% | 9.89 | 86.5% | -0.11 | 0.7 |  |
| hard to choose | single | 5 per rung | 50% | 36.4 | 87.6% | -0.79 | 4.2 |  |
| hard to choose | single | 5 per rung | 80% | 3.43 | 84.1% | +1.84 | 6.5 |  |
| hard to choose | manager | 5 per rung | 50% | 23.1 | 75.9% | -0.96 | 2.9 |  |
| hard to choose | manager | 5 per rung | 80% | 3.62 | 85.4% | +1.41 | 5.4 |  |
| hard to choose | best_of_3 | 5 per rung | 50% | 6.25 | 91.0% | +0.23 | 3.3 |  |
| hard to choose | best_of_3 (checker's pick) | 5 per rung | 50% | 16.9 | 95.2% | -0.10 | 1.2 |  |
| hard to choose | best_of_3 (checker's pick) | 5 per rung | 80% | 14 | 93.0% | -0.21 | 1.7 |  |
| hard to choose | single | 5 per rung + 40 placed | 50% | 36.4 | 85.1% | -0.75 | 3.3 |  |
| hard to choose | single | 5 per rung + 40 placed | 80% | 3.43 | 88.6% | +1.16 | 5.9 |  |
| hard to choose | manager | 5 per rung + 40 placed | 50% | 23.1 | 64.0% | -0.84 | 2.2 |  |
| hard to choose | manager | 5 per rung + 40 placed | 80% | 3.62 | 82.9% | +1.17 | 5.1 |  |
| hard to choose | best_of_3 | 5 per rung + 40 placed | 50% | 6.25 | 89.7% | +0.17 | 2.4 |  |
| hard to choose | best_of_3 (checker's pick) | 5 per rung + 40 placed | 50% | 16.9 | 95.3% | -0.06 | 0.5 |  |
| hard to choose | best_of_3 (checker's pick) | 5 per rung + 40 placed | 80% | 14 | 93.8% | -0.09 | 1.0 |  |
| hard to choose | single | 100 per rung | 50% | 36.4 | 75.4% | -0.46 | 1.4 |  |
| hard to choose | single | 100 per rung | 80% | 3.43 | 93.7% | -0.27 | 3.9 |  |
| hard to choose | manager | 100 per rung | 50% | 23.1 | 63.7% | -0.30 | 0.7 |  |
| hard to choose | manager | 100 per rung | 80% | 3.62 | 53.9% | -2.35 | 4.2 |  |
| hard to choose | best_of_3 | 100 per rung | 50% | 6.25 | 55.9% | -0.30 | 1.4 |  |
| hard to choose | best_of_3 (checker's pick) | 100 per rung | 50% | 16.9 | 92.9% | -0.03 | 0.3 |  |
| hard to choose | best_of_3 (checker's pick) | 100 per rung | 80% | 14 | 86.3% | -0.06 | 0.4 |  |
| slips add up | single | 5 per rung | 50% | 13.4 | 93.8% | +0.06 | 3.0 |  |
| slips add up | single | 5 per rung | 80% | 4.43 | 95.3% | +0.34 | 4.8 |  |
| slips add up | manager | 5 per rung | 50% | 13.7 | 93.7% | -0.03 | 3.0 |  |
| slips add up | manager | 5 per rung | 80% | 4.52 | 94.4% | +0.28 | 4.9 |  |
| slips add up | best_of_3 | 5 per rung | 50% | 30.5 | 92.7% | +0.24 | 2.9 |  |
| slips add up | best_of_3 | 5 per rung | 80% | 17.6 | 94.6% | +0.25 | 2.8 |  |
| slips add up | best_of_3 (checker's pick) | 5 per rung | 50% | 30.5 | 91.5% | +0.25 | 2.9 |  |
| slips add up | best_of_3 (checker's pick) | 5 per rung | 80% | 17.6 | 95.4% | +0.25 | 2.8 |  |
| slips add up | single | 5 per rung + 40 placed | 50% | 13.4 | 93.8% | +0.02 | 2.1 |  |
| slips add up | single | 5 per rung + 40 placed | 80% | 4.43 | 94.1% | +0.20 | 3.8 |  |
| slips add up | manager | 5 per rung + 40 placed | 50% | 13.7 | 93.7% | -0.06 | 2.1 |  |
| slips add up | manager | 5 per rung + 40 placed | 80% | 4.52 | 94.9% | +0.12 | 3.9 |  |
| slips add up | best_of_3 | 5 per rung + 40 placed | 50% | 30.5 | 90.0% | +0.17 | 1.5 |  |
| slips add up | best_of_3 | 5 per rung + 40 placed | 80% | 17.6 | 95.7% | +0.08 | 1.9 |  |
| slips add up | best_of_3 (checker's pick) | 5 per rung + 40 placed | 50% | 30.5 | 89.8% | +0.18 | 1.5 |  |
| slips add up | best_of_3 (checker's pick) | 5 per rung + 40 placed | 80% | 17.6 | 95.8% | +0.09 | 1.9 |  |
| slips add up | single | 100 per rung | 50% | 13.4 | 96.3% | -0.03 | 0.7 |  |
| slips add up | single | 100 per rung | 80% | 4.43 | 95.6% | +0.02 | 1.3 |  |
| slips add up | manager | 100 per rung | 50% | 13.7 | 96.4% | -0.05 | 0.7 |  |
| slips add up | manager | 100 per rung | 80% | 4.52 | 94.6% | -0.07 | 1.3 |  |
| slips add up | best_of_3 | 100 per rung | 50% | 30.5 | 91.1% | +0.08 | 0.5 |  |
| slips add up | best_of_3 | 100 per rung | 80% | 17.6 | 95.1% | +0.04 | 0.6 |  |
| slips add up | best_of_3 (checker's pick) | 100 per rung | 50% | 30.5 | 92.2% | +0.09 | 0.5 |  |
| slips add up | best_of_3 (checker's pick) | 100 per rung | 80% | 17.6 | 95.9% | +0.03 | 0.6 |  |
| exact curves | 0.9^steps | 5 per rung | 50% | 6.59 | 94.3% | -0.01 | 3.0 |  |
| exact curves | 0.95^steps | 5 per rung | 50% | 13.5 | 93.0% | +0.00 | 3.0 |  |
| exact curves | 0.95^steps | 5 per rung | 80% | 4.36 | 94.2% | +0.35 | 4.9 |  |
| exact curves | 0.9^steps | 5 per rung + 40 placed | 50% | 6.59 | 94.0% | -0.05 | 2.0 |  |
| exact curves | 0.95^steps | 5 per rung + 40 placed | 50% | 13.5 | 95.0% | -0.01 | 2.1 |  |
| exact curves | 0.95^steps | 5 per rung + 40 placed | 80% | 4.36 | 94.6% | +0.26 | 3.8 |  |
| exact curves | 0.9^steps | 100 per rung | 50% | 6.59 | 94.7% | -0.02 | 0.7 |  |
| exact curves | 0.95^steps | 100 per rung | 50% | 13.5 | 96.9% | -0.04 | 0.7 |  |
| exact curves | 0.95^steps | 100 per rung | 80% | 4.36 | 95.9% | +0.03 | 1.3 |  |

### Crossings off the ladder: how often the report says so

| World | Curve | Design | Crossing | Truth | Right |
|---|---|---|---|---|---|
| agents get stuck | single | 5 per rung | 80% | below | 70.9% |
| agents get stuck | single | 5 per rung + 40 placed | 80% | below | 86.5% |
| agents get stuck | single | 100 per rung | 80% | below | 99.9% |
| shared blind spots | single | 5 per rung | 80% | below | 34.1% |
| shared blind spots | manager | 5 per rung | 80% | below | 32.8% |
| shared blind spots | best_of_3 | 5 per rung | 80% | below | 22.8% |
| shared blind spots | best_of_3 (checker's pick) | 5 per rung | 80% | below | 22.2% |
| shared blind spots | single | 5 per rung + 40 placed | 80% | below | 37.4% |
| shared blind spots | manager | 5 per rung + 40 placed | 80% | below | 35.3% |
| shared blind spots | best_of_3 | 5 per rung + 40 placed | 80% | below | 21.1% |
| shared blind spots | best_of_3 (checker's pick) | 5 per rung + 40 placed | 80% | below | 21.2% |
| shared blind spots | single | 100 per rung | 80% | below | 44.1% |
| shared blind spots | manager | 100 per rung | 80% | below | 41.9% |
| shared blind spots | best_of_3 | 100 per rung | 80% | below | 34.2% |
| shared blind spots | best_of_3 (checker's pick) | 100 per rung | 80% | below | 29.8% |
| hard to choose | best_of_3 | 5 per rung | 80% | below | 69.2% |
| hard to choose | best_of_3 | 5 per rung + 40 placed | 80% | below | 84.3% |
| hard to choose | best_of_3 | 100 per rung | 80% | below | 100.0% |
| exact curves | 0.9^steps | 5 per rung | 80% | below | 60.8% |
| exact curves | 0.9^steps | 5 per rung + 40 placed | 80% | below | 73.6% |
| exact curves | 0.9^steps | 100 per rung | 80% | below | 99.3% |

### Winners named

| World | First | Second | Design | True gap, rungs | Right | Wrong | Not resolved |
|---|---|---|---|---|---|---|---|
| plain | manager | single | 5 per rung | -0.26 | 1.4% | 0.0% | 98.6% |
| plain | manager | best_of_3 | 5 per rung | +2.27 | 100.0% | 0.0% | 0.0% |
| plain | single | best_of_3 | 5 per rung | +2.54 | 100.0% | 0.0% | 0.0% |
| plain | manager | single | 5 per rung + 40 placed | -0.26 | 4.4% | 0.0% | 95.6% |
| plain | manager | best_of_3 | 5 per rung + 40 placed | +2.27 | 100.0% | 0.0% | 0.0% |
| plain | single | best_of_3 | 5 per rung + 40 placed | +2.54 | 100.0% | 0.0% | 0.0% |
| plain | manager | single | 100 per rung | -0.26 | 56.2% | 0.0% | 43.8% |
| plain | manager | best_of_3 | 100 per rung | +2.27 | 100.0% | 0.0% | 0.0% |
| plain | single | best_of_3 | 100 per rung | +2.54 | 100.0% | 0.0% | 0.0% |
| long conversations tire | manager | single | 5 per rung | +0.65 | 42.1% | 0.0% | 57.9% |
| long conversations tire | manager | best_of_3 | 5 per rung | +2.25 | 100.0% | 0.0% | 0.0% |
| long conversations tire | single | best_of_3 | 5 per rung | +1.60 | 99.6% | 0.0% | 0.4% |
| long conversations tire | manager | single | 5 per rung + 40 placed | +0.65 | 100.0% | 0.0% | 0.0% |
| long conversations tire | manager | best_of_3 | 5 per rung + 40 placed | +2.25 | 100.0% | 0.0% | 0.0% |
| long conversations tire | single | best_of_3 | 5 per rung + 40 placed | +1.60 | 100.0% | 0.0% | 0.0% |
| long conversations tire | manager | single | 100 per rung | +0.65 | 100.0% | 0.0% | 0.0% |
| long conversations tire | manager | best_of_3 | 100 per rung | +2.25 | 100.0% | 0.0% | 0.0% |
| long conversations tire | single | best_of_3 | 100 per rung | +1.60 | 100.0% | 0.0% | 0.0% |
| agents get stuck | manager | single | 5 per rung | +4.81 | 100.0% | 0.0% | 0.0% |
| agents get stuck | manager | best_of_3 | 5 per rung | +3.05 | 100.0% | 0.0% | 0.0% |
| agents get stuck | single | best_of_3 | 5 per rung | -1.77 | 43.5% | 0.0% | 56.5% |
| agents get stuck | manager | single | 5 per rung + 40 placed | +4.81 | 100.0% | 0.0% | 0.0% |
| agents get stuck | manager | best_of_3 | 5 per rung + 40 placed | +3.05 | 100.0% | 0.0% | 0.0% |
| agents get stuck | single | best_of_3 | 5 per rung + 40 placed | -1.77 | 85.9% | 0.0% | 14.1% |
| agents get stuck | manager | single | 100 per rung | +4.81 | 100.0% | 0.0% | 0.0% |
| agents get stuck | manager | best_of_3 | 100 per rung | +3.05 | 100.0% | 0.0% | 0.0% |
| agents get stuck | single | best_of_3 | 100 per rung | -1.77 | 100.0% | 0.0% | 0.0% |
| shared blind spots | manager | single | 5 per rung | +0.00 | 0.0% | 3.2% | 96.8% |
| shared blind spots | manager | best_of_3 | 5 per rung | +0.00 | 0.0% | 3.9% | 96.1% |
| shared blind spots | single | best_of_3 | 5 per rung | +0.00 | 0.0% | 4.2% | 95.8% |
| shared blind spots | manager | single | 5 per rung + 40 placed | +0.00 | 0.0% | 1.6% | 98.4% |
| shared blind spots | manager | best_of_3 | 5 per rung + 40 placed | +0.00 | 0.0% | 4.5% | 95.5% |
| shared blind spots | single | best_of_3 | 5 per rung + 40 placed | +0.00 | 0.0% | 3.1% | 96.9% |
| shared blind spots | manager | single | 100 per rung | +0.00 | 0.0% | 2.4% | 97.6% |
| shared blind spots | manager | best_of_3 | 100 per rung | +0.00 | 0.0% | 3.0% | 97.0% |
| shared blind spots | single | best_of_3 | 100 per rung | +0.00 | 0.0% | 3.9% | 96.1% |
| hard to choose | manager | single | 5 per rung | -1.23 | 13.5% | 0.0% | 86.5% |
| hard to choose | manager | best_of_3 | 5 per rung | +3.53 | 47.1% | 0.0% | 52.9% |
| hard to choose | single | best_of_3 | 5 per rung | +4.76 | 77.6% | 0.0% | 22.4% |
| hard to choose | manager | single | 5 per rung + 40 placed | -1.23 | 20.8% | 0.1% | 79.1% |
| hard to choose | manager | best_of_3 | 5 per rung + 40 placed | +3.53 | 77.9% | 0.0% | 22.1% |
| hard to choose | single | best_of_3 | 5 per rung + 40 placed | +4.76 | 95.6% | 0.0% | 4.4% |
| hard to choose | manager | single | 100 per rung | -1.23 | 71.2% | 0.0% | 28.8% |
| hard to choose | manager | best_of_3 | 100 per rung | +3.53 | 100.0% | 0.0% | 0.0% |
| hard to choose | single | best_of_3 | 100 per rung | +4.76 | 100.0% | 0.0% | 0.0% |
| slips add up | manager | single | 5 per rung | +0.06 | 1.3% | 0.9% | 97.8% |
| slips add up | manager | best_of_3 | 5 per rung | -2.15 | 61.2% | 0.0% | 38.8% |
| slips add up | single | best_of_3 | 5 per rung | -2.22 | 60.9% | 0.0% | 39.1% |
| slips add up | manager | single | 5 per rung + 40 placed | +0.06 | 1.8% | 1.1% | 97.1% |
| slips add up | manager | best_of_3 | 5 per rung + 40 placed | -2.15 | 91.2% | 0.0% | 8.8% |
| slips add up | single | best_of_3 | 5 per rung + 40 placed | -2.22 | 91.3% | 0.0% | 8.7% |
| slips add up | manager | single | 100 per rung | +0.06 | 1.7% | 1.0% | 97.3% |
| slips add up | manager | best_of_3 | 100 per rung | -2.15 | 100.0% | 0.0% | 0.0% |
| slips add up | single | best_of_3 | 100 per rung | -2.22 | 100.0% | 0.0% | 0.0% |
| exact curves | 0.9^steps | 0.95^steps | 5 per rung | -1.94 | 37.7% | 0.0% | 62.3% |
| exact curves | 0.9^steps | 0.95^steps | 5 per rung + 40 placed | -1.94 | 71.5% | 0.0% | 28.5% |
| exact curves | 0.9^steps | 0.95^steps | 100 per rung | -1.94 | 100.0% | 0.0% | 0.0% |

### Cost per finished task: how often the 95% interval holds the truth

| World | Setup | Steps | Column | Finish rate | Truth | Experiments judged | Holds it |
|---|---|---|---|---|---|---|---|
| plain | single | 6 | dollars | 1 | 0.107 | 1000 | 93.5% |
| plain | single | 6 | wall_s | 1 | 93.3 | 1000 | 93.5% |
| plain | manager | 6 | dollars | 1 | 0.123 | 1000 | 93.1% |
| plain | manager | 6 | wall_s | 1 | 68.7 | 1000 | 95.1% |
| plain | best_of_3 | 6 | dollars | 0.99 | 0.305 | 1000 | 94.7% |
| plain | best_of_3 | 6 | wall_s | 0.99 | 102 | 1000 | 95.0% |
| plain | single | 13 | dollars | 0.999 | 0.233 | 1000 | 95.4% |
| plain | single | 13 | wall_s | 0.999 | 200 | 1000 | 95.3% |
| plain | manager | 13 | dollars | 0.997 | 0.26 | 1000 | 94.6% |
| plain | manager | 13 | wall_s | 0.997 | 101 | 1000 | 95.4% |
| long conversations tire | single | 6 | dollars | 1 | 0.17 | 1000 | 93.0% |
| long conversations tire | single | 6 | wall_s | 1 | 148 | 1000 | 92.7% |
| long conversations tire | manager | 6 | dollars | 1 | 0.192 | 1000 | 91.3% |
| long conversations tire | manager | 6 | wall_s | 1 | 113 | 1000 | 92.6% |
| long conversations tire | best_of_3 | 6 | dollars | 1 | 0.511 | 1000 | 94.1% |
| long conversations tire | best_of_3 | 6 | wall_s | 1 | 188 | 1000 | 94.2% |
| long conversations tire | single_clears_memory | 6 | dollars | 1 | 0.168 | 1000 | 92.4% |
| long conversations tire | single_clears_memory | 6 | wall_s | 1 | 147 | 1000 | 92.7% |
| long conversations tire | single | 13 | dollars | 1 | 0.375 | 1000 | 93.3% |
| long conversations tire | single | 13 | wall_s | 1 | 320 | 1000 | 93.3% |
| long conversations tire | manager | 13 | dollars | 1 | 0.412 | 1000 | 94.0% |
| long conversations tire | manager | 13 | wall_s | 1 | 166 | 1000 | 95.0% |
| long conversations tire | best_of_3 | 13 | dollars | 0.551 | 1.67 | 1000 | 94.4% |
| long conversations tire | best_of_3 | 13 | wall_s | 0.551 | 488 | 1000 | 94.8% |
| long conversations tire | single_clears_memory | 13 | dollars | 1 | 0.374 | 1000 | 94.1% |
| long conversations tire | single_clears_memory | 13 | wall_s | 1 | 320 | 1000 | 94.0% |
| agents get stuck | single | 6 | dollars | 0.438 | 1.52 | 1000 | 95.9% |
| agents get stuck | single | 6 | wall_s | 0.438 | 1.25e+03 | 1000 | 95.9% |
| agents get stuck | manager | 6 | dollars | 1 | 0.198 | 1000 | 93.9% |
| agents get stuck | manager | 6 | wall_s | 1 | 124 | 1000 | 94.4% |
| agents get stuck | best_of_3 | 6 | dollars | 0.773 | 0.922 | 1000 | 95.2% |
| agents get stuck | best_of_3 | 6 | wall_s | 0.773 | 340 | 1000 | 94.8% |
| agents get stuck | single | 13 | dollars | 0.142 | 6.35 | 996 | 94.8% |
| agents get stuck | single | 13 | wall_s | 0.142 | 5.2e+03 | 996 | 94.8% |
| agents get stuck | manager | 13 | dollars | 1 | 0.415 | 1000 | 94.8% |
| agents get stuck | manager | 13 | wall_s | 1 | 182 | 1000 | 94.6% |
| agents get stuck | best_of_3 | 13 | dollars | 0.328 | 2.8 | 1000 | 94.9% |
| agents get stuck | best_of_3 | 13 | wall_s | 0.328 | 824 | 1000 | 94.9% |
| shared blind spots | single | 6 | dollars | 0.654 | 0.633 | 1000 | 94.7% |
| shared blind spots | single | 6 | wall_s | 0.654 | 549 | 1000 | 94.6% |
| shared blind spots | manager | 6 | dollars | 0.654 | 0.65 | 1000 | 94.4% |
| shared blind spots | manager | 6 | wall_s | 0.654 | 480 | 1000 | 95.4% |
| shared blind spots | best_of_3 | 6 | dollars | 0.654 | 0.815 | 1000 | 95.1% |
| shared blind spots | best_of_3 | 6 | wall_s | 0.654 | 257 | 1000 | 95.3% |
| shared blind spots | single | 13 | dollars | 0.398 | 1.74 | 1000 | 95.3% |
| shared blind spots | single | 13 | wall_s | 0.398 | 1.49e+03 | 1000 | 95.3% |
| shared blind spots | manager | 13 | dollars | 0.398 | 1.77 | 1000 | 95.3% |
| shared blind spots | manager | 13 | wall_s | 0.398 | 1.04e+03 | 1000 | 94.6% |
| shared blind spots | best_of_3 | 13 | dollars | 0.398 | 2.12 | 1000 | 94.8% |
| shared blind spots | best_of_3 | 13 | wall_s | 0.398 | 635 | 1000 | 94.8% |
| hard to choose | single | 6 | dollars | 0.722 | 0.158 | 1000 | 95.2% |
| hard to choose | single | 6 | wall_s | 0.722 | 137 | 1000 | 95.3% |
| hard to choose | manager | 6 | dollars | 0.74 | 0.216 | 1000 | 94.5% |
| hard to choose | manager | 6 | wall_s | 0.74 | 140 | 1000 | 94.4% |
| hard to choose | best_of_3 | 6 | dollars | 0.511 | 0.684 | 1000 | 94.0% |
| hard to choose | best_of_3 | 6 | wall_s | 0.511 | 268 | 1000 | 94.4% |
| hard to choose | single | 13 | dollars | 0.651 | 0.408 | 1000 | 94.4% |
| hard to choose | single | 13 | wall_s | 0.651 | 349 | 1000 | 94.4% |
| hard to choose | manager | 13 | dollars | 0.623 | 0.61 | 1000 | 95.5% |
| hard to choose | manager | 13 | wall_s | 0.623 | 328 | 1000 | 95.2% |
| hard to choose | best_of_3 | 13 | dollars | 0.434 | 1.75 | 1000 | 94.5% |
| hard to choose | best_of_3 | 13 | wall_s | 0.434 | 590 | 1000 | 94.3% |
| slips add up | single | 6 | dollars | 0.732 | 0.137 | 1000 | 93.6% |
| slips add up | single | 6 | wall_s | 0.732 | 120 | 1000 | 93.7% |
| slips add up | manager | 6 | dollars | 0.727 | 0.162 | 1000 | 95.0% |
| slips add up | manager | 6 | wall_s | 0.727 | 89.8 | 1000 | 94.6% |
| slips add up | best_of_3 | 6 | dollars | 0.98 | 0.317 | 1000 | 92.4% |
| slips add up | best_of_3 | 6 | wall_s | 0.98 | 115 | 1000 | 93.8% |
| slips add up | single | 13 | dollars | 0.518 | 0.425 | 1000 | 93.5% |
| slips add up | single | 13 | wall_s | 0.518 | 366 | 1000 | 93.5% |
| slips add up | manager | 13 | dollars | 0.512 | 0.485 | 1000 | 93.9% |
| slips add up | manager | 13 | wall_s | 0.512 | 175 | 1000 | 94.2% |
| slips add up | best_of_3 | 13 | dollars | 0.888 | 0.762 | 1000 | 94.7% |
| slips add up | best_of_3 | 13 | wall_s | 0.888 | 255 | 1000 | 95.3% |

Too few finish to judge: more than 1 in 100 small experiments would hold no finished run, and so give no interval.

| World | Setup | Steps | Finish rate |
|---|---|---|---|
| plain | best_of_3 | 13 | 0.00075 |

## D. Two copies of one setup

| Steps | Finish rate, first | Second | Mean spend $, first | Second | Agree |
|---|---|---|---|---|---|
| 3 | 1 | 1 | 0.0522 | 0.0527 | yes |
| 4 | 1 | 1 | 0.0703 | 0.0704 | yes |
| 6 | 1 | 1 | 0.107 | 0.105 | yes |
| 9 | 1 | 1 | 0.159 | 0.159 | yes |
| 13 | 0.999 | 0.999 | 0.232 | 0.233 | yes |
| 19 | 0.834 | 0.835 | 0.339 | 0.339 | yes |
| 28 | 0.012 | 0.0115 | 0.399 | 0.399 | yes |
| 40 | 0 | 0 | 0.399 | 0.399 | yes |

| Compared by | Winner named |
|---|---|
| crossing, 5 per rung | 0.4% |
| crossing, 5 per rung + 40 placed | 0.0% |
| crossing, 100 per rung | 0.2% |
| cost at 6 steps, 40 runs | 0.0% |
| cost at 13 steps, 40 runs | 0.8% |

## E. How many runs

Chance of telling two setups apart at the 50% crossing, by runs per rung for each setup. `placed`: 5 on every rung, the rest where the setup starts to fail; the same total. The last column is for a chance of 80%. A setup's runs are 8 times these numbers, per ladder and budget.

| Curve | Gap, rungs | Runs | 5 runs | 10 runs | 20 runs | 40 runs | 100 runs | Needed |
|---|---|---|---|---|---|---|---|---|
| 0.95^steps (shallow, the headline) | 0.5 | even | 3% | 5% | 8% | 16% | 35% | over 100 |
| 0.95^steps (shallow, the headline) | 0.5 | placed | 3% | 7% | 10% | 17% | 36% | over 100 |
| 0.95^steps (shallow, the headline) | 1 | even | 9% | 18% | 33% | 62% | 96% | about 65 |
| 0.95^steps (shallow, the headline) | 1 | placed | 9% | 20% | 40% | 69% | 96% | about 58 |
| 0.95^steps (shallow, the headline) | 2 | even | 33% | 63% | 91% | 100% | 100% | about 15 |
| 0.95^steps (shallow, the headline) | 2 | placed | 33% | 67% | 94% | 100% | 100% | about 14 |
| log-odds fall 1 per rung | 0.5 | even | 5% | 10% | 19% | 38% | 80% | over 100 |
| log-odds fall 1 per rung | 0.5 | placed | 5% | 12% | 27% | 56% | 94% | about 71 |
| log-odds fall 1 per rung | 1 | even | 19% | 39% | 71% | 95% | 100% | about 26 |
| log-odds fall 1 per rung | 1 | placed | 19% | 49% | 89% | 100% | 100% | about 17 |
| log-odds fall 1 per rung | 2 | even | 72% | 97% | 100% | 100% | 100% | about 6 |
| log-odds fall 1 per rung | 2 | placed | 72% | 99% | 100% | 100% | 100% | about 6 |
| log-odds fall 2 per rung | 0.5 | even | 8% | 20% | 39% | 72% | 98% | about 53 |
| log-odds fall 2 per rung | 0.5 | placed | 8% | 37% | 83% | 100% | 100% | about 19 |
| log-odds fall 2 per rung | 1 | even | 40% | 74% | 96% | 100% | 100% | about 12 |
| log-odds fall 2 per rung | 1 | placed | 40% | 95% | 100% | 100% | 100% | about 8 |
| log-odds fall 2 per rung | 2 | even | 97% | 100% | 100% | 100% | 100% | 5 or fewer |
| log-odds fall 2 per rung | 2 | placed | 97% | 100% | 100% | 100% | 100% | 5 or fewer |
| log-odds fall 4 per rung | 0.5 | even | 14% | 36% | 74% | 96% | 100% | about 24 |
| log-odds fall 4 per rung | 0.5 | placed | 14% | 78% | 100% | 100% | 100% | about 11 |
| log-odds fall 4 per rung | 1 | even | 64% | 97% | 100% | 100% | 100% | about 7 |
| log-odds fall 4 per rung | 1 | placed | 64% | 100% | 100% | 100% | 100% | about 7 |
| log-odds fall 4 per rung | 2 | even | 100% | 100% | 100% | 100% | 100% | 5 or fewer |
| log-odds fall 4 per rung | 2 | placed | 100% | 100% | 100% | 100% | 100% | 5 or fewer |

Chance of telling apart the cost per finished task, by runs of each setup on one rung.

| Finish rate | Cost ratio | 5 runs | 10 runs | 20 runs | 40 runs | 80 runs | Needed |
|---|---|---|---|---|---|---|---|
| 0.469 | 1.25 | 1% | 2% | 4% | 8% | 12% | over 80 |
| 0.469 | 1.5 | 4% | 7% | 11% | 24% | 45% | over 80 |
| 0.469 | 2 | 8% | 18% | 34% | 63% | 92% | about 60 |
| 0.834 | 1.25 | 0% | 4% | 14% | 30% | 56% | over 80 |
| 0.834 | 1.5 | 1% | 17% | 42% | 78% | 97% | about 43 |
| 0.834 | 2 | 5% | 55% | 87% | 100% | 100% | about 17 |
| 0.999 | 1.25 | 0% | 0% | 3% | 86% | 100% | about 38 |
| 0.999 | 1.5 | 0% | 0% | 70% | 100% | 100% | about 25 |
| 0.999 | 2 | 0% | 2% | 100% | 100% | 100% | about 17 |
