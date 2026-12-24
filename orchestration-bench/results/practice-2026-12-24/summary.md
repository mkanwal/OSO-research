# Practice run with simulated agents

It tests the measuring, not the setups. **It cannot show which way of organising agents is better**: every agent here is simulated, with an ability we chose. A simulated manager's good plan is also exact and complete, which a real one's will not be. The money is invented too.

## Marks: 6 of 6 met

| Study | Mark | Got | Met |
|---|---|---|---|
| B | toy runs match the exact formulas within 3 standard errors | 64 of 64 comparisons | yes |
| A | practice-toy: audit clean, no voids, verdicts and piece statuses as sent | 1840 runs, 0 problems, 0 voids, 0 wrong among 45605 verdicts and 307450 statuses | yes |
| A | practice-code: audit clean, no voids, verdicts and piece statuses as sent | 240 runs, 0 problems, 0 voids, 0 wrong among 2954 verdicts and 5981 statuses | yes |
| A | practice-code-given: audit clean, no voids, verdicts and piece statuses as sent | 240 runs, 0 problems, 0 voids, 0 wrong among 2696 verdicts and 3762 statuses | yes |
| A | practice-lean: audit clean, no voids, verdicts and piece statuses as sent | 240 runs, 0 problems, 0 voids, 0 wrong among 2774 verdicts and 7840 statuses | yes |
| A | practice-lean-given: audit clean, no voids, verdicts and piece statuses as sent | 240 runs, 0 problems, 0 voids, 0 wrong among 2871 verdicts and 4221 statuses | yes |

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
