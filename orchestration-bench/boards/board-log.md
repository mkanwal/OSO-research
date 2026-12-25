# OSO experiment: board log

The PM appends one line per change, newest last. Finished task rows move here from the board.

- 2026-12-14: project started on the engineering firm.
- 2026-12-14: Problem Expert drafted `specs/goals.md` (all Proposed) and six goals questions.
- 2026-12-14: goals cards `goals-1` sent to the client (https://claude.ai/artifact/QfSorwxwVyKPtCiFq1Nxum). No picture.
- 2026-12-14: pushes to `open-science-org/experiment` refused (403, no Claude GitHub App access); work is local until fixed.
- 2026-12-14: goals-1 answered: benchmark for coding-agent orchestration is the aim; overview first; separate thread from the colleague's work. Answer to the goals cards (EXP-001) done.
- 2026-12-14: Storyteller (overview) and Problem Expert (goals, benchmark survey) launched.
- 2026-12-14: client: no GitHub for now, pull request later. Push-access task (EXP-002) closed; rule loosening recorded in CLAUDE.md §3.
- 2026-12-14: overview claims checked by the Lead (19 checked, 8 fixed, 1 unverifiable).
- 2026-12-14: firm setup and our records moved into `orchestration-bench/`; waiting on the client to fork to `mkanwal/experiment`.
- 2026-12-14: overview (https://claude.ai/artifact/T7voqAbst8eDf4cSe34rfC) and benchmark survey (https://claude.ai/artifact/SoryZnv1cUdRv3MiT9u9gQ) sent to the client. No picture.
- 2026-12-14: fork `mkanwal/oso-research` attached; working branch pushed there; pushes and backups resume (fork task EXP-007 done).
- 2026-12-14: Problem Expert drafted goals-2; cards sent (https://claude.ai/artifact/QAhVa5ALRdganBtdTQu7mn). No picture.
- 2026-12-14: goals-2 answered (EXP-008 done): simple mechanisms first, two measures under a fixed budget, mixed models, harness first; benchmark choice held until understanding and literature are agreed.
- 2026-12-14: client agreed the understanding (math and coding, graph-shaped tasks); literature review started (EXP-009 done).
- 2026-12-14: literature review sent (https://claude.ai/artifact/82gqTJCAtu4GxdQJui3iDh); goals.md open questions replaced by its eight; stale survey-based goals marked superseded. No picture.
- 2026-12-24: client back; going through the literature review's eight questions one by one. Question 1 (budget unit) settled.
- 2026-12-24: question 2 (same budget on every rung, two or three levels) settled.
- 2026-12-24: question 3 (ranking on finished tasks only, partial progress logged) settled.
- 2026-12-24 12:18 UTC: overnight build approved and started; hourly restart check scheduled. Milestones: design, harness, generators, cheat-proofing, practice run, report page.
- 2026-12-24: question 4, first half (steps hidden, given set for diagnosis) settled.
- 2026-12-24: question 4, second half (loose and tight ladders, reported separately) settled.
- 2026-12-24: question 5 (a team must beat both baselines) settled, and the agents pick their own best try.
- 2026-12-24: question 6 (generated first, small real set next, product builds later) settled.
- 2026-12-24: question 7 (same limit for all, four at once to start) settled.
- 2026-12-24: question 8, first half (five repeats minimum) settled.
- 2026-12-24: question 8, second half (difficulty = number of steps) settled; all eight done (EXP-011 done).
- 2026-12-24 13:10 UTC: technical plan done (35 review findings, 5 must-fix, all fixed). Build workflow started.
- 2026-12-24 16:35 UTC: five packages built, reviewed (8 must-fix findings, all fixed) and merged; Lead reports 561 tests passing, PM re-ran the 460 quick ones (all pass); smoke run of 480 runs audits clean. Attacks started.
- 2026-12-24 19:00 UTC: attacks done and merged: two rounds in three areas; no false answer passed the coding or Lean checkers; holes in the box, money rules and audit fixed. 752 cases, all as expected (PM re-ran them). Slow Lean tests: 3 failures were a fault in one attack, fixed and re-run; the full slow suite was not repeated. Full practice run started.
- 2026-12-24 21:56 UTC: full practice run finished (2 h 57 min; the Lead had estimated 2.5 to 3 hours). 10 of 16 marks met: harness, tasks and checkers all; six scoring marks missed (interval coverage, bias, a wrong winner in a close pair). Scoring fix started (EXP-019).
- 2026-12-24 22:00 UTC: report page sent to the client (`docs/practice-run-report.html`).
- 2026-12-25 08:05 UTC: scoring repair finished (10 h 8 min; its build step stopped at 02:25 UTC and restarted by itself a few seconds later, nothing lost). 13 of 16 marks met (was 10): coverage and wrong-winner marks all met; the three bias marks still missed, nearly all on flat curves. Price: small gaps need more runs (one rung on 0.95^steps: about 200 per rung, was 65). PM re-ran the meter attack (662 cases, 0 mismatches); full test files re-running.
- 2026-12-25 08:14 UTC: PM's rough trial suggests that comparing setups by the average number of rungs passed needs far fewer runs than comparing 50% crossings (one rung on 0.95^steps: about 49 per rung). Independent check started, with one of the last scoring change (EXP-020).
- 2026-12-25 08:53 UTC: both checks back. Repaired scoring: sound, no bug; one kind of curve still beats it (success that jumps between two rungs: wrong winner up to 10% at 100 runs). Its corrections made: no winner named at 80%, plan wording, evidence kept in `results/scoring-evidence-2026-12-25/`. Average number of rungs passed: adopt with changes (one rung on 0.95^steps: 49 runs per rung against about 175). Needs the client's decision, since it changes what the headline score means.
- 2026-12-25 08:58 UTC: report page updated and sent (`docs/practice-run-report.html`): repaired scoring, new run counts, and one decision for the client (score by levels passed). Hourly check deleted: the overnight build and its page are done.
- 2026-12-25 09:18 UTC: client asked for a flashy front end to watch the simulated runs and learn the results; chose a race of the three setups with a zoom-out to all runs (chat). Three animated looks sent as cards `race-look-1` (`docs/cards/race-look-1.html`, drawn by `docs/cards/race-look-1.mockups.py`).
