# OSO experiment: goals and priorities

**Owner:** Problem Expert. The "what and why" of the project. Confirmed items name the decision they come from; everything else is a proposed default until the client confirms it.

**State of this file (2026-12-14):** open questions replaced by those merged from the literature review (`docs/literature-review.md`), to discuss with the client. Earlier: open questions moved to card set `goals-2`; where the thread lives resolved. Earlier the same day: rewritten after the client's answers on card set `goals-1` (`docs/cards/goals-1.cards.json`, answered 2026-12-14). The first draft (commit 749f0a2) assumed the goal was the colleague's flow-back experiment; that is superseded (see "Superseded" at the end).

## 1. Goal

**Confirmed (goals-1, purpose).** Build, in the long run, a **benchmark for mechanisms that orchestrate coding agents**: a fair, rerunnable way to compare how several coding agents are organised and paid, scored on **overall productivity** and **efficiency per token used**. OSO's design (share ideas at once; credit flows back to the work an idea built on) is **one mechanism among several** to be tested; the client is open to others, which is why the benchmark itself is the goal. In the client's words: "I'm looking to ultimately develop a benchmark for OSO as a method for orchestrating coding agents ... OSO is one design but ultimately I'm open to different mechanisms to test, hence the need for a good benchmark."

**Confirmed (goals-1, run-before-43).** This is **a separate thread** from the main work in this repository. Most of the repo's notes and runs are the client's colleague's flow-back experiment; we do not build directly on that work. We may read it for facts (what was tried, what went wrong), not as a base to extend.

## 2. Goals by horizon

### Short term (next few weeks)

1. **Confirmed (goals-1, next-focus).** A high-level overview of the OSO design and where results stand so far, in plain words. (The Storyteller is writing it.)
2. **Confirmed (goals-1, purpose note: "look into existing coding benchmarks that we can take advantage of").** A survey of existing coding benchmarks and harnesses we could use or adapt to compare orchestration mechanisms on productivity and tokens: `docs/benchmark-survey.md`.
3. ~~From the survey, the client picks a primary benchmark.~~ **Superseded** (goals-2 `benchmark`, and the literature review 2026-12-14): no benchmark is picked until the client and team agree what is measured; the review points to a generated ladder with real tasks as anchors.

### Mid term (about one to three months)

1. **Proposed.** A thin common harness on top of the chosen benchmark: one agent interface every mechanism plugs into, token and dollar accounting per agent and per task, and a fixed budget per task, so mechanisms are compared at equal spend.
2. **Proposed.** A first comparison of a small set of mechanisms on the development set: a single agent (the baseline every multi-agent result must beat), a manager with workers, and an OSO-style shared pool with credit flow-back; several runs each, the measure fixed before the runs.
3. **Proposed.** Write down the scoring: what counts as "productivity" (tasks resolved, tests passed, quality checks) and how it is put beside tokens and dollars (e.g. resolved tasks per million tokens; resolve rate at a fixed budget).

### Long term

1. **Confirmed (goals-1, purpose).** The benchmark itself: a fair, rerunnable comparison of orchestration mechanisms for coding agents on productivity and efficiency per token, with OSO as one entrant.
2. **Proposed.** Mechanisms beyond OSO and the baselines (e.g. market or auction schemes, debate or review pairs), added once the harness is stable.
3. **Proposed.** Open enough that others can rerun it and enter their own mechanisms.

## 3. Priorities (ranked)

1. **Proposed. A fair comparison before a big one.** Equal budgets, measure fixed in advance, a single-agent baseline in every comparison, several runs per setup.
2. **Proposed (revised after the literature review). Reuse where it fits, build the ladder.** Reuse harnesses, checkers and real anchor tasks; the difficulty ladder itself likely has to be generated, since no coding benchmark varies dependency depth on purpose.
3. **Proposed. Cheap development set first,** the expensive primary benchmark only once the harness works.
4. **Proposed. Results against OSO reported as plainly as results for it.**

## 4. Budget, bar and stop rule

- **Budget:** deferred by the client (N/A for now), goals-1 `budget`.
- **Bar for a result:** deferred by the client (N/A for now), goals-1 `bar`.
- **Stop rule:** deferred by the client (N/A for now), goals-1 `stop-rule`.

## 5. Out of scope / not now

- **Confirmed (goals-1, run-before-43).** Extending the colleague's flow-back experiment (its runs, sets and open issues such as #43).
- ~~Writing a new coding benchmark from scratch.~~ **Withdrawn** after the literature review: a generated ladder is probably needed (to discuss).

## 6. Design questions, settled with the client

Merged from the three literature notes' open questions; to be settled with the client in the discussion of `docs/literature-review.md`. The goals-2 questions were answered on 2026-12-14 (see `specs/decision-log.md` §1); its benchmark choice is replaced by these.

1. **Budget unit. Settled 2026-12-24 (chat):** hard cap in list-price dollars from a price sheet fixed as of a set date, with raw tokens logged alongside.
2. **Budget per rung. Settled 2026-12-24 (chat):** the same budget on every rung, run at two or three budget levels (amounts to be set); not scaled to each rung's reference cost.
3. **Credit. Settled 2026-12-24 (chat):** only fully finished tasks count for the ranking. Checked intermediate results are logged beside it, with whether each was used in the final answer, and never affect the ranking.
4. **Ladder tracks. Settled 2026-12-24 (chat):** steps are hidden on the main ladders, which alone rank; a smaller steps-given set of the same tasks is for diagnosis. Two kinds of task, loose and tight, each with its own ladder, reported separately.
5. **The bar. Settled 2026-12-24 (chat):** a team helps only if it beats both a full-budget single agent and several separate tries keeping the best, at the same budget and by a margin clear of random variation. The agents pick their own best try; the checker's pick is shown beside it as a ceiling.
6. **Realism. Settled 2026-12-24 (chat):** generated tasks first; a small real set in coding and math next, before any claim about real work; whole product builds later. The number of real tasks is proposed after the first real-model results.
7. **Wall-clock. Settled 2026-12-24 (chat):** the same limit on agents working at once for every setup, starting at four, as a setting to vary later. A single agent runs alone.
8. **Runs and cost. Settled 2026-12-24 (chat):** five repeats is the minimum; the practice run sets the number needed; extra repeats go where a setup starts to fail; a priced plan follows for approval. Difficulty is the number of steps in our reference solution, with the single agent as the check that more steps really is harder.

Parked for later unless the client wants them now: keeping a library between tasks; agents with private payoffs (needed before OSO-style credit means anything); model judges anywhere; who writes and audits the Lean statements.

## 7. Sources

- **Goal, OSO as one mechanism, survey of existing benchmarks:** goals-1 card `purpose`, client's choice and note, 2026-12-14 (`docs/cards/goals-1.cards.json`; recorded in commit a28dbe3).
- **Overview write-up:** goals-1 card `next-focus`, 2026-12-14.
- **Separate thread, not building on the colleague's work:** goals-1 card `run-before-43`, 2026-12-14.
- **Budget, bar, stop rule deferred:** goals-1 cards `budget`, `bar`, `stop-rule` ("N/A for now"), 2026-12-14.
- **Benchmark candidates and what to build on top:** `docs/benchmark-survey.md`.
- **Thread lives in `orchestration-bench/` of the fork:** client, chat 2026-12-14.
- **Earlier open questions (replaced by section 6 on 2026-12-14):** asked on card set `goals-2` (`docs/cards/goals-2.cards.json`), 2026-12-14.
- **Literature notes (2026-12-14):** difficulty ladders `docs/lit/difficulty-ladders.md`; coordination mechanisms and equal-budget comparisons `docs/lit/coordination.md`; product view and fair measurement `docs/lit/product-and-method.md`.
- **Literature review for the client, and the merged open questions in section 6:** `docs/literature-review.md`, 2026-12-14.

## Superseded

- First draft (commit 749f0a2, 2026-12-14): goal was to settle whether OSO's flow-back adds anything beyond plain sharing, via the colleague's sql40 and nt3 runs, with priorities on fair reruns and record-keeping for that experiment. Superseded by goals-1 (purpose; run-before-43): that is the colleague's thread, not ours.
