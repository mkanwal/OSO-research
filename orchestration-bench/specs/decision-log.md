# OSO experiment: decision log

**Owner:** Auditor. Every decision, opinion and piece of feedback the client gives on this project, stated or implied, with its date and source. Firm-wide decisions are in `.claude/firm/decisions.md`. Raw answers stay in each card page's store (collection `responses`, doc = deck id).

## 1. Decisions

Newest last. Each entry gives its date and source (a deck id or "chat").

- 2026-12-14: project started on the engineering firm (chat).
- 2026-12-14: work in `open-science-org/experiment`, not the OSO repo; firm set up here with prefix `EXP` (chat).
- 2026-12-14: the client's aim is a benchmark for orchestrating coding agents: compare orchestration mechanisms on overall productivity and efficiency per token; OSO is one mechanism, others are welcome. Look into existing coding benchmarks to build on (goals-1, purpose).
- 2026-12-14: first priority: a high-level overview of the OSO design and where results stand so far (goals-1, next-focus).
- 2026-12-14: the client's work is a separate thread from the main work in this repo; most notes are a colleague's, and we don't build directly on his work (goals-1, run-before-43).
- 2026-12-14: budget, the bar for a result and the stop rule: N/A for now (goals-1).
- 2026-12-14: don't worry about GitHub for now; work stays local, and anything worth merging is submitted later as a pull request. Loosens FIRM "Keeping work safe" items 2 and 6 (chat).
- 2026-12-14: work from a fork (`mkanwal/oso-research`, renamed by the client from `mkanwal/OSO`), merge upstream by pull request; all our work moves into `orchestration-bench/` so it stays apart from the colleague's work and the firm's files don't load into his sessions (chat).
- 2026-12-14: mechanisms: start with very simple, obvious structures for managing several agents: a single agent (baseline) and a manager with parallel workers. Build the interface and coordination layer so flexible designs, OSO-type included, can be added later (goals-2, mechanisms).
- 2026-12-14: productivity is measured along two dimensions under a fixed token budget: how difficult a task can be achieved (on a ladder of progressively harder tasks), and how efficiently a task of fixed difficulty is achieved (goals-2, productivity).
- 2026-12-14: efficiency: tokens, dollars and wall-clock time, all ranked. What matters is (a) the user's view, imagining the system packaged as a product sold to startups that build products with agents, and (b) the research view, getting to the truth (goals-2, efficiency).
- 2026-12-14: worker models: mechanisms may mix models (e.g. strong manager, cheap workers) (goals-2, worker-models).
- 2026-12-14: first milestone: the harness alone, checked on a smoke test (goals-2, first-milestone).
- 2026-12-14: benchmark choice not made: the client is not yet convinced the team understands what is being benchmarked, nor that he and the team have discussed enough of the literature to pin down the benchmark design (goals-2, benchmark).
- 2026-12-14: the benchmark need not be coding only: math too, proving results that need intermediate steps (lemmas for theorems). A benchmark across both math and coding is fine, since both are verifiable (chat).
- 2026-12-14: start the literature review only (no harness plan yet). The colleague's work may be looked at, but we rethink everything from first principles ourselves (chat).
- 2026-12-24: budget unit: the hard cap is in list-price dollars, from a price sheet fixed as of a set date; raw tokens are logged alongside. Refines the goals-2 "fixed token budget" (chat; literature review question 1).
- 2026-12-24: budget per rung: the same budget on every rung of the ladder, run at two or three budget levels; not scaled to each rung's difficulty. Dollar amounts not set ($5, $20 and $80 were examples only) (chat; literature review question 2).
- 2026-12-24: credit: only fully finished tasks count toward a setup's place on the ladder. Every checked intermediate result is logged, with whether it ended up in the final answer; the log explains where a setup stalled and never affects the ranking (chat; literature review question 3).
- 2026-12-24: overnight build approved, five parts as listed: (1) test harness (spending in list-price dollars, hard cut-off, logs of every token and checked intermediate result; setups: single agent, manager with parallel workers, several independent attempts keeping the best); (2) coding task generator, each task checked by a reference that passes and broken versions that fail; (3) the same for math in Lean; (4) attack our own checkers and fix what gets through; (5) a full practice run with simulated agents of known ability, to test the scoring and show how many repeats are needed. Limits: no real models and no model money; questions 4-8 stay open, with both options built as a setting (intermediate steps given or hidden); OSO's credit system not built, only a place for it; colleague's files untouched and no pull request; everything to the fork. A short report page in the morning (chat).
- 2026-12-24: the literature-review-only limit of 2026-12-14 is lifted by that approval (chat).
- 2026-12-24: intermediate steps: hidden on the main ladder, which alone decides the ranking. A smaller set of the same tasks with the steps given is run for diagnosis only (failing hidden but passing given points to planning) (chat; literature review question 4, first half).
- 2026-12-24: coupling: two kinds of task, loose (parts barely depend on each other) and tight (each part builds on the last), each with its own ladder and reported separately, never averaged into one score (chat; literature review question 4, second half).
- 2026-12-24: the bar: a team counts as helping only if it beats both a single agent given the whole budget and several separate tries keeping the best, at the same budget, on the same ladder, by a margin clear of random variation. A team that beats only one of them is reported as exactly that (chat; literature review question 5). Answers, for this part, the bar deferred in goals-1.
- 2026-12-24: the best of the separate tries is picked by the agents themselves, using only what they can see, and that version is what a team must beat. The checker's pick is shown beside it as a ceiling (chat; literature review question 5, follow-up).
- 2026-12-24: real tasks come in stages: generated tasks only for the first comparison with real models; then a small real set in coding and math, before publishing or claiming anything about real work; whole product builds later. How many real tasks: to be proposed after the first real-model results (chat; literature review question 6).
- 2026-12-24: timing: every setup has the same limit on agents working at once, starting at four; a single agent runs alone. The limit is a setting to vary later; the dollar budget does not change with it (chat; literature review question 7).
- 2026-12-24: repeats: five is the minimum for any reported result; the practice run with simulated agents sets the number actually needed; extra repeats go to the rungs where a setup starts to fail. No spending is approved by this: a priced plan comes to the client after the practice run (chat; literature review question 8, first half).
- 2026-12-24: difficulty scale: the number of steps in our own reference solution, not reference agents. The generator keeps single steps at a similar difficulty. The single agent, which runs on every rung anyway, is the check: if it does not get worse as steps rise, the tasks are fixed before any result is trusted (chat; literature review question 8, second half). All eight literature review questions are settled.
- 2026-12-25: front end for watching recorded runs: a race of the three setups on one task, with a zoom-out to all runs (chat). Look: "Night circuit"; made for phone and big screen, each laid out for itself; short captions at key moments, which can be switched off (race-look-1: look, screen, explain). Design in `specs/race-front-end.md`, not yet approved; nothing is built before it is.

## 2. Open with the client

- Budget, the bar for a result and the stop rule: deferred by the client (goals-1).

- (settled 2026-12-24) The benchmark's design: the eight literature review questions are answered in section 1.

## 3. Superseded

| Earlier | Replaced by |
|---|---|

## 4. Decision cards

Every set of cards sent to the client.

| Deck | Sent | State | Link | Decisions |
|---|---|---|---|---|
| goals-1 | 2026-12-14 | Answered 2026-12-14 | https://claude.ai/artifact/QfSorwxwVyKPtCiFq1Nxum | Purpose, next focus, run before #43, budget, bar, stop rule |
| goals-2 | 2026-12-14 | Answered 2026-12-14 | https://claude.ai/artifact/QAhVa5ALRdganBtdTQu7mn | Mechanisms, productivity, efficiency, benchmark, worker models, first result |
| race-look-1 | 2026-12-25 | Answered 2026-12-25 (pasted in chat) | https://claude.ai/artifact/FcT5vtWEgsxMBcUB8bxbt3 | Front end for watching the simulated race: look, screen, how much it explains |
