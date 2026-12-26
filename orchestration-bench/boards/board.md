# OSO experiment: task board

**Current goal:** the overnight build (approved 2026-12-24): harness, task generators, cheat-proofing and a practice run with simulated agents. No real models.
**Maintained by:** the PM. **History:** `boards/board-log.md`. **Decisions:** `specs/decision-log.md`.

Status words: Blocked (waiting on someone, reason given) / Ready / In progress / In review / Done. Owners are roles. Each task leads with its plain name; the ID (`EXP-001` onward, never reused) is only a cross-reference in the last column.

## Now

- Overnight build: the full practice run is finished: 10 of 16 marks met (`results/practice-2026-12-24/summary.md`). All six misses are in the scoring. The report page is with the client. Now: the scoring fix (then update the page).
- All eight literature review questions settled.

## Waiting on the client

| Task | Status | Unblocks | ID |
|---|---|---|---|

## Open tasks

| Task | Owner | Status | Depends on | Done when | ID |
|---|---|---|---|---|---|
| OSO overview: design and where results stand | Storyteller | Done | | Claims checked by the Lead; page sent to the client | EXP-003 |
| Check the overview's claims | Implementation Lead | Done | OSO overview draft | Every number traced to its source | EXP-004 |
| Survey of existing coding benchmarks | Problem Expert | Done | | Survey page sent to the client | EXP-005 |
| Literature review: difficulty ladders, multi-agent work-splitting, product-build benchmarks | Problem Expert | Done | | Page sent to the client for discussion | EXP-010 |
| Goals updated from goals-1 | Problem Expert | Done | | `specs/goals.md` matches the answers | EXP-006 |
| Technical design of the benchmark | Implementation Lead | Done | | Interfaces written in `specs/tech-plan.md`, reviewed | EXP-012 |
| Test harness: meter, cut-off, logs, three setups | Implementation Lead | Done | Technical design | Tests pass; smoke test runs all three setups | EXP-013 |
| Coding task generator | Implementation Lead | Done | Test harness | References pass, broken versions fail, at several sizes | EXP-014 |
| Math task generator (Lean) | Implementation Lead | Done | Test harness | References proved by Lean with allowed axioms, broken versions fail | EXP-015 |
| Cheat-proofing the checkers and the meter | Auditor | Done | Harness and both generators | Every attack tried is blocked or listed as open | EXP-016 |
| Full practice run with simulated agents | Implementation Lead | Done | Harness and both generators | Scoring recovers the ability set in advance; repeats needed reported | EXP-017 |
| Fix the scoring where success is flat, then falls off a cliff | Implementation Lead | Done | Practice run | Scoring marks met, or shown to be impossible; checked on curves its builders never saw | EXP-019 |
| Check a simpler score: average number of rungs passed | Auditor and Implementation Lead | Waiting on the client | Repaired scoring | Independent check says adopt, change or reject, with runs needed; the client decides | EXP-020 |
| Front end: watch the simulated race, zoom out to all runs | Implementation Lead (builders), UI/UX Engineer, Designer | Stage 1 done 2026-12-25 and with the client to try (page https://claude.ai/artifact/4e7AigzPPNzfVdDjU1QtXd; decisions taken and what is left: `specs/race-front-end.md` section 11). Stage 2 (the six practice worlds) done 2026-12-25 on the client's yes in chat and with him to try on the same page (plan `specs/race-front-end-stage2-plan.md`; decisions taken, checks and what is left: `specs/race-front-end.md` section 12). Stage 3 (coding and Lean runs, with the text an agent handed in shown on tap) done 2026-12-26 on the client's yes in chat and with him to try on the same page (plan `specs/race-front-end-stage3-plan.md`; decisions taken, checks and what is left: `specs/race-front-end.md` section 13). All three stages of the design are built | Recorded practice runs | The client can watch recorded runs replay and read the results from them; every screen says the agents are simulated | EXP-021 |
| Morning report page | PM | Done | All of the above | Page sent to the client | EXP-018 |
